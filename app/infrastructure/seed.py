"""初始化演示数据。"""

from __future__ import annotations

import csv
import hashlib
import os
from datetime import datetime

from app.config import DATA_DIR, DEPOT_ID, DEPOT_STOCK, VEHICLE_CAPACITY, VEHICLE_ID
from app.infrastructure.db import Database
from app.infrastructure.repositories import HOUR_FORMAT


def _load_stations() -> list[tuple]:
    real = DATA_DIR / "real" / "stations.csv"
    path = real if real.exists() else DATA_DIR / "stations.csv"
    rows: list[tuple] = []
    if path.exists():
        with path.open(encoding="utf-8-sig") as handle:
            for index, row in enumerate(csv.DictReader(handle)):
                rows.append((
                    row["station_id"],
                    row.get("station_name") or row["station_id"],
                    row.get("group", "MIX").upper(),
                    float(row["lat"]),
                    float(row["lng"]),
                    int(row["capacity"]),
                    index // 5,
                    index % 5,
                ))
    if rows:
        return rows

    for index in range(20):
        rows.append((
            f"S{index + 1:02d}",
            f"虚拟站点{index + 1:02d}",
            "RES" if index < 8 else ("COM" if index < 15 else "MIX"),
            22.54 + index * 0.001,
            114.06 + index * 0.001,
            24,
            index // 5,
            index % 5,
        ))
    return rows


def _load_initial_inventory() -> dict[str, int]:
    path = DATA_DIR / "real" / "initial_inventory.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig") as handle:
        return {row["station_id"]: int(row["inventory"]) for row in csv.DictReader(handle)}


def apply_snapshot(db: Database, inventory: dict[str, int], moment: datetime) -> None:
    """把指定时刻的真实库存写入状态表，并清空旧的调度结果。"""
    with db.connect() as conn:
        conn.execute("DELETE FROM simulation_result")
        conn.execute("DELETE FROM dispatch_task")
        conn.execute("DELETE FROM dispatch_plan")
        conn.execute("DELETE FROM agent_run")
        conn.execute("DELETE FROM station_status_hourly")
        for station_id, stock in inventory.items():
            row = conn.execute(
                "SELECT capacity FROM station WHERE station_id = ?", (station_id,)
            ).fetchone()
            capacity = row["capacity"] if row else 0
            conn.execute(
                "INSERT INTO station_status_hourly "
                "(station_id, stat_hour, departures, arrivals, inventory_est, is_empty, is_full) "
                "VALUES (?, ?, 0, 0, ?, ?, ?)",
                (station_id, moment.strftime(HOUR_FORMAT), stock,
                 1 if stock <= 0 else 0, 1 if stock >= capacity else 0),
            )


def reset_demo(db: Database, hour: datetime | None = None) -> None:
    """清空调度结果，把库存恢复到初始快照，供反复演示。"""
    with db.connect() as conn:
        conn.execute("DELETE FROM simulation_result")
        conn.execute("DELETE FROM dispatch_task")
        conn.execute("DELETE FROM dispatch_plan")
        conn.execute("DELETE FROM agent_run")
        conn.execute("DELETE FROM station_status_hourly")
        conn.execute("UPDATE depot SET stock = ?", (DEPOT_STOCK,))
        conn.execute("UPDATE vehicle SET current_load = 0")
    seed(db, hour)


def _seed_business(db: Database) -> None:
    """写入演示用户、故障报修与真实骑行订单，让业务表不再为空表。"""
    with db.connect() as conn:
        if conn.execute("SELECT COUNT(*) AS total FROM app_user").fetchone()["total"] == 0:
            users = (
                ("admin", "系统管理员", "ADMIN"),
                ("analyst", "数据分析师", "ANALYST"),
                ("dispatcher", "调度员", "DISPATCHER"),
            )
            for username, display_name, role in users:
                salt = f"{username}-demo-salt"
                digest = hashlib.sha256(f"{salt}:{username}:123456".encode()).hexdigest()
                conn.execute(
                    "INSERT INTO app_user (username, password_hash, display_name, role) "
                    "VALUES (?, ?, ?, ?)",
                    (username, f"sha256${salt}${digest}", display_name, role),
                )
        if conn.execute("SELECT COUNT(*) AS total FROM fault_report").fetchone()["total"] == 0:
            faults = (
                ("B10231", "S07", "车锁无法上锁", "RESOLVED", "2016-08-17 18:20:00"),
                ("B20488", "S14", "车座损坏", "OPEN", "2016-08-17 18:35:00"),
                ("B30917", "S19", "站点满桩无法还车", "OPEN", "2016-08-17 18:50:00"),
            )
            for bike_id, station_id, fault_type, status, reported_at in faults:
                conn.execute(
                    "INSERT INTO fault_report (bike_id, station_id, fault_type, status, reported_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (bike_id, station_id, fault_type, status, reported_at),
                )

    if os.environ.get("BIKE_SEED_ORDERS", "1") == "0":
        return
    with db.connect() as conn:
        if conn.execute("SELECT COUNT(*) AS total FROM ride_order").fetchone()["total"] > 0:
            return
    path = DATA_DIR / "real" / "trips_shanghai_2016_08.csv"
    if not path.exists():
        return
    rows = []
    with path.open(encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            start = row["start_station_id"]
            end = row["end_station_id"]
            rows.append((
                row["orderid"], row["bikeid"], row["started_at"], row["ended_at"],
                None if start == "EXT" else start,
                None if end == "EXT" else end,
                max(1, int(round(float(row["duration_min"])))),
                round(float(row["distance_km"]), 3),
            ))
    with db.connect() as conn:
        conn.executemany(
            "INSERT OR IGNORE INTO ride_order "
            "(order_id, bike_id, start_time, end_time, start_station_id, end_station_id, "
            " duration_min, distance_km) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )


def seed(db: Database, hour: datetime | None = None) -> None:
    moment = (hour or datetime.now()).strftime(HOUR_FORMAT)
    stations = _load_stations()

    with db.connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO depot (depot_id, depot_name, lat, lng, stock) "
            "VALUES (?, ?, ?, ?, ?)",
            (DEPOT_ID, "片区调度仓", 31.29, 121.49, DEPOT_STOCK),
        )
        conn.execute(
            "INSERT OR IGNORE INTO vehicle (vehicle_id, plate_no, capacity, current_load, depot_id) "
            "VALUES (?, ?, ?, 0, ?)",
            (VEHICLE_ID, "沪A00001", VEHICLE_CAPACITY, DEPOT_ID),
        )
        for station_id, name, group, lat, lng, capacity, row, col in stations:
            conn.execute(
                "INSERT OR IGNORE INTO station "
                "(station_id, station_name, grid_row, grid_col, lat, lng, capacity, station_type) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (station_id, name, row, col, lat, lng, capacity, group),
            )
        existing = conn.execute(
            "SELECT COUNT(*) AS total FROM station_status_hourly"
        ).fetchone()["total"]
        if existing == 0:
            initial = _load_initial_inventory()
            for index, (station_id, _, _, _, _, capacity, _, _) in enumerate(stations):
                fallback = max(1, capacity // 5) if index % 2 == 0 else capacity - 2
                inventory = initial.get(station_id, fallback)
                conn.execute(
                    "INSERT INTO station_status_hourly "
                    "(station_id, stat_hour, departures, arrivals, inventory_est, is_empty, is_full) "
                    "VALUES (?, ?, 0, 0, ?, 0, ?)",
                    (station_id, moment, inventory, 1 if inventory >= capacity else 0),
                )
    _seed_business(db)