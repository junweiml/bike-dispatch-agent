"""真实数据逐小时推演：不调度基线 vs 2 窗口 vs 3 窗口。

每天从半容量起步，按真实逐小时到达/离开推演库存；
缺车导致的未满足订单与满站导致的还车溢出都计入损失。
"""

from __future__ import annotations

import csv
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from app.agent.agent import DispatchAgent
from app.agent.executor import Executor
from app.agent.perception import Perception
from app.agent.planner import GeneticPlanner
from app.agent.predictor import BaselinePredictor
from app.agent.run_log import InMemoryRunRepository
from app.agent.simulator import DispatchSimulator
from app.domain.operations import Depot, Vehicle
from app.domain.station import Station, StationStatus, StationType

ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = ROOT / "data" / "real"
OUT_DIR = ROOT / "output" / "real"

WINDOW_HOURS = {"AM": 7, "MID": 12, "PM": 17}
SCENARIOS = {
    "不调度基线": [],
    "2 窗口（07/17）": ["AM", "PM"],
    "3 窗口（07/12/17）": ["AM", "MID", "PM"],
}
CAPACITY_LOAD = 0.5
DEPOT_STOCK = 120


class SimStationRepository:
    def __init__(self, stations: list[Station], inventory: dict[str, int]) -> None:
        self.stations = stations
        self.inventory = dict(inventory)
        self.capacity = {station.station_id: station.capacity for station in stations}

    def all_stations(self) -> list[Station]:
        return list(self.stations)

    def status_at(self, hour: datetime) -> list[StationStatus]:
        return []

    def inventory_map(self) -> dict[str, int]:
        return dict(self.inventory)

    def update_inventory(self, station_id: str, inventory: int) -> None:
        self.inventory[station_id] = inventory

    def apply_flow(self, departures: dict[str, int], arrivals: dict[str, int]) -> tuple[int, int]:
        unmet = 0
        overflow = 0
        for station_id, need in departures.items():
            available = self.inventory.get(station_id, 0)
            served = min(need, available)
            unmet += need - served
            self.inventory[station_id] = available - served
        for station_id, come in arrivals.items():
            space = self.capacity.get(station_id, 0) - self.inventory.get(station_id, 0)
            accepted = min(come, max(space, 0))
            overflow += come - accepted
            self.inventory[station_id] = self.inventory.get(station_id, 0) + accepted
        return unmet, overflow


class MemoryPlanRepository:
    def __init__(self) -> None:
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


def load_stations() -> list[Station]:
    frame = pd.read_csv(REAL_DIR / "stations.csv", encoding="utf-8-sig")
    return [
        Station(
            station_id=row["station_id"],
            station_name=row["station_name"],
            capacity=int(row["capacity"]),
            lat=float(row["lat"]),
            lng=float(row["lng"]),
            station_type=StationType(row["station_type"]),
        )
        for _, row in frame.iterrows()
    ]


def load_flows() -> tuple[dict, dict, list[date]]:
    frame = pd.read_csv(REAL_DIR / "trips_shanghai_2016_08.csv", encoding="utf-8-sig",
                        usecols=["started_at", "ended_at", "start_station_id", "end_station_id"])
    frame["started_at"] = pd.to_datetime(frame["started_at"])
    frame["ended_at"] = pd.to_datetime(frame["ended_at"])
    start = frame[frame["start_station_id"] != "EXT"]
    end = frame[frame["end_station_id"] != "EXT"]

    dep = defaultdict(dict)
    for (day, hour, station_id), count in start.groupby([
        start["started_at"].dt.date, start["started_at"].dt.hour, "start_station_id"
    ]).size().items():
        dep[(day, hour)][station_id] = int(count)

    arr = defaultdict(dict)
    for (day, hour, station_id), count in end.groupby([
        end["ended_at"].dt.date, end["ended_at"].dt.hour, "end_station_id"
    ]).size().items():
        arr[(day, hour)][station_id] = int(count)

    days = sorted(day for day in frame["started_at"].dt.date.unique()
                  if date(2016, 8, 1) <= day <= date(2016, 8, 31))
    return dep, arr, list(days)


def build_agent(repo: SimStationRepository):
    vehicle = Vehicle("V01", "粤B00001", capacity=20, depot_id="D01")
    depot = Depot("D01", "片区调度仓", 31.29, 121.49, stock=DEPOT_STOCK)
    return DispatchAgent(
        perception=Perception(repo, BaselinePredictor(), depot_stock=DEPOT_STOCK),
        planner=GeneticPlanner(random_seed=42),
        executor=Executor(repo, MemoryPlanRepository()),
        simulator=DispatchSimulator(repo),
        run_log=InMemoryRunRepository(),
        vehicle=vehicle,
        depot=depot,
        fallback=GeneticPlanner(random_seed=42),
    )


def run_scenario(stations, dep, arr, days, windows) -> dict:
    total_unmet = 0
    total_overflow = 0
    empty_hours = 0
    full_hours = 0
    moved = 0

    for day in days:
        inventory = {station.station_id: int(station.capacity * CAPACITY_LOAD)
                     for station in stations}
        repo = SimStationRepository(stations, inventory)
        agent = build_agent(repo) if windows else None

        for hour in range(24):
            unmet, overflow = repo.apply_flow(dep.get((day, hour), {}), arr.get((day, hour), {}))
            total_unmet += unmet
            total_overflow += overflow
            if hour in [WINDOW_HOURS[code] for code in windows]:
                code = next(code for code in windows if WINDOW_HOURS[code] == hour)
                plan = agent.run(day, code)
                moved += plan.total_moved
            for station in stations:
                stock = repo.inventory.get(station.station_id, 0)
                if stock <= 0:
                    empty_hours += 1
                elif stock >= station.capacity:
                    full_hours += 1

    return {
        "unmet": total_unmet,
        "overflow": total_overflow,
        "empty_hours": empty_hours,
        "full_hours": full_hours,
        "moved": moved,
        "days": len(days),
    }


def main() -> None:
    stations = load_stations()
    dep, arr, days = load_flows()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    base_loss = None
    for name, windows in SCENARIOS.items():
        result = run_scenario(stations, dep, arr, days, windows)
        loss = result["unmet"] + result["overflow"]
        if base_loss is None:
            base_loss = loss
        rows.append({
            "策略": name,
            "日均缺车掉单": round(result["unmet"] / result["days"], 1),
            "日均满站溢出": round(result["overflow"] / result["days"], 1),
            "日均缺车站点小时": round(result["empty_hours"] / result["days"], 1),
            "日均满站站点小时": round(result["full_hours"] / result["days"], 1),
            "日均搬运量": round(result["moved"] / result["days"], 1),
            "损失下降": f"{1 - loss / base_loss:.1%}" if base_loss else "0.0%",
        })
        print(f"{name} 完成：{rows[-1]}")

    target = OUT_DIR / "eval_strategies.csv"
    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n已写入 {target}")

    header = list(rows[0].keys())
    print("，".join(header))
    for row in rows:
        print("，".join(str(row[key]) for key in header))


if __name__ == "__main__":
    main()