"""Two generic step actions: set_value replaces a field's value, and a click can be physical at a point of its control."""

from dataclasses import replace

import pytest
from test_agent_desktop_adapter import FakeRunner, ok
from test_mcp_server import ask, payload

from workflow_factory import Flow, Locator, Node, find_step, list_doubts, run_flow, save_step, teach_step
from workflow_factory.agent_desktop import AgentDesktop
from workflow_factory.consent import grant_consent
from workflow_factory.desktop import Control
from workflow_factory.mcp_server import build_server

from fake_desktop import FakeDesktop, button, field, pane, step

NAME = Locator("textfield", "File name")
CANVAS = Locator("pane", "Canvas")


def writer(**kw):
    return FakeDesktop(controls=[field("File name"), button("Save"), button("Send")], **kw)


def flow(text="report.docx"):
    return Flow(id="f", nodes=[Node("n1", "Name", fields={"text": {"value": text}})])


def run(user_db, desktop, the_flow):
    return run_flow(the_flow, desktop=desktop, user_db=user_db)


def save_set_value(user_db, control_name="File name", role="textfield"):
    save_step(user_db, replace(step("Name", control_name, action="set_value"), locator=Locator(role, control_name)))


# --- set_value ---------------------------------------------------------------------------------------------

def test_a_set_value_step_replaces_what_the_field_held_without_typing(tmp_path):
    user_db, fake = tmp_path / "user.db", writer()
    fake.texts["File name"] = "Doc1.docx"
    save_set_value(user_db)

    result = run(user_db, fake, flow())

    assert result.status == "finished"
    assert fake.read_text(Control("textfield", "File name")) == "report.docx"  # replaced, not appended
    assert fake.values == [("File name", "report.docx")] and fake.typed == [] and fake.pressed == []


def test_a_set_value_node_without_a_text_does_not_start(tmp_path):
    user_db, fake = tmp_path / "user.db", writer()
    save_set_value(user_db)

    result = run(user_db, fake, Flow(id="f", nodes=[Node("n1", "Name")]))

    assert result.blocked == {"n1": "missing_input"} and fake.values == []


def test_a_set_value_on_a_cell_is_refused_when_taught_and_when_run(tmp_path):
    user_db = tmp_path / "user.db"
    fake = FakeDesktop(controls=[Control(role="cell", name="B2")])

    taught = teach_step(user_db, fake, "Name", Locator("cell", "B2"), "set_value")
    save_set_value(user_db, "B2", "cell")  # a step saved or imported before teaching refused it
    ran = run(user_db, fake, flow())

    assert taught == {"status": "cell_requires_paste_text"}
    assert ran.blocked == {"n1": "cell_requires_paste_text"} and fake.values == []


def test_teaching_set_value_only_proves_the_control_and_writes_nothing(tmp_path):
    user_db, fake = tmp_path / "user.db", writer()
    fake.fail_on = {"File name"}

    result = teach_step(user_db, fake, "Name", NAME, "set_value")

    assert result["status"] == "saved"
    assert fake.values == [] and fake.clicks == [] and fake.typed == []
    assert find_step(user_db, "paint.exe", "Name").effect == ""


def test_set_value_follows_the_consent_and_naming_rules_of_type_value(tmp_path):
    user_db, fake = tmp_path / "user.db", writer()
    fake._controls.append(field("Send to"))
    send = Locator("textfield", "Send to")

    named = teach_step(user_db, fake, "Name paint", NAME, "set_value")
    asked = teach_step(user_db, fake, "Address", send, "set_value")
    grant_consent(user_db, "paint.exe", "Send to", "set_value")

    assert named["status"] == "name_has_technology"
    assert asked["status"] == "consent_required" and fake.values == []
    assert teach_step(user_db, fake, "Address", send, "set_value")["status"] == "saved"


def test_the_action_kind_of_a_step_name_holds_for_set_value(tmp_path):
    user_db = tmp_path / "user.db"
    teach_step(user_db, writer(), "Name", NAME, "set_value")

    refused = teach_step(user_db, writer(app="word.exe"), "Name", NAME, "type_value")

    assert refused["status"] == "action_differs"


def test_the_adapter_sets_a_value_through_stdin_in_one_call_and_never_inserts():
    runner = FakeRunner(ok({}))

    AgentDesktop("word.exe", runner, settle_seconds=0).set_value(Control("edit", "File name", ref="@s1:e2"), "new name")

    assert runner.calls == [(["set-value", "@s1:e2", "--stdin"], "new name")]


