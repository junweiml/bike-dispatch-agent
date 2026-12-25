"""拆页：第 4 页“需求分析”（四张需求卡片）、第 5 页“用户用例图”（整页大图 + 读图要点）；去掉目录页，总页数保持 13。"""

from __future__ import annotations

import copy
import re
import shutil
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ppt_demand_page import (  # noqa: E402
    BLUE, DARK, DESKTOP, GRAY, ROOT, add_text, find, set_text, text_of,
)

USECASE = ROOT / "output" / "ppt" / "usecase_simple.png"

DEMAND_TITLE = "需求分析：13 条功能需求、6 条智能体需求，范围只减不增"
USECASE_TITLE = "用户用例图：一个调度员，七项用例"

CARDS = [
    ("角色与用例（4 角色 · 11 用例）", [
        "· 调度员：看状态、出方案、下达、报修",
        "· 数据分析师：导数据、建站点、看效果",
        "· 系统管理员：车辆仓库、用户与权限；智能体：预测、求解、回算",
        "· 3 条 «include»：生成方案必含预测与求解，下达必含回算",
    ]),
    ("功能需求 13 条（数据 3 · 决策 4 · 评估 2 · 运维 4）", [
        "· 数据：导入清洗、虚拟站点构建、站点状态视图",
        "· 决策：需求预测、方案生成、方案可视化、下单执行",
        "· 评估：仿真回算、效果对比报表",
        "· 运维：车辆仓库、订单查询、故障报修、用户权限",
    ]),
    ("智能体需求 6 条 · 用户故事 6 条", [
        "· AR-01~06：感知、决策、执行、评估、可解释、退化降级",
        "· 每条写清输入、动作与留痕，异常必降级",
        "· US-01~06 带验收条件：1 秒内返回、11 站 28 台、降级留痕",
    ]),
    ("非功能 6 条 · 明确不做", [
        "· 性能：10 万行导入 ≤3 分钟、求解 ≤10 秒、接口 ≤2 秒",
        "· 实测：求解 230 ms、接口一次调度 320 ms",
        "· 部署一键、分层可维护、密码哈希、方言可移植、失败给原因",
        "· 不做：支付、用户端 App、多车多仓、登录鉴权",
    ]),
]

READING = [
    "· 七个用例就是一条操作链：看态势 → 生成方案 → 下达调度单 → 看对比 → 回放历史，再加切换降级与导入数据",
    "· 生成方案是核心：一次触发，内部走完感知、决策、执行、评估四段",
    "· 完整版在报告 5.2：11 个用例、4 个角色，3 条 «include» 串起预测、求解、回算",
    "· 结论：系统对调度员只承诺这七件事，范围收得很紧",
]


def clone(src, dst):
    el = copy.deepcopy(src._element)
    dst.shapes._spTree.append(el)
    return dst.shapes[-1]


def parts(slide):
    """从内容页上取出可复用的页眉/标题/分隔线/页码/章节标签。"""
    pagenum = next(sh for sh in slide.shapes if sh.has_text_frame and re.fullmatch(r"\d\d\s*/\s*\d\d", text_of(sh)))
    tagtext = next(sh for sh in slide.shapes if sh.has_text_frame and sh.left > Inches(11) and sh.top < Inches(0.6) and text_of(sh))
    tagrect = next(sh for sh in slide.shapes if sh.shape_type == 1 and sh.left > Inches(11) and sh.top < Inches(0.6))
    lines = [sh for sh in slide.shapes if sh.shape_type == 9 and sh.width > Inches(10)]
    return {
        "header": next(sh for sh in slide.shapes if sh.name == "TextBox 1"),
        "title": next(sh for sh in slide.shapes if sh.name == "TextBox 2"),
        "lines": lines,
        "pagenum": pagenum,
        "tagtext": tagtext,
        "tagrect": tagrect,
    }


def add_card(slide, x, y, w, h, head, lines):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = RGBColor(0xF3, 0xF6, 0xFB)
    card.line.color.rgb = RGBColor(0xDA, 0xDE, 0xE3)
    card.line.width = Pt(0.75)
    card.shadow.inherit = False
    try:
        card.adjustments[0] = 0.05
    except Exception:
        pass
    card.text_frame.text = ""
    add_text(slide, x + 0.24, y + 0.16, w - 0.48, 0.30, [head], 12, bold=True, color=BLUE)
    add_text(slide, x + 0.24, y + 0.58, w - 0.48, h - 0.72, lines, 10.5, color=DARK, space=1.18)


