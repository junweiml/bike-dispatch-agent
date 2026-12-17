"""领域层单元测试。"""

from __future__ import annotations

from datetime import date

import pytest

from app.domain.dispatch import Action, DispatchPlan, DispatchTask, PlanStatus
from app.domain.operations import Depot, Vehicle
from app.domain.station import Station, StationStatus, StationType


def test_station_deficit_and_surplus():
    station = Station("S01", "测试站", capacity=20, lat=0.0, lng=0.0)
    assert station.deficit(0) == 7
    assert station.deficit(10) == 0
    assert station.surplus(16) == 1
    assert station.surplus(10) == 0


def test_vehicle_capacity_guard():
    vehicle = Vehicle("V01", "粤B00001", capacity=20)
    vehicle.pickup(20)
    with pytest.raises(ValueError):
        vehicle.pickup(1)
    vehicle.drop(20)
    assert vehicle.current_load == 0
    with pytest.raises(ValueError):
        vehicle.drop(1)


def test_depot_stock_guard():
    depot = Depot("D01", "仓库", 0.0, 0.0, stock=5)
    assert depot.take_out(6) is False
    assert depot.take_out(5) is True
    assert depot.stock == 0


def test_station_status_net_flow():
    status = StationStatus("S01", __import__("datetime").datetime(2026, 12, 15, 8),
                           departures=12, arrivals=5, inventory_est=0)
    assert status.net_flow == -7
    assert status.is_empty() is True


def test_plan_totals():
    plan = DispatchPlan(plan_date=date(2026, 12, 15), window_code="AM",
                        vehicle_id="V01", depot_id="D01", initial_load=10)
    plan.tasks.append(DispatchTask(1, "S01", Action.DROP, 4, 6))
    plan.tasks.append(DispatchTask(2, "S02", Action.DROP, 6, 0))
    assert plan.total_moved == 10
    assert plan.stations_visited == 2
    plan.mark_done()
    assert plan.status is PlanStatus.DONE


def test_station_threshold_boundaries():
    station = Station("S01", "边界站", capacity=20, lat=0.0, lng=0.0)
    # 容量 20：缺车阈值 floor(20*0.35)=7，满站阈值 floor(20*0.75)=15
    assert station.deficit(7) == 0
    assert station.deficit(6) == 1
    assert station.surplus(15) == 0
    assert station.surplus(16) == 1


def test_plan_state_machine_and_failed_task():
    plan = DispatchPlan(plan_date=date(2026, 12, 15), window_code="AM",
                        vehicle_id="V01", depot_id="D01")
    assert plan.status is PlanStatus.DRAFT
    plan.mark_executing()
    assert plan.status is PlanStatus.EXECUTING
    plan.mark_aborted()
    assert plan.status is PlanStatus.ABORTED

    task = DispatchTask(1, "S01", Action.PICK, 2, 2)
    task.mark_failed()
    assert task.status.value == "FAILED"
