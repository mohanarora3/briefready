"""A deterministic stand-in for the extraction model.

There is no model call yet. Everything here is plain Python, so the pipeline
(candidate claims -> quote gate -> brief) is real and testable before any
provider is wired in:

1. `candidates(text)` proposes claims, each carrying the span it says it came
   from. Sentences are quoted verbatim, and one candidate is deliberately
   paraphrased so the gate has something to reject.
2. `vague_points(text)` finds wording that cannot be tested, names the term and
   asks the question that would make it testable.
3. `missing_decisions(text)` walks a fixed checklist of the decisions a project
   brief needs and reports the ones the text never addresses.

Replace `candidates` with a model call later; the gate and the response shape
do not change.
"""

from __future__ import annotations

import re

from .verify import Candidate

# A real client message can run long; the cap only stops runaway input.
MAX_CANDIDATES = 40

_LIST_MARKER = re.compile(r"^\s*(?:[-*•·]|\d+[.)])\s+")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")

# Terms that cannot be built or checked. Each one carries the question that
# turns it into something testable. Matching is on whole words, so "fast" does
# not fire inside "breakfast".
VAGUE_TERMS: list[tuple[str, str]] = [
    ("modern", 'What does "modern" mean here - which two sites or styles should it look like?'),
    ("professional", 'What would make it look "professional" to you - a reference site or two?'),
    ("clean", 'What does "clean" mean in practice - fewer sections, more space, simpler type?'),
    ("fast", 'How fast is "fast" - a page load target in seconds, or a specific action?'),
    ("user-friendly", "Which task should a first-time visitor finish without any help?"),
    ("user friendly", "Which task should a first-time visitor finish without any help?"),
    ("easy to use", "Which task should a first-time visitor finish without any help?"),
    ("as soon as possible", "What is the actual date you need this by?"),
    ("asap", "What is the actual date you need this by?"),
    ("reasonable", "What number would count as reasonable for this?"),
    ("nice", "What specifically should look or work differently from what you have now?"),
    ("good looking", "Which site should it look as good as?"),
    ("attractive", "Which site should it look as good as?"),
    ("simple", "Which parts can be cut, and which must stay?"),
    ("soon", "What is the actual date?"),
    ("better", "Better than what, and measured how?"),
    ("similar to", "Which site exactly, and which parts of it?"),
    ("etc", "What else, listed out?"),
    ("a few", "How many exactly?"),
    ("some", "How many exactly?"),
    ("lots of", "How many exactly?"),
    ("high quality", "What would you check to decide it is high quality?"),
]

# (label, keywords that would settle it, the question to send the client)
DECISION_CHECKLIST: list[tuple[str, tuple[str, ...], str]] = [
    (
        "pages and screens",
        ("page", "pages", "screen", "screens", "homepage", "home page", "dashboard", "layout"),
        "Which pages or screens do you want, and what goes on each one?",
    ),
    (
        "features",
        ("feature", "features", "login", "sign up", "signup", "payment", "search", "form",
         "chat", "booking", "upload", "filter", "cart", "checkout", "ordering", "blog",
         "newsletter", "reviews"),
        "Which features are in scope for the first version, and which can wait?",
    ),
    (
        "content ownership",
        ("content", "copy", "text", "photos", "images", "logo", "wording", "we will write",
         "i will write", "you write"),
        "Who writes and supplies the text and images, and by when?",
    ),
    (
        "dates",
        ("deadline", "launch", "before ", "by ", "week", "month", "january", "february",
         "march", "april", "may", "june", "july", "august", "september", "october",
         "november", "december", "date", "go live"),
        "What is the deadline, and is a launch date already fixed?",
    ),
    (
        "definition of done",
        ("acceptance", "handover", "done means", "finished means", "final version",
         "complete when", "approved version"),
        "What has to be true for you to call this finished?",
    ),
    (
        "budget",
        ("budget", "rupees", "inr", "rs", "usd", "$", "pay", "cost", "price", "quote"),
        "What is the budget, and how are the payments split?",
    ),
    (
        "revisions",
        ("revision", "revisions", "feedback round", "iterations", "rounds of changes",
         "changes included"),
        "How many rounds of changes are included before extra work is charged?",
    ),
    (
        "hosting and domain",
        ("hosting", "host", "domain", "server", "deploy", "aws", "vercel", "netlify",
         "render", "cpanel", "cloudflare"),
        "Who buys and manages the hosting and the domain, and are they already paid for?",
    ),
    (
        "accessibility",
        ("accessib", "a11y", "screen reader", "wcag", "contrast", "keyboard", "alt text"),
        "Does it need to meet an accessibility standard, and will anyone test it with a screen reader?",
    ),
    (
        "analytics",
        ("analytics", "tracking", "metrics", "ga4", "google analytics", "events to track",
         "measure", "report"),
        "Which analytics or tracking do you want, and what exactly has to be measured?",
    ),
    (
        "who signs off",
        ("signs off", "sign off", "sign-off", "approver", "stakeholder", "approve",
         "who approves"),
        "Who signs this off, and does anyone else need to approve it before launch?",
    ),
]


