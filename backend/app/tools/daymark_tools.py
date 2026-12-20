from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ..errors import AppError
from ..integrations.daymark import DaymarkIntegrationService
from .base import Tool, ToolExecutionError, ToolPermission, ToolResult
from .context import get_current_owner_scope

TaskStatus = Literal["todo", "in_progress", "done"]
TaskPriority = Literal["low", "medium", "high"]
TaskSortBy = Literal["created_at", "updated_at", "due_date", "priority", "status", "title"]
ProjectStatus = Literal["planning", "active", "shipped"]
ProjectSortBy = Literal["created_at", "updated_at", "title", "status", "deadline"]
SortOrder = Literal["asc", "desc"]

AGENT_MAX_PAGE_SIZE = 25
_MAX_DESCRIPTION_CHARS = 500


class _DaymarkTool(Tool):
    permission = ToolPermission.READ_ONLY
    requires_approval = False
    timeout_seconds = 15.0

    def __init__(self, service: DaymarkIntegrationService) -> None:
        self._service = service

    def _owner_scope(self) -> str:
        owner_scope = get_current_owner_scope()
        if not owner_scope:
            raise ToolExecutionError(
                "DAYMARK tools require an authenticated owner context."
            )
        return owner_scope

    @staticmethod
    def _safe_error(exc: AppError) -> ToolExecutionError:
        return ToolExecutionError(exc.message)


def _task_summary(task) -> dict:
    description = task.description
    if description is not None and len(description) > _MAX_DESCRIPTION_CHARS:
        description = description[:_MAX_DESCRIPTION_CHARS] + "…"
    return {
        "id": str(task.id),
        "title": task.title,
        "description": description,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "due_time": task.due_time.isoformat() if task.due_time else None,
        "project_id": str(task.project_id) if task.project_id else None,
        "created_at": task.created_at.isoformat(),
        "updated_at": task.updated_at.isoformat(),
    }


def _milestone_summary(milestone) -> dict:
    return {
        "id": str(milestone.id),
        "project_id": str(milestone.project_id),
        "title": milestone.title,
        "is_completed": milestone.is_completed,
        "position": milestone.position,
        "created_at": milestone.created_at.isoformat(),
        "updated_at": milestone.updated_at.isoformat(),
    }


def _project_summary(project, *, include_milestones: bool) -> dict:
    data = {
        "id": str(project.id),
        "title": project.title,
        "description": project.description,
        "status": project.status,
        "repo_url": project.repo_url,
        "tech_stack": list(project.tech_stack),
        "deadline": project.deadline.isoformat() if project.deadline else None,
        "milestones_total": project.milestones_total,
        "milestones_completed": project.milestones_completed,
        "progress_percent": project.progress_percent,
        "created_at": project.created_at.isoformat(),
        "updated_at": project.updated_at.isoformat(),
    }
    if include_milestones:
        data["milestones"] = [_milestone_summary(item) for item in project.milestones]
    return data


class DaymarkListTasksInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=10, ge=1, le=AGENT_MAX_PAGE_SIZE)
    search: str | None = Field(default=None, max_length=200)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    project_id: UUID | None = None
    sort_by: TaskSortBy | None = None
    sort_order: SortOrder | None = None


class DaymarkListTasksTool(_DaymarkTool):
    name = "daymark_list_tasks"
    description = (
        "Read-only: list the authenticated user's DAYMARK tasks with optional filters and "
        "bounded pagination. Never modifies DAYMARK data."
    )
    input_model = DaymarkListTasksInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, DaymarkListTasksInput):
            raise ToolExecutionError("Invalid DAYMARK task arguments.")
        try:
            result = await self._service.list_tasks(
                self._owner_scope(),
                page=arguments.page,
                page_size=arguments.page_size,
                search=arguments.search,
                status=arguments.status,
                priority=arguments.priority,
                project_id=str(arguments.project_id) if arguments.project_id else None,
                sort_by=arguments.sort_by,
                sort_order=arguments.sort_order,
            )
        except AppError as exc:
            raise self._safe_error(exc) from exc
        items = [_task_summary(task) for task in result.items]
        return ToolResult(
            ok=True,
            content=(
                f"Retrieved {len(items)} of {result.total} DAYMARK task(s) "
                f"(page {result.page}, page_size {result.page_size})."
            ),
            data={
                "page": result.page,
                "page_size": result.page_size,
                "total": result.total,
                "items": items,
            },
        )


class DaymarkGetTaskInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: UUID


class DaymarkGetTaskTool(_DaymarkTool):
    name = "daymark_get_task"
    description = (
        "Read-only: retrieve one DAYMARK task by its UUID for the authenticated user. "
        "Never modifies DAYMARK data."
    )
    input_model = DaymarkGetTaskInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, DaymarkGetTaskInput):
            raise ToolExecutionError("Invalid DAYMARK task arguments.")
        try:
            task = await self._service.get_task(self._owner_scope(), str(arguments.task_id))
        except AppError as exc:
            raise self._safe_error(exc) from exc
        data = _task_summary(task)
        return ToolResult(
            ok=True,
            content=f"Retrieved DAYMARK task: {task.title}.",
            data=data,
        )


class DaymarkListProjectsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=10, ge=1, le=AGENT_MAX_PAGE_SIZE)
    search: str | None = Field(default=None, max_length=200)
    status: ProjectStatus | None = None
    sort_by: ProjectSortBy | None = None
    sort_order: SortOrder | None = None


class DaymarkListProjectsTool(_DaymarkTool):
    name = "daymark_list_projects"
    description = (
        "Read-only: list the authenticated user's DAYMARK projects with optional filters and "
        "bounded pagination. Never modifies DAYMARK data."
    )
    input_model = DaymarkListProjectsInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, DaymarkListProjectsInput):
            raise ToolExecutionError("Invalid DAYMARK project arguments.")
        try:
            result = await self._service.list_projects(
                self._owner_scope(),
                page=arguments.page,
                page_size=arguments.page_size,
                search=arguments.search,
                status=arguments.status,
                sort_by=arguments.sort_by,
                sort_order=arguments.sort_order,
            )
        except AppError as exc:
            raise self._safe_error(exc) from exc
        items = [_project_summary(project, include_milestones=False) for project in result.items]
        return ToolResult(
            ok=True,
            content=(
                f"Retrieved {len(items)} of {result.total} DAYMARK project(s) "
                f"(page {result.page}, page_size {result.page_size})."
            ),
            data={
                "page": result.page,
                "page_size": result.page_size,
                "total": result.total,
                "items": items,
            },
        )


class DaymarkGetProjectInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID


class DaymarkGetProjectTool(_DaymarkTool):
    name = "daymark_get_project"
    description = (
        "Read-only: retrieve one DAYMARK project (including milestones and progress) by its "
        "UUID for the authenticated user. Never modifies DAYMARK data."
    )
    input_model = DaymarkGetProjectInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, DaymarkGetProjectInput):
            raise ToolExecutionError("Invalid DAYMARK project arguments.")
        try:
            project = await self._service.get_project(
                self._owner_scope(), str(arguments.project_id)
            )
        except AppError as exc:
            raise self._safe_error(exc) from exc
        data = _project_summary(project, include_milestones=True)
        return ToolResult(
            ok=True,
            content=(
                f"Retrieved DAYMARK project: {project.title} "
                f"({project.milestones_completed}/{project.milestones_total} milestones completed)."
            ),
            data=data,
        )


class DaymarkListProjectMilestonesInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    project_id: UUID


class DaymarkListProjectMilestonesTool(_DaymarkTool):
    name = "daymark_list_project_milestones"
    description = (
        "Read-only: list milestones for one DAYMARK project owned by the authenticated user. "
        "Never modifies DAYMARK data."
    )
    input_model = DaymarkListProjectMilestonesInput

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, DaymarkListProjectMilestonesInput):
            raise ToolExecutionError("Invalid DAYMARK milestone arguments.")
        try:
            result = await self._service.list_project_milestones(
                self._owner_scope(), str(arguments.project_id)
            )
        except AppError as exc:
            raise self._safe_error(exc) from exc
        items = [_milestone_summary(milestone) for milestone in result.items]
        return ToolResult(
            ok=True,
            content=f"Retrieved {len(items)} DAYMARK milestone(s) for project {result.project_id}.",
            data={
                "project_id": str(result.project_id),
                "total": result.total,
                "items": items,
            },
        )


def build_daymark_tools(service: DaymarkIntegrationService) -> list[Tool]:
    return [
        DaymarkListTasksTool(service),
        DaymarkGetTaskTool(service),
        DaymarkListProjectsTool(service),
        DaymarkGetProjectTool(service),
        DaymarkListProjectMilestonesTool(service),
    ]
