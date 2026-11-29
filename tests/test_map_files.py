"""Exporting, importing and deleting knowledge maps (knowledge maps, ticket 05): the portable file, what it never holds, what a
bad file does, and the trash that keeps a deleted map for an undo."""

import json
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from workflow_factory import Flow, Node, grant_consent, mark_private, save_flow, save_step
from workflow_factory.mapfiles import MapFileError, export_map, import_map, map_steps
from workflow_factory.maps import (
    DEFAULT,
    IMPORTED,
    MINE,
    copy_map,
    create_named_map,
    delete_map,
    list_maps,
    recently_deleted,
    restore_map,
    set_enabled,
    set_receiving,
)
from workflow_factory.steps import (
    Endpoint,
    Locator,
    Sensitivity,
    Template,
    add_tags,
    list_steps,
    step_report,
    step_to_dict,
    write_step,
)

from fake_desktop import step

PIXELS = np.arange(10 * 12 * 3, dtype=np.uint8).reshape(10, 12, 3) * 3


def a_map(tmp_path):
    """A map of the person's with a plain step, a step with a template image, a drag and a password step, and tags."""
    db = tmp_path / "user.db"
    anchor = Locator(role="pane", name="Canvas")
    save_step(db, step("open-menu", "Menu"))
    save_step(db, step("open-menu", "Menu", app="excel.exe"))
    save_step(db, step("pick-brush", "Brush", template=Template(anchor=anchor, pixels=PIXELS)))
    save_step(db, step("move-item", "Item", action="drag", drag_to=Endpoint(locator=Locator(role="icon", name="Bin"))))
    save_step(db, step("sign-in", "Password", action="type_secret", sensitive=Sensitivity.PASSWORD_FIELD, secret_ref="mutehand/pw"))
    add_tags(db, "open-menu", ["file", "mouse"])
    return db, next(m for m in list_maps(db) if m.origin == MINE)


def by_id(db, map_id):
    return next(m for m in list_maps(db) if m.id == map_id)


def dicts(m):
    return sorted((step_to_dict(s) for s in map_steps(m)), key=lambda d: (d["app"], d["name"]))


def test_exporting_then_importing_gives_a_new_imported_map_with_the_same_steps_tags_and_locators_and_leaves_the_original(tmp_path):
    db, source = a_map(tmp_path)
    before = dicts(source)

    exported, left_out = export_map(db, source.id)
    made = import_map(db, json.dumps(exported))

    assert left_out == 0 and made.id != source.id and made.origin == IMPORTED and made.name == f"{source.name} 2"
    assert dicts(made) == before  # locators, template pixels, the drag destination and the secret reference included
    assert dicts(by_id(db, source.id)) == before  # the original did not change
    assert exported["tags"] == {"open-menu": ["file", "mouse"]}
    assert [m.name for m in list_maps(db)] == [made.name, source.name, "Default knowledge"]


def test_an_exported_file_holds_a_name_a_version_steps_and_tags_and_nothing_of_the_persons_flows_consents_history_or_counters(tmp_path):
    db, source = a_map(tmp_path)
    save_flow(db, Flow(id="morning", nodes=[Node("n1", "open-menu")]), "Morning report")
    grant_consent(db, "paint.exe", "Password", "type_secret")

    exported, _ = export_map(db, source.id)
    text = json.dumps(exported)

    assert set(exported) == {"kind", "version", "name", "steps", "tags"}
    assert exported["name"] == source.name and exported["version"] == 1
    assert "morning" not in text and "Morning report" not in text and "consent" not in text.lower()
    assert all(s["factory_successes"] == 0 and s["factory_failures"] == 0 and s["status"] == "suspect" for s in exported["steps"])
    password = next(s for s in exported["steps"] if s["name"] == "sign-in")
    assert password["secret_ref"] == "mutehand/pw"  # a reference, as taught: there is no value anywhere to leak


def test_the_default_map_can_be_exported(tmp_path):
    db, _ = a_map(tmp_path)
    write_step(tmp_path / "factory.db", step("shipped-step", "Shipped", origin="factory"))
    default = next(m for m in list_maps(db) if m.origin == DEFAULT)

    exported, _ = export_map(db, default.id)

    assert [s["name"] for s in exported["steps"]] == ["shipped-step"] and exported["name"] == default.name


