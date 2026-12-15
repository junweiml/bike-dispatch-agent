"""渲染用例图：手动布局，保证报告里图面干净。"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, FancyArrowPatch, Rectangle

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

W, H = 132, 92
UC_W, UC_H = 24.0, 8.4
BOUNDARY = (30.0, 6.0, 70.0, 82.0)
COL_LEFT, COL_RIGHT = 45.0, 85.0

USE_CASES = {
    "查看站点库存状态": (COL_LEFT, 69),
    "生成调度方案": (COL_LEFT, 58),
    "下达调度单": (COL_LEFT, 47),
    "处理故障报修": (COL_LEFT, 36),
    "维护车辆与仓库": (COL_LEFT, 25),
    "管理用户与权限": (COL_LEFT, 14),
    "导入骑行流水": (COL_RIGHT, 77),
    "构建虚拟站点与\n容量估计": (COL_RIGHT, 66),
    "预测时段净流入": (COL_RIGHT, 55),
    "求解车辆路径": (COL_RIGHT, 44),
    "仿真回算调度效果": (COL_RIGHT, 33),
}

ACTORS = {
    "调度员": (11, 52.5),
    "系统管理员": (11, 19.5),
    "数据分析师": (121, 74),
    "调度智能体\n（GA 求解器）": (121, 44),
}

LINKS = [
    ("调度员", "查看站点库存状态"),
    ("调度员", "生成调度方案"),
    ("调度员", "下达调度单"),
    ("调度员", "处理故障报修"),
    ("系统管理员", "维护车辆与仓库"),
    ("系统管理员", "管理用户与权限"),
    ("数据分析师", "导入骑行流水"),
    ("数据分析师", "构建虚拟站点与\n容量估计"),
    ("调度智能体\n（GA 求解器）", "预测时段净流入"),
    ("调度智能体\n（GA 求解器）", "求解车辆路径"),
    ("调度智能体\n（GA 求解器）", "仿真回算调度效果"),
]

INCLUDES = [
    ("生成调度方案", "预测时段净流入"),
    ("生成调度方案", "求解车辆路径"),
    ("下达调度单", "仿真回算调度效果"),
]


def edge_point(cx: float, cy: float, tx: float, ty: float,
               rx: float = UC_W / 2, ry: float = UC_H / 2) -> tuple[float, float]:
    dx, dy = tx - cx, ty - cy
    if dx == 0 and dy == 0:
        return cx, cy
    t = 1.0 / math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2)
    return cx + dx * t, cy + dy * t


def draw_actor(ax, x: float, y: float, label: str) -> None:
    lw = 1.15
    ax.add_patch(plt.Circle((x, y + 3.4), 1.15, fill=False, lw=lw, color="#2F2F2F"))
    ax.plot([x, x], [y + 2.25, y - 2.1], color="#2F2F2F", lw=lw)
    ax.plot([x - 2.3, x + 2.3], [y + 0.7, y + 0.7], color="#2F2F2F", lw=lw)
    ax.plot([x, x - 1.9], [y - 2.1, y - 4.8], color="#2F2F2F", lw=lw)
    ax.plot([x, x + 1.9], [y - 2.1, y - 4.8], color="#2F2F2F", lw=lw)
    ax.text(x, y - 5.7, label, ha="center", va="top", fontsize=10.5,
            linespacing=1.45, color="#1A1A1A")


def draw_use_case(ax, cx: float, cy: float, text: str) -> None:
    ax.add_patch(Ellipse((cx, cy), UC_W, UC_H, facecolor="#F2F7FD",
                         edgecolor="#3C6E9F", lw=1.15, zorder=2))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=8.8,
            linespacing=1.4, zorder=3, color="#12232E")


def main() -> None:
    fig, ax = plt.subplots(figsize=(13.2, 9.2))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")

    bx, by, bw, bh = BOUNDARY
    ax.add_patch(Rectangle((bx, by), bw, bh, fill=False, edgecolor="#3C6E9F",
                           lw=1.4, linestyle="-", zorder=1))
    ax.text(bx + bw / 2, by + bh - 3.2, "共享单车智能调度系统", ha="center",
            va="center", fontsize=12.5, color="#1F4E79", fontweight="bold")

    for name, (x, y) in ACTORS.items():
        draw_actor(ax, x, y, name)
    for name, (cx, cy) in USE_CASES.items():
        draw_use_case(ax, cx, cy, name)

    for actor, uc in LINKS:
        ax_x, ax_y = ACTORS[actor]
        cx, cy = USE_CASES[uc]
        px, py = edge_point(cx, cy, ax_x, ax_y)
        ax.plot([ax_x, px], [ax_y + 0.6, py], color="#5A5A5A", lw=0.9, zorder=1.5)

    for src, dst in INCLUDES:
        sx, sy = USE_CASES[src]
        dx, dy = USE_CASES[dst]
        sx, sy = edge_point(sx, sy, dx, dy)
        dx, dy = edge_point(dx, dy, sx, sy)
        ax.add_patch(FancyArrowPatch((sx, sy), (dx, dy), arrowstyle="-|>",
                                     mutation_scale=11, linestyle=(0, (4, 3)),
                                     color="#8C4A00", lw=1.0, zorder=1.6,
                                     shrinkA=0, shrinkB=0))
        mx, my = (sx + dx) / 2, (sy + dy) / 2
        ax.text(mx, my + 1.4, "«include»", ha="center", va="bottom",
                fontsize=8, color="#8C4A00", style="italic",
                bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none"})

    fig.tight_layout(pad=0.4)
    out = Path(__file__).resolve().parents[1] / "docs" / "img" / "用例图.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"已输出 {out}")


if __name__ == "__main__":
    main()