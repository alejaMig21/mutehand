"""Plain names of programs are data of a knowledge map (knowledge-maps ticket 10): a map file may carry a display name per
technology, every screen that names a program reads them through `app_names`, and the content report and the approved
fingerprint of the default map include them."""

import json

from workflow_factory.content_report import approve, check_default_map, fingerprint, map_report
from workflow_factory.mapfiles import export_map, import_map
from workflow_factory.maps import copy_map, create_named_map, list_maps, set_display_name, set_enabled
from workflow_factory.steps import app_names, record_app_name, write_step

from fake_desktop import FakeDesktop, step


def test_a_display_name_in_an_enabled_map_is_what_every_screen_calls_the_program(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save", app="winword.exe", origin="factory"))
    set_display_name(default, "winword.exe", "Word")
    monkeypatch.setenv("WORKFLOW_FACTORY_DEFAULT_MAP", str(default))
    db = tmp_path / "user.db"

    assert app_names(db)["winword"] == "Word"


def test_a_display_name_beats_the_name_the_program_declares_and_the_higher_map_beats_the_lower(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save", app="winword.exe", origin="factory"))
    set_display_name(default, "winword.exe", "Word")
    monkeypatch.setenv("WORKFLOW_FACTORY_DEFAULT_MAP", str(default))
    db = tmp_path / "user.db"
    record_app_name(db, FakeDesktop(controls=[], app="winword.exe", product_name="Microsoft Office Word 2019").app_key())
    assert app_names(db)["winword"] == "Word"

    mine = create_named_map(db, "Mine")
    set_display_name(mine.path, "winword.exe", "My Word")
    assert app_names(db)["winword"] == "My Word"

    set_enabled(db, mine.id, False)
    assert app_names(db)["winword"] == "Word"  # a map that is off names nothing


def test_without_a_display_name_the_declared_product_name_stays(tmp_path):
    db = tmp_path / "user.db"
    record_app_name(db, FakeDesktop(controls=[], app="paint.exe", product_name="Quill Paint").app_key())

    assert app_names(db) == {"paint": "Quill Paint"}


def test_display_names_travel_with_an_exported_map_and_a_copy(tmp_path):
    db = tmp_path / "user.db"
    mine = create_named_map(db, "Mine")
    write_step(mine.path, step("Save", "Save", app="winword.exe"))
    set_display_name(mine.path, "winword.exe", "Word")
    set_display_name(mine.path, "unused.exe", "Not used")  # a name for a program no step uses is not exported

    file, _ = export_map(db, mine.id)
    assert file["display_names"] == {"winword": "Word"}

    (tmp_path / "other").mkdir()
    other = tmp_path / "other" / "user.db"
    imported = import_map(other, json.dumps(file))
    assert app_names(other)["winword"] == "Word" and imported.origin == "imported"

    copy = copy_map(db, mine.id)
    assert next(m for m in list_maps(db) if m.id == copy.id) and app_names(db)["winword"] == "Word"


def test_the_content_report_lists_display_names_as_text_and_the_fingerprint_follows_them(tmp_path):
    path = tmp_path / "map.db"
    write_step(path, step("Save", "Save", app="winword.exe", origin="factory"))
    before = fingerprint(path)
    set_display_name(path, "winword.exe", "Word")

    report = map_report(path)

    assert report["display_names"] == {"winword": "Word"} and "display_name" in report["text_fields"]
    assert fingerprint(path) != before
    set_display_name(path, "winword.exe", "Word 365")
    assert fingerprint(path) not in (before,)


def test_a_display_name_nobody_approved_fails_the_shipping_check(tmp_path):
    path = tmp_path / "map.db"
    write_step(path, step("Save", "Save", app="winword.exe", origin="factory"))
    set_display_name(path, "winword.exe", "Word")
    approve(path, text_fields=[])
    assert any("display_name" in problem for problem in check_default_map(path))
    approve(path, text_fields=["display_name", "control_name"])
    assert check_default_map(path) == []


def test_the_map_shipped_in_the_package_names_word_and_notepad(tmp_path, monkeypatch):
    monkeypatch.delenv("WORKFLOW_FACTORY_DEFAULT_MAP")  # the real packaged file
    names = app_names(tmp_path / "user.db")

    assert names["winword"] == "Word" and names["notepad"] == "Notepad"
