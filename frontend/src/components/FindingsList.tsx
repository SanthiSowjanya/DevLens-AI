import { useMemo, useState } from "react";
import { Check, CheckCircle2, Copy, MapPin } from "lucide-react";
import type { Finding, Severity } from "../types";

interface FindingsListProps {
  findings: Finding[];
}

const SEVERITIES: Array<"all" | Severity> = ["all", "critical", "high", "medium", "low", "info"];

export function FindingsList({ findings }: FindingsListProps) {
  const [severityFilter, setSeverityFilter] = useState<"all" | Severity>("all");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const filtered = useMemo(() => {
    if (severityFilter === "all") return findings;
    return findings.filter((item) => item.severity === severityFilter);
  }, [findings, severityFilter]);

  const copyPatch = async (id: string, patch: string) => {
    await navigator.clipboard.writeText(patch);
    setCopiedId(id);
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

      {filtered.map((finding) => (
        <article key={finding.id} className="finding-card">
          <div className="finding-head">
            <div>
              <div className="chip-row" style={{ marginBottom: 6 }}>
                <span className={`badge badge-${finding.severity}`}>{finding.severity}</span>
                <span className="badge badge-neutral">{finding.category}</span>
                <span className="badge badge-neutral">{finding.rule_id}</span>
                {finding.line_start && (
                  <span className="badge badge-neutral">
                    <MapPin size={11} /> Line {finding.line_start}
                  </span>
                )}
              </div>
              <h3 className="finding-title">{finding.title}</h3>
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
        </article>
      ))}
    </div>
  );
}
