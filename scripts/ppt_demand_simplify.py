"""把“需求分析”页右栏精简为四行短清单，并缩短图注（就地修补当前桌面 PPT）。"""

from __future__ import annotations

import shutil
from pathlib import Path

from pptx import Presentation
from pptx.util import Inches

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ppt_demand_page import (  # noqa: E402
    BLUE, DARK, DESKTOP, ROOT, add_hair, add_text, find, set_text, text_of,
)

TITLE = "需求分析：1 个角色、7 项用例，13 条功能需求"
BLOCKS = [
    ("角色与用例", "调度员 1 个角色、7 项用例（报告完整版 11 用例、4 角色）"),
    ("功能需求 13 条", "数据 3 · 决策 4 · 评估 2 · 运维 4"),
    ("智能体需求 6 条 · 用户故事 6 条", "感知到降级六段，每条用户故事带验收条件"),
    ("非功能 6 条 · 明确不做", "性能、部署、可维护、安全、可移植、可用；不做支付、App、多车多仓"),
]


def main() -> None:
    prs = Presentation(str(DESKTOP))
    p5, p6 = prs.slides[4], prs.slides[5]

    # 标题与来源
    t = find(p5, lambda s: text_of(s).startswith("需求分析"))
    if t:
        set_text(t[0], TITLE)
    src = find(p5, lambda s: text_of(s).startswith("来源"))
    if src:
        set_text(src[0], "来源：第 4 章需求分析 4.3–4.6；完整版用例图见报告 5.2")

    # 清掉右栏旧内容（保留“② 需求清单”标签）
    for sh in list(p5.shapes):
        if sh.left is None or sh.left < Inches(6.4):
            continue
        if sh.has_text_frame and text_of(sh).startswith("②"):
            continue
        sh._element.getparent().remove(sh._element)

    x, wcol, y = 6.47, 6.24, 1.86
    for i, (head, line) in enumerate(BLOCKS):
        add_text(p5, x, y, wcol, 0.28, [head], 12, bold=True, color=BLUE)
        add_text(p5, x, y + 0.36, wcol, 0.28, [line], 11, color=DARK)
        y += 0.78
        if i < len(BLOCKS) - 1:
            add_hair(p5, x, y - 0.14, wcol)

    # P6 图注缩短
    cap = find(p6, lambda s: text_of(s).startswith("图 1"))
    if cap:
        set_text(cap[0], "图 1 顺序图：感知 → 决策 → 执行 → 评估，异常自动切贪心（-FALLBACK）")

    tmp = ROOT / "output" / "_tmp" / "ppt_13.pptx"
    prs.save(str(tmp))
    try:
        shutil.copyfile(str(tmp), str(DESKTOP))
        print("simplified ok")
    except PermissionError as exc:
        print("desktop busy:", exc)


if __name__ == "__main__":
    main()
