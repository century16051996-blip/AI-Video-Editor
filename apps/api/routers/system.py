from __future__ import annotations

from fastapi import APIRouter

from ..config import settings
from ..services.media import resolve_ffmpeg

router = APIRouter()


@router.get("/health")
def health() -> dict:
    try:
        ffmpeg = resolve_ffmpeg()
    except RuntimeError as exc:
        ffmpeg = f"LỖI: {exc}"
    return {
        "status": "ok",
        "env": settings.app_env,
        "db": str(settings.db_path.name),
        "ffmpeg": ffmpeg,
        "ai_service": settings.ai_service_url,
    }
