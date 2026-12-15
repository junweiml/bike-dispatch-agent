"""生成用于自测的合成骑行流水，字段风格对齐 Citi Bike 公开数据。"""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

HOUR_WEIGHT = {
    0: 0.05, 1: 0.03, 2: 0.02, 3: 0.02, 4: 0.03, 5: 0.08,
    6: 0.35, 7: 0.78, 8: 1.00, 9: 0.62, 10: 0.34, 11: 0.44,
    12: 0.52, 13: 0.44, 14: 0.32, 15: 0.40, 16: 0.58, 17: 0.92,
    18: 1.00, 19: 0.66, 20: 0.40, 21: 0.28, 22: 0.18, 23: 0.10,
}

MORNING = set(range(6, 10))
NOON = set(range(11, 14))
EVENING = set(range(16, 20))

GROUP_CN = {"res": "住宅", "com": "商业", "mix": "混合"}


def build_stations(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    groups = ["res"] * 8 + ["com"] * 7 + ["mix"] * 5
    base_cap = {"res": 30, "com": 24, "mix": 27}
    center_lat, center_lng = 22.5400, 114.0600
    rows = []
    for idx, grp in enumerate(groups, start=1):
        side = -1.0 if grp == "res" else 1.0
        lat = center_lat + side * rng.uniform(0.002, 0.020) + rng.normal(0, 0.002)
        lng = center_lng + side * rng.uniform(0.002, 0.020) + rng.normal(0, 0.002)
        rows.append({
            "station_id": f"S{idx:02d}",
            "station_name": f"{GROUP_CN[grp]}片区{idx:02d}号站",
            "group": grp,
            "lat": round(float(lat), 6),
            "lng": round(float(lng), 6),
            "capacity": int(base_cap[grp] + rng.integers(-4, 5)),
            "bias": round(float(rng.uniform(0.6, 1.5)), 3),
        })
    return pd.DataFrame(rows)


def direction_split(hour: int) -> float:
    if hour in MORNING:
        return 0.72
    if hour in EVENING:
        return 0.28
    return 0.50


def generate_trips(stations: pd.DataFrame, start: datetime, days: int,
                   peak_volume: float, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pool = {}
    probs = {}
    for grp in ("res", "com", "mix"):
        sub = stations.loc[stations["group"] == grp]
        pool[grp] = sub["station_id"].to_numpy()
        w = sub["bias"].to_numpy(dtype=float)
        probs[grp] = w / w.sum()
    pos = stations.set_index("station_id")[["lat", "lng"]]

    records = []
    for d in range(days):
        cur = start + timedelta(days=d)
        weekend = cur.weekday() >= 5
        season = 1.0 + 0.15 * np.sin(2 * np.pi * d / 90.0)
        for hour in range(24):
            base = HOUR_WEIGHT[hour]
            if base <= 0:
                continue
            factor = 0.72 if weekend else 1.0
            lam = peak_volume * base * factor * season * rng.uniform(0.85, 1.15)
            n = int(rng.poisson(lam))
            if n == 0:
                continue
            p_from_res = direction_split(hour)
            for _ in range(n):
                if rng.random() < p_from_res:
                    origin_grp = "res"
                    dest_grp = "com" if rng.random() < 0.65 else "mix"
                else:
                    if rng.random() < 0.75:
                        origin_grp, dest_grp = "com", "res"
                    else:
                        origin_grp = "mix"
                        dest_grp = "res" if rng.random() < 0.6 else "com"
                sid = str(rng.choice(pool[origin_grp], p=probs[origin_grp]))
                eid = str(rng.choice(pool[dest_grp], p=probs[dest_grp]))
                if sid == eid:
                    continue
                dep = cur + timedelta(hours=hour, minutes=int(rng.integers(0, 60)),
                                      seconds=int(rng.integers(0, 60)))
                dur = int(rng.integers(4, 36))
                arr = dep + timedelta(minutes=dur)
                records.append((dep, arr, sid, eid, dur))

    df = pd.DataFrame(records, columns=["started_at", "ended_at", "start_station_id",
                                        "end_station_id", "duration_min"])
    df.insert(0, "ride_id", [f"R{i:08d}" for i in range(len(df))])
    df = df.join(pos, on="start_station_id").rename(columns={"lat": "start_lat", "lng": "start_lng"})
    df = df.join(pos, on="end_station_id").rename(columns={"lat": "end_lat", "lng": "end_lng"})
    name_map = stations.set_index("station_id")["station_name"]
    df["start_station_name"] = df["start_station_id"].map(name_map)
    df["end_station_name"] = df["end_station_id"].map(name_map)
    df["started_at"] = df["started_at"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df["ended_at"] = df["ended_at"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return df.sort_values("started_at").reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default=str(Path(__file__).resolve().parents[1] / "data"))
    parser.add_argument("--start", default="2026-09-01")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--peak-volume", type=float, default=110.0)
    args = parser.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    stations = build_stations()
    trips = generate_trips(stations, datetime.strptime(args.start, "%Y-%m-%d"),
                           args.days, args.peak_volume)

    stations.to_csv(out / "stations.csv", index=False, encoding="utf-8-sig")
    trip_file = out / f"sample_trips_{args.start}_{args.days}d.csv"
    trips.to_csv(trip_file, index=False, encoding="utf-8-sig")

    print(f"站点数 {len(stations)}，行程数 {len(trips):,}")
    print(f"已写入 {trip_file}")
    print(f"已写入 {out / 'stations.csv'}")


if __name__ == "__main__":
    main()