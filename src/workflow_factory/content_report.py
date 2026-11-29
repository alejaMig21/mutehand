"""What a knowledge map contains, and the approval of the map that ships inside the package (ADR 0008).

`map_report` lists everything a map holds: programs and versions, step names and tags, the size of every stored image, the
count of secret references and every stored free-text field. For a private technology it only counts: nothing read from
its screen (control names, values, images) is in the report. The default map ships with an approval file next to it
that holds the fingerprint of the approved content (every stored byte of every step and tag, not the printed
report) and the names of the text fields the maintainer approved; the check fails when the map's content differs, holds a secret reference,
or holds a text field nobody approved.

    uv run python -m workflow_factory.content_report check-default-map
    uv run python -m workflow_factory.content_report approve-default-map [--text-fields precondition control_name]
"""

import hashlib
import json
import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from pathlib import Path

from workflow_factory.desktop import plain_app
from workflow_factory.maps import default_map_path, file_display_names, read_only
from workflow_factory.steps import _load_endpoint, _load_template, _select

# the stored fields that hold free text; a control name is text a program showed, so it counts too
TEXT_FIELDS = ("precondition", "effect", "control_name", "automation_id")


def _locator_names(node):
    """Every control name inside the JSON of a derived point, a template or a drag destination."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "name" and isinstance(value, str):
                yield value
            else:
                yield from _locator_names(value)


def _texts(row: dict) -> list[tuple[str, str]]:
    found = [(field, row[field]) for field in TEXT_FIELDS if row[field]]
    # the names of the controls a step anchors to or drags onto are screen text as well
    for column in ("derived", "template", "drag_to"):
        found += [("control_name", n) for n in _locator_names(json.loads(row[column])) if n] if row[column] else []
    return found


def _images(row: dict) -> list[tuple[str, int, int]]:
    from workflow_factory.steps import _unpack

    found = []
    if row["capture"]:
        found.append(("capture", _unpack(row["capture"])))
    if row["template"]:
        found.append(("template", _load_template(row["template"]).pixels))
    if row["drag_to"]:
        destination = _load_endpoint(row["drag_to"])
        if destination.template:
            found.append(("drag_template", destination.template.pixels))
    return [(kind, int(pixels.shape[1]), int(pixels.shape[0])) for kind, pixels in found]


def map_report(path: Path, private: frozenset[str] = frozenset(), name: str = "") -> dict:
    """The content report of a map file. `private` names the technologies whose screen content is never listed."""
    db = read_only(path)
    rows, tags = [], {}
    if db is not None:
        with closing(db):
            db.row_factory = sqlite3.Row
            rows = [dict(r) for r in _select(db, "SELECT * FROM steps")]
            for step_name, tag in _select(db, "SELECT name, tag FROM step_tags"):
                tags.setdefault(step_name, set()).add(tag)
    technologies: dict[str, dict] = {}
    names: dict[str, set[str]] = {}
    hidden_only: set[str] = set()
    images, texts, keys, text_fields = [], [], [], set()
    counted = {"images": 0, "texts": 0}
    for row in sorted(rows, key=lambda r: (r["app"], r["name"])):
        technology, is_private = row["app"], plain_app(row["app"]) in private
        entry = technologies.setdefault(technology, {"technology": technology, "steps": 0, **(
            {"private": True} if is_private else {"versions": set()})})
        entry["steps"] += 1
        step_texts, step_images = _texts(row), _images(row)
        text_fields |= {field for field, _ in step_texts}
        if is_private:
            counted["images"] += len(step_images)
            counted["texts"] += len(step_texts)
            hidden_only.add(row["name"])
            continue
        entry["versions"].add(row["version"])
        if row.get("key"):  # a name from a fixed list, not text a program showed; a file older than the key has none
            keys.append({"step": row["name"], "technology": technology, "key": row["key"]})
        names.setdefault(row["name"], set()).add(technology)
        images += [{"step": row["name"], "technology": technology, "kind": kind, "width": w, "height": h}
                   for kind, w, h in step_images]
        texts += [{"step": row["name"], "technology": technology, "field": field, "value": value}
                  for field, value in step_texts]
    display = file_display_names(path)
    return {
        "map": name,
        "display_names": display,  # what a screen calls each program: free text of the map, so it is approved like the rest
        "technologies": [{**e, **({"versions": sorted(e["versions"])} if "versions" in e else {})}
                         for e in technologies.values()],
        "steps": [{"name": n, "tags": sorted(tags.get(n, ())), "technologies": sorted(t)} for n, t in sorted(names.items())],
        "private_steps": len(hidden_only - names.keys()),
        "images": images,
        "keys": keys,
        "texts": texts,
        "private": counted,
        "text_fields": sorted(text_fields | ({"display_name"} if display else set())),
        "secret_refs": sum(1 for row in rows if row["secret_ref"]),
    }


def describe(user_db: Path, which: str) -> dict:
    """The report of one of the person's maps, found by its name or id. A private technology is only counted."""
    from workflow_factory.maps import find_map, list_maps
    from workflow_factory.tutor import private_apps

    found = find_map(user_db, which)
    if found is None:
        raise ValueError(f"no map called {which!r}; the maps are: {', '.join(m.name for m in list_maps(user_db))}")
    return map_report(found.path, private_apps(user_db), found.name)


