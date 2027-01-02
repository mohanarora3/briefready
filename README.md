# BriefReady

Paste the message a client sends before a project starts. BriefReady sorts it into
three groups, scores how ready the brief is, and hands back the brief you can send.

- **Confirmed**: what the client actually said. Every line carries the sentence it
  came from, checked word for word, and highlights in the message when you click it.
- **Unclear**: said, but with no criterion you can build or check against
  ("modern", "fast", "as soon as possible"). Each one comes with the question that
  makes it testable.
- **Missing**: never mentioned at all, checked against a fixed list of decisions a
  brief needs: pages, features, content, dates, definition of done, budget,
  revisions, hosting, accessibility, analytics, sign-off.

On top of that:

- **Readiness score, out of 100**, from a five-line rubric the page shows in full.
  Each open question is scored again as if it were answered, so "what to resolve to
  raise it" is the points it is actually worth, not a guess.
- **Every question prioritised** critical, important or optional, with one line
  saying why it matters, sorted so the blocking ones come first.
- **Acceptance criteria** for each confirmed requirement: testable conditions,
  labelled proposed until the client agrees to them.
- **Traceability**: every line in the brief and the checklist shows where it came
  from, the quoted sentence or the gap. There is no third kind of line.
- **Scope comparison**: paste a later request and see what is new, what changed and
  what was already agreed, using the same word-for-word check.
- **An answers box**: paste the client's reply and every decision it settles is
  marked resolved, with the sentence from the reply that settles it, and the brief
  is rebuilt.

Live: <https://briefready-l9a2.onrender.com> (free Render instance, so the first
request after 15 idle minutes takes about a minute to wake). Add `?sample=bakery`,
`?sample=fitness` or `?sample=photographer` to the URL to open a sample directly.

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

The gate was not touched by the roadmap work. Everything added reads its output and
none of it can confirm anything on its own: the readiness score, the priorities, the
acceptance criteria, the trace, the scope comparison and the answers box all carry
the gate's verdict rather than making their own.

`backend/app/locate.py` answers the separate question of *where* a verified quote
sits, using the same normalisation, so a highlight can never land on a different
sentence than the one the gate approved. It never decides confirmation.

`backend/tests/` proves both: an invented claim is rejected, a paraphrase is
rejected, a one-word swap is rejected, a quote stitched across two sentences is
rejected, every confirmed point returned by the API carries a span that slices its
own quote, and the locator and the gate agree on every candidate.

## The readiness score

Five lines, fixed weights, 100 points:

| points | line | what it measures |
| --- | --- | --- |
| 35 | Decisions settled | the share of the eleven decisions a brief needs that the message answers |
| 20 | Requirements confirmed | the share of proposed claims that survived the quote gate |
| 25 | Critical questions answered | how many of the questions that block a start are answered |
| 12 | Important questions answered | questions that change what gets built |
| 8 | Optional questions answered | worth asking, but the first version can ship without them |

The page prints the rubric, the points each line earned and the total, so anyone can
add it up and check it. The score is a completeness indicator: it says how much of
the brief is settled and checkable, and the interface says next to the number that it
is not a prediction that the project will go well.

## The second check: does the quote carry the claim?

The gate answers one question, and it is not the whole question: a quote can exist
and still not support the claim built on it. So when a model is configured, two
more checks run on the claims the gate already confirmed, and they can only take
confidence away.

- **Support.** One batched call asks, for each confirmed claim, whether the quoted
  sentence read plainly says what the claim says: `verified`, `needs_confirmation`
  or `rejected`. A claim that is not verified leaves **Confirmed** and becomes a
  question, so the page never shows an agreement the quote does not carry. Every
  confirmed line is labelled `model-checked` or `quote only`.
- **Contradictions.** Two confirmed claims that cannot both be true, with the
  severity, the reason and the question that settles it. An empty list is the
  normal answer. This one has two halves: a rules check that always runs, and a
  model check that runs when the provider answers. The rules half compares the
  confirmed sentences for two different launch dates, two different budget
  totals, a page dated after the event it is for, "no payments at all" beside
  "payments through Stripe", "iOS only" beside "must work on Android", and both
  sides being given the same photos. The model half catches the clashes rules
  cannot read. A pair either half finds is reported once.

The support check is optional and cannot break the page: with no key, or on any
error or timeout, the review carries on with the gate's verdict alone and says
which check was skipped and why. The rules half of the contradiction check has no
provider in it, so it runs on every review, including the ones where the model
never answers.

One provider call covers both checks, and the call is built to survive a free
tier: an answer is cached on the exact prompt for half an hour, a 429, 529 or
timeout is retried with backoff, a each model is tried once and a busy one is
stepped past rather than waited on, and the whole attempt runs on an 18-second
clock with a 6-second wait per model. A review answers in about 12 to 18 seconds
when the provider is healthy and never past about 25 when it is not, falling back
to the rules engine instead of waiting. A
repeated demo message therefore costs nothing and never waits.

## Answers that do not count

