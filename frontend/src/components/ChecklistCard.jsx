import React from "react";

export default function ChecklistCard({ deliverables, checked, onToggle }) {
  const done = deliverables.filter((_, index) => checked.has(index)).length;
  return (
    <section className="card checklist" aria-label="Deliverables checklist">
      <header className="card-head">
        <div>
          <h2>Deliverables</h2>
          <p className="card-hint">
            {done} of {deliverables.length} settled. Items still to be decided are marked.
          </p>
        </div>
      </header>
      <ul>
        {deliverables.map((item, index) => (
          <li key={`${item.item}-${index}`} className={checked.has(index) ? "is-done" : ""}>
            <label>
              <input
                type="checkbox"
                checked={checked.has(index)}
                onChange={() => onToggle(index)}
              />
              <span className="check-text">{item.item}</span>
              {item.status === "unconfirmed" && <span className="tag tag-warn">to decide</span>}
            </label>
          </li>
        ))}
      </ul>
    </section>
  );
}
