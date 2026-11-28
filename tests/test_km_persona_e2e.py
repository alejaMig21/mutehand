"""What the non-technical personas could not do on the finished Knowledge maps (knowledge-maps ticket 10), each fixed once and
kept fixed. Driven in the built editor. Opt-in: `pytest -m web`."""

import pytest
from test_flow_more_e2e import more, served
from test_stopped_e2e import card, stopped

from workflow_factory import list_doubts
from workflow_factory.queue import answer_doubt

pytestmark = pytest.mark.web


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
