"""在桌面版 PPT 中插入“用例图 + 顺序图”页（作为 02 方案与实验的开篇），并同步目录与页码。"""

from __future__ import annotations

import copy
import re
import shutil
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = Path(r"C:/Users/黄俊伟/Desktop/软件工程大作业-共享单车智能调度.pptx")
SRC = ROOT / "output" / "_backup" / "软件工程大作业-共享单车智能调度-12页版-加图前.pptx"
TMP = ROOT / "output" / "_tmp" / "ppt_13.pptx"
USECASE_IMG = ROOT / "output" / "ppt" / "usecase_simple.png"
SEQ_IMG = ROOT / "output" / "ppt" / "sequence_simple.png"

TITLE = "用例图说清做什么，顺序图说清怎么走"
LABEL_L = "① 用户用例图（简化版：1 角色 · 7 用例）"
LABEL_R = "② 调度闭环顺序图（简化版：4 段闭环）"
CAP_L = "图 1 用户用例图：系统对调度员只承诺 7 件事；完整版见报告 5.2"
CAP_R = "图 2 顺序图：一次调度四段闭环，算法可换、出错可降级；完整版见报告 5.4"
SOURCE = "来源：第 4 章需求分析 4.7、第 5 章 UML 建模 5.2 / 5.4；PPT 用简化版，完整版（11 用例 4 角色 / 12 参与者 29 步）见报告"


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


def clone(src_slide, name: str, dst_slide):
    src = next(sh for sh in src_slide.shapes if sh.name == name)
    el = copy.deepcopy(src._element)
    dst_slide.shapes._spTree.append(el)
    return dst_slide.shapes[-1]


def place(shape, x, y, w=None, h=None):
    shape.left, shape.top = Inches(x), Inches(y)
    if w is not None:
        shape.width = Inches(w)
    if h is not None:
        shape.height = Inches(h)


def main() -> None:
    import sys
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DESKTOP
    prs = Presentation(str(src))

    # 幂等：若已存在本脚本生成的页（标题匹配），先删掉再重建
    for i, slide in enumerate(prs.slides):
        texts = [sh.text_frame.text.strip() for sh in slide.shapes if sh.has_text_frame]
        if TITLE in texts:
            sld_ids = prs.slides._sldIdLst
            el = list(sld_ids)[i]
            rid = el.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            sld_ids.remove(el)
            prs.part.drop_rel(rid)
            break

    old_total = len(prs.slides)
    p4, p6, p8 = prs.slides[3], prs.slides[5], prs.slides[7]

    s = prs.slides.add_slide(prs.slides[0].slide_layout)
    # 页眉、标题、上下分隔线、页码、章节标签
    set_text(clone(p4, "TextBox 1", s), "2026-2027 学年第一学期 · 软件工程课程设计")
    set_text(clone(p4, "TextBox 2", s), TITLE)
    clone(p4, "Connector 3", s)
    clone(p4, "Connector 4", s)
    set_text(clone(p4, "TextBox 6", s), f"05 / {old_total + 1}")
    clone(p4, "Rounded Rectangle 52", s)
    set_text(clone(p4, "TextBox 53", s), "02 方案与实验")
    src_line = clone(p8, "TextBox 5", s)
    set_text(src_line, SOURCE)
    place(src_line, 0.62, 6.96, 10.40, 0.26)

    # 两栏小标题
    lab_l = clone(p6, "TextBox 26", s)
    set_text(lab_l, LABEL_L)
    place(lab_l, 0.62, 1.40, 5.60, 0.30)
    lab_r = clone(p6, "TextBox 26", s)
    set_text(lab_r, LABEL_R)
    place(lab_r, 6.47, 1.40, 6.24, 0.30)

    # 中间竖分隔线
    ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(6.30), Inches(1.44), Inches(6.30), Inches(6.78))
    ln.line.color.rgb = RGBColor(0xDA, 0xDE, 0xE3)
    ln.line.width = Pt(0.75)

    # 两张图（按高度 4.5 等比缩放，各自在栏内水平居中）
    img_h = 4.72
    from PIL import Image

    for path, col_x, col_w in ((USECASE_IMG, 0.62, 5.60), (SEQ_IMG, 6.47, 6.24)):
        iw, ih = Image.open(path).size
        w = img_h * iw / ih
        x = col_x + (col_w - w) / 2
        pic = s.shapes.add_picture(str(path), Inches(x), Inches(1.74), Inches(w), Inches(img_h))

    # 图注
    cap_l = clone(p6, "TextBox 29", s)
    set_text(cap_l, CAP_L)
    place(cap_l, 0.62, 6.52, 5.60, 0.26)
    cap_r = clone(p6, "TextBox 29", s)
    set_text(cap_r, CAP_R)
    place(cap_r, 6.47, 6.52, 6.24, 0.26)

    # 移到第 5 页（索引 4）
    sld_ids = prs.slides._sldIdLst
    ids = list(sld_ids)
    sld_ids.remove(ids[-1])
    sld_ids.insert(4, ids[-1])

    total = len(prs.slides)
    # 统一页码
    for i, slide in enumerate(prs.slides, 1):
        for sh in slide.shapes:
            if sh.has_text_frame and re.fullmatch(r"\d{2}\s*/\s*\d{2}", sh.text_frame.text.strip()):
                set_text(sh, f"{i:02d} / {total}")

    # 目录：02 段说明与页码区间
    toc = prs.slides[1]
    by_name = {sh.name: sh for sh in toc.shapes if sh.has_text_frame}
    set_text(by_name["TextBox 15"], "需求用例图与调度闭环顺序图；四层架构与智能体闭环；遗传算法编码、规划器对比与 31 天策略评估")
    set_text(by_name["TextBox 16"], "P05 – P09")
    set_text(by_name["TextBox 21"], "P10")
    set_text(by_name["TextBox 26"], "P11 – P12")

    TMP.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(TMP))
    try:
        shutil.copyfile(str(TMP), str(DESKTOP))
        print("saved desktop OK, slides:", total)
    except PermissionError as exc:
        print("desktop busy:", exc)


if __name__ == "__main__":
    main()
