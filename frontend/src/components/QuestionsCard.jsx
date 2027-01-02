import React from "react";

const PRIORITIES = [
  { key: "critical", label: "Critical", hint: "Development cannot start safely without these" },
  { key: "important", label: "Important", hint: "These change what gets built, or how much work it is" },
  { key: "optional", label: "Optional", hint: "Worth asking, not blocking" },
];

export default function QuestionsCard({ questions, onCopy, copied, categoryNote }) {
  const details = questions || [];
  const total = details.length;

  return (
    <section className="card questions" aria-label="Questions to send the client">
      <header className="card-head">
        <div>
          <h2>
            Questions to send
            <span className="count">{total}</span>
          </h2>
          <p className="card-hint">
            One per gap, sorted by priority, each with the line that says why it matters.
            Answering these is what turns the message into a brief.
          </p>
          {categoryNote ? <p className="card-hint category-note">{categoryNote}</p> : null}
        </div>
        <div className="card-actions">
          <button type="button" className="btn btn-quiet btn-sm" onClick={onCopy}>
            {copied ? "Copied" : "Copy questions"}
          </button>
        </div>
      </header>

      {PRIORITIES.map((priority) => {
        const items = details.filter((question) => question.priority === priority.key);
        if (!items.length) return null;
        return (
          <div key={priority.key} className="question-group">
            <h3 className="question-group-head">
              <span className={`prio prio-${priority.key}`}>{priority.label}</span>
              <span className="count">{items.length}</span>
              <span className="question-group-hint">{priority.hint}</span>
            </h3>
            <ol className="question-list">
              {items.map((question) => (
                <li key={question.id}>
                  <span className="question-text">{question.question}</span>
                  <span className="question-why">{question.why}</span>
                </li>
              ))}
            </ol>
          </div>
        );
      })}
    </section>
  );
}
