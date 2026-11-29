"""Knowledge maps in storage: layers read top down, lessons go to the receiving map, a v2 database becomes the first map."""

import sqlite3
from contextlib import closing

import pytest

from workflow_factory import Flow, Node, find_step, list_steps, run_flow, save_step
from workflow_factory.flow import missing_locators
from workflow_factory.maps import (
    NoReceivingMap,
    copy_map,
    create_map,
    holders,
    list_maps,
    set_enabled,
    set_receiving,
)
from workflow_factory.steps import (
    SCHEMA,
    TAGS_SCHEMA,
    add_tags,
    all_tags,
    record_outcome,
    step_report,
    write_step,
)
from workflow_factory.upgrade import start_user_db

from fake_desktop import FakeDesktop, button, step, use_default_map


def flow_of(*nodes):
    return Flow(id="f", nodes=list(nodes))


def two_layers(tmp_path, monkeypatch):
    """The default map holds 'Factory' for open-menu; the person's receiving map (above it) holds 'Mine' for save-file."""
    default = tmp_path / "default.db"
    write_step(default, step("open-menu", "Factory menu", origin="factory", effect="revealed"))
    use_default_map(monkeypatch, default)
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save-file", "Mine"))
    return user_db


def test_a_flow_runs_with_steps_from_two_maps(tmp_path, monkeypatch):
    user_db = two_layers(tmp_path, monkeypatch)
    desktop = FakeDesktop(controls=[button("Factory menu"), button("Mine")], reveals={("button", "Factory menu"): [button("Next")]})

    result = run_flow(flow_of(Node("a", "open-menu"), Node("b", "save-file")), desktop=desktop, user_db=user_db)

    assert result.status == "finished"
    assert [c.name for c in desktop.clicks] == ["Factory menu", "Mine"]


def test_the_higher_layer_wins_when_both_know_a_step_on_the_same_technology(tmp_path, monkeypatch):
    user_db = two_layers(tmp_path, monkeypatch)
    save_step(user_db, step("open-menu", "My menu"))
    desktop = FakeDesktop(controls=[button("Factory menu"), button("My menu")])

    run_flow(flow_of(Node("a", "open-menu")), desktop=desktop, user_db=user_db)

    assert [c.name for c in desktop.clicks] == ["My menu"]
    assert find_step(user_db, "paint.exe", "open-menu").locator.name == "My menu"


def test_the_order_of_the_user_maps_decides_between_two_of_them(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "First"))  # the first user map receives it
    upper = create_map(user_db, "Upper")
    write_step(upper.path, step("open-menu", "Upper"))

    assert find_step(user_db, "paint.exe", "open-menu").locator.name == "Upper"
    set_enabled(user_db, upper.id, False)
    assert find_step(user_db, "paint.exe", "open-menu").locator.name == "First"


def test_one_step_name_on_two_technologies_in_two_maps_is_one_step_with_both_locators(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("save", "Save workbook", app="excel.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save", "Save picture", app="paint.exe"))
    add_tags(user_db, "save", ["File"])

    steps = list_steps(user_db)

    assert {(s.app, s.name, s.locator.name) for s in steps} == {
        ("excel.exe", "save", "Save workbook"), ("paint.exe", "save", "Save picture")}
    desktops = {"excel.exe": FakeDesktop(controls=[button("Save workbook")], app="excel.exe"),
                "paint.exe": FakeDesktop(controls=[button("Save picture")], app="paint.exe")}
    flow = flow_of(Node("a", "save", technology="excel.exe"), Node("b", "save", technology="paint.exe"))
    assert run_flow(flow, desktop=desktops.__getitem__, user_db=user_db).status == "finished"


def test_tags_of_one_step_name_are_the_union_over_the_enabled_maps(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save", "Save"))
    add_tags(user_db, "save", ["file"])
    other = create_map(user_db, "Other")
    with closing(sqlite3.connect(other.path)) as db, db:
        db.execute(SCHEMA)
        db.execute(TAGS_SCHEMA)
        db.execute("INSERT INTO step_tags VALUES ('save', 'mouse')")

    assert all_tags(user_db) == {"save": ["file", "mouse"]}
    set_enabled(user_db, other.id, False)
    assert all_tags(user_db) == {"save": ["file"]}


def test_teaching_saves_into_the_receiving_map_and_never_into_the_default(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("open-menu", "Factory menu", origin="factory"))
    use_default_map(monkeypatch, default)
    before = default.read_bytes()
    user_db = tmp_path / "user.db"
    create_map(user_db, "Another")  # a later map does not take over: the first one receives
    mine = next(m for m in list_maps(user_db) if m.receiving)  # the first user map, made when the database began

    save_step(user_db, step("save-file", "Save"))
    add_tags(user_db, "save-file", ["file"])

    assert default.read_bytes() == before
    assert [m.id for m in holders(user_db, "paint.exe", "save-file")] == [mine.id]
    assert next(m for m in list_maps(user_db) if m.id == mine.id).receiving


def test_with_no_receiving_map_a_lesson_is_refused_with_the_way_to_make_one_and_nothing_is_saved(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "Menu"))
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute("UPDATE maps SET receiving = 0")

    with pytest.raises(NoReceivingMap, match="Knowledge"):
        save_step(user_db, step("save-file", "Save"))
    with pytest.raises(NoReceivingMap):
        add_tags(user_db, "open-menu", ["file"])

    assert [s.name for s in list_steps(user_db)] == ["open-menu"]
    assert all_tags(user_db) == {}


