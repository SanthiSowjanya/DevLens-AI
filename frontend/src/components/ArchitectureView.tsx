import { BrainCircuit, Database, ExternalLink, Layers, Server } from "lucide-react";
import type { HealthResponse } from "../types";

interface ArchitectureViewProps {
  health: HealthResponse | null;
}

const ENDPOINTS = [
  { method: "GET", path: "/api/v1/health", desc: "Service health, DB ping, active AI provider & model" },
  { method: "GET", path: "/api/v1/samples", desc: "Curated multi-language source & PR diff demo presets" },
  { method: "POST", path: "/api/v1/reviews/analyze", desc: "Analyze code/diff, compute scores, persist findings" },
  { method: "POST", path: "/api/v1/reviews/import-github", desc: "SSRF-guarded public GitHub PR / file importer" },
  { method: "GET", path: "/api/v1/reviews/compare", desc: "Compare two reviews for score deltas & regressions" },
  { method: "GET", path: "/api/v1/reviews", desc: "Paginated, searchable, language-filterable review list" },
  { method: "GET", path: "/api/v1/reviews/{id}", desc: "Full review detail with findings & chat transcript" },
  { method: "PATCH", path: "/api/v1/reviews/findings/{id}", desc: "Triage finding status (open, resolved, ignored)" },
  { method: "GET", path: "/api/v1/reviews/{id}/export", desc: "Export review as downloadable Markdown or JSON" },
  { method: "GET", path: "/api/v1/reviews/{id}/sarif", desc: "OASIS SARIF 2.1.0 export for GitHub Code Scanning" },
  { method: "DELETE", path: "/api/v1/reviews/{id}", desc: "Cascade-delete review, findings & messages" },
  { method: "POST", path: "/api/v1/reviews/{id}/chat", desc: "Contextual AI Q&A grounded in review findings" },
  { method: "POST", path: "/api/v1/reviews/{id}/chat/stream", desc: "Server-Sent Events (SSE) token streaming chat" },
  { method: "GET", path: "/api/v1/analytics", desc: "Aggregated quality trends, severity & language metrics" },
];

export function ArchitectureView({ health }: ArchitectureViewProps) {
  return (
    <div className="stack" style={{ gap: 18 }}>
      <div className="card glass-card">
        <div className="card-header">
          <h2 className="card-title">End-to-End System Architecture</h2>
          <a className="btn btn-sm btn-primary" href="/docs" target="_blank" rel="noreferrer">
            Open Swagger UI <ExternalLink size={12} />
          </a>
        </div>
        <div className="card-body">
          <div className="arch-flow">
            <div className="arch-node">
              <Layers size={20} color="#818cf8" />
              <h4>React + TypeScript SPA</h4>
              <p>
                Vite, strict TS contracts, custom CSS glass design tokens, Command Palette
                (<code className="inline-code">Ctrl+K</code>), SVG charts, and SSE streaming client.
              </p>
            </div>
            <div className="arch-node">
              <Server size={20} color="#38bdf8" />
              <h4>FastAPI REST + SSE</h4>
              <p>
                Versioned routers (<code className="inline-code">/api/v1</code>), GitHub PR
                importer, SARIF 2.1.0 exporter, rate limiting, and OpenAPI docs.
              </p>
            </div>
            <div className="arch-node">
              <BrainCircuit size={20} color="#10b981" />
              <h4>Pluggable AI Engine</h4>
              <p>
                Strategy pattern seamlessly switching between Google Gemini, OpenAI, and a built-in
                Python AST + multi-language static analysis engine.
              </p>
            </div>
            <div className="arch-node">
              <Database size={20} color="#f59e0b" />
              <h4>SQLAlchemy 2.0 Persistence</h4>
              <p>
                Normalized relational schema (<code className="inline-code">reviews</code>,{" "}
                <code className="inline-code">findings</code>,{" "}
                <code className="inline-code">chat_messages</code>) with finding triage workflow.
              </p>
            </div>
          </div>

          {health && (
            <div
              className="chip-row"
              style={{ marginTop: 16, paddingTop: 14, borderTop: "1px solid var(--border)" }}
            >
              <span className="badge badge-neutral">DB: {health.database}</span>
              <span className="badge badge-neutral">Active Engine: {health.ai_provider}</span>
              <span className="badge badge-neutral">Model: {health.ai_model}</span>
              <span className="badge badge-neutral">
                Live LLM: {health.live_llm_configured ? "Configured" : "Fallback Ready"}
              </span>
              <span className="badge badge-neutral">Version: v{health.version}</span>
            </div>
          )}
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h3 className="card-title">API Contract Reference</h3>
          <span className="badge badge-neutral">{ENDPOINTS.length} endpoints</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Method</th>
                <th>Endpoint</th>
                <th>Description</th>
              </tr>
            </thead>
            <tbody>
              {ENDPOINTS.map((ep) => (
                <tr key={`${ep.method}-${ep.path}`}>
                  <td>
                    <span className={`method-badge method-${ep.method}`}>{ep.method}</span>
                  </td>
                  <td>
                    <code className="inline-code">{ep.path}</code>
                  </td>
                  <td style={{ color: "var(--text-secondary)" }}>{ep.desc}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
