import React from "react";

export default function Summary({ confirmed, unclear, missing, rejected, onJumpToGate }) {
  return (
    <div className="summary" aria-live="polite">
      <div className="stat stat-ok">
        <span className="stat-num">{confirmed}</span>
        <span className="stat-label">Confirmed</span>
        <span className="stat-note">quoted word for word</span>
      </div>
      <div className="stat stat-warn">
        <span className="stat-num">{unclear}</span>
        <span className="stat-label">Unclear</span>
        <span className="stat-note">no testable criterion</span>
      </div>
      <div className="stat stat-bad">
        <span className="stat-num">{missing}</span>
        <span className="stat-label">Missing</span>
        <span className="stat-note">never mentioned</span>
      </div>
      <div className="summary-side">
        <p>
          Click any confirmed line to see the sentence it came from highlighted in the
          message.
        </p>
        {rejected > 0 && (
          <button type="button" className="gate-chip" onClick={onJumpToGate}>
            <span className="gate-chip-num">{rejected}</span>
            {rejected === 1 ? "claim rejected by the quote gate" : "claims rejected by the quote gate"}
            <span aria-hidden="true">&rarr;</span>
          </button>
        )}
      </div>
    </div>
  );
}
