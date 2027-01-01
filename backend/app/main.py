"""BriefReady API.

One endpoint: POST /api/review with the pasted client text. It returns the three
groups, an editable brief, a deliverables checklist and the questions to send.
Nothing is marked confirmed unless its quote survives the gate in verify.py.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .extract_stub import candidates, missing_decisions, vague_points
from .locate import span_or_none
from .schema import (
    BriefSection,
    ConfirmedPoint,
    Deliverable,
    MissingItem,
    RejectedClaim,
    ReviewMeta,
    ReviewRequest,
    ReviewResponse,
    UnclearPoint,
)
from .verify import gate_claims

# What to ask when a candidate claim fails the quote gate. The gate itself is
# untouched; this only turns its reason into a question for the client.
GATE_QUESTIONS = {
    "empty_quote": "Which sentence in the message says this, word for word?",
    "quote_too_short": "Which fuller sentence in the message says this?",
    "not_in_source": "Which sentence in the message says this, word for word?",
}

QUOTE_RULE = (
    "A point is confirmed only when its quote appears in the pasted text word "
    "for word (whitespace and letter case ignored). Anything else is unclear."
)

app = FastAPI(title="BriefReady API", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "extractor": "stub"}


@app.post("/api/review", response_model=ReviewResponse)
def review(request: ReviewRequest) -> ReviewResponse:
    text = request.text

    gated = gate_claims(text, candidates(text))
    confirmed = [
        ConfirmedPoint(point=g.point, quote=g.quote, span=span_or_none(text, g.quote))
        for g in gated
        if g.confirmed
    ]
    rejected = [
        RejectedClaim(point=g.point, quote=g.quote, reason=g.reason)
        for g in gated
        if not g.confirmed
    ]
    unclear = [
        UnclearPoint(
            point=g.point,
            reason=g.reason,
            quote=g.quote,
            question=GATE_QUESTIONS["not_in_source"],
            span=None,
            kind="gate",
        )
        for g in gated
        if not g.confirmed
    ]
    vague = vague_points(text)
    for point, reason, question in vague:
        unclear.append(
            UnclearPoint(
                point=point,
                reason=reason,
                question=question,
                span=span_or_none(text, point),
                kind="vague",
            )
        )

    missing = [
        MissingItem(item=label, question=question) for label, question in missing_decisions(text)
    ]

    sections = [
        BriefSection(
            heading="Scope, as confirmed",
            body="\n".join(f"- {c.point}" for c in confirmed) or "Nothing confirmed yet.",
        ),
        BriefSection(
            heading="Needs a decision",
            body="\n".join(f"- {u.point} ({u.reason})" for u in unclear)
            or "Nothing is ambiguous.",
        ),
        BriefSection(
            heading="Never mentioned",
            body="\n".join(f"- {m.item}: {m.question}" for m in missing)
            or "Every decision the brief needs is covered.",
        ),
    ]

    deliverables = [
        Deliverable(item=c.point, status="confirmed")
        for c in confirmed
    ] + [
        Deliverable(item=f"To be decided: {m.item}", status="unconfirmed") for m in missing
    ]

    return ReviewResponse(
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        rejected=rejected,
        brief_title="Project brief (draft, editable)",
        brief_sections=sections,
        deliverables=deliverables,
        questions=[m.question for m in missing] + [q for _, _, q in vague],
        meta=ReviewMeta(
            extractor="stub",
            quote_rule=QUOTE_RULE,
            claims_seen=len(gated),
            claims_rejected=len(rejected),
        ),
    )


# The static mount goes last: Starlette matches routes in order, so it must not
# come before /api/*.
FRONTEND_DIST = Path(
    os.environ.get(
        "FRONTEND_DIST",
        Path(__file__).resolve().parents[2] / "frontend" / "dist",
    )
)

if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="frontend")
