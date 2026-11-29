"""A control that only changed its label is not something that appeared or went away.

Found live in Word: after Italic, clicking Bold turns the toolbar's "Undo Italic" into "Undo Bold", which counted as a new control
(effect "revealed") and stopped the flow with effect_mismatch, only when another command had run before.
"""
from workflow_factory.desktop import Control
from workflow_factory.flow import Effect, effect_of


def button(name):
    return Control("button", name)


def test_a_label_that_changed_is_no_change():
    assert effect_of({button("Undo Italic"), button("Bold")}, {button("Undo Bold"), button("Bold")}) is Effect.NO_CHANGE


def test_a_new_control_is_still_revealed_and_a_gone_one_still_closed():
    assert effect_of({button("Bold")}, {button("Bold"), button("OK")}) is Effect.REVEALED
    assert effect_of({button("Bold"), button("OK")}, {button("Bold")}) is Effect.CLOSED_DIALOG


def test_a_rename_next_to_something_new_is_still_revealed():
    before = {button("Undo Italic")}
    after = {button("Undo Bold"), Control("dialog", "Font")}
    assert effect_of(before, after) is Effect.REVEALED


def test_the_role_decides_what_a_rename_is():
    assert effect_of({Control("button", "Close")}, {Control("textfield", "Name")}) is Effect.REVEALED
