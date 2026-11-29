"""The press_key step action: one named key, pressed `count` times through the real-key path, only from a fixed list."""

import json
import sqlite3
from contextlib import closing

import pytest
from test_mcp_server import ask, payload

from workflow_factory import Flow, Locator, Node, find_step, list_doubts, run_flow, save_step, teach_step
from workflow_factory.content_report import fingerprint, map_report
from workflow_factory.flow import emergency_stop
from workflow_factory.knowledge_screen import knowledge_detail, knowledge_rows
from workflow_factory.mapfiles import export_map, import_map, map_steps
from workflow_factory.maps import copy_map, list_maps, receiving_map
from workflow_factory.mcp_server import build_server
from workflow_factory.steps import COLUMNS, PRESS_KEYS, SCHEMA, list_steps, step_from_dict, step_to_dict

from fake_desktop import FakeDesktop, button, step

BODY = Locator("button", "Body")


def word(app="word.exe"):
    fake = FakeDesktop(controls=[button("Body")], app=app)
    fake.foreground = app
    return fake


def taught(user_db, key="shift+right", name="Select right", app="word.exe"):
    save_step(user_db, step(name, "Body", action="press_key", key=key, app=app))


NO_COUNT = object()


def flow(count=NO_COUNT, name="Select right"):
    fields = {} if count is NO_COUNT else {"count": {"value": count}}
    return Flow(id="f", nodes=[Node("n1", name, fields=fields)])


def run(user_db, fake, the_flow):
    return run_flow(the_flow, desktop=fake, user_db=user_db)


def keys(fake):
    return [key for key, _ in fake.pressed]


# --- running -----------------------------------------------------------------------------------------------

def test_the_key_is_pressed_count_times_one_real_key_at_a_time(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db)

    result = run(user_db, fake, flow(count=3))

    assert result.status == "finished"
    assert fake.pressed == [("shift+right", "word.exe")] * 3 and fake.page == "" and fake.typed == [] and fake.values == []


def test_without_a_count_the_key_is_pressed_once(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db, key="ctrl+home")

    assert run(user_db, fake, flow()).status == "finished" and keys(fake) == ["ctrl+home"]


def test_the_count_can_come_from_another_nodes_output(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db, key="left")
    bound = Flow(id="f", nodes=[
        Node("d", kind="data", op="fixed", fields={"value": {"value": 4}}),
        Node("n1", "Select right", fields={"count": {"ref": {"node": "d", "field": "value"}}}),
    ])

    result = run(user_db, fake, bound)

    assert result.status == "finished" and keys(fake) == ["left"] * 4


def test_a_count_that_is_a_whole_number_in_other_clothes_is_accepted(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db, key="down")

    for count in (3.0, "3"):
        fake = word()
        assert run(user_db, fake, Flow(id=f"f{count}", nodes=[Node("n1", "Select right", fields={"count": {"value": count}})])
                   ).status == "finished"
        assert keys(fake) == ["down"] * 3


@pytest.mark.parametrize("count", [0, -1, 10001, 2.5, "x", "", True, None, [3]])
def test_a_count_that_is_not_a_whole_number_from_1_to_10000_is_refused_before_any_key(tmp_path, count):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db)

    result = run(user_db, fake, flow(count=count))

    assert result.status == "stopped" and result.blocked == {"n1": "invalid_count"} and fake.pressed == []


def test_the_biggest_count_is_10000(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db, key="end")

    assert run(user_db, fake, flow(count=10000)).status == "finished" and len(fake.pressed) == 10000


def test_a_count_pointing_at_nothing_does_not_start(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db)
    bound = Flow(id="f", nodes=[Node("n1", "Select right", fields={"count": {"ref": {"node": "run", "field": "n"}}})])

    result = run(user_db, fake, bound)

    assert result.blocked == {"n1": "missing_input"} and fake.pressed == []


