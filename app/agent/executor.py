"""执行器：把方案落成任务并回写库存。"""

from __future__ import annotations

from datetime import datetime

from app.domain.dispatch import Action, DispatchPlan
from app.domain.repository import DispatchPlanRepository, StationRepository


class Executor:
    def __init__(self, station_repo: StationRepository, plan_repo: DispatchPlanRepository) -> None:
        self.station_repo = station_repo
        self.plan_repo = plan_repo

    def execute(self, plan: DispatchPlan) -> DispatchPlan:
        plan.mark_executing()
        inventory = self.station_repo.inventory_map()
        now = datetime.now()
        for task in plan.tasks:
            current = inventory.get(task.station_id, 0)
            delta = task.quantity if task.action is Action.DROP else -task.quantity
            updated = max(0, current + delta)
            self.station_repo.update_inventory(task.station_id, updated)
            inventory[task.station_id] = updated
            task.mark_done(now)
            if plan.plan_id is not None:
                self.plan_repo.mark_task_done(plan.plan_id, task.seq_no, now)
        plan.mark_done()
        return plan