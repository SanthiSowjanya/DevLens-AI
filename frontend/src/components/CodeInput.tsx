import { useRef, useState } from "react";
import { Loader2, Play, Sparkles, Upload } from "lucide-react";
import type {
  AnalyzePayload,
  FocusArea,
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
}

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
}: CodeInputProps) {
  const [title, setTitle] = useState("FastAPI Auth & User Lookup Service");
  const [filename, setFilename] = useState("auth_service.py");
  const [language, setLanguage] = useState("python");
  const [inputMode, setInputMode] = useState<InputMode>("code");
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
    setInputMode(preset.input_mode);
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
      diff: language,
      patch: language,
    };
    if (ext === "diff" || ext === "patch") {
      setInputMode("diff");
    } else if (map[ext]) {
      setLanguage(map[ext]);
      setInputMode("code");
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!code.trim()) return;
    onAnalyze({
      title: title.trim() || "Untitled Code Review",
      language,
      input_mode: inputMode,
      filename: filename.trim() || undefined,
      code,
      focus_areas: focusAreas,
      provider,
    });
  };

  return (
    <form className="card" onSubmit={handleSubmit}>
      <div className="card-header">
        <h2 className="card-title">
          <Sparkles size={16} color="var(--accent-hover)" />
          New Code / PR Review
        </h2>
        <div className="segmented" role="tablist" aria-label="Input mode">
          <button
            type="button"
            className={inputMode === "code" ? "active" : ""}
            onClick={() => setInputMode("code")}
          >
            Source Code
          </button>
          <button
            type="button"
            className={inputMode === "diff" ? "active" : ""}
            onClick={() => setInputMode("diff")}
          >
            PR Diff
          </button>
        </div>
      </div>

      <div className="card-body stack">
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
              {inputMode === "diff" ? "Unified Git Diff" : "Source Code"}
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
              inputMode === "diff"
                ? "Paste a unified git diff (lines starting with + / - / @@) or drop a .diff file..."
                : "Paste source code here, drag & drop a file, or pick a demo preset above..."
            }
          />
          <div className="dropzone-hint">
            <span>Supports drag-and-drop (.py, .ts, .tsx, .java, .diff)</span>
            <span>{code.split(/\r?\n/).filter(Boolean).length} non-empty lines</span>
          </div>
        </div>

        {error && <div className="alert-error">{error}</div>}

        <button
          type="submit"
          className="btn btn-primary"
          disabled={submitting || !code.trim()}
          style={{ width: "100%", padding: "11px 16px" }}
        >
          {submitting ? (
            <>
              <Loader2 size={16} className="spin" />
              Analyzing {inputMode}...
            </>
          ) : (
            <>
              <Play size={15} />
              Run AI Code Review
            </>
          )}
        </button>
      </div>
    </form>
  );
}
