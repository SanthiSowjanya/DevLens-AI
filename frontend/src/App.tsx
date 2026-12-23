import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Code2,
  Cpu,
  Download,
  ExternalLink,
  FileCode2,
  GitCompare,
  History,
  Menu,
  MessageSquareCode,
  Moon,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Sun,
  Trash2,
} from "lucide-react";
import { AnalyticsView } from "./components/AnalyticsView";
import { ArchitectureView } from "./components/ArchitectureView";
import { ChatPanel } from "./components/ChatPanel";
import { CodeInput } from "./components/CodeInput";
import { CommandPalette } from "./components/CommandPalette";
import { CompareView } from "./components/CompareView";
import { DiffViewer } from "./components/DiffViewer";
import { FindingsList } from "./components/FindingsList";
import { HistoryView } from "./components/HistoryView";
import { ScoreGauge } from "./components/ScoreGauge";
import { ToastStack, type ToastItem } from "./components/Toast";
import { useTheme } from "./hooks/useTheme";
import { api } from "./services/api";
import type {
  AnalyticsData,
  AnalyzePayload,
  ChatMessage,
  FindingStatus,
  GitHubImportPayload,
  HealthResponse,
  NavView,
  QualityGatePolicy,
  ReviewDetail,
  ReviewSummary,
  SamplePreset,
} from "./types";

type ResultTab = "findings" | "chat" | "code";

const DEFAULT_GATE: QualityGatePolicy = {
  minScore: 75,
  maxCritical: 0,
  maxHigh: 1,
};

function scoreClass(score: number): string {
  if (score >= 80) return "score-good";
  if (score >= 60) return "score-mid";
  return "score-bad";
}

function evaluateQualityGate(review: ReviewDetail, policy: QualityGatePolicy) {
  const openCritical = review.findings.filter(
    (f) => f.severity === "critical" && f.status === "open",
  ).length;
  const openHigh = review.findings.filter(
    (f) => f.severity === "high" && f.status === "open",
  ).length;

  const reasons: string[] = [];
  if (openCritical > policy.maxCritical) {
    reasons.push(`${openCritical} open critical finding(s)`);
  }
  if (openHigh > policy.maxHigh) {
    reasons.push(`${openHigh} open high finding(s) > ${policy.maxHigh}`);
  }
  if (review.overall_score < policy.minScore) {
    reasons.push(`score ${review.overall_score} < ${policy.minScore}`);
  }
  return { passed: reasons.length === 0, reasons };
}

