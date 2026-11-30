from __future__ import annotations

from pydantic import BaseModel, Field


class CaptionRequest(BaseModel):
    images_base64: list[str] = Field(min_length=1)
    prompt: str = Field(min_length=1)
    project_id: str | None = None


class TranscribeRequest(BaseModel):
    audio_path: str
    project_id: str | None = None


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1)
    project_id: str | None = None
