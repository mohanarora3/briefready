import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { compareScope, foldAnswers, review } from "./api.js";
import { SAMPLES } from "./samples.js";
import { buildSegments, lineOf } from "./lib/highlight.js";
import { briefMarkdown, downloadText, questionsToText, sectionsToText } from "./lib/markdown.js";
import { useCopy } from "./lib/useCopy.js";
import Composer from "./components/Composer.jsx";
import Summary from "./components/Summary.jsx";
import SourcePanel from "./components/SourcePanel.jsx";
import GroupColumn from "./components/GroupColumn.jsx";
import { ConfirmedItem, MissingItem, UnclearItem } from "./components/PointItem.jsx";
import BriefCard from "./components/BriefCard.jsx";
import ChecklistCard from "./components/ChecklistCard.jsx";
import QuestionsCard from "./components/QuestionsCard.jsx";
import GatePanel from "./components/GatePanel.jsx";
import EmptyState from "./components/EmptyState.jsx";
import Skeleton from "./components/Skeleton.jsx";
import Toast from "./components/Toast.jsx";
import ReadinessCard from "./components/ReadinessCard.jsx";
import AcceptanceCard from "./components/AcceptanceCard.jsx";
import TracePanel from "./components/TracePanel.jsx";
import AnswersCard from "./components/AnswersCard.jsx";
import ScopeCard from "./components/ScopeCard.jsx";
import ContradictionsCard from "./components/ContradictionsCard.jsx";

