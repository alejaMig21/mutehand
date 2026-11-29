
from workflow_factory import (
    Flow,
    Node,
    Status,
    answer_doubt,
    find_step,
    run_flow,
    save_step,
)
from workflow_factory.maps import IMPORTED, register_file
from workflow_factory.steps import reject_step, write_step

from fake_desktop import FakeDesktop, button, step


def flow_for(step_name):
    return Flow(nodes=[Node(id="n1", step=step_name)])


def test_local_step_shadows_factory_step_for_the_same_situation(tmp_path):
    factory_db, user_db = tmp_path / "factory.db", tmp_path / "user.db"
    write_step(factory_db, step("open-menu", "Factory menu", origin="factory"))
    save_step(user_db, step("open-menu", "My menu"))
    desktop = FakeDesktop(controls=[button("Factory menu"), button("My menu")])

    run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert [c.name for c in desktop.clicks] == ["My menu"]


def test_factory_database_is_only_read_never_written(tmp_path):
    factory_db, user_db = tmp_path / "factory.db", tmp_path / "user.db"
    write_step(factory_db, step("open-menu", "Menu", origin="factory"))
    before = factory_db.read_bytes()
    desktop = FakeDesktop(controls=[button("Menu")])

    run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert [c.name for c in desktop.clicks] == ["Menu"]
    assert factory_db.read_bytes() == before


def test_version_change_marks_steps_to_revalidate_keeps_them_and_blocks_replay(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "Menu", version="1.0"))
    save_step(user_db, step("other", "Other", version="1.0"))
    desktop = FakeDesktop(controls=[button("Menu")], version="2.0")

    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert desktop.clicks == []
    assert result.blocked == {"n1": "to_revalidate"}
    kept = [find_step(user_db, "paint.exe", n) for n in ("open-menu", "other")]
    assert [k.status for k in kept] == [Status.TO_REVALIDATE, Status.TO_REVALIDATE]


def test_step_replays_again_once_it_is_re_measured_on_the_new_version(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "Menu", version="1.0"))
    desktop = FakeDesktop(controls=[button("Menu")], version="2.0")
    run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)
    assert desktop.clicks == []

    save_step(user_db, step("open-menu", "Menu", version="2.0"))
    answer_doubt(user_db, 1)
    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert [c.name for c in desktop.clicks] == ["Menu"]
    assert result.blocked == {}


def test_default_map_step_learned_on_another_version_is_tried_not_blocked_and_the_map_is_never_written(tmp_path):
    factory_db, user_db = tmp_path / "factory.db", tmp_path / "user.db"
    write_step(factory_db, step("open-menu", "Menu", version="1.0", origin="factory"))
    before = factory_db.read_bytes()
    desktop = FakeDesktop(controls=[button("Menu")], version="2.0")  # every other machine has another version than the lesson's

    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert [c.name for c in desktop.clicks] == ["Menu"] and result.blocked == {}
    assert factory_db.read_bytes() == before


def test_imported_map_step_on_another_version_is_tried_too(tmp_path):
    user_db, file = tmp_path / "user.db", tmp_path / "theirs.db"
    write_step(file, step("open-menu", "Menu", version="1.0"))
    register_file(user_db, file, "Theirs", IMPORTED)
    desktop = FakeDesktop(controls=[button("Menu")], version="2.0")

    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert [c.name for c in desktop.clicks] == ["Menu"] and result.blocked == {}


def test_a_step_not_confirmed_here_whose_control_is_missing_leaves_the_normal_doubt_not_a_version_stop(tmp_path):
    factory_db, user_db = tmp_path / "factory.db", tmp_path / "user.db"
    write_step(factory_db, step("open-menu", "Menu", version="1.0", origin="factory"))
    desktop = FakeDesktop(controls=[button("Other")], version="2.0")

    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert desktop.clicks == [] and result.blocked == {"n1": "control_not_found"}


def test_once_a_default_step_has_worked_here_an_update_asks_to_learn_it_again(tmp_path):
    factory_db, user_db = tmp_path / "factory.db", tmp_path / "user.db"
    write_step(factory_db, step("open-menu", "Menu", version="1.0", origin="factory", effect="revealed"))
    controls = [button("Menu")]
    reveals = {("button", "Menu"): [button("Next")]}
    first = FakeDesktop(controls=controls, reveals=reveals, version="2.0")
    run_flow(flow_for("open-menu"), desktop=first, user_db=user_db)
    assert [c.name for c in first.clicks] == ["Menu"]

    again = FakeDesktop(controls=controls, reveals=reveals, version="2.0")
    assert run_flow(flow_for("open-menu"), desktop=again, user_db=user_db).blocked == {}  # the same version: still fine
    assert again.clicks != []

    updated = FakeDesktop(controls=controls, reveals=reveals, version="3.0")
    result = run_flow(flow_for("open-menu"), desktop=updated, user_db=user_db)

    assert updated.clicks == [] and result.blocked == {"n1": "to_revalidate"}


def test_a_default_step_the_person_blocked_stays_blocked_on_another_version(tmp_path):
    factory_db, user_db = tmp_path / "factory.db", tmp_path / "user.db"
    write_step(factory_db, step("open-menu", "Menu", version="1.0", origin="factory"))
    reject_step(user_db, "paint.exe", "open-menu")
    desktop = FakeDesktop(controls=[button("Menu")], version="2.0")

    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert desktop.clicks == [] and result.blocked == {"n1": "rejected"}


def test_unknown_step_stops_the_flow_without_clicking(tmp_path):
    desktop = FakeDesktop(controls=[button("Menu")])

    result = run_flow(flow_for("never-taught"), desktop=desktop, user_db=tmp_path / "user.db")

    assert result.stopped == "n1" and desktop.clicks == []


def test_version_change_does_not_lift_a_rejection(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("open-menu", "Menu", version="1.0", status=Status.REJECTED))
    desktop = FakeDesktop(controls=[button("Menu")], version="2.0")

    run_flow(flow_for("open-menu"), desktop=desktop, user_db=user_db)

    assert find_step(user_db, "paint.exe", "open-menu").status == Status.REJECTED


def test_a_missing_default_map_file_means_no_default_steps(tmp_path):
    desktop = FakeDesktop(controls=[button("Menu")])

    result = run_flow(flow_for("open-menu"), desktop=desktop, user_db=tmp_path / "user.db")

    assert result.stopped == "n1" and desktop.clicks == []  # no step anywhere, and no crash
