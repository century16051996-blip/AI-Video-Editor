from __future__ import annotations

from fastapi import FastAPI

from .config import settings
from .providers.registry import get_provider
from .quota import usage

app = FastAPI(title="AI Service", version="0.1.0")


@app.get("/")
def root() -> dict:
    return {"name": app.title, "docs": "/docs", "health": "/health"}


@app.get("/health")
def health() -> dict:
    provider = get_provider()
    return {
        "status": "ok",
        "provider": getattr(provider, "name", "unknown"),
        "configured": settings.provider != "none",
        "dry_run": settings.dry_run,
        "api_key_present": bool(settings.api_key),  # không trả key
    }


@app.get("/usage")
def get_usage() -> dict:
    return usage.summary()
