"""Phase 4: potential roommate conflicts ("red flags") for the housing manager.

Nothing is scored here. Every red flag is one rule of the Phase 3 matching algorithm
(app/services/matching_service.RULES) that scored low for a pair, explained with the two
students' real questionnaire answers to the questions that rule uses.

    rule score < 30        -> high severity   (e.g. opposite ends of the a-d scale)
    rule score 30 - 59     -> medium severity (e.g. two steps apart, or a partial clash)
    unanswered question    -> medium severity (the rule could not be checked)
Rule scores of 60 or more are not a conflict and produce no flag.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services import matching_service as ms

HIGH_BELOW = 30
FLAG_BELOW = 60

# What a low score on each rule means, in words a housing manager can act on.
CONFLICT_TITLES: dict[str, str] = {
    "bedtime": "Different bedtimes",
    "wake_up": "Different wake-up times",
    "light_sleeper": "Light sleeper with a different sleep schedule",
    "quiet_preference": "Different expectations of how quiet the room should be",
    "speakers": "Needs quiet, but a roommate plays music on speakers",
    "daytime_noise": "Different comfort with daytime noise",
    "importance": "Different cleanliness standards",
    "frequency": "Different cleaning frequency",
    "items_around": "Bothered by items left around, but a roommate is relaxed about tidiness",
    "visit_frequency": "Frequent visitors, but a roommate is uncomfortable with visitors",
    "notice": "Different expectations of notice before visitors",
    "comfort": "Different comfort with daytime visitors",
    "environment": "Different study environments",
    "schedule": "Different study habits in the room",
    "study_vs_speakers": "Studies in silence, but a roommate plays music on speakers",
}


@dataclass(frozen=True)
class Evidence:
    code: str
    question: str
    answer_1: str | None
    answer_2: str | None


@dataclass(frozen=True)
class RedFlag:
    student_ids: tuple[int, int]
    category: str
    rule: str
    title: str
    severity: str  # "high" | "medium"
    rule_score: int
    missing: bool
    evidence: tuple[Evidence, ...]


def _answer(question: ms.QuestionInfo, answers: ms.Answers) -> str | None:
    steps = answers.get(question.code, ())
    return ", ".join(question.options.get(step, "?") for step in steps) or None


def flags_for_pair(
    pair: ms.PairResult, profiles: dict[int, ms.Answers], questions: dict[str, ms.QuestionInfo]
) -> list[RedFlag]:
    """Red flags of one scored pair, worst first."""
    a, b = pair.student_ids
    flags: list[RedFlag] = []
    for category in pair.categories:
        rules = {rule.key: rule for rule in ms.RULES[category.category]}
        for scored in category.rules:
            if not scored.missing and scored.score >= FLAG_BELOW:
                continue
            codes = sorted(rules[scored.key].codes, key=lambda code: int(code[1:]))
            evidence = tuple(
                Evidence(
                    code,
                    questions[code].text if code in questions else code,
                    _answer(questions[code], profiles.get(a, {})) if code in questions else None,
                    _answer(questions[code], profiles.get(b, {})) if code in questions else None,
                )
                for code in codes
            )
            severity = "medium" if scored.missing else ("high" if scored.score < HIGH_BELOW else "medium")
            title = "Unanswered questions: this rule could not be checked" if scored.missing else CONFLICT_TITLES.get(
                scored.key, scored.label
            )
            flags.append(RedFlag((a, b), category.category, scored.key, title, severity, scored.score, scored.missing, evidence))
    return sorted(flags, key=lambda flag: (flag.severity != "high", flag.rule_score))


def flags_for_group(
    group: ms.GroupResult, profiles: dict[int, ms.Answers], questions: list[ms.QuestionInfo]
) -> list[RedFlag]:
    """Red flags of every pair in a scored room group, worst first."""
    by_code = {question.code: question for question in questions}
    flags = [flag for pair in group.pairs for flag in flags_for_pair(pair, profiles, by_code)]
    return sorted(flags, key=lambda flag: (flag.severity != "high", flag.rule_score, flag.student_ids))
