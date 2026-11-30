"""Đăng ký handler theo loại job. Các handler GĐ2+ sẽ thêm vào đây."""
from __future__ import annotations

from typing import Any, Callable

from ..schemas.job import JobType
from .analyze_reference import analyze_reference
from .probe import probe

HANDLERS: dict[JobType, Callable[[Any, dict], dict]] = {
    JobType.PROBE_VIDEO: probe,
    JobType.ANALYZE_REFERENCE: analyze_reference,
}


def get_handler(job_type: JobType) -> Callable[[Any, dict], dict]:
    try:
        return HANDLERS[job_type]
    except KeyError:
        raise NotImplementedError(
            f"Job '{job_type.value}' chưa được triển khai (dự kiến các giai đoạn sau)."
        ) from None
