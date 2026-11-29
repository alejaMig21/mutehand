"""The Knowledge screen (knowledge maps, ticket 03), which replaces Apps: the steps with the node panel's one filter, a step opened
technology by technology (its state, permissions to take back and give again, blocked and allowed again, what to do when a
program was updated, the private mark), and the cards on Home that lead there. Driven in the built editor against the real API,
with the stand-in desktop and Windows scheduler. Opt-in: `pytest -m web`."""

import pytest
from knowledge_pages import knowledge_screen, open_step, step_row, technology
from test_canvas_e2e import stub_clipboard
from test_editor_safety_e2e import CONTRAST
from test_home_e2e import NO_SIDEWAYS_SCROLL, home, put_flow
from test_market2_e2e import reread

from workflow_factory import Sensitivity, grant_consent, reject_step, run_flow, save_step
from workflow_factory.consent import consents
from workflow_factory.maps import copy_map, create_map, list_maps, set_enabled
from workflow_factory.steps import (
    add_tags,
    list_steps,
    record_app_name,
    record_outcome,
    revalidate_changed_versions,
    step_report,
    write_step,
)
from workflow_factory.tutor import is_private, mark_private

from fake_desktop import FakeDesktop, step, use_default_map

pytestmark = pytest.mark.web


def state_of(db, name, app="paint.exe"):
    return step_report(db, next(s for s in list_steps(db) if s.name == name and s.app == app))["state"]


def twenty_five(db):
    for n in range(25):
        save_step(db, step(f"Step {n:02}", "Alpha", app="excel.exe"))


def name_excel(db):
    record_app_name(db, FakeDesktop(controls=[], app="excel.exe", product_name="Microsoft Excel").app_key())


def test_with_25_steps_the_first_rows_show_and_show_more_adds_the_rest(tmp_path):
    twenty_five(tmp_path / "user.db")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        assert page.title() == "Knowledge · Mutehand"
        step_row(page, "Step 00").wait_for()
        assert page.locator("[data-testid^=step-row-]").count() == 14
        more = page.get_by_test_id("knowledge-show-more")
        assert more.inner_text().strip() == "Show 11 more steps"

        more.click()

        assert page.locator("[data-testid^=step-row-]").count() == 25
        more.wait_for(state="detached")


