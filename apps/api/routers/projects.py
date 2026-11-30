from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..db import repository as repo
from ..schemas.project import MediaOut, ProjectCreate, ProjectOut

router = APIRouter()


@router.get("")
def list_projects() -> list[ProjectOut]:
    return [ProjectOut.from_row(row) for row in repo.list_projects()]


@router.post("", status_code=201)
def create_project(body: ProjectCreate) -> ProjectOut:
    return ProjectOut.from_row(repo.create_project(body.name.strip()))


@router.get("/{project_id}")
def get_project(project_id: str) -> ProjectOut:
    row = repo.get_project(project_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy dự án")
    return ProjectOut.from_row(row)


@router.get("/{project_id}/assets")
def list_assets(project_id: str) -> list[MediaOut]:
    if not repo.get_project(project_id):
        raise HTTPException(404, "Không tìm thấy dự án")
    return [MediaOut.from_row(row) for row in repo.list_assets(project_id)]
