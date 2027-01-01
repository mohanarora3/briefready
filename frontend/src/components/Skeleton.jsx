import React from "react";

export default function Skeleton() {
  return (
    <div className="skeleton" aria-live="polite" aria-busy="true">
      <p className="skeleton-status">
        Reading the message and checking every quote against it&hellip;
      </p>
      <div className="skeleton-grid">
        <div className="sk sk-source">
          <div className="sk-line w70" />
          <div className="sk-line w95" />
          <div className="sk-line w85" />
          <div className="sk-line w60" />
          <div className="sk-line w90" />
          <div className="sk-line w40" />
        </div>
        <div className="skeleton-groups">
          {[0, 1, 2].map((index) => (
            <div className="sk sk-card" key={index}>
              <div className="sk-line w30" />
              <div className="sk-line w90" />
              <div className="sk-line w75" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
