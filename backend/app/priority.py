"""Priority for every question BriefReady asks.

Three levels, and what each one means in the interface:

* **critical** - development cannot start on a safe footing until it is answered.
* **important** - it changes what gets built, or how much work it is.
* **optional** - worth asking, but the first version can ship without it.

The mapping is a product opinion written down in code, not a model call, so the
same message always gets the same priorities and a reader can check them.
"""

from __future__ import annotations

PRIORITY_ORDER = {"critical": 0, "important": 1, "optional": 2}
PRIORITY_LABEL = {"critical": "Critical", "important": "Important", "optional": "Optional"}

# Every decision from extract_stub.DECISION_CHECKLIST, with its priority.
DECISION_PRIORITY: dict[str, str] = {
    "pages and screens": "critical",
    "features": "critical",
    "dates": "critical",
    "definition of done": "critical",
    "budget": "important",
    "content ownership": "important",
    "who signs off": "important",
    "hosting and domain": "important",
    "revisions": "important",
    "accessibility": "optional",
    "analytics": "optional",
}

# One line per decision: why answering it matters to the build.
DECISION_WHY: dict[str, str] = {
    "pages and screens": "Without the screens agreed, every estimate is a guess and the first build is the wrong shape.",
    "features": "The feature list is the scope: while it is open, the work has no edge and nothing can be called extra.",
    "dates": "A date that is not fixed cannot be planned against, so every deadline conversation restarts.",
    "definition of done": "If finished is not defined, the last week is an argument instead of a handover.",
    "budget": "The budget decides what is in the first version and what waits.",
    "content ownership": "Text and images nobody has agreed to supply are the most common reason a launch slips.",
    "who signs off": "Work approved by the wrong person gets redone, so the approver has to be named before the build.",
    "hosting and domain": "Hosting and the domain need an owner, or the site has nowhere to go live.",
    "revisions": "Without a number of rounds, every later change is free work or a fight.",
    "accessibility": "Cheap to plan for and expensive to retrofit, but the first version can ship without a formal standard.",
    "analytics": "Useful for judging the launch, and it can be added after the first version if the client agrees.",
}

# Vague wording, grouped by what kind of ambiguity it is. The group decides the
# priority and the line that says why it matters.
VAGUE_GROUPS: dict[str, tuple[str, ...]] = {
    "design": (
        "modern", "professional", "clean", "good looking", "attractive", "nice",
    ),
    "comparison": ("better", "similar to", "high quality", "reasonable"),
    "usability": ("user-friendly", "user friendly", "easy to use", "simple"),
    "speed": ("fast",),
    "date": ("as soon as possible", "asap", "soon"),
    "quantity": ("a few", "some", "lots of"),
    "scope": ("etc",),
}

VAGUE_GROUP_PRIORITY: dict[str, str] = {
    "design": "important",
    "comparison": "important",
    "usability": "important",
    "speed": "important",
    "date": "critical",
    "quantity": "important",
    "scope": "optional",
}

VAGUE_GROUP_WHY: dict[str, str] = {
    "design": "A design word with no reference cannot be built to or checked, so the first draft gets judged against something nobody wrote down.",
    "comparison": "A comparison with nothing to compare to cannot be checked at handover.",
    "usability": "A usability claim with no task named cannot be verified by anyone.",
    "speed": "Speed with no number cannot be tested, so nobody can say whether it was met.",
    "date": "A date that is not fixed cannot be planned against, and it decides the whole schedule.",
    "quantity": "An amount with no number leaves the size of the work unknown.",
    "scope": "An open list means the scope has no edge.",
}

GATE_PRIORITY = "important"
GATE_WHY = (
    "The extractor proposed this and the message does not contain it word for word. "
    "If it is real it is a requirement; if not, it is a guess and has to go."
)

_VAGUE_TERM_GROUP = {term: group for group, terms in VAGUE_GROUPS.items() for term in terms}


def vague_group(term: str) -> str:
    """The group a vague term belongs to ("design", "date", ...)."""
    return _VAGUE_TERM_GROUP.get(term, "design")


def vague_priority(terms: list[str]) -> str:
    """The highest priority among the vague terms found in one sentence."""
    priorities = [VAGUE_GROUP_PRIORITY.get(vague_group(term), "important") for term in terms]
    if not priorities:
        return "important"
    return min(priorities, key=lambda p: PRIORITY_ORDER.get(p, 1))


def vague_why(terms: list[str]) -> str:
    """One line saying why the wording in this sentence matters."""
    if not terms:
        return VAGUE_GROUP_WHY["design"]
    return VAGUE_GROUP_WHY.get(vague_group(terms[0]), VAGUE_GROUP_WHY["design"])


def sort_key(priority: str, position: int) -> tuple[int, int]:
    """Order questions by priority, then by where they appeared."""
    return (PRIORITY_ORDER.get(priority, 1), position)
