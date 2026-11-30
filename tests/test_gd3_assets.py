"""Test GĐ3: upload nhiều nguyên liệu, tách cảnh, tìm kiếm, yêu thích, proxy xem trước."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.services.media import resolve_ffmpeg


def make_video(path: Path, color: str) -> None:
    subprocess.run(
        [resolve_ffmpeg(), "-y", "-loglevel", "error",
         "-f", "lavfi", "-i", f"color=c={color}:s=320x240:r=15:d=1.5",
         "-f", "lavfi", "-i", f"testsrc=size=320x240:rate=15:d=1",
         "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
         "-map", "[v]", "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )


@pytest.fixture(scope="module")
def assets(tmp_path_factory: pytest.TempPathFactory) -> list[Path]:
    folder = tmp_path_factory.mktemp("gd3")
    first, second = folder / "product_red.mp4", folder / "product_blue.mp4"
    make_video(first, "red")
    make_video(second, "blue")
    return [first, second]


def wait_job(client: TestClient, job_id: str) -> dict:
    client.get(f"/api/jobs/{job_id}/events")
    return client.get(f"/api/jobs/{job_id}").json()


def test_asset_manager(assets: list[Path]) -> None:
    client = TestClient(app)
    project = client.post("/api/projects", json={"name": "Smoke GD3"}).json()
    handles = [path.open("rb") for path in assets]
    try:
        upload = client.post(
            f"/api/projects/{project['id']}/assets",
            files=[("files", (path.name, handle, "video/mp4")) for path, handle in zip(assets, handles)],
        )
    finally:
        for handle in handles:
            handle.close()
    assert upload.status_code == 201, upload.text
    uploaded = upload.json()
    assert len(uploaded) == 2

    jobs = client.post(f"/api/projects/{project['id']}/assets/analyze", json={}).json()
    assert len(jobs) == 2
    for job in jobs:
        done = wait_job(client, job["id"])
        assert done["status"] == "succeeded", done

    clips = client.get(f"/api/projects/{project['id']}/clips").json()
    assert len(clips) >= 2
    first = clips[0]
    features = json.loads(first["features_json"])
    assert "category" in features and "angle_proxy" in features
    assert first["quality_score"] is not None
    assert first["thumbnail"] and client.get(f"/media/{first['thumbnail']}").status_code == 200

    patched = client.patch(f"/api/clips/{first['id']}", json={"favorite": True}).json()
    assert patched["favorite"] == 1
    favorites = client.get(f"/api/projects/{project['id']}/clips?favorite=true").json()
    assert any(item["id"] == first["id"] for item in favorites)

    found = client.get(f"/api/projects/{project['id']}/clips", params={"search": "product_blue"}).json()
    assert found and all("product_blue" in item["asset_name"] for item in found)

    proxy_job = client.post(f"/api/clips/{first['id']}/proxy").json()
    done = wait_job(client, proxy_job["id"])
    assert done["status"] == "succeeded", done
    updated = client.get(f"/api/clips/{first['id']}").json()
    assert updated["proxy_path"] and client.get(f"/media/{updated['proxy_path']}").status_code == 200
