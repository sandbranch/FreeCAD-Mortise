"""Shop drawings: a TechDraw page per timber (FreeCAD layer).

Each page shows the timber's four long faces (looking at the member's +y,
-y, +z and -z faces, the axis running left to right) and both ends, with
hidden edges drawn so mortises and peg holes show, an overall length and
chain dimensions: along the axis between every distinct feature position
on each face view (joint shoulders, mortise ends, peg holes, laps), and
across it at the left of each view. A text block names the timber, its
section, stock length and joints (from the cut list).

Verified on FreeCAD 1.1.4: pages, views and dimensions compute headless
(FreeCADCmd) and their values can be read (``getRawValue``); writing the
page to DXF works headless (``TechDraw.writeDXFPage``); writing it to SVG
needs the GUI module (``TechDrawGui.exportPageAsSvg``), so
``export_svg`` is only available with the GUI up. ``views_svg`` is a
plain SVG fallback drawn from the views' computed edges (headless).
"""

import os

import FreeCAD as App

from . import features

SCALES = (1.0, 0.5, 0.25, 0.2, 0.1, 0.05, 0.04, 0.02)
PAGE_W, PAGE_H = 420.0, 297.0          # A3 landscape
TEMPLATE = "A3_Landscape_blank.svg"


def _template_path(name=TEMPLATE):
    base = os.path.join(App.getResourceDir(), "Mod", "TechDraw", "Templates")
    for sub in ("ISO", ""):
        p = os.path.join(base, sub, name)
        if os.path.exists(p):
            return p
    return None


def _faces(frame):
    """(label, view direction, x direction) for the four long faces and the
    two ends of a member frame. TechDraw's Direction points from the object
    towards the viewer."""
    def v(p):
        return App.Vector(p[0], p[1], p[2])
    x, y, z = v(frame.x), v(frame.y), v(frame.z)
    return (("+y face", y, x), ("-y face", -y, -x), ("+z face", z, x), ("-z face", -z, x),
            ("start end", -x, -y), ("end end", x, y))


def pick_scale(length, room=300.0):
    for s in SCALES:
        if length * s <= room:
            return s
    return SCALES[-1]


def _vertices(view):
    out, i = [], 0
    while True:
        try:
            vx = view.getVertexByIndex(i)
        except Exception:
            break
        if vx is None:
            break
        out.append((i, vx.Point))
        i += 1
    return out


def _distinct(vals, tol=0.5):
    out = []
    for val, idx in sorted(vals):
        if not out or val - out[-1][0] > tol:
            out.append((val, idx))
    return out


def _dim(doc, page, view, kind, i, j, label, at=None):
    d = doc.addObject("TechDraw::DrawViewDimension", label)
    d.Type = kind
    d.References2D = [(view, "Vertex%d" % i), (view, "Vertex%d" % j)]
    d.MeasureType = "Projected"
    page.addView(d)
    if at is not None:          # label position, relative to the view centre
        d.X, d.Y = at
    return d


def make_shop_drawing(timber, name=None, chain=True):
    """TechDraw page for one Timber. Returns (page, views, dims) where
    dims maps "overall" and "<view> x"/"<view> y" to lists of dimension
    objects."""
    doc = timber.Document
    name = name or ("Shop_" + timber.Name)
    frame = features.frame_of(timber.Member)
    page = doc.addObject("TechDraw::DrawPage", name)
    page.Label = "Shop drawing " + timber.Label
    tpl = doc.addObject("TechDraw::DrawSVGTemplate", name + "_Template")
    tp = _template_path()
    if tp:
        tpl.Template = tp
    page.Template = tpl
    page.KeepUpdated = True
    from . import cutlist
    plan, _n, results = features.timber_plan(timber)
    L, W, H = cutlist.stock_extents(frame, plan)
    scale = pick_scale(L)
    views = {}
    rows = [PAGE_H - 45, PAGE_H - 105, PAGE_H - 165, PAGE_H - 225]
    xs = 30 + L * scale / 2
    for k, (lab, d, xd) in enumerate(_faces(frame)):
        v = doc.addObject("TechDraw::DrawViewPart", "%s_%d" % (name, k))
        v.Label = "%s %s" % (timber.Label, lab)
        v.Source = [timber]
        v.Direction = d
        v.XDirection = xd
        v.ScaleType = "Custom"
        v.Scale = scale
        v.HardHidden = True
        page.addView(v)
        # TechDraw places a view when it is added; set its position after
        if k < 4:
            v.X, v.Y = xs, rows[k]
        else:
            v.X, v.Y = PAGE_W - 60 + (k - 4) * 35, rows[1] - 10
        v.LockPosition = True
        views[lab] = v
    note = doc.addObject("TechDraw::DrawViewAnnotation", name + "_Note")
    note.Text = ["%s   %.0f x %.0f, stock length %.0f mm, scale 1:%g"
                 % (timber.Label, frame.width, frame.height, L, 1 / scale)] + \
        ["%s: %s" % (j.Label, j.JointType) for j, _r in results][:8]
    note.TextSize = 3.5
    page.addView(note)
    note.X, note.Y = PAGE_W - 120, 40
    doc.recompute()
    dims = {}
    for lab, v in list(views.items())[:4]:
        vs = _vertices(v)
        if not vs:
            continue
        xs_ = _distinct([(p.x, i) for i, p in vs])
        ys_ = _distinct([(p.y, i) for i, p in vs])
        sc = v.Scale
        lo_y, hi_y = ys_[0][0] * sc, ys_[-1][0] * sc
        lo_x = xs_[0][0] * sc
        if lab == "+y face":
            dims["overall"] = [_dim(doc, page, v, "DistanceX", xs_[0][1], xs_[-1][1],
                                    name + "_Overall", ((xs_[0][0] + xs_[-1][0]) / 2 * sc,
                                                        hi_y + 12))]
        if chain:
            tag = lab[:2].replace("+", "p").replace("-", "m")
            dims[lab + " x"] = [_dim(doc, page, v, "DistanceX", a[1], b[1],
                                     "%s_%sx%d" % (name, tag, n),
                                     ((a[0] + b[0]) / 2 * sc, lo_y - 6 - 4 * (n % 2)))
                                for n, (a, b) in enumerate(zip(xs_, xs_[1:]))]
            dims[lab + " y"] = [_dim(doc, page, v, "DistanceY", a[1], b[1],
                                     "%s_%sy%d" % (name, tag, n),
                                     (lo_x - 8 - 6 * (n % 2), (a[0] + b[0]) / 2 * sc))
                                for n, (a, b) in enumerate(zip(ys_, ys_[1:]))]
    doc.recompute()
    return page, views, dims


