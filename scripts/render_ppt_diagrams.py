"""生成 PPT 用的两张简化图：用户用例图（手绘风格，参考论文图 3-1）与调度闭环顺序图。"""

from __future__ import annotations

import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Ellipse

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "ppt"
OUT.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False

USE_CASES = [
    "查看站点态势",
    "生成调度方案",
    "下达调度单",
    "查看方案对比",
    "回放方案历史",
    "切换降级策略",
    "导入真实数据",
]


def render_usecase() -> Path:
    fig, ax = plt.subplots(figsize=(5.6, 4.7), dpi=240)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)

    ink = "#1F2328"
    # 角色：火柴人，右手侧为连线起点
    cx, cy = 12.0, 52.0
    ax.add_patch(Circle((cx, cy + 14), 4.4, fill=False, ec=ink, lw=1.3))
    ax.plot([cx, cx], [cy + 9.6, cy - 8], color=ink, lw=1.3)
    ax.plot([cx - 8.5, cx + 9.5], [cy + 3.5, cy + 3.5], color=ink, lw=1.3)
    ax.plot([cx, cx - 7.5], [cy - 8, cy - 21], color=ink, lw=1.3)
    ax.plot([cx, cx + 7.5], [cy - 8, cy - 21], color=ink, lw=1.3)
    ax.text(cx, cy - 27.5, "调度员", ha="center", va="center", fontsize=11.5, color=ink)

    hand = (cx + 9.5, cy + 3.5)
    n = len(USE_CASES)
    top, bottom = 91.0, 13.0
    step = (top - bottom) / (n - 1)
    ec_x, ec_w, ec_h = 62.0, 64.0, 10.6
    for i, name in enumerate(USE_CASES):
        ey = top - i * step
        ax.add_patch(Ellipse((ec_x, ey), ec_w, ec_h, fill=False, ec=ink, lw=1.25))
        ax.plot([hand[0], ec_x - ec_w / 2 + 0.6], [hand[1], ey], color=ink, lw=0.95, zorder=0)
        ax.text(ec_x, ey, name, ha="center", va="center", fontsize=11.5, color=ink)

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