A reply is not an answer just because it mentions the topic. "We can discuss the
budget later" settles nothing. So a reply resolves a decision only when

1. the sentence names the decision and survives the quote gate,
2. it does not merely postpone (a fixed list of deferral words catches "later",
   "we will discuss", "not sure", "TBD" and the like), and
3. when a model is configured, the model agrees the sentence actually gives the
   decision (`settled`), rather than touching it (`partial`) or postponing it
   (`deferred`).

A deferral stays open with a note quoting the sentence; a partial answer still
resolves, because a client who answers the question has answered it. Anything
short of that stays open with a note, and the
answers box lists those under "Kept open on purpose". Only lines that read like a
request ("also", "can we", "add", "instead" and similar) can appear as a scope
change, so a thank-you never becomes new work.

## Priorities

Every question carries a level and one line saying why it matters:

- **critical** - development cannot start on a safe footing until it is answered
  (features, dates, definition of done, pages);
- **important** - it changes what gets built or how much work it is (budget, content
  ownership, sign-off, hosting, revisions, and vague design wording);
- **optional** - worth asking, not blocking (accessibility, analytics, open lists).

The mapping lives in `backend/app/priority.py`, so the same message always gets the
same priorities.

## Acceptance criteria, trace and scope

- `backend/app/criteria.py` turns a confirmed requirement into two to four testable
  conditions from a fixed set of templates (login, payment, gallery, forms, search,
  booking, reminders, dashboard, mobile, page counts) with a generic fallback that
  still names something a reviewer can check. Every group is marked **proposed**.
- `backend/app/trace.py` gives every requirement its quote, span and line, and every
  gap its question. A line is either quoted or a gap; nothing is inferred.
- `backend/app/scope.py` splits a later request into its separate asks and classifies
  each one: already agreed (word for word in the original), changed (it rewrites an
  agreed line, shown next to that line) or new (nothing covers it). Changed and new
  both need the client's written approval.
- `backend/app/answers.py` maps the client's reply onto the open decisions with a
  narrow keyword set, quotes the sentence that settles each one, rebuilds the brief,
  recomputes the score and shows anything extra in the reply as a scope change.

## The interface

![The brief, the checklist and the questions](docs/brief.png)

- **Click to see the evidence.** Click a confirmed line and its exact sentence is
  ringed in the message, everything else steps back. Click the highlight and the
  claim comes back into focus. Unclear wording highlights in amber the same way.
- **The score and its rubric** sit directly under the three counts, with the points
  and what to resolve next.
- **Questions by priority**, each with the line that says why it matters.
- **Where this came from** lists every requirement and every gap with its source.
- **Read at a glance.** The message sits beside the three groups on a desktop and
  above them on a phone, so a claim and its evidence are always on the same screen.
- **Copy or export.** Copy the brief, copy the question list with its priorities, or
  download the whole brief as Markdown, with the source message quoted at the end.
- **Samples.** Three one-click client messages, and a link per sample
  (`?sample=bakery`). The shortest one is mostly gaps.
- **States.** Empty explainer before the first run, skeleton while the quotes are
  checked, a real error with a retry instead of sample data pretending to be yours.

![On a phone](docs/mobile.png)

Accessibility: the message is a named, focusable region; highlights are `<mark>`
elements with nothing spliced into the text; each claim is a button with
`aria-pressed`; counts are live regions; focus is visible; the pulse respects
`prefers-reduced-motion`.

## What is real and what is a stub

- Real: the quote gate, the span locator, the tests, the three-group API response,
  the readiness rubric, the priorities, the acceptance criteria, the trace, the scope
  comparison, the answers box, the interface, the export.
- Stub: extraction, unless a model key is set. `backend/app/extract_stub.py` is
  deterministic Python, not a model call. It proposes sentence-level candidates
  (quoting them verbatim), adds one deliberate paraphrase so the gate has something
  to reject, flags wording that cannot be tested, and walks a fixed decision
  checklist for gaps.

What the deterministic extractor does with real text:

- **Splitting.** Full stops, question and exclamation marks, newlines and list
  markers (`-`, `*`, `1.`). Semicolons split a line only when the line holds a list
  of them, so a single semicolon inside prose does not come back as a fragment.
  Decimals like `5.5` stay whole, and every quote keeps its own punctuation so it
  still matches verbatim. A long message is not truncated (the cap is 40 candidate
  claims, only to stop runaway input).
- **Vague wording.** A named list of terms that cannot be built or checked, matched
  on whole words so `fast` does not fire inside `breakfast`. Each hit names the terms
  it found and carries the question that would make them testable.
