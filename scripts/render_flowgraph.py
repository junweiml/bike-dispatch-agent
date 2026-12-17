"""绘制 GeneticPlanner._decode 的程序流图（白盒测试用）。

节点 1-11 与正文 11.x 节的边表、环形复杂度 V(G)=E-N+2=6、独立路径一一对应。
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "img" / "流程图-决策解码.png"

BRAND = "#0f3e6e"
LINE = "#4a4a4a"
FILL_D = "#e7f1fd"
FILL_R = "#f7fafc"

NODES = {
    1: ("start", 5.0, 9.55, "1  开始"),
    2: ("diamond", 5.0, 8.35, "2  load > 0 ?"),
    3: ("rect", 7.75, 8.35, "3  pickup(load)"),
    4: ("diamond", 5.0, 6.75, "4  还有下一站 ?"),
    5: ("diamond", 3.55, 5.05, "5  deficit > 0 ?"),
    6: ("diamond", 1.65, 3.50, "6  give > 0 ?"),
    7: ("rect", 1.35, 1.95, "7  drop(give)\n记录 DROP"),
    8: ("diamond", 7.65, 5.05, "8  surplus > 0 且\nfree_space > 0 ?"),
    9: ("rect", 9.45, 3.50, "9  pickup(take)\n记录 PICK"),
    10: ("rect", 5.0, 1.95, "10  benefit=Σquantity\nobjective=benefit−0.05×distance"),
    11: ("start", 5.0, 0.55, "11  return PathSolution"),
}

EDGES = [
    (1, 2, "", 0.0, None),
    (2, 3, "T", 0.0, (6.05, 8.56)),
    (2, 4, "F", 0.0, (5.18, 7.55)),
    (3, 4, "", 0.0, None),
    (4, 5, "T", 0.0, (5.18, 5.95)),
    (4, 10, "F 遍历结束", 0.0, (5.16, 3.00)),
    (5, 6, "T", 0.0, (2.45, 4.50)),
    (5, 8, "F", 0.0, (5.55, 5.26)),
    (6, 7, "T", 0.0, (1.82, 2.78)),
    (6, 4, "F", 0.36, (2.75, 5.85)),
    (7, 4, "continue", 0.24, (1.52, 4.42)),
    (8, 9, "T", 0.0, (8.62, 4.52)),
    (8, 4, "F", -0.30, (7.25, 6.10)),
    (9, 4, "continue", -0.40, (8.35, 5.98)),
    (10, 11, "", 0.0, None),
]


def geom(node_id):
    kind, x, y, text = NODES[node_id]
    if kind == "start":
        return x, y, 1.38, 0.36
    if kind == "rect":
        lines = text.count("\n") + 1
        h = 0.44 + 0.22 * (lines - 1)
        w = max(2.0, 0.105 * max(len(s) for s in text.split("\n")) + 0.6)
        return x, y, w / 2, h / 2
    if "surplus" in text:
        return x, y, 1.2, 0.60
    if "deficit" in text:
        return x, y, 1.12, 0.54
    return x, y, 1.05, 0.52


def boundary(node_id, tx, ty, pad=0.02):
    x, y, rx, ry = geom(node_id)
    dx, dy = tx - x, ty - y
    length = math.hypot(dx, dy) or 1.0
    ux, uy = dx / length, dy / length
    scale = 1.0 / math.sqrt((ux / rx) ** 2 + (uy / ry) ** 2)
    return x + ux * scale * (1 + pad), y + uy * scale * (1 + pad)


def draw_node(ax, node_id):
    kind, x, y, text = NODES[node_id]
    _, _, rx, ry = geom(node_id)
    if kind == "start":
        ax.add_patch(FancyBboxPatch((x - rx, y - ry), 2 * rx, 2 * ry,
                                    boxstyle=f"round,pad=0.01,rounding_size={ry}",
                                    facecolor=FILL_D, edgecolor=BRAND, linewidth=1.4, zorder=3))
    elif kind == "rect":
        ax.add_patch(FancyBboxPatch((x - rx, y - ry), 2 * rx, 2 * ry,
                                    boxstyle="round,pad=0.01,rounding_size=0.08",
                                    facecolor=FILL_R, edgecolor=BRAND, linewidth=1.3, zorder=3))
    else:
        pts = [(x, y + ry), (x + rx, y), (x, y - ry), (x - rx, y)]
        ax.add_patch(Polygon(pts, closed=True, facecolor=FILL_D, edgecolor=BRAND,
                             linewidth=1.3, zorder=3))
    ax.text(x, y, text, ha="center", va="center", fontsize=9.2, color="#1b2430", zorder=5)


def main() -> None:
    fig, ax = plt.subplots(figsize=(9.8, 7.3), dpi=200)
    ax.set_xlim(0, 11.0)
    ax.set_ylim(0.15, 10.05)
    ax.axis("off")
    for node_id in NODES:
        draw_node(ax, node_id)
    for src, dst, label, rad, label_pos in EDGES:
        x1, y1 = geom(src)[:2]
        x2, y2 = geom(dst)[:2]
        sx, sy = boundary(src, x2, y2)
        ex, ey = boundary(dst, x1, y1)
        arrow = FancyArrowPatch((sx, sy), (ex, ey), connectionstyle=f"arc3,rad={rad}",
                                arrowstyle="-|>", mutation_scale=12, linewidth=1.2,
                                color=LINE, shrinkA=2, shrinkB=2, zorder=2)
        ax.add_patch(arrow)
        if label and label_pos:
            ax.text(label_pos[0], label_pos[1], label, fontsize=8.4, color="#333333",
                    ha="left", va="center",
                    bbox=dict(boxstyle="round,pad=0.12", facecolor="white", edgecolor="none", alpha=0.9))
    ax.text(0.1, 0.25, "节点 N=11，边 E=15，环形复杂度 V(G)=E−N+2=6；T/F 为分支取值，continue 回到循环头。",
            fontsize=8.6, color="#555555")
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    plt.close(fig)
    print("saved", OUT)


if __name__ == "__main__":
    main()
