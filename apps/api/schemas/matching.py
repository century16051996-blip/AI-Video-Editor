from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class MatchDecision(BaseModel):
    decision: Literal["approved", "rejected", "replaced"]
    clip_id: str | None = None
