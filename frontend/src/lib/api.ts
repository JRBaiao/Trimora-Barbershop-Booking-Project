import type {
  AppointmentConfirmation,
  AppointmentRequest,
  ApiErrorBody,
  Availability,
  Barber,
  BusinessSettings,
  ChangePasswordRequest,
  LoginRequest,
  MyAppointments,
  PasswordResetConfirmRequest,
  ProfileUpdateRequest,
  RegisterRequest,
  Service,
  SessionInfo,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields: Record<string, string[]>;

  constructor(status: number, code: string, message: string, fields: Record<string, string[]> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

type Query = Record<string, string | number | null | undefined>;

interface RequestOptions {
  method?: string;
  body?: unknown;
  query?: Query;
  signal?: AbortSignal;
  /** Send the login cookie (and the CSRF token on posts). */
  withSession?: boolean;
}

function buildUrl(path: string, query?: Query): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const qs = params.toString();
  return `${API_BASE}${path}${qs ? `?${qs}` : ""}`;
}

/**
 * The CSRF token for requests made with the login cookie. The backend's CSRF
 * cookie is HttpOnly, so the token arrives in response bodies instead and
 * lives only in memory.
 */
let csrfToken: string | null = null;

export function clearCsrfToken() {
  csrfToken = null;
}

async function request<T>(
  path: string,
  { method = "GET", body, query, signal, withSession = false }: RequestOptions = {},
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      signal,
      // The public API is anonymous: cookies are only sent where a customer's
      // login matters (account pages and booking).
      credentials: withSession ? "same-origin" : "omit",
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...(withSession && method !== "GET" && csrfToken ? { "X-CSRFToken": csrfToken } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(
      0,
      "network_error",
      "We couldn't reach the barbershop's booking system. Check your connection and try again.",
    );
  }

  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const envelope = (data as Partial<ApiErrorBody> | null)?.error;
    throw new ApiError(
      response.status,
      envelope?.code ?? "http_error",
      envelope?.message ?? "Something went wrong. Please try again.",
      envelope?.fields ?? {},
    );
  }
  return data as T;
}

async function refreshCsrfToken() {
  const { csrf_token } = await request<{ csrf_token: string }>("/account/csrf/", { withSession: true });
  csrfToken = csrf_token;
}

/**
 * A request that carries the customer's login cookie. Account forms make sure
 * a CSRF token is at hand first (`needsCsrf`). If the backend reports a stale
 * token, for example after logging in again in another tab, a fresh one is
 * fetched and the request is sent once more.
 */
async function sessionRequest<T>(path: string, options: RequestOptions = {}, { needsCsrf = false } = {}): Promise<T> {
  const isPost = (options.method ?? "GET") !== "GET";
  if (isPost && needsCsrf && !csrfToken) await refreshCsrfToken();
  try {
    return await request<T>(path, { ...options, withSession: true });
  } catch (error) {
    if (!isPost || !(error instanceof ApiError) || error.code !== "csrf_failed") throw error;
    await refreshCsrfToken();
    return request<T>(path, { ...options, withSession: true });
  }
}

/** Session responses hand out the current CSRF token: keep it. */
function rememberToken(session: SessionInfo): SessionInfo {
  if (session.csrf_token) csrfToken = session.csrf_token;
  return session;
}

const accountForm = <T>(path: string, body: unknown, method = "POST") =>
  sessionRequest<T>(path, { method, body }, { needsCsrf: true });

export const api = {
  services: (signal?: AbortSignal) => request<Service[]>("/services/", { signal }),
  service: (id: number, signal?: AbortSignal) => request<Service>(`/services/${id}/`, { signal }),
  barbers: (params: { service?: number | null } = {}, signal?: AbortSignal) =>
    request<Barber[]>("/barbers/", { query: { service: params.service }, signal }),
  barber: (id: number, signal?: AbortSignal) => request<Barber>(`/barbers/${id}/`, { signal }),
  availability: (params: { service: number; date: string; barber?: number | null }, signal?: AbortSignal) =>
    params.barber
      ? request<Availability>(`/barbers/${params.barber}/availability/`, {
          query: { service: params.service, date: params.date },
          signal,
        })
      : request<Availability>("/availability/", { query: { service: params.service, date: params.date }, signal }),
  settings: (signal?: AbortSignal) => request<BusinessSettings>("/business/settings/", { signal }),
  /** Booking needs no account; when the customer is logged in it is added to their account. */
  createAppointment: (payload: AppointmentRequest) =>
    sessionRequest<AppointmentConfirmation>("/appointments/", { method: "POST", body: payload }),

  session: (signal?: AbortSignal) => sessionRequest<SessionInfo>("/account/session/", { signal }).then(rememberToken),
  register: (payload: RegisterRequest) => accountForm<SessionInfo>("/account/register/", payload).then(rememberToken),
  login: (payload: LoginRequest) => accountForm<SessionInfo>("/account/login/", payload).then(rememberToken),
  logout: () => accountForm<SessionInfo>("/account/logout/", {}).then(rememberToken),
  requestPasswordReset: (email: string) => accountForm<{ detail: string }>("/account/password-reset/", { email }),
  confirmPasswordReset: (payload: PasswordResetConfirmRequest) =>
    accountForm<SessionInfo>("/account/password-reset/confirm/", payload).then(rememberToken),
  myAppointments: (signal?: AbortSignal) => sessionRequest<MyAppointments>("/account/appointments/", { signal }),
  updateProfile: (payload: ProfileUpdateRequest) =>
    accountForm<SessionInfo>("/account/profile/", payload, "PUT").then(rememberToken),
  changePassword: (payload: ChangePasswordRequest) =>
    accountForm<SessionInfo>("/account/password/", payload).then(rememberToken),
  deleteAccount: (password: string) => accountForm<SessionInfo>("/account/delete/", { password }).then(rememberToken),
};
