"""Server-side write authentication for the public read-only demo."""

from __future__ import annotations

import hmac
import os
from typing import Any

from fastapi import HTTPException, Request

from app.config import get_settings

_JWK_CLIENTS: dict[str, Any] = {}


def _published() -> bool:
    return bool(os.getenv("CURSOR_APP_ID", "").strip() or os.getenv("VERCEL", "").strip())


def write_token() -> str:
    return os.getenv("STUDIO_WRITE_TOKEN", "").strip()


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.headers.get("x-studio-write-token", "").strip()


def _token_matches(candidate: str, expected: str) -> bool:
    if not candidate or not expected:
        return False
    return hmac.compare_digest(
        hmac.new(b"studio-write", candidate.encode("utf-8"), "sha256").digest(),
        hmac.new(b"studio-write", expected.encode("utf-8"), "sha256").digest(),
    )


def _identity_token(request: Request) -> str:
    return (request.headers.get("x-cursor-identity-v2") or request.headers.get("x-cursor-identity") or "").strip()


def _jwk_client(issuer: str) -> Any:
    from jwt import PyJWKClient

    client = _JWK_CLIENTS.get(issuer)
    if client is None:
        client = PyJWKClient(issuer.rstrip("/") + "/keys")
        _JWK_CLIENTS[issuer] = client
    return client


def identity_is_verified(request: Request) -> bool:
    token = _identity_token(request)
    app_id = os.getenv("CURSOR_APP_ID", "").strip()
    issuer = os.getenv("CURSOR_APP_IDENTITY_ISSUER", "").strip()
    if not token or not app_id or not issuer:
        return False
    try:
        import jwt

        signing_key = _jwk_client(issuer).get_signing_key_from_jwt(token)
        jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            audience=app_id,
            issuer=issuer,
        )
        return True
    except Exception:
        return False


def request_can_write(request: Request) -> bool:
    if identity_is_verified(request):
        return True
    expected = write_token()
    if expected and _token_matches(_bearer_token(request), expected):
        return True
    if _identity_token(request):
        return False
    if _published() or get_settings().app_env == "test" or expected:
        return False
    return True


def require_write_access(request: Request) -> None:
    if not request_can_write(request):
        raise HTTPException(status_code=401, detail="Sign in to edit this demo.")


def auth_status(request: Request) -> dict[str, Any]:
    can_write = request_can_write(request)
    return {
        "authenticated": can_write,
        "demo_mode": not can_write,
        "can_write": can_write,
    }
