import { setAccessToken } from "@/lib/auth";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {}

const FIELD_LABELS: Record<string, string> = {
  phone: "Telefon raqami",
  parent_phone: "Ota-ona telefon raqami",
  target_parent_phone: "Ota-ona telefon raqami",
  passport_series: "Pasport seriya raqami",
  birth_certificate_number: "Guvohnoma raqami",
  pinfl: "PINFL",
  email: "Email",
  password: "Parol",
  first_name: "Ismi",
  last_name: "Familyasi",
  comment: "Izoh",
};

const VALIDATION_TYPE_LABELS: Record<string, string> = {
  string_pattern_mismatch: "formati noto'g'ri",
  string_too_short: "juda qisqa",
  string_too_long: "juda uzun",
  missing: "majburiy maydon",
};

function extractErrorMessage(body: unknown, status: number): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      const messages = detail.map((item) => {
        if (item && typeof item === "object" && "loc" in item) {
          const loc = (item as { loc: unknown[] }).loc;
          const field = String(loc[loc.length - 1] ?? "");
          const label = FIELD_LABELS[field] ?? field;
          const type = (item as { type?: string }).type;
          const reason = (type && VALIDATION_TYPE_LABELS[type]) ?? (item as { msg?: string }).msg ?? "";
          return `${label}: ${reason}`;
        }
        return String(item);
      });
      return messages.join("; ");
    }
  }
  return `So'rov xatosi: ${status}`;
}

// Tarmoq uzilib qolganda sahifa cheksiz "yuklanmoqda" holatida osilib qolmasligi uchun
// har bir so'rov uchun chegara qo'yiladi.
const REQUEST_TIMEOUT_MS = 30_000;

// Access token 30 daqiqada eskiradi, sahifa esa ochiq turaveradi. Token yangilash
// ilgari faqat sahifa yuklanganda bir marta bajarilardi — ya'ni yarim soatdan keyin
// bosilgan har bir tugma 401 bilan qulardi va foydalanuvchi sahifani qo'lda
// yangilamaguncha ishlay olmasdi. Endi har qanday so'rov 401 olganda token bir marta
// yangilanadi va so'rov qaytariladi.
type TokenListener = (token: string | null) => void;

const tokenListeners = new Set<TokenListener>();

/** Token yangilanganda (yoki sessiya tugaganda — null) xabar beradi. */
export function onAccessTokenChange(listener: TokenListener): () => void {
  tokenListeners.add(listener);
  return () => {
    tokenListeners.delete(listener);
  };
}

function notifyTokenListeners(token: string | null) {
  for (const listener of tokenListeners) listener(token);
}

// Bir vaqtda bir nechta so'rov 401 olsa, yangilash faqat bir marta bajariladi.
let refreshInFlight: Promise<string | null> | null = null;

async function refreshOnce(): Promise<string | null> {
  if (refreshInFlight) return refreshInFlight;

  refreshInFlight = (async () => {
    try {
      // Refresh token httpOnly cookie'da — brauzer uni o'zi qo'shadi, bizda
      // yuboradigan qiymat yo'q.
      const { access_token } = await refreshAccessToken();
      setAccessToken(access_token);
      notifyTokenListeners(access_token);
      return access_token;
    } catch {
      notifyTokenListeners(null);
      return null;
    }
  })();

  try {
    return await refreshInFlight;
  } finally {
    refreshInFlight = null;
  }
}

function headerValue(headers: HeadersInit | undefined, name: string): string | undefined {
  if (!headers) return undefined;
  if (headers instanceof Headers) return headers.get(name) ?? undefined;
  if (Array.isArray(headers)) return headers.find(([key]) => key === name)?.[1];
  return (headers as Record<string, string>)[name];
}

