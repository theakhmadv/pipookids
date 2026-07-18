const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(body?.detail ?? `So'rov xatosi: ${res.status}`);
  }

  return res.json() as Promise<T>;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface UserOut {
  id: string;
  tenant_id: string | null;
  role: string;
  email: string;
  phone: string | null;
}

export function login(email: string, password: string): Promise<TokenResponse> {
  return request<TokenResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export interface OnboardPayload {
  tenant_name: string;
  admin_email: string;
  admin_phone?: string;
  admin_password: string;
}

export interface OnboardResponse extends TokenResponse {
  tenant: { id: string; name: string; plan: string; status: string };
}

export function onboardTenant(payload: OnboardPayload): Promise<OnboardResponse> {
  return request<OnboardResponse>("/tenants/onboard", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getMe(accessToken: string): Promise<UserOut> {
  return request<UserOut>("/auth/me", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}
