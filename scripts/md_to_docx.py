#!/usr/bin/env python3
"""将 Markdown 论文草稿导出为符合工科排版规范的 Word (.docx) 文档。

支持四种预设模板 (--profile)：
  - zh-thesis  : 中文工科学位论文（A4，3.0 cm 页边距，宋体小四 12pt + Times New Roman，
                 20pt 固定行距，黑体标题，分节符+罗马/阿拉伯页码，三线表，居中公式编号）
  - zh-journal : 中文工科核心期刊（A4，宋体五号 10.5pt + Times New Roman，20pt 固定行距，三线表）
  - ieee       : IEEE 期刊/会议（US Letter，标题通栏 + 正文双栏，10pt Times New Roman，三线表）
  - elsevier   : Elsevier/Springer 审稿初稿（A4，单栏，12pt Times New Roman，1.5 倍行距，页码）

依赖：python-docx (>= 1.0)
用法：
    python md_to_docx.py paper.md --profile zh-thesis --out thesis.docx
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    from docx import Document
    from docx.enum.section import WD_SECTION
    from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Inches, Pt, RGBColor
except ImportError:  # pragma: no cover - runtime guard when python-docx is absent
    Document = None  # type: ignore[assignment]


@dataclass(frozen=True)
class ProfileConfig:
    """排版模板参数配置。"""

    name: str
    page_width_cm: float
    page_height_cm: float
    margin_top_cm: float
    margin_bottom_cm: float
    margin_left_cm: float
    margin_right_cm: float
    ascii_font: str
    east_asia_font: str
    heading_east_asia_font: str
    body_size_pt: float
    line_spacing_pt: float | None
    line_spacing_multiple: float | None
    two_column_body: bool
    split_front_matter: bool
    title_size_pt: float
    h1_size_pt: float
    h2_size_pt: float
    h3_size_pt: float
    table_size_pt: float


PROFILES: dict[str, ProfileConfig] = {
    "zh-thesis": ProfileConfig(
        name="zh-thesis",
        page_width_cm=21.0,
        page_height_cm=29.7,
        margin_top_cm=3.0,
        margin_bottom_cm=3.0,
        margin_left_cm=3.0,
        margin_right_cm=3.0,
        ascii_font="Times New Roman",
        east_asia_font="宋体",
        heading_east_asia_font="黑体",
        body_size_pt=12.0,  # 小四号
        line_spacing_pt=20.0,
        line_spacing_multiple=None,
        two_column_body=False,
        split_front_matter=True,
        title_size_pt=18.0,  # 小二
        h1_size_pt=16.0,     # 三号
        h2_size_pt=14.0,     # 四号
        h3_size_pt=12.0,     # 小四
        table_size_pt=10.5,  # 五号
    ),
    "zh-journal": ProfileConfig(
        name="zh-journal",
        page_width_cm=21.0,
        page_height_cm=29.7,
        margin_top_cm=2.5,
        margin_bottom_cm=2.5,
        margin_left_cm=2.2,
        margin_right_cm=2.2,
        ascii_font="Times New Roman",
        east_asia_font="宋体",
        heading_east_asia_font="黑体",
        body_size_pt=10.5,  # 五号
        line_spacing_pt=20.0,
        line_spacing_multiple=None,
        two_column_body=False,
        split_front_matter=False,
        title_size_pt=18.0,
        h1_size_pt=14.0,     # 四号
        h2_size_pt=12.0,     # 小四
        h3_size_pt=10.5,     # 五号
        table_size_pt=9.0,   # 小五号
    ),
    "ieee": ProfileConfig(
        name="ieee",
        page_width_cm=21.59,   # 8.5 in (US Letter)
        page_height_cm=27.94,  # 11.0 in
        margin_top_cm=1.905,   # 0.75 in
        margin_bottom_cm=2.54, # 1.0 in
        margin_left_cm=1.60,   # ~0.63 in
        margin_right_cm=1.60,
        ascii_font="Times New Roman",
        east_asia_font="宋体",
        heading_east_asia_font="Times New Roman",
        body_size_pt=10.0,
        line_spacing_pt=None,
        line_spacing_multiple=1.0,
        two_column_body=True,
        split_front_matter=False,
        title_size_pt=24.0,
        h1_size_pt=10.0,
        h2_size_pt=10.0,
        h3_size_pt=10.0,
        table_size_pt=8.0,
    ),
    "elsevier": ProfileConfig(
        name="elsevier",
        page_width_cm=21.0,
        page_height_cm=29.7,
        margin_top_cm=2.54,
        margin_bottom_cm=2.54,
        margin_left_cm=2.54,
        margin_right_cm=2.54,
        ascii_font="Times New Roman",
        east_asia_font="宋体",
        heading_east_asia_font="Times New Roman",
        body_size_pt=12.0,
        line_spacing_pt=None,
        line_spacing_multiple=1.5,
        two_column_body=False,
        split_front_matter=False,
        title_size_pt=16.0,
        h1_size_pt=13.0,
        h2_size_pt=12.0,
        h3_size_pt=12.0,
        table_size_pt=10.0,
    ),
}

INLINE_TOKEN_RE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*#*\s*$")
TABLE_SEP_RE = re.compile(r"^\|?\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)+\|?$")
BULLET_RE = re.compile(r"^\s*[-*+]\s+(.+)$")
ORDERED_RE = re.compile(r"^\s*(\d+)[\.\)]\s+(.+)$")
TAG_RE = re.compile(r"\\tag\{([^}]+)\}")
FRONT_MATTER_HEADINGS = {"摘要", "abstract", "目录", "contents", "符号说明", "缩略语"}


def set_run_fonts(run, ascii_font: str, east_asia_font: str, size_pt: float | None = None, bold: bool | None = None, italic: bool | None = None) -> None:
    """设置 Run 的中英混排字体（w:ascii / w:hAnsi / w:eastAsia）。"""
    run.font.name = ascii_font
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:eastAsia"), east_asia_font)
    if size_pt is not None:
        run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def set_style_fonts(style, ascii_font: str, east_asia_font: str, size_pt: float) -> None:
    """设置全局样式的中英混排字体。"""
    style.font.name = ascii_font
    style.font.size = Pt(size_pt)
    rPr = style.element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)
    rFonts.set(qn("w:eastAsia"), east_asia_font)


def configure_section_geometry(section, cfg: ProfileConfig) -> None:
    """应用纸张尺寸与页边距。"""
    section.page_width = Cm(cfg.page_width_cm)
    section.page_height = Cm(cfg.page_height_cm)
    section.top_margin = Cm(cfg.margin_top_cm)
    section.bottom_margin = Cm(cfg.margin_bottom_cm)
    section.left_margin = Cm(cfg.margin_left_cm)
    section.right_margin = Cm(cfg.margin_right_cm)


def set_section_columns(section, num_cols: int = 2, space_pt: float = 14.0) -> None:
    """设置分栏（用于 IEEE 双栏正文）。"""
    sectPr = section._sectPr
    cols = sectPr.find(qn("w:cols"))
    if cols is None:
        cols = OxmlElement("w:cols")
        sectPr.append(cols)
    cols.set(qn("w:num"), str(num_cols))
    cols.set(qn("w:space"), str(int(space_pt * 20)))


def set_page_number_format(section, fmt: str = "decimal", start: int = 1) -> None:
    """设置节的页码格式（lowerRoman / upperRoman / decimal）与起始值。"""
    sectPr = section._sectPr
    for child in list(sectPr):
        if child.tag == qn("w:pgNumType"):
            sectPr.remove(child)
    pg_num = OxmlElement("w:pgNumType")
    pg_num.set(qn("w:fmt"), fmt)
    pg_num.set(qn("w:start"), str(start))
    sectPr.append(pg_num)


def add_page_number_footer(section, cfg: ProfileConfig) -> None:
    """在页脚居中插入动态 PAGE 域。"""
    footer = section.footer
    footer.is_linked_to_previous = False
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    set_run_fonts(run, cfg.ascii_font, cfg.east_asia_font, size_pt=10.5)
    for fld_type in ("begin", "instr", "separate", "end"):
        if fld_type == "instr":
            instr = OxmlElement("w:instrText")
            instr.set(qn("xml:space"), "preserve")
            instr.text = " PAGE "
            run._r.append(instr)
        else:
            fld = OxmlElement("w:fldChar")
            fld.set(qn("w:fldCharType"), fld_type)
            run._r.append(fld)


def _set_border_attrs(el, val: str = "single", sz: str = "6", color: str = "000000") -> None:
    el.set(qn("w:val"), val)
    el.set(qn("w:sz"), sz)
    el.set(qn("w:space"), "0")
    el.set(qn("w:color"), color)


def apply_three_line_table(table) -> None:
    """为表格应用标准工科三线表边框：顶线 1.5pt、底线 1.5pt、栏目线 0.75pt，无竖线与内横线。"""
    tblPr = table._tbl.tblPr
    tblBorders = tblPr.find(qn("w:tblBorders"))
    if tblBorders is None:
        tblBorders = OxmlElement("w:tblBorders")
        tblPr.append(tblBorders)
    else:
        tblBorders.clear()

    top = OxmlElement("w:top")
    _set_border_attrs(top, sz="12")  # 12 * 1/8 pt = 1.5 pt
    tblBorders.append(top)

    bottom = OxmlElement("w:bottom")
    _set_border_attrs(bottom, sz="12")
    tblBorders.append(bottom)

    for side in ("left", "right", "insideV", "insideH"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        tblBorders.append(el)

    if len(table.rows) > 0:
        # 跨页时自动重复表头行
        trPr = table.rows[0]._tr.get_or_add_trPr()
        if trPr.find(qn("w:tblHeader")) is None:
            trPr.append(OxmlElement("w:tblHeader"))
        for cell in table.rows[0].cells:
            tcPr = cell._tc.get_or_add_tcPr()
            tcBorders = tcPr.find(qn("w:tcBorders"))
            if tcBorders is None:
                tcBorders = OxmlElement("w:tcBorders")
                tcPr.append(tcBorders)
            tc_bottom = OxmlElement("w:bottom")
            _set_border_attrs(tc_bottom, sz="6")  # 0.75 pt
            tcBorders.append(tc_bottom)


def clear_table_borders(table) -> None:
    """清除表格所有边框（用于三列无边框公式排版）。"""
    tblPr = table._tbl.tblPr
    tblBorders = tblPr.find(qn("w:tblBorders"))
    if tblBorders is None:
        tblBorders = OxmlElement("w:tblBorders")
        tblPr.append(tblBorders)
    else:
        tblBorders.clear()
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        tblBorders.append(el)


def add_formatted_runs(paragraph, text: str, cfg: ProfileConfig, size_pt: float, base_bold: bool = False) -> None:
    """解析行内加粗、斜体与行内代码并写入段落。"""
    pos = 0
    for match in INLINE_TOKEN_RE.finditer(text):
        if match.start() > pos:
            run = paragraph.add_run(text[pos : match.start()])
            set_run_fonts(run, cfg.ascii_font, cfg.east_asia_font, size_pt=size_pt, bold=base_bold)
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            set_run_fonts(run, cfg.ascii_font, cfg.east_asia_font, size_pt=size_pt, bold=True)
        elif token.startswith("*") and token.endswith("*"):
            run = paragraph.add_run(token[1:-1])
            set_run_fonts(run, cfg.ascii_font, cfg.east_asia_font, size_pt=size_pt, bold=base_bold, italic=True)
        else:
            run = paragraph.add_run(token[1:-1])
            set_run_fonts(run, "Consolas", cfg.east_asia_font, size_pt=max(size_pt - 0.5, 8.0), bold=base_bold)
        pos = match.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        set_run_fonts(run, cfg.ascii_font, cfg.east_asia_font, size_pt=size_pt, bold=base_bold)


def apply_body_paragraph_format(p, cfg: ProfileConfig, indent_first_line: bool = True) -> None:
    """应用正文段落行距、对齐与首行缩进。"""
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = p.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after = Pt(3 if cfg.name in {"ieee", "elsevier"} else 0)
    if cfg.line_spacing_pt is not None:
        pf.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        pf.line_spacing = Pt(cfg.line_spacing_pt)
    elif cfg.line_spacing_multiple is not None:
        pf.line_spacing = cfg.line_spacing_multiple
    if indent_first_line and cfg.name.startswith("zh"):
        pf.first_line_indent = Pt(cfg.body_size_pt * 2)  # 首行缩进 2 字符


def add_equation_block(doc: Document, expr: str, eq_number: str, cfg: ProfileConfig) -> None:
    """使用三列无边框表格实现「居中公式 + 右对齐编号」。"""
    table = doc.add_table(rows=1, cols=3)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    clear_table_borders(table)

    usable_cm = cfg.page_width_cm - cfg.margin_left_cm - cfg.margin_right_cm
    if cfg.two_column_body:
        usable_cm = (usable_cm - 0.5) / 2.0
    side_cm = max(usable_cm * 0.14, 1.0)
    mid_cm = max(usable_cm - 2 * side_cm, 3.0)

    row = table.rows[0]
    for cell, width_cm in zip(row.cells, (side_cm, mid_cm, side_cm)):
        cell.width = Cm(width_cm)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p_mid = row.cells[1].paragraphs[0]
    p_mid.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_eq = p_mid.add_run(expr.strip())
    set_run_fonts(run_eq, cfg.ascii_font, cfg.east_asia_font, size_pt=cfg.body_size_pt, italic=True)

    p_right = row.cells[2].paragraphs[0]
    p_right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run_num = p_right.add_run(f"({eq_number})")
    set_run_fonts(run_num, cfg.ascii_font, cfg.east_asia_font, size_pt=cfg.body_size_pt)


def _split_md_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def add_markdown_table(doc: Document, rows: list[list[str]], cfg: ProfileConfig) -> None:
    """将 Markdown 表格渲染为标准三线表。"""
    if not rows:
        return
    num_cols = max(len(r) for r in rows)
    table = doc.add_table(rows=len(rows), cols=num_cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for r_idx, row_data in enumerate(rows):
        for c_idx in range(num_cols):
            val = row_data[c_idx] if c_idx < len(row_data) else ""
            cell = table.cell(r_idx, c_idx)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(2)
            add_formatted_runs(p, val, cfg, size_pt=cfg.table_size_pt, base_bold=(r_idx == 0))
    apply_three_line_table(table)


def add_code_block(doc: Document, lines: list[str], cfg: ProfileConfig) -> None:
    """渲染算法伪代码或代码块。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Inches(0.25)
    pf.space_before = Pt(4)
    pf.space_after = Pt(4)
    run = p.add_run("\n".join(lines))
    set_run_fonts(run, "Consolas", cfg.east_asia_font, size_pt=max(cfg.body_size_pt - 1.5, 8.5))
    run.font.color.rgb = RGBColor(0x22, 0x22, 0x22)


