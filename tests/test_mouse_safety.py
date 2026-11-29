"""A physical mouse action (a click at a point, a drag) is never sent unless the step's program is in front."""

from dataclasses import replace

import pytest

from workflow_factory import Flow, Locator, Node, run_flow, save_step, teach_step
from workflow_factory.steps import Derived, Endpoint

from fake_desktop import FakeDesktop, pane, step

CANVAS = Locator("pane", "Canvas")
MOUSE_CALLS = ("click_at", "drag", "click")


def desktop(foreground="paint.exe"):
    fake = FakeDesktop(controls=[pane("Canvas", 100, 100, 200, 100)])
    fake.foreground = foreground
    return fake


def mouse(fake):
    return [call for call in fake.calls if call[0] in MOUSE_CALLS]


def stored(action):
    """A taught step of that action whose geometry is a derived point (and a drag target for a drag)."""
    base = replace(step("Act", "Canvas", action=action), locator=CANVAS, derived=Derived(CANVAS, 0.5, 0.5))
    if action == "drag":
        base = replace(base, drag_to=Endpoint(CANVAS, Derived(CANVAS, 0.9, 0.9)))
    return base


@pytest.mark.parametrize("action", ["click", "select", "drag"])
def test_a_run_sends_no_mouse_action_while_the_program_is_not_in_front(tmp_path, action):
    user_db, fake = tmp_path / "user.db", desktop("word.exe")
    save_step(user_db, stored(action))

    result = run_flow(Flow(id="f", nodes=[Node("n1", "Act")]), desktop=fake, user_db=user_db)

    assert result.status == "stopped" and result.blocked == {"n1": "wrong_window"}
    assert mouse(fake) == []


@pytest.mark.parametrize("action", ["click", "select", "drag"])
def test_a_run_still_acts_when_the_program_is_in_front(tmp_path, action):
    user_db, fake = tmp_path / "user.db", desktop()
    save_step(user_db, stored(action))

    result = run_flow(Flow(id="f", nodes=[Node("n1", "Act")]), desktop=fake, user_db=user_db)

    assert result.status == "finished" and mouse(fake) != []


@pytest.mark.parametrize(("action", "kw"), [("click", {"point": (0.5, 0.5)}),
                                            ("drag", {"point": (0.1, 0.1), "to_point": (0.9, 0.9)})])
def test_teaching_sends_no_mouse_action_while_the_program_is_not_in_front(tmp_path, action, kw):
    user_db, fake = tmp_path / "user.db", desktop("word.exe")

    result = teach_step(user_db, fake, "Act", CANVAS, action, **kw)

    assert result == {"status": "wrong_window"}
    assert mouse(fake) == []
