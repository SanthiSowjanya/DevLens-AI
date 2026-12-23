interface ScoreGaugeProps {
  label: string;
  value: number;
  highlight?: string;
}

function scoreColor(value: number): string {
  if (value >= 80) return "#10b981";
  if (value >= 60) return "#f59e0b";
  return "#f43f5e";
}

export function ScoreGauge({ label, value, highlight }: ScoreGaugeProps) {
  const clamped = Math.max(0, Math.min(100, Math.round(value)));
  const size = 66;
  const stroke = 6;
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - clamped / 100);
  const color = scoreColor(clamped);

  return (
    <div className="gauge-card">
      <div style={{ position: "relative", width: size, height: size }}>
        <svg
          width={size}
          height={size}
          style={{
            transform: "rotate(-90deg)",
            filter: `drop-shadow(0 0 8px ${color}40)`,
          }}
        >
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="var(--border)"
            strokeWidth={stroke}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            style={{ transition: "stroke-dashoffset 450ms ease" }}
          />
        </svg>
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "grid",
            placeItems: "center",
          }}
        >
          <span className="gauge-value" style={{ color, fontSize: 16 }}>
            {clamped}
          </span>
        </div>
      </div>
      <span className="gauge-label">{label}</span>
      {highlight && (
        <span style={{ fontSize: 10.5, color: "var(--text-muted)" }}>{highlight}</span>
      )}
    </div>
  );
}
