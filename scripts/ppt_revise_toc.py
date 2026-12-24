"""给答辩 PPT 增加目录页、部分标签并调整章节顺序（一次性修订脚本）。

用法：python scripts/ppt_revise_toc.py <源.pptx> <输出.pptx>
"""
from __future__ import annotations

import re
import sys
from copy import deepcopy

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

FONT = "微软雅黑"
INK = RGBColor(0x1B, 0x24, 0x30)
MUTED = RGBColor(0x66, 0x70, 0x85)
LINE = RGBColor(0xDA, 0xDE, 0xE3)
CARD = RGBColor(0xF3, 0xF6, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
NAVY = RGBColor(0x0F, 0x3E, 0x6E)
BLUE = RGBColor(0x2F, 0x6F, 0xED)
CRIMSON = RGBColor(0x99, 0x0F, 0x3D)
AMBER = RGBColor(0xD9, 0x83, 0x24)

PARTS = [
    ("01", "问题与路线", "潮汐失衡与真实数据底座；需求 → 建模 → 编码 → 测试 → 部署五段工程过程", "P03 – P04", NAVY),
    ("02", "方案与实验", "四层架构与智能体闭环；遗传算法编码、规划器对比与 31 天策略评估", "P05 – P08", BLUE),
    ("03", "系统与验证", "12 张表 / 10 个接口 / 一屏控制台；20 条用例与边界说明", "P09 – P10", CRIMSON),
    ("04", "成果与演示", "三个关键数字与下一步；系统实机演示（内嵌录屏）", "P11 – P12", AMBER),
]


def set_font(run, size, bold=False, color=MUTED):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    run.font.name = FONT
    rPr = run._r.get_or_add_rPr()
    if rPr.find(qn("a:ea")) is None:
        ea = rPr.makeelement(qn("a:ea"), {"typeface": FONT})
        cs = rPr.find(qn("a:cs"))
        if cs is not None:
            cs.addprevious(ea)
        else:
            rPr.append(ea)


def add_text(slide, x, y, w, h, paras, size=10.5, bold=False, color=MUTED,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.15):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        p.space_before = Pt(0)
        p.space_after = Pt(0)
        run = p.add_run()
        run.text = para
        set_font(run, size, bold, color)
    return box


def add_card(slide, x, y, w, h, fill=CARD, border=LINE, radius=0.06):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shp.adjustments[0] = radius
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if border is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = border
        shp.line.width = Pt(1)
    shp.shadow.inherit = False
    return shp


def add_rule(slide, y):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.62), Inches(y), Inches(12.71), Inches(y))
    ln.line.color.rgb = LINE
    ln.line.width = Pt(1)
    return ln


def add_chip(slide, x, y, w, h, text, fill, color=WHITE, size=15):
    shp = add_card(slide, x, y, w, h, fill=fill, border=None, radius=0.18)
    tf = shp.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = text
    set_font(run, size, True, color)
    return shp


def title_of(slide) -> str:
    for sh in slide.shapes:
        if sh.has_text_frame and sh.name == "TextBox 2":
            return sh.text_frame.text.strip()
    return ""


def main(src: str, dst: str) -> None:
    prs = Presentation(src)
    total = len(prs.slides) + 1
    layout = next(l for l in prs.slide_layouts if l.name == "Blank")

    # 1) 章节顺序：把“系统演示”挪到“三个数字与展望”之前（演示 → 总结 → 致谢）
    sld_ids = list(prs.slides._sldIdLst)
    titles = [title_of(s) for s in prs.slides]
    demo = next(i for i, t in enumerate(titles) if t == "系统演示")
    summary = next(i for i, t in enumerate(titles) if t.startswith("三个数字"))
    if demo > summary:
        el = sld_ids.pop(demo)
        sld_ids.insert(summary, el)
        for e in list(prs.slides._sldIdLst):
            prs.slides._sldIdLst.remove(e)
        for e in sld_ids:
            prs.slides._sldIdLst.append(e)

    # 2) 新建目录页并插到封面之后
    toc = prs.slides.add_slide(layout)
    for sh in list(toc.shapes):
        sh._element.getparent().remove(sh._element)

    add_text(toc, 0.62, 0.26, 9.0, 0.26, "2026-2027 学年第一学期 · 软件工程课程设计", 10)
    add_text(toc, 0.62, 0.52, 9.0, 0.62, "目录", 24, True, INK)
    add_rule(toc, 1.26)
    add_rule(toc, 6.86)
    add_text(toc, 0.62, 6.96, 9.8, 0.26, "四段式论证：问题与路线 → 方案与实验 → 系统与验证 → 成果与演示", 9)
    add_text(toc, 11.20, 6.96, 1.51, 0.26, "02 / %d" % total, 9, align=PP_ALIGN.RIGHT)

    y0, h, gap = 1.60, 1.10, 0.18
    for i, (num, name, desc, pages, accent) in enumerate(PARTS):
        y = y0 + i * (h + gap)
        add_card(toc, 0.62, y, 12.09, h)
        add_chip(toc, 0.92, y + 0.27, 0.56, 0.56, num, accent, size=15)
        add_text(toc, 1.68, y + 0.19, 8.0, 0.36, name, 17, True, INK)
        add_text(toc, 1.68, y + 0.60, 8.1, 0.34, desc, 10.5, False, MUTED)
        add_text(toc, 9.95, y + 0.37, 2.45, 0.34, pages, 10.5, True, accent, align=PP_ALIGN.RIGHT)

    toc_id = prs.slides._sldIdLst[-1]
    prs.slides._sldIdLst.remove(toc_id)
    prs.slides._sldIdLst.insert(1, toc_id)

    # 3) 内容页加“部分标签”，并统一重编页码
    part_of = [
        (("潮汐失衡", "一条闭环走完"), PARTS[0]),
        (("四层架构", "把访问顺序", "同一快照下", "三个窗口"), PARTS[1]),
        (("12 张表", "20 条用例"), PARTS[2]),
        (("系统演示", "三个数字"), PARTS[3]),
    ]
    for idx, slide in enumerate(prs.slides):
        title = title_of(slide)
        # 页码
        for sh in slide.shapes:
            if sh.has_text_frame and re.fullmatch(r"\d{2} / 12", sh.text_frame.text.strip()):
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        r.text = "%02d / %d" % (idx + 1, total)
        if not title:
            continue
        part = next((p for keys, p in part_of if any(k in title for k in keys)), None)
        if part is None:
            continue
        num, name, *_ = part
        add_card(slide, 11.16, 0.22, 1.55, 0.30, fill=CARD, border=LINE, radius=0.30)
        add_text(slide, 11.16, 0.22, 1.55, 0.30, "%s %s" % (num, name), 9, True, NAVY,
                 align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    prs.save(dst)
    print("saved", dst, "slides", len(prs.slides))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
