"""Exporting, importing and deleting knowledge maps over HTTP (knowledge maps, ticket 05)."""

import json

from test_api import call

from workflow_factory import mark_private, save_step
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
    write_step(tmp_path / "factory.db", step("open-menu", "Factory menu", origin="factory"))
    save_step(tmp_path / "user.db", step("save-file", "Mine"))
    save_step(tmp_path / "user.db", step("save-file", "Mine", app="excel.exe"))
    add_tags(tmp_path / "user.db", "save-file", ["file"])


def mine(server):
    return next(m for m in ask(server, "/api/maps")[1] if m["origin"] == "mine")


def test_export_gives_the_file_a_name_to_save_it_under_and_how_many_steps_a_private_program_kept_out(tmp_path):
    setup_stack(tmp_path)
    mark_private(tmp_path / "user.db", "excel.exe")
    server = served(tmp_path)
    try:
        status, got, _ = ask(server, f"/api/maps/{mine(server)['id']}/export")
        default = ask(server, f"/api/maps/{ask(server, '/api/maps')[1][0]['id']}/export")
        missing = ask(server, "/api/maps/nope/export")
    finally:
        server.stop()

    assert status == 200 and got["left_out"] == 1 and got["filename"].endswith(".mutehand-map.json")
    assert got["file"]["kind"] == "mutehand-map" and [s["app"] for s in got["file"]["steps"]] == ["paint.exe"]
    assert got["file"]["tags"] == {"save-file": ["file"]}
    assert default[0] == 200 and default[1]["file"]["name"] == "Default knowledge"  # the default map can be exported
    assert missing[0] == 404


def test_importing_the_exported_file_adds_a_new_imported_map_on_top_whose_steps_are_not_confirmed(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        exported = ask(server, f"/api/maps/{mine(server)['id']}/export")[1]["file"]
        status, made, _ = ask(server, "/api/maps/import", "POST", {"text": json.dumps(exported)})
        maps = ask(server, "/api/maps")[1]
        rows = ask(server, "/api/knowledge")[1]
    finally:
        server.stop()

    assert status == 201 and made["origin"] == "imported" and made["name"] == "My knowledge 2" and made["steps"] == 1
    assert [m["name"] for m in maps] == ["Default knowledge", "My knowledge 2", "My knowledge"]
    assert not made["receiving"] and [m["name"] for m in maps if m["receiving"]] == ["My knowledge"]
    save_file = next(r for r in rows if r["name"] == "save-file")
    assert save_file["tags"] == ["file"]
    # the imported map is the top layer, so it answers for the step; nothing has worked here with it yet
    assert {(t["map"], t["not_confirmed"]) for t in save_file["technologies"]} == {("My knowledge 2", True)}


def test_a_bad_file_is_refused_with_a_plain_reason_and_creates_nothing(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        refusals = [ask(server, "/api/maps/import", "POST", {"text": text}) for text in (
            "not a map at all", json.dumps({"kind": "mutehand-map", "version": 1, "name": "A", "steps": [{}]}),
            json.dumps({"kind": "mutehand-map", "version": 9, "name": "A", "steps": []}))]
        no_text = ask(server, "/api/maps/import", "POST", {})
        maps = ask(server, "/api/maps")[1]
    finally:
        server.stop()

    assert [status for status, _, _ in refusals] == [400, 400, 400] and no_text[0] == 400
    said = [body["error"] for _, body, _ in refusals]
    assert "not a Mutehand map" in said[0] and "damaged" in said[1] and "newer" in said[2]
    assert [m["name"] for m in maps] == ["Default knowledge", "My knowledge"]
    assert len(list((tmp_path / "maps").iterdir())) == 1


def test_a_file_over_the_cap_is_refused_as_too_large_and_creates_nothing(tmp_path, monkeypatch):
    setup_stack(tmp_path)
    monkeypatch.setattr("workflow_factory.mapfiles.MAX_MAP_BYTES", 2000)
    server = served(tmp_path)
    try:
        small = ask(server, "/api/maps/import", "POST", {"text": "x" * 1500})
        large = ask(server, "/api/maps/import", "POST", {"text": "x" * 3000})
        maps = ask(server, "/api/maps")[1]
    finally:
        server.stop()

    assert small[0] == 400 and "not a Mutehand map" in small[1]["error"]  # read, found not to be a map
    assert large[0] == 413 and "too large" in large[1]["error"]
    assert len(maps) == 2


def test_deleting_a_map_takes_its_steps_out_at_once_and_the_deleted_list_offers_the_undo_that_brings_it_back(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        before = ask(server, "/api/maps")[1]
        status, after, _ = ask(server, f"/api/maps/{mine(server)['id']}", "DELETE")
        steps = {s["name"] for s in ask(server, "/api/steps")[1]}
        knowledge = {r["name"] for r in ask(server, "/api/knowledge")[1]}
        deleted = ask(server, "/api/maps/deleted")[1]
        restored = ask(server, f"/api/maps/{deleted[0]['id']}/restore", "POST")
        after_undo = ask(server, "/api/maps")[1]
        steps_back = {s["name"] for s in ask(server, "/api/steps")[1]}
        nothing_deleted = ask(server, "/api/maps/deleted")[1]
    finally:
        server.stop()

    assert status == 200 and [m["name"] for m in after] == ["Default knowledge"]
    assert steps == knowledge == {"open-menu"}
    assert [(d["name"], d["steps"]) for d in deleted] == [("My knowledge", 1)]
    assert restored[0] == 200 and after_undo == before and steps_back == {"open-menu", "save-file"}
    assert nothing_deleted == []


def test_the_default_map_cannot_be_deleted_and_an_unknown_map_or_undo_is_not_found(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        default = ask(server, "/api/maps")[1][0]["id"]
        refused = ask(server, f"/api/maps/{default}", "DELETE")
        unknown = ask(server, "/api/maps/nope", "DELETE")
        no_undo = ask(server, "/api/maps/nope/restore", "POST")
        maps = ask(server, "/api/maps")[1]
    finally:
        server.stop()

    assert refused[0] == 400 and "cannot be deleted" in refused[1]["error"]
    assert unknown[0] == 404 and no_undo[0] == 404 and len(maps) == 2


def test_deleting_the_receiving_map_hands_lessons_to_another_of_the_persons_maps_or_to_none(tmp_path):
    setup_stack(tmp_path)
    server = served(tmp_path)
    try:
        taxes = ask(server, "/api/maps", "POST", {"name": "Taxes"})[1]
        first = next(m["id"] for m in ask(server, "/api/maps")[1] if m["name"] == "My knowledge")
        after_first = ask(server, f"/api/maps/{first}", "DELETE")[1]
        after_taxes = ask(server, f"/api/maps/{taxes['id']}", "DELETE")[1]
    finally:
        server.stop()

    assert [m["name"] for m in after_first if m["receiving"]] == ["Taxes"]
    assert not any(m["receiving"] for m in after_taxes)
    assert [m.name for m in list_maps(tmp_path / "user.db") if m.receiving] == []
