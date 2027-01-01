import React from "react";

export default function BriefCard({ title, sections, onChange, onCopy, onDownload, copied }) {
  return (
    <section className="card brief" aria-label="Draft brief">
      <header className="card-head">
        <div>
          <h2>{title}</h2>
          <p className="card-hint">Edit anything here. The words are yours to change.</p>
        </div>
        <div className="card-actions">
          <button type="button" className="btn btn-quiet btn-sm" onClick={onCopy}>
            {copied ? "Copied" : "Copy brief"}
          </button>
          <button type="button" className="btn btn-quiet btn-sm" onClick={onDownload}>
            Download .md
          </button>
        </div>
      </header>

      <div className="brief-sections">
        {sections.map((section, index) => (
          <div className="brief-section" key={section.heading}>
            <label htmlFor={`brief-${index}`}>{section.heading}</label>
            <textarea
              id={`brief-${index}`}
              value={section.body}
              onChange={(event) => onChange(index, event.target.value)}
              rows={Math.min(12, Math.max(3, section.body.split("\n").length + 1))}
              spellCheck="false"
            />
          </div>
        ))}
      </div>
    </section>
  );
}
