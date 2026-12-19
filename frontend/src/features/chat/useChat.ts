import { useCallback, useEffect, useRef, useState } from "react";

import {
  ApiError,
  clearConversationMessages,
  createConversation,
  getConversation,
  getHealth,
  listConversations,
  streamMessage,
} from "./api";
import type {
  ConversationDetail,
  ConversationSummary,
  Message,
  ProviderStatus,
  ToolActivity,
  ToolExecution,
  UiMessage,
} from "./types";

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) {
    return error.message;
  }
  if (error instanceof Error && error.name === "AbortError") {
    return "Generation stopped.";
  }
  return fallback;
}

function toUiMessages(messages: Message[]): UiMessage[] {
  return messages.map((message) => ({ ...message }));
}

function traceToActivity(trace: ToolExecution): ToolActivity {
  return {
    id: trace.id,
    toolCallId: trace.id,
    toolName: trace.tool_name,
    arguments: trace.arguments ?? {},
    status: trace.status,
    result: trace.result ?? null,
    error: trace.error ?? null,
    durationMs: trace.duration_ms ?? null,
    startedAt: trace.started_at,
    completedAt: trace.completed_at ?? null,
  };
}

function upsertActivity(
  current: ToolActivity[],
  payload: { tool_call_id: string; tool_name: string; arguments?: Record<string, unknown> },
  patch: Partial<ToolActivity>,
): ToolActivity[] {
  const index = current.findIndex((item) => item.toolCallId === payload.tool_call_id);
  if (index < 0) {
    const created: ToolActivity = {
      id: `activity-${payload.tool_call_id}`,
      toolCallId: payload.tool_call_id,
      toolName: payload.tool_name,
      arguments: payload.arguments ?? {},
      status: "running",
      startedAt: new Date().toISOString(),
      completedAt: null,
      result: null,
      error: null,
      durationMs: null,
      ...patch,
    };
    return [...current, created];
  }
  return current.map((item, itemIndex) =>
    itemIndex === index
      ? {
          ...item,
          toolName: payload.tool_name,
          arguments: payload.arguments ?? item.arguments,
          ...patch,
        }
      : item,
  );
}

export interface ChatController {
  provider: ProviderStatus | null;
  healthLoading: boolean;
  conversations: ConversationSummary[];
  activeConversationId: string | null;
  messages: UiMessage[];
  activities: ToolActivity[];
  loadingConversation: boolean;
  isGenerating: boolean;
  error: string | null;
  refreshHealth: () => Promise<void>;
  selectConversation: (id: string) => Promise<void>;
  newConversation: () => Promise<void>;
  clearConversation: () => Promise<void>;
  sendMessage: (content: string) => Promise<boolean>;
  stopGenerating: () => void;
  dismissError: () => void;
}

