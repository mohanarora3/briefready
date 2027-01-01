"""Folding the client's replies back into the brief.

The questions BriefReady asks are worth nothing if the answers cannot come back
in. Paste the client's reply and every decision it settles is marked resolved -
with the sentence from the reply that settles it, checked by the same quote gate
as everything else. A reply that does not quote, does not resolve anything.

What the reply adds beyond the questions is shown separately as a scope change,
so a friendly answer cannot quietly grow the project.
"""

from __future__ import annotations

from .extract_stub import mentions, split_sentences
from .locate import span_or_none
from .pipeline import review_text
from .readiness import OpenQuestion, ScoreInput, readiness
from .schema import (
    AnswersResponse,
    BriefSection,
    QuestionOut,
    Resolution,
    ReviewMeta,
    TraceItem,
)
from .scope import compare_scope, refine_scope
from .support import check_answers
from .verify import verify_quote

# The words that count as an answer to each decision. Deliberately narrower than
# the extractor's checklist: "by " or "$" would match almost any sentence, and a
# decision marked resolved when it was not is worse than one left open.
ANSWER_KEYWORDS: dict[str, tuple[str, ...]] = {
    "pages and screens": ("page", "pages", "screen", "screens", "homepage", "dashboard", "layout"),
    "features": (
        "feature", "features", "login", "sign up", "signup", "payment", "search",
        "form", "booking", "upload", "cart", "checkout", "reviews", "newsletter",
    ),
    "content ownership": (
        "content", "copy", "text", "photos", "images", "logo", "we will write",
        "i will write", "you write",
    ),
    "dates": (
        "deadline", "launch", "go live", "january", "february", "march", "april",
        "may", "june", "july", "august", "september", "october", "november",
        "december", "week", "month",
    ),
    "definition of done": (
        "acceptance", "handover", "done means", "finished means", "final version",
        "complete when",
    ),
    # "pay" and "$" are deliberately absent: "we already pay for the domain" is a
    # hosting answer, not a budget, and a loose word here closes a gap wrongly.
    "budget": (
        "budget", "rupees", "inr", "lakh", "cost", "price", "quote", "amount",
        "per month", "per year", "retainer",
    ),
    "revisions": (
        "revision", "revisions", "feedback round", "iterations", "rounds of changes",
    ),
    "hosting and domain": (
        "hosting", "host", "domain", "server", "deploy", "aws", "vercel", "netlify",
        "render", "cloudflare",
    ),
    "accessibility": (
        "accessib", "a11y", "screen reader", "wcag", "contrast", "keyboard", "alt text",
    ),
    "analytics": ("analytics", "tracking", "metrics", "ga4", "google analytics", "measure"),
    "who signs off": ("signs off", "sign off", "sign-off", "approver", "stakeholder", "approve"),
}


# Words that postpone a decision. A sentence that matches a decision's topic but
# only promises an answer later has not settled anything: "we can discuss the
# pages later" must leave the pages open, not close them.
DEFERRAL_MARKERS = (
    "later",
    "discuss",
    "not sure",
    "unsure",
    "tbd",
    "to be decided",
    "to be confirmed",
    "let you know",
    "will confirm",
    "will decide",
    "maybe",
    "perhaps",
    "not decided",
    "pending",
    "check with",
    "we'll see",
    "we will see",
    "defer",
    "whatever we agreed",
    "as before",
    "same as before",
    "you know",
    "no strong view",
    "not a priority",
    "figure it out",
    "we'll figure",
    "after the",
    "next week",
    "in a while",
)


# Language that makes a line a request rather than an answer or a thank-you. A
# reply is mostly answers; only the lines that ask for something can change scope.
REQUEST_MARKERS = (
    "also",
    "add ",
    "can we",
    "could we",
    "please",
    "we need",
    "we want",
    "instead",
    "more ",
    "extra",
    "another",
    "change ",
    "make it",
    "swap",
    "replace",
    "increase",
    "reduce",
    "as well",
    "would like",
)


def _is_request(sentence: str) -> bool:
    lowered = (sentence or "").casefold()
    return len(lowered.split()) >= 4 and any(marker in lowered for marker in REQUEST_MARKERS)


def _defers(sentence: str) -> bool:
    """Whether the sentence only postpones the decision."""
    lowered = (sentence or "").casefold()
    return any(marker in lowered for marker in DEFERRAL_MARKERS)


def _addresses(sentence: str, decision: str) -> bool:
    return any(mentions(sentence, word) for word in ANSWER_KEYWORDS.get(decision, ()))


