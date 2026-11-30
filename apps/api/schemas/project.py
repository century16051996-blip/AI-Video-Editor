from __future__ import annotations

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class ProjectOut(BaseModel):
    id: str
    name: str
    created_at: str
    updated_at: str
    status: str

    @classmethod
    def from_row(cls, row: dict) -> "ProjectOut":
        return cls(**{k: row.get(k) for k in cls.model_fields})


class MediaOut(BaseModel):
    id: str
    project_id: str
    original_name: str
    size_bytes: int
    path: str
    sha256: str | None = None
    metadata_json: str | None = None
    created_at: str

    @classmethod
    def from_row(cls, row: dict) -> "MediaOut":
        return cls(**{k: row.get(k) for k in cls.model_fields})
