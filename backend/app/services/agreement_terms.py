"""Phase 5: the first version of a Roommate Agreement, proposed from the students' questionnaire answers.

Every proposed term records which answers it came from (`basis`) and how it was made (`origin`):
- "matched":    the students' answers are close (at most one step apart on the a-d scale), so the term
                follows what they both said;
- "compromise": the answers differ, so the term is a neutral middle proposal and `needs_discussion` is set;
- "standard":   a usual dormitory term that the questionnaire does not cover.

None of this means the students agreed to anything: a term only becomes binding when every roommate
signs the same version of the agreement. The compatibility scores come from the Phase 3 algorithm
(app/services/matching_service.py); nothing is recalculated here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.services import matching_service as ms

# The six sections of every agreement, in order. Students cannot add, remove or rename sections.
SECTIONS: list[tuple[str, str, str | None]] = [
    # (id, title, questionnaire category used for the compatibility note)
    ("sleep", "Sleep Schedule", "sleep"),
    ("cleanliness", "Cleanliness and Responsibilities", "cleanliness"),
    ("noise", "Noise and Study Environment", "noise"),
    ("visitors", "Visitors", "visitors"),
    ("shared_space", "Shared Space and Personal Boundaries", None),
    ("conflicts", "Conflict Resolution", None),
]
SECTION_IDS = [section_id for section_id, _, _ in SECTIONS]

# Quiet hours start at the earliest usual bedtime and end at the latest usual wake-up time (Q1 / Q2 steps).
QUIET_START = {1: "22:00", 2: "23:00", 3: "00:00", 4: "01:00"}
QUIET_END = {1: "07:00", 2: "08:00", 3: "09:00", 4: "10:00"}
CLEANING = {1: "every day", 2: "several times a week", 3: "once a week", 4: "at least once every two weeks"}
STUDY_QUIET = {
    1: "completely silent",
    2: "mostly quiet (quiet talking only)",
    3: "calm (some background noise is fine)",
    4: "calm (no special restrictions beyond quiet hours)",
}


@dataclass
class _Group:
    """Answers and names of the students the agreement is for."""

    member_ids: list[int]
    names: dict[int, str]
    profiles: dict[int, ms.Answers]
    questions: dict[str, ms.QuestionInfo]

    def steps(self, code: str) -> list[int] | None:
        """Every student's answer step for a question, or None when any student did not answer it."""
        out = []
        for member in self.member_ids:
            answer = self.profiles.get(member, {}).get(code)
            if not answer:
                return None
            out.append(answer[0])
        return out

    def basis(self, *codes: str) -> list[dict[str, Any]]:
        rows = []
        for code in codes:
            question = self.questions.get(code)
            if question is None:
                continue
            answers = []
            for member in self.member_ids:
                steps = self.profiles.get(member, {}).get(code, ())
                label = ", ".join(question.options.get(step, "?") for step in steps) or "not answered"
                answers.append(f"{self.names.get(member, 'Student')}: {label}")
            rows.append({"code": code, "question": question.text, "answers": answers})
        return rows

    def first_names(self) -> list[str]:
        return sorted(self.names.get(member, "Student").split()[0] for member in self.member_ids)


def _inline(label: str) -> str:
    """An answer label inside a sentence: "Before 10 PM" -> "before 10 PM" (keeps "10 PM–12 AM")."""
    return label[0].lower() + label[1:] if len(label) > 1 and label[1].islower() else label


def _close(steps: list[int] | None) -> bool:
    return steps is not None and max(steps) - min(steps) <= 1


def _term(
    term_id: str,
    label: str,
    text: str,
    origin: str,
    basis: list[dict[str, Any]] | None = None,
    needs_discussion: bool | None = None,
) -> dict[str, Any]:
    return {
        "id": term_id,
        "label": label,
        "text": text,
        "origin": origin,
        "needs_discussion": origin == "compromise" if needs_discussion is None else needs_discussion,
        "basis": basis or [],
        "custom": False,
        "edited_by": None,
        "edited_at": None,
    }


def _missing(term_id: str, label: str, text: str, basis: list[dict[str, Any]]) -> dict[str, Any]:
    """A neutral term when an answer is missing: never pretend the students said something."""
    return _term(term_id, label, text + " (Not every roommate answered this question, so please agree on it together.)",
                 "compromise", basis, needs_discussion=True)


# --- Sections ---------------------------------------------------------------------------------


