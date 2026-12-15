"""调度方案与调度任务。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum


class Action(str, Enum):
    PICK = "P"
    DROP = "D"


class PlanStatus(str, Enum):
    DRAFT = "DRAFT"
    APPROVED = "APPROVED"
    EXECUTING = "EXECUTING"
    DONE = "DONE"
    ABORTED = "ABORTED"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    DONE = "DONE"
    SKIPPED = "SKIPPED"
    FAILED = "FAILED"


@dataclass
class DispatchTask:
    seq_no: int
    station_id: str
    action: Action
    quantity: int
    load_after: int
    status: TaskStatus = TaskStatus.PENDING
    planned_at: datetime | None = None
    executed_at: datetime | None = None

    def mark_done(self, at: datetime) -> None:
        self.status = TaskStatus.DONE
        self.executed_at = at

    def mark_failed(self) -> None:
        self.status = TaskStatus.FAILED


@dataclass
class DispatchPlan:
    plan_date: date
    window_code: str
    vehicle_id: str
    depot_id: str
    initial_load: int = 0
    algorithm: str = "GREEDY"
    tasks: list[DispatchTask] = field(default_factory=list)
    objective: float = 0.0
    baseline: float | None = None
    status: PlanStatus = PlanStatus.DRAFT
    plan_id: int | None = None

    @property
    def stations_visited(self) -> int:
        return len(self.tasks)

    @property
    def total_moved(self) -> int:
        return sum(task.quantity for task in self.tasks)

    def mark_executing(self) -> None:
        self.status = PlanStatus.EXECUTING

    def mark_done(self) -> None:
        self.status = PlanStatus.DONE

    def mark_aborted(self) -> None:
        self.status = PlanStatus.ABORTED