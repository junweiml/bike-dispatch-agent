# -*- coding: utf-8 -*-
"""按真实逐小时净流量还原 20 个站点库存，供控制台按日期和窗口载入快照。

模型：每天 00:00 从同一早间基线出发，按当天真实订单的逐小时净流量演化，库存夹在
[0, 容量] 之间。基线由 2016-08-17 17:00 的演示快照反推，等价于运维每晚把车辆调回基线，
因此既保留报告口径，又不会让净流入站点在整月里一路顶到容量上限。
"""
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data" / "real"
ANCHOR_DAY = "2016-08-17"
ANCHOR_HOUR = 17


def main() -> None:
    stations = pd.read_csv(DATA / "stations.csv")
    station_ids = list(stations["station_id"])
    capacity = stations.set_index("station_id")["capacity"].astype(float)

    trips = pd.read_csv(DATA / "trips_shanghai_2016_08.csv", encoding="utf-8-sig",
                        parse_dates=["started_at", "ended_at"])

    dep = (trips[trips["start_station_id"].isin(station_ids)]
           .groupby([trips["started_at"].dt.floor("h"), "start_station_id"]).size()
           .rename("departures"))
    arr = (trips[trips["end_station_id"].isin(station_ids)]
           .groupby([trips["ended_at"].dt.floor("h"), "end_station_id"]).size()
           .rename("arrivals"))
    dep.index.names = ["hour", "station_id"]
    arr.index.names = ["hour", "station_id"]

    net = arr.to_frame().join(dep, how="outer").fillna(0.0)
    net["net"] = net["arrivals"] - net["departures"]
    table = net["net"].unstack("station_id").reindex(columns=station_ids).fillna(0.0)
    table = table.reindex(pd.date_range(table.index.min(), table.index.max(), freq="h")).fillna(0.0)
    table = table[(table.index >= "2016-08-01") & (table.index < "2016-09-01")]

    anchor = pd.read_csv(DATA / "initial_inventory.csv").set_index("station_id")["inventory"]
    anchor = anchor.reindex(station_ids).astype(float)

    anchor_day = table[table.index.normalize() == pd.Timestamp(ANCHOR_DAY)]
    anchor_day = anchor_day[anchor_day.index.hour <= ANCHOR_HOUR]
    baseline = (anchor - anchor_day.sum()).clip(lower=0)
    baseline = baseline.clip(upper=capacity)

    rows = []
    for day, day_net in table.groupby(table.index.normalize()):
        inventory = baseline.copy()
        for moment, delta in day_net.iterrows():
            inventory = (inventory + delta.reindex(station_ids)).clip(lower=0, upper=capacity)
            rows.append({"date": day.strftime("%Y-%m-%d"), "hour": moment.hour,
                         **{sid: int(round(inventory[sid])) for sid in station_ids}})

    frame = pd.DataFrame(rows)
    frame.to_csv(DATA / "hourly_inventory.csv", index=False, encoding="utf-8-sig")

    demo = frame[(frame["date"] == ANCHOR_DAY) & (frame["hour"] == ANCHOR_HOUR)].iloc[0]
    diff = max(abs(int(demo[sid]) - int(anchor[sid])) for sid in station_ids)

    windows = frame[frame["hour"].isin([7, 12, 17])].copy()
    windows["empty"] = sum((windows[sid] < int(capacity[sid] * 0.35)).astype(int) for sid in station_ids)
    windows["full"] = sum((windows[sid] > int(capacity[sid] * 0.75)).astype(int) for sid in station_ids)
    full_ratio = {sid: round(float((windows[sid] > int(capacity[sid] * 0.75)).mean()), 2)
                  for sid in station_ids}
    print(f"rows={len(frame)} days={frame['date'].nunique()} anchor_diff={diff}")
    print("S05 full_ratio", full_ratio["S05"], "S08 full_ratio", full_ratio["S08"])
    print(windows.groupby("hour")[["empty", "full"]].agg(["min", "max", "mean"]).to_string())


if __name__ == "__main__":
    main()