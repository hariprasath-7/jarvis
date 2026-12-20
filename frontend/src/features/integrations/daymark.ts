import { attachCsrf, notifyUnauthorized } from "../auth/session";

export interface DaymarkPrerequisite {
  key: string;
  label: string;
  satisfied: boolean;
}

export type DaymarkConnectionState =
  | "not_configured"
  | "configured"
  | "connected"
  | "invalid_credentials"
  | "insufficient_scope"
  | "account_disabled"
  | "unavailable"
  | "error";

export interface DaymarkIntegrationStatus {
  provider: "daymark";
  display_name: string;
  status: DaymarkConnectionState;
  read_only: boolean;
  connected: boolean;
  credential_configured: boolean;
  contract_verified: boolean;
  credential_storage_ready: boolean;
  supported_capabilities: string[];
  missing_prerequisites: DaymarkPrerequisite[];
  last_validated_at: string | null;
  last_validation_attempt_at: string | null;
  last_error_category: string | null;
  retry_after_seconds: number | null;
  message: string;
}

export interface DaymarkTask {
  id: string;
  title: string;
  description: string | null;
  status: "todo" | "in_progress" | "done";
  priority: "low" | "medium" | "high";
  due_date: string | null;
  due_time: string | null;
  project_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface DaymarkProjectMilestone {
  id: string;
  project_id: string;
  title: string;
  is_completed: boolean;
  position: number;
  created_at: string;
  updated_at: string;
}

export interface DaymarkProject {
  id: string;
  title: string;
  description: string | null;
  status: "planning" | "active" | "shipped";
  repo_url: string | null;
  tech_stack: string[];
  deadline: string | null;
  milestones: DaymarkProjectMilestone[];
  created_at: string;
  updated_at: string;
  milestones_total: number;
  milestones_completed: number;
  progress_percent: number;
}

export interface DaymarkPaginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface DaymarkMilestoneList {
  project_id: string;
  items: DaymarkProjectMilestone[];
  total: number;
}

export interface DaymarkTaskListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: DaymarkTask["status"];
  priority?: DaymarkTask["priority"];
  project_id?: string;
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

export interface DaymarkProjectListParams {
  page?: number;
  page_size?: number;
  search?: string;
  status?: DaymarkProject["status"];
  sort_by?: string;
  sort_order?: "asc" | "desc";
}

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api/v1").replace(/\/+$/, "");

export class DaymarkApiError extends Error {
  code: string;
  status: number;
  retryAfterSeconds: number | null;

  constructor(
    code: string,
    status = 0,
    message = "The DAYMARK request failed.",
    retryAfterSeconds: number | null = null,
  ) {
    super(message);
    this.name = "DaymarkApiError";
    this.code = code;
    this.status = status;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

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

function retryAfterFromPayload(payload: unknown): number | null {
  if (
    payload &&
    typeof payload === "object" &&
    "error" in payload &&
    payload.error &&
    typeof payload.error === "object"
  ) {
    const details = (payload.error as { details?: unknown }).details;
    if (details && typeof details === "object") {
      const value = (details as { retry_after_seconds?: unknown }).retry_after_seconds;
      if (typeof value === "number" && Number.isFinite(value) && value > 0) {
        return value;
      }
    }
  }
  return null;
}

function buildQuery(params: Record<string, string | number | undefined | null>): string {
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") {
      continue;
    }
    query.set(key, String(value));
  }
  const serialized = query.toString();
  return serialized ? `?${serialized}` : "";
}

async function requestDaymark<T>(path: string, init?: RequestInit): Promise<T> {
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
    throw new DaymarkApiError(
      "network_error",
      0,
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
    const code =
      errorCodeFromPayload(payload) ??
      (response.status >= 500 ? "backend_error" : "request_error");
    throw new DaymarkApiError(
      code,
      response.status,
      "The DAYMARK request failed.",
      retryAfterFromPayload(payload),
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export function getDaymarkStatus(signal?: AbortSignal): Promise<DaymarkIntegrationStatus> {
  return requestDaymark<DaymarkIntegrationStatus>("/integrations/daymark/status", {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
}

export function configureDaymarkCredential(
  credential: string,
): Promise<DaymarkIntegrationStatus> {
  return requestDaymark<DaymarkIntegrationStatus>("/integrations/daymark/credentials", {
    method: "PUT",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ credential }),
  });
}

export function validateDaymarkConnection(): Promise<DaymarkIntegrationStatus> {
  return requestDaymark<DaymarkIntegrationStatus>("/integrations/daymark/validate", {
    method: "POST",
    headers: { Accept: "application/json" },
  });
}

export function disconnectDaymark(): Promise<void> {
  return requestDaymark<void>("/integrations/daymark/credentials", {
    method: "DELETE",
    headers: { Accept: "application/json" },
  });
}

export function listDaymarkTasks(
  params: DaymarkTaskListParams = {},
  signal?: AbortSignal,
): Promise<DaymarkPaginated<DaymarkTask>> {
  const query = buildQuery({ ...params });
  return requestDaymark<DaymarkPaginated<DaymarkTask>>(
    `/integrations/daymark/tasks${query}`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    },
  );
}

export function getDaymarkTask(
  taskId: string,
  signal?: AbortSignal,
): Promise<DaymarkTask> {
  return requestDaymark<DaymarkTask>(
    `/integrations/daymark/tasks/${encodeURIComponent(taskId)}`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    },
  );
}

export function listDaymarkProjects(
  params: DaymarkProjectListParams = {},
  signal?: AbortSignal,
): Promise<DaymarkPaginated<DaymarkProject>> {
  const query = buildQuery({ ...params });
  return requestDaymark<DaymarkPaginated<DaymarkProject>>(
    `/integrations/daymark/projects${query}`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    },
  );
}

export function getDaymarkProject(
  projectId: string,
  signal?: AbortSignal,
): Promise<DaymarkProject> {
  return requestDaymark<DaymarkProject>(
    `/integrations/daymark/projects/${encodeURIComponent(projectId)}`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    },
  );
}

export function listDaymarkProjectMilestones(
  projectId: string,
  signal?: AbortSignal,
): Promise<DaymarkMilestoneList> {
  return requestDaymark<DaymarkMilestoneList>(
    `/integrations/daymark/projects/${encodeURIComponent(projectId)}/milestones`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    },
  );
}

export function getDaymarkProjectMilestone(
  projectId: string,
  milestoneId: string,
  signal?: AbortSignal,
): Promise<DaymarkProjectMilestone> {
  return requestDaymark<DaymarkProjectMilestone>(
    `/integrations/daymark/projects/${encodeURIComponent(
      projectId,
    )}/milestones/${encodeURIComponent(milestoneId)}`,
    {
      method: "GET",
      headers: { Accept: "application/json" },
      signal,
    },
  );
}
