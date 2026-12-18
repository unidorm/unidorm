"""Phase 6: feedback surveys and relocation requests.

Students only ever act on their own data (no student id in any path). Housing managers see feedback
as averages and anonymous comments, and decide relocation requests.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import require_manager, require_student
from app.db.session import get_db
from app.models.user import User
from app.schemas.feedback import (
    FeedbackIn,
    ManagerFeedbackRoundOut,
    ManagerRelocationOut,
    RelocationDecisionIn,
    RelocationIn,
    RelocationStatus,
    StudentFeedbackOut,
    StudentRelocationsOut,
)
from app.services import feedback as service

student_router = APIRouter(prefix="/api/student", tags=["feedback and relocation"])


@student_router.get("/feedback", response_model=StudentFeedbackOut)
def my_feedback(user: User = Depends(require_student), db: Session = Depends(get_db)) -> StudentFeedbackOut:
    return service.feedback_for_student(db, user)


@student_router.post("/feedback/{round_key}", response_model=StudentFeedbackOut, status_code=status.HTTP_201_CREATED)
def answer_feedback(
    round_key: str, data: FeedbackIn, user: User = Depends(require_student), db: Session = Depends(get_db)
) -> StudentFeedbackOut:
    return service.submit_feedback(db, user, round_key, data)


@student_router.get("/relocations", response_model=StudentRelocationsOut)
def my_relocations(user: User = Depends(require_student), db: Session = Depends(get_db)) -> StudentRelocationsOut:
    return service.relocations_for_student(db, user)


@student_router.post("/relocations", response_model=StudentRelocationsOut, status_code=status.HTTP_201_CREATED)
def request_relocation(
    data: RelocationIn, user: User = Depends(require_student), db: Session = Depends(get_db)
) -> StudentRelocationsOut:
    return service.create_relocation(db, user, data)


@student_router.post("/relocations/{request_id}/cancel", response_model=StudentRelocationsOut)
def cancel_relocation(
    request_id: int, user: User = Depends(require_student), db: Session = Depends(get_db)
) -> StudentRelocationsOut:
    return service.cancel_relocation(db, user, request_id)


manager_router = APIRouter(
    prefix="/api/manager", tags=["feedback and relocation"], dependencies=[Depends(require_manager)]
)


@manager_router.get("/feedback", response_model=list[ManagerFeedbackRoundOut])
def feedback_results(db: Session = Depends(get_db)) -> list[ManagerFeedbackRoundOut]:
    return service.feedback_for_manager(db)


@manager_router.post("/feedback/{round_key}/open", response_model=list[ManagerFeedbackRoundOut])
def open_round(round_key: str, db: Session = Depends(get_db)) -> list[ManagerFeedbackRoundOut]:
    return service.set_round_open(db, round_key, True)


@manager_router.post("/feedback/{round_key}/close", response_model=list[ManagerFeedbackRoundOut])
def close_round(round_key: str, db: Session = Depends(get_db)) -> list[ManagerFeedbackRoundOut]:
    return service.set_round_open(db, round_key, False)


@manager_router.get("/relocations", response_model=list[ManagerRelocationOut])
def relocations(status: RelocationStatus | None = None, db: Session = Depends(get_db)) -> list[ManagerRelocationOut]:
    return service.relocations_for_manager(db, status)


@manager_router.post("/relocations/{request_id}/decision", response_model=ManagerRelocationOut)
def decide(
    request_id: int,
    data: RelocationDecisionIn,
    manager: User = Depends(require_manager),
    db: Session = Depends(get_db),
) -> ManagerRelocationOut:
    return service.decide_relocation(db, request_id, data, manager)
