"""Phase 4: Housing Manager Portal.

Rooms, room occupancy, the students list, red flags, changing a proposed group and approving a
group into a room. All compatibility scores come from app/services/matching_service.py (Phase 3)
and red flags from app/services/red_flags.py; nothing here invents a score.

The algorithm only proposes groups. A group becomes final, and its students are placed in a room,
only when a housing manager approves it here (approve_into_room / assign_room).
"""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models.matching import GroupStatus, MatchingRun, RoommateGroup, RoommateGroupMember
from app.models.room import Room, RoomAssignment
from app.models.survey import ResponseStatus, SurveyResponse
from app.models.user import RoomType, User, UserRole
from app.schemas.manager import (
    DashboardStatsOut,
    GroupCategoryOut,
    GroupRedFlagOut,
    ManagerGroupDetailOut,
    ManagerGroupOut,
    ManagerStudentOut,
    OccupantOut,
    PreviewOut,
    RedFlagCounts,
    RedFlagEvidenceOut,
    RedFlagOut,
    RoomDetailOut,
    RoomIn,
    RoomOptionOut,
    RoomOut,
    RoomRefOut,
    StudentGroupRef,
)
from app.services import agreement as agreement_service
from app.services import matching_service as ms
from app.services import red_flags as rf
from app.services import room_groups
from app.services.room_groups import SHARED_ROOMS, _Context, _group_out, _pair_out

UTC = timezone.utc
ACTIVE = (GroupStatus.PROPOSED, GroupStatus.APPROVED)


