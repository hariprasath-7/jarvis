from __future__ import annotations

import asyncio
import base64
from contextlib import contextmanager

import httpx
import pytest
from fastapi.testclient import TestClient

from app.integrations.daymark import DaymarkHttpClient
from app.integrations.daymark.client import MAX_RESPONSE_BYTES
from app.main import create_app
from app.providers.base import ProviderChunk, ProviderToolCall
from app.tools import ToolExecutor

from .conftest import (
    TEST_PASSWORD,
    authenticated_client,
    create_user_direct,
    login_client_account,
    parse_sse,
)

TEST_KEY = base64.urlsafe_b64encode(b"k" * 32).rstrip(b"=").decode("ascii")
TOKEN_A = "dmi_" + base64.urlsafe_b64encode(bytes([11]) * 32).rstrip(b"=").decode("ascii")
TOKEN_B = "dmi_" + base64.urlsafe_b64encode(bytes([22]) * 32).rstrip(b"=").decode("ascii")

TASK_ID = "11111111-1111-4111-8111-111111111111"
TASK_ID_2 = "11111111-1111-4111-8111-222222222222"
PROJECT_ID = "22222222-2222-4222-8222-222222222222"
PROJECT_ID_2 = "22222222-2222-4222-8222-333333333333"
MILESTONE_ID = "33333333-3333-4333-8333-333333333333"
MILESTONE_ID_2 = "33333333-3333-4333-8333-444444444444"
EXTERNAL_PREFIX = "/api/v1/integrations/external"


def task_payload(task_id: str = TASK_ID, **overrides):
    payload = {
        "id": task_id,
        "title": "Write report",
        "description": "Draft the quarterly report",
        "status": "todo",
        "priority": "high",
        "due_date": "2026-12-31",
        "due_time": "09:30:00",
        "project_id": PROJECT_ID,
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-02T11:00:00Z",
    }
    payload.update(overrides)
    return payload


def milestone_payload(milestone_id: str = MILESTONE_ID, **overrides):
    payload = {
        "id": milestone_id,
        "project_id": PROJECT_ID,
        "title": "Beta",
        "is_completed": False,
        "position": 0,
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-02T11:00:00Z",
    }
    payload.update(overrides)
    return payload


def project_payload(project_id: str = PROJECT_ID, **overrides):
    payload = {
        "id": project_id,
        "title": "DAYMARK",
        "description": "Planning assistant",
        "status": "active",
        "repo_url": "https://example.test/daymark",
        "tech_stack": ["python", "react"],
        "deadline": "2027-01-15",
        "milestones": [milestone_payload()],
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-02T11:00:00Z",
        "milestones_total": 1,
        "milestones_completed": 0,
        "progress_percent": 0,
    }
    payload.update(overrides)
    return payload


class Recorder:
    def __init__(self, handler=None):
        self.handler = handler
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.handler is None:
            return httpx.Response(404)
        return self.handler(request)


def _make_settings(make_settings, *, encryption_key=TEST_KEY):
    settings = make_settings()
    settings.env = "development"
    settings.daymark_api_base_url = "https://daymark.example.test"
    settings.daymark_credential_encryption_key = encryption_key
    return settings


@contextmanager
def _harness(
    make_settings,
    fake_provider,
    handler,
    *,
    encryption_key=TEST_KEY,
):
    settings = _make_settings(make_settings, encryption_key=encryption_key)
    recorder = Recorder(handler)
    http_client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        environment="development",
        transport=httpx.MockTransport(recorder),
    )
    app = create_app(
        settings=settings,
        provider=fake_provider,
        daymark_http_client=http_client,
    )
    with authenticated_client(app) as client:
        yield client, app, recorder


def _configure(client: TestClient, token: str = TOKEN_A):
    response = client.put(
        "/api/v1/integrations/daymark/credentials", json={"credential": token}
    )
    assert response.status_code == 200, response.text
    return response


