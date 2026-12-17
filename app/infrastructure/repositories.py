"""SQLite 仓储实现。"""

from __future__ import annotations

from datetime import date, datetime

from app.domain.dispatch import Action, DispatchPlan, DispatchTask, PlanStatus, TaskStatus
from app.domain.station import Station, StationStatus, StationType
from app.infrastructure.db import Database

HOUR_FORMAT = "%Y-%m-%d %H:00:00"


class SqliteStationRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def all_stations(self) -> list[Station]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT station_id, station_name, capacity, lat, lng, station_type, "
                "grid_row, grid_col FROM station WHERE is_active = 1 ORDER BY station_id"
            ).fetchall()
        return [
            Station(
                station_id=row["station_id"],
                station_name=row["station_name"],
                capacity=row["capacity"],
                lat=row["lat"],
                lng=row["lng"],
                station_type=StationType(row["station_type"]),
                grid_row=row["grid_row"] or 0,
                grid_col=row["grid_col"] or 0,
            )
            for row in rows
        ]

    def status_at(self, hour: datetime) -> list[StationStatus]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT station_id, stat_hour, departures, arrivals, inventory_est "
                "FROM station_status_hourly WHERE stat_hour = ?",
                (hour.strftime(HOUR_FORMAT),),
            ).fetchall()
        return [
            StationStatus(
                station_id=row["station_id"],
                hour=datetime.strptime(row["stat_hour"], HOUR_FORMAT),
                departures=row["departures"],
                arrivals=row["arrivals"],
                inventory_est=row["inventory_est"],
            )
            for row in rows
        ]

    def inventory_map(self) -> dict[str, int]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT s.station_id, s.inventory_est FROM station_status_hourly s "
                "JOIN (SELECT station_id, MAX(stat_hour) AS latest "
                "      FROM station_status_hourly GROUP BY station_id) t "
                "  ON s.station_id = t.station_id AND s.stat_hour = t.latest"
            ).fetchall()
        return {row["station_id"]: row["inventory_est"] for row in rows}

    def update_inventory(self, station_id: str, inventory: int) -> None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT capacity FROM station WHERE station_id = ?", (station_id,)
            ).fetchone()
            capacity = row["capacity"] if row else 20
            stat_hour = datetime.now().strftime(HOUR_FORMAT)
            conn.execute(
                "INSERT INTO station_status_hourly "
                "(station_id, stat_hour, departures, arrivals, inventory_est, is_empty, is_full) "
                "VALUES (?, ?, 0, 0, ?, ?, ?) "
                "ON CONFLICT(station_id, stat_hour) DO UPDATE SET "
                "inventory_est = excluded.inventory_est, "
                "is_empty = excluded.is_empty, is_full = excluded.is_full",
                (station_id, stat_hour, inventory,
                 1 if inventory <= 0 else 0,
                 1 if inventory >= capacity else 0),
            )


class SqliteDispatchPlanRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save(self, plan: DispatchPlan) -> int:
        with self.db.connect() as conn:
            cursor = conn.execute(
                "INSERT INTO dispatch_plan "
                "(plan_date, window_code, vehicle_id, depot_id, algorithm, initial_load, "
                " stations_visited, total_moved, objective_value, baseline_value, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (plan.plan_date.isoformat(), plan.window_code, plan.vehicle_id, plan.depot_id,
                 plan.algorithm, plan.initial_load, plan.stations_visited, plan.total_moved,
                 plan.objective, plan.baseline, plan.status.value),
            )
            plan_id = int(cursor.lastrowid)
            for task in plan.tasks:
                conn.execute(
                    "INSERT INTO dispatch_task "
                    "(plan_id, seq_no, station_id, action, quantity, load_after, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (plan_id, task.seq_no, task.station_id, task.action.value,
                     task.quantity, task.load_after, task.status.value),
                )
        plan.plan_id = plan_id
        return plan_id

    def find(self, plan_id: int) -> DispatchPlan | None:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM dispatch_plan WHERE plan_id = ?", (plan_id,)
            ).fetchone()
            if row is None:
                return None
            tasks = conn.execute(
                "SELECT * FROM dispatch_task WHERE plan_id = ? ORDER BY seq_no", (plan_id,)
            ).fetchall()
        plan = DispatchPlan(
            plan_date=date.fromisoformat(row["plan_date"]),
            window_code=row["window_code"],
            vehicle_id=row["vehicle_id"],
            depot_id=row["depot_id"],
            initial_load=row["initial_load"],
            algorithm=row["algorithm"],
            objective=row["objective_value"] or 0.0,
            baseline=row["baseline_value"],
            status=PlanStatus(row["status"]),
            plan_id=row["plan_id"],
        )
        plan.tasks = [
            DispatchTask(
                seq_no=task["seq_no"],
                station_id=task["station_id"],
                action=Action(task["action"]),
                quantity=task["quantity"],
                load_after=task["load_after"],
                status=TaskStatus(task["status"]),
            )
            for task in tasks
        ]
        return plan

    def mark_task_done(self, plan_id: int, seq_no: int, at: datetime) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE dispatch_task SET status = ?, executed_at = ? "
                "WHERE plan_id = ? AND seq_no = ?",
                (TaskStatus.DONE.value, at.isoformat(timespec="seconds"), plan_id, seq_no),
            )

    def list_by_date(self, plan_date: date) -> list[DispatchPlan]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT plan_id FROM dispatch_plan WHERE plan_date = ? ORDER BY plan_id",
                (plan_date.isoformat(),),
            ).fetchall()
        plans = []
        for row in rows:
            plan = self.find(row["plan_id"])
            if plan is not None:
                plans.append(plan)
        return plans


class SqliteAgentRunRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def append(self, run) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO agent_run (plan_id, phase, input_snapshot, decision, score, duration_ms) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (getattr(run, "plan_id", None), run.phase.value, run.input_snapshot,
                 run.decision, run.score, run.duration_ms),
            )

    def list_all(self) -> list:
        from app.agent.run_log import AgentRun, Phase

        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT phase, input_snapshot, decision, score, duration_ms, created_at "
                "FROM agent_run ORDER BY run_id"
            ).fetchall()
        return [
            AgentRun(
                phase=Phase(row["phase"]),
                input_snapshot=row["input_snapshot"] or "",
                decision=row["decision"] or "",
                score=row["score"] or 0.0,
                duration_ms=row["duration_ms"] or 0,
            )
            for row in rows
        ]