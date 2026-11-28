import json

import pytest
from test_mcp_server import ask, payload

from workflow_factory import Flow, Locator, Node, find_step, run_flow, teach_step
from workflow_factory.consent import grant_consent
from workflow_factory.mcp_server import build_server

from fake_desktop import FakeDesktop, button, icon, pane

CANVAS = Locator("pane", "Canvas")
BIN = Locator("icon", "Recycle Bin")
FLOW = Flow(nodes=[Node(id="n1", step="Move")])


def desktop():
    return FakeDesktop(controls=[pane("Canvas", 0, 0, 800, 600), icon("Recycle Bin", 700, 500, 50, 50),
                                 button("Save"), button("Send")])


def drags(fake):
    return [call for call in fake.calls if call[0] == "drag"]


def test_a_drag_inside_one_control_is_taught_and_replayed_with_the_same_points(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()

    result = teach_step(user_db, fake, "Move", CANVAS, "drag", point=(0.1, 0.2), to_point=(0.8, 0.9))

    assert result["status"] == "saved"
    assert drags(fake) == [("drag", "Canvas", (0.1, 0.2), "Canvas", (0.8, 0.9))]
    replay = FakeDesktop(controls=[pane("Canvas", 0, 0, 800, 600)])
    assert run_flow(FLOW, desktop=replay, user_db=user_db).stopped is None
    assert drags(replay) == drags(fake)


def test_a_drag_from_one_control_to_another_is_taught_and_replayed(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()

    result = teach_step(user_db, fake, "Move", CANVAS, "drag", point=(0.5, 0.5), to=BIN, to_point=(0.5, 0.5))

    assert result["status"] == "saved"
    stored = find_step(user_db, None, "paint.exe", "Move")
    assert stored.drag_to.locator == BIN
    replay = FakeDesktop(controls=[pane("Canvas", 0, 0, 800, 600), icon("Recycle Bin", 700, 500, 50, 50)])
    assert run_flow(FLOW, desktop=replay, user_db=user_db).stopped is None
    assert drags(replay) == [("drag", "Canvas", (0.5, 0.5), "Recycle Bin", (0.5, 0.5))]


@pytest.mark.parametrize("point, to_point", [
    ((1.2, 0.5), (0.5, 0.5)), ((0.5, -0.1), (0.5, 0.5)), ((0.5, 0.5), (0.5, 2)),
    ((float("nan"), 0.5), (0.5, 0.5)), (None, (0.5, 0.5)), ((0.5, 0.5), None)])
def test_a_bad_or_missing_point_is_refused_before_the_app_is_touched(tmp_path, point, to_point):
    user_db, fake = tmp_path / "user.db", desktop()

    result = teach_step(user_db, fake, "Move", CANVAS, "drag", point=point, to_point=to_point)

    assert result["status"] == "invalid_point" and "fraction" in result["message"]
    assert fake.calls == []
    assert find_step(user_db, None, "paint.exe", "Move") is None


def test_a_missing_source_or_destination_is_refused_and_nothing_is_dragged(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()

    no_source = teach_step(user_db, fake, "Move", Locator("pane", "Gone"), "drag", point=(0.1, 0.1), to_point=(0.2, 0.2))
    no_target = teach_step(user_db, fake, "Move", CANVAS, "drag", point=(0.1, 0.1),
                           to=Locator("icon", "Gone"), to_point=(0.2, 0.2))

    assert no_source["status"] == "control_not_found" and no_target["status"] == "destination_not_found"
    assert drags(fake) == [] and find_step(user_db, None, "paint.exe", "Move") is None


def test_points_given_to_an_action_that_is_not_a_drag_are_refused(tmp_path):
    fake = desktop()

    result = teach_step(tmp_path / "user.db", fake, "Press", Locator("button", "Save"), "click", point=(0.1, 0.1))

    assert result["status"] == "invalid_point" and not fake.clicks


def test_the_naming_and_consent_rules_hold_for_a_drag(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()

    named = teach_step(user_db, fake, "Move paint", CANVAS, "drag", point=(0.1, 0.1), to_point=(0.2, 0.2))
    onto_send = dict(to=Locator("button", "Send"), point=(0.1, 0.1), to_point=(0.5, 0.5))
    consent = teach_step(user_db, fake, "Hand over", CANVAS, "drag", **onto_send)

    assert named["status"] == "name_has_technology"
    assert consent["status"] == "consent_required" and drags(fake) == []
    grant_consent(user_db, "paint.exe", "Canvas", "drag")
    assert teach_step(user_db, fake, "Hand over", CANVAS, "drag", **onto_send)["status"] == "saved"


def test_a_drag_is_taught_through_the_mcp_tool_with_points_and_a_destination(tmp_path):
    fake = desktop()
    server = build_server(tmp_path / "user.db", lambda app: fake)

    result = ask(server, "teach_step", {
        "app": "paint.exe", "name": "Move", "role": "pane", "control_name": "Canvas", "action": "drag",
        "point": [0.25, 0.75], "to_role": "icon", "to_control_name": "Recycle Bin", "to_point": [0.5, 0.5]})
    bad = ask(server, "teach_step", {
        "app": "paint.exe", "name": "Move2", "role": "pane", "control_name": "Canvas", "action": "drag",
        "point": [2, 0.75], "to_point": [0.5, 0.5]})

    assert payload(result)["status"] == "saved"
    assert drags(fake) == [("drag", "Canvas", (0.25, 0.75), "Recycle Bin", (0.5, 0.5))]
    assert payload(bad)["status"] == "invalid_point" and "Canvas" not in json.dumps(payload(bad))
