from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from ..db import repository as repo
from ..schemas.editor import EditPlanPatch
from ..services.editor import build_edit_plan

router = APIRouter()


@router.post("/api/projects/{project_id}/edit-plan", status_code=201)
def create_edit_plan(project_id: str) -> dict:
    try:
        plan = build_edit_plan(project_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"id": plan["plan_id"], "updated_at": plan["updated_at"], "plan": plan}


@router.get("/api/projects/{project_id}/edit-plan")
def get_edit_plan(project_id: str) -> dict | None:
    row = repo.get_latest_edit_plan(project_id)
    if not row:
        return None
    return {"id": row["id"], "updated_at": row["updated_at"], "plan": json.loads(row["payload_json"])}


@router.patch("/api/projects/{project_id}/edit-plan")
def patch_edit_plan(project_id: str, body: EditPlanPatch) -> dict:
    row = repo.get_latest_edit_plan(project_id)
    if not row:
        raise HTTPException(404, "Chưa có edit plan")
    plan = json.loads(row["payload_json"])

    if body.items is not None:
        available = {item["scene_id"]: item for item in plan["items"]}
        seen: set[str] = set()
        updated: list[dict] = []
        for patch in body.items:
            if patch.scene_id not in available or patch.scene_id in seen:
                raise HTTPException(400, f"Cảnh {patch.scene_id} không hợp lệ hoặc bị lặp")
            seen.add(patch.scene_id)
            item = dict(available[patch.scene_id])
            if patch.requested_duration is not None:
                item["requested_duration"] = round(
                    max(0.2, min(float(patch.requested_duration), float(item["source_duration"]))), 3
                )
            if patch.caption is not None:
                item["caption"] = patch.caption.strip()[:200] or None
            updated.append(item)
        if not updated:
            raise HTTPException(400, "Timeline không được rỗng")
        cursor = 0.0
        for item in updated:
            item["timeline_start"] = round(cursor, 3)
            cursor += float(item["requested_duration"])
        plan["items"] = updated
        plan["total_duration"] = round(cursor, 3)

    if body.subtitles is not None:
        subtitles = body.subtitles
        if subtitles.source == "manual":
            lines: list[dict] = []
            for line in subtitles.lines:
                start, end, text = line.get("start"), line.get("end"), str(line.get("text") or "").strip()
                if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
                    raise HTTPException(400, "Dòng phụ đề cần start/end là số")
                if float(end) <= float(start) or not text:
                    raise HTTPException(400, "Dòng phụ đề không hợp lệ")
                lines.append({
                    "start": round(float(start), 3),
                    "end": round(float(end), 3),
                    "text": text[:200],
                })
            plan["subtitles"] = {"enabled": subtitles.enabled, "source": "manual", "lines": lines}
        elif subtitles.source == "transcript":
            plan["subtitles"]["source"] = "transcript"
            plan["subtitles"]["enabled"] = bool(plan["subtitles"].get("lines")) and subtitles.enabled
        else:
            plan["subtitles"] = {"enabled": False, "source": "none", "lines": []}

    if body.music is not None:
        if body.music.asset_id:
            asset = repo.get_asset(body.music.asset_id)
            if not asset or asset["project_id"] != project_id:
                raise HTTPException(400, "Nhạc nền phải là nguyên liệu của dự án này")
            plan["music"] = {
                "asset_id": asset["id"], "path": asset["path"],
                "volume": body.music.volume, "status": "attached",
            }
        else:
            plan["music"] = {"asset_id": None, "path": None, "volume": body.music.volume, "status": "none"}

    plan["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    repo.update_edit_plan(row["id"], plan)
    return {"id": row["id"], "updated_at": plan["updated_at"], "plan": plan}
