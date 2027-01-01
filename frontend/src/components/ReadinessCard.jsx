import React from "react";

function bandClass(band) {
  return band === "ready to build"
    ? "band-ok"
    : band === "partly ready"
      ? "band-warn"
      : "band-bad";
}

function points(value) {
  return Number.isInteger(value) ? value : value.toFixed(1);
}

export default function ReadinessCard({ readiness }) {
  if (!readiness) return null;
  const { score, band, rubric, next_steps: nextSteps, disclaimer } = readiness;

  return (
    <section className="card readiness" aria-label="Brief readiness score">
      <div className="readiness-top">
        <div className="readiness-dial">
          <span className="readiness-num">{score}</span>
          <span className="readiness-of">/ 100</span>
        </div>
        <div className="readiness-copy">
          <h2>
            Brief readiness
            <span className={`band ${bandClass(band)}`}>{band}</span>
          </h2>
          <p className="card-hint">{disclaimer}</p>
        </div>
      </div>

      <table className="rubric">
        <caption>
          The rubric: five lines, fixed weights, and the points each one earned for this
          message.
        </caption>
        <thead>
          <tr>
            <th scope="col">Line</th>
            <th scope="col">What it measured</th>
            <th scope="col" className="rubric-points">
              Points
            </th>
          </tr>
        </thead>
        <tbody>
          {rubric.map((line) => (
            <tr key={line.key}>
              <th scope="row">{line.label}</th>
              <td>
                {line.detail}
                <span className="rubric-fix">{line.fix}</span>
              </td>
              <td className="rubric-points">
                <span className="rubric-earned">{points(line.earned)}</span> / {line.weight}
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th scope="row" colSpan={2}>
              Total
            </th>
            <td className="rubric-points">
              <span className="rubric-earned">{score}</span> / 100
            </td>
          </tr>
        </tfoot>
      </table>

      {nextSteps.length > 0 && (
        <div className="next-steps">
          <h3>What to resolve to raise it</h3>
          <p className="card-hint">
            Each line is scored again as if that question had been answered, so the number is
            the points it is actually worth, not an estimate.
          </p>
          <ol>
            {nextSteps.map((step) => (
              <li key={step.question_id}>
                <span className={`prio prio-${step.priority}`}>{step.priority}</span>
                <span className="next-text">{step.action}</span>
                <span className="next-gain">+{step.gain}</span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
