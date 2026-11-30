"""Hybrid matching: embedding (khi có AI) + visual/motion/duration/quality.

Không bịa caption: khi không có AI, text chỉ gồm dữ liệu đo được từ analyzer/asset manager.
Mọi trọng số được trả về trong plan để người dùng thấy nguồn điểm.
"""
from __future__ import annotations

import json
import math
import os
import re
from datetime import datetime, timezone

from ..db import repository as repo
from . import ai_client
from .job_runner import JobContext

BASE_WEIGHTS = {
    "semantic": 0.15,
    "lexical": 0.10,
    "visual": 0.30,
    "motion": 0.15,
    "duration": 0.20,
    "quality": 0.10,
}

_SCALARS = (
    ("brightness", 1.0, 0.25),
    ("saturation", 1.0, 0.25),
    ("colorfulness", 100.0, 0.25),
    ("sharpness", 500.0, 0.25),
)


def _tokens(text: str | None) -> set[str]:
    return set(re.findall(r"\w+", (text or "").lower()))


def _jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    nl = math.sqrt(sum(a * a for a in left))
    nr = math.sqrt(sum(b * b for b in right))
    return dot / (nl * nr) if nl and nr else 0.0


def _visual_similarity(left: dict, right: dict) -> float:
    parts: list[float] = []
    for key, scale, weight in _SCALARS:
        a, b = left.get(key), right.get(key)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            similarity = max(0.0, 1.0 - abs(float(a) - float(b)) / scale)
        else:
            similarity = 0.5  # thiếu số đo: điểm trung tính, không giả tạo số đo
        parts.append(similarity * weight)
    return sum(parts) / sum(weight for _, _, weight in _SCALARS)


def _motion_similarity(left: dict, right: dict) -> float:
    a = str(left.get("type") or "unknown")
    b = str(right.get("type") or "unknown")
    if a == b:
        return 1.0
    if a.startswith("zoom") and b.startswith("zoom"):
        return 0.6
    if "unknown" in (a, b):
        return 0.3
    return 0.0


def _duration_similarity(scene_duration: float, clip_duration: float) -> float:
    if scene_duration <= 0 or clip_duration <= 0:
        return 0.0
    ratio = min(scene_duration, clip_duration) / max(scene_duration, clip_duration)
    return round(ratio, 4)


def describe_scene(scene: dict) -> str:
    pieces: list[str] = []
    if scene.get("caption"):
        pieces.append(str(scene["caption"]))
    for obj in scene.get("objects") or []:
        if isinstance(obj, dict) and obj.get("name"):
            pieces.append(str(obj["name"]))
    pieces.extend(str(action) for action in (scene.get("actions") or []) if action)
    if scene.get("on_screen_text"):
        pieces.append(str(scene["on_screen_text"]))
    visual = scene.get("visual") or {}
    motion = scene.get("motion") or {}
    # Chỉ mô tả số đo thật, không suy diễn ngữ nghĩa.
    pieces.append(
        f"canh {scene.get('stage') or 'unknown'} "
        f"chuyen dong {motion.get('type') or 'unknown'} "
        f"sang {visual.get('brightness') if visual.get('brightness') is not None else '?'} "
        f"bao hoa {visual.get('saturation') if visual.get('saturation') is not None else '?'} "
        f"net {visual.get('sharpness') if visual.get('sharpness') is not None else '?'}"
    )
    return " ".join(pieces)


def describe_clip(clip: dict, features: dict) -> str:
    pieces: list[str] = [clip.get("asset_name") or ""]
    if clip.get("caption"):
        pieces.append(str(clip["caption"]))
    for obj in features.get("objects") or []:
        if isinstance(obj, dict) and obj.get("name"):
            pieces.append(str(obj["name"]))
    pieces.extend(str(action) for action in (features.get("actions") or []) if action)
    visual = features.get("visual") or {}
    motion = features.get("motion") or {}
    pieces.append(
        f"canh {features.get('category') or 'unknown'} "
        f"goc {features.get('angle_proxy') or 'unknown'} "
        f"chuyen dong {motion.get('type') or 'unknown'} "
        f"sang {visual.get('brightness') if visual.get('brightness') is not None else '?'} "
        f"bao hoa {visual.get('saturation') if visual.get('saturation') is not None else '?'} "
        f"net {visual.get('sharpness') if visual.get('sharpness') is not None else '?'}"
    )
    return " ".join(pieces)


def _stored_vector(raw: object) -> list[float] | None:
    if isinstance(raw, str) and raw.strip():
        try:
            value = json.loads(raw)
            if isinstance(value, list) and all(isinstance(item, (int, float)) for item in value):
                return [float(item) for item in value]
        except json.JSONDecodeError:
            return None
    return None