export function useChat(): ChatController {
  const [provider, setProvider] = useState<ProviderStatus | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<UiMessage[]>([]);
  const [activities, setActivities] = useState<ToolActivity[]>([]);
  const [loadingConversation, setLoadingConversation] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const initializedRef = useRef(false);

  const refreshHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const health = await getHealth();
      setProvider(health.provider);
    } catch (err) {
      setProvider(null);
      setError(errorMessage(err, "Could not load provider status."));
    } finally {
      setHealthLoading(false);
    }
  }, []);

  const refreshConversations = useCallback(async () => {
    const items = await listConversations();
    setConversations(items);
    return items;
  }, []);

  const selectConversation = useCallback(async (id: string) => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsGenerating(false);
    setError(null);
    setActiveConversationId(id);
    setLoadingConversation(true);
    try {
      const detail: ConversationDetail = await getConversation(id);
      setMessages(toUiMessages(detail.messages));
      setActivities((detail.tool_executions ?? []).map(traceToActivity));
    } catch (err) {
      setMessages([]);
      setActivities([]);
      setError(errorMessage(err, "Could not load this conversation."));
    } finally {
      setLoadingConversation(false);
    }
  }, []);

  useEffect(() => {
    if (initializedRef.current) {
      return;
    }
    initializedRef.current = true;
    const initialize = async () => {
      await refreshHealth();
      try {
        let items = await refreshConversations();
        if (items.length === 0) {
          const created = await createConversation();
          items = [
            {
              id: created.id,
              title: created.title,
              created_at: created.created_at,
              updated_at: created.updated_at,
            },
          ];
          setConversations(items);
        }
        await selectConversation(items[0].id);
      } catch (err) {
        setLoadingConversation(false);
        setError(errorMessage(err, "Could not load conversations."));
      }
    };
    void initialize();
  }, [refreshConversations, refreshHealth, selectConversation]);

  const newConversation = useCallback(async () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsGenerating(false);
    setError(null);
    try {
      const created = await createConversation();
      setConversations((current) => [
        {
          id: created.id,
          title: created.title,
          created_at: created.created_at,
          updated_at: created.updated_at,
        },
        ...current,
      ]);
      setActiveConversationId(created.id);
      setMessages([]);
      setActivities([]);
    } catch (err) {
      setError(errorMessage(err, "Could not create a new conversation."));
    }
  }, []);

  const clearConversation = useCallback(async () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsGenerating(false);
    setError(null);
    const id = activeConversationId;
    if (!id) {
      setMessages([]);
      setActivities([]);
      return;
    }
    try {
      await clearConversationMessages(id);
      setMessages([]);
      setActivities([]);
    } catch (err) {
      setError(errorMessage(err, "Could not clear the conversation."));
    }
  }, [activeConversationId]);

  const stopGenerating = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsGenerating(false);
  }, []);

  const sendMessage = useCallback(
    async (rawContent: string): Promise<boolean> => {
      const content = rawContent.trim();
      if (!content || isGenerating) {
        return false;
      }
      setError(null);
      let conversationId = activeConversationId;
      if (!conversationId) {
        try {
          const created = await createConversation();
          conversationId = created.id;
          setActiveConversationId(created.id);
          setConversations((current) => [
            {
              id: created.id,
              title: created.title,
              created_at: created.created_at,
              updated_at: created.updated_at,
            },
            ...current,
          ]);
        } catch (err) {
          setError(errorMessage(err, "Could not start a conversation."));
          return false;
        }
      }

      const tempUserId = `temp-user-${Date.now()}`;
      const streamingId = `streaming-${Date.now()}`;
      let started = false;
      let streamedContent = "";
      const controller = new AbortController();
      abortRef.current = controller;
      setIsGenerating(true);
      setMessages((current) => [
        ...current,
        {
          id: tempUserId,
          role: "user",
          content,
          created_at: new Date().toISOString(),
        },
        {
          id: streamingId,
          role: "assistant",
          content: "",
          created_at: new Date().toISOString(),
          pending: true,
        },
      ]);

      try {
        await streamMessage(
          conversationId,
          content,
          {
            onStart: (payload) => {
              started = true;
              setMessages((current) =>
                current.map((message) =>
                  message.id === tempUserId ? { ...payload.user_message } : message,
                ),
              );
            },
            onDelta: (delta) => {
              started = true;
              streamedContent += delta;
              setMessages((current) =>
                current.map((message) =>
                  message.id === streamingId
                    ? { ...message, content: streamedContent, pending: true }
                    : message,
                ),
              );
            },
            onToolStart: (payload) => {
              started = true;
              setActivities((current) =>
                upsertActivity(current, payload, {
                  status: "running",
                  startedAt: new Date().toISOString(),
                  completedAt: null,
                  error: null,
                }),
              );
            },
            onToolResult: (payload) => {
              started = true;
              setActivities((current) =>
                upsertActivity(current, payload, {
                  status: payload.status || "success",
                  result: payload.result ?? null,
                  error: null,
                  durationMs: payload.duration_ms ?? null,
                  completedAt: new Date().toISOString(),
                }),
              );
            },
            onToolError: (payload) => {
              started = true;
              setActivities((current) =>
                upsertActivity(current, payload, {
                  status: payload.status || "error",
                  error: payload.error || "Tool execution failed.",
                  durationMs: payload.duration_ms ?? null,
                  completedAt: new Date().toISOString(),
                }),
              );
            },
            onDone: (payload) => {
              started = true;
              setMessages((current) =>
                current.map((message) =>
                  message.id === streamingId ? { ...payload.message } : message,
                ),
              );
            },
          },
          controller.signal,
        );
        return true;
      } catch (err) {
        const abortError =
          (err instanceof DOMException && err.name === "AbortError") ||
          (err instanceof Error && err.name === "AbortError");
        if (abortError) {
          setError("Generation stopped.");
        } else {
          setError(errorMessage(err, "The assistant could not complete the response."));
        }
        setMessages((current) => {
          const withoutStreaming = current.filter(
            (message) =>
              message.id !== streamingId || Boolean(message.content && !message.pending),
          );
          if (!started) {
            return withoutStreaming.filter((message) => message.id !== tempUserId);
          }
          return withoutStreaming;
        });
        return !started ? false : true;
      } finally {
        abortRef.current = null;
        setIsGenerating(false);
        setActivities((current) =>
          current.some((item) => item.status === "running")
            ? current.map((item) =>
                item.status === "running"
                  ? {
                      ...item,
                      status: "cancelled",
                      error: item.error ?? "Tool execution did not complete.",
                      completedAt: new Date().toISOString(),
                    }
                  : item,
              )
            : current,
        );
        void refreshConversations().catch(() => undefined);
      }
    },
    [activeConversationId, isGenerating, refreshConversations],
  );

  const dismissError = useCallback(() => setError(null), []);

  return {
    provider,
    healthLoading,
    conversations,
    activeConversationId,
    messages,
    activities,
    loadingConversation,
    isGenerating,
    error,
    refreshHealth,
    selectConversation,
    newConversation,
    clearConversation,
    sendMessage,
    stopGenerating,
    dismissError,
  };
}