def test_the_default_map_cannot_receive(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "Menu"))
    default = next(m for m in list_maps(user_db) if m.origin == "default")

    with pytest.raises(ValueError, match="default"):
        set_receiving(user_db, default.id)


def test_a_v2_database_becomes_the_first_user_map_receiving_and_a_second_start_repeats_nothing(tmp_path):
    user_db = tmp_path / "user.db"
    with closing(sqlite3.connect(user_db)) as db, db:  # what model v2 left: steps and tags in the user file, stamped 2
        db.execute("PRAGMA user_version = 2")
    write_step(user_db, step("open-menu", "Menu"))
    write_step(user_db, step("save", "Save workbook", app="excel.exe"))
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute(TAGS_SCHEMA)
        db.execute("INSERT INTO step_tags VALUES ('save', 'file')")

    start_user_db(user_db)

    maps = list_maps(user_db)
    mine = [m for m in maps if m.origin == "mine"]
    assert len(mine) == 1 and mine[0].receiving and mine[0].enabled
    assert [m.origin for m in maps if m.enabled] == ["mine", "default"]  # top layer first
    assert {(s.app, s.name) for s in list_steps(user_db)} == {("paint.exe", "open-menu"), ("excel.exe", "save")}
    assert all_tags(user_db) == {"save": ["file"]}
    assert [m.id for m in holders(user_db, "excel.exe", "save")] == [mine[0].id]
    with closing(sqlite3.connect(user_db)) as db:  # moved, not copied: nothing is left in the person's database
        tables = {name for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert "steps" not in tables and "step_tags" not in tables
        assert db.execute("PRAGMA user_version").fetchone()[0] >= 3

    save_step(user_db, step("later", "Later"))
    start_user_db(user_db)

    assert [m.id for m in list_maps(user_db) if m.origin == "mine"] == [mine[0].id]
    assert {s.name for s in list_steps(user_db)} == {"open-menu", "save", "later"}


def test_a_step_from_the_default_map_is_not_confirmed_until_it_has_worked_here_and_it_runs_as_today(tmp_path, monkeypatch):
    user_db = two_layers(tmp_path, monkeypatch)
    factory = find_step(user_db, "paint.exe", "open-menu")
    mine = find_step(user_db, "paint.exe", "save-file")
    assert step_report(user_db, factory)["not_confirmed"] is True
    assert step_report(user_db, mine)["not_confirmed"] is False  # taught here: it is confirmed by its own lesson

    desktop = FakeDesktop(controls=[button("Factory menu")], reveals={("button", "Factory menu"): [button("Next")]})
    result = run_flow(flow_of(Node("a", "open-menu")), desktop=desktop, user_db=user_db)

    assert result.status == "finished" and [c.name for c in desktop.clicks] == ["Factory menu"]
    assert step_report(user_db, factory)["not_confirmed"] is False


def test_a_step_from_an_imported_map_is_not_confirmed_too(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "Menu"))
    imported = create_map(user_db, "From a friend", origin="imported")
    write_step(imported.path, step("print-it", "Print"))

    found = find_step(user_db, "paint.exe", "print-it")

    assert step_report(user_db, found)["not_confirmed"] is True
    record_outcome(user_db, found, True)
    assert step_report(user_db, found)["not_confirmed"] is False


def test_a_node_whose_map_is_off_is_refused_before_anything_is_touched_and_names_the_map(tmp_path, monkeypatch):
    user_db = two_layers(tmp_path, monkeypatch)
    default = next(m for m in list_maps(user_db) if m.origin == "default")
    set_enabled(user_db, default.id, False)
    desktop = FakeDesktop(controls=[button("Factory menu"), button("Mine")])
    flow = flow_of(Node("a", "save-file"), Node("b", "open-menu"))

    result = run_flow(flow, desktop=desktop, user_db=user_db)

    assert result.status == "stopped" and result.blocked == {"b": f"step_in_off_map:{default.name}"}
    assert desktop.calls == []
    assert missing_locators(flow, user_db, "paint.exe") == [("b", "open-menu", "paint.exe")]
    assert [m.name for m in holders(user_db, "paint.exe", "open-menu", enabled_only=False)] == [default.name]


