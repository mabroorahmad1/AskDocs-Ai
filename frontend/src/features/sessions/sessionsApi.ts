import { apiRequest } from "@/shared/lib/apiClient";

export interface Session {
  id: string;
  owner_id: string;
  title: string;
  created_at: string;
  last_activity_at: string;
  expires_at: string;
  is_pinned?: boolean;
  pinned_at?: string | null;
  widget_enabled?: boolean;
  widget_public_token?: string | null;
}

export interface UpdateSessionPayload {
  title?: string;
  is_pinned?: boolean;
}

export interface PaginatedSessions {
  items: Session[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export async function listSessionsApi(): Promise<PaginatedSessions> {
  return apiRequest<PaginatedSessions>("/api/v1/sessions?limit=50", {
    method: "GET",
  });
}

export async function createSessionApi(title: string): Promise<Session> {
  return apiRequest<Session>("/api/v1/sessions", {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export async function updateSessionApi(
  sessionId: string,
  payload: UpdateSessionPayload
): Promise<Session> {
  return apiRequest<Session>(`/api/v1/sessions/${sessionId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function deleteSessionApi(sessionId: string): Promise<void> {
  await apiRequest<void>(`/api/v1/sessions/${sessionId}`, {
    method: "DELETE",
  });
}

export async function generateWidgetTokenApi(
  sessionId: string
): Promise<Session> {
  return apiRequest<Session>(`/api/v1/sessions/${sessionId}/widget-token`, {
    method: "POST",
  });
}

