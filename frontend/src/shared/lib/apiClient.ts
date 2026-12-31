export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: Record<string, unknown>
  ) {
    super(message);
    this.name = "ApiError";
  }
}

let activeSessionId: string | null = null;

const TOKEN_STORAGE_KEY = "askdocs_auth_token";

let currentAuthToken: string | null = ((): string | null => {
  if (typeof window !== "undefined") {
    try {
      return localStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  }
  return null;
})();

export function setAuthToken(token: string | null): void {
  currentAuthToken = token;
  if (typeof window !== "undefined") {
    try {
      if (token) {
        localStorage.setItem(TOKEN_STORAGE_KEY, token);
      } else {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch {
      // Ignore localStorage security/quota errors
    }
  }
}

export function getAuthToken(): string | null {
  return currentAuthToken;
}

const RAW_API_BASE = (import.meta.env.VITE_API_URL as string | undefined)?.trim();
export const API_BASE = RAW_API_BASE ? RAW_API_BASE.replace(/\/+$/, "") : "";

export function getApiUrl(endpoint: string): string {
  if (endpoint.startsWith("http://") || endpoint.startsWith("https://")) {
    return endpoint;
  }
  const cleanEndpoint = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  return API_BASE ? `${API_BASE}${cleanEndpoint}` : cleanEndpoint;
}

export function getApiCredentials(): RequestCredentials {
  return API_BASE ? "include" : "same-origin";
}

export function setActiveSessionId(sessionId: string | null): void {
  activeSessionId = sessionId;
}

export function getActiveSessionId(): string | null {
  return activeSessionId;
}

let isRefreshing = false;
let refreshSubscribers: Array<(err?: Error) => void> = [];

function onRefreshed(err?: Error): void {
  refreshSubscribers.forEach((cb) => cb(err));
  refreshSubscribers = [];
}

async function requestTokenRefresh(): Promise<boolean> {
  if (isRefreshing) {
    return new Promise<boolean>((resolve) => {
      refreshSubscribers.push((err) => resolve(!err));
    });
  }

  isRefreshing = true;
  try {
    const refreshHeaders = new Headers({ Accept: "application/json" });
    if (currentAuthToken) {
      refreshHeaders.set("Authorization", `Bearer ${currentAuthToken}`);
    }
    const res = await fetch(getApiUrl("/api/v1/auth/refresh"), {
      method: "POST",
      credentials: getApiCredentials(),
      headers: refreshHeaders,
    });
    if (res.ok) {
      const data = (await res.json()) as { access_token?: string } | null;
      if (data?.access_token) {
        setAuthToken(data.access_token);
      }
      isRefreshing = false;
      onRefreshed();
      return true;
    }
  } catch {
    // Handled below
  }

  isRefreshing = false;
  onRefreshed(new Error("Refresh failed"));
  return false;
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const buildHeaders = (): Headers => {
    const headers = new Headers(options.headers || {});
    headers.set("Accept", "application/json");

    if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    if (activeSessionId && !headers.has("X-Session-ID")) {
      headers.set("X-Session-ID", activeSessionId);
    }

    if (currentAuthToken && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${currentAuthToken}`);
    }

    return headers;
  };

  let response: Response;
  try {
    response = await fetch(getApiUrl(endpoint), {
      ...options,
      headers: buildHeaders(),
      credentials: getApiCredentials(),
    });
  } catch (err) {
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      err instanceof Error && err.message !== "Failed to fetch"
        ? err.message
        : "Unable to connect to the backend server. The service may be waking up or deploying, please try again in a few seconds."
    );
  }

  // Auto JWT refresh on 401 for non-auth endpoints
  if (response.status === 401 && !endpoint.startsWith("/api/v1/auth/")) {
    const refreshed = await requestTokenRefresh();
    if (refreshed) {
      try {
        response = await fetch(getApiUrl(endpoint), {
          ...options,
          headers: buildHeaders(),
          credentials: getApiCredentials(),
        });
      } catch {
        // Fall back to original 401 handling
      }
    }
  }

  if (response.status === 204) {
    return {} as T;
  }

  let data: unknown;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const errorData = data as {
      detail?: ApiErrorDetail | string;
      code?: string;
      message?: string;
      details?: Record<string, unknown>;
    } | null;
    const detailObj =
      typeof errorData?.detail === "object" && errorData?.detail !== null
        ? errorData.detail
        : undefined;
    const detailStr =
      typeof errorData?.detail === "string" ? errorData.detail : undefined;
    throw new ApiError(
      response.status,
      detailObj?.code || errorData?.code || "UNKNOWN_ERROR",
      detailObj?.message ||
        errorData?.message ||
        detailStr ||
        `Request failed with status ${response.status}`,
      detailObj?.details || errorData?.details
    );
  }

  return data as T;
}

export async function apiUploadWithProgress<T>(
  endpoint: string,
  formData: FormData,
  onProgress?: (percent: number) => void,
  sessionId?: string | null
): Promise<T> {
  const executeUpload = async (): Promise<Response> => {
    const headers = new Headers();
    headers.set("Accept", "application/json");

    const targetSessionId = sessionId || activeSessionId;
    if (targetSessionId) {
      headers.set("X-Session-ID", targetSessionId);
    }

    if (currentAuthToken) {
      headers.set("Authorization", `Bearer ${currentAuthToken}`);
    }

    return fetch(getApiUrl(endpoint), {
      method: "POST",
      headers,
      credentials: getApiCredentials(),
      body: formData,
    });
  };

  // Provide smooth simulated progress feedback during upload and server processing
  let progressInterval: ReturnType<typeof setInterval> | null = null;
  if (onProgress) {
    onProgress(15);
    let simulated = 15;
    progressInterval = setInterval(() => {
      simulated = Math.min(92, simulated + Math.floor(Math.random() * 12 + 6));
      onProgress(simulated);
    }, 250);
  }

  try {
    let response = await executeUpload();

    // Auto JWT refresh on 401 for non-auth endpoints
    if (response.status === 401 && !endpoint.startsWith("/api/v1/auth/")) {
      const refreshed = await requestTokenRefresh();
      if (refreshed) {
        response = await executeUpload();
      }
    }

    if (progressInterval) {
      clearInterval(progressInterval);
      progressInterval = null;
    }
    if (onProgress) {
      onProgress(100);
    }

    let data: unknown;
    try {
      data = await response.json();
    } catch {
      data = null;
    }

    if (!response.ok) {
      const errorData = data as {
        detail?: ApiErrorDetail;
        code?: string;
        message?: string;
        details?: Record<string, unknown>;
      } | null;
      const detail = errorData?.detail;
      const code = detail?.code || errorData?.code || "UPLOAD_FAILED";
      const message =
        detail?.message ||
        errorData?.message ||
        `Upload failed with status ${response.status}`;
      const details = detail?.details || errorData?.details;
      throw new ApiError(response.status, code, message, details);
    }

    return data as T;
  } catch (err) {
    if (progressInterval) {
      clearInterval(progressInterval);
      progressInterval = null;
    }
    if (err instanceof ApiError) {
      throw err;
    }
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      err instanceof Error ? err.message : "Network error during upload"
    );
  }
}
