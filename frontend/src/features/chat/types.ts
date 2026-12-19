export interface ProviderStatus {
  name: string;
  model: string;
  base_url: string;
  available: boolean;
  status: string;
  message: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  mode: string;
  provider: ProviderStatus;
}

export interface Message {
  id: string;
  role: "user" | "assistant" | string;
  content: string;
  provider?: string | null;
  model?: string | null;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  messages: Message[];
  tool_executions?: ToolExecution[];
}

export interface ToolResultPayload {
  ok: boolean;
  content: string;
  data?: Record<string, unknown>;
}

export interface ToolExecution {
  id: string;
  conversation_id?: string;
  request_id?: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  status: string;
  started_at?: string;
  completed_at?: string;
  duration_ms?: number;
  result?: ToolResultPayload | null;
  error?: string | null;
}

export interface ToolActivity {
  id: string;
  toolCallId: string;
  toolName: string;
  arguments: Record<string, unknown>;
  status: string;
  result?: ToolResultPayload | null;
  error?: string | null;
  durationMs?: number | null;
  startedAt?: string;
  completedAt?: string | null;
}

export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export interface StreamStartPayload {
  conversation_id: string;
  user_message: Message;
  provider: string;
  model: string;
}

export interface StreamDonePayload {
  conversation_id: string;
  message: Message;
}

export interface StreamToolStartPayload {
  tool_call_id: string;
  tool_name: string;
  arguments?: Record<string, unknown>;
}

export interface StreamToolResultPayload extends StreamToolStartPayload {
  status: string;
  result?: ToolResultPayload | null;
  duration_ms?: number;
  trace_id?: string;
}

export interface StreamToolErrorPayload extends StreamToolStartPayload {
  status: string;
  error?: string;
  duration_ms?: number;
  trace_id?: string;
}

export interface UiMessage extends Message {
  pending?: boolean;
  failed?: boolean;
}
