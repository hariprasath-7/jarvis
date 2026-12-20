from __future__ import annotations

from collections.abc import Mapping
from uuid import UUID

from pydantic import BaseModel, ValidationError

from ...config import Settings
from ...database import Database
from ...errors import (
    AppError,
    DaymarkAccountDisabledError,
    DaymarkCredentialRejectedError,
    DaymarkInsufficientScopeError,
    DaymarkInvalidResponseError,
    DaymarkRateLimitedError,
    DaymarkResourceNotFoundError,
    DaymarkUnavailableError,
    DaymarkUnexpectedResponseError,
    IntegrationConfigurationError,
    IntegrationNotConfiguredError,
)
from ..credentials.crypto import CredentialCipher, CredentialDecryptionError
from ..credentials.store import CredentialMetadata, CredentialStore
from .client import DaymarkHttpClient, DaymarkHttpResult
from .schemas import (
    DEFAULT_DAYMARK_PAGE_SIZE,
    MAX_DAYMARK_PAGE_SIZE,
    DaymarkConnectionState,
    DaymarkIntegrationStatus,
    DaymarkMilestoneList,
    DaymarkProject,
    DaymarkProjectList,
    DaymarkProjectMilestone,
    DaymarkTask,
    DaymarkTaskList,
    normalize_daymark_credential,
)

PROVIDER = "daymark"
REQUIRED_SCOPE = "daymark:read"

TASKS_PATH = "/api/v1/integrations/external/tasks"
PROJECTS_PATH = "/api/v1/integrations/external/projects"


def _validated_id(value: str, *, field: str) -> str:
    try:
        return str(UUID(str(value)))
    except (ValueError, AttributeError, TypeError) as exc:
        raise AppError(
            f"Invalid {field}.",
            code="validation_error",
            status_code=422,
        ) from exc


def _validated_pagination(page: int, page_size: int) -> tuple[int, int]:
    if isinstance(page, bool) or not isinstance(page, int) or page < 1:
        raise AppError("page must be a positive integer.", code="validation_error", status_code=422)
    if (
        isinstance(page_size, bool)
        or not isinstance(page_size, int)
        or page_size < 1
        or page_size > MAX_DAYMARK_PAGE_SIZE
    ):
        raise AppError(
            f"page_size must be between 1 and {MAX_DAYMARK_PAGE_SIZE}.",
            code="validation_error",
            status_code=422,
        )
    return page, page_size


def _params(**values: str | int | None) -> dict[str, str | int]:
    return {key: value for key, value in values.items() if value is not None}

_STATUS_MESSAGES: dict[str, str] = {
    "configured": (
        "DAYMARK credential is saved but not yet validated. Validate the connection to confirm "
        "DAYMARK accepts it."
    ),
    "connected": "Connected to DAYMARK with read-only access.",
    "invalid_credentials": (
        "DAYMARK rejected the credential (invalid, expired, or revoked). Replace it with a new "
        "read-only credential from DAYMARK."
    ),
    "insufficient_scope": (
        "The credential is missing the daymark:read scope required for read-only access."
    ),
    "account_disabled": (
        "The DAYMARK account associated with this credential is disabled."
    ),
    "unavailable": (
        "DAYMARK is unavailable right now. JARVIS did not retry automatically; try again later."
    ),
    "error": (
        "DAYMARK connection validation failed. Check the credential and the DAYMARK API URL."
    ),
}

_ALLOWED_STATES = {
    "configured",
    "connected",
    "invalid_credentials",
    "insufficient_scope",
    "account_disabled",
    "unavailable",
    "error",
}


