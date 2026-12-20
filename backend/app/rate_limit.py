from __future__ import annotations

import math
import threading
import time
from collections import deque

from fastapi import Request

from .config import Settings
from .errors import RateLimitedError


class InMemoryRateLimiter:
    """Bounded in-process sliding-window limiter for authentication endpoints.

    State is per-process and reset on restart. It is intentionally small and
    dependency-free for the current single-node deployment; multi-worker or
    multi-instance deployments need a shared store (for example a reverse-proxy
    limit or a shared cache) because limits are not shared across processes.
    Keys are capped to bound memory use; stale windows are pruned lazily.
    """

    def __init__(self, max_keys: int = 10_000) -> None:
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()
        self._max_keys = max_keys

    def check(self, key: str, *, limit: int, window_seconds: int) -> int | None:
        """Record an attempt, or return Retry-After seconds when limited."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            events = self._events.get(key)
            if events is None:
                events = deque()
                self._events[key] = events
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= limit:
                retry_after = max(1, math.ceil(events[0] + window_seconds - now))
                return retry_after
            events.append(now)
            if len(self._events) > self._max_keys:
                self._evict(cutoff)
            return None

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()

    def _evict(self, cutoff: float) -> None:
        for stale_key in [k for k, v in self._events.items() if not v or v[-1] <= cutoff]:
            self._events.pop(stale_key, None)
        while len(self._events) > self._max_keys:
            self._events.pop(next(iter(self._events)), None)


def rate_limit_key(request: Request, scope: str) -> str:
    """Key by operation + direct peer address (never trust forwarded headers)."""
    host = request.client.host if request.client else "unknown"
    return f"{scope}:{host}"


def enforce_rate_limit(
    request: Request,
    settings: Settings,
    *,
    scope: str,
    limit: int,
) -> str:
    key = rate_limit_key(request, scope)
    limiter: InMemoryRateLimiter = request.app.state.auth_rate_limiter
    retry_after = limiter.check(
        key,
        limit=limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if retry_after is not None:
        raise RateLimitedError(retry_after)
    return key
