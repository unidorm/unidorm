"""Phase 6: feedback surveys and relocation requests.

Both are only for students who live in a room (have a room assignment). Nothing here moves a student:
approving a relocation request records the Housing Office's decision, and the move itself is done with
the room-group tools, as every placement is.
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.feedback import FEEDBACK_QUESTIONS, FEEDBACK_ROUNDS, RATING_KEYS, FeedbackResponse, FeedbackRound
from app.models.relocation import RELOCATION_REASONS, RelocationRequest
from app.models.room import Room, RoomAssignment
from app.models.user import User
from app.schemas.feedback import (
    FeedbackAverageOut,
    FeedbackCommentOut,
    FeedbackIn,
    FeedbackQuestionOut,
    ManagerFeedbackRoundOut,
    ManagerRelocationOut,
    RelocationDecisionIn,
    RelocationIn,
    RelocationOut,
    StudentFeedbackOut,
    StudentFeedbackRoundOut,
    StudentRelocationsOut,
)
from app.schemas.manager import RoomRefOut

UTC = timezone.utc


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _room_ref(room: Room | None) -> RoomRefOut | None:
    return RoomRefOut(id=room.id, building=room.building, number=room.number, floor=room.floor) if room else None


def _assignment(db: Session, user: User) -> RoomAssignment | None:
    return db.scalar(
        select(RoomAssignment).where(RoomAssignment.user_id == user.id).options(selectinload(RoomAssignment.room))
    )


def seed_feedback_rounds(db: Session) -> None:
    """Creates the two rounds (closed) if they are missing. Safe to repeat; never reopens or closes a round."""
    existing = set(db.scalars(select(FeedbackRound.key)).all())
    for position, (key, title, timing) in enumerate(FEEDBACK_ROUNDS):
        if key not in existing:
            db.add(FeedbackRound(key=key, title=title, timing=timing, position=position, is_open=False))
    db.commit()


def _rounds(db: Session) -> list[FeedbackRound]:
    return list(db.scalars(select(FeedbackRound).order_by(FeedbackRound.position, FeedbackRound.id)).all())


def _round(db: Session, key: str, lock: bool = False) -> FeedbackRound:
    query = select(FeedbackRound).where(FeedbackRound.key == key)
    if lock:
        query = query.with_for_update()
    found = db.scalar(query)
    if found is None:
        raise _not_found("Feedback survey not found.")
    return found


def _questions() -> list[FeedbackQuestionOut]:
    return [FeedbackQuestionOut(id=key, text=text) for key, text in FEEDBACK_QUESTIONS]


# --- Feedback: students ------------------------------------------------------------------------


def feedback_for_student(db: Session, user: User) -> StudentFeedbackOut:
    assignment = _assignment(db, user)
    mine = {
        row.round_id: row
        for row in db.scalars(select(FeedbackResponse).where(FeedbackResponse.user_id == user.id)).all()
    }
    rounds = []
    for row in _rounds(db):
        answer = mine.get(row.id)
        rounds.append(
            StudentFeedbackRoundOut(
                key=row.key,
                title=row.title,
                timing=row.timing,
                is_open=row.is_open,
                submitted_at=answer.created_at if answer else None,
                ratings={key: getattr(answer, key) for key in RATING_KEYS} if answer else None,
                comment=answer.comment if answer else None,
            )
        )
    return StudentFeedbackOut(
        placed=assignment is not None,
        room=_room_ref(assignment.room) if assignment else None,
        questions=_questions(),
        rounds=rounds,
    )


def submit_feedback(db: Session, user: User, key: str, data: FeedbackIn) -> StudentFeedbackOut:
    feedback_round = _round(db, key)
    assignment = _assignment(db, user)
    if assignment is None:
        raise _conflict("Feedback is for students who already live in a room.")
    if not feedback_round.is_open:
        raise _conflict("This feedback survey is not open.")
    if db.scalar(
        select(FeedbackResponse.id).where(
            FeedbackResponse.round_id == feedback_round.id, FeedbackResponse.user_id == user.id
        )
    ):
        raise _conflict("You have already answered this feedback survey.")
    db.add(
        FeedbackResponse(
            round_id=feedback_round.id,
            user_id=user.id,
            room_id=assignment.room_id,
            comment=data.comment,
            **{key_: data.ratings[key_] for key_ in RATING_KEYS},
        )
    )
    try:
        db.commit()
    except IntegrityError:  # two submits at the same moment: the unique constraint keeps one
        db.rollback()
        raise _conflict("You have already answered this feedback survey.") from None
    return feedback_for_student(db, user)


# --- Feedback: housing office ------------------------------------------------------------------


def feedback_for_manager(db: Session) -> list[ManagerFeedbackRoundOut]:
    placed = db.scalar(select(func.count(RoomAssignment.id))) or 0
    result = []
    for row in _rounds(db):
        averages = db.execute(
            select(func.count(FeedbackResponse.id), *(func.avg(getattr(FeedbackResponse, k)) for k in RATING_KEYS)).where(
                FeedbackResponse.round_id == row.id
            )
        ).one()
        count, values = averages[0], averages[1:]
        comments = db.execute(
            select(FeedbackResponse.comment, FeedbackResponse.created_at)
            .where(FeedbackResponse.round_id == row.id, FeedbackResponse.comment.is_not(None))
            .order_by(FeedbackResponse.created_at.desc())
        ).all()
        result.append(
            ManagerFeedbackRoundOut(
                key=row.key,
                title=row.title,
                timing=row.timing,
                is_open=row.is_open,
                opened_at=row.opened_at,
                closed_at=row.closed_at,
                responses=count,
                placed_students=placed,
                averages=[
                    FeedbackAverageOut(id=key, text=text, average=round(float(value), 1) if value is not None else None)
                    for (key, text), value in zip(FEEDBACK_QUESTIONS, values)
                ],
                comments=[FeedbackCommentOut(text=text, submitted_at=at) for text, at in comments],
            )
        )
    return result


def set_round_open(db: Session, key: str, is_open: bool) -> list[ManagerFeedbackRoundOut]:
    feedback_round = _round(db, key, lock=True)
    if feedback_round.is_open != is_open:
        feedback_round.is_open = is_open
        now = datetime.now(UTC)
        if is_open:
            feedback_round.opened_at = now
            feedback_round.closed_at = None
        else:
            feedback_round.closed_at = now
        db.commit()
    return feedback_for_manager(db)


# --- Relocation: students ----------------------------------------------------------------------


def _relocation_fields(row: RelocationRequest) -> dict:
    return dict(
        id=row.id,
        reason=row.reason,
        reason_label=RELOCATION_REASONS[row.reason],
        details=row.details,
        preferred=row.preferred,
        status=row.status,
        room=_room_ref(row.room),
        manager_comment=row.manager_comment,
        created_at=row.created_at,
        decided_at=row.decided_at,
    )


def relocations_for_student(db: Session, user: User) -> StudentRelocationsOut:
    assignment = _assignment(db, user)
    rows = db.scalars(
        select(RelocationRequest)
        .where(RelocationRequest.user_id == user.id)
        .options(selectinload(RelocationRequest.room))
        .order_by(RelocationRequest.created_at.desc(), RelocationRequest.id.desc())
    ).all()
    pending = any(row.status == "pending" for row in rows)
    return StudentRelocationsOut(
        placed=assignment is not None,
        room=_room_ref(assignment.room) if assignment else None,
        can_request=assignment is not None and not pending,
        requests=[RelocationOut(**_relocation_fields(row)) for row in rows],
    )


def create_relocation(db: Session, user: User, data: RelocationIn) -> StudentRelocationsOut:
    assignment = _assignment(db, user)
    if assignment is None:
        raise _conflict("You can ask for a relocation once you live in a room.")
    if db.scalar(
        select(RelocationRequest.id).where(RelocationRequest.user_id == user.id, RelocationRequest.status == "pending")
    ):
        raise _conflict("You already have a pending relocation request.")
    db.add(
        RelocationRequest(
            user_id=user.id,
            room_id=assignment.room_id,
            group_id=assignment.group_id,
            reason=data.reason,
            details=data.details,
            preferred=data.preferred,
            status="pending",
        )
    )
    try:
        db.commit()
    except IntegrityError:  # the partial unique index allows only one pending request
        db.rollback()
        raise _conflict("You already have a pending relocation request.") from None
    return relocations_for_student(db, user)


def cancel_relocation(db: Session, user: User, request_id: int) -> StudentRelocationsOut:
    row = db.scalar(
        select(RelocationRequest)
        .where(RelocationRequest.id == request_id, RelocationRequest.user_id == user.id)
        .with_for_update()
    )
    if row is None:  # also for another student's request: do not reveal that it exists
        raise _not_found("Relocation request not found.")
    if row.status != "pending":
        raise _conflict("Only a pending request can be cancelled.")
    row.status = "cancelled"
    row.decided_at = datetime.now(UTC)
    db.commit()
    return relocations_for_student(db, user)


# --- Relocation: housing office ----------------------------------------------------------------


def _manager_out(db: Session, rows: list[RelocationRequest]) -> list[ManagerRelocationOut]:
    user_ids = {row.user_id for row in rows}
    current = {
        a.user_id: a.room
        for a in db.scalars(
            select(RoomAssignment).where(RoomAssignment.user_id.in_(user_ids)).options(selectinload(RoomAssignment.room))
        ).all()
    } if user_ids else {}
    decider_ids = {row.decided_by_id for row in rows if row.decided_by_id}
    deciders = dict(db.execute(select(User.id, User.full_name).where(User.id.in_(decider_ids))).all()) if decider_ids else {}
    return [
        ManagerRelocationOut(
            **_relocation_fields(row),
            student_id=row.user_id,
            student_name=row.user.full_name,
            student_email=row.user.email,
            group_id=row.group_id,
            current_room=_room_ref(current.get(row.user_id)),
            decided_by=deciders.get(row.decided_by_id) if row.decided_by_id else None,
        )
        for row in rows
    ]


def relocations_for_manager(db: Session, status_filter: str | None) -> list[ManagerRelocationOut]:
    query = (
        select(RelocationRequest)
        .options(selectinload(RelocationRequest.room), selectinload(RelocationRequest.user))
        .order_by(RelocationRequest.created_at.desc(), RelocationRequest.id.desc())
    )
    if status_filter:
        query = query.where(RelocationRequest.status == status_filter)
    return _manager_out(db, list(db.scalars(query).all()))


def decide_relocation(db: Session, request_id: int, data: RelocationDecisionIn, manager: User) -> ManagerRelocationOut:
    row = db.scalar(select(RelocationRequest).where(RelocationRequest.id == request_id).with_for_update())
    if row is None:
        raise _not_found("Relocation request not found.")
    if row.status != "pending":
        raise _conflict("This request has already been decided or cancelled.")
    if data.decision == "rejected" and not data.comment:
        raise HTTPException(
            status_code=422, detail="Tell the student why the request is rejected."
        )
    row.status = data.decision
    row.manager_comment = data.comment
    row.decided_at = datetime.now(UTC)
    row.decided_by_id = manager.id
    db.commit()
    db.refresh(row)
    return _manager_out(db, [row])[0]
