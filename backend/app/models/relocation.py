"""Phase 6: relocation requests from students who already live in a room.

A student asks to move and says why; the Housing Office approves or rejects the request with a
comment. Approving does not move anybody by itself: the manager then moves the student with the
existing room-group tools (change group, withdraw approval, approve into another room), so a room
decision is still always an explicit manager action.

The database allows at most one pending request per student (partial unique index).
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.room import Room
    from app.models.user import User

RELOCATION_REASONS: dict[str, str] = {
    "roommate_conflict": "Conflict with roommates",
    "noise": "Noise",
    "cleanliness": "Cleanliness",
    "schedule": "Different daily schedules",
    "health": "Health or accessibility",
    "room_condition": "Room condition",
    "other": "Other",
}
RELOCATION_STATUSES = ("pending", "approved", "rejected", "cancelled")


class RelocationRequest(Base):
    __tablename__ = "relocation_requests"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'cancelled')", name="ck_relocation_requests_status"
        ),
        CheckConstraint(
            "reason IN (" + ", ".join(f"'{r}'" for r in RELOCATION_REASONS) + ")", name="ck_relocation_requests_reason"
        ),
        Index(
            "uq_relocation_requests_one_pending",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # The room and group the student lived in when asking (kept even if they change later).
    room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("roommate_groups.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[str] = mapped_column(String(40))
    details: Mapped[str] = mapped_column(Text)
    preferred: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    manager_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    room: Mapped["Room | None"] = relationship()
