"""Smoke chạy thật qua HTTP: khởi động uvicorn, upload video do FFmpeg tạo, tách cảnh.

Chạy: python scripts/smoke_http.py
Không dùng dữ liệu giả; dừng server ở finally.
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
API = "http://127.0.0.1:8000"


def wait(client: httpx.Client, job_id: str, timeout: float = 60) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        job = client.get(f"{API}/api/jobs/{job_id}").json()
        if job["status"] in {"succeeded", "failed", "cancelled"}:
            return job
        time.sleep(0.2)
    raise TimeoutError(f"Job {job_id} không kết thúc sau {timeout}s")


def main() -> None:
    sys.path.insert(0, str(ROOT))
    from apps.api.services.media import resolve_ffmpeg  # noqa: E402

    ffmpeg = resolve_ffmpeg()
    with tempfile.TemporaryDirectory() as folder:
        sample = Path(folder) / "gd3.mp4"
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error",
             "-f", "lavfi", "-i", "color=c=red:s=320x240:r=15:d=1",
             "-f", "lavfi", "-i", "testsrc=size=320x240:rate=15:d=1",
             "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]",
             "-map", "[v]", "-pix_fmt", "yuv420p", str(sample)],
            check=True,
        )
        servers = [
            subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "apps.ai.main:app", "--host", "127.0.0.1", "--port", "8001"],
                cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ),
            subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "apps.api.main:app", "--host", "127.0.0.1", "--port", "8000"],
                cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            ),
        ]
        try:
            with httpx.Client(timeout=30) as client:
                for _ in range(50):
                    try:
                        if client.get(f"{API}/api/health").status_code == 200:
                            break
                    except httpx.HTTPError:
                        time.sleep(0.2)
                else:
                    raise RuntimeError("API không khởi động được")

                project = client.post(f"{API}/api/projects", json={"name": "Smoke HTTP GD4"}).json()
                with sample.open("rb") as handle:
                    reference = client.post(
                        f"{API}/api/projects/{project['id']}/reference",
                        files={"file": ("gd3.mp4", handle, "video/mp4")},
                    )
                    reference.raise_for_status()
                with sample.open("rb") as handle:
                    upload = client.post(
                        f"{API}/api/projects/{project['id']}/assets",
                        files={"files": ("gd3.mp4", handle, "video/mp4")},
                    )
                upload.raise_for_status()

                analyze_ref = client.post(f"{API}/api/projects/{project['id']}/analyze", json={}).json()
                assert wait(client, analyze_ref["id"])["status"] == "succeeded"
                jobs = client.post(
                    f"{API}/api/projects/{project['id']}/assets/analyze", json={}
                ).json()
                assert jobs, "Không có job được tạo"
                done = wait(client, jobs[0]["id"])
                assert done["status"] == "succeeded", done
                clips = client.get(f"{API}/api/projects/{project['id']}/clips").json()
                assert len(clips) >= 2, clips

                match_job = client.post(f"{API}/api/projects/{project['id']}/match").json()
                assert wait(client, match_job["id"])["status"] == "succeeded"
                plan = client.get(f"{API}/api/projects/{project['id']}/matching").json()
                assert plan and len(plan["plan"]["scenes"]) >= 2

                edit_plan = client.post(f"{API}/api/projects/{project['id']}/edit-plan").json()["plan"]
                client.patch(
                    f"{API}/api/projects/{project['id']}/edit-plan",
                    json={
                        "items": [
                            {"scene_id": item["scene_id"], "requested_duration": 0.5}
                            for item in edit_plan["items"]
                        ],
                        "subtitles": {
                            "enabled": True, "source": "manual",
                            "lines": [{"start": 0.1, "end": 0.4, "text": "Smoke that"}],
                        },
                    },
                ).raise_for_status()
                export_job = client.post(
                    f"{API}/api/projects/{project['id']}/export",
                    json={"aspect": "9:16", "resolution": 720, "fps": 24, "crf": 28},
                ).json()
                exported = wait(client, export_job["id"])
                assert exported["status"] == "succeeded", exported
                records = client.get(f"{API}/api/projects/{project['id']}/exports").json()
                assert records and client.get(f"{API}/media/{records[0]['path']}").status_code == 200
                print(
                    "[smoke] OK:", done["message"],
                    "| clips:", len(clips),
                    "| scenes:", len(plan["plan"]["scenes"]),
                    "| export:", records[0]["path"],
                )
        finally:
            for server in servers:
                server.terminate()
            for server in servers:
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()


if __name__ == "__main__":
    main()
