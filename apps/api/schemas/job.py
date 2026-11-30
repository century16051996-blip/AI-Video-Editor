from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobType(str, Enum):
    PROBE_VIDEO = "probe_video"          # GĐ1: metadata thật bằng OpenCV
    ANALYZE_REFERENCE = "analyze_reference"  # GĐ2
    ANALYZE_ASSET = "analyze_asset"      # GĐ3
    BUILD_MATCH_PLAN = "build_match_plan"  # GĐ4
    EXPORT_VIDEO = "export_video"        # GĐ5
    BUILD_PROXY = "build_proxy"          # GĐ5


class JobStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobCreate(BaseModel):
    type: JobType
    project_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


class JobOut(BaseModel):
    id: str
    project_id: str | None
    type: str
    status: str
    progress: float
    message: str
    error: str | None = None
    result_json: str | None = None
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: dict) -> "JobOut":
        return cls(**{k: row.get(k) for k in cls.model_fields})
