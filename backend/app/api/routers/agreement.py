"""Phase 5: Roommate Agreement endpoints.

Students: only the agreement of their own approved roommate group. There is no student id in any
request: the student is always the signed-in user, so nobody can read, edit or sign for someone else.
Housing managers: read the agreements and their signing status; create one for an approved group;
withdraw a group's approval (which cancels its agreement).
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_manager, require_student
from app.db.session import get_db
from app.models.agreement import AgreementStatus
from app.models.user import User
from app.schemas.agreement import (
    AgreementOut,
    AgreementUpdateIn,
    GroupAgreementOut,
    ManagerAgreementOut,
    SignIn,
    SigningStatusOut,
    StudentAgreementOut,
)
from app.services import agreement as service

student_router = APIRouter(prefix="/api/student", tags=["roommate agreement"])


@student_router.get("/agreement", response_model=StudentAgreementOut)
def my_agreement(user: User = Depends(require_student), db: Session = Depends(get_db)) -> StudentAgreementOut:
    """The signed-in student's agreement, or why there is none yet."""
    return service.for_student(db, user)


@student_router.get("/agreement/status", response_model=SigningStatusOut)
def my_signing_status(user: User = Depends(require_student), db: Session = Depends(get_db)) -> SigningStatusOut:
    """Who has signed the current version, and whether everyone has."""
    return service.signing_status_for_student(db, user)


@student_router.put("/agreement", response_model=AgreementOut)
def save_agreement(
    data: AgreementUpdateIn, user: User = Depends(require_student), db: Session = Depends(get_db)
) -> AgreementOut:
    """Saves edited terms. Any change makes a new version, so earlier signatures stop counting."""
    return service.update_for_student(db, user, data)


@student_router.post("/agreement/sign", response_model=AgreementOut)
def sign_agreement(data: SignIn, user: User = Depends(require_student), db: Session = Depends(get_db)) -> AgreementOut:
    """Signs the given (current) version as the signed-in student."""
    return service.sign_for_student(db, user, data)


@student_router.get("/agreements/{agreement_id}", response_model=AgreementOut)
def agreement_detail(
    agreement_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)
) -> AgreementOut:
    """One agreement by id; only for the students of that agreement's approved group."""
    return service.by_id_for_student(db, user, agreement_id)


manager_router = APIRouter(prefix="/api/manager", tags=["roommate agreement"], dependencies=[Depends(require_manager)])


@manager_router.get("/agreements", response_model=list[ManagerAgreementOut])
def agreements(status: AgreementStatus | None = None, db: Session = Depends(get_db)) -> list[ManagerAgreementOut]:
    """Active agreements (or one status, e.g. cancelled) with their signing progress."""
    return service.list_for_manager(db, status)


@manager_router.get("/agreements/{agreement_id}", response_model=AgreementOut)
def manager_agreement(
    agreement_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> AgreementOut:
    return service.detail_for_manager(db, agreement_id, manager)


@manager_router.get("/groups/{group_id}/agreement", response_model=GroupAgreementOut)
def group_agreement(
    group_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> GroupAgreementOut:
    return service.for_group(db, group_id, manager)


@manager_router.post("/groups/{group_id}/agreement", response_model=GroupAgreementOut)
def create_group_agreement(
    group_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> GroupAgreementOut:
    """Creates the agreement of an approved group if it has none (groups approved before Phase 5)."""
    return service.create_for_group(db, group_id, manager)


@manager_router.post("/groups/{group_id}/revoke", response_model=GroupAgreementOut)
def revoke_group(
    group_id: int, manager: User = Depends(require_manager), db: Session = Depends(get_db)
) -> GroupAgreementOut:
    """Withdraws an approval: the students leave the room and the group's agreement is cancelled."""
    return service.revoke_group(db, group_id, manager)
