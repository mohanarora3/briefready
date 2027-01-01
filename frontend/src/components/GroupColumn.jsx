import React from "react";

export default function GroupColumn({ tone, title, count, hint, empty, children }) {
  const items = React.Children.toArray(children);
  return (
    <section className={`group group-${tone}`} aria-label={title}>
      <header className="group-head">
        <h2>
          <span className={`dot dot-${tone}`} aria-hidden="true" />
          {title}
          <span className="count">{count}</span>
        </h2>
        <p className="group-hint">{hint}</p>
      </header>
      {items.length ? <div className="group-list">{items}</div> : <p className="empty">{empty}</p>}
    </section>
  );
}
