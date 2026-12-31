"""Response models for the review endpoint."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ReviewRequest(BaseModel):
    text: str = Field(min_length=1, description="The client message, pasted as-is.")


class ConfirmedPoint(BaseModel):
    point: str
    quote: str


class UnclearPoint(BaseModel):
    point: str
    reason: str
    quote: str = ""
    question: str = ""


class MissingItem(BaseModel):
    item: str
    question: str


class BriefSection(BaseModel):
    heading: str
    body: str


class Deliverable(BaseModel):
    item: str
    status: str  # "confirmed" | "unconfirmed"


class ReviewMeta(BaseModel):
    extractor: str
    quote_rule: str
    claims_seen: int
    claims_rejected: int


class ReviewResponse(BaseModel):
    confirmed: list[ConfirmedPoint]
    unclear: list[UnclearPoint]
    missing: list[MissingItem]
    brief_title: str
    brief_sections: list[BriefSection]
    deliverables: list[Deliverable]
    questions: list[str]
    meta: ReviewMeta
