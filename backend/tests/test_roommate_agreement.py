"""Phase 5 Roommate Agreement against a real PostgreSQL database (see conftest.py).

Covers the 15 test scenarios of the Phase 5 brief plus the database guarantees.
"""

import os

import pytest
from sqlalchemy import text

from tests.test_matching_api import PARTY, QUIET, QUIET_2, auth, manager, student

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
                " roommate_group_status, agreement_status"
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


def room(client, headers, number: str, capacity: int = 2) -> int:
    response = client.post(
        "/api/manager/rooms", json={"building": "Block A", "number": number, "floor": 2, "capacity": capacity}, headers=headers
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def pair(client, letters_a: str = QUIET, letters_b: str = QUIET_2, approve: bool = True):
    """Two double-room students matched into one proposed group, approved into room 201 by default."""
    a_id, a = student(client, "Aliya Serikova", letters=letters_a)
    b_id, b = student(client, "Dana Bekova", letters=letters_b)
    headers = manager(client)
    assert client.post("/api/matching/runs", headers=headers).status_code == 201
    group = client.get("/api/manager/groups?status=proposed", headers=headers).json()[0]
    room_id = room(client, headers, "201")
    if approve:
        response = client.post(f"/api/manager/groups/{group['id']}/approve", json={"room_id": room_id}, headers=headers)
        assert response.status_code == 200, response.text
    return {"a_id": a_id, "a": a, "b_id": b_id, "b": b, "m": headers, "group_id": group["id"], "room_id": room_id}


def mine(client, headers) -> dict:
    response = client.get("/api/student/agreement", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def edit_payload(agreement: dict, changes: dict[str, str] | None = None, add: dict | None = None) -> dict:
    """The whole editable content, with some term texts changed and optionally a new custom rule."""
    changes = changes or {}
    sections = []
    for section in agreement["sections"]:
        terms = [
            {"id": t["id"], "label": t["label"], "text": changes.get(t["id"], t["text"])} for t in section["terms"]
        ]
        if add and add["section"] == section["id"]:
            terms.append({"id": None, "label": add["label"], "text": add["text"]})
        sections.append({"id": section["id"], "terms": terms})
    return {"version": agreement["version"], "sections": sections}


def sign(client, headers, version: int, confirmed: bool = True):
    return client.post("/api/student/agreement/sign", json={"version": version, "confirmed": confirmed}, headers=headers)


def term(agreement: dict, term_id: str) -> dict:
    return next(t for s in agreement["sections"] for t in s["terms"] if t["id"] == term_id)


# 1. Generated after approval -----------------------------------------------------------------------


def test_agreement_is_generated_when_the_manager_approves(client):
    p = pair(client, approve=False)
    # Proposed only: no agreement yet, for the students or the manager.
    assert mine(client, p["a"]) == {"state": "not_matched", "agreement": None}
    group = client.get(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["m"]).json()
    assert group["agreement"] is None
    assert client.post(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["m"]).status_code == 409

    response = client.post(f"/api/manager/groups/{p['group_id']}/approve", json={"room_id": p["room_id"]}, headers=p["m"])
    assert response.status_code == 200
    group = client.get(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["m"]).json()
    agreement = group["agreement"]
    assert agreement["status"] == "pending_signatures" and agreement["version"] == 1
    assert agreement["room"]["number"] == "201" and agreement["group_id"] == p["group_id"]
    assert [s["id"] for s in agreement["sections"]] == [
        "sleep", "cleanliness", "noise", "visitors", "shared_space", "conflicts"
    ]
    assert agreement["signing"]["signed"] == 0 and agreement["signing"]["required"] == 2
    # Nothing is signed or accepted automatically.
    assert agreement["signatures"] == [] and agreement["fully_signed_at"] is None
    listed = client.get("/api/manager/agreements", headers=p["m"]).json()
    assert [(a["id"], a["status"], a["signed"], a["required"]) for a in listed] == [
        (agreement["id"], "pending_signatures", 0, 2)
    ]


def test_phase3_approval_without_room_gives_a_draft_until_a_room_is_assigned(client):
    p = pair(client, approve=False)
    assert client.post(f"/api/matching/groups/{p['group_id']}/approve", headers=p["m"]).status_code == 200
    agreement = mine(client, p["a"])["agreement"]
    assert agreement["status"] == "draft" and agreement["room"] is None
    assert agreement["signing"]["can_sign"] is False
    refused = sign(client, p["a"], 1)
    assert refused.status_code == 409 and "room" in refused.json()["detail"]

    assert client.post(f"/api/manager/groups/{p['group_id']}/assign-room", json={"room_id": p["room_id"]}, headers=p["m"]).status_code == 200
    agreement = mine(client, p["a"])["agreement"]
    assert agreement["status"] == "pending_signatures" and agreement["room"]["number"] == "201"
    assert agreement["version"] == 1


# 2. Built from the real questionnaire answers ------------------------------------------------------


def test_terms_come_from_the_questionnaire_answers(client):
    p = pair(client)
    agreement = mine(client, p["a"])["agreement"]
    # QUIET: Q1 a (Before 10 PM), QUIET_2: Q1 b (10 PM-12 AM) -> close: matched, quiet hours from 22:00.
    quiet = term(agreement, "sleep.quiet_hours")
    assert quiet["origin"] == "matched" and quiet["needs_discussion"] is False
    assert "22:00" in quiet["text"]
    q1 = next(b for b in quiet["basis"] if b["code"] == "Q1")
    assert q1["answers"] == ["Aliya Serikova: Before 10 PM", "Dana Bekova: 10 PM–12 AM"]
    notice = term(agreement, "visitors.notice")
    assert notice["basis"][0]["code"] == "Q11" and notice["text"].startswith("Tell every roommate in advance")
    # Compatibility comes from the Phase 3 scores stored on the group.
    group = client.get(f"/api/manager/groups/{p['group_id']}", headers=p["m"]).json()
    assert agreement["compatibility_score"] == group["result"]["room_score"]
    sleep_section = agreement["sections"][0]
    sleep_category = next(c for c in group["categories"] if c["category"] == "sleep")
    assert sleep_section["compatibility_score"] == sleep_category["score"]
    # Standard terms are marked as such, not as something the students said.
    assert term(agreement, "shared_space.privacy")["origin"] == "standard"


def test_conflicting_answers_give_neutral_terms_to_discuss(client):
    p = pair(client, letters_a=QUIET, letters_b=PARTY)
    agreement = mine(client, p["a"])["agreement"]
    quiet = term(agreement, "sleep.quiet_hours")
    assert quiet["origin"] == "compromise" and quiet["needs_discussion"] is True
    # Earliest bedtime (Before 10 PM) and latest wake-up (After 11 AM).
    assert "22:00 to 10:00" in quiet["text"]
    assert term(agreement, "noise.headphones")["origin"] == "compromise"
    assert term(agreement, "visitors.rules")["needs_discussion"] is True
    assert agreement["sections"][0]["compatibility_level"] == "Low"
    assert any(t["id"] == "conflicts.check_in" for t in agreement["sections"][5]["terms"])


# 3. Both students see the same agreement ------------------------------------------------------------


def test_both_students_see_the_same_agreement(client):
    p = pair(client)
    a, b = mine(client, p["a"])["agreement"], mine(client, p["b"])["agreement"]
    assert a["id"] == b["id"] and a["content_hash"] == b["content_hash"] and a["sections"] == b["sections"]
    assert {x["full_name"] for x in a["signing"]["participants"]} == {"Aliya Serikova", "Dana Bekova"}
    assert [x["is_you"] for x in a["signing"]["participants"]] == [True, False]
    assert client.get(f"/api/student/agreements/{a['id']}", headers=p["b"]).json()["id"] == a["id"]


# 4, 5, 14. Editing, saved for both, persists ----------------------------------------------------


def test_edits_are_saved_versioned_and_visible_to_both(client):
    p = pair(client)
    agreement = mine(client, p["a"])["agreement"]
    payload = edit_payload(
        agreement,
        {"sleep.quiet_hours": "Quiet hours are from 23:00 to 07:30."},
        add={"section": "shared_space", "label": "Fridge", "text": "Each of us has one shelf in the fridge."},
    )
    response = client.put("/api/student/agreement", json=payload, headers=p["a"])
    assert response.status_code == 200, response.text
    saved = response.json()
    assert saved["version"] == 2
    edited = term(saved, "sleep.quiet_hours")
    assert edited["text"] == "Quiet hours are from 23:00 to 07:30." and edited["origin"] == "edited"
    assert edited["edited_by"] == "Aliya Serikova"
    custom = saved["sections"][4]["terms"][-1]
    assert custom["custom"] is True and custom["label"] == "Fridge" and custom["id"].startswith("custom-")
    assert saved["versions"][0]["version"] == 2 and "Aliya Serikova" in saved["versions"][0]["change_summary"]

    # Dana sees the same text, and so does a fresh request ("after a refresh").
    for headers in (p["b"], p["a"]):
        again = mine(client, headers)["agreement"]
        assert again["version"] == 2 and again["sections"] == saved["sections"]

    # Saving the same content again does not create a new version.
    same = client.put("/api/student/agreement", json=edit_payload(saved), headers=p["b"])
    assert same.status_code == 200 and same.json()["version"] == 2

    # A custom rule can be removed again.
    payload = edit_payload(saved)
    payload["sections"][4]["terms"] = [t for t in payload["sections"][4]["terms"] if t["label"] != "Fridge"]
    removed = client.put("/api/student/agreement", json=payload, headers=p["b"]).json()
    assert removed["version"] == 3 and all(t["label"] != "Fridge" for t in removed["sections"][4]["terms"])


def test_stale_and_invalid_edits_are_refused(client):
    p = pair(client)
    agreement = mine(client, p["a"])["agreement"]
    assert client.put("/api/student/agreement", json=edit_payload(agreement, {"sleep.light": "Desk lamp only."}), headers=p["a"]).status_code == 200
    # Dana still has version 1 open: her save is refused instead of overwriting Aliya's change.
    stale = client.put("/api/student/agreement", json=edit_payload(agreement, {"sleep.light": "Anything."}), headers=p["b"])
    assert stale.status_code == 409 and "version 2" in stale.json()["detail"]

    current = mine(client, p["b"])["agreement"]
    # Required terms cannot be removed or renamed, sections cannot change, unknown terms are refused.
    payload = edit_payload(current)
    payload["sections"][0]["terms"] = payload["sections"][0]["terms"][1:]
    assert client.put("/api/student/agreement", json=payload, headers=p["b"]).status_code == 422
    payload = edit_payload(current)
    payload["sections"][0]["terms"][0]["label"] = "Something else"
    assert client.put("/api/student/agreement", json=payload, headers=p["b"]).status_code == 422
    payload = edit_payload(current)
    payload["sections"].pop()
    assert client.put("/api/student/agreement", json=payload, headers=p["b"]).status_code == 422
    payload = edit_payload(current)
    payload["sections"][0]["terms"].append({"id": "noise.level", "label": "X", "text": "Y"})
    assert client.put("/api/student/agreement", json=payload, headers=p["b"]).status_code == 422
    payload = edit_payload(current, {"sleep.light": "   "})
    assert client.put("/api/student/agreement", json=payload, headers=p["b"]).status_code == 422


def test_protected_information_cannot_be_changed(client):
    p = pair(client)
    agreement = mine(client, p["a"])["agreement"]
    payload = edit_payload(agreement, {"sleep.light": "Desk lamp only."})
    # Extra fields for room, group, members or status are ignored: they are not part of the editable content.
    payload.update({"room_id": 999, "group_id": 999, "status": "fully_signed", "participants": [1]})
    saved = client.put("/api/student/agreement", json=payload, headers=p["a"]).json()
    assert saved["room"]["id"] == p["room_id"] and saved["group_id"] == p["group_id"]
    assert saved["status"] == "pending_signatures" and saved["signing"]["required"] == 2
    # Students cannot use the manager endpoints that change groups or agreements.
    assert client.post(f"/api/manager/groups/{p['group_id']}/revoke", headers=p["a"]).status_code == 403
    assert client.post(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["a"]).status_code == 403
    assert client.get("/api/manager/agreements", headers=p["a"]).status_code == 403


# 6-10. Signing -------------------------------------------------------------------------------------


def test_signing_needs_the_checkbox(client):
    p = pair(client)
    response = sign(client, p["a"], 1, confirmed=False)
    assert response.status_code == 422 and "I have read and agree" in response.json()["detail"]
    assert client.post("/api/student/agreement/sign", json={"version": 1}, headers=p["a"]).status_code == 422
    assert mine(client, p["a"])["agreement"]["signatures"] == []


def test_each_student_signs_independently_until_fully_signed(client):
    p = pair(client)
    # 7. Aliya signs.
    response = sign(client, p["a"], 1)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "partially_signed" and body["you_signed"] is True
    assert [(x["full_name"], x["signed"]) for x in body["signing"]["participants"]] == [
        ("Aliya Serikova", True), ("Dana Bekova", False)
    ]
    # 9. Dana sees Partially Signed, and has not signed herself.
    dana = mine(client, p["b"])["agreement"]
    assert dana["status"] == "partially_signed" and dana["you_signed"] is False and dana["signing"]["signed"] == 1
    status = client.get("/api/student/agreement/status", headers=p["b"]).json()
    assert status["signed"] == 1 and status["all_signed"] is False
    # Duplicate signature refused.
    duplicate = sign(client, p["a"], 1)
    assert duplicate.status_code == 409 and "already signed" in duplicate.json()["detail"]

    # 8 + 10. Dana signs the same version: Fully Signed, with both dates, and locked.
    done = sign(client, p["b"], 1).json()
    assert done["status"] == "fully_signed" and done["fully_signed_at"] is not None
    assert all(x["signed"] and x["signed_at"] for x in done["signing"]["participants"])
    assert done["signing"]["all_signed"] is True and done["can_edit"] is False
    assert len({s["content_hash"] for s in done["signatures"]}) == 1 == len({done["content_hash"]})
    locked = client.put("/api/student/agreement", json=edit_payload(done, {"sleep.light": "x"}), headers=p["a"])
    assert locked.status_code == 409 and "locked" in locked.json()["detail"]
    assert sign(client, p["b"], 1).status_code == 409

    managed = client.get(f"/api/manager/agreements/{done['id']}", headers=p["m"]).json()
    assert managed["status"] == "fully_signed" and managed["can_edit"] is False and managed["you_signed"] is False


# 11. Editing restarts the signing ----------------------------------------------------------------


def test_editing_invalidates_earlier_signatures(client):
    p = pair(client)
    assert sign(client, p["a"], 1).status_code == 200
    v1 = mine(client, p["b"])["agreement"]
    edited = client.put(
        "/api/student/agreement", json=edit_payload(v1, {"visitors.rules": "No visitors after 20:00."}), headers=p["b"]
    ).json()
    assert edited["version"] == 2 and edited["status"] == "pending_signatures"
    aliya = next(x for x in edited["signing"]["participants"] if x["full_name"] == "Aliya Serikova")
    assert aliya["signed"] is False and aliya["signed_older_version"] == 1
    # The old signature is kept for the audit trail but does not count.
    assert [(s["agreement_version"], s["current"]) for s in edited["signatures"]] == [(1, False)]

    # Signing the outdated version is refused.
    outdated = sign(client, p["a"], 1)
    assert outdated.status_code == 409 and "version 2" in outdated.json()["detail"]
    # Dana alone on version 2 is not enough.
    assert sign(client, p["b"], 2).json()["status"] == "partially_signed"
    final = sign(client, p["a"], 2).json()
    assert final["status"] == "fully_signed"
    assert sorted((s["full_name"], s["agreement_version"]) for s in final["signatures"]) == [
        ("Aliya Serikova", 1), ("Aliya Serikova", 2), ("Dana Bekova", 2)
    ]


# 12-13. Nobody signs for someone else; outsiders have no access ---------------------------------


def test_students_cannot_sign_for_others_or_open_other_agreements(client):
    p = pair(client)
    agreement_id = mine(client, p["a"])["agreement"]["id"]
    # Any student id in the request is ignored: the signer is always the signed-in student.
    response = client.post(
        "/api/student/agreement/sign",
        json={"version": 1, "confirmed": True, "student_id": p["b_id"], "user_id": p["b_id"]},
        headers=p["a"],
    ).json()
    signed = {x["full_name"]: x["signed"] for x in response["signing"]["participants"]}
    assert signed == {"Aliya Serikova": True, "Dana Bekova": False}

    outsider_id, outsider = student(client, "Arman Zhaksylyk", letters=PARTY)
    assert mine(client, outsider) == {"state": "not_matched", "agreement": None}
    assert client.get(f"/api/student/agreements/{agreement_id}", headers=outsider).status_code == 403
    assert client.get("/api/student/agreement/status", headers=outsider).status_code == 403
    assert sign(client, outsider, 1).status_code == 403
    assert client.put("/api/student/agreement", json={"version": 1, "sections": []}, headers=outsider).status_code == 403
    assert client.get(f"/api/student/agreements/{agreement_id}").status_code == 401
    assert client.get("/api/student/agreement", headers=p["m"]).status_code == 403
    assert client.get(f"/api/student/agreements/{agreement_id + 100}", headers=p["a"]).status_code == 404

    single_id, single = student(client, "Solo Student", room="single")
    assert mine(client, single)["state"] == "single_room"


def test_database_refuses_signatures_from_non_members_and_duplicates(client):
    from sqlalchemy.exc import IntegrityError

    from app.db.session import engine

    p = pair(client)
    agreement_id = mine(client, p["a"])["agreement"]["id"]
    outsider_id, _ = student(client, "Arman Zhaksylyk", letters=PARTY)
    statements = [
        # Not a participant of this agreement.
        f"INSERT INTO agreement_signatures (agreement_id, student_id, agreement_version, content_hash, confirmed)"
        f" VALUES ({agreement_id}, {outsider_id}, 1, 'x', true)",
        # A version that does not exist.
        f"INSERT INTO agreement_signatures (agreement_id, student_id, agreement_version, content_hash, confirmed)"
        f" VALUES ({agreement_id}, {p['a_id']}, 7, 'x', true)",
        # Not confirmed.
        f"INSERT INTO agreement_signatures (agreement_id, student_id, agreement_version, content_hash, confirmed)"
        f" VALUES ({agreement_id}, {p['a_id']}, 1, 'x', false)",
        # A second active agreement for the same group.
        f"INSERT INTO roommate_agreements (group_id, status, version, content)"
        f" VALUES ({p['group_id']}, 'draft', 1, '{{}}')",
    ]
    for statement in statements:
        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(text(statement))
    assert sign(client, p["a"], 1).status_code == 200
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(text(statements[1].replace(", 7,", ", 1,")))


# Group changes (Phase 4 integration) --------------------------------------------------------------


def test_withdrawing_approval_cancels_the_agreement_and_a_new_group_gets_a_new_one(client):
    p = pair(client)
    old = mine(client, p["a"])["agreement"]
    assert sign(client, p["a"], 1).status_code == 200

    revoked = client.post(f"/api/manager/groups/{p['group_id']}/revoke", headers=p["m"])
    assert revoked.status_code == 200, revoked.text
    body = revoked.json()
    assert body["group_status"] == "rejected" and body["agreement"] is None
    assert body["history"][0]["status"] == "cancelled" and body["history"][0]["cancel_reason"]
    # The students no longer have an agreement, cannot sign or open the old one; the room is free again.
    assert mine(client, p["a"]) == {"state": "not_matched", "agreement": None}
    assert sign(client, p["b"], 1).status_code == 403
    assert client.get(f"/api/student/agreements/{old['id']}", headers=p["a"]).status_code == 403
    assert client.get(f"/api/manager/rooms/{p['room_id']}", headers=p["m"]).json()["occupants_count"] == 0
    assert client.get("/api/manager/agreements?status=cancelled", headers=p["m"]).json()[0]["id"] == old["id"]
    assert client.post(f"/api/manager/groups/{p['group_id']}/revoke", headers=p["m"]).status_code == 409

    # A new group with a different roommate gets a new agreement; the old signature does not carry over.
    c_id, c = student(client, "Madina Ospanova", letters=QUIET_2)
    assert client.post("/api/matching/runs", headers=p["m"]).status_code == 201
    groups = client.get("/api/manager/groups?status=proposed", headers=p["m"]).json()
    assert len(groups) == 1  # three double-room students: one pair, one left for the next run
    new_group = groups[0]
    assert client.post(f"/api/manager/groups/{new_group['id']}/approve", json={"room_id": p["room_id"]}, headers=p["m"]).status_code == 200
    headers_of = {p["a_id"]: p["a"], p["b_id"]: p["b"], c_id: c}
    member_ids = [m["id"] for m in new_group["result"]["members"]]
    new = mine(client, headers_of[member_ids[0]])["agreement"]
    assert new["id"] != old["id"] and new["version"] == 1 and new["signatures"] == []
    assert new["group_id"] == new_group["id"]
    members = {x["id"] for x in new["signing"]["participants"]}
    assert members == {m["id"] for m in new_group["result"]["members"]}


def test_changed_membership_replaces_the_agreement(client):
    """If an approved group's members change, the old agreement is closed and the new members get a new one."""
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.db.session import SessionLocal
    from app.models.matching import RoommateGroup, RoommateGroupMember
    from app.services.agreement import sync_group

    p = pair(client)
    old = mine(client, p["a"])["agreement"]
    c_id, c = student(client, "Madina Ospanova", letters=QUIET_2)
    with SessionLocal() as db:
        group = db.scalar(select(RoommateGroup).where(RoommateGroup.id == p["group_id"]).options(selectinload(RoommateGroup.members)))
        group.members = [m for m in group.members if m.user_id != p["b_id"]] + [RoommateGroupMember(user_id=c_id)]
        db.flush()
        sync_group(db, group)
        db.commit()
    assert mine(client, p["b"]) == {"state": "not_matched", "agreement": None}
    new = mine(client, c)["agreement"]
    assert new["id"] != old["id"] and {x["id"] for x in new["signing"]["participants"]} == {p["a_id"], c_id}
    assert client.get(f"/api/student/agreements/{old['id']}", headers=p["b"]).status_code == 403


def test_groups_approved_before_phase5_get_an_agreement(client):
    from app.db.init_db import backfill_agreements
    from app.db.session import SessionLocal, engine

    p = pair(client)
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM roommate_agreements"))
    group = client.get(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["m"]).json()
    assert group["agreement"] is None
    with SessionLocal() as db:
        assert backfill_agreements(db) == 1
    assert client.get(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["m"]).json()["agreement"]["version"] == 1

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM roommate_agreements"))
    # Opening it as a student, or the manager's create button, also creates it.
    assert mine(client, p["a"])["agreement"]["status"] == "pending_signatures"
    created = client.post(f"/api/manager/groups/{p['group_id']}/agreement", headers=p["m"]).json()
    assert created["agreement"]["id"] == mine(client, p["b"])["agreement"]["id"]


# 15. Earlier phases still work ----------------------------------------------------------------------


def test_previous_student_and_manager_features_still_work(client):
    p = pair(client)
    dashboard = client.get("/api/student/dashboard", headers=p["a"]).json()
    assert dashboard["matching"]["state"] == "matched"
    assert client.get("/api/student/matching", headers=p["a"]).json()["room"]["number"] == "201"
    stats = client.get("/api/manager/dashboard", headers=p["m"]).json()
    assert stats["approved_groups"] == 1 and stats["assigned_students"] == 2
    detail = client.get(f"/api/manager/groups/{p['group_id']}", headers=p["m"]).json()
    assert detail["status"] == "approved" and detail["room"]["id"] == p["room_id"]