async function request<T>(path: string, options: RequestInit = {}, allowRetry = true): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, {
      ...options,
      // Refresh token cookie'da — u yuborilmasa sessiyani yangilab bo'lmaydi.
      credentials: "include",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "TimeoutError") {
      throw new ApiError("So'rov vaqti tugadi. Internetni tekshirib, qayta urinib ko'ring.");
    }
    throw new ApiError("Serverga ulanib bo'lmadi. Internetni tekshirib, qayta urinib ko'ring.");
  }

  // Faqat tokenli so'rovlar qaytariladi: kirish sahifasidagi 401 ("parol noto'g'ri")
  // token yangilashga urinishga arzimaydi.
  if (res.status === 401 && allowRetry && headerValue(options.headers, "Authorization")) {
    const freshToken = await refreshOnce();
    if (freshToken) {
      return request<T>(
        path,
        { ...options, headers: { ...options.headers, Authorization: `Bearer ${freshToken}` } },
        false,
      );
    }
    throw new ApiError("Sessiya muddati tugadi. Qaytadan kiring.");
  }

  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(extractErrorMessage(body, res.status));
  }

  if (res.status === 204) {
    return undefined as T;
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
  first_name: string | null;
  last_name: string | null;
  middle_name: string | null;
  birth_date: string | null;
  pinfl: string | null;
  passport_series: string | null;
  email: string | null;
  phone: string | null;
  is_active: boolean;
  created_at: string | null;
  /** Tarbiyachida o'z guruhi, ota-onada farzandlari guruhlari. Ro'yxatda to'ladi. */
  group_names: string[];
}

export interface LoginResponse {
  status: "ok" | "verification_required";
  access_token?: string;
  refresh_token?: string;
  token_type?: string;
  /** Kod yaratildi, lekin pochtaga yetkazib bo'lmadi. Kirish to'xtamaydi —
   * kodni boshqa yo'l bilan olish kerak. */
  code_delivered?: boolean;
}

