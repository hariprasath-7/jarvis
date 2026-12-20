import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";

const encoder = new TextEncoder();

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function sseEvent(event: string, data: unknown): string {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`;
}

function streamResponse(chunks: string[]): Response {
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
  return new Response(stream, {
    status: 200,
    headers: { "Content-Type": "text/event-stream" },
  });
}

function deferredStreamResponse() {
  let controllerRef: ReadableStreamDefaultController<Uint8Array> | null = null;
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      controllerRef = controller;
    },
  });
  return {
    response: new Response(stream, {
      status: 200,
      headers: { "Content-Type": "text/event-stream" },
    }),
    push: (text: string) => controllerRef?.enqueue(encoder.encode(text)),
    close: () => controllerRef?.close(),
  };
}

const provider = {
  name: "ollama",
  model: "test-model",
  base_url: "http://127.0.0.1:11434",
  available: true,
  status: "available",
  message: "Ollama is ready.",
};

const baseConversation = {
  id: "conv-1",
  title: "Planning",
  created_at: "2026-12-19T10:00:00Z",
  updated_at: "2026-12-19T10:00:00Z",
};

function installFetchMock(overrides?: {
  messages?: (init?: RequestInit) => Response;
  detail?: () => Response;
}) {
  const calls: { url: string; method: string; body?: string }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    calls.push({
      url,
      method,
      body: typeof init?.body === "string" ? init.body : undefined,
    });

    if (url.endsWith("/auth/setup-status") && method === "GET") {
      return jsonResponse({ setup_required: false });
    }
    if (url.endsWith("/auth/me") && method === "GET") {
      return jsonResponse({
        user: {
          id: "user-1",
          email: "owner@example.com",
          created_at: "2026-12-20T10:00:00Z",
          last_login_at: null,
        },
        csrf_token: "csrf-test-token",
      });
    }
    if (url.endsWith("/auth/logout") && method === "POST") {
      return new Response(null, { status: 204 });
    }
    if (url.endsWith("/health")) {
      return jsonResponse({
        status: "ok",
        service: "jarvis",
        mode: "chat",
        provider,
      });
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
        message: "DAYMARK is not connected. Add a read-only DAYMARK integration credential to connect.",
      });
    }
    if (url.endsWith("/conversations") && method === "GET") {
      return jsonResponse([baseConversation]);
    }
    if (url.endsWith("/conversations") && method === "POST") {
      const created = {
        ...baseConversation,
        id: "conv-2",
        title: "New conversation",
        messages: [],
      };
      return jsonResponse(created, 201);
    }
    if (url.endsWith("/conversations/conv-1") && method === "GET") {
      if (overrides?.detail) {
        return overrides.detail();
      }
      return jsonResponse({ ...baseConversation, messages: [] });
    }
    if (url.endsWith("/conversations/conv-1/messages") && method === "POST") {
      if (overrides?.messages) {
        return overrides.messages(init);
      }
      const parsed = JSON.parse(String(init?.body ?? "{}")) as { content?: string };
      const content = parsed.content ?? "";
      return streamResponse([
        sseEvent("start", {
          conversation_id: "conv-1",
          user_message: {
            id: "u1",
            role: "user",
            content,
            created_at: "2026-12-19T10:01:00Z",
          },
          provider: "ollama",
          model: "test-model",
        }),
        sseEvent("delta", { content: "Hello" }),
        sseEvent("delta", { content: " from JARVIS" }),
        sseEvent("done", {
          conversation_id: "conv-1",
          message: {
            id: "a1",
            role: "assistant",
            content: "Hello from JARVIS",
            provider: "ollama",
            model: "test-model",
            created_at: "2026-12-19T10:01:02Z",
          },
        }),
      ]);
    }
    if (url.endsWith("/conversations/conv-1/messages") && method === "DELETE") {
      return new Response(null, { status: 204 });
    }
    return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
  });
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}

describe("JARVIS chat app", () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("loads provider status and shows the empty conversation state", async () => {
    installFetchMock();
    render(<App />);
    expect(await screen.findByText("JARVIS")).toBeInTheDocument();
    expect(await screen.findByText("Good to see you.")).toBeInTheDocument();
    expect(screen.getByText("Ollama")).toBeInTheDocument();
    expect(screen.getByText("test-model")).toBeInTheDocument();
    expect(screen.getByText("Chat mode")).toBeInTheDocument();
  });

  it("sends a message, displays the real streamed response, and persists turns in the UI", async () => {
    const { calls } = installFetchMock();
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Good to see you.");

    const textbox = screen.getByRole("textbox", { name: "Message JARVIS" });
    await user.type(textbox, "Hello JARVIS");
    await user.keyboard("{Enter}");

    expect(await screen.findByText("Hello from JARVIS")).toBeInTheDocument();
    expect(screen.getAllByText("JARVIS").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("You")).toBeInTheDocument();
    const post = calls.find(
      (call) => call.method === "POST" && call.url.endsWith("/conversations/conv-1/messages"),
    );
    expect(post).toBeDefined();
    expect(JSON.parse(post?.body ?? "{}")).toEqual({ content: "Hello JARVIS" });
  });

  it("shows a generating state while the stream is open", async () => {
    const deferred = deferredStreamResponse();
    installFetchMock({
      messages: () => deferred.response,
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Good to see you.");

    await user.type(screen.getByRole("textbox", { name: "Message JARVIS" }), "Stream slowly");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("Generating response…")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Stop generating" })).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Message JARVIS" })).toBeDisabled();

    deferred.push(
      sseEvent("start", {
        conversation_id: "conv-1",
        user_message: {
          id: "u1",
          role: "user",
          content: "Stream slowly",
          created_at: "2026-12-19T10:01:00Z",
        },
        provider: "ollama",
        model: "test-model",
      }),
    );
    deferred.push(sseEvent("delta", { content: "Streaming answer" }));
    deferred.push(
      sseEvent("done", {
        conversation_id: "conv-1",
        message: {
          id: "a1",
          role: "assistant",
          content: "Streaming answer",
          provider: "ollama",
          model: "test-model",
          created_at: "2026-12-19T10:01:02Z",
        },
      }),
    );
    deferred.close();

    expect(await screen.findByText("Streaming answer")).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.queryByText("Generating response…")).not.toBeInTheDocument();
    });
  });

  it("shows an understandable error and restores the input on provider failure", async () => {
    installFetchMock({
      messages: () =>
        jsonResponse(
          {
            error: {
              code: "provider_configuration",
              message: "Ollama is not configured yet.",
              details: {},
            },
          },
          503,
        ),
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Good to see you.");

    const textbox = screen.getByRole("textbox", { name: "Message JARVIS" });
    await user.type(textbox, "Will fail");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Ollama is not configured yet.");
    expect(textbox).toHaveValue("Will fail");
    expect(screen.queryByText("Generating response…")).not.toBeInTheDocument();
  });

  it("displays streamed tool activity and the final assistant response", async () => {
    installFetchMock({
      messages: () =>
        streamResponse([
          sseEvent("start", {
            conversation_id: "conv-1",
            user_message: {
              id: "u1",
              role: "user",
              content: "What is 17 * 23?",
              created_at: "2026-12-19T10:01:00Z",
            },
            provider: "ollama",
            model: "test-model",
          }),
          sseEvent("tool_start", {
            tool_call_id: "call_1",
            tool_name: "calculator",
            arguments: { expression: "17 * 23" },
          }),
          sseEvent("tool_result", {
            tool_call_id: "call_1",
            tool_name: "calculator",
            status: "success",
            arguments: { expression: "17 * 23" },
            result: { ok: true, content: "17 * 23 = 391", data: { result: 391 } },
            duration_ms: 1.2,
            trace_id: "trace-1",
          }),
          sseEvent("delta", { content: "The answer is 391." }),
          sseEvent("done", {
            conversation_id: "conv-1",
            message: {
              id: "a1",
              role: "assistant",
              content: "The answer is 391.",
              provider: "ollama",
              model: "test-model",
              created_at: "2026-12-19T10:01:02Z",
            },
          }),
        ]),
    });
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText("Good to see you.");

    await user.type(
      screen.getByRole("textbox", { name: "Message JARVIS" }),
      "What is 17 * 23?",
    );
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(await screen.findByText("The answer is 391.")).toBeInTheDocument();
    expect(screen.getByText("Tool activity")).toBeInTheDocument();
    expect(screen.getByText("Calculating")).toBeInTheDocument();
    expect(screen.getByText("17 * 23 = 391")).toBeInTheDocument();
    expect(screen.getByText("Done")).toBeInTheDocument();
  });

  it("shows persisted tool activity from conversation history", async () => {
    installFetchMock({
      detail: () =>
        jsonResponse({
          ...baseConversation,
          messages: [
            {
              id: "m1",
              role: "assistant",
              content: "It has three words.",
              created_at: "2026-12-19T10:00:00Z",
            },
          ],
          tool_executions: [
            {
              id: "trace-1",
              conversation_id: "conv-1",
              request_id: "req-1",
              tool_name: "text_analyzer",
              arguments: { text: "Hello world again" },
              status: "success",
              started_at: "2026-12-19T10:00:00Z",
              completed_at: "2026-12-19T10:00:00Z",
              duration_ms: 0.8,
              result: { ok: true, content: "3 words, 17 characters", data: {} },
              error: null,
            },
          ],
        }),
    });
    render(<App />);
    expect(await screen.findByText("It has three words.")).toBeInTheDocument();
    expect(screen.getByText("Tool activity")).toBeInTheDocument();
    expect(screen.getByText("Analyzing text")).toBeInTheDocument();
    expect(screen.getByText("3 words, 17 characters")).toBeInTheDocument();
  });

  it("shows honest DAYMARK not-configured read-only state with secure credential entry", async () => {
    installFetchMock();
    render(<App />);
    expect(await screen.findByText("Not connected")).toBeInTheDocument();
    expect(screen.getByText("Read-only")).toBeInTheDocument();
    expect(screen.getByText("DAYMARK")).toBeInTheDocument();
    expect(screen.getByLabelText("DAYMARK credential")).toHaveAttribute("type", "password");
    expect(screen.getByRole("button", { name: "Connect DAYMARK" })).toBeDisabled();
    expect(screen.queryByText("Connected")).not.toBeInTheDocument();
  });

  it("starts a new conversation and clears messages", async () => {
    const { calls } = installFetchMock({
      detail: () =>
        jsonResponse({
          ...baseConversation,
          messages: [
            {
              id: "m1",
              role: "user",
              content: "Existing message",
              created_at: "2026-12-19T10:00:00Z",
            },
          ],
        }),
    });
    const user = userEvent.setup();
    render(<App />);
    expect(await screen.findByText("Existing message")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Clear conversation" }));
    await waitFor(() => {
      expect(screen.queryByText("Existing message")).not.toBeInTheDocument();
    });
    expect(
      calls.some(
        (call) => call.method === "DELETE" && call.url.endsWith("/conversations/conv-1/messages"),
      ),
    ).toBe(true);

    await user.click(screen.getByRole("button", { name: /New conversation/i }));
    await waitFor(() => {
      expect(calls.some((call) => call.method === "POST" && call.url.endsWith("/conversations"))).toBe(
        true,
      );
    });
  });
});
