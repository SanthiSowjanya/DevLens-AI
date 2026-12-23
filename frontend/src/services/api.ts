import type {
  AnalyticsData,
  AnalyzePayload,
  ChatMessage,
  Finding,
  FindingStatus,
  GitHubImportPayload,
  HealthResponse,
  ProviderChoice,
  ReviewComparison,
  ReviewDetail,
  ReviewList,
  SamplePreset,
} from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...init?.headers,
    },
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
    } catch {
      // Keep default message
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/v1/health"),

  samples: () => request<SamplePreset[]>("/api/v1/samples"),

  analytics: () => request<AnalyticsData>("/api/v1/analytics"),

  listReviews: (params?: { search?: string; language?: string; limit?: number }) => {
    const qs = new URLSearchParams();
    if (params?.search) qs.set("search", params.search);
    if (params?.language) qs.set("language", params.language);
    if (params?.limit) qs.set("limit", String(params.limit));
    const query = qs.toString() ? `?${qs.toString()}` : "";
    return request<ReviewList>(`/api/v1/reviews${query}`);
  },

  getReview: (id: string) => request<ReviewDetail>(`/api/v1/reviews/${id}`),

  analyze: (payload: AnalyzePayload) =>
    request<ReviewDetail>("/api/v1/reviews/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  importGitHub: (payload: GitHubImportPayload) =>
    request<ReviewDetail>("/api/v1/reviews/import-github", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  compareReviews: (baseId: string, targetId: string) =>
    request<ReviewComparison>(
      `/api/v1/reviews/compare?base_id=${encodeURIComponent(baseId)}&target_id=${encodeURIComponent(targetId)}`,
    ),

  updateFindingStatus: (findingId: string, status: FindingStatus) =>
    request<Finding>(`/api/v1/reviews/findings/${findingId}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  deleteReview: (id: string) =>
    request<void>(`/api/v1/reviews/${id}`, {
      method: "DELETE",
    }),

  exportUrl: (id: string, format: "markdown" | "json") =>
    `${API_BASE}/api/v1/reviews/${id}/export?format=${format}`,

  sarifUrl: (id: string) => `${API_BASE}/api/v1/reviews/${id}/sarif`,

  async streamChat(
    reviewId: string,
    message: string,
    provider: ProviderChoice,
    handlers: {
      onUser: (msg: ChatMessage) => void;
      onDelta: (chunk: string) => void;
      onDone: (msg: ChatMessage) => void;
    },
    signal?: AbortSignal,
  ): Promise<void> {
    const response = await fetch(`${API_BASE}/api/v1/reviews/${reviewId}/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, provider }),
      signal,
    });

    if (!response.ok || !response.body) {
      throw new ApiError(`Streaming chat failed (${response.status})`, response.status);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        const dataLine = frame
          .split("\n")
          .find((line) => line.startsWith("data: "));
        if (!dataLine) continue;

        const payload = JSON.parse(dataLine.slice(6)) as
          | { type: "user"; message: ChatMessage }
          | { type: "delta"; content: string }
          | { type: "done"; message: ChatMessage };

        if (payload.type === "user") {
          handlers.onUser(payload.message);
        } else if (payload.type === "delta") {
          handlers.onDelta(payload.content);
        } else if (payload.type === "done") {
          handlers.onDone(payload.message);
        }
      }
    }
  },
};
