"""What the non-technical personas could not do on the finished Knowledge maps (knowledge-maps ticket 10), each fixed once and
kept fixed. Driven in the built editor. Opt-in: `pytest -m web`."""

import pytest
from knowledge_pages import knowledge_screen, open_step, step_row, technology
from test_canvas_e2e import editor
from test_flow_more_e2e import more, served
from test_home_e2e import FOCUSED, home, put_flow, put_flows, run_button, says
from test_home_e2e import row as flow_row
from test_knowledge_e2e import mail_with_a_permission
from test_map_files_e2e import export_of, import_file
from test_maps_e2e import DEFAULT, MINE, a_stack, maps_screen, row, switch
from test_maps_e2e import said as map_said
from test_stopped_e2e import card, stopped

from workflow_factory import consents, list_doubts, save_step
from workflow_factory.maps import create_named_map
from workflow_factory.queue import answer_doubt
from workflow_factory.steps import find_step, record_outcome, revalidate_changed_versions, write_step

from fake_desktop import FakeDesktop, button, step, use_default_map

pytestmark = pytest.mark.web
NOT_TRIED = "Not tried on this computer yet"


def delete_map(page, name):
    page.get_by_test_id(f"map-delete-{name}").click()
    page.get_by_role("button", name="Delete anyway").click()
    map_said(page, f"Deleted {name}")


# --- 1: who receives lessons, said in words --------------------------------------------------------------------------------