def test_list_tasks_sends_documented_filters_and_parses_fields(make_settings, fake_provider):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [task_payload()],
                "total": 1,
                "page": 2,
                "page_size": 5,
            },
        )

    with _harness(make_settings, fake_provider, handler) as (client, _app, recorder):
        _configure(client)
        response = client.get(
            "/api/v1/integrations/daymark/tasks",
            params={
                "page": 2,
                "page_size": 5,
                "search": "report",
                "status": "todo",
                "priority": "high",
                "project_id": PROJECT_ID,
                "sort_by": "due_date",
                "sort_order": "asc",
            },
        )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["page"] == 2
    assert payload["page_size"] == 5
    assert payload["total"] == 1
    assert payload["items"][0] == {
        "id": TASK_ID,
        "title": "Write report",
        "description": "Draft the quarterly report",
        "status": "todo",
        "priority": "high",
        "due_date": "2026-12-31",
        "due_time": "09:30:00",
        "project_id": PROJECT_ID,
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-02T11:00:00Z",
    }
    assert TOKEN_A not in response.text
    assert len(recorder.requests) == 1
    request = recorder.requests[0]
    assert request.method == "GET"
    assert request.url.path == f"{EXTERNAL_PREFIX}/tasks"
    assert dict(request.url.params) == {
        "page": "2",
        "page_size": "5",
        "search": "report",
        "status": "todo",
        "priority": "high",
        "project_id": PROJECT_ID,
        "sort_by": "due_date",
        "sort_order": "asc",
    }
    assert request.headers["Authorization"] == f"Bearer {TOKEN_A}"
    assert TOKEN_A not in str(request.url)


def test_get_task_parses_nullable_fields(make_settings, fake_provider):
    nullable_task = task_payload(
        description=None,
        due_date=None,
        due_time=None,
        project_id=None,
        priority="low",
        status="done",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=nullable_task)

    with _harness(make_settings, fake_provider, handler) as (client, _app, recorder):
        _configure(client)
        response = client.get(f"/api/v1/integrations/daymark/tasks/{TASK_ID}")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["description"] is None
    assert payload["due_date"] is None
    assert payload["due_time"] is None
    assert payload["project_id"] is None
    assert payload["status"] == "done"
    assert recorder.requests[0].url.path == f"{EXTERNAL_PREFIX}/tasks/{TASK_ID}"


