"""Portal information: announcements and the yearly accommodation timeline.

The content is kept in code and describes the current pilot. A later stage moves it to the
database so the Housing Office can edit it.
"""

from app.schemas.portal import Announcement, Audience, KeyDate

_ANNOUNCEMENTS: list[Announcement] = [
    Announcement(
        id="pilot-open",
        title="The UniDorm pilot is open",
        body="Register with your KBTU email, choose a room type and, for a shared room, answer the 15-question "
        "habits survey by 20 December 2026, 23:59. It takes about 3 minutes.",
        audience="student",
        period="December 2026",
    ),
    Announcement(
        id="how-rooms-are-decided",
        title="How rooms are decided",
        body="After the deadline (20 December, 23:59), the matching suggests roommates of the same gender and room type. "
        "The Housing Office checks every group and makes the final decision. Come back to see your room.",
        audience="student",
        period="From 21 December 2026",
    ),
    Announcement(
        id="pilot",
        title="Pilot in Jastar City",
        body="UniDorm is a KBTU student project tested with real students. Your answers are used only to find "
        "roommates and are visible only to the Housing Office.",
        audience="all",
        period="December 2026",
    ),
    Announcement(
        id="review-queue",
        title="Check new registrations",
        body="Run the matching when enough students have answered, place students who were left over with "
        "Create group, and give single rooms on the Students page.",
        audience="housing_manager",
        period="This week",
    ),
]

_KEY_DATES: list[KeyDate] = [
    KeyDate(id="register", when="Until 20 Dec 2026, 23:59", title="Register and answer the survey",
            note="Choose a room type; shared rooms need the habits survey."),
    KeyDate(id="matching", when="From 21 Dec 2026", title="Matching and manager review",
            note="Roommates are suggested by the algorithm and approved by the Housing Office."),
    KeyDate(id="move-in", when="After approval", title="Room and agreement",
            note="See your room and roommates, then sign the roommate agreement together."),
    KeyDate(id="feedback-1", when="2 weeks after move-in", title="First feedback survey",
            note="Anonymous, a few short questions on the My room page."),
    KeyDate(id="feedback-2", when="End of semester", title="Second feedback survey",
            note="Helps to improve matching next year."),
]


def list_announcements(audience: Audience | None = None) -> list[Announcement]:
    """Announcements for one audience (plus the ones for everybody), or all of them."""
    if audience is None or audience == "all":
        return list(_ANNOUNCEMENTS)
    return [item for item in _ANNOUNCEMENTS if item.audience in (audience, "all")]


def list_key_dates() -> list[KeyDate]:
    return list(_KEY_DATES)
