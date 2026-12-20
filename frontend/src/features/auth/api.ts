import { CSRF_HEADER, getCsrfToken } from "./session";

export interface AuthUser {
  id: string;
  email: string;
  created_at: string;
  last_login_at: string | null;
}

export interface AuthSessionPayload {
  user: AuthUser;
  csrf_token: string;
}

export interface SetupStatusPayload {
  setup_required: boolean;
}

export class AuthApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, status = 0, message = "Authentication request failed.") {
    super(message);
    this.name = "AuthApiError";
    this.code = code;
    this.status = status;
  }
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, "");

function errorCodeFromPayload(payload: unknown): string | null {
  if (
    payload &&
    typeof payload === "object" &&
    "error" in payload &&
    payload.error &&
    typeof payload.error === "object"
  ) {
    const code = (payload.error as { code?: unknown }).code;
    return typeof code === "string" ? code : null;
  }
  return null;
}

async function authRequest<T>(
  path: string,
  init: RequestInit = {},
  options: { includeCsrf?: boolean } = {},
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (options.includeCsrf) {
    const csrf = getCsrfToken();
    if (csrf) {
      headers.set(CSRF_HEADER, csrf);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      credentials: "include",
      cache: "no-store",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new AuthApiError("network_error", 0);
  }

  if (!response.ok) {
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw new AuthApiError(
      errorCodeFromPayload(payload) ?? (response.status >= 500 ? "backend_error" : "request_error"),
      response.status,
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function getSetupStatus(signal?: AbortSignal): Promise<SetupStatusPayload> {
  return authRequest<SetupStatusPayload>("/auth/setup-status", { method: "GET", signal });
}

export function setupAccount(
  email: string,
  password: string,
  bootstrapToken: string,
): Promise<AuthSessionPayload> {
  return authRequest<AuthSessionPayload>("/auth/setup", {
    method: "POST",
    body: JSON.stringify({
      email,
      password,
      bootstrap_token: bootstrapToken,
    }),
  });
}

export function loginAccount(email: string, password: string): Promise<AuthSessionPayload> {
  return authRequest<AuthSessionPayload>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function getCurrentSession(signal?: AbortSignal): Promise<AuthSessionPayload> {
  return authRequest<AuthSessionPayload>("/auth/me", { method: "GET", signal });
}

export function refreshSession(): Promise<AuthSessionPayload> {
  return authRequest<AuthSessionPayload>(
    "/auth/refresh",
    { method: "POST" },
    { includeCsrf: true },
  );
}

export function logoutSession(): Promise<void> {
  return authRequest<void>(
    "/auth/logout",
    { method: "POST" },
    { includeCsrf: true },
  );
}
