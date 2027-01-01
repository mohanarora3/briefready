"""Where every brief item and checklist item came from.

Traceability answers one question per line: why is this in the brief? There are
only two honest answers, and both are recorded here:

* a quote from the client's message, with the sentence and its position, or
* a gap - a decision the message never mentions, which is in the brief because
  it is still missing, not because the client said it.

Nothing is ever listed as coming from the message without a quote that the gate
already confirmed, so this panel cannot disagree with the confirmed group.
"""

from __future__ import annotations

from .schema import ConfirmedPoint, MissingItem, TraceItem


def line_of(text: str, index: int | None) -> int | None:
    """The 1-based line a character sits on, for showing a position in the text."""
    if index is None or index < 0 or not text:
        return None
    return text[:index].count("\n") + 1


def trace_items(
    text: str,
    confirmed: list[ConfirmedPoint],
    missing: list[MissingItem],
) -> list[TraceItem]:
    """One entry per requirement and per gap, in brief order."""
    items: list[TraceItem] = []

    for point in confirmed:
        items.append(
            TraceItem(
                id=point.id or "req",
                label=point.point,
                kind="requirement",
                status="confirmed",
                source="message",
                quote=point.quote,
                span=point.span,
                line=point.line,
            )
        )

    for gap in missing:
        items.append(
            TraceItem(
                id=gap.id or "gap",
                label=gap.item,
                kind="gap",
                status="unresolved",
                source="gap",
                quote="",
                span=None,
                line=None,
                question=gap.question,
            )
        )

    return items
