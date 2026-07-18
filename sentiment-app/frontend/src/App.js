import React, { useState, useCallback } from "react";
import "./App.css";

const API = process.env.REACT_APP_API_URL || "http://localhost:5000";

/* ── helpers ─────────────────────────────────────────── */
const labelMeta = {
  Positive: { emoji: "😊", color: "#22c55e", bg: "#f0fdf4", border: "#bbf7d0" },
  Negative: { emoji: "😞", color: "#ef4444", bg: "#fef2f2", border: "#fecaca" },
  Neutral:  { emoji: "😐", color: "#6366f1", bg: "#eef2ff", border: "#c7d2fe" },
};

function ConfidenceBar({ value, label }) {
  const meta = labelMeta[label] || labelMeta.Neutral;
  return (
    <div className="conf-wrap">
      <div className="conf-label">
        <span>Confidence</span>
        <span style={{ color: meta.color, fontFamily: "'JetBrains Mono', monospace", fontWeight: 600 }}>
          {value}%
        </span>
      </div>
      <div className="conf-track">
        <div
          className="conf-fill"
          style={{ width: `${value}%`, background: meta.color }}
        />
      </div>
    </div>
  );
}

function KeywordChip({ word, sentiment }) {
  const colors = {
    positive: { bg: "#dcfce7", text: "#166534" },
    negative: { bg: "#fee2e2", text: "#991b1b" },
  };
  const c = colors[sentiment] || { bg: "#e0e7ff", text: "#3730a3" };
  return (
    <span className="chip" style={{ background: c.bg, color: c.text }}>
      {word}
    </span>
  );
}

