"""The persona harness stays up while its data folder exists, whichever dataset it serves (the first day creates no database)."""

import shutil

import pytest
from acceptance_server import DATASETS, data_folder_present, desktop_for
from fake_scheduler import FakeScheduler

from workflow_factory import list_flows, load_flow
from workflow_factory.api import ApiServer
from workflow_factory.steps import all_tags, list_steps


@pytest.mark.parametrize("dataset", sorted(DATASETS))
def test_the_harness_is_up_while_its_folder_exists_and_stops_when_it_is_deleted(tmp_path, dataset):
    state = tmp_path / "state"
    state.mkdir()
    server = ApiServer(state / "user.db", state / "factory.db", desktop_for, token="t", schedule_runner=FakeScheduler())
    DATASETS[dataset](state / "user.db", server)

    assert data_folder_present(state)
    shutil.rmtree(state)
    assert not data_folder_present(state)


def served_data(tmp_path, dataset):
    state = tmp_path / "state"
    state.mkdir()
    server = ApiServer(state / "user.db", state / "factory.db", desktop_for, token="t", schedule_runner=FakeScheduler())
    DATASETS[dataset](state / "user.db", server)
    return state / "user.db"


@pytest.mark.parametrize("dataset", ["everyday", "many-apps"])
def test_the_persona_data_is_built_with_generic_steps_tags_and_nodes_that_name_their_technology(tmp_path, dataset):
    db = served_data(tmp_path, dataset)
    steps = list_steps(db)
    technologies = {s.app for s in steps}

    by_name = {}
    for s in steps:
        by_name.setdefault(s.name, set()).add(s.app)
    assert any(len(apps) >= 2 for apps in by_name.values())  # one "Save" learned on two programs
    assert all_tags(db)  # pattern tags
    for name in by_name:  # named by what it does: no program in the name
        assert not [t for t in technologies if t.split(".")[0] in name.casefold()]

    flows = [load_flow(db, None, f["id"]) for f in list_flows(db, None)]
    assert flows
    for flow in flows:
        for node in (n for n in flow.nodes if n.kind == "step"):  # a daily time adds a trigger node
            assert node.technology in technologies and node.step in by_name and node.technology in by_name[node.step]
    assert any(len({n.technology for n in flow.nodes if n.kind == "step"}) >= 2 for flow in flows)  # a flow that mixes two programs


def test_runs_on_the_harness_are_dated_today_so_a_new_run_is_never_older_than_a_seeded_one(tmp_path):
    from datetime import UTC, datetime

    from workflow_factory.queue import last_runs

    db = served_data(tmp_path, "everyday")
    today = datetime.now(UTC).date().isoformat()
    assert {run["at"][:10] for run in last_runs(db).values()} == {today}  # the stand-in desktop's clock was fixed in 2026-01-01


def test_the_first_day_variant_with_a_step_holds_exactly_one_step_and_no_flow(tmp_path):
    db = served_data(tmp_path, "first-day-step")
    assert [s.name for s in list_steps(db)] == ["open-menu"] and not list_flows(db, None)


def maps_of(db):
    from workflow_factory.maps import list_maps

    return list_maps(db)


@pytest.mark.parametrize("dataset", ["first-day", "first-day-step", "everyday", "many-apps"])
def test_every_dataset_has_a_default_map_of_its_own_so_personas_do_not_depend_on_the_packaged_one(tmp_path, dataset):
    from workflow_factory.maps import default_map_path

    db = served_data(tmp_path, dataset)
    default = next(m for m in maps_of(db) if m.origin == "default")

    assert default_map_path() == default.path and default.path.parent == db.parent  # the stand-in, inside the data folder
    assert default.path.name != "default_map.db"


@pytest.mark.parametrize("dataset", ["everyday", "many-apps"])
def test_the_busy_datasets_hold_a_default_map_with_steps_a_user_map_that_receives_and_an_imported_map_made_by_import(tmp_path, dataset):
    from workflow_factory.maps import step_count

    db = served_data(tmp_path, dataset)
    by_origin = {m.origin: m for m in maps_of(db)}

    assert set(by_origin) == {"default", "mine", "imported"}
    assert by_origin["mine"].name == "My knowledge" and by_origin["mine"].receiving
    assert not by_origin["default"].receiving and not by_origin["imported"].receiving
    assert all(step_count(m) for m in by_origin.values())
    assert by_origin["imported"].path.parent == db.parent / "maps"  # the import path copies the steps into a map file of its own
    assert {m.enabled for m in by_origin.values()} == {True, False}  # a mix of switches
    assert not (db.parent / "export-scratch").exists()  # the map file the harness exported to import is gone


def test_the_user_map_holds_the_steps_the_dataset_teaches_and_the_default_one_holds_none_of_them(tmp_path):
    from workflow_factory.mapfiles import map_steps

    db = served_data(tmp_path, "everyday")
    mine = next(m for m in maps_of(db) if m.origin == "mine")
    default = next(m for m in maps_of(db) if m.origin == "default")

    assert {s.app for s in map_steps(mine)} == {"excel.exe", "winword.exe", "notepad.exe"}
    assert not {s.app for s in map_steps(mine)} & {s.app for s in map_steps(default)}


@pytest.mark.parametrize("dataset", ["first-day", "first-day-step"])
def test_the_small_first_day_datasets_keep_an_empty_default_map(tmp_path, dataset):
    from workflow_factory.maps import step_count

    db = served_data(tmp_path, dataset)
    assert step_count(next(m for m in maps_of(db) if m.origin == "default")) == 0


def test_the_first_day_real_dataset_starts_with_the_packaged_default_map_on_and_no_steps_of_the_person(tmp_path):
    from workflow_factory.mapfiles import map_steps
    from workflow_factory.maps import default_map_path

    db = served_data(tmp_path, "first-day-real")
    default = next(m for m in maps_of(db) if m.origin == "default")
    mine = [m for m in maps_of(db) if m.origin == "mine"]

    assert default.enabled and default.path == default_map_path() and default.path.name == "default_map.db"
    assert not list_flows(db, None) and all(not map_steps(m) for m in mine)
    assert {"Type text", "Bold"} <= {s.name for s in list_steps(db)}  # the real Word and Notepad steps