def test_list_projects_get_project_and_milestone_endpoints(make_settings, fake_provider):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == f"{EXTERNAL_PREFIX}/projects":
            return httpx.Response(
                200,
                json={
                    "items": [project_payload()],
                    "total": 1,
                    "page": 2,
                    "page_size": 5,
                },
            )
        if path == f"{EXTERNAL_PREFIX}/projects/{PROJECT_ID}":
            return httpx.Response(200, json=project_payload())
        if path == f"{EXTERNAL_PREFIX}/projects/{PROJECT_ID}/milestones":
            return httpx.Response(
                200,
                json={"project_id": PROJECT_ID, "items": [milestone_payload()], "total": 1},
            )
        if path == (
            f"{EXTERNAL_PREFIX}/projects/{PROJECT_ID}/milestones/{MILESTONE_ID}"
        ):
            return httpx.Response(200, json=milestone_payload())
        return httpx.Response(404)

    with _harness(make_settings, fake_provider, handler) as (client, _app, recorder):
        _configure(client)
        projects = client.get(
            "/api/v1/integrations/daymark/projects",
            params={
                "page": 2,
                "page_size": 5,
                "search": "plan",
                "status": "active",
                "sort_by": "deadline",
                "sort_order": "asc",
            },
        )
        project = client.get(f"/api/v1/integrations/daymark/projects/{PROJECT_ID}")
        milestones = client.get(
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones"
        )
        milestone = client.get(
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones/{MILESTONE_ID}"
        )

    assert projects.status_code == 200, projects.text
    projects_payload = projects.json()
    assert projects_payload["page"] == 2
    assert projects_payload["page_size"] == 5
    assert projects_payload["items"][0]["tech_stack"] == ["python", "react"]
    assert projects_payload["items"][0]["milestones"][0]["title"] == "Beta"
    assert projects_payload["items"][0]["milestones_total"] == 1
    assert projects_payload["items"][0]["progress_percent"] == 0

    assert project.status_code == 200, project.text
    project_body = project.json()
    assert project_body["id"] == PROJECT_ID
    assert project_body["status"] == "active"
    assert project_body["repo_url"] == "https://example.test/daymark"
    assert project_body["deadline"] == "2027-01-15"
    assert project_body["milestones_completed"] == 0

    assert milestones.status_code == 200, milestones.text
    milestones_body = milestones.json()
    assert milestones_body["project_id"] == PROJECT_ID
    assert milestones_body["total"] == 1
    assert milestones_body["items"][0]["is_completed"] is False
    assert milestones_body["items"][0]["position"] == 0

    assert milestone.status_code == 200, milestone.text
    milestone_body = milestone.json()
    assert milestone_body["id"] == MILESTONE_ID
    assert milestone_body["project_id"] == PROJECT_ID
    assert milestone_body["title"] == "Beta"

    assert recorder.requests[0].url.path == f"{EXTERNAL_PREFIX}/projects"
    assert dict(recorder.requests[0].url.params) == {
        "page": "2",
        "page_size": "5",
        "search": "plan",
        "status": "active",
        "sort_by": "deadline",
        "sort_order": "asc",
    }
    assert recorder.requests[1].url.path == f"{EXTERNAL_PREFIX}/projects/{PROJECT_ID}"
    for request in recorder.requests:
        assert request.method == "GET"
        assert request.headers["Authorization"] == f"Bearer {TOKEN_A}"
        assert TOKEN_A not in str(request.url)
        assert "user_id" not in request.url.params
        assert "owner_scope" not in request.url.params


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/integrations/daymark/tasks?page=0",
        "/api/v1/integrations/daymark/tasks?page_size=0",
        "/api/v1/integrations/daymark/tasks?page_size=101",
        "/api/v1/integrations/daymark/tasks?status=bogus",
        "/api/v1/integrations/daymark/tasks?priority=urgent",
        "/api/v1/integrations/daymark/tasks?sort_by=bad",
        "/api/v1/integrations/daymark/tasks?sort_order=sideways",
        "/api/v1/integrations/daymark/tasks?project_id=not-uuid",
        "/api/v1/integrations/daymark/tasks/not-a-uuid",
        "/api/v1/integrations/daymark/projects?page_size=101",
        "/api/v1/integrations/daymark/projects?status=bogus",
        "/api/v1/integrations/daymark/projects?sort_by=bad",
        "/api/v1/integrations/daymark/projects/not-a-uuid",
        "/api/v1/integrations/daymark/projects/not-a-uuid/milestones",
        f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones/not-a-uuid",
    ],
)
def test_invalid_parameters_are_rejected_before_upstream_call(
    make_settings, fake_provider, path
):
    with _harness(make_settings, fake_provider, lambda request: httpx.Response(500)) as (
        client,
        _app,
        recorder,
    ):
        _configure(client)
        response = client.get(path)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert recorder.requests == []


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not-json"),
        httpx.Response(200, json=[{"not": "an object"}]),
        httpx.Response(200, json={"items": [], "total": 0, "page": 1}),
        httpx.Response(
            200,
            json={"items": [{"id": TASK_ID}], "total": 1, "page": 1, "page_size": 25},
        ),
        httpx.Response(200, json={"items": [], "total": 0, "page": 2, "page_size": 25}),
        httpx.Response(200, json={"items": [], "total": 0, "page": 1, "page_size": 10}),
        httpx.Response(
            200,
            json={
                "items": [task_payload(status="bogus")],
                "total": 1,
                "page": 1,
                "page_size": 25,
            },
        ),
        httpx.Response(
            200,
            json={"items": [task_payload()], "total": 1, "page": 1, "page_size": 0},
        ),
        httpx.Response(200, content=b"{" + b" " * MAX_RESPONSE_BYTES + b"}"),
    ],
)
def test_malformed_task_responses_fail_safely(make_settings, fake_provider, response):
    with _harness(make_settings, fake_provider, lambda request: response) as (
        client,
        _app,
        recorder,
    ):
        _configure(client)
        result = client.get("/api/v1/integrations/daymark/tasks")
    assert result.status_code == 502
    assert result.json()["error"]["code"] == "daymark_invalid_response"
    assert TOKEN_A not in result.text
    assert len(recorder.requests) == 1


