"""替换“用例图 + 顺序图”页上的两张图并微调位置（幂等，就地修补，不重排整份 PPT）。"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "output" / "_backup" / "软件工程大作业-共享单车智能调度-12页版-加图前.pptx"
DESKTOP = Path(r"C:/Users/黄俊伟/Desktop/软件工程大作业-共享单车智能调度.pptx")
TITLE = "用例图说清做什么，顺序图说清怎么走"
IMAGES = [
    (ROOT / "output" / "ppt" / "usecase_simple.png", 0.62, 5.60),
    (ROOT / "output" / "ppt" / "sequence_simple.png", 6.47, 6.24),
]
IMG_H, IMG_Y, CAP_Y = 4.72, 1.74, 6.52


def main() -> None:
    prs = Presentation(str(SRC))
    slide = next(
        s for s in prs.slides
        if any(sh.has_text_frame and sh.text_frame.text.strip() == TITLE for sh in s.shapes)
    )
    # 删掉旧的两张图
    for sh in [x for x in slide.shapes if x.shape_type == 13]:
        sh._element.getparent().remove(sh._element)

    # 按新图重插
    for path, col_x, col_w in IMAGES:
        iw, ih = Image.open(path).size
        w = IMG_H * iw / ih
        x = col_x + (col_w - w) / 2
        slide.shapes.add_picture(str(path), Inches(x), Inches(IMG_Y), Inches(w), Inches(IMG_H))

    # 图注下移，贴近底部分隔线
    caps = [sh for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.startswith("图 ")]
    for cap, (_, col_x, col_w) in zip(caps, IMAGES):
        cap.top = Inches(CAP_Y)
        cap.left = Inches(col_x)
        cap.width = Inches(col_w)

    tmp = ROOT / "output" / "_tmp" / "ppt_13.pptx"
    prs.save(str(tmp))
    try:
        shutil.copyfile(str(tmp), str(DESKTOP))
        print("patched OK, slides:", len(prs.slides))
    except PermissionError as exc:
        print("desktop busy:", exc)


if __name__ == "__main__":
    main()
