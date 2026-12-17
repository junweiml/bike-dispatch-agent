# -*- coding: utf-8 -*-
"""生成答辩 PPT（12 页，16:9），内嵌 27 秒演示视频。"""

from __future__ import annotations

from pathlib import Path

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt
from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output" / "报告" / "软件工程大作业-共享单车智能调度.pptx"
UI_IMG = ROOT / "output" / "ui" / "console_after_view.png"
MAP_IMG = ROOT / "output" / "ui" / "map_route.png"
CONV_IMG = ROOT / "output" / "real" / "ga_convergence.png"
SEEDS_IMG = ROOT / "output" / "real" / "ga_seeds.png"
VIDEO = ROOT / "output" / "答辩" / "演示视频-共享单车智能调度（27秒）.mp4"
POSTER = ROOT / "output" / "答辩" / "video_check" / "frame_005.jpg"

FONT = "微软雅黑"
INK = RGBColor(0x1B, 0x24, 0x30)
BRAND = RGBColor(0x0F, 0x3E, 0x6E)
BRAND2 = RGBColor(0x2F, 0x6F, 0xED)
ACCENT = RGBColor(0x99, 0x0F, 0x3D)
MUTED = RGBColor(0x66, 0x70, 0x85)
LINE = RGBColor(0xDA, 0xDE, 0xE3)
LIGHT = RGBColor(0xE7, 0xF1, 0xFD)
LIGHT2 = RGBColor(0xF3, 0xF6, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x2F, 0x9E, 0x62)
WARN = RGBColor(0xD9, 0x83, 0x24)
TOTAL = 12


def set_font(run, size=14, bold=False, color=INK, name=FONT):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rPr.find(qn(tag))
        if el is None:
            el = etree.SubElement(rPr, qn(tag))
        el.set("typeface", name)


def text(slide, x, y, w, h, lines, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP,
         line_spacing=1.15, margins=(0.0, 0.0, 0.0, 0.0)):
    """lines: list of (text, size, bold, color, space_after_pt)"""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    tf.vertical_anchor = anchor
    for i, item in enumerate(lines):
        txt, size, bold, color = item[:4]
        space_after = item[4] if len(item) > 4 else 0
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        r = p.add_run()
        r.text = txt
        set_font(r, size, bold, color)
    return box


def rect(slide, x, y, w, h, fill=None, line=None, line_w=1.0, shape=MSO_SHAPE.ROUNDED_RECTANGLE,
         radius=0.08, dash=None):
    shp = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.shadow.inherit = False
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_w)
        if dash:
            shp.line.dash_style = dash
    shp.text_frame.text = ""
    return shp


def hline(slide, x1, y1, x2, y2, color=LINE, width=1.0):
    conn = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    return conn


def content_slide(prs, title, source, page):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    text(slide, 0.62, 0.26, 9.0, 0.26, [("2026-2027 学年第一学期 · 软件工程课程设计", 10, False, MUTED)])
    text(slide, 0.62, 0.52, 12.1, 0.62, [(title, 24, True, INK)], line_spacing=1.05)
    hline(slide, 0.62, 1.26, 12.71, 1.26, LINE, 1.0)
    hline(slide, 0.62, 6.86, 12.71, 6.86, LINE, 1.0)
    text(slide, 0.62, 6.96, 9.8, 0.26, [(source, 9, False, MUTED)])
    text(slide, 11.2, 6.96, 1.51, 0.26, [(f"{page:02d} / {TOTAL:02d}", 9, False, MUTED)], align=PP_ALIGN.RIGHT)
    return slide


def set_notes(slide, lines):
    slide.notes_slide.notes_text_frame.text = "\n".join(lines)


def style_table(table, col_widths, header_fill=LIGHT, font_size=10.5, row_h=0.36):
    for i, w in enumerate(col_widths):
        table.columns[i].width = Inches(w)
    for row in table.rows:
        row.height = Inches(row_h)
        for cell in row.cells:
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.03)
            cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tcPr = cell._tc.get_or_add_tcPr()
            for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                for el in tcPr.findall(qn(tag)):
                    tcPr.remove(el)
                ln = etree.SubElement(tcPr, qn(tag))
                ln.set("w", str(int(0.75 * 12700)))
                ln.set("cap", "flat")
                ln.set("cmpd", "sng")
                ln.set("algn", "ctr")
                sf = etree.SubElement(ln, qn("a:solidFill"))
                clr = etree.SubElement(sf, qn("a:srgbClr"))
                clr.set("val", "DAE3F0" if tag in ("a:lnT", "a:lnB") else "EEF2F8")


