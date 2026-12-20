"""Housing Office tools for real use: groups made by hand, deleting wrong accounts, room type change (real PostgreSQL)."""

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
    # A refused group changes nothing: the proposed pair is still there.
    assert {m["id"] for g in client.get("/api/manager/groups?status=proposed", headers=headers).json() for m in g["result"]["members"]} == grouped
    assert client.post("/api/manager/groups", json={"user_ids": [other]}, headers=headers).status_code == 422
    assert client.post("/api/manager/groups", json={"user_ids": [a, b]}, headers=c_headers).status_code == 403


def test_manager_regroups_students_from_proposed_groups(client):
    a, _ = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2)
    c, _ = student(client, "Saule Akhmet", letters=QUIET)
    d, _ = student(client, "Zhanel Nurgali", letters=QUIET_2)
    headers = manager(client)
    client.post("/api/matching/runs", headers=headers)
    proposed = client.get("/api/manager/groups?status=proposed", headers=headers).json()
    assert len(proposed) == 2
    first, second = ([m["id"] for m in g["result"]["members"]] for g in proposed)

    # The manager prefers one student from each proposed pair together.
    response = client.post("/api/manager/groups", json={"user_ids": [first[0], second[0]]}, headers=headers)
    assert response.status_code == 201, response.text
    groups = client.get("/api/manager/groups?status=proposed", headers=headers).json()
    assert [sorted(m["id"] for m in g["result"]["members"]) for g in groups] == [sorted([first[0], second[0]])]
    # Their old partners are free again and can be put together too.
    rows = {row["id"]: row for row in client.get("/api/manager/students", headers=headers).json()}
    assert rows[first[1]]["group"] is None and rows[second[1]]["group"] is None
    assert client.post("/api/manager/groups", json={"user_ids": [first[1], second[1]]}, headers=headers).status_code == 201


def test_wrong_student_account_is_deleted_from_the_terminal(client):
    from app.db import students as cli

    a, a_headers = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2)
    headers = manager(client)
    group = client.post("/api/manager/groups", json={"user_ids": [a, b]}, headers=headers).json()

    # A name is fixed from the terminal too.
    assert cli.rename("aliya.serikova@kbtu.kz", "  Aliya   Serikova-Nur ") == 0
    assert client.get("/api/auth/me", headers=a_headers).json()["full_name"] == "Aliya Serikova-Nur"
    assert cli.rename("aliya.serikova@kbtu.kz", " ") == 1
    assert cli.rename("nobody@kbtu.kz", "Some Name") == 1

    # There is no delete on the website.
    assert client.delete(f"/api/manager/students/{b}", headers=headers).status_code in (404, 405)
    assert cli.delete(["nobody@kbtu.kz"], yes=True) == 1

    # Deleting a student drops their proposed group; the other student is free again.
    assert cli.delete(["Dana.Bekova@kbtu.kz"], yes=True) == 0
    assert client.get(f"/api/manager/groups/{group['id']}", headers=headers).status_code == 404
    rows = {row["id"]: row for row in client.get("/api/manager/students", headers=headers).json()}
    assert b not in rows and rows[a]["group"] is None
    assert client.post("/api/auth/login", json={"email": "dana.bekova@kbtu.kz", "password": PASSWORD}).status_code == 401

    # A student in an approved group is refused.
    c, _ = student(client, "Zarina Ospanova", letters=QUIET_2)
    group = client.post("/api/manager/groups", json={"user_ids": [a, c]}, headers=headers).json()
    free = {"id": room(client, headers, "D-101")}
    assert client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": free["id"]}, headers=headers).status_code == 200
    assert cli.delete(["aliya.serikova@kbtu.kz"], yes=True) == 1
    assert client.get("/api/auth/me", headers=a_headers).status_code == 200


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


