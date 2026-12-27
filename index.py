"""Hosted entrypoint that re-exports the FastAPI application."""

from app.main import app

__all__ = ["app"]
