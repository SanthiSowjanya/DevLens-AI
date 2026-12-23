import type { Finding, InputMode } from "../types";

interface DiffViewerProps {
  code: string;
  inputMode: InputMode;
  findings: Finding[];
}

export function DiffViewer({ code, inputMode, findings }: DiffViewerProps) {
  const flaggedLines = new Set<number>(
    findings.map((f) => f.line_start).filter((n): n is number => n !== null),
  );
  const lines = code.split(/\r?\n/);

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
        return (
          <div
            key={lineNo}
            className={`diff-line ${kind} ${flagged ? "flagged" : ""}`}
            title={flagged ? `Finding reported on line ${lineNo}` : undefined}
          >
            <span className="diff-line-no">{lineNo}</span>
            <span>{line || " "}</span>
          </div>
        );
      })}
    </div>
  );
}