def _sleep(g: _Group) -> list[dict[str, Any]]:
    bed, wake, light = g.steps("Q1"), g.steps("Q2"), g.steps("Q3")
    terms = []
    basis = g.basis("Q1", "Q2")
    label = "Sleeping and waking times"
    if bed is None or wake is None:
        terms.append(_missing("sleep.times", label, "Each roommate tells the others their usual bedtime and wake-up time.", basis))
    elif _close(bed) and _close(wake):
        bed_q, wake_q = g.questions["Q1"], g.questions["Q2"]
        bed_labels = " or ".join(_inline(bed_q.options[step]) for step in sorted(set(bed)))
        wake_labels = " or ".join(_inline(wake_q.options[step]) for step in sorted(set(wake)))
        terms.append(_term("sleep.times", label,
                           f"Our usual bedtime is {bed_labels} and our usual wake-up time is {wake_labels}. "
                           "We keep to similar routines on weekdays.", "matched", basis))
    else:
        terms.append(_term("sleep.times", label,
                           "Our sleep schedules differ. Whoever goes to bed later gets ready quietly with the main light "
                           "off; whoever gets up earlier gets ready quietly and leaves the main light off until the end "
                           "of quiet hours.", "compromise", basis))

    label = "Quiet hours"
    if bed is None or wake is None:
        terms.append(_missing("sleep.quiet_hours", label,
                              "Quiet hours are from 23:00 to 08:00: no speakers, no calls and no main light in the room.", basis))
    else:
        start, end = QUIET_START[min(bed)], QUIET_END[max(wake)]
        origin = "matched" if _close(bed) and _close(wake) else "compromise"
        text = (f"Quiet hours are from {start} to {end} every night: no speakers, no phone or video calls and no "
                "main light in the room.")
        if origin == "compromise":
            text += " These times follow the earliest bedtime and the latest wake-up time in the room."
        terms.append(_term("sleep.quiet_hours", label, text, origin, basis))

    label = "Light and movement at night"
    light_basis = g.basis("Q3")
    if light is None:
        terms.append(_missing("sleep.light", label,
                              "When a roommate is asleep, only a desk lamp or phone light is used.", light_basis))
    elif min(light) <= 2:
        terms.append(_term("sleep.light", label,
                           "At least one of us is sensitive to light or movement while sleeping. When a roommate is "
                           "asleep, only a desk lamp or phone light is used, screens face away from the bed, and "
                           "doors and drawers are closed quietly.", "matched", light_basis))
    else:
        terms.append(_term("sleep.light", label,
                           "When a roommate is asleep, a desk lamp is used instead of the main light.", "matched", light_basis))

    late_text = ("Late-night calls, gaming, cooking and visitors are not in the room during quiet hours; we use the "
                 "common room or study room instead.")
    if bed is not None and max(bed) - min(bed) >= 2:
        terms.append(_term("sleep.late_night", "Late-night activities",
                           late_text + " Whoever stays up late keeps to headphones and a desk lamp.", "compromise", basis))
    else:
        terms.append(_term("sleep.late_night", "Late-night activities", late_text, "standard"))
    return terms


def _cleanliness(g: _Group) -> list[dict[str, Any]]:
    freq, items, importance = g.steps("Q8"), g.steps("Q9"), g.steps("Q7")
    terms = []
    label = "Shared cleaning schedule"
    basis = g.basis("Q7", "Q8")
    if freq is None:
        terms.append(_missing("cleanliness.schedule", label, "Shared areas are cleaned at least once a week.", basis))
    elif _close(freq):
        terms.append(_term("cleanliness.schedule", label,
                           f"Shared areas (floor, table, shared shelves, bin) are cleaned {CLEANING[min(freq)]}.",
                           "matched", basis))
    else:
        middle = (min(freq) + max(freq)) // 2
        terms.append(_term("cleanliness.schedule", label,
                           f"Shared areas (floor, table, shared shelves, bin) are cleaned {CLEANING[middle]}. Our "
                           "preferences differ, so we check after the first month whether this works for everyone.",
                           "compromise", basis))

    order = ", ".join(g.first_names())
    terms.append(_term("cleanliness.responsibilities", "Cleaning responsibilities",
                       f"Cleaning duties rotate every week between all roommates, in this order: {order}. Each person "
                       "cleans up after themselves straight away (dishes, spills, rubbish).", "standard"))
    terms.append(_term("cleanliness.maintenance", "Room maintenance",
                       "The bin is taken out when full and at least twice a week. Broken furniture, leaks or other "
                       "damage are reported to the Housing Office within two days.", "standard"))

    label = "Personal and shared belongings"
    basis = g.basis("Q9")
    if items is None:
        terms.append(_missing("cleanliness.belongings", label,
                              "Personal items are kept in each person's own area; shared surfaces are kept clear.", basis))
    else:
        strict = min(items) <= 2 or (importance is not None and min(importance) == 1)
        text = ("Personal items are kept in each person's own wardrobe, shelf or desk; the floor and shared surfaces "
                "are kept clear." if strict else
                "Some personal items may be left out, but the floor and shared surfaces are cleared before each "
                "cleaning day.")
        terms.append(_term("cleanliness.belongings", label, text, "matched" if _close(items) else "compromise", basis))
    return terms


