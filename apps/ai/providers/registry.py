"""Chọn provider theo env. Mọi module khác chỉ gọi get_provider()."""
from __future__ import annotations

from ..config import settings
from .base import AIProvider
from .disabled import AIProviderDisabled
from .openai_compatible import OpenAICompatibleProvider

_cached: AIProvider | None = None


def get_provider() -> AIProvider:
    global _cached
    if _cached is not None:
        return _cached

    provider = settings.provider
    if provider == "none":
        _cached = AIProviderDisabled()
    elif provider == "openai":
        _cached = OpenAICompatibleProvider(settings, name="openai")
    elif provider == "gemini":
        _cached = OpenAICompatibleProvider(
            settings,
            name="gemini",
            base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        )
    elif provider == "ollama":
        _cached = OpenAICompatibleProvider(
            settings,
            name="ollama",
            base_url=f"{settings.ollama_base_url}/v1",
        )
        _cached.caption_model = settings.ollama_model  # type: ignore[attr-defined]
    else:
        raise ValueError(f"AI_PROVIDER '{provider}' không hợp lệ (none|openai|gemini|ollama)")
    return _cached
