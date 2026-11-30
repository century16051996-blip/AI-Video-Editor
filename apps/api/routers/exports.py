from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import repository as repo
from ..schemas.editor import ExportOut, ExportRequest
from ..schemas.job import JobOut, JobType
from ..services.job_runner import get_runner

router = APIRouter()


@router.post("/api/projects/{project_id}/export", status_code=201)
def export_video(project_id: str, body: ExportRequest) -> JobOut:
    if not repo.get_project(project_id):
        raise HTTPException(404, "Không tìm thấy dự án")
    if not repo.get_latest_edit_plan(project_id):
        raise HTTPException(400, "Dự án chưa có edit plan")
    payload = {"project_id": project_id, "settings": body.model_dump()}
    job = repo.create_job(JobType.EXPORT_VIDEO.value, project_id, payload)
    get_runner().submit(job["id"], JobType.EXPORT_VIDEO, payload)
    return JobOut.from_row(job)


@router.get("/api/projects/{project_id}/exports")
def list_exports(project_id: str) -> list[ExportOut]:
    return [ExportOut.from_row(row) for row in repo.list_exports(project_id)]


@router.get("/api/exports/{export_id}")
def get_export(export_id: str) -> ExportOut:
    row = repo.get_export(export_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy bản export")
    return ExportOut.from_row(row)
