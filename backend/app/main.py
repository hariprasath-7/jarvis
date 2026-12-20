from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .agent.runtime import AgentRuntime
from .api.auth_routes import router as auth_router
from .api.routes import router
from .config import Settings, get_settings
from .database import Database
from .errors import AppError, error_envelope
from .integrations.daymark import DaymarkHttpClient, DaymarkIntegrationService
from .providers.base import ModelProvider
from .providers.ollama import OllamaProvider
from .rate_limit import InMemoryRateLimiter
from .tools import ToolExecutor, ToolRegistry, build_default_registry

logger = logging.getLogger("jarvis")


def build_provider(settings: Settings) -> ModelProvider:
    # Only the local Ollama adapter exists in Phase 1. Never select a cloud
    # provider silently, even if cloud variables are present.
    return OllamaProvider(
        base_url=settings.ollama_base_url,
        model=settings.ollama_model,
        timeout_seconds=settings.ollama_timeout_seconds,
    )


def _http_error_code(status_code: int) -> str:
    return {
        400: "bad_request",
        401: "unauthorized",
        403: "forbidden",
        404: "not_found",
        405: "method_not_allowed",
        409: "conflict",
        413: "payload_too_large",
        422: "validation_error",
        429: "rate_limited",
        503: "provider_unavailable",
    }.get(status_code, "internal_error" if status_code >= 500 else "request_error")


def create_app(
    settings: Settings | None = None,
    provider: ModelProvider | None = None,
    registry: ToolRegistry | None = None,
    runtime: AgentRuntime | None = None,
    daymark_http_client: DaymarkHttpClient | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    database = Database(app_settings.database_url)
    database.create_schema()
    active_provider = provider or build_provider(app_settings)
    daymark_integration = DaymarkIntegrationService(
        database, app_settings, http_client=daymark_http_client
    )
    tool_registry = registry or build_default_registry(daymark_service=daymark_integration)
    tool_executor = ToolExecutor(tool_registry)
    agent_runtime = runtime or AgentRuntime(
        tool_registry,
        tool_executor,
        max_tool_calls=app_settings.agent_max_tool_calls,
        max_iterations=app_settings.agent_max_iterations,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            await daymark_integration.aclose()
            database.dispose()

    app = FastAPI(
        title="JARVIS",
        version="0.1.0",
        description="Local-first personal AI assistant API",
        lifespan=lifespan,
    )
    app.state.settings = app_settings
    app.state.db = database
    app.state.provider = active_provider
    app.state.registry = tool_registry
    app.state.tool_executor = tool_executor
    app.state.agent_runtime = agent_runtime
    app.state.daymark_integration = daymark_integration
    app.state.auth_rate_limiter = InMemoryRateLimiter()

    origins = app_settings.cors_origin_list
    if origins:
        if any(origin == "*" for origin in origins):
            raise ValueError(
                "JARVIS_CORS_ORIGINS must list explicit origins; wildcard is not allowed "
                "with credentialed requests."
            )
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Content-Type", "Accept", "X-CSRF-Token"],
        )

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(exc.code, exc.message, exc.details),
            headers=exc.headers or None,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        safe_errors = [
            {
                "loc": [str(part) for part in error.get("loc", [])],
                "msg": str(error.get("msg", "Invalid value")),
                "type": str(error.get("type", "validation_error")),
            }
            for error in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=error_envelope(
                "validation_error",
                "Request validation failed.",
                {"errors": safe_errors},
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) and exc.detail else "Request failed."
        if exc.status_code == 404:
            message = "Not found."
        return JSONResponse(
            status_code=exc.status_code,
            content=error_envelope(_http_error_code(exc.status_code), message),
        )

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled request error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=error_envelope("internal_error", "An unexpected error occurred."),
        )

    app.include_router(auth_router)
    app.include_router(router)
    return app


app = create_app()
