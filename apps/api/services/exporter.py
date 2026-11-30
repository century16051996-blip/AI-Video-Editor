"""Export bằng FFmpeg filter_complex: concat, scale/pad, ASS, nhạc nền.

Tiến trình đọc từ -progress pipe:1; subprocess đăng ký với JobContext để hủy thật.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from ..config import settings
from ..db import repository as repo
from .job_runner import JobCancelled, JobContext
from .media import resolve_ffmpeg

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{sub_font},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,0,2,30,30,40,1
Style: Caption,Arial,{cap_font},&H0000FFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,3,0,8,30,30,50,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def target_size(aspect: str, resolution: int) -> tuple[int, int]:
    even = lambda value: int(value) // 2 * 2
    if aspect == "9:16":
        return resolution, even(round(resolution * 16 / 9))
    if aspect == "16:9":
        return even(round(resolution * 16 / 9)), resolution
    if aspect == "4:5":
        return resolution, even(round(resolution * 5 / 4))
    return resolution, resolution


def _ass_time(seconds: float) -> str:
    total = max(0.0, float(seconds))
    hours = int(total // 3600)
    minutes = int((total % 3600) // 60)
    secs = int(total % 60)
    hundredths = int((total - int(total)) * 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{hundredths:02d}"


def _ass_text(text: str) -> str:
    clean = str(text).replace("{", "(").replace("}", ")")
    return clean.replace("\r\n", "\\N").replace("\n", "\\N")


def _build_ass(plan: dict, width: int, height: int, destination: Path) -> bool:
    lines: list[str] = []
    subtitles = plan.get("subtitles") or {}
    if subtitles.get("enabled"):
        for line in subtitles.get("lines") or []:
            text = str(line.get("text") or "").strip()
            if not text:
                continue
            lines.append(
                f"Dialogue: 0,{_ass_time(line['start'])},{_ass_time(line['end'])},"
                f"Default,,0,0,0,,{_ass_text(text)}"
            )
    for item in plan.get("items") or []:
        caption = str(item.get("caption") or "").strip()
        if not caption:
            continue
        start = float(item["timeline_start"])
        end = start + float(item["requested_duration"])
        lines.append(
            f"Dialogue: 1,{_ass_time(start)},{_ass_time(end)},"
            f"Caption,,0,0,0,,{_ass_text(caption)}"
        )
    if not lines:
        return False
    header = ASS_HEADER.format(
        width=width, height=height,
        sub_font=max(24, int(height * 0.045)),
        cap_font=max(28, int(height * 0.055)),
    )
    destination.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    return True


def export_video(project_id: str, settings_payload: dict, ctx: JobContext) -> dict:
    edit_row = repo.get_latest_edit_plan(project_id)
    if not edit_row:
        raise ValueError("Dự án chưa có edit plan")
    plan = json.loads(edit_row["payload_json"])
    items = plan.get("items") or []
    if not items:
        raise ValueError("Timeline trống, không thể export")

    aspect = settings_payload["aspect"]
    resolution = int(settings_payload["resolution"])
    fps = int(settings_payload["fps"])
    crf = int(settings_payload.get("crf", 20))
    width, height = target_size(aspect, resolution)
    total = float(plan["total_duration"])
    if total <= 0:
        raise ValueError("Thời lượng timeline không hợp lệ")

    destination_dir = settings.storage_dir / "projects" / project_id / "exports"
    destination_dir.mkdir(parents=True, exist_ok=True)
    base_settings = {
        "aspect": aspect, "resolution": resolution, "fps": fps, "crf": crf,
        "edit_plan_id": edit_row["id"], "status": "running",
    }
    export_id = repo.create_export(project_id, "", base_settings)

    overlay_name = "overlay.ass"
    has_overlay = _build_ass(plan, width, height, destination_dir / overlay_name)
    output = destination_dir / f"{export_id}_{aspect}_{resolution}.mp4"

    command = [resolve_ffmpeg(), "-y", "-loglevel", "error", "-nostats"]
    for item in items:
        command += [
            "-ss", f"{float(item['source_start']):.3f}",
            "-t", f"{float(item['requested_duration']):.3f}",
            "-i", item["source_path"],
        ]
    music = plan.get("music") or {}
    music_path = music.get("path") if music.get("status") == "attached" else None
    if music_path and Path(music_path).exists():
        command += ["-stream_loop", "-1", "-i", music_path]

    filters: list[str] = []
    for index, item in enumerate(items):
        duration = float(item["requested_duration"])
        filters.append(
            f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=decrease,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black,setsar=1,"
            f"fps={fps},trim=duration={duration:.3f},setpts=PTS-STARTPTS[v{index}]"
        )
    concatenated = "".join(f"[v{index}]" for index in range(len(items)))
    filters.append(f"{concatenated}concat=n={len(items)}:v=1:a=0[vcat]")
    if has_overlay:
        filters.append(f"[vcat]ass={overlay_name}[vout]")
    else:
        filters.append(f"[vcat]null[vout]")
    command += ["-filter_complex", ";".join(filters), "-map", "[vout]"]

    if music_path and Path(music_path).exists():
        volume = float(music.get("volume", 0.35))
        command += [
            "-map", f"{len(items)}:a", "-af", f"volume={volume:.3f}",
            "-t", f"{total:.3f}", "-c:a", "aac", "-b:a", "128k",
        ]
    else:
        command += ["-an"]

    command += [
        "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
        "-pix_fmt", "yuv420p", "-r", str(fps), "-movflags", "+faststart",
        "-progress", "pipe:1", str(output),
    ]

    try:
        ctx.progress(0.02, "Bắt đầu dựng video")
        process = subprocess.Popen(
            command, cwd=destination_dir, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        ctx.register_process(process)
        try:
            assert process.stdout is not None
            for line in process.stdout:
                line = line.strip()
                if line.startswith("out_time_us="):
                    elapsed = int(line.split("=", 1)[1]) / 1_000_000.0
                    ctx.progress(min(0.98, elapsed / total), "Đang dựng video")
                elif line.startswith("out_time_ms="):
                    try:
                        elapsed = int(line.split("=", 1)[1]) / 1_000_000.0
                        ctx.progress(min(0.98, elapsed / total), "Đang dựng video")
                    except ValueError:
                        pass
                ctx.check_cancelled()
            code = process.wait()
        finally:
            if process.poll() is None:
                process.kill()
        if code != 0 or not output.exists():
            error = (process.stderr.read() if process.stderr else "").strip()[:500]
            raise RuntimeError(f"FFmpeg export thất bại: {error}")
    except JobCancelled as exc:
        repo.finalize_export(export_id, "", {**base_settings, "status": "cancelled", "error": str(exc)[:500]})
        output.unlink(missing_ok=True)
        raise
    except Exception as exc:
        repo.finalize_export(export_id, "", {**base_settings, "status": "failed", "error": str(exc)[:500]})
        output.unlink(missing_ok=True)
        raise

    relative = str(output.relative_to(settings.storage_dir)).replace("\\", "/")
    final_settings = {
        **base_settings,
        "status": "succeeded",
        "duration_sec": round(total, 3), "width": width, "height": height,
        "subtitle_source": (plan.get("subtitles") or {}).get("source", "none"),
        "subtitle_burned": has_overlay, "music_status": music.get("status", "none"),
    }
    repo.finalize_export(export_id, relative, final_settings)
    ctx.progress(1.0, "Export hoàn tất")
    return {"export_id": export_id, "path": relative, "duration_sec": round(total, 3), "width": width, "height": height}