def test_after_a_copy_the_screen_says_the_copy_receives_lessons_and_the_old_map_offers_the_button(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        page.get_by_test_id(f"map-copy-{MINE}").click()

        map_said(page, f"Lessons are now saved in {MINE} copy")
        assert "Receives lessons" in row(page, f"{MINE} copy").inner_text()
        assert page.get_by_test_id(f"map-receive-{MINE}").is_visible()
        assert page.locator("[data-testid^=receiving-]").count() == 1


def test_undoing_the_delete_of_the_receiving_map_says_and_shows_that_it_receives_lessons_again(tmp_path):
    a_stack(tmp_path)
    create_named_map(tmp_path / "user.db", "Taxes")  # the map that takes over by itself when the receiving one goes
    with home(tmp_path) as (page, _):
        maps_screen(page)
        delete_map(page, MINE)
        assert "Receives lessons" in row(page, "Taxes").inner_text()

        page.get_by_test_id("map-undo-delete").click()

        map_said(page, "Lessons are saved in it again")
        assert "Receives lessons" in row(page, MINE).inner_text()
        assert page.get_by_test_id("map-receive-Taxes").is_visible()


def test_when_no_map_receives_lessons_knowledge_says_where_new_lessons_go_and_how_to_choose_one(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        assert page.get_by_test_id("no-receiving-map").count() == 0

        delete_map(page, MINE)  # the only map of theirs

        sentence = page.get_by_test_id("no-receiving-map")
        sentence.wait_for()
        assert "Lessons have nowhere to be saved: choose a map to receive them" in sentence.inner_text()
        sentence.get_by_role("button", name="Create a map").click()
        assert page.evaluate(FOCUSED) == "map-new-name"


def test_when_every_map_of_theirs_is_off_the_sentence_names_the_way_out_and_a_press_chooses_one(tmp_path):
    a_stack(tmp_path)
    create_named_map(tmp_path / "user.db", "Taxes")
    with home(tmp_path) as (page, _):
        maps_screen(page)
        assert page.get_by_test_id("no-receiving-map").count() == 0
        switch(page, MINE).click()  # it receives lessons, and now it is off: a lesson would be refused
        sentence = page.get_by_test_id("no-receiving-map")
        sentence.wait_for()
        assert "nowhere to be saved" in sentence.inner_text()

        sentence.get_by_role("button", name="Receive lessons in Taxes").click()

        sentence.wait_for(state="detached")
        assert "Receives lessons" in row(page, "Taxes").inner_text()


# --- 2: a deleted flow takes its needs-attention card with it ---------------------------------------------------------------

def test_deleting_a_stopped_flow_removes_its_attention_card_at_once_and_undo_brings_it_back(tmp_path):
    stopped(tmp_path)
    with served(tmp_path) as (page, _, _):
        card(page).wait_for()
        more(page, "weekly")
        page.get_by_test_id("more-delete-weekly").click()
        page.get_by_test_id("deleted-notice").wait_for()
        card(page).wait_for(state="detached")
        assert page.get_by_test_id("attention").count() == 0
        page.get_by_test_id("undo-delete").click()
        card(page).wait_for()


def test_undo_of_a_delete_does_not_bring_back_a_problem_that_is_gone(tmp_path):
    db = stopped(tmp_path)
    with served(tmp_path) as (page, _, _):
        card(page).wait_for()
        more(page, "weekly")
        page.get_by_test_id("more-delete-weekly").click()
        page.get_by_test_id("deleted-notice").wait_for()
        card(page).wait_for(state="detached")
        for doubt in list_doubts(db, "open"):  # the problem is settled while the flow is deleted
            answer_doubt(db, doubt.id)
        page.get_by_test_id("undo-delete").click()
        page.get_by_test_id("flow-weekly").get_by_test_id("run-now-weekly").wait_for()
        assert card(page).count() == 0


# --- 3: plain names of programs are data of the map -------------------------------------------------------------------------

def test_knowledge_and_home_call_a_program_by_the_display_name_its_map_gives_it(tmp_path, monkeypatch):
    from workflow_factory.maps import set_display_name

    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save", app="winword.exe", origin="factory"))
    set_display_name(default, "winword.exe", "Word")
    use_default_map(monkeypatch, default)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        assert "Word" in step_row(page, "Save").inner_text() and "Winword" not in step_row(page, "Save").inner_text()
        card_ = open_step(page, "Save")
        assert technology(card_, "winword.exe").get_by_role("heading", name="Word").is_visible()


# --- 4: the first node of a new flow can be added in a small window ---------------------------------------------------------

@pytest.mark.parametrize("width,height", [(390, 800), (683, 384)])
def test_the_first_node_of_a_new_flow_is_reachable_from_the_words_that_ask_for_it_in_a_small_window(tmp_path, width, height):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    with editor(tmp_path, size=(width, height)) as page:
        message = page.locator(".empty-canvas")
        message.wait_for()
        assert "Add a node" in message.inner_text()

        message.get_by_role("button", name="Add a node").click()  # the words lead to the panel: nothing to find by scrolling blindly

        search = page.get_by_test_id("search")
        assert search.evaluate("(e) => { const r = e.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight }")
        assert page.evaluate(FOCUSED) is None or page.evaluate("() => document.activeElement.id") == "find-step"
        search.fill("open")
        page.get_by_test_id("palette-open-menu").click()
        page.get_by_test_id("node-n1").wait_for()


# --- 5: one wording for "has not worked on this computer yet" -----------------------------------------------------------------

def test_a_step_that_has_not_worked_here_reads_the_same_on_every_row_and_the_filter_keeps_only_those(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("Save", "Save", app="winword.exe", origin="factory"))
    write_step(default, step("Save", "Save as", app="notepad.exe", origin="factory"))
    write_step(default, step("Open", "Open", app="notepad.exe", origin="factory"))
    use_default_map(monkeypatch, default)
    db = tmp_path / "user.db"
    revalidate_changed_versions(db, "notepad.exe", "2.0")  # a program a run has met has a version to compare: the other has none
    save_step(db, step("Mine", "Alpha", app="paint.exe"))
    record_outcome(db, find_step(db, "paint.exe", "Mine"), True)  # it has worked here: it is not tried-less
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        for name in ("Save", "Open"):
            text = step_row(page, name).inner_text()
            assert NOT_TRIED in text and "needs attention" not in text
        assert NOT_TRIED not in step_row(page, "Mine").inner_text()
        detail = open_step(page, "Save")
        assert [detail.get_by_test_id(f"state-{app}").inner_text() for app in ("winword.exe", "notepad.exe")] == [NOT_TRIED, NOT_TRIED]
        everything = page.inner_text("body")
        assert "Not proven yet" not in detail.inner_text() and "has not worked yet" not in everything.lower()
        assert "Not confirmed on this machine" not in everything

        chip = page.get_by_test_id("filter-not-tried")
        chip.click()

        assert chip.get_attribute("aria-pressed") == "true"
        step_row(page, "Mine").wait_for(state="detached")
        assert step_row(page, "Save").count() == 1 and step_row(page, "Open").count() == 1
        chip.click()
        step_row(page, "Mine").wait_for()


# --- 6: Take back leaves the way to give the permission again where it was --------------------------------------------------

def test_after_taking_a_permission_back_the_give_permission_button_stands_in_the_same_place(tmp_path):
    db = mail_with_a_permission(tmp_path)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        detail = open_step(page, "Send")
        permission = detail.get_by_test_id("permission-mail.exe-Send-click")
        heading = detail.get_by_role("heading", name="Allowed without asking")
        before = permission.bounding_box()["y"] - heading.bounding_box()["y"]
        permission.get_by_role("button", name="Take back").click()
        assert "give it again here" in detail.get_by_test_id("take-back-ask").inner_text()
        detail.get_by_test_id("take-back-yes").click()

        taken = detail.get_by_test_id("taken-back-mail.exe-Send-click")
        taken.wait_for()
        assert "Taken back" in taken.inner_text()
        assert abs(taken.bounding_box()["y"] - heading.bounding_box()["y"] - before) <= 2  # where the permission was
        taken.get_by_role("button", name="Give permission").click()
        taken.get_by_test_id("give-yes").click()

        detail.get_by_test_id("permission-mail.exe-Send-click").wait_for()
        assert taken.count() == 0
        assert ("mail.exe", "Send", "click") in {(c.app, c.control, c.action) for c in consents(db)}


# --- 7: Export says the file it saved --------------------------------------------------------------------------------------

def test_export_says_the_file_name_and_where_the_browser_keeps_it(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        download = export_of(page, MINE)

        map_said(page, f"Saved as {download.suggested_filename} in your Downloads folder")
        assert download.suggested_filename == "my-knowledge.mutehand-map.json"


# --- 8: one notice at a time, short-lived, never in the way of the buttons ----------------------------------------------------

def test_a_green_confirmation_goes_away_by_itself_after_a_few_seconds(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        switch(page, DEFAULT).click()
        map_said(page, "is off")

        page.get_by_test_id("announce").wait_for(state="hidden", timeout=9_000)


def test_a_new_error_replaces_the_old_green_notice(tmp_path):
    a_stack(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_bytes(b"Dear Ana, see you on Friday.")
    with home(tmp_path) as (page, _):
        maps_screen(page)
        switch(page, DEFAULT).click()
        map_said(page, "is off")

        import_file(page, bad)

        page.get_by_test_id("error").wait_for()
        page.get_by_test_id("announce").wait_for(state="hidden")  # the green words are gone while the red ones stand


def test_the_buttons_of_the_map_list_stay_clickable_while_a_notice_shows(tmp_path):
    a_stack(tmp_path)
    create_named_map(tmp_path / "user.db", "Taxes")
    with home(tmp_path) as (page, _):
        maps_screen(page)
        target = page.get_by_test_id("map-receive-Taxes")
        centre = target.bounding_box()["y"] + target.bounding_box()["height"] / 2
        page.set_viewport_size({"width": 1280, "height": int(centre) + 38})  # the notice would sit right on the button
        switch(page, DEFAULT).click()
        map_said(page, "is off")

        covered = target.evaluate("""(b) => { const r = b.getBoundingClientRect()
            return !b.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)) }""")
        assert not covered
        target.click()

        map_said(page, "Lessons are now saved in Taxes")
        assert "Receives lessons" in row(page, "Taxes").inner_text()


# --- 9: the copy fallback never raises a page error ---------------------------------------------------------------------------

def test_the_copy_fallback_after_the_message_has_gone_raises_no_page_error(tmp_path):
    put_flows(tmp_path)
    put_flow(tmp_path, "evening", "Evening report", "open-menu")
    revalidate_changed_versions(tmp_path / "user.db", "paint.exe", "2.0")
    errors = []
    with home(tmp_path) as (page, _):
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.evaluate("""() => { window.__refused = false
            Object.defineProperty(navigator, 'clipboard', { value: { writeText: () => new Promise((_, no) => setTimeout(() => {
              window.__refused = true; no(new Error('no')) }, 300)) } }) }""")
        relearn = page.get_by_test_id("attention-relearn-paint.exe")
        relearn.wait_for()
        relearn.get_by_test_id("attention-message-relearn-paint.exe").click()
        relearn.get_by_role("button", name="Copy this message").click()
        relearn.get_by_test_id("attention-message-relearn-paint.exe").click()  # the message is gone before the browser answers

        page.wait_for_function("() => window.__refused")
        page.evaluate("() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)))")
        assert errors == []


# --- 10: a step learned elsewhere is tried, not stopped by the version -------------------------------------------------------

def test_a_default_map_step_runs_from_home_although_the_program_has_another_version(tmp_path, monkeypatch):
    default = tmp_path / "default.db"
    write_step(default, step("open-menu", "Alpha", origin="factory", version="1.0"))
    use_default_map(monkeypatch, default)
    put_flow(tmp_path, "morning", "Morning report", "open-menu")
    with home(tmp_path, FakeDesktop(controls=[button("Alpha")], version="2.0")) as (page, desktop):
        says(page, "morning", "Never run")
        assert "learned again" not in flow_row(page, "morning").inner_text()

        run_button(page, "morning").click()

        says(page, "morning", "Worked")
        assert [c.name for c in desktop.clicks] == ["Alpha"]
