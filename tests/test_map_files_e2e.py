"""Exporting, importing and deleting knowledge maps on the Knowledge screen (knowledge maps, ticket 05): a file chosen by the
person becomes a new map, a map leaves as a file, and a deleted map waits for an undo that survives a reload. Driven in the built
editor against the real API, with the stand-in desktop and Windows scheduler. Opt-in: `pytest -m web`."""

import json

import pytest
from knowledge_pages import open_step
from test_home_e2e import FOCUSED, NO_SIDEWAYS_SCROLL, home, put_flow, tab_to
from test_maps_e2e import CONTROLS_FIT, DEFAULT, MINE, a_stack, maps_screen, names_in_order, row, said, switch
from test_market2_e2e import reread

from workflow_factory import save_step
from workflow_factory.mapfiles import map_steps
from workflow_factory.maps import NoReceivingMap, list_maps
from workflow_factory.steps import add_tags, step_to_dict

from fake_desktop import step

pytestmark = pytest.mark.web


def export_of(page, name):
    with page.expect_download() as download:
        page.get_by_test_id(f"map-export-{name}").click()
    return download.value


def import_file(page, path):
    page.get_by_test_id("map-import-file").set_input_files(str(path))


def the_question(page):
    return page.get_by_role("alertdialog")


def steps_of(db, name):
    found = next(m for m in list_maps(db) if m.name == name)
    return sorted((step_to_dict(s) for s in map_steps(found)), key=lambda d: (d["app"], d["name"]))


def test_a_row_exports_its_map_as_a_file_download_with_its_steps_and_tags_and_nothing_of_the_persons_flows(tmp_path):
    a_stack(tmp_path)
    add_tags(tmp_path / "user.db", "save-file", ["file"])
    put_flow(tmp_path, "morning", "Morning report", "save-file")
    with home(tmp_path) as (page, _):
        maps_screen(page)

        download = export_of(page, MINE)

        said(page, "Exported")
        assert download.suggested_filename == "my-knowledge.mutehand-map.json"
        text = open(download.path(), encoding="utf-8").read()
        file = json.loads(text)
        assert file["kind"] == "mutehand-map" and file["name"] == MINE and file["tags"] == {"save-file": ["file"]}
        assert sorted(s["app"] for s in file["steps"]) == ["excel.exe", "paint.exe"]
        assert "Morning report" not in text and "morning" not in text and "flows" not in file


def test_the_default_map_can_be_exported_and_has_no_delete(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)

        file = json.load(open(export_of(page, DEFAULT).path(), encoding="utf-8"))

        assert file["name"] == DEFAULT and [s["name"] for s in file["steps"]] == ["open-menu"]
        assert page.get_by_test_id(f"map-delete-{DEFAULT}").count() == 0
        assert page.get_by_test_id("map-import-file").count() == 1


def test_exporting_then_importing_adds_a_new_map_with_the_same_steps_and_the_original_does_not_change(tmp_path):
    a_stack(tmp_path)
    db = tmp_path / "user.db"
    add_tags(db, "save-file", ["file"])
    before = steps_of(db, MINE)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        saved = tmp_path / "exported.json"
        export_of(page, MINE).save_as(saved)

        import_file(page, saved)

        said(page, "Imported My knowledge 2 with 1 step")
        row(page, "My knowledge 2").wait_for()
        assert names_in_order(page) == [DEFAULT, "My knowledge 2", MINE]
        assert "Imported" in row(page, "My knowledge 2").inner_text() and "1 step" in row(page, "My knowledge 2").inner_text()
        assert "Receives lessons" in row(page, MINE).inner_text()  # lessons did not move
        assert steps_of(db, "My knowledge 2") == before and steps_of(db, MINE) == before
        assert page.get_by_test_id("map-import-file").input_value() == ""  # the same file can be chosen again

        card = open_step(page, "save-file")  # the imported map is on top: its steps have not worked here
        assert card.get_by_test_id("not-confirmed-paint.exe").is_visible()
        assert "From My knowledge 2" in page.get_by_test_id("step-row-save-file").inner_text()


