"""Theo dõi WATCH_DIR: tự import video mới và tự chạy analyze khi đủ ngưỡng.

Watcher chỉ gọi HTTP tới API; job vẫn do JobRunner của API tạo và chạy.
Chạy bằng: python -m apps.api.folder_watcher
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from .config import settings  # noqa: E402

VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpeg", ".mpg"}


def discover(folder: Path, min_age_sec: float = 0.0) -> list[Path]:
    """Video trong thư mục, đã ổn định ghi (tránh import file đang copy)."""
    now = time.time()
    found = [
        path for path in sorted(folder.rglob("*"))
        if path.is_file() and path.suffix.lower() in VIDEO_SUFFIXES
    ]
    if min_age_sec > 0:
        found = [path for path in found if now - path.stat().st_mtime >= min_age_sec]
    return found


def file_key(path: Path) -> str:
    stat = path.stat()
    return f"{path.name}|{stat.st_size}|{stat.st_mtime_ns}"


def load_state(path: Path) -> dict[str, Any]:
    empty: dict[str, Any] = {"project_id": None, "seen": {}, "analyzed": []}
    if not path.exists():
        return empty
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty
    return {
        "project_id": data.get("project_id"),
        "seen": data.get("seen") if isinstance(data.get("seen"), dict) else {},
        "analyzed": list(data.get("analyzed") or []),
    }


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def ensure_project(client: Any, name: str) -> str:
    projects = client.get("/api/projects")
    projects.raise_for_status()
    for project in projects.json():
        if project.get("name") == name:
            return str(project["id"])
    created = client.post("/api/projects", json={"name": name})
    created.raise_for_status()
    return str(created.json()["id"])


def sync_once(
    client: Any,
    folder: Path,
    project_name: str,
    state_path: Path,
    min_videos: int = 3,
    min_age_sec: float = 0.0,
) -> dict[str, int]:
    """Một lần quét. Trả về số asset mới, tổng asset và số job analyze đã xếp."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    state = load_state(state_path)
    project_id = str(state.get("project_id") or ensure_project(client, project_name))
    state["project_id"] = project_id

    imported = 0
    for path in discover(folder, min_age_sec):
        key = file_key(path)
        if key in state["seen"]:
            continue
        with path.open("rb") as handle:
            response = client.post(
                f"/api/projects/{project_id}/assets",
                files=[("files", (path.name, handle, "video/mp4"))],
            )
        response.raise_for_status()
        uploaded = response.json()
        if not uploaded:
            continue
        state["seen"][key] = {"asset_id": uploaded[0]["id"], "name": path.name}
        imported += 1
        print(f"[watch] nhập {path.name} -> asset {uploaded[0]['id']}", flush=True)

    assets_response = client.get(f"/api/projects/{project_id}/assets")
    assets_response.raise_for_status()
    known_ids = {str(asset["id"]) for asset in assets_response.json()}
    analyzed = set(state["analyzed"])
    pending = [
        str(info["asset_id"])
        for info in state["seen"].values()
        if str(info["asset_id"]) in known_ids and str(info["asset_id"]) not in analyzed
    ]

    jobs = 0
    if pending and len(known_ids) >= min_videos:
        response = client.post(
            f"/api/projects/{project_id}/assets/analyze", json={"asset_ids": pending}
        )
        response.raise_for_status()
        jobs = len(response.json())
        state["analyzed"] = list(dict.fromkeys([*state["analyzed"], *pending]))
        print(
            f"[watch] đủ {len(known_ids)} video -> tự phân tích {len(pending)} asset "
            f"({jobs} job nền)",
            flush=True,
        )

    save_state(state_path, state)
    return {"imported": imported, "assets": len(known_ids), "analyze_jobs": jobs}


def wait_for_api(client: Any, timeout: float = 120) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = client.get("/api/health", timeout=2)
            if response.status_code == 200 and response.json().get("status") == "ok":
                return True
        except httpx.HTTPError:
            pass
        time.sleep(1)
    return False


def main() -> int:
    folder: Path = settings.watch_dir
    state_path = settings.data_dir / "watcher_state.json"
    folder.mkdir(parents=True, exist_ok=True)
    print(
        f"[watch] theo dõi {folder} | ngưỡng {settings.watch_min_videos} video | "
        f"mỗi {settings.watch_interval_sec:g}s | project \"{settings.watch_project_name}\"",
        flush=True,
    )

    with httpx.Client(base_url=settings.api_url, timeout=180) as client:
        if not wait_for_api(client):
            print(f"[watch] API {settings.api_url} không sẵn sàng", file=sys.stderr, flush=True)
            return 1
        print(f"[watch] API sẵn sàng: {settings.api_url}", flush=True)
        try:
            while True:
                try:
                    sync_once(
                        client, folder, settings.watch_project_name, state_path,
                        settings.watch_min_videos, settings.watch_min_age_sec,
                    )
                except Exception as exc:  # không chết watcher vì một lần lỗi
                    print(f"[watch] lỗi: {type(exc).__name__}: {exc}", flush=True)
                time.sleep(settings.watch_interval_sec)
        except KeyboardInterrupt:
            print("[watch] đã dừng", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
