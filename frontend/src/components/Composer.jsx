import React, { useRef } from "react";
import { SAMPLES } from "../samples.js";

export default function Composer({ text, onChange, onReview, onSample, onClear, busy, error }) {
  const areaRef = useRef(null);

  function onKeyDown(event) {
    if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
      event.preventDefault();
      onReview();
    }
  }

  const words = text.trim() ? text.trim().split(/\s+/).length : 0;

  return (
    <section className="composer" aria-labelledby="paste-label">
      <div className="composer-head">
        <label id="paste-label" htmlFor="client-text">
          The client&rsquo;s message
        </label>
        <span className="composer-meta">
          {words ? `${words} words` : "Paste it exactly as they sent it"}
        </span>
      </div>

      <textarea
        id="client-text"
        ref={areaRef}
        value={text}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={onKeyDown}
        rows={6}
        spellCheck="false"
        placeholder={
          "Hi, we need a website for our bakery. Five pages, one a gallery. " +
          "Live before Diwali. We'll send photos. Make it look modern and professional."
        }
      />

      <div className="composer-foot">
        <div className="samples">
          <span className="samples-label">Try a sample</span>
          {SAMPLES.map((sample) => (
            <button
              key={sample.id}
              type="button"
              className="chip"
              onClick={() => onSample(sample)}
              title={sample.blurb}
            >
              {sample.label}
            </button>
          ))}
        </div>

        <div className="composer-actions">
          {text && (
            <button type="button" className="btn btn-quiet" onClick={onClear}>
              Clear
            </button>
          )}
          <button
            type="button"
            className="btn btn-primary"
            onClick={onReview}
            disabled={busy || !text.trim()}
          >
            {busy ? "Reviewing\u2026" : "Review the message"}
          </button>
        </div>
      </div>

      {error && (
        <p className="composer-error" role="alert">
          {error}{" "}
          <button type="button" className="link" onClick={onReview}>
            Try again
          </button>
        </p>
      )}
    </section>
  );
}
