"""Phase 4: dormitory rooms and the students placed in them.

A Room is a physical room in a dormitory building. A RoomAssignment places one student in one room;
it is only created by a housing manager: when they approve a roommate group for that room, or when
they give a single room to a student who asked for one (then there is no group). `user_id` is
unique, so the database itself refuses to put a student in two rooms.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.user import RoomType

if TYPE_CHECKING:
    from app.models.matching import RoommateGroup
    from app.models.user import User

ROOM_TYPE_BY_CAPACITY = {1: RoomType.SINGLE, 2: RoomType.DOUBLE, 3: RoomType.TRIPLE, 4: RoomType.QUAD}


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (
        UniqueConstraint("building", "number", name="uq_rooms_building_number"),
        CheckConstraint("capacity BETWEEN 1 AND 4", name="ck_rooms_capacity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    building: Mapped[str] = mapped_column(String(100))  # dormitory / block, e.g. "Jastar City, Block A"
    number: Mapped[str] = mapped_column(String(20))
    floor: Mapped[int | None] = mapped_column(Integer, nullable=True)
    capacity: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    assignments: Mapped[list["RoomAssignment"]] = relationship(back_populates="room", order_by="RoomAssignment.user_id")

    @property
    def room_type(self) -> RoomType:
        return ROOM_TYPE_BY_CAPACITY[self.capacity]


class RoomAssignment(Base):
    __tablename__ = "room_assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    # None for a single room given directly to one student.
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("roommate_groups.id", ondelete="CASCADE"), index=True, nullable=True
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    assigned_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    room: Mapped[Room] = relationship(back_populates="assignments")
    user: Mapped["User"] = relationship(foreign_keys=[user_id])
    group: Mapped["RoommateGroup | None"] = relationship()
