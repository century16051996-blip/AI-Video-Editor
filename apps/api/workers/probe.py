"""Job PROBE_VIDEO: đọc metadata có thật bằng OpenCV (không cần AI, không cần ffprobe)."""
from __future__ import annotations

from ..db import repository as repo
from ..schemas.job import JobType
from ..services.job_runner import JobContext
from ..services.media import aspect_label, sha256_file


def probe(ctx: JobContext, payload: dict) -> dict:
    path = payload["path"]
    media_id = payload.get("media_id")
    table = payload.get("table", "assets")

    ctx.progress(0.02, "Đọc file")
    digest = sha256_file(path, lambda p: ctx.progress(0.02 + 0.18 * p, "Đọc file và tính hash"))
    ctx.check_cancelled()

    import cv2

    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise ValueError(f"Không mở được video: {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        raise ValueError("Video không decode được frame nào (file hỏng hoặc codec lạ)")
    ctx.check_cancelled()

    metadata = {
        "source": "opencv",
        "fps": round(fps, 3) if fps > 0 else None,
        "frame_count": frame_count,
        "width": width,
        "height": height,
        "duration_sec": round(frame_count / fps, 3) if fps > 0 else None,
        "aspect": aspect_label(width, height),
        "verified_frames": 1,
    }
    if media_id:
        repo.set_media_metadata(table, media_id, digest, metadata)
    ctx.progress(1.0, "Đã đọc metadata")
    return {"sha256": digest, **metadata}
