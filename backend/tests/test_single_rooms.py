"""Single rooms: the Housing Office places a single-room student alone in a free single room (real PostgreSQL)."""

import os

import pytest

from tests.test_matching_api import manager, student
from tests.test_roommate_agreement import client, clean, pair, room  # noqa: F401  (shared fixtures)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")


def test_manager_places_a_single_room_student(client):
    s_id, s = student(client, "Aliya Serikova", room="single")
    headers = manager(client)
    single = room(client, headers, "301", capacity=1)
    double = room(client, headers, "201", capacity=2)

    listed = {x["id"]: x for x in client.get("/api/manager/students", headers=headers).json()}
    assert listed[s_id]["status"] == "single_room"
    options = client.get(f"/api/manager/students/{s_id}/single-room-options", headers=headers).json()
    fits = {o["id"]: o["fits"] for o in options}
    assert fits == {single: True, double: False}

    assert client.post(f"/api/manager/students/{s_id}/single-room", json={"room_id": double}, headers=headers).status_code == 409
    response = client.post(f"/api/manager/students/{s_id}/single-room", json={"room_id": single}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "assigned"
    assert response.json()["room"]["id"] == single
    assert response.json()["group"] is None

    dashboard = client.get("/api/student/dashboard", headers=s).json()
    assert dashboard["room"]["number"] == "301"
    # The single-room student can use My room (feedback and relocation) like everybody placed.
    assert client.get("/api/student/feedback", headers=s).json()["placed"] is True
    assert client.get("/api/student/relocations", headers=s).json()["can_request"] is True

    detail = client.get(f"/api/manager/rooms/{single}", headers=headers).json()
    assert detail["occupants"][0]["group_id"] is None
    assert client.post(f"/api/manager/students/{s_id}/single-room", json={"room_id": single}, headers=headers).status_code == 409

    # Another single-room student cannot get the same (full) room.
    t_id, _ = student(client, "Dana Bekova", room="single")
    taken = client.post(f"/api/manager/students/{t_id}/single-room", json={"room_id": single}, headers=headers)
    assert taken.status_code == 409

    removed = client.delete(f"/api/manager/students/{s_id}/single-room", headers=headers)
    assert removed.status_code == 200 and removed.json()["status"] == "single_room"
    assert client.get("/api/student/dashboard", headers=s).json()["room"] is None
    assert client.delete(f"/api/manager/students/{s_id}/single-room", headers=headers).status_code == 409


def test_single_room_rules(client):
    p = pair(client)  # two double-room students placed in room 201 by a group
    shared_id = p["a_id"]
    single = room(client, p["m"], "301", capacity=1)
    response = client.post(f"/api/manager/students/{shared_id}/single-room", json={"room_id": single}, headers=p["m"])
    assert response.status_code == 409
    # A shared-room placement is not removed here.
    assert client.delete(f"/api/manager/students/{shared_id}/single-room", headers=p["m"]).status_code == 409
    assert client.post(f"/api/manager/students/{shared_id}/single-room", json={"room_id": single}, headers=p["a"]).status_code == 403
    assert client.post("/api/manager/students/9999/single-room", json={"room_id": single}, headers=p["m"]).status_code == 404
