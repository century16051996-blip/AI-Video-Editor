"""Chế độ mặc định: không gọi AI. Lỗi rõ ràng, không trả dữ liệu giả."""
from __future__ import annotations

from .base import CaptionResult, EmbeddingResult, TranscriptionResult


class AIProviderDisabled:
    name = "none"

    def _disabled(self) -> RuntimeError:
        return RuntimeError(
            "AI đang tắt (AI_PROVIDER=none). "
            "Chức năng xử lý bằng FFmpeg/OpenCV vẫn chạy bình thường. "
            "Để bật: đặt AI_PROVIDER=openai|gemini|ollama và API key trong .env."
        )

    def caption(self, images: list[bytes], prompt: str) -> CaptionResult:
        raise self._disabled()

    def embed(self, texts: list[str]) -> EmbeddingResult:
        raise self._disabled()

    def transcribe(self, audio_path: str) -> TranscriptionResult:
        raise self._disabled()
