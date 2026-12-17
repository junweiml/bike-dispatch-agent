"""FastAPI 入口：装配容器并暴露接口。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date, datetime, time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.agent.agent import DispatchAgent
from app.agent.executor import Executor
from app.agent.perception import Perception
from app.agent.planner import GeneticPlanner, GreedyPlanner
from app.agent.predictor import BaselinePredictor
from app.agent.simulator import DispatchSimulator
from app.application.dispatch_service import DispatchService
from app.application.station_service import StationService
from app.config import DEPOT_ID, DEPOT_STOCK, VEHICLE_CAPACITY, VEHICLE_ID
from app.domain.operations import Depot, Vehicle
from app.infrastructure.db import Database
from app.infrastructure.repositories import (
    SqliteAgentRunRepository,
    SqliteDispatchPlanRepository,
    SqliteStationRepository,
)
from app.infrastructure.seed import apply_snapshot, seed
from app.infrastructure.snapshots import WINDOW_HOUR, SnapshotStore

STATE: dict = {}


class RunRequest(BaseModel):
    plan_date: str | None = None
    window: str = "AM"
    simulate_failure: bool = False


class SnapshotRequest(BaseModel):
    plan_date: str
    window: str = "PM"


def _parse_date(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="日期格式应为 YYYY-MM-DD") from exc


def build_container() -> dict:
    db = Database()
    db.init_schema()
    seed(db)

    station_repo = SqliteStationRepository(db)
    plan_repo = SqliteDispatchPlanRepository(db)
    run_repo = SqliteAgentRunRepository(db)

    perception = Perception(station_repo, BaselinePredictor(), depot_stock=DEPOT_STOCK)
    vehicle = Vehicle(VEHICLE_ID, "沪A00001", VEHICLE_CAPACITY, depot_id=DEPOT_ID)
    depot = Depot(DEPOT_ID, "片区调度仓", 31.29, 121.49, DEPOT_STOCK)
    executor = Executor(station_repo, plan_repo)
    simulator = DispatchSimulator(station_repo)

    agent = DispatchAgent(
        perception=perception,
        planner=GeneticPlanner(random_seed=42),
        executor=executor,
        simulator=simulator,
        run_log=run_repo,
        vehicle=vehicle,
        depot=depot,
        fallback=GreedyPlanner(),
    )
    return {
        "db": db,
        "station_repo": station_repo,
        "plan_repo": plan_repo,
        "run_repo": run_repo,
        "agent": agent,
        "simulator": simulator,
        "dispatch": DispatchService(agent, plan_repo, run_repo),
        "station": StationService(station_repo),
        "snapshots": SnapshotStore(),
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    STATE.update(build_container())
    yield
    STATE.clear()


app = FastAPI(title="共享单车智能调度系统", version="0.1.0", lifespan=lifespan)

STATIC_DIR = Path(__file__).resolve().parent / "static"


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "共享单车智能调度系统"}


@app.get("/api/stations")
def stations() -> dict:
    service: StationService = STATE["station"]
    return {"summary": service.summary(), "items": service.overview()}


@app.post("/api/agent/run")
def run_agent(request: RunRequest) -> dict:
    service: DispatchService = STATE["dispatch"]
    plan_date = _parse_date(request.plan_date)
    if request.window not in ("AM", "MID", "PM"):
        raise HTTPException(status_code=400, detail="窗口取值只能是 AM / MID / PM")
    return service.trigger_window(plan_date, request.window,
                                  simulate_failure=request.simulate_failure)


@app.get("/api/snapshot/range")
def snapshot_range() -> dict:
    store: SnapshotStore = STATE["snapshots"]
    return {
        "dates": store.dates,
        "min": store.dates[0] if store.dates else None,
        "max": store.dates[-1] if store.dates else None,
        "windows": list(WINDOW_HOUR.keys()),
    }


@app.post("/api/snapshot")
def load_snapshot(request: SnapshotRequest) -> dict:
    if request.window not in WINDOW_HOUR:
        raise HTTPException(status_code=400, detail="窗口取值只能是 AM / MID / PM")
    plan_date = _parse_date(request.plan_date)
    store: SnapshotStore = STATE["snapshots"]
    inventory = store.inventory_at(plan_date, request.window)
    if not inventory:
        raise HTTPException(status_code=404, detail="该日期没有真实库存数据")
    moment = datetime.combine(plan_date, time(hour=WINDOW_HOUR[request.window]))
    apply_snapshot(STATE["db"], inventory, moment)
    service: StationService = STATE["station"]
    return {
        "plan_date": plan_date.isoformat(),
        "window": request.window,
        "summary": service.summary(),
    }


@app.post("/api/reset")
def reset() -> dict:
    demo_date = date(2016, 8, 17)
    store: SnapshotStore = STATE["snapshots"]
    inventory = store.inventory_at(demo_date, "PM")
    apply_snapshot(STATE["db"], inventory or {}, datetime(2016, 8, 17, 17))
    service: StationService = STATE["station"]
    return {"status": "reset", "summary": service.summary()}


@app.get("/api/plans")
def list_plans(plan_date: str | None = None) -> dict:
    service: DispatchService = STATE["dispatch"]
    target = _parse_date(plan_date)
    return {"plan_date": target.isoformat(), "items": service.compare(target)}


@app.get("/api/plans/{plan_id}")
def get_plan(plan_id: int) -> dict:
    service: DispatchService = STATE["dispatch"]
    detail = service.detail(plan_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="方案不存在")
    return detail


@app.get("/api/runs")
def list_runs() -> dict:
    run_repo: SqliteAgentRunRepository = STATE["run_repo"]
    runs = run_repo.list_all()
    return {
        "count": len(runs),
        "items": [
            {
                "phase": run.phase.value,
                "decision": run.decision,
                "score": run.score,
                "duration_ms": run.duration_ms,
            }
            for run in runs
        ],
    }


@app.get("/api/data/summary")
def data_summary() -> dict:
    """数据总览：各表行数、车辆与仓库、最近订单、故障与用户（只读）。"""
    db: Database = STATE["db"]
    tables = (
        "app_user", "ride_order", "fault_report", "station", "station_status_hourly",
        "demand_forecast", "dispatch_plan", "dispatch_task", "agent_run", "simulation_result",
    )
    with db.connect() as conn:
        counts = {
            name: conn.execute(f"SELECT COUNT(*) AS total FROM {name}").fetchone()["total"]
            for name in tables
        }
        vehicles = [dict(row) for row in conn.execute(
            "SELECT vehicle_id, plate_no, capacity, current_load, status FROM vehicle"
        ).fetchall()]
        depots = [dict(row) for row in conn.execute(
            "SELECT depot_id, depot_name, stock FROM depot"
        ).fetchall()]
        orders = [dict(row) for row in conn.execute(
            "SELECT order_id, start_time, end_time, start_station_id, end_station_id, "
            "duration_min, distance_km FROM ride_order "
            "WHERE start_station_id IS NOT NULL AND end_station_id IS NOT NULL "
            "ORDER BY start_time DESC LIMIT 10"
        ).fetchall()]
        faults = [dict(row) for row in conn.execute(
            "SELECT report_id, bike_id, station_id, fault_type, status, reported_at "
            "FROM fault_report ORDER BY report_id DESC LIMIT 10"
        ).fetchall()]
        users = [dict(row) for row in conn.execute(
            "SELECT user_id, username, display_name, role FROM app_user ORDER BY user_id"
        ).fetchall()]
    return {
        "counts": counts,
        "vehicles": vehicles,
        "depots": depots,
        "orders": orders,
        "faults": faults,
        "users": users,
    }