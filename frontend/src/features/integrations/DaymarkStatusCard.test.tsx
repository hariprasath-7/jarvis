import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DaymarkStatusCard } from "./DaymarkStatusCard";
import type { DaymarkIntegrationStatus } from "./daymark";

const TEST_CREDENTIAL = `dmi_${"a".repeat(43)}`;
const REPLACEMENT_CREDENTIAL = `dmi_${"b".repeat(43)}`;

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeStatus(
  overrides: Partial<DaymarkIntegrationStatus> = {},
): DaymarkIntegrationStatus {
  return {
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
    message: "DAYMARK is not connected. Add a read-only DAYMARK integration credential to connect.",
    ...overrides,
  };
}

function configuredStatus(
  overrides: Partial<DaymarkIntegrationStatus> = {},
): DaymarkIntegrationStatus {
  return makeStatus({
    status: "configured",
    credential_configured: true,
    message: "DAYMARK credential is saved but not yet validated.",
    ...overrides,
  });
}

function connectedStatus(
  overrides: Partial<DaymarkIntegrationStatus> = {},
): DaymarkIntegrationStatus {
  return makeStatus({
    status: "connected",
    connected: true,
    credential_configured: true,
    last_validated_at: "2026-12-20T10:00:00Z",
    last_validation_attempt_at: "2026-12-20T10:00:00Z",
    message: "Connected to DAYMARK with read-only access.",
    ...overrides,
  });
}

interface FetchCall {
  url: string;
  method: string;
  body?: string;
}

