"""接口冒烟测试：装配容器、跑一次调度窗口、读取方案与运行记录。"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

db_path = Path(tempfile.gettempdir()) / "bike_smoke.db"
if db_path.exists():
    db_path.unlink()
os.environ["BIKE_DB_PATH"] = str(db_path)

from fastapi.testclient import TestClient

from app.api.main import app


def main() -> None:
    with TestClient(app) as client:
        health = client.get("/api/health").json()
        print("健康检查:", health)

        page = client.get("/")
        print("首页:", page.status_code, f"{len(page.text)} 字符")

        summary = client.get("/api/stations").json()
        print("站点汇总:", summary["summary"])

        response = client.post("/api/agent/run", json={"plan_date": "2026-12-15", "window": "PM"})
        response.raise_for_status()
        plan = response.json()
        print("方案编号:", plan["plan_id"])
        print("算法:", plan["algorithm"])
        print("初始装载:", plan["initial_load"], "停靠站:", plan["stations_visited"],
              "搬运:", plan["total_moved"])
        print("基线代价:", plan["baseline_cost"], "方案代价:", plan["plan_cost"],
              "改善:", plan["gain"])
        for task in plan["tasks"][:5]:
            print("  任务", task["seq"], task["station"], task["action"],
                  task["quantity"], "余载", task["load_after"])

        detail = client.get(f"/api/plans/{plan['plan_id']}").json()
        print("方案回查:", detail["plan_id"], detail["status"])

        runs = client.get("/api/runs").json()
        print("运行记录条数:", runs["count"])
        for item in runs["items"]:
            print("  ", item["phase"], item["duration_ms"], "ms")

        after = client.get("/api/stations").json()["summary"]
        print("调度后汇总:", after)


if __name__ == "__main__":
    main()