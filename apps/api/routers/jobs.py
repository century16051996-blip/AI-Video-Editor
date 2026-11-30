from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from ..db import repository as repo
from ..schemas.job import JobCreate, JobOut
from ..services.job_runner import get_runner

router = APIRouter()


@router.post("", status_code=201)
def create_job(body: JobCreate) -> JobOut:
    job = repo.create_job(body.type.value, body.project_id, body.payload)
    get_runner().submit(job["id"], body.type, body.payload)
    return JobOut.from_row(job)


@router.get("")
def list_jobs(project_id: str | None = None) -> list[JobOut]:
    return [JobOut.from_row(row) for row in repo.list_jobs(project_id)]


@router.get("/{job_id}")
def get_job(job_id: str) -> JobOut:
    job = repo.get_job(job_id)
    if not job:
        raise HTTPException(404, "Không tìm thấy job")
    return JobOut.from_row(job)


@router.post("/{job_id}/cancel")
def cancel_job(job_id: str) -> dict:
    if not get_runner().cancel(job_id):
        raise HTTPException(409, "Job không tồn tại hoặc đã kết thúc")
    return {"job_id": job_id, "cancel_requested": True}


@router.get("/{job_id}/events")
async def job_events(job_id: str, request: Request) -> StreamingResponse:
    if not repo.get_job(job_id):
        raise HTTPException(404, "Không tìm thấy job")

    async def stream():
        runner = get_runner()
        queue = runner.subscribe(job_id)
        try:
            current = repo.get_job(job_id)
            if current:
                state = {
                    "status": current["status"],
                    "progress": current["progress"],
                    "message": current["message"],
                }
                yield f"event: state\ndata: {json.dumps(state, ensure_ascii=False)}\n\n"
                if state["status"] in {"succeeded", "failed", "cancelled"}:
                    return
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15)
                except TimeoutError:
                    # Race: job có thể kết thúc ngay trước khi subscribe -> mất event terminal.
                    latest = repo.get_job(job_id)
                    if latest and latest["status"] in {"succeeded", "failed", "cancelled"}:
                        payload = {
                            "status": latest["status"],
                            "progress": latest["progress"],
                            "message": latest["message"],
                        }
                        yield (
                            f"event: {latest['status']}\ndata: "
                            f"{json.dumps(payload, ensure_ascii=False)}\n\n"
                        )
                        break
                    yield ": keepalive\n\n"
                    continue
                yield f"event: {event['type']}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"
                if event["type"] in {"succeeded", "failed", "cancelled"}:
                    break
        finally:
            runner.unsubscribe(job_id, queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
