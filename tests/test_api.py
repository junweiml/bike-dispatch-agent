"""接口与持久化测试：临时 SQLite 上跑完整应用。"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.main import app

DB_PATH = Path(os.environ["BIKE_DB_PATH"])


@pytest.fixture()
def client():
    if DB_PATH.exists():
        DB_PATH.unlink()
    with TestClient(app) as test_client:
        yield test_client


def test_index_and_health(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    page = client.get("/")
    assert page.status_code == 200
    assert "站点态势" in page.text and "数据分析" in page.text


def test_initial_snapshot_and_station_fields(client):
    data = client.get("/api/stations").json()
    assert data["summary"] == {"total": 20, "empty": 8, "full": 3, "bikes": 111, "capacity": 273}
    first = data["items"][0]
    assert first["station_id"] == "S01"
    assert first["station_name"] == "D1"
    assert {"row", "col", "lat", "lng"} <= set(first)


def test_agent_run_closed_loop(client):
    response = client.post("/api/agent/run", json={"plan_date": "2016-08-17", "window": "PM"})
    assert response.status_code == 200
    plan = response.json()
    assert plan["algorithm"] == "GA"
    assert plan["stations_visited"] == 11
    assert plan["total_moved"] == 28
    assert plan["initial_load"] == 16
    assert plan["baseline_cost"] == 11.0 and plan["plan_cost"] == 0.0
    assert plan["gain"] == 1.0
    assert len(plan["tasks"]) == 11

    detail = client.get(f"/api/plans/{plan['plan_id']}").json()
    assert detail["status"] == "DONE"

    runs = client.get("/api/runs").json()
    assert runs["count"] == 4
    phases = [item["phase"] for item in runs["items"]]
    assert phases == ["PERCEIVE", "DECIDE", "ACT", "EVALUATE"]
    assert "convergence" in runs["items"][1]["decision"]

    after = client.get("/api/stations").json()["summary"]
    assert after["empty"] == 0 and after["full"] == 0 and after["bikes"] == 125


def test_plans_history_and_reset(client):
    first = client.post("/api/agent/run", json={"plan_date": "2016-08-17", "window": "PM"}).json()
    reset = client.post("/api/reset").json()
    assert reset["summary"]["empty"] == 8 and reset["summary"]["full"] == 3
    assert client.get("/api/plans?plan_date=2016-08-17").json()["items"] == []

    second = client.post("/api/agent/run", json={"plan_date": "2016-08-17", "window": "PM"}).json()
    items = client.get("/api/plans?plan_date=2016-08-17").json()["items"]
    assert len(items) == 1 and items[0]["plan_id"] == second["plan_id"] != first["plan_id"]


def test_fallback_demo(client):
    response = client.post("/api/agent/run", json={
        "plan_date": "2016-08-17", "window": "PM", "simulate_failure": True,
    })
    assert response.status_code == 200
    plan = response.json()
    assert plan["algorithm"] == "GREEDY-FALLBACK"
    assert plan["stations_visited"] == 7 and plan["total_moved"] == 20
    assert plan["gain"] == 0.6364

    runs = client.get("/api/runs").json()["items"]
    decide = next(item for item in runs if item["phase"] == "DECIDE")
    assert "fallback_reason" in decide["decision"]
    assert "FALLBACK" in decide["decision"]


def test_snapshot_validation_and_loading(client):
    bad = client.post("/api/snapshot", json={"plan_date": "2016-08-17", "window": "XX"})
    assert bad.status_code == 400
    missing = client.post("/api/snapshot", json={"plan_date": "2016-08-32", "window": "AM"})
    assert missing.status_code in (400, 422, 404)
    no_data = client.post("/api/snapshot", json={"plan_date": "2016-07-01", "window": "AM"})
    assert no_data.status_code == 404

    morning = client.post("/api/snapshot", json={"plan_date": "2016-08-17", "window": "AM"})
    assert morning.status_code == 200
    summary = morning.json()["summary"]
    assert summary["total"] == 20 and summary["bikes"] > 0

    bad_run = client.post("/api/agent/run", json={"plan_date": "2016-08-17", "window": "XX"})
    assert bad_run.status_code == 400


def test_data_summary(client):
    data = client.get("/api/data/summary").json()
    counts = data["counts"]
    assert counts["station"] == 20
    assert counts["app_user"] == 3
    assert counts["fault_report"] == 3
    assert len(data["vehicles"]) == 1 and data["vehicles"][0]["capacity"] == 20
    assert data["depots"][0]["stock"] == 40
    assert len(data["users"]) == 3
    assert len(data["faults"]) == 3
    analysis = data["analysis"]
    assert len(analysis["hourly"]) == 24
    assert len(analysis["duration"]["counts"]) == 5
    assert analysis["summary"]["orders"] == counts["ride_order"]