export function login(email: string, password: string): Promise<LoginResponse> {
  return request<LoginResponse>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function verifyLoginCode(email: string, code: string): Promise<TokenResponse> {
  return request<TokenResponse>("/auth/login/verify", {
    method: "POST",
    body: JSON.stringify({ email, code }),
  });
}

export function requestOtp(phone: string): Promise<void> {
  return request<void>("/auth/otp/request", {
    method: "POST",
    body: JSON.stringify({ phone }),
  });
}

export function verifyOtp(phone: string, code: string): Promise<TokenResponse> {
  return request<TokenResponse>("/auth/otp/verify", {
    method: "POST",
    body: JSON.stringify({ phone, code }),
  });
}

export function requestPasswordReset(email: string): Promise<void> {
  return request<void>("/auth/password-reset/request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export function confirmPasswordReset(token: string, newPassword: string): Promise<void> {
  return request<void>("/auth/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword }),
  });
}

export function telegramWebAppLogin(initData: string): Promise<TokenResponse> {
  return request<TokenResponse>("/auth/telegram-webapp", {
    method: "POST",
    body: JSON.stringify({ init_data: initData }),
  });
}

/** Serverdagi sessiyani ham tugatadi — refresh token bekor qilinadi. */
export function logout(token: string): Promise<void> {
  return request<void>("/auth/logout", authed(token, { method: "POST" }));
}

export function getMe(accessToken: string): Promise<UserOut> {
  return request<UserOut>("/auth/me", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
}

export interface AccessTokenResponse {
  access_token: string;
  token_type: string;
}

/** Refresh token httpOnly cookie'da bo'lgani uchun bu yerda hech narsa
 * yuborilmaydi — brauzer cookie'ni o'zi qo'shadi. */
export function refreshAccessToken(): Promise<AccessTokenResponse> {
  return request<AccessTokenResponse>(
    "/auth/refresh",
    { method: "POST" },
    // Yangilash so'rovining o'zi 401 olsa qayta urinilmaydi — aks holda cheksiz sikl.
    false,
  );
}

function authed(token: string, options: RequestInit = {}): RequestInit {
  return { ...options, headers: { ...options.headers, Authorization: `Bearer ${token}` } };
}

export interface TenantOut {
  id: string;
  name: string;
  plan: string;
  status: string;
  subscription_status: string;
  inn: string | null;
  license_number: string | null;
  address: string | null;
  phone: string | null;
  created_at: string;
}

export interface TenantSummaryOut extends TenantOut {
  children_count: number;
  staff_count: number;
}

export interface TenantAdminOut {
  id: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  is_active: boolean;
}

export interface TenantDetailOut extends TenantOut {
  admins: TenantAdminOut[];
  children_count: number;
  staff_count: number;
  parents_count: number;
}

export function listTenants(token: string): Promise<TenantSummaryOut[]> {
  return request<TenantSummaryOut[]>("/tenants", authed(token));
}

export function getTenant(token: string, tenantId: string): Promise<TenantDetailOut> {
  return request<TenantDetailOut>(`/tenants/${tenantId}`, authed(token));
}

export function createTenant(
  token: string,
  payload: { name: string; inn: string; license_number: string; address: string; phone?: string }
): Promise<TenantOut> {
  return request<TenantOut>("/tenants", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function updateTenant(
  token: string,
  tenantId: string,
  payload: Partial<{ name: string; inn: string; license_number: string; address: string; phone: string }>
): Promise<TenantOut> {
  return request<TenantOut>(
    `/tenants/${tenantId}`,
    authed(token, { method: "PATCH", body: JSON.stringify(payload) })
  );
}

export function updateTenantStatus(token: string, tenantId: string, status: string): Promise<TenantOut> {
  return request<TenantOut>(
    `/tenants/${tenantId}/status`,
    authed(token, { method: "PATCH", body: JSON.stringify({ status }) })
  );
}

export function deleteTenant(token: string, tenantId: string): Promise<void> {
  return request<void>(`/tenants/${tenantId}`, authed(token, { method: "DELETE" }));
}

export function createTenantAdmin(
  token: string,
  tenantId: string,
  payload: { first_name: string; last_name: string; email: string; password: string; phone?: string }
): Promise<UserOut> {
  return request<UserOut>(
    `/tenants/${tenantId}/admins`,
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}

export function updateTenantAdmin(
  token: string,
  tenantId: string,
  adminId: string,
  payload: Partial<{ first_name: string; last_name: string; email: string; phone: string; is_active: boolean }>
): Promise<UserOut> {
  return request<UserOut>(
    `/tenants/${tenantId}/admins/${adminId}`,
    authed(token, { method: "PATCH", body: JSON.stringify(payload) })
  );
}

export function deleteTenantAdmin(token: string, tenantId: string, adminId: string): Promise<void> {
  return request<void>(`/tenants/${tenantId}/admins/${adminId}`, authed(token, { method: "DELETE" }));
}

export interface PlatformSummaryOut {
  total_tenants: number;
  active_tenants: number;
  suspended_tenants: number;
  total_children: number;
  total_staff: number;
  total_parents: number;
  month: string;
  monthly_revenue: string;
}

export function getPlatformSummary(token: string): Promise<PlatformSummaryOut> {
  return request<PlatformSummaryOut>("/reports/platform", authed(token));
}

export interface GroupOut {
  id: string;
  name: string;
  age_range: string | null;
  teacher_id: string | null;
  teacher_name: string | null;
  children_count: number;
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

export function updateGroup(
  token: string,
  groupId: string,
  body: { name?: string; age_range?: string | null; teacher_id?: string | null }
): Promise<GroupOut> {
  return request<GroupOut>(
    `/groups/${groupId}`,
    authed(token, { method: "PATCH", body: JSON.stringify(body) })
  );
}

export function deleteGroup(token: string, groupId: string): Promise<void> {
  return request<void>(`/groups/${groupId}`, authed(token, { method: "DELETE" }));
}

export interface ChildOut {
  id: string;
  group_id: string | null;
  first_name: string;
  last_name: string;
  middle_name: string | null;
  birth_date: string | null;
  birth_certificate_number: string | null;
  pinfl: string | null;
  is_active: boolean;
  created_at: string;
}

export function listChildren(
  token: string,
  params?: { groupId?: string; isActive?: boolean; limit?: number }
): Promise<ChildOut[]> {
  const search = new URLSearchParams();
  if (params?.groupId) search.set("group_id", params.groupId);
  if (params?.isActive !== undefined) search.set("is_active", String(params.isActive));
  if (params?.limit !== undefined) search.set("limit", String(params.limit));
  const query = search.toString();
  return request<ChildOut[]>(`/children${query ? `?${query}` : ""}`, authed(token));
}

export interface ChildParentOut {
  id: string;
  first_name: string | null;
  last_name: string | null;
  phone: string | null;
  relation: "father" | "mother" | null;
}

export interface ChildDetailOut extends ChildOut {
  group_name: string | null;
  parents: ChildParentOut[];
}

export function getChild(token: string, childId: string): Promise<ChildDetailOut> {
  return request<ChildDetailOut>(`/children/${childId}`, authed(token));
}

export function updateChild(
  token: string,
  childId: string,
  payload: Partial<{
    first_name: string;
    last_name: string;
    middle_name: string | null;
    birth_date: string | null;
    birth_certificate_number: string | null;
    pinfl: string | null;
    group_id: string | null;
    is_active: boolean;
  }>
): Promise<ChildDetailOut> {
  return request<ChildDetailOut>(
    `/children/${childId}`,
    authed(token, { method: "PATCH", body: JSON.stringify(payload) })
  );
}

export function deleteChild(token: string, childId: string): Promise<void> {
  return request<void>(`/children/${childId}`, authed(token, { method: "DELETE" }));
}

// Ism va familyadan boshqasi bo'sh qolishi mumkin. Bo'sh maydon `null` bo'lib
// ketishi shart, `""` emas: backend uzunlik va format qoidalarini bo'sh satrga
// ham qo'llaydi va so'rov 422 bilan qaytardi.
export function createChild(
  token: string,
  payload: {
    first_name: string;
    last_name: string;
    middle_name: string | null;
    birth_date: string | null;
    birth_certificate_number: string | null;
    pinfl: string | null;
    group_id: string | null;
  }
): Promise<ChildOut> {
  return request<ChildOut>("/children", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function linkParent(
  token: string,
  childId: string,
  parentPinfl: string,
  relation?: "father" | "mother"
): Promise<void> {
  return request<void>(
    `/children/${childId}/parents`,
    authed(token, {
      method: "POST",
      body: JSON.stringify({ parent_pinfl: parentPinfl, relation: relation ?? null }),
    })
  );
}

/** Bog'langan ota-onaning otasi/onasi ekanini o'zgartiradi.
 *
 * Ilgari munosabat faqat bog'lash paytida o'rnatilardi va keyin uni tuzatib
 * bo'lmasdi — bbit importida u avtomatik aniqlangani uchun bu ayniqsa sezilardi.
 */
export function updateParentRelation(
  token: string,
  childId: string,
  parentId: string,
  relation: "father" | "mother" | null
): Promise<void> {
  return request<void>(
    `/children/${childId}/parents/${parentId}`,
    authed(token, { method: "PATCH", body: JSON.stringify({ relation }) })
  );
}

export function createTeacher(
  token: string,
  payload: {
    first_name: string;
    last_name: string;
    birth_date?: string;
    passport_series?: string;
    pinfl?: string;
    phone: string;
    group_id?: string;
  }
): Promise<UserOut> {
  return request<UserOut>("/users/teachers", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

// Hamshirada guruh yo'q — u butun bog'chaning bolalarini ko'radi.
export function createNurse(
  token: string,
  payload: {
    first_name: string;
    last_name: string;
    birth_date?: string;
    passport_series?: string;
    pinfl?: string;
    phone: string;
  }
): Promise<UserOut> {
  return request<UserOut>("/users/nurses", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

// Bu yerda hech bir maydon majburiy emas — createChild'dagi kabi, bo'shi `null`
// bo'lib ketadi.
export function createParent(
  token: string,
  payload: {
    first_name: string | null;
    last_name: string | null;
    middle_name: string | null;
    birth_date: string | null;
    phone: string | null;
    passport_series: string | null;
    pinfl: string | null;
    child_id: string | null;
    relation: "father" | "mother" | null;
  }
): Promise<UserOut> {
  return request<UserOut>("/users/parents", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function listUsers(
  token: string,
  params?: { role?: string; isActive?: boolean; limit?: number }
): Promise<UserOut[]> {
  const search = new URLSearchParams();
  if (params?.role) search.set("role", params.role);
  if (params?.isActive !== undefined) search.set("is_active", String(params.isActive));
  if (params?.limit !== undefined) search.set("limit", String(params.limit));
  const query = search.toString();
  return request<UserOut[]>(`/users${query ? `?${query}` : ""}`, authed(token));
}

export interface UserDetailOut extends UserOut {
  birth_date: string | null;
  passport_series: string | null;
  group_id: string | null;
  group_name: string | null;
  children: { id: string; first_name: string; last_name: string }[];
}

export function getUser(token: string, userId: string): Promise<UserDetailOut> {
  return request<UserDetailOut>(`/users/${userId}`, authed(token));
}

export function updateUser(
  token: string,
  userId: string,
  payload: Partial<{
    // Ismni bo'shatib qo'yish ham mumkin: ota-ona ismsiz yaratilgan bo'lishi
    // mumkin, ya'ni tahrirlash uni to'ldirishga majburlamasligi kerak.
    first_name: string | null;
    last_name: string | null;
    middle_name: string | null;
    birth_date: string | null;
    passport_series: string | null;
    pinfl: string | null;
    phone: string | null;
    email: string | null;
    group_id: string | null;
    is_active: boolean;
  }>
): Promise<UserDetailOut> {
  return request<UserDetailOut>(
    `/users/${userId}`,
    authed(token, { method: "PATCH", body: JSON.stringify(payload) })
  );
}

export function deleteUser(token: string, userId: string): Promise<void> {
  return request<void>(`/users/${userId}`, authed(token, { method: "DELETE" }));
}

export interface AttendanceOut {
  id: string;
  child_id: string;
  date: string;
  status: string;
  comment: string | null;
  marked_by: string;
}

export function markAttendance(
  token: string,
  payload: { child_id: string; date: string; status: string; comment?: string }
): Promise<AttendanceOut> {
  return request<AttendanceOut>("/attendance", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

// Butun guruhni bir yo'la belgilash. Bitta so'rov — bittalab yuborilganda
// telefon 23 ta so'rovni ketma-ket kutardi.
export function markAttendanceBulk(
  token: string,
  payload: { child_ids: string[]; date: string; status: string; comment?: string }
): Promise<AttendanceOut[]> {
  return request<AttendanceOut[]>(
    "/attendance/bulk",
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}

export function listAttendance(
  token: string,
  filters?: { childId?: string; dateFrom?: string; dateTo?: string }
): Promise<AttendanceOut[]> {
  const params = new URLSearchParams();
  if (filters?.childId) params.set("child_id", filters.childId);
  if (filters?.dateFrom) params.set("date_from", filters.dateFrom);
  if (filters?.dateTo) params.set("date_to", filters.dateTo);
  const query = params.toString() ? `?${params.toString()}` : "";
  return request<AttendanceOut[]>(`/attendance${query}`, authed(token));
}

export type SkinStatus = "clean" | "issue";
export type TemperatureStatus = "normal" | "high";

/** Shu qiymatdan boshlab harorat "yuqori". Backenddagi `FEVER_THRESHOLD` bilan
 * bir xil bo'lishi kerak — bu yerda faqat ekranda rang berish uchun. */
export const FEVER_THRESHOLD = 37.0;
export const MIN_TEMPERATURE = 34.0;
export const MAX_TEMPERATURE = 42.0;

export interface HealthCheckOut {
  id: string;
  child_id: string;
  date: string;
  /** `null` — hali tekshirilmagan (bu "hammasi joyida" dan farq qiladi). */
  skin_status: SkinStatus | null;
  /** Termometr ko'rsatgan son, masalan "36.6". Eski yozuvlarda `null`. */
  temperature: string | null;
  /** `temperature` dan serverda hisoblanadi — bu yerdan yuborilmaydi. */
  temperature_status: TemperatureStatus | null;
  comment: string | null;
  marked_by: string;
}

/** Faqat yuborilgan ustunlar yangilanadi — teri belgilash haroratni o'chirmaydi. */
export function markHealthCheck(
  token: string,
  payload: {
    child_id: string;
    date: string;
    skin_status?: SkinStatus;
    temperature?: string;
    comment?: string;
  }
): Promise<HealthCheckOut> {
  return request<HealthCheckOut>(
    "/health-checks",
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}

// Butun ro'yxatning terisini bir yo'la belgilash — bittalab yuborilganda
// telefon 150 ta so'rovni ketma-ket kutardi.
//
// Harorat bu yerda yo'q va bo'lmaydi ham: u o'lchangan son, uni hammaga bir
// xil qilib qo'yish o'lchanmagan qiymatni yozib qo'yish bo'lardi.
export function markHealthCheckBulk(
  token: string,
  payload: { child_ids: string[]; date: string; skin_status: SkinStatus; comment?: string }
): Promise<HealthCheckOut[]> {
  return request<HealthCheckOut[]>(
    "/health-checks/bulk",
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}

export function listHealthChecks(
  token: string,
  filters?: { childId?: string; dateFrom?: string; dateTo?: string }
): Promise<HealthCheckOut[]> {
  const params = new URLSearchParams();
  if (filters?.childId) params.set("child_id", filters.childId);
  if (filters?.dateFrom) params.set("date_from", filters.dateFrom);
  if (filters?.dateTo) params.set("date_to", filters.dateTo);
  const query = params.toString() ? `?${params.toString()}` : "";
  return request<HealthCheckOut[]>(`/health-checks${query}`, authed(token));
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

export function listMessages(
  token: string,
  params?: { limit?: number; offset?: number }
): Promise<MessageOut[]> {
  const search = new URLSearchParams();
  if (params?.limit !== undefined) search.set("limit", String(params.limit));
  if (params?.offset !== undefined) search.set("offset", String(params.offset));
  const query = search.toString();
  return request<MessageOut[]>(`/messages${query ? `?${query}` : ""}`, authed(token));
}

export function createMessage(
  token: string,
  payload: { scope: string; content: string; target_group_id?: string; target_parent_phone?: string }
): Promise<MessageOut> {
  return request<MessageOut>("/messages", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export function getTelegramBotUsername(): Promise<{ username: string }> {
  return request<{ username: string }>("/telegram/bot-username");
}

export interface InvoiceOut {
  id: string;
  child_id: string;
  period: string;
  amount: string;
  /** Tasdiqlangan to'lovlar yig'indisi; qoldiq = amount - paid_amount */
  paid_amount: string;
  status: string;
  /** "bulk" — oylik generatsiya, "manual" — qo'lda qo'shilgan qo'shimcha xarajat */
  source: string;
  comment: string | null;
  cancel_comment: string | null;
  created_at: string;
}

export interface PaymentOut {
  id: string;
  invoice_id: string;
  /** Aynan shu to'lovda to'langan summa */
  amount: string;
  gateway: string;
  external_id: string | null;
  status: string;
  note: string | null;
  review_comment: string | null;
  recorded_by_name: string | null;
  created_at: string;
}

export interface InvoiceDetailOut extends InvoiceOut {
  child_first_name: string;
  child_last_name: string;
  paid_at: string | null;
  payments: PaymentOut[];
}

export function listInvoices(
  token: string,
  params?: { period?: string; childId?: string; limit?: number }
): Promise<InvoiceOut[]> {
  const search = new URLSearchParams();
  if (params?.period) search.set("period", params.period);
  if (params?.childId) search.set("child_id", params.childId);
  if (params?.limit !== undefined) search.set("limit", String(params.limit));
  const query = search.toString();
  return request<InvoiceOut[]>(`/invoices${query ? `?${query}` : ""}`, authed(token));
}

export interface AuditLogOut {
  id: string;
  actor_user_id: string | null;
  actor_name: string | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export function listAuditLogs(
  token: string,
  params?: { limit?: number; offset?: number }
): Promise<AuditLogOut[]> {
  const search = new URLSearchParams();
  if (params?.limit !== undefined) search.set("limit", String(params.limit));
  if (params?.offset !== undefined) search.set("offset", String(params.offset));
  const query = search.toString();
  return request<AuditLogOut[]>(`/audit-logs${query ? `?${query}` : ""}`, authed(token));
}

export function getInvoice(token: string, invoiceId: string): Promise<InvoiceDetailOut> {
  return request<InvoiceDetailOut>(`/invoices/${invoiceId}`, authed(token));
}

export function createInvoice(
  token: string,
  payload: { child_id: string; period: string; amount: string; comment?: string }
): Promise<InvoiceOut> {
  return request<InvoiceOut>("/invoices", authed(token, { method: "POST", body: JSON.stringify(payload) }));
}

export interface InvoiceBulkGenerateOut {
  created: InvoiceOut[];
  /** Shu davr uchun invoysi allaqachon bor bo'lgani uchun o'tkazib yuborilgan bolalar soni */
  skipped: number;
}

export function generateInvoices(
  token: string,
  payload: { period: string; amount: string; group_id?: string; comment?: string }
): Promise<InvoiceBulkGenerateOut> {
  return request<InvoiceBulkGenerateOut>(
    "/invoices/generate",
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}

export function getCheckout(
  token: string,
  invoiceId: string,
  /** Bo'lib to'lash uchun summa. Ko'rsatilmasa qolgan qarzning hammasi olinadi. */
  amount?: string
): Promise<{ checkout_url: string }> {
  const query = amount ? `?amount=${encodeURIComponent(amount)}` : "";
  return request<{ checkout_url: string }>(`/invoices/${invoiceId}/checkout${query}`, authed(token));
}

export function cancelInvoice(token: string, invoiceId: string, comment: string): Promise<InvoiceOut> {
  return request<InvoiceOut>(
    `/invoices/${invoiceId}/cancel`,
    authed(token, { method: "POST", body: JSON.stringify({ comment }) })
  );
}

export function updateInvoiceAmount(token: string, invoiceId: string, amount: string): Promise<InvoiceOut> {
  return request<InvoiceOut>(
    `/invoices/${invoiceId}/amount`,
    authed(token, { method: "PATCH", body: JSON.stringify({ amount }) })
  );
}

export function recordManualPayment(
  token: string,
  invoiceId: string,
  payload: { method: "cash" | "bank_transfer"; note?: string; paid_date?: string; amount?: string }
): Promise<InvoiceOut> {
  return request<InvoiceOut>(
    `/invoices/${invoiceId}/record-payment`,
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}

export function confirmManualPayment(token: string, invoiceId: string): Promise<InvoiceOut> {
  return request<InvoiceOut>(
    `/invoices/${invoiceId}/confirm-payment`,
    authed(token, { method: "POST" })
  );
}

export function rejectManualPayment(token: string, invoiceId: string, comment: string): Promise<InvoiceOut> {
  return request<InvoiceOut>(
    `/invoices/${invoiceId}/reject-payment`,
    authed(token, { method: "POST", body: JSON.stringify({ comment }) })
  );
}

export interface TodayGroupSummary {
  group_id: string | null;
  group_name: string;
  present_count: number;
  absent_count: number;
  payment_total: string;
  payment_count: number;
  /** Guruhdagi faol bolalar soni. Foizning maxraji EMAS — u qo'yilgan
   * belgilar soni. Bu son "nechtasi umuman belgilanmagan" uchun. */
  active_children: number;
}

export type ReportPeriod = "day" | "week" | "month" | "year";

export interface TodaySummaryOut {
  date: string;
  period: ReportPeriod;
  date_from: string;
  date_to: string;
  groups: TodayGroupSummary[];
  total_present: number;
  total_absent: number;
  total_payment: string;
  /** Ko'rilayotgan doiradagi faol bolalar soni (tarbiyachida — o'z guruhi). */
  total_children: number;
}

export interface HealthGroupSummary {
  group_id: string | null;
  group_name: string;
  /** Ikkala ustuni ham to'ldirilgan yozuvlar soni. */
  checked: number;
  skin_issues: number;
  fever: number;
  active_children: number;
}

export interface HealthSummaryOut {
  period: ReportPeriod;
  date_from: string;
  date_to: string;
  groups: HealthGroupSummary[];
  total_checked: number;
  total_skin_issues: number;
  total_fever: number;
  total_active_children: number;
  /** Oraliqda necha kun ko'rik o'tkazilgani — "150 ta ko'rik" o'zi hech narsa
   * aytmaydi, bu bir kunda ham, bir oyda ham bo'lishi mumkin. */
  days_with_checks: number;
}

/** Ertalabki ko'rik ko'rsatkichlari. Tarbiyachiga o'z guruhi, hamshira va
 * adminga butun bog'cha — cheklovni server qo'yadi. */
export function getHealthSummary(
  token: string,
  params?: { period?: ReportPeriod; onDate?: string }
): Promise<HealthSummaryOut> {
  const query = new URLSearchParams();
  if (params?.period) query.set("period", params.period);
  if (params?.onDate) query.set("on_date", params.onDate);
  const suffix = query.toString() ? `?${query}` : "";
  return request<HealthSummaryOut>(`/reports/health-summary${suffix}`, authed(token));
}

/** Tanlangan davr bo'yicha hisobot. `onDate` — davr ichidagi istalgan kun
 * (kunlik uchun o'sha kun, oylik uchun o'sha oyning istalgan kuni). */
export function getPeriodSummary(
  token: string,
  params?: { period?: ReportPeriod; onDate?: string }
): Promise<TodaySummaryOut> {
  const query = new URLSearchParams();
  if (params?.period) query.set("period", params.period);
  if (params?.onDate) query.set("on_date", params.onDate);
  const suffix = query.toString() ? `?${query}` : "";
  return request<TodaySummaryOut>(`/reports/summary${suffix}`, authed(token));
}

// --- Davlat tizimi (nodavlat-bogcha.uz) bilan solishtirish -------------------

/** Farqning turi. Matn `DIFF_LABELS` da — bu yerda faqat kalit. */
export type DiffKind =
  | "status_mismatch"
  | "not_marked"
  | "missing_remote"
  | "unknown_child"
  | "dismissed"
  | "no_pinfl";

export interface AttendanceDiffRow {
  kind: DiffKind;
  child_id: string | null;
  pinfl: string | null;
  full_name: string;
  local_status: string | null;
  remote_status: string | null;
  /** Bolaning guruhi ikki tomonda — ular boshqacha bo'lishi mumkin. */
  local_group: string | null;
  remote_group: string | null;
  visit_time: string | null;
  dismissed_at: string | null;
}

export type SyncState = "idle" | "running" | "error";

export interface AttendanceDiffOut {
  date: string;
  /** Davlat tizimining to'rt holati — o'sha yerdagi hisobot ustunlariday. */
  remote_present: number;
  remote_review: number;
  remote_rejected: number;
  remote_absent: number;
  remote_total: number;
  /** Bog'chada bo'lgan bolalar: "bo'lgan" + "tekshiruvda". Solishtirish shu
   * son bo'yicha boradi — "rad etilgan" davlat tizimida hisobga olinmaydi. */
  remote_came: number;
  local_present: number;
  local_total: number;
  compared: number;
  matched: number;
  rows: AttendanceDiffRow[];
  /** Nusxa qachon olingan. `null` — bu kun umuman sinxronlanmagan; buni
   * "farq yo'q" bilan adashtirmaslik kerak. */
  synced_at: string | null;
  /** Sinxronlash fonda ketadi, shuning uchun tugaganini shu maydondan
   * bilamiz — POST javobidan emas. */
  sync_state: SyncState;
  sync_error: string | null;
}

export interface NodavlatSyncStarted {
  date: string;
  /** `false` — yurish allaqachon ketyapti. Xato emas: kuzatishga o'tiladi. */
  started: boolean;
}

/** Saqlangan nusxa ustida solishtiradi. Davlat tizimiga so'rov YUBORMAYDI —
 * o'tgan kunlarni ochish begona serverni bezovta qilmasligi kerak. */
export function getAttendanceDiff(token: string, date: string): Promise<AttendanceDiffOut> {
  return request<AttendanceDiffOut>(`/nodavlat/attendance-diff?date=${date}`, authed(token));
}

/** Davlat tizimidan yangi nusxa olishni BOSHLAYDI va darhol qaytadi.
 *
 * Natijani kutmaydi: bir kunni olish begona serverga bir nechta so'rov
 * degani va u 30 soniyadan uzoq cho'zilishi mumkin — javobni kutgan so'rov
 * esa brauzerda ham, nginx'da ham vaqt tugashi bilan qulardi. Tugaganini
 * `getAttendanceDiff` dagi `sync_state` aytadi.
 *
 * Bu YAGONA joy tashqariga chiqadi — faqat foydalanuvchi tugmani bosganda. */
export function syncNodavlat(token: string, date: string): Promise<NodavlatSyncStarted> {
  return request<NodavlatSyncStarted>(`/nodavlat/sync?date=${date}`, authed(token, { method: "POST" }));
}

export interface PresentChildrenOut {
  date: string;
  child_ids: string[];
  /** O'sha kuni umuman nechta bolaga davomat qo'yilgani. `0` — davomat hali
   * belgilanmagan, bu "hech kim kelmadi" dan boshqa narsa. */
  marked_total: number;
}

/** O'sha kuni kelgan bolalar — ertalabki ko'rik ro'yxatini qisqartirish uchun.
 *
 * `/attendance` emas: u hamshiraga yopiq va shunday qolishi kerak. Bu yerda
 * faqat bola identifikatorlari qaytadi, davomatning o'zi emas. */
export function listPresentChildren(token: string, date: string): Promise<PresentChildrenOut> {
  return request<PresentChildrenOut>(`/health-checks/present?date=${date}`, authed(token));
}

/** Adashib qo'yilgan ko'rik yozuvini bekor qiladi.
 *
 * Alohida amal, chunki `markHealthCheck` yuborilmagan ustunga tegmaydi —
 * `null` yuborib tozalab bo'lmasdi. */
export function clearHealthCheck(
  token: string,
  payload: { child_id: string; date: string; comment?: string }
): Promise<HealthCheckOut | null> {
  return request<HealthCheckOut | null>(
    "/health-checks/clear",
    authed(token, { method: "POST", body: JSON.stringify(payload) })
  );
}
