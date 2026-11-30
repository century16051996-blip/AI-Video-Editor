"""Provider dùng HTTP thuần cho OpenAI-compatible / Gemini / Ollama.

Không cài SDK riêng -> ít dependency, dễ đổi base_url.
"""
from __future__ import annotations

import base64
from pathlib import Path

import httpx

from ..config import Settings
from .base import CaptionResult, EmbeddingResult, TranscriptionResult


class OpenAICompatibleProvider:
    name = "openai-compatible"

    def __init__(self, settings: Settings, *, name: str | None = None, base_url: str | None = None) -> None:
        self.settings = settings
        if name:
            self.name = name
        self.base_url = (base_url or settings.base_url).rstrip("/")

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.settings.api_key:
            headers["Authorization"] = f"Bearer {self.settings.api_key}"
        return headers

    def _check_dry_run(self, task: str) -> None:
        if self.settings.dry_run:
            raise RuntimeError(
                f"AI_DRY_RUN=true -> đã chặn request thật ({task}). "
                "Không có kết quả nào được tạo ra."
            )

    def caption(self, images: list[bytes], prompt: str) -> CaptionResult:
        self._check_dry_run("caption")
        content: list[dict] = [{"type": "text", "text": prompt}]
        for raw in images:
            encoded = base64.b64encode(raw).decode("ascii")
            content.append({
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{encoded}", "detail": "low"},
            })
        payload = {
            "model": self.settings.caption_model,
            "messages": [{"role": "user", "content": content}],
            "max_tokens": self.settings.max_tokens_per_call,
            "temperature": 0,
        }
        with httpx.Client(timeout=120) as client:
            response = client.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=payload)
            response.raise_for_status()
            data = response.json()
        usage = data.get("usage", {})
        text = data["choices"][0]["message"]["content"]
        return CaptionResult(
            text=text,
            model=self.settings.caption_model,
            tokens_in=int(usage.get("prompt_tokens", 0)),
            tokens_out=int(usage.get("completion_tokens", 0)),
        )

    def embed(self, texts: list[str]) -> EmbeddingResult:
        self._check_dry_run("embed")
        payload = {"model": self.settings.embed_model, "input": texts}
        with httpx.Client(timeout=60) as client:
            response = client.post(f"{self.base_url}/embeddings", headers=self._headers(), json=payload)
            response.raise_for_status()
            data = response.json()
        vectors = [item["embedding"] for item in sorted(data["data"], key=lambda x: x.get("index", 0))]
        return EmbeddingResult(
            vectors=vectors,
            model=self.settings.embed_model,
            tokens_in=int(data.get("usage", {}).get("prompt_tokens", 0)),
        )

    def transcribe(self, audio_path: str) -> TranscriptionResult:
        self._check_dry_run("transcribe")
        path = Path(audio_path)
        if not path.exists():
            raise FileNotFoundError(path)
        headers = {"Authorization": f"Bearer {self.settings.api_key}"} if self.settings.api_key else {}
        with path.open("rb") as handle, httpx.Client(timeout=180) as client:
            response = client.post(
                f"{self.base_url}/audio/transcriptions",
                headers=headers,
                data={"model": self.settings.transcribe_model, "response_format": "verbose_json"},
                files={"file": (path.name, handle, "application/octet-stream")},
            )
            response.raise_for_status()
            data = response.json()
        return TranscriptionResult(
            segments=data.get("segments", []),
            text=data.get("text", ""),
            model=self.settings.transcribe_model,
        )
