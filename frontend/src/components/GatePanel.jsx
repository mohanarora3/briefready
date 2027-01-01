import React from "react";

export default function GatePanel({ rejected, rule, seen, rejectedFromUnclear }) {
  return (
    <section className="card gate" id="gate-log" aria-label="Claims rejected by the quote gate">
      <header className="card-head">
        <div>
          <h2>
            Rejected by the quote gate
            <span className="count">{rejected.length}</span>
          </h2>
          <p className="card-hint">
            These claims were proposed for this message and refused, because their quote is
            not in the text word for word. They are kept here instead of being shown as
            confirmed.
          </p>
        </div>
        <span className="gate-tally">
          {seen} checked
          <br />
          {rejected.length} rejected
        </span>
      </header>

      {rejected.length === 0 ? (
        <p className="empty">Nothing was rejected: every proposed claim quoted the message exactly.</p>
      ) : (
        <ul className="gate-list">
          {rejected.map((claim, index) => (
            <li key={`${claim.point}-${index}`}>
              <p className="gate-point">{claim.point}</p>
              <p className="gate-quote">
                <span className="gate-quote-label">Proposed quote</span>
                <span className="gate-quote-text">&ldquo;{claim.quote}&rdquo;</span>
              </p>
              <p className="gate-why">
                <span className="tag tag-bad">not in the message</span>
                {claim.reason}
              </p>
            </li>
          ))}
        </ul>
      )}

      <p className="gate-rule">{rule}</p>
      {rejectedFromUnclear > 0 && (
        <p className="gate-note">
          These also appear in the unclear group as points to ask about, since the claim may
          still be true. It just is not proven by the message.
        </p>
      )}
    </section>
  );
}
