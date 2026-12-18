from datetime import datetime, timezone
UTC = timezone.utc

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.room import RoomAssignment
from app.models.survey import ResponseStatus
from app.models.user import Gender, RoomType, User
from app.schemas.auth import UserOut
from app.schemas.student import AssignedRoomOut, DashboardOut, GenderOut, MatchingSummary, RoomPreferenceOut, SurveySummary
from app.services import room_groups
from app.services import survey as survey_service


def _is_locked(db: Session, user: User) -> bool:
    response = survey_service.get_response(db, user)
    return response is not None and response.status == ResponseStatus.SUBMITTED


def room_preference_out(db: Session, user: User) -> RoomPreferenceOut:
    return RoomPreferenceOut(
        room_type=user.room_preference,
        updated_at=user.room_preference_updated_at,
        can_change=not _is_locked(db, user),
    )


def set_room_preference(db: Session, user: User, room_type: RoomType) -> RoomPreferenceOut:
    if _is_locked(db, user):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Your survey is submitted, so the room type is fixed. Contact the Housing Office to change it.",
        )
    user.room_preference = room_type
    user.room_preference_updated_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return room_preference_out(db, user)


def _gender_locked(db: Session, user: User) -> bool:
    """In a proposed or approved group, or in a room: changing gender would break the group."""
    return room_groups.in_active_group_or_room(db, user.id)


def gender_out(db: Session, user: User) -> GenderOut:
    return GenderOut(gender=user.gender, can_change=user.gender is None or not _gender_locked(db, user))


def set_gender(db: Session, user: User, gender: Gender) -> GenderOut:
    if user.gender is not None and user.gender != gender.value and _gender_locked(db, user):
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            detail="You are already in a roommate group, so this cannot be changed here. Contact the Housing Office.",
        )
    user.gender = gender.value
    db.commit()
    db.refresh(user)
    return gender_out(db, user)


def dashboard(db: Session, user: User) -> DashboardOut:
    response = survey_service.response_out(db, survey_service.get_response(db, user))
    if response.status == ResponseStatus.SUBMITTED:
        state = "submitted"
    elif user.room_preference == RoomType.SINGLE:
        state = "not_needed"
    elif response.answered > 0:
        state = "in_progress"
    else:
        state = "not_started"
    matching_state, approved_at = room_groups.matching_state(db, user)
    assignment = db.scalar(
        select(RoomAssignment).where(RoomAssignment.user_id == user.id).options(selectinload(RoomAssignment.room))
    )
    return DashboardOut(
        room=AssignedRoomOut(
            id=assignment.room.id,
            building=assignment.room.building,
            number=assignment.room.number,
            floor=assignment.room.floor,
            assigned_at=assignment.assigned_at,
        )
        if assignment
        else None,
        user=UserOut.model_validate(user),
        matching=MatchingSummary(state=matching_state, approved_at=approved_at),
        room_preference=room_preference_out(db, user),
        gender=gender_out(db, user),
        survey=SurveySummary(
            state=state, answered=response.answered, total=response.total, submitted_at=response.submitted_at
        ),
    )