export default function App() {
  const [text, setText] = useState("");
  const [status, setStatus] = useState("idle"); // idle | loading | ready | error
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [sections, setSections] = useState([]);
  const [checked, setChecked] = useState(() => new Set());
  const [active, setActive] = useState(null);
  const [answersText, setAnswersText] = useState("");
  const [answersState, setAnswersState] = useState("idle");
  const [answersResult, setAnswersResult] = useState(null);
  const [answersError, setAnswersError] = useState("");
  const [scopeText, setScopeText] = useState("");
  const [scopeState, setScopeState] = useState("idle");
  const [scopeReport, setScopeReport] = useState(null);
  const [scopeError, setScopeError] = useState("");
  const { copied, copy } = useCopy();

  const resultsRef = useRef(null);
  const requestRef = useRef(null);
  const openedRef = useRef(false);

  const runReview = useCallback(
    async (input) => {
      const value = (input ?? text).trim();
      if (!value) return;
      if (requestRef.current) requestRef.current.abort();
      const controller = new AbortController();
      requestRef.current = controller;
      setStatus("loading");
      setError("");
      setActive(null);
      try {
        const data = await review(value, { signal: controller.signal });
        setResult(data);
        setSections(data.brief_sections.map((section) => ({ ...section })));
        setChecked(
          new Set(
            data.deliverables
              .map((item, index) => (item.status === "confirmed" ? index : -1))
              .filter((index) => index >= 0)
          )
        );
        setAnswersText("");
        setAnswersState("idle");
        setAnswersResult(null);
        setAnswersError("");
        setScopeText("");
        setScopeState("idle");
        setScopeReport(null);
        setScopeError("");
        setStatus("ready");
      } catch (problem) {
        if (problem.name === "AbortError") return;
        setStatus("error");
        setError(
          problem.message ||
            "The review service did not answer. Check the connection and try again."
        );
      }
    },
    [text]
  );

  // A link can open a sample directly (?sample=bakery), so a demo does not
  // depend on someone finding the right button first.
  useEffect(() => {
    if (openedRef.current) return;
    openedRef.current = true;
    const wanted = new URLSearchParams(window.location.search).get("sample");
    if (!wanted) return;
    const sample = SAMPLES.find((item) => item.id === wanted);
    if (!sample) return;
    setText(sample.text);
    runReview(sample.text);
  }, [runReview]);

  useEffect(() => {
    if (status !== "ready") return;
    const node = resultsRef.current;
    if (!node) return;
    const top = node.getBoundingClientRect().top + window.scrollY - 76;
    window.scrollTo({ top, behavior: "smooth" });
  }, [status]);

  const unclear = result?.unclear || [];
  const vague = useMemo(
    () => unclear.map((point, index) => ({ ...point, index, id: `u-${index}` })).filter((p) => p.kind !== "gate"),
    [unclear]
  );

  const marks = useMemo(() => {
    const list = [];
    (result?.confirmed || []).forEach((point, index) => {
      if (point.span) list.push({ id: `c-${index}`, start: point.span[0], end: point.span[1], tone: "ok" });
    });
    vague.forEach((point) => {
      if (point.span) list.push({ id: point.id, start: point.span[0], end: point.span[1], tone: "warn" });
    });
    return list;
  }, [result, vague]);

  const segments = useMemo(() => buildSegments(text, marks), [text, marks]);

  const activeLabel = useMemo(() => {
    if (!active || !result) return "";
    if (active.startsWith("c-")) {
      const point = result.confirmed[Number(active.slice(2))];
      return point ? point.point : "";
    }
    const point = vague.find((item) => item.id === active);
    return point ? point.point : "";
  }, [active, result, vague]);

  const focusMark = useCallback((id) => {
    setActive(id);
    const node = document.querySelector(`[data-mark="${id}"]`);
    if (node) {
      node.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, []);

  function onSample(sample) {
    setText(sample.text);
    runReview(sample.text);
  }

  function onClearAll() {
    setText("");
    setResult(null);
    setSections([]);
    setStatus("idle");
    setError("");
    setActive(null);
    setChecked(new Set());
    setAnswersText("");
    setAnswersState("idle");
    setAnswersResult(null);
    setAnswersError("");
    setScopeText("");
    setScopeState("idle");
    setScopeReport(null);
    setScopeError("");
  }

  async function onFoldAnswers() {
    const reply = answersText.trim();
    if (!reply || !result) return;
    setAnswersState("loading");
    setAnswersError("");
    try {
      const data = await foldAnswers(text, reply);
      setAnswersResult(data);
      setSections(data.brief_sections.map((section) => ({ ...section })));
      setChecked(new Set());
      setAnswersState("ready");
    } catch (problem) {
      setAnswersState("error");
      setAnswersError(problem.message || "The reply could not be folded in. Try again.");
    }
  }

  async function onCompareScope() {
    const request = scopeText.trim();
    if (!request) return;
    setScopeState("loading");
    setScopeError("");
    try {
      const data = await compareScope(text, request);
      setScopeReport(data);
      setScopeState("ready");
    } catch (problem) {
      setScopeState("error");
      setScopeError(problem.message || "The comparison did not run. Try again.");
    }
  }

  function focusConfirmed(id) {
    const index = (result?.confirmed || []).findIndex((point) => point.id === id);
    if (index >= 0) focusMark(`c-${index}`);
  }

  function toggleChecked(index) {
    setChecked((current) => {
      const next = new Set(current);
      if (next.has(index)) next.delete(index);
      else next.add(index);
      return next;
    });
  }

  const briefText = result
    ? briefMarkdown({
        title: result.brief_title,
        sections,
        questions: result.questions,
        source: text,
        meta: result.meta,
      })
    : "";

  const multiLine = text.includes("\n");
  const rejected = result?.rejected || [];
  const gateRejected = unclear.filter((point) => point.kind === "gate");

  return (
    <div className="page">
      <header className="topbar">
        <a className="wordmark" href="#top">
          <svg className="wordmark-mark" viewBox="0 0 20 20" width="17" height="17" aria-hidden="true">
            <rect x="1" y="1" width="18" height="18" rx="5" fill="#17181a" />
            <path
              d="M6 10.4l2.6 2.6L14.2 7.4"
              fill="none"
              stroke="#6fd3a6"
              strokeWidth="2.1"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
          BriefReady
        </a>
        <nav className="topnav" aria-label="About this page">
          <a href="#how-it-works">How it works</a>
          <a href="https://github.com/mohanarora3/briefready" target="_blank" rel="noreferrer">
            Source
          </a>
        </nav>
      </header>

      <main id="top">
        <section className={`hero ${result ? "hero-compact" : ""}`}>
          <p className="eyebrow">For the message a client sends before a project starts</p>
          <h1>
            A vague request in.
            <br />
            A brief you can defend out.
          </h1>
          <p className="lede">
            Paste the message. BriefReady sorts it into what the client actually confirmed,
            what is too vague to build on, and what they never mentioned, then drafts the
            brief and the questions to send back. Every confirmed line is a quote from their
            message, checked word for word. It scores how ready the brief is from a rubric you
            can read, ranks each question by priority, turns every confirmed requirement into
            acceptance criteria you can test, and traces each line back to the sentence or the
            gap it came from.
          </p>
        </section>

        <Composer
          text={text}
          onChange={setText}
          onReview={() => runReview()}
          onSample={onSample}
          onClear={onClearAll}
          busy={status === "loading"}
          error={status === "error" ? error : ""}
        />

        {status === "idle" && <EmptyState />}
        {status === "loading" && <Skeleton />}

        {status === "ready" && result && (
          <div className="results" ref={resultsRef}>
            <Summary
              confirmed={result.confirmed.length}
              unclear={vague.length}
              missing={result.missing.length}
              rejected={rejected.length}
              onJumpToGate={() => {
                const node = document.getElementById("gate-log");
                if (node) node.scrollIntoView({ behavior: "smooth", block: "start" });
              }}
            />

            <ReadinessCard readiness={result.readiness} />

            <ContradictionsCard contradictions={result.contradictions} />

            <div className="workbench">
              <div className="rail">
                <SourcePanel
                  text={text}
                  segments={segments}
                  activeId={active}
                  activeLabel={activeLabel}
                  onSelect={setActive}
                  onClear={() => setActive(null)}
                  highlightCount={marks.length}
                />
                <QuestionsCard
                  questions={result.question_details}
                  categoryNote={result.meta.category_note}
                  onCopy={() => copy("questions", questionsToText(result.question_details))}
                  copied={copied === "questions"}
                />
              </div>

              <div className="groups">
                <GroupColumn
                  tone="ok"
                  title="Confirmed"
                  count={result.confirmed.length}
                  hint="Said in the message, word for word"
                  empty="Nothing in this message could be confirmed yet."
                >
                  {result.confirmed.map((point, index) => (
                    <ConfirmedItem
                      key={`c-${index}`}
                      id={`c-${index}`}
                      point={point.point}
                      quote={point.quote}
                      line={point.span && multiLine ? lineOf(text, point.span[0]) : null}
                      active={active === `c-${index}`}
                      onSelect={() => focusMark(`c-${index}`)}
                      support={point.support}
                    />
                  ))}
                </GroupColumn>

                <GroupColumn
                  tone="warn"
                  title="Unclear"
                  count={vague.length}
                  hint="Said, but with no criterion to build or check against"
                  empty="No untestable wording found."
                >
                  {vague.map((point) => (
                    <UnclearItem
                      key={point.id}
                      point={point.point}
                      reason={point.reason}
                      question={point.question}
                      active={active === point.id}
                      onSelect={() => focusMark(point.id)}
                      highlightable={Boolean(point.span)}
                    />
                  ))}
                </GroupColumn>

                <GroupColumn
                  tone="bad"
                  title="Missing"
                  count={result.missing.length}
                  hint="Never mentioned, from a fixed list of decisions a brief needs"
                  empty="Every decision the brief needs is covered."
                >
                  {result.missing.map((item, index) => (
                    <MissingItem key={`m-${index}`} item={item.item} question={item.question} />
                  ))}
                </GroupColumn>
              </div>
            </div>

            <div className="panels">
              <BriefCard
                title={result.brief_title}
                sections={sections}
                onChange={(index, body) =>
                  setSections((current) =>
                    current.map((section, i) => (i === index ? { ...section, body } : section))
                  )
                }
                onCopy={() => copy("brief", sectionsToText(sections))}
                onDownload={() => downloadText("brief.md", briefText)}
                copied={copied === "brief"}
              />

              <div className="panel-stack">
                <ChecklistCard
                  deliverables={result.deliverables}
                  checked={checked}
                  onToggle={toggleChecked}
                />
              </div>
            </div>

            <TracePanel trace={result.trace} onSelect={(item) => focusConfirmed(item.id)} />

            <AcceptanceCard acceptance={result.acceptance} onSelect={focusConfirmed} />

            <AnswersCard
              value={answersText}
              onChange={setAnswersText}
              onSubmit={onFoldAnswers}
              state={answersState}
              result={answersResult}
              error={answersError}
              scoreBefore={result.readiness?.score ?? 0}
            />

            <ScopeCard
              value={scopeText}
              onChange={setScopeText}
              onCompare={onCompareScope}
              state={scopeState}
              report={scopeReport}
              error={scopeError}
            />

            <GatePanel
              rejected={rejected}
              rule={result.meta.quote_rule}
              seen={result.meta.claims_seen}
              rejectedFromUnclear={gateRejected.length}
            />

            <p className="footnote">
              {result.meta.claims_seen} candidate claims were extracted from this message and
              checked against it; {result.meta.claims_rejected} failed the quote check and are
              listed above instead of being shown as confirmed.{" "}
              {result.meta.model_note ? `${result.meta.model_note} ` : ""}
              Extractor: {result.meta.extractor}.
            </p>
          </div>
        )}

        <section className="how" id="how-it-works">
          <h2>How it works</h2>
          <ol className="how-steps">
            <li>
              <span className="how-num">1</span>
              <div>
                <h3>Extract</h3>
                <p>
                  The message is split into claims, and each claim carries the exact span it
                  came from.
                </p>
              </div>
            </li>
            <li>
              <span className="how-num">2</span>
              <div>
                <h3>Check</h3>
                <p>
                  Every span is compared against the pasted text with whitespace collapsed and
                  case ignored. Nothing else is relaxed: a paraphrase, a dropped word or a
                  swapped number fails.
                </p>
              </div>
            </li>
            <li>
              <span className="how-num">3</span>
              <div>
                <h3>Draft</h3>
                <p>
                  What survives becomes the brief, the deliverables checklist and the questions
                  to send. What failed is shown with its reason, never quietly trusted.
                </p>
              </div>
            </li>
            <li>
              <span className="how-num">4</span>
              <div>
                <h3>Score and check</h3>
                <p>
                  The brief gets a readiness score from a rubric you can read, every question a
                  priority and a reason, every requirement proposed acceptance criteria and a
                  source. A later request is compared with what was agreed, and the client&rsquo;s
                  reply is folded back in with the sentence that settles each decision.
                </p>
              </div>
            </li>
          </ol>
          <p className="how-rule">
            <strong>The rule.</strong> A point is confirmed only when its quote appears in the
            pasted text word for word. That check runs in code, not in a prompt.
          </p>
        </section>

        <footer className="footer">
          <span>Built for We Code Coders Round 2.</span>
          <span>Nothing is sent to the client. Everything stays in this page.</span>
          <a href="https://github.com/mohanarora3/briefready" target="_blank" rel="noreferrer">
            github.com/mohanarora3/briefready
          </a>
        </footer>
      </main>

      <Toast message={copied === "questions" ? "Questions copied" : copied === "brief" ? "Brief copied" : ""} />
    </div>
  );
}