def _score(scene: dict, clip: dict, features: dict, vectors: tuple[list[float], list[float]] | None) -> dict:
    scene_text, clip_text = describe_scene(scene), describe_clip(clip, features)
    values = {
        "semantic": _cosine(*vectors) if vectors else 0.0,
        "lexical": _jaccard(_tokens(scene_text), _tokens(clip_text)),
        "visual": _visual_similarity(scene.get("visual") or {}, features.get("visual") or {}),
        "motion": _motion_similarity(scene.get("motion") or {}, features.get("motion") or {}),
        "duration": _duration_similarity(float(scene.get("duration") or 0), float(clip["end_sec"]) - float(clip["start_sec"])),
        "quality": float(clip.get("quality_score") or 0),
    }
    active = {key: BASE_WEIGHTS[key] for key in values if key != "semantic" or vectors is not None}
    if not _tokens(scene_text) or not _tokens(clip_text):
        active.pop("lexical", None)
    total_weight = sum(active.values()) or 1.0
    parts = {key: round(value, 4) for key, value in values.items() if key in active}
    score = sum(values[key] * weight for key, weight in active.items()) / total_weight
    return {
        "clip_id": clip["id"],
        "asset_name": clip.get("asset_name"),
        "start_sec": clip["start_sec"],
        "end_sec": clip["end_sec"],
        "duration_sec": round(float(clip["end_sec"]) - float(clip["start_sec"]), 3),
        "thumbnail": clip.get("thumbnail"),
        "proxy_path": clip.get("proxy_path"),
        "caption": clip.get("caption"),
        "category": features.get("category"),
        "score": round(score, 4),
        "parts": parts,
    }


def build_match_plan(project_id: str, ctx: JobContext) -> dict:
    analysis_row = repo.get_latest_analysis(project_id, "reference")
    if not analysis_row:
        raise ValueError("Dự án chưa có phân tích video mẫu. Hãy chạy Giai đoạn 2 trước.")
    analysis = json.loads(analysis_row["payload_json"])
    scenes = analysis.get("scenes") or []
    if not scenes:
        raise ValueError("Phân tích video mẫu không có cảnh nào")

    clips = repo.list_clips(project_id)
    if not clips:
        raise ValueError("Chưa có clip nguyên liệu. Hãy tách cảnh ở Giai đoạn 3 trước.")

    ctx.progress(0.1, "Chuẩn bị mô tả cảnh và clip")
    parsed = []
    for clip in clips:
        try:
            features = json.loads(clip["features_json"])
        except json.JSONDecodeError:
            features = {}
        parsed.append((clip, features))

    embedding_status = "disabled_no_ai"
    scene_vectors: list[list[float] | None] = [None] * len(scenes)
    if ai_client.enabled():
        ctx.progress(0.25, "Tạo embedding bằng AI Service")
        texts = [describe_scene(scene) for scene in scenes] + [describe_clip(clip, f) for clip, f in parsed]
        try:
            response = ai_client.embed(texts)
            vectors = response.get("vectors") or []
            if len(vectors) == len(texts):
                scene_vectors = vectors[:len(scenes)]
                for (clip, _), vector in zip(parsed, vectors[len(scenes):]):
                    repo.update_clip_embedding(clip["id"], vector)
                embedding_status = f"ok:model={response.get('model') or 'unknown'}"
            else:
                embedding_status = "error: AI trả sai số vector"
        except ai_client.AIUnavailable as exc:
            embedding_status = f"error: {str(exc)[:160]}"

    clip_vectors = [_stored_vector(clip.get("embedding")) for clip, _ in parsed]
    limit = max(1, int(os.getenv("MATCH_CANDIDATES", "8")))
    matched: list[dict] = []
    total = len(scenes)
    for index, scene in enumerate(scenes):
        ctx.progress(0.4 + 0.55 * index / max(1, total), f"So khớp cảnh {index + 1}/{total}")
        ctx.check_cancelled()
        pairs: list[dict] = []
        for position, (clip, features) in enumerate(parsed):
            vectors = None
            if scene_vectors[index] and clip_vectors[position]:
                vectors = (scene_vectors[index], clip_vectors[position])
            pairs.append(_score(scene, clip, features, vectors))
        pairs.sort(key=lambda item: (-item["score"], item["clip_id"]))
        matched.append({
            "scene_id": scene["id"],
            "index": scene["index"],
            "stage": scene.get("stage"),
            "start": scene["start"],
            "end": scene["end"],
            "duration": scene["duration"],
            "evidence_frame": scene.get("evidence_frame"),
            "scene_text": describe_scene(scene),
            "decision": "pending",
            "selected_clip_id": pairs[0]["clip_id"] if pairs else None,
            "candidates": pairs[:limit],
        })

    payload = {
        "version": 1,
        "project_id": project_id,
        "analysis_id": analysis_row["id"],
        "source": "ai_embeddings" if embedding_status.startswith("ok") else "code_first_hybrid",
        "embedding_status": embedding_status,
        "weights": BASE_WEIGHTS,
        "scene_count": len(scenes),
        "clip_count": len(clips),
        "scenes": matched,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    plan_id = repo.save_match_plan(project_id, payload)
    payload["plan_id"] = plan_id
    repo.update_match_plan(plan_id, payload)
    ctx.progress(1.0, "Hoàn tất so khớp")
    return {"plan_id": plan_id, "scene_count": len(scenes), "source": payload["source"]}
