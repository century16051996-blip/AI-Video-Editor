"""Test GĐ1: tạo project, upload video thật, job đọc metadata thật bằng OpenCV."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.ai.main import app as ai_app
from apps.api.main import app as api_app
from apps.api.services.media import resolve_ffmpeg


@pytest.fixture(scope="module")
def sample_video(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("fixtures") / "sample.mp4"
    subprocess.run(
        [
            resolve_ffmpeg(), "-y", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15",
            "-t", "2", "-pix_fmt", "yuv420p", str(path),
        ],
        check=True,
    )
    return path


def test_api_health() -> None:
    response = TestClient(api_app).get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ai_service_health() -> None:
    response = TestClient(ai_app).get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["provider"] == "none"  # mặc định code-first
    assert data["api_key_present"] is False


def test_upload_and_probe_real_video(sample_video: Path) -> None:
    client = TestClient(api_app)
    project = client.post("/api/projects", json={"name": "Smoke GD1"}).json()

    with sample_video.open("rb") as handle:
        upload = client.post(
            f"/api/projects/{project['id']}/reference",
            files={"file": ("sample.mp4", handle, "video/mp4")},
        )
    assert upload.status_code == 201, upload.text
    job_id = upload.json()["probe_job_id"]

    stream = client.get(f"/api/jobs/{job_id}/events")
    assert stream.status_code == 200
    assert "event:" in stream.text

    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "succeeded", job
    result = json.loads(job["result_json"])
    assert result["source"] == "opencv"
    assert result["width"] == 320
    assert result["height"] == 240
    assert result["fps"] == 15.0
    assert result["duration_sec"] == 2.0
    assert len(result["sha256"]) == 64
