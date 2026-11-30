"""Hợp đồng chung cho mọi AI provider. Đổi provider không đổi module gọi."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass
class CaptionResult:
    text: str
    model: str
    confidence: float | None = None
    tokens_in: int = 0
    tokens_out: int = 0


@dataclass
class EmbeddingResult:
    vectors: list[list[float]]
    model: str
    tokens_in: int = 0


@dataclass
class TranscriptionResult:
    segments: list[dict]
    text: str
    model: str


@runtime_checkable
class AIProvider(Protocol):
    name: str

    def caption(self, images: list[bytes], prompt: str) -> CaptionResult: ...

    def embed(self, texts: list[str]) -> EmbeddingResult: ...

    def transcribe(self, audio_path: str) -> TranscriptionResult: ...
