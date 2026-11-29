"""Drawing sheet primitives for the shop drawings (pure Python).

A shop drawing page carries its dimensions, view captions and notes as one
SVG overlay (a TechDraw symbol) instead of one TechDraw dimension object
per value: measured on FreeCAD 1.1.4 (CLAUDE.md, piece 10), a frame
document with 18 pages opened in 12.5 s with 738 dimension objects and in
0.8 s with the same pages carrying one symbol each. Everything here is in
page millimetres with y pointing up (TechDraw's page frame); ``svg`` flips
y for SVG, ``dxf_entities`` writes the same primitives as DXF.

Primitives are tuples:
  ("line", x1, y1, x2, y2, width)
  ("poly", [(x, y), ...])                      filled (arrow heads)
  ("text", x, y, string, size, angle, anchor)  anchor "start" / "middle" /
                                               "end"; (x, y) on the baseline
                                               for "start"/"end", the
                                               text's centre for "middle"
The title block is drawn in the page template (``template_svg``) so its
fields are TechDraw editable texts; ``title_block`` returns the same
geometry as primitives for the DXF.
"""

import datetime
from xml.sax.saxutils import escape

PAGE_W, PAGE_H = 420.0, 297.0
MARGIN = 10.0                     # frame line inset (ISO 5457 uses 10 mm on A3, 20 at the binding edge)
ARROW_L, ARROW_W = 2.5, 0.8       # arrow head length and half width (mm)
THIN, THICK = 0.18, 0.35
EXT_GAP, EXT_OVER = 1.0, 0.8      # extension line: gap from the object, overshoot past the dim line (short of the next row's text)
LINE_OFF = 0.9                    # dim line below (horizontal) or right of (vertical) the text centre, in font sizes
FONT_FAMILY = "DejaVu Sans, sans-serif"

# title block: bottom right corner, width x height, rows of (label, field)
TB_W, TB_H = 85.0, 56.0     # x from 325: right of the face views (drawings.RIGHT_ROOM)
TB_ROWS = (("Timber", "Mark"), ("Section", "Section"), ("Stock length", "StockLength"),
           ("Scale", "Scale"), ("Drawing no.", "DrawingNo"), ("Date", "Date"),
           ("Project", "Project"))
TB_FIELDS = tuple(f for _l, f in TB_ROWS) + ("Convention",)


def tb_box():
    """(x0, y0, x1, y1) of the title block on the page (y up)."""
    return (PAGE_W - MARGIN - TB_W, MARGIN, PAGE_W - MARGIN, MARGIN + TB_H)


def _tb_layout():
    """Lines and (field, x, y, size, anchor) slots of the title block."""
    x0, y0, x1, y1 = tb_box()
    lines = [("line", x0, y0, x1, y0, THICK), ("line", x1, y0, x1, y1, THICK),
             ("line", x1, y1, x0, y1, THICK), ("line", x0, y1, x0, y0, THICK)]
    slots, labels = [], []
    conv_h = 8.0                                  # bottom strip: the dimension convention
    top_h = 12.0                                  # top row: the timber mark, large
    rows = TB_ROWS[1:]
    rh = (TB_H - conv_h - top_h) / len(rows)
    split = x0 + 26.0
    # top row
    yt = y1 - top_h
    lines.append(("line", x0, yt, x1, yt, THIN))
    labels.append(("text", x0 + 1.5, y1 - 3.5, TB_ROWS[0][0], 2.0, 0.0, "start"))
    slots.append(("Mark", split, yt + 3.0, 6.0, "start"))
    for k, (lab, field) in enumerate(rows):
        ya = yt - (k + 1) * rh
        lines.append(("line", x0, ya, x1, ya, THIN))
        labels.append(("text", x0 + 1.5, ya + rh / 2 - 0.9, lab, 2.5, 0.0, "start"))
        slots.append((field, split, ya + rh / 2 - 1.2, 3.5, "start"))
    lines.append(("line", split - 2.0, y0 + conv_h, split - 2.0, y1, THIN))
    slots.append(("Convention", x0 + 1.5, y0 + 3.0, 2.2, "start"))
    return lines + labels, slots


def title_block(fields):
    """The title block as primitives with ``fields`` filled in (for DXF)."""
    prims, slots = _tb_layout()
    for field, x, y, size, anchor in slots:
        if fields.get(field):
            prims.append(("text", x, y, str(fields[field]), size, 0.0, anchor))
    return prims