def make_shop_drawings(doc, timbers=None):
    """A page per Timber (all of them by default)."""
    ts = timbers or [o for o in doc.Objects if features.is_type(o, features.Timber)]
    return [make_shop_drawing(t) for t in ts]


def export_dxf(page, path):
    import TechDraw
    TechDraw.writeDXFPage(page, path)
    return path


def export_svg(page, path):
    """SVG of the whole page (needs the GUI)."""
    import TechDrawGui
    TechDrawGui.exportPageAsSvg(page, path)
    return path


def views_svg(views, dims, path, title="", gap=60.0):
    """Plain SVG of a shop drawing's four face views from the edges
    TechDraw computed for them (visible solid, hidden dashed; works
    headless), at full size in mm, with each chain dimension's value
    written under its view. A fallback where the TechDraw page itself
    cannot be exported (no GUI)."""
    lines, yoff, width = [], 0.0, 0.0
    for lab in ("+y face", "-y face", "+z face", "-z face"):
        v = views[lab]
        segs = [(e, False) for e in v.getVisibleEdges()] + \
            [(e, True) for e in v.getHiddenEdges()]
        pts_all = [p for e, _d in segs for p in e.discretize(Deflection=0.2)]
        if not pts_all:
            continue
        x0 = min(p.x for p in pts_all)
        y0, y1 = min(p.y for p in pts_all), max(p.y for p in pts_all)
        width = max(width, max(p.x for p in pts_all) - x0)
        lines.append('<text x="0" y="%.1f" font-size="16">%s %s</text>'
                     % (yoff - 8, title, lab))
        for e, dash in segs:
            pts = e.discretize(Deflection=0.2)
            d = " ".join("%s%.2f,%.2f" % ("M" if k == 0 else "L", p.x - x0, yoff + y1 - p.y)
                         for k, p in enumerate(pts))
            lines.append('<path d="%s" fill="none" stroke="black" stroke-width="%s"%s/>'
                         % (d, "0.6" if dash else "1.2",
                            ' stroke-dasharray="6,4"' if dash else ""))
        yoff += y1 - y0 + 14
        chain = dims.get(lab + " x", [])
        if chain:
            lines.append('<text x="0" y="%.1f" font-size="14">along: %s</text>'
                         % (yoff + 4, " | ".join("%.1f" % c.getRawValue() for c in chain)))
            yoff += 20
        yoff += gap
    total = dims["overall"][0].getRawValue() if dims.get("overall") else width
    lines.append('<text x="0" y="%.1f" font-size="18">overall %.1f mm</text>'
                 % (yoff - gap + 20, total))
    w_, h_ = width + 40, yoff + 40
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f" '
           'viewBox="-20 -30 %.0f %.0f">\n<rect x="-20" y="-30" width="100%%" '
           'height="100%%" fill="white"/>\n%s\n</svg>\n'
           % (w_, h_, w_, h_, "\n".join(lines)))
    with open(path, "w") as fh:
        fh.write(svg)
    return path, total