def fill_table(table, rows, col_widths, header=True, font_size=10.5, row_h=0.36,
               header_fill=LIGHT, align_right_from=None):
    style_table(table, col_widths, header_fill, font_size, row_h)
    for ri, row in enumerate(rows):
        for ci, value in enumerate(row):
            cell = table.cell(ri, ci)
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if (header and ri == 0) else WHITE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if (header and ri == 0) or ci == 0 else PP_ALIGN.LEFT
            if align_right_from is not None and ci >= align_right_from:
                p.alignment = PP_ALIGN.RIGHT
            r = p.add_run()
            r.text = str(value)
            set_font(r, font_size, bold=(header and ri == 0), color=BRAND if (header and ri == 0) else INK)


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # ---------------- 01 封面 ----------------
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rect(slide, 8.55, 0, 4.783, 7.5, fill=LIGHT2, shape=MSO_SHAPE.RECTANGLE)
    # 4×5 装饰网格
    gx, gy, cell, gap = 9.15, 1.15, 0.62, 0.16
    accents = {1: ACCENT, 6: BRAND2, 8: ACCENT, 11: BRAND, 14: ACCENT, 17: BRAND2}
    for r in range(4):
        for c in range(5):
            idx = r * 5 + c
            fill = accents.get(idx, WHITE)
            rect(slide, gx + c * (cell + gap), gy + r * (cell + gap), cell, cell, fill=fill,
                 line=LINE, line_w=0.75, radius=0.18)
    text(slide, gx, 4.55, 3.9, 0.3, [("20 个虚拟站点 · 4×5 连片街区 · 273 个桩位", 11, False, MUTED)])
    text(slide, gx, 5.15, 3.9, 1.2, [("102,242", 30, True, BRAND), ("条真实订单，31 天，3 个调度窗口", 11, False, MUTED)])

    text(slide, 0.8, 0.72, 7.2, 0.3, [("2026-2027 学年第一学期 · 软件工程课程设计", 11, False, MUTED)])
    text(slide, 0.8, 1.45, 7.4, 1.1, [("共享单车智能调度系统", 40, True, INK)], line_spacing=1.0)
    text(slide, 0.8, 2.62, 7.2, 0.9, [("感知—决策—执行—评估", 20, True, BRAND), ("的智能体调度闭环", 20, True, BRAND)])
    hline(slide, 0.8, 3.72, 4.0, 3.72, BRAND, 2.0)
    text(slide, 0.8, 3.98, 7.2, 0.34, [("小组成员：黄俊伟（组长）", 15, True, INK)])
    text(slide, 0.8, 4.42, 7.2, 0.3, [("学号：202400203131 · 数据科学与大数据技术 2024 级", 12.5, False, MUTED)])
    text(slide, 0.8, 4.82, 7.2, 0.3, [("指导教师：周小林 · 2026 年 12 月", 12.5, False, MUTED)])
    set_notes(slide, [
        "各位老师好，我是数据科学与大数据技术 2024 级的黄俊伟，本次汇报的是共享单车智能调度系统。",
        "它不是一张路线图，而是一套能感知、能决策、能执行、还能回算效果的智能体闭环。",
        "系统建立在摩拜上海 2016 年 8 月的 102,242 条真实订单上，切成 20 个连片站点。",
        "下面按问题、全生命周期、算法、工程与评估的顺序展开。",
    ])

    # ---------------- 02 问题与数据 ----------------
    slide = content_slide(prs, "潮汐失衡让早晚高峰同时出现缺车与满站", "来源：第 4 章需求分析、第 6 章数据库设计；摩拜上海 2016-08 公开数据", 2)
    blocks = [
        ("早高峰：住宅区被骑空", "站点库存跌破容量的 35%，用户借不到车。", ACCENT),
        ("晚高峰：商业区被停满", "站点库存超过容量的 75%，用户还不回车。", WARN),
        ("人工调度：看不清、算不准、验不了", "巡检靠经验，缺一条从缺口识别到效果验证的可复现链路。", BRAND),
    ]
    y = 1.62
    for head, body, color in blocks:
        rect(slide, 0.62, y, 0.08, 1.05, fill=color, shape=MSO_SHAPE.RECTANGLE)
        text(slide, 0.88, y - 0.02, 5.5, 0.34, [(head, 16, True, INK)])
        text(slide, 0.88, y + 0.38, 5.5, 0.6, [(body, 12, False, MUTED)])
        y += 1.42
    rect(slide, 6.85, 1.55, 5.86, 4.95, fill=LIGHT2, line=LINE, line_w=1.0, radius=0.04)
    text(slide, 7.15, 1.75, 5.2, 0.34, [("本次演示的真实底座", 15, True, BRAND)])
    stats = [
        ("102,242 条 · 31 天", "摩拜上海 2016 年 8 月有效订单（清洗剔除 0.12%）"),
        ("20 站 · 273 桩位", "0.01 度网格切出的 4×5 连片街区（A1–D5）"),
        ("1 仓 · 1 车 · 载重 20", "单仓出发，中途不补货；仓库库存 40 台"),
        ("3 个调度窗口", "07:00 / 12:00 / 17:00，午间净位移为主峰的 0.52 倍"),
    ]
    yy = 2.28
    for big, small in stats:
        text(slide, 7.15, yy, 5.2, 0.34, [(big, 16, True, INK)])
        text(slide, 7.15, yy + 0.34, 5.2, 0.4, [(small, 10.5, False, MUTED)])
        yy += 0.98
    set_notes(slide, [
        "共享单车的潮汐失衡：早高峰住宅区被骑空，晚高峰商业区被停满。",
        "人工调度的问题是看不清、算不准、验不了，缺一条可复现的闭环链路。",
        "系统用摩拜上海 2016 年 8 月的 102,242 条真实订单，切出 4×5 的 20 个网格站点、273 个桩位。",
        "约束是一仓一车、载重 20、每天三个窗口，这是后面所有设计的边界。",
    ])

    # ---------------- 03 全生命周期 ----------------
    slide = content_slide(prs, "一条闭环走完需求 → 建模 → 编码 → 测试 → 部署", "来源：第 4–12 章；老师 12 月 10 日补充要求：报告细化体现五段展开", 3)
    phases = [
        ("01", "需求分析", ["13 条功能需求 + 6 条智能体需求", "6 条用户故事与验收条件", "明确不做：支付、App、多车多仓"], "范围收敛到 1 仓 1 车 20 站", BRAND),
        ("02", "建模", ["用例图 + 2 张类图 + 顺序图", "12 张表、ER 图与三层数据模型", "四层架构 + 6 个设计模式"], "需求—用例—类—表可追溯", BRAND2),
        ("03", "编码", ["Python 3.13：应用 1,780 行 + 脚本测试 3,250 行", "10 个 REST 接口，四层分层", "单页原生 JS 控制台（SVG）"], "领域层 0 SQL，可脱离框架测试", ACCENT),
        ("04", "测试", ["20 条用例全部通过，覆盖率 89%", "白盒 V(G)=6、黑盒等价类 + 边界值", "155 次调度 100% 可行"], "6 个缺陷全部留痕修复", WARN),
        ("05", "部署", ["Docker Compose 一键启动", "首次启动落库 10.2 万条订单", "健康检查 + README 一键命令"], "从空库到可演示约 1 秒", GREEN),
    ]
    x = 0.62
    col_w, gap = 2.29, 0.15
    for num, name, items, metric, color in phases:
        rect(slide, x, 1.55, col_w, 4.95, fill=WHITE, line=LINE, line_w=1.0, radius=0.05)
        rect(slide, x, 1.55, col_w, 0.72, fill=color, line=None, radius=0.08)
        text(slide, x + 0.16, 1.63, 0.5, 0.4, [(num, 14, True, WHITE)])
        text(slide, x + 0.62, 1.64, 1.6, 0.4, [(name, 15, True, WHITE)])
        yy = 2.48
        for item in items:
            text(slide, x + 0.16, yy, col_w - 0.3, 0.7, [("· " + item, 10.5, False, INK)], line_spacing=1.15)
            yy += 0.78
        hline(slide, x + 0.16, 5.62, x + col_w - 0.16, 5.62, LINE, 0.75)
        text(slide, x + 0.16, 5.75, col_w - 0.28, 0.62, [(metric, 10.5, True, color)], line_spacing=1.12)
        x += col_w + gap
    set_notes(slide, [
        "这一页回应课程对完整生命周期的要求：需求、建模、编码、测试、部署五段各有可验证的产物。",
        "需求阶段用 6 条用户故事和明确不做清单收敛范围；建模阶段三张 UML 图加 12 张表的三层模型。",
        "编码是四层架构、10 个接口和原生 SVG 控制台；测试是 20 条用例、89% 行覆盖率和白盒黑盒设计。",
        "部署是一条 docker compose 命令，首次启动自动落库 10.2 万条订单。",
    ])

    # ---------------- 04 架构与闭环 ----------------
    slide = content_slide(prs, "四层架构把决策关进可替换的组件", "来源：第 7 章架构设计、第 16 章智能体设计", 4)
    layers = [
        ("接口层", "FastAPI · 10 个 REST 接口 · Swagger", LIGHT),
        ("应用层", "调度服务、站点服务 · 用例编排", LIGHT),
        ("领域与智能体层", "实体与规则 · 感知—决策—执行—评估", LIGHT),
        ("基础设施层", "SQLite 仓储 · 演示数据 · 快照载入", LIGHT),
    ]
    yy = 1.62
    for name, desc, fill in layers:
        rect(slide, 0.62, yy, 6.3, 0.98, fill=fill, line=RGBColor(0xC9, 0xD8, 0xF2), line_w=1.0, radius=0.08)
        text(slide, 0.9, yy + 0.12, 2.4, 0.34, [(name, 15, True, BRAND)])
        text(slide, 0.9, yy + 0.52, 5.8, 0.34, [(desc, 11, False, MUTED)])
        if yy < 5.3:
            text(slide, 3.55, yy + 0.94, 0.5, 0.3, [("↓", 13, True, MUTED)])
        yy += 1.24
    text(slide, 0.62, 6.35, 6.3, 0.3, [("依赖单向：接口 → 应用 → 领域与智能体；基础设施实现领域协议", 10, False, MUTED)])

    rect(slide, 7.3, 1.55, 5.41, 4.95, fill=LIGHT2, line=LINE, line_w=1.0, radius=0.04)
    text(slide, 7.6, 1.74, 4.8, 0.32, [("智能体的四段闭环", 15, True, BRAND)])
    steps = [
        ("感知", "读取 20 站库存、容量与预测，拼成只读快照"),
        ("决策", "遗传算法搜索访问顺序与出库装载量"),
        ("执行", "按序生成任务，回写库存与载重，余载归仓"),
        ("评估", "基于执行前快照推演失衡，计算改善率并留痕"),
    ]
    yy = 2.28
    for i, (name, desc) in enumerate(steps, 1):
        rect(slide, 7.6, yy, 0.46, 0.46, fill=BRAND, line=None, shape=MSO_SHAPE.OVAL)
        text(slide, 7.6, yy + 0.06, 0.46, 0.32, [(str(i), 12, True, WHITE)], align=PP_ALIGN.CENTER)
        text(slide, 8.2, yy - 0.02, 4.2, 0.3, [(name, 13, True, INK)])
        text(slide, 8.2, yy + 0.3, 4.3, 0.42, [(desc, 10, False, MUTED)])
        yy += 0.98
    rect(slide, 7.6, 6.02, 4.8, 0.36, fill=RGBColor(0xFB, 0xE8, 0xEF), line=None, radius=0.2)
    text(slide, 7.6, 6.07, 4.8, 0.28, [("求解异常 → 自动切贪心，方案标记 -FALLBACK", 10.5, True, ACCENT)], align=PP_ALIGN.CENTER)
    set_notes(slide, [
        "架构分四层，依赖单向向下，领域层不知道数据库，智能体不知道 HTTP。",
        "智能体对外只有一个入口 run，内部四段各管一段：感知拼快照，决策用遗传算法，执行写库，评估推演。",
        "决策不写库、执行才写库，这是避免半成品数据的关键约束。",
        "如果求解器异常，自动降级为贪心并留下 FALLBACK 标记，业务不中断。",
    ])

    # ---------------- 05 算法与收敛 ----------------
    slide = content_slide(prs, "把访问顺序和装载量一起编码，让搜索天然可行", "来源：第 16 章智能体设计；参数见 app/config.py", 5)
    cards = [
        ("编码", "染色体 = 20 站访问顺序 + 出库装载量（0~20）"),
        ("解码", "逐站判断取/放，载重与容量当场校验，非法即跳过"),
        ("进化", "种群 60、迭代 200、OX 交叉、交换变异、精英 2"),
        ("降级", "异常或超时切贪心，标记 -FALLBACK，业务不中断"),
    ]
    x = 0.62
    for i, (name, desc) in enumerate(cards, 1):
        rect(slide, x, 1.55, 2.92, 1.72, fill=WHITE, line=LINE, line_w=1.0, radius=0.06)
        text(slide, x + 0.18, 1.66, 0.5, 0.3, [(f"0{i}", 11, True, BRAND2)])
        text(slide, x + 0.18, 1.96, 2.5, 0.34, [(name, 15, True, INK)])
        text(slide, x + 0.18, 2.36, 2.58, 0.8, [(desc, 10, False, MUTED)], line_spacing=1.12)
        x += 3.05
    rect(slide, 0.62, 3.5, 6.05, 0.52, fill=LIGHT, line=None, radius=0.2)
    text(slide, 0.62, 3.6, 6.05, 0.34, [("适应度 = 有效搬运量 − 0.05 × 站间里程", 13, True, BRAND)], align=PP_ALIGN.CENTER)
    text(slide, 0.62, 4.22, 6.0, 0.9, [
        ("装载量也是决策变量：半载出发才保留收放混合的可能，", 11, False, INK),
        ("真实数据下最优解通常装 10~16 台；仓库库存是软约束，其余为硬约束。", 11, False, INK),
    ], line_spacing=1.3)
    text(slide, 0.62, 5.25, 6.0, 0.34, [("收敛与稳定性（真实快照 2016-08-17 17:00）", 12, True, BRAND)])
    text(slide, 0.62, 5.62, 6.0, 1.0, [
        ("· 第 0 代最优 26.91 / 平均 20.67 → 第 200 代 27.42 / 26.87", 10.5, False, INK),
        ("· 10 个随机种子目标值 27.36~27.42，变异系数 0.07%，全部清零失衡", 10.5, False, INK),
    ], line_spacing=1.35)
    slide.shapes.add_picture(str(CONV_IMG), Inches(6.95), Inches(1.58), width=Inches(5.75))
    text(slide, 6.95, 4.02, 5.75, 0.3, [("200 代收敛：平均适应度整体抬升，精英保留保证最优不降", 9.5, False, MUTED)], align=PP_ALIGN.CENTER)
    slide.shapes.add_picture(str(SEEDS_IMG), Inches(6.95), Inches(4.38), width=Inches(5.75))
    text(slide, 6.95, 6.42, 5.75, 0.3, [("10 个种子的最终目标值（纵轴截断，全部清零失衡）", 9.5, False, MUTED)], align=PP_ALIGN.CENTER)
    set_notes(slide, [
        "算法是搜索型智能体：染色体是访问顺序加出库装载量的二元组。",
        "解码时逐站判断取车或放车，载重和容量当场校验，非法就跳过，所以输出天然可行。",
        "适应度是有效搬运量减去 0.05 倍站间里程，先平衡再少跑路。",
        "右边两张图：200 代里平均适应度从 20.67 抬到 26.87；换 10 个种子结果都在 27.36 到 27.42，非常稳。",
    ])

    # ---------------- 06 规划器对比 + 路线图 ----------------
    slide = content_slide(prs, "同一快照下，遗传算法把失衡清零，里程少 5.6 km", "来源：2016-08-17 17:00 真实快照，output/real/agent_benchmark.csv", 6)
    rows = [
        ["规划器", "停靠站", "搬运量", "站间里程", "失衡站点", "改善", "耗时"],
        ["贪心基线", "7", "20 台", "17.16 km", "4", "63.6%", "<1 ms"],
        ["随机排列（200 次均值）", "9.1", "21.9 台", "20.30 km", "2.7", "75.1%", "—"],
        ["遗传算法", "11", "28 台", "11.58 km", "0", "100.0%", "约 230 ms"],
    ]
    gt = slide.shapes.add_table(4, 7, Inches(0.62), Inches(1.5), Inches(12.09), Inches(1.75)).table
    fill_table(gt, rows, [2.9, 1.35, 1.5, 1.75, 1.5, 1.45, 1.64], font_size=10.5, row_h=0.42)
    for ci in range(7):
        cell = gt.cell(3, ci)
        cell.fill.solid()
        cell.fill.fore_color.rgb = LIGHT
        for p in cell.text_frame.paragraphs:
            for r in p.runs:
                r.font.bold = True
                r.font.color.rgb = BRAND
    slide.shapes.add_picture(str(MAP_IMG), Inches(0.62), Inches(3.3), width=Inches(5.55))
    text(slide, 0.62, 6.56, 5.55, 0.26, [("路线图（SVG 控制台实拍）：蓝 = 取车 P，红 = 放车 D，序号为停靠顺序", 9, False, MUTED)], align=PP_ALIGN.CENTER)
    text(slide, 6.5, 3.4, 6.2, 0.34, [("为什么不是贪心", 14, True, BRAND)])
    text(slide, 6.5, 3.88, 6.2, 2.4, [
        ("· 贪心先收后放，剩 4 个失衡站点、绕路 17.16 km", 11, False, INK),
        ("· 随机排列 200 次平均剩 2.7 个失衡站点", 11, False, INK),
        ("· 遗传算法 11 站 28 台，失衡清零，里程反少 5.6 km", 11, False, INK),
        ("· 目标值 27.42 对 20.0 / 20.86，优势来自搜索而非运气", 11, False, INK),
    ], line_spacing=1.5)
    set_notes(slide, [
        "同一份真实快照下对比三种规划器：贪心剩 4 个失衡站，随机排列平均剩 2.7 个，遗传算法清零。",
        "遗传算法多停了 4 个站，但总里程反而少 5.6 公里，因为顺序和装载量是一起优化的。",
        "下面的路线图就是控制台里的真实渲染：蓝是取车、红是放车，序号是停靠顺序。",
    ])

    # ---------------- 07 31 天策略 ----------------
    slide = content_slide(prs, "三个窗口把日均损失压到 13.4 单", "来源：31 天逐小时推演，共 155 次调度；output/real/eval_strategies.csv", 7)
    chart_data = CategoryChartData()
    chart_data.categories = ["不调度", "2 窗口（07/17）", "3 窗口（07/12/17）"]
    chart_data.add_series("缺车掉单", (18.3, 12.4, 9.6))
    chart_data.add_series("满站溢出", (7.9, 5.4, 3.8))
    gf = slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.62), Inches(1.55), Inches(7.2), Inches(4.7), chart_data)
    chart = gf.chart
    chart.has_title = False
    chart.has_legend = True
    chart.legend.position = XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout = False
    chart.legend.font.size = Pt(10)
    chart.legend.font.name = FONT
    plot = chart.plots[0]
    plot.gap_width = 80
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.font.size = Pt(10)
    dl.font.bold = True
    dl.font.name = FONT
    dl.font.color.rgb = INK
    series_colors = [BRAND, RGBColor(0x99, 0x0F, 0x3D)]
    for s, c in zip(plot.series, series_colors):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = c
    va = chart.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = RGBColor(0xEE, 0xF1, 0xF6)
    va.tick_labels.font.size = Pt(9)
    va.tick_labels.font.name = FONT
    va.tick_labels.font.color.rgb = MUTED
    va.format.line.fill.background()
    ca = chart.category_axis
    ca.tick_labels.font.size = Pt(10)
    ca.tick_labels.font.name = FONT
    ca.tick_labels.font.color.rgb = INK
    ca.format.line.color.rgb = LINE

    cards = [
        ("26.2", "不调度日均损失（单）", MUTED, "缺车掉单 18.3 + 满站溢出 7.9"),
        ("17.8", "2 窗口 · 下降 32.3%", BRAND2, "日均搬运 25.0 台"),
        ("13.4", "3 窗口 · 下降 49.1%", ACCENT, "日均搬运 33.9 台"),
    ]
    yy = 1.62
    for big, label, color, sub in cards:
        rect(slide, 8.1, yy, 4.61, 1.42, fill=LIGHT2, line=LINE, line_w=1.0, radius=0.06)
        text(slide, 8.3, yy + 0.12, 1.8, 0.66, [(big, 30, True, color)])
        text(slide, 10.15, yy + 0.18, 2.4, 0.34, [(label, 12, True, INK)])
        text(slide, 10.15, yy + 0.58, 2.4, 0.3, [(sub, 9.5, False, MUTED)])
        text(slide, 8.3, yy + 0.92, 4.2, 0.3, [("", 9, False, MUTED)])
        yy += 1.6
    text(slide, 8.1, 6.45, 4.6, 0.3, [("缺车掉单与满站溢出均计为损失，结论只用相对改善", 9.5, False, MUTED)])
    set_notes(slide, [
        "把同一套策略放到 31 天逐小时推演，共 155 次调度。",
        "不调度时日均损失 26.2 单，两个窗口降到 17.8，三个窗口降到 13.4，下降 49.1%。",
        "午间窗口不是拍脑袋加的：真实数据里午间净位移是主峰的 0.52 倍，推演证明它值得做。",
    ])

    # ---------------- 08 数据库与界面 ----------------
    slide = content_slide(prs, "12 张表、10 个接口，把闭环装进一屏控制台", "来源：第 6 章数据库设计、第 8 章界面实现、第 12 章部署", 8)
    blocks = [
        ("数据层 · 12 张表", "业务、观测、调度、智能体四域；10.2 万条订单真实落库"),
        ("服务层 · 10 个接口", "FastAPI 自带 Swagger；路由只做校验，业务下沉"),
        ("演示层 · 一屏控制台", "站点态势路线图、前后对比、收敛曲线、方案历史同屏"),
        ("部署层 · 一键启动", "Docker Compose 起服务，首次启动自动建库落订单"),
    ]
    yy = 1.6
    for name, desc in blocks:
        text(slide, 0.62, yy, 5.9, 0.32, [(name, 14.5, True, INK)])
        text(slide, 0.62, yy + 0.36, 5.9, 0.5, [(desc, 10.5, False, MUTED)])
        yy += 1.16
    rect(slide, 0.62, 6.25, 5.9, 0.4, fill=LIGHT, line=None, radius=0.2)
    text(slide, 0.62, 6.31, 5.9, 0.28, [("控制台新增：SVG 路线图 · 前后对比 · 收敛曲线 · 降级开关", 10, True, BRAND)], align=PP_ALIGN.CENTER)
    slide.shapes.add_picture(str(UI_IMG), Inches(6.95), Inches(1.55), width=Inches(5.76))
    text(slide, 6.95, 5.55, 5.76, 0.3, [("调度控制台：状态、路线、方案与留痕同屏", 9.5, False, MUTED)], align=PP_ALIGN.CENTER)
    text(slide, 6.95, 5.95, 5.76, 0.6, [
        ("站点按 A1–D5 编号，格色区分缺车/满站/正常；路线箭头与序号徽标叠加在网格上。", 9.5, False, MUTED),
    ], line_spacing=1.2)
    set_notes(slide, [
        "工程上它不是一个脚本，而是一套能启动、能查询、能演示的系统。",
        "十二张表按生命周期分域，演示库真实落库了 102,242 条订单；对外 10 个 REST 接口。",
        "右边是新版控制台：站点态势图叠加路线，右边是方案与任务，下面是前后对比、运行记录和方案历史。",
        "评审不需要看代码，点一次触发调度，状态变化就能在屏幕上看到。",
    ])

    # ---------------- 09 测试与质量 ----------------
    slide = content_slide(prs, "20 条用例守住不变量，六个缺陷都出在口径与边界", "来源：第 11 章测试与优化；pytest 实测 20 passed，覆盖率 89%", 9)
    text(slide, 0.62, 1.55, 6.0, 0.32, [("质量保障", 14.5, True, BRAND)])
    items = [
        "20 条用例全部通过（领域 7、智能体 6、接口 7），行覆盖率 89%",
        "白盒：V(G)=6，6 条独立路径 + 复合条件 4 种组合全覆盖",
        "黑盒：等价类与边界值（35%/75%、载重 0/20、日期与窗口）",
        "155 次调度可行性 100%，载量与库存无越界；10 种子变异系数 0.07%",
        "六个缺陷：评估重复计算、阈值边界、末载丢失、日期偏移、连接未关闭、非法日期 500",
    ]
    yy = 2.05
    for item in items:
        text(slide, 0.62, yy, 6.05, 0.66, [("· " + item, 10.5, False, INK)], line_spacing=1.18)
        yy += 0.76
    rect(slide, 0.62, 6.02, 6.05, 0.5, fill=LIGHT, line=None, radius=0.2)
    text(slide, 0.62, 6.12, 6.05, 0.3, [("pytest：20 passed · 行覆盖率 89% · 155 次调度 100% 可行", 10.5, True, BRAND)], align=PP_ALIGN.CENTER)
    rect(slide, 6.95, 1.55, 5.76, 4.95, fill=LIGHT2, line=LINE, line_w=1.0, radius=0.04)
    text(slide, 7.2, 1.72, 5.2, 0.32, [("边界与不足（主动说明）", 14.5, True, BRAND)])
    limits = [
        ("明确不做", "支付、用户端 App、多车多仓、实时重调度"),
        ("数据抽样", "原始数据为 10% 抽样，结论只用相对改善"),
        ("预测与评估", "Gbdt 仍是骨架；接口内评估为端点快照"),
        ("外围模块", "数据分析页只读视图（含 24 小时需求/热度/时长分布），无增删改与登录鉴权"),
        ("仿真粒度", "按小时聚合，未做分钟级排队"),
    ]
    yy = 2.22
    for head, body in limits:
        text(slide, 7.2, yy, 5.2, 0.3, [(head, 11.5, True, INK)])
        text(slide, 7.2, yy + 0.3, 5.2, 0.42, [(body, 10, False, MUTED)])
        yy += 0.82
    set_notes(slide, [
        "测试分四层：单元、接口、白盒、黑盒，20 条用例全部通过，行覆盖率 89%。",
        "白盒选的是解码器，流图 11 个节点 15 条边，环形复杂度 6，六条独立路径和四组条件组合都覆盖。",
        "右边主动说明边界：数据是 10% 抽样，预测只有基线，外围模块只做只读视图。",
        "这些限制都写进报告已知限制，答辩时主动讲比被追问更好。",
    ])

    # ---------------- 10 三个数字 + 下一步 ----------------
    slide = content_slide(prs, "三个数字证明闭环成立", "来源：第 13 章成果与下一步、第 16 章性能评估", 10)
    stats = [
        ("49.1%", "31 天日均损失下降", "26.2 单 → 13.4 单", ACCENT),
        ("230 ms", "20 站单次求解", "接口一次调度约 320 ms", BRAND),
        ("100%", "155 次调度方案可行", "失衡清零，载量与库存零越界", GREEN),
    ]
    x = 0.62
    for big, label, sub, color in stats:
        rect(slide, x, 1.55, 3.9, 1.85, fill=LIGHT2, line=LINE, line_w=1.0, radius=0.06)
        text(slide, x + 0.25, 1.7, 3.4, 0.75, [(big, 36, True, color)])
        text(slide, x + 0.25, 2.52, 3.4, 0.3, [(label, 12.5, True, INK)])
        text(slide, x + 0.25, 2.88, 3.4, 0.3, [(sub, 10, False, MUTED)])
        x += 4.1
    text(slide, 0.62, 3.78, 12.1, 0.34, [("下一步", 14.5, True, BRAND)])
    nexts = [
        ("近期", "训练 GBDT 并接入预测；把逐小时推演接进 EVALUATE 统一口径；推演细化到分钟级"),
        ("中期", "扩展到多仓库多车辆，染色体改为“车辆—顺序—装载”三层编码；接入滚动时域"),
        ("长期", "接真实地图与交通数据，把优化目标从里程换成时间，方案才真正可落地"),
    ]
    yy = 4.25
    for head, body in nexts:
        rect(slide, 0.62, yy, 0.72, 0.42, fill=BRAND, line=None, radius=0.2)
        text(slide, 0.62, yy + 0.07, 0.72, 0.28, [(head, 10.5, True, WHITE)], align=PP_ALIGN.CENTER)
        text(slide, 1.52, yy + 0.05, 11.1, 0.34, [(body, 11.5, False, INK)])
        yy += 0.62
    set_notes(slide, [
        "最后用三个数字收束：损失下降 49.1%，单次求解 230 毫秒，155 次调度全部可行。",
        "它证明的不是算法多复杂，而是一条闭环真的能从数据走到可验证的结果。",
        "下一步先把预测和推演做细，再扩展到多车多仓和滚动时域。",
    ])

    # ---------------- 11 系统演示 ----------------
    slide = content_slide(prs, "系统演示：一次完整的智能体调度闭环", "录屏内容：载入真实快照、触发智能体调度、查看方案与四段运行记录", 11)
    text(slide, 0.62, 1.42, 12.1, 0.3, [("27 秒操作录屏｜8 缺车 / 3 满站 → 0 缺车 / 0 满站｜GA 11 站、28 台", 13, False, MUTED)])
    if VIDEO.exists() and POSTER.exists():
        slide.shapes.add_movie(str(VIDEO), Inches(2.55), Inches(1.88), width=Inches(8.2), height=Inches(4.61),
                               poster_frame_image=str(POSTER), mime_type="video/mp4")
    else:
        text(slide, 0.62, 3.2, 12.1, 0.5, [("演示视频文件未找到", 14, True, ACCENT)], align=PP_ALIGN.CENTER)
    set_notes(slide, [
        "这一页放系统操作录屏，不再额外讲架构。",
        "录屏里日期 2016-08-17、晚高峰 17:00 窗口。",
        "重点看三个变化：缺车和满站归零、GA 方案 11 站 28 台、运行记录四段完整。",
        "视频约 27 秒，答辩时点击播放即可。",
    ])

    # ---------------- 12 谢谢 ----------------
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    rect(slide, 0, 0, 13.333, 7.5, fill=WHITE, shape=MSO_SHAPE.RECTANGLE)
    hline(slide, 0.8, 2.05, 3.4, 2.05, BRAND, 2.0)
    text(slide, 0.8, 1.25, 8.0, 0.4, [("2026-2027 学年第一学期 · 软件工程课程设计", 12, False, MUTED)])
    text(slide, 0.8, 2.25, 9.0, 1.0, [("感谢聆听", 44, True, INK)])
    text(slide, 0.8, 3.45, 9.0, 0.4, [("欢迎各位老师提问", 18, True, BRAND)])
    text(slide, 0.8, 4.35, 9.0, 0.34, [("小组成员：黄俊伟（组长） · 学号 202400203131", 14, True, INK)])
    text(slide, 0.8, 4.8, 9.0, 0.3, [("数据科学与大数据技术 2024 级 · 指导教师：周小林", 12, False, MUTED)])
    set_notes(slide, [
        "我的汇报到这里，谢谢各位老师，欢迎提问。",
    ])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT))
    print("saved", OUT, "slides:", len(prs.slides))


if __name__ == "__main__":
    build()