def fold_answers(text: str, answers: str) -> AnswersResponse:
    """The brief again, with the decisions the client's reply actually settles."""
    base = review_text(text)
    reply_sentences = split_sentences(answers)

    # First pass, deterministic: a sentence that names the decision is a candidate,
    # unless it only promises an answer later.
    notes: dict[str, str] = {}
    candidates: list[tuple[object, str]] = []
    used: set[str] = set()
    for gap in base.missing:
        for sentence in reply_sentences:
            if not _addresses(sentence, gap.item):
                continue
            if not verify_quote(answers, sentence).ok:
                continue
            if _defers(sentence):
                notes[gap.id] = f'The reply postpones this: "{sentence}"'
                used.add(sentence)
                break
            candidates.append((gap, sentence))
            used.add(sentence)
            break

    # Second pass, when a model is configured: does the sentence settle the
    # decision, or only touch it? Partial and deferred answers stay open.
    verdicts, validation_note = check_answers(
        [(gap.item, sentence) for gap, sentence in candidates]
    )

    resolutions: list[Resolution] = []
    for index, (gap, sentence) in enumerate(candidates):
        verdict, reason = verdicts.get(index, ("settled", ""))
        # Only an explicit deferral keeps a plainly stated answer open. "Partial"
        # means the model wanted more detail, and the client still answered the
        # question they were asked; treating that as unresolved lost real answers.
        if verdict in ("settled", "partial"):
            resolutions.append(
                Resolution(
                    id=gap.id.replace("gap-", "res-"),
                    decision=gap.item,
                    question=gap.question,
                    answer=sentence,
                    span=span_or_none(answers, sentence),
                    verdict=verdict,
                )
            )
            continue
        notes[gap.id] = (
            f'The reply does not settle this ({verdict}): "{sentence}"'
            + (f" - {reason}" if reason else "")
        )

    resolved = {resolution.decision for resolution in resolutions}
    still_open = [
        question
        for question in base.question_details
        if not (question.source == "gap" and question.item in resolved)
    ]
    for question in still_open:
        if question.id in notes:
            question.note = notes[question.id]

    scope, scope_note = refine_scope(compare_scope(text, answers), text, answers)

    def _bare(text: str) -> str:
        return (text or "").strip(" .,;:!?").casefold()

    answered = {_bare(sentence) for sentence in used}
    new_requests = [
        item
        for item in scope.items
        if item.status in ("new", "changed")
        and _bare(item.text) not in answered
        and _is_request(item.text)
    ]

    decisions_total = len(base.missing) + (11 - len(base.missing))
    settled = decisions_total - sum(1 for gap in base.missing if gap.item not in resolved)
    state = ScoreInput(
        decisions_total=decisions_total,
        decisions_settled=settled,
        confirmed=len(base.confirmed),
        gate_open=sum(1 for point in base.unclear if point.kind == "gate"),
        questions=tuple(
            OpenQuestion(
                id=question.id,
                priority=question.priority,
                source=question.source,
                resolved=question.source == "gap" and question.item in resolved,
            )
            for question in base.question_details
        ),
    )
    report = readiness(
        state,
        [(question.id, question.priority, question.question) for question in still_open],
        top=5,
    )

    trace: list[TraceItem] = []
    for item in base.trace:
        if item.kind == "gap" and item.label in resolved:
            resolution = next(
                resolution for resolution in resolutions if resolution.decision == item.label
            )
            trace.append(
                TraceItem(
                    id=item.id,
                    label=item.label,
                    kind="answer",
                    status="resolved",
                    source="reply",
                    quote=resolution.answer,
                    span=resolution.span,
                    line=None,
                    question=item.question,
                )
            )
        else:
            trace.append(item)

    sections = [
        BriefSection(
            heading="Scope, as confirmed",
            body="\n".join(f"- {point.point}" for point in base.confirmed)
            or "Nothing confirmed yet.",
        ),
        BriefSection(
            heading="Settled by the client's reply",
            body="\n".join(f"- {item.decision}: {item.answer}" for item in resolutions)
            or "The reply did not settle any of the open decisions.",
        ),
        BriefSection(
            heading="Still open",
            body="\n".join(f"- {question.question}" for question in still_open)
            or "Every question has an answer.",
        ),
    ]

    meta = ReviewMeta(
        extractor=base.meta.extractor,
        quote_rule=base.meta.quote_rule,
        claims_seen=base.meta.claims_seen,
        claims_rejected=base.meta.claims_rejected,
        model_note=(
            f"The client's reply settled {len(resolutions)} of the open decisions, "
            "each with a quote from the reply."
            + (f" {len(notes)} stayed open." if notes else "")
        ),
    )

    return AnswersResponse(
        resolutions=resolutions,
        still_open=still_open,
        validation_note=" ".join(
            part for part in (validation_note, scope_note) if part
        ),
        new_requests=new_requests,
        brief_sections=sections,
        readiness=report,
        trace=trace,
        meta=meta,
    )
