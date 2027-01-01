import React from "react";

function Tick() {
  return (
    <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true" focusable="false">
      <path
        d="M3 8.5l3.2 3.2L13 4.8"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.9"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

const SUPPORT_LABEL = {
  verified: "model-checked",
  unchecked: "quote only",
  needs_confirmation: "needs confirming",
  rejected: "not supported",
};

export function ConfirmedItem({ id, point, quote, line, active, onSelect, support }) {
  const sameText =
    quote && quote.trim().toLowerCase() === point.trim().toLowerCase();
  return (
    <button
      type="button"
      className={`item item-ok ${active ? "is-active" : ""}`}
      onClick={onSelect}
      aria-pressed={active}
      data-claim={id}
    >
      <span className="item-text">{point}</span>
      {!sameText && quote && <span className="item-quote">{quote}</span>}
      <span className="item-meta">
        <span className="tick">
          <Tick />
          verbatim
        </span>
        {support && (
          <span className={`support support-${support}`} title="The quote is in the message; this says whether it carries the claim">
            {SUPPORT_LABEL[support] || support}
          </span>
        )}
        {line ? <span className="item-line">line {line}</span> : null}
        <span className="item-action">{active ? "showing in the message" : "show in the message"}</span>
      </span>
    </button>
  );
}

export function UnclearItem({ point, reason, question, active, onSelect, highlightable }) {
  return (
    <button
      type="button"
      className={`item item-warn ${active ? "is-active" : ""}`}
      onClick={highlightable ? onSelect : undefined}
      aria-pressed={highlightable ? active : undefined}
      disabled={!highlightable}
      style={!highlightable ? { cursor: "default" } : undefined}
    >
      <span className="item-text">{point}</span>
      <span className="item-reason">{reason}</span>
      {question && (
        <span className="item-ask">
          <span className="ask-label">Ask</span>
          {question}
        </span>
      )}
    </button>
  );
}

export function MissingItem({ item, question }) {
  return (
    <div className="item item-bad item-static">
      <span className="item-text item-cap">{item}</span>
      <span className="item-ask">
        <span className="ask-label">Ask</span>
        {question}
      </span>
    </div>
  );
}