def test_set_value_is_taught_through_the_mcp_tool(tmp_path):
    fake = writer()
    server = build_server(tmp_path / "user.db", lambda app: fake)

    result = ask(server, "teach_step", {"app": "paint.exe", "name": "Name", "role": "textfield",
                                        "control_name": "File name", "action": "set_value"})

    assert payload(result)["status"] == "saved" and fake.values == []


# --- a physical click at a point ---------------------------------------------------------------------------

def desktop():
    return FakeDesktop(controls=[pane("Canvas", 100, 100, 200, 100), button("Save")])


def clicks_at(fake):
    return [call for call in fake.calls if call[0] == "click_at"]


def test_a_click_with_a_point_is_taught_physically_and_replayed_at_the_same_point(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()

    result = teach_step(user_db, fake, "Open menu", CANVAS, "click", point=(0.25, 0.5))
    saved = find_step(user_db, "paint.exe", "Open menu")
    replay = desktop()
    ran = run(user_db, replay, Flow(id="f", nodes=[Node("n1", "Open menu")]))

    assert result["status"] == "saved" and clicks_at(fake) == [("click_at", "Canvas", 0.25, 0.5)] and fake.clicks == []
    assert (saved.derived.fx, saved.derived.fy, saved.derived.anchor) == (0.25, 0.5, CANVAS)
    assert ran.status == "finished" and clicks_at(replay) == [("click_at", "Canvas", 0.25, 0.5)] and replay.clicks == []
    assert saved.uses_physical_input


@pytest.mark.parametrize("extra", [
    dict(point=(1.2, 0.5)), dict(point=(0.5, -0.1)), dict(point=(float("nan"), 0.5)), dict(point=(0.5,)),
    dict(point=(0.5, 0.5), to_point=(0.5, 0.5)), dict(point=(0.5, 0.5), to=Locator("button", "Save")),
    dict(to_point=(0.5, 0.5))])
def test_a_bad_click_point_is_refused_before_the_app_is_touched(tmp_path, extra):
    user_db, fake = tmp_path / "user.db", desktop()

    result = teach_step(user_db, fake, "Open menu", CANVAS, "click", **extra)

    assert result["status"] == "invalid_point"
    assert fake.calls == [] and find_step(user_db, "paint.exe", "Open menu") is None


def test_a_plain_click_is_still_semantic(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()

    teach_step(user_db, fake, "Save it", Locator("button", "Save"))

    assert fake.clicks and clicks_at(fake) == []


def test_a_physical_click_is_never_taught_while_the_program_is_not_in_front(tmp_path):
    user_db, fake = tmp_path / "user.db", desktop()
    fake.foreground = "word.exe"

    result = teach_step(user_db, fake, "Open menu", CANVAS, "click", point=(0.5, 0.5))

    assert result == {"status": "wrong_window"}
    assert clicks_at(fake) == [] and find_step(user_db, "paint.exe", "Open menu") is None


def test_a_physical_click_is_never_sent_by_a_run_while_the_program_is_not_in_front(tmp_path):
    user_db = tmp_path / "user.db"
    teach_step(user_db, desktop(), "Open menu", CANVAS, "click", point=(0.5, 0.5))
    fake = desktop()
    fake.foreground = "word.exe"

    result = run(user_db, fake, Flow(id="f", nodes=[Node("n1", "Open menu")]))

    assert result.status == "stopped" and result.blocked == {"n1": "wrong_window"}
    assert clicks_at(fake) == [] and [d.detail for d in list_doubts(user_db)] == ["wrong_window"]


def test_a_plain_semantic_click_does_not_look_at_the_foreground(tmp_path):
    user_db = tmp_path / "user.db"
    teach_step(user_db, desktop(), "Save it", Locator("button", "Save"))
    fake = desktop()
    fake.foreground = "word.exe"

    result = run(user_db, fake, Flow(id="f", nodes=[Node("n1", "Save it")]))

    assert result.status == "finished" and fake.clicks


def test_a_click_with_a_point_is_taught_through_the_mcp_tool(tmp_path):
    fake = desktop()
    server = build_server(tmp_path / "user.db", lambda app: fake)
    args = {"app": "paint.exe", "name": "Open menu", "role": "pane", "control_name": "Canvas", "action": "click"}

    saved = payload(ask(server, "teach_step", {**args, "point": [0.1, 0.9]}))
    bad = payload(ask(server, "teach_step", {**args, "name": "Open menu 2", "point": [3, 0.9]}))

    assert saved["status"] == "saved" and clicks_at(fake) == [("click_at", "Canvas", 0.1, 0.9)]
    assert bad["status"] == "invalid_point"
