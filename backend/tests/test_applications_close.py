"""Registration, room type and questionnaire close at APPLICATIONS_CLOSE_AT (real PostgreSQL)."""

import os
from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import Settings, get_settings
from tests.test_matching_api import PASSWORD, manager, student
from tests.test_roommate_agreement import client, clean  # noqa: F401  (shared fixtures)

pytestmark = pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is not set")


def test_settings_read_the_deadline(monkeypatch):
    monkeypatch.setenv("APPLICATIONS_CLOSE_AT", "2026-12-19T23:59:00+05:00")
    settings = Settings()
    assert settings.applications_close_at == datetime(2026, 12, 19, 18, 59, tzinfo=timezone.utc)
    monkeypatch.setenv("APPLICATIONS_CLOSE_AT", "")
    assert Settings().applications_close_at is None and Settings().applications_open


def test_nothing_new_is_accepted_after_the_deadline(client):
    early, early_headers = student(client, "Aliya Serikova", submit=False)
    late_draft, late_headers = student(client, "Dana Bekova", letters=None, submit=False)
    headers = manager(client)
    assert client.get("/api/portal/applications").json()["open"] is True

    settings = get_settings()
    settings.applications_close_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    try:
        status = client.get("/api/portal/applications").json()
        assert status["open"] is False

        new = client.post("/api/auth/register", json={"full_name": "Late Student", "email": "late@kbtu.kz", "password": PASSWORD})
        assert new.status_code == 403 and "closed" in new.json()["detail"]
        assert client.put("/api/student/room-preference", json={"room_type": "triple"}, headers=early_headers).status_code == 403
        assert client.post("/api/survey/response/submit", headers=early_headers).status_code == 403
        assert client.put("/api/survey/response/answers", json={"answers": []}, headers=late_headers).status_code == 403

        # Signing in, reading and the Housing Office keep working.
        assert client.post("/api/auth/login", json={"email": "aliya.serikova@kbtu.kz", "password": PASSWORD}).status_code == 200
        assert client.get("/api/student/dashboard", headers=early_headers).status_code == 200
        assert client.post("/api/matching/runs", headers=headers).status_code == 201
    finally:
        settings.applications_close_at = None
