from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from fastapi.responses import StreamingResponse

from ..integrations.daymark import (
    DaymarkCredentialConfigureRequest,
    DaymarkIntegrationStatus,
    DaymarkMilestoneList,
    DaymarkProject,
    DaymarkProjectList,
    DaymarkProjectMilestone,
    DaymarkTask,
    DaymarkTaskList,
)
from ..schemas import (
    ConversationCreate,
    ConversationDetail,
    ConversationSummary,
    HealthResponse,
    MessageCreate,
    ProviderListResponse,
    ProviderStatus,
    ToolExecutionOut,
)
from ..services.chat import ChatService
from ..services.conversations import ConversationService
from .dependencies import AuthContextDep, CsrfContextDep, OwnerScopeDep

router = APIRouter(prefix="/api/v1")

DaymarkPage = Annotated[int, Query(ge=1)]
DaymarkPageSize = Annotated[int, Query(ge=1, le=100)]
DaymarkSearch = Annotated[str | None, Query(max_length=200)]
DaymarkTaskStatus = Literal["todo", "in_progress", "done"]
DaymarkTaskPriority = Literal["low", "medium", "high"]
DaymarkTaskSortBy = Literal[
    "created_at", "updated_at", "due_date", "priority", "status", "title"
]
DaymarkProjectStatus = Literal["planning", "active", "shipped"]
DaymarkProjectSortBy = Literal["created_at", "updated_at", "title", "status", "deadline"]
DaymarkSortOrder = Literal["asc", "desc"]


def _provider_status(health) -> ProviderStatus:
    return ProviderStatus(
        name=health.name,
        model=health.model,
        base_url=health.base_url,
        available=health.available,
        status=health.status,
        message=health.message,
    )


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    provider = request.app.state.provider
    health_info = await provider.health()
    return HealthResponse(
        status="ok",
        service="jarvis",
        mode="chat",
        provider=_provider_status(health_info),
    )


@router.get("/providers", response_model=ProviderListResponse)
async def providers(
    request: Request,
    _context: AuthContextDep,
) -> ProviderListResponse:
    provider = request.app.state.provider
    health_info = await provider.health()
    status = _provider_status(health_info)
    return ProviderListResponse(active=status, items=[status])


@router.get(
    "/integrations/daymark/status",
    response_model=DaymarkIntegrationStatus,
)
def daymark_integration_status(
    request: Request,
    owner_scope: OwnerScopeDep,
) -> DaymarkIntegrationStatus:
    return request.app.state.daymark_integration.status(owner_scope)


@router.put(
    "/integrations/daymark/credentials",
    response_model=DaymarkIntegrationStatus,
)
def configure_daymark_credential(
    payload: DaymarkCredentialConfigureRequest,
    request: Request,
    context: CsrfContextDep,
) -> DaymarkIntegrationStatus:
    return request.app.state.daymark_integration.configure_credential(
        context.user.id, payload.credential.get_secret_value()
    )


@router.post(
    "/integrations/daymark/validate",
    response_model=DaymarkIntegrationStatus,
)
async def validate_daymark_connection(
    request: Request,
    context: CsrfContextDep,
) -> DaymarkIntegrationStatus:
    return await request.app.state.daymark_integration.validate(context.user.id)