def frame_lines():
    m = MARGIN
    return [("line", m, m, PAGE_W - m, m, THICK), ("line", PAGE_W - m, m, PAGE_W - m, PAGE_H - m, THICK),
            ("line", PAGE_W - m, PAGE_H - m, m, PAGE_H - m, THICK), ("line", m, PAGE_H - m, m, m, THICK)]


def template_svg():
    """A3 landscape TechDraw template: frame, title block lines and labels,
    and one ``freecad:editable`` text per field (TechDraw fills them from
    the template's EditableTexts)."""
    prims, slots = _tb_layout()
    body = svg(frame_lines() + prims, standalone=False)
    texts = []
    for field, x, y, size, anchor in slots:
        texts.append('<text freecad:editable="%s" x="%.2f" y="%.2f" font-size="%.2f" '
                     'font-family="%s" text-anchor="%s" fill="#000000"><tspan>%s</tspan></text>'
                     % (field, x, PAGE_H - y, size, FONT_FAMILY, anchor, field))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n'
            '<svg xmlns="http://www.w3.org/2000/svg" '
            'xmlns:freecad="http://www.freecad.org/wiki/index.php?title=Svg_Namespace" '
            'width="420mm" height="297mm" viewBox="0 0 420 297" version="1.1">\n'
            '<!-- Mortise workbench shop drawing template (generated by sheet.template_svg) -->\n'
            '%s\n%s\n</svg>\n' % (body, "\n".join(texts)))


def default_fields(mark, section, stock, scale, number, project, date=None, convention=""):
    return dict(Mark=mark, Section=section, StockLength=stock, Scale=scale, DrawingNo=number,
                Date=date or datetime.date.today().isoformat(), Project=project,
                Convention=convention)


# ------------------------------------------------------------ dimensions
def dim_prims(kind, pa, pb, at, value, font, text=None):
    """One linear dimension between page points ``pa`` and ``pb``
    ("DistanceX": measured along the sheet's x, "DistanceY": along y) with
    its value centred at ``at``. The dimension line runs LINE_OFF font
    sizes below the text (x) or to its right (y), arrows point outwards at
    the two extension lines, and the line runs on under a label placed
    beyond an arrow."""
    from .dimlayout import fmt, text_width
    s = text if text is not None else fmt(value)
    w = text_width(value, font) if text is None else len(s) * 0.72 * font
    out = []
    if kind == "DistanceX":
        ly = at[1] - LINE_OFF * font
        xa, xb = sorted((pa[0], pb[0]))
        for x, y in (pa, pb):
            sg = 1.0 if ly > y else -1.0
            out.append(("line", x, y + sg * EXT_GAP, x, ly + sg * EXT_OVER, THIN))
        lo, hi = min(xa, at[0] - w / 2), max(xb, at[0] + w / 2)
        out.append(("line", lo, ly, hi, ly, THIN))
        if xb - xa > 1e-6:
            out.append(("poly", [(xa, ly), (xa + ARROW_L, ly + ARROW_W), (xa + ARROW_L, ly - ARROW_W)]))
            out.append(("poly", [(xb, ly), (xb - ARROW_L, ly + ARROW_W), (xb - ARROW_L, ly - ARROW_W)]))
        out.append(("text", at[0], at[1], s, font, 0.0, "middle"))
    else:
        lx = at[0] + LINE_OFF * font
        ya, yb = sorted((pa[1], pb[1]))
        for x, y in (pa, pb):
            sg = 1.0 if lx > x else -1.0
            out.append(("line", x + sg * EXT_GAP, y, lx + sg * EXT_OVER, y, THIN))
        lo, hi = min(ya, at[1] - w / 2), max(yb, at[1] + w / 2)
        out.append(("line", lx, lo, lx, hi, THIN))
        if yb - ya > 1e-6:
            out.append(("poly", [(lx, ya), (lx + ARROW_W, ya + ARROW_L), (lx - ARROW_W, ya + ARROW_L)]))
            out.append(("poly", [(lx, yb), (lx + ARROW_W, yb - ARROW_L), (lx - ARROW_W, yb - ARROW_L)]))
        out.append(("text", at[0], at[1], s, font, 90.0, "middle"))
    return out


