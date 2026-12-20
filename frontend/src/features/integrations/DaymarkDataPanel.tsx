import { useEffect, useState } from "react";

import {
  DaymarkApiError,
  getDaymarkProject,
  getDaymarkProjectMilestone,
  getDaymarkTask,
  listDaymarkProjectMilestones,
  listDaymarkProjects,
  listDaymarkTasks,
  type DaymarkMilestoneList,
  type DaymarkPaginated,
  type DaymarkProject,
  type DaymarkProjectMilestone,
  type DaymarkTask,
} from "./daymark";

const PAGE_SIZE = 10;

const TASK_STATUS_LABELS: Record<DaymarkTask["status"], string> = {
  todo: "To do",
  in_progress: "In progress",
  done: "Done",
};

const PRIORITY_LABELS: Record<DaymarkTask["priority"], string> = {
  low: "Low",
  medium: "Medium",
  high: "High",
};

const PROJECT_STATUS_LABELS: Record<DaymarkProject["status"], string> = {
  planning: "Planning",
  active: "Active",
  shipped: "Shipped",
};

function formatTimestamp(value: string | null): string | null {
  if (!value) {
    return null;
  }
  const hasZone = /(?:z|[+-]\d{2}:\d{2})$/i.test(value);
  const parsed = new Date(hasZone ? value : `${value}Z`);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed.toLocaleString();
}

function formatDate(value: string | null): string | null {
  if (!value) {
    return null;
  }
  const parsed = new Date(value.length === 10 ? `${value}T00:00:00Z` : value);
  if (Number.isNaN(parsed.getTime())) {
    return value;
  }
  return parsed.toLocaleDateString();
}

