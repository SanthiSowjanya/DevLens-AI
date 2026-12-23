import { useMemo, useState } from "react";
import { Check, CheckCircle2, Copy, EyeOff, MapPin, RotateCcw } from "lucide-react";
import type { Finding, FindingStatus, Severity } from "../types";

interface FindingsListProps {
  findings: Finding[];
  onStatusChange: (findingId: string, status: FindingStatus) => void;
  onJumpToLine: (line: number) => void;
  onCopySuccess: () => void;
}

const SEVERITIES: Array<"all" | Severity> = ["all", "critical", "high", "medium", "low", "info"];

export function FindingsList({
  findings,
  onStatusChange,
  onJumpToLine,
  onCopySuccess,
}: FindingsListProps) {
  const [severityFilter, setSeverityFilter] = useState<"all" | Severity>("all");
  const [showResolved, setShowResolved] = useState(true);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const resolvedCount = findings.filter((f) => f.status === "resolved").length;
  const ignoredCount = findings.filter((f) => f.status === "ignored").length;
  const activeCount = findings.length - resolvedCount - ignoredCount;
  const progressPct =
    findings.length > 0 ? Math.round(((resolvedCount + ignoredCount) / findings.length) * 100) : 100;

  const filtered = useMemo(() => {
    return findings.filter((item) => {
      if (severityFilter !== "all" && item.severity !== severityFilter) return false;
      if (!showResolved && item.status !== "open") return false;
      return true;
    });
  }, [findings, severityFilter, showResolved]);

  const copyPatch = async (id: string, patch: string) => {
    await navigator.clipboard.writeText(patch);
    setCopiedId(id);
    onCopySuccess();
    setTimeout(() => setCopiedId((curr) => (curr === id ? null : curr)), 1600);
  };

  if (findings.length === 0) {
    return (
      <div className="empty-state">
        <CheckCircle2 size={36} color="var(--success)" />
        <h3 style={{ margin: "10px 0 4px", color: "var(--text-primary)" }}>
          No issues detected
        </h3>
        <p style={{ margin: 0 }}>
          This snippet passed all security, bug, performance, and maintainability checks.
        </p>
      </div>
    );
  }

  return (
    <div className="stack">
      <div className="resolution-bar">
        <div className="resolution-bar-top">
          <span>
            <strong>Remediation Progress:</strong> {resolvedCount + ignoredCount} /{" "}
            {findings.length} triaged ({activeCount} open)
          </span>
          <span style={{ fontFamily: "var(--font-mono)", fontWeight: 700, color: "var(--success)" }}>
            {progressPct}%
          </span>
        </div>
        <div className="bar-track" style={{ height: 8 }}>
          <div
            className="bar-fill"
            style={{
              width: `${progressPct}%`,
              background: "linear-gradient(90deg, #6366f1 0%, #10b981 100%)",
            }}
          />
        </div>
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 10,
          flexWrap: "wrap",
        }}
      >
        <div className="chip-row">
          {SEVERITIES.map((sev) => {
            const count =
              sev === "all"
                ? findings.length
                : findings.filter((f) => f.severity === sev).length;
            if (sev !== "all" && count === 0) return null;
            return (
              <button
                key={sev}
                type="button"
                className={`chip ${severityFilter === sev ? "active" : ""}`}
                onClick={() => setSeverityFilter(sev)}
              >
                {sev === "all" ? "All" : sev.toUpperCase()} ({count})
              </button>
            );
          })}
        </div>
        <button
          type="button"
          className="chip"
          onClick={() => setShowResolved((prev) => !prev)}
        >
          {showResolved ? "Hide triaged" : "Show all"}
        </button>
      </div>

      {filtered.length === 0 ? (
        <div className="empty-state" style={{ padding: 24 }}>
          No findings match your active filter.
        </div>
      ) : (
        filtered.map((finding) => {
          const isTriaged = finding.status !== "open";
          return (
            <article
              key={finding.id}
              className={`finding-card ${isTriaged ? `finding-${finding.status}` : ""}`}
            >
              <div className="finding-head">
                <div>
                  <div className="chip-row" style={{ marginBottom: 6 }}>
                    <span className={`badge badge-${finding.severity}`}>{finding.severity}</span>
                    <span className="badge badge-neutral">{finding.category}</span>
                    <span className="badge badge-neutral">{finding.rule_id}</span>
                    {finding.status !== "open" && (
                      <span
                        className={`badge ${
                          finding.status === "resolved" ? "badge-resolved" : "badge-info"
                        }`}
                      >
                        {finding.status}
                      </span>
                    )}
                    {finding.line_start && (
                      <button
                        type="button"
                        className="badge badge-neutral badge-clickable"
                        onClick={() => onJumpToLine(finding.line_start!)}
                        title="Jump to line in Source / Diff tab"
                      >
                        <MapPin size={11} /> Line {finding.line_start}
                      </button>
                    )}
                  </div>
                  <h3 className={`finding-title ${isTriaged ? "strike-title" : ""}`}>
                    {finding.title}
                  </h3>
                </div>
                <span className="badge badge-neutral" title="Detection confidence">
                  {finding.confidence}% conf
                </span>
              </div>

              <p style={{ margin: 0, fontSize: 13, color: "var(--text-secondary)" }}>
                {finding.description}
              </p>

              {finding.snippet && (
                <pre className="code-block">
                  <code>{finding.snippet}</code>
                </pre>
              )}

              <div style={{ fontSize: 12.5 }}>
                <strong style={{ color: "var(--text-primary)" }}>Recommendation: </strong>
                <span style={{ color: "var(--text-secondary)" }}>{finding.suggestion}</span>
              </div>

              {finding.patch_code && (
                <div>
                  <div className="patch-header">
                    <span>Suggested Fix</span>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => void copyPatch(finding.id, finding.patch_code!)}
                    >
                      {copiedId === finding.id ? (
                        <>
                          <Check size={12} color="var(--success)" />
                          Copied
                        </>
                      ) : (
                        <>
                          <Copy size={12} />
                          Copy Patch
                        </>
                      )}
                    </button>
                  </div>
                  <pre className="code-block" style={{ borderColor: "rgba(16,185,129,0.28)" }}>
                    <code>{finding.patch_code}</code>
                  </pre>
                </div>
              )}

              <div className="finding-actions">
                {finding.status === "open" ? (
                  <>
                    <button
                      type="button"
                      className="btn btn-sm btn-resolve"
                      onClick={() => onStatusChange(finding.id, "resolved")}
                    >
                      <CheckCircle2 size={13} /> Mark Resolved
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => onStatusChange(finding.id, "ignored")}
                    >
                      <EyeOff size={13} /> Ignore
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => onStatusChange(finding.id, "open")}
                  >
                    <RotateCcw size={13} /> Reopen
                  </button>
                )}
              </div>
            </article>
          );
        })
      )}
    </div>
  );
}
