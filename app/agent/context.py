"""智能体的数据载体：感知快照、停靠点、路径方案。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime

from app.domain.dispatch import Action


@dataclass
class PerceptionSnapshot:
    hour: datetime
    inventories: dict[str, int]
    capacities: dict[str, int]
    forecast: dict[str, float]
    depot_stock: int = 0
    available_vehicles: int = 1
    positions: dict[str, tuple[float, float]] = field(default_factory=dict)

    def deficit_of(self, station_id: str, low_ratio: float = 0.35) -> int:
        cap = self.capacities.get(station_id, 0)
        inv = self.inventories.get(station_id, 0)
        return max(0, int(cap * low_ratio) - inv)

    def surplus_of(self, station_id: str, high_ratio: float = 0.75) -> int:
        cap = self.capacities.get(station_id, 0)
        inv = self.inventories.get(station_id, 0)
        return max(0, inv - int(cap * high_ratio))

    def imbalance_stations(self) -> int:
        count = 0
        for sid in self.inventories:
            if self.deficit_of(sid) > 0 or self.surplus_of(sid) > 0:
                count += 1
        return count

    def to_dict(self) -> dict:
        return {
            "hour": self.hour.isoformat(),
            "inventories": self.inventories,
            "forecast": {k: round(v, 2) for k, v in self.forecast.items()},
            "depot_stock": self.depot_stock,
            "imbalance": self.imbalance_stations(),
        }


@dataclass
class Stop:
    station_id: str
    action: Action
    quantity: int
    load_after: int


@dataclass
class PathSolution:
    stops: list[Stop] = field(default_factory=list)
    initial_load: int = 0
    objective: float = 0.0
    feasible: bool = True
    algorithm: str = "GREEDY"
    convergence: list[dict] = field(default_factory=list)

    @property
    def total_moved(self) -> int:
        return sum(stop.quantity for stop in self.stops)

    def to_dict(self) -> dict:
        return {
            "algorithm": self.algorithm,
            "initial_load": self.initial_load,
            "objective": round(self.objective, 3),
            "feasible": self.feasible,
            "stops": [asdict(stop) for stop in self.stops],
            "convergence": self.convergence,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)