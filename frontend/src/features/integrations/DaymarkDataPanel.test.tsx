import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DaymarkDataPanel } from "./DaymarkDataPanel";
import type {
  DaymarkMilestoneList,
  DaymarkPaginated,
  DaymarkProject,
  DaymarkProjectMilestone,
  DaymarkTask,
} from "./daymark";

const TASK_1_ID = "11111111-1111-4111-8111-111111111111";
const TASK_2_ID = "11111111-1111-4111-8111-222222222222";
const PROJECT_1_ID = "22222222-2222-4222-8222-222222222222";
const PROJECT_2_ID = "22222222-2222-4222-8222-333333333333";
const MILESTONE_1_ID = "33333333-3333-4333-8333-333333333333";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function makeTask(id: string, title: string, overrides: Partial<DaymarkTask> = {}): DaymarkTask {
  return {
    id,
    title,
    description: `${title} description`,
    status: "todo",
    priority: "high",
    due_date: "2026-12-31",
    due_time: "09:30:00",
    project_id: PROJECT_1_ID,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-02T11:00:00Z",
    ...overrides,
  };
}

function makeMilestone(
  id: string,
  title: string,
  overrides: Partial<DaymarkProjectMilestone> = {},
): DaymarkProjectMilestone {
  return {
    id,
    project_id: PROJECT_1_ID,
    title,
    is_completed: false,
    position: 0,
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-02T11:00:00Z",
    ...overrides,
  };
}

function makeProject(
  id: string,
  title: string,
  overrides: Partial<DaymarkProject> = {},
): DaymarkProject {
  return {
    id,
    title,
    description: `${title} description`,
    status: "active",
    repo_url: "https://example.test/daymark",
    tech_stack: ["python", "react"],
    deadline: "2027-01-15",
    milestones: [makeMilestone(MILESTONE_1_ID, "Beta")],
    created_at: "2026-12-01T10:00:00Z",
    updated_at: "2026-12-02T11:00:00Z",
    milestones_total: 1,
    milestones_completed: 0,
    progress_percent: 0,
    ...overrides,
  };
}

function taskPage(
  items: DaymarkTask[],
  { page = 1, pageSize = 10, total = items.length } = {},
): DaymarkPaginated<DaymarkTask> {
  return { items, total, page, page_size: pageSize };
}

function projectPage(
  items: DaymarkProject[],
  { page = 1, pageSize = 10, total = items.length } = {},
): DaymarkPaginated<DaymarkProject> {
  return { items, total, page, page_size: pageSize };
}

function milestoneList(items: DaymarkProjectMilestone[]): DaymarkMilestoneList {
  return { project_id: PROJECT_1_ID, items, total: items.length };
}

interface FetchCall {
  url: string;
  method: string;
  credentials: RequestCredentials | undefined;
}

