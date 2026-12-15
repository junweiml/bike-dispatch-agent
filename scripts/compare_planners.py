"""规划器对比：贪心基线 vs 遗传算法，输出报告 16.6 节用的对比表。"""

from __future__ import annotations

import csv
import os
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
db_path = Path(tempfile.gettempdir()) / "bike_compare.db"
if db_path.exists():
    db_path.unlink()
os.environ["BIKE_DB_PATH"] = str(db_path)

from app.agent.planner import DISTANCE_PENALTY, GeneticPlanner, GreedyPlanner, haversine
from app.api.main import build_container
from app.domain.dispatch import Action, DispatchPlan, DispatchTask
from app.domain.operations import Vehicle


def solution_to_plan(solution, plan_date: date) -> DispatchPlan:
    plan = DispatchPlan(plan_date=plan_date, window_code="AM", vehicle_id="V01", depot_id="D01",
                        initial_load=solution.initial_load, algorithm=solution.algorithm)
    for index, stop in enumerate(solution.stops, start=1):
        plan.tasks.append(DispatchTask(index, stop.station_id, stop.action, stop.quantity,
                                       stop.load_after))
    return plan


def route_distance(solution, positions) -> float:
    total = 0.0
    previous = None
    for stop in solution.stops:
        point = positions.get(stop.station_id)
        if point is None:
            continue
        if previous is not None:
            total += haversine(previous, point)
        previous = point
    return total


def main() -> None:
    container = build_container()
    agent = container["agent"]
    simulator = container["simulator"]
    station_repo = container["station_repo"]

    hour = datetime(2026, 12, 15, 7)
    snapshot = agent.perception.snapshot(hour)
    base = simulator.baseline(snapshot.inventories)

    rows = []
    for name, planner in (
        ("贪心基线", GreedyPlanner()),
        ("遗传算法", GeneticPlanner(random_seed=42)),
    ):
        vehicle = Vehicle("V01", "粤B00001", capacity=20, depot_id="D01")
        started = time.perf_counter()
        solution = planner.solve(snapshot, vehicle)
        elapsed = (time.perf_counter() - started) * 1000
        plan = solution_to_plan(solution, date(2026, 12, 15))
        after = simulator.simulate(plan, snapshot.inventories)
        distance = route_distance(solution, snapshot.positions)
        rows.append({
            "规划器": name,
            "算法标识": solution.algorithm,
            "停靠站数": len(solution.stops),
            "搬运量(台)": sum(stop.quantity for stop in solution.stops),
            "站间里程(km)": round(distance, 2),
            "目标值": round(solution.objective, 2),
            "失衡站点数": int(after.total),
            "相对基线改善": f"{after.gain_over(base):.1%}",
            "耗时(ms)": round(elapsed, 1),
        })

    header = list(rows[0].keys())
    print("，".join(header))
    for row in rows:
        print("，".join(str(row[key]) for key in header))

    target = ROOT / "output" / "planner_compare.csv"
    with target.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)
    print(f"\n已写入 {target}")
    print(f"基线失衡站点数 {int(base.total)}，距离惩罚系数 {DISTANCE_PENALTY}/km")


if __name__ == "__main__":
    main()