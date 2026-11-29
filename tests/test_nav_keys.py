"""Navigation keys (arrows, Home, End, Delete) must reach the program as extended keys.

Found live: agent-desktop sends them as plain keys, and with NumLock on Windows reads Shift + arrow as a numeric-pad key and drops
the Shift, so "Select right" only moved the caret. A key with a modifier is sent with the extended flag instead.
"""
import pytest

from workflow_factory.agent_desktop import AgentDesktop, nav_key_events

SHIFT, CTRL, LEFT, RIGHT, HOME, END = 0x10, 0x11, 0x25, 0x27, 0x24, 0x23


def test_shift_right_is_shift_down_extended_right_down_up_shift_up():
    assert nav_key_events("shift+right") == [(SHIFT, False, False), (RIGHT, False, True), (RIGHT, True, True), (SHIFT, True, False)]


def test_two_modifiers_go_down_in_order_and_up_in_reverse():
    assert nav_key_events("ctrl+shift+end") == [
        (CTRL, False, False), (SHIFT, False, False), (END, False, True), (END, True, True), (SHIFT, True, False), (CTRL, True, False)]


@pytest.mark.parametrize("combo", ["left", "home", "ctrl+home", "shift+left"])
def test_every_navigation_key_is_extended(combo):
    events = nav_key_events(combo)
    assert [e for e in events if e[0] in (LEFT, HOME, RIGHT, END)] and all(
        ext for vk, _, ext in events if vk in (LEFT, HOME, RIGHT, END))


@pytest.mark.parametrize("combo", ["backspace", "escape", "tab", "return", "shift+x", "ctrl+a", "q", "shift+bogus"])
def test_other_keys_stay_with_the_cli(combo):
    assert nav_key_events(combo) is None


def test_a_navigation_combo_is_sent_by_us_and_any_other_key_by_the_cli():
    sent, cli = [], []
    desktop = AgentDesktop("notepad.exe", lambda args, stdin: cli.append(args) or '{"ok": true, "data": {}}',
                           settle_seconds=0, send_input=sent.append)
    desktop.press_key("shift+right")
    desktop.press_key("backspace")
    assert sent == [nav_key_events("shift+right")]
    assert cli == [["--headed", "press", "backspace"]]