@pytest.mark.parametrize("content,words", [
    (b"Dear Ana, see you on Friday.", "not a Mutehand map"),
    (b'{"kind": "mutehand-map", "version": 1, "name": "Cut", "steps": [', "damaged"),
    (b'{"kind": "mutehand-map", "version": 7, "name": "Later", "steps": []}', "newer version"),
    (b"x" * (16 * 1024 * 1024 + 1), "too large"),
])
def test_a_file_that_is_not_a_map_is_damaged_newer_or_too_large_is_refused_with_a_reason_and_nothing_is_created(tmp_path, content, words):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        bad = tmp_path / "bad.json"
        bad.write_bytes(content)
        before = (names_in_order(page), sorted(p.name for p in (tmp_path / "maps").iterdir()))

        import_file(page, bad)

        page.get_by_test_id("error").filter(has_text=words).wait_for()
        assert (names_in_order(page), sorted(p.name for p in (tmp_path / "maps").iterdir())) == before
        assert [m.name for m in list_maps(tmp_path / "user.db")] == [MINE, DEFAULT]


def test_deleting_asks_first_and_cancel_keeps_the_map_and_the_focus_on_the_button(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        before = {name: row(page, name).bounding_box() for name in names_in_order(page)}

        page.get_by_test_id(f"map-delete-{MINE}").click()
        question = the_question(page)
        question.wait_for()

        assert {b.inner_text() for b in question.get_by_role("button").all()} == {"Export first", "Delete anyway", "Cancel"}
        assert MINE in question.inner_text()
        assert {name: row(page, name).bounding_box() for name in names_in_order(page)} == before  # asking takes no room
        question.get_by_role("button", name="Cancel").click()
        question.wait_for(state="detached")
        assert page.evaluate(FOCUSED) == f"map-delete-{MINE}"
        assert [m.name for m in list_maps(tmp_path / "user.db")] == [MINE, DEFAULT]


def test_delete_anyway_takes_the_steps_out_at_once_and_undo_gives_back_the_map_with_its_place_and_switch_also_after_a_reload(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill("Taxes")
        page.get_by_test_id("map-new").click()
        row(page, "Taxes").wait_for()
        switch(page, MINE).click()
        said(page, "is off.")
        assert names_in_order(page) == [DEFAULT, "Taxes", MINE]

        page.get_by_test_id(f"map-delete-{MINE}").click()
        the_question(page).get_by_role("button", name="Delete anyway").click()

        notice = page.get_by_test_id("map-deleted-notice")
        notice.wait_for()
        assert "My knowledge" in notice.inner_text() and "was deleted" in notice.inner_text()
        assert row(page, MINE).count() == 0 and names_in_order(page) == [DEFAULT, "Taxes"]
        assert page.evaluate(FOCUSED) == "map-undo-delete"  # the way back is where the focus is
        said(page, "Deleted My knowledge")

        page.reload()
        maps_screen(page)
        notice = page.get_by_test_id("map-deleted-notice")
        notice.wait_for()  # still offered after the page was closed and opened again
        notice.get_by_role("button", name="Undo").click()

        row(page, MINE).wait_for()
        assert names_in_order(page) == [DEFAULT, "Taxes", MINE]  # its place
        assert not switch(page, MINE).is_checked()  # its switch
        assert page.get_by_test_id("map-deleted-notice").count() == 0
        said(page, "is back")


def test_export_first_saves_the_file_and_then_deletes_and_a_failed_export_deletes_nothing(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_test_id(f"map-delete-{MINE}").click()
        with page.expect_download() as download:
            the_question(page).get_by_role("button", name="Export first").click()

        assert json.load(open(download.value.path(), encoding="utf-8"))["name"] == MINE
        page.get_by_test_id("map-deleted-notice").wait_for()
        assert row(page, MINE).count() == 0

        page.get_by_test_id("map-undo-delete").click()
        row(page, MINE).wait_for()
        page.route("**/api/maps/*/export", lambda route: route.fulfill(status=500, body='{"error": "disk full"}'))
        page.get_by_test_id(f"map-delete-{MINE}").click()
        the_question(page).get_by_role("button", name="Export first").click()

        page.get_by_test_id("error").filter(has_text="disk full").wait_for()
        assert row(page, MINE).count() == 1 and [m.name for m in list_maps(tmp_path / "user.db")] == [MINE, DEFAULT]


def test_deleting_the_receiving_map_hands_lessons_to_another_map_or_to_none_and_the_tutor_then_refuses(tmp_path):
    a_stack(tmp_path)
    db = tmp_path / "user.db"
    with home(tmp_path) as (page, _):
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill("Taxes")
        page.get_by_test_id("map-new").click()
        row(page, "Taxes").wait_for()

        page.get_by_test_id(f"map-delete-{MINE}").click()
        the_question(page).get_by_role("button", name="Delete anyway").click()
        said(page, "Lessons are now saved in Taxes.")
        page.get_by_test_id("receiving-Taxes").wait_for()

        page.get_by_test_id("map-delete-Taxes").click()
        the_question(page).get_by_role("button", name="Delete anyway").click()
        said(page, "No map receives lessons now")
        assert page.locator("[data-testid^=receiving-]").count() == 0
        with pytest.raises(NoReceivingMap):
            save_step(db, step("another", "Another"))

        page.get_by_test_id("map-undo-delete").first.click()  # undoing the newest delete: it receives again, nothing else does
        page.get_by_test_id("receiving-Taxes").wait_for()


def test_the_question_and_the_import_work_with_the_keyboard_alone(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        assert page.get_by_label("Import a map from a file").count() == 1  # the file chooser has a name

        tab_to(page, f"map-delete-{MINE}")
        page.keyboard.press("Enter")
        the_question(page).wait_for()
        assert page.evaluate("() => document.activeElement.innerText.trim()") == "Export first"  # a safe choice has the focus
        seen = []
        for _ in range(4):  # Tab stays inside the question
            page.keyboard.press("Tab")
            seen.append(page.evaluate("() => document.activeElement.innerText.trim()"))
        assert set(seen) == {"Export first", "Delete anyway", "Cancel"}
        page.keyboard.press("Escape")
        the_question(page).wait_for(state="detached")
        assert page.evaluate(FOCUSED) == f"map-delete-{MINE}"

        page.keyboard.press("Enter")
        page.get_by_role("button", name="Delete anyway").focus()
        page.keyboard.press("Enter")
        page.get_by_test_id("map-deleted-notice").wait_for()
        assert page.evaluate(FOCUSED) == "map-undo-delete"
        page.keyboard.press("Enter")
        row(page, MINE).wait_for()


def test_an_action_does_not_move_the_rows_and_a_step_list_follows_an_import_and_a_delete(tmp_path):
    a_stack(tmp_path)
    with home(tmp_path) as (page, _):
        maps_screen(page)
        before = {name: row(page, name).bounding_box() for name in names_in_order(page)}

        export_of(page, MINE)
        said(page, "Exported")
        assert {name: row(page, name).bounding_box() for name in names_in_order(page)} == before  # an export moves nothing

        page.get_by_test_id(f"map-delete-{MINE}").click()
        the_question(page).get_by_role("button", name="Delete anyway").click()
        page.get_by_test_id("map-deleted-notice").wait_for()
        page.get_by_test_id("step-row-save-file").wait_for(state="detached")  # its steps left the list at once
        assert row(page, DEFAULT).bounding_box() == before[DEFAULT]  # what is above the deleted map did not move
        page.get_by_test_id("map-undo-delete").click()
        page.get_by_test_id("step-row-save-file").wait_for()
        reread(page, "/api/maps")


@pytest.mark.parametrize("width,height", [(683, 384), (390, 740)])
def test_the_new_controls_and_the_question_fit_a_narrow_window_with_a_long_name(tmp_path, width, height):
    a_stack(tmp_path)
    long = "Quarterly accounting knowledge for the finance team " + "x" * 40
    with home(tmp_path) as (page, _):
        page.set_viewport_size({"width": width, "height": height})
        maps_screen(page)
        page.get_by_test_id("map-new-name").fill(long[:60])
        page.get_by_test_id("map-new").click()
        row(page, long[:60]).wait_for()

        assert page.evaluate(NO_SIDEWAYS_SCROLL)
        assert page.evaluate(CONTROLS_FIT, width) == []
        page.get_by_test_id(f"map-delete-{long[:60]}").click()
        question = the_question(page)
        question.wait_for()
        for button in question.get_by_role("button").all():
            box = button.bounding_box()
            assert 0 <= box["x"] and box["x"] + box["width"] <= width and 0 <= box["y"] and box["y"] + box["height"] <= height
            assert box["height"] >= 44
        assert question.bounding_box()["height"] <= height
        assert page.evaluate(NO_SIDEWAYS_SCROLL)

