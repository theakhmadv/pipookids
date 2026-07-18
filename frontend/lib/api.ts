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

function authed(token: string, options: RequestInit = {}): RequestInit {
  return { ...options, headers: { ...options.headers, Authorization: `Bearer ${token}` } };
}

export interface GroupOut {
  id: string;
  name: string;
  age_range: string | null;
}

export function listGroups(token: string): Promise<GroupOut[]> {
  return request<GroupOut[]>("/groups", authed(token));
}

export function createGroup(token: string, name: string, ageRange?: string): Promise<GroupOut> {
  return request<GroupOut>(
    "/groups",
    authed(token, { method: "POST", body: JSON.stringify({ name, age_range: ageRange || null }) })
  );
}

export interface ChildOut {
  id: string;
  group_id: string | null;
  full_name: string;
  birth_date: string | null;
}

export function listChildren(token: string, groupId?: string): Promise<ChildOut[]> {
  const query = groupId ? `?group_id=${groupId}` : "";
  return request<ChildOut[]>(`/children${query}`, authed(token));
}

export function createChild(
  token: string,
  payload: { full_name: string; birth_date?: string; group_id?: string }
): Promise<ChildOut> {
  return request<ChildOut>("/children", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function linkParent(token: string, childId: string, parentEmail: string): Promise<void> {
  return request<void>(
    `/children/${childId}/parents`,
    authed(token, { method: "POST", body: JSON.stringify({ parent_email: parentEmail }) })
  );
}

export function createStaffUser(
  token: string,
  payload: { email: string; password: string; role: "teacher" | "parent"; phone?: string }
): Promise<UserOut> {
  return request<UserOut>("/users", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function listUsers(token: string, role?: string): Promise<UserOut[]> {
  const query = role ? `?role=${role}` : "";
  return request<UserOut[]>(`/users${query}`, authed(token));
}

export interface AttendanceOut {
  id: string;
  child_id: string;
  date: string;
  status: string;
  marked_by: string;
}

export function markAttendance(
  token: string,
  payload: { child_id: string; date: string; status: string }
): Promise<AttendanceOut> {
  return request<AttendanceOut>("/attendance", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function listAttendance(token: string, childId?: string): Promise<AttendanceOut[]> {
  const query = childId ? `?child_id=${childId}` : "";
  return request<AttendanceOut[]>(`/attendance${query}`, authed(token));
}

export interface MessageOut {
  id: string;
  sender_id: string;
  scope: string;
  content: string;
  target_group_id: string | null;
  target_user_id: string | null;
  sent_at: string;
}

export function listMessages(token: string): Promise<MessageOut[]> {
  return request<MessageOut[]>("/messages", authed(token));
}

export function createMessage(
  token: string,
  payload: { scope: string; content: string; target_group_id?: string; target_parent_email?: string }
): Promise<MessageOut> {
  return request<MessageOut>("/messages", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export interface TelegramLinkOut {
  deep_link: string;
  expires_in_minutes: number;
}

export function getTelegramLinkToken(token: string): Promise<TelegramLinkOut> {
  return request<TelegramLinkOut>("/telegram/link-token", authed(token));
}
