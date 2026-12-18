"""Request and response shapes for Phase 6: feedback surveys and relocation requests."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.feedback import RATING_KEYS
from app.schemas.manager import RoomRefOut

MAX_COMMENT = 1000

RelocationStatus = Literal["pending", "approved", "rejected", "cancelled"]
RelocationReason = Literal["roommate_conflict", "noise", "cleanliness", "schedule", "health", "room_condition", "other"]


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


# --- Feedback ----------------------------------------------------------------------------------


class FeedbackQuestionOut(BaseModel):
    id: str  # "overall", "roommates", ...
    text: str


class StudentFeedbackRoundOut(BaseModel):
    key: str
    title: str
    timing: str
    is_open: bool
    submitted_at: datetime | None
    ratings: dict[str, int] | None = None  # the student's own answer, once submitted
    comment: str | None = None


class StudentFeedbackOut(BaseModel):
    placed: bool  # only students who live in a room can answer
    room: RoomRefOut | None
    questions: list[FeedbackQuestionOut]
    rounds: list[StudentFeedbackRoundOut]


class FeedbackIn(BaseModel):
    ratings: dict[str, int]
    comment: str | None = Field(default=None, max_length=MAX_COMMENT)

    @field_validator("ratings")
    @classmethod
    def _all_ratings(cls, value: dict[str, int]) -> dict[str, int]:
        missing = [key for key in RATING_KEYS if key not in value]
        if missing:
            raise ValueError("Answer every question.")
        if set(value) - set(RATING_KEYS):
            raise ValueError("Unknown question.")
        if any(not 1 <= rating <= 5 for rating in value.values()):
            raise ValueError("Each answer must be from 1 to 5.")
        return value

    @field_validator("comment")
    @classmethod
    def _comment(cls, value: str | None) -> str | None:
        return _clean_text(value)


class FeedbackCommentOut(BaseModel):
    text: str
    submitted_at: datetime


class FeedbackAverageOut(BaseModel):
    id: str
    text: str
    average: float | None  # None while nobody has answered


class ManagerFeedbackRoundOut(BaseModel):
    key: str
    title: str
    timing: str
    is_open: bool
    opened_at: datetime | None
    closed_at: datetime | None
    responses: int
    placed_students: int  # how many students could answer (live in a room now)
    averages: list[FeedbackAverageOut]
    comments: list[FeedbackCommentOut]  # anonymous: no names, no rooms


# --- Relocation --------------------------------------------------------------------------------


class RelocationIn(BaseModel):
    reason: RelocationReason
    details: str = Field(min_length=1, max_length=MAX_COMMENT)
    preferred: str | None = Field(default=None, max_length=200)

    @field_validator("details")
    @classmethod
    def _details(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 10:
            raise ValueError("Describe the reason in a few words (at least 10 characters).")
        return value

    @field_validator("preferred")
    @classmethod
    def _preferred(cls, value: str | None) -> str | None:
        return _clean_text(value)


class RelocationDecisionIn(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str | None = Field(default=None, max_length=MAX_COMMENT)

    @field_validator("comment")
    @classmethod
    def _comment(cls, value: str | None) -> str | None:
        return _clean_text(value)


class RelocationOut(BaseModel):
    id: int
    reason: RelocationReason
    reason_label: str
    details: str
    preferred: str | None
    status: RelocationStatus
    room: RoomRefOut | None
    manager_comment: str | None
    created_at: datetime
    decided_at: datetime | None


class StudentRelocationsOut(BaseModel):
    placed: bool
    room: RoomRefOut | None
    can_request: bool  # placed and no pending request
    requests: list[RelocationOut]  # newest first


class ManagerRelocationOut(RelocationOut):
    student_id: int
    student_name: str
    student_email: str
    group_id: int | None
    # Where the student lives now (may differ from `room` once they have been moved).
    current_room: RoomRefOut | None
    decided_by: str | None
