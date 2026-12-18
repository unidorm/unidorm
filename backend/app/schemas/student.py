from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.models.user import Gender, RoomType
from app.schemas.auth import UserOut


class RoomPreferenceIn(BaseModel):
    room_type: RoomType


class GenderIn(BaseModel):
    gender: Gender


class GenderOut(BaseModel):
    gender: Gender | None
    # False once the student is in a roommate group or a room: then only the Housing Office can change it.
    can_change: bool


class RoomPreferenceOut(BaseModel):
    room_type: RoomType | None
    updated_at: datetime | None
    # False once the questionnaire is submitted: the room type is then fixed for this year.
    can_change: bool


SurveyState = Literal["not_needed", "not_started", "in_progress", "submitted"]


class SurveySummary(BaseModel):
    state: SurveyState
    answered: int
    total: int
    submitted_at: datetime | None


class MatchingSummary(BaseModel):
    # Same states as GET /api/student/matching (Phase 3).
    state: Literal["not_needed", "no_questionnaire", "waiting", "matched"]
    approved_at: datetime | None


class AssignedRoomOut(BaseModel):
    id: int
    building: str
    number: str
    floor: int | None
    assigned_at: datetime


class DashboardOut(BaseModel):
    user: UserOut
    room_preference: RoomPreferenceOut
    gender: GenderOut
    # The room the Housing Office placed the student in (shared or single), if any.
    room: AssignedRoomOut | None = None
    survey: SurveySummary
    matching: MatchingSummary