def _conflict(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _not_found(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


# --- Describing groups -------------------------------------------------------------------------


def _categories(ctx: _Context, result: ms.GroupResult) -> list[GroupCategoryOut]:
    """Category level for a whole group, using the Phase 3 RoomScore rule (0.6 x average + 0.4 x worst)."""
    out = []
    for name, weight in ms.CATEGORY_WEIGHTS.items():
        scores = [pair.category_scores()[name] for pair in result.pairs]
        score, _, worst = ms.room_score(scores)
        out.append(
            GroupCategoryOut(
                category=name,
                title=ctx.titles.get(name, name.title()),
                weight=round(weight * 100),
                score=score,
                level=ms.compatibility_level(score),
                weakest_pair=worst,
            )
        )
    return out


def _explain(ctx: _Context, flag: rf.RedFlag) -> str:
    a, b = (ctx.ref(student_id).full_name for student_id in flag.student_ids)
    parts = [
        f"{item.code} “{item.question}”: {a} — {item.answer_1 or 'not answered'}; {b} — {item.answer_2 or 'not answered'}"
        for item in flag.evidence
    ]
    return f"{flag.title}. " + " ".join(f"{part}." for part in parts)


def _flag_out(ctx: _Context, flag: rf.RedFlag) -> RedFlagOut:
    return RedFlagOut(
        student_1=ctx.ref(flag.student_ids[0]),
        student_2=ctx.ref(flag.student_ids[1]),
        category=flag.category,
        category_title=ctx.titles.get(flag.category, flag.category.title()),
        rule=flag.rule,
        title=flag.title,
        explanation=_explain(ctx, flag),
        severity=flag.severity,
        rule_score=flag.rule_score,
        evidence=[RedFlagEvidenceOut(**item.__dict__) for item in flag.evidence],
    )


def _counts(flags: list[rf.RedFlag]) -> RedFlagCounts:
    high = sum(1 for flag in flags if flag.severity == "high")
    return RedFlagCounts(high=high, medium=len(flags) - high)


def _room_ref(room: Room | None) -> RoomRefOut | None:
    return RoomRefOut(id=room.id, building=room.building, number=room.number, floor=room.floor) if room else None


class _Scorer:
    """Loads answers, names and questions once and scores any number of groups with them."""

    def __init__(self, db: Session, user_ids: set[int]):
        self.profiles = ms.load_profiles(db, user_ids, submitted_only=False)
        self.ctx = _Context(db, user_ids)

    def group(self, member_ids: list[int]) -> tuple[ms.GroupResult, list[rf.RedFlag]]:
        for member_id in member_ids:
            self.profiles.setdefault(member_id, {})  # not started: every rule scores 0 and is flagged
        result = ms.score_group(self.profiles, member_ids)
        return result, rf.flags_for_group(result, self.profiles, self.ctx.questions)

    def summary(self, row: RoommateGroup) -> ManagerGroupOut:
        result, flags = self.group([member.user_id for member in row.members])
        return ManagerGroupOut(
            id=row.id,
            run_id=row.run_id,
            room_type=row.room_type,
            status=row.status,
            created_at=row.created_at,
            decided_at=row.decided_at,
            decided_by=row.decided_by.full_name if row.decided_by else None,
            modified_at=row.modified_at,
            modified_by=row.modified_by.full_name if row.modified_by else None,
            room=_room_ref(row.room),
            result=_group_out(self.ctx, result),
            categories=_categories(self.ctx, result),
            red_flag_counts=_counts(flags),
        )

    def detail(self, row: RoommateGroup) -> ManagerGroupDetailOut:
        result, flags = self.group([member.user_id for member in row.members])
        return ManagerGroupDetailOut(
            **self.summary(row).model_dump(),
            pairs=[_pair_out(self.ctx, pair, self.profiles) for pair in result.pairs],
            red_flags=[_flag_out(self.ctx, flag) for flag in flags],
        )


_GROUP_LOAD = (
    selectinload(RoommateGroup.members),
    selectinload(RoommateGroup.decided_by),
    selectinload(RoommateGroup.modified_by),
    selectinload(RoommateGroup.room),
)


def _groups(db: Session, statuses: tuple[GroupStatus, ...]) -> list[RoommateGroup]:
    return list(
        db.scalars(
            select(RoommateGroup)
            .where(RoommateGroup.status.in_(statuses))
            .options(*_GROUP_LOAD)
            .order_by(RoommateGroup.room_score.desc(), RoommateGroup.id)
        )
    )


def _get_group(db: Session, group_id: int, lock: bool = False) -> RoommateGroup:
    query = select(RoommateGroup).where(RoommateGroup.id == group_id)
    if lock:
        query = query.with_for_update()
    group = db.scalar(query.options(*_GROUP_LOAD))
    if group is None:
        raise _not_found("This room group does not exist.")
    return group


def _members(groups: list[RoommateGroup]) -> set[int]:
    return {member.user_id for group in groups for member in group.members}


def list_groups(db: Session, status_filter: GroupStatus | None) -> list[ManagerGroupOut]:
    groups = _groups(db, (status_filter,) if status_filter else ACTIVE)
    scorer = _Scorer(db, _members(groups))
    return [scorer.summary(group) for group in groups]


def group_detail(db: Session, group_id: int) -> ManagerGroupDetailOut:
    group = _get_group(db, group_id)
    return _Scorer(db, _members([group])).detail(group)


def list_red_flags(db: Session, status_filter: GroupStatus | None, severity: str | None) -> list[GroupRedFlagOut]:
    """Red flags of every proposed and approved group (or one status), high severity first."""
    groups = _groups(db, (status_filter,) if status_filter else ACTIVE)
    scorer = _Scorer(db, _members(groups))
    out = []
    for group in groups:
        _, flags = scorer.group([member.user_id for member in group.members])
        out.extend(
            GroupRedFlagOut(**_flag_out(scorer.ctx, flag).model_dump(), group_id=group.id, group_status=group.status)
            for flag in flags
            if severity is None or flag.severity == severity
        )
    return sorted(out, key=lambda flag: (flag.severity != "high", flag.rule_score, flag.group_id))


# --- Rooms -------------------------------------------------------------------------------------


def _occupancy(db: Session) -> dict[int, int]:
    return dict(db.execute(select(RoomAssignment.room_id, func.count()).group_by(RoomAssignment.room_id)).all())


def _room_status(occupied: int, capacity: int) -> str:
    if occupied == 0:
        return "available"
    return "full" if occupied >= capacity else "partially_occupied"


def _room_out(room: Room, occupied: int, proposed: list[RoommateGroup], cls: type[RoomOut] = RoomOut, **extra) -> RoomOut:
    free = max(0, room.capacity - occupied)
    fitting = sum(1 for g in proposed if g.room_type == room.room_type and len(g.members) <= free)
    return cls(
        id=room.id,
        building=room.building,
        number=room.number,
        floor=room.floor,
        capacity=room.capacity,
        room_type=room.room_type,
        occupants_count=occupied,
        available_places=free,
        status=_room_status(occupied, room.capacity),
        fitting_groups=fitting,
        **extra,
    )


def _all_rooms(db: Session) -> list[Room]:
    return list(db.scalars(select(Room).order_by(Room.building, Room.floor, Room.number, Room.id)))


def list_rooms(db: Session) -> list[RoomOut]:
    occupancy = _occupancy(db)
    proposed = _groups(db, (GroupStatus.PROPOSED,))
    return [_room_out(room, occupancy.get(room.id, 0), proposed) for room in _all_rooms(db)]


def room_options(db: Session, group_id: int) -> list[RoomOptionOut]:
    """Every room, with whether the given group could move into it now."""
    group = _get_group(db, group_id)
    occupancy = _occupancy(db)
    proposed = _groups(db, (GroupStatus.PROPOSED,))
    size = len(group.members)
    options = []
    for room in _all_rooms(db):
        occupied = occupancy.get(room.id, 0)
        reason = None
        if room.room_type != group.room_type:
            reason = f"{room.room_type.value.title()} room; the group asked for a {group.room_type.value} room."
        elif room.capacity - occupied < size:
            reason = f"Only {max(0, room.capacity - occupied)} of {room.capacity} places are free."
        options.append(_room_out(room, occupied, proposed, RoomOptionOut, fits=reason is None, reason=reason))
    return sorted(options, key=lambda option: (not option.fits, option.building, option.number))


def create_room(db: Session, data: RoomIn) -> RoomOut:
    room = Room(building=data.building, number=data.number, floor=data.floor, capacity=data.capacity)
    db.add(room)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict(f"Room {data.number} already exists in {data.building}.") from None
    db.refresh(room)
    return _room_out(room, 0, _groups(db, (GroupStatus.PROPOSED,)))


def room_detail(db: Session, room_id: int) -> RoomDetailOut:
    room = db.scalar(
        select(Room)
        .where(Room.id == room_id)
        .options(selectinload(Room.assignments).selectinload(RoomAssignment.user))
    )
    if room is None:
        raise _not_found("This room does not exist.")
    occupied = len(room.assignments)
    free = room.capacity - occupied
    lived_in = list(
        db.scalars(
            select(RoommateGroup)
            .where(RoommateGroup.room_id == room.id, RoommateGroup.status == GroupStatus.APPROVED)
            .options(*_GROUP_LOAD)
        )
    )
    proposed = _groups(db, (GroupStatus.PROPOSED,))
    suggested = [g for g in proposed if g.room_type == room.room_type and len(g.members) <= free]
    scorer = _Scorer(db, _members(lived_in + suggested))
    suggested_out = sorted((scorer.summary(g) for g in suggested), key=lambda g: (-g.result.room_score, g.id))
    return _room_out(
        room,
        occupied,
        proposed,
        RoomDetailOut,
        occupants=[
            OccupantOut(
                id=a.user.id, full_name=a.user.full_name, email=a.user.email, group_id=a.group_id, assigned_at=a.assigned_at
            )
            for a in room.assignments
        ],
        groups=[scorer.summary(g) for g in lived_in],
        suggested_groups=suggested_out,
    )


# --- Dashboard ---------------------------------------------------------------------------------


def dashboard(db: Session) -> DashboardStatsOut:
    rooms = _all_rooms(db)
    occupancy = _occupancy(db)
    capacity = sum(room.capacity for room in rooms)
    assigned = sum(occupancy.values())
    proposed = _groups(db, (GroupStatus.PROPOSED,))
    approved = _groups(db, (GroupStatus.APPROVED,))
    in_group = _members(proposed + approved)
    ready = set(
        db.scalars(
            select(User.id)
            .join(SurveyResponse, SurveyResponse.user_id == User.id)
            .where(
                User.role == UserRole.STUDENT,
                User.room_preference.in_(SHARED_ROOMS),
                SurveyResponse.status == ResponseStatus.SUBMITTED,
            )
        )
    )
    scorer = _Scorer(db, _members(proposed))
    with_high = sum(
        1 for g in proposed if any(f.severity == "high" for f in scorer.group([m.user_id for m in g.members])[1])
    )
    return DashboardStatsOut(
        total_rooms=len(rooms),
        total_capacity=capacity,
        occupied_rooms=sum(1 for room in rooms if occupancy.get(room.id, 0) > 0),
        full_rooms=sum(1 for room in rooms if occupancy.get(room.id, 0) >= room.capacity),
        available_places=sum(max(0, room.capacity - occupancy.get(room.id, 0)) for room in rooms),
        total_students=db.scalar(select(func.count(User.id)).where(User.role == UserRole.STUDENT)) or 0,
        questionnaires_submitted=db.scalar(
            select(func.count(SurveyResponse.id))
            .join(User, User.id == SurveyResponse.user_id)
            .where(User.role == UserRole.STUDENT, SurveyResponse.status == ResponseStatus.SUBMITTED)
        )
        or 0,
        assigned_students=assigned,
        students_without_group=len(ready - in_group),
        pending_groups=len(proposed),
        approved_groups=len(approved),
        approved_without_room=sum(1 for g in approved if g.room_id is None),
        pending_groups_with_high_flags=with_high,
    )


# --- Students ----------------------------------------------------------------------------------


def list_students(
    db: Session,
    search: str | None = None,
    status_filter: str | None = None,
    room_id: int | None = None,
    room_type: RoomType | None = None,
) -> list[ManagerStudentOut]:
    query = (
        select(User, SurveyResponse.status)
        .outerjoin(SurveyResponse, SurveyResponse.user_id == User.id)
        .where(User.role == UserRole.STUDENT)
        .order_by(User.full_name, User.id)
    )
    if search and search.strip():
        pattern = f"%{search.strip().lower()}%"
        query = query.where(func.lower(User.full_name).like(pattern) | func.lower(User.email).like(pattern))
    if room_type:
        query = query.where(User.room_preference == room_type)
    rows = db.execute(query).all()

    groups = _groups(db, ACTIVE)
    group_of = {member.user_id: group for group in groups for member in group.members}
    assignments = {
        a.user_id: a for a in db.scalars(select(RoomAssignment).options(selectinload(RoomAssignment.room)))
    }
    ctx = _Context(db, _members(groups))

    out = []
    for user, survey_status in rows:
        questionnaire = "not_started" if survey_status is None else survey_status.value
        group = group_of.get(user.id)
        assignment = assignments.get(user.id)
        if assignment:
            state = "assigned"
        elif group:
            state = group.status.value
        elif user.room_preference is None:
            state = "no_room_type"
        elif user.room_preference == RoomType.SINGLE:
            state = "single_room"
        elif questionnaire != "submitted":
            state = "no_questionnaire"
        else:
            state = "waiting"
        if status_filter and state != status_filter:
            continue
        if room_id is not None and (assignment is None or assignment.room_id != room_id):
            continue
        out.append(
            ManagerStudentOut(
                id=user.id,
                full_name=user.full_name,
                email=user.email,
                room_preference=user.room_preference,
                gender=user.gender,
                questionnaire=questionnaire,
                status=state,
                group=StudentGroupRef(
                    id=group.id,
                    status=group.status,
                    room_type=group.room_type,
                    members=[ctx.ref(m.user_id) for m in group.members],
                    room_score=group.room_score,
                    compatibility_level=group.compatibility_level,
                )
                if group
                else None,
                room=_room_ref(assignment.room) if assignment else None,
            )
        )
    return out


# --- Changing a proposed group -----------------------------------------------------------------


def _check_members(
    db: Session, user_ids: list[int], group: RoommateGroup | None, lock: bool = False
) -> tuple[list[str], list[str]]:
    """(errors, warnings) for putting these students together. Unknown ids raise 404."""
    query = select(User).where(User.id.in_(user_ids), User.role == UserRole.STUDENT)
    if lock:
        # Serialises concurrent changes that touch the same students.
        query = query.with_for_update()
    students = {user.id: user for user in db.scalars(query)}
    unknown = [user_id for user_id in user_ids if user_id not in students]
    if unknown:
        raise _not_found(f"No student with id {unknown[0]}.")

    errors: list[str] = []
    warnings: list[str] = []
    submitted = set(
        db.scalars(
            select(SurveyResponse.user_id).where(
                SurveyResponse.user_id.in_(user_ids), SurveyResponse.status == ResponseStatus.SUBMITTED
            )
        )
    )
    for user_id in user_ids:
        if user_id not in submitted:
            errors.append(f"{students[user_id].full_name} has not submitted the questionnaire.")
    # Dormitory rule: a room is shared only by students of the same gender.
    for user_id in user_ids:
        if students[user_id].gender is None:
            errors.append(f"{students[user_id].full_name} has not said their gender yet.")
    if len({students[user_id].gender for user_id in user_ids if students[user_id].gender}) > 1:
        errors.append("Female and male students cannot share a room.")

    room_type = group.room_type if group else None
    if room_type is not None and len(user_ids) > room_type.capacity:
        errors.append(f"A {room_type.value} room has {room_type.capacity} places; {len(user_ids)} students were chosen.")

    own_id = group.id if group else None
    other = db.execute(
        select(RoommateGroupMember.user_id, RoommateGroup.id, RoommateGroup.status)
        .join(RoommateGroup)
        .where(
            RoommateGroupMember.user_id.in_(user_ids),
            RoommateGroup.status.in_(ACTIVE),
            RoommateGroup.id != (own_id or 0),
        )
    ).all()
    for user_id, other_id, other_status in other:
        errors.append(f"{students[user_id].full_name} is already in {other_status.value} group #{other_id}.")
    assigned = set(db.scalars(select(RoomAssignment.user_id).where(RoomAssignment.user_id.in_(user_ids))))
    for user_id in sorted(assigned):
        if not any(row[0] == user_id for row in other):
            errors.append(f"{students[user_id].full_name} already lives in a room.")

    if room_type is not None:
        for user_id in user_ids:
            preference = students[user_id].room_preference
            if preference != room_type:
                label = preference.value if preference else "no"
                warnings.append(f"{students[user_id].full_name} asked for a {label} room, not a {room_type.value} room.")
    return errors, warnings


def preview(db: Session, user_ids: list[int], group_id: int | None) -> PreviewOut:
    """Scores a possible composition with the Phase 3 algorithm. Saves nothing."""
    group = _get_group(db, group_id) if group_id is not None else None
    errors, warnings = _check_members(db, user_ids, group)
    if group is not None and group.status != GroupStatus.PROPOSED:
        errors.insert(0, f"This group is already {group.status.value}; only proposed groups can be changed.")
    scorer = _Scorer(db, set(user_ids))
    result, flags = scorer.group(user_ids)
    if not result.complete:
        warnings.append("Some answers are missing, so some scores are lower than they would be.")
    return PreviewOut(
        result=_group_out(scorer.ctx, result),
        categories=_categories(scorer.ctx, result),
        pairs=[_pair_out(scorer.ctx, pair, scorer.profiles) for pair in result.pairs],
        red_flags=[_flag_out(scorer.ctx, flag) for flag in flags],
        red_flag_counts=_counts(flags),
        errors=errors,
        warnings=warnings,
    )


def update_members(db: Session, group_id: int, user_ids: list[int], manager: User) -> ManagerGroupDetailOut:
    """Replaces the members of a proposed group and recalculates its scores. It stays proposed."""
    group = _get_group(db, group_id, lock=True)
    if group.status != GroupStatus.PROPOSED:
        raise _conflict(f"This group is already {group.status.value}; only proposed groups can be changed.")
    errors, _ = _check_members(db, user_ids, group, lock=True)
    if errors:
        raise _conflict(errors[0])

    result = ms.score_group(ms.load_profiles(db, user_ids), user_ids)
    wanted = set(user_ids)
    for member in list(group.members):
        if member.user_id not in wanted:
            group.members.remove(member)
    current = {member.user_id for member in group.members}
    group.members.extend(RoommateGroupMember(user_id=user_id) for user_id in sorted(wanted - current))
    group.room_score = result.room_score
    group.average_pairs = result.average_pairs
    group.worst_pair = result.worst_pair
    group.compatibility_level = result.compatibility_level
    group.modified_at = datetime.now(UTC)
    group.modified_by_id = manager.id
    db.commit()
    db.expire_all()
    return group_detail(db, group_id)


# --- Approving into a room ---------------------------------------------------------------------


def _place(db: Session, group: RoommateGroup, room_id: int, manager: User) -> None:
    """Checks the room and creates the room assignments. The caller holds a lock on the group."""
    room = db.scalar(select(Room).where(Room.id == room_id).with_for_update())
    if room is None:
        raise _not_found("This room does not exist.")
    if room.room_type != group.room_type:
        raise _conflict(f"Room {room.number} is a {room.room_type.value} room; this group needs a {group.room_type.value} room.")
    member_ids = [member.user_id for member in group.members]
    # Lock the students too, so two approvals cannot place the same student at once.
    db.scalars(select(User.id).where(User.id.in_(member_ids)).with_for_update()).all()
    occupied = db.scalar(select(func.count()).select_from(RoomAssignment).where(RoomAssignment.room_id == room.id)) or 0
    if occupied + len(member_ids) > room.capacity:
        raise _conflict(
            f"Room {room.number} has {room.capacity - occupied} free of {room.capacity} places; the group has {len(member_ids)} students."
        )
    # A partly occupied room keeps one gender: the new students must match the people already living there.
    group_genders = set(db.scalars(select(User.gender).where(User.id.in_(member_ids))).all())
    room_genders = set(
        db.scalars(
            select(User.gender).join(RoomAssignment, RoomAssignment.user_id == User.id).where(RoomAssignment.room_id == room.id)
        ).all()
    )
    if None in group_genders or len(group_genders) > 1 or (room_genders and room_genders != group_genders):
        raise _conflict(f"Room {room.number} would have female and male students, or a student has not said their gender.")
    placed = db.scalar(select(User.full_name).join(RoomAssignment, RoomAssignment.user_id == User.id).where(User.id.in_(member_ids)).limit(1))
    if placed:
        raise _conflict(f"{placed} already lives in a room.")
    group.room_id = room.id
    for user_id in member_ids:
        db.add(RoomAssignment(room_id=room.id, user_id=user_id, group_id=group.id, assigned_by_id=manager.id))


def _commit_placement(db: Session, group: RoommateGroup, manager: User) -> None:
    try:
        db.flush()
        # Phase 5: the approved group gets (or updates) its Roommate Agreement in the same transaction.
        agreement_service.sync_group(db, group, manager)
        db.commit()
    except IntegrityError:
        # The unique room_assignments.user_id caught a student placed twice by a concurrent request.
        db.rollback()
        raise _conflict("A student in this group was just placed in another room. Reload and try again.") from None


def approve_into_room(db: Session, group_id: int, room_id: int, manager: User) -> ManagerGroupDetailOut:
    """The manager's final decision: approve a proposed group and place its students in a room."""
    group = _get_group(db, group_id, lock=True)
    if group.status != GroupStatus.PROPOSED:
        raise _conflict(f"This group is already {group.status.value}.")
    member_ids = [member.user_id for member in group.members]
    other = db.scalar(
        select(RoommateGroupMember.user_id)
        .join(RoommateGroup)
        .where(
            RoommateGroup.status == GroupStatus.APPROVED,
            RoommateGroup.id != group.id,
            RoommateGroupMember.user_id.in_(member_ids),
        )
        .limit(1)
    )
    if other is not None:
        raise _conflict("A student in this group is already in an approved group.")
    _place(db, group, room_id, manager)
    group.status = GroupStatus.APPROVED
    group.decided_at = datetime.now(UTC)
    group.decided_by_id = manager.id
    _commit_placement(db, group, manager)
    db.expire_all()
    return group_detail(db, group_id)


def assign_room(db: Session, group_id: int, room_id: int, manager: User) -> ManagerGroupDetailOut:
    """Gives a room to a group that was approved without one (Phase 3 approvals)."""
    group = _get_group(db, group_id, lock=True)
    if group.status != GroupStatus.APPROVED:
        raise _conflict("Only an approved group can be given a room. Approve the group first.")
    if group.room_id is not None:
        raise _conflict("This group already has a room.")
    _place(db, group, room_id, manager)
    _commit_placement(db, group, manager)
    db.expire_all()
    return group_detail(db, group_id)



# --- Single rooms -------------------------------------------------------------------------------


def _single_student(db: Session, user_id: int, lock: bool = True) -> User:
    query = select(User).where(User.id == user_id, User.role == UserRole.STUDENT)
    user = db.scalar(query.with_for_update() if lock else query)
    if user is None:
        raise _not_found(f"No student with id {user_id}.")
    return user


def single_room_options(db: Session, user_id: int) -> list[RoomOptionOut]:
    """Every room, with whether this single-room student could be placed in it now."""
    user = _single_student(db, user_id, lock=False)
    occupancy = _occupancy(db)
    proposed = _groups(db, (GroupStatus.PROPOSED,))
    options = []
    for room in _all_rooms(db):
        occupied = occupancy.get(room.id, 0)
        reason = None
        if room.room_type != RoomType.SINGLE:
            reason = f"{room.room_type.value.title()} room; {user.full_name} asked for a single room."
        elif occupied >= room.capacity:
            reason = "Someone already lives here."
        options.append(_room_out(room, occupied, proposed, RoomOptionOut, fits=reason is None, reason=reason))
    return sorted(options, key=lambda option: (not option.fits, option.building, option.number))


def assign_single_room(db: Session, user_id: int, room_id: int, manager: User) -> ManagerStudentOut:
    """The manager's decision for a single-room request: places the student alone in a single room."""
    user = _single_student(db, user_id)
    if user.room_preference != RoomType.SINGLE:
        raise _conflict(f"{user.full_name} asked for a shared room: place them with a roommate group.")
    if db.scalar(select(RoomAssignment.id).where(RoomAssignment.user_id == user.id)):
        raise _conflict(f"{user.full_name} already lives in a room.")
    room = db.scalar(select(Room).where(Room.id == room_id).with_for_update())
    if room is None:
        raise _not_found("This room does not exist.")
    if room.room_type != RoomType.SINGLE:
        raise _conflict(f"Room {room.number} is a {room.room_type.value} room, not a single room.")
    occupied = db.scalar(select(func.count()).select_from(RoomAssignment).where(RoomAssignment.room_id == room.id)) or 0
    if occupied >= room.capacity:
        raise _conflict(f"Someone already lives in room {room.number}.")
    db.add(RoomAssignment(room_id=room.id, user_id=user.id, group_id=None, assigned_by_id=manager.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _conflict(f"{user.full_name} was just placed in another room. Reload and try again.") from None
    return next(s for s in list_students(db) if s.id == user.id)


def remove_single_room(db: Session, user_id: int) -> ManagerStudentOut:
    """Takes a single room away again (for example after an approved relocation request)."""
    user = _single_student(db, user_id)
    assignment = db.scalar(select(RoomAssignment).where(RoomAssignment.user_id == user.id))
    if assignment is None:
        raise _conflict(f"{user.full_name} does not live in a room.")
    if assignment.group_id is not None:
        raise _conflict("This student lives in a shared room: change it on the room group page.")
    db.delete(assignment)
    db.commit()
    return next(s for s in list_students(db) if s.id == user.id)


# --- Groups made by hand, passwords, room types ------------------------------------------------

_ROOM_TYPE_BY_SIZE = {2: RoomType.DOUBLE, 3: RoomType.TRIPLE, 4: RoomType.QUAD}


def _take_out_of_proposed_groups(db: Session, user_ids: list[int], manager: User) -> None:
    """The manager's own choice wins over the algorithm's proposal: the chosen students leave their
    proposed groups. A group left with fewer than 2 students is removed; a bigger one is scored again.
    Nothing is saved if the new group is refused (the caller commits only on success)."""
    chosen = set(user_ids)
    group_ids = set(
        db.scalars(
            select(RoommateGroupMember.group_id)
            .join(RoommateGroup)
            .where(RoommateGroupMember.user_id.in_(chosen), RoommateGroup.status == GroupStatus.PROPOSED)
        )
    )
    for group_id in sorted(group_ids):
        group = _get_group(db, group_id, lock=True)
        remaining = [member.user_id for member in group.members if member.user_id not in chosen]
        if len(remaining) < 2:
            db.delete(group)
            continue
        result = ms.score_group(ms.load_profiles(db, remaining), remaining)
        for member in list(group.members):
            if member.user_id in chosen:
                group.members.remove(member)
        group.room_score = result.room_score
        group.average_pairs = result.average_pairs
        group.worst_pair = result.worst_pair
        group.compatibility_level = result.compatibility_level
        group.modified_at = datetime.now(UTC)
        group.modified_by_id = manager.id
    db.flush()


def create_group(db: Session, user_ids: list[int], manager: User) -> ManagerGroupDetailOut:
    """A proposed group chosen by the manager, for special cases: students the matching could not
    place, or a pairing the manager prefers. Chosen students leave their proposed groups first.
    Students in approved groups or rooms are refused."""
    room_type = _ROOM_TYPE_BY_SIZE[len(user_ids)]
    _take_out_of_proposed_groups(db, user_ids, manager)
    errors, _ = _check_members(db, user_ids, None, lock=True)
    if errors:
        db.rollback()
        raise _conflict(errors[0])
    result = ms.score_group(ms.load_profiles(db, user_ids), user_ids)
    run = db.scalar(select(MatchingRun).order_by(MatchingRun.id.desc()).limit(1))
    if run is None:
        run = MatchingRun(started_by_id=manager.id, eligible_count=0)
        db.add(run)
        db.flush()
    group = RoommateGroup(
        run_id=run.id,
        room_type=room_type,
        status=GroupStatus.PROPOSED,
        room_score=result.room_score,
        average_pairs=result.average_pairs,
        worst_pair=result.worst_pair,
        compatibility_level=result.compatibility_level,
        modified_at=datetime.now(UTC),
        modified_by_id=manager.id,
        members=[RoommateGroupMember(user_id=user_id) for user_id in sorted(user_ids)],
    )
    db.add(group)
    db.commit()
    return group_detail(db, group.id)


def delete_student(db: Session, user_id: int) -> None:
    """Removes a wrong or duplicate student account and everything it owns (answers, sign-ins, feedback,
    requests). A proposed group with the student is dropped, so the others can be grouped again.
    Students in an approved group are refused: that decision is undone on the group page first."""
    user = db.scalar(select(User).where(User.id == user_id, User.role == UserRole.STUDENT).with_for_update())
    if user is None:
        raise _not_found(f"No student with id {user_id}.")
    groups = db.scalars(
        select(RoommateGroup)
        .join(RoommateGroupMember, RoommateGroupMember.group_id == RoommateGroup.id)
        .where(RoommateGroupMember.user_id == user.id)
    ).all()
    if any(group.status == GroupStatus.APPROVED for group in groups):
        raise _conflict(
            f"{user.full_name} is in an approved roommate group. Undo that group on its page first, then delete."
        )
    proposed = [group.id for group in groups if group.status == GroupStatus.PROPOSED]
    if proposed:
        db.execute(delete(RoommateGroup).where(RoommateGroup.id.in_(proposed)))
    # The database removes everything else that belongs to the student (ON DELETE CASCADE).
    db.execute(delete(User).where(User.id == user.id))
    db.commit()
    db.expunge_all()


def change_room_type(db: Session, user_id: int, room_type: RoomType) -> ManagerStudentOut:
    """The Housing Office changes a student's room type (students cannot after the questionnaire)."""
    user = db.scalar(select(User).where(User.id == user_id, User.role == UserRole.STUDENT).with_for_update())
    if user is None:
        raise _not_found(f"No student with id {user_id}.")
    if room_groups.in_active_group_or_room(db, user.id):
        raise _conflict(f"{user.full_name} is in a roommate group or a room. Remove them from it first.")
    user.room_preference = room_type
    user.room_preference_updated_at = datetime.now(UTC)
    db.commit()
    return next(s for s in list_students(db) if s.id == user.id)
