"""The review pipeline, in one place.

Paste text in, get a review out:

1. the extractor proposes claims, each with the quote it says it came from
   (a model when a key is configured, deterministic Python otherwise);
2. the quote gate in verify.py decides which claims are confirmed - it is the
   only thing that can confirm anything;
3. wording that cannot be tested, and decisions the message never mentions, are
   collected as open questions;
4. every question gets a priority and a line saying why it matters;
5. the readiness score, the acceptance criteria and the trace are built from
   what survived.

The gate is not part of this file and was not changed: same rules, same
answers. Everything added here reads its output.
"""

from __future__ import annotations

import re
import time

from .criteria import PROPOSED_LABEL, acceptance_criteria
from .categories import CATEGORY_NOTE, category_question, detect_category
from .contradictions import deterministic_contradictions
from .extract_stub import (
    DECISION_CHECKLIST,
    candidates as stub_candidates,
    missing_decisions,
    vague_points_detailed,
)
from .locate import span_or_none
from .model import extract_claims
from .priority import (
    DECISION_PRIORITY,
    DECISION_WHY,
    GATE_PRIORITY,
    GATE_WHY,
    sort_key,
    vague_priority,
    vague_why,
)
from .readiness import OpenQuestion, ScoreInput, readiness
from .schema import (
    AcceptanceGroup,
    BriefSection,
    ConfirmedPoint,
    Contradiction,
    Deliverable,
    MissingItem,
    QuestionOut,
    RejectedClaim,
    ReviewMeta,
    ReviewResponse,
    UnclearPoint,
)
from .support import check_claims
from .trace import line_of, trace_items
from .verify import gate_claims

# What to ask when a candidate claim fails the quote gate. The gate itself is
# untouched; this only turns its reason into a question for the client, naming
# the claim so the client knows which sentence to point at.
GATE_QUESTIONS = {
    "empty_quote": 'Which sentence in your message says this, word for word: "{point}"?',
    "quote_too_short": 'Which fuller sentence in your message says this: "{point}"?',
    "not_in_source": 'Which sentence in your message says this, word for word: "{point}"?',
}

# Above this, the provider is slow enough that a second call would cost the page
# more than the check is worth.
SLOW_EXTRACTION_SECONDS = 10.0

QUOTE_RULE = (
    "A point is confirmed only when its quote appears in the pasted text word "
    "for word (whitespace and letter case ignored). Anything else is unclear."
)


def _slug(label: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (label or "").strip().casefold()).strip("-") or "item"