def test_typing_a_program_lists_its_steps_and_typing_a_name_lists_every_step_of_that_name(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Save", "A", app="excel.exe"))
    save_step(db, step("Save", "A", app="paint.exe"))
    save_step(db, step("Open", "A", app="excel.exe"))
    save_step(db, step("Print", "A", app="word.exe"))
    add_tags(db, "Print", ["file"])
    name_excel(db)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        step_row(page, "Print").wait_for()
        search = page.get_by_test_id("knowledge-search")

        search.fill("Excel")  # the program, by the name on screen
        step_row(page, "Print").wait_for(state="detached")
        assert page.locator("[data-testid^=step-row-]").count() == 2 and step_row(page, "Open").count() == 1

        search.fill("save")  # a name: one row for it, whatever the programs
        step_row(page, "Open").wait_for(state="detached")
        assert page.locator("[data-testid^=step-row-]").count() == 1
        assert "Excel" in step_row(page, "Save").inner_text() and "Paint" in step_row(page, "Save").inner_text()

        search.fill("FILE")  # a tag, in capitals
        step_row(page, "Print").wait_for()
        assert page.locator("[data-testid^=step-row-]").count() == 1

        search.fill("zzz nothing")
        page.get_by_test_id("knowledge-none").wait_for()
        assert "zzz nothing" in page.get_by_test_id("knowledge-none").inner_text()
        search.fill("")
        step_row(page, "Open").wait_for()


def test_a_row_says_which_programs_tags_and_map_a_step_comes_from(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save as", app="excel.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    db = tmp_path / "user.db"
    save_step(db, step("Save", "Save", app="paint.exe"))
    add_tags(db, "Save", ["file"])
    second = create_map(db, "Project X")
    write_step(second.path, step("Save", "Save", app="word.exe"))
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        words = step_row(page, "Save").inner_text()
        assert "Excel, Paint, Word" in words and "Tags: file" in words
        assert "From " in words and "Default knowledge" in words and "My knowledge" in words and "Project X" in words


def test_a_step_opens_program_by_program_with_its_state_blocked_first_and_the_map_it_comes_from(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save as", app="excel.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    db = tmp_path / "user.db"
    save_step(db, step("Save", "Save", app="paint.exe"))
    save_step(db, step("Save", "Save", app="word.exe"))
    reject_step(db, "word.exe", "Save")
    name_excel(db)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        assert "1 needs attention" in step_row(page, "Save").inner_text()
        card = open_step(page, "Save")
        order = [t.get_attribute("data-testid") for t in card.locator("[data-testid^=tech-]").all()]
        assert order == ["tech-word.exe", "tech-excel.exe", "tech-paint.exe"]  # what needs the person first, then by program
        assert card.get_by_test_id("state-word.exe").inner_text() == "Blocked"
        assert card.get_by_test_id("state-paint.exe").inner_text() == "Not tried on this computer yet"
        excel = technology(card, "excel.exe")
        assert "Microsoft Excel" in excel.inner_text() and ".exe" not in card.inner_text()
        assert "From Default knowledge" in excel.inner_text()
        assert excel.get_by_test_id("state-excel.exe").inner_text() == "Not tried on this computer yet"
        assert excel.get_by_test_id("not-confirmed-excel.exe").is_visible()
        assert technology(card, "paint.exe").get_by_test_id("not-confirmed-paint.exe").count() == 0
        assert "From My knowledge" in technology(card, "paint.exe").inner_text()


def test_a_copy_of_the_default_map_keeps_the_mark_until_a_step_has_worked_here(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save as", app="excel.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    db = tmp_path / "user.db"
    copy = copy_map(db, next(m for m in list_maps(db) if m.origin == "default").id, "Excel copy")
    set_enabled(db, next(m for m in list_maps(db) if m.origin == "default").id, False)  # the copy is where the step comes from
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Save")
        excel = technology(card, "excel.exe")
        assert f"From {copy.name}" in excel.inner_text()
        assert excel.get_by_test_id("state-excel.exe").inner_text() == "Not tried on this computer yet"

        record_outcome(db, next(s for s in list_steps(db) if s.name == "Save"), True)
        step_row(page, "Save").click()  # close the detail and open it again: it is read anew
        page.get_by_test_id("step-card-Save").wait_for(state="detached")
        card = open_step(page, "Save")

        assert technology(card, "excel.exe").get_by_test_id("not-confirmed-excel.exe").count() == 0


def test_a_blocked_step_says_why_and_is_allowed_again_in_place_without_moving_the_others(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Save", "Save", app="paint.exe"))
    save_step(db, step("Save", "Save", app="word.exe"))
    reject_step(db, "word.exe", "Save")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Save")
        blocked = card.get_by_test_id("blocked-word.exe")
        assert "You blocked it." in blocked.inner_text()
        before = technology(card, "paint.exe").bounding_box()["y"] - technology(card, "word.exe").bounding_box()["y"]

        card.get_by_test_id("allow-again-word.exe").click()

        allowed = card.get_by_test_id("allowed-word.exe")
        allowed.wait_for()
        assert "allowed again" in allowed.inner_text() and "allowed again" in page.get_by_test_id("announce").inner_text()
        assert state_of(db, "Save", "word.exe") != "rejected"
        reread(page, "/api/knowledge")
        order = [t.get_attribute("data-testid") for t in card.locator("[data-testid^=tech-]").all()]
        assert order == ["tech-word.exe", "tech-paint.exe"]  # the list stays where it was
        assert technology(card, "paint.exe").bounding_box()["y"] - technology(card, "word.exe").bounding_box()["y"] <= before + 40
        assert "Not tried on this computer yet" in card.get_by_test_id("state-word.exe").inner_text()


def test_a_step_to_learn_again_after_an_update_says_so_and_gives_the_message_with_a_copy_button(tmp_path):
    db = tmp_path / "user.db"
    for n in range(10):
        save_step(db, step(f"Step {n}", "Alpha", app="excel.exe", version="0.9"))
    revalidate_changed_versions(db, "excel.exe", "1.0")
    name_excel(db)
    with home(tmp_path) as (page, _):
        stub_clipboard(page)
        knowledge_screen(page)
        assert "1 needs attention" in step_row(page, "Step 3").inner_text()
        card = open_step(page, "Step 3")
        relearn = card.get_by_test_id("relearn-excel.exe")
        assert "Microsoft Excel was updated" in relearn.inner_text() and "learned again" in relearn.inner_text()
        assert card.get_by_test_id("state-excel.exe").inner_text() == "Has to be learned again after an update"

        card.get_by_test_id("message-relearn-excel.exe").click()

        assert card.get_by_test_id("chat-message").count() == 1
        message = card.get_by_test_id("chat-text").inner_text()
        assert "Microsoft Excel was updated and its steps have to be learned again" in message
        assert ".exe" not in message and "Claude Code" not in message and "folder" not in message
        card.get_by_role("button", name="Copy this message").click()
        page.get_by_text("Copied. Paste it in the chat.").wait_for()
        assert page.evaluate("() => window.copied") == message


def mail_with_a_permission(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Open inbox", "Inbox", app="mail.exe"))
    put_flow(tmp_path, "weekly", "Weekly report", "Open inbox", "Send", app="mail.exe")
    grant_consent(db, "mail.exe", "Send", "click")
    grant_consent(db, "mail.exe", "Reply", "click")
    grant_consent(db, "word.exe", "Send", "click")
    return db


def test_taking_a_permission_back_asks_first_says_what_stops_removes_only_that_consent_and_can_be_given_again(tmp_path):
    db = mail_with_a_permission(tmp_path)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Send")
        permission = card.get_by_test_id("permission-mail.exe-Send-click")
        assert "Press “Send”" in permission.inner_text()
        assert card.get_by_test_id("give-mail.exe").count() == 0

        permission.get_by_role("button", name="Take back").click()
        asked = card.get_by_test_id("take-back-ask")
        assert "This flow will stop: “Weekly report”" in asked.inner_text()
        assert "The step “Send” will not run without it." in asked.inner_text()
        assert "give it again here" in asked.inner_text()
        assert len(consents(db)) == 3  # nothing happened yet

        asked.get_by_role("button", name="Keep it").click()
        asked.wait_for(state="detached")
        assert len(consents(db)) == 3

        permission.get_by_role("button", name="Take back").click()
        card.get_by_test_id("take-back-yes").click()

        permission.wait_for(state="detached")
        assert {(c.app, c.control) for c in consents(db)} == {("mail.exe", "Reply"), ("word.exe", "Send")}
        assert "taken back" in page.get_by_test_id("announce").inner_text().lower()
        assert card.get_by_test_id("permission-mail.exe-Reply-click").count() == 1
        give = card.get_by_test_id("give-mail.exe")
        give.wait_for()
        assert "Not allowed yet" in give.inner_text() and "Press “Send”" in give.inner_text()

        give.get_by_role("button", name="Give permission").click()
        assert "It will Press “Send” without asking you each time." in card.get_by_test_id("give-ask").inner_text()
        assert ("mail.exe", "Send", "click") not in {(c.app, c.control, c.action) for c in consents(db)}  # the question first
        card.get_by_test_id("give-yes").click()

        card.get_by_test_id("permission-mail.exe-Send-click").wait_for()
        assert give.count() == 0
        assert {(c.app, c.control) for c in consents(db)} == {("mail.exe", "Send"), ("mail.exe", "Reply"), ("word.exe", "Send")}
        assert "Permission given" in page.get_by_test_id("announce").inner_text()


def test_escape_leaves_the_take_back_and_give_questions_without_changing_anything(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Pay", "Pay", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    grant_consent(db, "mail.exe", "Send", "click")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Send")
        card.get_by_role("button", name="Take back").click()
        card.get_by_test_id("take-back-ask").wait_for()
        assert page.evaluate("document.activeElement.dataset.testid") == "take-back-no"  # the safe answer has the focus
        page.keyboard.press("Escape")
        card.get_by_test_id("take-back-ask").wait_for(state="detached")
        assert len(consents(db)) == 1
        assert page.evaluate("document.activeElement.dataset.testid") == "take-back-mail.exe-Send-click"  # the focus is where it was

        step_row(page, "Send").click()  # a step that needs a permission nobody gave offers it, with the same way out
        card = open_step(page, "Pay")
        card.get_by_role("button", name="Give permission").click()
        card.get_by_test_id("give-ask").wait_for()
        page.keyboard.press("Escape")
        card.get_by_test_id("give-ask").wait_for(state="detached")
        assert len(consents(db)) == 1


def test_a_step_with_no_permission_given_says_so_in_plain_words_and_offers_nothing_to_take_back(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Open", "A", app="excel.exe"))
    save_step(db, step("Send", "Send", app="mail.exe"))
    grant_consent(db, "mail.exe", "Send", "click")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Open")
        assert "You have not given it any permission" in card.get_by_test_id("no-permissions-excel.exe").inner_text()
        assert card.get_by_role("button", name="Take back").count() == 0
        assert card.get_by_role("button", name="Give permission").count() == 0  # it needs none

        card = open_step(page, "Send")
        card.get_by_role("button", name="Take back").wait_for()
        assert "You have not given it any permission" not in card.inner_text()


def test_the_message_to_teach_another_step_names_the_program_and_copies(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Open file", "A", app="excel.exe"))
    name_excel(db)
    with home(tmp_path) as (page, _):
        stub_clipboard(page)
        knowledge_screen(page)
        card = open_step(page, "Open file")
        card.get_by_test_id("teach-excel.exe").click()
        message = card.get_by_test_id("chat-text").inner_text()
        assert "teach another step in Microsoft Excel" in message and ".exe" not in message
        card.get_by_role("button", name="Copy this message").click()
        page.get_by_text("Copied. Paste it in the chat.").wait_for()
        assert page.evaluate("() => window.copied") == message


def test_a_private_programs_steps_show_by_name_and_nothing_read_from_its_screen_reaches_the_screen_or_a_message(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send message", "Chat with Ana Ruiz", app="telegram.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Open", "Bank code 4471", app="telegram.exe", version="1.0"))
    mark_private(db, "telegram.exe")
    grant_consent(db, "telegram.exe", "Chat with Ana Ruiz", "click")
    reject_step(db, "telegram.exe", "Send message")
    revalidate_changed_versions(db, "telegram.exe", "2.0")
    with home(tmp_path) as (page, _):
        stub_clipboard(page)
        knowledge_screen(page)
        page.get_by_test_id("knowledge-search").fill("telegram")
        step_row(page, "Send message").wait_for()  # by name, found by the program
        card = open_step(page, "Send message")
        assert card.get_by_test_id("private-telegram.exe").is_visible()
        card.get_by_role("button", name="Take back").click()
        card.get_by_test_id("take-back-ask").wait_for()
        assert "1 step will not run without it." in card.get_by_test_id("take-back-ask").inner_text()
        card = open_step(page, "Open")
        card.get_by_test_id("message-relearn-telegram.exe").click()
        words = page.locator("main").inner_text() + page.get_by_test_id("chat-text").first.inner_text()
        for secret in ("Ana Ruiz", "4471", "Bank code", "Chat with"):
            assert secret not in words, secret
        assert "Telegram" in words and "Send message" in words


def test_a_program_is_marked_private_from_its_step_after_a_question_and_its_control_names_disappear(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    grant_consent(db, "mail.exe", "Send", "click")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Send")
        assert "Press “Send”" in card.inner_text()
        card.get_by_test_id("make-private-mail.exe").click()
        assert "cannot be undone here" in card.get_by_test_id("private-ask").inner_text()
        page.keyboard.press("Escape")
        card.get_by_test_id("private-ask").wait_for(state="detached")
        assert not is_private(db, "mail.exe")

        card.get_by_test_id("make-private-mail.exe").click()
        card.get_by_test_id("private-yes").click()

        card.get_by_test_id("private-mail.exe").wait_for()
        assert is_private(db, "mail.exe") and "Mail is private now." in page.get_by_test_id("announce").inner_text()
        assert "Press a control" in card.inner_text() and "“Send”" not in card.inner_text()
        assert card.get_by_test_id("make-private-mail.exe").count() == 0


def test_everything_works_from_the_keyboard_alone_and_the_focus_goes_where_the_person_is(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    grant_consent(db, "mail.exe", "Send", "click")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        page.get_by_test_id("knowledge-search").focus()
        page.keyboard.type("send")
        step_row(page, "Send").wait_for()
        step_row(page, "Send").focus()
        page.keyboard.press("Enter")
        card = page.get_by_test_id("step-card-Send")
        card.wait_for()
        assert page.evaluate("() => document.activeElement.closest('[data-testid^=step-card-]') !== null")  # the card has the focus
        page.get_by_test_id("take-back-mail.exe-Send-click").focus()
        page.keyboard.press("Enter")
        page.get_by_test_id("take-back-yes").focus()
        page.keyboard.press("Enter")
        card.get_by_test_id("permission-mail.exe-Send-click").wait_for(state="detached")
        assert consents(db) == []
        card.get_by_test_id("give-permission-mail.exe").focus()
        page.keyboard.press("Enter")
        page.get_by_test_id("give-yes").focus()
        page.keyboard.press("Enter")
        card.get_by_test_id("permission-mail.exe-Send-click").wait_for()
        assert len(consents(db)) == 1
        page.get_by_test_id("step-close").focus()
        page.keyboard.press("Enter")
        card.wait_for(state="detached")
        assert page.evaluate("() => document.activeElement.dataset.testid") == "step-row-Send"


def test_the_names_of_sections_and_buttons_say_what_they_do_to_a_screen_reader(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step("Send", "Send", app="word.exe"))
    grant_consent(db, "mail.exe", "Send", "click")
    reject_step(db, "word.exe", "Send")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        card = open_step(page, "Send")
        assert page.get_by_role("region", name="Send").count() >= 1
        assert card.get_by_role("region", name="Mail").count() == 1 and card.get_by_role("region", name="Word").count() == 1
        card.get_by_role("button", name="Take back: Press “Send”").wait_for()
        card.get_by_role("button", name="Allow again: Send in Word").wait_for()
        assert page.get_by_test_id("step-row-Send").get_attribute("aria-expanded") == "true"
        assert page.get_by_role("search").count() == 1 and page.get_by_label("Find a step").count() == 1


@pytest.mark.parametrize("width,height", [(683, 384), (390, 740)])
def test_the_screen_fits_a_narrow_window_with_readable_buttons(tmp_path, width, height):
    db = tmp_path / "user.db"
    twenty_five(db)
    long = "A very long step name " + "x" * 60
    save_step(db, step(long, "A", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    save_step(db, step(long, "A", app="word.exe"))
    grant_consent(db, "mail.exe", "A", "click")
    reject_step(db, "word.exe", long)
    buttons = """(width) => [...document.querySelectorAll('.knowledge button')].filter((b) => b.offsetParent).map((b) => {
        const rect = b.getBoundingClientRect()
        return [b.innerText.trim(), rect.left >= 0 && rect.right <= width && rect.height >= 44]
      }).filter(([, fits]) => !fits)"""
    with home(tmp_path) as (page, _):
        page.set_viewport_size({"width": width, "height": height})
        knowledge_screen(page)
        card = open_step(page, long)
        card.get_by_role("button", name="Take back").click()
        card.get_by_test_id("take-back-ask").wait_for()
        card.get_by_test_id("teach-mail.exe").click()
        card.get_by_test_id("make-private-mail.exe").click()
        assert page.evaluate(NO_SIDEWAYS_SCROLL)
        assert page.evaluate(buttons, width) == []
        assert page.evaluate(CONTRAST) == []


def test_a_pasted_wall_of_text_is_cut_and_echoed_inside_the_screen(tmp_path):
    save_step(tmp_path / "user.db", step("Open", "A", app="excel.exe"))
    with home(tmp_path) as (page, _):
        page.set_viewport_size({"width": 390, "height": 740})
        knowledge_screen(page)
        field = page.get_by_test_id("knowledge-search")
        field.fill("x" * 100_000)
        page.get_by_test_id("knowledge-none").wait_for()
        assert len(field.input_value()) <= 200
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert page.get_by_test_id("knowledge-none").evaluate("(e) => e.scrollWidth <= e.clientWidth")  # the text wraps inside its box
        assert page.locator("main").evaluate("(e) => e.scrollWidth <= e.clientWidth")


def test_opening_a_step_keeps_the_row_pressed_where_it_was(tmp_path):
    twenty_five(tmp_path / "user.db")
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        target = step_row(page, "Step 08")
        target.evaluate("(e) => e.scrollIntoView({ block: 'start' })")  # the row high enough for its card to show
        before = target.bounding_box()["y"]

        target.click()

        card = page.get_by_test_id("step-card-Step 08")
        card.wait_for()
        assert abs(target.bounding_box()["y"] - before) <= 2
        assert 0 <= card.bounding_box()["y"] < page.viewport_size["height"]  # and what it opened is in view


def test_with_nothing_learned_knowledge_says_how_to_teach_with_a_copy_button(tmp_path):
    with home(tmp_path) as (page, _):
        stub_clipboard(page)
        knowledge_screen(page)
        page.get_by_test_id("knowledge-empty").wait_for()
        page.get_by_test_id("chat-message").get_by_role("button", name="Copy this message").click()
        page.get_by_text("Copied. Paste it in the chat.").wait_for()
        assert "Claude Code" not in page.locator("main").inner_text()


# --- the cards on Home lead to the step ----------------------------------------------------------------------------------

def test_the_blocked_card_on_home_leads_to_the_step_where_it_is_allowed_again(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("save-file", "Beta"))
    save_step(db, step("save-file", "Beta", app="word.exe"))
    put_flow(tmp_path, "stuck", "Stuck", "save-file")
    reject_step(db, "paint.exe", "save-file")
    with home(tmp_path) as (page, _):
        page.get_by_test_id("attention-knowledge-rejected-paint.exe-save-file").click()
        card = page.get_by_test_id("step-card-save-file")
        card.wait_for()
        assert page.get_by_test_id("tab-knowledge").get_attribute("aria-current") == "page"
        assert page.evaluate("() => document.activeElement.closest('[data-testid^=step-card-]') !== null")
        card.get_by_test_id("allow-again-paint.exe").click()
        card.get_by_test_id("allowed-paint.exe").wait_for()
        assert state_of(db, "save-file") != "rejected"


def test_the_update_card_on_home_leads_to_the_step_to_learn_again(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("open-menu", "Alpha"))
    put_flow(tmp_path, "stuck", "Stuck", "open-menu")
    revalidate_changed_versions(db, "paint.exe", "2.0")
    with home(tmp_path) as (page, _):
        page.get_by_test_id("attention-knowledge-relearn-paint.exe").click()
        card = page.get_by_test_id("step-card-open-menu")
        card.wait_for()
        card.get_by_test_id("relearn-paint.exe").wait_for()


def test_an_update_of_several_steps_leads_to_the_steps_of_that_program(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("open-menu", "Alpha"))
    save_step(db, step("save-file", "Beta"))
    save_step(db, step("print", "Gamma", app="word.exe"))
    put_flow(tmp_path, "stuck", "Stuck", "open-menu", "save-file")
    revalidate_changed_versions(db, "paint.exe", "2.0")
    with home(tmp_path) as (page, _):
        page.get_by_test_id("attention-knowledge-relearn-paint.exe").click()
        step_row(page, "open-menu").wait_for()
        assert page.get_by_test_id("knowledge-search").input_value() == "Paint"
        assert page.locator("[data-testid^=step-row-]").count() == 2 and step_row(page, "print").count() == 0


def test_a_flow_stopped_for_a_permission_leads_to_the_step_that_needs_it(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send", "Send", app="mail.exe", sensitive=Sensitivity.OUTWARD_ACTION))
    flow = put_flow(tmp_path, "weekly", "Weekly report", "Send", app="mail.exe")
    run_flow(flow, desktop=FakeDesktop(controls=[], app="mail.exe"), user_db=db)
    with home(tmp_path) as (page, _):
        page.get_by_test_id("attention-knowledge-weekly").click()
        card = page.get_by_test_id("step-card-Send")
        card.wait_for()
        give = card.get_by_test_id("give-mail.exe")
        give.wait_for()
        assert "Not allowed yet" in give.inner_text()


def test_a_card_for_a_private_programs_blocked_step_leads_to_its_step_and_names_nothing_from_its_screen(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Send message", "Chat with Ana Ruiz", app="telegram.exe"))
    put_flow(tmp_path, "stuck", "Stuck", "Send message", app="telegram.exe")
    mark_private(db, "telegram.exe")
    reject_step(db, "telegram.exe", "Send message")
    with home(tmp_path) as (page, _):
        page.locator("[data-testid^=attention-knowledge-rejected-]").click()  # the card knows the step by a handle
        card = page.get_by_test_id("step-card-Send message")
        card.wait_for()
        card.get_by_test_id("blocked-telegram.exe").wait_for()
        assert "Ana Ruiz" not in page.locator("main").inner_text()
