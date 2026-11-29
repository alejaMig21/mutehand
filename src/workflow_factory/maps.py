"""Knowledge maps: what the apprentice has learned, held in a stack of layers (ADR 0008).

Every map is a database of its own with the step shape of ADR 0007. The default map is a read-only file inside the
package and always the lowest layer; the person's maps are files in a `maps` folder next to their database. The registry
of maps lives in the person's database and is the source of truth for order, switches and which map receives lessons.
Steps are looked up from the top layer down among the enabled maps, and the first hit wins.
"""

import os
import sqlite3
import uuid
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from workflow_factory.desktop import plain_app

REGISTRY = """
CREATE TABLE IF NOT EXISTS maps (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    origin TEXT NOT NULL,             -- default, mine or imported
    enabled INTEGER NOT NULL DEFAULT 1,
    position INTEGER NOT NULL,        -- the higher, the higher the layer; the default map is always 0
    receiving INTEGER NOT NULL DEFAULT 0,
    created TEXT NOT NULL,
    file TEXT                         -- NULL for the default map; a name in the maps folder, or an absolute path
)
"""
# Steps whose content came from the default map or an import although the map that holds them is the person's own (a copy):
# the "not confirmed on this machine" mark follows the content. Absent = the map's own origin decides.
BORROWED = ("CREATE TABLE IF NOT EXISTS map_borrowed "
            "(map_id TEXT NOT NULL, app TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY (map_id, app, name))")
DEFAULT, MINE, IMPORTED = "default", "mine", "imported"
DEFAULT_ID = "default"
DEFAULT_NAME = "Default knowledge"
FIRST_MAP_NAME = "My knowledge"
NO_RECEIVING_MAP = ("No map is receiving lessons. Open Knowledge and create a map: it is where what you teach is saved. "
                    "Then teach again.")


class NoReceivingMap(ValueError):
    """A lesson was to be saved and no enabled map receives it."""


@dataclass(frozen=True)
class Map:
    id: str
    name: str
    origin: str
    enabled: bool
    position: int
    receiving: bool
    created: str
    path: Path


def default_map_path() -> Path:
    """The map shipped inside the package: WORKFLOW_FACTORY_DEFAULT_MAP (tests, builds), else the packaged file."""
    return Path(os.environ.get("WORKFLOW_FACTORY_DEFAULT_MAP") or Path(__file__).with_name("default_map.db"))


def maps_folder(user_db: Path) -> Path:
    return Path(user_db).parent / "maps"


def read_only(path: Path) -> sqlite3.Connection | None:
    """A map is only read through this: None when its file is not there (a map nobody can read holds nothing)."""
    if not Path(path).exists():
        return None
    return sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True)


