"""Knowledge maps seen from the HTTP API and the tutor tools, with the stand-in desktop."""

import json
import sqlite3
from contextlib import closing

from test_api import call
from test_mcp_server import ask, payload

from workflow_factory import Flow, Node, find_step, list_steps, save_step
from workflow_factory.api import ApiServer
from workflow_factory.maps import copy_map, holders, list_maps, set_enabled
from workflow_factory.mcp_server import build_server
from workflow_factory.steps import write_step
from workflow_factory.tutor import known_steps

from fake_desktop import FakeDesktop, button, save_flow_on, step


def a_default_map_with_a_menu(tmp_path):
    write_step(tmp_path / "factory.db", step("open-menu", "Factory menu", origin="factory"))  # the test's default map


def test_a_run_from_the_editor_is_refused_naming_the_step_and_the_map_that_is_off(tmp_path):
    a_default_map_with_a_menu(tmp_path)
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save-file", "Mine"))
    save_flow_on(user_db, Flow(id="f", nodes=[Node("a", "save-file"), Node("b", "open-menu")]), "Both", "paint.exe")
    desktop = FakeDesktop(controls=[button("Mine"), button("Factory menu")])
    server = ApiServer(user_db, None, lambda app: desktop, token="t")
    server.start()
    try:
        default = next(m for m in list_maps(user_db) if m.origin == "default")
        set_enabled(user_db, default.id, False)
        status, body, _ = call(server, "/api/flows/f/run", "POST", token="t")
    finally:
        server.stop()

    assert status == 400
    assert "'open-menu' for paint" in body["error"] and f"'{default.name}'" in body["error"] and "switched off" in body["error"]
    assert desktop.calls == []  # nothing was touched, not even the node whose map is on


def test_the_palette_and_the_listing_read_only_the_enabled_maps(tmp_path):
    a_default_map_with_a_menu(tmp_path)
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save-file", "Mine"))
    server = ApiServer(user_db, None, lambda app: FakeDesktop(controls=[]), token="t")
    server.start()
    try:
        names = lambda: sorted(s["name"] for s in call(server, "/api/steps", token="t")[1])  # noqa: E731
        assert names() == ["open-menu", "save-file"]
        set_enabled(user_db, next(m.id for m in list_maps(user_db) if m.origin == "default"), False)
        assert names() == ["save-file"]
    finally:
        server.stop()


def test_a_step_from_the_default_map_is_reported_not_confirmed_until_it_has_worked_here(tmp_path):
    a_default_map_with_a_menu(tmp_path)
    user_db = tmp_path / "user.db"
    found = find_step(user_db, "paint.exe", "open-menu")
    from workflow_factory.steps import record_outcome, step_report

    assert step_report(user_db, found)["not_confirmed"] is True
    write_step(tmp_path / "factory.db", step("open-menu", "Factory menu", origin="factory", effect="revealed"))
    record_outcome(user_db, find_step(user_db, "paint.exe", "open-menu"), True)
    assert step_report(user_db, find_step(user_db, "paint.exe", "open-menu"))["not_confirmed"] is False


def test_the_detail_of_a_step_in_a_copy_of_the_default_map_says_it_is_not_confirmed_until_it_has_worked_here(tmp_path):
    a_default_map_with_a_menu(tmp_path)
    user_db = tmp_path / "user.db"
    default = next(m for m in list_maps(user_db) if m.origin == "default")
    copy_map(user_db, default.id, "Mine from default")
    set_enabled(user_db, default.id, False)
    server = ApiServer(user_db, None, lambda app: FakeDesktop(controls=[]), token="t")
    server.start()
    try:
        technology = lambda: call(server, "/api/knowledge/open-menu", token="t")[1]["technologies"][0]  # noqa: E731
        assert technology()["map"]["name"] == "Mine from default" and technology()["not_confirmed"] is True
        from workflow_factory.steps import record_outcome

        record_outcome(user_db, find_step(user_db, "paint.exe", "open-menu"), True)
        assert technology()["not_confirmed"] is False
    finally:
        server.stop()


# --- the tutor tools ----------------------------------------------------------------------------------------------------

def tutor_server(tmp_path, desktop):
    return build_server(tmp_path / "user.db", lambda app: desktop)


def teach(server, name="Save"):
    return payload(ask(server, "teach_step", {"app": "paint.exe", "name": name, "role": "button", "control_name": "Save"}))


def test_teaching_through_the_tools_saves_into_the_receiving_map_and_never_into_the_default(tmp_path):
    a_default_map_with_a_menu(tmp_path)
    before = (tmp_path / "factory.db").read_bytes()
    desktop = FakeDesktop(controls=[button("Save")])
    server = tutor_server(tmp_path, desktop)

    saved = teach(server)

    user_db = tmp_path / "user.db"
    assert saved["status"] == "saved"
    receiving = next(m for m in list_maps(user_db) if m.receiving)
    assert [m.id for m in holders(user_db, "paint.exe", "Save")] == [receiving.id]
    assert (tmp_path / "factory.db").read_bytes() == before


