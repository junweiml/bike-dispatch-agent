"""智能体闭环集成测试：不依赖数据库。"""

from __future__ import annotations

import json
from datetime import date

from app.agent.agent import DispatchAgent
from app.agent.executor import Executor
from app.agent.perception import Perception
from app.agent.planner import GreedyPlanner
from app.agent.predictor import BaselinePredictor
from app.agent.run_log import InMemoryRunRepository, Phase
from app.agent.simulator import DispatchSimulator
from app.domain.operations import Depot, Vehicle
from app.domain.station import Station, StationType


class FakeStationRepository:
    def __init__(self, stations, inventory):
        self.stations = stations
        self.inventory = dict(inventory)

    def all_stations(self):
        return list(self.stations)

    def status_at(self, hour):
        return []

    def inventory_map(self):
        return dict(self.inventory)

    def update_inventory(self, station_id, inventory):
        self.inventory[station_id] = inventory


class FakePlanRepository:
    def __init__(self):
        self.plans = {}
        self.seq = 0

    def save(self, plan):
        self.seq += 1
        plan.plan_id = self.seq
        self.plans[self.seq] = plan
        return self.seq

    def find(self, plan_id):
        return self.plans.get(plan_id)

    def mark_task_done(self, plan_id, seq_no, at):
        return None

    def list_by_date(self, plan_date):
        return [plan for plan in self.plans.values() if plan.plan_date == plan_date]


def build_agent(inventory=None):
    stations = [
        Station("S01", "缺车站", capacity=20, lat=0.0, lng=0.0, station_type=StationType.RES),
        Station("S02", "满车站", capacity=20, lat=0.1, lng=0.1, station_type=StationType.COM),
    ]
    station_repo = FakeStationRepository(stations, inventory or {"S01": 0, "S02": 20})
    plan_repo = FakePlanRepository()
    run_repo = InMemoryRunRepository()
    vehicle = Vehicle("V01", "粤B00001", capacity=20, depot_id="D01")
    depot = Depot("D01", "片区调度仓", 0.0, 0.0, stock=40)
    agent = DispatchAgent(
        perception=Perception(station_repo, BaselinePredictor(), depot_stock=depot.stock),
        planner=GreedyPlanner(),
        executor=Executor(station_repo, plan_repo),
        simulator=DispatchSimulator(station_repo),
        run_log=run_repo,
        vehicle=vehicle,
        depot=depot,
        fallback=GreedyPlanner(),
    )
    return agent, station_repo, plan_repo, run_repo


def test_agent_closed_loop():
    agent, station_repo, plan_repo, run_repo = build_agent()
    plan = agent.run(date(2026, 12, 15), "AM")

    assert plan.tasks, "方案应当包含至少一个调度任务"
    assert plan.total_moved > 0
    assert plan.total_moved <= 20
    assert station_repo.inventory["S01"] > 0

    phases = [run.phase for run in run_repo.runs]
    assert phases == [Phase.PERCEIVE, Phase.DECIDE, Phase.ACT, Phase.EVALUATE]

    plan_id = plan_repo.save(plan)
    assert plan_id == 1
    assert plan_repo.find(plan_id).plan_id == 1


def test_agent_runs_genetic_planner():
    from app.agent.planner import GeneticPlanner

    agent, _, _, _ = build_agent()
    agent.planner = GeneticPlanner(population_size=24, generations=40, random_seed=7)
    plan = agent.run(date(2026, 12, 15), "PM")
    assert plan.algorithm == "GA"
    assert plan.tasks
    assert plan.total_moved <= 20


def test_genetic_planner_records_convergence():
    from app.agent.planner import GeneticPlanner

    agent, _, _, run_repo = build_agent()
    planner = GeneticPlanner(population_size=24, generations=30, random_seed=7)
    agent.planner = planner
    plan = agent.run(date(2026, 12, 15), "PM")
    assert plan.algorithm == "GA"
    assert len(planner.last_history) == 31
    assert planner.last_history[0][0] == 0 and planner.last_history[-1][0] == 30
    bests = [row[1] for row in planner.last_history]
    assert all(bests[i] <= bests[i + 1] + 1e-9 for i in range(len(bests) - 1))

    decide = next(run for run in run_repo.runs if run.phase == Phase.DECIDE)
    payload = json.loads(decide.decision)
    assert payload["convergence"]
    assert payload["convergence"][0]["gen"] == 0
    assert payload["convergence"][-1]["gen"] == 30


def test_agent_falls_back_to_greedy_on_failure():
    agent, _, _, run_repo = build_agent()
    plan = agent.run(date(2026, 12, 15), "AM", force_fallback=True)
    assert plan.algorithm == "GREEDY-FALLBACK"
    assert plan.tasks and plan.total_moved > 0

    decide = next(run for run in run_repo.runs if run.phase == Phase.DECIDE)
    payload = json.loads(decide.decision)
    assert payload["algorithm"] == "GREEDY-FALLBACK"
    assert "fallback_reason" in payload


def test_agent_balanced_network_has_no_tasks():
    from app.agent.planner import GeneticPlanner

    agent, _, _, _ = build_agent(inventory={"S01": 10, "S02": 10})
    agent.planner = GeneticPlanner(population_size=12, generations=5, random_seed=1)
    plan = agent.run(date(2026, 12, 15), "AM")
    assert plan.algorithm == "GA"
    assert plan.tasks == []
    assert plan.total_moved == 0


def test_decode_condition_combinations():
    """白盒覆盖：独立路径 Path1–Path5 与复合条件 4 种组合。"""
    from datetime import datetime

    from app.agent.context import PerceptionSnapshot
    from app.agent.planner import GeneticPlanner
    from app.domain.dispatch import Action

    planner = GeneticPlanner(population_size=10, generations=2, random_seed=1)

    def run_decode(stock1, stock2, load):
        snapshot = PerceptionSnapshot(
            hour=datetime(2026, 12, 15, 7),
            inventories={"S01": stock1, "S02": stock2},
            capacities={"S01": 20, "S02": 20},
            forecast={},
            depot_stock=40,
            positions={"S01": (0.0, 0.0), "S02": (0.1, 0.1)},
        )
        vehicle = Vehicle("V01", "粤B00001", capacity=20, depot_id="D01")
        return planner._decode((("S01", "S02"), load), snapshot, vehicle)

    # Path1 / Path2：两站都正常（无候选），装载量为 0 与 20 均无任务
    assert run_decode(10, 10, 0).stops == []
    assert run_decode(10, 10, 20).stops == []
    # Path5：S01 缺车但车上为空，give=0，跳过
    assert run_decode(0, 10, 0).stops == []

    # 条件组合覆盖：surplus>0 与 free_space>0 的 4 种组合
    cases = [
        (18, 0, True),    # T/T -> 节点 9 取车
        (18, 20, False),  # T/F -> 不取
        (10, 0, False),   # F/T -> 不取
        (10, 20, False),  # F/F -> 不取
    ]
    for stock, load, expect_pick in cases:
        solution = run_decode(10, stock, load)
        picks = [stop for stop in solution.stops if stop.action is Action.PICK]
        assert bool(picks) is expect_pick
