"""Upload theo chunk 1 MB -> không nạp toàn bộ video vào RAM."""
from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import aiofiles
from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config import settings
from ..db import repository as repo
from ..schemas.job import JobType
from ..schemas.project import MediaOut

router = APIRouter()

ALLOWED = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpeg", ".mpg"}


def _stored_name(original: str) -> str:
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(400, f"Định dạng {suffix or '(không có)'} chưa được hỗ trợ")
    return f"{uuid4().hex}{suffix}"


async def _save(upload: UploadFile, target_dir: Path) -> tuple[Path, int]:
    target_dir.mkdir(parents=True, exist_ok=True)
    dest = target_dir / _stored_name(upload.filename or "upload")
    size = 0
    async with aiofiles.open(dest, "wb") as out:
        while chunk := await upload.read(1024 * 1024):
            size += len(chunk)
            await out.write(chunk)
    await upload.close()
    if size == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(400, "File rỗng")
    return dest, size


def _enqueue_probe(media: dict, table: str) -> str:
    from ..services.job_runner import get_runner

    payload = {"path": media["path"], "media_id": media["id"], "table": table}
    job = repo.create_job(JobType.PROBE_VIDEO.value, media["project_id"], payload)
    get_runner().submit(job["id"], JobType.PROBE_VIDEO, payload)
    return job["id"]


@router.post("/{project_id}/reference", status_code=201)
async def upload_reference(project_id: str, file: UploadFile = File(...)) -> dict:
    if not repo.get_project(project_id):
        raise HTTPException(404, "Không tìm thấy dự án")
    dest, size = await _save(file, settings.storage_dir / "projects" / project_id / "reference")
    media = repo.add_reference(project_id, str(dest), Path(file.filename or "upload").name, size)
    job_id = _enqueue_probe(media, "reference_videos")
    return {**MediaOut.from_row(media).model_dump(), "probe_job_id": job_id}


@router.post("/{project_id}/assets", status_code=201)
async def upload_assets(project_id: str, files: list[UploadFile] = File(...)) -> list[dict]:
    if not repo.get_project(project_id):
        raise HTTPException(404, "Không tìm thấy dự án")
    results: list[dict] = []
    for file in files:
        dest, size = await _save(file, settings.storage_dir / "projects" / project_id / "assets")
        media = repo.add_asset(project_id, str(dest), Path(file.filename or "upload").name, size)
        job_id = _enqueue_probe(media, "assets")
        results.append({**MediaOut.from_row(media).model_dump(), "probe_job_id": job_id})
    return results
