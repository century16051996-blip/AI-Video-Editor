"""Job ANALYZE_ASSET: tách cảnh nguyên liệu, thumbnail, metadata thật cho từng clip."""
from __future__ import annotations

import base64
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from ..config import settings
from ..db import repository as repo
from ..services import ai_client
from ..services.analyzer import (
    _parse_json_text,
    analyze_motion,
    detect_scenes,
    extract_evidence_frame,
    probe_meta,
)
from ..services.job_runner import JobContext
from ..services.media import resolve_ffmpeg

PROMPT = (
    "Trả về JSON duy nhất: "
    '{"caption":"mô tả ngắn tiếng Việt","objects":[{"name":"..."}],'
    '"actions":["..."],"on_screen_text":"... hoặc null","confidence":0.0-1.0}. '
    "Mô tả đúng những gì thấy được."
)


def _quality(meta, visual: dict, motion: dict) -> float:
    sharpness = min(1.0, float(visual.get("sharpness") or 0) / 500.0)
    resolution = min(1.0, (meta.width * meta.height) / (1280 * 720))
    brightness = float(visual.get("brightness") or 0.5)
    light = 1.0 - min(1.0, abs(brightness - 0.5) * 2)
    stability = 0.6 if motion.get("type") == "static" else 1.0
    return round(0.4 * sharpness + 0.25 * resolution + 0.2 * light + 0.15 * stability, 3)


def _category(visual: dict, motion: dict) -> str:
    brightness = float(visual.get("brightness") or 0.5)
    saturation = float(visual.get("saturation") or 0)
    motion_type = str(motion.get("type") or "")
    if brightness < 0.3:
        return "dark_scene"
    if motion_type.startswith("zoom"):
        return "closeup_candidate"
    if brightness > 0.65 and saturation > 0.35:
        return "bright_colorful"
    if motion_type == "static":
        return "stable_scene"
    return "moving_scene"


def _angle(motion: dict, visual: dict) -> str:
    motion_type = str(motion.get("type") or "")
    if motion_type.startswith("zoom"):
        return "close_up"
    if motion_type.startswith("pan"):
        return "pan"
    if motion_type.startswith("tilt"):
        return "tilt"
    if float(visual.get("sharpness") or 0) > 300:
        return "detail_shot"
    return "normal"


def analyze_asset(ctx: JobContext, payload: dict) -> dict:
    project_id = payload["project_id"]
    asset_id = payload["asset_id"]
    asset = repo.get_asset(asset_id)
    if not asset or asset["project_id"] != project_id:
        raise ValueError("Không tìm thấy nguyên liệu thuộc dự án này")

    ffmpeg = resolve_ffmpeg()
    path = Path(asset["path"])
    ctx.progress(0.05, "Đọc metadata nguyên liệu")
    meta = probe_meta(path)
    ctx.check_cancelled()

    ctx.progress(0.15, "Tách cảnh")
    scenes = detect_scenes(path, meta, ctx)
    repo.delete_clips_for_asset(asset_id)

    thumb_dir = settings.storage_dir / "projects" / project_id / "assets" / "thumbs"
    ai_on = ai_client.enabled()
    caption_limit = max(0, int(os.getenv("AI_MAX_ASSET_CAPTIONS", "20")))
    inserted = 0
    first_thumb: str | None = None

    for index, scene in enumerate(scenes):
        ctx.progress(0.25 + 0.7 * index / max(1, len(scenes)), f"Đánh dấu cảnh {index + 1}/{len(scenes)}")
        ctx.check_cancelled()
        thumb_path = thumb_dir / f"{asset_id[:8]}_{index}.jpg"
        extracted = extract_evidence_frame(ffmpeg, path, scene["mid"], thumb_path)
        thumbnail = str(thumb_path.relative_to(settings.storage_dir)).replace("\\", "/") if extracted else None
        if first_thumb is None:
            first_thumb = thumbnail

        motion = analyze_motion(path, meta, scene["start"], scene["end"])
        visual = scene["visual"]
        features = {
            "visual": visual,
            "motion": motion,
            "quality_source": "heuristic_opencv",
            "category": _category(visual, motion),
            "angle_proxy": _angle(motion, visual),
            "ai_status": "disabled_no_ai" if not ai_on else "pending",
        }
        caption: str | None = None
        objects: list[dict] | None = None
        actions: list[str] | None = None
        if ai_on and index < caption_limit and thumbnail:
            try:
                raw = (settings.storage_dir / thumbnail).read_bytes()
                reply = ai_client.caption([base64.b64encode(raw).decode("ascii")], PROMPT, project_id)
                parsed = _parse_json_text(reply.get("text", ""))
                caption = parsed.get("caption")
                found_objects = parsed.get("objects")
                objects = found_objects if isinstance(found_objects, list) else None
                found_actions = parsed.get("actions")
                actions = found_actions if isinstance(found_actions, list) else None
                features["ai_status"] = "ok"
                features["confidence"] = parsed.get("confidence")
            except ai_client.AIUnavailable as exc:
                features["ai_status"] = f"error: {str(exc)[:120]}"
        elif ai_on:
            features["ai_status"] = "skipped_budget"

        if objects is not None:
            features["objects"] = objects
        if actions is not None:
            features["actions"] = actions
        repo.insert_clip(
            asset_id, scene["start"], scene["end"], thumbnail, features,
            caption, _quality(meta, visual, motion),
        )
        inserted += 1

    previous = asset.get("metadata_json")
    metadata = json.loads(previous) if previous else {}
    metadata.update({
        "thumbnail": first_thumb,
        "scene_count": inserted,
        "analyzed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "analyzer": "opencv_heuristic",
    })
    repo.update_asset_metadata(asset_id, metadata)
    ctx.progress(1.0, "Hoàn tất")
    return {"asset_id": asset_id, "clip_count": inserted, "thumbnail": first_thumb}
