"""Phase 6: feedback surveys from students who live in a room.

Two rounds a year: two weeks after move-in and at the end of the semester. The Housing Office opens
and closes each round; while a round is open, every placed student can answer it once.

The manager only sees averages and comments, never who wrote what. `user_id` is stored only so the
database can refuse a second answer from the same student in the same round.
"""

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# The five 1-5 ratings every answer has (column name -> question). Order = order on the page.
FEEDBACK_QUESTIONS: list[tuple[str, str]] = [
    ("overall", "How satisfied are you with your room overall?"),
    ("roommates", "How well do you get along with your roommates?"),
    ("cleanliness", "How well does your room keep the cleanliness rules you agreed on?"),
    ("quiet", "Can you sleep and study in quiet when you need to?"),
    ("matching", "How well did UniDorm's matching suit you to your roommates?"),
]
RATING_KEYS = [key for key, _ in FEEDBACK_QUESTIONS]

# key, title, when it is meant to run
FEEDBACK_ROUNDS: list[tuple[str, str, str]] = [
    ("after_move_in", "First feedback survey", "2 weeks after move-in"),
    ("end_of_semester", "Second feedback survey", "End of semester"),
]


class FeedbackRound(Base):
    __tablename__ = "feedback_rounds"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(40), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    timing: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(Integer, default=0)
    is_open: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    responses: Mapped[list["FeedbackResponse"]] = relationship(back_populates="round")


class FeedbackResponse(Base):
    __tablename__ = "feedback_responses"
    __table_args__ = (
        UniqueConstraint("round_id", "user_id", name="uq_feedback_round_user"),
        *(CheckConstraint(f"{key} BETWEEN 1 AND 5", name=f"ck_feedback_{key}") for key in RATING_KEYS),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    round_id: Mapped[int] = mapped_column(ForeignKey("feedback_rounds.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    room_id: Mapped[int | None] = mapped_column(ForeignKey("rooms.id", ondelete="SET NULL"), nullable=True)
    overall: Mapped[int] = mapped_column(Integer)
    roommates: Mapped[int] = mapped_column(Integer)
    cleanliness: Mapped[int] = mapped_column(Integer)
    quiet: Mapped[int] = mapped_column(Integer)
    matching: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    round: Mapped[FeedbackRound] = relationship(back_populates="responses")
