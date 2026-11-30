"""Test GĐ5: edit plan thật từ matching + reorder/trim/caption + export MP4 by FFmpeg."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.services.media import resolve_ffmpeg


def make_two_scenes(path: Path) -> None:
    subprocess.run(
        [resolve_ffmpeg(), "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:d=1",
         "-f", "lavfi", "-i", "color=c=red:s=320x240:r=15:d=1",
         "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
         "-map", "[v]", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


@pytest.fixture(scope="module")
def videos(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    folder = tmp_path_factory.mktemp("gd5")
    reference, asset = folder / "reference.mp4", folder / "source.mp4"
    make_two_scenes(reference)
    make_two_scenes(asset)
    return reference, asset


def wait_job(client: TestClient, job_id: str, timeout: float = 120) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.1)
    raise TimeoutError(f"Job {job_id} không kết thúc sau {timeout}s")


def test_editor_and_export(videos: tuple[Path, Path]) -> None:
    reference, asset = videos
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "Smoke GD5"}).json()

    with reference.open("rb") as handle:
        client.post(
            f"/api/projects/{project['id']}/reference",
            files={"file": ("reference.mp4", handle, "video/mp4")},
        )
    with asset.open("rb") as handle:
        client.post(
            f"/api/projects/{project['id']}/assets",
            files={"files": ("source.mp4", handle, "video/mp4")},
        )
    assert wait_job(
        client, client.post(f"/api/projects/{project['id']}/analyze", json={}).json()["id"]
    )["status"] == "succeeded"
    assert wait_job(
        client, client.post(f"/api/projects/{project['id']}/assets/analyze", json={}).json()[0]["id"]
    )["status"] == "succeeded"
    assert wait_job(
        client, client.post(f"/api/projects/{project['id']}/match").json()["id"]
    )["status"] == "succeeded"

    created = client.post(f"/api/projects/{project['id']}/edit-plan")
    assert created.status_code == 201, created.text
    plan = created.json()["plan"]
    assert len(plan["items"]) >= 2
    assert plan["total_duration"] > 0
    assert all(item["source_path"] for item in plan["items"])

    reversed_items = list(reversed(plan["items"]))
    patches = [{"scene_id": item["scene_id"], "requested_duration": 0.5} for item in reversed_items]
    patches[0]["caption"] = "Cum hoc that"
    patched = client.patch(
        f"/api/projects/{project['id']}/edit-plan",
        json={
            "items": patches,
            "subtitles": {
                "enabled": True,
                "source": "manual",
                "lines": [{"start": 0.1, "end": 0.4, "text": "Phu de that"}],
            },
        },
    )
    assert patched.status_code == 200, patched.text
    updated = patched.json()["plan"]
    assert updated["items"][0]["scene_id"] == reversed_items[0]["scene_id"]
    assert updated["items"][0]["caption"] == "Cum hoc that"
    assert updated["subtitles"]["source"] == "manual"
    assert updated["total_duration"] == pytest.approx(0.5 * len(patches), abs=0.01)

    started = client.post(
        f"/api/projects/{project['id']}/export",
        json={"aspect": "9:16", "resolution": 720, "fps": 24, "crf": 28},
    )
    assert started.status_code == 201, started.text
    done = wait_job(client, started.json()["id"])
    assert done["status"] == "succeeded", done

    exports = client.get(f"/api/projects/{project['id']}/exports").json()
    assert len(exports) == 1
    path = exports[0]["path"]
    assert path.endswith(".mp4")
    assert client.get(f"/media/{path}").status_code == 200
    settings = json.loads(exports[0]["settings_json"])
    assert settings["status"] == "succeeded"
    assert settings["subtitle_source"] == "manual"
    assert settings["subtitle_burned"] is True
    assert (settings["width"], settings["height"]) == (720, 1280)

    # Nhạc nền phải có audio. Dùng chính video nguồn (không có audio) -> FFmpeg báo lỗi thật,
    # bản export phải được đánh dấu failed thay vì mãi ở trạng thái running.
    assets = client.get(f"/api/projects/{project['id']}/assets").json()
    assert assets
    attached = client.patch(
        f"/api/projects/{project['id']}/edit-plan",
        json={"music": {"asset_id": assets[0]["id"], "volume": 0.5}},
    )
    assert attached.status_code == 200, attached.text
    failed_job = client.post(
        f"/api/projects/{project['id']}/export",
        json={"aspect": "9:16", "resolution": 720, "fps": 24, "crf": 28},
    ).json()
    assert wait_job(client, failed_job["id"])["status"] == "failed"
    records = client.get(f"/api/projects/{project['id']}/exports").json()
    assert len(records) == 2
    assert records[0]["path"] == ""
    assert json.loads(records[0]["settings_json"])["status"] == "failed"
    assert records[1]["path"] == path
