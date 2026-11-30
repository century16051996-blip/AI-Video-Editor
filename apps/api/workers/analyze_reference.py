"""Job ANALYZE_REFERENCE: chạy analyzer thật và lưu JSON có cấu trúc."""
from __future__ import annotations

import json
from pathlib import Path

from ..config import settings
from ..db import repository as repo
from ..services.analyzer import analyze_video
from ..services.job_runner import JobContext


def analyze_reference(ctx: JobContext, payload: dict) -> dict:
    project_id = payload["project_id"]
    reference_id = payload["reference_id"]
    reference = repo.get_reference(reference_id)
    if not reference or reference["project_id"] != project_id:
        raise ValueError("Không tìm thấy video mẫu thuộc dự án này")

    analysis = analyze_video(Path(reference["path"]), project_id, reference_id, ctx)
    data = analysis.model_dump(mode="json")
    analysis_id = repo.save_analysis(project_id, "reference", data)

    target = settings.storage_dir / "projects" / project_id / "analysis" / "analysis.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "analysis_id": analysis_id,
        "scene_count": len(analysis.scenes),
        "stage_count": len(analysis.stages),
        "sources": analysis.sources,
    }
