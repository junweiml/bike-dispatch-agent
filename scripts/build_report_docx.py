# -*- coding: utf-8 -*-
import re
import shutil
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(r'D:\软件工程大作业-共享单车调度')
TMP = ROOT / 'output' / '报告' / '_tmp'
TEMPLATE = TMP / 'template.docx'
MD = ROOT / 'docs' / '报告' / '正文.md'
OUT = ROOT / 'output' / '报告' / '软件工程大作业报告-共享单车智能调度.docx'

TABLE_CAPTIONS = [
    '面向对象概念的落地情况',
    '项目工具链',
    '工作分解与里程碑',
    '成员分工与工作量占比',
    '主要风险与对策',
    '系统角色与职责',
    '功能需求清单',
    '用户故事与验收条件',
    '智能体需求清单',
    '非功能需求清单',
    '需求变更记录',
    '需求—用例—类—数据表追溯矩阵',
    '核心概念中英命名对照',
    '数据库表清单',
    '数据模型三层对照',
    '索引设计与用途',
    '数据表与对象模型映射',
    '四层架构职责划分',
    '领域层核心类职责',
    '设计模式落点',
    '界面与功能需求对应关系',
    '核心接口设计',
    '功能实现状态清单',
    '单元测试与接口测试用例',
    '白盒测试独立路径与用例',
    '黑盒测试等价类与边界值',
    '性能测试结果',
    '交付物清单',
    '智能体组件接口',
    '多基线规划器对比',
    '不同调度窗口策略的效果对比',
]

FIGURE_CAPTIONS = {
    '用例图': '系统用例图',
    '类图-领域与业务': '领域与业务类图',
    '类图-智能体': '智能体类图',
    '顺序图-调度闭环': '调度闭环顺序图',
    '数据模型关系图': '数据模型关系图（概念/逻辑/物理）',
    '界面-调度控制台': '调度控制台界面',
    '界面-数据总览': '数据总览界面',
    '流程图-决策解码': '决策解码程序流图',
    'ga收敛曲线': '遗传算法收敛曲线',
    '多种子稳定性': '10 个随机种子的目标值分布',
}


def set_east_asia(run_or_style_rpr, cn_font):
    rfonts = run_or_style_rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        run_or_style_rpr.insert(0, rfonts)
    rfonts.set(qn('w:eastAsia'), cn_font)


def config_style(style, cn, en, size, bold=False, color=(0, 0, 0)):
    style.font.name = en
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(*color)
    set_east_asia(style.element.get_or_add_rPr(), cn)


def reset_paragraph(p, text, size=14):
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    run = p.add_run(text)
    run.font.size = Pt(size)
    run.font.name = '宋体'
    set_east_asia(run._element.get_or_add_rPr(), '宋体')
    return run


def shade_cell(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto')
    shd.set(qn('w:fill'), fill)
    tcPr.insert_element_before(
        shd, 'w:noWrap', 'w:tcMar', 'w:textDirection', 'w:tcFitText', 'w:vAlign', 'w:hideMark'
    )


def add_inline(p, text, size=12, base_bold=False):
    bold = base_bold
    code = False
    buf = []

    def flush():
        if not buf:
            return
        s = ''.join(buf)
        run = p.add_run(s)
        run.font.size = Pt(size - 0.5 if code else size)
        run.font.bold = bold
        run.font.name = 'Consolas' if code else 'Times New Roman'
        set_east_asia(run._element.get_or_add_rPr(), '宋体')
        buf.clear()

    i = 0
    while i < len(text):
        if text.startswith('**', i):
            flush()
            bold = not bold
            i += 2
            continue
        if text[i] == '`':
            flush()
            code = not code
            i += 1
            continue
        buf.append(text[i])
        i += 1
    flush()


def is_numeric(v):
    v = v.strip()
    if not v:
        return False
    return re.fullmatch(r'[0-9.,%<>≤≥~\-—/()（） ]+', v) is not None


def add_table(doc, rows, caption):
    ncols = len(rows[0])
    table = doc.add_table(rows=0, cols=ncols)
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True

    for ridx, row in enumerate(rows):
        cells = table.add_row().cells
        tr = table.rows[-1]._tr
        trPr = tr.get_or_add_trPr()
        cant = OxmlElement('w:cantSplit')
        trPr.append(cant)
        if ridx == 0:
            header = OxmlElement('w:tblHeader')
            trPr.append(header)
        for cidx, value in enumerate(row):
            cell = cells[cidx]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.style = doc.styles['报告表格']
            if ridx == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                shade_cell(cell, 'F2F2F2')
            else:
                if cidx == 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                elif all(is_numeric(r[cidx]) for r in rows[1:] if cidx < len(r)):
                    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif max((len(r[cidx]) for r in rows[1:] if cidx < len(r)), default=0) <= 12:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            add_inline(p, value, size=9, base_bold=(ridx == 0))

    cap = doc.add_paragraph(style='报告题注')
    cap.add_run(caption)
    cap.paragraph_format.keep_with_next = True
    return table


def add_figure(doc, img_path, caption):
    with Image.open(img_path) as im:
        ratio = im.width / im.height
    max_w, max_h = 14.5, 8.2
    w = min(max_w, max_h * ratio)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(1)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(img_path), width=Cm(w))
    cap = doc.add_paragraph(style='报告题注')
    cap.add_run(caption)


