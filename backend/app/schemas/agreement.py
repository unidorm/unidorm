"""Request and response shapes for Phase 5 (Roommate Agreement)."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.models.agreement import AgreementStatus
from app.models.user import RoomType
from app.schemas.manager import RoomRefOut
from app.schemas.matching import Level

# Where a term's text came from. Generated terms are proposals, never proof that the students agreed.
TermOrigin = Literal["matched", "compromise", "standard", "edited", "custom"]

MAX_TERM_TEXT = 1000
MAX_LABEL = 120
MAX_CUSTOM_TERMS_PER_SECTION = 10


class TermBasis(BaseModel):
    """One questionnaire answer a proposed term was made from."""

    code: str  # "Q1"
    question: str
    answers: list[str]  # "Aliya Serikova: Before 10 PM", one per student


class AgreementTermOut(BaseModel):
    id: str
    label: str
    text: str
    origin: TermOrigin
    needs_discussion: bool  # the students' answers differ: a neutral proposal they must agree on
    basis: list[TermBasis] = []
    custom: bool = False  # added by a student; can be removed again
    edited_by: str | None = None
    edited_at: datetime | None = None


class AgreementSectionOut(BaseModel):
    id: str  # "sleep", "cleanliness", "noise", "visitors", "shared_space", "conflicts"
    title: str
    note: str | None = None  # e.g. the Phase 3 compatibility of the group in this area
    compatibility_score: int | None = None
    compatibility_level: Level | None = None
    terms: list[AgreementTermOut]


class ParticipantOut(BaseModel):
    id: int
    full_name: str
    is_you: bool = False
    signed: bool  # signed the current version
    signed_at: datetime | None  # when they signed the current version
    signed_older_version: int | None = None  # latest older version they signed, if any


class SignatureOut(BaseModel):
    student_id: int
    full_name: str
    agreement_version: int
    signed_at: datetime
    content_hash: str
    current: bool  # counts for the current version


class VersionOut(BaseModel):
    version: int
    created_at: datetime
    created_by: str | None
    change_summary: str
    content_hash: str


class SigningStatusOut(BaseModel):
    agreement_id: int
    status: AgreementStatus
    version: int
    required: int
    signed: int
    all_signed: bool
    can_sign: bool  # signing is open (room assigned, not cancelled, not yet complete)
    participants: list[ParticipantOut]
    fully_signed_at: datetime | None


class AgreementOut(BaseModel):
    id: int
    title: str
    group_id: int
    room_type: RoomType
    group_approved_at: datetime | None
    room: RoomRefOut | None
    status: AgreementStatus
    version: int
    created_at: datetime
    updated_at: datetime
    updated_by: str | None
    fully_signed_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    content_hash: str
    compatibility_score: int | None
    compatibility_level: Level | None
    sections: list[AgreementSectionOut]
    signing: SigningStatusOut
    can_edit: bool
    you_signed: bool  # the signed-in student signed the current version (always False for managers)
    versions: list[VersionOut]
    signatures: list[SignatureOut]  # every signature ever made, old versions included (audit)


class StudentAgreementOut(BaseModel):
    # not_matched: no approved roommate group yet; single_room: lives alone; available: see `agreement`.
    state: Literal["not_matched", "single_room", "available"]
    agreement: AgreementOut | None = None


class TermIn(BaseModel):
    id: str | None = Field(default=None, max_length=60)  # None for a new custom rule
    label: str = Field(min_length=1, max_length=MAX_LABEL)
    text: str = Field(min_length=1, max_length=MAX_TERM_TEXT)

    @field_validator("label", "text")
    @classmethod
    def _strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A term cannot be empty.")
        return value


class SectionIn(BaseModel):
    id: str = Field(max_length=40)
    terms: list[TermIn] = Field(max_length=30)


class AgreementUpdateIn(BaseModel):
    """The whole editable content. `version` must be the version the student was looking at."""

    version: int = Field(ge=1)
    sections: list[SectionIn] = Field(max_length=10)


class SignIn(BaseModel):
    version: int = Field(ge=1)  # the version the student read and is signing
    confirmed: bool  # the "I have read and agree to all terms" checkbox


class ManagerAgreementOut(BaseModel):
    """One row of the manager's agreements list."""

    id: int
    group_id: int
    room: RoomRefOut | None
    status: AgreementStatus
    version: int
    required: int
    signed: int
    members: list[str]
    created_at: datetime
    updated_at: datetime
    fully_signed_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None


class GroupAgreementOut(BaseModel):
    """The agreement of one group, for the manager's group page."""

    group_id: int
    group_status: str
    agreement: AgreementOut | None
    history: list[ManagerAgreementOut]  # earlier, cancelled agreements of this group
