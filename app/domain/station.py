"""站点与站点小时状态。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class StationType(str, Enum):
    RES = "RES"
    COM = "COM"
    MIX = "MIX"


@dataclass
class Station:
    station_id: str
    station_name: str
    capacity: int
    lat: float
    lng: float
    station_type: StationType = StationType.MIX
    grid_row: int = 0
    grid_col: int = 0

    def is_full(self, inventory: int) -> bool:
        return inventory >= self.capacity

    def is_empty(self, inventory: int) -> bool:
        return inventory <= 0

    def deficit(self, inventory: int, low_ratio: float = 0.35) -> int:
        floor = int(self.capacity * low_ratio)
        return max(0, floor - inventory)

    def surplus(self, inventory: int, high_ratio: float = 0.75) -> int:
        ceiling = int(self.capacity * high_ratio)
        return max(0, inventory - ceiling)


@dataclass
class StationStatus:
    station_id: str
    hour: datetime
    departures: int
    arrivals: int
    inventory_est: int

    @property
    def net_flow(self) -> int:
        return self.arrivals - self.departures

    def is_full(self, capacity: int) -> bool:
        return self.inventory_est >= capacity

    def is_empty(self) -> bool:
        return self.inventory_est <= 0