def test_a_private_technologys_steps_are_left_out_with_a_count_so_nothing_read_from_its_screen_leaves(tmp_path):
    db, source = a_map(tmp_path)
    mark_private(db, "excel.exe")

    exported, left_out = export_map(db, source.id)
    text = json.dumps(exported)

    assert left_out == 1
    assert [(s["app"], s["name"]) for s in exported["steps"] if s["name"] == "open-menu"] == [("paint.exe", "open-menu")]
    assert "excel" not in text  # neither its name nor its control names


def test_an_imported_step_is_not_confirmed_on_this_machine_until_it_has_worked_here(tmp_path):
    db, source = a_map(tmp_path)
    made = import_map(db, json.dumps(export_map(db, source.id)[0]))

    imported = next(s for s in list_steps(db) if s.map_id == made.id)
    assert step_report(db, imported)["not_confirmed"] is True


def test_a_name_in_use_is_numbered_and_a_blank_or_long_one_is_made_usable(tmp_path):
    db, source = a_map(tmp_path)
    file = export_map(db, source.id)[0]

    first, second = import_map(db, json.dumps(file)), import_map(db, json.dumps(file))
    blank = import_map(db, json.dumps({**file, "name": "   "}))
    long = import_map(db, json.dumps({**file, "name": "x" * 200}))

    assert [first.name, second.name] == [f"{source.name} 2", f"{source.name} 3"]
    assert blank.name == "Imported map" and len(long.name) == 60


@pytest.mark.parametrize("text,reason", [
    ("hello, this is a letter", "not a Mutehand map"),
    ("[1, 2, 3]", "not a Mutehand map"),
    (json.dumps({"version": 1, "steps": [], "flows": []}), "not a Mutehand map"),  # the older knowledge export: it holds flows
    (json.dumps({"kind": "mutehand-map", "version": 1, "name": "A", "steps": [{"app": 1}]}), "damaged"),
    (json.dumps({"kind": "mutehand-map", "version": 1, "name": "A", "steps": "no"}), "damaged"),
    ('{"kind": "mutehand-map", "version": 1, "name": "A", "steps": [', "damaged"),  # cut short
    (json.dumps({"kind": "mutehand-map", "version": 2, "name": "A", "steps": []}), "newer"),
])
def test_a_file_that_is_not_a_map_is_damaged_or_newer_is_refused_with_a_reason_and_nothing_is_created(tmp_path, text, reason):
    db, _ = a_map(tmp_path)
    before = [(m.id, m.name) for m in list_maps(db)]
    files = sorted(p.name for p in (tmp_path / "maps").iterdir())

    with pytest.raises(MapFileError) as refused:
        import_map(db, text)

    assert reason in str(refused.value)
    assert [(m.id, m.name) for m in list_maps(db)] == before
    assert sorted(p.name for p in (tmp_path / "maps").iterdir()) == files


def test_a_step_with_a_damaged_template_refuses_the_whole_file_and_leaves_no_file_behind(tmp_path):
    db, source = a_map(tmp_path)
    file = export_map(db, source.id)[0]
    brush = next(s for s in file["steps"] if s["name"] == "pick-brush")
    brush["template"]["pixels"] = "bm90IGEgbnVtcHkgZmlsZQ=="
    files = sorted(p.name for p in (tmp_path / "maps").iterdir())

    with pytest.raises(MapFileError, match="damaged"):
        import_map(db, json.dumps(file))

    assert sorted(p.name for p in (tmp_path / "maps").iterdir()) == files and len(list_maps(db)) == 2


def test_a_file_over_the_cap_is_refused_before_it_is_read(tmp_path, monkeypatch):
    db, source = a_map(tmp_path)
    monkeypatch.setattr("workflow_factory.mapfiles.MAX_MAP_BYTES", 200)

    with pytest.raises(MapFileError, match="too large"):
        import_map(db, json.dumps(export_map(db, source.id)[0]))

    assert len(list_maps(db)) == 2


def test_importing_never_changes_an_existing_map_even_one_with_the_same_name_and_steps(tmp_path):
    db, source = a_map(tmp_path)
    before = dicts(source)
    file = export_map(db, source.id)[0]
    file["steps"][0]["locator"]["name"] = "Changed in the file"

    made = import_map(db, json.dumps(file))

    assert dicts(by_id(db, source.id)) == before and made.id != source.id
    assert [m.receiving for m in list_maps(db)].count(True) == 1 and by_id(db, source.id).receiving  # lessons stay where they were


# --- delete and undo --------------------------------------------------------------------------------------------------


