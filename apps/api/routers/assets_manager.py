from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import repository as repo
from ..schemas.asset import AnalyzeAssetsRequest, ClipOut, ClipPatch
from ..schemas.job import JobOut, JobType
from ..services.job_runner import get_runner

router = APIRouter()


@router.post("/api/projects/{project_id}/assets/analyze", status_code=201)
def analyze_assets(project_id: str, body: AnalyzeAssetsRequest) -> list[JobOut]:
    if body.asset_ids:
        assets = [item for item in (repo.get_asset(value) for value in body.asset_ids) if item]
    else:
        assets = repo.list_assets(project_id)
    assets = [asset for asset in assets if asset["project_id"] == project_id]
    if not assets:
        raise HTTPException(400, "Không có nguyên liệu để phân tích")

    jobs: list[JobOut] = []
    for asset in assets:
        payload = {"project_id": project_id, "asset_id": asset["id"]}
        job = repo.create_job(JobType.ANALYZE_ASSET.value, project_id, payload)
        get_runner().submit(job["id"], JobType.ANALYZE_ASSET, payload)
        jobs.append(JobOut.from_row(job))
    return jobs


@router.get("/api/projects/{project_id}/clips")
def list_clips(project_id: str, search: str | None = None, favorite: bool = False) -> list[ClipOut]:
    return [ClipOut.from_row(row) for row in repo.list_clips(project_id, search, favorite)]


@router.get("/api/clips/{clip_id}")
def get_clip(clip_id: str) -> ClipOut:
    row = repo.get_clip(clip_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy clip")
    return ClipOut.from_row(row)


@router.patch("/api/clips/{clip_id}")
def patch_clip(clip_id: str, body: ClipPatch) -> ClipOut:
    if not repo.get_clip(clip_id):
        raise HTTPException(404, "Không tìm thấy clip")
    fields: dict = {}
    if body.favorite is not None:
        fields["favorite"] = 1 if body.favorite else 0
    if body.caption is not None:
        fields["caption"] = body.caption
    repo.update_clip(clip_id, **fields)
    return ClipOut.from_row(repo.get_clip(clip_id))


@router.post("/api/clips/{clip_id}/proxy", status_code=201)
def build_proxy(clip_id: str) -> JobOut:
    clip = repo.get_clip(clip_id)
    if not clip:
        raise HTTPException(404, "Không tìm thấy clip")
    asset = repo.get_asset(clip["asset_id"])
    payload = {"clip_id": clip_id, "project_id": asset["project_id"] if asset else None}
    job = repo.create_job(JobType.BUILD_PROXY.value, payload["project_id"], payload)
    get_runner().submit(job["id"], JobType.BUILD_PROXY, payload)
    return JobOut.from_row(job)
