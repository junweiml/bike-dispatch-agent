"""调度窗口诊断：按小时统计缺车站点数与满站站点数，判断午间窗口是否值得保留。"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ALIASES = {
    "started_at": ["started_at", "starttime", "start_time", "started at", "begin_time"],
    "ended_at": ["ended_at", "stoptime", "stop_time", "ended at", "finish_time"],
    "start_station_id": ["start_station_id", "start_station", "start_id",
                         "start_grid", "o_grid", "origin_grid", "start_zone", "o_zone"],
    "end_station_id": ["end_station_id", "end_station", "end_id",
                       "end_grid", "d_grid", "dest_grid", "end_zone", "d_zone"],
}

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Noto Sans CJK SC"]
plt.rcParams["axes.unicode_minus"] = False


class TripLoader:
    def __init__(self, data_dir: Path, top_n: int = 20, chunksize: int = 500_000):
        self.data_dir = Path(data_dir)
        self.top_n = top_n
        self.chunksize = chunksize

    def _resolve(self, columns: list[str]) -> dict[str, str] | None:
        lower = {c.strip().lower(): c for c in columns}
        mapping = {}
        for target, names in ALIASES.items():
            for name in names:
                if name in lower:
                    mapping[target] = lower[name]
                    break
        for side, key in (("start", "start_station_id"), ("end", "end_station_id")):
            if key not in mapping:
                hit = self._grid_column(columns, side)
                if hit:
                    mapping[key] = hit
        if len(mapping) < len(ALIASES):
            return None
        return mapping

    @staticmethod
    def _grid_column(columns: list[str], side: str) -> str | None:
        prefix = ("start", "origin", "orig", "o", "from", "pickup") if side == "start" \
            else ("end", "dest", "destination", "d", "to", "dropoff")
        tokens = ("grid", "zone", "cell", "area")
        for col in columns:
            low = col.strip().lower()
            if low.startswith(prefix) and any(t in low for t in tokens):
                return col
        return None

    def load(self) -> pd.DataFrame:
        files = [p for p in sorted(self.data_dir.glob("*.csv")) if p.name != "stations.csv"]
        if not files:
            raise FileNotFoundError(f"{self.data_dir} 下没有找到行程 csv 文件")

        parts = []
        for path in files:
            header = pd.read_csv(path, nrows=0)
            mapping = self._resolve(list(header.columns))
            if mapping is None:
                print(f"跳过 {path.name}：字段不匹配行程表结构")
                continue
            for chunk in pd.read_csv(path, usecols=list(mapping.values()),
                                     chunksize=self.chunksize, low_memory=False):
                part = chunk.rename(columns={v: k for k, v in mapping.items()})
                parts.append(part)
        if not parts:
            raise ValueError("没有可用的行程数据")
        df = pd.concat(parts, ignore_index=True)
        df["started_at"] = pd.to_datetime(df["started_at"], errors="coerce")
        df["ended_at"] = pd.to_datetime(df["ended_at"], errors="coerce")
        df = df.dropna(subset=["started_at", "ended_at", "start_station_id", "end_station_id"])
        df["start_station_id"] = df["start_station_id"].astype(str)
        df["end_station_id"] = df["end_station_id"].astype(str)
        return df

    def select_stations(self, df: pd.DataFrame) -> list[str]:
        counts = pd.concat([df["start_station_id"], df["end_station_id"]]).value_counts()
        counts = counts.drop(labels=["EXT"], errors="ignore")
        return list(counts.head(self.top_n).index)[:self.top_n]

    def capacities(self, stations: list[str], default: int) -> pd.Series:
        path = self.data_dir / "stations.csv"
        if path.exists():
            st = pd.read_csv(path)
            st["station_id"] = st["station_id"].astype(str)
            cap = st.set_index("station_id")["capacity"]
            return cap.reindex(stations).fillna(default).astype(float)
        return pd.Series(float(default), index=stations)


class InventorySimulator:
    def __init__(self, capacities: pd.Series, reset_daily: bool = True):
        self.capacities = capacities
        self.reset_daily = reset_daily

    def hourly_net_flow(self, df: pd.DataFrame) -> pd.DataFrame:
        sel = list(self.capacities.index)
        dep = (df[df["start_station_id"].isin(sel)]
               .groupby([df["started_at"].dt.floor("h"), "start_station_id"])
               .size().rename("departures"))
        arr = (df[df["end_station_id"].isin(sel)]
               .groupby([df["ended_at"].dt.floor("h"), "end_station_id"])
               .size().rename("arrivals"))
        dep.index.names = ["hour", "station_id"]
        arr.index.names = ["hour", "station_id"]

        net = arr.to_frame().join(dep, how="outer").fillna(0.0)
        net["net"] = net["arrivals"] - net["departures"]
        table = net["net"].unstack("station_id").reindex(columns=sel).fillna(0.0)

        grid = pd.date_range(table.index.min(), table.index.max(), freq="h")
        return table.reindex(grid).fillna(0.0)

    def simulate(self, net: pd.DataFrame) -> pd.DataFrame:
        caps = self.capacities.reindex(net.columns).astype(float).fillna(0.0)
        if self.reset_daily:
            cum = net.groupby(net.index.normalize()).cumsum()
        else:
            cum = net.cumsum()
        init = caps * 0.5
        inv = cum.add(init, axis=1)
        inv = inv.clip(lower=0.0).clip(upper=caps, axis=1)
        inv.columns = net.columns
        return inv


class WindowDiagnoser:
    def __init__(self, loader: TripLoader, simulator: InventorySimulator):
        self.loader = loader
        self.simulator = simulator

    @staticmethod
    def by_hour(frame: pd.DataFrame) -> pd.DataFrame:
        return frame.groupby(frame.index.hour).mean().rename_axis("小时")

    @staticmethod
    def verdict(prof_hour: pd.DataFrame) -> tuple[str, float, int, int, int]:
        d = prof_hour["净位移"]
        noon_mean = float(d.loc[11:13].mean())
        am_peak = float(d.loc[6:10].max())
        pm_peak = float(d.loc[16:20].max())
        ratio = noon_mean / max(am_peak, pm_peak, 1e-9)
        if ratio >= 0.55:
            text = "午间仍在产生明显新增失衡，建议保留 3 个调度窗口"
        elif ratio >= 0.40:
            text = "午间有中等幅度新增失衡，3 个窗口可选，先看执行成本"
        else:
            text = "午间新增失衡很弱，建议只做早晚 2 个窗口"
        return (text, ratio, int(d.loc[6:10].idxmax()), int(d.loc[11:13].idxmax()),
                int(d.loc[16:20].idxmax()))

    @staticmethod
    def plot(prof_hour: pd.DataFrame, ratio: float, out_path: Path) -> None:
        hours = prof_hour.index.to_numpy()
        fig, axes = plt.subplots(3, 1, figsize=(11, 9.5), sharex=True,
                                 gridspec_kw={"height_ratios": [1.2, 1, 1]})

        ax0 = axes[0]
        ax0.bar(hours, prof_hour["净位移"], color="#4C78A8", label="净位移（台）")
        ax0.set_ylabel("净位移（台）")
        ax0.set_title("按小时的新增失衡与站点状态（不调度基线）", fontsize=13)
        twin = ax0.twinx()
        twin.plot(hours, prof_hour["骑行量"], color="#B22222", marker="o",
                  markersize=3, linewidth=1.2, label="骑行量（单）")
        twin.set_ylabel("骑行量（单）", color="#B22222")
        twin.tick_params(axis="y", colors="#B22222")

        axes[1].bar(hours, prof_hour["缺车站点数"], color="#E45756")
        axes[1].set_ylabel("缺车站点数")

        axes[2].bar(hours, prof_hour["满站站点数"], color="#F58518")
        axes[2].set_ylabel("满站站点数")
        axes[2].set_xlabel("小时")

        for ax in axes:
            ax.grid(axis="y", alpha=0.25)
            ax.axvspan(10.5, 13.5, color="#54A24B", alpha=0.10)
        ax0.text(12, ax0.get_ylim()[1] * 0.92, f"午间/主峰 = {ratio:.2f}",
                 ha="center", fontsize=10,
                 bbox={"boxstyle": "round", "fc": "white", "ec": "#54A24B"})
        axes[2].set_xticks(range(0, 24, 2))

        lines = ax0.get_legend_handles_labels()
        lines2 = twin.get_legend_handles_labels()
        ax0.legend(lines[0] + lines2[0], lines[1] + lines2[1], loc="upper left", fontsize=9)

        fig.tight_layout()
        fig.savefig(out_path, dpi=150)
        plt.close(fig)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default=str(root / "data"))
    parser.add_argument("--out-dir", default=str(root / "output"))
    parser.add_argument("--top-n", type=int, default=20)
    parser.add_argument("--capacity", type=int, default=20)
    args = parser.parse_args()

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    loader = TripLoader(Path(args.data_dir), top_n=args.top_n)
    df = loader.load()
    stations = loader.select_stations(df)
    caps = loader.capacities(stations, args.capacity)

    sim = InventorySimulator(caps, reset_daily=True)
    net = sim.hourly_net_flow(df)
    inv = sim.simulate(net)

    empty = (inv <= 1e-9).sum(axis=1)
    cap_aligned = caps.reindex(inv.columns).astype(float)
    full = (inv >= cap_aligned).sum(axis=1)
    trip_count = (df.groupby(df["started_at"].dt.floor("h")).size()
                  .reindex(net.index).fillna(0.0))
    net_shift = net.abs().sum(axis=1) / 2.0
    detail = pd.DataFrame({"骑行量": trip_count, "净位移": net_shift,
                           "缺车站点数": empty, "满站站点数": full})
    detail["失衡站点数"] = detail["缺车站点数"] + detail["满站站点数"]
    prof = detail.groupby(detail.index.hour).mean().rename_axis("小时")

    text, ratio, am_h, noon_h, pm_h = WindowDiagnoser.verdict(prof)

    detail.to_csv(out / "hourly_detail.csv", encoding="utf-8-sig")
    prof.round(3).to_csv(out / "hourly_profile.csv", encoding="utf-8-sig")
    WindowDiagnoser.plot(prof, ratio, out / "window_diagnosis.png")

    days = detail.index.normalize().nunique()
    print(f"行程 {len(df):,} 条，站点 {len(stations)} 个，覆盖 {days} 天")
    print(f"日均缺车站点小时数 {detail['缺车站点数'].sum() / days:.1f}，"
          f"日均满站站点小时数 {detail['满站站点数'].sum() / days:.1f}")
    print()
    print(prof.loc[5:23].round(2).to_string())
    print()
    print(f"早高峰最失衡 {am_h}:00，午间最失衡 {noon_h}:00，晚高峰最失衡 {pm_h}:00")
    print(f"午间/主峰 = {ratio:.2f} → {text}")
    print(f"结果已写入 {out}")


if __name__ == "__main__":
    main()