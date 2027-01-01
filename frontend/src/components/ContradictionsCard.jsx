import React from "react";

const SEVERITY_HINT = {
  high: "The build cannot start until this is settled",
  medium: "It changes the work",
  low: "A wording clash worth clearing up",
};

export default function ContradictionsCard({ contradictions }) {
  if (!contradictions?.length) return null;

  return (
    <section className="card contradictions" aria-label="Contradictions between confirmed requirements">
      <header className="card-head">
        <div>
          <h2>
            Two things cannot both be true
            <span className="count">{contradictions.length}</span>
          </h2>
          <p className="card-hint">
            These pairs are both confirmed by a quote, and read plainly they cannot both hold.
            Each one comes with the question that settles it. Nothing here is a guess about
            intent: it is two sentences the client wrote.
          </p>
        </div>
      </header>

      <ul className="contradiction-list">
        {contradictions.map((item, index) => (
          <li key={`${item.a}-${index}`} className={`contradiction contradiction-${item.severity}`}>
            <span className={`prio prio-${item.severity === "high" ? "critical" : "important"}`}>
              {item.severity}
            </span>
            <div className="contradiction-body">
              <p className="contradiction-pair">
                <span>{item.a}</span>
                <span className="contradiction-vs">against</span>
                <span>{item.b}</span>
              </p>
              {item.reason && <p className="contradiction-reason">{item.reason}</p>}
              <p className="contradiction-ask">
                <span className="ask-label">Ask</span>
                {item.question}
              </p>
              <p className="contradiction-hint">{SEVERITY_HINT[item.severity] || ""}</p>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