def add_heading_paragraph(doc: Document, level: int, text: str, cfg: ProfileConfig) -> None:
    """按模板层级添加标题并设置与下段同页。"""
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.keep_with_next = True
    if level == 1:
        size = cfg.title_size_pt
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf.space_before = Pt(6)
        pf.space_after = Pt(12)
        bold, italic = True, False
    elif level == 2:
        size = cfg.h1_size_pt
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if cfg.name in {"zh-thesis", "ieee"} else WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(12)
        pf.space_after = Pt(6)
        bold = cfg.name != "ieee"
        italic = False
    elif level == 3:
        size = cfg.h2_size_pt
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(8)
        pf.space_after = Pt(4)
        bold = cfg.name != "ieee"
        italic = cfg.name == "ieee"
    else:
        size = cfg.h3_size_pt
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pf.space_before = Pt(6)
        pf.space_after = Pt(2)
        bold = cfg.name != "ieee"
        italic = cfg.name == "ieee"

    run = p.add_run(text)
    set_run_fonts(run, cfg.ascii_font, cfg.heading_east_asia_font, size_pt=size, bold=bold, italic=italic)


def convert_markdown_to_docx(markdown_text: str, output_path: Path, profile_name: str = "zh-thesis") -> Path:
    """核心转换函数：解析 Markdown 并生成指定格式的 .docx 文件。"""
    if Document is None:
        raise RuntimeError("缺少依赖 python-docx，请先执行: pip install python-docx")
    if profile_name not in PROFILES:
        raise ValueError(f"不支持的模板 '{profile_name}'，可选: {', '.join(PROFILES)}")

    cfg = PROFILES[profile_name]
    doc = Document()
    set_style_fonts(doc.styles["Normal"], cfg.ascii_font, cfg.east_asia_font, cfg.body_size_pt)

    sec0 = doc.sections[0]
    configure_section_geometry(sec0, cfg)
    if cfg.split_front_matter:
        set_page_number_format(sec0, fmt="upperRoman", start=1)
        add_page_number_footer(sec0, cfg)
    else:
        set_page_number_format(sec0, fmt="decimal", start=1)
        add_page_number_footer(sec0, cfg)

    lines = markdown_text.splitlines()
    i = 0
    eq_counter = 0
    main_body_started = False
    ieee_cols_started = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # 代码/伪代码块
        if stripped.startswith("```"):
            code_lines: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            add_code_block(doc, code_lines, cfg)
            i += 1
            continue

        # 块级公式 $$ ... $$
        if stripped.startswith("$$"):
            if stripped.endswith("$$") and len(stripped) > 4:
                expr = stripped[2:-2].strip()
                i += 1
            else:
                eq_lines = [stripped[2:]]
                i += 1
                while i < len(lines):
                    cur = lines[i].strip()
                    if cur.endswith("$$"):
                        eq_lines.append(cur[:-2])
                        i += 1
                        break
                    eq_lines.append(lines[i])
                    i += 1
                expr = "\n".join(eq_lines).strip()
            tag_match = TAG_RE.search(expr)
            if tag_match:
                eq_num = tag_match.group(1)
                expr = TAG_RE.sub("", expr).strip()
            else:
                eq_counter += 1
                eq_num = str(eq_counter)
            add_equation_block(doc, expr, eq_num, cfg)
            continue

        # Markdown 表格
        if "|" in line and i + 1 < len(lines) and TABLE_SEP_RE.match(lines[i + 1].strip()):
            table_rows = [_split_md_row(line)]
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                table_rows.append(_split_md_row(lines[i]))
                i += 1
            add_markdown_table(doc, table_rows, cfg)
            continue

        # 标题
        h_match = HEADING_RE.match(line)
        if h_match:
            level = len(h_match.group(1))
            title_text = h_match.group(2).strip()
            norm_title = re.sub(r"^[\d\.]+\s*", "", title_text).lower()

            if cfg.split_front_matter and level == 2 and not main_body_started:
                if norm_title not in FRONT_MATTER_HEADINGS:
                    main_body_started = True
                    sec_main = doc.add_section(WD_SECTION.NEW_PAGE)
                    configure_section_geometry(sec_main, cfg)
                    set_page_number_format(sec_main, fmt="decimal", start=1)
                    add_page_number_footer(sec_main, cfg)

            if cfg.two_column_body and level == 2 and not ieee_cols_started:
                ieee_cols_started = True
                sec_cols = doc.add_section(WD_SECTION.CONTINUOUS)
                configure_section_geometry(sec_cols, cfg)
                set_section_columns(sec_cols, num_cols=2)

            add_heading_paragraph(doc, level, title_text, cfg)
            i += 1
            continue

        # 列表项
        b_match = BULLET_RE.match(line)
        if b_match:
            p = doc.add_paragraph(style="List Bullet")
            apply_body_paragraph_format(p, cfg, indent_first_line=False)
            add_formatted_runs(p, b_match.group(1), cfg, size_pt=cfg.body_size_pt)
            i += 1
            continue

        o_match = ORDERED_RE.match(line)
        if o_match:
            p = doc.add_paragraph(style="List Number")
            apply_body_paragraph_format(p, cfg, indent_first_line=False)
            add_formatted_runs(p, o_match.group(2), cfg, size_pt=cfg.body_size_pt)
            i += 1
            continue

        # 普通段落
        p = doc.add_paragraph()
        apply_body_paragraph_format(p, cfg, indent_first_line=True)
        add_formatted_runs(p, stripped, cfg, size_pt=cfg.body_size_pt)
        i += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    return output_path


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="将 Markdown 论文草稿导出为工科规范 Word (.docx) 文档")
    parser.add_argument("input", type=Path, help="输入 Markdown 文件路径")
    parser.add_argument(
        "--profile",
        choices=sorted(PROFILES.keys()),
        default="zh-thesis",
        help="排版模板预设 (默认: zh-thesis)",
    )
    parser.add_argument("--out", "-o", type=Path, default=None, help="输出 .docx 路径（默认与输入同名）")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if Document is None:
        print("错误：未安装 python-docx，请先运行 `pip install python-docx`。", file=sys.stderr)
        return 2
    if not args.input.is_file():
        print(f"错误：找不到输入文件 {args.input}", file=sys.stderr)
        return 2
    out_path = args.out or args.input.with_suffix(".docx")
    text = args.input.read_text(encoding="utf-8")
    convert_markdown_to_docx(text, out_path, profile_name=args.profile)
    print(f"已导出 Word 文档：{out_path}（模板：{args.profile}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
