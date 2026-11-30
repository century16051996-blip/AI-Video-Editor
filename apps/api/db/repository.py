"""Truy cập dữ liệu. Không có logic nghiệp vụ ở đây."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from ..config import settings
from .database import db, rows_to_dicts


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _uid() -> str:
    return uuid4().hex


# ---------- projects ----------
def create_project(name: str) -> dict:
    now = _now()
    row = {"id": _uid(), "name": name, "created_at": now, "updated_at": now, "status": "active", "settings_json": "{}"}
    with db(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO projects(id,name,created_at,updated_at,status,settings_json) VALUES (?,?,?,?,?,?)",
            (row["id"], row["name"], row["created_at"], row["updated_at"], row["status"], row["settings_json"]),
        )
    return row


def list_projects() -> list[dict]:
    with db(settings.db_path) as conn:
        rows = conn.execute("SELECT * FROM projects WHERE status='active' ORDER BY updated_at DESC").fetchall()
    return rows_to_dicts(rows)


def get_project(project_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    return dict(row) if row else None


# ---------- uploads ----------
def add_reference(project_id: str, path: str, original_name: str, size_bytes: int) -> dict:
    row = {
        "id": _uid(), "project_id": project_id, "path": path, "original_name": original_name,
        "sha256": None, "size_bytes": size_bytes, "metadata_json": None, "created_at": _now(),
    }
    with db(settings.db_path) as conn:
        conn.execute(
            """INSERT INTO reference_videos
               (id,project_id,path,original_name,sha256,size_bytes,metadata_json,created_at)
               VALUES (?,?,?,?,?,?,?,?)""",
            (row["id"], project_id, path, original_name, None, size_bytes, None, row["created_at"]),
        )
    return row


def add_asset(project_id: str, path: str, original_name: str, size_bytes: int) -> dict:
    row = {
        "id": _uid(), "project_id": project_id, "path": path, "original_name": original_name,
        "sha256": None, "size_bytes": size_bytes, "metadata_json": None, "favorite": 0, "created_at": _now(),
    }
    with db(settings.db_path) as conn:
        conn.execute(
            """INSERT INTO assets
               (id,project_id,path,original_name,sha256,size_bytes,metadata_json,favorite,created_at)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (row["id"], project_id, path, original_name, None, size_bytes, None, 0, row["created_at"]),
        )
    return row


