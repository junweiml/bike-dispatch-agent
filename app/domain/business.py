"""业务侧实体：订单、报修、用户。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class FaultStatus(str, Enum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    IGNORED = "IGNORED"


class Role(str, Enum):
    ADMIN = "ADMIN"
    ANALYST = "ANALYST"
    DISPATCHER = "DISPATCHER"


@dataclass
class RideOrder:
    order_id: str
    bike_id: str
    start_time: datetime
    end_time: datetime
    start_station_id: str
    end_station_id: str
    duration_min: int = 0
    distance_km: float = 0.0

    def __post_init__(self) -> None:
        if self.end_time <= self.start_time:
            raise ValueError(f"订单 {self.order_id} 结束时间早于开始时间")
        if self.duration_min <= 0:
            self.duration_min = int((self.end_time - self.start_time).total_seconds() // 60)


@dataclass
class FaultReport:
    report_id: int
    bike_id: str
    station_id: str
    fault_type: str
    status: FaultStatus = FaultStatus.OPEN
    reported_at: datetime | None = None
    resolved_at: datetime | None = None

    def is_open(self) -> bool:
        return self.status is FaultStatus.OPEN


@dataclass
class AppUser:
    user_id: int
    username: str
    password_hash: str
    role: Role = Role.DISPATCHER
    display_name: str = ""
    is_active: bool = True