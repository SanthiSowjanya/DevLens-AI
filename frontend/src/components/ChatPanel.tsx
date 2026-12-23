import { useEffect, useRef, useState } from "react";
import { Loader2, Send, Sparkles } from "lucide-react";
import { api } from "../services/api";
import type { ChatMessage, ProviderChoice } from "../types";

interface ChatPanelProps {
  reviewId: string;
  initialMessages: ChatMessage[];
  onMessagesChange: (messages: ChatMessage[]) => void;
}

const QUICK_PROMPTS = [
  "Explain the security risks",
  "Show priority fix patches",
  "Suggest unit test cases",
  "Any performance bottlenecks?",
];

/** Minimal, XSS-safe Markdown-ish renderer for assistant chat bubbles. */
function renderFormattedText(text: string) {
  const parts = text.split(/(```[\s\S]*?```)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("```") && part.endsWith("```")) {
      const inner = part.slice(3, -3).replace(/^[a-zA-Z0-9_-]+\n/, "");
      return (
        <pre key={idx} className="code-block" style={{ margin: "8px 0" }}>
          <code>{inner.trim()}</code>
        </pre>
      );
    }
    return (
      <span key={idx} style={{ whiteSpace: "pre-wrap" }}>
        {part.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((seg, sIdx) => {
          if (seg.startsWith("**") && seg.endsWith("**")) {
            return <strong key={sIdx}>{seg.slice(2, -2)}</strong>;
          }
          if (seg.startsWith("`") && seg.endsWith("`")) {
            return (
              <code key={sIdx} className="inline-code">
                {seg.slice(1, -1)}
              </code>
            );
          }
          return seg;
        })}
      </span>
    );
  });
}

export function ChatPanel({
  reviewId,
  initialMessages,
  onMessagesChange,
}: ChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [streamingText, setStreamingText] = useState("");
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    setMessages(initialMessages);
    setStreamingText("");
    setError(null);
    return () => abortRef.current?.abort();
  }, [reviewId, initialMessages]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, streamingText]);

  const send = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;

    setBusy(true);
    setError(null);
    setInput("");
    setStreamingText("");

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    let currentList = messages;
    try {
      await api.streamChat(
        reviewId,
        trimmed,
        "auto" as ProviderChoice,
        {
          onUser: (userMsg) => {
            currentList = [...currentList, userMsg];
            setMessages(currentList);
          },
          onDelta: (chunk) => {
            setStreamingText((prev) => prev + chunk);
          },
          onDone: (assistantMsg) => {
            const finalList = [...currentList, assistantMsg];
            setMessages(finalList);
            setStreamingText("");
            onMessagesChange(finalList);
          },
        },
        controller.signal,
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        setError((err as Error).message || "Failed to stream AI reply.");
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack" style={{ gap: 12 }}>
      <div className="chip-row">
        {QUICK_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            className="chip"
            disabled={busy}
            onClick={() => void send(prompt)}
          >
            <Sparkles size={11} />
            {prompt}
          </button>
        ))}
      </div>

      <div className="chat-messages">
        {messages.length === 0 && !streamingText && (
          <div className="empty-state" style={{ padding: "24px 12px" }}>
            Ask follow-up questions about this review — SSE streaming keeps replies snappy and grounded in your findings.
          </div>
        )}

        {messages.map((msg) => (
          <div key={msg.id} className={`chat-bubble ${msg.role}`}>
            <div>{renderFormattedText(msg.content)}</div>
            <div className="chat-meta">
              {msg.role === "assistant" ? `AI (${msg.provider_used})` : "You"} ·{" "}
              {new Date(msg.created_at).toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </div>
          </div>
        ))}

        {streamingText && (
          <div className="chat-bubble assistant">
            <div>{renderFormattedText(streamingText)}</div>
            <div className="chat-meta">Streaming response…</div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      {error && <div className="alert-error">{error}</div>}

      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          void send(input);
        }}
      >
        <input
          className="input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask how to fix a finding, write tests, or improve architecture…"
          disabled={busy}
        />
        <button type="submit" className="btn btn-primary" disabled={busy || !input.trim()}>
          {busy ? <Loader2 size={15} className="spin" /> : <Send size={15} />}
          Send
        </button>
      </form>
    </div>
  );
}