# ------------------------------------------------------------ output
def svg(prims, standalone=True):
    """SVG of the primitives (page y up turned into SVG y down)."""
    parts = []
    for p in prims:
        if p[0] == "line":
            _k, x1, y1, x2, y2, w = p
            parts.append('<line x1="%.3f" y1="%.3f" x2="%.3f" y2="%.3f" stroke="#000000" '
                         'stroke-width="%.2f" stroke-linecap="round"/>'
                         % (x1, PAGE_H - y1, x2, PAGE_H - y2, w))
        elif p[0] == "poly":
            pts = " ".join("%.3f,%.3f" % (x, PAGE_H - y) for x, y in p[1])
            parts.append('<polygon points="%s" fill="#000000" stroke="none"/>' % pts)
        elif p[0] == "text":
            _k, x, y, s, size, ang, anchor = p
            sx, sy = x, PAGE_H - y
            if anchor == "middle":
                # centre given: move the baseline down by about a third of
                # the size (digits' cap height is about 0.73 em)
                if ang == 0:
                    sy += 0.36 * size
                else:
                    sx += 0.36 * size
            tr = ' transform="rotate(%.1f %.3f %.3f)"' % (-ang, sx, sy) if ang else ""
            parts.append('<text x="%.3f" y="%.3f" font-size="%.2f" font-family="%s" '
                         'text-anchor="%s" fill="#000000"%s>%s</text>'
                         % (sx, sy, size, FONT_FAMILY, anchor, tr, escape(s)))
    body = "\n".join(parts)
    if not standalone:
        return body
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="420mm" height="297mm" '
            'viewBox="0 0 420 297" version="1.1">\n%s\n</svg>\n' % body)


def dxf_entities(prims, handle, owner, layer="0"):
    """DXF (R14, as TechDraw.writeDXFPage writes) entities for the
    primitives: LINE, SOLID for arrow heads, TEXT. ``handle`` is the first
    free handle (int); returns (text, next handle)."""
    out = []

    def head(kind, sub):
        nonlocal handle
        out.extend(["0", kind, "5", "%X" % handle, "330", owner, "100", "AcDbEntity",
                    "8", layer, "100", sub])
        handle += 1

    def num(code, v):
        out.extend([str(code), "%.6f" % v])

    for p in prims:
        if p[0] == "line":
            _k, x1, y1, x2, y2, _w = p
            head("LINE", "AcDbLine")
            num(10, x1); num(20, y1); num(30, 0.0)
            num(11, x2); num(21, y2); num(31, 0.0)
        elif p[0] == "poly":
            pts = list(p[1])
            pts = (pts + [pts[-1]])[:4]
            head("SOLID", "AcDbTrace")
            for k, (x, y) in enumerate(pts):
                num(10 + k, x); num(20 + k, y); num(30 + k, 0.0)
        elif p[0] == "text":
            _k, x, y, s, size, ang, anchor = p
            head("TEXT", "AcDbText")
            num(10, x); num(20, y); num(30, 0.0)
            num(40, size)
            out.extend(["1", s])
            if ang:
                num(50, ang)
            h = {"start": 0, "middle": 1, "end": 2}[anchor]
            if h:
                out.extend(["72", str(h)])
                num(11, x); num(21, y); num(31, 0.0)
            out.extend(["100", "AcDbText"])
            if anchor == "middle":
                out.extend(["73", "2"])          # vertical middle
    return "\n".join(out) + "\n", handle


def inject_dxf(path, prims):
    """Append the primitives to a DXF file written by TechDraw (its
    ENTITIES section), with handles past the highest one used and the
    model space owner the file's own entities use."""
    import re
    txt = open(path).read()
    lines = txt.split("\n")
    handles = [int(lines[i + 1].strip(), 16) for i in range(len(lines) - 1)
               if lines[i].strip() == "5" and re.fullmatch(r"[0-9A-Fa-f]+", lines[i + 1].strip())
               and lines[i + 1].strip().upper() != "FFFF"]
    start = max(handles + [0x100]) + 1
    try:
        e0 = next(i for i, ln in enumerate(lines) if ln.strip() == "ENTITIES")
        e1 = next(i for i in range(e0, len(lines)) if lines[i].strip() == "ENDSEC")
    except StopIteration:
        raise ValueError("no ENTITIES section in %s" % path)
    owner = next((lines[i + 1].strip() for i in range(e0, e1)
                  if lines[i].strip() == "330"), "1F")
    ents, _h = dxf_entities(prims, start, owner)
    # insert before the group code line ("  0") that precedes ENDSEC
    lines[e1 - 1:e1 - 1] = ents.rstrip("\n").split("\n")
    with open(path, "w") as fh:
        fh.write("\n".join(lines))
    return path