function dataErrorMessage(error: unknown): string {
  if (error instanceof DaymarkApiError) {
    switch (error.code) {
      case "integration_not_configured":
        return "DAYMARK is not connected. Close this panel and add a read-only credential in the DAYMARK card.";
      case "daymark_credential_rejected":
        return "DAYMARK rejected the stored credential (invalid, expired, or revoked). Close this panel and replace it in the DAYMARK card.";
      case "daymark_insufficient_scope":
        return "This credential is missing the daymark:read scope required for read-only access.";
      case "daymark_account_disabled":
        return "The DAYMARK account associated with this credential is disabled.";
      case "daymark_rate_limited":
        return error.retryAfterSeconds
          ? `DAYMARK is rate limiting requests. Try again in ${error.retryAfterSeconds} seconds.`
          : "DAYMARK is rate limiting requests. Try again later.";
      case "daymark_unavailable":
        return "DAYMARK is unavailable right now. JARVIS did not retry automatically; try again later.";
      case "daymark_invalid_response":
      case "daymark_unexpected_response":
        return "DAYMARK returned an unexpected response. Check the DAYMARK API URL configuration.";
      case "daymark_not_found":
        return "The DAYMARK record was not found or is not accessible.";
      case "integration_configuration_error":
        return "JARVIS DAYMARK credential encryption is not configured. Ask the operator to set JARVIS_DAYMARK_CREDENTIAL_ENCRYPTION_KEY.";
      case "network_error":
        return "Could not reach the JARVIS backend. Ensure the backend is running, then try again.";
      default:
        return "The DAYMARK request failed. Check the JARVIS backend and try again.";
    }
  }
  return "The DAYMARK request failed. Check the JARVIS backend and try again.";
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

interface DaymarkDataPanelProps {
  onClose: () => void;
}

export function DaymarkDataPanel({ onClose }: DaymarkDataPanelProps) {
  const [tab, setTab] = useState<"tasks" | "projects">("tasks");

  const [taskPage, setTaskPage] = useState(1);
  const [taskData, setTaskData] = useState<DaymarkPaginated<DaymarkTask> | null>(null);
  const [taskLoading, setTaskLoading] = useState(true);
  const [taskError, setTaskError] = useState<string | null>(null);
  const [taskReload, setTaskReload] = useState(0);
  const [expandedTaskId, setExpandedTaskId] = useState<string | null>(null);
  const [taskDetails, setTaskDetails] = useState<Record<string, DaymarkTask>>({});
  const [taskDetailLoadingId, setTaskDetailLoadingId] = useState<string | null>(null);
  const [taskDetailError, setTaskDetailError] = useState<string | null>(null);

  const [projectPage, setProjectPage] = useState(1);
  const [projectData, setProjectData] =
    useState<DaymarkPaginated<DaymarkProject> | null>(null);
  const [projectLoading, setProjectLoading] = useState(true);
  const [projectError, setProjectError] = useState<string | null>(null);
  const [projectReload, setProjectReload] = useState(0);
  const [selectedProjectId, setSelectedProjectId] = useState<string | null>(null);
  const [projectDetail, setProjectDetail] = useState<DaymarkProject | null>(null);
  const [milestoneList, setMilestoneList] = useState<DaymarkMilestoneList | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailReload, setDetailReload] = useState(0);
  const [expandedMilestoneId, setExpandedMilestoneId] = useState<string | null>(null);
  const [milestoneDetails, setMilestoneDetails] = useState<
    Record<string, DaymarkProjectMilestone>
  >({});
  const [milestoneDetailLoadingId, setMilestoneDetailLoadingId] = useState<string | null>(
    null,
  );
  const [milestoneDetailError, setMilestoneDetailError] = useState<string | null>(null);

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  useEffect(() => {
    if (tab !== "tasks") {
      return;
    }
    const controller = new AbortController();
    listDaymarkTasks({ page: taskPage, page_size: PAGE_SIZE }, controller.signal)
      .then((next) => {
        setTaskData(next);
        setTaskLoading(false);
      })
      .catch((error: unknown) => {
        if (isAbortError(error)) {
          return;
        }
        setTaskError(dataErrorMessage(error));
        setTaskLoading(false);
      });
    return () => controller.abort();
  }, [tab, taskPage, taskReload]);

  useEffect(() => {
    if (tab !== "projects") {
      return;
    }
    const controller = new AbortController();
    listDaymarkProjects({ page: projectPage, page_size: PAGE_SIZE }, controller.signal)
      .then((next) => {
        setProjectData(next);
        setProjectLoading(false);
      })
      .catch((error: unknown) => {
        if (isAbortError(error)) {
          return;
        }
        setProjectError(dataErrorMessage(error));
        setProjectLoading(false);
      });
    return () => controller.abort();
  }, [tab, projectPage, projectReload]);

  useEffect(() => {
    if (!selectedProjectId || tab !== "projects") {
      return;
    }
    const controller = new AbortController();
    Promise.all([
      getDaymarkProject(selectedProjectId, controller.signal),
      listDaymarkProjectMilestones(selectedProjectId, controller.signal),
    ])
      .then(([project, milestones]) => {
        setProjectDetail(project);
        setMilestoneList(milestones);
        setDetailLoading(false);
      })
      .catch((error: unknown) => {
        if (isAbortError(error)) {
          return;
        }
        setDetailError(dataErrorMessage(error));
        setDetailLoading(false);
      });
    return () => controller.abort();
  }, [selectedProjectId, tab, detailReload]);

  function selectTab(nextTab: "tasks" | "projects") {
    if (nextTab === tab) {
      return;
    }
    setTab(nextTab);
    if (nextTab === "tasks") {
      setTaskLoading(true);
      setTaskError(null);
      setTaskData(null);
      setExpandedTaskId(null);
      setTaskDetailError(null);
    } else {
      setProjectLoading(true);
      setProjectError(null);
      setProjectData(null);
      setSelectedProjectId(null);
      setProjectDetail(null);
      setMilestoneList(null);
      setDetailError(null);
      setExpandedMilestoneId(null);
      setMilestoneDetailError(null);
    }
  }

  function changeTaskPage(nextPage: number) {
    setTaskPage(nextPage);
    setTaskLoading(true);
    setTaskError(null);
    setTaskData(null);
    setExpandedTaskId(null);
    setTaskDetailError(null);
  }

  function retryTasks() {
    setTaskLoading(true);
    setTaskError(null);
    setTaskData(null);
    setExpandedTaskId(null);
    setTaskDetailError(null);
    setTaskReload((value) => value + 1);
  }

  function changeProjectPage(nextPage: number) {
    setProjectPage(nextPage);
    setProjectLoading(true);
    setProjectError(null);
    setProjectData(null);
    setSelectedProjectId(null);
    setProjectDetail(null);
    setMilestoneList(null);
    setDetailError(null);
  }

  function retryProjects() {
    setProjectLoading(true);
    setProjectError(null);
    setProjectData(null);
    setSelectedProjectId(null);
    setProjectDetail(null);
    setMilestoneList(null);
    setDetailError(null);
    setProjectReload((value) => value + 1);
  }

  function selectProject(projectId: string) {
    setSelectedProjectId(projectId);
    setDetailLoading(true);
    setDetailError(null);
    setProjectDetail(null);
    setMilestoneList(null);
    setExpandedMilestoneId(null);
    setMilestoneDetailError(null);
  }

  function retryProjectDetail() {
    setDetailLoading(true);
    setDetailError(null);
    setProjectDetail(null);
    setMilestoneList(null);
    setExpandedMilestoneId(null);
    setMilestoneDetailError(null);
    setDetailReload((value) => value + 1);
  }

  async function toggleTask(taskId: string) {
    if (expandedTaskId === taskId) {
      setExpandedTaskId(null);
      setTaskDetailError(null);
      return;
    }
    setExpandedTaskId(taskId);
    setTaskDetailError(null);
    if (taskDetails[taskId]) {
      return;
    }
    setTaskDetailLoadingId(taskId);
    try {
      const detail = await getDaymarkTask(taskId);
      setTaskDetails((current) => ({ ...current, [taskId]: detail }));
    } catch (error) {
      setTaskDetailError(dataErrorMessage(error));
    } finally {
      setTaskDetailLoadingId(null);
    }
  }

  async function toggleMilestone(milestoneId: string) {
    if (!selectedProjectId) {
      return;
    }
    if (expandedMilestoneId === milestoneId) {
      setExpandedMilestoneId(null);
      setMilestoneDetailError(null);
      return;
    }
    setExpandedMilestoneId(milestoneId);
    setMilestoneDetailError(null);
    if (milestoneDetails[milestoneId]) {
      return;
    }
    setMilestoneDetailLoadingId(milestoneId);
    try {
      const detail = await getDaymarkProjectMilestone(selectedProjectId, milestoneId);
      setMilestoneDetails((current) => ({ ...current, [milestoneId]: detail }));
    } catch (error) {
      setMilestoneDetailError(dataErrorMessage(error));
    } finally {
      setMilestoneDetailLoadingId(null);
    }
  }

  const taskTotalPages = taskData
    ? Math.max(1, Math.ceil(taskData.total / taskData.page_size))
    : 1;
  const projectTotalPages = projectData
    ? Math.max(1, Math.ceil(projectData.total / projectData.page_size))
    : 1;
  const milestones = milestoneList?.items ?? [];

  return (
    <div
      className="daymark-panel-backdrop"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <section
        className="daymark-panel"
        role="dialog"
        aria-modal="true"
        aria-labelledby="daymark-data-title"
      >
        <header className="daymark-panel-head">
          <div>
            <p className="eyebrow">Read-only integration</p>
            <h2 id="daymark-data-title" className="daymark-panel-title">
              DAYMARK data
            </h2>
          </div>
          <button
            type="button"
            className="daymark-panel-close"
            onClick={onClose}
            aria-label="Close DAYMARK data"
            autoFocus
          >
            ×
          </button>
        </header>

        <div className="daymark-tabs" role="tablist" aria-label="DAYMARK data views">
          <button
            type="button"
            role="tab"
            id="daymark-tab-tasks"
            aria-selected={tab === "tasks"}
            aria-controls="daymark-panel-tasks"
            className={`daymark-tab${tab === "tasks" ? " is-active" : ""}`}
            onClick={() => selectTab("tasks")}
          >
            Tasks
          </button>
          <button
            type="button"
            role="tab"
            id="daymark-tab-projects"
            aria-selected={tab === "projects"}
            aria-controls="daymark-panel-projects"
            className={`daymark-tab${tab === "projects" ? " is-active" : ""}`}
            onClick={() => selectTab("projects")}
          >
            Projects
          </button>
        </div>

        {tab === "tasks" ? (
          <section
            id="daymark-panel-tasks"
            role="tabpanel"
            aria-labelledby="daymark-tab-tasks"
            className="daymark-panel-body"
          >
            {taskLoading ? (
              <p className="daymark-state" role="status" aria-live="polite">
                Loading DAYMARK tasks…
              </p>
            ) : taskError ? (
              <div className="daymark-error" role="alert">
                <p>{taskError}</p>
                <button
                  type="button"
                  className="integration-button"
                  onClick={retryTasks}
                >
                  Retry
                </button>
              </div>
            ) : taskData && taskData.items.length === 0 ? (
              <p className="daymark-state" role="status">
                No DAYMARK tasks found.
              </p>
            ) : taskData ? (
              <>
                <p className="daymark-meta" role="status">
                  {taskData.total} task{taskData.total === 1 ? "" : "s"} · page{" "}
                  {taskData.page} of {taskTotalPages}
                </p>
                <ul className="daymark-list" aria-label="DAYMARK tasks">
                  {taskData.items.map((task) => {
                    const expanded = expandedTaskId === task.id;
                    const detail = taskDetails[task.id] ?? task;
                    const detailOpen = expanded;
                    return (
                      <li key={task.id} className="daymark-item">
                        <button
                          type="button"
                          className="daymark-item-toggle"
                          aria-expanded={expanded}
                          aria-controls={`daymark-task-detail-${task.id}`}
                          onClick={() => void toggleTask(task.id)}
                        >
                          <span className="daymark-item-title">{task.title}</span>
                          <span className="daymark-item-meta">
                            {TASK_STATUS_LABELS[task.status]} ·{" "}
                            {PRIORITY_LABELS[task.priority]}
                            {task.due_date
                              ? ` · Due ${formatDate(task.due_date)}`
                              : ""}
                          </span>
                        </button>
                        {detailOpen ? (
                          <div
                            id={`daymark-task-detail-${task.id}`}
                            className="daymark-item-detail"
                          >
                            {taskDetailLoadingId === task.id ? (
                              <p className="daymark-state" role="status">
                                Loading task details…
                              </p>
                            ) : taskDetailError ? (
                              <p className="daymark-error" role="alert">
                                {taskDetailError}
                              </p>
                            ) : (
                              <dl className="daymark-facts">
                                <div>
                                  <dt>Description</dt>
                                  <dd>{detail.description || "No description"}</dd>
                                </div>
                                <div>
                                  <dt>Status</dt>
                                  <dd>{TASK_STATUS_LABELS[detail.status]}</dd>
                                </div>
                                <div>
                                  <dt>Priority</dt>
                                  <dd>{PRIORITY_LABELS[detail.priority]}</dd>
                                </div>
                                <div>
                                  <dt>Due</dt>
                                  <dd>
                                    {detail.due_date
                                      ? `${formatDate(detail.due_date)}${
                                          detail.due_time ? ` ${detail.due_time}` : ""
                                        }`
                                      : "None"}
                                  </dd>
                                </div>
                                <div>
                                  <dt>Project</dt>
                                  <dd>{detail.project_id ?? "None"}</dd>
                                </div>
                                <div>
                                  <dt>Updated</dt>
                                  <dd>{formatTimestamp(detail.updated_at) ?? detail.updated_at}</dd>
                                </div>
                              </dl>
                            )}
                          </div>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>
                <div className="daymark-pagination">
                  <button
                    type="button"
                    className="integration-button"
                    onClick={() => changeTaskPage(Math.max(1, taskData.page - 1))}
                    disabled={taskData.page <= 1}
                  >
                    Previous tasks
                  </button>
                  <button
                    type="button"
                    className="integration-button"
                    onClick={() => changeTaskPage(taskData.page + 1)}
                    disabled={taskData.page >= taskTotalPages}
                  >
                    Next tasks
                  </button>
                </div>
              </>
            ) : null}
          </section>
        ) : (
          <section
            id="daymark-panel-projects"
            role="tabpanel"
            aria-labelledby="daymark-tab-projects"
            className="daymark-panel-body"
          >
            {projectLoading ? (
              <p className="daymark-state" role="status" aria-live="polite">
                Loading DAYMARK projects…
              </p>
            ) : projectError ? (
              <div className="daymark-error" role="alert">
                <p>{projectError}</p>
                <button
                  type="button"
                  className="integration-button"
                  onClick={retryProjects}
                >
                  Retry
                </button>
              </div>
            ) : projectData && projectData.items.length === 0 ? (
              <p className="daymark-state" role="status">
                No DAYMARK projects found.
              </p>
            ) : projectData ? (
              <>
                <p className="daymark-meta" role="status">
                  {projectData.total} project{projectData.total === 1 ? "" : "s"} · page{" "}
                  {projectData.page} of {projectTotalPages}
                </p>
                <ul className="daymark-list" aria-label="DAYMARK projects">
                  {projectData.items.map((project) => {
                    const selected = selectedProjectId === project.id;
                    return (
                      <li key={project.id} className="daymark-item">
                        <button
                          type="button"
                          className={`daymark-item-toggle${selected ? " is-selected" : ""}`}
                          aria-pressed={selected}
                          onClick={() => selectProject(project.id)}
                        >
                          <span className="daymark-item-title">{project.title}</span>
                          <span className="daymark-item-meta">
                            {PROJECT_STATUS_LABELS[project.status]} ·{" "}
                            {project.milestones_completed}/{project.milestones_total}{" "}
                            milestones · {project.progress_percent}%
                            {project.deadline
                              ? ` · Deadline ${formatDate(project.deadline)}`
                              : ""}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
                <div className="daymark-pagination">
                  <button
                    type="button"
                    className="integration-button"
                    onClick={() => changeProjectPage(Math.max(1, projectData.page - 1))}
                    disabled={projectData.page <= 1}
                  >
                    Previous projects
                  </button>
                  <button
                    type="button"
                    className="integration-button"
                    onClick={() => changeProjectPage(projectData.page + 1)}
                    disabled={projectData.page >= projectTotalPages}
                  >
                    Next projects
                  </button>
                </div>
              </>
            ) : null}

            {selectedProjectId ? (
              <section className="daymark-detail" aria-label="Selected DAYMARK project">
                {detailLoading ? (
                  <p className="daymark-state" role="status" aria-live="polite">
                    Loading project details…
                  </p>
                ) : detailError ? (
                  <div className="daymark-error" role="alert">
                    <p>{detailError}</p>
                    <button
                      type="button"
                      className="integration-button"
                      onClick={retryProjectDetail}
                    >
                      Retry
                    </button>
                  </div>
                ) : projectDetail ? (
                  <>
                    <h3 className="daymark-detail-title">{projectDetail.title}</h3>
                    <dl className="daymark-facts">
                      <div>
                        <dt>Status</dt>
                        <dd>{PROJECT_STATUS_LABELS[projectDetail.status]}</dd>
                      </div>
                      <div>
                        <dt>Description</dt>
                        <dd>{projectDetail.description || "No description"}</dd>
                      </div>
                      <div>
                        <dt>Progress</dt>
                        <dd>
                          {projectDetail.milestones_completed}/{projectDetail.milestones_total}{" "}
                          milestones · {projectDetail.progress_percent}%
                        </dd>
                      </div>
                      <div>
                        <dt>Deadline</dt>
                        <dd>
                          {projectDetail.deadline
                            ? formatDate(projectDetail.deadline)
                            : "None"}
                        </dd>
                      </div>
                      <div>
                        <dt>Repository</dt>
                        <dd>{projectDetail.repo_url ?? "None"}</dd>
                      </div>
                      <div>
                        <dt>Tech stack</dt>
                        <dd>
                          {projectDetail.tech_stack.length > 0
                            ? projectDetail.tech_stack.join(", ")
                            : "None"}
                        </dd>
                      </div>
                    </dl>

                    <h4 className="daymark-subtitle">Milestones</h4>
                    {milestones.length === 0 ? (
                      <p className="daymark-state" role="status">
                        No milestones for this project.
                      </p>
                    ) : (
                      <ul className="daymark-list" aria-label="Project milestones">
                        {milestones.map((milestone) => {
                          const expanded = expandedMilestoneId === milestone.id;
                          const detail = milestoneDetails[milestone.id] ?? milestone;
                          const detailOpen = expanded;
                          return (
                            <li key={milestone.id} className="daymark-item">
                              <button
                                type="button"
                                className="daymark-item-toggle"
                                aria-expanded={expanded}
                                aria-controls={`daymark-milestone-detail-${milestone.id}`}
                                onClick={() => void toggleMilestone(milestone.id)}
                              >
                                <span className="daymark-item-title">
                                  {milestone.title}
                                </span>
                                <span className="daymark-item-meta">
                                  {milestone.is_completed ? "Completed" : "Pending"} ·
                                  Position {milestone.position}
                                </span>
                              </button>
                              {detailOpen ? (
                                <div
                                  id={`daymark-milestone-detail-${milestone.id}`}
                                  className="daymark-item-detail"
                                >
                                  {milestoneDetailLoadingId === milestone.id ? (
                                    <p className="daymark-state" role="status">
                                      Loading milestone details…
                                    </p>
                                  ) : milestoneDetailError ? (
                                    <p className="daymark-error" role="alert">
                                      {milestoneDetailError}
                                    </p>
                                  ) : (
                                    <dl className="daymark-facts">
                                      <div>
                                        <dt>Milestone ID</dt>
                                        <dd>{detail.id}</dd>
                                      </div>
                                      <div>
                                        <dt>State</dt>
                                        <dd>
                                          {detail.is_completed ? "Completed" : "Pending"}
                                        </dd>
                                      </div>
                                      <div>
                                        <dt>Position</dt>
                                        <dd>{detail.position}</dd>
                                      </div>
                                      <div>
                                        <dt>Updated</dt>
                                        <dd>
                                          {formatTimestamp(detail.updated_at) ??
                                            detail.updated_at}
                                        </dd>
                                      </div>
                                    </dl>
                                  )}
                                </div>
                              ) : null}
                            </li>
                          );
                        })}
                      </ul>
                    )}
                  </>
                ) : null}
              </section>
            ) : null}
          </section>
        )}
      </section>
    </div>
  );
}
