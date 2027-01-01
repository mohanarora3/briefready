"""BriefReady API.

Endpoints:

* ``GET  /api/health``  - is it up, and which extractor is running
* ``POST /api/review``  - the message in, the brief out
* ``POST /api/scope``   - the agreed brief against a later request
* ``POST /api/answers`` - the client's replies folded back into the brief

Nothing is marked confirmed unless its quote survives the gate in verify.py. The
gate is the same code it was before the readiness score, the priorities, the
acceptance criteria, the trace, the scope comparison and the answers box: those
all read its output and none of them can confirm anything on their own.
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .answers import fold_answers
from .model import extractor_name
from .pipeline import review_text
from .schema import (
    AnswersRequest,
    AnswersResponse,
    ReviewRequest,
    ReviewResponse,
    ScopeReport,
    ScopeRequest,
)
from .scope import compare_scope, refine_scope

app = FastAPI(title="BriefReady API", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "extractor": extractor_name()}


@app.post("/api/review", response_model=ReviewResponse)
def review(request: ReviewRequest) -> ReviewResponse:
    return review_text(request.text)


@app.post("/api/scope", response_model=ScopeReport)
def scope(request: ScopeRequest) -> ScopeReport:
    report, _note = refine_scope(
        compare_scope(request.original, request.request), request.original, request.request
    )
    return report


@app.post("/api/answers", response_model=AnswersResponse)
def answers(request: AnswersRequest) -> AnswersResponse:
    return fold_answers(request.text, request.answers)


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
