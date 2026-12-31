import { apiRequest, setAuthToken } from "@/shared/lib/apiClient";

export interface User {
  id: string;
  email: string;
  display_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
  access_token?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  display_name: string;
  email: string;
  password: string;
}

export async function loginApi(payload: LoginPayload): Promise<User> {
  const user = await apiRequest<User>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (user.access_token) {
    setAuthToken(user.access_token);
  }
  return user;
}

export async function registerApi(payload: RegisterPayload): Promise<User> {
  const user = await apiRequest<User>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  if (user.access_token) {
    setAuthToken(user.access_token);
  }
  return user;
}

export async function logoutApi(): Promise<void> {
  try {
    await apiRequest<void>("/api/v1/auth/logout", {
      method: "POST",
    });
  } finally {
    setAuthToken(null);
  }
}

export async function getMeApi(): Promise<User> {
  const user = await apiRequest<User>("/api/v1/auth/me", {
    method: "GET",
  });
  if (user.access_token) {
    setAuthToken(user.access_token);
  }
  return user;
}

export async function refreshTokenApi(): Promise<User> {
  const user = await apiRequest<User>("/api/v1/auth/refresh", {
    method: "POST",
  });
  if (user.access_token) {
    setAuthToken(user.access_token);
  }
  return user;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export async function changePasswordApi(payload: ChangePasswordPayload): Promise<{ message: string }> {
  return apiRequest<{ message: string }>("/api/v1/auth/change-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
