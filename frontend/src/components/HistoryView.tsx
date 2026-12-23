import { useMemo, useState } from "react";
import { Download, ExternalLink, Search, Trash2 } from "lucide-react";
import { api } from "../services/api";
import type { ReviewSummary } from "../types";

interface HistoryViewProps {
  reviews: ReviewSummary[];
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
}

function scoreClass(score: number): string {
  if (score >= 80) return "score-good";
  if (score >= 60) return "score-mid";
  return "score-bad";
}

export function HistoryView({ reviews, onOpen, onDelete }: HistoryViewProps) {
  const [search, setSearch] = useState("");
  const [langFilter, setLangFilter] = useState("all");

  const languages = useMemo(
    () => Array.from(new Set(reviews.map((r) => r.language))).sort(),
    [reviews],
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return reviews.filter((r) => {
      const matchLang = langFilter === "all" || r.language === langFilter;
      const matchSearch =
        !q ||
        r.title.toLowerCase().includes(q) ||
        (r.filename ?? "").toLowerCase().includes(q);
      return matchLang && matchSearch;
    });
  }, [reviews, search, langFilter]);

  return (
    <div className="card">
      <div className="card-header" style={{ flexWrap: "wrap" }}>
        <h2 className="card-title">Review History ({filtered.length})</h2>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <div style={{ position: "relative" }}>
            <Search
              size={14}
              style={{
                position: "absolute",
                left: 10,
                top: "50%",
                transform: "translateY(-50%)",
                color: "var(--text-muted)",
              }}
            />
            <input
              className="input"
              style={{ paddingLeft: 32, width: 220 }}
              placeholder="Search title or file…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select
            className="select"
            style={{ width: 140 }}
            value={langFilter}
            onChange={(e) => setLangFilter(e.target.value)}
          >
            <option value="all">All languages</option>
            {languages.map((lang) => (
              <option key={lang} value={lang}>
                {lang.toUpperCase()}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="table-wrap">
        {filtered.length === 0 ? (
          <div className="empty-state">No reviews match your filter.</div>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Review</th>
                <th>Lang / Mode</th>
                <th>Score</th>
                <th>Findings</th>
                <th>Engine</th>
                <th>Created</th>
                <th style={{ textAlign: "right" }}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((item) => (
                <tr key={item.id}>
                  <td>
                    <strong style={{ display: "block" }}>{item.title}</strong>
                    <span style={{ fontSize: 11.5, color: "var(--text-muted)" }}>
                      {item.filename ?? "untitled"} · {item.lines_of_code} LOC
                    </span>
                  </td>
                  <td>
                    <span className="badge badge-neutral">
                      {item.language.toUpperCase()} · {item.input_mode}
                    </span>
                  </td>
                  <td>
                    <span className={`score-pill ${scoreClass(item.overall_score)}`}>
                      {item.overall_score} ({item.complexity_grade})
                    </span>
                  </td>
                  <td>
                    <span>{item.findings_count} total</span>
                    {item.critical_count > 0 && (
                      <span
                        className="badge badge-critical"
                        style={{ marginLeft: 6 }}
                      >
                        {item.critical_count} crit
                      </span>
                    )}
                  </td>
                  <td>
                    <span className="badge badge-neutral">{item.provider_used}</span>
                  </td>
                  <td style={{ color: "var(--text-muted)", fontSize: 12 }}>
                    {new Date(item.created_at).toLocaleString()}
                  </td>
                  <td style={{ textAlign: "right" }}>
                    <div style={{ display: "inline-flex", gap: 6 }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        onClick={() => onOpen(item.id)}
                      >
                        <ExternalLink size={12} /> Open
                      </button>
                      <a
                        className="btn btn-sm"
                        href={api.exportUrl(item.id, "markdown")}
                        download
                        title="Download Markdown report"
                      >
                        <Download size={12} />
                      </a>
                      <button
                        type="button"
                        className="btn btn-sm btn-danger"
                        onClick={() => onDelete(item.id)}
                        title="Delete review"
                      >
                        <Trash2 size={12} />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
