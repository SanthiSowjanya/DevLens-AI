export type Severity = "critical" | "high" | "medium" | "low" | "info";
export type Category = "security" | "performance" | "bug" | "maintainability" | "style";
export type FindingStatus = "open" | "resolved" | "ignored";
export type InputMode = "code" | "diff";
export type FocusArea = "security" | "performance" | "quality" | "architecture" | "bugs";
export type ProviderChoice = "auto" | "gemini" | "openai" | "local";
export type NavView = "studio" | "compare" | "analytics" | "history" | "architecture";

export interface HealthResponse {
  status: "ok";
  app: string;
  version: string;
  environment: string;
  database: "connected" | "error";
  ai_provider: "gemini" | "openai" | "local";
  ai_model: string;
  live_llm_configured: boolean;
  available_providers: string[];
  total_reviews: number;
}

export interface Finding {
  id: string;
  rule_id: string;
  severity: Severity;
  category: Category;
  title: string;
  description: string;
  line_start: number | null;
  line_end: number | null;
  snippet: string | null;
  suggestion: string;
  patch_code: string | null;
  confidence: number;
  status: FindingStatus;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  provider_used: string;
  created_at: string;
}

export interface ReviewSummary {
  id: string;
  title: string;
  language: string;
  input_mode: InputMode;
  filename: string | null;
  overall_score: number;
  security_score: number;
  performance_score: number;
  maintainability_score: number;
  complexity_grade: string;
  risk_level: string;
  provider_used: string;
  model_used: string;
  lines_of_code: number;
  analysis_ms: number;
  findings_count: number;
  open_count: number;
  resolved_count: number;
  critical_count: number;
  high_count: number;
  created_at: string;
}

export interface ReviewDetail extends ReviewSummary {
  code: string;
  summary: string;
  focus_areas: string[];
  findings: Finding[];
  messages: ChatMessage[];
}

export interface ReviewList {
  items: ReviewSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface AnalyzePayload {
  title: string;
  language: string;
  input_mode: InputMode;
  filename?: string;
  code: string;
  focus_areas: FocusArea[];
  provider: ProviderChoice;
}

export interface GitHubImportPayload {
  url: string;
  focus_areas: FocusArea[];
  provider: ProviderChoice;
}

export interface ComparisonFindingItem {
  rule_id: string;
  severity: Severity;
  category: Category;
  title: string;
  line_start: number | null;
  status: FindingStatus;
}

export interface ReviewComparison {
  base: ReviewSummary;
  target: ReviewSummary;
  overall_delta: number;
  security_delta: number;
  performance_delta: number;
  maintainability_delta: number;
  resolved_findings: ComparisonFindingItem[];
  new_findings: ComparisonFindingItem[];
  persisting_findings: ComparisonFindingItem[];
}

export interface SamplePreset {
  id: string;
  title: string;
  description: string;
  language: string;
  input_mode: InputMode;
  filename: string;
  focus_areas: FocusArea[];
  code: string;
  tags: string[];
}

export interface ScoreTrendPoint {
  review_id: string;
  label: string;
  overall_score: number;
  security_score: number;
  performance_score: number;
  maintainability_score: number;
  created_at: string;
}

export interface AnalyticsData {
  total_reviews: number;
  total_findings: number;
  avg_overall_score: number;
  avg_security_score: number;
  avg_performance_score: number;
  avg_maintainability_score: number;
  critical_open: number;
  high_open: number;
  severity_breakdown: Record<string, number>;
  category_breakdown: Record<string, number>;
  language_breakdown: Record<string, number>;
  provider_breakdown: Record<string, number>;
  recent_trend: ScoreTrendPoint[];
}

export interface QualityGatePolicy {
  minScore: number;
  maxCritical: number;
  maxHigh: number;
}
