"""Test GĐ4: hybrid matching từ phân tích thật + clip thật, duyệt/thay/reject."""
from __future__ import annotations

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
    folder = tmp_path_factory.mktemp("gd4")
    reference, asset = folder / "reference.mp4", folder / "source.mp4"
    make_two_scenes(reference)
    make_two_scenes(asset)
    return reference, asset


def wait_job(client: TestClient, job_id: str, timeout: float = 60) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.1)
    raise TimeoutError(f"Job {job_id} không kết thúc sau {timeout}s")


def test_match_plan(videos: tuple[Path, Path]) -> None:
    reference, asset = videos
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "Smoke GD4"}).json()

    with reference.open("rb") as handle:
        client.post(
            f"/api/projects/{project['id']}/reference",
            files={"file": ("reference.mp4", handle, "video/mp4")},
        )
    analyze_ref = client.post(f"/api/projects/{project['id']}/analyze", json={}).json()
    assert wait_job(client, analyze_ref["id"])["status"] == "succeeded"

    with asset.open("rb") as handle:
        client.post(
            f"/api/projects/{project['id']}/assets",
            files={"files": ("source.mp4", handle, "video/mp4")},
        )
    analyze_asset = client.post(f"/api/projects/{project['id']}/assets/analyze", json={}).json()[0]
    assert wait_job(client, analyze_asset["id"])["status"] == "succeeded"

    started = client.post(f"/api/projects/{project['id']}/match")
    assert started.status_code == 201, started.text
    done = wait_job(client, started.json()["id"])
    assert done["status"] == "succeeded", done

    wrapper = client.get(f"/api/projects/{project['id']}/matching").json()
    assert wrapper is not None
    plan = wrapper["plan"]
    assert plan["plan_id"] == wrapper["id"]
    assert plan["source"] == "code_first_hybrid"
    assert plan["embedding_status"] == "disabled_no_ai"
    assert len(plan["scenes"]) >= 2
    first = plan["scenes"][0]
    assert first["candidates"]
    scores = [item["score"] for item in first["candidates"]]
    assert scores == sorted(scores, reverse=True)
    assert first["selected_clip_id"] == first["candidates"][0]["clip_id"]
    assert "visual" in first["candidates"][0]["parts"]

    approved = client.patch(
        f"/api/match-plans/{wrapper['id']}/scenes/{first['scene_id']}",
        json={"decision": "approved"},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["decision"] == "approved"

    if len(first["candidates"]) > 1:
        replacement = first["candidates"][1]["clip_id"]
        changed = client.patch(
            f"/api/match-plans/{wrapper['id']}/scenes/{first['scene_id']}",
            json={"decision": "replaced", "clip_id": replacement},
        )
        assert changed.status_code == 200, changed.text
        assert changed.json()["selected_clip_id"] == replacement

    rejected = client.patch(
        f"/api/match-plans/{wrapper['id']}/scenes/{first['scene_id']}",
        json={"decision": "rejected"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["selected_clip_id"] is None


def test_match_requires_analysis() -> None:
    """Không có phân tích mẫu -> job phải thất bại rõ ràng, không trả dữ liệu giả."""
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "Smoke GD4 no analysis"}).json()
    started = client.post(f"/api/projects/{project['id']}/match")
    assert started.status_code == 201
    job = wait_job(client, started.json()["id"])
    assert job["status"] == "failed"
    assert "chưa có phân tích" in job["error"]