def test_malformed_project_detail_and_milestone_list_fail_safely(make_settings, fake_provider):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/milestones"):
            return httpx.Response(
                200,
                json={"project_id": PROJECT_ID_2, "items": [], "total": 0},
            )
        return httpx.Response(200, json=project_payload(progress_percent=150))

    with _harness(make_settings, fake_provider, handler) as (client, _app, _recorder):
        _configure(client)
        project = client.get(f"/api/v1/integrations/daymark/projects/{PROJECT_ID}")
        milestones = client.get(
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones"
        )
    assert project.status_code == 502
    assert project.json()["error"]["code"] == "daymark_invalid_response"
    assert milestones.status_code == 502
    assert milestones.json()["error"]["code"] == "daymark_invalid_response"


@pytest.mark.parametrize(
    ("response", "expected_status", "expected_code", "expected_reason", "expected_retry"),
    [
        (
            httpx.Response(
                401,
                json={"error": {"code": "invalid_credentials", "message": "upstream secret body"}},
            ),
            403,
            "daymark_credential_rejected",
            None,
            None,
        ),
        (
            httpx.Response(403, json={"error": {"code": "insufficient_scope"}}),
            403,
            "daymark_insufficient_scope",
            None,
            None,
        ),
        (
            httpx.Response(403, json={"error": {"code": "account_disabled"}}),
            403,
            "daymark_account_disabled",
            None,
            None,
        ),
        (
            httpx.Response(404, json={"detail": "upstream secret"}),
            404,
            "daymark_not_found",
            None,
            None,
        ),
        (httpx.Response(405), 502, "daymark_unexpected_response", "method_not_allowed", None),
        (httpx.Response(422), 502, "daymark_unexpected_response", "invalid_request", None),
        (
            httpx.Response(429, headers={"Retry-After": "30"}),
            429,
            "daymark_rate_limited",
            None,
            30,
        ),
        (
            httpx.Response(429),
            429,
            "daymark_rate_limited",
            None,
            None,
        ),
        (httpx.Response(500), 503, "daymark_unavailable", "remote_server_error", None),
        (httpx.Response(503), 503, "daymark_unavailable", "remote_server_error", None),
        (
            httpx.Response(302, headers={"Location": "https://attacker.example/collect"}),
            502,
            "daymark_unexpected_response",
            "unexpected_redirect",
            None,
        ),
    ],
)
def test_upstream_errors_map_to_safe_jarvis_errors(
    make_settings,
    fake_provider,
    response,
    expected_status,
    expected_code,
    expected_reason,
    expected_retry,
):
    with _harness(make_settings, fake_provider, lambda request: response) as (
        client,
        _app,
        recorder,
    ):
        _configure(client)
        result = client.get("/api/v1/integrations/daymark/tasks")
    assert result.status_code == expected_status
    error = result.json()["error"]
    assert error["code"] == expected_code
    assert TOKEN_A not in result.text
    assert "upstream secret" not in result.text
    assert len(recorder.requests) == 1
    if expected_reason is not None:
        assert error["details"]["reason"] == expected_reason
    if expected_retry is not None:
        assert error["details"]["retry_after_seconds"] == expected_retry
        assert result.headers["Retry-After"] == str(expected_retry)
        assert result.headers["Retry-After"] == "30"


@pytest.mark.parametrize(
    ("exception", "expected_reason"),
    [
        (httpx.ReadTimeout("timed out"), "timeout"),
        (httpx.ConnectError("refused"), "network_unavailable"),
    ],
)
def test_transport_failures_map_to_unavailable(
    make_settings, fake_provider, exception, expected_reason
):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exception.__class__(str(exception), request=request)

    with _harness(make_settings, fake_provider, handler) as (client, _app, recorder):
        _configure(client)
        result = client.get("/api/v1/integrations/daymark/projects")
    assert result.status_code == 503
    error = result.json()["error"]
    assert error["code"] == "daymark_unavailable"
    assert error["details"]["reason"] == expected_reason
    assert TOKEN_A not in result.text
    assert len(recorder.requests) == 1


def test_auth_failure_updates_connection_status(make_settings, fake_provider):
    with _harness(
        make_settings, fake_provider, lambda request: httpx.Response(401)
    ) as (client, _app, _recorder):
        _configure(client)
        result = client.get("/api/v1/integrations/daymark/tasks")
        status = client.get("/api/v1/integrations/daymark/status")
    assert result.status_code == 403
    status_payload = status.json()
    assert status_payload["status"] == "invalid_credentials"
    assert status_payload["connected"] is False
    assert status_payload["last_error_category"] == "invalid_credentials"


