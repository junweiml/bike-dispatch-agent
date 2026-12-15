"""真实快照仓库：按日期与调度窗口取逐小时库存。"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from app.config import DATA_DIR

WINDOW_HOUR = {"AM": 7, "MID": 12, "PM": 17}


class SnapshotStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (DATA_DIR / "real" / "hourly_inventory.csv")
        self.rows: dict[tuple[str, int], dict[str, int]] = {}
        self.station_ids: list[str] = []
        self.dates: list[str] = []
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        with self.path.open(encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            self.station_ids = [name for name in (reader.fieldnames or []) if name.startswith("S")]
            for row in reader:
                key = (row["date"], int(row["hour"]))
                self.rows[key] = {sid: int(row[sid]) for sid in self.station_ids}
        self.dates = sorted({day for day, _ in self.rows})

    def inventory_at(self, plan_date: date, window: str) -> dict[str, int] | None:
        return self.rows.get((plan_date.isoformat(), WINDOW_HOUR.get(window, 7)))