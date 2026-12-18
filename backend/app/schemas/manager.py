"""Response and request shapes for Phase 4 (Housing Manager Portal)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.matching import GroupStatus
from app.models.user import Gender, RoomType
from app.schemas.matching import GroupOut, Level, PairOut, StudentRef

RoomStatus = Literal["available", "partially_occupied", "full"]
Severity = Literal["high", "medium"]


class DashboardStatsOut(BaseModel):
    total_rooms: int
    total_capacity: int
    occupied_rooms: int  # rooms with at least one student
    full_rooms: int
    available_places: int
    total_students: int
    questionnaires_submitted: int
    assigned_students: int  # students placed in a room
    students_without_group: int  # shared-room students with a submitted questionnaire and no active group
    pending_groups: int
    approved_groups: int
    approved_without_room: int
    pending_groups_with_high_flags: int


class RoomRefOut(BaseModel):
    id: int
    building: str
    number: str
    floor: int | None


class RoomIn(BaseModel):
    building: str = Field(min_length=1, max_length=100)
    number: str = Field(min_length=1, max_length=20)
    floor: int | None = Field(default=None, ge=-2, le=50)
    capacity: int = Field(ge=1, le=4)

    @field_validator("building", "number")
    @classmethod
    def strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Must not be empty.")
        return value


class RoomOut(RoomRefOut):
    capacity: int
    room_type: RoomType
    occupants_count: int
    available_places: int
    status: RoomStatus
    # Proposed groups of this room type that would fit into the free places.
    fitting_groups: int


class OccupantOut(BaseModel):
    id: int
    full_name: str
    email: str
    group_id: int | None  # None: a single room given directly
    assigned_at: datetime


class GroupCategoryOut(BaseModel):
    """One category for a whole group: the Phase 3 RoomScore formula applied to the pairs' category scores."""

    category: str
    title: str
    weight: int
    score: int
    level: Level
    weakest_pair: int


class RedFlagEvidenceOut(BaseModel):
    code: str
    question: str
    answer_1: str | None  # student_1's answer
    answer_2: str | None


class RedFlagOut(BaseModel):
    student_1: StudentRef
    student_2: StudentRef
    category: str
    category_title: str
    rule: str
    title: str
    explanation: str
    severity: Severity
    rule_score: int
    evidence: list[RedFlagEvidenceOut]


class GroupRedFlagOut(RedFlagOut):
    group_id: int
    group_status: GroupStatus


class RedFlagCounts(BaseModel):
    high: int
    medium: int


class ManagerGroupOut(BaseModel):
    id: int
    run_id: int
    room_type: RoomType
    status: GroupStatus
    created_at: datetime
    decided_at: datetime | None
    decided_by: str | None
    modified_at: datetime | None
    modified_by: str | None
    room: RoomRefOut | None
    result: GroupOut
    categories: list[GroupCategoryOut]
    red_flag_counts: RedFlagCounts


class ManagerGroupDetailOut(ManagerGroupOut):
    pairs: list[PairOut]
    red_flags: list[RedFlagOut]


class RoomDetailOut(RoomOut):
    occupants: list[OccupantOut]
    groups: list[ManagerGroupOut]  # approved groups living in this room
    suggested_groups: list[ManagerGroupOut]  # proposed groups that fit, best first


QuestionnaireState = Literal["not_started", "draft", "submitted"]
StudentStatus = Literal["single_room", "no_room_type", "no_questionnaire", "waiting", "proposed", "approved", "assigned"]


class StudentGroupRef(BaseModel):
    id: int
    status: GroupStatus
    room_type: RoomType
    members: list[StudentRef]
    room_score: int
    compatibility_level: Level


class ManagerStudentOut(BaseModel):
    id: int
    full_name: str
    email: str
    room_preference: RoomType | None
    gender: Gender | None
    questionnaire: QuestionnaireState
    status: StudentStatus
    group: StudentGroupRef | None
    room: RoomRefOut | None


class MembersIn(BaseModel):
    user_ids: list[int] = Field(min_length=2, max_length=4)

    @field_validator("user_ids")
    @classmethod
    def different_students(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("Choose different students.")
        return value


class PreviewIn(MembersIn):
    group_id: int | None = None  # the group being changed (its own members are not a conflict)


class PreviewOut(BaseModel):
    result: GroupOut
    categories: list[GroupCategoryOut]
    pairs: list[PairOut]
    red_flags: list[RedFlagOut]
    red_flag_counts: RedFlagCounts
    errors: list[str]  # the change cannot be saved while these exist
    warnings: list[str]  # allowed, but worth a second look


class ApproveIn(BaseModel):
    room_id: int


class RoomOptionOut(RoomOut):
    fits: bool
    reason: str | None


class SingleRoomIn(BaseModel):
    room_id: int


class TemporaryPasswordOut(BaseModel):
    """Shown once to the manager, who gives it to the student. Only its hash is stored."""

    temporary_password: str


class RoomTypeIn(BaseModel):
    room_type: RoomType
