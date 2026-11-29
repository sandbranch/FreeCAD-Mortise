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

from . import dimlayout, features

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


def _feature_vertices(view, verts, tol=0.11):
    """The vertices worth a dimension, as (on visible edges, only on
    hidden edges): ends of lines and arcs and the centres of whole circles
    (peg holes), not the centres of arcs (a curved brace's arc centre lies
    far off the timber) nor the seam point of a circle. Verified on
    FreeCAD 1.1.4: a view's edges come scaled to the sheet with y pointing
    down, its vertices unscaled with y up."""
    sc = view.Scale or 1.0

    def points(edges):
        keep = []
        for e in edges:
            c = e.Curve
            a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
            if type(c).__name__ == "Circle" and (a - b).Length < 1e-9:
                keep.append((c.Center.x / sc, -c.Center.y / sc))
            else:
                keep += [(a.x / sc, -a.y / sc), (b.x / sc, -b.y / sc)]
        return keep

    def on(p, keep):
        return any(abs(p.x - x) < tol and abs(p.y - y) < tol for x, y in keep)

    vis, hid = points(view.getVisibleEdges()), points(view.getHiddenEdges())
    out_v = [(i, p) for i, p in verts if on(p, vis)]
    out_h = [(i, p) for i, p in verts if not on(p, vis) and on(p, hid)]
    # across the timber only levels that mean something on a section:
    # visible lines running along the view (tenon cheeks, shoulders, faces)
    # and hole centres; not the ends of sloping or curved edges
    lev = []
    for e in view.getVisibleEdges():
        c = e.Curve
        a, b = e.Vertexes[0].Point, e.Vertexes[-1].Point
        if type(c).__name__ == "Circle" and (a - b).Length < 1e-9:
            lev.append(-c.Center.y / sc)
        elif type(c).__name__ == "Line" and abs(a.y - b.y) < 1e-6 * sc:
            lev.append(-a.y / sc)
    out_y = [(i, p) for i, p in out_v if any(abs(p.y - y) < tol for y in lev)]
    return out_v or verts, out_h, out_y


def _assign(raw, labs, tol=0.5):
    """Feature positions per face view, drafting style: a view dimensions
    what it shows in visible lines; a position seen only as hidden lines in
    every view is dimensioned once, in the first view that has it. Along
    the axis positions are compared as distances from the start end, so
    the same mortise end counts once whichever face shows it."""
    def dist(r, x):
        return (x - r["box"][0]) if r["sign"] > 0 else (r["box"][1] - x)
    seen = [dist(raw[l_], p.x) for l_ in labs for _i, p in raw[l_]["vis"]]
    given = []
    feats = {}
    for lab in labs:
        r = raw[lab]
        xs = [(p.x, i) for i, p in r["vis"]]
        for i, p in r["hid"]:
            d = dist(r, p.x)
            if not any(abs(d - q) < tol for q in seen + given):
                xs.append((p.x, i))
                given.append(d)
        feats[lab] = dict(xs=_distinct(xs), ys=_distinct([(p.y, i) for i, p in r["lev"]]),
                          sign=r["sign"], box=r["box"])
    return feats


def _extent(view):
    """(xmin, xmax, ymin, ymax) of a view's drawn edges in model mm, view
    coordinates with y up (an arc can bulge past every vertex)."""
    sc = view.Scale or 1.0
    pts = [p for e in list(view.getVisibleEdges()) + list(view.getHiddenEdges())
           for p in e.discretize(Deflection=0.05)]
    return (min(p.x for p in pts) / sc, max(p.x for p in pts) / sc,
            -max(p.y for p in pts) / sc, -min(p.y for p in pts) / sc)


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
    d.FormatSpec = "%.1w"       # whole mm, a half or a tenth where there is one
    page.addView(d)
    if at is not None:          # label position, relative to the view centre
        d.X, d.Y = at
    return d


