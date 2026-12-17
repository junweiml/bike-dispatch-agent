"""把摩拜上海 2016-08 原始轨迹数据落成 20 个网格站点的行程表。

输入：data/raw/mobike_shanghai_2016_08.csv（102,361 条原始订单）
输出：
  data/real/trips_shanghai_2016_08.csv  站点级行程（区外统一记为 EXT）
  data/real/stations.csv                20 个站点的坐标、容量与类型
  data/real/summary.json                清洗与筛选口径
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "mobike_shanghai_2016_08.csv"
OUT_DIR = ROOT / "data" / "real"

BBOX = (121.00, 121.80, 30.90, 31.45)
LOW_RATIO, HIGH_RATIO = 0.35, 0.75


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = np.radians(lon2 - lon1)
    h = np.sin(d_phi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(d_lambda / 2) ** 2
    return 2 * radius * np.arcsin(np.sqrt(h))


def grid_id(lon: pd.Series, lat: pd.Series) -> pd.Series:
    lon_g = np.floor(lon * 100) / 100
    lat_g = np.floor(lat * 100) / 100
    return lon_g.round(2).astype(str) + "_" + lat_g.round(2).astype(str), lon_g, lat_g


def pick_compact_block(activity: pd.Series, rows: int = 4, cols: int = 5) -> list[str]:
    """在 0.01 度网格上找 activity 总和最大的 rows×cols 连片区块，保证单车站服务范围紧凑。"""
    frame = activity.rename("activity").reset_index()
    frame.columns = ["grid", "activity"]
    frame[["lon", "lat"]] = frame["grid"].str.split("_", expand=True).astype(float)
    lons = np.sort(frame["lon"].unique())
    lats = np.sort(frame["lat"].unique())
    pivot = (frame.pivot_table(index="lat", columns="lon", values="activity", aggfunc="sum")
             .reindex(index=lats, columns=lons).fillna(0.0))
    values = pivot.to_numpy()
    cumulative = np.pad(values, ((1, 0), (1, 0))).cumsum(0).cumsum(1)

    best_total, best_anchor = -1.0, (0, 0)
    for i in range(len(lats) - rows + 1):
        for j in range(len(lons) - cols + 1):
            total = (cumulative[i + rows, j + cols] - cumulative[i, j + cols]
                     - cumulative[i + rows, j] + cumulative[i, j])
            if total > best_total:
                best_total, best_anchor = total, (i, j)

    i, j = best_anchor
    selected = []
    for lat in lats[i:i + rows]:
        for lon in lons[j:j + cols]:
            selected.append(f"{round(lon, 2)}_{round(lat, 2)}")
    return selected


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(RAW, usecols=[
        "orderid", "bikeid", "start_time", "end_time",
        "start_location_x", "start_location_y", "end_location_x", "end_location_y",
    ])
    total = len(raw)

    df = raw.rename(columns={
        "start_location_x": "start_lng", "start_location_y": "start_lat",
        "end_location_x": "end_lng", "end_location_y": "end_lat",
    })
    df["started_at"] = pd.to_datetime(df["start_time"], errors="coerce")
    df["ended_at"] = pd.to_datetime(df["end_time"], errors="coerce")
    df = df.dropna(subset=["started_at", "ended_at", "start_lng", "start_lat", "end_lng", "end_lat"])

    df["duration_min"] = (df["ended_at"] - df["started_at"]).dt.total_seconds() / 60
    df["distance_km"] = haversine_km(df["start_lat"], df["start_lng"], df["end_lat"], df["end_lng"])

    lon_min, lon_max, lat_min, lat_max = BBOX
    mask = (
        df["duration_min"].between(1, 240)
        & df["distance_km"].between(0.05, 25)
        & df["start_lng"].between(lon_min, lon_max) & df["start_lat"].between(lat_min, lat_max)
        & df["end_lng"].between(lon_min, lon_max) & df["end_lat"].between(lat_min, lat_max)
    )
    clean = df[mask].copy()

    start_ids, start_lon, start_lat = grid_id(clean["start_lng"], clean["start_lat"])
    end_ids, end_lon, end_lat = grid_id(clean["end_lng"], clean["end_lat"])
    clean["start_grid"] = start_ids
    clean["end_grid"] = end_ids

    activity = pd.concat([clean["start_grid"], clean["end_grid"]]).value_counts()
    selected_grids = pick_compact_block(activity, rows=4, cols=5)
    mapping = {grid: f"S{index + 1:02d}" for index, grid in enumerate(selected_grids)}
    top_activity = int(activity.reindex(selected_grids).fillna(0).sum())
    clean["start_station_id"] = clean["start_grid"].map(mapping).fillna("EXT")
    clean["end_station_id"] = clean["end_grid"].map(mapping).fillna("EXT")

    internal = clean[(clean["start_station_id"] != "EXT") & (clean["end_station_id"] != "EXT")]
    stations = list(mapping.values())

    dep = (clean[clean["start_station_id"].isin(stations)]
           .groupby([clean["started_at"].dt.floor("h"), "start_station_id"]).size()
           .rename("departures"))
    arr = (clean[clean["end_station_id"].isin(stations)]
           .groupby([clean["ended_at"].dt.floor("h"), "end_station_id"]).size()
           .rename("arrivals"))
    dep.index.names = ["hour", "station_id"]
    arr.index.names = ["hour", "station_id"]
    net = arr.to_frame().join(dep, how="outer").fillna(0.0)
    net["net"] = net["arrivals"] - net["departures"]
    table = net["net"].unstack("station_id").reindex(columns=stations).fillna(0.0)
    table = table.reindex(pd.date_range(table.index.min(), table.index.max(), freq="h")).fillna(0.0)

    daily_cum = table.groupby(table.index.normalize()).cumsum()
    daily_range = daily_cum.groupby(daily_cum.index.normalize()).agg(lambda s: s.max() - s.min())
    capacity = (daily_range.quantile(0.9) * 1.2).round().clip(10, 40).astype(int)

    morning = table[table.index.hour.isin([7, 8, 9])]
    morning_net = morning.groupby(morning.index.normalize()).sum().mean()
    morning_activity = (morning.abs().groupby(morning.index.normalize()).sum().mean()).replace(0, np.nan)
    balance = (morning_net / morning_activity).fillna(0.0)

    rows = []
    for grid, station_id in mapping.items():
        index = int(station_id[1:]) - 1
        row_letter = chr(65 + (4 - 1 - index // 5))  # 北到南 A-D
        col_number = index % 5 + 1                    # 西到东 1-5
        count = int(activity.get(grid, 0))
        share = count / max(top_activity, 1)
        ratio = float(balance.get(station_id, 0.0))
        if ratio <= -0.12:
            station_type = "RES"
        elif ratio >= 0.12:
            station_type = "COM"
        else:
            station_type = "MIX"
        lon_g, lat_g = grid.split("_")
        rows.append({
            "station_id": station_id,
            "station_name": f"{row_letter}{col_number}",
            "grid_row": int(round((float(lat_g) - 30.90) / 0.01)),
            "grid_col": int(round((float(lon_g) - 121.00) / 0.01)),
            "lat": float(lat_g) + 0.005,
            "lng": float(lon_g) + 0.005,
            "capacity": int(capacity.get(station_id, 10)),
            "station_type": station_type,
            "group": station_type,
            "activity": count,
            "activity_share": round(share, 4),
            "capacity_p90_range": round(float(daily_range[station_id].quantile(0.9)), 1),
            "morning_balance": round(ratio, 3),
        })

    stations_df = pd.DataFrame(rows)
    demo_day = pd.Timestamp("2016-08-17")
    day_net = table[table.index.normalize() == demo_day].reindex(
        pd.date_range(demo_day, demo_day + pd.Timedelta(hours=23), freq="h")).fillna(0.0)
    inventory = pd.Series(capacity, dtype=float) * 0.5
    snapshot = None
    for moment, row in day_net.iterrows():
        inventory = (inventory + row).clip(lower=0).clip(upper=capacity)
        if moment.hour == 17:
            snapshot = inventory.round().astype(int)
    initial = pd.DataFrame({
        "station_id": list(snapshot.index),
        "inventory": [int(value) for value in snapshot.values],
    })
    initial.to_csv(OUT_DIR / "initial_inventory.csv", index=False, encoding="utf-8-sig")
    trips = clean[["orderid", "bikeid", "started_at", "ended_at",
                   "start_station_id", "end_station_id", "duration_min", "distance_km"]].copy()
    trips = trips.sort_values("started_at")

    trips.to_csv(OUT_DIR / "trips_shanghai_2016_08.csv", index=False, encoding="utf-8-sig")
    stations_df.to_csv(OUT_DIR / "stations.csv", index=False, encoding="utf-8-sig")

    summary = {
        "raw_rows": int(total),
        "clean_rows": int(len(clean)),
        "drop_ratio": round(1 - len(clean) / total, 4),
        "days": int(clean["started_at"].dt.normalize().nunique()),
        "stations": len(stations),
        "internal_trips": int(len(internal)),
        "internal_share": round(len(internal) / len(clean), 4),
        "block_activity_share": round(top_activity / float(activity.sum()), 4),
        "block_bbox": [
            round(min(stations_df["lng"]), 3), round(min(stations_df["lat"]), 3),
            round(max(stations_df["lng"]), 3), round(max(stations_df["lat"]), 3),
        ],
        "capacity_range": [int(stations_df["capacity"].min()), int(stations_df["capacity"].max())],
        "capacity_sum": int(stations_df["capacity"].sum()),
        "type_count": stations_df["station_type"].value_counts().to_dict(),
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                         encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print()
    print(stations_df[["station_id", "lat", "lng", "capacity", "station_type",
                       "activity", "morning_balance"]].to_string(index=False))


if __name__ == "__main__":
    main()