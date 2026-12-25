"""生成 PPT 用的两张简化图：用户用例图（手绘风格，参考论文图 3-1）与调度闭环顺序图。"""

from __future__ import annotations

import math
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "ppt"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

USE_CASES = {
    # 名称: (cx, cy, 半宽, 半高)
    "查看站点状态": (32, 88, 15, 3.6),
    "生成调度方案": (32, 74, 15, 3.6),
    "下达调度单": (32, 60, 15, 3.6),
    "仿真回算调度效果": (32, 46, 15, 3.6),
    "预测时段净流入": (67, 92, 14, 3.6),
    "求解车辆路径": (67, 80, 14, 3.6),
    "导入骑行流水": (67, 67, 14, 3.6),
    "构建虚拟站点": (67, 55, 14, 3.6),
    "查看效果对比报表": (67, 43, 14, 3.6),
    "维护车辆与仓库": (67, 27, 14, 3.6),
    "管理用户与权限": (67, 15, 14, 3.6),
}

ACTORS = {
    "调度员": (8, 66, "right"),
    "调度智能体": (92, 86, "left"),
    "数据分析师": (92, 55, "left"),
    "系统管理员": (92, 21, "left"),
}

LINKS = [
    ("调度员", "查看站点状态"), ("调度员", "生成调度方案"), ("调度员", "下达调度单"),
    ("调度智能体", "预测时段净流入"), ("调度智能体", "求解车辆路径"),
    ("数据分析师", "导入骑行流水"), ("数据分析师", "构建虚拟站点"), ("数据分析师", "查看效果对比报表"),
    ("系统管理员", "维护车辆与仓库"), ("系统管理员", "管理用户与权限"),
]

INCLUDES = [
    ("生成调度方案", "预测时段净流入"),
    ("生成调度方案", "求解车辆路径"),
    ("下达调度单", "仿真回算调度效果"),
]


def ellipse_edge(name: str, px: float, py: float) -> tuple[float, float]:
    cx, cy, a, b = USE_CASES[name]
    dx, dy = (px - cx) / a, (py - cy) / b
    t = 1.0 / math.hypot(dx, dy)
    return cx + t * (px - cx), cy + t * (py - cy)


def draw_actor(ax, x: float, y: float, label: str, s: float = 0.6) -> None:
    ax.add_patch(Circle((x, y + 14 * s), 4.4 * s, fill=False, ec=INK, lw=1.2))
    ax.plot([x, x], [y + 9.6 * s, y - 8 * s], color=INK, lw=1.2)
    ax.plot([x - 8.5 * s, x + 9.5 * s], [y + 3.5 * s, y + 3.5 * s], color=INK, lw=1.2)
    ax.plot([x, x - 7.5 * s], [y - 8 * s, y - 21 * s], color=INK, lw=1.2)
    ax.plot([x, x + 7.5 * s], [y - 8 * s, y - 21 * s], color=INK, lw=1.2)
    ax.text(x, y - 28 * s, label, ha="center", va="top", fontsize=10.5, color=INK)


INK = "#1F2328"


def render_usecase() -> Path:
    fig, ax = plt.subplots(figsize=(5.6, 4.7), dpi=240)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)

    # 系统边界
    ax.add_patch(FancyBboxPatch((14, 7), 70, 89, boxstyle="round,pad=0,rounding_size=1.5",
                                fill=False, ec="#8A94A6", lw=1.0, ls=(0, (4, 2))))
    ax.text(16, 94.2, "共享单车智能调度系统", ha="left", va="top", fontsize=8.5, color="#667085")

    # 角色
    for name, (x, y, side) in ACTORS.items():
        draw_actor(ax, x, y, name)
        hand = (x + 9.5 * 0.6, y + 3.5 * 0.6) if side == "right" else (x - 8.5 * 0.6, y + 3.5 * 0.6)
        for uc, (cx, cy, a, b) in USE_CASES.items():
            if (name, uc) in LINKS:
                ex, ey = ellipse_edge(uc, *hand)
                ax.plot([hand[0], ex], [hand[1], ey], color=INK, lw=0.8, zorder=0)

    # 用例
    for uc, (cx, cy, a, b) in USE_CASES.items():
        ax.add_patch(Ellipse((cx, cy), 2 * a, 2 * b, fill=False, ec=INK, lw=1.15))
        ax.text(cx, cy, uc, ha="center", va="center", fontsize=10.2, color=INK)

    # «include» 虚线箭头
    for src, dst in INCLUDES:
        sx, sy, _, _ = USE_CASES[src]
        dx, dy, _, _ = USE_CASES[dst]
        if abs(sx - dx) < 1:  # 同列竖直
            p1 = (sx, sy - USE_CASES[src][3] - 0.3)
            p2 = (dx, dy + USE_CASES[dst][3] + 0.3)
            lx, ly = sx + 1.5, (p1[1] + p2[1]) / 2
            ha = "left"
        else:
            p1 = ellipse_edge(src, dx, dy)
            p2 = ellipse_edge(dst, sx, sy)
            # 两端各留一点空隙
            p1 = (p1[0] + 0.4, p1[1] - 0.4)
            p2 = (p2[0] - 0.6, p2[1] + 0.4)
            lx, ly = (p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 1.0
            ha = "center"
        ax.annotate("", xy=p2, xytext=p1,
                    arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.9, ls=(0, (4, 2)), mutation_scale=9))
        ax.text(lx, ly, "«include»", fontsize=6.6, color="#444444", ha=ha, va="center",
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))

    out = OUT / "usecase_simple.png"
    fig.savefig(out, dpi=240, facecolor="white")
    plt.close(fig)
    return out


PUML = r"""@startuml
scale 3
skinparam defaultFontName "Microsoft YaHei"
skinparam defaultFontSize 15
skinparam shadowing false
skinparam backgroundColor #FFFFFF
skinparam monochrome true
skinparam sequence {
  ArrowColor #333333
  ArrowFontColor #1B2430
  LifeLineBorderColor #9AA5B1
  ParticipantBackgroundColor #FFFFFF
  ParticipantBorderColor #333333
  ParticipantFontColor #1B2430
  DividerBackgroundColor #E7F1FD
  DividerBorderColor #C9CED6
  DividerFontColor #0F3E6E
  MessageAlign center
}
skinparam ParticipantPadding 6
skinparam BoxPadding 8

participant "调度员" as U
participant "调度服务" as S
participant "调度智能体" as A
participant "仓储与仿真" as R

U -> S : 选窗口，点“生成方案”
S -> A : 运行窗口（AM）
== 感知 ==
A -> R : 读库存 + 预测净流入
R --> A : 只读快照
== 决策 ==
A -> A : 遗传算法：60 种群 × 200 代
== 执行 ==
A -> R : 逐站取/放，回写库存
== 评估 ==
A -> R : 方案 vs 基线各仿真
R --> A : 改善率 100%，失衡 11→0
A --> U : 路线图 + 任务表 + 留痕
@enduml
"""


def render_sequence() -> Path:
    puml = OUT / "sequence_simple.puml"
    puml.write_text(PUML, encoding="utf-8")
    jar = ROOT / "tools" / "plantuml.jar"
    subprocess.run(
        ["java", "-Dfile.encoding=UTF-8", "-jar", str(jar), "-tpng", "-charset", "UTF-8", str(puml)],
        check=True,
        cwd=str(OUT),
    )
    return OUT / "sequence_simple.png"


if __name__ == "__main__":
    print(render_usecase())
    print(render_sequence())