def _noise(g: _Group) -> list[dict[str, Any]]:
    quiet, music, study_freq, study_env = g.steps("Q4"), g.steps("Q5"), g.steps("Q13"), g.steps("Q14")
    terms = []
    label = "Acceptable noise level"
    basis = g.basis("Q4", "Q6")
    levels = {
        1: "The room is kept quiet whenever a roommate is in it; conversations and calls happen quietly or outside.",
        2: "The room is mostly quiet; quiet conversation is fine, loud calls happen outside.",
        3: "Some background noise during the day is fine, as long as nobody is studying or resting.",
        4: "Normal daytime noise is fine; quiet hours still apply.",
    }
    if quiet is None:
        terms.append(_missing("noise.level", label, levels[2], basis))
    elif _close(quiet):
        terms.append(_term("noise.level", label, levels[min(quiet)], "matched", basis))
    else:
        terms.append(_term("noise.level", label,
                           levels[min(quiet)] + " We follow the quieter preference and anyone can ask for less noise.",
                           "compromise", basis))

    label = "Use of headphones"
    basis = g.basis("Q4", "Q5")
    if music is None or quiet is None:
        terms.append(_missing("noise.headphones", label,
                              "Music and videos are played with headphones when a roommate is in the room.", basis))
    elif max(music) >= 3 and min(quiet) <= 2:
        terms.append(_term("noise.headphones", label,
                           "Music and videos are played with headphones when a roommate is in the room. Speakers are "
                           "used only when the room is empty or every roommate agrees at that moment.", "compromise", basis))
    else:
        terms.append(_term("noise.headphones", label,
                           "Music and videos are played with headphones when a roommate is in the room.", "matched", basis))

    label = "Study hours"
    basis = g.basis("Q13", "Q14")
    if study_freq is None or study_env is None:
        terms.append(_missing("noise.study_hours", label,
                              "Study hours are Sunday to Thursday, 19:00 to 22:00; the room is kept quiet then.", basis))
    elif min(study_freq) <= 2:
        origin = "matched" if _close(study_env) else "compromise"
        terms.append(_term("noise.study_hours", label,
                           f"Study hours are Sunday to Thursday, 19:00 to 22:00. During study hours the room is "
                           f"{STUDY_QUIET[min(study_env)]}.", origin, basis))
    else:
        terms.append(_term("noise.study_hours", label,
                           "We rarely study in the room. When someone does, the others keep the noise down or "
                           "take calls outside.", "matched" if _close(study_env) else "compromise", basis))

    terms.append(_term("noise.quiet_periods", "Quiet periods",
                       "During exam weeks quiet hours start at 21:00, and any roommate can ask for extra quiet time "
                       "to study or rest.", "standard"))
    return terms


def _visitors(g: _Group) -> list[dict[str, Any]]:
    often, notice, comfort = g.steps("Q10"), g.steps("Q11"), g.steps("Q12")
    terms = []
    label = "Advance notification"
    basis = g.basis("Q11")
    notices = {
        1: "Before inviting a visitor, ask every roommate first and wait for a yes.",
        2: "Tell every roommate in advance (at least a few hours before) when a visitor is coming.",
        3: "Send a short message to every roommate before a visitor arrives.",
        4: "Tell roommates when a visitor is coming; a quick message is enough.",
    }
    if notice is None:
        terms.append(_missing("visitors.notice", label, notices[2], basis))
    else:
        terms.append(_term("visitors.notice", label, notices[min(notice)], "matched" if _close(notice) else "compromise", basis))

    label = "Rules for inviting guests"
    basis = g.basis("Q10", "Q12")
    if often is None or comfort is None:
        terms.append(_missing("visitors.rules", label,
                              "Daytime visitors are welcome a few times a week for a few hours.", basis))
    elif max(often) >= 3 and min(comfort) <= 2:
        terms.append(_term("visitors.rules", label,
                           "Daytime visitors come at most two or three times a week, stay no longer than two hours, "
                           "and only when no roommate objects at that time.", "compromise", basis))
    elif min(comfort) <= 2:
        terms.append(_term("visitors.rules", label,
                           "Visitors are rare and short; we meet friends mostly outside the room.", "matched", basis))
    else:
        terms.append(_term("visitors.rules", label,
                           "Daytime visitors are welcome, as long as roommates were told and nobody is studying or "
                           "resting.", "matched", basis))

    terms.append(_term("visitors.restrictions", "Visitor restrictions",
                       "Visitors follow the KBTU dormitory rules: visiting hours, registration at the entrance and no "
                       "overnight guests unless the dormitory rules allow it.", "standard"))
    terms.append(_term("visitors.privacy", "Respect for the roommate's privacy",
                       "Visitors do not use a roommate's bed, desk or belongings. A roommate who needs to rest or "
                       "study can ask visitors to move to the common area.", "standard"))
    return terms


