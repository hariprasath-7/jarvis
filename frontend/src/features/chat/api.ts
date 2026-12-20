import type {
  ApiErrorPayload,
  ConversationDetail,
  ConversationSummary,
  HealthResponse,
  StreamDonePayload,
  StreamStartPayload,
  StreamToolErrorPayload,
  StreamToolResultPayload,
  StreamToolStartPayload,
} from "./types";
import { attachCsrf, notifyUnauthorized } from "../auth/session";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, "");

export class ApiError extends Error {
  code: string;
  status: number;

  constructor(code: string, message: string, status = 0) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

function errorFromPayload(payload: unknown, status: number): ApiError {
  if (
    payload &&
    typeof payload === "object" &&
    "error" in payload &&
    payload.error &&
    typeof payload.error === "object"
  ) {
    const error = (payload as ApiErrorPayload).error;
    return new ApiError(
      typeof error.code === "string" ? error.code : "request_error",
      typeof error.message === "string" ? error.message : "Request failed.",
      status,
    );
  }
  return new ApiError("request_error", "The JARVIS backend returned an unexpected error.", status);
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", headers.get("Accept") ?? "application/json");
  attachCsrf(headers, init?.method);
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiError(
      "network_error",
      "Could not reach the JARVIS backend. Ensure the backend is running.",
    );
  }
  if (response.status === 401) {
    notifyUnauthorized();
  }
  if (!response.ok) {
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw errorFromPayload(payload, response.status);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function getHealth(): Promise<HealthResponse> {
  return requestJson<HealthResponse>("/health");
}

export function listConversations(): Promise<ConversationSummary[]> {
  return requestJson<ConversationSummary[]>("/conversations");
}

export function createConversation(title?: string): Promise<ConversationDetail> {
  const body = title ? { title } : {};
  return requestJson<ConversationDetail>("/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function getConversation(id: string): Promise<ConversationDetail> {
  return requestJson<ConversationDetail>(`/conversations/${encodeURIComponent(id)}`);
}

export function clearConversationMessages(id: string): Promise<void> {
  return requestJson<void>(`/conversations/${encodeURIComponent(id)}/messages`, {
    method: "DELETE",
  });
}

export interface StreamHandlers {
  onStart: (payload: StreamStartPayload) => void;
  onDelta: (content: string) => void;
  onDone: (payload: StreamDonePayload) => void;
  onToolStart?: (payload: StreamToolStartPayload) => void;
  onToolResult?: (payload: StreamToolResultPayload) => void;
  onToolError?: (payload: StreamToolErrorPayload) => void;
}

interface ParsedEvent {
  event: string;
  data: string;
}

function parseEventBlock(block: string): ParsedEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const rawLine of block.split("\n")) {
    const line = rawLine.trimEnd();
    if (!line || line.startsWith(":")) {
      continue;
    }
    if (line.startsWith("event:")) {
      event = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trim());
    }
  }
  if (dataLines.length === 0) {
    return null;
  }
  return { event, data: dataLines.join("\n") };
}

function handleEvent(parsed: ParsedEvent, handlers: StreamHandlers): void {
  let payload: unknown;
  try {
    payload = JSON.parse(parsed.data);
  } catch {
    throw new ApiError("invalid_stream", "The assistant returned an invalid streaming response.");
  }
  if (parsed.event === "start") {
    handlers.onStart(payload as StreamStartPayload);
  } else if (parsed.event === "tool_start") {
    handlers.onToolStart?.(payload as StreamToolStartPayload);
  } else if (parsed.event === "tool_result") {
    handlers.onToolResult?.(payload as StreamToolResultPayload);
  } else if (parsed.event === "tool_error") {
    handlers.onToolError?.(payload as StreamToolErrorPayload);
  } else if (parsed.event === "delta") {
    const content = (payload as { content?: unknown }).content;
    if (typeof content === "string") {
      handlers.onDelta(content);
    }
  } else if (parsed.event === "done") {
    handlers.onDone(payload as StreamDonePayload);
  } else if (parsed.event === "error") {
    const errorPayload = (payload as ApiErrorPayload).error;
    throw new ApiError(
      typeof errorPayload?.code === "string" ? errorPayload.code : "provider_error",
      typeof errorPayload?.message === "string"
        ? errorPayload.message
        : "The assistant could not complete the response.",
    );
  }
}

export async function streamMessage(
  conversationId: string,
  content: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const headers = new Headers({
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  });
  attachCsrf(headers, "POST");
  let response: Response;
  try {
    response = await fetch(
      `${API_BASE}/conversations/${encodeURIComponent(conversationId)}/messages`,
      {
        method: "POST",
        headers,
        body: JSON.stringify({ content }),
        credentials: "include",
        signal,
      },
    );
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError(
      "network_error",
      "Could not reach the JARVIS backend. Ensure the backend is running.",
    );
  }

  if (response.status === 401) {
    notifyUnauthorized();
  }
  if (!response.ok) {
    let payload: unknown = null;
    try {
      payload = await response.json();
    } catch {
      payload = null;
    }
    throw errorFromPayload(payload, response.status);
  }
  if (!response.body) {
    throw new ApiError("invalid_stream", "The browser cannot read the streaming response.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatchCompleteBlocks = (): void => {
    const normalized = buffer.replace(/\r\n/g, "\n");
    const blocks = normalized.split("\n\n");
    buffer = blocks.pop() ?? "";
    for (const block of blocks) {
      if (!block.trim()) {
        continue;
      }
      const parsed = parseEventBlock(block);
      if (parsed) {
        handleEvent(parsed, handlers);
      }
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) {
      break;
    }
    buffer += decoder.decode(value, { stream: true });
    dispatchCompleteBlocks();
  }
  buffer += decoder.decode();
  if (buffer.trim()) {
    const parsed = parseEventBlock(buffer.replace(/\r\n/g, "\n"));
    if (parsed) {
      handleEvent(parsed, handlers);
    }
  }
}
