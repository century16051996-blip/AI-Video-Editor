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
    update_job(
        job_id,
        status=status,
        progress=1.0 if status == "succeeded" else None,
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
