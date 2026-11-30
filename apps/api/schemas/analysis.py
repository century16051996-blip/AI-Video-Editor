"""Hợp đồng dữ liệu của Video Analyzer. Mọi field đều có nguồn rõ ràng."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    reference_id: str | None = None


class VideoMeta(BaseModel):
    duration_sec: float
    fps: float | None = None
    frame_count: int = 0
    width: int = 0
    height: int = 0
    aspect: str | None = None


class Scene(BaseModel):
    id: str
    index: int
    start: float
    end: float
    duration: float
    stage: str | None = None
    transition_in: str = "cut"
    visual: dict[str, Any] = Field(default_factory=dict)
    motion: dict[str, Any] = Field(default_factory=dict)
    objects: list[dict[str, Any]] | None = None
    actions: list[str] | None = None
    caption: str | None = None
    on_screen_text: str | None = None
    ai_status: str = "not_available"
    confidence: float | None = None
    evidence_frame: str | None = None


class AudioAnalysis(BaseModel):
    source: str = "none"
    duration_sec: float = 0.0
    rms_mean: float = 0.0
    rms_peak: float = 0.0
    silence_ratio: float = 0.0
    onset_count: int = 0
    bpm: float | None = None
    sound_type_proxy: str = "unknown"
    transcript: list[dict[str, Any]] | None = None
    transcript_status: str = "not_available"


class Stage(BaseModel):
    name: str
    start: float
    end: float
    scene_ids: list[str]
    rationale: str


class VideoAnalysis(BaseModel):
    version: int = 1
    project_id: str
    reference_id: str
    meta: VideoMeta
    scenes: list[Scene]
    stages: list[Stage]
    audio: AudioAnalysis
    storyboard: list[dict[str, Any]] = Field(default_factory=list)
    sources: dict[str, str] = Field(default_factory=dict)
    generated_at: str = ""
