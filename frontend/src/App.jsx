import React, { useState } from "react";
import { review } from "./api.js";

const SAMPLE_TEXT =
  "Hi, we need a website for our bakery. It should have five pages, one of them a gallery. " +
  "We want it live before Diwali. We will send the photos ourselves. " +
  "Make it look modern and professional.";

function Group({ title, count, tone, children }) {
  return (
    <section className={`group group-${tone}`}>
      <h2>
        {title} <span className="count">{count}</span>
      </h2>
      {children}
    </section>
  );
}

export default function App() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [sample, setSample] = useState(false);
  const [busy, setBusy] = useState(false);
  const [brief, setBrief] = useState("");

  async function onReview() {
    if (!text.trim()) return;
    setBusy(true);
    const { data, sample: isSample } = await review(text);
    setResult(data);
    setSample(isSample);
    setBrief(
      data.brief_sections.map((s) => `${s.heading}\n${s.body}`).join("\n\n")
    );
    setBusy(false);
  }

  return (
    <main>
      <header>
        <h1>BriefReady</h1>
        <p className="sub">
          Paste the message a client sent you. Get back what they actually confirmed,
          what is too vague to build on, and what they never mentioned.
        </p>
      </header>

      <section className="paste">
        <textarea
          value={text}
          onChange={(event) => setText(event.target.value)}
          placeholder={SAMPLE_TEXT}
          rows={6}
          aria-label="Client message"
        />
        <div className="row">
          <button onClick={onReview} disabled={busy || !text.trim()}>
            {busy ? "Reviewing..." : "Review"}
          </button>
          <button className="ghost" onClick={() => setText(SAMPLE_TEXT)}>
            Use sample text
          </button>
        </div>
      </section>

      {sample && (
        <p className="notice">
          Showing bundled sample data: the API is not running, so nothing here came
          from your text.
        </p>
      )}

      {result && (
        <>
          <div className="groups">
            <Group title="Confirmed" count={result.confirmed.length} tone="ok">
              {result.confirmed.length === 0 && <p className="empty">Nothing yet.</p>}
              <ul>
                {result.confirmed.map((point, index) => (
                  <li key={index}>
                    <p className="point">{point.point}</p>
                    <blockquote>{point.quote}</blockquote>
                  </li>
                ))}
              </ul>
            </Group>

            <Group title="Unclear" count={result.unclear.length} tone="warn">
              {result.unclear.length === 0 && <p className="empty">Nothing yet.</p>}
              <ul>
                {result.unclear.map((point, index) => (
                  <li key={index}>
                    <p className="point">{point.point}</p>
                    <p className="reason">{point.reason}</p>
                    {point.question && <p className="ask">Ask: {point.question}</p>}
                  </li>
                ))}
              </ul>
            </Group>

            <Group title="Missing" count={result.missing.length} tone="bad">
              {result.missing.length === 0 && <p className="empty">Nothing missing.</p>}
              <ul>
                {result.missing.map((item, index) => (
                  <li key={index}>
                    <p className="point">{item.item}</p>
                  </li>
                ))}
              </ul>
            </Group>
          </div>

          <section className="brief">
            <h2>Brief</h2>
            <p className="hint">Edit anything here before you send it.</p>
            <textarea
              value={brief}
              onChange={(event) => setBrief(event.target.value)}
              rows={10}
              aria-label="Editable brief"
            />
          </section>

          <section className="checklist">
            <h2>Deliverables</h2>
            <ul>
              {result.deliverables.map((item, index) => (
                <li key={index}>
                  <label>
                    <input type="checkbox" defaultChecked={item.status === "confirmed"} />
                    <span>{item.item}</span>
                  </label>
                </li>
              ))}
            </ul>
          </section>

          <section className="questions">
            <h2>Questions to send</h2>
            <ol>
              {result.questions.map((question, index) => (
                <li key={index}>{question}</li>
              ))}
            </ol>
          </section>

          <p className="meta">
            Extractor: {result.meta.extractor} · {result.meta.claims_seen} claims seen,{" "}
            {result.meta.claims_rejected} rejected by the quote check.
          </p>
        </>
      )}
    </main>
  );
}