- **Gaps.** Eleven decisions a brief needs, each with its own question for the
  client. A decision that is only mentioned is not settled: "Budget is not decided,
  we will confirm later", "Hosting we do not know yet" and "Launch is soon" all stay
  open, because wrongly closing a gap hides a question the developer needed to ask.
  A question does not close a decision ("Can you send a quote?" is not a budget), and
  neither does a description of something that exists ("the layout is designed for
  1440 pixel screens", "product launch", "keyboard shortcuts"). Weak keywords need a
  strong signal beside them: a number attached to "page", a month or festival name
  for a date. A sentence of three words still becomes a candidate, so "Launch 15
  March." and "Budget 2.5 lakh." are not lost.

## The model call

`backend/app/model.py` is one provider-agnostic client behind one function. With a
key set, the model proposes the claims and the gate still decides what is confirmed;
with no key, or on any error, the deterministic extractor runs and the app behaves
exactly as before. Configuration is environment only, so the same image runs with
Gemini, NVIDIA NIM, OpenRouter, Groq or nothing at all:

| variable | what it does |
| --- | --- |
| `BRIEFREADY_API_KEY` | the key. Unset means no model call at all. |
| `BRIEFREADY_PROVIDER` | `gemini` or `openai` (any OpenAI-compatible endpoint). Inferred from the base URL when unset. |
| `BRIEFREADY_BASE_URL` | endpoint root. Defaults: `https://generativelanguage.googleapis.com/v1beta` for Gemini, `https://integrate.api.nvidia.com/v1` for the OpenAI path. |
| `BRIEFREADY_MODEL` | model name. Defaults per provider, and worth setting: model names move faster than this code. |

When neither provider nor base URL is set, the key's own prefix decides
(`AIza` for Gemini, `nvapi-` for NVIDIA NIM, `sk-or-` for OpenRouter, `gsk_` for
Groq), so one key pasted into one environment variable is enough. No key is ever
committed to this repository, and `/api/health` reports which extractor is live
(`stub` or `model:<provider>/<model>`) without exposing the key.

## API

`POST /api/review` with `{"text": "..."}` returns:

```json
{
  "confirmed": [{ "id": "req-1", "point": "...", "quote": "...", "span": [0, 37], "line": 1, "support": "verified" }],
  "unclear":   [{ "id": "vague-1", "point": "...", "reason": "...", "question": "...", "kind": "vague", "priority": "important", "why": "...", "span": [88, 118] }],
  "missing":   [{ "id": "gap-budget", "item": "budget", "question": "...", "priority": "important", "why": "..." }],
  "rejected":  [{ "point": "...", "quote": "...", "reason": "..." }],
  "brief_sections": [{ "heading": "...", "body": "..." }],
  "deliverables": [{ "id": "req-1", "item": "...", "status": "confirmed", "source": "message", "span": [0, 37] }],
  "questions": ["..."],
  "question_details": [{ "id": "gap-budget", "question": "...", "priority": "important", "why": "...", "source": "gap", "item": "budget", "gain": 5 }],
  "readiness": { "score": 26, "band": "not ready to build", "rubric": [{ "label": "Decisions settled", "weight": 35, "earned": 9.5, "detail": "...", "fix": "..." }], "next_steps": [{ "question_id": "gap-features", "action": "...", "priority": "critical", "gain": 15 }], "disclaimer": "..." },
  "acceptance": [{ "id": "req-2", "requirement": "...", "quote": "...", "status": "proposed", "criteria": ["..."] }],
  "trace": [{ "id": "req-1", "label": "...", "kind": "requirement", "status": "confirmed", "source": "message", "quote": "...", "span": [0, 37], "line": 1 }],
  "contradictions": [{ "a": "...", "b": "...", "severity": "high", "question": "...", "reason": "..." }],
  "meta": { "extractor": "stub", "quote_rule": "...", "claims_seen": 5, "claims_rejected": 1, "model_note": "..." }
}
```

`POST /api/scope` with `{"original": "...", "request": "..."}` returns the items
classified `already_agreed`, `changed`, `new` or `unverified`, with counts and a
summary. `POST /api/answers` with `{"text": "...", "answers": "..."}` returns the
resolutions with their quotes, the questions still open, any new requests in the
reply, the rebuilt brief sections, the new readiness report and the updated trace.
`GET /api/health` returns `{"status": "ok", "extractor": "stub"}`.

## Layout

```
backend/
  app/verify.py         the quote gate (the hard rule lives here)
  app/locate.py         where a verified quote sits in the text
  app/extract_stub.py   deterministic stand-in for the extraction model
  app/model.py          one provider-agnostic model call, env-configured
  app/priority.py       question priorities and why each one matters
  app/readiness.py      the score and its rubric
  app/criteria.py       proposed acceptance criteria per requirement
  app/trace.py          where every brief line came from
  app/support.py        the model checks: support, contradictions, answers, scope
  app/contradictions.py the contradiction rules that run without a model
  app/scope.py          the agreed brief against a later request
  app/answers.py        the client's reply folded back in
  app/pipeline.py       the review pipeline in one place
  app/schema.py         response models
  app/main.py           FastAPI app: health, review, scope, answers
  tests/                the gate, the locator, the extractor, the roadmap features
frontend/
  src/App.jsx           state, layout, the highlight wiring
  src/components/       composer, summary, readiness, message panel, groups, brief,
                        checklist, questions, trace, acceptance, answers, scope,
                        rejected panel, empty and loading states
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

133 passed.
