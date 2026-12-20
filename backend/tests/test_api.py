from __future__ import annotations

from fastapi.testclient import TestClient

from app.errors import ProviderTimeoutError, ProviderUnavailableError
from app.main import create_app
from app.providers.base import ChatMessage

from .conftest import FakeProvider, authenticated_client, parse_sse


def _create_conversation(client: TestClient) -> str:
    response = client.post("/api/v1/conversations", json={"title": "Chat"})
    assert response.status_code == 201
    return response.json()["id"]


def test_health_and_provider_status(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["mode"] == "chat"
    assert payload["provider"]["name"] == "ollama"
    assert payload["provider"]["model"] == "test-model"
    assert payload["provider"]["available"] is True

    providers = client.get("/api/v1/providers")
    assert providers.status_code == 200
    assert providers.json()["active"]["status"] == "available"
    assert providers.json()["items"][0]["name"] == "ollama"


def test_create_list_get_and_delete_conversation(client: TestClient):
    created = client.post("/api/v1/conversations", json={"title": "  Planning  "})
    assert created.status_code == 201
    body = created.json()
    assert body["title"] == "Planning"
    assert body["messages"] == []
    conversation_id = body["id"]

    listed = client.get("/api/v1/conversations")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [conversation_id]

    fetched = client.get(f"/api/v1/conversations/{conversation_id}")
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "Planning"

    deleted = client.delete(f"/api/v1/conversations/{conversation_id}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/conversations/{conversation_id}").status_code == 404


def test_send_message_streams_and_persists_conversation_history(
    client: TestClient, fake_provider: FakeProvider
):
    conversation_id = _create_conversation(client)
    response = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Hello JARVIS"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(response.text)
    names = [name for name, _data in events]
    assert names[0] == "start"
    assert "delta" in names
    assert names[-1] == "done"
    deltas = "".join(data["content"] for name, data in events if name == "delta")
    assert deltas == "Hello from JARVIS"
    start_data = events[0][1]
    assert start_data["provider"] == "ollama"
    assert start_data["model"] == "test-model"
    done_data = events[-1][1]
    assert done_data["message"]["role"] == "assistant"
    assert done_data["message"]["content"] == "Hello from JARVIS"
    assert fake_provider.calls[0] == [ChatMessage(role="user", content="Hello JARVIS")]

    # Follow-up request includes previous user and assistant context.
    second = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "What did I just say?"},
    )
    assert second.status_code == 200
    assert [name for name, _ in parse_sse(second.text)][-1] == "done"
    assert fake_provider.calls[1] == [
        ChatMessage(role="user", content="Hello JARVIS"),
        ChatMessage(role="assistant", content="Hello from JARVIS"),
        ChatMessage(role="user", content="What did I just say?"),
    ]

    detail = client.get(f"/api/v1/conversations/{conversation_id}").json()
    assert [message["role"] for message in detail["messages"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert detail["messages"][1]["provider"] == "ollama"
    assert detail["messages"][1]["model"] == "test-model"


def test_message_accepts_message_alias(client: TestClient, fake_provider: FakeProvider):
    conversation_id = _create_conversation(client)
    response = client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"message": "Alias payload"},
    )
    assert response.status_code == 200
    assert fake_provider.calls[0][0].content == "Alias payload"


def test_empty_and_blank_messages_return_error_envelope(client: TestClient):
    conversation_id = _create_conversation(client)
    for payload in ({"content": ""}, {"content": "   "}, {}):
        response = client.post(f"/api/v1/conversations/{conversation_id}/messages", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["error"]["code"] == "validation_error"
        assert body["error"]["message"]


def test_unknown_conversation_returns_404_envelope(client: TestClient):
    response = client.get("/api/v1/conversations/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"

    response = client.post(
        "/api/v1/conversations/does-not-exist/messages", json={"content": "Hello"}
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_provider_failure_streams_error_and_does_not_persist_assistant(
    make_settings, fake_provider_factory
):
    provider = fake_provider_factory(error=ProviderUnavailableError("Ollama is unavailable."))
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        conversation_id = _create_conversation(client)
        response = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "Will this fail?"},
        )
        assert response.status_code == 200
        events = parse_sse(response.text)
        assert events[0][0] == "start"
        assert events[-1][0] == "error"
        assert events[-1][1]["error"]["code"] == "provider_unavailable"
        assert "unavailable" in events[-1][1]["error"]["message"].lower()
        detail = client.get(f"/api/v1/conversations/{conversation_id}").json()
        assert [message["role"] for message in detail["messages"]] == ["user"]


def test_provider_timeout_streams_timeout_error(make_settings, fake_provider_factory):
    provider = fake_provider_factory(error=ProviderTimeoutError("Timed out."))
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        conversation_id = _create_conversation(client)
        response = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "Timeout please"},
        )
        events = parse_sse(response.text)
        assert events[-1][0] == "error"
        assert events[-1][1]["error"]["code"] == "provider_timeout"


def test_missing_model_configuration_returns_503_envelope(make_settings):
    provider = FakeProvider(model="")
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        conversation_id = _create_conversation(client)
        response = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "Hello"},
        )
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "provider_configuration"
        assert provider.calls == []


def test_clear_messages_and_delete_conversation(client: TestClient, fake_provider: FakeProvider):
    conversation_id = _create_conversation(client)
    client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "One"},
    )
    clear = client.delete(f"/api/v1/conversations/{conversation_id}/messages")
    assert clear.status_code == 204
    detail = client.get(f"/api/v1/conversations/{conversation_id}").json()
    assert detail["messages"] == []
    # Context after clearing starts fresh.
    client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"content": "Two"},
    )
    assert fake_provider.calls[-1] == [ChatMessage(role="user", content="Two")]


def test_unknown_route_uses_error_envelope(client: TestClient):
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_health_reports_unavailable_provider(make_settings):
    provider = FakeProvider(
        health_status="unavailable",
        health_available=False,
    )
    app = create_app(settings=make_settings(), provider=provider)
    with authenticated_client(app) as client:
        payload = client.get("/api/v1/health").json()
        assert payload["provider"]["available"] is False
        assert payload["provider"]["status"] == "unavailable"