def test_no_key_is_sent_while_another_program_is_in_front(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    fake.foreground = "chrome.exe"
    taught(user_db)

    result = run(user_db, fake, flow(count=3))

    assert result.status == "stopped" and result.blocked == {"n1": "wrong_window"}
    assert fake.pressed == [] and [d.detail for d in list_doubts(user_db)] == ["wrong_window"]


def test_the_presses_stop_the_moment_another_program_comes_to_the_front(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    fake.on_action.append(lambda: setattr(fake, "foreground", "chrome.exe") if len(fake.pressed) == 2 else None)
    taught(user_db)

    result = run(user_db, fake, flow(count=5))

    assert result.blocked == {"n1": "wrong_window"} and fake.pressed == [("shift+right", "word.exe")] * 2


def test_the_emergency_stop_is_heard_between_presses_and_no_key_follows_it(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    fake.on_action.append(lambda: emergency_stop() if len(fake.pressed) == 2 else None)
    taught(user_db)

    result = run(user_db, fake, flow(count=5))

    assert result.status == "emergency" and len(fake.pressed) == 2


def test_the_run_pauses_while_the_person_uses_the_pc_and_goes_on_without_repeating_a_key(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    acted, during = [], []
    fake.on_action.append(lambda: (acted.append(1), fake.user_acts()) if len(fake.pressed) == 2 and not acted else None)
    fake.on_sleep.append(lambda: during.append(len(fake.pressed)))
    taught(user_db)

    result = run(user_db, fake, flow(count=5))

    assert result.status == "finished" and len(fake.pressed) == 5  # exactly count presses: the pause never restarts it
    assert during and set(during) == {2}  # nothing was sent while the person was at the mouse


def test_a_person_who_never_stops_ends_the_run_with_the_presses_so_far(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    fake.on_action.append(lambda: fake.user_acts() if len(fake.pressed) == 2 else None)
    fake.on_sleep.append(fake.user_acts)
    taught(user_db)

    result = run(user_db, fake, flow(count=5))

    assert result.blocked == {"n1": "user_active"} and len(fake.pressed) == 2


def test_a_key_that_is_not_on_the_list_is_never_sent_even_from_a_hand_made_map(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    taught(user_db)
    with closing(sqlite3.connect(receiving_map(user_db).path)) as db, db:
        db.execute("UPDATE steps SET key = 'ctrl+s'")

    result = run(user_db, fake, flow(count=2))

    assert result.blocked == {"n1": "invalid_key"} and fake.pressed == []


def test_the_step_takes_the_input_lock_like_every_physical_step(tmp_path):
    taught(tmp_path / "user.db")

    assert find_step(tmp_path / "user.db", "word.exe", "Select right").uses_physical_input


# --- the list of keys --------------------------------------------------------------------------------------

@pytest.mark.parametrize("key", [
    "right", "left", "up", "down", "home", "end", "ctrl+home", "ctrl+end", "shift+right", "shift+left", "shift+up",
    "shift+down", "shift+home", "shift+end", "backspace", "delete", "escape", "tab", "return"])
def test_every_key_of_the_list_can_be_taught(tmp_path, key):
    result = teach_step(tmp_path / "user.db", word(), "Move", BODY, "press_key", key=key)

    assert result["status"] == "saved" and find_step(tmp_path / "user.db", "word.exe", "Move").key == key


@pytest.mark.parametrize("key", [
    "ctrl+s", "ctrl+c", "ctrl+v", "ctrl+a", "alt+f4", "alt+tab", "win+d", "a", "A", "1", "space", "f5", "shift+a", "ctrl+shift+s",
    "Shift+Right", " right", "right ", "right+left", "shift+", "+", "ctrl+ctrl+home", "", "enter"])
def test_a_key_outside_the_list_is_refused_before_the_app_is_touched(tmp_path, key):
    user_db, fake = tmp_path / "user.db", word()

    result = teach_step(user_db, fake, "Move", BODY, "press_key", key=key)

    assert result["status"] == "invalid_key" and "shift+right" in result["message"]
    assert fake.calls == [] and find_step(user_db, "word.exe", "Move") is None


def test_the_list_holds_no_letter_with_ctrl_or_alt():
    assert not [key for key in PRESS_KEYS if len(key.split("+")[-1]) == 1 or "alt" in key]


def test_press_key_needs_a_key_and_no_other_action_takes_one(tmp_path):
    user_db, fake = tmp_path / "user.db", word()

    missing = teach_step(user_db, fake, "Move", BODY, "press_key")
    extra = teach_step(user_db, fake, "Write", BODY, "type_value", key="right")
    click = teach_step(user_db, fake, "Click it", BODY, "click", key="right")

    assert [missing["status"], extra["status"], click["status"]] == ["invalid_key"] * 3
    assert fake.calls == [] and list_steps(user_db) == []


def test_a_key_cannot_be_saved_on_another_action_nor_missing_on_press_key(tmp_path):
    with pytest.raises(ValueError, match="key"):
        save_step(tmp_path / "user.db", step("x", "Body", action="click", key="right"))
    with pytest.raises(ValueError, match="key"):
        save_step(tmp_path / "user.db", step("x", "Body", action="press_key"))
    with pytest.raises(ValueError, match="key"):
        save_step(tmp_path / "user.db", step("x", "Body", action="press_key", key="ctrl+s"))


# --- teaching ----------------------------------------------------------------------------------------------

def test_teaching_proves_the_control_and_presses_nothing(tmp_path):
    user_db, fake = tmp_path / "user.db", word()
    fake.fail_on = {"Body"}

    result = teach_step(user_db, fake, "Move right", BODY, "press_key", key="right")
    saved = find_step(user_db, "word.exe", "Move right")

    assert result["status"] == "saved" and result["step"] == "Move right"
    assert fake.pressed == [] and fake.clicks == [] and fake.typed == [] and saved.effect == "" and saved.key == "right"


def test_teaching_does_not_need_the_program_in_front_because_no_key_goes_out(tmp_path):
    fake = word()
    fake.foreground = "chrome.exe"

    assert teach_step(tmp_path / "user.db", fake, "Move right", BODY, "press_key", key="right")["status"] == "saved"
    assert fake.pressed == []


def test_a_missing_control_is_refused_and_nothing_is_saved(tmp_path):
    user_db, fake = tmp_path / "user.db", FakeDesktop(controls=[], app="word.exe")

    result = teach_step(user_db, fake, "Move right", BODY, "press_key", key="right")

    assert result["status"] == "control_not_found" and find_step(user_db, "word.exe", "Move right") is None


def test_the_same_name_on_another_technology_needs_the_same_action_and_the_same_key(tmp_path):
    user_db = tmp_path / "user.db"
    teach_step(user_db, word(), "Move right", BODY, "press_key", key="right")

    other_key = teach_step(user_db, word("notepad.exe"), "Move right", BODY, "press_key", key="left")
    other_action = teach_step(user_db, word("notepad.exe"), "Move right", BODY, "click")
    same = teach_step(user_db, word("notepad.exe"), "Move right", BODY, "press_key", key="right")
    reverse = teach_step(user_db, word("excel.exe"), "Pick", BODY, "click")
    clash = teach_step(user_db, word("notepad.exe"), "Pick", BODY, "press_key", key="right")

    assert other_key["status"] == "key_differs" and "'right'" in other_key["message"] and "Move right" in other_key["message"]
    assert other_action["status"] == "action_differs"
    assert same["status"] == "saved" and find_step(user_db, "notepad.exe", "Move right").key == "right"
    assert find_step(user_db, "notepad.exe", "Move right").key == "right" and reverse["status"] == "saved"
    assert clash["status"] == "action_differs"


def test_a_step_can_be_taught_again_on_its_own_technology_with_another_key(tmp_path):
    user_db = tmp_path / "user.db"
    teach_step(user_db, word(), "Move right", BODY, "press_key", key="right")

    again = teach_step(user_db, word(), "Move right", BODY, "press_key", key="left")

    assert again["status"] == "saved" and find_step(user_db, "word.exe", "Move right").key == "left"


def test_the_naming_rule_holds_a_name_with_a_technology_is_refused(tmp_path):
    result = teach_step(tmp_path / "user.db", word(), "Move word right", BODY, "press_key", key="right")

    assert result["status"] == "name_has_technology"


def test_press_key_is_taught_through_the_mcp_tool(tmp_path):
    fake = word()
    server = build_server(tmp_path / "user.db", lambda app: fake)
    args = {"app": "word.exe", "name": "Select right", "role": "button", "control_name": "Body", "action": "press_key"}

    saved = payload(ask(server, "teach_step", {**args, "key": "shift+right"}))
    refused = payload(ask(server, "teach_step", {**args, "name": "Select more", "key": "ctrl+c"}))

    assert saved["status"] == "saved" and fake.pressed == []
    assert refused["status"] == "invalid_key"
    assert find_step(tmp_path / "user.db", "word.exe", "Select right").key == "shift+right"


# --- storage -----------------------------------------------------------------------------------------------

def test_the_key_goes_out_with_an_exported_map_and_comes_back_in(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db, key="ctrl+end")
    taught(user_db, key="ctrl+end", app="notepad.exe")
    save_step(user_db, step("Open", "Body"))
    source = next(m for m in list_maps(user_db) if m.id == receiving_map(user_db).id)

    exported, _ = export_map(user_db, source.id)
    made = import_map(user_db, json.dumps(exported))

    assert {s["name"]: s["key"] for s in exported["steps"]} == {"Select right": "ctrl+end", "Open": None}
    assert sorted((s.app, s.name, s.key) for s in map_steps(made)) == [
        ("notepad.exe", "Select right", "ctrl+end"), ("paint.exe", "Open", None), ("word.exe", "Select right", "ctrl+end")]


def test_a_file_that_names_a_key_outside_the_list_is_refused_whole(tmp_path):
    from workflow_factory.mapfiles import MapFileError

    user_db = tmp_path / "user.db"
    taught(user_db)
    source = receiving_map(user_db)
    exported, _ = export_map(user_db, source.id)
    exported["steps"][0]["key"] = "ctrl+s"

    with pytest.raises(MapFileError):
        import_map(user_db, json.dumps(exported))
    assert len(list_maps(user_db)) == 2


def test_a_press_key_step_without_its_key_in_a_file_is_refused(tmp_path):
    data = step_to_dict(step("x", "Body", action="press_key", key="right"))
    del data["key"]

    with pytest.raises(ValueError, match="key"):
        step_from_dict(data)


def test_a_copy_of_a_map_keeps_the_keys(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db, key="shift+end")
    source = receiving_map(user_db)

    made = copy_map(user_db, source.id)

    assert [(s.name, s.key) for s in map_steps(made)] == [("Select right", "shift+end")]


def test_the_content_report_and_the_fingerprint_cover_the_key(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db, key="shift+end")
    path = receiving_map(user_db).path
    before = fingerprint(path)

    report = map_report(path)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("UPDATE steps SET key = 'shift+home'")

    assert report["keys"] == [{"step": "Select right", "technology": "word.exe", "key": "shift+end"}]
    assert fingerprint(path) != before


def test_a_private_technologys_keys_are_not_listed_in_the_report(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db, key="shift+end")

    assert map_report(receiving_map(user_db).path, frozenset({"word"}))["keys"] == []


def test_the_knowledge_listing_says_the_key(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db, key="shift+end")
    taught(user_db, key="shift+end", app="notepad.exe")

    row = next(r for r in knowledge_rows(user_db) if r["name"] == "Select right")
    detail = knowledge_detail(user_db, None, "Select right")

    assert (row["action"], row["key"]) == ("press_key", "shift+end") and (detail["action"], detail["key"]) == ("press_key", "shift+end")


# --- a map file written before the key existed -------------------------------------------------------------

OLD_SCHEMA = SCHEMA.replace("    key TEXT,        -- the named key of a press_key step or NULL\n", "")
OLD_COLUMNS = COLUMNS.replace(", key", "")


def old_file(path):
    """A map file as the version before this one wrote it: no key column."""
    assert "key" not in OLD_SCHEMA and "key" not in OLD_COLUMNS
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(OLD_SCHEMA)
        db.execute("CREATE TABLE IF NOT EXISTS step_tags (name TEXT NOT NULL, tag TEXT NOT NULL, PRIMARY KEY (name, tag))")
        db.execute(f"INSERT INTO steps ({OLD_COLUMNS}) VALUES ({', '.join('?' * (OLD_COLUMNS.count(',') + 1))})",
                   ("word.exe", "1.0", "Open", "", "click", "button", "Body", None, "", "local", "suspect", 0, 0,
                    None, None, None, None, None, None, None, None))


def test_a_map_file_written_before_the_key_still_lists_loads_exports_and_copies(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db)  # makes the person's database and a first map
    path = receiving_map(user_db).path
    path.unlink()
    old_file(path)

    assert [(s.name, s.key) for s in list_steps(user_db)] == [("Open", None)]
    assert find_step(user_db, "word.exe", "Open").key is None
    assert [s.name for s in map_steps(receiving_map(user_db))] == ["Open"]
    assert export_map(user_db, receiving_map(user_db).id)[0]["steps"][0]["name"] == "Open"
    assert [s.name for s in map_steps(copy_map(user_db, receiving_map(user_db).id))] == ["Open"]
    assert map_report(path)["steps"][0]["name"] == "Open" and fingerprint(path)
    assert run(user_db, word(), flow(name="Open")).status == "finished"


def test_teaching_into_an_old_map_file_adds_the_column_and_keeps_what_was_there(tmp_path):
    user_db = tmp_path / "user.db"
    taught(user_db)
    path = receiving_map(user_db).path
    path.unlink()
    old_file(path)

    teach_step(user_db, word(), "Select right", BODY, "press_key", key="shift+right")

    assert sorted((s.name, s.key) for s in list_steps(user_db)) == [("Open", None), ("Select right", "shift+right")]


def test_an_old_export_without_keys_still_imports(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("Open", "Body"))
    exported, _ = export_map(user_db, receiving_map(user_db).id)
    for item in exported["steps"]:
        del item["key"]

    made = import_map(user_db, json.dumps(exported))

    assert [(s.name, s.key) for s in map_steps(made)] == [("Open", None)]


def test_reading_an_old_file_never_writes_to_it(tmp_path):
    path = tmp_path / "old.db"
    old_file(path)
    before = path.read_bytes()

    from workflow_factory.maps import Map
    map_steps(Map(id="x", name="old", origin="imported", enabled=True, position=1, receiving=False, created="", path=path))

    assert path.read_bytes() == before


def test_the_shipped_default_map_is_still_the_approved_one():
    from pathlib import Path

    import workflow_factory
    from workflow_factory.content_report import check_default_map

    assert check_default_map(Path(workflow_factory.__file__).with_name("default_map.db")) == []
