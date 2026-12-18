"""Phase 6: feedback surveys and relocation requests against a real PostgreSQL database (see conftest.py)."""

import os

import pytest

from tests.test_matching_api import student
from tests.test_roommate_agreement import client, clean, pair  # noqa: F401  (shared fixtures)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")

@pytest.fixture(autouse=True)
def closed_rounds(client):
    """Feedback rounds are not removed between tests (they are created by init_db): close them again."""
    from sqlalchemy import text

    from app.db.session import engine

    yield
    with engine.begin() as connection:
        connection.execute(text("UPDATE feedback_rounds SET is_open = false, opened_at = NULL, closed_at = NULL"))


RATINGS = {"overall": 5, "roommates": 4, "cleanliness": 3, "quiet": 4, "matching": 5}


def feedback(client, headers) -> dict:
    response = client.get("/api/student/feedback", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def answer(client, headers, key="after_move_in", ratings=None, comment=None):
    return client.post(
        f"/api/student/feedback/{key}", json={"ratings": ratings or RATINGS, "comment": comment}, headers=headers
    )


def open_round(client, headers, key="after_move_in"):
    response = client.post(f"/api/manager/feedback/{key}/open", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def relocate(client, headers, **extra):
    body = {"reason": "noise", "details": "My roommate plays music late every night.", **extra}
    return client.post("/api/student/relocations", json=body, headers=headers)


# --- Feedback ------------------------------------------------------------------------------------


def test_two_closed_rounds_and_five_questions_exist_after_init(client):
    p = pair(client)
    data = feedback(client, p["a"])
    assert data["placed"] is True
    assert data["room"]["number"] == "201"
    assert [r["key"] for r in data["rounds"]] == ["after_move_in", "end_of_semester"]
    assert all(not r["is_open"] and r["submitted_at"] is None for r in data["rounds"])
    assert [q["id"] for q in data["questions"]] == list(RATINGS)


def test_student_without_a_room_cannot_answer(client):
    p = pair(client, approve=False)
    open_round(client, p["m"])
    assert feedback(client, p["a"])["placed"] is False
    response = answer(client, p["a"])
    assert response.status_code == 409
    assert "live in a room" in response.json()["detail"]


def test_closed_round_cannot_be_answered(client):
    p = pair(client)
    response = answer(client, p["a"])
    assert response.status_code == 409
    assert response.json()["detail"] == "This feedback survey is not open."


def test_answer_once_and_manager_sees_anonymous_averages(client):
    p = pair(client)
    open_round(client, p["m"])

    response = answer(client, p["a"], comment="  Great roommate!  ")
    assert response.status_code == 201, response.text
    first = response.json()["rounds"][0]
    assert first["submitted_at"] is not None
    assert first["ratings"] == RATINGS
    assert first["comment"] == "Great roommate!"
    assert answer(client, p["a"]).status_code == 409  # only once per round

    other = {"overall": 3, "roommates": 2, "cleanliness": 3, "quiet": 2, "matching": 3}
    assert answer(client, p["b"], ratings=other).status_code == 201

    rounds = client.get("/api/manager/feedback", headers=p["m"]).json()
    first = rounds[0]
    assert first["responses"] == 2
    assert first["placed_students"] == 2
    averages = {a["id"]: a["average"] for a in first["averages"]}
    assert averages == {"overall": 4.0, "roommates": 3.0, "cleanliness": 3.0, "quiet": 3.0, "matching": 4.0}
    assert [c["text"] for c in first["comments"]] == ["Great roommate!"]
    assert "Aliya" not in str(first) and "Dana" not in str(first)  # anonymous
    assert rounds[1]["responses"] == 0
    assert all(a["average"] is None for a in rounds[1]["averages"])


def test_ratings_must_be_complete_and_from_1_to_5(client):
    p = pair(client)
    open_round(client, p["m"])
    assert answer(client, p["a"], ratings={"overall": 5}).status_code == 422
    assert answer(client, p["a"], ratings={**RATINGS, "overall": 6}).status_code == 422
    assert answer(client, p["a"], ratings={**RATINGS, "extra": 3}).status_code == 422
    assert answer(client, p["a"], key="nope").status_code == 404


def test_manager_opens_and_closes_rounds_and_students_cannot(client):
    p = pair(client)
    assert client.post("/api/manager/feedback/after_move_in/open", headers=p["a"]).status_code == 403
    assert client.get("/api/manager/feedback", headers=p["a"]).status_code == 403

    rounds = open_round(client, p["m"])
    assert rounds[0]["is_open"] is True and rounds[0]["opened_at"] is not None
    assert feedback(client, p["a"])["rounds"][0]["is_open"] is True

    rounds = client.post("/api/manager/feedback/after_move_in/close", headers=p["m"]).json()
    assert rounds[0]["is_open"] is False and rounds[0]["closed_at"] is not None
    assert answer(client, p["a"]).status_code == 409
    assert client.post("/api/manager/feedback/nope/open", headers=p["m"]).status_code == 404


# --- Relocation ----------------------------------------------------------------------------------


def test_relocation_needs_a_room(client):
    _, headers = student(client, "Aruzhan Test")
    data = client.get("/api/student/relocations", headers=headers).json()
    assert data == {"placed": False, "room": None, "can_request": False, "requests": []}
    assert relocate(client, headers).status_code == 409


def test_request_one_pending_at_a_time_and_cancel(client):
    p = pair(client)
    response = relocate(client, p["a"], preferred="A quieter room, Block B")
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["can_request"] is False
    request = data["requests"][0]
    assert request["status"] == "pending"
    assert request["reason_label"] == "Noise"
    assert request["room"]["number"] == "201"
    assert request["preferred"] == "A quieter room, Block B"

    assert relocate(client, p["a"]).status_code == 409  # one pending request at a time

    # Another student cannot cancel it, or even see that it exists.
    assert client.post(f"/api/student/relocations/{request['id']}/cancel", headers=p["b"]).status_code == 404
    assert client.get("/api/student/relocations", headers=p["b"]).json()["requests"] == []

    data = client.post(f"/api/student/relocations/{request['id']}/cancel", headers=p["a"]).json()
    assert data["requests"][0]["status"] == "cancelled"
    assert data["can_request"] is True
    assert client.post(f"/api/student/relocations/{request['id']}/cancel", headers=p["a"]).status_code == 409
    assert relocate(client, p["a"]).status_code == 201  # a new one is allowed now


def test_short_or_unknown_reason_is_refused(client):
    p = pair(client)
    assert relocate(client, p["a"], details="too short").status_code == 422
    assert relocate(client, p["a"], reason="because").status_code == 422


def test_manager_approves_or_rejects_with_a_comment(client):
    p = pair(client)
    request_a = relocate(client, p["a"]).json()["requests"][0]
    request_b = relocate(client, p["b"], reason="roommate_conflict").json()["requests"][0]

    listed = client.get("/api/manager/relocations?status=pending", headers=p["m"]).json()
    assert {r["student_name"] for r in listed} == {"Aliya Serikova", "Dana Bekova"}
    assert listed[0]["group_id"] == p["group_id"]
    assert listed[0]["current_room"]["number"] == "201"

    url = f"/api/manager/relocations/{request_b['id']}/decision"
    assert client.post(url, json={"decision": "rejected"}, headers=p["m"]).status_code == 422  # reason needed
    rejected = client.post(url, json={"decision": "rejected", "comment": "Please talk first."}, headers=p["m"]).json()
    assert rejected["status"] == "rejected"
    assert rejected["decided_by"] is not None

    url = f"/api/manager/relocations/{request_a['id']}/decision"
    approved = client.post(url, json={"decision": "approved"}, headers=p["m"]).json()
    assert approved["status"] == "approved"
    assert client.post(url, json={"decision": "rejected", "comment": "x"}, headers=p["m"]).status_code == 409

    mine = client.get("/api/student/relocations", headers=p["a"]).json()
    assert mine["requests"][0]["status"] == "approved"
    assert mine["room"]["number"] == "201"  # approving does not move anybody by itself
    assert client.get("/api/student/relocations", headers=p["b"]).json()["requests"][0]["manager_comment"] == (
        "Please talk first."
    )

    assert client.get("/api/manager/relocations?status=pending", headers=p["m"]).json() == []
    assert len(client.get("/api/manager/relocations", headers=p["m"]).json()) == 2
    assert client.get("/api/manager/relocations", headers=p["a"]).status_code == 403
    assert client.post("/api/manager/relocations/999/decision", json={"decision": "approved"}, headers=p["m"]).status_code == 404
