"""仓储接口，领域层只依赖协议，不依赖具体数据库。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Protocol

from app.domain.dispatch import DispatchPlan
from app.domain.station import Station, StationStatus


class StationRepository(Protocol):
    def all_stations(self) -> list[Station]: ...

    def status_at(self, hour: datetime) -> list[StationStatus]: ...

    def inventory_map(self) -> dict[str, int]: ...

    def update_inventory(self, station_id: str, inventory: int) -> None: ...


class DispatchPlanRepository(Protocol):
    def save(self, plan: DispatchPlan) -> int: ...

    def find(self, plan_id: int) -> DispatchPlan | None: ...

    def mark_task_done(self, plan_id: int, seq_no: int, at: datetime) -> None: ...

    def list_by_date(self, plan_date: date) -> list[DispatchPlan]: ...