def main() -> None:
    prs = Presentation(str(DESKTOP))

    # 1) 去掉目录页
    toc = next(i for i, s in enumerate(prs.slides) if any(text_of(sh) == "目录" for sh in s.shapes))
    sld_ids = prs.slides._sldIdLst
    el = list(sld_ids)[toc]
    rid = el.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
    sld_ids.remove(el)
    prs.part.drop_rel(rid)
    # 先落盘再重开，避免删除+新增在同一会话里复用同名 slide 部件
    tmp_a = ROOT / 'output' / '_tmp' / 'ppt_a.pptx'
    prs.save(str(tmp_a))
    prs = Presentation(str(tmp_a))
    sld_ids = prs.slides._sldIdLst

    demand = next(s for s in prs.slides if any(text_of(sh).startswith("需求分析：") for sh in s.shapes))
    arch = next(s for s in prs.slides if any(text_of(sh).startswith("四层架构") for sh in s.shapes))
    P = parts(arch)

    # 2) 新建“用户用例图”页
    uc = prs.slides.add_slide(arch.slide_layout)
    for k in ("header", "title"):
        clone(P[k], uc)
    for ln in P["lines"]:
        clone(ln, uc)
    clone(P["pagenum"], uc)
    clone(P["tagrect"], uc)
    set_text(clone(P["tagtext"], uc), "01 问题与路线")
    set_text(find(uc, lambda s: s.name == "TextBox 2")[0], USECASE_TITLE)
    add_text(uc, 0.62, 6.96, 9.80, 0.26,
             ["来源：第 4 章需求分析 4.7 用例模型、第 5 章 UML 建模 5.2 用例图"], 9, color=GRAY)

    add_text(uc, 0.62, 1.42, 5.60, 0.30, ["用户用例图（调度员视角，简化版）"], 12, bold=True, color=BLUE)
    iw, ih = Image.open(USECASE).size
    h = 4.66
    w = h * iw / ih
    uc.shapes.add_picture(str(USECASE), Inches(0.62 + (5.60 - w) / 2), Inches(1.78), Inches(w), Inches(h))
    add_text(uc, 0.62, 6.48, 5.60, 0.26,
             ["图 1 用户用例图：7 项用例覆盖看、算、下、比、查、降级、导数据"],
             9.5, color=GRAY, align=PP_ALIGN.CENTER)

    add_text(uc, 6.55, 1.42, 6.16, 0.30, ["怎么读这张图"], 12, bold=True, color=BLUE)
    add_text(uc, 6.55, 1.88, 6.16, 2.80, READING, 11, color=DARK, space=1.3)

    ids = list(sld_ids)
    sld_ids.remove(ids[-1])
    sld_ids.insert(4, ids[-1])

    # 3) “需求分析”页：删掉用例图/右栏清单，补回页码与标签，改成四张卡片
    for sh in list(demand.shapes):
        if sh.shape_type == 13:
            sh._element.getparent().remove(sh._element)
            continue
        txt = text_of(sh)
        if txt.startswith("①") or txt.startswith("②") or txt.startswith("图 1"):
            sh._element.getparent().remove(sh._element)
            continue
        if sh.shape_type == 9 and sh.width is not None and sh.width < Inches(6.5):
            sh._element.getparent().remove(sh._element)
            continue
        if sh.shape_type not in (9, 1) and sh.left is not None and sh.left >= Inches(6.4):
            if not re.fullmatch(r"\d\d\s*/\s*\d\d", txt) and txt != "01 问题与路线":
                sh._element.getparent().remove(sh._element)

    if not any(sh.has_text_frame and re.fullmatch(r"\d\d\s*/\s*\d\d", text_of(sh)) for sh in demand.shapes):
        clone(P["pagenum"], demand)
    if not any(text_of(sh) == "01 问题与路线" for sh in demand.shapes):
        clone(P["tagrect"], demand)
        set_text(clone(P["tagtext"], demand), "01 问题与路线")

    set_text(find(demand, lambda s: s.name == "TextBox 2")[0], DEMAND_TITLE)
    set_text(find(demand, lambda s: text_of(s).startswith("来源"))[0],
             "来源：第 4 章需求分析 4.2 角色、4.3 功能需求、4.4 用户故事、4.5 智能体需求、4.6 非功能需求")

    for (head, lines), (cx, cy) in zip(CARDS, [(0.62, 1.46), (6.79, 1.46), (0.62, 3.96), (6.79, 3.96)]):
        add_card(demand, cx, cy, 5.92, 2.36, head, lines)

    # 4) 统一页码
    total = len(prs.slides)
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.has_text_frame and re.fullmatch(r"\d{2}\s*/\s*\d{2}", text_of(sh)):
                set_text(sh, f"{i:02d} / {total}")

    tmp = ROOT / "output" / "_tmp" / "ppt_13.pptx"
    prs.save(str(tmp))
    try:
        shutil.copyfile(str(tmp), str(DESKTOP))
        print("ok, slides:", total)
    except PermissionError as exc:
        print("desktop busy:", exc)


if __name__ == "__main__":
    main()
