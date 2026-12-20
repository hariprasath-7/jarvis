from __future__ import annotations

from fastapi.testclient import TestClient

from app.tools import build_default_registry


def test_daymark_status_endpoint_reports_read_only_not_configured_state(client: TestClient):
    response = client.get("/api/v1/integrations/daymark/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "daymark"
    assert payload["display_name"] == "DAYMARK"
    assert payload["status"] == "not_configured"
    assert payload["read_only"] is True
    assert payload["connected"] is False
    assert payload["credential_configured"] is False
    assert payload["contract_verified"] is True
    assert payload["credential_storage_ready"] is False
    assert payload["supported_capabilities"] == [
        "tasks:read",
        "projects:read",
        "milestones:read",
    ]
    assert payload["missing_prerequisites"] == []
    assert "not connected" in payload["message"].lower()
    # Without an encryption key configured, status must not claim storage is ready.
    assert "encryption" in payload["message"].lower()


def test_daymark_status_exposes_no_credentials_or_secret_fields(client: TestClient):
    payload = client.get("/api/v1/integrations/daymark/status").json()
    text = str(payload).lower()
    for forbidden in (
        "api_key",
        "access_token",
        "refresh_token",
        "password",
        "authorization",
        "encrypted_credential",
        "ciphertext",
    ):
        assert forbidden not in text


def test_daymark_retrieval_routes_exist_and_no_write_routes_or_fake_tools(client: TestClient):
    # Retrieval endpoints exist but require a configured credential (not connected here).
    for path in (
        "/api/v1/integrations/daymark/tasks",
        "/api/v1/integrations/daymark/projects",
    ):
        response = client.get(path)
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "integration_not_configured"
        assert client.post(path).status_code == 405
    for path in (
        "/api/v1/integrations/daymark/connect",
        "/api/v1/integrations/daymark/disconnect",
    ):
        assert client.get(path).status_code == 404
    assert client.post("/api/v1/integrations/daymark/connect").status_code == 404

    # The standalone default registry has no service-bound DAYMARK tools; the app registry
    # registers only the five read-only DAYMARK retrieval tools.
    assert not any(name.startswith("daymark_") for name in build_default_registry().names())
    app_registry = client.app.state.registry
    daymark_names = [name for name in app_registry.names() if name.startswith("daymark_")]
    assert daymark_names == [
        "daymark_get_project",
        "daymark_get_task",
        "daymark_list_project_milestones",
        "daymark_list_projects",
        "daymark_list_tasks",
    ]
    for definition in app_registry.definitions():
        if definition.name.startswith("daymark_"):
            assert definition.permission.value == "read_only"
            assert definition.requires_approval is False