function installFetch(
  handler: (url: string, init?: RequestInit) => Response | Promise<Response>,
) {
  const calls: FetchCall[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    calls.push({
      url,
      method,
      body: typeof init?.body === "string" ? init.body : undefined,
    });
    return handler(url, init);
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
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

describe("DaymarkStatusCard", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("loads status, submits a masked credential, clears it after success, and stores nothing", async () => {
    let status = makeStatus();
    const { calls } = installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(status);
      }
      if (url.endsWith("/integrations/daymark/credentials") && method === "PUT") {
        status = configuredStatus();
        return jsonResponse(status);
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const storageSpy = vi.spyOn(Storage.prototype, "setItem");
    const logSpy = vi.spyOn(console, "log").mockImplementation(() => {});
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    expect(await screen.findByText("Not connected")).toBeInTheDocument();
    expect(screen.getByText("Read-only")).toBeInTheDocument();
    expect(screen.getByText(/Connect a read-only DAYMARK credential/)).toBeInTheDocument();
    const input = screen.getByLabelText("DAYMARK credential");
    expect(input).toHaveAttribute("type", "password");
    const connect = screen.getByRole("button", { name: "Connect DAYMARK" });
    expect(connect).toBeDisabled();

    await user.type(input, TEST_CREDENTIAL);
    expect(connect).toBeEnabled();
    expect(storageSpy).not.toHaveBeenCalled();
    await user.click(connect);

    expect(await screen.findByText("Configured · not validated")).toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Credential saved securely",
    );
    expect(screen.queryByLabelText("DAYMARK credential")).not.toBeInTheDocument();
    expect(screen.queryByDisplayValue(TEST_CREDENTIAL)).not.toBeInTheDocument();
    expect(document.body.textContent ?? "").not.toContain(TEST_CREDENTIAL);

    const putCall = calls.find((call) => call.method === "PUT");
    expect(putCall?.url).toBe("/api/v1/integrations/daymark/credentials");
    expect(JSON.parse(putCall?.body ?? "{}")).toEqual({ credential: TEST_CREDENTIAL });
    for (const call of calls) {
      expect(call.url).not.toContain(TEST_CREDENTIAL);
    }
    expect(storageSpy).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    for (const args of logSpy.mock.calls) {
      expect(JSON.stringify(args)).not.toContain(TEST_CREDENTIAL);
    }
  });

  it("shows validation pending and connected states with last validation and capabilities", async () => {
    const pendingValidation = deferred<Response>();
    installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(configuredStatus());
      }
      if (url.endsWith("/integrations/daymark/validate") && method === "POST") {
        return pendingValidation.promise;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    expect(await screen.findByText("Configured · not validated")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Validate connection" }));
    expect(await screen.findByRole("button", { name: "Validating…" })).toBeDisabled();

    pendingValidation.resolve(jsonResponse(connectedStatus()));

    expect(await screen.findByText("Connected")).toBeInTheDocument();
    expect(screen.getByText(/Read-only access: Tasks, Projects, Milestones/)).toBeInTheDocument();
    expect(screen.getByText(/Last validated:/)).toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent("Connection validated");
    expect(screen.getByRole("button", { name: "Validate connection" })).toBeEnabled();
  });

  it("shows an invalid-credential validation result without claiming connection", async () => {
    installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(configuredStatus());
      }
      if (url.endsWith("/integrations/daymark/validate") && method === "POST") {
        return jsonResponse(
          makeStatus({
            status: "invalid_credentials",
            credential_configured: true,
            last_error_category: "invalid_credentials",
            last_validation_attempt_at: "2026-12-20T10:05:00Z",
            message: "DAYMARK rejected the credential.",
          }),
        );
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    await screen.findByText("Configured · not validated");
    await user.click(screen.getByRole("button", { name: "Validate connection" }));

    expect(await screen.findByText("Credential rejected")).toBeInTheDocument();
    expect(screen.getByText(/DAYMARK rejected this credential/)).toBeInTheDocument();
    expect(screen.queryByText("Connected")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Replace credential" })).toBeInTheDocument();
    expect(screen.getByText(/Last attempt:/)).toBeInTheDocument();
  });

  it("replaces a configured credential through a masked form", async () => {
    const { calls } = installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(configuredStatus());
      }
      if (url.endsWith("/integrations/daymark/credentials") && method === "PUT") {
        return jsonResponse(configuredStatus());
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    await screen.findByText("Configured · not validated");
    await user.click(screen.getByRole("button", { name: "Replace credential" }));
    const input = screen.getByLabelText("New DAYMARK credential");
    expect(input).toHaveAttribute("type", "password");
    await user.type(input, REPLACEMENT_CREDENTIAL);
    await user.click(screen.getByRole("button", { name: "Save replacement" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Credential saved securely");
    const putCall = calls.find((call) => call.method === "PUT");
    expect(JSON.parse(putCall?.body ?? "{}")).toEqual({
      credential: REPLACEMENT_CREDENTIAL,
    });
    expect(screen.queryByLabelText("New DAYMARK credential")).not.toBeInTheDocument();
    expect(document.body.textContent ?? "").not.toContain(REPLACEMENT_CREDENTIAL);
  });

  it("requires confirmation before disconnecting and refreshes status afterward", async () => {
    let status = connectedStatus();
    const { calls } = installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(status);
      }
      if (url.endsWith("/integrations/daymark/credentials") && method === "DELETE") {
        status = makeStatus();
        return new Response(null, { status: 204 });
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    await screen.findByText("Connected");
    await user.click(screen.getByRole("button", { name: "Disconnect" }));
    expect(screen.getByText(/Disconnect DAYMARK\?/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancel" }));
    expect(
      calls.some((call) => call.method === "DELETE"),
    ).toBe(false);

    await user.click(screen.getByRole("button", { name: "Disconnect" }));
    await user.click(screen.getByRole("button", { name: "Confirm disconnect" }));

    expect(await screen.findByText("Not connected")).toBeInTheDocument();
    expect(await screen.findByRole("status")).toHaveTextContent("DAYMARK disconnected");
    expect(calls.filter((call) => call.method === "DELETE")).toHaveLength(1);
    expect(screen.getByLabelText("DAYMARK credential")).toBeInTheDocument();
  });

  it("shows a pending disconnect state while the request is open", async () => {
    const pendingDelete = deferred<Response>();
    installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(connectedStatus());
      }
      if (url.endsWith("/integrations/daymark/credentials") && method === "DELETE") {
        return pendingDelete.promise;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    await screen.findByText("Connected");
    await user.click(screen.getByRole("button", { name: "Disconnect" }));
    await user.click(screen.getByRole("button", { name: "Confirm disconnect" }));
    expect(await screen.findByRole("button", { name: "Disconnecting…" })).toBeDisabled();
    pendingDelete.resolve(new Response(null, { status: 204 }));
    await waitFor(() => {
      expect(screen.queryByRole("button", { name: "Disconnecting…" })).not.toBeInTheDocument();
    });
  });

  it.each([
    [
      { status: "invalid_credentials", last_error_category: "invalid_credentials" },
      /DAYMARK rejected this credential/,
    ],
    [
      { status: "insufficient_scope", last_error_category: "insufficient_scope" },
      /daymark:read scope/,
    ],
    [
      { status: "account_disabled", last_error_category: "account_disabled" },
      /account associated with this credential is disabled/,
    ],
    [
      {
        status: "unavailable",
        last_error_category: "rate_limited",
        retry_after_seconds: 30,
      },
      /Try again in 30 seconds/,
    ],
    [
      { status: "unavailable", last_error_category: "network_unavailable" },
      /DAYMARK is unavailable right now/,
    ],
    [
      {
        status: "error",
        last_error_category: "configuration_error",
        credential_storage_ready: false,
      },
      /JARVIS encryption is not configured/,
    ],
    [
      { status: "error", last_error_category: "credential_unreadable" },
      /stored DAYMARK credential could not be read/,
    ],
    [
      { status: "error", last_error_category: "invalid_response" },
      /unexpected response/,
    ],
  ])("renders an actionable %s error state", async (overrides, expectedText) => {
    installFetch((url) => {
      if (url.endsWith("/integrations/daymark/status")) {
        return jsonResponse(configuredStatus(overrides as Partial<DaymarkIntegrationStatus>));
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    render(<DaymarkStatusCard />);
    expect(await screen.findByText(expectedText)).toBeInTheDocument();
    expect(screen.queryByText("Connected")).not.toBeInTheDocument();
  });

  it("fails closed visually when encryption storage is not ready", async () => {
    installFetch((url) => {
      if (url.endsWith("/integrations/daymark/status")) {
        return jsonResponse(makeStatus({ credential_storage_ready: false }));
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    render(<DaymarkStatusCard />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "JARVIS encryption is not configured",
    );
    expect(screen.getByLabelText("DAYMARK credential")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Connect DAYMARK" })).toBeDisabled();
  });

  it("maps backend action errors to safe messages without showing raw details", async () => {
    installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(configuredStatus());
      }
      if (url.endsWith("/integrations/daymark/validate") && method === "POST") {
        return jsonResponse(
          {
            error: {
              code: "integration_configuration_error",
              message: "RAW INTERNAL DETAILS should never be shown",
              details: { secret: "also-hidden" },
            },
          },
          503,
        );
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    await screen.findByText("Configured · not validated");
    await user.click(screen.getByRole("button", { name: "Validate connection" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "JARVIS encryption is not configured",
    );
    expect(screen.queryByText(/RAW INTERNAL DETAILS/)).not.toBeInTheDocument();
    expect(screen.queryByText(/also-hidden/)).not.toBeInTheDocument();
  });

  it("keeps the secure form after a rejected credential submission", async () => {
    installFetch((url, init) => {
      const method = (init?.method ?? "GET").toUpperCase();
      if (url.endsWith("/integrations/daymark/status") && method === "GET") {
        return jsonResponse(makeStatus());
      }
      if (url.endsWith("/integrations/daymark/credentials") && method === "PUT") {
        return jsonResponse(
          { error: { code: "validation_error", message: "Invalid credential." } },
          422,
        );
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkStatusCard />);

    await screen.findByText("Not connected");
    await user.type(screen.getByLabelText("DAYMARK credential"), "not-a-valid-token");
    await user.click(screen.getByRole("button", { name: "Connect DAYMARK" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Enter a complete read-only DAYMARK credential",
    );
    expect(screen.getByLabelText("DAYMARK credential")).toHaveValue("not-a-valid-token");
    expect(screen.getByText("Not connected")).toBeInTheDocument();
    expect(screen.queryByText("Configured · not validated")).not.toBeInTheDocument();
  });

  it("shows loading and unavailable states when status cannot be loaded", async () => {
    const pendingStatus = deferred<Response>();
    installFetch((url) => {
      if (url.endsWith("/integrations/daymark/status")) {
        return pendingStatus.promise;
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    render(<DaymarkStatusCard />);
    expect(screen.getByText("Checking…")).toBeInTheDocument();
    expect(screen.getByText(/Checking optional DAYMARK integration status/)).toBeInTheDocument();
    pendingStatus.reject(new Error("network down"));
    expect(await screen.findByText("Unavailable")).toBeInTheDocument();
    expect(screen.getByText(/DAYMARK status is unavailable/)).toBeInTheDocument();
  });
});
