"""Kiểm tra môi trường thật trước khi chạy ứng dụng. Không tải thêm gì từ mạng."""
from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]

REQUIRED_MODULES = [
    "fastapi",
    "uvicorn",
    "pydantic",
    "dotenv",
    "multipart",
    "httpx",
    "cv2",
    "numpy",
    "PIL",
    "imageio_ffmpeg",
    "aiofiles",
]


def ensure_env_file() -> None:
    env = ROOT / ".env"
    example = ROOT / ".env.example"
    if not env.exists() and example.exists():
        env.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
        print(f"[setup] Đã tạo {env.name} từ {example.name} (chưa có API key).")


def resolve_ffmpeg() -> str | None:
    configured = os.getenv("FFMPEG_EXE", "").strip()
    if configured and Path(configured).exists():
        return configured
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def main() -> int:
    print(f"[check] Python {sys.version.split()[0]}")
    ok = True

    if sys.version_info < (3, 10):
        print("[FAIL] Cần Python >= 3.10.")
        ok = False

    for module in REQUIRED_MODULES:
        try:
            importlib.import_module(module)
            print(f"  [OK] {module}")
        except Exception as exc:
            print(f"  [FAIL] {module}: {exc}")
            ok = False

    ffmpeg = resolve_ffmpeg()
    if ffmpeg and Path(ffmpeg).exists():
        print(f"  [OK] ffmpeg: {ffmpeg}")
    else:
        print("  [FAIL] Không tìm thấy ffmpeg. Chạy: pip install -r requirements.txt")
        ok = False

    ensure_env_file()

    if not ok:
        print("\n[check] Môi trường CHƯA sẵn sàng.")
        return 1
    print("\n[check] Môi trường sẵn sàng.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