def _has_registry(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'maps'").fetchone() is not None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _new_map_file(path: Path) -> None:
    from workflow_factory.steps import SCHEMA, TAGS_SCHEMA

    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(SCHEMA)
        db.execute(TAGS_SCHEMA)


def _first_start(db: sqlite3.Connection, user_db: Path) -> None:
    """The first time this version opens a database: the default map joins the stack, and a first user map, which
    receives lessons, takes in the steps and tags a model v2 database kept in the person's file. Nothing is lost: they are
    copied into the map before they are removed from the person's database."""
    from workflow_factory.legacy import migrate_names
    from workflow_factory.steps import COLUMNS

    migrate_names(db)
    db.execute(REGISTRY)
    db.execute("INSERT INTO maps VALUES (?, ?, ?, 1, 0, 0, ?, NULL)", (DEFAULT_ID, DEFAULT_NAME, DEFAULT, _now()))
    first = uuid.uuid4().hex
    path = maps_folder(user_db) / f"{first}.db"
    _new_map_file(path)
    tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    with closing(sqlite3.connect(path)) as target, target:
        if "steps" in tables:
            have = {row[1] for row in db.execute("PRAGMA table_info(steps)")}
            columns = [c for c in (c.strip() for c in COLUMNS.split(",")) if c in have]
            target.executemany(f"INSERT OR REPLACE INTO steps ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
                               db.execute(f"SELECT {', '.join(columns)} FROM steps").fetchall())
        if "step_tags" in tables:
            target.executemany("INSERT OR REPLACE INTO step_tags VALUES (?, ?)", db.execute("SELECT name, tag FROM step_tags").fetchall())
    for table in ("steps", "step_tags"):
        if table in tables:
            db.execute(f"DROP TABLE {table}")
    db.execute("INSERT INTO maps VALUES (?, ?, ?, 1, 1, 1, ?, ?)", (first, FIRST_MAP_NAME, MINE, _now(), path.name))


def ensure(user_db: Path) -> None:
    """Make sure the person's database has its registry. Cheap once it has: one look."""
    with closing(sqlite3.connect(user_db, isolation_level=None, timeout=30)) as db:
        if _has_registry(db):
            return
        db.execute("BEGIN IMMEDIATE")
        try:
            if not _has_registry(db):  # another process may have done it while this one waited
                _first_start(db, Path(user_db))
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise


def _row_to_map(user_db: Path, row) -> Map:
    id_, name, origin, enabled, position, receiving, created, file = row
    path = default_map_path() if file is None else Path(file) if Path(file).is_absolute() else maps_folder(user_db) / file
    return Map(id_, name, origin, bool(enabled), position, bool(receiving), created, path)


def list_maps(user_db: Path) -> list[Map]:
    """Every map, top layer first, the default map last."""
    query = "SELECT id, name, origin, enabled, position, receiving, created, file FROM maps ORDER BY position DESC"
    for _ in range(2):  # the second time, the registry has just been made
        with closing(sqlite3.connect(user_db)) as db:
            try:
                return [_row_to_map(user_db, row) for row in db.execute(query).fetchall()]
            except sqlite3.OperationalError:
                pass  # no registry yet: this is the first time this version opens the database
        ensure(user_db)
    raise RuntimeError("the registry of maps could not be made")


def layers(user_db: Path) -> list[Map]:
    """The enabled maps, top layer first: the order in which a step is looked up."""
    return [m for m in list_maps(user_db) if m.enabled]


def receiving_map(user_db: Path) -> Map:
    """The map that gets what is taught. NoReceivingMap, with the way to make one, when there is none to use."""
    found = next((m for m in list_maps(user_db) if m.receiving), None)
    if found is None:
        raise NoReceivingMap(NO_RECEIVING_MAP)
    if not found.enabled:
        raise NoReceivingMap(f"The map '{found.name}' receives lessons but is switched off. Switch it on in Knowledge, "
                             "or choose another map to receive them. Then teach again.")
    return found


def holders(user_db: Path, app: str, name: str, enabled_only: bool = True) -> list[Map]:
    """The maps that hold a step on a technology, top layer first."""
    found = []
    for m in (layers(user_db) if enabled_only else list_maps(user_db)):
        db = read_only(m.path)
        if db is None:
            continue
        with closing(db):
            try:
                if db.execute("SELECT 1 FROM steps WHERE app = ? AND name = ?", (app, name)).fetchone():
                    found.append(m)
            except sqlite3.OperationalError:  # a file that has no steps table holds none
                continue
    return found


OFF_MAP_CODE = "step_in_off_map"  # the stop code, followed by ":" and the map's name, of a step only a switched-off map holds


def switched_off_holder(user_db: Path, app: str, name: str) -> Map | None:
    """The map to switch on for a step no enabled map holds, or None when no map at all holds it."""
    return next(iter(holders(user_db, app, name, enabled_only=False)), None)


def create_map(user_db: Path, name: str, origin: str = MINE) -> Map:
    """A new empty map above all others. It receives lessons when it is the person's own and none does yet."""
    ensure(user_db)
    new = uuid.uuid4().hex
    file = f"{new}.db"
    _new_map_file(maps_folder(user_db) / file)
    return _register(user_db, new, name, origin, file)


def register_file(user_db: Path, path: Path, name: str, origin: str = IMPORTED) -> Map:
    """Put an existing map file, wherever it is, on top of the stack."""
    ensure(user_db)
    return _register(user_db, uuid.uuid4().hex, name, origin, str(Path(path).resolve()))


def _register(user_db: Path, new: str, name: str, origin: str, file: str) -> Map:
    with closing(sqlite3.connect(user_db, isolation_level=None, timeout=30)) as db:
        db.execute("BEGIN IMMEDIATE")
        top = db.execute("SELECT MAX(position) FROM maps").fetchone()[0]
        none_receives = db.execute("SELECT 1 FROM maps WHERE receiving = 1").fetchone() is None
        db.execute("INSERT INTO maps VALUES (?, ?, ?, 1, ?, ?, ?, ?)",
                   (new, name, origin, top + 1, int(origin == MINE and none_receives), _now(), file))
        db.execute("COMMIT")
    return next(m for m in list_maps(user_db) if m.id == new)


def set_enabled(user_db: Path, map_id: str, enabled: bool) -> None:
    ensure(user_db)
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute("UPDATE maps SET enabled = ? WHERE id = ?", (int(enabled), map_id))


def set_receiving(user_db: Path, map_id: str) -> None:
    """Make this the one map lessons are saved into. Never the default map."""
    found = next((m for m in list_maps(user_db) if m.id == map_id), None)
    if found is None:
        raise ValueError("no such map")
    if found.origin == DEFAULT:
        raise ValueError("the default map cannot receive lessons: it stays as it shipped")
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute("UPDATE maps SET receiving = (id = ?)", (map_id,))


# What a map calls a program on screen, as a person knows it: data of the map, keyed by the plain app name. Optional.
DISPLAY = "CREATE TABLE IF NOT EXISTS app_display (app TEXT PRIMARY KEY, name TEXT NOT NULL)"


def set_display_name(path: Path, app: str, name: str) -> None:
    """Give a technology a plain name in a map file (a script or a test: the default map is read-only for the app itself)."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(DISPLAY)
        db.execute("INSERT OR REPLACE INTO app_display VALUES (?, ?)", (plain_app(app), name))


def file_display_names(path: Path) -> dict[str, str]:
    """The display names one map file holds (none when it has no such table)."""
    db = read_only(path)
    if db is None:
        return {}
    with closing(db):
        try:
            return dict(db.execute("SELECT app, name FROM app_display").fetchall())
        except sqlite3.OperationalError:
            return {}


def display_names(user_db: Path) -> dict[str, str]:
    """Plain app name -> display name over the enabled maps; the higher layer wins."""
    found: dict[str, str] = {}
    for m in reversed(layers(user_db)):
        found.update(file_display_names(m.path))
    return found


def writable_files(user_db: Path) -> list[Path]:
    """The files of the person's maps (not the default one) that exist: where a change to every copy of a step goes."""
    return [m.path for m in list_maps(user_db) if m.origin != DEFAULT and m.path.exists()]


MAX_NAME = 60


def step_count(m: Map) -> int:
    """How many steps a map holds: a step is one name, however many technologies it is learned for."""
    db = read_only(m.path)
    if db is None:
        return 0
    with closing(db):
        try:
            return db.execute("SELECT COUNT(DISTINCT name) FROM steps").fetchone()[0]
        except sqlite3.OperationalError:
            return 0


def _free_name(user_db: Path, wanted: str, fallback: str) -> str:
    """The name a person typed, checked: not too long and not in use. Blank gets `fallback`, numbered when in use."""
    taken = {m.name.casefold() for m in list_maps(user_db)}
    name = " ".join((wanted or "").split())
    if len(name) > MAX_NAME:
        raise ValueError(f"That name is too long: use {MAX_NAME} letters or fewer.")
    if name:
        if name.casefold() in taken:
            raise ValueError(f"You already have a map called '{name}'. Choose another name.")
        return name
    n, name = 1, fallback
    while name.casefold() in taken:
        n += 1
        name = f"{fallback} {n}"
    return name


def find_map(user_db: Path, which: str) -> Map | None:
    """The map whose id is `which` or whose name is, ignoring capitals; None when there is none."""
    return next((m for m in list_maps(user_db) if which == m.id or which.casefold() == m.name.casefold()), None)


def named_map(user_db: Path, map_id: str) -> Map:
    """The map with this identifier. KeyError when there is none."""
    found = next((m for m in list_maps(user_db) if m.id == map_id), None)
    if found is None:
        raise KeyError(map_id)
    return found


def create_named_map(user_db: Path, name: str) -> Map:
    """A new empty map of the person's, named as they typed it (checked) or numbered when they typed nothing."""
    return create_map(user_db, _free_name(user_db, name, "New map"))


def copy_map(user_db: Path, map_id: str, name: str = "") -> Map:
    """A new map of the person's, on top, holding what the source holds; it becomes the one that receives lessons.
    The source is only read, so the default map can be copied."""
    source = named_map(user_db, map_id)
    made = create_map(user_db, _free_name(user_db, name, f"{source.name} copy"))
    origin = read_only(source.path)
    if origin is not None:
        with closing(origin), closing(sqlite3.connect(made.path)) as target:
            origin.backup(target)
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute(BORROWED)
        if source.origin == MINE:  # a copy of my own map inherits only what my map itself borrowed
            db.execute("INSERT INTO map_borrowed SELECT ?, app, name FROM map_borrowed WHERE map_id = ?", (made.id, source.id))
        else:
            with closing(sqlite3.connect(made.path)) as copied:
                keys = [(made.id, *row) for row in copied.execute("SELECT app, name FROM steps")] if _has_steps(copied) else []
            db.executemany("INSERT INTO map_borrowed VALUES (?, ?, ?)", keys)
    set_receiving(user_db, made.id)
    return named_map(user_db, made.id)


def _has_steps(db: sqlite3.Connection) -> bool:
    return db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'steps'").fetchone() is not None


def borrowed_steps(db: sqlite3.Connection) -> set[tuple[str, str, str]]:
    """(map id, technology, step name) of the steps that hold content learned elsewhere inside a map of the person's."""
    db.execute(BORROWED)
    return set(db.execute("SELECT map_id, app, name FROM map_borrowed"))


def taught_here(user_db: Path, map_id: str, app: str, name: str) -> None:
    """A step taught into a map is the person's own content from now on, whatever the map was copied from."""
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute(BORROWED)
        db.execute("DELETE FROM map_borrowed WHERE map_id = ? AND app = ? AND name = ?", (map_id, app, name))


def move_map(user_db: Path, map_id: str, direction: str) -> None:
    """Swap a map of the person's with its neighbour in the stack. The default map stays at the bottom."""
    if direction not in ("up", "down"):
        raise ValueError("Move a map up or down.")
    found = named_map(user_db, map_id)
    if found.origin == DEFAULT:
        raise ValueError("The default map always stays at the bottom: your maps win over it.")
    ours = [m for m in list_maps(user_db) if m.origin != DEFAULT]  # top layer first
    at = ours.index(found)
    other = at - 1 if direction == "up" else at + 1
    if not 0 <= other < len(ours):
        raise ValueError(f"'{found.name}' is already the {'top' if direction == 'up' else 'lowest'} of your maps.")
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute("UPDATE maps SET position = CASE id WHEN ? THEN ? WHEN ? THEN ? END WHERE id IN (?, ?)",
                   (found.id, ours[other].position, ours[other].id, found.position, found.id, ours[other].id))


def unused_name(user_db: Path, wanted: str, fallback: str) -> str:
    """A name for a map that arrives from outside (an import or an undo): as given when free, else numbered. Never raises."""
    taken = {m.name.casefold() for m in list_maps(user_db)}
    base = " ".join((wanted or "").split())[:MAX_NAME] or fallback
    name, n = base, 1
    while name.casefold() in taken:
        n += 1
        suffix = f" {n}"
        name = base[:MAX_NAME - len(suffix)] + suffix
    return name


# A deleted map waits here, whole (its file stays where it is), until it is undone: the registry row as it was.
# ponytail: kept for good like deleted flows, and its file stays on disk; purge by age if either grows.
TRASH = ("CREATE TABLE IF NOT EXISTS map_trash (id TEXT PRIMARY KEY, name TEXT NOT NULL, origin TEXT NOT NULL, enabled INTEGER NOT NULL, "
         "position INTEGER NOT NULL, receiving INTEGER NOT NULL, created TEXT NOT NULL, file TEXT, "
         "deleted_at TEXT NOT NULL, successor TEXT)")
TRASHED = "id, name, origin, enabled, position, receiving, created, file"


def _trash(db: sqlite3.Connection) -> None:
    db.execute(TRASH)
    if "successor" not in {row[1] for row in db.execute("PRAGMA table_info(map_trash)")}:  # a trash made before this column
        db.execute("ALTER TABLE map_trash ADD COLUMN successor TEXT")


def delete_map(user_db: Path, map_id: str) -> None:
    """Take a map of the person's (made, copied or imported) out of use and keep it for `restore_map`. KeyError when there is
    no such map. When it received lessons, the top of the person's other maps that is on receives them, or none does."""
    found = named_map(user_db, map_id)
    if found.origin == DEFAULT:
        raise ValueError("The default map cannot be deleted: it ships with Mutehand. You can switch it off.")
    with closing(sqlite3.connect(user_db, isolation_level=None, timeout=30)) as db:
        db.execute("BEGIN IMMEDIATE")
        _trash(db)
        db.execute(f"INSERT OR REPLACE INTO map_trash ({TRASHED}, deleted_at) SELECT {TRASHED}, ? FROM maps WHERE id = ?", (_now(), map_id))
        db.execute("DELETE FROM maps WHERE id = ?", (map_id,))
        if found.receiving:
            db.execute("UPDATE maps SET receiving = 1 WHERE id = (SELECT id FROM maps WHERE origin = ? AND enabled = 1 "
                       "ORDER BY position DESC LIMIT 1)", (MINE,))
            # the registry remembers who took over by itself: an undo gives lessons back only while that one still has them
            db.execute("UPDATE map_trash SET successor = (SELECT id FROM maps WHERE receiving = 1) WHERE id = ?", (map_id,))
        db.execute("COMMIT")


def restore_map(user_db: Path, map_id: str) -> Map:
    """Undo `delete_map`: the map comes back in its place with its switch. It receives lessons again only when no other map
    does, or when the one that took over by itself still does. A name taken meanwhile is numbered.
    KeyError when nothing was deleted under that identifier."""
    ensure(user_db)
    with closing(sqlite3.connect(user_db, isolation_level=None, timeout=30)) as db:
        db.execute("BEGIN IMMEDIATE")
        _trash(db)
        row = db.execute(f"SELECT {TRASHED} FROM map_trash WHERE id = ?", (map_id,)).fetchone()
        successor = db.execute("SELECT successor FROM map_trash WHERE id = ?", (map_id,)).fetchone()[0] if row else None
        if row is None:
            db.execute("ROLLBACK")
            raise KeyError(map_id)
        id_, name, origin, enabled, position, receiving, created, file = row
        name = unused_name(user_db, name, name)
        if db.execute("SELECT 1 FROM maps WHERE position = ?", (position,)).fetchone():
            db.execute("UPDATE maps SET position = position + 1 WHERE position >= ?", (position,))
        current = db.execute("SELECT id FROM maps WHERE receiving = 1").fetchone()
        gets_lessons = bool(receiving) and (current is None or current[0] == successor)
        if gets_lessons:
            db.execute("UPDATE maps SET receiving = 0")
        db.execute("INSERT INTO maps VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                   (id_, name, origin, enabled, position, int(gets_lessons), created, file))
        db.execute("DELETE FROM map_trash WHERE id = ?", (map_id,))
        db.execute("COMMIT")
    return named_map(user_db, map_id)


def recently_deleted(user_db: Path, now: datetime | None = None) -> list[dict]:
    """The maps deleted within the undo window (the one deleted flows have), newest first: {id, name, steps}. What was
    deleted earlier stays restorable but is no longer offered."""
    from workflow_factory.flows import UNDO_WINDOW

    ensure(user_db)
    since = ((now or datetime.now(UTC)) - UNDO_WINDOW).isoformat(timespec="seconds")
    with closing(sqlite3.connect(user_db)) as db:
        _trash(db)
        rows = db.execute(f"SELECT {TRASHED} FROM map_trash WHERE deleted_at >= ? ORDER BY deleted_at DESC, rowid DESC",
                          (since,)).fetchall()
    return [{"id": row[0], "name": row[1], "steps": step_count(_row_to_map(user_db, row))} for row in rows]
