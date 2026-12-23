import { CheckCircle2, Info, X, XCircle } from "lucide-react";

export interface ToastItem {
  id: string;
  tone: "success" | "error" | "info";
  message: string;
}

interface ToastStackProps {
  items: ToastItem[];
  onDismiss: (id: string) => void;
}

export function ToastStack({ items, onDismiss }: ToastStackProps) {
  if (items.length === 0) return null;

  return (
    <div className="toast-stack" role="status" aria-live="polite">
      {items.map((item) => (
        <div key={item.id} className={`toast toast-${item.tone}`}>
          {item.tone === "success" && <CheckCircle2 size={16} />}
          {item.tone === "error" && <XCircle size={16} />}
          {item.tone === "info" && <Info size={16} />}
          <span>{item.message}</span>
          <button
            type="button"
            className="toast-close"
            onClick={() => onDismiss(item.id)}
            aria-label="Dismiss notification"
          >
            <X size={14} />
          </button>
        </div>
      ))}
    </div>
  );
}