def test_deleting_a_map_takes_its_steps_out_of_the_lists_at_once_and_restoring_gives_back_its_place_and_switch(tmp_path):
    db, source = a_map(tmp_path)
    top = create_named_map(db, "Taxes")
    middle = create_named_map(db, "Taxes 2")
    set_enabled(db, middle.id, False)
    wanted = [(m.name, m.enabled) for m in list_maps(db)]

    delete_map(db, middle.id)
    assert [m.name for m in list_maps(db)] == ["Taxes", source.name, "Default knowledge"]
    delete_map(db, source.id)
    assert {s.name for s in list_steps(db)} == set()  # the steps of a deleted map are gone from the lists

    restore_map(db, middle.id)
    restore_map(db, source.id)

    assert [(m.name, m.enabled) for m in list_maps(db)] == wanted
    assert top.name == "Taxes" and {s.name for s in list_steps(db)} == {"open-menu", "pick-brush", "move-item", "sign-in"}


def test_a_deleted_map_keeps_its_steps_for_the_undo(tmp_path):
    db, source = a_map(tmp_path)
    before = dicts(source)

    delete_map(db, source.id)
    restore_map(db, source.id)

    assert dicts(by_id(db, source.id)) == before


def test_the_default_map_cannot_be_deleted_and_an_unknown_map_is_not_found(tmp_path):
    db, _ = a_map(tmp_path)
    default = next(m for m in list_maps(db) if m.origin == DEFAULT)

    with pytest.raises(ValueError, match="cannot be deleted"):
        delete_map(db, default.id)
    with pytest.raises(KeyError):
        delete_map(db, "nope")
    with pytest.raises(KeyError):
        restore_map(db, "nope")
    assert len(list_maps(db)) == 2


def test_when_the_receiving_map_is_deleted_the_top_other_map_of_the_persons_receives_or_none(tmp_path):
    db, source = a_map(tmp_path)
    taxes = create_named_map(db, "Taxes")
    copy = copy_map(db, source.id)  # the copy receives
    assert by_id(db, copy.id).receiving

    delete_map(db, copy.id)
    assert [m.name for m in list_maps(db) if m.receiving] == ["Taxes"]  # the top one that is left

    delete_map(db, taxes.id)
    assert [m.name for m in list_maps(db) if m.receiving] == [source.name]

    delete_map(db, source.id)
    assert not any(m.receiving for m in list_maps(db))


def test_undoing_the_delete_of_the_receiving_map_makes_it_receive_again_when_no_other_does(tmp_path):
    db, source = a_map(tmp_path)

    delete_map(db, source.id)
    restore_map(db, source.id)

    assert by_id(db, source.id).receiving


def test_undoing_the_delete_gives_lessons_back_when_the_map_that_took_over_by_itself_still_has_them(tmp_path):
    db, source = a_map(tmp_path)
    taxes = create_named_map(db, "Taxes")
    delete_map(db, source.id)  # Taxes receives now, without the person choosing it
    restore_map(db, source.id)

    assert by_id(db, source.id).receiving and not by_id(db, taxes.id).receiving


def test_undoing_the_delete_leaves_lessons_where_the_person_put_them_meanwhile(tmp_path):
    db, source = a_map(tmp_path)
    taxes = create_named_map(db, "Taxes")
    other = create_named_map(db, "Other")
    delete_map(db, source.id)  # Other or Taxes takes over by itself
    set_receiving(db, taxes.id)  # then the person chooses
    restore_map(db, source.id)

    assert by_id(db, taxes.id).receiving and not by_id(db, source.id).receiving and not by_id(db, other.id).receiving


def test_a_name_taken_while_the_map_was_deleted_is_numbered_on_restore(tmp_path):
    db, source = a_map(tmp_path)
    delete_map(db, source.id)
    create_named_map(db, source.name)

    restored = restore_map(db, source.id)

    assert restored.name == f"{source.name} 2"


def test_recently_deleted_lists_what_is_inside_the_ten_minute_window_newest_first_and_restoring_removes_it(tmp_path):
    db, source = a_map(tmp_path)
    taxes = create_named_map(db, "Taxes")
    delete_map(db, source.id)
    delete_map(db, taxes.id)

    assert [d["name"] for d in recently_deleted(db)] == ["Taxes", source.name]
    assert recently_deleted(db)[1]["steps"] == 4
    later = datetime.now(UTC) + timedelta(minutes=11)
    assert recently_deleted(db, now=later) == []  # not offered any more, but still restorable

    restore_map(db, source.id)
    assert [d["name"] for d in recently_deleted(db)] == ["Taxes"]
    assert restore_map(db, taxes.id).name == "Taxes"  # an older delete can still be undone
