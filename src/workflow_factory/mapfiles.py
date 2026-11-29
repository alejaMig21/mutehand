"""A knowledge map as one portable file (ticket 05 of the knowledge maps).

The file holds the map's name, a format version, its steps (locators, template images and drag destinations included) and
their tags. It never holds a flow, a consent, a doubt, history or a counter: those are the person's, and a secret travels as
the reference the step already holds, never as a value. Steps of a private technology are left out, since nothing read from
its screen may leave. An import always makes a new map, checks the whole file first, and creates nothing when it refuses.
"""

import json
import re
import sqlite3
import uuid
from contextlib import closing
from dataclasses import replace

from workflow_factory.desktop import plain_app
from workflow_factory.maps import (
    IMPORTED,
    Map,
    _new_map_file,
    _register,
    ensure,
    file_display_names,
    maps_folder,
    named_map,
    read_only,
    set_display_name,
    unused_name,
)
from workflow_factory.steps import COLUMNS, Origin, Status, Step, _row_to_step, _select, step_from_dict, step_to_dict, write_step

KIND = "mutehand-map"
FORMAT_VERSION = 1
MAX_MAP_BYTES = 16 * 1024 * 1024  # a map holds locators and a few small images: this is far above any real one
NOT_A_MAP = "This file is not a Mutehand map."
DAMAGED = "This map file is damaged, so nothing was imported."


class MapFileError(ValueError):
    """The file cannot become a map; the message says why in plain words."""


class MapTooLarge(MapFileError):
    """The file is over the cap."""


def too_large() -> MapTooLarge:
    return MapTooLarge(f"This file is too large to be a map: the limit is {MAX_MAP_BYTES // (1024 * 1024)} MB.")


def file_name(name: str) -> str:
    """The name a browser saves an exported map under: the map's name made safe, and what kind of file it is."""
    return f"{re.sub('[^A-Za-z0-9]+', '-', name).strip('-').lower()[:40] or 'map'}.mutehand-map.json"


def map_steps(m: Map) -> list[Step]:
    """Every step a map file holds, one per technology and name."""
    db = read_only(m.path)
    if db is None:
        return []
    with closing(db):
        return [_row_to_step(row) for row in _select(db, f"SELECT {COLUMNS} FROM steps ORDER BY name, app")]


def _map_tags(m: Map) -> dict[str, list[str]]:
    db = read_only(m.path)
    if db is None:
        return {}
    found: dict[str, set[str]] = {}
    with closing(db):
        for name, tag in _select(db, "SELECT name, tag FROM step_tags"):
            found.setdefault(name, set()).add(tag)
    return {name: sorted(tags) for name, tags in found.items()}


def export_map(user_db, map_id: str) -> tuple[dict, int]:
    """The file for a map, and how many steps were left out because their technology is private. KeyError for no such map."""
    from workflow_factory.tutor import private_apps

    found = named_map(user_db, map_id)
    private = private_apps(user_db)
    steps = map_steps(found)
    shown = [s for s in steps if plain_app(s.app) not in private]
    names = {s.name for s in shown}
    portable = [replace(s, origin=Origin.LOCAL, status=Status.SUSPECT, factory_successes=0, factory_failures=0) for s in shown]
    tags = {name: tags for name, tags in _map_tags(found).items() if name in names}
    used = {plain_app(s.app) for s in shown}
    display = {app: name for app, name in file_display_names(found.path).items() if app in used}
    return ({"kind": KIND, "version": FORMAT_VERSION, "name": found.name, "steps": [step_to_dict(s) for s in portable], "tags": tags,
             **({"display_names": display} if display else {})}, len(steps) - len(shown))


def _refuse_constant(text: str):
    raise ValueError(text)


def _parse(text: str) -> tuple[str, list[Step], dict[str, set[str]], dict[str, str]]:
    """Everything is checked before anything is written. MapFileError says why a file is refused."""
    if len(text.encode("utf-8", "surrogatepass")) > MAX_MAP_BYTES:
        raise too_large()
    try:
        data = json.loads(text, parse_constant=_refuse_constant)
    except (ValueError, RecursionError):
        raise MapFileError(DAMAGED if KIND in text else NOT_A_MAP) from None
    if not isinstance(data, dict) or data.get("kind") != KIND:
        raise MapFileError(NOT_A_MAP)
    version = data.get("version")
    if isinstance(version, int) and not isinstance(version, bool) and version > FORMAT_VERSION:
        raise MapFileError("This map was made by a newer version of Mutehand. Update Mutehand, then import it again.")
    if version != FORMAT_VERSION or not isinstance(data.get("name"), str):
        raise MapFileError(DAMAGED)
    try:
        items, tags = data["steps"], data.get("tags", {})
        if not isinstance(items, list) or not isinstance(tags, dict):
            raise ValueError("steps and tags have the wrong shape")
        steps = []
        for item in items:
            step = step_from_dict(item)
            texts = (step.app, step.version, step.name, step.locator.role, step.locator.name)
            if not all(isinstance(t, str) for t in texts) or not step.app or not step.name:
                raise ValueError("a step has no name or program")
            # a file cannot vouch for itself: what it says about counters and trust is not kept
            steps.append(replace(step, origin=Origin.LOCAL, status=Status.SUSPECT, factory_successes=0, factory_failures=0))
        names = {s.name for s in steps}
        kept = {}
        for name, labels in tags.items():
            if not isinstance(labels, list) or not all(isinstance(label, str) for label in labels):
                raise ValueError("tags have the wrong shape")
            if name in names:
                kept[name] = {label.strip().casefold() for label in labels} - {""}
        shown = data.get("display_names", {})
        if not isinstance(shown, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in shown.items()):
            raise ValueError("display names have the wrong shape")
        display = {plain_app(app): " ".join(name.split())[:60] for app, name in shown.items() if app and name.strip()}
    except Exception:  # noqa: BLE001 - whatever is wrong inside a file from elsewhere is a damaged file, never a crash
        raise MapFileError(DAMAGED) from None
    return data["name"], steps, kept, display


def import_map(user_db, text: str) -> Map:
    """Make a new imported map from the text of a file, on top of the stack. Nothing existing is touched or merged, and a
    refused file creates nothing."""
    name, steps, tags, display = _parse(text)
    ensure(user_db)
    new = uuid.uuid4().hex
    path = maps_folder(user_db) / f"{new}.db"
    try:
        _new_map_file(path)
        for step in steps:
            write_step(path, step)
        for app, shown in display.items():
            set_display_name(path, app, shown)
        with closing(sqlite3.connect(path)) as db, db:
            db.executemany("INSERT OR IGNORE INTO step_tags VALUES (?, ?)", [(n, t) for n, labels in tags.items() for t in labels])
        return _register(user_db, new, unused_name(user_db, name, "Imported map"), IMPORTED, path.name)
    except BaseException:
        path.unlink(missing_ok=True)
        raise
