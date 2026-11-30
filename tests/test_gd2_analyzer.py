"""Test GĐ2: phân tích video thật có 2 cảnh, storyboard và trạng thái AI trung thực."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.services.media import resolve_ffmpeg


@pytest.fixture(scope="module")
def two_scene_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("gd2") / "two_scenes.mp4"
    subprocess.run(
        [
            resolve_ffmpeg(), "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:d=1",
            "-f", "lavfi", "-i", "color=c=red:s=320x240:r=15:d=1",
            "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map", "[v]", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )
    return path


def test_analyze_reference(two_scene_video: Path) -> None:
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "Smoke GD2"}).json()
    with two_scene_video.open("rb") as handle:
        upload = client.post(
            f"/api/projects/{project['id']}/reference",
            files={"file": ("two_scenes.mp4", handle, "video/mp4")},
        )
    assert upload.status_code == 201, upload.text

    started = client.post(
        f"/api/projects/{project['id']}/analyze", json={}
    )
    assert started.status_code == 201, started.text
    job_id = started.json()["id"]

    stream = client.get(f"/api/jobs/{job_id}/events")
    assert "event:" in stream.text
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "succeeded", job

    analysis = client.get(f"/api/projects/{project['id']}/analysis").json()
    assert analysis is not None
    assert analysis["meta"]["width"] == 320
    assert analysis["meta"]["height"] == 240
    assert analysis["meta"]["duration_sec"] == pytest.approx(2.0, abs=0.2)
    assert len(analysis["scenes"]) >= 2
    assert analysis["scenes"][0]["ai_status"] == "disabled_no_ai"
    assert analysis["audio"]["transcript_status"] == "disabled_no_ai"
    stage_names = {stage["name"] for stage in analysis["stages"]}
    assert "hook" in stage_names and "cta" in stage_names
    assert len(analysis["storyboard"]) == len(analysis["scenes"])
    frame = analysis["scenes"][0]["evidence_frame"]
    assert frame and client.get(f"/media/{frame}").status_code == 200
