"""Đếm số lần gọi thật trong tiến trình. Không hiển thị số giả."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from threading import Lock


@dataclass
class UsageRow:
    provider: str
    task: str
    tokens_in: int
    tokens_out: int
    at: str


class UsageStore:
    def __init__(self) -> None:
        self._rows: list[UsageRow] = []
        self._lock = Lock()

    def record(self, provider: str, task: str, tokens_in: int = 0, tokens_out: int = 0) -> None:
        with self._lock:
            self._rows.append(
                UsageRow(provider, task, tokens_in, tokens_out, datetime.now(timezone.utc).isoformat())
            )

    def summary(self) -> dict:
        with self._lock:
            totals: dict[str, dict] = defaultdict(lambda: {"calls": 0, "tokens_in": 0, "tokens_out": 0})
            for row in self._rows:
                key = f"{row.provider}/{row.task}"
                totals[key]["calls"] += 1
                totals[key]["tokens_in"] += row.tokens_in
                totals[key]["tokens_out"] += row.tokens_out
            return {
                "total_calls": len(self._rows),
                "by_task": dict(totals),
                "recent": [asdict(row) for row in self._rows[-20:]],
                "cost_estimate_usd": None,  # chưa có bảng giá -> không bịa số
            }


usage = UsageStore()
