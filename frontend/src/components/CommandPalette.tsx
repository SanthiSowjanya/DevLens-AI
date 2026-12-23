import { useEffect, useMemo, useRef, useState } from "react";
import {
  BarChart3,
  BookOpen,
  Code2,
  ExternalLink,
  GitCompare,
  History,
  Moon,
  Search,
  Sparkles,
  Sun,
} from "lucide-react";
import type { NavView, ReviewSummary } from "../types";

interface CommandPaletteProps {
  open: boolean;
  theme: "dark" | "light";
  reviews: ReviewSummary[];
  onClose: () => void;
  onNavigate: (view: NavView) => void;
  onOpenReview: (id: string) => void;
  onToggleTheme: () => void;
}

interface PaletteAction {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: React.ReactNode;
  run: () => void;
}

export function CommandPalette({
  open,
  theme,
  reviews,
  onClose,
  onNavigate,
  onOpenReview,
  onToggleTheme,
}: CommandPaletteProps) {
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const actions = useMemo<PaletteAction[]>(() => {
    const base: PaletteAction[] = [
      {
        id: "nav-studio",
        group: "Navigate",
        label: "Go to Review Studio",
        hint: "Analyze code / PR diff / GitHub URL",
        icon: <Code2 size={15} />,
        run: () => onNavigate("studio"),
      },
      {
        id: "nav-compare",
        group: "Navigate",
        label: "Go to Compare Reviews",
        hint: "Before vs after score & finding diffs",
        icon: <GitCompare size={15} />,
        run: () => onNavigate("compare"),
      },
      {
        id: "nav-analytics",
        group: "Navigate",
        label: "Go to Quality Analytics",
        hint: "Trends & severity breakdowns",
        icon: <BarChart3 size={15} />,
        run: () => onNavigate("analytics"),
      },
      {
        id: "nav-history",
        group: "Navigate",
        label: "Go to Review History",
        hint: "Search, export MD/JSON/SARIF",
        icon: <History size={15} />,
        run: () => onNavigate("history"),
      },
      {
        id: "nav-arch",
        group: "Navigate",
        label: "Go to Architecture & API",
        hint: "14 REST & SSE endpoints",
        icon: <BookOpen size={15} />,
        run: () => onNavigate("architecture"),
      },
      {
        id: "theme-toggle",
        group: "Actions",
        label: `Switch to ${theme === "dark" ? "Light" : "Dark"} Theme`,
        icon: theme === "dark" ? <Sun size={15} /> : <Moon size={15} />,
        run: () => onToggleTheme(),
      },
      {
        id: "open-docs",
        group: "Actions",
        label: "Open FastAPI Swagger UI (/docs)",
        icon: <ExternalLink size={15} />,
        run: () => window.open("/docs", "_blank", "noreferrer"),
      },
    ];

    const reviewItems: PaletteAction[] = reviews.slice(0, 10).map((r) => ({
      id: `rev-${r.id}`,
      group: "Saved Reviews",
      label: r.title,
      hint: `${r.language.toUpperCase()} · Score ${r.overall_score} · ${r.findings_count} findings`,
      icon: <Sparkles size={15} />,
      run: () => onOpenReview(r.id),
    }));

    return [...base, ...reviewItems];
  }, [reviews, theme, onNavigate, onOpenReview, onToggleTheme]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return actions;
    return actions.filter(
      (a) =>
        a.label.toLowerCase().includes(q) ||
        (a.hint ?? "").toLowerCase().includes(q) ||
        a.group.toLowerCase().includes(q),
    );
  }, [actions, query]);

  if (!open) return null;

  return (
    <div className="palette-backdrop" onClick={onClose} role="dialog" aria-modal="true">
      <div className="palette-modal" onClick={(e) => e.stopPropagation()}>
        <div className="palette-input-wrap">
          <Search size={16} color="var(--text-muted)" />
          <input
            ref={inputRef}
            className="palette-input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Jump to view, saved review, or action…"
          />
          <kbd className="kbd">ESC</kbd>
        </div>

        <div className="palette-list">
          {filtered.length === 0 ? (
            <div className="empty-state" style={{ padding: 24 }}>
              No matching commands or reviews.
            </div>
          ) : (
            filtered.map((action) => (
              <button
                key={action.id}
                type="button"
                className="palette-item"
                onClick={() => {
                  action.run();
                  onClose();
                }}
              >
                <span className="palette-item-icon">{action.icon}</span>
                <span className="palette-item-main">
                  <strong>{action.label}</strong>
                  {action.hint && <small>{action.hint}</small>}
                </span>
                <span className="badge badge-neutral">{action.group}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
