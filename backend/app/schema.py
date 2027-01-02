"""Response models for the API.

The original review shape is unchanged - confirmed, unclear, missing, rejected,
brief, deliverables, questions, meta - so nothing that reads it breaks. The new
fields are additive and default to empty:

* ``question_details`` - every question with its priority and why it matters
* ``readiness`` - the score, the rubric it came from and what to resolve
* ``acceptance`` - proposed acceptance criteria per confirmed requirement
* ``trace`` - where every brief item and checklist item came from
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    text: str = Field(min_length=1, description="The client message, pasted as-is.")


class ConfirmedPoint(BaseModel):
    id: str = ""
    point: str
    quote: str
    # Character range of the quote inside the pasted text, so the interface can
    # highlight the exact sentence. None when the quote could not be located.
    span: list[int] | None = None
    line: int | None = None
    # "message" for the client's message, "answer" for the client's reply.
    origin: str = "message"
    # The second check, when a model is configured: "verified",
    # "needs_confirmation", "rejected", or "unchecked" when it did not run.
    support: str = "unchecked"
    support_reason: str = ""


class UnclearPoint(BaseModel):
    id: str = ""
    point: str
    reason: str
    quote: str = ""
    question: str = ""
    span: list[int] | None = None
    # "vague" for wording that cannot be tested, "gate" for a claim the quote
    # check refused to confirm.
    # "vague" for wording that cannot be tested, "gate" for a claim the quote
    # check refused to confirm, "support" for a claim whose quote is there but
    # does not carry it.
    kind: str = "gate"
    priority: str = "important"
    why: str = ""


class RejectedClaim(BaseModel):
    """A claim the extractor proposed that the quote gate refused to confirm."""

    point: str
    quote: str
    reason: str


class MissingItem(BaseModel):
    id: str = ""
    item: str
    question: str
    priority: str = "critical"
    why: str = ""


class BriefSection(BaseModel):
    heading: str
    body: str


class Deliverable(BaseModel):
    id: str = ""
    item: str
    status: str  # "confirmed" | "unconfirmed"
    # Where the checklist line came from: "message" for a quote, "gap" for a
    # decision the message never mentions.
    source: str = "message"
    span: list[int] | None = None


class Contradiction(BaseModel):
    """Two confirmed requirements that cannot both be true."""

    a: str
    b: str
    severity: str  # "high" | "medium" | "low"
    question: str
    reason: str = ""


class QuestionOut(BaseModel):
    """One question to send the client, with its priority and its worth."""

    id: str
    question: str
    priority: str  # "critical" | "important" | "optional"
    why: str
    source: str  # "gap" | "vague" | "gate" | "support"
    item: str
    gain: int = 0  # readiness points answering it is worth
    note: str = ""  # why it is still open, when a reply was partial or deferred


class AcceptanceGroup(BaseModel):
    id: str
    requirement: str
    quote: str
    span: list[int] | None = None
    status: str = "proposed"
    criteria: list[str] = Field(default_factory=list)


class TraceItem(BaseModel):
    id: str
    label: str
    kind: str  # "requirement" | "gap" | "answer"
    status: str  # "confirmed" | "unresolved" | "resolved"
    source: str  # "message" | "gap" | "reply"
    quote: str = ""
    span: list[int] | None = None
    line: int | None = None
    question: str = ""


class RubricLine(BaseModel):
    key: str
    label: str
    weight: int
    earned: float
    detail: str
    fix: str


class NextStep(BaseModel):
    question_id: str
    action: str
    priority: str
    gain: int


class ReadinessReport(BaseModel):
    score: int
    band: str
    rubric: list[RubricLine]
    next_steps: list[NextStep]
    disclaimer: str


class ReviewMeta(BaseModel):
    extractor: str
    quote_rule: str
    claims_seen: int
    claims_rejected: int
    model_note: str = ""
    support_note: str = ""
    contradiction_note: str = ""
    # The kind of project the message reads like ("e-commerce", "event", "saas",
    # "portfolio"), and one line saying how that changed the questions.
    category: str = ""
    category_note: str = ""


class ReviewResponse(BaseModel):
    confirmed: list[ConfirmedPoint]
    unclear: list[UnclearPoint]
    missing: list[MissingItem]
    rejected: list[RejectedClaim] = Field(default_factory=list)
    brief_title: str
    brief_sections: list[BriefSection]
    deliverables: list[Deliverable]
    questions: list[str]
    meta: ReviewMeta
    question_details: list[QuestionOut] = Field(default_factory=list)
    readiness: ReadinessReport | None = None
    acceptance: list[AcceptanceGroup] = Field(default_factory=list)
    trace: list[TraceItem] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)


# ---------- scope comparison ----------


class ScopeRequest(BaseModel):
    original: str = Field(min_length=1, description="The message the brief was built from.")
    request: str = Field(min_length=1, description="A later request from the same client.")


class ScopeItem(BaseModel):
    id: str
    text: str
    quote: str
    span: list[int] | None = None
    # "already_agreed" | "changed" | "new" | "unverified"
    status: str
    against: str = ""
    against_span: list[int] | None = None
    reason: str
    needs_approval: bool = False


class ScopeCounts(BaseModel):
    already_agreed: int = 0
    changed: int = 0
    new: int = 0
    unverified: int = 0
    needs_approval: int = 0


class ScopeReport(BaseModel):
    items: list[ScopeItem]
    counts: ScopeCounts
    summary: str
    rule: str


# ---------- answers ----------


class AnswersRequest(BaseModel):
    text: str = Field(min_length=1, description="The original client message.")
    answers: str = Field(min_length=1, description="The client's replies, pasted as-is.")


class Resolution(BaseModel):
    id: str
    decision: str
    question: str
    answer: str
    span: list[int] | None = None
    status: str = "resolved"
    verdict: str = "settled"  # "settled" | "partial" | "deferred"


class AnswersResponse(BaseModel):
    resolutions: list[Resolution]
    still_open: list[QuestionOut]
    validation_note: str = ""
    new_requests: list[ScopeItem]
    brief_sections: list[BriefSection]
    readiness: ReadinessReport
    trace: list[TraceItem]
    meta: ReviewMeta
