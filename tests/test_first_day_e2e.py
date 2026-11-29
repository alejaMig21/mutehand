"""The first day on Home: what the product is for, the message that starts teaching, the three stages. Opt-in: `pytest -m web`."""

import pytest
from test_editor_safety_e2e import CONTRAST
from test_home_e2e import BUTTONS, FOCUSED, NO_SIDEWAYS_SCROLL, at_home, home, on_the_flow_screen, put_flow, tab_to

from workflow_factory import save_step
from workflow_factory.maps import create_map, list_maps, set_enabled
from workflow_factory.steps import write_step

from fake_desktop import step, use_default_map

pytestmark = pytest.mark.web

SENTENCE = "Show it a computer flow once. Then it does the flow for you."
MESSAGE = "I want to teach you a flow: [what you want done, and in which program]"
# the page's clipboard is replaced: nothing here may reach the person's own clipboard
STAND_IN_CLIPBOARD = """window.__copied = []
Object.defineProperty(navigator, 'clipboard', { value: { writeText: async (text) => { window.__copied.push(text) } } })"""


def first_day(page):
    page.add_init_script(STAND_IN_CLIPBOARD)
    page.reload()
    page.get_by_test_id("first-day").wait_for()


def test_with_nothing_learned_home_says_what_it_is_for_and_how_to_start(tmp_path):
    with home(tmp_path) as (page, _):
        first_day(page)
        page.get_by_role("heading", name=SENTENCE).wait_for()
        assert page.get_by_test_id("chat-text").inner_text() == MESSAGE
        assert page.get_by_test_id("stages").locator("li b").all_inner_texts() == ["Teach", "Choose the steps", "Let it repeat"]
        assert page.get_by_test_id("new-flow").count() == 0 and page.get_by_test_id("no-flows").count() == 0


def test_copy_this_message_copies_it_and_starts_nothing(tmp_path):
    with home(tmp_path) as (page, desktop):
        first_day(page)
        sent = []
        page.on("request", lambda request: sent.append(request.method))
        page.get_by_role("button", name="Copy this message").click()
        page.get_by_text("Copied. Paste it in the chat.").wait_for()
        assert page.evaluate("() => window.__copied") == [MESSAGE]
        assert set(sent) <= {"GET"} and not desktop.clicks


def test_the_first_day_works_with_the_keyboard_alone(tmp_path):
    with home(tmp_path) as (page, _):
        first_day(page)
        tab_to(page, "tab-home")
        for _ in range(10):  # the screens' buttons come first, then the message's own button
            page.keyboard.press("Tab")
            if page.evaluate("() => document.activeElement.textContent.includes('Copy this message')"):
                break
        else:
            raise AssertionError("Copy this message cannot be reached with Tab")
        page.keyboard.press("Enter")
        page.get_by_text("Copied. Paste it in the chat.").wait_for()
        assert page.evaluate("() => window.__copied") == [MESSAGE]


