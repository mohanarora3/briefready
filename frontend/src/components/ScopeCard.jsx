import React from "react";

const GROUPS = [
  {
    key: "new",
    tone: "bad",
    title: "New",
    hint: "Nothing in the original agreement covers this",
  },
  {
    key: "changed",
    tone: "warn",
    title: "Changed",
    hint: "Rewrites something that was already agreed",
  },
  {
    key: "already_agreed",
    tone: "ok",
    title: "Already agreed",
    hint: "Word for word in the original message, so not new work",
  },
];

export default function ScopeCard({ value, onChange, onCompare, state, report, error }) {
  const busy = state === "loading";
  const byStatus = (status) => (report?.items || []).filter((item) => item.status === status);
  const unverified = byStatus("unverified");

  return (
    <section className="card scope" aria-label="Scope comparison">
      <header className="card-head">
        <div>
          <h2>A later request</h2>
          <p className="card-hint">
            Paste the next thing the client asks for. Each line is compared with the message the
            brief was built from, using the same word-for-word check, so nothing is called new
            or agreed by guesswork.
          </p>
        </div>
      </header>

      <textarea
        className="scope-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        rows={4}
        spellCheck="false"
        placeholder={
          "Can we also add an admin dashboard with sales reports, and make it eight pages " +
          "instead of five?"
        }
        aria-label="A later request from the client"
      />

      <div className="scope-actions">
        <button
          type="button"
          className="btn btn-primary"
          onClick={onCompare}
          disabled={busy || !value.trim()}
        >
          {busy ? "Comparing\u2026" : "Compare with the brief"}
        </button>
        {state === "error" && (
          <p className="composer-error" role="alert">
            {error}
          </p>
        )}
      </div>

      {state === "ready" && report && (
        <div className="scope-result">
          <p className="scope-summary">
            {report.summary}
            {report.counts.needs_approval > 0 && (
              <span className="tag tag-warn scope-approval">
                {report.counts.needs_approval} need approval
              </span>
            )}
          </p>

          <div className="scope-groups">
            {GROUPS.map((group) => {
              const items = byStatus(group.key);
              if (!items.length) return null;
              return (
                <div key={group.key} className={`scope-group scope-${group.tone}`}>
                  <h3>
                    <span className={`dot dot-${group.tone}`} aria-hidden="true" />
                    {group.title}
                    <span className="count">{items.length}</span>
                  </h3>
                  <p className="scope-hint">{group.hint}</p>
                  <ul>
                    {items.map((item) => (
                      <li key={item.id}>
                        <span className="scope-text">{item.text}</span>
                        <span className="scope-reason">{item.reason}</span>
                        {item.against && (
                          <span className="scope-against">
                            Replaces: &ldquo;{item.against}&rdquo;
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>

          {unverified.length > 0 && (
            <p className="scope-unverified">
              {unverified.length} line{unverified.length === 1 ? "" : "s"} were too short to
              check as a quote: {unverified.map((item) => `"${item.text}"`).join(", ")}. They
              are not counted either way.
            </p>
          )}

          <p className="scope-rule">{report.rule}</p>
        </div>
      )}
    </section>
  );
}
