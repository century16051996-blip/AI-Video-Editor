"""Job BUILD_MATCH_PLAN: tạo bản so khớp có thể duyệt/chỉnh sửa."""
from __future__ import annotations

from ..services.job_runner import JobContext
from ..services.matcher import build_match_plan


def build(ctx: JobContext, payload: dict) -> dict:
    return build_match_plan(payload["project_id"], ctx)
