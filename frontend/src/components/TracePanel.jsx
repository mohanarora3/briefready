import React from "react";

const KIND_LABEL = {
  requirement: "from the message",
  gap: "never mentioned",
  answer: "from the reply",
};

export default function TracePanel({ trace, onSelect }) {
  if (!trace?.length) return null;

  return (
    <section className="card trace" aria-label="Where every brief line came from">
      <header className="card-head">
        <div>
          <h2>
            Where this came from
            <span className="count">{trace.length}</span>
          </h2>
          <p className="card-hint">
            Every line in the brief and the checklist traces back to one of two things: a
            sentence the client wrote, or a decision they never mentioned. There is no third
            kind of line, and nothing here is inferred.
          </p>
        </div>
      </header>

      <ul className="trace-list">
        {trace.map((item) => (
          <li key={item.id} className={`trace-row trace-${item.kind}`}>
            <span className={`trace-kind trace-kind-${item.status}`}>
              {KIND_LABEL[item.kind] || item.kind}
            </span>
            <div className="trace-body">
              <p className="trace-label">{item.label}</p>
              {item.kind === "requirement" || item.kind === "answer" ? (
                <button
                  type="button"
                  className="trace-quote"
                  onClick={() => onSelect?.(item)}
                  title="Show this sentence in the message"
                >
                  &ldquo;{item.quote}&rdquo;
                  {item.line ? <span className="trace-line">line {item.line}</span> : null}
                </button>
              ) : (
                <p className="trace-gap">Gap: {item.question}</p>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
