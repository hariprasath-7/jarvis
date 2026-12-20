from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.providers.base import ProviderChunk, ProviderToolCall

from .conftest import authenticated_client, parse_sse


class AgentProvider:
    """Scripted provider for deterministic API-level agent integration tests."""

    name = "ollama"
    model = "test-model"

    def __init__(self, turns) -> None:
        self.turns = list(turns)
        self.calls = []
        self.tool_offers = []

    async def health(self):
        from app.providers.base import ProviderHealth

        return ProviderHealth(
            name=self.name,
            model=self.model,
            base_url="http://127.0.0.1:11434",
            available=True,
            status="available",
            message="ready",
        )

    async def stream_chat(self, messages):
        self.turns.pop(0)
        yield "unused"

    async def stream_with_tools(self, messages, tools):
        self.calls.append(list(messages))
        self.tool_offers.append(list(tools))
        turn = self.turns.pop(0)
        for chunk in turn:
            yield chunk


def _create_conversation(client: TestClient) -> str:
    response = client.post("/api/v1/conversations", json={"title": "Agent"})
    assert response.status_code == 201
    return response.json()["id"]


def test_api_streams_tool_events_and_persists_traces(make_settings):
    call = ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "17 * 23"})
    provider = AgentProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="The answer is 391.")],
        ]
    )
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        conversation_id = _create_conversation(client)
        response = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "What is 17 * 23?"},
        )
        assert response.status_code == 200
        events = parse_sse(response.text)
        names = [name for name, _data in events]
        assert names[0] == "start"
        assert names[1] == "tool_start"
        assert names[2] == "tool_result"
        assert "delta" in names
        assert names[-1] == "done"
        assert events[1][1]["tool_name"] == "calculator"
        assert events[1][1]["arguments"] == {"expression": "17 * 23"}
        assert events[2][1]["result"]["data"]["result"] == 391
        assert events[-1][1]["message"]["content"] == "The answer is 391."

        detail = client.get(f"/api/v1/conversations/{conversation_id}").json()
        assert [message["role"] for message in detail["messages"]] == ["user", "assistant"]
        assert len(detail["tool_executions"]) == 1
        trace = detail["tool_executions"][0]
        assert trace["tool_name"] == "calculator"
        assert trace["status"] == "success"
        assert trace["arguments"] == {"expression": "17 * 23"}
        assert trace["result"]["data"]["result"] == 391
        assert trace["request_id"]

        traces_response = client.get(f"/api/v1/conversations/{conversation_id}/tool-executions")
        assert traces_response.status_code == 200
        assert [item["id"] for item in traces_response.json()] == [trace["id"]]

        # The model received the tool definition and the tool result context.
        assert [spec.name for spec in provider.tool_offers[0]] == [
            "calculator",
            "current_datetime",
            "daymark_get_project",
            "daymark_get_task",
            "daymark_list_project_milestones",
            "daymark_list_projects",
            "daymark_list_tasks",
            "text_analyzer",
        ]
        assert [message.role for message in provider.calls[1]] == [
            "user",
            "assistant",
            "tool",
        ]


def test_api_tool_error_event_is_streamed_and_traced(make_settings):
    call = ProviderToolCall(id="call_bad", name="unknown_tool", arguments={"x": 1})
    provider = AgentProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="Sorry, that tool failed.")],
        ]
    )
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        conversation_id = _create_conversation(client)
        response = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "Use a bad tool"},
        )
        events = parse_sse(response.text)
        names = [name for name, _data in events]
        assert "tool_start" in names
        assert "tool_error" in names
        assert names[-1] == "done"
        tool_error = next(data for name, data in events if name == "tool_error")
        assert tool_error["status"] == "unknown_tool"
        detail = client.get(f"/api/v1/conversations/{conversation_id}").json()
        assert detail["tool_executions"][0]["status"] == "unknown_tool"
        assert detail["messages"][-1]["content"] == "Sorry, that tool failed."


def test_api_clear_messages_removes_traces_and_keeps_ordinary_chat(make_settings):
    call = ProviderToolCall(id="call_1", name="calculator", arguments={"expression": "2+2"})
    provider = AgentProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="4")],
            [ProviderChunk(content="Plain reply")],
        ]
    )
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        conversation_id = _create_conversation(client)
        first = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "2+2?"},
        )
        assert parse_sse(first.text)[-1][0] == "done"
        assert (
            len(client.get(f"/api/v1/conversations/{conversation_id}").json()["tool_executions"])
            == 1
        )
        assert client.delete(f"/api/v1/conversations/{conversation_id}/messages").status_code == 204
        detail = client.get(f"/api/v1/conversations/{conversation_id}").json()
        assert detail["messages"] == []
        assert detail["tool_executions"] == []

        second = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "Hello"},
        )
        assert [name for name, _ in parse_sse(second.text)] == ["start", "delta", "done"]
        # After clearing, the request context starts with only the new user message.
        assert [message.role for message in provider.calls[-1]] == ["user"]
        assert provider.calls[-1][0].content == "Hello"

    assert app is not None