FIRST = 7.0          # mm from the view outline to the first row's text centre
# TechDraw draws a dimension's line about 0.9 font sizes below (left of,
# for DistanceY) its text centre, and the text is about 1.25 font sizes
# tall as rendered (FreeCAD 1.1.4, measured on exported pages); a row
# pitch of 1.8 font sizes keeps each row's text clear of the line below.
PITCH = 1.8
TOP, BOTTOM, LEFT = 22.0, 12.0, 14.0
RIGHT_ROOM = 95.0    # end views and the note
VIEW_GAP = 8.0


def _font():
    try:
        return App.ParamGet("User parameter:BaseApp/Preferences/Mod/TechDraw/"
                            "Dimensions").GetFloat("FontSize", 5.0) or 5.0
    except Exception:
        return 5.0


def _start_sign(view, frame):
    """+1 when the timber's start end is on the left of the view (the
    view's x runs along the member's x), else -1."""
    xd = view.XDirection
    return 1.0 if xd.x * frame.x[0] + xd.y * frame.x[1] + xd.z * frame.x[2] > 0 else -1.0


def _plan_dims(feats, scale, style, font):
    """Label rows for one view: along (x) and across (y)."""
    xs, ys, sign = feats["xs"], feats["ys"], feats["sign"]
    if style == "chain":
        # nothing outward past the left end or below the lower edge: that
        # corner belongs to the other direction's labels
        along = dimlayout.chain([v for v, _i in xs], scale, font, keep_low=True)
        across = dimlayout.chain([v for v, _i in ys], scale, font, keep_low=True)
    else:
        datum = xs[0][0] if sign > 0 else xs[-1][0]
        along = dimlayout.baseline(datum, [v for v, _i in xs], scale, font)
        across = dimlayout.baseline(ys[0][0], [v for v, _i in ys], scale, font) \
            if len(ys) > 1 else []
    nrow = 1 + max([it["row"] for it in along] or [-1])
    ncol = 1 + max([it["row"] for it in across] or [-1])
    return along, across, nrow, ncol


def _band(ft, plan, scale, font, first):
    """Sheet room a face view needs around its outline: (above, below,
    left) in mm. Below: the rows along the axis; left: the columns of
    section dimensions; above: section labels that sit beyond the top
    edge, and the overall dimension on the first view."""
    al, ac, nrow, ncol = plan
    pitch = PITCH * font
    top = ft["box"][3] * scale
    over = max([it["at"] + dimlayout.text_width(it["value"], font) / 2 - top
                for it in ac] + [0.0])
    above = over + (FIRST + 1.4 * font if first else 0.0)
    below = FIRST + pitch * max(nrow - 1, 0) + 1.6 * font
    left = FIRST + pitch * max(ncol - 1, 0) + 0.8 * font
    return above, below, left


def _fits(feats_by_view, scale, style, font):
    """Sheet room needed at a scale: (fits, plans, left margin)."""
    plans, height, left = {}, TOP - FIRST, 0.0
    width = 0.0
    for k, (lab, ft) in enumerate(feats_by_view.items()):
        plans[lab] = _plan_dims(ft, scale, style, font)
        above, below, lf = _band(ft, plans[lab], scale, font, k == 0)
        h = (ft["box"][3] - ft["box"][2]) * scale
        height += above + h + below + VIEW_GAP
        left = max(left, lf)
        width = max(width, (ft["box"][1] - ft["box"][0]) * scale)
    ok = height <= PAGE_H - BOTTOM and LEFT + left + width <= PAGE_W - RIGHT_ROOM
    return ok, plans, left


class Dims(dict):
    """Dimension objects by key, plus ``plans``: the label layout per view
    (``dimlayout`` items for along and across)."""

    def __init__(self):
        super().__init__()
        self.plans = {}


