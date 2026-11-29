"""The Knowledge screen's data (knowledge maps, ticket 03): one row per step name with its technologies, tags and maps, and what
one step holds technology by technology: its state, the permissions, why it is blocked. API side."""

import json
import sqlite3
import time
from contextlib import closing

import numpy as np
import pytest
from fake_scheduler import FakeScheduler
from test_api import call

from workflow_factory import Flow, Node, Sensitivity, grant_consent, reject_step, save_step
from workflow_factory.api import ApiServer
from workflow_factory.consent import consents
from workflow_factory.maps import create_map
from workflow_factory.steps import add_tags, revalidate_changed_versions, write_step
from workflow_factory.tutor import is_private, mark_private

from fake_desktop import FakeDesktop, save_flow_on, step, use_default_map


@pytest.fixture
def server(tmp_path):
    made = ApiServer(tmp_path / "user.db", tmp_path / "factory.db", lambda app: FakeDesktop(controls=[]), token="secret-token",
                     schedule_runner=FakeScheduler())
    made.start()
    yield made
    made.stop()


def rows(server):
    status, found, _ = call(server, "/api/knowledge")
    assert status == 200
    return found


def detail(server, name):
    return call(server, f"/api/knowledge/{name}")


def test_one_row_per_step_name_with_its_technologies_tags_and_map(tmp_path, monkeypatch, server):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save as", app="excel.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    db = tmp_path / "user.db"
    save_step(db, step("Save", "Save", app="paint.exe"))
    save_step(db, step("Open", "Open", app="paint.exe"))
    add_tags(db, "Save", ["file"])

    found = {row["name"]: row for row in rows(server)}

    assert list(found) == ["Open", "Save"]  # by name
    assert found["Save"]["tags"] == ["file"]
    assert {t["app"]: t["map"] for t in found["Save"]["technologies"]} == {"excel.exe": "Default knowledge", "paint.exe": "My knowledge"}
    excel = next(t for t in found["Save"]["technologies"] if t["app"] == "excel.exe")
    assert excel["not_confirmed"] is True and excel["state"] == "suspect"
    assert [t["app"] for t in found["Open"]["technologies"]] == ["paint.exe"]