export function App() {
  const { theme, toggleTheme } = useTheme();
  const [nav, setNav] = useState<NavView>("studio");
  const [resultTab, setResultTab] = useState<ResultTab>("findings");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [highlightedLine, setHighlightedLine] = useState<number | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [samples, setSamples] = useState<SamplePreset[]>([]);
  const [reviews, setReviews] = useState<ReviewSummary[]>([]);
  const [activeReview, setActiveReview] = useState<ReviewDetail | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [analyticsLoading, setAnalyticsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pushToast = useCallback((tone: ToastItem["tone"], message: string) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, tone, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, 3200);
  }, []);

  // Global Ctrl+K / Cmd+K shortcut for Command Palette
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((open) => !open);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const refreshList = useCallback(async () => {
    const data = await api.listReviews({ limit: 50 });
    setReviews(data.items);
    return data.items;
  }, []);

  const refreshAnalytics = useCallback(async () => {
    setAnalyticsLoading(true);
    try {
      const data = await api.analytics();
      setAnalytics(data);
    } finally {
      setAnalyticsLoading(false);
    }
  }, []);

  const openReview = useCallback(async (id: string) => {
    const detail = await api.getReview(id);
    setActiveReview(detail);
    setNav("studio");
    setResultTab("findings");
    setHighlightedLine(null);
    setSidebarOpen(false);
  }, []);

  useEffect(() => {
    const bootstrap = async () => {
      try {
        const [h, s, list] = await Promise.all([
          api.health(),
          api.samples(),
          api.listReviews({ limit: 50 }),
        ]);
        setHealth(h);
        setSamples(s);
        setReviews(list.items);
        if (list.items.length > 0) {
          const first = await api.getReview(list.items[0].id);
          setActiveReview(first);
        }
      } catch (err) {
        setError(
          `Could not reach backend API (${(err as Error).message}). Ensure FastAPI is running on port 8000.`,
        );
      }
    };
    void bootstrap();
  }, []);

  useEffect(() => {
    if (nav === "analytics") {
      void refreshAnalytics();
    }
  }, [nav, refreshAnalytics]);

  const handleAnalyze = async (payload: AnalyzePayload) => {
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.analyze(payload);
      setActiveReview(created);
      setResultTab("findings");
      setHighlightedLine(null);
      await refreshList();
      if (nav === "analytics") await refreshAnalytics();
      pushToast("success", `Review complete: ${created.overall_score}/100 (${created.findings_count} findings)`);
    } catch (err) {
      const msg = (err as Error).message || "Analysis failed.";
      setError(msg);
      pushToast("error", msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleImportGitHub = async (payload: GitHubImportPayload) => {
    setSubmitting(true);
    setError(null);
    try {
      const created = await api.importGitHub(payload);
      setActiveReview(created);
      setResultTab("findings");
      setHighlightedLine(null);
      await refreshList();
      pushToast("success", `Imported & analyzed ${created.title}`);
    } catch (err) {
      const msg = (err as Error).message || "GitHub import failed.";
      setError(msg);
      pushToast("error", msg);
    } finally {
      setSubmitting(false);
    }
  };

  const handleFindingStatus = async (findingId: string, status: FindingStatus) => {
    try {
      const updated = await api.updateFindingStatus(findingId, status);
      setActiveReview((prev) => {
        if (!prev) return prev;
        const findings = prev.findings.map((f) => (f.id === findingId ? updated : f));
        return {
          ...prev,
          findings,
          open_count: findings.filter((f) => f.status === "open").length,
          resolved_count: findings.filter((f) => f.status === "resolved").length,
          critical_count: findings.filter((f) => f.severity === "critical" && f.status === "open").length,
          high_count: findings.filter((f) => f.severity === "high" && f.status === "open").length,
        };
      });
      await refreshList();
      pushToast("info", `Finding marked ${status}.`);
    } catch (err) {
      pushToast("error", (err as Error).message || "Failed to update finding.");
    }
  };

  const handleJumpToLine = (line: number) => {
    setHighlightedLine(line);
    setResultTab("code");
  };

  const handleDelete = async (id: string) => {
    await api.deleteReview(id);
    const updated = await refreshList();
    if (activeReview?.id === id) {
      if (updated.length > 0) {
        const next = await api.getReview(updated[0].id);
        setActiveReview(next);
      } else {
        setActiveReview(null);
      }
    }
    if (nav === "analytics") await refreshAnalytics();
    pushToast("info", "Review deleted.");
  };

  const handleMessagesChange = (messages: ChatMessage[]) => {
    setActiveReview((prev) => (prev ? { ...prev, messages } : prev));
  };

  const studioStats = useMemo(() => {
    const total = reviews.length;
    const avgScore =
      total > 0 ? Math.round(reviews.reduce((sum, r) => sum + r.overall_score, 0) / total) : 0;
    const openCritical = reviews.reduce((sum, r) => sum + r.critical_count, 0);
    const resolvedTotal = reviews.reduce((sum, r) => sum + r.resolved_count, 0);
    return { total, avgScore, openCritical, resolvedTotal };
  }, [reviews]);

  const gateResult = activeReview ? evaluateQualityGate(activeReview, DEFAULT_GATE) : null;

  const navTitle: Record<NavView, { title: string; subtitle: string }> = {
    studio: {
      title: "Review Studio",
      subtitle: "Analyze source code, PR diffs, or live GitHub URLs with AI & quality gates",
    },
    compare: {
      title: "Compare Reviews",
      subtitle: "Side-by-side before/after regression tracking and score deltas",
    },
    analytics: {
      title: "Quality Analytics",
      subtitle: "Track code health scores, severity hotspots, and language coverage over time",
    },
    history: {
      title: "Review History",
      subtitle: "Search, inspect, export Markdown/JSON/SARIF reports, or manage reviews",
    },
    architecture: {
      title: "System Architecture & API",
      subtitle: "Explore the FastAPI REST/SSE contract and pluggable AI provider layer",
    },
  };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-mark">
            <ShieldCheck size={19} />
          </div>
          <div className="brand-text">
            <strong>DevLens AI</strong>
            <span>Code &amp; PR Review Studio</span>
          </div>
        </div>

        <nav className="nav-group" aria-label="Primary navigation">
          <button
            type="button"
            className={`nav-btn ${nav === "studio" ? "active" : ""}`}
            onClick={() => {
              setNav("studio");
              setSidebarOpen(false);
            }}
          >
            <Code2 size={16} /> Review Studio
          </button>
          <button
            type="button"
            className={`nav-btn ${nav === "compare" ? "active" : ""}`}
            onClick={() => {
              setNav("compare");
              setSidebarOpen(false);
            }}
          >
            <GitCompare size={16} /> Compare Reviews
          </button>
          <button
            type="button"
            className={`nav-btn ${nav === "analytics" ? "active" : ""}`}
            onClick={() => {
              setNav("analytics");
              setSidebarOpen(false);
            }}
          >
            <BarChart3 size={16} /> Analytics
          </button>
          <button
            type="button"
            className={`nav-btn ${nav === "history" ? "active" : ""}`}
            onClick={() => {
              setNav("history");
              setSidebarOpen(false);
            }}
          >
            <History size={16} /> History ({reviews.length})
          </button>
          <button
            type="button"
            className={`nav-btn ${nav === "architecture" ? "active" : ""}`}
            onClick={() => {
              setNav("architecture");
              setSidebarOpen(false);
            }}
          >
            <BookOpen size={16} /> Architecture &amp; API
          </button>
        </nav>

        <div className="sidebar-section-label">Recent Reviews</div>
        <div className="recent-list">
          {reviews.length === 0 ? (
            <div style={{ padding: "8px 10px", fontSize: 12, color: "var(--text-muted)" }}>
              No saved reviews yet.
            </div>
          ) : (
            reviews.slice(0, 8).map((item) => (
              <button
                key={item.id}
                type="button"
                className={`recent-item ${
                  activeReview?.id === item.id && nav === "studio" ? "active" : ""
                }`}
                onClick={() => void openReview(item.id)}
              >
                <div className="recent-item-top">
                  <span className="recent-title">{item.title}</span>
                  <span className={`score-pill ${scoreClass(item.overall_score)}`}>
                    {item.overall_score}
                  </span>
                </div>
                <div className="recent-meta">
                  <span>{item.language.toUpperCase()}</span>
                  <span>·</span>
                  <span>{item.open_count ?? item.findings_count} open</span>
                </div>
              </button>
            ))
          )}
        </div>

        <div className="sidebar-footer">
          <div className="provider-card">
            <div style={{ display: "flex", alignItems: "center", fontWeight: 600 }}>
              <span
                className="provider-dot"
                style={{
                  background: health?.live_llm_configured ? "#10b981" : "#6366f1",
                }}
              />
              {health ? health.ai_provider.toUpperCase() : "CONNECTING"}
            </div>
            <span style={{ color: "var(--text-muted)", fontSize: 11 }}>
              {health?.ai_model ?? "Checking API health…"}
            </span>
          </div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              type="button"
              className="btn btn-icon mobile-menu-btn"
              onClick={() => setSidebarOpen((open) => !open)}
              aria-label="Toggle navigation menu"
            >
              <Menu size={17} />
            </button>
            <div style={{ minWidth: 0 }}>
              <h1 className="topbar-title">{navTitle[nav].title}</h1>
              <div className="topbar-subtitle">{navTitle[nav].subtitle}</div>
            </div>
          </div>

          <div className="topbar-actions">
            <button
              type="button"
              className="cmd-trigger"
              onClick={() => setPaletteOpen(true)}
              title="Open Command Palette (Ctrl+K)"
            >
              <Search size={13} />
              <span>Quick jump</span>
              <kbd className="kbd">Ctrl+K</kbd>
            </button>
            <span className={`status-pill ${health?.live_llm_configured ? "live" : ""}`}>
              <Cpu size={13} />
              {health?.live_llm_configured
                ? `Live: ${health.ai_provider}`
                : "Local AST Ready"}
            </span>
            <a
              className="btn btn-sm"
              href="/docs"
              target="_blank"
              rel="noreferrer"
              title="Open FastAPI OpenAPI docs"
            >
              API Docs <ExternalLink size={12} />
            </a>
            <button
              type="button"
              className="btn btn-icon"
              onClick={toggleTheme}
              aria-label="Toggle light or dark theme"
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
            </button>
          </div>
        </header>

        <main className="page-content">
          {nav === "studio" && (
            <>
              <div className="hero-strip">
                <div className="hero-stat">
                  <div className="hero-stat-icon">
                    <Activity size={17} />
                  </div>
                  <div>
                    <strong>{studioStats.total}</strong>
                    <span>Reviews Saved</span>
                  </div>
                </div>
                <div className="hero-stat">
                  <div className="hero-stat-icon" style={{ color: "var(--success)", background: "rgba(16,185,129,0.14)" }}>
                    <Sparkles size={17} />
                  </div>
                  <div>
                    <strong>{studioStats.avgScore}</strong>
                    <span>Avg Health Score</span>
                  </div>
                </div>
                <div className="hero-stat">
                  <div className="hero-stat-icon" style={{ color: "var(--danger)", background: "rgba(244,63,94,0.14)" }}>
                    <ShieldAlert size={17} />
                  </div>
                  <div>
                    <strong>{studioStats.openCritical}</strong>
                    <span>Open Critical</span>
                  </div>
                </div>
                <div className="hero-stat">
                  <div className="hero-stat-icon" style={{ color: "var(--info)", background: "rgba(56,189,248,0.14)" }}>
                    <ShieldCheck size={17} />
                  </div>
                  <div>
                    <strong>{studioStats.resolvedTotal}</strong>
                    <span>Issues Resolved</span>
                  </div>
                </div>
              </div>

              <div className="studio-grid">
                <CodeInput
                  samples={samples}
                  availableProviders={health?.available_providers ?? ["local"]}
                  submitting={submitting}
                  error={error}
                  onAnalyze={(payload) => void handleAnalyze(payload)}
                  onImportGitHub={(payload) => void handleImportGitHub(payload)}
                />

                <section className="card glass-card">
                  {!activeReview ? (
                    <div className="empty-state">
                      <Sparkles size={38} color="var(--accent-hover)" />
                      <h3 style={{ margin: "12px 0 6px", color: "var(--text-primary)" }}>
                        Ready to inspect your code
                      </h3>
                      <p style={{ margin: 0, maxWidth: 380, marginInline: "auto" }}>
                        Pick a demo preset, import a live GitHub PR URL, or paste your own code on
                        the left to generate structured findings, scorecards, SARIF exports, and
                        streaming AI chat.
                      </p>
                    </div>
                  ) : (
                    <>
                      <div className="card-header" style={{ flexWrap: "wrap" }}>
                        <div>
                          <h2 className="card-title">{activeReview.title}</h2>
                          <div className="chip-row" style={{ marginTop: 6 }}>
                            <span className="badge badge-neutral">
                              {activeReview.language.toUpperCase()}
                            </span>
                            <span className="badge badge-neutral">{activeReview.input_mode}</span>
                            <span
                              className={`badge badge-${
                                activeReview.risk_level === "low" ? "low" : activeReview.risk_level
                              }`}
                            >
                              {activeReview.risk_level} risk
                            </span>
                            <span className="badge badge-neutral">
                              {activeReview.provider_used} · {activeReview.analysis_ms}ms
                            </span>
                          </div>
                        </div>

                        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                          <a
                            className="btn btn-sm"
                            href={api.exportUrl(activeReview.id, "markdown")}
                            download
                            title="Export Markdown Report"
                          >
                            <Download size={13} /> MD
                          </a>
                          <a
                            className="btn btn-sm"
                            href={api.sarifUrl(activeReview.id)}
                            download
                            title="Export SARIF 2.1.0 for GitHub Code Scanning"
                          >
                            SARIF
                          </a>
                          <a
                            className="btn btn-sm"
                            href={api.exportUrl(activeReview.id, "json")}
                            target="_blank"
                            rel="noreferrer"
                            title="Open JSON Export"
                          >
                            JSON
                          </a>
                          <button
                            type="button"
                            className="btn btn-sm btn-danger"
                            onClick={() => void handleDelete(activeReview.id)}
                            title="Delete review"
                          >
                            <Trash2 size={13} />
                          </button>
                        </div>
                      </div>

                      <div className="card-body stack">
                        {gateResult && (
                          <div className={`gate-banner ${gateResult.passed ? "passed" : "blocked"}`}>
                            <strong>
                              {gateResult.passed ? (
                                <ShieldCheck size={15} />
                              ) : (
                                <ShieldAlert size={15} />
                              )}
                              PR Quality Gate: {gateResult.passed ? "PASSED" : "BLOCKED"}
                            </strong>
                            <span className="gate-reasons">
                              {gateResult.passed
                                ? "Meets merge policy (score ≥ 75, 0 critical, ≤ 1 high)."
                                : gateResult.reasons.join(" · ")}
                            </span>
                          </div>
                        )}

                        <div className="scores-row">
                          <ScoreGauge
                            label="Overall"
                            value={activeReview.overall_score}
                            highlight={`Grade ${activeReview.complexity_grade}`}
                          />
                          <ScoreGauge label="Security" value={activeReview.security_score} />
                          <ScoreGauge label="Performance" value={activeReview.performance_score} />
                          <ScoreGauge
                            label="Maintainability"
                            value={activeReview.maintainability_score}
                          />
                        </div>

                        <p
                          style={{
                            margin: 0,
                            fontSize: 13,
                            padding: "11px 13px",
                            background: "var(--bg-elevated)",
                            border: "1px solid var(--border)",
                            borderRadius: "var(--radius-sm)",
                            color: "var(--text-secondary)",
                          }}
                        >
                          {activeReview.summary}
                        </p>
                      </div>

                      <div className="tabs" role="tablist">
                        <button
                          type="button"
                          className={`tab-btn ${resultTab === "findings" ? "active" : ""}`}
                          onClick={() => setResultTab("findings")}
                        >
                          <ShieldCheck size={14} /> Findings ({activeReview.findings.length})
                        </button>
                        <button
                          type="button"
                          className={`tab-btn ${resultTab === "chat" ? "active" : ""}`}
                          onClick={() => setResultTab("chat")}
                        >
                          <MessageSquareCode size={14} /> AI Chat ({activeReview.messages.length})
                        </button>
                        <button
                          type="button"
                          className={`tab-btn ${resultTab === "code" ? "active" : ""}`}
                          onClick={() => setResultTab("code")}
                        >
                          <FileCode2 size={14} /> Source / Diff
                        </button>
                      </div>

                      <div className="card-body">
                        {resultTab === "findings" && (
                          <FindingsList
                            findings={activeReview.findings}
                            onStatusChange={(id, st) => void handleFindingStatus(id, st)}
                            onJumpToLine={handleJumpToLine}
                            onCopySuccess={() => pushToast("success", "Fix patch copied to clipboard!")}
                          />
                        )}
                        {resultTab === "chat" && (
                          <ChatPanel
                            reviewId={activeReview.id}
                            initialMessages={activeReview.messages}
                            onMessagesChange={handleMessagesChange}
                          />
                        )}
                        {resultTab === "code" && (
                          <DiffViewer
                            code={activeReview.code}
                            inputMode={activeReview.input_mode}
                            findings={activeReview.findings}
                            highlightedLine={highlightedLine}
                          />
                        )}
                      </div>
                    </>
                  )}
                </section>
              </div>
            </>
          )}

          {nav === "compare" && <CompareView reviews={reviews} />}

          {nav === "analytics" && <AnalyticsView data={analytics} loading={analyticsLoading} />}

          {nav === "history" && (
            <HistoryView
              reviews={reviews}
              onOpen={(id) => void openReview(id)}
              onDelete={(id) => void handleDelete(id)}
            />
          )}

          {nav === "architecture" && <ArchitectureView health={health} />}
        </main>
      </div>

      <CommandPalette
        open={paletteOpen}
        theme={theme}
        reviews={reviews}
        onClose={() => setPaletteOpen(false)}
        onNavigate={(view) => {
          setNav(view);
          setSidebarOpen(false);
        }}
        onOpenReview={(id) => void openReview(id)}
        onToggleTheme={toggleTheme}
      />

      <ToastStack
        items={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((item) => item.id !== id))}
      />
    </div>
  );
}
export default App;
