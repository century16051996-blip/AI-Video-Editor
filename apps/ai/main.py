from __future__ import annotations

import base64
from dataclasses import asdict

from fastapi import FastAPI, HTTPException

from .config import settings
from .providers.disabled import AIProviderDisabled
from .providers.registry import get_provider
from .quota import usage
from .schemas import CaptionRequest, EmbedRequest, TranscribeRequest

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


@app.post("/ai/caption")
def caption(body: CaptionRequest) -> dict:
    images = [base64.b64decode(value) for value in body.images_base64]

    def run(provider):  # type: ignore[no-untyped-def]
        result = provider.caption(images, body.prompt)
        usage.record(provider.name, "caption", result.tokens_in, result.tokens_out)
        return result

    provider = get_provider()
    if isinstance(provider, AIProviderDisabled):
        raise HTTPException(503, detail=str(provider._disabled()))
    try:
        return asdict(run(provider))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(502, detail=f"{type(exc).__name__}: {exc}") from exc


@app.post("/ai/transcribe")
def transcribe(body: TranscribeRequest) -> dict:
    def run(provider):  # type: ignore[no-untyped-def]
        result = provider.transcribe(body.audio_path)
        usage.record(provider.name, "transcribe")
        return result

    provider = get_provider()
    if isinstance(provider, AIProviderDisabled):
        raise HTTPException(503, detail=str(provider._disabled()))
    try:
        return asdict(run(provider))
    except FileNotFoundError as exc:
        raise HTTPException(404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, detail=f"{type(exc).__name__}: {exc}") from exc


@app.post("/ai/embed")
def embed(body: EmbedRequest) -> dict:
    def run(provider):  # type: ignore[no-untyped-def]
        result = provider.embed(body.texts)
        usage.record(provider.name, "embed", result.tokens_in)
        return result

    provider = get_provider()
    if isinstance(provider, AIProviderDisabled):
        raise HTTPException(503, detail=str(provider._disabled()))
    try:
        return asdict(run(provider))
    except Exception as exc:
        raise HTTPException(502, detail=f"{type(exc).__name__}: {exc}") from exc
