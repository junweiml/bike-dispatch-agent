"""调度智能体：感知、决策、执行、评估四段闭环的编排者。"""

from __future__ import annotations

import json
import time
from datetime import date, datetime, time as dtime

from app.agent.context import PerceptionSnapshot, PathSolution
from app.agent.executor import Executor
from app.agent.perception import Perception
from app.agent.planner import GreedyPlanner, Planner
from app.agent.run_log import AgentRun, AgentRunRepository, Phase
from app.agent.simulator import DispatchSimulator, MetricBundle
from app.domain.dispatch import Action, DispatchPlan, DispatchTask
from app.domain.operations import Depot, Vehicle

WINDOW_HOUR = {"AM": 7, "MID": 12, "PM": 17}


class DispatchAgent:
    def __init__(self, perception: Perception, planner: Planner, executor: Executor,
                 simulator: DispatchSimulator, run_log: AgentRunRepository,
                 vehicle: Vehicle, depot: Depot,
                 fallback: Planner | None = None) -> None:
        self.perception = perception
        self.planner = planner
        self.executor = executor
        self.simulator = simulator
        self.run_log = run_log
        self.vehicle = vehicle
        self.depot = depot
        self.fallback = fallback or GreedyPlanner()
        self.last_snapshot: PerceptionSnapshot | None = None
        self.last_gain: float = 0.0

    def run(self, plan_date: date, window_code: str = "AM",
            force_fallback: bool = False) -> DispatchPlan:
        started = time.perf_counter()
        hour = datetime.combine(plan_date, dtime(hour=WINDOW_HOUR.get(window_code, 7)))

        snapshot = self._perceive(hour, started)
        solution = self._decide(snapshot, started, force_fallback)
        plan = self._act(solution, plan_date, window_code, started)
        self._evaluate(plan, started)
        return plan

    def _perceive(self, hour: datetime, started: float) -> PerceptionSnapshot:
        snapshot = self.perception.snapshot(hour)
        self.last_snapshot = snapshot
        self.run_log.append(AgentRun(
            phase=Phase.PERCEIVE,
            input_snapshot=json.dumps(snapshot.to_dict(), ensure_ascii=False),
            decision=f"失衡站点 {snapshot.imbalance_stations()} 个",
            duration_ms=self._elapsed(started),
        ))
        return snapshot

    def _decide(self, snapshot: PerceptionSnapshot, started: float,
                force_fallback: bool = False) -> PathSolution:
        self.vehicle.current_load = 0
        fallback_reason: str | None = None
        try:
            if force_fallback:
                raise NotImplementedError("演示：模拟求解器不可用")
            solution = self.planner.solve(snapshot, self.vehicle)
        except NotImplementedError as exc:
            fallback_reason = str(exc) or "求解器不可用"
            solution = self.fallback.solve(snapshot, self.vehicle)
            solution.algorithm = f"{solution.algorithm}-FALLBACK"
        payload = solution.to_dict()
        if fallback_reason:
            payload["fallback_reason"] = fallback_reason
        self.run_log.append(AgentRun(
            phase=Phase.DECIDE,
            input_snapshot=f"库存 {len(snapshot.inventories)} 站",
            decision=json.dumps(payload, ensure_ascii=False),
            score=solution.objective,
            duration_ms=self._elapsed(started),
        ))
        return solution

    def _act(self, solution: PathSolution, plan_date: date, window_code: str,
             started: float) -> DispatchPlan:
        plan = DispatchPlan(
            plan_date=plan_date,
            window_code=window_code,
            vehicle_id=self.vehicle.vehicle_id,
            depot_id=self.depot.depot_id,
            initial_load=solution.initial_load,
            algorithm=solution.algorithm,
        )
        for index, stop in enumerate(solution.stops, start=1):
            plan.tasks.append(DispatchTask(
                seq_no=index,
                station_id=stop.station_id,
                action=stop.action,
                quantity=stop.quantity,
                load_after=stop.load_after,
            ))
        self.executor.execute(plan)
        final_load = plan.tasks[-1].load_after if plan.tasks else 0
        if final_load > 0:
            self.depot.put_in(final_load)
        self.run_log.append(AgentRun(
            phase=Phase.ACT,
            input_snapshot=f"停靠点 {len(plan.tasks)} 个",
            decision=f"搬运 {plan.total_moved} 台",
            duration_ms=self._elapsed(started),
        ))
        return plan

    def _evaluate(self, plan: DispatchPlan, started: float) -> MetricBundle:
        before = self.last_snapshot.inventories if self.last_snapshot else None
        base = self.simulator.baseline(before)
        after = self.simulator.simulate(plan, before)
        gain = after.gain_over(base)
        self.last_gain = gain
        plan.baseline = base.total
        plan.objective = after.total
        self.run_log.append(AgentRun(
            phase=Phase.EVALUATE,
            input_snapshot=f"基线 {base.to_dict()}",
            decision=f"方案失衡 {after.total:g}（缺车 {after.empty_count:g} · 满站 {after.full_count:g}），改善 {gain:.1%}",
            score=gain,
            duration_ms=self._elapsed(started),
        ))
        return after

    @staticmethod
    def _elapsed(started: float) -> int:
        return int((time.perf_counter() - started) * 1000)