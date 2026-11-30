from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class TimelineItemPatch(BaseModel):
    scene_id: str
    requested_duration: float | None = None
    caption: str | None = None


class SubtitlePatch(BaseModel):
    enabled: bool
    source: Literal["none", "transcript", "manual"] = "none"
    lines: list[dict] = Field(default_factory=list)


class MusicPatch(BaseModel):
    asset_id: str | None = None
    volume: float = Field(default=0.35, ge=0.0, le=1.0)


class EditPlanPatch(BaseModel):
    items: list[TimelineItemPatch] | None = None
    subtitles: SubtitlePatch | None = None
    music: MusicPatch | None = None


class ExportRequest(BaseModel):
    aspect: Literal["9:16", "16:9", "1:1", "4:5"] = "9:16"
    resolution: Literal[720, 1080, 1440] = 1080
    fps: Literal[24, 25, 30] = 30
    crf: int = Field(default=20, ge=16, le=30)


class ExportOut(BaseModel):
    id: str
    project_id: str
    path: str
    settings_json: str
    created_at: str

    @classmethod
    def from_row(cls, row: dict) -> "ExportOut":
        return cls(**{k: row.get(k) for k in cls.model_fields})
