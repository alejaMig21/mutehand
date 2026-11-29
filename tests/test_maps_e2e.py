"""Managing the stack of maps on the Knowledge screen (knowledge maps, ticket 04): the list with its switches, the receiving
map, order, a new empty map, a copy, and what each does to the steps the person sees. Driven in the built editor against the real
API, with the stand-in desktop and Windows scheduler. Opt-in: `pytest -m web`."""

import pytest
from knowledge_pages import knowledge_screen, step_row
from test_editor_safety_e2e import CONTRAST
from test_home_e2e import FOCUSED, NO_SIDEWAYS_SCROLL, at_home, home, on_the_flow_screen, put_flow, tab_to

from workflow_factory import find_step, save_step
from workflow_factory.maps import list_maps
from workflow_factory.steps import write_step

from fake_desktop import step

pytestmark = pytest.mark.web

DEFAULT = "Default knowledge"
MINE = "My knowledge"


def a_stack(tmp_path):
    """The default map knows 'open-menu'; the person's first map knows 'save-file' on two programs."""
    write_step(tmp_path / "factory.db", step("open-menu", "Factory menu", origin="factory"))
    save_step(tmp_path / "user.db", step("save-file", "Mine"))
    save_step(tmp_path / "user.db", step("save-file", "Mine", app="excel.exe"))


def maps_screen(page):
    knowledge_screen(page)
    row(page, DEFAULT).wait_for()  # the list has been read


def row(page, name):
    return page.get_by_test_id(f"map-row-{name}")


def switch(page, name):
    return page.get_by_test_id(f"map-switch-{name}")


def names_in_order(page):
    return page.locator("[data-testid^=map-row-]").evaluate_all("els => els.map((e) => e.dataset.testid.slice(8))")


def said(page, words):
    page.get_by_test_id("announce").filter(has_text=words).wait_for()