def test_a_step_that_comes_from_a_map_above_says_which_one(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Save", "Save"))
    second = create_map(db, "Project X")
    write_step(second.path, step("Save", "Save", app="excel.exe"))

    [row] = rows(server)

    assert {t["app"]: t["map"] for t in row["technologies"]} == {"paint.exe": "My knowledge", "excel.exe": "Project X"}


def test_a_step_with_a_problem_counts_it_per_technology(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Save", "Save", app="excel.exe"))
    save_step(db, step("Save", "Save", app="paint.exe"))
    reject_step(db, "excel.exe", "Save")
    save_step(db, step("Open", "Open", app="paint.exe", version="0.9"))
    revalidate_changed_versions(db, "paint.exe", "1.0")

    found = {row["name"]: row for row in rows(server)}

    assert found["Save"]["problems"] == 1 and found["Open"]["problems"] == 1


def test_a_private_technologys_steps_show_by_name_and_nothing_read_from_its_screen(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Send message", "Chat with Ana Ruiz", app="telegram.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    mark_private(db, "telegram.exe")
    grant_consent(db, "telegram.exe", "Chat with Ana Ruiz", "click")
    reject_step(db, "telegram.exe", "Send message")
    with closing(sqlite3.connect(db)) as con, con:
        con.execute("UPDATE step_state SET why = ? WHERE name = 'Send message'",
                    ('{"kind": "different_effect", "expected": "Balance 12", "got": "Balance 9", "at": "x"}',))

    listed = rows(server)
    status, one, _ = detail(server, "Send%20message")

    assert listed[0]["name"] == "Send message" and listed[0]["technologies"][0]["private"] is True
    text = json.dumps([listed, one])
    for secret in ("Ana Ruiz", "Balance", "Chat with"):
        assert secret not in text
    [telegram] = one["technologies"]
    assert status == 200 and telegram["private"] is True and telegram["why"] == {"kind": "different_effect"}
    [permission] = telegram["permissions"]
    assert permission["control"] != "Chat with Ana Ruiz" and permission["action"] == "click"


def test_a_step_opens_technology_by_technology_problems_first_with_why(tmp_path, server):
    db = tmp_path / "user.db"
    for app in ("word.exe", "excel.exe", "paint.exe"):
        save_step(db, step("Save", "Save", app=app))
    reject_step(db, "paint.exe", "Save")
    save_step(db, step("Save", "Save", app="mail.exe", version="0.9"))
    revalidate_changed_versions(db, "mail.exe", "1.0")
    add_tags(db, "Save", ["file"])

    status, one, _ = detail(server, "Save")

    assert status == 200 and one["name"] == "Save" and one["tags"] == ["file"] and one["action"] == "click"
    assert [(t["app"], t["state"]) for t in one["technologies"]] == [
        ("paint.exe", "rejected"), ("mail.exe", "to_revalidate"), ("excel.exe", "suspect"), ("word.exe", "suspect")]
    assert one["technologies"][0]["why"] == {"kind": "person"}
    assert one["technologies"][1]["why"] is None


def test_a_permission_says_which_flows_and_steps_stop_without_it(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Send it", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Send two", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Pay", "Pay", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Open", "Open", app="mail.exe"))
    save_flow_on(db, Flow(id="report", nodes=[Node("a", "Open"), Node("b", "Send it")]), "Weekly report", "mail.exe")
    save_flow_on(db, Flow(id="other", nodes=[Node("a", "Open")]), "Only opens", "mail.exe")
    grant_consent(db, "mail.exe", "Send", "click")
    grant_consent(db, "mail.exe", "*", "click")

    _, one, _ = detail(server, "Send%20it")

    [mail] = one["technologies"]
    assert mail["needs_permission"] is True and mail["permitted"] is True
    by_control = {p["control"]: p for p in mail["permissions"]}
    assert by_control["Send"]["stops"] == {"steps": ["Send it", "Send two"], "flows": [{"id": "report", "title": "Weekly report"}]}
    assert by_control["*"]["stops"]["steps"] == ["Pay", "Send it", "Send two"]
    assert by_control["Send"]["for_step"] and by_control["*"]["for_step"]


def test_a_step_that_needs_permission_it_does_not_have_can_be_given_it_and_nothing_else(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Send it", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Open", "Open", app="mail.exe"))
    grant_consent(db, "mail.exe", "Send", "click")
    assert call(server, "/api/consents", "DELETE", {"app": "mail.exe", "control": "Send", "action": "click"})[0] == 200

    [before] = detail(server, "Send%20it")[1]["technologies"]
    assert (before["needs_permission"], before["permitted"], before["permissions"]) == (True, False, [])
    assert before["needs"] == {"control": "Send", "action": "click"}

    assert call(server, "/api/steps/mail.exe/Send%20it/permission", "POST")[0] == 200
    assert {(c.app, c.control, c.action) for c in consents(db)} == {("mail.exe", "Send", "click")}
    [after] = detail(server, "Send%20it")[1]["technologies"]
    assert after["permitted"] is True

    status, refused, _ = call(server, "/api/steps/mail.exe/Open/permission", "POST")  # it needs none: nothing is granted for it
    assert status == 400 and "does not need" in refused["error"]
    assert call(server, "/api/steps/mail.exe/Nothing/permission", "POST")[0] == 404


def test_a_private_steps_permission_is_given_again_without_naming_its_control(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Pay", "Transfer", app="vault.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    mark_private(db, "vault.exe")
    grant_consent(db, "vault.exe", "Transfer", "click")
    [vault] = detail(server, "Pay")[1]["technologies"]
    assert "Transfer" not in json.dumps(vault) and vault["needs"]["action"] == "click"
    taken = {key: vault["permissions"][0][key] for key in ("app", "control", "action")}

    assert call(server, "/api/consents", "DELETE", taken)[0] == 200
    assert call(server, "/api/steps/vault.exe/Pay/permission", "POST")[0] == 200
    assert [(c.control, c.action) for c in consents(db)] == [("Transfer", "click")]


def test_a_blocked_step_of_a_private_technology_is_allowed_again_by_its_name(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Pay", "Transfer", app="vault.exe"))
    mark_private(db, "vault.exe")
    reject_step(db, "vault.exe", "Pay")

    assert call(server, "/api/steps/vault.exe/Pay/restore", "POST")[0] == 200
    assert detail(server, "Pay")[1]["technologies"][0]["state"] != "rejected"


def test_a_technology_is_marked_private_from_its_step(tmp_path, server):
    db = tmp_path / "user.db"
    save_step(db, step("Open", "Open", app="mail.exe"))

    assert call(server, "/api/technologies/mail.exe/private", "POST")[0] == 200

    assert is_private(db, "mail.exe") and detail(server, "Open")[1]["technologies"][0]["private"] is True
    assert call(server, "/api/technologies/mail.exe/private", "POST")[0] == 200  # again: nothing changes
    assert call(server, "/api/technologies/nothing.exe/private", "POST")[0] == 404


def test_a_step_nobody_knows_is_not_found(server):
    assert detail(server, "Nothing")[0] == 404


def test_names_with_a_space_or_a_slash_reach_the_right_step(tmp_path, server):
    save_step(tmp_path / "user.db", step("Copy / paste it", "A", app="My App.v2.exe"))

    status, one, _ = detail(server, "Copy%20%2F%20paste%20it")

    assert status == 200 and one["technologies"][0]["app"] == "My App.v2.exe"


def test_the_old_apps_endpoints_are_gone(server):
    assert call(server, "/api/apps")[0] == 404
    assert call(server, "/api/apps/paint.exe")[0] == 404


def test_listing_900_steps_takes_under_half_a_second(tmp_path, server):
    db = tmp_path / "user.db"
    capture = np.zeros((60, 60, 3), dtype=np.uint8)  # the pixels each step really carries
    for a in range(30):
        for n in range(30):
            save_step(db, step(f"action-{n:02}", "Alpha", app=f"app{a:02}.exe", capture=capture))
    call(server, "/api/knowledge")  # the first call opens the database file

    timings = {}
    for label, path in (("list", "/api/knowledge"), ("open", "/api/knowledge/action-07")):
        began = time.perf_counter()
        status, found, _ = call(server, path)
        timings[label] = time.perf_counter() - began
        assert status == 200 and found

    assert len(rows(server)) == 30
    assert all(seconds < 0.5 for seconds in timings.values()), timings


def test_a_step_that_has_not_worked_here_is_not_tried_whether_it_came_from_a_map_or_was_taught_here(tmp_path, monkeypatch, server):
    from workflow_factory.steps import find_step, record_outcome

    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save as", app="excel.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    db = tmp_path / "user.db"
    save_step(db, step("Mine", "Alpha", app="paint.exe"))

    def untried(name, app):
        [row] = [r for r in rows(server) if r["name"] == name]
        return next(t for t in row["technologies"] if t["app"] == app)["not_tried"]

    assert untried("Save", "excel.exe") is True and untried("Mine", "paint.exe") is True
    assert next(t for t in detail(server, "Mine")[1]["technologies"])["not_tried"] is True
    record_outcome(db, find_step(db, "paint.exe", "Mine"), True)
    assert untried("Mine", "paint.exe") is False
