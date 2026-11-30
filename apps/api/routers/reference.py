from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from ..db import repository as repo
from ..schemas.analysis import AnalyzeRequest
from ..schemas.job import JobOut, JobType
from ..schemas.project import MediaOut
from ..services.job_runner import get_runner

router = APIRouter()


@router.get("/{project_id}/reference")
def list_reference(project_id: str) -> list[MediaOut]:
    return [MediaOut.from_row(row) for row in repo.list_references(project_id)]


@router.post("/{project_id}/analyze", status_code=201)
def analyze(project_id: str, body: AnalyzeRequest) -> JobOut:
    references = repo.list_references(project_id)
    if not references:
        raise HTTPException(400, "Dự án chưa có video mẫu")
    reference_id = body.reference_id or references[0]["id"]
    if not any(item["id"] == reference_id for item in references):
        raise HTTPException(404, "Không tìm thấy video mẫu")
    payload = {"project_id": project_id, "reference_id": reference_id}
    job = repo.create_job(JobType.ANALYZE_REFERENCE.value, project_id, payload)
    get_runner().submit(job["id"], JobType.ANALYZE_REFERENCE, payload)
    return JobOut.from_row(job)


@router.get("/{project_id}/analysis")
def get_analysis(project_id: str) -> dict | None:
    row = repo.get_latest_analysis(project_id, "reference")
    return json.loads(row["payload_json"]) if row else None
