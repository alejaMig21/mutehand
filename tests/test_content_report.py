"""The content report of a map and the approval of the map that ships (ADR 0008, spec stories 52 to 54 and 57)."""

import asyncio
import json
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from mcp.client import Client

from workflow_factory.content_report import approval_path, approve, check_default_map, fingerprint, main, map_report
from workflow_factory.mcp_server import build_server
from workflow_factory.steps import TAGS_SCHEMA, Locator, Sensitivity, Template, write_step
from workflow_factory.tutor import DEFAULT_PRIVATE_APPS

from fake_desktop import step

ROOT = Path(__file__).resolve().parent.parent


def picture(height, width):
    return np.random.default_rng(1).integers(0, 255, (height, width, 3), dtype=np.uint8)


def with_template(single, height, width):
    return replace(single, template=Template(anchor=Locator("pane", "Canvas"), pixels=picture(height, width)))


def ask(server, tool, arguments=None):
    async def go():
        async with Client(server) as client:
            result = await client.call_tool(tool, arguments or {})
            return result.structured_content if result.structured_content is not None else json.loads(result.content[0].text)
    return asyncio.run(go())


def shipped(tmp_path, monkeypatch, *steps):
    """A stand-in for the map that ships: the default map of this test."""
    path = tmp_path / "default_map.db"
    for each in steps:
        write_step(path, each)
    monkeypatch.setenv("WORKFLOW_FACTORY_DEFAULT_MAP", str(path))
    return path


# --- the report ---------------------------------------------------------------------------------------

def test_the_report_lists_programs_versions_steps_tags_image_sizes_secrets_and_text(tmp_path):
    path = tmp_path / "m.db"
    write_step(path, with_template(step("save", "Save", app="excel.exe", version="16.0", precondition="a workbook is open"), 12, 20))
    write_step(path, step("save", "Save as", app="word.exe", version="16.1"))
    write_step(path, step("sign-in", "Password", app="notes.exe", version="2", action="type_secret",
                          sensitive=Sensitivity.PASSWORD_FIELD, secret_ref="cred:notes"))
    write_step(path, step("fresh", "Fresh", app="word.exe", version="16.1"))
    add_tags_to(path, "save", "file")  # tags live in the map file next to the steps

    report = map_report(path)

    assert [(t["technology"], t["versions"], t["steps"]) for t in report["technologies"]] == [
        ("excel.exe", ["16.0"], 1), ("notes.exe", ["2"], 1), ("word.exe", ["16.1"], 2)]
    assert {s["name"]: (s["tags"], s["technologies"]) for s in report["steps"]} == {
        "save": (["file"], ["excel.exe", "word.exe"]), "sign-in": ([], ["notes.exe"]), "fresh": ([], ["word.exe"])}
    assert report["images"] == [{"step": "save", "technology": "excel.exe", "kind": "template", "width": 20, "height": 12}]
    assert report["secret_refs"] == 1
    assert {(t["step"], t["field"], t["value"]) for t in report["texts"]} >= {("save", "precondition", "a workbook is open"),
                                                                                  ("save", "control_name", "Save")}
    assert "text_fields" in report and "precondition" in report["text_fields"]


def test_the_report_of_a_private_technology_counts_and_never_shows_what_was_read_from_its_screen(tmp_path):
    path = tmp_path / "m.db"
    write_step(path, with_template(step("open-chat", "Chat with Maria", app="telegram.exe", version="5",
                                        precondition="Maria's number is 555 0100", effect="Maria is shown"), 8, 9))
    write_step(path, step("save", "Save", app="excel.exe"))

    report = map_report(path, DEFAULT_PRIVATE_APPS)
    text = json.dumps(report)

    assert "Maria" not in text and "555" not in text and "Chat with" not in text
    assert {"technology": "telegram.exe", "private": True, "steps": 1} in report["technologies"]
    assert [s["name"] for s in report["steps"]] == ["save"] and report["private_steps"] == 1  # counted, not named
    assert report["images"] == [] and report["private"] == {"images": 1, "texts": 4}  # three fields and the anchor of the template
    assert {"precondition", "effect", "control_name"} <= set(report["text_fields"])  # field names only, never values


def test_the_fingerprint_is_stable_and_changes_with_a_tag(tmp_path):
    path = tmp_path / "m.db"
    write_step(path, step("save", "Save", app="excel.exe"))
    first = fingerprint(path)

    assert fingerprint(path) == first
    add_tags_to(path, "save", "file")
    assert fingerprint(path) != first


def add_tags_to(path, name, tag):
    with sqlite3.connect(path) as db:
        db.execute(TAGS_SCHEMA)
        db.execute("INSERT INTO step_tags VALUES (?, ?)", (name, tag))


# --- the approval covers the content, not the report ------------------------------------------------------

def two_steps():
    return [with_template(step("save", "Save", app="excel.exe"), 12, 20), step("open", "Open", app="word.exe")]


