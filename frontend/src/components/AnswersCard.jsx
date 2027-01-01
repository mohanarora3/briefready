import React from "react";

export default function AnswersCard({ value, onChange, onSubmit, state, result, error, scoreBefore }) {
  const busy = state === "loading";
  return (
    <section className="card answers" aria-label="The client's reply">
      <header className="card-head">
        <div>
          <h2>The client&rsquo;s reply</h2>
          <p className="card-hint">
            Paste what they send back to the questions. Every decision the reply settles is
            marked resolved, with the sentence that settles it quoted from the reply, and the
            brief is rebuilt with it. Anything the reply adds beyond the questions is shown as
            a scope change, not as an answer.
          </p>
        </div>
      </header>

      <textarea
        className="answers-input"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        rows={5}
        spellCheck="false"
        placeholder={
          "Budget is 60,000 rupees for the first version. Hosting is on Vercel and we already " +
          "pay for the domain. Our director Priya signs off."
        }
        aria-label="The client's replies, pasted as-is"
      />

      <div className="answers-actions">
        <button
          type="button"
          className="btn btn-primary"
          onClick={onSubmit}
          disabled={busy || !value.trim()}
        >
          {busy ? "Folding the reply in\u2026" : "Fold the reply into the brief"}
        </button>
        {state === "error" && (
          <p className="composer-error" role="alert">
            {error}
          </p>
        )}
      </div>

      {state === "ready" && result && (
        <div className="answers-result">
          <p className="answers-score">
            Readiness <strong>{scoreBefore}</strong> &rarr; <strong>{result.readiness.score}</strong>
            <span className="answers-score-note">
              {result.resolutions.length} decision
              {result.resolutions.length === 1 ? "" : "s"} settled by the reply
            </span>
          </p>

          {result.resolutions.length > 0 ? (
            <ul className="resolution-list">
              {result.resolutions.map((item) => (
                <li key={item.id}>
                  <span className="resolution-decision">{item.decision}</span>
                  <span className="resolution-quote">&ldquo;{item.answer}&rdquo;</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="empty">
              The reply did not settle any of the open decisions. Nothing was marked resolved.
            </p>
          )}

          {result.new_requests.length > 0 && (
            <div className="answers-new">
              <h3>Also in the reply, outside the questions</h3>
              <ul>
                {result.new_requests.map((item) => (
                  <li key={item.id}>
                    <span className="tag tag-warn">needs approval</span>
                    {item.text}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {result.still_open.filter((question) => question.note).length > 0 && (
            <div className="answers-notes">
              <h3>Kept open on purpose</h3>
              <ul>
                {result.still_open
                  .filter((question) => question.note)
                  .map((question) => (
                    <li key={question.id}>
                      <span className="answers-note-item">{question.item}</span>
                      <span className="answers-note-text">{question.note}</span>
                    </li>
                  ))}
              </ul>
            </div>
          )}

          <p className="answers-open">
            {result.still_open.length} question
            {result.still_open.length === 1 ? "" : "s"} still open. The brief above has been
            rebuilt with the answers.
            {result.validation_note ? ` ${result.validation_note}` : ""}
          </p>
        </div>
      )}
    </section>
  );
}
