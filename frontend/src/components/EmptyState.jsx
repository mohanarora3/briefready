import React from "react";

const EXPLAINERS = [
  {
    tone: "ok",
    title: "Confirmed",
    body: "What the client actually said. Each line carries the sentence it came from, checked word for word, and highlights in the message when you click it.",
  },
  {
    tone: "warn",
    title: "Unclear",
    body: "Said, but with no criterion you can build or check against: \u201cmodern\u201d, \u201cfast\u201d, \u201cas soon as possible\u201d. Each one comes with the question that makes it testable.",
  },
  {
    tone: "bad",
    title: "Missing",
    body: "Never mentioned at all, checked against a fixed list of decisions a brief needs: budget, dates, revisions, hosting, who signs off.",
  },
];

export default function EmptyState() {
  return (
    <section className="empty-state" aria-label="What you get back">
      <div className="empty-grid">
        {EXPLAINERS.map((item) => (
          <article key={item.title} className={`empty-card empty-${item.tone}`}>
            <h3>
              <span className={`dot dot-${item.tone}`} aria-hidden="true" />
              {item.title}
            </h3>
            <p>{item.body}</p>
          </article>
        ))}
      </div>
      <p className="empty-note">
        No account, no sign-in. Nothing is sent to the client. The brief is a draft you edit
        before you send it.
      </p>
    </section>
  );
}
