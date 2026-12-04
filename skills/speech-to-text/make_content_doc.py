#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""把 content.json 渲染成「视频内容整理」docx（样式对齐参考稿）。

用法:
  python make_content_doc.py content.json -o "D:\\path\\标题_视频内容整理.docx"
  python make_content_doc.py --example          # 打印一份可直接改的示例 JSON

content.json 结构见同目录 templates/example_content.json 以及 SKILL.md 的
「视频内容整理文档」一节。脚本只负责排版，内容（分节、表、正文）由调用方提供。
"""
import argparse
import datetime
import json
import math
import os
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ACCENT = '175470'          # 标题青绿
ACCENT_DARK = '162235'     # 封面深蓝
ACCENT_CYAN = '37DCF2'     # 封面点缀青
TABLE_HEAD = '1B6B7A'
TABLE_ALT = 'EDF3F5'
TEXT_WIDTH_CM = 15.5       # 21 - 3 - 2.5

LOCALES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'locales.json')

_BUILTIN_LOCALES = {
    'zh': {
        'toc': '目  录',
        'footer': '视频内容整理文档',
        'transcript': '完整口播文字稿（全文收录）',
        'cover_title': '视频内容整理',
    },
    'en': {
        'toc': 'Contents',
        'footer': 'Video Content Report',
        'transcript': 'Full Transcript',
        'cover_title': 'Video Content Report',
    },
}


def _load_locales():
    data = {}
    try:
        with open(LOCALES_PATH, encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        data = {}
    packs = {}
    base = _BUILTIN_LOCALES['en']
    for code, pack in data.items():
        merged = dict(base)
        merged.update(pack)
        tr = (merged.get('transcript') or merged.get('h1_transcript')
              or base.get('transcript') or 'Full Transcript')
        merged['transcript'] = tr
        merged['h1_transcript'] = tr
        packs[str(code).lower()] = merged
    for code, pack in _BUILTIN_LOCALES.items():
        packs.setdefault(code, pack)
    for pack in packs.values():
        tr = (pack.get('transcript') or pack.get('h1_transcript')
              or 'Full Transcript')
        pack['transcript'] = tr
        pack['h1_transcript'] = tr
    return packs


LOCALES = _load_locales()

BODY_SUCCESSORS = (
    'w:shd', 'w:tabs', 'w:suppressAutoHyphens', 'w:kinsoku', 'w:wordWrap',
    'w:overflowPunct', 'w:topLinePunct', 'w:autoSpaceDE', 'w:autoSpaceDN',
    'w:bidi', 'w:adjustRightInd', 'w:snapToGrid', 'w:spacing', 'w:ind',
    'w:contextualSpacing', 'w:mirrorIndents', 'w:suppressOverlap', 'w:jc',
    'w:textDirection', 'w:textAlignment', 'w:textboxTightWrap', 'w:outlineLvl',
    'w:divId', 'w:cnfStyle', 'w:rPr', 'w:sectPr', 'w:pPrChange',
)


# ---------------------------------------------------------------- low level

def _hexrgb(value):
    return RGBColor.from_string(value.replace('#', '').upper())


def style_run(run, size=None, bold=None, italic=None, color=None,
              ascii_font=None, eastasia=None, spacing_twips=None):
    """设置 run 字体；spacing_twips 为字间距（twips，40=2pt）。"""
    if ascii_font:
        run.font.name = ascii_font
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    if ascii_font:
        rFonts.set(qn('w:ascii'), ascii_font)
        rFonts.set(qn('w:hAnsi'), ascii_font)
    if eastasia:
        rFonts.set(qn('w:eastAsia'), eastasia)
    if size is not None:
        run.font.size = Pt(size)
        szcs = rPr.find(qn('w:szCs'))
        if szcs is None:
            szcs = OxmlElement('w:szCs')
            rPr.insert_element_before(
                szcs, 'w:highlight', 'w:u', 'w:effect', 'w:bdr', 'w:shd',
                'w:fitText', 'w:vertAlign', 'w:rtl', 'w:cs', 'w:em', 'w:lang',
                'w:eastAsianLayout', 'w:specVanish', 'w:oMath')
        szcs.set(qn('w:val'), str(int(round(size * 2))))
    if bold is not None:
        run.font.bold = bold
        bcs = rPr.find(qn('w:bCs'))
        if bcs is None:
            bcs = OxmlElement('w:bCs')
            rPr.insert_element_before(
                bcs, 'w:i', 'w:iCs', 'w:caps', 'w:smallCaps', 'w:strike',
                'w:dstrike', 'w:outline', 'w:shadow', 'w:emboss', 'w:imprint',
                'w:noProof', 'w:snapToGrid', 'w:vanish', 'w:webHidden',
                'w:color', 'w:spacing', 'w:w', 'w:kern', 'w:position', 'w:sz',
                'w:szCs', 'w:highlight', 'w:u', 'w:effect', 'w:bdr', 'w:shd',
                'w:fitText', 'w:vertAlign', 'w:rtl', 'w:cs', 'w:em', 'w:lang',
                'w:eastAsianLayout', 'w:specVanish', 'w:oMath')
        bcs.set(qn('w:val'), '1' if bold else '0')
    if italic is not None:
        run.font.italic = italic
    if color:
        run.font.color.rgb = _hexrgb(color)
        col = rPr.find(qn('w:color'))
        for attr in ('themeColor', 'themeShade', 'themeTint'):
            key = qn('w:' + attr)
            if col is not None and col.get(key) is not None:
                del col.attrib[key]
    if spacing_twips is not None:
        sp = OxmlElement('w:spacing')
        sp.set(qn('w:val'), str(spacing_twips))
        rPr.insert_element_before(
            sp, 'w:w', 'w:kern', 'w:position', 'w:sz', 'w:szCs', 'w:highlight',
            'w:u', 'w:effect', 'w:bdr', 'w:shd', 'w:fitText', 'w:vertAlign',
            'w:rtl', 'w:cs', 'w:em', 'w:lang', 'w:eastAsianLayout',
            'w:specVanish', 'w:oMath')


def fmt_para(p, align=None, before=None, after=None, line=None,
             first_indent=None, left_indent=None, right_indent=None,
             keep_next=False):
    pf = p.paragraph_format
    if align is not None:
        pf.alignment = align
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if line is not None:
        pf.line_spacing = line
    if first_indent is not None:
        pf.first_line_indent = Pt(first_indent)
    if left_indent is not None:
        pf.left_indent = Pt(left_indent)
    if right_indent is not None:
        pf.right_indent = Pt(right_indent)
    if keep_next:
        pf.keep_with_next = True


def para_border(p, edge, color, sz, space=0):
    """给段落加边框；sz 单位 1/8 pt。"""
    pPr = p._p.get_or_add_pPr()
    pBdr = pPr.find(qn('w:pBdr'))
    if pBdr is None:
        pBdr = OxmlElement('w:pBdr')
        pPr.insert_element_before(pBdr, *BODY_SUCCESSORS)
    el = OxmlElement('w:' + edge)
    el.set(qn('w:val'), 'single')
    el.set(qn('w:color'), color)
    el.set(qn('w:sz'), str(sz))
    el.set(qn('w:space'), str(space))
    pBdr.append(el)


def set_line_at_least(p, twips):
    """段落行距 lineRule=atLeast（封面大标题 46pt）。"""
    pPr = p._p.get_or_add_pPr()
    spacing = pPr.find(qn('w:spacing'))
    if spacing is None:
        spacing = OxmlElement('w:spacing')
        pPr.insert_element_before(
            spacing, 'w:ind', 'w:contextualSpacing', 'w:mirrorIndents',
            'w:suppressOverlap', 'w:jc', 'w:textDirection', 'w:textAlignment',
            'w:textboxTightWrap', 'w:outlineLvl', 'w:divId', 'w:cnfStyle',
            'w:rPr', 'w:sectPr', 'w:pPrChange')
    spacing.set(qn('w:line'), str(twips))
    spacing.set(qn('w:lineRule'), 'atLeast')


def cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn('w:shd'))
    if shd is None:
        shd = OxmlElement('w:shd')
        tcPr.insert_element_before(
            shd, 'w:noWrap', 'w:tcMar', 'w:textDirection', 'w:tcFitText',
            'w:vAlign', 'w:hideMark', 'w:headers', 'w:cellIns', 'w:cellDel',
            'w:cellMerge', 'w:tcPrChange')
    shd.set(qn('w:fill'), fill)
    shd.set(qn('w:val'), 'clear')


def cell_margins(cell, top=80, left=120, bottom=80, right=120):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = tcPr.find(qn('w:tcMar'))
    if tcMar is None:
        tcMar = OxmlElement('w:tcMar')
        tcPr.insert_element_before(
            tcMar, 'w:textDirection', 'w:tcFitText', 'w:vAlign', 'w:hideMark',
            'w:headers', 'w:cellIns', 'w:cellDel', 'w:cellMerge', 'w:tcPrChange')
    for edge, val in (('top', top), ('left', left), ('bottom', bottom), ('right', right)):
        el = tcMar.find(qn('w:' + edge))
        if el is None:
            el = OxmlElement('w:' + edge)
            tcMar.append(el)
        el.set(qn('w:type'), 'dxa')
        el.set(qn('w:w'), str(val))


def table_borders(table, color='1B6B7A', inner='C8DDE2'):
    tblPr = table._tbl.tblPr
    borders = tblPr.find(qn('w:tblBorders'))
    if borders is None:
        borders = OxmlElement('w:tblBorders')
        tblPr.insert_element_before(
            borders, 'w:shd', 'w:tblLayout', 'w:tblCellMar', 'w:tblLook',
            'w:tblCaption', 'w:tblDescription', 'w:tblPrChange')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = borders.find(qn('w:' + edge))
        if el is None:
            el = OxmlElement('w:' + edge)
            borders.append(el)
        if edge in ('top', 'bottom'):
            el.set(qn('w:val'), 'single')
            el.set(qn('w:color'), color)
            el.set(qn('w:sz'), '2')
        elif edge == 'insideH':
            el.set(qn('w:val'), 'single')
            el.set(qn('w:color'), inner)
            el.set(qn('w:sz'), '1')
        else:
            el.set(qn('w:val'), 'none')
            el.set(qn('w:color'), 'FFFFFF')
            el.set(qn('w:sz'), '0')


def table_full_width(table):
    tblPr = table._tbl.tblPr
    tblW = tblPr.find(qn('w:tblW'))
    if tblW is None:
        tblW = OxmlElement('w:tblW')
        tblPr.insert_element_before(
            tblW, 'w:jc', 'w:tblCellSpacing', 'w:tblInd', 'w:tblBorders',
            'w:shd', 'w:tblLayout', 'w:tblCellMar', 'w:tblLook',
            'w:tblCaption', 'w:tblDescription', 'w:tblPrChange')
    tblW.set(qn('w:type'), 'pct')
    tblW.set(qn('w:w'), '5000')
    layout = tblPr.find(qn('w:tblLayout'))
    if layout is None:
        layout = OxmlElement('w:tblLayout')
        tblPr.insert_element_before(layout, 'w:tblCellMar', 'w:tblLook',
                                    'w:tblCaption', 'w:tblDescription',
                                    'w:tblPrChange')
    layout.set(qn('w:type'), 'fixed')


def set_col_widths(table, widths_cm):
    grid = table._tbl.tblGrid
    cols = grid.findall(qn('w:gridCol'))
    for gc, w in zip(cols, widths_cm):
        gc.set(qn('w:w'), str(int(Cm(w).twips)))
    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)


def row_flags(row, header=False):
    trPr = row._tr.get_or_add_trPr()
    cant = OxmlElement('w:cantSplit')
    trPr.append(cant)
    if header:
        th = OxmlElement('w:tblHeader')
        trPr.append(th)


def clear_cell(cell):
    ps = cell.paragraphs
    for p in ps[1:]:
        p._element.getparent().remove(p._element)
    p = cell.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    return p


def add_field(paragraph, instr, placeholder='1'):
    r1 = paragraph.add_run()
    fld = OxmlElement('w:fldChar')
    fld.set(qn('w:fldCharType'), 'begin')
    fld.set(qn('w:dirty'), 'true')
    r1._r.append(fld)
    r2 = paragraph.add_run()
    it = OxmlElement('w:instrText')
    it.set(qn('xml:space'), 'preserve')
    it.text = instr
    r2._r.append(it)
    r3 = paragraph.add_run()
    sep = OxmlElement('w:fldChar')
    sep.set(qn('w:fldCharType'), 'separate')
    r3._r.append(sep)
    if placeholder:
        paragraph.add_run(placeholder)
    r4 = paragraph.add_run()
    end = OxmlElement('w:fldChar')
    end.set(qn('w:fldCharType'), 'end')
    r4._r.append(end)


# ---------------------------------------------------------------- sections

def set_page(section, top_cm, right_cm, bottom_cm, left_cm):
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(top_cm)
    section.right_margin = Cm(right_cm)
    section.bottom_margin = Cm(bottom_cm)
    section.left_margin = Cm(left_cm)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.25)


def set_pgnum(section, fmt='decimal'):
    sectPr = section._sectPr
    pg = sectPr.find(qn('w:pgNumType'))
    if pg is None:
        pg = OxmlElement('w:pgNumType')
        sectPr.insert_element_before(
            pg, 'w:cols', 'w:formProt', 'w:vAlign', 'w:noEndnote', 'w:titlePg',
            'w:textDirection', 'w:bidi', 'w:rtlGutter', 'w:docGrid',
            'w:printerSettings', 'w:sectPrChange')
    pg.set(qn('w:fmt'), fmt)
    pg.set(qn('w:start'), '1')


def setup_header(section, text):
    section.header.is_linked_to_previous = False
    p = section.header.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para_border(p, 'bottom', 'C8DDE2', 2, 4)
    r = p.add_run(text or '')
    style_run(r, size=9, color='888888')


def setup_footer(section, fmt='arabic'):
    section.footer.is_linked_to_previous = False
    p = section.footer.paragraphs[0]
    for r in list(p.runs):
        r._r.getparent().remove(r._r)
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_field(p, ' PAGE \\* %s \\* MERGEFORMAT ' % fmt,
              'I' if fmt == 'ROMAN' else '1')
    for r in p.runs:
        style_run(r, size=9, color='888888')


# ---------------------------------------------------------------- builders

def space_out(text):
    """封面 kicker：字母之间双空格、单词之间五空格。"""
    if any('\u4e00' <= ch <= '\u9fff' for ch in text):
        return text.upper()
    words = [w for w in text.upper().split() if w]
    return '     '.join('  '.join(w) for w in words)


def add_cover(doc, cover, locale='zh'):
    sec = doc.sections[0]
    set_page(sec, 0, 0, 0, 0)

    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table_full_width(table)
    set_col_widths(table, [21])
    # 无边框
    tblPr = table._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        el = OxmlElement('w:' + edge)
        el.set(qn('w:val'), 'none')
        el.set(qn('w:color'), 'FFFFFF')
        el.set(qn('w:sz'), '0')
        borders.append(el)
    tblPr.insert_element_before(
        borders, 'w:shd', 'w:tblLayout', 'w:tblCellMar', 'w:tblLook',
        'w:tblCaption', 'w:tblDescription', 'w:tblPrChange')

    cell = table.cell(0, 0)
    cell.width = Cm(21)
    cell_shading(cell, ACCENT_DARK)

    trPr = table.rows[0]._tr.get_or_add_trPr()
    h = OxmlElement('w:trHeight')
    h.set(qn('w:val'), '16838')
    h.set(qn('w:hRule'), 'exact')
    trPr.append(h)

    # 1) 顶部留白
    p = cell.paragraphs[0]
    fmt_para(p, before=204.6)

    # 2) kicker
    kicker = (cover.get('kicker') or '').strip()
    if kicker:
        p = cell.add_paragraph()
        fmt_para(p, after=25, left_indent=60, right_indent=40)
        para_border(p, 'bottom', ACCENT_CYAN, 6, 8)
        r = p.add_run(space_out(kicker))
        style_run(r, size=9, color=ACCENT_CYAN, ascii_font='Calibri',
                  eastasia='SimHei', spacing_twips=40)

    # 3) 大标题（1-2 行，40pt）
    title_lines = cover.get('title_lines') or [cover.get('title', '视频内容整理')]
    for i, line in enumerate(title_lines):
        p = cell.add_paragraph()
        last = (i == len(title_lines) - 1)
        fmt_para(p, after=(15 if last else 5), left_indent=60)
        set_line_at_least(p, 920)
        r = p.add_run(line)
        style_run(r, size=40, bold=True, color='FFFFFF', ascii_font='Arial',
                  eastasia='SimHei')

    # 4) 副标题
    subtitle = (cover.get('subtitle') or '').strip()
    if subtitle:
        p = cell.add_paragraph()
        fmt_para(p, after=40, left_indent=60)
        r = p.add_run(subtitle)
        style_run(r, size=12, color='B0B8C0', ascii_font='Arial',
                  eastasia='Microsoft YaHei')

    # 5) 来源/时间/整理方式
    for key in ('source', 'published', 'organized', 'method'):
        text = (cover.get(key) or '').strip()
        if not text:
            continue
        p = cell.add_paragraph()
        fmt_para(p, after=4, left_indent=70)
        para_border(p, 'left', ACCENT_CYAN, 8, 12)
        r = p.add_run(text)
        style_run(r, size=12, color='90989F', ascii_font='Arial',
                  eastasia='Microsoft YaHei')

    # 6) 底部留白 + 页脚行
    p = cell.add_paragraph()
    fmt_para(p, before=204.6)

    p = cell.add_paragraph()
    fmt_para(p, before=10, left_indent=60, right_indent=40)
    para_border(p, 'top', ACCENT_CYAN, 2, 8)
    left = cover.get('footer_left') or LOCALES.get(locale, LOCALES['zh'])['footer']
    right = cover.get('footer_right') or datetime.date.today().strftime('%Y.%m')
    r = p.add_run(left)
    style_run(r, size=8, color='687078', ascii_font='Arial',
              eastasia='Microsoft YaHei')
    p.add_run(' ' * 40)
    r = p.add_run(right)
    style_run(r, size=8, color='687078', ascii_font='Arial',
              eastasia='Microsoft YaHei')


def add_toc_page(doc, header_text, headings, bookmarks, locale='zh'):
    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    set_page(sec, 2.54, 2.5, 2.54, 3.0)
    set_pgnum(sec, 'upperRoman')
    setup_header(sec, header_text)
    setup_footer(sec, 'ROMAN')

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fmt_para(p, before=24, after=18)
    r = p.add_run(LOCALES.get(locale, LOCALES['zh'])['toc'])
    style_run(r, size=16, bold=True, ascii_font='Times New Roman',
              eastasia='SimHei')

    page_runs = []
    for (level, text), anchor in zip(headings, bookmarks):
        p = doc.add_paragraph(style='TOC 1' if level == 1 else 'TOC 2')
        p.paragraph_format.tab_stops.add_tab_stop(
            Cm(15.5), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        link = OxmlElement('w:hyperlink')
        link.set(qn('w:anchor'), anchor)
        link.set(qn('w:history'), '1')
        p._p.append(link)
        r = p.add_run(text)
        style_run(r, size=12, color='000000')
        link.append(r._r)
        r = p.add_run('\t')
        link.append(r._r)
        r = p.add_run('1')
        style_run(r, size=12, color='000000')
        link.append(r._r)
        page_runs.append(r)
    return page_runs


def add_data_table(doc, header, rows, widths_cm=None):
    ncol = len(header)
    if not widths_cm:
        widths_cm = [TEXT_WIDTH_CM / ncol] * ncol
    if abs(sum(widths_cm) - TEXT_WIDTH_CM) > 0.6:
        scale = TEXT_WIDTH_CM / sum(widths_cm)
        widths_cm = [w * scale for w in widths_cm]

    table = doc.add_table(rows=1 + len(rows), cols=ncol)
    table.autofit = False
    table_full_width(table)
    table_borders(table)
    set_col_widths(table, widths_cm)

    # header
    hrow = table.rows[0]
    row_flags(hrow, header=True)
    for i, text in enumerate(header):
        cell = hrow.cells[i]
        cell_shading(cell, TABLE_HEAD)
        cell_margins(cell)
        p = clear_cell(cell)
        fmt_para(p, line=1.3, after=0)
        r = p.add_run(str(text))
        style_run(r, size=10.5, bold=True, color='FFFFFF')

    # body
    for ri, row in enumerate(rows):
        tr = table.rows[ri + 1]
        row_flags(tr, header=False)
        fill = TABLE_ALT if ri % 2 == 0 else 'FFFFFF'
        values = list(row) + [''] * (ncol - len(row))
        for ci, text in enumerate(values[:ncol]):
            cell = tr.cells[ci]
            cell_shading(cell, fill)
            cell_margins(cell)
            p = clear_cell(cell)
            fmt_para(p, line=1.3, after=0)
            r = p.add_run(str(text))
            style_run(r, size=10.5, color='000000')
    # 表后留一点空
    return table


def add_body_p(doc, text):
    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=4, line=1.3,
             first_indent=24)
    r = p.add_run(text)
    style_run(r, size=12, color='000000')
    return p


def add_caption(doc, text):
    p = doc.add_paragraph(style='Table Caption')
    r = p.add_run(text)
    style_run(r, size=10.5, bold=True, color='595959')


def add_note(doc, text):
    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=6, line=1.3,
             first_indent=24)
    r = p.add_run(text)
    style_run(r, size=10.5, italic=True, color='808080')


def add_transcript_line(doc, time_text, text):
    p = doc.add_paragraph()
    fmt_para(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=3, line=1.3,
             first_indent=24)
    r = p.add_run('[%s]  ' % time_text)
    style_run(r, size=10.5, bold=True, color='1B6B7A')
    r = p.add_run(text)
    style_run(r, size=12, color='000000')


def add_heading(doc, text, level, bookmark=None, bookmark_id=None):
    p = doc.add_paragraph(style='Heading %d' % level)
    if bookmark:
        start = OxmlElement('w:bookmarkStart')
        start.set(qn('w:id'), str(bookmark_id))
        start.set(qn('w:name'), bookmark)
        ppr = p._p.pPr
        if ppr is not None:
            ppr.addnext(start)
        else:
            p._p.insert(0, start)
        end = OxmlElement('w:bookmarkEnd')
        end.set(qn('w:id'), str(bookmark_id))
    r = p.add_run(text)
    style_run(r, size=(16 if level == 1 else 14), bold=True, color=ACCENT,
              ascii_font='Calibri', eastasia='SimHei')
    if bookmark:
        p._p.append(end)


# ---------------------------------------------------------------- 分页与目录

PAGE_BUDGET = 660.0      # pt；比 697.9 留约 5% 余量，防止估算误差把分页挤掉
HEIGHT_INFLATE = 1.00    # 估算高度系数（1.0 = 不再额外上浮）
LINE_FACTOR = 2.10       # 校准值：Word 中文 12pt + 1.3 倍行距（含文档网格）约 2.10em
TABLE_LINE_FACTOR = 1.80 # 表格 10.5pt 行高约 1.80em
CAP_FACTOR = 0.78        # 校准值：有效行宽系数（标点/禁则导致提前换行）
TEXT_W_PT = 15.5 / 2.54 * 72  # 439.4pt


def _em_width(s):
    total = 0.0
    for ch in s:
        o = ord(ch)
        if 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF or o >= 0x4E00:
            total += 1.0
        elif ch in '，。！？；：“”‘’（）《》〈〉、—…·【】〔〕':
            total += 1.0
        elif ch == ' ':
            total += 0.26
        elif o < 128:
            total += 0.50
        else:
            total += 0.55
    return total


def _count_lines(text, size, width, first_indent=0.0):
    cap = (width / size) * CAP_FACTOR
    first_cap = ((width - first_indent) / size) * CAP_FACTOR
    remaining = _em_width(text)
    if remaining <= first_cap:
        return 1
    remaining -= first_cap
    return 1 + int(math.ceil(remaining / cap))


def _pstyle(el):
    ppr = el.find(qn('w:pPr'))
    if ppr is None:
        return ''
    st = ppr.find(qn('w:pStyle'))
    return st.get(qn('w:val')) if st is not None else ''


def _para_height(el):
    text = ''.join(t.text or '' for t in el.iter(qn('w:t')))
    sizes = []
    for r in el.iter(qn('w:r')):
        rpr = r.find(qn('w:rPr'))
        if rpr is None:
            continue
        sz = rpr.find(qn('w:sz'))
        if sz is not None:
            try:
                sizes.append(int(sz.get(qn('w:val'))) / 2.0)
            except ValueError:
                pass
    size = max(sizes) if sizes else 12.0
    sid = _pstyle(el)
    before, after, line, indent = 0.0, 4.0, 1.3, 0.0
    if sid == 'Heading1':
        before, after, size = 18.0, 8.0, 16.0
    elif sid == 'Heading2':
        before, after, size = 12.0, 6.0, 14.0
    elif sid == 'TableCaption':
        before, after, size = 8.0, 4.0, 10.5
    ppr = el.find(qn('w:pPr'))
    if ppr is not None:
        sp = ppr.find(qn('w:spacing'))
        if sp is not None:
            if sp.get(qn('w:before')):
                before = float(sp.get(qn('w:before'))) / 20.0
            if sp.get(qn('w:after')):
                after = float(sp.get(qn('w:after'))) / 20.0
            if sp.get(qn('w:line')):
                line = float(sp.get(qn('w:line'))) / 240.0
        ind = ppr.find(qn('w:ind'))
        if ind is not None and ind.get(qn('w:firstLine')):
            indent = float(ind.get(qn('w:firstLine'))) / 20.0
    lines = _count_lines(text, size, TEXT_W_PT, indent) if text else 1
    h = before + lines * size * LINE_FACTOR * (line / 1.3) + after
    return h * HEIGHT_INFLATE


def _table_height(el):
    rows = el.findall(qn('w:tr'))
    if not rows:
        return 0.0
    grid = el.find(qn('w:tblGrid'))
    widths = []
    if grid is not None:
        for gc in grid.findall(qn('w:gridCol')):
            widths.append(float(gc.get(qn('w:w'))) / 20.0)
    ncol = len(rows[0].findall(qn('w:tc')))
    if not widths:
        widths = [TEXT_W_PT / max(1, ncol)] * ncol
    total = 0.0
    for tr in rows:
        cells = tr.findall(qn('w:tc'))
        max_lines = 1
        for ci, tc in enumerate(cells):
            txt = ''.join(t.text or '' for t in tc.iter(qn('w:t')))
            avail = max(20.0, widths[min(ci, len(widths) - 1)] - 12.0)
            max_lines = max(max_lines, _count_lines(txt, 10.5, avail))
        total += max_lines * 10.5 * TABLE_LINE_FACTOR + 8.0
    return total * HEIGHT_INFLATE


def _block_height(el):
    tag = el.tag.split('}')[-1]
    if tag == 'tbl':
        return _table_height(el)
    return _para_height(el)


def _body_children(doc):
    body = doc.element.body
    children = list(body)
    start = 0
    for i, ch in enumerate(children):
        for sp in ch.iter(qn('w:sectPr')):
            pg = sp.find(qn('w:pgNumType'))
            if pg is not None and pg.get(qn('w:fmt')) == 'upperRoman':
                start = i + 1
    return children[start:]


def _groups(children):
    i = 0
    while i < len(children):
        ch = children[i]
        if (ch.tag == qn('w:p') and _pstyle(ch) == 'TableCaption'
                and i + 1 < len(children)
                and children[i + 1].tag == qn('w:tbl')):
            yield [ch, children[i + 1]]
            i += 2
        else:
            yield [ch]
            i += 1


def _add_page_break_before(el):
    ppr = el.find(qn('w:pPr'))
    if ppr is None:
        ppr = OxmlElement('w:pPr')
        el.insert(0, ppr)
    if ppr.find(qn('w:pageBreakBefore')) is not None:
        return
    pbb = OxmlElement('w:pageBreakBefore')
    ppr.insert_element_before(
        pbb, 'w:framePr', 'w:widowControl', 'w:numPr', 'w:suppressLineNumbers',
        'w:pBdr', 'w:shd', 'w:tabs', 'w:suppressAutoHyphens', 'w:kinsoku',
        'w:wordWrap', 'w:overflowPunct', 'w:topLinePunct', 'w:autoSpaceDE',
        'w:autoSpaceDN', 'w:bidi', 'w:adjustRightInd', 'w:snapToGrid',
        'w:spacing', 'w:ind', 'w:contextualSpacing', 'w:mirrorIndents',
        'w:suppressOverlap', 'w:jc', 'w:textDirection', 'w:textAlignment',
        'w:textboxTightWrap', 'w:outlineLvl', 'w:divId', 'w:cnfStyle',
        'w:rPr', 'w:sectPr', 'w:pPrChange')


def paginate_body(doc):
    """按版面估算插入分页符，并返回 [(heading_text, page)]。"""
    page, y = 1, 0.0
    heading_pages = []
    for group in _groups(_body_children(doc)):
        h = sum(_block_height(ch) for ch in group)
        if y + h > PAGE_BUDGET and y > 0:
            _add_page_break_before(group[0])
            page += 1
            y = 0.0
        for ch in group:
            if ch.tag == qn('w:p'):
                sid = _pstyle(ch)
                if sid in ('Heading1', 'Heading2'):
                    text = ''.join(t.text or '' for t in ch.iter(qn('w:t')))
                    heading_pages.append((text, page))
        y += h
        while y > PAGE_BUDGET:
            page += 1
            y -= PAGE_BUDGET
    return heading_pages


def collect_headings(spec, locale='zh'):
    heads = []
    for block in spec.get('blocks') or []:
        t = block.get('type')
        if t == 'h1':
            heads.append((1, block.get('text', '')))
        elif t == 'h2':
            heads.append((2, block.get('text', '')))
    tr = spec.get('transcript') or {}
    if tr.get('lines'):
        heads.append((1, tr.get('heading') or
                      LOCALES.get(locale, LOCALES['zh'])['transcript']))
    return heads


def apply_toc_pages(page_runs, headings, heading_pages):
    buckets = {}
    for text, page in heading_pages:
        buckets.setdefault(text, []).append(page)
    used = {}
    for run, (_level, text) in zip(page_runs, headings):
        lst = buckets.get(text) or [1]
        k = used.get(text, 0)
        run.text = str(lst[k] if k < len(lst) else lst[-1])
        used[text] = k + 1


# ---------------------------------------------------------------- main

def _add_style(doc, name, sid):
    try:
        st = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    except ValueError:
        st = doc.styles[name]
    st.element.set(qn('w:styleId'), sid)
    return st


def setup_toc_styles(doc):
    for name, sid, indent in (('TOC 1', 'TOC1', 0.0), ('TOC 2', 'TOC2', 18.0)):
        st = _add_style(doc, name, sid)
        st.base_style = doc.styles['Normal']
        st.font.size = Pt(12)
        st.font.color.rgb = _hexrgb('000000')
        st.paragraph_format.space_before = Pt(6)
        st.paragraph_format.space_after = Pt(3)
        st.paragraph_format.line_spacing = 1.3
        if indent:
            st.paragraph_format.left_indent = Pt(indent)


def setup_caption_style(doc):
    st = _add_style(doc, 'Table Caption', 'TableCaption')
    st.base_style = doc.styles['Normal']
    st.font.size = Pt(10.5)
    st.font.bold = True
    st.font.color.rgb = _hexrgb('595959')
    st.paragraph_format.space_before = Pt(8)
    st.paragraph_format.space_after = Pt(4)
    st.paragraph_format.line_spacing = 1.3


def build(spec, output):
    doc = Document()

    # 文档默认字体：Calibri / 宋体 12pt，行距 1.3
    styles_el = doc.styles.element
    rpr = styles_el.find(qn('w:docDefaults')).find(qn('w:rPrDefault')).find(qn('w:rPr'))
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.insert(0, rfonts)
    rfonts.set(qn('w:ascii'), 'Calibri')
    rfonts.set(qn('w:hAnsi'), 'Calibri')
    rfonts.set(qn('w:eastAsia'), 'SimSun')
    for tag, val in (('w:color', '000000'), ('w:sz', '24'), ('w:szCs', '24')):
        el = rpr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rpr.append(el)
        el.set(qn('w:val'), val)
    ppr = styles_el.find(qn('w:docDefaults')).find(qn('w:pPrDefault')).find(qn('w:pPr'))
    spacing = ppr.find(qn('w:spacing'))
    if spacing is None:
        spacing = OxmlElement('w:spacing')
        ppr.append(spacing)
    spacing.set(qn('w:line'), '312')

    # 标题样式
    for name, size, before, after in (('Heading 1', 16, 18, 8),
                                      ('Heading 2', 14, 12, 6)):
        st = doc.styles[name]
        st.font.name = 'Calibri'
        st.element.rPr.rFonts.set(qn('w:eastAsia'), 'SimHei')
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = _hexrgb(ACCENT)
        col = st.element.rPr.find(qn('w:color'))
        for attr in ('themeColor', 'themeShade', 'themeTint'):
            key = qn('w:' + attr)
            if col is not None and col.get(key) is not None:
                del col.attrib[key]
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.line_spacing = 1.3
        # 参考稿没有 keepNext/keepLines；去掉以免标题在页底整体挪页、破坏分页计算
        pPr = st.element.pPr
        if pPr is not None:
            for tag in ('w:keepNext', 'w:keepLines'):
                el = pPr.find(qn(tag))
                if el is not None:
                    pPr.remove(el)

    setup_toc_styles(doc)
    setup_caption_style(doc)
    locale = str(spec.get('locale') or 'en').lower()
    locale = locale.replace('_', '-').split('-')[0]
    if locale not in LOCALES:
        locale = 'en'
    headings = collect_headings(spec, locale)
    bookmarks = ['_Toc_%03d' % (i + 1) for i in range(len(headings))]

    cover = spec.get('cover') or {}
    add_cover(doc, cover, locale)
    page_runs = add_toc_page(doc, cover.get('header') or '', headings, bookmarks, locale)

    sec = doc.add_section(WD_SECTION.NEW_PAGE)
    set_page(sec, 2.54, 2.5, 2.54, 3.0)
    set_pgnum(sec, 'decimal')
    setup_header(sec, cover.get('header') or cover.get('subtitle') or cover.get('title'))
    setup_footer(sec, 'arabic')

    hidx = 0
    for block in spec.get('blocks') or []:
        t = block.get('type')
        if t == 'h1':
            add_heading(doc, block.get('text', ''), 1,
                        bookmarks[hidx], hidx + 1)
            hidx += 1
        elif t == 'h2':
            add_heading(doc, block.get('text', ''), 2,
                        bookmarks[hidx], hidx + 1)
            hidx += 1
        elif t == 'caption':
            add_caption(doc, block.get('text', ''))
        elif t == 'table':
            add_data_table(doc, block.get('header') or [], block.get('rows') or [],
                           block.get('widths_cm'))
        elif t == 'note':
            add_note(doc, block.get('text', ''))
        else:  # p
            add_body_p(doc, block.get('text', ''))

    tr = spec.get('transcript') or {}
    lines = tr.get('lines') or []
    if lines:
        add_heading(doc, tr.get('heading') or LOCALES[locale]['transcript'], 1,
                    bookmarks[hidx], hidx + 1)
        if tr.get('note'):
            add_note(doc, tr['note'])
        for item in lines:
            if isinstance(item, (list, tuple)):
                ts, text = item[0], item[1]
            else:
                ts, text = item.get('time', ''), item.get('text', '')
            add_transcript_line(doc, str(ts), str(text))

    # 先算版面、补分页符，再把页码写回目录（目录为静态条目，打开即显示）
    heading_pages = paginate_body(doc)
    apply_toc_pages(page_runs, headings, heading_pages)

    cp = doc.core_properties
    cp.title = (cover.get('subtitle') or cover.get('title') or '视频内容整理')
    cp.author = LOCALES.get(locale, LOCALES['en']).get('cover_title', 'Video Content Report')
    cp.comments = 'Generated by video-content-doc'

    outdir = os.path.dirname(os.path.abspath(output))
    if outdir:
        os.makedirs(outdir, exist_ok=True)
    doc.save(output)
    body = doc.element.body
    return {
        'output': output,
        'toc': len(page_runs),
        'breaks': len(list(body.iter(qn('w:pageBreakBefore')))),
        'links': len(list(body.iter(qn('w:hyperlink')))),
    }


EXAMPLE = {
    "locale": "zh",
    "cover": {
        "kicker": "TODAY AI",
        "title_lines": ["Today AI", "个人 AI 初体验"],
        "subtitle": "B站视频《标题》内容完整整理",
        "source": "视频来源：哔哩哔哩 BVxxxxxxxxxx（UP 主：某某）",
        "published": "发布时间：2026 年 1 月 1 日 · 时长 10 分 00 秒",
        "organized": "整理时间：2026 年 1 月 2 日",
        "method": "整理方式：音频离线转写，简介与标签交叉校对",
        "footer_left": "视频内容整理文档",
        "footer_right": "2026.01",
        "header": "标题 · 视频内容整理"
    },
    "blocks": [
        {"type": "h1", "text": "一、视频概况"},
        {"type": "caption", "text": "表 1  视频基本信息"},
        {"type": "table", "widths_cm": [3.7, 11.8],
         "header": ["项目", "内容"],
         "rows": [["视频标题", "..."], ["UP 主", "..."],
                  ["发布平台 / 时间", "..."], ["播放数据", "..."],
                  ["视频链接", "..."], ["视频标签", "..."]]},
        {"type": "p", "text": "视频官方简介原文：..."},
        {"type": "h2", "text": "1.1 整理说明（请先读）"},
        {"type": "p", "text": "本文档由音频离线转写生成，再经人工校对……"},
        {"type": "h1", "text": "二、核心论点"},
        {"type": "p", "text": "……"},
        {"type": "h1", "text": "三、内容逐节详解"},
        {"type": "h2", "text": "3.1 小节标题（00:30 起）"},
        {"type": "p", "text": "……"},
        {"type": "caption", "text": "表 2  要点总览"},
        {"type": "table", "widths_cm": [3.1, 6.5, 5.9],
         "header": ["项目", "要点", "备注"], "rows": [["...", "...", "..."]]},
        {"type": "h1", "text": "四、评论区风向（热评与弹幕）"},
        {"type": "p", "text": "……（未抓取到评论时整节省略，不要编造）"},
        {"type": "h1", "text": "五、补充提醒（整理者核对）"},
        {"type": "p", "text": "……"}
    ],
    "transcript": {
        "heading": "六、完整口播文字稿（全文收录）",
        "note": "以下为全部口播内容；方括号为该段落起始时间点（分秒）。同音字与专有名词已校对，口语语气保留原样。",
        "lines": [{"time": "00:00", "text": "……"}]
    }
}


def main():
    ap = argparse.ArgumentParser(description='生成「视频内容整理」docx')
    ap.add_argument('content', nargs='?', help='content.json 路径')
    ap.add_argument('-o', '--out', help='输出 docx 路径')
    ap.add_argument('--example', action='store_true', help='打印示例 JSON')
    args = ap.parse_args()
    if args.example:
        print(json.dumps(EXAMPLE, ensure_ascii=False, indent=2))
        return
    if not args.content:
        ap.error('缺少 content.json（或使用 --example 查看结构）')
    with open(args.content, encoding='utf-8') as f:
        spec = json.load(f)
    out = args.out or os.path.splitext(args.content)[0] + '.docx'
    stats = build(spec, out)
    print('OK docx -> %s  toc=%d  pagebreaks=%d  links=%d'
          % (os.path.abspath(out), stats['toc'], stats['breaks'], stats['links']))


if __name__ == '__main__':
    main()

