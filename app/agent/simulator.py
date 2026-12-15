"""仿真器：按方案推演库存，给出缺车与满站站点数。"""

from __future__ import annotations

from dataclasses import dataclass

from app.config import HIGH_RATIO, LOW_RATIO
from app.domain.dispatch import Action, DispatchPlan
from app.domain.repository import StationRepository


@dataclass
class MetricBundle:
    empty_count: float
    full_count: float
    served_trips: int = 0

    @property
    def total(self) -> float:
        return self.empty_count + self.full_count

    def gain_over(self, base: "MetricBundle") -> float:
        if base.total <= 0:
            return 0.0
        return (base.total - self.total) / base.total

    def to_dict(self) -> dict:
        return {
            "empty_count": round(self.empty_count, 2),
            "full_count": round(self.full_count, 2),
            "served_trips": self.served_trips,
        }


class DispatchSimulator:
    """按库存比例阈值统计失衡站点：低于 35% 记为缺车，高于 75% 记为满站。"""

    def __init__(self, station_repo: StationRepository) -> None:
        self.station_repo = station_repo

    def baseline(self, inventory: dict[str, int] | None = None) -> MetricBundle:
        return self._measure(inventory or self.station_repo.inventory_map())

    def simulate(self, plan: DispatchPlan,
                 inventory: dict[str, int] | None = None) -> MetricBundle:
        current = dict(inventory or self.station_repo.inventory_map())
        for task in plan.tasks:
            delta = task.quantity if task.action is Action.DROP else -task.quantity
            current[task.station_id] = max(0, current.get(task.station_id, 0) + delta)
        return self._measure(current)

    def _measure(self, inventory: dict[str, int]) -> MetricBundle:
        empty = 0
        full = 0
        for station in self.station_repo.all_stations():
            stock = inventory.get(station.station_id, 0)
            if stock < int(station.capacity * LOW_RATIO):
                empty += 1
            elif stock > int(station.capacity * HIGH_RATIO):
                full += 1
        return MetricBundle(float(empty), float(full), 0)