def test_the_fingerprint_follows_the_content_whatever_the_row_order_the_file_layout_or_the_name(tmp_path):
    first, second = tmp_path / "a.db", tmp_path / "other-name.db"
    for each in two_steps():
        write_step(first, each)
    add_tags_to(first, "save", "file")
    add_tags_to(first, "save", "mouse")
    for each in reversed(two_steps()):  # another row order, and the file is made by another run
        write_step(second, each)
    add_tags_to(second, "save", "mouse")
    add_tags_to(second, "save", "file")
    with sqlite3.connect(second) as db:
        db.execute("VACUUM")

    assert fingerprint(first) == fingerprint(second)


def test_an_image_swapped_for_another_of_the_same_size_is_not_the_approved_content(tmp_path, monkeypatch):
    path = shipped(tmp_path, monkeypatch, with_template(step("save", "Save", app="excel.exe"), 12, 20))
    approve(text_fields=("control_name",))
    assert check_default_map() == []
    report = map_report(path)

    swapped = replace(step("save", "Save", app="excel.exe"),
                      template=Template(anchor=Locator("pane", "Canvas"), pixels=picture(12, 20) ^ 1))  # one pixel byte differs
    write_step(path, swapped)

    assert map_report(path)["images"] == report["images"]  # the printed report cannot tell them apart
    assert any("differs" in problem for problem in check_default_map())


def test_a_capture_swapped_for_another_of_the_same_size_is_not_the_approved_content(tmp_path, monkeypatch):
    path = shipped(tmp_path, monkeypatch, replace(step("save", "Save", app="excel.exe"), capture=picture(6, 6)))
    approve(text_fields=("control_name",))

    write_step(path, replace(step("save", "Save", app="excel.exe"), capture=picture(6, 6) ^ 1))

    assert any("differs" in problem for problem in check_default_map())


def test_a_changed_control_role_is_not_the_approved_content(tmp_path, monkeypatch):
    path = shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe"))
    approve(text_fields=("control_name",))
    assert check_default_map() == []

    with sqlite3.connect(path) as db:
        db.execute("UPDATE steps SET role = 'menuitem'")

    assert any("differs" in problem for problem in check_default_map())


def test_a_private_technologys_stored_content_is_part_of_the_fingerprint_though_the_report_hides_it(tmp_path, monkeypatch):
    path = shipped(tmp_path, monkeypatch, step("open-chat", "Chat", app="telegram.exe"))
    approve(text_fields=("control_name",))

    with sqlite3.connect(path) as db:
        db.execute("UPDATE steps SET role = 'pane'")

    assert any("differs" in problem for problem in check_default_map())


# --- the report through the tutor tools ---------------------------------------------------------------

def test_describe_map_answers_the_report_of_a_map_by_name_and_hides_a_private_technology(tmp_path, monkeypatch):
    shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe"))
    user_db = tmp_path / "user.db"
    server = build_server(user_db, lambda app: None)

    from workflow_factory.maps import list_maps
    from workflow_factory.steps import save_step
    save_step(user_db, step("open-chat", "Chat with Maria", app="telegram.exe"))
    save_step(user_db, step("paint-it", "Brush", app="paint.exe"))
    mine = next(m for m in list_maps(user_db) if m.origin == "mine")

    answer = ask(server, "describe_map", {"map": mine.name})

    assert answer["map"] == mine.name and [s["name"] for s in answer["steps"]] == ["paint-it"]
    assert answer["private_steps"] == 1 and "Maria" not in json.dumps(answer)
    default = ask(server, "describe_map", {"map": "default"})
    assert default["map"] == "Default knowledge" and [s["name"] for s in default["steps"]] == ["save"]


def test_describe_map_refuses_a_map_that_does_not_exist_and_says_which_exist(tmp_path, monkeypatch):
    shipped(tmp_path, monkeypatch)
    server = build_server(tmp_path / "user.db", lambda app: None)

    async def go():
        async with Client(server) as client:
            return await client.call_tool("describe_map", {"map": "nothing"})

    result = asyncio.run(go())

    assert result.is_error and "Default knowledge" in result.content[0].text


# --- the approval of the map that ships ----------------------------------------------------------------

def test_an_empty_default_map_with_its_approval_passes_the_check(tmp_path, monkeypatch):
    shipped(tmp_path, monkeypatch)
    approve()

    assert check_default_map() == []


def test_the_check_fails_without_an_approval_file(tmp_path, monkeypatch):
    shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe"))

    assert any("approval" in problem for problem in check_default_map())


def test_the_check_fails_when_a_step_is_added_or_a_tag_changes_without_a_new_approval(tmp_path, monkeypatch):
    path = shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe"))
    approve(text_fields=("control_name",))
    assert check_default_map() == []

    write_step(path, step("open", "Open", app="excel.exe"))
    assert any("differs" in problem for problem in check_default_map())

    approve(text_fields=("control_name",))
    assert check_default_map() == []
    add_tags_to(path, "save", "file")
    assert any("differs" in problem for problem in check_default_map())