def test_the_list_marks_the_default_map_then_shows_each_map_with_its_origin_steps_and_switch(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        assert names_in_order(page) == [DEFAULT, MINE]
        default, mine = row(page, DEFAULT).inner_text(), row(page, MINE).inner_text()
        assert "Default map" in default and "1 step" in default and "lowest" in default
        assert "Mine" in mine and "1 step" in mine  # one step, learned on two programs
        assert switch(page, DEFAULT).is_checked() and switch(page, MINE).is_checked()
        assert page.locator("[data-testid^=receiving-]").count() == 1  # exactly one map receives lessons
        assert "Receives lessons" in row(page, MINE).inner_text()


def test_the_switch_is_a_named_switch_the_keyboard_can_flip(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_role("switch", name=DEFAULT).wait_for()

        tab_to(page, f"map-switch-{DEFAULT}")
        page.keyboard.press("Space")

        said(page, "is off.")
        assert not switch(page, DEFAULT).is_checked()
        assert page.evaluate(FOCUSED) == f"map-switch-{DEFAULT}"  # the focus stayed where it was
        assert [m.enabled for m in list_maps(tmp_path / "user.db") if m.origin == "default"] == [False]


def test_switching_the_default_map_off_removes_its_steps_from_knowledge_and_the_node_panel_and_on_brings_them_back(tmp_path):
    a_stack(tmp_path)
    put_flow(tmp_path, "morning", "Morning report", "save-file")
    with home(tmp_path) as (page, _):
        maps_screen(page)
        step_row(page, "open-menu").wait_for()

        switch(page, DEFAULT).click()
        said(page, "is off.")
        step_row(page, "open-menu").wait_for(state="detached")
        assert step_row(page, "save-file").count() == 1
        assert "0 steps" not in row(page, DEFAULT).inner_text() and "1 step" in row(page, DEFAULT).inner_text()  # off, not emptied

        page.get_by_test_id("tab-home").click()
        at_home(page)
        page.get_by_role("button", name="Morning report", exact=True).click()
        on_the_flow_screen(page, "Morning report", 1)
        page.get_by_test_id("palette-save-file").wait_for()
        assert page.get_by_test_id("palette-open-menu").count() == 0  # the panel finds steps in the maps that are on

        page.get_by_test_id("back-home").click()
        at_home(page)
        page.get_by_test_id("tab-knowledge").click()
        maps_screen(page)
        switch(page, DEFAULT).click()
        said(page, "is on.")
        step_row(page, "open-menu").wait_for()

        page.get_by_test_id("tab-home").click()
        page.get_by_role("button", name="Morning report", exact=True).click()
        page.get_by_test_id("palette-open-menu").wait_for()


def test_an_open_step_whose_map_is_switched_off_closes_instead_of_failing(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        step_row(page, "open-menu").click()
        page.get_by_test_id("step-card-open-menu").wait_for()

        switch(page, DEFAULT).click()

        page.get_by_test_id("step-card-open-menu").wait_for(state="detached")
        assert page.get_by_test_id("load-error").count() == 0


def test_a_new_empty_map_is_added_with_the_name_given_and_the_receiving_map_does_not_change(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        page.get_by_test_id("map-new-name").fill("Taxes")
        page.get_by_test_id("map-new").click()

        row(page, "Taxes").wait_for()
        assert names_in_order(page) == [DEFAULT, "Taxes", MINE]  # on top: what it knows wins
        assert "0 steps" in row(page, "Taxes").inner_text()
        assert page.get_by_test_id("map-new-name").input_value() == ""
        assert page.locator("[data-testid^=receiving-]").count() == 1 and "Receives lessons" in row(page, MINE).inner_text()


def test_a_name_already_in_use_is_refused_with_a_reason_and_nothing_is_added(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        page.get_by_test_id("map-new-name").fill(MINE)
        page.get_by_test_id("map-new").click()

        page.get_by_test_id("error").filter(has_text="already").wait_for()
        assert names_in_order(page) == [DEFAULT, MINE]


@pytest.mark.parametrize("source", [DEFAULT, MINE])
def test_copying_a_map_adds_a_copy_that_becomes_the_receiving_map(tmp_path, source):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        page.get_by_test_id(f"map-copy-{source}").click()

        copy = f"{source} copy"
        row(page, copy).wait_for()
        assert names_in_order(page) == [DEFAULT, copy, MINE]
        assert "1 step" in row(page, copy).inner_text()
        assert page.locator("[data-testid^=receiving-]").count() == 1 and "Receives lessons" in row(page, copy).inner_text()
        said(page, "copy")


def test_the_default_map_says_why_it_cannot_be_deleted_or_receive_lessons_and_has_no_such_control(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        words = row(page, DEFAULT).inner_text()
        assert "cannot be deleted" in words and "lessons" in words and "Copy" in words
        assert page.get_by_test_id(f"map-receive-{DEFAULT}").count() == 0
        assert page.get_by_test_id(f"map-up-{DEFAULT}").count() == 0 and page.get_by_test_id(f"map-down-{DEFAULT}").count() == 0


def test_choosing_another_map_to_receive_lessons_moves_the_marker_and_nothing_below_it_shifts(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill("Taxes")
        page.get_by_test_id("map-new").click()
        row(page, "Taxes").wait_for()
        before = {name: row(page, name).bounding_box() for name in names_in_order(page)}

        page.get_by_test_id("map-receive-Taxes").click()

        said(page, "saved in Taxes")
        page.get_by_test_id("receiving-Taxes").wait_for()
        assert page.locator("[data-testid^=receiving-]").count() == 1
        assert {name: row(page, name).bounding_box() for name in names_in_order(page)} == before  # no row moved
        assert [m.name for m in list_maps(tmp_path / "user.db") if m.receiving] == ["Taxes"]


def test_a_map_that_is_off_offers_no_receive_button_and_says_to_switch_it_on(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill("Taxes")
        page.get_by_test_id("map-new").click()
        row(page, "Taxes").wait_for()

        switch(page, "Taxes").click()

        said(page, "is off.")
        assert page.get_by_test_id("map-receive-Taxes").count() == 0
        assert "Switch it on" in row(page, "Taxes").inner_text()


def test_moving_a_map_down_makes_the_other_win_the_same_step_and_the_keyboard_keeps_its_place(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("save-file", "Lower"))
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill("Upper")
        page.get_by_test_id("map-new").click()
        row(page, "Upper").wait_for()
        page.get_by_test_id("map-receive-Upper").click()
        said(page, "saved in Upper")
        save_step(db, step("save-file", "Higher"))
        assert find_step(db, "paint.exe", "save-file").locator.name == "Higher"
        assert page.get_by_test_id("map-up-Upper").get_attribute("aria-disabled") == "true"  # already on top

        tab_to(page, "map-down-Upper")
        page.keyboard.press("Enter")

        said(page, "moved down")
        page.wait_for_function("() => document.activeElement.dataset.testid === 'map-up-Upper'")  # down is now impossible: up has the focus
        assert names_in_order(page) == [DEFAULT, MINE, "Upper"]
        assert find_step(db, "paint.exe", "save-file").locator.name == "Lower"
        assert page.get_by_test_id("map-down-Upper").get_attribute("aria-disabled") == "true"

        page.keyboard.press("Enter")

        said(page, "moved up")
        assert find_step(db, "paint.exe", "save-file").locator.name == "Higher"
        assert names_in_order(page) == [DEFAULT, "Upper", MINE]


@pytest.mark.parametrize("width,height", [(683, 384), (390, 740)])
def test_the_maps_fit_a_narrow_window_with_a_long_name_and_stay_readable(tmp_path, width, height):
    a_stack(tmp_path)
    long = "Quarterly accounting knowledge for the finance team " + "x" * 40
    with home(tmp_path) as (page, _):
        page.set_viewport_size({"width": width, "height": height})
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill(long[:60])
        page.get_by_test_id("map-new").click()
        row(page, long[:60]).wait_for()

        assert page.evaluate(NO_SIDEWAYS_SCROLL)
        assert page.evaluate(CONTRAST) == []
        assert page.evaluate(CONTROLS_FIT, width) == []


CONTROLS_FIT = """(width) => [...document.querySelectorAll(
    '[data-testid=maps] button, [data-testid=maps] input:not([type=checkbox]), [data-testid=maps] .map-switch')].map((b) => {
  const r = b.getBoundingClientRect()
  return [b.innerText.trim() || b.getAttribute('aria-label') || b.dataset.testid, r.left >= 0 && r.right <= width && r.height >= 44]
}).filter(([, fits]) => !fits)"""
