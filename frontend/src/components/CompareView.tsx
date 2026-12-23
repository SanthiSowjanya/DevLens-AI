import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, GitCompare, Loader2, PlusCircle, MinusCircle } from "lucide-react";
import { api } from "../services/api";
import type { ReviewComparison, ReviewSummary } from "../types";

interface CompareViewProps {
  reviews: ReviewSummary[];
}

function DeltaPill({ label, delta }: { label: string; delta: number }) {
  const tone = delta > 0 ? "delta-pos" : delta < 0 ? "delta-neg" : "delta-zero";
  const prefix = delta > 0 ? "+" : "";
  return (
    <div className="kpi-card">
      <div className="kpi-label">{label}</div>
      <div className={`kpi-value ${tone}`}>
        {prefix}
        {delta}
      </div>
      <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 4 }}>
        {delta > 0 ? "Improvement" : delta < 0 ? "Regression" : "Unchanged"}
      </div>
    </div>
  );
}

export function CompareView({ reviews }: CompareViewProps) {
  const [baseId, setBaseId] = useState(reviews[1]?.id ?? reviews[0]?.id ?? "");
  const [targetId, setTargetId] = useState(reviews[0]?.id ?? "");
  const [comparison, setComparison] = useState<ReviewComparison | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!baseId && reviews.length > 0) setBaseId(reviews[Math.min(1, reviews.length - 1)].id);
    if (!targetId && reviews.length > 0) setTargetId(reviews[0].id);
  }, [reviews, baseId, targetId]);

  const runCompare = async (b: string, t: string) => {
    if (!b || !t) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.compareReviews(b, t);
      setComparison(data);
    } catch (err) {
      setError((err as Error).message || "Could not compare reviews.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (baseId && targetId && reviews.length >= 2) {
      void runCompare(baseId, targetId);
    }
  }, [baseId, targetId, reviews.length]);

  if (reviews.length < 2) {
    return (
      <div className="card">
        <div className="empty-state">
          <GitCompare size={38} color="var(--accent-hover)" />
          <h3 style={{ margin: "12px 0 4px", color: "var(--text-primary)" }}>
            Run at least 2 reviews to compare
          </h3>
          <p style={{ margin: 0 }}>
            Analyze a "Before" snippet and an "After Fix" snippet to track score deltas and fixed issues.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="card">
        <div className="card-header">
          <h2 className="card-title">
            <GitCompare size={16} color="var(--accent-hover)" />
            Before vs. After Regression Comparison
          </h2>
          <button
            type="button"
            className="btn btn-sm btn-primary"
            onClick={() => void runCompare(baseId, targetId)}
            disabled={loading}
          >
            {loading ? <Loader2 size={14} className="spin" /> : "Refresh Diff"}
          </button>
        </div>
        <div className="card-body">
          <div className="compare-picker">
            <div>
              <label className="field-label" htmlFor="compare-base">
                Baseline Review (Before)
              </label>
              <select
                id="compare-base"
                className="select"
                value={baseId}
                onChange={(e) => setBaseId(e.target.value)}
              >
                {reviews.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title} ({r.overall_score}/100 · {r.findings_count} findings)
                  </option>
                ))}
              </select>
            </div>
            <div className="compare-arrow">
              <ArrowRight size={20} color="var(--accent-hover)" />
            </div>
            <div>
              <label className="field-label" htmlFor="compare-target">
                Target Review (After)
              </label>
              <select
                id="compare-target"
                className="select"
                value={targetId}
                onChange={(e) => setTargetId(e.target.value)}
              >
                {reviews.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title} ({r.overall_score}/100 · {r.findings_count} findings)
                  </option>
                ))}
              </select>
            </div>
          </div>
          {error && (
            <div className="alert-error" style={{ marginTop: 12 }}>
              {error}
            </div>
          )}
        </div>
      </div>

      {comparison && (
        <>
          <div className="kpi-grid">
            <DeltaPill label="Overall Score Delta" delta={comparison.overall_delta} />
            <DeltaPill label="Security Delta" delta={comparison.security_delta} />
            <DeltaPill label="Performance Delta" delta={comparison.performance_delta} />
            <DeltaPill label="Maintainability Delta" delta={comparison.maintainability_delta} />
          </div>

          <div className="compare-columns">
            <div className="card">
              <div className="card-header">
                <h3 className="card-title" style={{ color: "var(--success)" }}>
                  <CheckCircle2 size={15} /> Fixed / Resolved ({comparison.resolved_findings.length})
                </h3>
              </div>
              <div className="card-body stack" style={{ gap: 8 }}>
                {comparison.resolved_findings.length === 0 ? (
                  <span style={{ color: "var(--text-muted)", fontSize: 12.5 }}>
                    No findings removed between these reviews.
                  </span>
                ) : (
                  comparison.resolved_findings.map((f, idx) => (
                    <div key={`${f.rule_id}-${idx}`} className="compare-item resolved">
                      <span className={`badge badge-${f.severity}`}>{f.severity}</span>
                      <strong>{f.title}</strong>
                      <small>{f.rule_id}</small>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title" style={{ color: "var(--danger)" }}>
                  <PlusCircle size={15} /> Newly Introduced ({comparison.new_findings.length})
                </h3>
              </div>
              <div className="card-body stack" style={{ gap: 8 }}>
                {comparison.new_findings.length === 0 ? (
                  <span style={{ color: "var(--text-muted)", fontSize: 12.5 }}>
                    No new issues introduced — great job!
                  </span>
                ) : (
                  comparison.new_findings.map((f, idx) => (
                    <div key={`${f.rule_id}-${idx}`} className="compare-item added">
                      <span className={`badge badge-${f.severity}`}>{f.severity}</span>
                      <strong>{f.title}</strong>
                      <small>{f.rule_id}</small>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h3 className="card-title" style={{ color: "var(--text-secondary)" }}>
                  <MinusCircle size={15} /> Persisting ({comparison.persisting_findings.length})
                </h3>
              </div>
              <div className="card-body stack" style={{ gap: 8 }}>
                {comparison.persisting_findings.length === 0 ? (
                  <span style={{ color: "var(--text-muted)", fontSize: 12.5 }}>
                    Zero overlapping issues remain.
                  </span>
                ) : (
                  comparison.persisting_findings.map((f, idx) => (
                    <div key={`${f.rule_id}-${idx}`} className="compare-item">
                      <span className={`badge badge-${f.severity}`}>{f.severity}</span>
                      <strong>{f.title}</strong>
                      <small>{f.rule_id}</small>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