# the tables of a map file the report knows how to print; any other table is content nobody can read in the report
PRINTED_TABLES = ("steps", "step_tags", "app_display")


def _user_tables(db: sqlite3.Connection) -> list[tuple[str, str]]:
    """[(name, schema text)] of every table the file holds, sorted; SQLite's own bookkeeping tables are not content."""
    return sorted(db.execute("SELECT name, sql FROM sqlite_master WHERE type = 'table' AND substr(name, 1, 7) != 'sqlite_'"))


def unprinted_tables(path: Path) -> list[str]:
    """The tables of the map file that `map_report` does not print."""
    db = read_only(path)
    if db is None:
        return []
    with closing(db):
        return [name for name, _ in _user_tables(db) if name not in PRINTED_TABLES]


def fingerprint(path: Path) -> str:
    """A stable hash of everything a map file stores: the name and schema of every table and every row of it, image bytes
    included, rows in canonical order. The same content gives the same text whatever the row order, the row ids, the file
    layout or the map's name. The printed report is for reading; this is what the approval binds to."""
    db = read_only(path)
    content = {}
    if db is not None:
        with closing(db):
            for name, schema in _user_tables(db):
                rows = [json.dumps([v.hex() if isinstance(v, bytes) else v for v in row], separators=(",", ":"), ensure_ascii=True)
                        for row in db.execute(f'SELECT * FROM "{name}"')]
                content[name] = {"schema": schema, "rows": sorted(rows)}
    canonical = json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode()).hexdigest()


def approval_path(map_path: Path | None = None) -> Path:
    """The approval file sits next to the map it approves."""
    path = Path(map_path) if map_path else default_map_path()
    return path.with_name(f"{path.stem}.approval.json")


def _shipped_report(map_path: Path) -> dict:
    from workflow_factory.tutor import DEFAULT_PRIVATE_APPS

    return map_report(map_path, DEFAULT_PRIVATE_APPS)


def approve(map_path: Path | None = None, text_fields: Sequence[str] = ()) -> Path:
    """Write the approval for the map as it is now. Only the text fields named here are approved: the maintainer has read
    the report and accepts exactly those."""
    path = Path(map_path) if map_path else default_map_path()
    target = approval_path(path)
    target.write_text(json.dumps({"fingerprint": fingerprint(path), "text_fields": sorted(text_fields)}, indent=2) + "\n",
                      encoding="utf-8")
    return target


def check_default_map(map_path: Path | None = None) -> list[str]:
    """What is wrong with the shipped map; an empty list means it may ship."""
    path = Path(map_path) if map_path else default_map_path()
    report = _shipped_report(path)
    problems = []
    if report["secret_refs"]:
        problems.append(f"the map holds {report['secret_refs']} secret reference(s): a shipped map never does")
    try:
        approval = json.loads(approval_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [*problems, f"there is no readable approval file ({approval_path(path).name}): approve the report first"]
    if hidden := unprinted_tables(path):
        problems.append(f"the map holds tables the report does not print: {', '.join(hidden)}: nothing may ship hidden")
    unapproved = sorted(set(report["text_fields"]) - set(approval.get("text_fields", [])))
    if unapproved:
        problems.append(f"the map holds text fields nobody approved: {', '.join(unapproved)}")
    if approval.get("fingerprint") != fingerprint(path):
        problems.append("the map's content differs from the approved content: read the report again and approve it")
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["check-default-map"]:
        problems = check_default_map()
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1 if problems else 0
    if argv[:1] == ["approve-default-map"]:
        fields = argv[2:] if argv[1:2] == ["--text-fields"] else []
        print(f"approved: {approve(text_fields=fields)}")
        return 0
    print("usage: content_report check-default-map | approve-default-map [--text-fields FIELD ...]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
