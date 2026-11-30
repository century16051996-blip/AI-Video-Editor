"""Video Analyzer: mọi con số đều đến từ OpenCV/FFmpeg hoặc AI (nếu bật).

Không nạp toàn bộ video vào RAM: đọc frame theo stream, mẫu 5 frame/giây.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import wave
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from ..config import settings
from ..schemas.analysis import AudioAnalysis, Scene, Stage, VideoAnalysis, VideoMeta
from . import ai_client
from .job_runner import JobContext
from .media import aspect_label, resolve_ffmpeg

SAMPLE_W, SAMPLE_H = 160, 90
MIN_SCENE_SEC = 0.6
AUDIO_WINDOW_SEC = 0.02
STAGE_RANGES = [
    ("hook", 0.00, 0.12, "3 cảnh đầu / 12% đầu video"),
    ("intro", 0.12, 0.28, "phần giới thiệu sau hook"),
    ("body", 0.28, 0.60, "thân nội dung chính"),
    ("illustration", 0.60, 0.75, "cận cảnh/minh họa: ưu tiên cảnh zoom hoặc ít chuyển động"),
    ("climax", 0.75, 0.90, "cao trào: cảnh có năng lượng hình ảnh + âm thanh cao nhất"),
    ("cta", 0.90, 1.01, "phần kết / call-to-action"),
]


def _read_at(cap: cv2.VideoCapture, frame_index: int):
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, frame_index))
    ok, frame = cap.read()
    return frame if ok else None


def probe_meta(path: Path) -> VideoMeta:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"Không mở được video: {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    cap.release()
    return VideoMeta(
        duration_sec=round(count / fps, 3) if fps > 0 else 0.0,
        fps=round(fps, 3) if fps > 0 else None,
        frame_count=count,
        width=width,
        height=height,
        aspect=aspect_label(width, height),
    )


def _features(frame: np.ndarray) -> dict:
    small = cv2.resize(frame, (SAMPLE_W, SAMPLE_H))
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1], None, [24, 16], [0, 180, 0, 256])
    cv2.normalize(hist, hist)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    r = small[:, :, 2].astype(np.float32)
    g = small[:, :, 1].astype(np.float32)
    b = small[:, :, 0].astype(np.float32)
    rg = np.abs(r - g)
    yb = np.abs(0.5 * (r + g) - b)
    colorfulness = float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))
    return {
        "hist": hist,
        "gray": gray,
        "brightness": float(np.mean(gray)) / 255.0,
        "saturation": float(np.mean(hsv[:, :, 1])) / 255.0,
        "colorfulness": colorfulness,
        "sharpness": float(cv2.Laplacian(gray, cv2.CV_64F).var()),
    }


def detect_scenes(path: Path, meta: VideoMeta, ctx: JobContext) -> list[dict]:
    cap = cv2.VideoCapture(str(path))
    fps = meta.fps or 30.0
    interval = max(1, int(round(fps / 5)))
    samples: list[tuple[float, dict]] = []
    index = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if index % interval == 0:
            samples.append((index / fps, _features(frame)))
            if len(samples) % 40 == 0:
                ctx.progress(0.08 + 0.32 * min(1.0, index / max(1, meta.frame_count)), "Đọc frame để phát hiện cảnh")
                ctx.check_cancelled()
        index += 1
    cap.release()

    if len(samples) < 2:
        return [{
            "start": 0.0, "end": meta.duration_sec,
            "visual": _summary_visual([samples[0][1]] if samples else []),
            "transition_in": "cut", "mid": meta.duration_sec / 2,
        }]

    scores: list[float] = []
    for previous, current in zip(samples, samples[1:]):
        pixel = float(np.mean(cv2.absdiff(previous[1]["gray"], current[1]["gray"]))) / 255.0
        hist = 1.0 - float(cv2.compareHist(previous[1]["hist"], current[1]["hist"], cv2.HISTCMP_CORREL))
        scores.append(0.6 * pixel + 0.4 * hist)

    values = np.array(scores)
    threshold = max(0.12, float(values.mean() + 1.2 * values.std()))
    boundaries = [0]
    for i, score in enumerate(scores):
        gap = samples[i + 1][0] - samples[boundaries[-1]][0]
        if score > threshold and gap >= MIN_SCENE_SEC:
            boundaries.append(i + 1)
    boundaries.append(len(samples))

    result: list[dict] = []
    for number, (begin, finish) in enumerate(zip(boundaries[:-1], boundaries[1:])):
        segment = samples[begin:finish]
        if not segment:
            continue
        start = segment[0][0]
        end = meta.duration_sec if finish == len(samples) else samples[finish][0]
        transition = "cut"
        if number > 0 and begin - 1 >= 0:
            transition = "dissolve" if scores[begin - 1] < threshold * 1.8 else "cut"
        result.append({
            "start": round(start, 3),
            "end": round(end, 3),
            "visual": _summary_visual([item[1] for item in segment]),
            "transition_in": transition,
            "mid": round((start + end) / 2, 3),
        })
    return result


def _summary_visual(features: list[dict]) -> dict:
    if not features:
        return {"brightness": None, "saturation": None, "colorfulness": None, "sharpness": None}
    return {
        "brightness": round(float(np.mean([f["brightness"] for f in features])), 3),
        "saturation": round(float(np.mean([f["saturation"] for f in features])), 3),
        "colorfulness": round(float(np.mean([f["colorfulness"] for f in features])), 2),
        "sharpness": round(float(np.mean([f["sharpness"] for f in features])), 2),
    }


def analyze_motion(path: Path, meta: VideoMeta, start: float, end: float) -> dict:
    fps = meta.fps or 30.0
    cap = cv2.VideoCapture(str(path))
    first = _read_at(cap, int(start * fps))
    last = _read_at(cap, max(0, int((end - 0.05) * fps)))
    cap.release()
    if first is None or last is None:
        return {"type": "unknown", "magnitude": 0.0, "zoom_ratio": None, "source": "opencv_lk"}
    g0 = cv2.cvtColor(cv2.resize(first, (SAMPLE_W, SAMPLE_H)), cv2.COLOR_BGR2GRAY)
    g1 = cv2.cvtColor(cv2.resize(last, (SAMPLE_W, SAMPLE_H)), cv2.COLOR_BGR2GRAY)
    corners = cv2.goodFeaturesToTrack(g0, 40, 0.01, 8)
    if corners is None or len(corners) < 4:
        return {"type": "static", "magnitude": 0.0, "zoom_ratio": 1.0, "source": "opencv_lk"}
    next_points, status, _ = cv2.calcOpticalFlowPyrLK(g0, g1, corners, None)
    valid = status.ravel() == 1
    if int(valid.sum()) < 4:
        return {"type": "static", "magnitude": 0.0, "zoom_ratio": 1.0, "source": "opencv_lk"}
    a = corners[valid].reshape(-1, 2)
    b = next_points[valid].reshape(-1, 2)
    displacement = (b - a).mean(axis=0)
    zoom = float(np.linalg.norm(b - b.mean(axis=0), axis=1).mean() /
                 max(1e-3, np.linalg.norm(a - a.mean(axis=0), axis=1).mean()))
    magnitude = float(np.linalg.norm(displacement))
    if abs(zoom - 1.0) > 0.08:
        kind = "zoom_in" if zoom > 1 else "zoom_out"
    elif abs(displacement[0]) > abs(displacement[1]) * 1.5 and magnitude > 1.5:
        kind = "pan_right" if displacement[0] > 0 else "pan_left"
    elif abs(displacement[1]) > abs(displacement[0]) * 1.5 and magnitude > 1.5:
        kind = "tilt_down" if displacement[1] > 0 else "tilt_up"
    elif magnitude > 2.0:
        kind = "camera_move"
    else:
        kind = "static"
    return {
        "type": kind,
        "magnitude": round(magnitude, 2),
        "zoom_ratio": round(zoom, 3),
        "source": "opencv_lk",
    }


def extract_evidence_frame(ffmpeg: str, path: Path, at_sec: float, dest: Path) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{at_sec:.3f}", "-i", str(path),
         "-frames:v", "1", "-vf", "scale=320:-2", "-q:v", "5", str(dest)],
        capture_output=True,
    )
    return result.returncode == 0 and dest.exists()


def extract_and_analyze_audio(ffmpeg: str, path: Path, wav_path: Path) -> tuple[AudioAnalysis, list[float]]:
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000",
         "-f", "wav", str(wav_path)],
        capture_output=True,
    )
    if result.returncode != 0 or not wav_path.exists():
        return AudioAnalysis(source="none"), []

    try:
        with wave.open(str(wav_path), "rb") as handle:
            rate = handle.getframerate()
            window = max(1, int(rate * AUDIO_WINDOW_SEC))
            rms: list[float] = []
            zcr: list[float] = []
            while True:
                data = handle.readframes(window)
                if not data:
                    break
                samples = np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0
                if samples.size == 0:
                    break
                rms.append(float(np.sqrt(np.mean(samples ** 2))))
                zcr.append(float(np.mean(np.abs(np.diff(np.sign(samples))))))
    except wave.Error:
        return AudioAnalysis(source="none"), []

    if not rms:
        return AudioAnalysis(source="ffmpeg_pcm"), []

    values = np.array(rms)
    silence = float(np.mean(values < max(0.01, values.mean() * 0.4)))
    jumps = np.diff(values)
    onsets = int(np.sum(jumps > max(0.02, float(jumps.mean() + jumps.std()))))
    bpm: float | None = None
    if len(values) > 60:
        envelope = values - values.mean()
        correlation = np.correlate(envelope, envelope, "full")[len(envelope) - 1:]
        low = int(0.3 / AUDIO_WINDOW_SEC)
        high = int(1.2 / AUDIO_WINDOW_SEC)
        if high < len(correlation):
            lag = int(np.argmax(correlation[low:high])) + low
            bpm = round(60.0 / (lag * AUDIO_WINDOW_SEC), 1) if lag > 0 else None
    mean_zcr = float(np.mean(zcr))
    kind = "speech_likely" if silence > 0.25 and mean_zcr < 0.12 else (
        "music_likely" if mean_zcr > 0.15 else "unknown"
    )
    analysis = AudioAnalysis(
        source="ffmpeg_pcm",
        duration_sec=round(len(values) * AUDIO_WINDOW_SEC, 3),
        rms_mean=round(float(values.mean()), 5),
        rms_peak=round(float(values.max()), 5),
        silence_ratio=round(silence, 3),
        onset_count=onsets,
        bpm=bpm,
        sound_type_proxy=kind,
    )
    return analysis, rms


def _rms_at(rms: list[float], second: float) -> float:
    index = int(second / AUDIO_WINDOW_SEC)
    return rms[index] if 0 <= index < len(rms) else 0.0


def classify_stages(scenes: list[Scene], rms: list[float]) -> list[Stage]:
    if not scenes:
        return []
    buckets: dict[str, list[Scene]] = {name: [] for name, *_ in STAGE_RANGES}

    # Ngữ nghĩa: cảnh đầu là Hook, cảnh cuối là CTA (kể cả video rất ngắn).
    scenes[0].stage = "hook"
    buckets["hook"].append(scenes[0])
    if len(scenes) == 1:
        return [Stage(
            name="hook", start=scenes[0].start, end=scenes[0].end,
            scene_ids=[scenes[0].id], rationale="video chỉ có 1 cảnh nên không tách được CTA",
        )]
    scenes[-1].stage = "cta"
    buckets["cta"].append(scenes[-1])

    total = sum(scene.duration for scene in scenes) or 1.0
    for scene in scenes[1:-1]:
        fraction = (scene.start + scene.duration / 2) / total
        for name, low, high, _ in STAGE_RANGES:
            if name in {"hook", "cta"}:
                continue
            if low <= fraction < high:
                buckets[name].append(scene)
                scene.stage = name
                break
        else:
            buckets["body"].append(scene)
            scene.stage = "body"

    def energy(scene: Scene) -> float:
        visual = scene.visual or {}
        motion = scene.motion or {}
        return (float(visual.get("brightness") or 0) * 0.3
                + float(motion.get("magnitude") or 0) * 0.05
                + _rms_at(rms, scene.mid) * 3)

    for special in ("illustration", "climax"):
        candidates = buckets[special]
        if len(candidates) <= 1:
            continue
        chosen = max(candidates, key=energy) if special == "climax" else min(
            candidates, key=lambda s: float((s.motion or {}).get("magnitude") or 0)
        )
        for scene in candidates:
            if scene is not chosen:
                scene.stage = "body"
                buckets["body"].append(scene)
        buckets[special] = [chosen]

    stages: list[Stage] = []
    for name, low, high, rationale in STAGE_RANGES:
        group = buckets[name]
        if not group:
            continue
        stages.append(Stage(
            name=name,
            start=round(group[0].start, 3),
            end=round(group[-1].end, 3),
            scene_ids=[scene.id for scene in group],
            rationale=rationale,
        ))
    return stages


def _parse_json_text(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    return {"caption": text.strip(), "confidence": None}


def enrich_with_ai(
    scenes: list[Scene], audio: AudioAnalysis, wav_path: Path, project_id: str, ctx: JobContext
) -> dict[str, str]:
    sources = {"visual": "opencv", "audio": "ffmpeg_pcm", "ai": "not_available"}
    if not ai_client.enabled():
        audio.transcript_status = "disabled_no_ai"
        for scene in scenes:
            scene.ai_status = "disabled_no_ai"
        return sources

    prompt = (
        "Trả về JSON duy nhất, không giải thích: "
        '{"caption":"mô tả ngắn bằng tiếng Việt","objects":[{"name":"..."}],'
        '"actions":["..."],"on_screen_text":"... hoặc null","confidence":0.0-1.0}. '
        "Chỉ mô tả những gì nhìn thấy thật trong ảnh."
    )
    limit = max(0, int(os.getenv("AI_MAX_CAPTIONS_PER_ANALYSIS", "8")))
    success = 0
    for scene in scenes[:limit]:
        ctx.check_cancelled()
        if not scene.evidence_frame:
            continue
        image = Path(scene.evidence_frame)
        if not image.exists():
            continue
        encoded = base64.b64encode(image.read_bytes()).decode("ascii")
        try:
            reply = ai_client.caption([encoded], prompt, project_id)
            parsed = _parse_json_text(reply.get("text", ""))
            scene.caption = parsed.get("caption")
            objects = parsed.get("objects")
            scene.objects = objects if isinstance(objects, list) else None
            actions = parsed.get("actions")
            scene.actions = actions if isinstance(actions, list) else None
            scene.on_screen_text = parsed.get("on_screen_text") or None
            confidence = parsed.get("confidence")
            scene.confidence = float(confidence) if isinstance(confidence, (int, float)) else None
            scene.ai_status = "ok"
            success += 1
        except ai_client.AIUnavailable as exc:
            scene.ai_status = f"error: {str(exc)[:120]}"
            break
    for scene in scenes[limit:]:
        scene.ai_status = "skipped_budget"

    if wav_path.exists():
        try:
            reply = ai_client.transcribe(str(wav_path), project_id)
            segments = reply.get("segments") or []
            audio.transcript = [
                {"start": item.get("start"), "end": item.get("end"), "text": item.get("text", "")}
                for item in segments
            ]
            audio.transcript_status = "ok"
        except ai_client.AIUnavailable as exc:
            audio.transcript_status = f"error: {str(exc)[:120]}"
    sources["ai"] = "enabled" if success else "requested_but_unavailable"
    return sources


def analyze_video(path: Path, project_id: str, reference_id: str, ctx: JobContext) -> VideoAnalysis:
    ffmpeg = resolve_ffmpeg()
    ctx.progress(0.02, "Đọc metadata")
    meta = probe_meta(path)
    if meta.duration_sec <= 0:
        raise ValueError("Không xác định được thời lượng video")
    ctx.check_cancelled()

    ctx.progress(0.10, "Phát hiện cảnh")
    raw_scenes = detect_scenes(path, meta, ctx)
    ctx.check_cancelled()

    analysis_dir = settings.storage_dir / "projects" / project_id / "analysis"
    frames_dir = analysis_dir / "frames"
    wav_path = analysis_dir / "audio.wav"
    scenes: list[Scene] = []
    for number, raw in enumerate(raw_scenes):
        ctx.progress(0.45 + 0.15 * number / max(1, len(raw_scenes)), f"Phân tích cảnh {number + 1}/{len(raw_scenes)}")
        ctx.check_cancelled()
        frame_dest = frames_dir / f"scene_{number}.jpg"
        extracted = extract_evidence_frame(ffmpeg, path, raw["mid"], frame_dest)
        relative = str(frame_dest.relative_to(settings.storage_dir)).replace("\\", "/") if extracted else None
        scenes.append(Scene(
            id=f"s{number + 1}",
            index=number + 1,
            start=raw["start"],
            end=raw["end"],
            duration=round(raw["end"] - raw["start"], 3),
            transition_in=raw["transition_in"],
            visual=raw["visual"],
            motion=analyze_motion(path, meta, raw["start"], raw["end"]),
            evidence_frame=relative,
        ))

    ctx.progress(0.62, "Phân tích âm thanh")
    audio, rms = extract_and_analyze_audio(ffmpeg, path, wav_path)
    ctx.check_cancelled()

    ctx.progress(0.75, "Phân loại giai đoạn")
    stages = classify_stages(scenes, rms)

    ctx.progress(0.80, "Trích xuất nội dung bằng AI (nếu bật)")
    sources = enrich_with_ai(scenes, audio, wav_path, project_id, ctx)

    storyboard = [
        {
            "index": scene.index,
            "time": f"{scene.start:.2f}-{scene.end:.2f}s",
            "stage": scene.stage,
            "transition_in": scene.transition_in,
            "visual": scene.visual,
            "motion": scene.motion,
            "caption": scene.caption,
        }
        for scene in scenes
    ]
    ctx.progress(1.0, "Hoàn tất phân tích")
    return VideoAnalysis(
        project_id=project_id,
        reference_id=reference_id,
        meta=meta,
        scenes=scenes,
        stages=stages,
        audio=audio,
        storyboard=storyboard,
        sources=sources,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
