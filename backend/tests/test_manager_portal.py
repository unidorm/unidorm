"""Phase 4 Housing Manager Portal against a real PostgreSQL database (see conftest.py)."""

import os

import pytest
from sqlalchemy import text

from tests.test_matching_api import PARTY, PARTY_2, QUIET, QUIET_2, auth, manager, student

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from app.db.base import Base
    from app.db.init_db import init_db
    from app.db.session import engine
    from app.main import app

    Base.metadata.drop_all(bind=engine)
    with engine.begin() as connection:
        connection.execute(
            text(
                "DROP TYPE IF EXISTS room_type, user_role, survey_answer_type, survey_response_status,"
                " roommate_group_status"
            )
        )
    init_db()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def clean(client):
    from app.db.session import engine

    yield
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users, matching_runs, rooms RESTART IDENTITY CASCADE"))


def room(client, headers, number: str, capacity: int = 2, building: str = "Block A") -> int:
    response = client.post(
        "/api/manager/rooms", json={"building": building, "number": number, "floor": 2, "capacity": capacity}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def two_pairs(client):
    """Two quiet and two loud double-room students, matched into two proposed groups."""
    ids = {
        "quiet1": student(client, "Aliya Serikova", letters=QUIET)[0],
        "quiet2": student(client, "Dana Bekova", letters=QUIET_2)[0],
        "loud1": student(client, "Arman Zhaksylyk", letters=PARTY)[0],
        "loud2": student(client, "Dias Omarov", letters=PARTY_2)[0],
    }
    headers = manager(client)
    assert client.post("/api/matching/runs", headers=headers).status_code == 201
    groups = client.get("/api/manager/groups?status=proposed", headers=headers).json()
    assert len(groups) == 2
    return ids, headers, groups


# --- access ---------------------------------------------------------------------------------------


def test_students_cannot_use_manager_endpoints(client):
    _, student_headers = student(client, "Aliya Serikova", letters=QUIET)
    for method, path in [
        ("get", "/api/manager/dashboard"),
        ("get", "/api/manager/rooms"),
        ("get", "/api/manager/rooms/1"),
        ("get", "/api/manager/students"),
        ("get", "/api/manager/groups"),
        ("get", "/api/manager/groups/1"),
    ]:
        assert getattr(client, method)(path).status_code == 401
        assert getattr(client, method)(path, headers=student_headers).status_code == 403
    for path, body in [
        ("/api/manager/rooms", {"building": "A", "number": "1", "capacity": 2}),
        ("/api/manager/groups/preview", {"user_ids": [1, 2]}),
        ("/api/manager/groups/1/approve", {"room_id": 1}),
        ("/api/manager/groups/1/assign-room", {"room_id": 1}),
    ]:
        assert client.post(path, json=body, headers=student_headers).status_code == 403
    assert client.put("/api/manager/groups/1/members", json={"user_ids": [1, 2]}, headers=student_headers).status_code == 403


# --- dashboard and rooms ------------------------------------------------------------------------


def test_dashboard_counts_come_from_the_database(client):
    headers = manager(client)
    empty = client.get("/api/manager/dashboard", headers=headers).json()
    assert empty["total_rooms"] == 0 and empty["total_students"] == 0 and empty["pending_groups"] == 0

    ids, headers, groups = two_pairs(client)
    student(client, "No Survey", room="triple")
    room(client, headers, "201")
    room(client, headers, "301", capacity=3)
    stats = client.get("/api/manager/dashboard", headers=headers).json()
    assert stats["total_rooms"] == 2 and stats["total_capacity"] == 5 and stats["available_places"] == 5
    assert stats["total_students"] == 5 and stats["questionnaires_submitted"] == 4
    assert stats["pending_groups"] == 2 and stats["approved_groups"] == 0 and stats["occupied_rooms"] == 0


def test_room_numbers_are_unique_per_building(client):
    headers = manager(client)
    room(client, headers, "201")
    response = client.post("/api/manager/rooms", json={"building": "Block A", "number": "201", "capacity": 2}, headers=headers)
    assert response.status_code == 409
    room(client, headers, "201", building="Block B")
    assert client.post("/api/manager/rooms", json={"building": "A", "number": "1", "capacity": 5}, headers=headers).status_code == 422
    assert client.get("/api/manager/rooms/999", headers=headers).status_code == 404


# --- red flags ----------------------------------------------------------------------------------


def test_red_flags_come_from_real_answers(client):
    a, _ = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Arman Zhaksylyk", letters=PARTY)
    c, _ = student(client, "Dana Bekova", letters=QUIET)
    headers = manager(client)

    same = client.post("/api/manager/groups/preview", json={"user_ids": [a, c]}, headers=headers).json()
    assert same["red_flags"] == [] and same["red_flag_counts"] == {"high": 0, "medium": 0}

    body = client.post("/api/manager/groups/preview", json={"user_ids": [a, b]}, headers=headers).json()
    flags = body["red_flags"]
    assert body["red_flag_counts"]["high"] > 0
    assert {flag["category"] for flag in flags} == {"sleep", "noise", "cleanliness", "visitors", "study"}
    bedtime = next(flag for flag in flags if flag["rule"] == "bedtime")
    assert bedtime["severity"] == "high" and bedtime["rule_score"] == 0
    assert bedtime["evidence"] == [
        {"code": "Q1", "question": bedtime["evidence"][0]["question"], "answer_1": "Before 10 PM", "answer_2": bedtime["evidence"][0]["answer_2"]}
    ]
    assert "Before 10 PM" in bedtime["explanation"] and "Aliya Serikova" in bedtime["explanation"]
    # Same scores as the Phase 3 compare endpoint: no second algorithm.
    compare = client.post("/api/matching/compare", json={"user_ids": [a, b]}, headers=headers).json()
    assert body["result"]["room_score"] == compare["room_score"]
    assert [c["score"] for c in body["categories"]] == [compare["pairs"][0]["category_scores"][k] for k in ["sleep", "noise", "cleanliness", "visitors", "study"]]


# --- approving into a room ----------------------------------------------------------------------


def test_approve_places_students_and_updates_occupancy(client):
    ids, headers, groups = two_pairs(client)
    room_id = room(client, headers, "201")
    group = next(g for g in groups if ids["quiet1"] in {m["id"] for m in g["result"]["members"]})
    other = next(g for g in groups if g["id"] != group["id"])

    detail = client.get(f"/api/manager/groups/{group['id']}", headers=headers).json()
    assert detail["status"] == "proposed" and detail["room"] is None and len(detail["categories"]) == 5

    # Nothing is placed before the manager approves.
    assert client.get(f"/api/manager/rooms/{room_id}", headers=headers).json()["occupants_count"] == 0
    suggested = client.get(f"/api/manager/rooms/{room_id}", headers=headers).json()["suggested_groups"]
    assert {g["id"] for g in suggested} == {g["id"] for g in groups}

    response = client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": room_id}, headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved" and response.json()["room"]["number"] == "201"

    detail = client.get(f"/api/manager/rooms/{room_id}", headers=headers).json()
    assert detail["occupants_count"] == 2 and detail["status"] == "full" and detail["available_places"] == 0
    assert {o["id"] for o in detail["occupants"]} == {m["id"] for m in group["result"]["members"]}
    assert detail["suggested_groups"] == []

    # Approving twice, or a second group into the full room, is refused.
    assert client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": room_id}, headers=headers).status_code == 409
    full = client.post(f"/api/manager/groups/{other['id']}/approve", json={"room_id": room_id}, headers=headers)
    assert full.status_code == 409 and "free" in full.json()["detail"]
    assert client.get(f"/api/manager/groups/{other['id']}", headers=headers).json()["status"] == "proposed"

    stats = client.get("/api/manager/dashboard", headers=headers).json()
    assert stats["occupied_rooms"] == 1 and stats["assigned_students"] == 2 and stats["approved_groups"] == 1

    # The student sees the room number.
    login = client.post("/api/auth/login", json={"email": "aliya.serikova@kbtu.kz", "password": "dorm2026pass"}).json()
    mine = client.get("/api/student/matching", headers=auth(login["token"])).json()
    assert mine["state"] == "matched" and mine["room"]["number"] == "201"

    students = client.get("/api/manager/students?status=assigned", headers=headers).json()
    assert len(students) == 2 and all(s["room"]["id"] == room_id for s in students)
    assert len(client.get(f"/api/manager/students?room_id={room_id}", headers=headers).json()) == 2


def test_room_type_must_match_and_room_must_exist(client):
    ids, headers, groups = two_pairs(client)
    triple = room(client, headers, "301", capacity=3)
    response = client.post(f"/api/manager/groups/{groups[0]['id']}/approve", json={"room_id": triple}, headers=headers)
    assert response.status_code == 409
    assert client.post(f"/api/manager/groups/{groups[0]['id']}/approve", json={"room_id": 999}, headers=headers).status_code == 404
    assert client.post("/api/manager/groups/999/approve", json={"room_id": triple}, headers=headers).status_code == 404
    options = client.get(f"/api/manager/groups/{groups[0]['id']}/room-options", headers=headers).json()
    assert options[0]["fits"] is False and "double" in options[0]["reason"]


def test_phase3_approval_without_room_can_get_a_room_later(client):
    ids, headers, groups = two_pairs(client)
    assert client.post(f"/api/matching/groups/{groups[0]['id']}/approve", headers=headers).status_code == 200
    assert client.get("/api/manager/dashboard", headers=headers).json()["approved_without_room"] == 1
    room_id = room(client, headers, "201")
    response = client.post(f"/api/manager/groups/{groups[0]['id']}/assign-room", json={"room_id": room_id}, headers=headers)
    assert response.status_code == 200 and response.json()["room"]["id"] == room_id
    again = client.post(f"/api/manager/groups/{groups[0]['id']}/assign-room", json={"room_id": room_id}, headers=headers)
    assert again.status_code == 409
    proposed = client.post(f"/api/manager/groups/{groups[1]['id']}/assign-room", json={"room_id": room_id}, headers=headers)
    assert proposed.status_code == 409


# --- changing a group ---------------------------------------------------------------------------


def test_change_group_recalculates_and_stays_proposed(client):
    ids, headers, groups = two_pairs(client)
    by_members = {frozenset(m["id"] for m in g["result"]["members"]): g for g in groups}
    quiet = by_members[frozenset({ids["quiet1"], ids["quiet2"]})]
    loud = by_members[frozenset({ids["loud1"], ids["loud2"]})]

    # A student from another active group cannot be added.
    blocked = client.post(
        "/api/manager/groups/preview", json={"user_ids": [ids["quiet1"], ids["loud1"]], "group_id": quiet["id"]}, headers=headers
    ).json()
    assert any("already in proposed group" in error for error in blocked["errors"])
    response = client.put(f"/api/manager/groups/{quiet['id']}/members", json={"user_ids": [ids["quiet1"], ids["loud1"]]}, headers=headers)
    assert response.status_code == 409

    # Free a student by rejecting the loud group, then move one of them in.
    assert client.post(f"/api/matching/groups/{loud['id']}/reject", headers=headers).status_code == 200
    preview = client.post(
        "/api/manager/groups/preview", json={"user_ids": [ids["quiet1"], ids["loud1"]], "group_id": quiet["id"]}, headers=headers
    ).json()
    assert preview["errors"] == [] and preview["result"]["room_score"] < quiet["result"]["room_score"]
    assert preview["red_flag_counts"]["high"] > 0
    # Preview saved nothing.
    unchanged = client.get(f"/api/manager/groups/{quiet['id']}", headers=headers).json()
    assert {m["id"] for m in unchanged["result"]["members"]} == {ids["quiet1"], ids["quiet2"]}

    saved = client.put(f"/api/manager/groups/{quiet['id']}/members", json={"user_ids": [ids["quiet1"], ids["loud1"]]}, headers=headers)
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["status"] == "proposed" and body["modified_by"] == "Aigerim Nurlanova"
    assert body["result"]["room_score"] == preview["result"]["room_score"]
    # Persisted: the stored snapshot score was recalculated too.
    overview = client.get("/api/matching/overview", headers=headers).json()
    stored = next(g for g in overview["proposed"] if g["id"] == quiet["id"])
    assert stored["result"]["room_score"] == preview["result"]["room_score"]
    status = {s["id"]: s["status"] for s in client.get("/api/manager/students", headers=headers).json()}
    assert status[ids["quiet2"]] == "waiting" and status[ids["loud1"]] == "proposed"


def test_group_capacity_and_questionnaire_are_checked(client):
    ids, headers, groups = two_pairs(client)
    extra, _ = student(client, "Extra Student", letters=QUIET)
    draft, _ = student(client, "Draft Student", letters=QUIET, submit=False)
    group = groups[0]
    members = [m["id"] for m in group["result"]["members"]]
    too_many = client.put(f"/api/manager/groups/{group['id']}/members", json={"user_ids": members + [extra]}, headers=headers)
    assert too_many.status_code == 409 and "places" in too_many.json()["detail"]
    not_submitted = client.put(f"/api/manager/groups/{group['id']}/members", json={"user_ids": [members[0], draft]}, headers=headers)
    assert not_submitted.status_code == 409
    assert client.put(f"/api/manager/groups/{group['id']}/members", json={"user_ids": [members[0]]}, headers=headers).status_code == 422
    assert client.put(f"/api/manager/groups/{group['id']}/members", json={"user_ids": [members[0], 9999]}, headers=headers).status_code == 404


def test_approved_group_cannot_be_changed_and_students_stay_in_one_room(client):
    ids, headers, groups = two_pairs(client)
    room_a = room(client, headers, "201")
    room(client, headers, "202")
    group = groups[0]
    members = [m["id"] for m in group["result"]["members"]]
    assert client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": room_a}, headers=headers).status_code == 200
    changed = client.put(f"/api/manager/groups/{group['id']}/members", json={"user_ids": members}, headers=headers)
    assert changed.status_code == 409
    # Matching again never touches approved, placed students.
    client.post("/api/matching/runs", headers=headers)
    proposed = client.get("/api/manager/groups?status=proposed", headers=headers).json()
    assert all(not set(members) & {m["id"] for m in g["result"]["members"]} for g in proposed)
    preview = client.post("/api/manager/groups/preview", json={"user_ids": members}, headers=headers).json()
    assert preview["errors"]


def test_database_refuses_a_second_room_for_a_student(client):
    from sqlalchemy.exc import IntegrityError

    from app.db.session import SessionLocal
    from app.models.room import RoomAssignment

    ids, headers, groups = two_pairs(client)
    room_a = room(client, headers, "201")
    room_b = room(client, headers, "202")
    client.post(f"/api/manager/groups/{groups[0]['id']}/approve", json={"room_id": room_a}, headers=headers)
    member = groups[0]["result"]["members"][0]["id"]
    with SessionLocal() as db, pytest.raises(IntegrityError):
        db.add(RoomAssignment(room_id=room_b, user_id=member, group_id=groups[0]["id"]))
        db.commit()


def test_red_flags_list_covers_active_groups(client):
    ids, headers, groups = two_pairs(client)
    flags = client.get("/api/manager/red-flags", headers=headers).json()
    assert {flag["group_id"] for flag in flags} <= {g["id"] for g in groups}
    high = client.get("/api/manager/red-flags?severity=high", headers=headers).json()
    assert all(flag["severity"] == "high" for flag in high)
    for group in groups:
        detail = client.get(f"/api/manager/groups/{group['id']}", headers=headers).json()
        assert len([f for f in flags if f["group_id"] == group["id"]]) == len(detail["red_flags"])
        assert detail["red_flag_counts"]["high"] + detail["red_flag_counts"]["medium"] == len(detail["red_flags"])