def test_the_check_fails_on_a_secret_reference_even_when_the_report_was_approved(tmp_path, monkeypatch):
    shipped(tmp_path, monkeypatch, step("sign-in", "Password", app="notes.exe", action="type_secret",
                                        sensitive=Sensitivity.PASSWORD_FIELD, secret_ref="cred:notes"))
    approve()

    assert any("secret" in problem for problem in check_default_map())


def test_the_check_fails_on_a_text_field_nobody_approved_and_passes_once_it_is_approved_by_name(tmp_path, monkeypatch):
    shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe", precondition="a workbook is open"))
    approve()  # approves the report, and no text field

    assert any("precondition" in problem for problem in check_default_map())

    approve(text_fields=("precondition", "control_name"))
    assert check_default_map() == []


def test_the_command_exits_with_the_problems_when_the_check_fails_and_zero_when_it_holds(tmp_path, monkeypatch, capsys):
    shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe"))
    approve(text_fields=("control_name",))

    assert main(["check-default-map"]) == 0
    write_step(Path(tmp_path / "default_map.db"), step("open", "Open", app="excel.exe"))
    assert main(["check-default-map"]) == 1
    assert "differs" in capsys.readouterr().err


def test_the_default_map_that_ships_in_the_package_is_approved(monkeypatch):
    monkeypatch.delenv("WORKFLOW_FACTORY_DEFAULT_MAP")  # the autouse stand-in is off: this is the real packaged file

    assert approval_path().is_file()
    assert check_default_map() == []


# --- the built wheel ---------------------------------------------------------------------------------------

@pytest.mark.skipif(shutil.which("uv") is None, reason="needs uv to build the wheel")
def test_a_built_wheel_carries_the_default_map_and_its_approval_passes_the_check_and_starts_with_it_on(tmp_path):
    work = tmp_path / "w"  # the one folder this test makes: pytest removes it with tmp_path
    build = subprocess.run(["uv", "build", "--wheel", "--offline", "-o", str(work / "dist"), str(ROOT)],
                           capture_output=True, text=True, timeout=300)
    assert build.returncode == 0, build.stderr
    wheel = next((work / "dist").glob("mutehand-*.whl"))
    unpacked = work / "unpacked"
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        archive.extractall(unpacked)
    assert "workflow_factory/default_map.db" in names and "workflow_factory/default_map.approval.json" in names

    script = (
        "import sys; sys.path.insert(0, sys.argv[1]); import workflow_factory as w; from pathlib import Path\n"
        "assert Path(w.__file__).resolve().is_relative_to(Path(sys.argv[1]).resolve()), w.__file__\n"
        "from workflow_factory.content_report import check_default_map\n"
        "from workflow_factory.maps import list_maps\n"
        "problems = check_default_map(); assert problems == [], problems\n"
        "default = next(m for m in list_maps(Path(sys.argv[2]) / 'user.db') if m.origin == 'default')\n"
        "assert default.enabled and default.path.is_relative_to(Path(sys.argv[1]).resolve()), default.path\n"
    )
    env = {k: v for k, v in __import__("os").environ.items() if k != "WORKFLOW_FACTORY_DEFAULT_MAP"}
    run = subprocess.run([sys.executable, "-I", "-c", script, str(unpacked), str(work)], capture_output=True, text=True,
                         timeout=120, env=env)
    assert run.returncode == 0, run.stderr


def test_a_table_the_report_cannot_print_makes_the_check_fail_even_after_approval(tmp_path, monkeypatch):
    path = shipped(tmp_path, monkeypatch, step("save", "Save", app="excel.exe"))
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE notes (text TEXT)")
        db.execute("INSERT INTO notes VALUES ('hidden')")
    approve(text_fields=("control_name",))  # the fingerprint now covers the table, but nobody can read it in the report

    assert any("notes" in problem and "does not print" in problem for problem in check_default_map())


def test_the_fingerprint_covers_every_table_and_row_of_the_file(tmp_path):
    path = tmp_path / "m.db"
    write_step(path, step("save", "Save", app="excel.exe"))
    first = fingerprint(path)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE extra (a TEXT)")
    second = fingerprint(path)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO extra VALUES ('x')")

    assert len({first, second, fingerprint(path)}) == 3


def test_the_same_rows_in_another_order_keep_the_fingerprint(tmp_path):
    first, second = tmp_path / "a.db", tmp_path / "b.db"
    for path, order in ((first, ("x", "y")), (second, ("y", "x"))):
        with sqlite3.connect(path) as db:
            db.execute("CREATE TABLE extra (a TEXT)")
            db.executemany("INSERT INTO extra VALUES (?)", [(v,) for v in order])

    assert fingerprint(first) == fingerprint(second)
