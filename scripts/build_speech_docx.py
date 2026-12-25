"""把答辩讲稿 md 渲染成带样式的 HTML → 转 docx → 加页脚页码 → 同步到桌面与仓库。"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt

ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "docs" / "答辩" / "答辩演讲稿-7分钟.md"
OUT = ROOT / "output" / "答辩"
OUT.mkdir(parents=True, exist_ok=True)
HTML = OUT / "答辩演讲稿-共享单车智能调度.html"
DOCX = OUT / "答辩演讲稿-共享单车智能调度.docx"
DESKTOP_DOCX = Path(r"C:/Users/黄俊伟/Desktop/答辩演讲稿-共享单车智能调度.docx")
CONVERT = Path(
    r"C:/Users/黄俊伟/.workbuddy-ai/plugins/cache/workbuddy-builtin/workbuddy-docx/"
    r"5.13.4-wb.47406245.g82cc282b.h12eda4c0c58b/skills/html-to-doc/scripts/convert_doc.py"
)

BODY = "font-family:SimSun;font-size:12pt;color:#222222;margin:0 0 5pt 0;line-height:1.45;"
LI = "font-family:SimSun;font-size:12pt;color:#222222;margin:0 0 3pt 0;line-height:1.45;"
H1 = "font-family:SimHei;font-size:19pt;font-weight:bold;color:#0F3E6E;margin:0 0 6pt 0;line-height:1.3;"
INTRO = "font-family:SimSun;font-size:10.5pt;color:#667085;margin:0 0 10pt 0;line-height:1.45;"
H2 = "font-family:SimHei;font-size:14.5pt;font-weight:bold;color:#0F3E6E;margin:11pt 0 4pt 0;line-height:1.35;"
H3 = "font-family:SimHei;font-size:12.5pt;font-weight:bold;color:#1B2430;margin:7pt 0 2pt 0;line-height:1.35;"
TD_HEAD = ("font-family:SimHei;font-size:10pt;font-weight:bold;color:#1B2430;background-color:#F3F6FB;"
           "border:0.5pt solid #C9CED6;padding:3.5pt 5pt;text-align:center;width:{w}%;")
TD = ("font-family:SimSun;font-size:10pt;color:#1B2430;border:0.5pt solid #C9CED6;"
      "padding:3.5pt 5pt;text-align:{al};width:{w}%;")
TD_BOLD = TD.replace("color:#1B2430;", "color:#1B2430;font-weight:bold;")


def inline(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"`(.+?)`", r'<span style="font-family:Consolas;font-size:10.5pt;white-space:nowrap;">\1</span>', text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<i>\1</i>", text)
    return text


def table_html(rows: list[str]) -> str:
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [c for c in cells if not all(set(x) <= set("-: ") for x in c)]
    ncol = len(cells[0])
    if ncol == 4:
        widths, aligns = [7, 29, 9, 55], ["center", "left", "center", "left"]
    elif ncol == 2:
        widths, aligns = [26, 74], ["left", "left"]
    else:
        widths, aligns = [100 // ncol] * ncol, ["left"] * ncol
    out = ['<table style="border-collapse:collapse;width:100%;margin:3pt 0 10pt 0;" cellspacing="0" cellpadding="0">']
    for ri, row in enumerate(cells):
        out.append("<tr>")
        for ci, val in enumerate(row):
            style = TD_HEAD.format(w=widths[ci]) if ri == 0 else (
                (TD_BOLD if ncol == 2 and ci == 0 else TD).format(w=widths[ci], al=aligns[ci])
            )
            out.append(f'<td style="{style}">{inline(val)}</td>')
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def render(md: str) -> str:
    lines = md.splitlines()
    html: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if not s:
            i += 1
            continue
        if s.startswith("# "):
            html.append(f'<h1 style="{H1}">{inline(s[2:])}</h1>')
        elif s.startswith("> "):
            html.append(f'<p style="{INTRO}">{inline(s[2:])}</p>')
        elif s.startswith("### "):
            html.append(f'<h3 style="{H3}">{inline(s[4:])}</h3>')
        elif s.startswith("## "):
            html.append(f'<h2 style="{H2}">{inline(s[3:])}</h2>')
        elif s == "---":
            pass
        elif s.startswith("|"):
            block = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                block.append(lines[i])
                i += 1
            html.append(table_html(block))
            continue
        elif re.match(r"^[-*] ", s) or re.match(r"^\d+\. ", s):
            indent = len(line) - len(line.lstrip())
            nested = indent >= 2
            ordered = bool(re.match(r"^\d+\. ", s))
            tag = "ol" if ordered else "ul"
            if nested:
                style = "margin:2pt 0 4pt 0;padding-left:34pt;" + ("" if ordered else "list-style-type:circle;")
            elif ordered:
                style = "margin:2pt 0 6pt 0;padding-left:18pt;"
            else:
                style = "margin:2pt 0 8pt 0;padding-left:16pt;"
            html.append(f'<{tag} style="{style}">')
            while i < len(lines):
                raw = lines[i]
                cur = raw.strip()
                if not cur or cur.startswith("|") or cur.startswith("#") or cur == "---":
                    break
                ind = len(raw) - len(raw.lstrip())
                is_ord = bool(re.match(r"^\d+\. ", cur))
                is_bul = bool(re.match(r"^[-*] ", cur))
                if not (is_ord or is_bul):
                    break
                if (ind >= 2) != nested or is_ord != ordered:
                    break
                text = re.sub(r"^([-*]|\d+\.) ", "", cur)
                html.append(f'<li style="{LI}">{inline(text)}</li>')
                i += 1
            html.append(f"</{tag}>")
            continue
        else:
            html.append(f'<p style="{BODY}">{inline(s)}</p>')
        i += 1
    return (
        '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
        "<title>答辩演讲稿-共享单车智能调度</title>\n"
        "<style>\n@page { size: A4; margin: 2.0cm 1.9cm 1.8cm 1.9cm; }\n"
        "body { font-family: 'SimSun', serif; margin: 0; }\n"
        "table { border-collapse: collapse; }\n</style>\n</head>\n<body>\n"
        + "\n".join(html)
        + "\n</body>\n</html>\n"
    )


def add_footer(path: Path) -> None:
    doc = Document(str(path))
    for section in doc.sections:
        footer = section.footer
        p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.text = ""

        def field(instr: str) -> None:
            r = p.add_run()
            f1 = OxmlElement("w:fldChar")
            f1.set(qn("w:fldCharType"), "begin")
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = instr
            f2 = OxmlElement("w:fldChar")
            f2.set(qn("w:fldCharType"), "end")
            r._r.append(f1)
            r._r.append(it)
            r._r.append(f2)

        run = p.add_run("第 ")
        run.font.size = Pt(9)
        run.font.name = "宋体"
        field("PAGE")
        run = p.add_run(" 页 · 共 ")
        run.font.size = Pt(9)
        field("NUMPAGES")
        run = p.add_run(" 页")
        run.font.size = Pt(9)
        for r in p.runs:
            r.font.size = Pt(9)
            r.font.name = "宋体"
    doc.save(str(path))


def main() -> None:
    md = MD.read_text(encoding="utf-8")
    HTML.write_text(render(md), encoding="utf-8")
    print("html:", HTML, HTML.stat().st_size)

    if DOCX.exists():
        DOCX.unlink()
    proc = subprocess.run(
        [sys.executable, str(CONVERT), "--html", str(HTML), "--output", str(DOCX)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    print(proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else proc.stderr[-400:])
    if not DOCX.exists():
        raise SystemExit("convert failed")

    add_footer(DOCX)
    shutil.copyfile(DOCX, DESKTOP_DOCX)
    shutil.copyfile(DOCX, ROOT / "docs" / "答辩" / "答辩演讲稿-7分钟.docx")
    print("docx:", DOCX.stat().st_size, "-> desktop & docs")


if __name__ == "__main__":
    main()
