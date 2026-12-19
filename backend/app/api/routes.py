from __future__ import annotations

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import StreamingResponse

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

router = APIRouter(prefix="/api/v1")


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
async def providers(request: Request) -> ProviderListResponse:
    provider = request.app.state.provider
    health_info = await provider.health()
    status = _provider_status(health_info)
    return ProviderListResponse(active=status, items=[status])


@router.post(
    "/conversations",
    response_model=ConversationDetail,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(
    request: Request, payload: ConversationCreate | None = None
) -> ConversationDetail:
    with request.app.state.db.session() as session:
        conversation = ConversationService(session).create(payload.title if payload else None)
        return ConversationDetail.model_validate(conversation)


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(request: Request) -> list[ConversationSummary]:
    with request.app.state.db.session() as session:
        conversations = ConversationService(session).list()
        return [ConversationSummary.model_validate(item) for item in conversations]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: str, request: Request) -> ConversationDetail:
    with request.app.state.db.session() as session:
        conversation = ConversationService(session).get(conversation_id)
        return ConversationDetail.model_validate(conversation)


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(conversation_id: str, request: Request) -> Response:
    with request.app.state.db.session() as session:
        ConversationService(session).delete(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/conversations/{conversation_id}/messages", status_code=status.HTTP_204_NO_CONTENT)
def clear_conversation_messages(conversation_id: str, request: Request) -> Response:
    with request.app.state.db.session() as session:
        ConversationService(session).clear_messages(conversation_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/conversations/{conversation_id}/tool-executions",
    response_model=list[ToolExecutionOut],
)
def list_tool_executions(conversation_id: str, request: Request) -> list[ToolExecutionOut]:
    with request.app.state.db.session() as session:
        traces = ConversationService(session).tool_executions(conversation_id)
        return [ToolExecutionOut.model_validate(trace) for trace in traces]


@router.post("/conversations/{conversation_id}/messages")
async def send_message(
    conversation_id: str,
    payload: MessageCreate,
    request: Request,
) -> StreamingResponse:
    provider = request.app.state.provider
    chat_service = ChatService(request.app.state.db, request.app.state.agent_runtime)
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
