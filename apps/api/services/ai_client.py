"""Client nội bộ gọi AI Service. Không có key ở đây, lỗi được trả về rõ ràng."""
from __future__ import annotations

import httpx

from ..config import settings


class AIUnavailable(Exception):
    """AI không bật, không kết nối được hoặc provider lỗi."""


def _post(path: str, payload: dict, timeout: float = 180.0) -> dict:
    try:
        response = httpx.post(f"{settings.ai_service_url}{path}", json=payload, timeout=timeout)
    except httpx.HTTPError as exc:
        raise AIUnavailable(f"Không kết nối được AI Service: {exc}") from exc
    if response.status_code == 503:
        detail = response.json().get("detail", "AI không khả dụng")
        raise AIUnavailable(str(detail))
    if response.status_code >= 400:
        raise AIUnavailable(f"HTTP {response.status_code}: {response.text[:300]}")
    return response.json()


def enabled() -> bool:
    try:
        response = httpx.get(f"{settings.ai_service_url}/health", timeout=5)
        return response.status_code == 200 and bool(response.json().get("configured"))
    except httpx.HTTPError:
        return False


def caption(images_base64: list[str], prompt: str, project_id: str | None = None) -> dict:
    return _post("/ai/caption", {
        "images_base64": images_base64, "prompt": prompt, "project_id": project_id,
    })


def transcribe(audio_path: str, project_id: str | None = None) -> dict:
    return _post("/ai/transcribe", {"audio_path": audio_path, "project_id": project_id})


def embed(texts: list[str], project_id: str | None = None) -> dict:
    return _post("/ai/embed", {"texts": texts, "project_id": project_id})
