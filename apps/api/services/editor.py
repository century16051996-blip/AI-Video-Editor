"""Tạo edit plan từ match plan đã duyệt. Không tự bịa cảnh hay lời thoại."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from ..db import repository as repo


def _transcript_lines(project_id: str, scenes: list[dict]) -> tuple[str, list[dict]]:
    analysis_row = repo.get_latest_analysis(project_id, "reference")
    if not analysis_row:
        return "none", []
    analysis = json.loads(analysis_row["payload_json"])
    audio = analysis.get("audio") or {}
    transcript = audio.get("transcript") or []
    if audio.get("transcript_status") != "ok" or not transcript:
        return "none", []

    output: list[dict] = []
    for line in transcript:
        start, end = line.get("start"), line.get("end")
        if not isinstance(start, (int, float)) or not isinstance(end, (int, float)):
            continue
        midpoint = (float(start) + float(end)) / 2
        for scene in scenes:
            if float(scene["source_start"]) <= midpoint <= float(scene["source_end"]):
                span = max(0.001, float(scene["source_end"]) - float(scene["source_start"]))
                offset = (float(start) - float(scene["source_start"])) / span
                duration = (float(end) - float(start)) / span
                offset = max(0.0, min(0.99, offset))
                duration = max(0.2, min(1.0 - offset, duration))
                output.append({
                    "start": round(float(scene["timeline_start"]) + offset * float(scene["requested_duration"]), 3),
                    "end": round(float(scene["timeline_start"]) + (offset + duration) * float(scene["requested_duration"]), 3),
                    "text": str(line.get("text") or ""),
                })
                break
    return ("transcript" if output else "none"), output


def build_edit_plan(project_id: str) -> dict:
    match_row = repo.get_latest_match_plan(project_id)
    if not match_row:
        raise ValueError("Dự án chưa có bản matching. Hãy chạy Giai đoạn 4 trước.")
    match_plan = json.loads(match_row["payload_json"])

    items: list[dict] = []
    cursor = 0.0
    for scene in match_plan.get("scenes", []):
        clip_id = scene.get("selected_clip_id")
        if scene.get("decision") == "rejected" or not clip_id:
            continue
        clip = repo.get_clip(clip_id)
        asset = repo.get_asset(clip["asset_id"]) if clip else None
        if not clip or not asset or asset["project_id"] != project_id:
            continue
        source_duration = float(clip["end_sec"]) - float(clip["start_sec"])
        requested = min(max(0.2, float(scene.get("duration") or source_duration)), source_duration)
        items.append({
            "scene_id": scene["scene_id"],
            "index": scene["index"],
            "stage": scene.get("stage"),
            "clip_id": clip_id,
            "asset_name": clip.get("asset_name"),
            "source_path": clip["asset_path"],
            "source_start": float(clip["start_sec"]),
            "source_end": float(clip["end_sec"]),
            "source_duration": round(source_duration, 3),
            "source_start_scene": float(scene["start"]),
            "source_end_scene": float(scene["end"]),
            "timeline_start": round(cursor, 3),
            "requested_duration": round(requested, 3),
            "caption": None,
            "thumbnail": clip.get("thumbnail"),
            "proxy_path": clip.get("proxy_path"),
            "transition": "cut",
        })
        cursor += requested

    if not items:
        raise ValueError("Không có cảnh nào được duyệt để dựng timeline")

    subtitle_source, subtitle_lines = _transcript_lines(project_id, items)
    payload = {
        "version": 1,
        "project_id": project_id,
        "match_plan_id": match_row["id"],
        "items": items,
        "total_duration": round(cursor, 3),
        "subtitles": {
            "enabled": bool(subtitle_lines),
            "source": subtitle_source,
            "lines": subtitle_lines,
        },
        "music": {"asset_id": None, "path": None, "volume": 0.35, "status": "none"},
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    plan_id = repo.save_edit_plan(project_id, payload)
    payload["plan_id"] = plan_id
    repo.update_edit_plan(plan_id, payload)
    return payload
