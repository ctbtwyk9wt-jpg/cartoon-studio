"""Cartoon Studio FastAPI application entrypoint."""

from __future__ import annotations

import logging
import os
import threading
import webbrowser
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles

from app import db
from app.auth import auth_status
from app.auth_middleware import WriteAuthMiddleware
from app.config import STATIC_DIR, get_settings
from app.demo_seed import seed_demo_workspace
from app.errors import register_exception_handlers
from app.logging_config import configure_logging
from app.middleware import RequestContextMiddleware
from app.rate_limit import ExpensiveRouteRateLimitMiddleware
from app.routes_agents import router as agents_router
from app.routes_health import router as health_router
from app.routes_studio import router as studio_router

logger = logging.getLogger("cartoon_studio")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    settings = get_settings()
    if settings.app_env == "production" and not settings.database_url:
        logger.warning("DATABASE_URL is unset; falling back to SQLite for this process")
    try:
        db.init_db()
        if settings.app_env != "test":
            seed_demo_workspace()
    except Exception:
        logger.exception("studio_startup_degraded")
        if settings.database_url:
            os.environ["DATABASE_URL"] = ""
            from app.config import reload_settings

            reload_settings()
            db.dispose_engines()
            try:
                db.init_db()
                if settings.app_env != "test":
                    seed_demo_workspace()
            except Exception:
                logger.exception("studio_sqlite_fallback_failed")
    logger.info("application_started", extra={"path": settings.app_env})
    try:
        yield
    finally:
        db.dispose_engines()
        logger.info("application_stopped")


app = FastAPI(title="Cartoon Studio", version="2.1.0", lifespan=lifespan)
app.add_middleware(RequestContextMiddleware)
app.add_middleware(ExpensiveRouteRateLimitMiddleware)
app.add_middleware(WriteAuthMiddleware)


@app.get("/api/auth/status")
def api_auth_status(request: Request) -> dict[str, object]:
    return auth_status(request)


register_exception_handlers(app)
app.include_router(health_router)
app.include_router(studio_router)
app.include_router(agents_router)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    import uvicorn

    url = f"http://{host}:{port}"
    print(f"Cartoon Studio is running at {url}")
    print("Keep this window open while you work in the browser.")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    settings = get_settings()
    run_server(host="127.0.0.1", port=8765, open_browser=settings.open_browser)
