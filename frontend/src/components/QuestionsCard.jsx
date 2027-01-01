import React from "react";

export default function QuestionsCard({ questions, onCopy, copied }) {
  return (
    <section className="card questions" aria-label="Questions to send the client">
      <header className="card-head">
        <div>
          <h2>Questions to send</h2>
          <p className="card-hint">
            One per gap. Answering these is what turns the message into a brief.
          </p>
        </div>
        <div className="card-actions">
          <button type="button" className="btn btn-quiet btn-sm" onClick={onCopy}>
            {copied ? "Copied" : "Copy questions"}
          </button>
        </div>
      </header>
      <ol>
        {questions.map((question, index) => (
          <li key={`${question}-${index}`}>{question}</li>
        ))}
      </ol>
    </section>
  );
}
