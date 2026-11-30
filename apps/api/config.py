"""Cấu hình API. Chỉ đọc env ở backend; frontend không bao giờ thấy key."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _path(name: str, default: str) -> Path:
    raw = Path(os.getenv(name, default)).expanduser()
    return raw if raw.is_absolute() else ROOT / raw


class Settings:
    def __init__(self) -> None:
        self.app_env = os.getenv("APP_ENV", "local")
        self.data_dir = _path("DATA_DIR", "./data")
        self.storage_dir = _path("STORAGE_DIR", "./storage")
        self.db_path = _path("DB_PATH", "./data/app.db")
        self.ai_service_url = os.getenv("AI_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")
        self.api_url = os.getenv(
            "API_URL", f"http://127.0.0.1:{os.getenv('API_PORT', '8000')}"
        ).rstrip("/")
        self.watch_dir = _path("WATCH_DIR", "./storage/incoming")
        self.watch_min_videos = max(1, int(os.getenv("WATCH_MIN_VIDEOS", "3")))
        self.watch_interval_sec = max(1.0, float(os.getenv("WATCH_INTERVAL_SEC", "5")))
        self.watch_project_name = os.getenv("WATCH_PROJECT_NAME", "Auto Watch")
        self.watch_min_age_sec = max(0.0, float(os.getenv("WATCH_MIN_AGE_SEC", "2")))
        self.max_concurrent_jobs = max(1, int(os.getenv("MAX_CONCURRENT_JOBS", "2")))
        self.ffmpeg_threads = max(1, int(os.getenv("FFMPEG_THREADS", "4")))
        self.ffmpeg_exe = os.getenv("FFMPEG_EXE", "").strip() or None
        for directory in (
            self.data_dir, self.storage_dir, self.storage_dir / "projects",
            self.data_dir / "logs", self.watch_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)


settings = Settings()