def test_retrieval_without_credential_is_not_configured(make_settings, fake_provider):
    with _harness(make_settings, fake_provider, lambda request: httpx.Response(200)) as (
        client,
        _app,
        recorder,
    ):
        paths = [
            "/api/v1/integrations/daymark/tasks",
            f"/api/v1/integrations/daymark/tasks/{TASK_ID}",
            "/api/v1/integrations/daymark/projects",
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}",
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones",
            (
                f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones/"
                f"{MILESTONE_ID}"
            ),
        ]
        responses = [client.get(path) for path in paths]
    for response in responses:
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "integration_not_configured"
    assert recorder.requests == []


def test_unauthenticated_retrieval_requests_are_rejected(make_settings, fake_provider):
    settings = _make_settings(make_settings)
    app = create_app(
        settings=settings,
        provider=fake_provider,
        daymark_http_client=DaymarkHttpClient(
            base_url="https://daymark.example.test",
            environment="development",
            transport=httpx.MockTransport(lambda request: httpx.Response(200)),
        ),
    )
    paths = [
        "/api/v1/integrations/daymark/tasks",
        f"/api/v1/integrations/daymark/tasks/{TASK_ID}",
        "/api/v1/integrations/daymark/projects",
        f"/api/v1/integrations/daymark/projects/{PROJECT_ID}",
        f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones",
        (
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones/"
            f"{MILESTONE_ID}"
        ),
    ]
    with TestClient(app) as client:
        responses = [client.get(path) for path in paths]
    for response in responses:
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"


def test_retrieval_endpoints_are_get_only(make_settings, fake_provider):
    with _harness(make_settings, fake_provider, lambda request: httpx.Response(200)) as (
        client,
        _app,
        _recorder,
    ):
        _configure(client)
        assert client.post("/api/v1/integrations/daymark/tasks").status_code == 405
        assert client.put(
            f"/api/v1/integrations/daymark/tasks/{TASK_ID}"
        ).status_code == 405
        assert client.delete(
            f"/api/v1/integrations/daymark/tasks/{TASK_ID}"
        ).status_code == 405
        assert client.post("/api/v1/integrations/daymark/projects").status_code == 405
        assert client.patch(
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}"
        ).status_code == 405
        assert client.post(
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones"
        ).status_code == 405
        assert client.delete(
            f"/api/v1/integrations/daymark/projects/{PROJECT_ID}/milestones/{MILESTONE_ID}"
        ).status_code == 405


def test_encryption_key_removal_fails_closed_for_retrieval(make_settings, fake_provider):
    original_settings = _make_settings(make_settings)
    original_app = create_app(settings=original_settings, provider=fake_provider)
    with authenticated_client(original_app) as client:
        _configure(client)
        _app_close = None
    without_key = _make_settings(make_settings, encryption_key="")
    app = create_app(
        settings=without_key,
        provider=fake_provider,
        daymark_http_client=DaymarkHttpClient(
            base_url="https://daymark.example.test",
            environment="development",
            transport=httpx.MockTransport(lambda request: httpx.Response(200)),
        ),
    )
    with TestClient(app) as client:
        login_client_account(client)
        response = client.get("/api/v1/integrations/daymark/tasks")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "integration_configuration_error"
    assert TOKEN_A not in response.text