function ResultCard({ result, text }) {
  const meta = labelMeta[result.label] || labelMeta.Neutral;
  const keywords = result.keywords || {};
  return (
    <div
      className="result-card"
      style={{ borderColor: meta.border, background: meta.bg }}
    >
      <div className="result-header">
        <span className="result-emoji">{meta.emoji}</span>
        <div>
          <div className="result-label" style={{ color: meta.color }}>
            {result.label}
          </div>
          <div className="result-score">
            Score: <code>{result.score > 0 ? "+" : ""}{result.score}</code> &nbsp;·&nbsp; {result.word_count} words
          </div>
        </div>
      </div>
      <ConfidenceBar value={result.confidence} label={result.label} />
      {Object.keys(keywords).length > 0 && (
        <div className="keywords">
          <div className="keywords-title">Key signal words</div>
          <div className="chips">
            {Object.entries(keywords).map(([w, s]) => (
              <KeywordChip key={w} word={w} sentiment={s} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

/* ── Single Analysis Tab ─────────────────────────────── */
function SingleTab() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const analyse = useCallback(async () => {
    if (!text.trim()) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const res = await fetch(`${API}/analyse`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!res.ok) throw new Error("Server error");
      const data = await res.json();
      setResult(data);
    } catch (e) {
      setError("Could not reach the analysis server. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }, [text]);

  const handleKey = (e) => {
    if (e.key === "Enter" && e.ctrlKey) analyse();
  };

  return (
    <div className="tab-body">
      <label className="field-label">Enter text to analyse</label>
      <textarea
        className="text-input"
        rows={6}
        placeholder="Type or paste any text here… (Ctrl+Enter to analyse)"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={handleKey}
      />
      <div className="actions">
        <button className="btn-primary" onClick={analyse} disabled={loading || !text.trim()}>
          {loading ? "Analysing…" : "Analyse Sentiment"}
        </button>
        <button className="btn-ghost" onClick={() => { setText(""); setResult(null); }}>
          Clear
        </button>
      </div>
      {error && <div className="error-msg">{error}</div>}
      {result && <ResultCard result={result} text={text} />}
    </div>
  );
}

/* ── Bulk Analysis Tab ───────────────────────────────── */
function BulkTab() {
  const [rows, setRows] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const parseTexts = () =>
    rows
      .split("\n")
      .map((t, i) => ({ id: i + 1, text: t.trim() }))
      .filter((t) => t.text.length > 0);

  const analyse = useCallback(async () => {
    const texts = parseTexts();
    if (!texts.length) return;
    setLoading(true);
    setError("");
    setResults([]);
    try {
      const res = await fetch(`${API}/bulk`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texts }),
      });
      if (!res.ok) throw new Error("Server error");
      const data = await res.json();
      setResults(data.results || []);
    } catch {
      setError("Could not reach the analysis server. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }, [rows]);

  const downloadCSV = () => {
    if (!results.length) return;
    const header = ["ID", "Text", "Label", "Score", "Confidence", "Keywords"];
    const lines = results.map((r) => [
      r.id,
      `"${(r.text || "").replace(/"/g, '""')}"`,
      r.label,
      r.score,
      r.confidence + "%",
      `"${Object.keys(r.keywords || {}).join(", ")}"`,
    ]);
    const csv = [header, ...lines].map((l) => l.join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "sentiment_results.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const counts = results.reduce((acc, r) => {
    acc[r.label] = (acc[r.label] || 0) + 1;
    return acc;
  }, {});

  return (
    <div className="tab-body">
      <label className="field-label">Paste texts (one per line)</label>
      <textarea
        className="text-input"
        rows={8}
        placeholder={"I love this product!\nThis is terrible.\nThe weather is okay today."}
        value={rows}
        onChange={(e) => setRows(e.target.value)}
      />
      <div className="actions">
        <button className="btn-primary" onClick={analyse} disabled={loading || !rows.trim()}>
          {loading ? "Analysing…" : `Analyse ${parseTexts().length || ""} Texts`}
        </button>
        {results.length > 0 && (
          <button className="btn-outline" onClick={downloadCSV}>
            ⬇ Export CSV
          </button>
        )}
      </div>
      {error && <div className="error-msg">{error}</div>}

      {results.length > 0 && (
        <>
          <div className="summary-bar">
            {Object.entries(counts).map(([label, count]) => {
              const meta = labelMeta[label] || labelMeta.Neutral;
              return (
                <div key={label} className="summary-chip" style={{ color: meta.color, background: meta.bg, border: `1px solid ${meta.border}` }}>
                  {meta.emoji} {label}: <strong>{count}</strong>
                </div>
              );
            })}
          </div>
          <div className="bulk-results">
            {results.map((r) => (
              <div key={r.id} className="bulk-row">
                <div className="bulk-row-id">#{r.id}</div>
                <div className="bulk-row-text">{r.text}</div>
                <div className="bulk-row-badge" style={{ color: labelMeta[r.label]?.color }}>
                  {labelMeta[r.label]?.emoji} {r.label}
                </div>
                <div className="bulk-row-conf">{r.confidence}%</div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

/* ── Root App ────────────────────────────────────────── */
export default function App() {
  const [tab, setTab] = useState("single");

  return (
    <div className="app">
      <header className="app-header">
        <div className="header-inner">
          <div className="logo">
            <span className="logo-icon">◈</span>
            <span className="logo-text">SentimentIQ</span>
          </div>
          <p className="tagline">
            NLP-powered text classification · Positive · Negative · Neutral
          </p>
        </div>
      </header>

      <main className="app-main">
        <div className="card">
          <div className="tabs">
            <button
              className={`tab-btn ${tab === "single" ? "active" : ""}`}
              onClick={() => setTab("single")}
            >
              Single Analysis
            </button>
            <button
              className={`tab-btn ${tab === "bulk" ? "active" : ""}`}
              onClick={() => setTab("bulk")}
            >
              Bulk Analysis
            </button>
          </div>
          {tab === "single" ? <SingleTab /> : <BulkTab />}
        </div>

        <section className="how-it-works">
          <h2 className="section-title">How it works</h2>
          <div className="steps">
            {[
              { n: "01", title: "Tokenisation", desc: "Text is split into individual tokens and normalised to lowercase." },
              { n: "02", title: "Feature Extraction", desc: "Bag-of-words matching against a curated positive/negative lexicon with negation and intensifier handling." },
              { n: "03", title: "Scoring", desc: "A weighted raw score is normalised via tanh to produce a bounded [-1, 1] sentiment value." },
              { n: "04", title: "Classification", desc: "Score thresholds map to Positive, Neutral, or Negative labels with a confidence percentage." },
            ].map((s) => (
              <div key={s.n} className="step">
                <div className="step-n">{s.n}</div>
                <div>
                  <div className="step-title">{s.title}</div>
                  <div className="step-desc">{s.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="app-footer">
        Built for AI/ML Minor Project · Swarnandhra College of Engineering &amp; Technology
      </footer>
    </div>
  );
}