def list_assets(project_id: str) -> list[dict]:
    with db(settings.db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM assets WHERE project_id=? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
    return rows_to_dicts(rows)


def set_media_metadata(table: str, media_id: str, sha256: str, metadata: dict) -> None:
    if table not in {"assets", "reference_videos"}:
        raise ValueError("Bảng không hợp lệ")
    with db(settings.db_path) as conn:
        conn.execute(
            f"UPDATE {table} SET sha256=?, metadata_json=? WHERE id=?",
            (sha256, json.dumps(metadata, ensure_ascii=False), media_id),
        )


# ---------- jobs ----------
def create_job(job_type: str, project_id: str | None, payload: dict[str, Any]) -> dict:
    now = _now()
    row = {
        "id": _uid(), "project_id": project_id, "type": job_type, "status": "queued",
        "progress": 0.0, "message": "Đang chờ", "payload_json": json.dumps(payload, ensure_ascii=False),
        "result_json": None, "error": None, "cancel_requested": 0, "created_at": now, "updated_at": now,
    }
    with db(settings.db_path) as conn:
        conn.execute(
            """INSERT INTO jobs
               (id,project_id,type,status,progress,message,payload_json,result_json,error,cancel_requested,created_at,updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            tuple(row[k] for k in (
                "id", "project_id", "type", "status", "progress", "message", "payload_json",
                "result_json", "error", "cancel_requested", "created_at", "updated_at"
            )),
        )
    return row


def get_job(job_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
    return dict(row) if row else None


def list_jobs(project_id: str | None = None, limit: int = 100) -> list[dict]:
    with db(settings.db_path) as conn:
        if project_id:
            rows = conn.execute(
                "SELECT * FROM jobs WHERE project_id=? ORDER BY created_at DESC LIMIT ?", (project_id, limit)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return rows_to_dicts(rows)


_ALLOWED_JOB_FIELDS = {"status", "progress", "message", "result_json", "error", "cancel_requested"}


def update_job(job_id: str, **fields: Any) -> None:
    updates = {k: v for k, v in fields.items() if k in _ALLOWED_JOB_FIELDS}
    if not updates:
        return
    updates["updated_at"] = _now()
    columns = ", ".join(f"{k}=?" for k in updates)
    with db(settings.db_path) as conn:
        conn.execute(f"UPDATE jobs SET {columns} WHERE id=?", (*updates.values(), job_id))


def is_cancel_requested(job_id: str) -> bool:
    job = get_job(job_id)
    return bool(job and job["cancel_requested"])


def finish_job(job_id: str, status: str, result: dict | None = None, error: str | None = None) -> None:
    current = get_job(job_id)
    progress = 1.0 if status == "succeeded" else float((current or {}).get("progress") or 0.0)
    update_job(
        job_id,
        status=status,
        progress=progress,
        message="Hoàn tất" if status == "succeeded" else (error or "Đã dừng"),
        result_json=json.dumps(result, ensure_ascii=False) if result is not None else None,
        error=error,
        updated_at=_now(),
    )


# ---------- reference ----------
def list_references(project_id: str) -> list[dict]:
    with db(settings.db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM reference_videos WHERE project_id=? ORDER BY created_at DESC", (project_id,)
        ).fetchall()
    return rows_to_dicts(rows)


def get_reference(reference_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM reference_videos WHERE id=?", (reference_id,)).fetchone()
    return dict(row) if row else None


# ---------- analyses ----------
def save_analysis(project_id: str, kind: str, payload: dict) -> str:
    analysis_id = _uid()
    with db(settings.db_path) as conn:
        conn.execute(
            """INSERT INTO analyses(id, project_id, kind, payload_json, version, created_at)
               VALUES (?,?,?,?,?,?)""",
            (analysis_id, project_id, kind, json.dumps(payload, ensure_ascii=False), 1, _now()),
        )
    with db(settings.db_path) as conn:
        conn.execute("UPDATE projects SET updated_at=? WHERE id=?", (_now(), project_id))
    return analysis_id


def get_latest_analysis(project_id: str, kind: str = "reference") -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE project_id=? AND kind=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (project_id, kind),
        ).fetchone()
    return dict(row) if row else None


# ---------- asset manager ----------
def get_asset(asset_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM assets WHERE id=?", (asset_id,)).fetchone()
    return dict(row) if row else None


def update_asset_metadata(asset_id: str, metadata: dict) -> None:
    with db(settings.db_path) as conn:
        conn.execute(
            "UPDATE assets SET metadata_json=? WHERE id=?",
            (json.dumps(metadata, ensure_ascii=False), asset_id),
        )


def delete_clips_for_asset(asset_id: str) -> None:
    with db(settings.db_path) as conn:
        conn.execute("DELETE FROM clips WHERE asset_id=?", (asset_id,))


def insert_clip(
    asset_id: str,
    start: float,
    end: float,
    thumbnail: str | None,
    features: dict,
    caption: str | None = None,
    quality_score: float | None = None,
) -> dict:
    row = {
        "id": _uid(), "asset_id": asset_id, "start_sec": start, "end_sec": end,
        "thumbnail": thumbnail, "proxy_path": None,
        "features_json": json.dumps(features, ensure_ascii=False),
        "caption": caption, "embedding": None, "quality_score": quality_score, "created_at": _now(),
    }
    with db(settings.db_path) as conn:
        conn.execute(
            """INSERT INTO clips
               (id,asset_id,start_sec,end_sec,thumbnail,proxy_path,features_json,caption,embedding,quality_score,created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            tuple(row[k] for k in (
                "id", "asset_id", "start_sec", "end_sec", "thumbnail", "proxy_path",
                "features_json", "caption", "embedding", "quality_score", "created_at"
            )),
        )
    return row


def list_clips(project_id: str, search: str | None = None, favorite_only: bool = False) -> list[dict]:
    conditions = ["a.project_id = ?"]
    params: list = [project_id]
    if favorite_only:
        conditions.append("c.favorite = 1")
    if search and search.strip():
        conditions.append("(LOWER(c.caption) LIKE ? OR LOWER(c.features_json) LIKE ? OR LOWER(a.original_name) LIKE ?)")
        term = f"%{search.strip().lower()}%"
        params.extend([term, term, term])
    sql = (
        "SELECT c.*, a.original_name AS asset_name, a.path AS asset_path "
        "FROM clips c JOIN assets a ON a.id = c.asset_id "
        f"WHERE {' AND '.join(conditions)} ORDER BY a.original_name, c.start_sec"
    )
    with db(settings.db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return rows_to_dicts(rows)


def get_clip(clip_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute(
            "SELECT c.*, a.original_name AS asset_name, a.path AS asset_path "
            "FROM clips c JOIN assets a ON a.id=c.asset_id WHERE c.id=?", (clip_id,)
        ).fetchone()
    return dict(row) if row else None


_CLIP_FIELDS = {"favorite", "caption", "start_sec", "end_sec", "proxy_path", "quality_score"}


def update_clip(clip_id: str, **fields) -> None:
    updates = {k: v for k, v in fields.items() if k in _CLIP_FIELDS}
    if not updates:
        return
    with db(settings.db_path) as conn:
        columns = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE clips SET {columns} WHERE id=?", (*updates.values(), clip_id))


def update_clip_embedding(clip_id: str, vector: list[float] | None) -> None:
    payload = json.dumps(vector) if vector is not None else None
    with db(settings.db_path) as conn:
        conn.execute("UPDATE clips SET embedding=? WHERE id=?", (payload, clip_id))


# ---------- match plans ----------
def save_match_plan(project_id: str, payload: dict) -> str:
    plan_id = _uid()
    with db(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO match_plans(id,project_id,payload_json,created_at) VALUES (?,?,?,?)",
            (plan_id, project_id, json.dumps(payload, ensure_ascii=False), _now()),
        )
    return plan_id


def get_match_plan(plan_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM match_plans WHERE id=?", (plan_id,)).fetchone()
    return dict(row) if row else None


def get_latest_match_plan(project_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute(
            "SELECT * FROM match_plans WHERE project_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
            (project_id,),
        ).fetchone()
    return dict(row) if row else None


def update_match_plan(plan_id: str, payload: dict) -> None:
    with db(settings.db_path) as conn:
        conn.execute(
            "UPDATE match_plans SET payload_json=? WHERE id=?",
            (json.dumps(payload, ensure_ascii=False), plan_id),
        )


# ---------- edit plans ----------
def save_edit_plan(project_id: str, payload: dict) -> str:
    plan_id = _uid()
    with db(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO edit_plans(id,project_id,payload_json,updated_at) VALUES (?,?,?,?)",
            (plan_id, project_id, json.dumps(payload, ensure_ascii=False), _now()),
        )
    return plan_id


def get_latest_edit_plan(project_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute(
            "SELECT * FROM edit_plans WHERE project_id=? ORDER BY updated_at DESC, rowid DESC LIMIT 1",
            (project_id,),
        ).fetchone()
    return dict(row) if row else None


def get_edit_plan(plan_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM edit_plans WHERE id=?", (plan_id,)).fetchone()
    return dict(row) if row else None


def update_edit_plan(plan_id: str, payload: dict) -> None:
    with db(settings.db_path) as conn:
        conn.execute(
            "UPDATE edit_plans SET payload_json=?, updated_at=? WHERE id=?",
            (json.dumps(payload, ensure_ascii=False), _now(), plan_id),
        )


# ---------- exports ----------
def create_export(project_id: str, path: str, settings_payload: dict) -> str:
    export_id = _uid()
    with db(settings.db_path) as conn:
        conn.execute(
            "INSERT INTO exports(id,project_id,path,settings_json,created_at) VALUES (?,?,?,?,?)",
            (export_id, project_id, path, json.dumps(settings_payload, ensure_ascii=False), _now()),
        )
    return export_id


def list_exports(project_id: str) -> list[dict]:
    with db(settings.db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM exports WHERE project_id=? ORDER BY created_at DESC, rowid DESC", (project_id,)
        ).fetchall()
    return rows_to_dicts(rows)


def get_export(export_id: str) -> dict | None:
    with db(settings.db_path) as conn:
        row = conn.execute("SELECT * FROM exports WHERE id=?", (export_id,)).fetchone()
    return dict(row) if row else None


def finalize_export(export_id: str, path: str, settings_payload: dict) -> None:
    with db(settings.db_path) as conn:
        conn.execute(
            "UPDATE exports SET path=?, settings_json=? WHERE id=?",
            (path, json.dumps(settings_payload, ensure_ascii=False), export_id),
        )
