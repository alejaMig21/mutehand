"""The last small defects a casual tester saw on the Knowledge screen and in the editor (knowledge maps, persona replay), each
fixed once and kept fixed. Driven in the built editor. Opt-in: `pytest -m web`."""

import pytest
from knowledge_pages import knowledge_screen, open_step, step_row
from test_canvas_e2e import editor
from test_home_e2e import home
from test_knowledge_e2e import mail_with_a_permission
from test_map_files_e2e import import_file
from test_maps_e2e import a_stack, maps_screen

from workflow_factory import reject_step, save_step
from workflow_factory.steps import find_step, record_outcome

from fake_desktop import step

pytestmark = pytest.mark.web
NOT_TRIED = "Not tried on this computer yet"

WORDS_IN_LINES = """(el) => {
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT)
  const lines = new Map()
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    for (let i = 0; i < node.length; i++) {
      const range = document.createRange()
      range.setStart(node, i); range.setEnd(node, i + 1)
      const rect = range.getClientRects()[0]
      if (rect) lines.set(Math.round(rect.top), (lines.get(Math.round(rect.top)) ?? '') + node.data[i])
    }
  }
  return { lines: [...lines.values()], text: el.innerText }
}"""


# --- 1 and 2: one wording for a step that has not worked here, and which programs ---------------------------------------------

def test_an_own_step_never_run_reads_not_tried_on_its_row_and_in_its_detail_and_a_tried_one_does_not(tmp_path):
    db = tmp_path / "user.db"
    save_step(db, step("Mine", "Alpha", app="paint.exe"))
    save_step(db, step("Tried", "Beta", app="paint.exe"))
    record_outcome(db, find_step(db, "paint.exe", "Tried"), True)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)

        assert NOT_TRIED in step_row(page, "Mine").inner_text()
        assert NOT_TRIED not in step_row(page, "Tried").inner_text()
        detail = open_step(page, "Mine")
        assert detail.get_by_test_id("state-paint.exe").inner_text() == NOT_TRIED
        assert "Not proven yet" not in page.inner_text("body")
        page.get_by_test_id("filter-not-tried").click()
        step_row(page, "Tried").wait_for(state="detached")
        assert step_row(page, "Mine").count() == 1


def test_a_step_learned_on_several_programs_names_the_ones_it_has_not_worked_on(tmp_path):
    db = tmp_path / "user.db"
    for app in ("notepad.exe", "paint.exe", "excel.exe"):
        save_step(db, step("Save", "Save", app=app))
    record_outcome(db, find_step(db, "excel.exe", "Save"), True)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)

        tag = page.get_by_test_id("row-not-tried-Save").inner_text()

        assert tag == f"{NOT_TRIED}: Notepad, Paint"


# --- 3: a permission nothing needs says where it comes from ------------------------------------------------------------------

def test_a_taken_back_permission_nothing_needs_says_where_permissions_come_from(tmp_path):
    db = mail_with_a_permission(tmp_path)
    with home(tmp_path) as (page, _):
        knowledge_screen(page)
        detail = open_step(page, "Send")
        detail.get_by_test_id("permission-mail.exe-Reply-click").get_by_role("button", name="Take back").click()
        detail.get_by_test_id("take-back-yes").click()

        taken = detail.get_by_test_id("taken-back-mail.exe-Reply-click")
        taken.wait_for()

        assert "A permission is given when a step is taught in the chat; nothing needs this one now." in taken.inner_text()
        assert "nothing stops" not in taken.inner_text()
        assert taken.get_by_role("button", name="Give permission").count() == 0
    assert db


# --- 4: a badge never breaks inside a word ------------------------------------------------------------------------------------

@pytest.mark.parametrize("width", [390, 683])
def test_the_tags_and_badges_of_a_row_wrap_between_whole_words(tmp_path, width):
    db = tmp_path / "user.db"
    for app in ("notepad.exe", "paint.exe", "excel.exe"):
        save_step(db, step("Save the file", "Save", app=app))
    reject_step(db, "paint.exe", "Save the file")
    with home(tmp_path) as (page, _):
        page.set_viewport_size({"width": width, "height": 800})
        knowledge_screen(page)
        row = step_row(page, "Save the file")
        row.wait_for()

        for note in row.locator(".app-note").all():
            shape = note.evaluate(WORDS_IN_LINES)
            assert " ".join(shape["lines"]).split() == shape["text"].split(), shape
            assert note.evaluate("(e) => e.scrollWidth <= e.clientWidth")
        assert "needs attention" in row.inner_text()


# --- 5: after adding the first node in a small window the person sees it ---------------------------------------------------

def test_after_adding_the_first_node_in_a_narrow_window_the_canvas_is_in_view_and_the_node_has_the_focus(tmp_path):
    save_step(tmp_path / "user.db", step("open-menu", "Alpha"))
    with editor(tmp_path, size=(390, 800)) as page:
        page.locator(".empty-canvas").wait_for()
        page.get_by_role("button", name="“Add a node”").click()
        page.get_by_test_id("search").fill("open")
        page.get_by_test_id("palette-open-menu").click()
        page.get_by_test_id("node-n1").wait_for()

        page.wait_for_function("() => document.activeElement?.closest('.react-flow__node')?.dataset.id === 'n1'")
        inside = page.evaluate("""() => {
          const node = document.querySelector('.react-flow__node[data-id="n1"]').getBoundingClientRect()
          const canvas = document.querySelector('.canvas').getBoundingClientRect()
          const zoom = document.querySelector('.react-flow__panel.zoom').getBoundingClientRect()
          const clear = node.bottom <= zoom.top || node.top >= zoom.bottom || node.right <= zoom.left || node.left >= zoom.right
          return { seen: canvas.top >= 0 && canvas.bottom <= innerHeight && node.top >= canvas.top && node.bottom <= canvas.bottom, clear }
        }""")
        assert inside == {"seen": True, "clear": True}


# --- 6: an error never moves the rows -----------------------------------------------------------------------------------------

def test_a_refused_import_does_not_move_the_rows_under_the_finger(tmp_path):
    a_stack(tmp_path)
    bad = tmp_path / "bad.json"
    bad.write_bytes(b"Dear Ana, see you on Friday.")
    with home(tmp_path) as (page, _):
        maps_screen(page)
        step_row(page, "save-file").wait_for()  # the steps have been read too
        buttons = page.locator("[data-testid^=map-], [data-testid^=step-row-]").filter(visible=True)
        before = [b.bounding_box() for b in buttons.all()]

        import_file(page, bad)
        page.get_by_test_id("error").wait_for()

        assert [b.bounding_box() for b in buttons.all()] == before
