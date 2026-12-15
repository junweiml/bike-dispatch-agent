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


class SnapshotRequest(BaseModel):
    plan_date: str
    window: str = "PM"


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
    plan_date = date.fromisoformat(request.plan_date) if request.plan_date else date.today()
    if request.window not in ("AM", "MID", "PM"):
        raise HTTPException(status_code=400, detail="窗口取值只能是 AM / MID / PM")
    return service.trigger_window(plan_date, request.window)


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
    plan_date = date.fromisoformat(request.plan_date)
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
    target = date.fromisoformat(plan_date) if plan_date else date.today()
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