def test_with_actions_learned_and_no_flow_new_flow_is_the_main_button(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    with home(tmp_path) as (page, _):
        page.get_by_test_id("no-flows").wait_for()
        assert page.get_by_test_id("first-day").count() == 0
        button = page.get_by_test_id("new-flow")
        assert button.count() == 1 and "primary" in button.get_attribute("class")
        button.focus()
        page.keyboard.press("Enter")
        on_the_flow_screen(page, "New flow", 0)


def test_an_action_of_the_factory_counts_as_learned(tmp_path):
    write_step(tmp_path / "factory.db", step("open-menu", "Alpha", origin="factory"))
    with home(tmp_path) as (page, _):
        page.get_by_test_id("new-flow").wait_for()
        assert page.get_by_test_id("first-day").count() == 0


def test_the_first_day_gives_way_when_an_action_is_learned_in_another_window(tmp_path):
    with home(tmp_path) as (page, _):
        page.get_by_test_id("first-day").wait_for()
        save_step(tmp_path / "user.db", step("open-menu", "Alpha"))  # the tutor, in a chat
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        page.get_by_test_id("new-flow").wait_for()
        assert page.get_by_test_id("first-day").count() == 0


def test_a_person_with_flows_sees_neither_the_first_day_nor_the_empty_state(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    put_flow(tmp_path, "morning", "Morning report", "open-menu")
    with home(tmp_path) as (page, _):
        page.get_by_test_id("flow-morning").wait_for()
        assert page.get_by_test_id("first-day").count() == 0 and page.get_by_test_id("no-flows").count() == 0
        assert page.get_by_test_id("new-flow").count() == 1
        at_home(page)


@pytest.mark.parametrize("width,height", [(1280, 800), (683, 384), (390, 740)])
@pytest.mark.parametrize("learned", [False, True])
def test_the_first_day_fits_a_narrow_window_and_stays_readable(tmp_path, width, height, learned):
    if learned:
        save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    with home(tmp_path) as (page, _):
        page.set_viewport_size({"width": width, "height": height})
        page.get_by_test_id("no-flows" if learned else "first-day").wait_for()
        assert page.evaluate(NO_SIDEWAYS_SCROLL)
        assert page.evaluate(BUTTONS, width) == []
        assert page.evaluate(CONTRAST) == []
        assert page.evaluate(FOCUSED) in (None, "")  # nothing grabbed the focus


def the_persons_map(tmp_path):
    return next(m for m in list_maps(tmp_path / "user.db") if m.origin == "mine")


def test_a_step_in_the_default_map_alone_offers_new_flow_and_it_opens_the_flow_screen(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("open-menu", "Alpha", origin="factory"))
    use_default_map(monkeypatch, default)
    with home(tmp_path) as (page, _):
        page.get_by_test_id("new-flow").wait_for()
        assert page.get_by_test_id("first-day").count() == 0
        page.get_by_test_id("new-flow").click()
        on_the_flow_screen(page, "New flow", 0)


def test_an_enabled_map_with_no_step_keeps_the_message_for_the_chat(tmp_path):
    create_map(tmp_path / "user.db", "Empty one")
    with home(tmp_path) as (page, _):
        page.get_by_test_id("first-day").wait_for()
        assert page.get_by_test_id("new-flow").count() == 0


def test_with_every_map_off_the_first_day_shows_the_message_and_no_new_flow(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    set_enabled(tmp_path / "user.db", the_persons_map(tmp_path).id, False)
    with home(tmp_path) as (page, _):
        page.get_by_test_id("first-day").wait_for()
        assert page.get_by_test_id("new-flow").count() == 0 and page.get_by_test_id("no-flows").count() == 0


def test_turning_a_map_off_and_on_changes_the_first_day_without_a_reload(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    mine = the_persons_map(tmp_path)
    with home(tmp_path) as (page, _):
        page.get_by_test_id("new-flow").wait_for()
        page.evaluate("() => { window.__same_page = true }")
        set_enabled(tmp_path / "user.db", mine.id, False)
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        page.get_by_test_id("first-day").wait_for()
        assert page.get_by_test_id("new-flow").count() == 0
        set_enabled(tmp_path / "user.db", mine.id, True)
        page.evaluate("() => window.dispatchEvent(new Event('focus'))")
        page.get_by_test_id("new-flow").wait_for()
        assert page.evaluate("() => window.__same_page") is True  # the page was never reloaded


def test_a_map_turned_off_while_on_knowledge_is_seen_on_the_first_day_back_home(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    with home(tmp_path) as (page, _):
        page.get_by_test_id("new-flow").wait_for()
        page.get_by_test_id("tab-knowledge").click()
        set_enabled(tmp_path / "user.db", the_persons_map(tmp_path).id, False)
        page.get_by_test_id("tab-home").click()
        page.get_by_test_id("first-day").wait_for()
        assert page.get_by_test_id("new-flow").count() == 0


def test_new_flow_on_the_first_day_is_reached_and_pressed_with_the_keyboard(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    with home(tmp_path) as (page, _):
        page.get_by_test_id("new-flow").wait_for()
        tab_to(page, "new-flow")
        page.keyboard.press("Enter")
        on_the_flow_screen(page, "New flow", 0)