class DaymarkIntegrationService:
    """Read-only DAYMARK connector foundation.

    Owns credential encryption/persistence orchestration, real connection
    validation against DAYMARK's documented external API, and safe status
    reporting. No write operations or DAYMARK data-retrieval tools exist here.
    """

    provider = PROVIDER

    def __init__(
        self,
        db: Database,
        settings: Settings,
        http_client: DaymarkHttpClient | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._http = http_client or DaymarkHttpClient(
            base_url=settings.daymark_api_base_url,
            environment=settings.env,
            connect_timeout_seconds=settings.daymark_connect_timeout_seconds,
            request_timeout_seconds=settings.daymark_request_timeout_seconds,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    def _cipher(self) -> CredentialCipher:
        return CredentialCipher.from_encoded_key(
            self._settings.daymark_credential_encryption_key
        )

    def _cipher_or_none(self) -> CredentialCipher | None:
        try:
            return self._cipher()
        except IntegrationConfigurationError:
            return None

    def _get_metadata(self, owner_scope: str) -> CredentialMetadata | None:
        with self._db.session() as session:
            return CredentialStore(session).get_metadata(owner_scope, PROVIDER)

    def status(self, owner_scope: str) -> DaymarkIntegrationStatus:
        metadata = self._get_metadata(owner_scope)
        storage_ready = self._cipher_or_none() is not None
        if metadata is None:
            message = (
                "DAYMARK is not connected. Add a read-only DAYMARK integration credential to "
                "connect."
                if storage_ready
                else (
                    "DAYMARK is not connected. JARVIS credential encryption is not configured, "
                    "so credentials cannot be saved yet."
                )
            )
            return DaymarkIntegrationStatus(
                status="not_configured",
                connected=False,
                credential_configured=False,
                credential_storage_ready=storage_ready,
                message=message,
            )

        if not storage_ready:
            return DaymarkIntegrationStatus(
                status="error",
                connected=False,
                credential_configured=True,
                credential_storage_ready=False,
                last_validated_at=metadata.last_validated_at,
                last_validation_attempt_at=metadata.last_validation_attempt_at,
                last_error_category="configuration_error",
                message=(
                    "A DAYMARK credential is configured, but JARVIS credential encryption is "
                    "not configured correctly. The connector is disabled until it is fixed."
                ),
            )

        persisted_state = metadata.last_validation_status or "configured"
        state: DaymarkConnectionState = (
            persisted_state if persisted_state in _ALLOWED_STATES else "error"
        )
        return DaymarkIntegrationStatus(
            status=state,
            connected=state == "connected",
            credential_configured=True,
            credential_storage_ready=True,
            last_validated_at=metadata.last_validated_at,
            last_validation_attempt_at=metadata.last_validation_attempt_at,
            last_error_category=None if state == "configured" else metadata.last_error_category,
            retry_after_seconds=metadata.last_retry_after_seconds,
            message=_STATUS_MESSAGES[state],
        )

    def configure_credential(
        self, owner_scope: str, credential: str
    ) -> DaymarkIntegrationStatus:
        try:
            cleaned = normalize_daymark_credential(credential)
        except ValueError as exc:
            raise AppError(
                str(exc),
                code="validation_error",
                status_code=422,
            ) from exc
        cipher = self._cipher()
        encrypted = cipher.encrypt(cleaned)
        with self._db.session() as session:
            CredentialStore(session).save(
                owner_scope,
                PROVIDER,
                encrypted_credential=encrypted,
                scopes=[REQUIRED_SCOPE],
            )
        return self.status(owner_scope)

    def disconnect(self, owner_scope: str) -> None:
        with self._db.session() as session:
            CredentialStore(session).delete(owner_scope, PROVIDER)

    async def validate(self, owner_scope: str) -> DaymarkIntegrationStatus:
        with self._db.session() as session:
            encrypted = CredentialStore(session).get_encrypted(owner_scope, PROVIDER)
        if encrypted is None:
            raise IntegrationNotConfiguredError("DAYMARK credential is not configured.")

        cipher = self._cipher()
        try:
            credential = cipher.decrypt(encrypted)
        except CredentialDecryptionError:
            with self._db.session() as session:
                CredentialStore(session).update_validation(
                    owner_scope,
                    PROVIDER,
                    status="error",
                    error_category="credential_unreadable",
                    retry_after_seconds=None,
                    succeeded=False,
                )
            return self.status(owner_scope)

        result = await self._http.validate_connection(credential)
        succeeded = result.status == "connected"
        with self._db.session() as session:
            CredentialStore(session).update_validation(
                owner_scope,
                PROVIDER,
                status=result.status,
                error_category=None if succeeded else result.error_category,
                retry_after_seconds=result.retry_after_seconds if not succeeded else None,
                succeeded=succeeded,
            )
        return self.status(owner_scope)

    def _stored_credential(self, owner_scope: str) -> str:
        with self._db.session() as session:
            encrypted = CredentialStore(session).get_encrypted(owner_scope, PROVIDER)
        if encrypted is None:
            raise IntegrationNotConfiguredError("DAYMARK credential is not configured.")
        cipher = self._cipher()
        try:
            return cipher.decrypt(encrypted)
        except CredentialDecryptionError as exc:
            raise IntegrationConfigurationError(
                "The stored DAYMARK credential could not be decrypted. Replace it with a new "
                "read-only credential."
            ) from exc

    def _record_auth_failure(self, owner_scope: str, category: str) -> None:
        state_by_category = {
            "invalid_credentials": "invalid_credentials",
            "insufficient_scope": "insufficient_scope",
            "account_disabled": "account_disabled",
        }
        status = state_by_category.get(category)
        if status is None:
            return
        with self._db.session() as session:
            CredentialStore(session).update_validation(
                owner_scope,
                PROVIDER,
                status=status,
                error_category=category,
                retry_after_seconds=None,
                succeeded=False,
            )

    def _raise_for_result(self, owner_scope: str, result: DaymarkHttpResult) -> object:
        if result.ok:
            assert result.payload is not None
            return result.payload

        category = result.error_category or "unexpected_status"
        if category == "invalid_credentials":
            self._record_auth_failure(owner_scope, category)
            raise DaymarkCredentialRejectedError()
        if category == "insufficient_scope":
            self._record_auth_failure(owner_scope, category)
            raise DaymarkInsufficientScopeError()
        if category == "account_disabled":
            self._record_auth_failure(owner_scope, category)
            raise DaymarkAccountDisabledError()
        if category == "not_found":
            raise DaymarkResourceNotFoundError()
        if category == "rate_limited":
            raise DaymarkRateLimitedError(result.retry_after_seconds)
        if category in {"network_unavailable", "timeout", "remote_server_error"}:
            raise DaymarkUnavailableError(category)
        if category in {"invalid_response", "response_too_large"}:
            raise DaymarkInvalidResponseError()
        raise DaymarkUnexpectedResponseError(category)

    async def _fetch(
        self,
        owner_scope: str,
        path: str,
        *,
        params: Mapping[str, str | int] | None = None,
    ) -> dict:
        credential = self._stored_credential(owner_scope)
        result = await self._http.get_json(path, credential=credential, params=params)
        payload = self._raise_for_result(owner_scope, result)
        if not isinstance(payload, dict):
            raise DaymarkInvalidResponseError()
        return payload

    @staticmethod
    def _parse(model_type: type[BaseModel], payload: object) -> BaseModel:
        try:
            return model_type.model_validate(payload)
        except ValidationError as exc:
            raise DaymarkInvalidResponseError() from exc

    async def list_tasks(
        self,
        owner_scope: str,
        *,
        page: int = 1,
        page_size: int = DEFAULT_DAYMARK_PAGE_SIZE,
        search: str | None = None,
        status: str | None = None,
        priority: str | None = None,
        project_id: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> DaymarkTaskList:
        page, page_size = _validated_pagination(page, page_size)
        project_value = (
            _validated_id(project_id, field="project_id") if project_id is not None else None
        )
        payload = await self._fetch(
            owner_scope,
            TASKS_PATH,
            params=_params(
                page=page,
                page_size=page_size,
                search=search,
                status=status,
                priority=priority,
                project_id=project_value,
                sort_by=sort_by,
                sort_order=sort_order,
            ),
        )
        result = self._parse(DaymarkTaskList, payload)
        assert isinstance(result, DaymarkTaskList)
        if result.page != page or result.page_size != page_size:
            raise DaymarkInvalidResponseError()
        return result

    async def get_task(self, owner_scope: str, task_id: str) -> DaymarkTask:
        safe_id = _validated_id(task_id, field="task_id")
        payload = await self._fetch(owner_scope, f"{TASKS_PATH}/{safe_id}")
        result = self._parse(DaymarkTask, payload)
        assert isinstance(result, DaymarkTask)
        return result

    async def list_projects(
        self,
        owner_scope: str,
        *,
        page: int = 1,
        page_size: int = DEFAULT_DAYMARK_PAGE_SIZE,
        search: str | None = None,
        status: str | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ) -> DaymarkProjectList:
        page, page_size = _validated_pagination(page, page_size)
        payload = await self._fetch(
            owner_scope,
            PROJECTS_PATH,
            params=_params(
                page=page,
                page_size=page_size,
                search=search,
                status=status,
                sort_by=sort_by,
                sort_order=sort_order,
            ),
        )
        result = self._parse(DaymarkProjectList, payload)
        assert isinstance(result, DaymarkProjectList)
        if result.page != page or result.page_size != page_size:
            raise DaymarkInvalidResponseError()
        return result

    async def get_project(self, owner_scope: str, project_id: str) -> DaymarkProject:
        safe_id = _validated_id(project_id, field="project_id")
        payload = await self._fetch(owner_scope, f"{PROJECTS_PATH}/{safe_id}")
        result = self._parse(DaymarkProject, payload)
        assert isinstance(result, DaymarkProject)
        return result

    async def list_project_milestones(
        self, owner_scope: str, project_id: str
    ) -> DaymarkMilestoneList:
        safe_id = _validated_id(project_id, field="project_id")
        payload = await self._fetch(owner_scope, f"{PROJECTS_PATH}/{safe_id}/milestones")
        result = self._parse(DaymarkMilestoneList, payload)
        assert isinstance(result, DaymarkMilestoneList)
        if str(result.project_id) != safe_id:
            raise DaymarkInvalidResponseError()
        return result

    async def get_project_milestone(
        self, owner_scope: str, project_id: str, milestone_id: str
    ) -> DaymarkProjectMilestone:
        safe_project_id = _validated_id(project_id, field="project_id")
        safe_milestone_id = _validated_id(milestone_id, field="milestone_id")
        payload = await self._fetch(
            owner_scope,
            f"{PROJECTS_PATH}/{safe_project_id}/milestones/{safe_milestone_id}",
        )
        result = self._parse(DaymarkProjectMilestone, payload)
        assert isinstance(result, DaymarkProjectMilestone)
        if str(result.project_id) != safe_project_id or str(result.id) != safe_milestone_id:
            raise DaymarkInvalidResponseError()
        return result