def test_with_no_receiving_map_the_tool_refuses_before_touching_the_app_and_says_how_to_make_one(tmp_path):
    desktop = FakeDesktop(controls=[button("Save")])
    server = tutor_server(tmp_path, desktop)
    save_step(tmp_path / "user.db", step("other", "Other"))  # the database begins, with its first map
    with closing(sqlite3.connect(tmp_path / "user.db")) as db, db:
        db.execute("UPDATE maps SET receiving = 0")

    refused = teach(server)

    assert refused["status"] == "no_receiving_map" and "Knowledge" in refused["message"]
    assert desktop.calls == [] and desktop.clicks == []
    assert [s.name for s in list_steps(tmp_path / "user.db")] == ["other"]


def test_applying_a_recipe_with_no_receiving_map_is_refused_before_anything_is_recorded(tmp_path):
    from workflow_factory.queue import list_doubts
    from workflow_factory.recipes import apply_recipe, save_recipe

    user_db = tmp_path / "user.db"
    save_step(user_db, step("other", "Other"))
    with closing(sqlite3.connect(user_db)) as db, db:
        db.execute("UPDATE maps SET receiving = 0")
    save_recipe(user_db, "send", [{"hole": "go", "role": "button", "control_name": "Save"}])
    desktop = FakeDesktop(controls=[button("Save")])

    refused = apply_recipe(user_db, desktop, "send")

    assert refused["status"] == "no_receiving_map" and "Knowledge" in refused["message"]
    assert desktop.calls == [] and list_doubts(user_db) == []


def test_the_listing_of_known_steps_reads_across_the_enabled_maps(tmp_path):
    a_default_map_with_a_menu(tmp_path)
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save-file", "Mine"))

    assert [e["name"] for e in known_steps(user_db)] == ["open-menu", "save-file"]
    listed = payload(ask(tutor_server(tmp_path, FakeDesktop(controls=[])), "list_known_steps", {}))["result"]
    assert [e["name"] for e in listed] == ["open-menu", "save-file"]
    assert "Factory menu" not in json.dumps(listed)


def test_the_answer_to_a_lesson_names_the_map_it_was_saved_in(tmp_path):
    server = tutor_server(tmp_path, FakeDesktop(controls=[button("Save")]))

    saved = teach(server)

    receiving = next(m for m in list_maps(tmp_path / "user.db") if m.receiving)
    assert saved["status"] == "saved" and saved["map"] == receiving.name


def test_the_listing_says_which_map_each_technologys_locator_comes_from_and_a_step_on_two_programs_appears_once(tmp_path):
    from workflow_factory.maps import create_map

    write_step(tmp_path / "factory.db", step("save", "Save workbook", app="excel.exe", origin="factory"))
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save", "Save picture", app="paint.exe"))
    mine = next(m for m in list_maps(user_db) if m.receiving)
    friend = create_map(user_db, "From a friend", origin="imported")
    write_step(friend.path, step("save", "Save notes", app="notepad.exe"))

    listed = payload(ask(tutor_server(tmp_path, FakeDesktop(controls=[])), "list_known_steps", {}))["result"]

    assert len(listed) == 1 and listed[0]["name"] == "save"
    assert listed[0]["maps"] == {"excel.exe": "Default knowledge", "paint.exe": mine.name, "notepad.exe": "From a friend"}
    set_enabled(user_db, friend.id, False)
    listed = payload(ask(tutor_server(tmp_path, FakeDesktop(controls=[])), "list_known_steps", {}))["result"]
    assert set(listed[0]["maps"]) == {"excel.exe", "paint.exe"}


def test_a_private_technologys_steps_leave_no_name_and_no_map_in_the_listing(tmp_path):
    from workflow_factory.maps import create_map

    user_db = tmp_path / "user.db"
    secret_map = create_map(user_db, "Chats of Maria")
    write_step(secret_map.path, step("send-it", "Chat with Maria", app="telegram.exe"))
    save_step(user_db, step("save", "Save"))

    listed = payload(ask(tutor_server(tmp_path, FakeDesktop(controls=[])), "list_known_steps", {}))["result"]

    assert {"private": True, "count": 1} in listed
    text = json.dumps(listed)
    assert "send-it" not in text and "Maria" not in text and "telegram" not in text


def test_no_tutor_tool_creates_deletes_or_switches_a_map(tmp_path):
    from test_mcp_server import listed_tools

    tools = listed_tools(tutor_server(tmp_path, FakeDesktop(controls=[])))
    names = [t.name for t in tools] + [p for t in tools for p in t.input_schema.get("properties", {})]

    # describe_map only reads: what a map holds is told, a map is never made, removed or switched by a tool
    assert [n for n in names if "map" in n.lower() and n not in ("describe_map", "map")] == []
    assert [n for n in names if any(word in n.lower() for word in ("create_map", "delete_map", "switch", "enable", "receiving"))] == []
