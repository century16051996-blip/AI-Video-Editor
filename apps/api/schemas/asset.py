from __future__ import annotations

from pydantic import BaseModel


class AnalyzeAssetsRequest(BaseModel):
    asset_ids: list[str] | None = None


class ClipPatch(BaseModel):
    favorite: bool | None = None
    caption: str | None = None


class ClipOut(BaseModel):
    id: str
    asset_id: str
    start_sec: float
    end_sec: float
    thumbnail: str | None = None
    proxy_path: str | None = None
    features_json: str
    caption: str | None = None
    quality_score: float | None = None
    favorite: int = 0
    asset_name: str = ""
    asset_path: str | None = None
    created_at: str

    @classmethod
    def from_row(cls, row: dict) -> "ClipOut":
        return cls(**{k: row.get(k) for k in cls.model_fields})