def _wait_for_views(views, timeout=120.0):
    """Block until TechDraw has projected every view. Verified on 1.1.4:
    headless the projection runs inside recompute(); with the GUI up it
    runs in a worker thread and a view has no edges or vertices right
    after recompute(), so the dimensions (read from the views' vertices)
    must wait for it. A view re-projected at a new scale keeps its old
    edges until the thread is done, so ``views`` may hold (view, width)
    pairs: wait until the drawn edges are that wide on the sheet."""
    if not App.GuiUp:
        return True
    import time
    import FreeCADGui as Gui

    def done(item):
        v, want = item if isinstance(item, tuple) else (item, None)
        edges = v.getVisibleEdges()
        if not edges:
            return False
        if want is None:
            return True
        xs = [p.x for e in edges for p in (e.Vertexes[0].Point, e.Vertexes[-1].Point)]
        return abs((max(xs) - min(xs)) - want) < max(0.5, 0.01 * want)

    t0 = time.time()
    while time.time() - t0 < timeout:
        if all(done(v) for v in views):
            return True
        Gui.updateGui()
        time.sleep(0.02)
    return False


def remove_shop_drawing(doc, name):
    """Delete a page made by make_shop_drawing (its views, dimensions,
    note and template), so a timber's drawing can be made again."""
    page = doc.getObject(name)
    if page is None:
        return False
    names = [v.Name for v in page.Views]
    tpl = page.Template.Name if page.Template is not None else None
    for n in names:
        if doc.getObject(n) is not None:
            doc.removeObject(n)
    doc.removeObject(page.Name)
    if tpl is not None and doc.getObject(tpl) is not None:
        doc.removeObject(tpl)
    return True


def make_shop_drawing(timber, name=None, chain=True, style="baseline", replace=True):
    """TechDraw page for one Timber (see ``_page_steps``). Returns (page,
    views, dims)."""
    return _run_steps(timber.Document,
                      [_page_steps(timber, name, chain, style, replace)])[0]


TIMES = []      # (views waited for, recompute s, wait s) per step, for profiling


def _run_steps(doc, gens):
    """Drive page generators together: each yields the views it waits for
    at the points where the document must be recomputed, so all pages share
    one recompute per step and, with the GUI up, TechDraw projects their
    views in its worker threads at the same time instead of page by page."""
    results = [None] * len(gens)
    live = list(range(len(gens)))
    while live:
        waiting, nxt = [], []
        for k in live:
            try:
                waiting += next(gens[k])
                nxt.append(k)
            except StopIteration as e:
                results[k] = e.value
        if nxt:
            import time
            t0 = time.time()
            doc.recompute()
            t1 = time.time()
            _wait_for_views(waiting)
            TIMES.append((len(waiting), t1 - t0, time.time() - t1))
        live = nxt
    return results