def _term_pattern(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", re.IGNORECASE)


_VAGUE_PATTERNS = [(term, question, _term_pattern(term)) for term, question in VAGUE_TERMS]


def split_sentences(text: str) -> list[str]:
    """Split pasted text into sentence-sized units.

    Handles full stops, question and exclamation marks, semicolons, newlines and
    list markers ("-", "*", "1."), and leaves decimals like 5.5 alone.

    Semicolons split a line only when the line holds a list of them (two or
    more); a single semicolon inside prose stays part of the sentence, so a
    quote does not come back as a fragment.
    """
    chunks: list[str] = []
    for line in (text or "").replace("\r\n", "\n").split("\n"):
        line = _LIST_MARKER.sub("", line).strip()
        if not line:
            continue
        pieces = line.split(";") if line.count(";") >= 2 else [line]
        for piece in pieces:
            for part in _SENTENCE_BREAK.split(piece):
                part = part.strip(" \t-*•·;")
                if part:
                    chunks.append(part)
    return chunks


def candidates(text: str) -> list[Candidate]:
    """Propose claims. One of them is a paraphrase on purpose."""
    found: list[Candidate] = []
    for sentence in split_sentences(text):
        # Three words is the gate's own minimum, and a short sentence is often the
        # most specific one in the message: "Launch 15 March." or "Budget 2.5 lakh."
        if len(sentence.split()) < 3:
            continue
        if _vague_terms_in(sentence):
            continue
        found.append(Candidate(point=sentence, quote=sentence))
        if len(found) >= MAX_CANDIDATES:
            break

    # Deliberately not word for word: this is what a lazy extractor produces,
    # and the gate must refuse to confirm it.
    if found:
        found.append(
            Candidate(
                point="The client wants a modern, professional design.",
                quote="The client wants a modern professional design.",
            )
        )
    return found


def _vague_terms_in(sentence: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    for term, question, pattern in _VAGUE_PATTERNS:
        if pattern.search(sentence):
            if not any(term == seen for seen, _ in hits):
                hits.append((term, question))
    return hits


def vague_points_detailed(text: str) -> list[tuple[str, str, str, list[str]]]:
    """Sentences with untestable wording, as (point, reason, question, terms).

    The terms are kept so the interface can say why this sentence matters
    without parsing them back out of the reason.
    """
    points: list[tuple[str, str, str, list[str]]] = []
    for sentence in split_sentences(text):
        hits = _vague_terms_in(sentence)
        if not hits:
            continue
        terms = [term for term, _ in hits]
        quoted = ", ".join(f'"{term}"' for term in terms)
        reason = f"{quoted} cannot be tested: there is no criterion to build or check against."
        question = hits[0][1]
        if len(hits) > 1:
            question = " ".join(q for _, q in hits)
        points.append((sentence, reason, question, terms))
    return points


def vague_points(text: str) -> list[tuple[str, str, str]]:
    """Sentences with untestable wording, as (point, reason, question)."""
    return [(point, reason, question) for point, reason, question, _ in vague_points_detailed(text)]


def mentions(text: str, keyword: str) -> bool:
    """Whether a keyword is mentioned, matched from a word boundary.

    A plain substring test is wrong for short keywords: "rs" is inside
    "ourselves" and "pay" is inside "paypal". Matching from a word boundary keeps
    "accessib" working as a prefix for "accessibility" while stopping "rs" from
    closing the budget decision by accident.
    """
    stripped = (keyword or "").strip()
    if not stripped:
        return False
    return bool(re.search(r"(?<![\w-])" + re.escape(stripped), (text or "").casefold()))


# Words that mean the decision was raised and not made. Closing a gap is the
# dangerous direction - it hides a question the developer needed to ask - so a
# sentence carrying one of these never settles a decision, however many keywords
# it contains.
NEGATION_MARKERS = (
    "not decided",
    "not sure",
    "not confirmed",
    "not fixed",
    "not final",
    "not yet",
    "do not know",
    "don't know",
    "dont know",
    "no idea",
    "unknown",
    "unclear",
    "undecided",
    "tbd",
    "to be decided",
    "to be confirmed",
    "to be discussed",
    "we will confirm",
    "will confirm",
    "we'll confirm",
    "will decide",
    "we'll decide",
    "discuss later",
    "decide later",
    "confirm later",
    "let you know",
    "pending",
    "maybe",
    "perhaps",
    "we'll see",
    "we will see",
    "later",
    "no budget",
    "no deadline",
    "whenever",
    "sometime",
    "asap",
    "soon",
    "eventually",
)


# Keywords that are only a hint: they close a decision only when the sentence
# also carries a strong signal (a number, a month, or a stronger keyword). This
# is what stops "product launch" from closing dates and "the layout is designed
# for 1440 pixel screens" from closing pages.
WEAK_KEYWORDS: dict[str, tuple[str, ...]] = {
    "pages and screens": ("layout", "screen", "screens", "dashboard"),
    "dates": ("launch", "date", "week", "month", "before", "by", "go live", "live"),
    "accessibility": ("keyboard", "alt text"),
    "budget": ("quote", "pay", "cost", "price"),
    "features": ("form", "reviews", "newsletter", "blog"),
}

# A date is a date when it names one.
MONTHS = (
    "january", "february", "march", "april", "may", "june", "july", "august",
    "september", "october", "november", "december", "jan", "feb", "mar", "apr",
    "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "diwali", "holi",
    "eid", "christmas", "navratri", "dussehra", "ramadan", "new year", "onam",
    "pongal", "baisakhi", "rakhi",
)

QUESTION_STARTS = (
    "can you", "could you", "would you", "do you", "are you", "will you",
    "is there", "are there", "what", "when", "where", "which", "who", "why",
    "how",
)


def _is_question(sentence: str) -> bool:
    """A question asks for something; it does not commit to it."""
    lowered = (sentence or "").strip().casefold()
    return lowered.endswith("?") or lowered.startswith(QUESTION_STARTS)


def _has_date_signal(sentence: str) -> bool:
    lowered = (sentence or "").casefold()
    if any(month in lowered for month in MONTHS):
        return True
    return any(character.isdigit() for character in lowered)


def _strong_hit(sentence: str, label: str, keywords: tuple[str, ...]) -> bool:
    """Whether this sentence closes the decision, not merely mentions it."""
    weak = WEAK_KEYWORDS.get(label, ())
    matched = [keyword for keyword in keywords if mentions(sentence, keyword)]
    if not matched:
        return False
    strong = [keyword for keyword in matched if keyword not in weak]
    if strong:
        return True
    # Only weak keywords matched: one of them needs a strong signal beside it.
    if label == "dates":
        return _has_date_signal(sentence)
    if label == "pages and screens":
        # A number only counts as a page count when it is attached to "page".
        # "designed for 1440 pixel screens" is a description, not a decision.
        return bool(re.search(r"\b\d+\s*(?:web\s*)?pages?\b", sentence, re.IGNORECASE))
    return False


def _defers_or_negates(sentence: str) -> bool:
    lowered = (sentence or "").casefold()
    return any(marker in lowered for marker in NEGATION_MARKERS)


def _settles(text: str, label: str, keywords: tuple[str, ...]) -> bool:
    """Whether some sentence both mentions the decision and actually makes it.

    A keyword in "Budget is not decided, we will confirm later" is a mention, not
    a decision, so it does not close the gap.
    """
    for sentence in split_sentences(text):
        if _is_question(sentence) or _defers_or_negates(sentence):
            continue
        if _strong_hit(sentence, label, keywords):
            return True
    return False


def missing_decisions(text: str) -> list[tuple[str, str]]:
    """Checklist items the text never decides, as (label, question)."""
    missing: list[tuple[str, str]] = []
    for label, keywords, question in DECISION_CHECKLIST:
        if not _settles(text, label, keywords):
            missing.append((label, question))
    return missing
