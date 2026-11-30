"""Chạy toàn bộ kiểm tra bằng một lệnh: python scripts/verify.py.

Các bước chạy tuần tự, dừng ngay khi có bước lỗi. Không tải thêm gì từ mạng.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]


def npm(*args: str) -> list[str]:
    if sys.platform == "win32":
        return ["cmd", "/c", "npm.cmd", *args]
    return ["npm", *args]


def main() -> int:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"

    steps: list[tuple[str, list[str]]] = [
        ("check_env", [sys.executable, "scripts/check_env.py"]),
        ("pytest", [sys.executable, "-m", "pytest", "-q"]),
        ("typecheck:web", npm("--prefix", "apps/web", "run", "typecheck")),
        ("build:web", npm("--prefix", "apps/web", "run", "build")),
        ("smoke_http", [sys.executable, "scripts/smoke_http.py"]),
    ]

    for name, command in steps:
        print(f"\n[verify] >>> {name}", flush=True)
        result = subprocess.run(command, cwd=ROOT, env=env, check=False)
        if result.returncode != 0:
            print(f"[verify] FAILED: {name} (exit {result.returncode})", flush=True)
            return result.returncode

    print("\n[verify] TẤT CẢ ĐỀU ĐẠT ✅", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
