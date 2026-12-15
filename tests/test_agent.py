"""智能体闭环集成测试：不依赖数据库。"""

from __future__ import annotations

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


def build_agent():
    stations = [
        Station("S01", "缺车站", capacity=20, lat=0.0, lng=0.0, station_type=StationType.RES),
        Station("S02", "满车站", capacity=20, lat=0.1, lng=0.1, station_type=StationType.COM),
    ]
    station_repo = FakeStationRepository(stations, {"S01": 0, "S02": 20})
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