def _shared_space(g: _Group) -> list[dict[str, Any]]:
    return [
        _term("shared_space.furniture", "Shared furniture and facilities",
              "Each person has their own bed, desk, wardrobe and shelf. Shared furniture and facilities (table, "
              "fridge, mirror, sockets) are used fairly by everyone.", "standard"),
        _term("shared_space.belongings", "Personal belongings",
              "Personal things (food, clothes, devices, toiletries) are not used without asking first. Things bought "
              "together are shared and the cost is split fairly.", "standard"),
        _term("shared_space.privacy", "Privacy",
              "Each person's bed and desk area is their personal space. We do not open each other's wardrobes, read "
              "each other's messages or take photos of each other without consent.", "standard"),
        _term("shared_space.respect", "Mutual respect",
              "We treat each other with respect, whatever our background, religion or habits, and keep the room safe "
              "and welcoming for everyone.", "standard"),
    ]


def _conflicts(g: _Group, low_categories: list[str]) -> list[dict[str, Any]]:
    terms = [
        _term("conflicts.communication", "How we raise problems",
              "Problems are raised early, calmly and directly with the roommate concerned (in person, or by message "
              "if that is easier), not through other people or social media.", "standard"),
        _term("conflicts.resolution", "How we resolve disagreements",
              "When someone raises a problem, we talk about it within 48 hours and look for a solution that works for "
              "everyone. If a rule in this agreement stops working, we change it together and sign the new version.",
              "standard"),
        _term("conflicts.housing_manager", "When to contact the Housing Manager",
              "We contact the Housing Manager if a problem is not solved after two conversations, if anyone feels "
              "unsafe, or if dormitory rules are broken.", "standard"),
    ]
    if low_categories:
        terms.append(_term("conflicts.check_in", "First-month check-in",
                           f"Our questionnaire answers differ most in: {', '.join(low_categories)}. We have a short "
                           "check-in after the first month to see whether these terms work for everyone.", "standard"))
    return terms


# --- The whole agreement ----------------------------------------------------------------------


def build_content(
    member_ids: list[int],
    names: dict[int, str],
    profiles: dict[int, ms.Answers],
    questions: list[ms.QuestionInfo],
    category_titles: dict[str, str],
) -> dict[str, Any]:
    """The first version of the agreement content for these students."""
    g = _Group(sorted(member_ids), names, profiles, {q.code: q for q in questions})
    for member in g.member_ids:
        profiles.setdefault(member, {})
    result = ms.score_group(profiles, g.member_ids)

    category_scores: dict[str, tuple[int, str]] = {}
    for category in ms.CATEGORY_WEIGHTS:
        score, _, _ = ms.room_score([pair.category_scores()[category] for pair in result.pairs])
        category_scores[category] = (score, ms.compatibility_level(score))
    low = [category_titles.get(c, c.title()).lower() for c, (_, lvl) in category_scores.items() if lvl == "Low"]

    builders = {
        "sleep": _sleep,
        "cleanliness": _cleanliness,
        "noise": _noise,
        "visitors": _visitors,
        "shared_space": _shared_space,
        "conflicts": lambda group: _conflicts(group, low),
    }
    sections = []
    for section_id, title, category in SECTIONS:
        section: dict[str, Any] = {"id": section_id, "title": title, "note": None,
                                   "compatibility_score": None, "compatibility_level": None,
                                   "terms": builders[section_id](g)}
        if category:
            score, lvl = category_scores[category]
            section["compatibility_score"], section["compatibility_level"] = score, lvl
            if lvl == "Low":
                section["note"] = ("Your answers differ a lot in this area. The proposed terms are a neutral middle "
                                   "ground: read them carefully and change them together.")
            elif lvl == "Medium":
                section["note"] = "Your answers are partly similar. Check the terms marked 'Discuss together'."
            else:
                section["note"] = "Your answers are similar in this area, so the proposed terms follow them."
        sections.append(section)
    return {"sections": sections}
