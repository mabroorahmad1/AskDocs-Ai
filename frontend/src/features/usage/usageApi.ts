import { apiRequest } from "@/shared/lib/apiClient";

export interface UsageEventItem {
  id: string;
  kind: string;
  provider: string;
  model: string;
  input_tokens: number;
  output_tokens: number;
  estimated_cost_micro_usd: number;
  latency_ms: number;
  status: string;
  created_at: string;
}

export interface UsageMeResponse {
  day: string;
  questions_today: number;
  daily_question_limit: number;
  questions_this_month: number;
  monthly_question_limit: number;
  questions_last_minute: number;
  questions_per_minute_limit: number;
  files_today: number;
  daily_file_limit: number;
  scrapes_today: number;
  daily_scrape_limit: number;
  input_tokens_today: number;
  output_tokens_today: number;
  embedding_tokens_today: number;
  spent_micro_usd_today: number;
  recent_events: UsageEventItem[];
}

export interface UsageSummaryResponse {
  day: string;
  total_questions_today: number;
  total_input_tokens_today: number;
  total_output_tokens_today: number;
  total_embedding_tokens_today: number;
  total_spent_micro_usd_today: number;
  active_users_today: number;
}

export async function getMyUsageApi(): Promise<UsageMeResponse> {
  return apiRequest<UsageMeResponse>("/api/v1/usage/me", { method: "GET" });
}

export async function getAdminUsageSummaryApi(): Promise<UsageSummaryResponse> {
  return apiRequest<UsageSummaryResponse>("/api/v1/usage/summary", { method: "GET" });
}

