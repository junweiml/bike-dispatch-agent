"""把第 5 页改成“需求分析”（用例图 + 需求清单），顺序图移到第 6 页（架构页）右侧。"""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = Path(r"C:/Users/黄俊伟/Desktop/软件工程大作业-共享单车智能调度.pptx")
USECASE = ROOT / "output" / "ppt" / "usecase_simple.png"
SEQ = ROOT / "output" / "ppt" / "sequence_simple.png"

TITLE = "需求分析：1 个角色、7 项用例，13 条功能需求"
DARK, BLUE, GRAY = RGBColor(0x1B, 0x24, 0x30), RGBColor(0x0F, 0x3E, 0x6E), RGBColor(0x66, 0x70, 0x85)
HAIR = RGBColor(0xDA, 0xDE, 0xE3)


def set_text(shape, text: str) -> None:
    tf = shape.text_frame
    p0 = tf.paragraphs[0]
    if p0.runs:
        p0.runs[0].text = text
        for r in p0.runs[1:]:
            r._r.getparent().remove(r._r)
    else:
        p0.text = text
    for p in tf.paragraphs[1:]:
        p._p.getparent().remove(p._p)


def add_text(slide, x, y, w, h, lines, size, bold=False, color=DARK, space=1.0, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = space
        run = p.add_run()
        run.text = line
        f = run.font
        f.name = "微软雅黑"
        f.size = Pt(size)
        f.bold = bold
        f.color.rgb = color
        rPr = run._r.get_or_add_rPr()
        ea = rPr.find(qn("a:ea"))
        if ea is None:
            ea = rPr.makeelement(qn("a:ea"), {})
            rPr.append(ea)
        ea.set("typeface", "微软雅黑")
    return tb


def add_hair(slide, x, y, w):
    ln = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x), Inches(y), Inches(x + w), Inches(y))
    ln.line.color.rgb = HAIR
    ln.line.width = Pt(0.75)


def find(slide, pred):
    return [sh for sh in slide.shapes if pred(sh)]


def text_of(sh) -> str:
    return sh.text_frame.text.strip() if sh.has_text_frame else ""


def main() -> None:
    prs = Presentation(str(DESKTOP))
    p5, p6 = prs.slides[4], prs.slides[5]

    # ---------- P5：需求分析 ----------
    set_text(find(p5, lambda s: text_of(s) == "用例图说清做什么，顺序图说清怎么走")[0], TITLE)
    set_text(find(p5, lambda s: text_of(s) == "02 方案与实验")[0], "01 问题与路线")
    set_text(find(p5, lambda s: text_of(s).startswith("①"))[0], "① 用户用例图（简化版：1 角色 · 7 用例）")
    set_text(find(p5, lambda s: text_of(s).startswith("②"))[0], "② 需求清单（报告第 4 章）")
    set_text(find(p5, lambda s: text_of(s).startswith("来源"))[0],
             "来源：第 4 章需求分析 4.3–4.6；完整版用例图见报告 5.2")

    # 右栏标签移到右列
    lab_r = find(p5, lambda s: text_of(s).startswith("②"))[0]
    lab_r.left, lab_r.top, lab_r.width, lab_r.height = Inches(6.47), Inches(1.40), Inches(6.24), Inches(0.30)

    # 删掉顺序图与它的图注
    pics = [sh for sh in p5.shapes if sh.shape_type == 13]
    seq_pic = sorted(pics, key=lambda s: s.left)[1]
    seq_pic._element.getparent().remove(seq_pic._element)
    cap2 = find(p5, lambda s: text_of(s).startswith("图 2"))[0]
    cap2._element.getparent().remove(cap2._element)

    # 用例图放大并居中在左栏
    uc = [sh for sh in p5.shapes if sh.shape_type == 13][0]
    iw, ih = Image.open(USECASE).size
    h = 4.66
    w = h * iw / ih
    uc.left, uc.top, uc.width, uc.height = Inches(0.62 + (5.60 - w) / 2), Inches(1.72), Inches(w), Inches(h)

    cap1 = find(p5, lambda s: text_of(s).startswith("图 1"))[0]
    set_text(cap1, "图 1 用户用例图：系统对调度员只承诺 7 件事；完整版见报告 5.2")
    cap1.left, cap1.top, cap1.width, cap1.height = Inches(0.62), Inches(6.46), Inches(5.60), Inches(0.26)

    # 右栏需求清单（四行短清单，只留结论）
    x, wcol = 6.47, 6.24
    blocks = [
        ("角色与用例", "调度员 1 个角色、7 项用例（报告完整版 11 用例、4 角色）"),
        ("功能需求 13 条", "数据 3 · 决策 4 · 评估 2 · 运维 4"),
        ("智能体需求 6 条 · 用户故事 6 条", "感知到降级六段，每条用户故事带验收条件"),
        ("非功能 6 条 · 明确不做", "性能、部署、可维护、安全、可移植、可用；不做支付、App、多车多仓"),
    ]
    y = 1.86
    for i, (head, line) in enumerate(blocks):
        add_text(p5, x, y, wcol, 0.28, [head], 12, bold=True, color=BLUE)
        add_text(p5, x, y + 0.36, wcol, 0.28, [line], 11, color=DARK)
        y += 0.78
        if i < len(blocks) - 1:
            add_hair(p5, x, y - 0.14, wcol)

    # ---------- P6：架构页右侧换成顺序图 ----------
    drop = {"Rounded Rectangle 23", "TextBox 24", "Oval 25", "TextBox 26", "TextBox 27", "TextBox 28",
            "Oval 29", "TextBox 30", "TextBox 31", "TextBox 32", "Oval 33", "TextBox 34", "TextBox 35",
            "TextBox 36", "Oval 37", "TextBox 38", "TextBox 39", "TextBox 40", "Rounded Rectangle 41",
            "TextBox 42"}
    for sh in [s for s in p6.shapes if s.name in drop]:
        sh._element.getparent().remove(sh._element)

    add_text(p6, 7.30, 1.52, 5.41, 0.30, ["一次调度怎么走（顺序图，简化版）"], 12, bold=True, color=BLUE)
    iw, ih = Image.open(SEQ).size
    h = 4.42
    w = h * iw / ih
    p6.shapes.add_picture(str(SEQ), Inches(7.30 + (5.41 - w) / 2), Inches(1.88), Inches(w), Inches(h))
    add_text(p6, 7.30, 6.40, 5.41, 0.26,
             ["图 1 调度闭环顺序图：感知 → 决策 → 执行 → 评估；异常自动切贪心（-FALLBACK）"],
             9.5, color=GRAY, align=PP_ALIGN.CENTER)

    # ---------- 目录：01 段加“需求分析”，区间改为 P03–P05；02 段改 P06–P09 ----------
    toc = prs.slides[1]
    by_name = {sh.name: sh for sh in toc.shapes if sh.has_text_frame}
    set_text(by_name["TextBox 10"], "潮汐失衡与真实数据底座；需求分析：用例图与 13 条功能需求；五段工程过程")
    set_text(by_name["TextBox 11"], "P03 – P05")
    set_text(by_name["TextBox 15"], "四层架构与调度闭环顺序图；遗传算法编码、规划器对比与 31 天策略评估")
    set_text(by_name["TextBox 16"], "P06 – P09")

    tmp = ROOT / "output" / "_tmp" / "ppt_13.pptx"
    prs.save(str(tmp))
    try:
        shutil.copyfile(str(tmp), str(DESKTOP))
        print("ok, slides:", len(prs.slides))
    except PermissionError as exc:
        print("desktop busy:", exc)


if __name__ == "__main__":
    main()
