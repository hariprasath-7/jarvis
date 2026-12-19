from __future__ import annotations

from datetime import UTC, datetime, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import Tool, ToolExecutionError, ToolPermission, ToolResult

_UTC_ALIASES = {"UTC", "GMT", "Z", "UCT", "ETC/UTC", "ETC/GMT"}


def _resolve_timezone(name: str) -> tzinfo:
    if name.upper() in _UTC_ALIASES:
        return UTC
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(
            f"Unknown timezone '{name}', or the system timezone database is unavailable. "
            "Use UTC or omit the timezone."
        ) from exc


class DateTimeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    timezone_name: str | None = Field(
        default=None,
        max_length=64,
        description=(
            "Optional timezone name such as UTC (or an IANA name such as Asia/Kolkata when the "
            "system timezone database is available). Defaults to the local timezone."
        ),
    )

    @field_validator("timezone_name")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        _resolve_timezone(cleaned)
        return cleaned


class DateTimeTool(Tool):
    name = "current_datetime"
    description = (
        "Get the current date, time, timezone, and UTC information. Optionally accepts UTC or "
        "an IANA timezone name when available on the system."
    )
    input_model = DateTimeInput
    permission = ToolPermission.READ_ONLY
    requires_approval = False
    timeout_seconds = 2.0

    async def execute(self, arguments: BaseModel) -> ToolResult:
        if not isinstance(arguments, DateTimeInput):
            raise ToolExecutionError("Invalid date/time arguments.")
        now_utc = datetime.now(UTC)
        try:
            if arguments.timezone_name:
                tz = _resolve_timezone(arguments.timezone_name)
                local = now_utc.astimezone(tz)
                timezone_label = arguments.timezone_name
            else:
                local = now_utc.astimezone()
                timezone_label = local.tzname() or "local"
        except Exception as exc:
            raise ToolExecutionError("Could not resolve the requested timezone.") from exc
        utc_offset = local.strftime("%z") or "+0000"
        formatted_offset = f"{utc_offset[:3]}:{utc_offset[3:]}"
        data = {
            "utc_iso": now_utc.isoformat(),
            "local_iso": local.isoformat(),
            "date": local.date().isoformat(),
            "time": local.strftime("%H:%M:%S"),
            "timezone": timezone_label,
            "utc_offset": formatted_offset,
            "weekday": local.strftime("%A"),
            "utc_date": now_utc.date().isoformat(),
            "utc_time": now_utc.strftime("%H:%M:%S"),
        }
        content = (
            f"Current local time: {local.strftime('%Y-%m-%d %H:%M:%S %Z')} "
            f"({timezone_label}, UTC{formatted_offset}). "
            f"UTC: {now_utc.strftime('%Y-%m-%d %H:%M:%S')} UTC."
        )
        return ToolResult(ok=True, content=content, data=data)
