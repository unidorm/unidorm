"""Phase 4: Housing Manager Portal endpoints. Every endpoint needs a signed-in housing manager.

Scores come from the Phase 3 matching algorithm; these endpoints never approve anything on their
own. A group is only approved, and its students only placed in a room, by an explicit POST from a manager.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_manager
from app.db.session import get_db
from app.models.matching import GroupStatus
from app.models.user import RoomType, User
from app.schemas.manager import (
    ApproveIn,
    DashboardStatsOut,
    GroupRedFlagOut,
    ManagerGroupDetailOut,
    ManagerGroupOut,
    ManagerStudentOut,
    MembersIn,
    PreviewIn,
    PreviewOut,
    RoomDetailOut,
    RoomIn,
    RoomOptionOut,
    RoomOut,
    Severity,
    SingleRoomIn,
    RoomTypeIn,
    TemporaryPasswordOut,
    StudentStatus,
)
from app.services import manager as service

router = APIRouter(prefix="/api/manager", tags=["housing manager"], dependencies=[Depends(require_manager)])


@router.get("/dashboard", response_model=DashboardStatsOut)
def dashboard(db: Session = Depends(get_db)) -> DashboardStatsOut:
    return service.dashboard(db)


@router.get("/rooms", response_model=list[RoomOut])
def rooms(db: Session = Depends(get_db)) -> list[RoomOut]:
    return service.list_rooms(db)


@router.post("/rooms", response_model=RoomOut, status_code=201)
def create_room(data: RoomIn, db: Session = Depends(get_db)) -> RoomOut:
    return service.create_room(db, data)


@router.get("/rooms/{room_id}", response_model=RoomDetailOut)
def room_detail(room_id: int, db: Session = Depends(get_db)) -> RoomDetailOut:
    return service.room_detail(db, room_id)


@router.get("/students", response_model=list[ManagerStudentOut])
def students(
    q: str | None = Query(default=None, max_length=100, description="Name or email contains"),
    status: StudentStatus | None = None,
    room_id: int | None = None,
    room_type: RoomType | None = None,
    db: Session = Depends(get_db),
) -> list[ManagerStudentOut]:
    return service.list_students(db, q, status, room_id, room_type)


@router.get("/groups", response_model=list[ManagerGroupOut])
def groups(status: GroupStatus | None = None, db: Session = Depends(get_db)) -> list[ManagerGroupOut]:
    """Proposed and approved groups (or only one status), with category scores and red flag counts."""
    return service.list_groups(db, status)


@router.get("/red-flags", response_model=list[GroupRedFlagOut])
def red_flags(
    status: GroupStatus | None = None, severity: Severity | None = None, db: Session = Depends(get_db)
) -> list[GroupRedFlagOut]:
    """Potential conflicts in active groups, from the matching rules and the students' answers."""
    return service.list_red_flags(db, status, severity)


@router.get("/groups/{group_id}", response_model=ManagerGroupDetailOut)
def group_detail(group_id: int, db: Session = Depends(get_db)) -> ManagerGroupDetailOut:
    return service.group_detail(db, group_id)


@router.get("/groups/{group_id}/room-options", response_model=list[RoomOptionOut])
def room_options(group_id: int, db: Session = Depends(get_db)) -> list[RoomOptionOut]:
    return service.room_options(db, group_id)


@router.post("/groups/preview", response_model=PreviewOut)
def preview(data: PreviewIn, db: Session = Depends(get_db)) -> PreviewOut:
    """Scores a possible group composition. Saves nothing."""
    return service.preview(db, data.user_ids, data.group_id)


@router.put("/groups/{group_id}/members", response_model=ManagerGroupDetailOut)
def update_members(
    group_id: int, data: MembersIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> ManagerGroupDetailOut:
    """Changes who is in a proposed group. The group stays proposed until a manager approves it."""
    return service.update_members(db, group_id, data.user_ids, manager)


@router.post("/groups/{group_id}/approve", response_model=ManagerGroupDetailOut)
def approve(
    group_id: int, data: ApproveIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> ManagerGroupDetailOut:
    """Approves a proposed group and places its students in the chosen room (one transaction)."""
    return service.approve_into_room(db, group_id, data.room_id, manager)


@router.post("/groups/{group_id}/assign-room", response_model=ManagerGroupDetailOut)
def assign_room(
    group_id: int, data: ApproveIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> ManagerGroupDetailOut:
    """Places an already approved group (approved without a room) in a room."""
    return service.assign_room(db, group_id, data.room_id, manager)


@router.get("/students/{user_id}/single-room-options", response_model=list[RoomOptionOut])
def single_room_options(user_id: int, db: Session = Depends(get_db)) -> list[RoomOptionOut]:
    """Rooms for a student who asked for a single room; only free single rooms fit."""
    return service.single_room_options(db, user_id)


@router.post("/students/{user_id}/single-room", response_model=ManagerStudentOut)
def assign_single_room(
    user_id: int, data: SingleRoomIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> ManagerStudentOut:
    """Places a single-room student alone in a free single room. Only an explicit manager action does this."""
    return service.assign_single_room(db, user_id, data.room_id, manager)


@router.delete("/students/{user_id}/single-room", response_model=ManagerStudentOut)
def remove_single_room(user_id: int, db: Session = Depends(get_db)) -> ManagerStudentOut:
    return service.remove_single_room(db, user_id)


@router.post("/groups", response_model=ManagerGroupDetailOut, status_code=201)
def create_group(data: MembersIn, manager: User = Depends(require_manager), db: Session = Depends(get_db)) -> ManagerGroupDetailOut:
    """A proposed group of 2-4 students chosen by the manager (for students the matching left over)."""
    return service.create_group(db, data.user_ids, manager)


@router.post("/students/{user_id}/reset-password", response_model=TemporaryPasswordOut)
def reset_password(user_id: int, db: Session = Depends(get_db)) -> TemporaryPasswordOut:
    """A temporary password for a student who forgot theirs; shown once, the student changes it after signing in."""
    return service.reset_password(db, user_id)


@router.put("/students/{user_id}/room-type", response_model=ManagerStudentOut)
def change_room_type(user_id: int, data: RoomTypeIn, db: Session = Depends(get_db)) -> ManagerStudentOut:
    return service.change_room_type(db, user_id, data.room_type)
