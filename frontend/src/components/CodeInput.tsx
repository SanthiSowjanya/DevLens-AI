import { useRef, useState } from "react";
import { Github, Loader2, Play, Sparkles, Upload } from "lucide-react";
import type {
  AnalyzePayload,
  FocusArea,
  GitHubImportPayload,
  InputMode,
  ProviderChoice,
  SamplePreset,
} from "../types";

interface CodeInputProps {
  samples: SamplePreset[];
  availableProviders: string[];
  submitting: boolean;
  error: string | null;
  onAnalyze: (payload: AnalyzePayload) => void;
  onImportGitHub: (payload: GitHubImportPayload) => void;
}

type StudioSourceTab = "code" | "diff" | "github";

const LANGUAGES = [
  "python",
  "typescript",
  "tsx",
  "javascript",
  "java",
  "go",
  "sql",
  "csharp",
];

const FOCUS_OPTIONS: { id: FocusArea; label: string }[] = [
  { id: "security", label: "Security" },
  { id: "performance", label: "Performance" },
  { id: "bugs", label: "Bugs" },
  { id: "quality", label: "Quality" },
  { id: "architecture", label: "Architecture" },
];

export function CodeInput({
  samples,
  availableProviders,
  submitting,
  error,
  onAnalyze,
  onImportGitHub,
}: CodeInputProps) {
  const [sourceTab, setSourceTab] = useState<StudioSourceTab>("code");
  const [title, setTitle] = useState("FastAPI Auth & User Lookup Service");
  const [filename, setFilename] = useState("auth_service.py");
  const [language, setLanguage] = useState("python");
  const [githubUrl, setGithubUrl] = useState("");
  const [provider, setProvider] = useState<ProviderChoice>("auto");
  const [focusAreas, setFocusAreas] = useState<FocusArea[]>([
    "security",
    "performance",
    "bugs",
    "quality",
  ]);
  const [code, setCode] = useState("");
  const fileRef = useRef<HTMLInputElement | null>(null);

  const toggleFocus = (area: FocusArea) => {
    setFocusAreas((prev) =>
      prev.includes(area)
        ? prev.length > 1
          ? prev.filter((item) => item !== area)
          : prev
        : [...prev, area],
    );
  };

  const applyPreset = (preset: SamplePreset) => {
    setTitle(preset.title);
    setFilename(preset.filename);
    setLanguage(preset.language);
    setSourceTab(preset.input_mode);
    setFocusAreas(preset.focus_areas);
    setCode(preset.code);
  };

  const handleFile = async (file: File) => {
    const text = await file.text();
    setFilename(file.name);
    setTitle(`Review: ${file.name}`);
    setCode(text);
    const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
    const map: Record<string, string> = {
      py: "python",
      ts: "typescript",
      tsx: "tsx",
      js: "javascript",
      jsx: "javascript",
      java: "java",
      go: "go",
      sql: "sql",
      cs: "csharp",
    };
    if (ext === "diff" || ext === "patch") {
      setSourceTab("diff");
    } else if (map[ext]) {
      setLanguage(map[ext]);
      setSourceTab("code");
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (sourceTab === "github") {
      if (!githubUrl.trim()) return;
      onImportGitHub({
        url: githubUrl.trim(),
        focus_areas: focusAreas,
        provider,
      });
      return;
    }
    if (!code.trim()) return;
    onAnalyze({
      title: title.trim() || "Untitled Code Review",
      language,
      input_mode: sourceTab as InputMode,
      filename: filename.trim() || undefined,
      code,
      focus_areas: focusAreas,
      provider,
    });
  };

  return (
    <form className="card glass-card" onSubmit={handleSubmit}>
      <div className="card-header" style={{ flexWrap: "wrap" }}>
        <h2 className="card-title">
          <Sparkles size={16} color="var(--accent-hover)" />
          Analyze Code
        </h2>
        <div className="segmented" role="tablist" aria-label="Input mode">
          <button
            type="button"
            className={sourceTab === "code" ? "active" : ""}
            onClick={() => setSourceTab("code")}
          >
            Source
          </button>
          <button
            type="button"
            className={sourceTab === "diff" ? "active" : ""}
            onClick={() => setSourceTab("diff")}
          >
            PR Diff
          </button>
          <button
            type="button"
            className={sourceTab === "github" ? "active" : ""}
            onClick={() => setSourceTab("github")}
          >
            <Github size={12} style={{ marginRight: 4, verticalAlign: "-1px" }} />
            GitHub URL
          </button>
        </div>
      </div>

      <div className="card-body stack">
        {sourceTab === "github" ? (
          <div className="stack">
            <div className="github-banner">
              <Github size={20} color="var(--accent-hover)" />
              <div>
                <strong>Import any public GitHub PR or file</strong>
                <p>
                  Paste a Pull Request URL (<code className="inline-code">/pull/123</code>) or a
                  file URL (<code className="inline-code">/blob/main/...</code>). DevLens fetches
                  the real diff or source, infers the language, and runs a full security &amp;
                  quality scan.
                </p>
              </div>
            </div>

            <div>
              <label className="field-label" htmlFor="gh-url">
                GitHub URL
              </label>
              <input
                id="gh-url"
                className="input"
                type="url"
                value={githubUrl}
                onChange={(e) => setGithubUrl(e.target.value)}
                placeholder="https://github.com/owner/repo/pull/42"
                required
              />
            </div>

            <div>
              <span className="field-label">Example Public File</span>
              <div className="chip-row">
                <button
                  type="button"
                  className="chip"
                  onClick={() =>
                    setGithubUrl(
                      "https://github.com/SanthiSowjanya/DevLens-AI/blob/main/backend/app/services/local_analyzer.py",
                    )
                  }
                >
                  Scan DevLens Analyzer
                </button>
                <button
                  type="button"
                  className="chip"
                  onClick={() =>
                    setGithubUrl(
                      "https://github.com/SanthiSowjanya/DevLens-AI/blob/main/backend/app/api/reviews.py",
                    )
                  }
                >
                  Scan DevLens Reviews API
                </button>
              </div>
            </div>

            <div className="form-grid-2">
              <div>
                <label className="field-label" htmlFor="gh-provider">
                  AI Engine
                </label>
                <select
                  id="gh-provider"
                  className="select"
                  value={provider}
                  onChange={(e) => setProvider(e.target.value as ProviderChoice)}
                >
                  <option value="auto">Auto (Best available)</option>
                  {availableProviders.includes("gemini") && (
                    <option value="gemini">Google Gemini</option>
                  )}
                  {availableProviders.includes("openai") && (
                    <option value="openai">OpenAI GPT</option>
                  )}
                  <option value="local">Local AST Engine</option>
                </select>
              </div>
              <div>
                <span className="field-label">Focus Areas</span>
                <div className="chip-row">
                  {FOCUS_OPTIONS.slice(0, 3).map((opt) => (
                    <button
                      key={opt.id}
                      type="button"
                      className={`chip ${focusAreas.includes(opt.id) ? "active" : ""}`}
                      onClick={() => toggleFocus(opt.id)}
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <>
            {samples.length > 0 && (
              <div>
                <span className="field-label">Quick Demo Presets</span>
                <div className="preset-strip">
                  {samples.map((preset) => (
                    <button
                      key={preset.id}
                      type="button"
                      className="preset-btn"
                      onClick={() => applyPreset(preset)}
                    >
                      <strong>{preset.title}</strong>
                      <span>{preset.tags.join(" · ")}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="form-grid-2">
              <div>
                <label className="field-label" htmlFor="review-title">
                  Review Title
                </label>
                <input
                  id="review-title"
                  className="input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Payment Webhook Handler"
                  required
                />
              </div>
              <div>
                <label className="field-label" htmlFor="review-file">
                  Filename (optional)
                </label>
                <input
                  id="review-file"
                  className="input"
                  value={filename}
                  onChange={(e) => setFilename(e.target.value)}
                  placeholder="service.py"
                />
              </div>
            </div>

            <div className="form-grid-2">
              <div>
                <label className="field-label" htmlFor="review-lang">
                  Language
                </label>
                <select
                  id="review-lang"
                  className="select"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value)}
                >
                  {LANGUAGES.map((lang) => (
                    <option key={lang} value={lang}>
                      {lang.toUpperCase()}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="field-label" htmlFor="review-provider">
                  AI Engine
                </label>
                <select
                  id="review-provider"
                  className="select"
                  value={provider}
                  onChange={(e) => setProvider(e.target.value as ProviderChoice)}
                >
                  <option value="auto">Auto (Best available)</option>
                  {availableProviders.includes("gemini") && (
                    <option value="gemini">Google Gemini</option>
                  )}
                  {availableProviders.includes("openai") && (
                    <option value="openai">OpenAI GPT</option>
                  )}
                  <option value="local">Local AST Engine</option>
                </select>
              </div>
            </div>

            <div>
              <span className="field-label">Focus Areas</span>
              <div className="chip-row">
                {FOCUS_OPTIONS.map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    className={`chip ${focusAreas.includes(opt.id) ? "active" : ""}`}
                    onClick={() => toggleFocus(opt.id)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 5,
                }}
              >
                <label className="field-label" htmlFor="code-editor" style={{ marginBottom: 0 }}>
                  {sourceTab === "diff" ? "Unified Git Diff" : "Source Code"}
                </label>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => fileRef.current?.click()}
                >
                  <Upload size={13} />
                  Upload File
                </button>
                <input
                  ref={fileRef}
                  type="file"
                  accept=".py,.ts,.tsx,.js,.jsx,.java,.go,.sql,.cs,.diff,.patch,.txt"
                  hidden
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) void handleFile(file);
                  }}
                />
              </div>
              <textarea
                id="code-editor"
                className="textarea code-textarea"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const file = e.dataTransfer.files?.[0];
                  if (file) void handleFile(file);
                }}
                placeholder={
                  sourceTab === "diff"
                    ? "Paste a unified git diff (lines starting with + / - / @@) or drop a .diff file..."
                    : "Paste source code here, drag & drop a file, or pick a demo preset above..."
                }
              />
              <div className="dropzone-hint">
                <span>Drag &amp; drop (.py, .ts, .tsx, .java, .diff)</span>
                <span>{code.split(/\r?\n/).filter(Boolean).length} non-empty lines</span>
              </div>
            </div>
          </>
        )}

        {error && <div className="alert-error">{error}</div>}

        <button
          type="submit"
          className="btn btn-primary"
          disabled={submitting || (sourceTab === "github" ? !githubUrl.trim() : !code.trim())}
          style={{ width: "100%", padding: "11px 16px" }}
        >
          {submitting ? (
            <>
              <Loader2 size={16} className="spin" />
              {sourceTab === "github" ? "Fetching & Analyzing…" : `Analyzing ${sourceTab}…`}
            </>
          ) : (
            <>
              {sourceTab === "github" ? <Github size={15} /> : <Play size={15} />}
              {sourceTab === "github" ? "Import & Analyze GitHub URL" : "Run AI Code Review"}
            </>
          )}
        </button>
      </div>
    </form>
  );
}
