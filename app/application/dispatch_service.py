"""调度应用服务：一次调度窗口的发起、落库与对比。"""

from __future__ import annotations

from datetime import date

from app.agent.agent import DispatchAgent
from app.domain.dispatch import DispatchPlan


def plan_to_dict(plan: DispatchPlan) -> dict:
    baseline = plan.baseline
    gain = None
    if baseline not in (None, 0):
        gain = round((baseline - plan.objective) / baseline, 4)
    return {
        "plan_id": plan.plan_id,
        "plan_date": plan.plan_date.isoformat(),
        "window": plan.window_code,
        "vehicle_id": plan.vehicle_id,
        "depot_id": plan.depot_id,
        "algorithm": plan.algorithm,
        "status": plan.status.value,
        "initial_load": plan.initial_load,
        "stations_visited": plan.stations_visited,
        "total_moved": plan.total_moved,
        "baseline_cost": round(baseline, 2) if baseline is not None else None,
        "plan_cost": round(plan.objective, 2),
        "gain": gain,
        "tasks": [
            {
                "seq": task.seq_no,
                "station": task.station_id,
                "action": task.action.value,
                "quantity": task.quantity,
                "load_after": task.load_after,
                "status": task.status.value,
            }
            for task in plan.tasks
        ],
    }


class DispatchService:
    def __init__(self, agent: DispatchAgent, plan_repo, run_repo) -> None:
        self.agent = agent
        self.plan_repo = plan_repo
        self.run_repo = run_repo

    def trigger_window(self, plan_date: date, window_code: str = "AM",
                       simulate_failure: bool = False) -> dict:
        plan = self.agent.run(plan_date, window_code, force_fallback=simulate_failure)
        self.plan_repo.save(plan)
        return plan_to_dict(plan)

    def compare(self, plan_date: date) -> list[dict]:
        return [plan_to_dict(plan) for plan in self.plan_repo.list_by_date(plan_date)]

    def detail(self, plan_id: int) -> dict | None:
        plan = self.plan_repo.find(plan_id)
        return plan_to_dict(plan) if plan is not None else None