def test_users_can_only_retrieve_data_with_their_own_credential(
    make_settings, fake_provider
):
    def handler(request: httpx.Request) -> httpx.Response:
        token = request.headers["Authorization"]
        title = "A task" if token == f"Bearer {TOKEN_A}" else "B task"
        return httpx.Response(
            200,
            json={"items": [task_payload(title=title)], "total": 1, "page": 1, "page_size": 25},
        )

    with _harness(make_settings, fake_provider, handler) as (client_a, app, recorder):
        user_a_id = client_a.get("/api/v1/auth/me").json()["user"]["id"]
        _configure(client_a, TOKEN_A)
        user_b_id = create_user_direct(
            app, email="second@example.com", password=TEST_PASSWORD
        )
        client_b = TestClient(app)
        try:
            login_client_account(
                client_b, email="second@example.com", password=TEST_PASSWORD
            )
            # B has no credential and cannot borrow A's via query/header overrides.
            b_without = client_b.get(
                f"/api/v1/integrations/daymark/tasks?owner_scope={user_a_id}"
                f"&user_id={user_a_id}&credential_id={user_a_id}",
                headers={"X-User-Id": user_a_id, "X-Owner-Scope": user_a_id},
            )
            assert b_without.status_code == 409
            assert b_without.json()["error"]["code"] == "integration_not_configured"
            assert recorder.requests == []

            _configure(client_b, TOKEN_B)
            a_response = client_a.get(
                f"/api/v1/integrations/daymark/tasks?user_id={user_b_id}",
                headers={"X-User-Id": user_b_id},
            )
            b_response = client_b.get(
                f"/api/v1/integrations/daymark/tasks?user_id={user_a_id}",
                headers={"X-User-Id": user_a_id},
            )
            assert a_response.status_code == 200
            assert b_response.status_code == 200
            assert a_response.json()["items"][0]["title"] == "A task"
            assert b_response.json()["items"][0]["title"] == "B task"
            assert "B task" not in a_response.text
            assert "A task" not in b_response.text
            assert [request.headers["Authorization"] for request in recorder.requests] == [
                f"Bearer {TOKEN_A}",
                f"Bearer {TOKEN_B}",
            ]

            # Disconnecting B does not affect A's ability to retrieve data.
            assert client_b.delete(
                "/api/v1/integrations/daymark/credentials"
            ).status_code == 204
            assert client_b.get("/api/v1/integrations/daymark/tasks").status_code == 409
            assert client_a.get("/api/v1/integrations/daymark/tasks").status_code == 200
        finally:
            client_b.close()


def test_daymark_http_client_get_json_restricts_paths_and_methods():
    captured: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"ok": True})

    client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        environment="production",
        transport=httpx.MockTransport(handler),
    )
    result = asyncio.run(
        client.get_json(
            f"{EXTERNAL_PREFIX}/tasks",
            credential=TOKEN_A,
            params={"page": 1, "page_size": 5},
        )
    )
    assert result.ok is True
    assert result.payload == {"ok": True}
    assert captured[0].method == "GET"
    assert captured[0].url.path == f"{EXTERNAL_PREFIX}/tasks"
    assert dict(captured[0].url.params) == {"page": "1", "page_size": "5"}
    assert captured[0].headers["Authorization"] == f"Bearer {TOKEN_A}"
    assert TOKEN_A not in str(captured[0].url)

    for bad_path in (
        "/api/v1/tasks",
        f"{EXTERNAL_PREFIX}/tasks?user_id=other",
        f"{EXTERNAL_PREFIX}/tasks#fragment",
        "https://attacker.example/collect",
    ):
        with pytest.raises(ValueError):
            asyncio.run(client.get_json(bad_path, credential=TOKEN_A))


def test_daymark_agent_tools_are_registered_read_only_and_bounded(make_settings, fake_provider):
    with _harness(make_settings, fake_provider, lambda request: httpx.Response(404)) as (
        _client,
        app,
        _recorder,
    ):
        registry = app.state.registry
        names = [name for name in registry.names() if name.startswith("daymark_")]
    assert names == [
        "daymark_get_project",
        "daymark_get_task",
        "daymark_list_project_milestones",
        "daymark_list_projects",
        "daymark_list_tasks",
    ]
    for name in names:
        definition = registry.get(name).definition()
        assert definition.permission.value == "read_only"
        assert definition.requires_approval is False
        assert "Read-only" in definition.description
        assert "additionalProperties" not in definition.parameters.get("properties", {})
        input_schema = registry.get(name).input_model.model_json_schema()
        assert input_schema.get("additionalProperties") is False


