// In-memory authentication session helpers. Session tokens stay in the
// HttpOnly cookie; the CSRF token is kept only in memory and never persisted.

let csrfToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export function getCsrfToken(): string | null {
  return csrfToken;
}

export function clearCsrfToken(): void {
  csrfToken = null;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function notifyUnauthorized(): void {
  csrfToken = null;
  unauthorizedHandler?.();
}

export const CSRF_HEADER = "X-CSRF-Token";

export function attachCsrf(headers: Headers, method: string | undefined): void {
  const normalized = (method ?? "GET").toUpperCase();
  if (normalized === "GET" || normalized === "HEAD" || normalized === "OPTIONS") {
    return;
  }
  if (csrfToken) {
    headers.set(CSRF_HEADER, csrfToken);
  }
}