function installFetch(
  handler: (url: string, init?: RequestInit) => Response | Promise<Response>,
) {
  const calls: FetchCall[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    calls.push({
      url,
      method: (init?.method ?? "GET").toUpperCase(),
      credentials: init?.credentials,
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

describe("DaymarkDataPanel", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("loads tasks with a loading announcement and paginates forward and back", async () => {
    const firstPage = deferred<Response>();
    let firstPageRequests = 0;
    const { calls } = installFetch((url) => {
      if (url.includes("/integrations/daymark/tasks?page=1&page_size=10")) {
        firstPageRequests += 1;
        if (firstPageRequests === 1) {
          return firstPage.promise;
        }
        return jsonResponse(
          taskPage(
            [makeTask(TASK_1_ID, "First page task"), makeTask(TASK_2_ID, "Another task")],
            { page: 1, total: 12 },
          ),
        );
      }
      if (url.includes("/integrations/daymark/tasks?page=2&page_size=10")) {
        return jsonResponse(
          taskPage([makeTask(TASK_2_ID, "Second page task")], {
            page: 2,
            total: 12,
          }),
        );
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const storageSpy = vi.spyOn(Storage.prototype, "setItem");
    const user = userEvent.setup();
    render(<DaymarkDataPanel onClose={() => {}} />);

    expect(await screen.findByRole("status")).toHaveTextContent("Loading DAYMARK tasks…");
    firstPage.resolve(
      jsonResponse(
        taskPage(
          [makeTask(TASK_1_ID, "First page task"), makeTask(TASK_2_ID, "Another task")],
          { page: 1, total: 12 },
        ),
      ),
    );

    expect(await screen.findByText("First page task")).toBeInTheDocument();
    expect(screen.getByText(/12 tasks · page 1 of 2/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous tasks" })).toBeDisabled();
    const next = screen.getByRole("button", { name: "Next tasks" });
    expect(next).toBeEnabled();
    expect(calls[0].url).toBe(
      "/api/v1/integrations/daymark/tasks?page=1&page_size=10",
    );
    expect(calls[0].method).toBe("GET");
    expect(calls[0].credentials).toBe("include");

    await user.click(next);
    expect(await screen.findByText("Second page task")).toBeInTheDocument();
    expect(screen.getByText(/12 tasks · page 2 of 2/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Next tasks" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Previous tasks" })).toBeEnabled();

    await user.click(screen.getByRole("button", { name: "Previous tasks" }));
    expect(await screen.findByText("First page task")).toBeInTheDocument();
    expect(
      calls.filter((call) => call.url.includes("/tasks?page=1&page_size=10")),
    ).toHaveLength(2);
    expect(calls.every((call) => call.method === "GET")).toBe(true);
    expect(storageSpy).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
  });

  it("shows an empty task state without fabricating records", async () => {
    installFetch(() => jsonResponse(taskPage([])));
    render(<DaymarkDataPanel onClose={() => {}} />);
    expect(await screen.findByText("No DAYMARK tasks found.")).toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "DAYMARK tasks" })).not.toBeInTheDocument();
  });

  it("shows task errors, retries, and maps expired credentials safely", async () => {
    let calls = 0;
    installFetch(() => {
      calls += 1;
      if (calls === 1) {
        return jsonResponse(
          {
            error: {
              code: "daymark_credential_rejected",
              message: "RAW INTERNAL DETAIL",
              details: {},
            },
          },
          403,
        );
      }
      if (calls === 2) {
        return jsonResponse(
          {
            error: {
              code: "daymark_rate_limited",
              message: "RAW RATE LIMIT",
              details: { retry_after_seconds: 12 },
            },
          },
          429,
        );
      }
      return jsonResponse(taskPage([makeTask(TASK_1_ID, "Recovered task")]));
    });
    const user = userEvent.setup();
    render(<DaymarkDataPanel onClose={() => {}} />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      /DAYMARK rejected the stored credential/,
    );
    expect(screen.queryByText(/RAW INTERNAL DETAIL/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /rate limiting requests\. Try again in 12 seconds/,
    );
    await user.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("Recovered task")).toBeInTheDocument();
  });

  it("shows a clear disconnected state for integration_not_configured", async () => {
    installFetch(() =>
      jsonResponse(
        {
          error: {
            code: "integration_not_configured",
            message: "Not configured.",
            details: {},
          },
        },
        409,
      ),
    );
    render(<DaymarkDataPanel onClose={() => {}} />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /DAYMARK is not connected\. Close this panel and add a read-only credential/,
    );
    expect(screen.queryByText("No DAYMARK tasks found.")).not.toBeInTheDocument();
  });

  it("expands task detail using the detail endpoint with accessible state", async () => {
    const detail = deferred<Response>();
    const { calls } = installFetch((url) => {
      if (url.includes(`/integrations/daymark/tasks/${TASK_1_ID}`)) {
        return detail.promise;
      }
      return jsonResponse(taskPage([makeTask(TASK_1_ID, "Task with detail")]));
    });
    const user = userEvent.setup();
    render(<DaymarkDataPanel onClose={() => {}} />);

    const toggle = await screen.findByRole("button", { name: /Task with detail/ });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(await screen.findByText("Loading task details…")).toBeInTheDocument();
    detail.resolve(
      jsonResponse(
        makeTask(TASK_1_ID, "Task with detail", {
          description: "Expanded details from detail endpoint",
          due_date: null,
          due_time: null,
          project_id: null,
        }),
      ),
    );
    expect(
      await screen.findByText("Expanded details from detail endpoint"),
    ).toBeInTheDocument();
    expect(await screen.findAllByText("None")).not.toHaveLength(0);
    expect(
      calls.some((call) => call.url.endsWith(`/tasks/${TASK_1_ID}`)),
    ).toBe(true);
  });

  it("loads projects, project detail, milestones, and milestone detail", async () => {
    const projectCalls: string[] = [];
    const projectsLoading = deferred<Response>();
    installFetch((url) => {
      projectCalls.push(url);
      if (url.includes("/tasks")) {
        return jsonResponse(taskPage([]));
      }
      if (url.includes("/projects?page=1&page_size=10")) {
        return projectsLoading.promise;
      }
      if (url.endsWith(`/projects/${PROJECT_1_ID}`)) {
        return jsonResponse(makeProject(PROJECT_1_ID, "Alpha project detail"));
      }
      if (url.endsWith(`/projects/${PROJECT_1_ID}/milestones`)) {
        return jsonResponse(milestoneList([makeMilestone(MILESTONE_1_ID, "Beta milestone")]));
      }
      if (url.endsWith(`/projects/${PROJECT_1_ID}/milestones/${MILESTONE_1_ID}`)) {
        return jsonResponse(
          makeMilestone(MILESTONE_1_ID, "Beta milestone", {
            is_completed: true,
            position: 3,
          }),
        );
      }
      return jsonResponse({ error: { code: "not_found", message: "Not found." } }, 404);
    });
    const user = userEvent.setup();
    render(<DaymarkDataPanel onClose={() => {}} />);
    await screen.findByText("No DAYMARK tasks found.");

    await user.click(screen.getByRole("tab", { name: "Projects" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Loading DAYMARK projects…");
    projectsLoading.resolve(
      jsonResponse(
        projectPage(
          [makeProject(PROJECT_1_ID, "Alpha"), makeProject(PROJECT_2_ID, "Beta")],
          { page: 1, total: 12 },
        ),
      ),
    );
    expect(await screen.findByText("Alpha")).toBeInTheDocument();
    expect(screen.getByText("Beta")).toBeInTheDocument();
    expect(screen.getByText(/12 projects · page 1 of 2/)).toBeInTheDocument();
    expect(projectCalls).toContain(
      "/api/v1/integrations/daymark/projects?page=1&page_size=10",
    );

    await user.click(screen.getByRole("button", { name: /Alpha/ }));
    expect(await screen.findByText("Alpha project detail")).toBeInTheDocument();
    expect(screen.getByText("Alpha project detail description")).toBeInTheDocument();
    expect(screen.getByText("https://example.test/daymark")).toBeInTheDocument();
    expect(screen.getByText("python, react")).toBeInTheDocument();
    expect(screen.getAllByText("Beta milestone").length).toBeGreaterThan(0);
    expect(
      projectCalls.some((url) => url.endsWith(`/projects/${PROJECT_1_ID}`)),
    ).toBe(true);
    expect(
      projectCalls.some((url) => url.endsWith(`/projects/${PROJECT_1_ID}/milestones`)),
    ).toBe(true);

    const milestoneToggle = screen.getByRole("button", { name: /Beta milestone/ });
    await user.click(milestoneToggle);
    expect(
      await screen.findByText("Completed"),
    ).toBeInTheDocument();
    expect(screen.getByText("Position")).toBeInTheDocument();
    expect(
      projectCalls.some((url) =>
        url.endsWith(`/projects/${PROJECT_1_ID}/milestones/${MILESTONE_1_ID}`),
      ),
    ).toBe(true);
  });

  it("paginates projects and shows empty and error states", async () => {
    let pageTwo = false;
    let fail = false;
    installFetch((url) => {
      if (url.includes("/tasks")) {
        return jsonResponse(taskPage([]));
      }
      if (fail) {
        return jsonResponse(
          { error: { code: "daymark_unavailable", message: "down", details: {} } },
          503,
        );
      }
      if (url.includes("page=2")) {
        pageTwo = true;
        return jsonResponse(
          projectPage([makeProject(PROJECT_2_ID, "Second page project")], {
            page: 2,
            total: 12,
          }),
        );
      }
      return jsonResponse(
        projectPage([makeProject(PROJECT_1_ID, "First page project")], {
          page: 1,
          total: 12,
        }),
      );
    });
    const user = userEvent.setup();
    render(<DaymarkDataPanel onClose={() => {}} />);
    await screen.findByText("No DAYMARK tasks found.");
    await user.click(screen.getByRole("tab", { name: "Projects" }));
    expect(await screen.findByText("First page project")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Next projects" }));
    expect(await screen.findByText("Second page project")).toBeInTheDocument();
    expect(pageTwo).toBe(true);
    expect(screen.getByRole("button", { name: "Next projects" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Previous projects" })).toBeEnabled();

    fail = true;
    await user.click(screen.getByRole("tab", { name: "Tasks" }));
    await user.click(screen.getByRole("tab", { name: "Projects" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/DAYMARK is unavailable/);
  });

  it("shows empty projects state without fabricating records", async () => {
    installFetch((url) => {
      if (url.includes("/projects")) {
        return jsonResponse(projectPage([]));
      }
      return jsonResponse(taskPage([]));
    });
    const user = userEvent.setup();
    render(<DaymarkDataPanel onClose={() => {}} />);
    await screen.findByText("No DAYMARK tasks found.");
    await user.click(screen.getByRole("tab", { name: "Projects" }));
    expect(await screen.findByText("No DAYMARK projects found.")).toBeInTheDocument();
  });

  it("does not persist data or reuse cached data across unmount and remount", async () => {
    let title = "Account A task";
    const storageSpy = vi.spyOn(Storage.prototype, "setItem");
    const { calls } = installFetch(() =>
      jsonResponse(taskPage([makeTask(TASK_1_ID, title)])),
    );
    const user = userEvent.setup();
    const first = render(<DaymarkDataPanel onClose={() => {}} />);
    expect(await screen.findByText("Account A task")).toBeInTheDocument();
    first.unmount();

    title = "Account B task";
    render(<DaymarkDataPanel onClose={() => {}} />);
    expect(await screen.findByText("Account B task")).toBeInTheDocument();
    expect(screen.queryByText("Account A task")).not.toBeInTheDocument();
    expect(calls).toHaveLength(2);
    expect(storageSpy).not.toHaveBeenCalled();
    expect(window.localStorage.length).toBe(0);
    expect(window.sessionStorage.length).toBe(0);
    expect(await screen.findByRole("dialog")).toBeInTheDocument();
    await user.keyboard("{Escape}");
  });

  it("closes via the close control and Escape key", async () => {
    installFetch(() => jsonResponse(taskPage([])));
    const onClose = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(<DaymarkDataPanel onClose={onClose} />);
    await screen.findByText("No DAYMARK tasks found.");
    await user.click(screen.getByRole("button", { name: "Close DAYMARK data" }));
    expect(onClose).toHaveBeenCalledTimes(1);

    rerender(<DaymarkDataPanel onClose={onClose} />);
    await user.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalledTimes(2);
    expect(screen.getByRole("dialog")).toHaveAttribute("aria-modal", "true");
  });
});