def test_daymark_agent_tools_use_authenticated_owner_and_return_structured_data(
    make_settings, fake_provider
):
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/tasks"):
            return httpx.Response(
                200,
                json={"items": [task_payload()], "total": 1, "page": 1, "page_size": 5},
            )
        if path.endswith(f"/tasks/{TASK_ID}"):
            return httpx.Response(200, json=task_payload())
        if path.endswith("/projects"):
            return httpx.Response(
                200,
                json={"items": [project_payload()], "total": 1, "page": 1, "page_size": 5},
            )
        if path.endswith(f"/projects/{PROJECT_ID}"):
            return httpx.Response(200, json=project_payload())
        if path.endswith(f"/projects/{PROJECT_ID}/milestones"):
            return httpx.Response(
                200,
                json={"project_id": PROJECT_ID, "items": [milestone_payload()], "total": 1},
            )
        return httpx.Response(404)

    with _harness(make_settings, fake_provider, handler) as (client, app, recorder):
        user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
        _configure(client, TOKEN_A)
        executor: ToolExecutor = app.state.tool_executor

        list_tasks = asyncio.run(
            executor.execute(
                "daymark_list_tasks",
                {"page": 1, "page_size": 5, "status": "todo"},
                owner_scope=user_id,
            )
        )
        assert list_tasks.status == "success", list_tasks.error
        assert list_tasks.result is not None
        assert list_tasks.result.data["total"] == 1
        assert list_tasks.result.data["items"][0]["title"] == "Write report"
        assert TOKEN_A not in str(list_tasks.result.to_dict())

        get_task = asyncio.run(
            executor.execute(
                "daymark_get_task", {"task_id": TASK_ID}, owner_scope=user_id
            )
        )
        assert get_task.status == "success"
        assert get_task.result.data["id"] == TASK_ID

        list_projects = asyncio.run(
            executor.execute(
                "daymark_list_projects",
                {"page": 1, "page_size": 5},
                owner_scope=user_id,
            )
        )
        assert list_projects.status == "success"
        assert list_projects.result.data["items"][0]["id"] == PROJECT_ID
        assert "milestones" not in list_projects.result.data["items"][0]

        get_project = asyncio.run(
            executor.execute(
                "daymark_get_project",
                {"project_id": PROJECT_ID},
                owner_scope=user_id,
            )
        )
        assert get_project.status == "success"
        assert get_project.result.data["milestones"][0]["id"] == MILESTONE_ID

        milestones = asyncio.run(
            executor.execute(
                "daymark_list_project_milestones",
                {"project_id": PROJECT_ID},
                owner_scope=user_id,
            )
        )
        assert milestones.status == "success"
        assert milestones.result.data["items"][0]["title"] == "Beta"
        assert milestones.result.data["project_id"] == PROJECT_ID

        assert all(
            request.headers["Authorization"] == f"Bearer {TOKEN_A}"
            for request in recorder.requests
        )


def test_daymark_agent_tools_reject_invalid_arguments_and_missing_owner(
    make_settings, fake_provider
):
    with _harness(make_settings, fake_provider, lambda request: httpx.Response(200)) as (
        client,
        app,
        recorder,
    ):
        user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
        _configure(client)
        executor: ToolExecutor = app.state.tool_executor

        extra_owner = asyncio.run(
            executor.execute(
                "daymark_list_tasks",
                {"page": 1, "owner_scope": "another-user", "user_id": "another-user"},
                owner_scope=user_id,
            )
        )
        oversized = asyncio.run(
            executor.execute(
                "daymark_list_tasks",
                {"page": 1, "page_size": 26},
                owner_scope=user_id,
            )
        )
        bad_uuid = asyncio.run(
            executor.execute(
                "daymark_get_task", {"task_id": "not-a-uuid"}, owner_scope=user_id
            )
        )
        missing_owner = asyncio.run(
            executor.execute("daymark_list_tasks", {"page": 1, "page_size": 5})
        )
        wrong_owner_tool = asyncio.run(
            executor.execute(
                "daymark_get_project", {"task_id": TASK_ID}, owner_scope=user_id
            )
        )
    assert extra_owner.status == "invalid_arguments"
    assert oversized.status == "invalid_arguments"
    assert bad_uuid.status == "invalid_arguments"
    assert wrong_owner_tool.status == "invalid_arguments"
    assert missing_owner.status == "error"
    assert "authenticated owner context" in (missing_owner.error or "")
    assert recorder.requests == []