@router.delete(
    "/integrations/daymark/credentials",
    status_code=status.HTTP_204_NO_CONTENT,
)
def disconnect_daymark(
    request: Request,
    context: CsrfContextDep,
) -> Response:
    request.app.state.daymark_integration.disconnect(context.user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/integrations/daymark/tasks", response_model=DaymarkTaskList)
async def list_daymark_tasks(
    request: Request,
    owner_scope: OwnerScopeDep,
    page: DaymarkPage = 1,
    page_size: DaymarkPageSize = 25,
    search: DaymarkSearch = None,
    status: DaymarkTaskStatus | None = None,
    priority: DaymarkTaskPriority | None = None,
    project_id: UUID | None = None,
    sort_by: DaymarkTaskSortBy | None = None,
    sort_order: DaymarkSortOrder | None = None,
) -> DaymarkTaskList:
    return await request.app.state.daymark_integration.list_tasks(
        owner_scope,
        page=page,
        page_size=page_size,
        search=search,
        status=status,
        priority=priority,
        project_id=str(project_id) if project_id is not None else None,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/integrations/daymark/tasks/{task_id}", response_model=DaymarkTask)
async def get_daymark_task(
    task_id: UUID,
    request: Request,
    owner_scope: OwnerScopeDep,
) -> DaymarkTask:
    return await request.app.state.daymark_integration.get_task(owner_scope, str(task_id))


@router.get("/integrations/daymark/projects", response_model=DaymarkProjectList)
async def list_daymark_projects(
    request: Request,
    owner_scope: OwnerScopeDep,
    page: DaymarkPage = 1,
    page_size: DaymarkPageSize = 25,
    search: DaymarkSearch = None,
    status: DaymarkProjectStatus | None = None,
    sort_by: DaymarkProjectSortBy | None = None,
    sort_order: DaymarkSortOrder | None = None,
) -> DaymarkProjectList:
    return await request.app.state.daymark_integration.list_projects(
        owner_scope,
        page=page,
        page_size=page_size,
        search=search,
        status=status,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/integrations/daymark/projects/{project_id}", response_model=DaymarkProject)
async def get_daymark_project(
    project_id: UUID,
    request: Request,
    owner_scope: OwnerScopeDep,
) -> DaymarkProject:
    return await request.app.state.daymark_integration.get_project(
        owner_scope, str(project_id)
    )


@router.get(
    "/integrations/daymark/projects/{project_id}/milestones",
    response_model=DaymarkMilestoneList,
)
async def list_daymark_project_milestones(
    project_id: UUID,
    request: Request,
    owner_scope: OwnerScopeDep,
) -> DaymarkMilestoneList:
    return await request.app.state.daymark_integration.list_project_milestones(
        owner_scope, str(project_id)
    )


@router.get(
    "/integrations/daymark/projects/{project_id}/milestones/{milestone_id}",
    response_model=DaymarkProjectMilestone,
)
async def get_daymark_project_milestone(
    project_id: UUID,
    milestone_id: UUID,
    request: Request,
    owner_scope: OwnerScopeDep,
) -> DaymarkProjectMilestone:
    return await request.app.state.daymark_integration.get_project_milestone(
        owner_scope, str(project_id), str(milestone_id)
    )


@router.post(
    "/conversations",
    response_model=ConversationDetail,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    request: Request,
    context: CsrfContextDep,
    payload: ConversationCreate | None = None,
) -> ConversationDetail:
    with request.app.state.db.session() as session:
        conversation = ConversationService(session, context.user.id).create(
            payload.title if payload else None
        )
        return ConversationDetail.model_validate(conversation)


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(
    request: Request,
    owner_scope: OwnerScopeDep,
) -> list[ConversationSummary]:
    with request.app.state.db.session() as session:
        conversations = ConversationService(session, owner_scope).list()
        return [ConversationSummary.model_validate(item) for item in conversations]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: str,
    request: Request,
    owner_scope: OwnerScopeDep,
) -> ConversationDetail:
    with request.app.state.db.session() as session:
        conversation = ConversationService(session, owner_scope).get(conversation_id)
        return ConversationDetail.model_validate(conversation)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: str,
    request: Request,
    context: CsrfContextDep,
) -> Response:
    with request.app.state.db.session() as session:
        ConversationService(session, context.user.id).delete(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/conversations/{conversation_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_conversation_messages(
    conversation_id: str,
    request: Request,
    context: CsrfContextDep,
) -> Response:
    with request.app.state.db.session() as session:
        ConversationService(session, context.user.id).clear_messages(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/conversations/{conversation_id}/tool-executions",
    response_model=list[ToolExecutionOut],
)
def list_tool_executions(
    conversation_id: str,
    request: Request,
    owner_scope: OwnerScopeDep,
) -> list[ToolExecutionOut]:
    with request.app.state.db.session() as session:
        traces = ConversationService(session, owner_scope).tool_executions(conversation_id)
        return [ToolExecutionOut.model_validate(trace) for trace in traces]


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: str,
    payload: MessageCreate,
    request: Request,
    context: CsrfContextDep,
) -> StreamingResponse:
    provider = request.app.state.provider
    chat_service = ChatService(
        request.app.state.db,
        context.user.id,
        request.app.state.agent_runtime,
    )
    turn = chat_service.prepare_turn(conversation_id, payload.content, provider)
    return StreamingResponse(
        chat_service.stream_turn(turn, provider),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
