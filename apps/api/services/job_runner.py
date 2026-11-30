"""Hàng đợi job đơn giản cho 1 người dùng: thread pool + SQLite + SSE."""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from ..config import settings
from ..db import repository as repo
from ..schemas.job import JobType


class JobCancelled(Exception):
    pass


@dataclass
class JobContext:
    job_id: str
    runner: "JobRunner"
    _processes: list[Any] = field(default_factory=list)

    def progress(self, value: float, message: str = "") -> None:
        value = max(0.0, min(1.0, float(value)))
        repo.update_job(self.job_id, status="running", progress=value, message=message)
        self.runner.publish(self.job_id, {"type": "progress", "progress": value, "message": message})

    def check_cancelled(self) -> None:
        if repo.is_cancel_requested(self.job_id):
            self.terminate_processes()
            raise JobCancelled("Người dùng đã hủy tác vụ")

    def register_process(self, process: Any) -> None:
        self._processes.append(process)

    def terminate_processes(self) -> None:
        for process in self._processes:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except Exception:
                    process.kill()


class JobRunner:
    def __init__(self, max_workers: int) -> None:
        self._pool = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="job")
        self._subscribers: dict[str, list[tuple[asyncio.Queue, asyncio.AbstractEventLoop]]] = {}
        self._contexts: dict[str, JobContext] = {}
        self._lock = asyncio.Lock()

    def submit(self, job_id: str, job_type: JobType, payload: dict[str, Any]) -> None:
        self._pool.submit(self._run, job_id, job_type, payload)

    def _run(self, job_id: str, job_type: JobType, payload: dict[str, Any]) -> None:
        from ..workers.registry import get_handler

        ctx = JobContext(job_id=job_id, runner=self)
        self._contexts[job_id] = ctx
        try:
            repo.update_job(job_id, status="running", progress=0.0, message="Bắt đầu")
            self.publish(job_id, {"type": "running", "progress": 0.0, "message": "Bắt đầu"})
            handler: Callable[[JobContext, dict[str, Any]], dict[str, Any]] = get_handler(job_type)
            result = handler(ctx, payload)
            ctx.check_cancelled()
            repo.finish_job(job_id, "succeeded", result=result)
            self.publish(job_id, {"type": "succeeded", "progress": 1.0, "message": "Hoàn tất", "result": result})
        except JobCancelled as exc:
            repo.finish_job(job_id, "cancelled", error=str(exc))
            self.publish(job_id, {"type": "cancelled", "progress": 0.0, "message": str(exc)})
        except Exception as exc:  # lỗi thật, không giấu
            message = f"{type(exc).__name__}: {exc}"
            repo.finish_job(job_id, "failed", error=message)
            self.publish(job_id, {"type": "failed", "progress": 0.0, "message": message})
        finally:
            self._contexts.pop(job_id, None)

    def cancel(self, job_id: str) -> bool:
        job = repo.get_job(job_id)
        if not job or job["status"] in ("succeeded", "failed", "cancelled"):
            return False
        repo.update_job(job_id, cancel_requested=1, message="Đang hủy...")
        ctx = self._contexts.get(job_id)
        if ctx:
            ctx.terminate_processes()
        self.publish(job_id, {"type": "cancelling", "progress": 0.0, "message": "Đang hủy..."})
        return True

    def publish(self, job_id: str, event: dict[str, Any]) -> None:
        for queue, loop in list(self._subscribers.get(job_id, [])):
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event)
            except RuntimeError:
                pass

    def subscribe(self, job_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue()
        self._subscribers.setdefault(job_id, []).append((queue, asyncio.get_running_loop()))
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue) -> None:
        self._subscribers[job_id] = [
            (q, loop) for q, loop in self._subscribers.get(job_id, []) if q is not queue
        ]

    def shutdown(self) -> None:
        self._pool.shutdown(wait=False, cancel_futures=True)


_runner: JobRunner | None = None


def get_runner() -> JobRunner:
    """Singleton khởi tạo muộn để tránh import vòng tròn với routers."""
    global _runner
    if _runner is None:
        _runner = JobRunner(settings.max_concurrent_jobs)
    return _runner
