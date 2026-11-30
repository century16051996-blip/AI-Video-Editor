"""Job EXPORT_VIDEO: dựng MP4 thật bằng FFmpeg."""
from __future__ import annotations

from ..services.exporter import export_video
from ..services.job_runner import JobContext


def export(ctx: JobContext, payload: dict) -> dict:
    return export_video(payload["project_id"], payload["settings"], ctx)
