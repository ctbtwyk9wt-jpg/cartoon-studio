"""Reject unauthenticated mutating requests while leaving demo reads public."""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.auth import request_can_write

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


class WriteAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        if request.method.upper() in _SAFE_METHODS or request_can_write(request):
            return await call_next(request)
        return JSONResponse(
            status_code=401,
            content={
                "detail": "Sign in to edit this demo.",
                "error": {
                    "code": "unauthorized",
                    "message": "Sign in to edit this demo.",
                    "request_id": getattr(request.state, "request_id", None),
                },
            },
        )