def test_empty_rooms_are_changed_from_the_terminal_but_used_rooms_stay(client, capsys):
    from app.db import rooms as cli

    a, _ = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2)
    headers = manager(client)
    group = client.post("/api/manager/groups", json={"user_ids": [a, b]}, headers=headers).json()
    used = room(client, headers, "201", capacity=2)
    assert client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": used}, headers=headers).status_code == 200
    empty = room(client, headers, "202", capacity=4)
    spare = room(client, headers, "203", capacity=4)

    # The room of an approved pair is never changed or removed.
    assert cli.set_capacity(used, 2) == 1
    assert cli.delete([used]) == 1
    # Empty rooms are.
    assert cli.set_capacity(empty, 2) == 0
    assert cli.delete([spare]) == 0
    assert cli.set_capacity(999, 2) == 1

    rooms = {r["id"]: r for r in client.get("/api/manager/rooms", headers=headers).json()}
    assert set(rooms) == {used, empty}
    assert rooms[used]["capacity"] == 2 and rooms[empty]["capacity"] == 2

    capsys.readouterr()
    cli.list_rooms()
    out = capsys.readouterr().out
    assert "2 rooms" in out and "locked" in out and "EMPTY" in out
    assert "double  have   2   need   1   (2 female)" in out


def test_rooms_are_brought_to_the_pilot_layout_without_touching_approved_rooms(client):
    from sqlalchemy import text

    from app.db.init_db import ROOM_LAYOUT, fit_room_layout
    from app.db.rooms_seed import add_rooms
    from app.db.session import SessionLocal, engine

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM app_steps"))
    # The old layout: 2 singles, 6 doubles, 4 triples, 4 quads; one quad is held by an approved group.
    add_rooms([
        ("Block A", 2, range(201, 207), 2), ("Block A", 3, range(301, 305), 3),
        ("Block B", 2, range(201, 205), 4), ("Block B", 3, range(301, 303), 1),
    ])
    headers = manager(client)
    ids = [student(client, name, room="quad", letters=QUIET)[0] for name in ("Aliya Serikova", "Dana Bekova", "Saule Akhmet", "Zhanel Nurgali")]
    group = client.post("/api/manager/groups", json={"user_ids": ids}, headers=headers).json()
    rooms = {(r["building"], r["number"]): r for r in client.get("/api/manager/rooms", headers=headers).json()}
    held = rooms[("Block B", "204")]["id"]
    assert client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": held}, headers=headers).status_code == 200

    with SessionLocal() as db:
        changes = fit_room_layout(db)
    # The three empty quads change type; the missing rooms are added next to rooms of the same type.
    assert len(changes) == 7 and "Block A 305: new room, 3 places" in changes
    rooms = client.get("/api/manager/rooms", headers=headers).json()
    counts = {c: sum(1 for r in rooms if r["capacity"] == c) for c in ROOM_LAYOUT}
    assert counts == ROOM_LAYOUT == {1: 5, 2: 9, 3: 5, 4: 1}
    assert next(r for r in rooms if r["id"] == held)["capacity"] == 4
    assert next(r for r in rooms if r["number"] == "305")["floor"] == 3

    # Done once: a room added later on the Rooms page stays as it is.
    room(client, headers, "999", capacity=4)
    with SessionLocal() as db:
        assert fit_room_layout(db) == []



def test_approval_is_cancelled_and_students_can_change_room_type(client):
    a, a_headers = student(client, "Aliya Serikova", letters=QUIET)
    b, _ = student(client, "Dana Bekova", letters=QUIET_2)
    headers = manager(client)
    group = client.post("/api/manager/groups", json={"user_ids": [a, b]}, headers=headers).json()
    first = room(client, headers, "201")
    assert client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": first}, headers=headers).status_code == 200
    assert client.put(f"/api/manager/students/{a}/room-type", json={"room_type": "triple"}, headers=headers).status_code == 409

    # The "Cancel approval" button on the group page.
    assert client.post(f"/api/manager/groups/{group['id']}/revoke", headers=headers).status_code == 200
    rooms = {r["id"]: r for r in client.get("/api/manager/rooms", headers=headers).json()}
    assert rooms[first]["status"] == "available"
    assert client.put(f"/api/manager/students/{a}/room-type", json={"room_type": "triple"}, headers=headers).status_code == 200
