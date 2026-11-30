"""Job BUILD_PROXY: tạo video xem trước 480p cho 1 clip (có tiến trình thật, có hủy)."""
from __future__ import annotations

import subprocess

from ..config import settings
from ..db import repository as repo
from ..services.job_runner import JobContext
from ..services.media import resolve_ffmpeg


def build_proxy(ctx: JobContext, payload: dict) -> dict:
    clip_id = payload["clip_id"]
    project_id = payload["project_id"]
    clip = repo.get_clip(clip_id)
    if not clip:
        raise ValueError("Không tìm thấy clip")

    duration = max(0.2, float(clip["end_sec"]) - float(clip["start_sec"]))
    destination = settings.storage_dir / "projects" / project_id / "proxies" / "clips" / f"{clip_id}.mp4"
    destination.parent.mkdir(parents=True, exist_ok=True)
    command = [
        resolve_ffmpeg(), "-y", "-loglevel", "error", "-nostats",
        "-ss", f"{float(clip['start_sec']):.3f}",
        "-i", clip["asset_path"],
        "-t", f"{duration:.3f}",
        "-vf", "scale=480:-2", "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "32",
        "-movflags", "+faststart", "-progress", "pipe:1",
        str(destination),
    ]
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    ctx.register_process(process)
    try:
        assert process.stdout is not None
        for line in process.stdout:
            if line.startswith("out_time_ms="):
                try:
                    elapsed = int(line.split("=", 1)[1]) / 1_000_000.0
                    ctx.progress(min(0.95, elapsed / duration), "Đang tạo video xem trước")
                except ValueError:
                    pass
            ctx.check_cancelled()
        code = process.wait()
    finally:
        if process.poll() is None:
            process.kill()
    if code != 0 or not destination.exists():
        error = (process.stderr.read() if process.stderr else "").strip()[:300]
        raise RuntimeError(f"FFmpeg tạo proxy thất bại: {error}")

    relative = str(destination.relative_to(settings.storage_dir)).replace("\\", "/")
    repo.update_clip(clip_id, proxy_path=relative)
    ctx.progress(1.0, "Xem trước đã sẵn sàng")
    return {"clip_id": clip_id, "proxy": relative, "duration_sec": round(duration, 3)}