def _page_steps(timber, name=None, chain=True, style="baseline", replace=True):
    """TechDraw page for one Timber. Returns (page, views, dims) where
    dims maps "overall" and "<view> x"/"<view> y" to lists of dimension
    objects.

    ``style`` "baseline" (default) dimensions every feature along the
    timber from its start end (the datum: BTLx's part origin) and across
    it from the view's lower edge; "chain" dimensions neighbouring
    features. Labels are placed by ``dimlayout`` so none overlap, on as
    many rows as needed, and the views are stacked with room for their
    rows; the scale drops until everything fits the sheet.

    The page is made frozen (``KeepUpdated`` off): its dimensions are
    placed for this geometry and refer to view vertices by index, which a
    changed timber renumbers, and keeping 6 views per timber projected on
    every model edit made editing a frame with its pages slow (measured
    in CLAUDE.md). Make the drawing again after changing the timber (the
    command does; ``replace`` deletes the old page first)."""
    doc = timber.Document
    name = name or ("Shop_" + timber.Name)
    if replace:
        remove_shop_drawing(doc, name)
    frame = features.frame_of(timber.Member)
    page = doc.addObject("TechDraw::DrawPage", name)
    page.Label = "Shop drawing " + timber.Label
    tpl = doc.addObject("TechDraw::DrawSVGTemplate", name + "_Template")
    tp = _template_path()
    if tp:
        tpl.Template = tp
    page.Template = tpl
    page.KeepUpdated = True        # until the layout is done, then frozen
    from . import cutlist
    plan, _n, results = features.timber_plan(timber)
    L, W, H = cutlist.stock_extents(frame, plan)
    scale = pick_scale(L, PAGE_W - RIGHT_ROOM - LEFT - 30)
    views = {}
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
        v.X, v.Y = PAGE_W / 2, PAGE_H / 2
        v.LockPosition = True
        views[lab] = v
    note = doc.addObject("TechDraw::DrawViewAnnotation", name + "_Note")
    note.Text = ["%s   %.0f x %.0f, stock length %.0f mm, scale 1:%g"
                 % (timber.Label, frame.width, frame.height, L, 1 / scale)] + \
        ["%s: %s" % (j.Label, j.JointType) for j, _r in results][:8] + \
        (["Running dimensions from the start end (datum)"] if style != "chain" else [])
    note.TextSize = 3.5
    page.addView(note)
    note.X, note.Y = PAGE_W - RIGHT_ROOM / 2 - 25, 40     # its centre: long lines stay on the sheet
    yield list(views.values())             # caller: recompute, wait for the views
    font = _font()
    raw = {}
    for lab, v in list(views.items())[:4]:
        vs = _vertices(v)
        if not vs:
            continue
        vis, hid, lev = _feature_vertices(v, vs)
        raw[lab] = dict(vis=vis, hid=hid, lev=lev, sign=_start_sign(v, frame),
                        box=_extent(v))
    # the scale: largest of the standard ones at which every row fits
    # at each scale, all four faces, else only the +y and +z faces (the
    # hidden edges show the opposite faces' features); the first that fits
    cands = [s for s in SCALES if s <= scale] or [SCALES[-1]]
    feats = _assign(raw, list(raw))
    two = _assign(raw, [k for k in raw if k in ("+y face", "+z face")])
    for sc in cands:
        ok, plans, left = _fits(feats, sc, style, font)
        if ok:
            break
        ok, plans, left = _fits(two, sc, style, font)
        if ok:
            for lab in [k for k in feats if k not in two]:
                doc.removeObject(views.pop(lab).Name)
            feats = two
            break
    if not ok:
        App.Console.PrintWarning("Mortise: shop drawing of %s does not fit the sheet "
                                 "at 1:%g\n" % (timber.Label, 1 / sc))
    if sc != scale:
        scale = sc
        for v in views.values():
            v.Scale = sc
        note.Text = [note.Text[0].rsplit("scale", 1)[0] + "scale 1:%g" % (1 / sc)] + \
            list(note.Text[1:])
    # stack the face views from the top, each with room for its rows
    y = PAGE_H - TOP + FIRST
    xs_left = LEFT + left
    for k, lab in enumerate(l_ for l_ in ("+y face", "-y face", "+z face", "-z face")
                            if l_ in feats):
        ft = feats[lab]
        above, below, _lf = _band(ft, plans[lab], sc, font, k == 0)
        y -= above
        v = views[lab]
        bx = ft["box"]
        h = (bx[3] - bx[2]) * sc
        w = (bx[1] - bx[0]) * sc
        cx = (bx[1] + bx[0]) / 2 * sc
        cy = (bx[3] + bx[2]) / 2 * sc
        # view X/Y is the position of the view's own origin
        v.X = xs_left + w / 2 - cx
        v.Y = y - h / 2 - cy
        y -= h + below + VIEW_GAP
    for k, lab in enumerate(("start end", "end end")):
        views[lab].X = PAGE_W - RIGHT_ROOM + 20 + k * 40
        views[lab].Y = PAGE_H - TOP - 30
    # place and scale the views before any dimension hangs on them:
    # measured on 1.1.4 with the GUI up, moving or rescaling a view that
    # carries 40 dimensions costs 0.8 s against 0.04 s for a bare one; a
    # rescaled view is waited for until its edges have the new width
    yield [(views[lab], (feats[lab]["box"][1] - feats[lab]["box"][0]) * sc)
           for lab in feats]
    dims = Dims()
    for lab, ft in feats.items():
        v = views[lab]
        xs_, ys_ = ft["xs"], ft["ys"]
        lo_y, hi_y = ft["box"][2] * sc, ft["box"][3] * sc
        lo_x = ft["box"][0] * sc
        idx_x = {val: i for val, i in xs_}
        idx_y = {val: i for val, i in ys_}
        if lab == "+y face":
            dims["overall"] = [_dim(doc, page, v, "DistanceX", xs_[0][1], xs_[-1][1],
                                    name + "_Overall", ((xs_[0][0] + xs_[-1][0]) / 2 * sc,
                                                        hi_y + FIRST))]
        if not chain:
            continue
        along, across, _nr, _nc = plans[lab]
        tag = lab[:2].replace("+", "p").replace("-", "m")
        if style == "chain":
            dims[lab + " x"] = [_dim(doc, page, v, "DistanceX", idx_x[it["a"]], idx_x[it["b"]],
                                     "%s_%sx%d" % (name, tag, n),
                                     (it["at"], lo_y - FIRST - PITCH * font * it["row"]))
                                for n, it in enumerate(along)]
            dims[lab + " y"] = [_dim(doc, page, v, "DistanceY", idx_y[it["a"]], idx_y[it["b"]],
                                     "%s_%sy%d" % (name, tag, n),
                                     (lo_x - FIRST - PITCH * font * it["row"], it["at"]))
                                for n, it in enumerate(across)]
        else:
            d0 = xs_[0][0] if ft["sign"] > 0 else xs_[-1][0]
            dims[lab + " x"] = [_dim(doc, page, v, "DistanceX", idx_x[d0], idx_x[it["feature"]],
                                     "%s_%sx%d" % (name, tag, n),
                                     (it["at"], lo_y - FIRST - PITCH * font * it["row"]))
                                for n, it in enumerate(along)]
            dims[lab + " y"] = [_dim(doc, page, v, "DistanceY", ys_[0][1],
                                     idx_y[it["feature"]], "%s_%sy%d" % (name, tag, n),
                                     (lo_x - FIRST - PITCH * font * it["row"], it["at"]))
                                for n, it in enumerate(across)]
        dims.plans[lab] = (along, across)
    yield list(views.values())             # caller: recompute, wait for the views
    page.KeepUpdated = False
    return page, views, dims


