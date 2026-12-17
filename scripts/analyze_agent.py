"""智能体基准分析：收敛曲线、多种子稳定性与贪心/随机/遗传对比。

产物写入 output/real/：
  ga_convergence.png   每代最优/平均适应度曲线
  ga_seeds.png         10 个随机种子的目标值分布
  agent_benchmark.csv  贪心 / 随机 / 遗传（seed 42）对比
  ga_seeds.csv         多种子明细
  agent_benchmark.json 报告引用的汇总数字
"""

from __future__ import annotations

import csv
import json
import os
import random
import statistics
import tempfile
import time
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
os.environ["BIKE_DB_PATH"] = str(Path(tempfile.gettempdir()) / "bike_analyze.db")
if Path(os.environ["BIKE_DB_PATH"]).exists():
    Path(os.environ["BIKE_DB_PATH"]).unlink()

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.agent.planner import DISTANCE_PENALTY, GeneticPlanner, GreedyPlanner, haversine
from app.api.main import build_container
from app.domain.dispatch import Action, DispatchPlan, DispatchTask
from app.domain.operations import Vehicle

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

OUT = ROOT / "output" / "real"
OUT.mkdir(parents=True, exist_ok=True)
BRAND = "#0f3e6e"
ACCENT = "#990f3d"
MUTED = "#98a7bd"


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


def evaluate(solution, snapshot, simulator, base) -> dict:
    plan = DispatchPlan(plan_date=date(2016, 8, 17), window_code="PM", vehicle_id="V01",
                        depot_id="D01", initial_load=solution.initial_load,
                        algorithm=solution.algorithm)
    for index, stop in enumerate(solution.stops, start=1):
        plan.tasks.append(DispatchTask(index, stop.station_id, stop.action, stop.quantity,
                                       stop.load_after))
    after = simulator.simulate(plan, snapshot.inventories)
    return {
        "停靠站数": len(solution.stops),
        "搬运量(台)": sum(stop.quantity for stop in solution.stops),
        "站间里程(km)": round(route_distance(solution, snapshot.positions), 2),
        "目标值": round(solution.objective, 2),
        "失衡站点数": int(after.total),
        "改善率": round(after.gain_over(base), 4),
    }


