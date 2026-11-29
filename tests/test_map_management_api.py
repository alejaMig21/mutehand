"""Managing the stack of knowledge maps over HTTP: the list, switches, the receiving map, order, new and copied maps."""

from test_api import call

from workflow_factory import find_step, list_steps, save_step
from workflow_factory.api import ApiServer
from workflow_factory.maps import list_maps
from workflow_factory.steps import add_tags, write_step

from fake_desktop import FakeDesktop, step


def served(tmp_path):
    server = ApiServer(tmp_path / "user.db", None, lambda app: FakeDesktop(controls=[]), token="t")
    server.start()
    return server


def ask(server, path, method="GET", body=None):
    return call(server, path, method, body, token="t")


def setup_stack(tmp_path):
    write_step(tmp_path / "factory.db", step("open-menu", "Factory menu", origin="factory"))  # the test's default map
    save_step(tmp_path / "user.db", step("save-file", "Mine"))
    save_step(tmp_path / "user.db", step("save-file", "Mine", app="excel.exe"))


def by_name(server):
    return {m["name"]: m for m in ask(server, "/api/maps")[1]}


def test_the_list_shows_the_default_map_first_marked_then_the_persons_with_origin_steps_switch_and_receiving(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        status, maps, _ = ask(server, "/api/maps")
    finally:
        server.stop()

    assert status == 200
    assert [m["origin"] for m in maps] == ["default", "mine"]
    default, mine = maps
    assert default["enabled"] and default["steps"] == 1 and not default["receiving"]
    assert mine["enabled"] and mine["steps"] == 1 and mine["receiving"]  # one step name, on two technologies
    assert sum(m["receiving"] for m in maps) == 1


def test_switching_the_default_map_off_takes_its_steps_from_the_palette_and_the_list_and_on_brings_them_back(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        default = next(iter(ask(server, "/api/maps")[1]))["id"]
        names = lambda path: sorted({s["name"] for s in ask(server, path)[1]})  # noqa: E731
        assert names("/api/steps") == names("/api/knowledge") == ["open-menu", "save-file"]

        assert ask(server, f"/api/maps/{default}/enabled", "POST", {"enabled": False})[0] == 200
        assert names("/api/steps") == names("/api/knowledge") == ["save-file"]
        assert ask(server, "/api/maps")[1][0]["enabled"] is False

        ask(server, f"/api/maps/{default}/enabled", "POST", {"enabled": True})
        assert names("/api/steps") == names("/api/knowledge") == ["open-menu", "save-file"]
    finally:
        server.stop()


def test_a_new_empty_map_appears_on_top_and_does_not_take_the_lessons_from_the_one_that_has_them(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        status, made, _ = ask(server, "/api/maps", "POST", {"name": "  Taxes  "})
        maps = ask(server, "/api/maps")[1]
    finally:
        server.stop()

    assert status == 201 and made["name"] == "Taxes" and made["steps"] == 0 and made["origin"] == "mine"
    assert [m["name"] for m in maps] == ["Default knowledge", "Taxes", "My knowledge"]  # the default, then the top layer down
    assert [m["name"] for m in maps if m["receiving"]] == ["My knowledge"]


def test_a_map_with_no_name_gets_one_and_a_name_in_use_or_too_long_is_refused_with_a_reason(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        first = ask(server, "/api/maps", "POST", {})[1]["name"]
        second = ask(server, "/api/maps", "POST", {"name": ""})[1]["name"]
        taken = ask(server, "/api/maps", "POST", {"name": "my KNOWLEDGE"})
        long = ask(server, "/api/maps", "POST", {"name": "x" * 200})
    finally:
        server.stop()

    assert first != second
    assert taken[0] == 400 and "already" in taken[1]["error"]
    assert long[0] == 400 and "long" in long[1]["error"]


def test_copying_any_map_including_the_default_makes_a_map_of_the_persons_that_receives_lessons_and_keeps_its_steps(tmp_path):
    setup_stack(tmp_path)
    add_tags(tmp_path / "user.db", "save-file", ["file"])
    server = served(tmp_path)
    try:
        default = ask(server, "/api/maps")[1][0]["id"]
        status, copy, _ = ask(server, f"/api/maps/{default}/copy", "POST", {})
        maps = by_name(server)
        user_db = tmp_path / "user.db"
        in_copy = [s.name for s in list_steps(user_db) if s.map_id == copy["id"]]
        mine = maps["My knowledge"]
        ask(server, f"/api/maps/{mine['id']}/copy", "POST", {"name": "Backup"})
        after = by_name(server)
    finally:
        server.stop()

    assert status == 201 and copy["origin"] == "mine" and copy["receiving"] and copy["steps"] == 1
    assert copy["name"] == "Default knowledge copy" and in_copy == ["open-menu"]
    assert maps["Default knowledge"]["enabled"] and not maps["Default knowledge"]["receiving"] and not mine["receiving"]
    assert after["Backup"]["receiving"] and after["Backup"]["steps"] == 1 and not after[copy["name"]]["receiving"]
    assert sum(m["receiving"] for m in after.values()) == 1


def test_a_copy_is_its_own_map_what_is_taught_into_it_does_not_reach_the_original(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        mine = by_name(server)["My knowledge"]["id"]
        ask(server, f"/api/maps/{mine}/copy", "POST", {})
        save_step(tmp_path / "user.db", step("print", "Print"))  # lessons go to the receiving map: the copy
        maps = by_name(server)
    finally:
        server.stop()

    assert maps["My knowledge copy"]["steps"] == 2 and maps["My knowledge"]["steps"] == 1


def test_the_default_map_cannot_receive_lessons_and_says_why_and_an_unknown_map_is_not_found(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        default = ask(server, "/api/maps")[1][0]["id"]
        refused = ask(server, f"/api/maps/{default}/receiving", "POST", {})
        missing = ask(server, "/api/maps/nope/receiving", "POST", {})
        missing_switch = ask(server, "/api/maps/nope/enabled", "POST", {"enabled": False})
        no_value = ask(server, f"/api/maps/{default}/enabled", "POST", {})
    finally:
        server.stop()

    assert refused[0] == 400 and "default" in refused[1]["error"]
    assert missing[0] == 404 and missing_switch[0] == 404
    assert no_value[0] == 400
    assert next(m for m in list_maps(tmp_path / "user.db") if m.origin == "mine").receiving


def test_choosing_another_map_to_receive_moves_the_marker_and_a_map_that_is_off_cannot_be_chosen(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        other = ask(server, "/api/maps", "POST", {"name": "Other"})[1]["id"]
        assert ask(server, f"/api/maps/{other}/receiving", "POST", {})[0] == 200
        assert [m["name"] for m in ask(server, "/api/maps")[1] if m["receiving"]] == ["Other"]

        mine = by_name(server)["My knowledge"]["id"]
        ask(server, f"/api/maps/{mine}/enabled", "POST", {"enabled": False})
        off = ask(server, f"/api/maps/{mine}/receiving", "POST", {})
    finally:
        server.stop()

    assert off[0] == 400 and "off" in off[1]["error"]


def test_moving_a_map_up_makes_it_win_over_the_one_below_when_both_know_the_same_step_on_the_same_technology(tmp_path):
    user_db = tmp_path / "user.db"
    save_step(user_db, step("save-file", "Lower"))
    server = served(tmp_path)
    try:
        upper = ask(server, "/api/maps", "POST", {"name": "Upper"})[1]["id"]
        ask(server, f"/api/maps/{upper}/receiving", "POST", {})
        save_step(user_db, step("save-file", "Higher"))
        assert find_step(user_db, "paint.exe", "save-file").locator.name == "Higher"

        status, order, _ = ask(server, f"/api/maps/{upper}/move", "POST", {"direction": "down"})
        assert status == 200
        assert find_step(user_db, "paint.exe", "save-file").locator.name == "Lower"
        assert [m["name"] for m in order] == ["Default knowledge", "My knowledge", "Upper"]  # the list as it is now

        ask(server, f"/api/maps/{upper}/move", "POST", {"direction": "up"})
        assert find_step(user_db, "paint.exe", "save-file").locator.name == "Higher"
    finally:
        server.stop()


def test_the_default_map_cannot_move_and_a_map_at_an_end_cannot_go_further(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        maps = ask(server, "/api/maps")[1]
        default, mine = maps[0]["id"], maps[1]["id"]
        moves = [ask(server, f"/api/maps/{default}/move", "POST", {"direction": "up"}),
                 ask(server, f"/api/maps/{mine}/move", "POST", {"direction": "up"}),
                 ask(server, f"/api/maps/{mine}/move", "POST", {"direction": "down"}),  # it is already the lowest of the persons
                 ask(server, f"/api/maps/{mine}/move", "POST", {"direction": "sideways"})]
    finally:
        server.stop()

    assert [status for status, _, _ in moves] == [400, 400, 400, 400]
    assert "default" in moves[0][1]["error"]
