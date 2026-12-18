"""Phase 5: the Roommate Agreement of an approved roommate group, its versions and signatures.

An agreement is created when a housing manager approves a roommate group. Its terms start as
proposals made from the students' questionnaire answers; the students can edit them, and every saved
change creates a new version. A signature always belongs to one exact version, so editing the
agreement never carries an old signature over to the new text.

What the database itself guarantees:
- every agreement belongs to a roommate group (FK) and there is at most one active (not cancelled)
  agreement per group (partial unique index);
- the students who must sign are listed in agreement_participants (a copy of the approved group's
  members); a signature can only reference a participant (composite FK), so nobody outside the group
  can sign;
- a signature references an existing version of that agreement (composite FK to agreement_versions);
- a student has at most one signature per agreement version (unique constraint);
- a signature is only stored with the explicit confirmation (check constraint).
"""

import enum
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.matching import RoommateGroup
    from app.models.room import Room
    from app.models.user import User


class AgreementStatus(str, enum.Enum):
    DRAFT = "draft"  # the group has no room yet: can be read and edited, not signed
    PENDING_SIGNATURES = "pending_signatures"  # ready to sign, nobody has signed the current version
    PARTIALLY_SIGNED = "partially_signed"  # some, not all, students signed the current version
    FULLY_SIGNED = "fully_signed"  # every student signed the same, current version; locked
    CANCELLED = "cancelled"  # the group changed or lost its approval; kept for the record only


AGREEMENT_STATUS_ENUM = Enum(
    AgreementStatus, name="agreement_status", values_callable=lambda e: [m.value for m in e]
)


class RoommateAgreement(Base):
    __tablename__ = "roommate_agreements"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_roommate_agreements_version"),
        # One active agreement per roommate group. Cancelled ones stay as history.
        Index(
            "uq_roommate_agreements_active_group",
            "group_id",
            unique=True,
            postgresql_where=text("status <> 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    group_id: Mapped[int] = mapped_column(ForeignKey("roommate_groups.id", ondelete="CASCADE"), index=True)
    room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[AgreementStatus] = mapped_column(AGREEMENT_STATUS_ENUM, default=AgreementStatus.DRAFT, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    # {"sections": [{"id", "title", "note", "terms": [{"id", "label", "text", "origin", ...}]}]}
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    updated_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    fully_signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)

    group: Mapped["RoommateGroup"] = relationship()
    room: Mapped["Room | None"] = relationship()
    updated_by: Mapped["User | None"] = relationship()
    participants: Mapped[list["AgreementParticipant"]] = relationship(
        back_populates="agreement", cascade="all, delete-orphan", order_by="AgreementParticipant.user_id"
    )
    versions: Mapped[list["AgreementVersion"]] = relationship(
        back_populates="agreement", cascade="all, delete-orphan", order_by="AgreementVersion.version"
    )
    signatures: Mapped[list["AgreementSignature"]] = relationship(
        back_populates="agreement", cascade="all, delete-orphan", order_by="AgreementSignature.signed_at"
    )


class AgreementParticipant(Base):
    """A student who must sign: a copy of the approved group's members when the agreement was made."""

    __tablename__ = "agreement_participants"

    agreement_id: Mapped[int] = mapped_column(ForeignKey("roommate_agreements.id", ondelete="CASCADE"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True)

    agreement: Mapped[RoommateAgreement] = relationship(back_populates="participants")
    user: Mapped["User"] = relationship()


class AgreementVersion(Base):
    """The exact text of every version, so a signature can always be traced to what was signed."""

    __tablename__ = "agreement_versions"
    __table_args__ = (UniqueConstraint("agreement_id", "version", name="uq_agreement_versions_version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    agreement_id: Mapped[int] = mapped_column(ForeignKey("roommate_agreements.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)
    content_hash: Mapped[str] = mapped_column(String(64))  # sha256 of the canonical JSON
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    change_summary: Mapped[str] = mapped_column(String(500), default="")

    agreement: Mapped[RoommateAgreement] = relationship(back_populates="versions")
    created_by: Mapped["User | None"] = relationship()


class AgreementSignature(Base):
    """One student's signature on one version. Old signatures are kept; they only count for their version."""

    __tablename__ = "agreement_signatures"
    __table_args__ = (
        UniqueConstraint("agreement_id", "student_id", "agreement_version", name="uq_agreement_signatures_once"),
        ForeignKeyConstraint(
            ["agreement_id", "student_id"],
            ["agreement_participants.agreement_id", "agreement_participants.user_id"],
            ondelete="CASCADE",
            name="fk_agreement_signatures_participant",
        ),
        ForeignKeyConstraint(
            ["agreement_id", "agreement_version"],
            ["agreement_versions.agreement_id", "agreement_versions.version"],
            ondelete="CASCADE",
            name="fk_agreement_signatures_version",
        ),
        CheckConstraint("confirmed", name="ck_agreement_signatures_confirmed"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    agreement_id: Mapped[int] = mapped_column(ForeignKey("roommate_agreements.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    agreement_version: Mapped[int] = mapped_column(Integer)
    content_hash: Mapped[str] = mapped_column(String(64))
    confirmed: Mapped[bool] = mapped_column(Boolean)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    agreement: Mapped[RoommateAgreement] = relationship(back_populates="signatures")
    student: Mapped["User"] = relationship()
