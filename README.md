# BriefReady

Paste the message a client sends before a project starts. BriefReady sorts it into
three groups and hands back the brief you can send.

- **Confirmed**: what the client actually said. Every line carries the sentence it
  came from, checked word for word, and highlights in the message when you click it.
- **Unclear**: said, but with no criterion you can build or check against
  ("modern", "fast", "as soon as possible"). Each one comes with the question that
  makes it testable.
- **Missing**: never mentioned at all, checked against a fixed list of decisions a
  brief needs: pages, features, content, dates, definition of done, budget,
  revisions, hosting, accessibility, analytics, sign-off.

Then it drafts an editable brief, a deliverables checklist and the list of
questions to send the client. One page, no accounts, nothing sent automatically.

Live: <https://briefready-l9a2.onrender.com> (free Render instance, so the first
request after 15 idle minutes takes about a minute to wake).

![The review, with a confirmed point highlighted in the message](docs/desktop.png)

## The hard rule

> Nothing is shown as confirmed unless its quoted span exists word for word in the
> pasted text.

This is enforced in code, not in a prompt. Every candidate claim the extractor
proposes carries the span it says it came from and passes through
`backend/app/verify.py::gate_claims` before it reaches the interface. A claim whose
quote is not in the pasted text is downgraded to **unclear** with a reason, never
trusted, and it is listed in the rejected panel with the quote it proposed.

Matching rules (`verify.py`):

- whitespace is collapsed, so line breaks in the pasted text do not break a real quote;
- letter case is ignored;
- nothing else is relaxed: no synonyms, no reordering, no dropped words, so a
  paraphrase does not match;
- a quote must be at least three words, so one common word cannot "confirm" an
  unrelated claim.

`backend/app/locate.py` answers the separate question of *where* a verified quote
sits, using the same normalisation, so a highlight can never land on a different
sentence than the one the gate approved. It never decides confirmation.

`backend/tests/` proves both: an invented claim is rejected, a paraphrase is
rejected, a one-word swap is rejected, a quote stitched across two sentences is
rejected, every confirmed point returned by the API carries a span that slices its
own quote, and the locator and the gate agree on every candidate.

## The interface

![The brief, the checklist and the questions](docs/brief.png)

- **Click to see the evidence.** Click a confirmed line and its exact sentence is
  ringed in the message, everything else steps back. Click the highlight and the
  claim comes back into focus. Unclear wording highlights in amber the same way.
- **Read at a glance.** The message sits beside the three groups on a desktop and
  above them on a phone, so a claim and its evidence are always on the same screen.
- **Copy or export.** Copy the brief, copy the question list, or download the whole
  brief as Markdown, with the source message quoted at the end.
- **Rejected panel.** Every claim the quote gate refused, with the quote it proposed
  and the reason it failed, instead of silently disappearing.
- **Samples.** Three one-click client messages: a bakery site, a gym app MVP, a
  photographer portfolio. The shortest one is mostly gaps.
- **States.** Empty explainer before the first run, skeleton while the quotes are
  checked, a real error with a retry instead of sample data pretending to be yours.

![On a phone](docs/mobile.png)

Accessibility: the message is a named, focusable region; highlights are `<mark>`
elements with nothing spliced into the text; each claim is a button with
`aria-pressed`; counts are live regions; focus is visible; the pulse respects
`prefers-reduced-motion`.

## What is real and what is a stub

- Real: the quote gate, the span locator, the tests, the three-group API response,
  the brief, checklist and question list, the interface, the export.
- Stub: extraction. `backend/app/extract_stub.py` is deterministic Python, not a
  model call. It proposes sentence-level candidates (quoting them verbatim), adds
  one deliberate paraphrase so the gate has something to reject, flags wording that
  cannot be tested, and walks a fixed decision checklist for gaps. Swapping in a
  model call means replacing `candidates()`; the gate, the span locator and the
  response shape do not change.

What the extractor does with real text:

- **Splitting.** Full stops, question and exclamation marks, newlines and list
  markers (`-`, `*`, `1.`). Semicolons split a line only when the line holds a list
  of them, so a single semicolon inside prose does not come back as a fragment.
  Decimals like `5.5` stay whole, and every quote keeps its own punctuation so it
  still matches verbatim. A long message is not truncated (the cap is 40 candidate
  claims, only to stop runaway input).
- **Vague wording.** A named list of terms that cannot be built or checked, matched
  on whole words so `fast` does not fire inside `breakfast`. Each hit names the terms
  it found and carries the question that would make them testable.
- **Gaps.** Eleven decisions a brief needs, each with its own question for the client.

## API

`POST /api/review` with `{"text": "..."}` returns:

```json
{
  "confirmed": [{ "point": "...", "quote": "...", "span": [0, 37] }],
  "unclear":   [{ "point": "...", "reason": "...", "question": "...", "kind": "vague", "span": [88, 118] }],
  "missing":   [{ "item": "budget", "question": "..." }],
  "rejected":  [{ "point": "...", "quote": "...", "reason": "..." }],
  "brief_sections": [{ "heading": "...", "body": "..." }],
  "deliverables": [{ "item": "...", "status": "confirmed" }],
  "questions": ["..."],
  "meta": { "extractor": "stub", "quote_rule": "...", "claims_seen": 5, "claims_rejected": 1 }
}
```

`span` is the character range of the quote inside the pasted text, or `null` when
it cannot be located. `GET /api/health` returns `{"status": "ok"}`.

## Layout

```
backend/
  app/verify.py         the quote gate (the hard rule lives here)
  app/locate.py         where a verified quote sits in the text
  app/extract_stub.py   deterministic stand-in for the extraction model
  app/schema.py         response models
  app/main.py           FastAPI app: GET /api/health, POST /api/review
  tests/                the gate, the locator, the extractor, the API
frontend/
  src/App.jsx           state, layout, the highlight wiring
  src/components/       composer, summary, message panel, groups, brief, checklist,
                        questions, rejected panel, empty and loading states
  src/lib/              segment builder, markdown export, clipboard hook
  src/samples.js        the three one-click samples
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
spins down after 15 idle minutes and takes about a minute to wake; a GitHub Actions
workflow pings `/api/health` every ten minutes during the judging window to keep it
warm.

## Tests

```
cd backend
python -m pytest -q
```

45 passed.
