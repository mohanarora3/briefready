# BriefReady

Paste the message a client sends before a project starts. BriefReady splits it into
three groups: **confirmed** (what they actually said, each point carrying the exact
sentence it came from), **unclear** (said, but with no criterion you can build or
check against), and **missing** (never mentioned at all, checked against a fixed
list of decisions a brief needs). From that it drafts an editable brief, a
deliverables checklist and the questions to send the client.

One page, no accounts, nothing sent to the client automatically.

Live: https://briefready-l9a2.onrender.com (free Render instance, so the first
request after 15 idle minutes takes about a minute to wake).

## The hard rule

> Nothing is shown as confirmed unless its quoted span exists word for word in the
> pasted text.

This is enforced in code, not in a prompt. Every candidate claim the extractor
proposes carries the span it says it came from and passes through
`backend/app/verify.py::gate_claims` before it reaches the UI. A claim whose quote
is not in the pasted text is downgraded to **unclear** with a reason, never
trusted.

Matching rules (`verify.py`):

- whitespace is collapsed, so line breaks in the pasted text do not break a real quote;
- letter case is ignored;
- nothing else is relaxed: no synonyms, no reordering, no dropped words, so a
  paraphrase does not match;
- a quote must be at least three words, so one common word cannot "confirm" an
  unrelated claim.

`backend/tests/` proves the rule holds: an invented claim is rejected, a
paraphrase is rejected, a one-word swap is rejected, a quote stitched across two
sentences is rejected, and every confirmed point returned by the API carries a
quote that is inside the pasted text.

## What is real and what is a stub

- Real: the quote gate, the tests, the three-group API response, the brief,
  checklist and question list, the front end.
- Stub: extraction. `backend/app/extract_stub.py` is deterministic Python, not a
  model call. It proposes sentence-level candidates (quoting them verbatim), adds
  one deliberate paraphrase so the gate has something to reject, flags wording
  that cannot be tested, and walks a fixed decision checklist for gaps.
  Swapping in a model call means replacing `candidates()`; the gate and the
  response shape do not change.

What the extractor does with real text:

- **Splitting.** Full stops, question and exclamation marks, newlines and list
  markers (`-`, `*`, `1.`). Semicolons split a line only when the line holds a
  list of them, so a single semicolon inside prose does not come back as a
  fragment. Decimals like `5.5` stay whole, and every quote keeps its own
  punctuation so it still matches verbatim. A long message is not truncated
  (the cap is 40 candidate claims, only to stop runaway input).
- **Vague wording.** A named list of terms that cannot be built or checked
  (`modern`, `professional`, `clean`, `fast`, `user-friendly`, `as soon as
  possible`, `reasonable`, and a dozen more), matched on whole words so `fast`
  does not fire inside `breakfast`. Each hit names the terms it found and carries
  the question that would make them testable.
- **Gaps.** Eleven decisions a brief needs: pages and screens, features, content
  ownership, dates, definition of done, budget, revisions, hosting and domain,
  accessibility, analytics, and who signs off. Each one the text never addresses
  comes back with its own question for the client.
- Not done: deployment, and a database (none needed for the MVP).

## Layout

```
backend/
  app/verify.py         the quote gate (the hard rule lives here)
  app/extract_stub.py   deterministic stand-in for the extraction model
  app/schema.py         response models
  app/main.py           FastAPI app: GET /api/health, POST /api/review
  tests/test_verify.py  the gate's tests
  tests/test_api.py     end-to-end tests over /api/review
frontend/
  src/App.jsx           paste box, three groups, editable brief, checklist, questions
  src/api.js            calls /api/review, falls back to sample data when the API is down
  src/stubResponse.js   that sample data
```

## Run it

Backend:

```
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend (dev server proxies `/api` to port 8000):

```
cd frontend
npm install
npm run dev
```

## Deploy

One container serves both the page and the API: the `Dockerfile` builds the React
app, then FastAPI mounts the built files at `/`, so there is no second service and
no CORS to configure.

```
docker build -t briefready .
docker run -p 8000:8000 briefready
```

The container listens on `$PORT` (default 8000) and on `0.0.0.0`, so a host that
injects `PORT` works as-is. `FRONTEND_DIST` overrides where the built files are
looked for.

Deployed on Render's free web service (Docker, no card, 512 MB). A free instance
spins down after 15 idle minutes and takes about a minute to wake, so the first
request after a quiet spell is slow.

## Tests

```
cd backend
python -m pytest -q
```

32 passed.
