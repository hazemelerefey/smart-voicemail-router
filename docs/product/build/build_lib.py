"""Rendering helpers for the SVR Product and Technical Specification (python-docx)."""
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Emu, Inches

INK = RGBColor(0x10, 0x14, 0x18)
MUTED = RGBColor(0x5B, 0x66, 0x70)
TEAL = RGBColor(0x01, 0x49, 0x4F)
CYAN = RGBColor(0x01, 0xD6, 0xD0)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HEX_TEAL = "01494F"
HEX_LINE = "C9D1D6"
HEX_PALE = "EEF3F4"
HEX_BLACK = "000000"

BODY_FONT = "Calibri"
MONO_FONT = "Consolas"


def _set_font(run_or_style, name, size=None, bold=None, color=None, italic=None):
    f = run_or_style.font
    f.name = name
    if size is not None:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if color is not None:
        f.color.rgb = color
    rpr = run_or_style.element.get_or_add_rPr() if hasattr(run_or_style.element, "get_or_add_rPr") else run_or_style.element.rPr
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(a), name)


def _shade(cell, hex_fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcpr.append(shd)


def _cell_borders(cell, **kwargs):
    tcpr = cell._tc.get_or_add_tcPr()
    borders = tcpr.find(qn("w:tcBorders"))
    if borders is None:
        borders = OxmlElement("w:tcBorders")
        tcpr.append(borders)
    for edge in ("top", "left", "bottom", "right"):
        spec = kwargs.get(edge)
        el = OxmlElement("w:" + edge)
        if spec is None:
            el.set(qn("w:val"), "nil")
        else:
            size, color = spec
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), color)
        borders.append(el)


def _cell_margins(cell, top=60, bottom=60, left=90, right=90):
    tcpr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement("w:" + k)
        el.set(qn("w:w"), str(v))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tcpr.append(mar)


def _para_border(paragraph, edge, size=6, color=HEX_TEAL, space=4):
    ppr = paragraph._p.get_or_add_pPr()
    pbdr = ppr.find(qn("w:pBdr"))
    if pbdr is None:
        pbdr = OxmlElement("w:pBdr")
        ppr.append(pbdr)
    el = OxmlElement("w:" + edge)
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), str(space))
    el.set(qn("w:color"), color)
    pbdr.append(el)


def _field(paragraph, instr, placeholder=""):
    r = paragraph.add_run()
    b = OxmlElement("w:fldChar")
    b.set(qn("w:fldCharType"), "begin")
    r._r.append(b)
    r2 = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r2._r.append(it)
    r3 = paragraph.add_run()
    s = OxmlElement("w:fldChar")
    s.set(qn("w:fldCharType"), "separate")
    r3._r.append(s)
    r4 = paragraph.add_run(placeholder)
    r5 = paragraph.add_run()
    e = OxmlElement("w:fldChar")
    e.set(qn("w:fldCharType"), "end")
    r5._r.append(e)
    return [r, r2, r3, r4, r5]


INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`)")


def add_inline(paragraph, text, size=None, color=None, bold=None, italic=None):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            _set_font(run, BODY_FONT, size, True, color, italic)
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            _set_font(run, MONO_FONT, (size or 10.5) - 1.0, bold, color or INK, italic)
        else:
            run = paragraph.add_run(part)
            _set_font(run, BODY_FONT, size, bold, color, italic)


class Spec:
    def __init__(self, title, running_title, version, fig_dir):
        self.doc = Document()
        self.fig_dir = Path(fig_dir)
        self.running_title = running_title
        self.version = version
        self.title = title
        self._setup_page()
        self._setup_styles()
        self.fig_no = {}
        self.tbl_no = {}
        self.cur_chapter = 0

    # ---- setup ----
    def _setup_page(self):
        s = self.doc.sections[0]
        s.page_width = Cm(21.0)
        s.page_height = Cm(29.7)
        s.left_margin = s.right_margin = Cm(2.3)
        s.top_margin = Cm(2.4)
        s.bottom_margin = Cm(2.2)
        s.header_distance = Cm(1.1)
        s.footer_distance = Cm(1.0)

    def _setup_styles(self):
        st = self.doc.styles
        n = st["Normal"]
        _set_font(n, BODY_FONT, 10.0, color=INK)
        n.paragraph_format.space_after = Pt(4.5)
        n.paragraph_format.line_spacing = 1.09
        for name, size, color, before, after, bold in (
            ("Heading 1", 21, TEAL, 0, 10, True),
            ("Heading 2", 13.5, INK, 12, 4, True),
            ("Heading 3", 11.0, TEAL, 8, 2.5, True),
        ):
            h = st[name]
            _set_font(h, BODY_FONT, size, bold, color, False)
            h.paragraph_format.space_before = Pt(before)
            h.paragraph_format.space_after = Pt(after)
            h.paragraph_format.keep_with_next = True
            h.paragraph_format.line_spacing = 1.05
        st["Heading 1"].paragraph_format.page_break_before = True
        cap = st["Caption"]
        _set_font(cap, BODY_FONT, 8.8, False, MUTED, False)
        cap.paragraph_format.space_before = Pt(2)
        cap.paragraph_format.space_after = Pt(7)
        for nm in ("List Bullet", "List Number"):
            _set_font(st[nm], BODY_FONT, 10.0, color=INK)
            st[nm].paragraph_format.space_after = Pt(2.5)
            st[nm].paragraph_format.line_spacing = 1.08

        existing_names = {s.name for s in st}
        for toc_name, sz, bold, before, after, indent in (
            ("TOC 1", 9.5, True, 3.0, 1.5, 0.0),
            ("TOC 2", 9.0, False, 0.0, 1.0, 0.45),
        ):
            ts = st[toc_name] if toc_name in existing_names else st.add_style(toc_name, WD_STYLE_TYPE.PARAGRAPH)
            _set_font(ts, BODY_FONT, sz, bold, INK if bold else MUTED, False)
            ts.paragraph_format.space_before = Pt(before)
            ts.paragraph_format.space_after = Pt(after)
            ts.paragraph_format.line_spacing = 1.02
            ts.paragraph_format.left_indent = Cm(indent)

    # ---- header and footer ----
    def header_footer(self, section):
        section.different_first_page_header_footer = True
        hp = section.header.paragraphs[0]
        hp.text = ""
        r = hp.add_run(self.running_title)
        _set_font(r, BODY_FONT, 8.5, color=MUTED)
        _para_border(hp, "bottom", 4, HEX_LINE, 6)

        fp = section.footer.paragraphs[0]
        ft = section.footer.add_table(rows=1, cols=2, width=Cm(16.4))
        ft.alignment = WD_TABLE_ALIGNMENT.CENTER
        ft.autofit = False
        c_left, c_right = ft.rows[0].cells
        c_left.width = Cm(11.4)
        c_right.width = Cm(5.0)
        for cc in (c_left, c_right):
            _cell_borders(cc, top=(4, HEX_LINE))
            _cell_margins(cc, 50, 0, 0, 0)
        pl = c_left.paragraphs[0]
        pl.paragraph_format.space_after = Pt(0)
        rl = pl.add_run("Version %s   |   Confidential" % self.version)
        _set_font(rl, BODY_FONT, 8.5, color=MUTED)
        pr = c_right.paragraphs[0]
        pr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        pr.paragraph_format.space_after = Pt(0)
        rr_lbl = pr.add_run("Page ")
        _set_font(rr_lbl, BODY_FONT, 8.5, color=MUTED)
        for rr in _field(pr, "PAGE", "1"):
            _set_font(rr, BODY_FONT, 8.5, color=MUTED)
        fp._element.getparent().remove(fp._element)

    # ---- blocks ----
    def h1(self, text, number=True):
        m = re.match(r"(\d+)\.", text)
        m_app = re.match(r"Appendix\s+([A-Z])\.", text)
        if m:
            self.cur_chapter = int(m.group(1))
            self.fig_no[self.cur_chapter] = 0
            self.tbl_no[self.cur_chapter] = 0
        elif m_app:
            self.cur_chapter = m_app.group(1)
            self.fig_no[self.cur_chapter] = 0
            self.tbl_no[self.cur_chapter] = 0
        p = self.doc.add_paragraph(text, style="Heading 1")
        _para_border(p, "bottom", 8, HEX_TEAL, 8)
        return p

    def h2(self, text):
        return self.doc.add_paragraph(text, style="Heading 2")

    def h3(self, text):
        return self.doc.add_paragraph(text, style="Heading 3")

    def p(self, text, align=None, size=None, color=None, italic=None, keep_next=False, after=None):
        para = self.doc.add_paragraph()
        add_inline(para, text, size=size, color=color, italic=italic)
        if align == "center":
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if keep_next:
            para.paragraph_format.keep_with_next = True
        if after is not None:
            para.paragraph_format.space_after = Pt(after)
        return para

    def bullets(self, items, style="List Bullet"):
        for it in items:
            para = self.doc.add_paragraph(style=style)
            add_inline(para, it)

    def numbered(self, items):
        # manual numbering keeps each list restarting at 1 without numbering XML
        for i, it in enumerate(items, 1):
            para = self.doc.add_paragraph()
            para.paragraph_format.left_indent = Cm(0.8)
            para.paragraph_format.first_line_indent = Cm(-0.6)
            para.paragraph_format.space_after = Pt(3)
            add_inline(para, "%d.  " % i + it)

    def note(self, label, text):
        para = self.doc.add_paragraph()
        para.paragraph_format.left_indent = Cm(0.4)
        para.paragraph_format.space_before = Pt(4)
        para.paragraph_format.space_after = Pt(8)
        _para_border(para, "left", 18, HEX_TEAL, 8)
        add_inline(para, "**%s**  " % label, color=TEAL)
        add_inline(para, text)

    def caption(self, kind, text):
        d = self.fig_no if kind == "Figure" else self.tbl_no
        d[self.cur_chapter] = d.get(self.cur_chapter, 0) + 1
        label = "%s %s.%d" % (kind, self.cur_chapter, d[self.cur_chapter])
        para = self.doc.add_paragraph(style="Caption")
        r = para.add_run(label + ". ")
        _set_font(r, BODY_FONT, 9, True, TEAL, False)
        r = para.add_run(text)
        _set_font(r, BODY_FONT, 9, False, MUTED, False)
        return para

    def figure(self, filename, width_in, caption):
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.space_before = Pt(6)
        para.paragraph_format.space_after = Pt(2)
        para.add_run().add_picture(str(self.fig_dir / filename), width=Inches(width_in))
        cp = self.caption("Figure", caption)
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def table(self, caption, headers, rows, widths_cm, font=8.8, first_col_bold=False):
        cp = self.caption("Table", caption)
        cp.paragraph_format.keep_with_next = True
        cp.paragraph_format.space_after = Pt(3)
        cp.paragraph_format.space_before = Pt(6)
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        tblpr = t._tbl.tblPr
        lay = OxmlElement("w:tblLayout")
        lay.set(qn("w:type"), "fixed")
        tblpr.append(lay)
        hdr = t.rows[0]
        trpr = hdr._tr.get_or_add_trPr()
        th = OxmlElement("w:tblHeader")
        th.set(qn("w:val"), "true")
        trpr.append(th)
        for i, h in enumerate(headers):
            c = hdr.cells[i]
            c.width = Cm(widths_cm[i])
            c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            _shade(c, HEX_PALE)
            _cell_borders(c, bottom=(10, HEX_TEAL), top=(4, HEX_LINE))
            _cell_margins(c, 70, 70)
            para = c.paragraphs[0]
            para.paragraph_format.space_after = Pt(0)
            para.paragraph_format.line_spacing = 1.05
            add_inline(para, h, size=font, color=TEAL, bold=True)
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            trpr = t.rows[-1]._tr.get_or_add_trPr()
            cs = OxmlElement("w:cantSplit")
            cs.set(qn("w:val"), "true")
            trpr.append(cs)
            for i, val in enumerate(row):
                c = cells[i]
                c.width = Cm(widths_cm[i])
                c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
                _cell_borders(c, bottom=(4, HEX_LINE))
                _cell_margins(c, 45, 45)
                para = c.paragraphs[0]
                para.paragraph_format.space_after = Pt(0)
                para.paragraph_format.line_spacing = 1.07
                lines = str(val).split("\n")
                for li, line in enumerate(lines):
                    if li > 0:
                        para = c.add_paragraph()
                        para.paragraph_format.space_after = Pt(0)
                        para.paragraph_format.space_before = Pt(2)
                        para.paragraph_format.line_spacing = 1.07
                    add_inline(para, line, size=font, bold=(True if (first_col_bold and i == 0) else None))
        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_after = Pt(4)
        spacer.paragraph_format.line_spacing = 0.6
        return t

    def stats(self, items):
        t = self.doc.add_table(rows=1, cols=len(items))
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        w = 16.4 / len(items)
        for i, (val, label) in enumerate(items):
            c = t.rows[0].cells[i]
            c.width = Cm(w)
            _cell_borders(c, top=(18, HEX_TEAL))
            _cell_margins(c, 55, 45, 50, 90)
            p1 = c.paragraphs[0]
            p1.paragraph_format.space_after = Pt(1)
            run = p1.add_run(val)
            _set_font(run, BODY_FONT, 19, True, TEAL)
            p2 = c.add_paragraph()
            p2.paragraph_format.space_after = Pt(0)
            p2.paragraph_format.line_spacing = 1.03
            add_inline(p2, label, size=8.6, color=MUTED)
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(0)
        sp.paragraph_format.line_spacing = 0.5

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def toc(self):
        p = self.doc.add_paragraph()
        _field(p, 'TOC \\o "1-2" \\h \\z \\u', "Right click and choose Update Field to refresh the table of contents.")

    # ---- cover ----
    def cover(self, logo_path, title, subtitle, tagline, meta_rows):
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        c = t.rows[0].cells[0]
        c.width = Cm(16.4)
        _shade(c, HEX_BLACK)
        _cell_borders(c)
        _cell_margins(c, 500, 500, 600, 600)
        trpr = t.rows[0]._tr.get_or_add_trPr()
        hgt = OxmlElement("w:trHeight")
        hgt.set(qn("w:val"), str(int(12.2 * 567)))
        hgt.set(qn("w:hRule"), "exact")
        trpr.append(hgt)
        c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        p0 = c.paragraphs[0]
        p0.paragraph_format.space_after = Pt(70)
        p0.add_run().add_picture(str(logo_path), width=Cm(2.6))
        p1 = c.add_paragraph()
        p1.paragraph_format.space_after = Pt(6)
        r = p1.add_run("SVR SYSTEM")
        _set_font(r, BODY_FONT, 12, True, CYAN)
        r.font.spacing = Pt(1.5) if hasattr(r.font, "spacing") else None
        p2 = c.add_paragraph()
        p2.paragraph_format.space_after = Pt(10)
        p2.paragraph_format.line_spacing = 1.0
        r = p2.add_run(title)
        _set_font(r, BODY_FONT, 33, True, WHITE)
        p3 = c.add_paragraph()
        p3.paragraph_format.line_spacing = 1.1
        r = p3.add_run(subtitle)
        _set_font(r, BODY_FONT, 14, False, RGBColor(0xD6, 0xDE, 0xE2))
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(18)
        tg = self.doc.add_paragraph()
        tg.paragraph_format.space_after = Pt(26)
        r = tg.add_run(tagline)
        _set_font(r, BODY_FONT, 12.5, False, TEAL, True)
        mt = self.doc.add_table(rows=0, cols=2)
        mt.autofit = False
        for k, v in meta_rows:
            cells = mt.add_row().cells
            cells[0].width = Cm(4.2)
            cells[1].width = Cm(12.2)
            for cc in cells:
                _cell_borders(cc, bottom=(4, HEX_LINE))
                _cell_margins(cc, 70, 70, 0, 60)
            a = cells[0].paragraphs[0]
            a.paragraph_format.space_after = Pt(0)
            add_inline(a, k, size=9.5, color=MUTED)
            b = cells[1].paragraphs[0]
            b.paragraph_format.space_after = Pt(0)
            add_inline(b, v, size=10, bold=True)

    def render(self, blocks):
        for b in blocks:
            kind = b[0]
            if kind == "h1":
                self.h1(b[1])
            elif kind == "h2":
                self.h2(b[1])
            elif kind == "h3":
                self.h3(b[1])
            elif kind == "p":
                self.p(b[1])
            elif kind == "bul":
                self.bullets(b[1])
            elif kind == "num":
                self.numbered(b[1])
            elif kind == "note":
                self.note(b[1], b[2])
            elif kind == "fig":
                self.figure(b[1], b[2], b[3])
            elif kind == "tbl":
                opts = b[5] if len(b) > 5 else {}
                self.table(b[1], b[2], b[3], b[4], **opts)
            elif kind == "stats":
                self.stats(b[1])
            elif kind == "pb":
                self.page_break()
            else:
                raise ValueError("unknown block %s" % kind)

    def save(self, path):
        self.doc.save(str(path))
