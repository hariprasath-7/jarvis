import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../../App";
import { configureDaymarkCredential } from "../integrations/daymark";
import { clearCsrfToken, getCsrfToken, setCsrfToken } from "./session";

interface RecordedCall {
  url: string;
  method: string;
  headers: Record<string, string>;
  credentials: RequestCredentials | undefined;
  body?: string;
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function recordHeaders(headers: HeadersInit | undefined): Record<string, string> {
  const result: Record<string, string> = {};
  new Headers(headers).forEach((value, key) => {
    result[key.toLowerCase()] = value;
  });
  return result;
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

const provider = {
  name: "ollama",
  model: "test-model",
  base_url: "http://127.0.0.1:11434",
  available: true,
  status: "available",
  message: "Ollama is ready.",
};

const user = {
  id: "user-1",
  email: "owner@example.com",
  created_at: "2026-12-20T10:00:00Z",
  last_login_at: null,
};

const conversation = {
  id: "conv-1",
  title: "Planning",
  created_at: "2026-12-19T10:00:00Z",
  updated_at: "2026-12-19T10:00:00Z",
};

function sessionResponse(csrf = "csrf-test", currentUser = user) {
  return jsonResponse({ user: currentUser, csrf_token: csrf });
}

function chatResponse(url: string, method: string): Response | null {
  if (url.endsWith("/health")) {
    return jsonResponse({ status: "ok", service: "jarvis", mode: "chat", provider });
  }
  if (url.endsWith("/integrations/daymark/status")) {
    return jsonResponse({
      provider: "daymark",
      display_name: "DAYMARK",
      status: "not_configured",
      read_only: true,
      connected: false,
      credential_configured: false,
      contract_verified: true,
      credential_storage_ready: true,
      supported_capabilities: ["tasks:read", "projects:read", "milestones:read"],
      missing_prerequisites: [],
      last_validated_at: null,
      last_validation_attempt_at: null,
      last_error_category: null,
      retry_after_seconds: null,
      message: "DAYMARK is not connected.",
    });
  }
  if (url.endsWith("/conversations") && method === "GET") {
    return jsonResponse([conversation]);
  }
  if (url.endsWith("/conversations") && method === "POST") {
    return jsonResponse(
      { ...conversation, id: "conv-new", title: "New conversation", messages: [] },
      201,
    );
  }
  if (url.endsWith("/conversations/conv-1") && method === "GET") {
    return jsonResponse({ ...conversation, messages: [], tool_executions: [] });
  }
  return null;
}

type Handler = (
  url: string,
  init: RequestInit | undefined,
  method: string,
) => Response | Promise<Response>;

function installFetch(handler: Handler) {
  const calls: RecordedCall[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    calls.push({
      url,
      method,
      headers: recordHeaders(init?.headers),
      credentials: init?.credentials,
      body: typeof init?.body === "string" ? init.body : undefined,
    });
    return handler(url, init, method);
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}

function authCalls(calls: RecordedCall[], suffix: string) {
  return calls.filter((call) => call.url.endsWith(suffix));
}

describe("JARVIS authentication", () => {
  beforeEach(() => {
    clearCsrfToken();
    window.localStorage.clear();
    window.sessionStorage.clear();
  });

  afterEach(() => {
    clearCsrfToken();
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("completes first-run setup, clears password, avoids storage, and attaches CSRF to mutations", async () => {
    let setupRequired = true;
    const storageSpy = vi.spyOn(Storage.prototype, "setItem");
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    const { calls } = installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: setupRequired });
      }
      if (url.endsWith("/auth/setup") && method === "POST") {
        setupRequired = false;
        return jsonResponse({ user, csrf_token: "csrf-setup" }, 201);
      }
      if (url.endsWith("/auth/me")) {
        return jsonResponse({ error: { code: "unauthorized", message: "auth" } }, 401);
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);

    expect(await screen.findByText("Create your JARVIS account")).toBeInTheDocument();
    const setupCode = screen.getByLabelText("Setup code");
    const email = screen.getByLabelText("Email");
    const password = screen.getByLabelText("Password");
    expect(setupCode).toHaveAttribute("type", "password");
    expect(password).toHaveAttribute("type", "password");
    expect(password).toHaveAttribute("autocomplete", "new-password");

    await userEventApi.type(email, "owner@example.com");
    await userEventApi.type(password, "too-short");
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Enter the setup code configured on the JARVIS server.",
    );
    expect(authCalls(calls, "/auth/setup")).toHaveLength(0);

    await userEventApi.type(setupCode, "server-setup-code-123");
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Password must be at least 12 characters long.",
    );
    expect(authCalls(calls, "/auth/setup")).toHaveLength(0);

    await userEventApi.clear(password);
    await userEventApi.type(password, "correct horse battery staple");
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));

    expect(await screen.findByText("Good to see you.")).toBeInTheDocument();
    expect(screen.getByText("owner@example.com")).toBeInTheDocument();
    expect(screen.queryByLabelText("Password")).not.toBeInTheDocument();
    const setupCall = authCalls(calls, "/auth/setup")[0];
    expect(setupCall.method).toBe("POST");
    expect(setupCall.credentials).toBe("include");
    expect(JSON.parse(setupCall.body ?? "{}")).toEqual({
      email: "owner@example.com",
      password: "correct horse battery staple",
      bootstrap_token: "server-setup-code-123",
    });
    for (const call of calls) {
      expect(call.url).not.toContain("correct horse battery staple");
      expect(call.url).not.toContain("server-setup-code-123");
      expect(call.url).not.toContain("password");
    }

    await userEventApi.click(screen.getByRole("button", { name: /New conversation/i }));
    await waitFor(() => {
      expect(calls.some((call) => call.method === "POST" && call.url.endsWith("/conversations"))).toBe(
        true,
      );
    });
    const createCall = calls.find(
      (call) => call.method === "POST" && call.url.endsWith("/conversations"),
    );
    expect(createCall?.headers["x-csrf-token"]).toBe("csrf-setup");
    expect(createCall?.credentials).toBe("include");
    expect(getCsrfToken()).toBe("csrf-setup");
    expect(storageSpy).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    for (const args of logSpy.mock.calls) {
      expect(JSON.stringify(args)).not.toContain("correct horse battery staple");
      expect(JSON.stringify(args)).not.toContain("server-setup-code-123");
      expect(JSON.stringify(args)).not.toContain("csrf-setup");
    }
  });

  it("restores an existing session on page load without showing login", async () => {
    const { calls } = installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me") && method === "GET") {
        return sessionResponse("csrf-restored");
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    render(<App />);
    expect(await screen.findByText("Good to see you.")).toBeInTheDocument();
    expect(screen.queryByText("Sign in to JARVIS")).not.toBeInTheDocument();
    expect(getCsrfToken()).toBe("csrf-restored");
    const meCall = authCalls(calls, "/auth/me")[0];
    expect(meCall.credentials).toBe("include");
    expect(meCall.headers["x-csrf-token"]).toBeUndefined();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("shows login on a revoked or expired session and restores after login", async () => {
    let meStatus = 401;
    const { calls } = installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me")) {
        if (meStatus === 200) {
          return sessionResponse("csrf-me");
        }
        return jsonResponse({ error: { code: "unauthorized", message: "auth" } }, 401);
      }
      if (url.endsWith("/auth/login") && method === "POST") {
        meStatus = 200;
        return sessionResponse("csrf-login");
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);

    expect(await screen.findByText("Sign in to JARVIS")).toBeInTheDocument();
    await userEventApi.type(screen.getByLabelText("Email"), "owner@example.com");
    await userEventApi.type(screen.getByLabelText("Password"), "correct horse battery staple");
    await userEventApi.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Good to see you.")).toBeInTheDocument();
    const loginCall = authCalls(calls, "/auth/login")[0];
    expect(loginCall.credentials).toBe("include");
    expect(loginCall.headers["x-csrf-token"]).toBeUndefined();
    expect(getCsrfToken()).toBe("csrf-login");
  });

  it("shows a generic login failure and a pending state while login is in flight", async () => {
    const pendingLogin = deferred<Response>();
    const { calls } = installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me")) {
        return jsonResponse({ error: { code: "unauthorized", message: "auth" } }, 401);
      }
      if (url.endsWith("/auth/login") && method === "POST") {
        return pendingLogin.promise;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);

    await screen.findByText("Sign in to JARVIS");
    await userEventApi.type(screen.getByLabelText("Email"), "owner@example.com");
    await userEventApi.type(screen.getByLabelText("Password"), "wrong password");
    await userEventApi.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("button", { name: "Signing in…" })).toBeDisabled();
    expect(authCalls(calls, "/auth/login")).toHaveLength(1);
    expect(screen.getByLabelText("Password")).toBeDisabled();

    pendingLogin.resolve(
      jsonResponse(
        {
          error: {
            code: "invalid_credentials",
            message: "RAW INTERNAL should not be shown",
          },
        },
        401,
      ),
    );
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Incorrect email or password.",
    );
    expect(screen.queryByText(/RAW INTERNAL/)).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue("wrong password")).toBeInTheDocument();
  });

  it("logs out with the CSRF header, clears in-memory auth state, and returns to login", async () => {
    const pendingLogout = deferred<Response>();
    const { calls } = installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me")) {
        return sessionResponse("csrf-restore");
      }
      if (url.endsWith("/auth/logout") && method === "POST") {
        return pendingLogout.promise;
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);
    await screen.findByText("Good to see you.");

    await userEventApi.click(screen.getByRole("button", { name: "Log out" }));
    expect(await screen.findByRole("button", { name: "Signing out…" })).toBeDisabled();
    const logoutCall = authCalls(calls, "/auth/logout")[0];
    expect(logoutCall.headers["x-csrf-token"]).toBe("csrf-restore");
    expect(logoutCall.credentials).toBe("include");

    pendingLogout.resolve(new Response(null, { status: 204 }));
    expect(await screen.findByText("Sign in to JARVIS")).toBeInTheDocument();
    await waitFor(() => {
      expect(getCsrfToken()).toBeNull();
    });
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("redirects to login when a protected request returns 401", async () => {
    let conversationsCalls = 0;
    installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me")) {
        return sessionResponse("csrf-restore");
      }
      if (url.endsWith("/conversations") && method === "GET") {
        conversationsCalls += 1;
        return jsonResponse({ error: { code: "unauthorized", message: "auth" } }, 401);
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    render(<App />);
    expect(await screen.findByText("Sign in to JARVIS")).toBeInTheDocument();
    expect(screen.getByText(/Your session expired or was revoked/)).toBeInTheDocument();
    expect(conversationsCalls).toBe(1);
    expect(getCsrfToken()).toBeNull();
  });

  it("shows an unavailable state with retry when session bootstrap cannot reach the backend", async () => {
    let failuresRemaining = 1;
    installFetch((url) => {
      if (url.endsWith("/auth/setup-status")) {
        if (failuresRemaining > 0) {
          failuresRemaining -= 1;
          throw new TypeError("network down");
        }
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me")) {
        return jsonResponse({ error: { code: "unauthorized", message: "auth" } }, 401);
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);
    expect(await screen.findByText("JARVIS is unavailable")).toBeInTheDocument();
    await userEventApi.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Sign in to JARVIS")).toBeInTheDocument();
  });

  it("maps bootstrap, rate-limit, and configuration failures to safe messages", async () => {
    let setupMode = true;
    let responseKind = "invalid_token";
    installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: setupMode });
      }
      if (url.endsWith("/auth/me")) {
        return jsonResponse({ error: { code: "unauthorized", message: "auth" } }, 401);
      }
      if (url.endsWith("/auth/setup") && method === "POST") {
        if (responseKind === "invalid_token") {
          return jsonResponse(
            {
              error: {
                code: "invalid_bootstrap_token",
                message: "RAW backend detail",
              },
            },
            403,
          );
        }
        if (responseKind === "not_configured") {
          return jsonResponse(
            { error: { code: "bootstrap_not_configured", message: "RAW config" } },
            503,
          );
        }
        return jsonResponse({ error: { code: "rate_limited", message: "RAW rate" } }, 429);
      }
      if (url.endsWith("/auth/login") && method === "POST") {
        return jsonResponse({ error: { code: "rate_limited", message: "RAW rate" } }, 429);
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);
    await screen.findByText("Create your JARVIS account");
    await userEventApi.type(screen.getByLabelText("Setup code"), "wrong-code");
    await userEventApi.type(screen.getByLabelText("Email"), "owner@example.com");
    await userEventApi.type(screen.getByLabelText("Password"), "correct horse battery staple");
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid setup code");
    expect(screen.queryByText(/RAW backend detail/)).not.toBeInTheDocument();

    responseKind = "not_configured";
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Initial-owner bootstrap is not configured",
    );
    expect(screen.queryByText(/RAW config/)).not.toBeInTheDocument();

    responseKind = "rate_limited";
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Too many attempts");
    expect(screen.queryByText(/RAW rate/)).not.toBeInTheDocument();

    // A later login attempt hitting the same limit also receives a safe message.
    setupMode = false;
    responseKind = "login_rate";
    await userEventApi.click(screen.getByRole("button", { name: "Create account" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Too many attempts");
  });

  it("clears cached DAYMARK data on logout and refetches for the next account", async () => {
    const secondUser = {
      ...user,
      id: "user-2",
      email: "second@example.com",
    };
    const connectedStatus = {
      provider: "daymark",
      display_name: "DAYMARK",
      status: "connected",
      read_only: true,
      connected: true,
      credential_configured: true,
      contract_verified: true,
      credential_storage_ready: true,
      supported_capabilities: ["tasks:read", "projects:read", "milestones:read"],
      missing_prerequisites: [],
      last_validated_at: "2026-12-20T10:00:00Z",
      last_validation_attempt_at: "2026-12-20T10:00:00Z",
      last_error_category: null,
      retry_after_seconds: null,
      message: "Connected to DAYMARK with read-only access.",
    };
    let currentUser = user;
    const taskTitles: string[] = [];
    installFetch((url, _init, method) => {
      if (url.endsWith("/auth/setup-status")) {
        return jsonResponse({ setup_required: false });
      }
      if (url.endsWith("/auth/me") && method === "GET") {
        return sessionResponse(
          currentUser.id === "user-1" ? "csrf-a" : "csrf-b",
          currentUser,
        );
      }
      if (url.endsWith("/auth/logout") && method === "POST") {
        return new Response(null, { status: 204 });
      }
      if (url.endsWith("/auth/login") && method === "POST") {
        currentUser = secondUser;
        return sessionResponse("csrf-b", secondUser);
      }
      if (url.endsWith("/integrations/daymark/status")) {
        return jsonResponse(connectedStatus);
      }
      if (url.includes("/integrations/daymark/tasks")) {
        const title = currentUser.id === "user-1" ? "User A task" : "User B task";
        taskTitles.push(title);
        return jsonResponse({
          items: [
            {
              id: "11111111-1111-4111-8111-111111111111",
              title,
              description: null,
              status: "todo",
              priority: "medium",
              due_date: null,
              due_time: null,
              project_id: null,
              created_at: "2026-12-20T10:00:00Z",
              updated_at: "2026-12-20T10:00:00Z",
            },
          ],
          total: 1,
          page: 1,
          page_size: 10,
        });
      }
      const chat = chatResponse(url, method);
      if (chat) {
        return chat;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const userEventApi = userEvent.setup();
    render(<App />);

    expect(await screen.findByText("Good to see you.")).toBeInTheDocument();
    await userEventApi.click(screen.getByRole("button", { name: "Browse DAYMARK data" }));
    expect(await screen.findByText("User A task")).toBeInTheDocument();

    await userEventApi.click(screen.getByRole("button", { name: "Log out" }));
    expect(await screen.findByText("Sign in to JARVIS")).toBeInTheDocument();
    expect(screen.queryByText("User A task")).not.toBeInTheDocument();

    await userEventApi.type(screen.getByLabelText("Email"), "second@example.com");
    await userEventApi.type(screen.getByLabelText("Password"), "correct horse battery staple");
    await userEventApi.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Good to see you.")).toBeInTheDocument();
    await userEventApi.click(screen.getByRole("button", { name: "Browse DAYMARK data" }));
    expect(await screen.findByText("User B task")).toBeInTheDocument();
    expect(screen.queryByText("User A task")).not.toBeInTheDocument();
    expect(taskTitles).toEqual(["User A task", "User B task"]);
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("attaches the in-memory CSRF header to DAYMARK API mutations", async () => {
    setCsrfToken("csrf-daymark");
    const { calls } = installFetch((url, _init, method) => {
      if (url.endsWith("/integrations/daymark/credentials") && method === "PUT") {
        return jsonResponse({
          provider: "daymark",
          display_name: "DAYMARK",
          status: "configured",
          read_only: true,
          connected: false,
          credential_configured: true,
          contract_verified: true,
          credential_storage_ready: true,
          supported_capabilities: ["tasks:read"],
          missing_prerequisites: [],
          last_validated_at: null,
          last_validation_attempt_at: null,
          last_error_category: null,
          retry_after_seconds: null,
          message: "saved",
        });
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    await configureDaymarkCredential(`dmi_${"a".repeat(43)}`);
    const call = calls[0];
    expect(call.method).toBe("PUT");
    expect(call.headers["x-csrf-token"]).toBe("csrf-daymark");
    expect(call.credentials).toBe("include");
    expect(call.url).not.toContain("dmi_");
  });
});
