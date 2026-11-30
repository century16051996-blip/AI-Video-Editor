from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from ..db import repository as repo
from ..schemas.job import JobOut, JobType
from ..schemas.matching import MatchDecision
from ..services.job_runner import get_runner

router = APIRouter()


@router.post("/api/projects/{project_id}/match", status_code=201)
def create_match_plan(project_id: str) -> JobOut:
    if not repo.get_project(project_id):
        raise HTTPException(404, "Không tìm thấy dự án")
    payload = {"project_id": project_id}
    job = repo.create_job(JobType.BUILD_MATCH_PLAN.value, project_id, payload)
    get_runner().submit(job["id"], JobType.BUILD_MATCH_PLAN, payload)
    return JobOut.from_row(job)


@router.get("/api/projects/{project_id}/matching")
def get_match_plan(project_id: str) -> dict | None:
    row = repo.get_latest_match_plan(project_id)
    if not row:
        return None
    return {"id": row["id"], "created_at": row["created_at"], "plan": json.loads(row["payload_json"])}


@router.patch("/api/match-plans/{plan_id}/scenes/{scene_id}")
def decide_scene(plan_id: str, scene_id: str, body: MatchDecision) -> dict:
    row = repo.get_match_plan(plan_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy bản so khớp")
    plan = json.loads(row["payload_json"])
    target = next((scene for scene in plan.get("scenes", []) if scene.get("scene_id") == scene_id), None)
    if not target:
        raise HTTPException(404, "Không tìm thấy cảnh trong bản so khớp")

    clip_id = body.clip_id
    if clip_id and body.decision != "rejected":
        clip = repo.get_clip(clip_id)
        asset = repo.get_asset(clip["asset_id"]) if clip else None
        if not clip or not asset or asset["project_id"] != plan["project_id"]:
            raise HTTPException(400, "Clip không thuộc dự án này")
        if not any(candidate["clip_id"] == clip_id for candidate in target.get("candidates", [])):
            raise HTTPException(400, "Clip không nằm trong danh sách đề xuất của cảnh này")

    target["decision"] = body.decision
    target["selected_clip_id"] = None if body.decision == "rejected" else (clip_id or target["selected_clip_id"])
    repo.update_match_plan(plan_id, plan)
    return {"plan_id": plan_id, "scene_id": scene_id, **target}
