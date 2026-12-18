"""Dormitory rule: female and male students never share a room (real PostgreSQL, see conftest.py)."""

import os

import pytest

from tests.test_matching_api import QUIET, QUIET_2, manager, student
from tests.test_roommate_agreement import client, clean, room  # noqa: F401  (shared fixtures)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")


def groups(client, headers, status="proposed") -> list[dict]:
    return client.get(f"/api/manager/groups?status={status}", headers=headers).json()


def member_ids(group: dict) -> set[int]:
    return {m["id"] for m in group["result"]["members"]}


def test_matching_never_mixes_female_and_male_students(client):
    # Answers make the best pairs cross-gender (QUIET with QUIET, QUIET_2 with QUIET_2).
    f1, _ = student(client, "Aliya Serikova", letters=QUIET, gender="female")
    m1, _ = student(client, "Arman Bek", letters=QUIET, gender="male")
    f2, _ = student(client, "Dana Bekova", letters=QUIET_2, gender="female")
    m2, _ = student(client, "Dias Omar", letters=QUIET_2, gender="male")
    headers = manager(client)
    assert client.post("/api/matching/runs", headers=headers).status_code == 201

    found = sorted(member_ids(g) for g in groups(client, headers))
    assert sorted(found, key=min) == sorted([{f1, f2}, {m1, m2}], key=min)
    students = {s["id"]: s for s in client.get("/api/matching/overview", headers=headers).json()["students"]}
    assert students[f1]["gender"] == "female" and students[m1]["gender"] == "male"


def test_student_without_gender_is_not_matched_until_they_answer(client):
    a, a_headers = student(client, "Aliya Serikova", letters=QUIET, gender=None)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2, gender="female")
    dashboard = client.get("/api/student/dashboard", headers=a_headers).json()
    assert dashboard["gender"] == {"gender": None, "can_change": True}
    assert dashboard["user"]["gender"] is None

    headers = manager(client)
    client.post("/api/matching/runs", headers=headers)
    assert groups(client, headers) == []
    overview = client.get("/api/matching/overview", headers=headers).json()
    assert overview["waiting_for_questionnaire"] == 1
    listed = {s["id"]: s for s in client.get("/api/manager/students", headers=headers).json()}
    assert listed[a]["gender"] is None

    # A student whose questionnaire is already submitted can still add the missing answer.
    response = client.put("/api/student/gender", json={"gender": "female"}, headers=a_headers)
    assert response.status_code == 200
    client.post("/api/matching/runs", headers=headers)
    assert [member_ids(g) for g in groups(client, headers)] == [{a, b}]


def test_gender_is_locked_once_in_a_group(client):
    a, a_headers = student(client, "Aliya Serikova", letters=QUIET)
    student(client, "Dana Bekova", letters=QUIET_2)
    headers = manager(client)
    client.post("/api/matching/runs", headers=headers)

    assert client.get("/api/student/dashboard", headers=a_headers).json()["gender"]["can_change"] is False
    refused = client.put("/api/student/gender", json={"gender": "male"}, headers=a_headers)
    assert refused.status_code == 409
    assert client.put("/api/student/gender", json={"gender": "female"}, headers=a_headers).status_code == 200
    assert client.put("/api/student/gender", json={"gender": "other"}, headers=a_headers).status_code == 422


def test_manager_cannot_build_a_mixed_group(client):
    f1, _ = student(client, "Aliya Serikova", letters=QUIET)
    f2, _ = student(client, "Dana Bekova", letters=QUIET_2)
    m1, _ = student(client, "Arman Bek", letters=QUIET, gender="male")
    m2, _ = student(client, "Dias Omar", letters=QUIET_2, gender="male")
    headers = manager(client)
    client.post("/api/matching/runs", headers=headers)
    female_group = next(g for g in groups(client, headers) if f1 in member_ids(g))

    preview = client.post("/api/manager/groups/preview", json={"user_ids": [f1, m1]}, headers=headers).json()
    assert "Female and male students cannot share a room." in preview["errors"]
    changed = client.put(f"/api/manager/groups/{female_group['id']}/members", json={"user_ids": [f1, m2]}, headers=headers)
    assert changed.status_code == 409
    assert "Female and male students cannot share a room." in changed.json()["detail"]

    # The single-gender group is still approved into a room as before.
    room_id = room(client, headers, "201")
    approved = client.post(f"/api/manager/groups/{female_group['id']}/approve", json={"room_id": room_id}, headers=headers)
    assert approved.status_code == 200, approved.text
