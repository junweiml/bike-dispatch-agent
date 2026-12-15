"""仓库与调度车辆。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Depot:
    depot_id: str
    depot_name: str
    lat: float
    lng: float
    stock: int = 0

    def take_out(self, quantity: int) -> bool:
        if quantity <= 0 or quantity > self.stock:
            return False
        self.stock -= quantity
        return True

    def put_in(self, quantity: int) -> None:
        if quantity > 0:
            self.stock += quantity


@dataclass
class Vehicle:
    vehicle_id: str
    plate_no: str
    capacity: int
    current_load: int = 0
    depot_id: str = ""
    status: str = "IDLE"

    def can_pickup(self, quantity: int) -> bool:
        return quantity > 0 and self.current_load + quantity <= self.capacity

    def can_drop(self, quantity: int) -> bool:
        return quantity > 0 and quantity <= self.current_load

    def pickup(self, quantity: int) -> None:
        if not self.can_pickup(quantity):
            raise ValueError(f"装车失败：当前载量 {self.current_load}，请求 {quantity}")
        self.current_load += quantity

    def drop(self, quantity: int) -> None:
        if not self.can_drop(quantity):
            raise ValueError(f"卸车失败：当前载量 {self.current_load}，请求 {quantity}")
        self.current_load -= quantity

    @property
    def free_space(self) -> int:
        return self.capacity - self.current_load