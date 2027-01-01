import React from "react";

export default function SourcePanel({
  text,
  segments,
  activeId,
  activeLabel,
  onSelect,
  onClear,
  highlightCount,
}) {
  return (
    <section className={`source ${activeId ? "has-active" : ""}`} aria-label="The client's message">
      <header className="source-head">
        <div>
          <h2>The message</h2>
          <p className="source-sub">
            {highlightCount} highlighted {highlightCount === 1 ? "passage" : "passages"}
            <span className="source-hint">click one to find its claim</span>
          </p>
        </div>
        {activeId && (
          <button type="button" className="btn btn-quiet btn-sm" onClick={onClear}>
            Clear
          </button>
        )}
      </header>

      {activeLabel && (
        <p className="source-active" title={activeLabel}>
          <span className="dot dot-ok" aria-hidden="true" />
          <span className="source-active-text">{activeLabel}</span>
        </p>
      )}

      <div className="source-body">
        <p className="source-text">
          {segments.map((segment, index) =>
            segment.mark ? (
              <mark
                key={index}
                data-mark={segment.mark.id}
                className={`hl hl-${segment.mark.tone} ${segment.mark.id === activeId ? "is-active" : ""}`}
                role="button"
                tabIndex={0}
                aria-pressed={segment.mark.id === activeId}
                aria-label={`Highlighted passage, ${segment.mark.tone === "ok" ? "confirmed" : "unclear"}`}
                onClick={() => onSelect(segment.mark.id)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onSelect(segment.mark.id);
                  }
                }}
              >
                {segment.text}
              </mark>
            ) : (
              <span key={index}>{segment.text}</span>
            )
          )}
        </p>
      </div>
    </section>
  );
}
