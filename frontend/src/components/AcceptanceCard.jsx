import React from "react";

export default function AcceptanceCard({ acceptance, onSelect }) {
  if (!acceptance?.length) return null;

  return (
    <section className="card acceptance" aria-label="Proposed acceptance criteria">
      <header className="card-head">
        <div>
          <h2>
            Acceptance criteria
            <span className="count">{acceptance.length}</span>
          </h2>
          <p className="card-hint">
            Testable conditions for each confirmed requirement, so anyone can check whether it
            is done. Every one is <strong>proposed</strong>: the client has not agreed to them
            yet, so send them with the questions.
          </p>
        </div>
        <span className="tag tag-warn">proposed</span>
      </header>

      <ul className="criteria-list">
        {acceptance.map((group) => (
          <li key={group.id} className="criteria-group">
            <button
              type="button"
              className="criteria-head"
              onClick={() => onSelect?.(group.id)}
              title="Show the sentence this requirement came from"
            >
              <span className="criteria-req">{group.requirement}</span>
              <span className="criteria-quote">&ldquo;{group.quote}&rdquo;</span>
            </button>
            <ol className="criteria-items">
              {group.criteria.map((criterion) => (
                <li key={criterion}>{criterion}</li>
              ))}
            </ol>
          </li>
        ))}
      </ul>
    </section>
  );
}