def test_daymark_agent_tools_handle_upstream_failures_safely(make_settings, fake_provider):
    with _harness(
        make_settings,
        fake_provider,
        lambda request: httpx.Response(
            401,
            json={"error": {"code": "invalid_credentials", "message": "secret upstream"}},
        ),
    ) as (client, app, recorder):
        user_id = client.get("/api/v1/auth/me").json()["user"]["id"]
        _configure(client)
        record = asyncio.run(
            app.state.tool_executor.execute(
                "daymark_list_tasks", {"page": 1}, owner_scope=user_id
            )
        )
    assert record.status == "error"
    assert record.error is not None
    assert "rejected" in record.error.lower()
    assert TOKEN_A not in record.error
    assert "secret upstream" not in record.error
    assert len(recorder.requests) == 1


def test_daymark_agent_tools_enforce_owner_isolation(make_settings, fake_provider):
    def handler(request: httpx.Request) -> httpx.Response:
        title = (
            "A task"
            if request.headers["Authorization"] == f"Bearer {TOKEN_A}"
            else "B task"
        )
        return httpx.Response(
            200,
            json={"items": [task_payload(title=title)], "total": 1, "page": 1, "page_size": 10},
        )

    with _harness(make_settings, fake_provider, handler) as (client_a, app, recorder):
        user_a_id = client_a.get("/api/v1/auth/me").json()["user"]["id"]
        _configure(client_a, TOKEN_A)
        create_user_direct(app, email="second@example.com", password=TEST_PASSWORD)
        client_b = TestClient(app)
        try:
            login_client_account(
                client_b, email="second@example.com", password=TEST_PASSWORD
            )
            user_b_id = client_b.get("/api/v1/auth/me").json()["user"]["id"]
            _configure(client_b, TOKEN_B)
            executor: ToolExecutor = app.state.tool_executor
            a_record = asyncio.run(
                executor.execute(
                    "daymark_list_tasks",
                    {"page": 1},
                    owner_scope=user_a_id,
                )
            )
            b_record = asyncio.run(
                executor.execute(
                    "daymark_list_tasks",
                    {"page": 1},
                    owner_scope=user_b_id,
                )
            )
            assert a_record.status == "success"
            assert b_record.status == "success"
            assert a_record.result.data["items"][0]["title"] == "A task"
            assert b_record.result.data["items"][0]["title"] == "B task"
            assert [request.headers["Authorization"] for request in recorder.requests] == [
                f"Bearer {TOKEN_A}",
                f"Bearer {TOKEN_B}",
            ]
        finally:
            client_b.close()


class ScriptedAgentProvider:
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


def test_chat_agent_runtime_passes_authenticated_owner_to_daymark_tools(
    make_settings,
):
    call = ProviderToolCall(
        id="call_daymark",
        name="daymark_list_tasks",
        arguments={"page": 1, "page_size": 5},
    )
    provider = ScriptedAgentProvider(
        [
            [ProviderChunk(tool_calls=(call,))],
            [ProviderChunk(content="You have one task.")],
        ]
    )
    settings = _make_settings(make_settings)
    recorder = Recorder(
        lambda request: httpx.Response(
            200,
            json={
                "items": [task_payload()],
                "total": 1,
                "page": 1,
                "page_size": 5,
            },
        )
    )
    http_client = DaymarkHttpClient(
        base_url="https://daymark.example.test",
        environment="development",
        transport=httpx.MockTransport(recorder),
    )
    app = create_app(
        settings=settings,
        provider=provider,
        daymark_http_client=http_client,
    )
    with authenticated_client(app) as client:
        _configure(client, TOKEN_A)
        conversation_id = client.post(
            "/api/v1/conversations", json={"title": "DAYMARK"}
        ).json()["id"]
        response = client.post(
            f"/api/v1/conversations/{conversation_id}/messages",
            json={"content": "What are my DAYMARK tasks?"},
        )
        assert response.status_code == 200
        events = parse_sse(response.text)
        names = [name for name, _data in events]
        assert "tool_result" in names
        result_event = next(data for name, data in events if name == "tool_result")
        assert result_event["tool_name"] == "daymark_list_tasks"
        assert result_event["result"]["data"]["items"][0]["title"] == "Write report"
        assert recorder.requests[-1].headers["Authorization"] == f"Bearer {TOKEN_A}"
        assert TOKEN_A not in response.text
        assert "daymark_list_tasks" in [
            spec.name for spec in provider.tool_offers[0]
        ]
