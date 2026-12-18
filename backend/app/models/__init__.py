# Import every model here so that Base.metadata knows about all tables.
from app.models.agreement import (
    AgreementParticipant,
    AgreementSignature,
    AgreementStatus,
    AgreementVersion,
    RoommateAgreement,
)
from app.models.auth_session import AuthSession
from app.models.matching import GroupStatus, MatchingRun, RoommateGroup, RoommateGroupMember
from app.models.feedback import FeedbackResponse, FeedbackRound
from app.models.relocation import RelocationRequest
from app.models.room import Room, RoomAssignment
from app.models.survey import (
    AnswerType,
    ResponseStatus,
    SurveyAnswer,
    SurveyCategory,
    SurveyOption,
    SurveyQuestion,
    SurveyResponse,
)
from app.models.user import RoomType, User, UserRole

__all__ = [
    "AgreementParticipant",
    "AgreementSignature",
    "AgreementStatus",
    "AgreementVersion",
    "RoommateAgreement",
    "AnswerType",
    "AuthSession",
    "FeedbackResponse",
    "FeedbackRound",
    "GroupStatus",
    "MatchingRun",
    "RoommateGroup",
    "RoommateGroupMember",
    "RelocationRequest",
    "ResponseStatus",
    "Room",
    "RoomAssignment",
    "RoomType",
    "SurveyAnswer",
    "SurveyCategory",
    "SurveyOption",
    "SurveyQuestion",
    "SurveyResponse",
    "User",
    "UserRole",
]
