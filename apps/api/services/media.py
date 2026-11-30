"""Tiện ích media dùng chung. Không nạp toàn bộ file vào RAM."""
from __future__ import annotations

import hashlib
import math
import shutil
from pathlib import Path
from typing import Callable

from ..config import settings

CHUNK = 1024 * 1024  # 1 MB


def resolve_ffmpeg() -> str:
    if settings.ffmpeg_exe and Path(settings.ffmpeg_exe).exists():
        return settings.ffmpeg_exe
    try:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    found = shutil.which("ffmpeg")
    if found:
        return found
    raise RuntimeError(
        "Không tìm thấy FFmpeg. Cài `pip install -r requirements.txt` hoặc đặt FFMPEG_EXE trong .env."
    )


def sha256_file(path: str | Path, on_chunk: Callable[[float], None] | None = None) -> str:
    digest = hashlib.sha256()
    total = Path(path).stat().st_size or 1
    done = 0
    with open(path, "rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk)
            done += len(chunk)
            if on_chunk:
                on_chunk(min(1.0, done / total))
    return digest.hexdigest()


def aspect_ratio(width: int, height: int) -> str | None:
    if width <= 0 or height <= 0:
        return None
    divisor = math.gcd(width, height)
    return f"{width // divisor}:{height // divisor}"


def aspect_label(width: int, height: int) -> str | None:
    ratio = aspect_ratio(width, height)
    if ratio is None:
        return None
    for label, target in (("9:16", 9 / 16), ("16:9", 16 / 9), ("1:1", 1.0), ("4:5", 4 / 5)):
        if abs(width / height - target) < 0.02:
            return label
    return ratio
