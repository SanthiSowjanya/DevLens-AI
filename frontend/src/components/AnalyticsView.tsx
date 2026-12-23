import { Activity, AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import type { AnalyticsData } from "../types";

interface AnalyticsViewProps {
  data: AnalyticsData | null;
  loading: boolean;
}

const SEV_COLORS: Record<string, string> = {
  critical: "#f43f5e",
  high: "#fb923c",
  medium: "#facc15",
  low: "#38bdf8",
  info: "#94a3b8",
};

const CAT_COLORS: Record<string, string> = {
  security: "#f43f5e",
  performance: "#38bdf8",
  bug: "#fb923c",
  maintainability: "#818cf8",
  style: "#94a3b8",
};

function BreakdownCard({
  title,
  counts,
  colors,
}: {
  title: string;
  counts: Record<string, number>;
  colors: Record<string, string>;
}) {
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const max = Math.max(1, ...entries.map(([, val]) => val));

  return (
    <div className="card">
      <div className="card-header">
        <h3 className="card-title">{title}</h3>
      </div>
      <div className="card-body stack" style={{ gap: 11 }}>
        {entries.length === 0 ? (
          <span style={{ color: "var(--text-muted)", fontSize: 13 }}>No data yet.</span>
        ) : (
          entries.map(([key, val]) => (
            <div key={key} className="bar-row">
              <span style={{ textTransform: "capitalize", color: "var(--text-secondary)" }}>
                {key}
              </span>
              <div className="bar-track">
                <div
                  className="bar-fill"
                  style={{
                    width: `${(val / max) * 100}%`,
                    background: colors[key] ?? "var(--accent)",
                  }}
                />
              </div>
              <strong style={{ textAlign: "right", fontFamily: "var(--font-mono)" }}>{val}</strong>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export function AnalyticsView({ data, loading }: AnalyticsViewProps) {
  if (loading || !data) {
    return (
      <div className="card">
        <div className="empty-state">Loading engineering analytics…</div>
      </div>
    );
  }

  const trend = data.recent_trend;
  const chartW = 620;
  const chartH = 220;
  const padX = 36;
  const padY = 24;
  const plotW = chartW - padX * 2;
  const plotH = chartH - padY * 2;

  const points = trend.map((pt, idx) => {
    const x =
      trend.length === 1
        ? padX + plotW / 2
        : padX + (idx / (trend.length - 1)) * plotW;
    const y = padY + (1 - pt.overall_score / 100) * plotH;
    return { x, y, pt };
  });

  const linePath = points
    .map((p, idx) => `${idx === 0 ? "M" : "L"} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(" ");
  const areaPath =
    points.length > 0
      ? `${linePath} L ${points[points.length - 1].x.toFixed(1)} ${(padY + plotH).toFixed(1)} L ${points[0].x.toFixed(1)} ${(padY + plotH).toFixed(1)} Z`
      : "";

  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">
            Total Reviews <Activity size={15} color="var(--accent-hover)" />
          </div>
          <div className="kpi-value">{data.total_reviews}</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            Avg Health Score <CheckCircle2 size={15} color="var(--success)" />
          </div>
          <div className="kpi-value" style={{ color: "var(--success)" }}>
            {data.avg_overall_score}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            Critical Findings <ShieldAlert size={15} color="var(--danger)" />
          </div>
          <div className="kpi-value" style={{ color: "var(--danger)" }}>
            {data.critical_open}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            High Priority <AlertTriangle size={15} color="var(--warning)" />
          </div>
          <div className="kpi-value" style={{ color: "var(--warning)" }}>
            {data.high_open}
          </div>
        </div>
      </div>

      <div className="analytics-grid">
        <div className="card">
          <div className="card-header">
            <h3 className="card-title">Code Quality Score Trend</h3>
            <span className="badge badge-neutral">Last {trend.length} review(s)</span>
          </div>
          <div className="card-body">
            {points.length === 0 ? (
              <div className="empty-state">Run a review to start tracking quality trends.</div>
            ) : (
              <svg
                viewBox={`0 0 ${chartW} ${chartH}`}
                style={{ width: "100%", height: 240, display: "block" }}
                role="img"
                aria-label="Overall score trend chart"
              >
                <defs>
                  <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#6366f1" stopOpacity="0.35" />
                    <stop offset="100%" stopColor="#6366f1" stopOpacity="0.0" />
                  </linearGradient>
                </defs>
                {[0, 25, 50, 75, 100].map((tick) => {
                  const y = padY + (1 - tick / 100) * plotH;
                  return (
                    <g key={tick}>
                      <line
                        x1={padX}
                        y1={y}
                        x2={chartW - padX}
                        y2={y}
                        stroke="var(--border)"
                        strokeDasharray="4 4"
                      />
                      <text
                        x={padX - 8}
                        y={y + 4}
                        textAnchor="end"
                        fill="var(--text-muted)"
                        fontSize="11"
                        fontFamily="var(--font-mono)"
                      >
                        {tick}
                      </text>
                    </g>
                  );
                })}
                {areaPath && <path d={areaPath} fill="url(#scoreGrad)" />}
                {linePath && (
                  <path
                    d={linePath}
                    fill="none"
                    stroke="#818cf8"
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                  />
                )}
                {points.map(({ x, y, pt }) => (
                  <g key={pt.review_id}>
                    <circle cx={x} cy={y} r={5} fill="#6366f1" stroke="#fff" strokeWidth={1.5} />
                    <text
                      x={x}
                      y={y - 10}
                      textAnchor="middle"
                      fill="var(--text-primary)"
                      fontSize="10.5"
                      fontFamily="var(--font-mono)"
                    >
                      {pt.overall_score}
                    </text>
                    <text
                      x={x}
                      y={chartH - 4}
                      textAnchor="middle"
                      fill="var(--text-muted)"
                      fontSize="9.5"
                    >
                      {pt.label.slice(0, 12)}
                    </text>
                  </g>
                ))}
              </svg>
            )}
          </div>
        </div>

        <BreakdownCard
          title="Findings by Severity"
          counts={data.severity_breakdown}
          colors={SEV_COLORS}
        />
      </div>

      <div className="analytics-grid">
        <BreakdownCard
          title="Findings by Category"
          counts={data.category_breakdown}
          colors={CAT_COLORS}
        />
        <BreakdownCard
          title="Reviews by Language"
          counts={data.language_breakdown}
          colors={{
            python: "#38bdf8",
            tsx: "#818cf8",
            typescript: "#6366f1",
            javascript: "#facc15",
            java: "#fb923c",
          }}
        />
      </div>
    </div>
  );
}
