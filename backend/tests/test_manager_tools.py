"""Housing Office tools for real use: groups made by hand, password reset, room type change (real PostgreSQL)."""

import os

import pytest

from tests.test_matching_api import PASSWORD, QUIET, QUIET_2, manager, student
from tests.test_roommate_agreement import client, clean, room  # noqa: F401  (shared fixtures)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")


def test_left_over_student_is_placed_with_a_group_made_by_hand(client):
    a, _ = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2)
    c, c_headers = student(client, "Saule Akhmet", letters=QUIET)  # three doubles: one is left over
    d, _ = student(client, "Zhanel Nurgali", room="triple", letters=QUIET_2)
    headers = manager(client)
    client.post("/api/matching/runs", headers=headers)
    proposed = client.get("/api/manager/groups?status=proposed", headers=headers).json()
    grouped = {m["id"] for g in proposed for m in g["result"]["members"]}
    left = ({a, b, c} - grouped).pop()

    response = client.post("/api/manager/groups", json={"user_ids": [left, d]}, headers=headers)
    assert response.status_code == 201, response.text
    group = response.json()
    assert group["status"] == "proposed" and group["room_type"] == "double"
    assert {m["id"] for m in group["result"]["members"]} == {left, d}

    room_id = room(client, headers, "205")
    approved = client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": room_id}, headers=headers)
    assert approved.status_code == 200, approved.text

    # Same checks as changing a group: nobody twice, no mixed genders, questionnaire needed.
    assert client.post("/api/manager/groups", json={"user_ids": [left, d]}, headers=headers).status_code == 409
    m, _ = student(client, "Arman Bek", letters=QUIET, gender="male")
    other = next(x for x in (a, b, c) if x != left)
    mixed = client.post("/api/manager/groups", json={"user_ids": [other, m]}, headers=headers)
    assert mixed.status_code == 409
    assert client.post("/api/manager/groups", json={"user_ids": [other]}, headers=headers).status_code == 422
    assert client.post("/api/manager/groups", json={"user_ids": [a, b]}, headers=c_headers).status_code == 403


def test_password_reset_and_change(client):
    a, a_headers = student(client, "Aliya Serikova")
    headers = manager(client)
    response = client.post(f"/api/manager/students/{a}/reset-password", headers=headers)
    assert response.status_code == 200
    temporary = response.json()["temporary_password"]
    assert len(temporary) == 10

    # Old sign-ins end, the old password stops working, the temporary one works.
    assert client.get("/api/auth/me", headers=a_headers).status_code == 401
    assert client.post("/api/auth/login", json={"email": "aliya.serikova@kbtu.kz", "password": PASSWORD}).status_code == 401
    login = client.post("/api/auth/login", json={"email": "aliya.serikova@kbtu.kz", "password": temporary})
    assert login.status_code == 200
    new_headers = {"Authorization": f"Bearer {login.json()['token']}"}

    wrong = client.put("/api/auth/password", json={"current_password": "nope", "new_password": "fresh2026pass"}, headers=new_headers)
    assert wrong.status_code == 400
    weak = client.put("/api/auth/password", json={"current_password": temporary, "new_password": "short"}, headers=new_headers)
    assert weak.status_code == 422
    ok = client.put("/api/auth/password", json={"current_password": temporary, "new_password": "fresh2026pass"}, headers=new_headers)
    assert ok.status_code == 204
    assert client.post("/api/auth/login", json={"email": "aliya.serikova@kbtu.kz", "password": "fresh2026pass"}).status_code == 200

    assert client.post(f"/api/manager/students/{a}/reset-password", headers=new_headers).status_code == 403
    assert client.post("/api/manager/students/9999/reset-password", headers=headers).status_code == 404


def test_manager_changes_room_type_until_the_student_is_grouped(client):
    a, a_headers = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2)
    headers = manager(client)
    # The student cannot change it after the questionnaire, the Housing Office can.
    assert client.put("/api/student/room-preference", json={"room_type": "triple"}, headers=a_headers).status_code == 409
    response = client.put(f"/api/manager/students/{a}/room-type", json={"room_type": "single"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["room_preference"] == "single"
    assert response.json()["status"] == "single_room"

    client.put(f"/api/manager/students/{a}/room-type", json={"room_type": "double"}, headers=headers)
    client.post("/api/matching/runs", headers=headers)
    locked = client.put(f"/api/manager/students/{a}/room-type", json={"room_type": "triple"}, headers=headers)
    assert locked.status_code == 409
