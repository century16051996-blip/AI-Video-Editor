"""Cấu hình AI Service. API key CHỈ tồn tại ở tiến trình này."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


class Settings:
    def __init__(self) -> None:
        self.provider = os.getenv("AI_PROVIDER", "none").strip().lower()
        self.api_key = os.getenv("AI_API_KEY", "").strip()
        self.base_url = os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.caption_model = os.getenv("AI_MODEL_CAPTION", "gpt-4o-mini")
        self.embed_model = os.getenv("AI_MODEL_EMBED", "text-embedding-3-small")
        self.transcribe_model = os.getenv("AI_MODEL_TRANSCRIBE", "whisper-1")
        self.ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        self.ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5-vl:7b")
        self.max_calls_per_project = int(os.getenv("AI_MAX_CALLS_PER_PROJECT", "200"))
        self.max_tokens_per_call = int(os.getenv("AI_MAX_TOKENS_PER_CALL", "1500"))
        self.daily_budget_usd = float(os.getenv("AI_DAILY_BUDGET_USD", "2.0"))
        self.dry_run = os.getenv("AI_DRY_RUN", "false").strip().lower() == "true"


settings = Settings()