def review_text(text: str) -> ReviewResponse:
    """Everything the review endpoint returns, from one block of pasted text."""
    started = time.time()
    claims, extractor, note = extract_claims(text)
    extraction_seconds = time.time() - started
    if claims is None:
        claims = stub_candidates(text)
        extractor = "stub"

    gated = gate_claims(text, claims)

    confirmed: list[ConfirmedPoint] = []
    rejected: list[RejectedClaim] = []
    for gated_claim in gated:
        if gated_claim.confirmed:
            span = span_or_none(text, gated_claim.quote)
            confirmed.append(
                ConfirmedPoint(
                    id=f"req-{len(confirmed) + 1}",
                    point=gated_claim.point,
                    quote=gated_claim.quote,
                    span=span,
                    line=line_of(text, span[0] if span else None),
                    origin="message",
                )
            )
        else:
            rejected.append(
                RejectedClaim(
                    point=gated_claim.point,
                    quote=gated_claim.quote,
                    reason=gated_claim.reason,
                )
            )

    # The gate has had its say. The second check, when a model is configured,
    # asks whether each surviving quote actually carries its claim. It can only
    # take confidence away: a claim that is not verified leaves the confirmed
    # group and becomes a question.
    # No point spending the second call when the first one already failed: the
    # page answers sooner and says what it skipped.
    if extractor == "stub":
        verdicts, contradictions_raw, support_note = (
            {},
            [],
            "The model did not run for extraction, so the claim check was skipped.",
        )
    elif extraction_seconds > SLOW_EXTRACTION_SECONDS:
        # The provider is struggling. One more call would double a wait the reader
        # is already feeling, so the gate's verdict stands and the page answers.
        verdicts, contradictions_raw, support_note = (
            {},
            [],
            "The model took a while, so the claim check was skipped to keep the page quick.",
        )
    else:
        verdicts, contradictions_raw, support_note = check_claims(
            [(point.point, point.quote) for point in confirmed]
        )
    supported: list[ConfirmedPoint] = []
    support_unclear: list[UnclearPoint] = []
    for index, point in enumerate(confirmed):
        verdict, reason = verdicts.get(index, ("unchecked", ""))
        point.support = verdict
        point.support_reason = reason
        if verdict in ("needs_confirmation", "rejected"):
            support_unclear.append(
                UnclearPoint(
                    id=f"support-{len(support_unclear) + 1}",
                    point=point.point,
                    reason=(
                        reason
                        or "The quote is in the message, but it does not carry this claim as written."
                    ),
                    quote=point.quote,
                    question=(
                        "Which sentence in your message says this in these words: "
                        f'"{point.point}"?'
                    ),
                    span=point.span,
                    kind="support",
                    priority="important",
                    why=(
                        "The sentence is in the message word for word, but read plainly it does not "
                        "say what the claim says, so it cannot stand as an agreement."
                    ),
                )
            )
        else:
            supported.append(point)
    for index, point in enumerate(supported):
        point.id = f"req-{index + 1}"
    confirmed = supported

    unclear: list[UnclearPoint] = []
    for gated_claim in gated:
        if gated_claim.confirmed:
            continue
        unclear.append(
            UnclearPoint(
                id=f"gate-{len(unclear) + 1}",
                point=gated_claim.point,
                reason=gated_claim.reason,
                quote=gated_claim.quote,
                question=GATE_QUESTIONS["not_in_source"].format(point=gated_claim.point),
                span=None,
                kind="gate",
                priority=GATE_PRIORITY,
                why=GATE_WHY,
            )
        )

    unclear.extend(support_unclear)

    vague_count = 0
    for point, reason, question, terms in vague_points_detailed(text):
        vague_count += 1
        span = span_or_none(text, point)
        unclear.append(
            UnclearPoint(
                id=f"vague-{vague_count}",
                point=point,
                reason=reason,
                question=question,
                span=span,
                kind="vague",
                priority=vague_priority(terms),
                why=vague_why(terms),
            )
        )

    # The eleven decisions are fixed; the wording follows the kind of project.
    category = detect_category(text)
    missing = [
        MissingItem(
            id=f"gap-{_slug(label)}",
            item=label,
            question=category_question(category, label, question),
            priority=DECISION_PRIORITY.get(label, "important"),
            why=DECISION_WHY.get(label, "It changes what gets built."),
        )
        for label, question in missing_decisions(text)
    ]

    # The rules check runs on every review, model or not: it is the half that
    # keeps working when the provider is slow. The model's pairs are added on top,
    # and a pair either one already found is not reported twice.
    rule_pairs = deterministic_contradictions(
        [(point.point, point.quote) for point in confirmed]
    )
    seen_pairs = {(item["a"], item["b"]) for item in rule_pairs}
    contradictions = [
        Contradiction(
            a=confirmed[item["a"]].point,
            b=confirmed[item["b"]].point,
            severity=item["severity"],
            question=item["question"],
            reason=item["reason"],
        )
        for item in rule_pairs + [
            item
            for item in contradictions_raw
            if (item["a"], item["b"]) not in seen_pairs
        ]
        if item["a"] < len(confirmed) and item["b"] < len(confirmed)
    ]
    if contradictions:
        contradiction_note = (
            f"{len(contradictions)} contradiction(s) found between confirmed claims."
        )
    elif len(confirmed) >= 2:
        contradiction_note = "No two confirmed requirements contradict each other."
        if support_note:
            contradiction_note = f"{contradiction_note} {support_note}"
    else:
        contradiction_note = support_note

    questions = _questions(missing, unclear)

    decisions_total = len(DECISION_CHECKLIST)
    state = ScoreInput(
        decisions_total=decisions_total,
        decisions_settled=decisions_total - len(missing),
        confirmed=len(confirmed),
        gate_open=sum(1 for point in unclear if point.kind == "gate"),
        questions=tuple(
            OpenQuestion(id=question.id, priority=question.priority, source=question.source)
            for question in questions
        ),
    )
    report = readiness(
        state,
        [(question.id, question.priority, question.question) for question in questions],
        top=len(questions) or 1,
    )
    gains = {step.question_id: step.gain for step in report.next_steps}
    for question in questions:
        question.gain = gains.get(question.id, 0)
    report.next_steps = report.next_steps[:5]

    acceptance = [
        AcceptanceGroup(
            id=point.id,
            requirement=point.point,
            quote=point.quote,
            span=point.span,
            status="proposed",
            criteria=acceptance_criteria(point.point, point.quote),
        )
        for point in confirmed
    ]

    deliverables = [
        Deliverable(
            id=point.id,
            item=point.point,
            status="confirmed",
            source="message",
            span=point.span,
        )
        for point in confirmed
    ] + [
        Deliverable(
            id=gap.id,
            item=f"To be decided: {gap.item}",
            status="unconfirmed",
            source="gap",
            span=None,
        )
        for gap in missing
    ]

    sections = [
        BriefSection(
            heading="Scope, as confirmed",
            body="\n".join(f"- {point.point}" for point in confirmed) or "Nothing confirmed yet.",
        ),
        BriefSection(
            heading="Needs a decision",
            body="\n".join(f"- {point.point} ({point.reason})" for point in unclear)
            or "Nothing is ambiguous.",
        ),
        BriefSection(
            heading="Never mentioned",
            body="\n".join(f"- {gap.item}: {gap.question}" for gap in missing)
            or "Every decision the brief needs is covered.",
        ),
    ]

    return ReviewResponse(
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        rejected=rejected,
        brief_title="Project brief (draft, editable)",
        brief_sections=sections,
        deliverables=deliverables,
        questions=[question.question for question in questions],
        meta=ReviewMeta(
            extractor=extractor,
            quote_rule=QUOTE_RULE,
            claims_seen=len(gated),
            claims_rejected=len(rejected),
            model_note=note,
            support_note=support_note
            or (
                f"The model checked {len(verdicts)} confirmed claims and asked about "
                f"{len(support_unclear)}."
                if verdicts
                else ""
            ),
            contradiction_note=contradiction_note,
            category=category,
            category_note=CATEGORY_NOTE.get(category, ""),
        ),
        question_details=questions,
        readiness=report,
        acceptance=acceptance,
        trace=trace_items(text, confirmed, missing),
        contradictions=contradictions,
    )


def _questions(missing: list[MissingItem], unclear: list[UnclearPoint]) -> list[QuestionOut]:
    """Every open question, with its priority, its reason and where it came from."""
    questions: list[QuestionOut] = []

    for gap in missing:
        questions.append(
            QuestionOut(
                id=gap.id,
                question=gap.question,
                priority=gap.priority,
                why=gap.why,
                source="gap",
                item=gap.item,
            )
        )
    for point in unclear:
        questions.append(
            QuestionOut(
                id=point.id,
                question=point.question,
                priority=point.priority,
                why=point.why,
                source=point.kind,
                item=(
                    point.point
                    if point.kind == "vague"
                    else "a claim the gate refused"
                    if point.kind == "gate"
                    else "a claim the quote does not carry"
                ),
            )
        )

    questions.sort(key=lambda question: sort_key(question.priority, 0))
    return questions


ACCEPTANCE_LABEL = PROPOSED_LABEL
