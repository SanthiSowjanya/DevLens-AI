import { useEffect, useRef } from "react";
import type { Finding, InputMode } from "../types";

interface DiffViewerProps {
  code: string;
  inputMode: InputMode;
  findings: Finding[];
  highlightedLine?: number | null;
}

export function DiffViewer({
  code,
  inputMode,
  findings,
  highlightedLine,
}: DiffViewerProps) {
  const flaggedLines = new Set<number>(
    findings
      .filter((f) => f.status === "open")
      .map((f) => f.line_start)
      .filter((n): n is number => n !== null),
  );
  const lines = code.split(/\r?\n/);
  const targetRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (highlightedLine && targetRef.current) {
      targetRef.current.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [highlightedLine]);

  return (
    <div className="diff-view" role="region" aria-label="Source and diff viewer">
      {lines.map((line, index) => {
        const lineNo = index + 1;
        let kind = "";
        if (inputMode === "diff") {
          if (line.startsWith("@@")) kind = "hunk";
          else if (line.startsWith("+") && !line.startsWith("+++")) kind = "add";
          else if (line.startsWith("-") && !line.startsWith("---")) kind = "del";
        }
        const flagged = flaggedLines.has(lineNo);
        const isHighlighted = highlightedLine === lineNo;
        return (
          <div
            key={lineNo}
            ref={isHighlighted ? targetRef : undefined}
            className={`diff-line ${kind} ${flagged ? "flagged" : ""} ${isHighlighted ? "pulse-line" : ""}`}
            title={flagged ? `Open finding reported on line ${lineNo}` : undefined}
          >
            <span className="diff-line-no">{lineNo}</span>
            <span>{line || " "}</span>
          </div>
        );
      })}
    </div>
  );
}