def shop_pages(doc):
    """The pages make_shop_drawing made in a document."""
    return [o for o in doc.Objects if o.TypeId == "TechDraw::DrawPage"
            and o.Name.startswith("Shop_")]


def refresh_shop_drawings(doc, pages=None):
    """Project the views of frozen pages again (all shop pages by default)
    and recompute their dimensions, e.g. after opening a document: TechDraw
    does not store a view's projection in the file, and a frozen page is
    not recomputed when it is restored, so it shows empty until then. The
    timber must be unchanged since the page was made (the dimensions refer
    to view vertices by index); after an edit, make the page again."""
    pages = pages if pages is not None else shop_pages(doc)
    for page in pages:
        views = [v for v in page.Views if v.TypeId == "TechDraw::DrawViewPart"]
        for v in views:
            v.touch()
        for v in page.Views:
            if v.TypeId == "TechDraw::DrawViewDimension":
                v.touch()
        page.KeepUpdated = True
        doc.recompute()
        _wait_for_views(views)
        for v in page.Views:
            if v.TypeId == "TechDraw::DrawViewDimension":
                v.touch()
        doc.recompute()
        page.KeepUpdated = False
    return len(pages)


def make_shop_drawings(doc, timbers=None, **kw):
    """A page per Timber (all of them by default), made together (one
    recompute per step for all pages)."""
    ts = timbers or [o for o in doc.Objects if features.is_type(o, features.Timber)]
    return _run_steps(doc, [_page_steps(t, **kw) for t in ts])


def _ensure_projected(page):
    """A frozen page restored from a file has no projection yet: project
    it before exporting."""
    from . import pagewatch
    if pagewatch.needs_refresh(page):
        refresh_shop_drawings(page.Document, [page])


def export_dxf(page, path):
    import TechDraw
    _ensure_projected(page)
    TechDraw.writeDXFPage(page, path)
    return path


def export_svg(page, path):
    """SVG of the whole page (needs the GUI)."""
    import TechDrawGui
    _ensure_projected(page)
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
        if lab not in views:
            continue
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
            lines.append('<text x="0" y="%.1f" font-size="14">along the axis: %s</text>'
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
