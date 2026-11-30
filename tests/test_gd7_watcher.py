"""Test watcher: tự import video từ thư mục và tự xếp analyze khi đủ 3."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from apps.api.folder_watcher import load_state, sync_once
from apps.api.main import app
from apps.api.services.media import resolve_ffmpeg


def make_video(path: Path, color: str) -> None:
    subprocess.run(
        [resolve_ffmpeg(), "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", f"color=c={color}:s=160x120:r=10:d=1",
         "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


def drain_jobs(client: TestClient, project_id: str) -> None:
    deadline = time.time() + 120
    while time.time() < deadline:
        jobs = client.get(f"/api/jobs?project_id={project_id}").json()
        pending = [job for job in jobs if job["status"] in {"queued", "running"}]
        if not pending:
            for job in jobs:
                assert job["status"] in {"succeeded", "failed", "cancelled"}, job
            return
        time.sleep(0.1)
    raise TimeoutError("Job watcher không kết thúc")


def test_watcher_imports_and_auto_analyzes(tmp_path: Path) -> None:
    folder = tmp_path / "incoming"
    folder.mkdir()
    state_path = tmp_path / "watcher_state.json"
    client = TestClient(app)
    name = f"Watcher Test {uuid4().hex[:6]}"

    for index, color in enumerate(("red", "green", "blue")):
        make_video(folder / f"clip{index}.mp4", color)

    first = sync_once(client, folder, name, state_path, min_videos=3, min_age_sec=0)
    assert first == {"imported": 3, "assets": 3, "analyze_jobs": 3}
    project_id = load_state(state_path)["project_id"]
    assert project_id
    drain_jobs(client, project_id)

    again = sync_once(client, folder, name, state_path, min_videos=3, min_age_sec=0)
    assert again == {"imported": 0, "assets": 3, "analyze_jobs": 0}

    make_video(folder / "clip3.mp4", "yellow")
    third = sync_once(client, folder, name, state_path, min_videos=3, min_age_sec=0)
    assert third == {"imported": 1, "assets": 4, "analyze_jobs": 1}
    assert load_state(state_path)["project_id"] == project_id
    drain_jobs(client, project_id)


def test_watcher_waits_for_threshold(tmp_path: Path) -> None:
    folder = tmp_path / "incoming"
    folder.mkdir()
    state_path = tmp_path / "state.json"
    client = TestClient(app)
    name = f"Watcher Wait {uuid4().hex[:6]}"

    make_video(folder / "a.mp4", "red")
    make_video(folder / "b.mp4", "green")
    first = sync_once(client, folder, name, state_path, min_videos=3, min_age_sec=0)
    assert first["assets"] == 2
    assert first["analyze_jobs"] == 0

    make_video(folder / "c.mp4", "blue")
    second = sync_once(client, folder, name, state_path, min_videos=3, min_age_sec=0)
    assert second["imported"] == 1
    assert second["assets"] == 3
    assert second["analyze_jobs"] == 3
