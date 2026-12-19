from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings

from app.schemas.portal import Announcement, Audience, KeyDate
from app.services import portal as portal_service

router = APIRouter(prefix="/api/portal", tags=["portal"])


@router.get("/announcements", response_model=list[Announcement])
def announcements(audience: Audience | None = None) -> list[Announcement]:
    """Notices for the portal home page. `audience` filters to student or housing_manager."""
    return portal_service.list_announcements(audience)


@router.get("/key-dates", response_model=list[KeyDate])
def key_dates() -> list[KeyDate]:
    """The yearly accommodation timeline."""
    return portal_service.list_key_dates()


class ApplicationsStatus(BaseModel):
    open: bool
    close_at: datetime | None


@router.get("/applications", response_model=ApplicationsStatus)
def applications() -> ApplicationsStatus:
    """Whether registration and the questionnaire are still open (closed after APPLICATIONS_CLOSE_AT)."""
    settings = get_settings()
    return ApplicationsStatus(open=settings.applications_open, close_at=settings.applications_close_at)
