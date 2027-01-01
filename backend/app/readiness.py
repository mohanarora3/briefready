"""The readiness score: a rubric a reader can add up, not a black box.

Five lines, fixed weights, 100 points:

======  ===========================  ===========================================================
points  line                          what it measures
======  ===========================  ===========================================================
35      Decisions settled             the share of the eleven decisions a brief needs that the message answers
20      Requirements confirmed        the share of proposed claims that survived the quote gate
25      Critical questions answered   how many of the questions that block a start are answered
12      Important questions answered  questions that change what gets built or how much work it is
8       Optional questions answered   worth asking, but the first version can ship without them
======  ===========================  ===========================================================

The score is a completeness indicator: it says how much of the brief is settled
and checkable. It is never a prediction that the project will go well, and the
interface says so next to the number.

"What to resolve to raise it" is not a guess either. Each open question is scored
again as if it had been answered, and the difference is the points it is worth.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .priority import PRIORITY_ORDER
from .schema import NextStep, ReadinessReport, RubricLine

WEIGHTS = {"decisions": 35, "confirmed": 20, "critical": 25, "important": 12, "optional": 8}

DISCLAIMER = (
    "A completeness indicator, not a prediction of success. It measures how much of "
    "the brief is settled and can be checked, and nothing about whether the project "
    "will go well."
)

BANDS = ((70, "ready to build"), (40, "partly ready"), (0, "not ready to build"))

TIERS = (
    ("critical", "Critical questions answered",
     "Answer the critical questions: development cannot start safely without them."),
    ("important", "Important questions answered",
     "Answer the important questions: they change what gets built."),
    ("optional", "Optional questions answered",
     "Answer the optional questions when there is time; they are not blocking."),
)


@dataclass(frozen=True)
class OpenQuestion:
    """One question, as the scorer sees it."""

    id: str
    priority: str
    source: str  # "gap" | "vague" | "gate"
    resolved: bool = False


@dataclass(frozen=True)
class ScoreInput:
    decisions_total: int
    decisions_settled: int
    confirmed: int
    gate_open: int
    questions: tuple[OpenQuestion, ...]

    def tier(self, priority: str) -> tuple[int, int]:
        """(total, open) for one priority."""
        in_tier = [question for question in self.questions if question.priority == priority]
        return len(in_tier), sum(1 for question in in_tier if not question.resolved)


def _band(score: int) -> str:
    for floor, label in BANDS:
        if score >= floor:
            return label
    return BANDS[-1][1]


def evaluate(state: ScoreInput) -> tuple[int, list[RubricLine]]:
    """The score and the five rubric lines, in the order the interface shows them."""
    lines: list[RubricLine] = []

    decisions_share = (
        1.0
        if state.decisions_total <= 0
        else max(0.0, min(1.0, state.decisions_settled / state.decisions_total))
    )
    lines.append(
        RubricLine(
            key="decisions",
            label="Decisions settled",
            weight=WEIGHTS["decisions"],
            earned=round(WEIGHTS["decisions"] * decisions_share, 1),
            detail=(
                f"{state.decisions_settled} of {state.decisions_total} decisions a brief needs "
                "are answered in the message."
            ),
            fix="Answer the open decisions in the question list.",
        )
    )

    claims_total = state.confirmed + state.gate_open
    confirmed_share = 0.0 if claims_total == 0 else state.confirmed / claims_total
    lines.append(
        RubricLine(
            key="confirmed",
            label="Requirements confirmed",
            weight=WEIGHTS["confirmed"],
            earned=round(WEIGHTS["confirmed"] * confirmed_share, 1),
            detail=(
                f"{state.confirmed} requirements are confirmed by a quote; "
                f"{state.gate_open} proposed "
                f"{'claim is' if state.gate_open == 1 else 'claims are'} still unproven."
            ),
            fix="Confirm or drop the claims the quote gate refused.",
        )
    )

    for priority, label, fix in TIERS:
        total, open_count = state.tier(priority)
        share = 1.0 if total == 0 else (total - open_count) / total
        lines.append(
            RubricLine(
                key=priority,
                label=label,
                weight=WEIGHTS[priority],
                earned=round(WEIGHTS[priority] * share, 1),
                detail=(
                    "No questions at this level."
                    if total == 0
                    else f"{total - open_count} of {total} answered."
                ),
                fix=fix,
            )
        )

    score = int(round(sum(line.earned for line in lines)))
    return max(0, min(100, score)), lines


def _resolve(state: ScoreInput, question: OpenQuestion) -> ScoreInput:
    """The state after one question is answered.

    A gap that gets answered also settles its decision; a refused claim that
    turns out to be real becomes a confirmed requirement and stops counting
    against the quote gate.
    """
    questions = tuple(
        replace(item, resolved=True) if item.id == question.id else item
        for item in state.questions
    )
    settled = state.decisions_settled
    confirmed = state.confirmed
    gate_open = state.gate_open
    if question.source == "gap":
        settled = min(state.decisions_total, settled + 1)
    elif question.source == "gate":
        confirmed += 1
        gate_open = max(0, gate_open - 1)
    return replace(
        state,
        questions=questions,
        decisions_settled=settled,
        confirmed=confirmed,
        gate_open=gate_open,
    )


def readiness(
    state: ScoreInput,
    questions: list[tuple[str, str, str]],
    top: int = 5,
) -> ReadinessReport:
    """The report the interface shows.

    ``questions`` is ``(id, priority, text)`` for every question still open, in
    the order they should be asked. The points each one is worth come from
    scoring the review again with that question answered.
    """
    score, lines = evaluate(state)
    by_id = {question.id: question for question in state.questions}

    steps: list[NextStep] = []
    for question_id, priority, text in questions:
        question = by_id.get(question_id)
        if question is None or question.resolved:
            continue
        after, _ = evaluate(_resolve(state, question))
        steps.append(
            NextStep(
                question_id=question_id,
                action=text,
                priority=priority,
                gain=max(0, after - score),
            )
        )

    steps.sort(key=lambda step: (-step.gain, PRIORITY_ORDER.get(step.priority, 1)))
    return ReadinessReport(
        score=score,
        band=_band(score),
        rubric=lines,
        next_steps=steps[:top],
        disclaimer=DISCLAIMER,
    )
