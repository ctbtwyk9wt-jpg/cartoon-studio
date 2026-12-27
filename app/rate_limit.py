"""Simple in-memory rate limits for expensive studio and agent routes."""

from __future__ import annotations

import time
from collections import defaultdict, deque
from threading import Lock

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.config import get_settings

_EXPENSIVE_PREFIXES = (
    "/api/agents/chat",
    "/api/agents/projects/",
)
_WINDOW_SEC = 60.0
_MAX_HITS = 20

_LOCK = Lock()
_HITS: dict[str, deque[float]] = defaultdict(deque)


def _is_expensive(path: str, method: str) -> bool:
    if method != "POST":
        return False
    if path.endswith("/render") or path.endswith("/generate-script"):
        return True
    return path.startswith(_EXPENSIVE_PREFIXES) and (path.endswith("/run") or path == "/api/agents/chat")


def reset_rate_limits() -> None:
    with _LOCK:
        _HITS.clear()


class ExpensiveRouteRateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        settings = get_settings()
        if settings.app_env == "test" or not _is_expensive(request.url.path, request.method):
            return await call_next(request)

        client = request.client.host if request.client else "unknown"
        key = f"{client}:{request.url.path}"
        now = time.monotonic()
        with _LOCK:
            bucket = _HITS[key]
            while bucket and now - bucket[0] > _WINDOW_SEC:
                bucket.popleft()
            if len(bucket) >= _MAX_HITS:
                return JSONResponse(
                    status_code=429,
                    content={
                        "detail": "Too many requests. Wait a minute and try again.",
                        "error": {"code": "rate_limited", "message": "Too many requests. Wait a minute and try again."},
                    },
                )
            bucket.append(now)
        return await call_next(request)