def main() -> None:
    container = build_container()
    agent = container["agent"]
    simulator = container["simulator"]
    snapshot = agent.perception.snapshot(datetime(2016, 8, 17, 17))
    base = simulator.baseline(snapshot.inventories)

    # 1) 遗传算法（seed 42），保留每代历史
    ga = GeneticPlanner(random_seed=42)
    vehicle = Vehicle("V01", "沪A00001", capacity=20, depot_id="D01")
    started = time.perf_counter()
    ga_solution = ga.solve(snapshot, vehicle)
    ga_ms = (time.perf_counter() - started) * 1000
    ga_row = {"规划器": "遗传算法 (seed 42)", **evaluate(ga_solution, snapshot, simulator, base),
              "耗时(ms)": round(ga_ms, 1)}

    # 2) 贪心基线
    greedy = GreedyPlanner()
    vehicle = Vehicle("V01", "沪A00001", capacity=20, depot_id="D01")
    started = time.perf_counter()
    greedy_solution = greedy.solve(snapshot, vehicle)
    greedy_ms = (time.perf_counter() - started) * 1000
    greedy_row = {"规划器": "贪心基线", **evaluate(greedy_solution, snapshot, simulator, base),
                  "耗时(ms)": round(greedy_ms, 1)}

    # 3) 随机排列基线：随机顺序 + 随机装载量，200 次平均
    rng = random.Random(2026)
    candidates = [sid for sid in snapshot.inventories
                  if snapshot.deficit_of(sid) > 0 or snapshot.surplus_of(sid) > 0]
    random_rows = []
    for _ in range(200):
        order = list(candidates)
        rng.shuffle(order)
        genome = (tuple(order), rng.randint(0, min(20, snapshot.depot_stock)))
        vehicle = Vehicle("V01", "沪A00001", capacity=20, depot_id="D01")
        solution = ga._decode(genome, snapshot, vehicle)
        solution.algorithm = "RANDOM"
        random_rows.append(evaluate(solution, snapshot, simulator, base))
    random_row = {
        "规划器": "随机排列（200 次均值）",
        "停靠站数": round(statistics.mean(r["停靠站数"] for r in random_rows), 1),
        "搬运量(台)": round(statistics.mean(r["搬运量(台)"] for r in random_rows), 1),
        "站间里程(km)": round(statistics.mean(r["站间里程(km)"] for r in random_rows), 2),
        "目标值": round(statistics.mean(r["目标值"] for r in random_rows), 2),
        "失衡站点数": round(statistics.mean(r["失衡站点数"] for r in random_rows), 1),
        "改善率": round(statistics.mean(r["改善率"] for r in random_rows), 4),
        "耗时(ms)": "-",
    }

    # 4) 多种子稳定性
    seed_rows = []
    for seed in range(1, 11):
        planner = GeneticPlanner(random_seed=seed)
        vehicle = Vehicle("V01", "沪A00001", capacity=20, depot_id="D01")
        started = time.perf_counter()
        solution = planner.solve(snapshot, vehicle)
        elapsed = (time.perf_counter() - started) * 1000
        seed_rows.append({"seed": seed, **evaluate(solution, snapshot, simulator, base),
                          "耗时(ms)": round(elapsed, 1)})
    objectives = [row["目标值"] for row in seed_rows]
    mean_obj = statistics.mean(objectives)
    std_obj = statistics.pstdev(objectives)
    stability = {
        "seeds": 10,
        "objective_mean": round(mean_obj, 2),
        "objective_min": min(objectives),
        "objective_max": max(objectives),
        "objective_std": round(std_obj, 2),
        "objective_cv": round(std_obj / mean_obj, 4) if mean_obj else 0.0,
        "max_imbalance": max(row["失衡站点数"] for row in seed_rows),
        "mean_ms": round(statistics.mean(row["耗时(ms)"] for row in seed_rows), 1),
    }

    # 5) 写 CSV / JSON
    benchmark = [greedy_row, random_row, ga_row]
    with (OUT / "agent_benchmark.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(benchmark[0].keys()))
        writer.writeheader()
        writer.writerows(benchmark)
    with (OUT / "ga_seeds.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(seed_rows[0].keys()))
        writer.writeheader()
        writer.writerows(seed_rows)

    summary = {
        "snapshot": "2016-08-17 17:00",
        "imbalance_before": int(base.total),
        "distance_penalty": DISTANCE_PENALTY,
        "greedy": greedy_row,
        "random": random_row,
        "ga": ga_row,
        "stability": stability,
        "convergence": {
            "generations": ga.generations,
            "gen0_best": round(ga.last_history[0][1], 2),
            "gen0_avg": round(ga.last_history[0][2], 2),
            "final_best": round(ga.last_history[-1][1], 2),
            "final_avg": round(ga.last_history[-1][2], 2),
            "avg_reaches_95pct_of_best_at": next((g for g, _, avg in ga.last_history
                                                  if avg >= 0.95 * ga.last_history[-1][1]), None),
        },
    }
    (OUT / "agent_benchmark.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # 6) 收敛曲线
    gens = [row[0] for row in ga.last_history]
    best = [row[1] for row in ga.last_history]
    avg = [row[2] for row in ga.last_history]
    fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
    ax.plot(gens, best, color=BRAND, linewidth=2.0, label="最优适应度")
    ax.plot(gens, avg, color=MUTED, linewidth=1.4, linestyle="--", label="平均适应度")
    ax.axhline(best[-1], color=BRAND, linewidth=0.8, linestyle=":", alpha=0.5)
    ax.set_ylim(min(avg) - 0.6, max(best) + 0.5)
    ax.text(0.03, 0.10,
            f"最优 {best[0]:.2f} → {best[-1]:.2f}\n平均 {avg[0]:.2f} → {avg[-1]:.2f}",
            transform=ax.transAxes, fontsize=9, color=BRAND,
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#f3f6fb", edgecolor="#d9e1ec"))
    ax.set_xlabel("迭代代数", fontsize=9.5)
    ax.set_ylabel("适应度（搬运量 − 0.05 × 里程）", fontsize=9.5)
    ax.set_title("遗传算法收敛曲线（种群 60，迭代 200 代，真实快照 2016-08-17 17:00）", fontsize=10.5)
    ax.tick_params(labelsize=8.5)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8.5, frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT / "ga_convergence.png")
    plt.close(fig)

    # 7) 多种子稳定性：10 个种子 + 报告采用的 seed 42
    labels = [str(row["seed"]) for row in seed_rows] + ["42*"]
    values = objectives + [ga_row["目标值"]]
    colors = [BRAND] * len(seed_rows) + [ACCENT]
    fig, ax = plt.subplots(figsize=(7.2, 2.5), dpi=200)
    bars = ax.bar(labels, values, color=colors, width=0.62)
    ax.axhline(mean_obj, color=MUTED, linewidth=1.0, linestyle="--")
    ax.text(-0.45, mean_obj + 0.035, f"均值 {mean_obj:.2f}", ha="left", fontsize=8.5, color="#667085")
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.02, f"{value:.2f}",
                ha="center", fontsize=7.2, color="#1b2430")
    ax.set_ylim(27.0, 27.64)
    ax.set_xlabel("随机种子（* 为报告采用的 seed 42）；纵轴截断，10 个种子失衡站点数均为 0", fontsize=8.8)
    ax.set_ylabel("最终目标值", fontsize=9.5)
    ax.set_title(f"10 个随机种子的目标值（均值 {mean_obj:.2f}，标准差 {std_obj:.2f}，变异系数 {stability['objective_cv']:.2%}）",
                 fontsize=10.5)
    ax.tick_params(labelsize=8.5)
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / "ga_seeds.png")
    plt.close(fig)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print("saved to", OUT)


if __name__ == "__main__":
    main()