def build():
    doc = Document(str(TEMPLATE))

    normal = doc.styles['Normal']

    body = doc.styles.add_style('报告正文', WD_STYLE_TYPE.PARAGRAPH)
    body.base_style = normal
    config_style(body, '宋体', 'Times New Roman', 10.5)
    pf = body.paragraph_format
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf.line_spacing = 1.28
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(21)
    pf.widow_control = True

    table_style = doc.styles.add_style('报告表格', WD_STYLE_TYPE.PARAGRAPH)
    table_style.base_style = normal
    config_style(table_style, '宋体', 'Times New Roman', 9)
    tpf = table_style.paragraph_format
    tpf.line_spacing = 1.0
    tpf.space_before = Pt(1.2)
    tpf.space_after = Pt(1.2)
    tpf.first_line_indent = Pt(0)
    tpf.left_indent = Pt(0)

    cap_style = doc.styles.add_style('报告题注', WD_STYLE_TYPE.PARAGRAPH)
    cap_style.base_style = normal
    config_style(cap_style, '宋体', 'Times New Roman', 9.5, bold=True)
    cpf = cap_style.paragraph_format
    cpf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cpf.line_spacing = 1.0
    cpf.space_before = Pt(3)
    cpf.space_after = Pt(2)
    cpf.first_line_indent = Pt(0)

    code_style = doc.styles.add_style('报告代码', WD_STYLE_TYPE.PARAGRAPH)
    code_style.base_style = normal
    config_style(code_style, '宋体', 'Consolas', 8.5)
    kpf = code_style.paragraph_format
    kpf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    kpf.line_spacing = 1.0
    kpf.space_before = Pt(0)
    kpf.space_after = Pt(0)
    kpf.left_indent = Cm(0.5)
    kpf.first_line_indent = Pt(0)

    ref_style = doc.styles.add_style('报告参考', WD_STYLE_TYPE.PARAGRAPH)
    ref_style.base_style = normal
    config_style(ref_style, '宋体', 'Times New Roman', 9.5)
    rpf = ref_style.paragraph_format
    rpf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    rpf.line_spacing = 1.3
    rpf.space_before = Pt(0)
    rpf.space_after = Pt(3)
    rpf.left_indent = Pt(21)
    rpf.first_line_indent = Pt(-21)

    for toc_name, toc_indent in (('TOC 1', 0), ('TOC 2', 21)):
        try:
            toc_style = doc.styles[toc_name]
        except KeyError:
            toc_style = doc.styles.add_style(toc_name, WD_STYLE_TYPE.PARAGRAPH)
        config_style(toc_style, '宋体', 'Times New Roman', 9)
        toc_style.paragraph_format.line_spacing = 1.0
        toc_style.paragraph_format.space_before = Pt(2)
        toc_style.paragraph_format.space_after = Pt(0)
        toc_style.paragraph_format.left_indent = Pt(toc_indent)

    h1 = doc.styles['Heading 1']
    config_style(h1, '黑体', 'Times New Roman', 15, bold=True)
    h1.paragraph_format.space_before = Pt(6)
    h1.paragraph_format.space_after = Pt(3)
    h1.paragraph_format.line_spacing = 1.2
    h1.paragraph_format.keep_with_next = True
    h1.paragraph_format.first_line_indent = Pt(0)

    def ensure_heading(name, level):
        try:
            st = doc.styles[name]
        except KeyError:
            st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            st.base_style = doc.styles['Normal']
            st.element.set(qn('w:styleId'), f'Heading{level}')
            st.element.find(qn('w:name')).set(qn('w:val'), name.lower())
            pPr = st.element.get_or_add_pPr()
            ol = OxmlElement('w:outlineLvl')
            ol.set(qn('w:val'), str(level - 1))
            pPr.append(ol)
        return st

    h2 = ensure_heading('Heading 2', 2)
    config_style(h2, '黑体', 'Times New Roman', 13, bold=True)
    h2.paragraph_format.space_before = Pt(4)
    h2.paragraph_format.space_after = Pt(2)
    h2.paragraph_format.line_spacing = 1.2
    h2.paragraph_format.keep_with_next = True
    h2.paragraph_format.first_line_indent = Pt(0)

    h3 = ensure_heading('Heading 3', 3)
    config_style(h3, '黑体', 'Times New Roman', 11.5, bold=True)
    h3.paragraph_format.space_before = Pt(4)
    h3.paragraph_format.space_after = Pt(2)
    h3.paragraph_format.line_spacing = 1.2
    h3.paragraph_format.keep_with_next = True
    h3.paragraph_format.first_line_indent = Pt(0)

    # 封面一
    p1 = doc.paragraphs[1]
    for r in list(p1.runs):
        r._r.getparent().remove(r._r)
    r = p1.add_run('(以论文、报告等形式考核专用)')
    r.font.size = Pt(12)
    r.font.name = '宋体'
    set_east_asia(r._element.get_or_add_rPr(), '宋体')
    br = p1.add_run()
    br.add_break()
    r2 = p1.add_run('二○二六～二○二七学年度第一学期')
    r2.font.size = Pt(12)
    r2.font.name = '宋体'
    set_east_asia(r2._element.get_or_add_rPr(), '宋体')

    t0 = doc.tables[0]
    reset_paragraph(t0.rows[0].cells[1].paragraphs[0], 'IB01018', size=12)
    reset_paragraph(t0.rows[0].cells[5].paragraphs[0], '软件工程')
    reset_paragraph(t0.rows[0].cells[9].paragraphs[0], '周小林')
    reset_paragraph(t0.rows[1].cells[1].paragraphs[0], '202400203131', size=7.5)
    reset_paragraph(t0.rows[1].cells[4].paragraphs[0], '黄俊伟', size=12)
    reset_paragraph(t0.rows[1].cells[8].paragraphs[0], '数据科学与大数据技术2024级', size=10)
    reset_paragraph(t0.rows[4].cells[2].paragraphs[0], '基于智能体闭环的共享单车智能调度系统设计与实现', size=12)

    # 封面二
    reset_paragraph(doc.paragraphs[15], '班    级：数据科学与大数据技术2024级')
    reset_paragraph(doc.paragraphs[17], '报 告 人：黄俊伟              学号：202400203131        ')
    reset_paragraph(doc.paragraphs[18], '实验地点：线上（本地开发环境 / Docker）')
    reset_paragraph(doc.paragraphs[19], '实验时间：2026 年 12 月 17 日 星期四')
    reset_paragraph(doc.paragraphs[20], '提交时间：2026 年 12 月 17 日')

    # 删除“参考提纲/成绩评定”页
    tpl_outline = doc.tables[2]
    tpl_outline._tbl.getparent().remove(tpl_outline._tbl)
    for p in list(doc.paragraphs)[21:]:
        p._p.getparent().remove(p._p)

    # 正文新节
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.5)
    sec.header_distance = Cm(1.5)
    sec.footer_distance = Cm(1.5)

    # 目录
    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.space_before = Pt(0)
    tp.paragraph_format.space_after = Pt(12)
    tr = tp.add_run('目  录')
    tr.font.size = Pt(18)
    tr.font.bold = True
    tr.font.name = '黑体'
    tr.font.color.rgb = RGBColor(0, 0, 0)
    set_east_asia(tr._element.get_or_add_rPr(), '黑体')

    toc_p = doc.add_paragraph()
    toc_p.paragraph_format.line_spacing = 1.0
    op = toc_p.add_run()
    fld_begin = OxmlElement('w:fldChar')
    fld_begin.set(qn('w:fldCharType'), 'begin')
    op._r.append(fld_begin)
    ip = toc_p.add_run()
    instr = OxmlElement('w:instrText')
    instr.set(qn('xml:space'), 'preserve')
    instr.text = ' TOC \\o "1-1" \\h \\z \\u '
    ip._r.append(instr)
    sp = toc_p.add_run()
    fld_sep = OxmlElement('w:fldChar')
    fld_sep.set(qn('w:fldCharType'), 'separate')
    sp._r.append(fld_sep)
    toc_p.add_run('（打开文档后按 Ctrl+A 再按 F9 可刷新目录）')
    ep = toc_p.add_run()
    fld_end = OxmlElement('w:fldChar')
    fld_end.set(qn('w:fldCharType'), 'end')
    ep._r.append(fld_end)

    doc.add_page_break()

    lines = MD.read_text(encoding='utf-8').splitlines()
    i = 0
    table_no = 0
    fig_no = 0

    while i < len(lines):
        line = lines[i].rstrip()
        s = line.strip()
        if not s:
            i += 1
            continue

        if s.startswith('```'):
            i += 1
            while i < len(lines) and not lines[i].strip().startswith('```'):
                cp = doc.add_paragraph(style='报告代码')
                cp.add_run(lines[i].rstrip())
                i += 1
            i += 1
            continue

        if s.startswith('# '):
            title = re.sub(r'第\s*(\d+)\s*章', r'第\1章', s[2:].strip())
            hp = doc.add_paragraph(style='Heading 1')
            hp.add_run(title)
            i += 1
            continue

        if s.startswith('## '):
            title = s[3:].strip()
            hp = doc.add_paragraph(style='Heading 2')
            hp.add_run(title)
            i += 1
            continue

        if s.startswith('!['):
            m = re.match(r'!\[(.*?)\]\((.*?)\)', s)
            alt, rel = m.group(1), m.group(2)
            img_path = (MD.parent / rel).resolve()
            fig_no += 1
            add_figure(doc, img_path, f'图{fig_no} {FIGURE_CAPTIONS.get(alt, alt)}')
            i += 1
            continue

        if s.startswith('|'):
            block = []
            while i < len(lines) and lines[i].strip().startswith('|'):
                block.append(lines[i].strip())
                i += 1
            rows = []
            for row in block:
                if re.fullmatch(r'\|[\s:\-\|]+\|', row):
                    continue
                cells = [c.strip() for c in row.strip('|').split('|')]
                rows.append(cells)
            table_no += 1
            assert len(TABLE_CAPTIONS) >= table_no, f'表题不足：{table_no}'
            add_table(doc, rows, f'表{table_no} {TABLE_CAPTIONS[table_no - 1]}')
            continue

        if re.match(r'^\[\d+\]', s):
            p = doc.add_paragraph(style='报告参考')
            add_inline(p, s, size=9.5)
            i += 1
            continue

        p = doc.add_paragraph(style='报告正文')
        add_inline(p, s, size=10.5)
        i += 1

    assert table_no == len(TABLE_CAPTIONS), f'实际表格 {table_no} 张，表题 {len(TABLE_CAPTIONS)} 条'

    settings = doc.settings.element
    update = OxmlElement('w:updateFields')
    update.set(qn('w:val'), 'true')
    settings.append(update)

    props = doc.core_properties
    props.title = '基于智能体闭环的共享单车智能调度系统设计与实现'
    props.author = '黄俊伟'
    props.subject = '2026-2027 学年第一学期《软件工程》课程大作业'

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f'saved {OUT}')


if __name__ == '__main__':
    build()