def test_the_map_shipped_in_the_package_is_there_on_and_holds_the_approved_text_editing_steps(tmp_path, monkeypatch):
    monkeypatch.delenv("WORKFLOW_FACTORY_DEFAULT_MAP")  # the autouse stand-in is off: this is the real packaged file
    user_db = tmp_path / "user.db"

    default = next(m for m in list_maps(user_db) if m.origin == "default")

    assert default.path.name == "default_map.db" and default.path.exists() and default.enabled
    steps = list_steps(user_db)
    assert {s.name for s in steps} >= {"Type text", "Paste text", "Bold", "Italic", "Save", "Set file name", "Confirm save"}
    assert {s.app for s in steps} == {"notepad.exe", "winword.exe"}  # one step, a locator per program


def test_a_copy_of_the_default_map_keeps_its_steps_not_confirmed_until_they_work_here_and_what_is_taught_into_it_is_confirmed(
        tmp_path, monkeypatch):
    user_db = two_layers(tmp_path, monkeypatch)
    default = next(m for m in list_maps(user_db) if m.origin == "default")

    copy = copy_map(user_db, default.id)
    set_enabled(user_db, default.id, False)
    from_default = find_step(user_db, "paint.exe", "open-menu")
    assert from_default.map_id == copy.id and step_report(user_db, from_default)["not_confirmed"] is True

    save_step(user_db, step("brand-new", "New"))  # taught into the copy, which receives
    assert step_report(user_db, find_step(user_db, "paint.exe", "brand-new"))["not_confirmed"] is False
    save_step(user_db, step("open-menu", "Taught menu"))  # taught again over a copied step
    assert step_report(user_db, find_step(user_db, "paint.exe", "open-menu"))["not_confirmed"] is False


def test_a_copy_of_the_default_map_is_confirmed_by_a_success_here(tmp_path, monkeypatch):
    user_db = two_layers(tmp_path, monkeypatch)
    copy = copy_map(user_db, next(m for m in list_maps(user_db) if m.origin == "default").id)
    found = find_step(user_db, "paint.exe", "open-menu")
    assert found.map_id == copy.id

    record_outcome(user_db, found, True)

    assert step_report(user_db, found)["not_confirmed"] is False


def test_a_copy_of_an_imported_map_and_a_copy_of_that_copy_keep_the_mark_and_a_copy_of_my_own_map_never_has_it(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("mine-step", "Mine"))
    imported = create_map(user_db, "From a friend", origin="imported")
    write_step(imported.path, step("theirs", "Theirs"))

    first = copy_map(user_db, imported.id)
    second = copy_map(user_db, first.id)
    save_step(user_db, step("later", "Later"))  # taught into the second copy
    copy_map(user_db, next(m for m in list_maps(user_db) if m.name == "My knowledge").id)

    set_enabled(user_db, imported.id, False)
    set_enabled(user_db, first.id, False)
    set_enabled(user_db, next(m for m in list_maps(user_db) if m.name == "My knowledge").id, False)
    theirs = find_step(user_db, "paint.exe", "theirs")
    assert theirs.map_id == second.id and step_report(user_db, theirs)["not_confirmed"] is True
    assert step_report(user_db, find_step(user_db, "paint.exe", "later"))["not_confirmed"] is False
    set_enabled(user_db, second.id, False)
    assert step_report(user_db, find_step(user_db, "paint.exe", "mine-step"))["not_confirmed"] is False  # from the copy of my own map


def test_a_refused_run_and_its_doubt_name_the_switched_off_map_and_a_never_taught_step_does_not(tmp_path, monkeypatch):
    from workflow_factory.queue import last_runs, list_doubts

    user_db = two_layers(tmp_path, monkeypatch)
    default = next(m for m in list_maps(user_db) if m.origin == "default")
    set_enabled(user_db, default.id, False)
    desktop = FakeDesktop(controls=[button("Mine")])

    run_flow(flow_of(Node("a", "open-menu"), Node("b", "never-taught")), desktop=desktop, user_db=user_db)

    details = {d.node_id: d.detail for d in list_doubts(user_db, "open")}
    assert details == {"a": f"step_in_off_map:{default.name}", "b": "step_missing"}
    assert desktop.calls == []
    assert last_runs(user_db)["f"]["status"] == "stopped"


def test_home_says_which_switched_off_map_holds_the_missing_step(tmp_path, monkeypatch):
    from workflow_factory import save_flow
    from workflow_factory.flows import flow_overview

    user_db = two_layers(tmp_path, monkeypatch)
    default = next(m for m in list_maps(user_db) if m.origin == "default")
    set_enabled(user_db, default.id, False)
    save_flow(user_db, flow_of(Node("a", "open-menu", technology="paint.exe"), Node("b", "never-taught", technology="paint.exe")))

    [entry] = flow_overview(user_db, None)

    assert entry["blocked"]["why"] == "not_learned"
    assert entry["blocked"]["switched_off"] == {"open-menu": default.name}
