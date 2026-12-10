"""Shop drawings: a TechDraw page per timber (FreeCAD layer).

Each page shows the timber's four long faces as its BTLx reference sides
(RS2 +y, RS3 +z, RS4 -y, RS1 -z: the timber rolled about its axis, start
end at left in every view) and both ends, with hidden edges drawn so
mortises and peg holes show, an overall length and running dimensions
from the start end along the axis and from the lower edge across it.
Dimensions, captions and the joint notes are one SVG overlay per page
(``sheet``); the workbench's A3 template carries a title block whose
fields TechDraw can edit.

Verified on FreeCAD 1.1.4: pages, views and symbols compute headless
(FreeCADCmd); writing the page to DXF works headless
(``TechDraw.writeDXFPage``, the overlay and title block are added to it);
writing it to SVG needs the GUI module (``TechDrawGui.exportPageAsSvg``),
so ``export_svg`` is only available with the GUI up. ``views_svg`` is a
plain SVG fallback drawn from the views' computed edges (headless).
"""

import os

import FreeCAD as App

from . import dimlayout, features

SCALES = (1.0, 0.5, 0.25, 0.2, 0.1, 0.05, 0.04, 0.02)
PAGE_W, PAGE_H = 420.0, 297.0          # A3 landscape
TEMPLATE = os.path.join(os.path.dirname(__file__), "resources", "templates",
                        "Mortise_A3_Landscape.svg")      # made by sheet.template_svg()
DIM_FONT = 3.5       # overlay text height (ISO 3098 3.5 mm); objects mode uses TechDraw's
FACE_ORDER = ("+y face", "+z face", "-y face", "-z face")
CONVENTION = "Start end S at left in every view; running dimensions from S"


def _template_path(name=None):
    if name is None:
        return TEMPLATE if os.path.exists(TEMPLATE) else None
    base = os.path.join(App.getResourceDir(), "Mod", "TechDraw", "Templates")
    for sub in ("ISO", ""):
        p = os.path.join(base, sub, name)
        if os.path.exists(p):
            return p
    return None


def _faces(frame):
    """(label, view direction, x direction, BTLx reference side) for the
    four long faces and the two ends of a member frame. TechDraw's
    Direction points from the object towards the viewer.

    Convention (CLAUDE.md piece 10): every face is seen from outside with
    the member's x, from the start end, running left to right, i.e. the
    timber is rolled about its axis from view to view the way a framer
    rolls it on the trestles, and each view is the BTLx reference side
    (manual 2.3.0 p5: part X = member x, Y = member z, Z = -member y; RS1
    -z, RS2 +y, RS3 +z, RS4 -y, RS5 and RS6 the ends) with the side's own
    x to the right and y up (TechDraw's view up = Direction x XDirection,
    which is the side's y for each RS). So the running dimensions grow left
    to right in every view and no view is the back of another one."""
    def v(p):
        return App.Vector(p[0], p[1], p[2])
    x, y, z = v(frame.x), v(frame.y), v(frame.z)
    return (("+y face", y, x, "RS2"), ("+z face", z, x, "RS3"), ("-y face", -y, x, "RS4"),
            ("-z face", -z, x, "RS1"), ("start end", -x, -y, "RS5"), ("end end", x, -y, "RS6"))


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
RIGHT_ROOM = 95.0    # end views, notes and the title block
NOTE_TOP = 230.0     # first notes line (page y, up)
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
    """Label rows for one view: along (x) and across (y). Items carry
    ``ref`` (where the dimension starts) and ``feature``; chain items also
    ``a``/``b``."""
    xs, ys, sign = feats["xs"], feats["ys"], feats["sign"]
    if style == "chain":
        # nothing outward past the left end or below the lower edge: that
        # corner belongs to the other direction's labels
        along = dimlayout.chain([v for v, _i in xs], scale, font, keep_low=True)
        across = dimlayout.chain([v for v, _i in ys], scale, font, keep_low=True)
        for it in along + across:
            it.update(ref=it["a"], feature=it["b"])
    else:
        datum = xs[0][0] if sign > 0 else xs[-1][0]
        if style == "joints":
            along = dimlayout.grouped(datum, [v for v, _i in xs], scale, font,
                                      gap=JOINT_GAP)
        else:
            along = dimlayout.baseline(datum, [v for v, _i in xs], scale, font)
            for it in along:
                it["ref"] = datum
        across = dimlayout.baseline(ys[0][0], [v for v, _i in ys], scale, font) \
            if len(ys) > 1 else []
        for it in across:
            it["ref"] = ys[0][0]
    nrow = 1 + max([it["row"] for it in along] or [-1])
    ncol = 1 + max([it["row"] for it in across] or [-1])
    return along, across, nrow, ncol


JOINT_GAP = 16.0     # sheet mm between features that start a new joint group
CAPTION = 6.0        # sheet mm above a face view for its caption


def _band(ft, plan, scale, font, first):
    """Sheet room a face view needs around its outline: (above, below,
    left) in mm. Below: the rows along the axis; left: the columns of
    section dimensions; above: the caption, section labels that sit beyond
    the top edge, and the overall dimension on the first view."""
    al, ac, nrow, ncol = plan
    pitch = PITCH * font
    top = ft["box"][3] * scale
    over = max([it["at"] + dimlayout.text_width(it["value"], font) / 2 - top
                for it in ac] + [0.0])
    above = over + CAPTION + (FIRST + 1.4 * font if first else 0.0)
    below = FIRST + pitch * max(nrow - 1, 0) + 1.6 * font
    left = FIRST + pitch * max(ncol - 1, 0) + 0.8 * font
    return above, below, left


def _fits(feats_by_view, scale, style, font):
    """Sheet room needed at a scale: (fits, plans, left margin)."""
    plans, height, left = {}, TOP - FIRST, 0.0
    width = 0.0
    for k, lab in enumerate(l_ for l_ in FACE_ORDER if l_ in feats_by_view):
        ft = feats_by_view[lab]
        plans[lab] = _plan_dims(ft, scale, style, font)
        above, below, lf = _band(ft, plans[lab], scale, font, k == 0)
        h = (ft["box"][3] - ft["box"][2]) * scale
        height += above + h + below + VIEW_GAP
        left = max(left, lf)
        width = max(width, (ft["box"][1] - ft["box"][0]) * scale)
    ok = height <= PAGE_H - BOTTOM and LEFT + left + width <= PAGE_W - RIGHT_ROOM
    return ok, plans, left


class Dims(dict):
    """Dimensions by key ("overall", "<view> x", "<view> y"), plus
    ``plans``: the label layout per view (``dimlayout`` items for along
    and across)."""

    def __init__(self):
        super().__init__()
        self.plans = {}


class Dim:
    """One dimension of the overlay (``dims="svg"``): the value measured
    between two projected view vertices, in model mm, and where it sits on
    the page (page mm, y up). ``getRawValue`` and ``Type`` read like a
    TechDraw dimension's."""

    def __init__(self, name, view, kind, ia, ib, pa, pb, at, value):
        self.Name, self.view, self.Type = name, view, kind
        self.ia, self.ib, self.pa, self.pb, self.at = ia, ib, pa, pb, at
        self.value = value

    def getRawValue(self):
        return self.value

    def to_json(self):
        return dict(name=self.Name, view=self.view, type=self.Type, ia=self.ia, ib=self.ib,
                    pa=list(self.pa), pb=list(self.pb), at=list(self.at), value=self.value)

    @classmethod
    def from_json(cls, d):
        return cls(d["name"], d["view"], d["type"], d["ia"], d["ib"], tuple(d["pa"]),
                   tuple(d["pb"]), tuple(d["at"]), d["value"])


def _val(q):
    return q.Value if hasattr(q, "Value") else float(q)


def dim_geometry(d):
    """(kind, label centre, page point a, page point b, value) of a
    dimension, an overlay ``Dim`` or a TechDraw dimension object."""
    if isinstance(d, Dim):
        return d.Type, d.at, d.pa, d.pb, d.value
    v = d.References2D[0][0]
    vx = dict(_vertices(v))
    subs = []
    for r in d.References2D:
        subs += [r[1]] if isinstance(r[1], str) else list(r[1])
    ia, ib = (int(x[6:]) for x in subs)
    sc = v.Scale
    ox, oy = _val(v.X), _val(v.Y)
    pa = (ox + vx[ia].x * sc, oy + vx[ia].y * sc)
    pb = (ox + vx[ib].x * sc, oy + vx[ib].y * sc)
    return d.Type, (ox + _val(d.X), oy + _val(d.Y)), pa, pb, d.getRawValue()


def overlay_of(page):
    """The page's dimension overlay (a TechDraw::DrawViewSymbol), or None."""
    for v in page.Views:
        if v.TypeId == "TechDraw::DrawViewSymbol" and v.Name.endswith("_Dims"):
            return v
    return None


def page_dims(page):
    """Dims of a page from its overlay's stored data (also after reopening
    the document), or from its TechDraw dimension objects."""
    import json
    out = Dims()
    ov = overlay_of(page)
    if ov is not None and hasattr(ov, "DimensionData") and ov.DimensionData:
        data = json.loads(ov.DimensionData)
        for key, items in data["dims"].items():
            out[key] = [Dim.from_json(it) for it in items]
        return out
    for v in page.Views:
        if v.TypeId == "TechDraw::DrawViewDimension":
            out.setdefault("objects", []).append(v)
    return out


def remeasure(page):
    """Measure every overlay dimension again on the views' current
    projection: (largest difference from the stored value, number
    measured). A frozen page whose timber is unchanged gives 0; after
    reopening a document it shows the projection on selection gives the
    same vertices."""
    doc = page.Document
    worst, n = 0.0, 0
    cache = {}
    for ds in page_dims(page).values():
        for d in ds:
            if not isinstance(d, Dim):
                continue
            v = doc.getObject(d.view)
            if v is None:
                continue
            if v.Name not in cache:
                cache[v.Name] = dict(_vertices(v))
            vx = cache[v.Name]
            if d.ia not in vx or d.ib not in vx:
                return float("inf"), n
            a, b = vx[d.ia], vx[d.ib]
            val = abs(b.x - a.x) if d.Type == "DistanceX" else abs(b.y - a.y)
            worst = max(worst, abs(val - d.value))
            n += 1
    return worst, n


def overlay_prims(page):
    """Primitives (``sheet``) of a page's overlay: dimensions, captions
    and notes, from the stored data."""
    import json
    ov = overlay_of(page)
    if ov is None or not getattr(ov, "DimensionData", ""):
        return []
    data = json.loads(ov.DimensionData)
    return _prims_of(data)


def _prims_of(data):
    from . import sheet
    font = data.get("font", DIM_FONT)
    prims = []
    for items in data["dims"].values():
        for it in items:
            prims += sheet.dim_prims(it["type"], it["pa"], it["pb"], it["at"], it["value"], font)
    for t in data.get("texts", []):
        prims.append(("text",) + tuple(t))
    for ln in data.get("lines", []):
        prims.append(("line",) + tuple(ln))
    return prims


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


def make_shop_drawing(timber, name=None, chain=True, style="baseline", replace=True,
                      dims="svg"):
    """TechDraw page for one Timber (see ``_page_steps``). Returns (page,
    views, dims)."""
    return _run_steps(timber.Document,
                      [_page_steps(timber, name, chain, style, replace, dims)])[0]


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


def _drawing_number(timber):
    ts = [o for o in timber.Document.Objects if features.is_type(o, features.Timber)]
    k = ts.index(timber) + 1 if timber in ts else 0
    return "%s-%02d" % (timber.Document.Label, k)


def _wrap(text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def _page_steps(timber, name=None, chain=True, style="baseline", replace=True, dims="svg"):
    """TechDraw page for one Timber. Returns (page, views, dims) where
    dims maps "overall" and "<view> x"/"<view> y" to lists of dimensions.

    ``style`` "baseline" (default) dimensions every feature along the
    timber from its start end (the datum: BTLx's part origin) and across
    it from the view's lower edge; "joints" groups the features of each
    joint and dimensions them from the group's first feature, with running
    dimensions from the start end to each group (``dimlayout.grouped``);
    "chain" dimensions neighbouring features. Labels are placed by
    ``dimlayout`` so none overlap and none lies over an extension line,
    on as many rows as needed, and the views are stacked with room for
    their rows; the scale drops until everything fits the sheet.

    ``dims`` "svg" (default): the dimensions, view captions and notes are
    one SVG overlay (a TechDraw::DrawViewSymbol named ``<page>_Dims``)
    whose values are measured between the projected view vertices; its
    data is kept in the symbol's ``DimensionData`` (JSON) and read back by
    ``page_dims``. "objects": one TechDraw::DrawViewDimension per value
    (the 0.3 behaviour), slow to restore with many pages (CLAUDE.md).

    The page uses the workbench's A3 template with a title block whose
    fields (timber mark, section, stock length, scale, drawing number,
    date, project, convention) are TechDraw editable texts.

    The page is made frozen (``KeepUpdated`` off): its dimensions are
    placed for this geometry and refer to view vertices by index, which a
    changed timber renumbers. Make the drawing again after changing the
    timber (the command does; ``replace`` deletes the old page first)."""
    from . import cutlist, sheet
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
    plan, _n, results = features.timber_plan(timber)
    L, W, H = cutlist.stock_extents(frame, plan)
    scale = pick_scale(L, PAGE_W - RIGHT_ROOM - LEFT - 30)
    views, rs_of = {}, {}
    for k, (lab, d, xd, rs) in enumerate(_faces(frame)):
        v = doc.addObject("TechDraw::DrawViewPart", "%s_%d" % (name, k))
        v.Label = "%s %s %s" % (timber.Label, rs, lab)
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
        rs_of[lab] = rs
    note = None
    if dims == "objects":
        note = doc.addObject("TechDraw::DrawViewAnnotation", name + "_Note")
        note.Text = ["%s   %.0f x %.0f, stock length %.0f mm"
                     % (timber.Label, frame.width, frame.height, L)] + \
            ["%s: %s" % (j.Label, j.JointType) for j, _r in results][:8]
        note.TextSize = 3.5
        page.addView(note)
        note.X, note.Y = PAGE_W - RIGHT_ROOM + 2, NOTE_TOP
    yield list(views.values())             # caller: recompute, wait for the views
    font = DIM_FONT if dims == "svg" else _font()
    raw = {}
    for lab in FACE_ORDER:
        v = views[lab]
        vs = _vertices(v)
        if not vs:
            continue
        vis, hid, lev = _feature_vertices(v, vs)
        raw[lab] = dict(vis=vis, hid=hid, lev=lev, sign=_start_sign(v, frame),
                        box=_extent(v), verts=dict(vs))
    # the scale: largest of the standard ones at which every row fits
    # at each scale, all four faces, else only the +y and +z faces (RS2 and
    # RS3, the two standard sides; their hidden edges show the opposite
    # faces' features); the first that fits
    cands = [s_ for s_ in SCALES if s_ <= scale] or [SCALES[-1]]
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
    # stack the face views from the top, each with room for its rows
    y = PAGE_H - TOP + FIRST
    xs_left = LEFT + left
    texts = []
    order = [l_ for l_ in FACE_ORDER if l_ in feats]
    for k, lab in enumerate(order):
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
        # caption above the view's left end; the start end is marked S
        top = y + above - (FIRST + 1.4 * font if k == 0 else 0.0)
        texts.append([xs_left, top - CAPTION + 2.2, "%s (%s), start end S at left" % (rs_of[lab], lab),
                      2.5, 0.0, "start"])
        y -= h + below + VIEW_GAP
    col = PAGE_W - RIGHT_ROOM
    # end views hang from a line under their captions; a bent member's end
    # view is as tall as its bend, so the notes start under the lower one
    end_top, end_low = PAGE_H - TOP - 12, PAGE_H - TOP - 48
    for k, lab in enumerate(("start end", "end end")):
        v = views[lab]
        try:
            bx = _extent(v)
        except ValueError:          # nothing projected
            bx = (0.0, 0.0, 0.0, 0.0)
        h = (bx[3] - bx[2]) * sc
        v.X = col + 20 + k * 40 - (bx[1] + bx[0]) / 2 * sc
        v.Y = end_top - h / 2 - (bx[3] + bx[2]) / 2 * sc
        end_low = min(end_low, end_top - h)
        texts.append([col + 20 + k * 40, PAGE_H - TOP - 8, "%s %s" % (rs_of[lab], lab),
                      2.5, 0.0, "middle"])
    # notes: joints on this timber, in the right column under the end views
    ny = min(NOTE_TOP, end_low - 8.0)
    notes = ["Joints:"] + ["%s  %s" % (j.Label, j.JointType) for j, _r in results]
    if len(notes) > 16:
        notes = notes[:15] + ["... %d more" % (len(notes) - 15)]
    note_lines = []
    for ln in notes:
        for part in _wrap(ln, 46):
            note_lines.append([col + 2, ny, part, 2.5, 0.0, "start"])
            ny -= 4.0
    # title block fields
    try:
        try:
            from . import features as _ft
            gm = _ft.grid_marks(doc).get(timber.Label)
        except Exception:
            gm = None
        fields = sheet.default_fields(
            "%s (%s)" % (timber.Label, gm) if gm else timber.Label, "%.0f x %.0f" % (frame.width, frame.height), "%.0f mm" % L,
            "1:%g" % (1 / sc), _drawing_number(timber), doc.Label,
            convention=CONVENTION if style != "chain" else
            "Start end S at left in every view; chain dimensions")
        et = dict(tpl.EditableTexts)
        et.update({k_: str(v_) for k_, v_ in fields.items()})
        tpl.EditableTexts = et
    except Exception as e:      # a template without these fields
        App.Console.PrintLog("Mortise: title block not filled: %s\n" % e)
    # place and scale the views before any dimension hangs on them:
    # measured on 1.1.4 with the GUI up, moving or rescaling a view that
    # carries 40 dimensions costs 0.8 s against 0.04 s for a bare one; a
    # rescaled view is waited for until its edges have the new width
    yield [(views[lab], (feats[lab]["box"][1] - feats[lab]["box"][0]) * sc)
           for lab in feats]
    out = Dims()
    for k, lab in enumerate(order):
        ft = feats[lab]
        v = views[lab]
        vx = raw[lab]["verts"]
        ox, oy = _val(v.X), _val(v.Y)
        xs_, ys_ = ft["xs"], ft["ys"]
        lo_y, hi_y = ft["box"][2] * sc, ft["box"][3] * sc
        lo_x = ft["box"][0] * sc
        idx_x = {val: i for val, i in xs_}
        idx_y = {val: i for val, i in ys_}
        tag = lab[:2].replace("+", "p").replace("-", "m")

        def mk(kind, ia, ib, nm, at):
            if dims == "objects":
                return _dim(doc, page, v, kind, ia, ib, nm, at)
            pa = (ox + vx[ia].x * sc, oy + vx[ia].y * sc)
            pb = (ox + vx[ib].x * sc, oy + vx[ib].y * sc)
            val = abs(vx[ib].x - vx[ia].x) if kind == "DistanceX" else abs(vx[ib].y - vx[ia].y)
            return Dim(nm, v.Name, kind, ia, ib, pa, pb, (ox + at[0], oy + at[1]), val)

        if k == 0:
            out["overall"] = [mk("DistanceX", xs_[0][1], xs_[-1][1], name + "_Overall",
                                 ((xs_[0][0] + xs_[-1][0]) / 2 * sc, hi_y + FIRST))]
        if not chain:
            continue
        along, across, _nr, _nc = plans[lab]
        out[lab + " x"] = [mk("DistanceX", idx_x[it["ref"]], idx_x[it["feature"]],
                              "%s_%sx%d" % (name, tag, n),
                              (it["at"], lo_y - FIRST - PITCH * font * it["row"]))
                           for n, it in enumerate(along)]
        out[lab + " y"] = [mk("DistanceY", idx_y[it["ref"]], idx_y[it["feature"]],
                              "%s_%sy%d" % (name, tag, n),
                              (lo_x - FIRST - PITCH * font * it["row"], it["at"]))
                           for n, it in enumerate(across)]
        out.plans[lab] = (along, across)
    if note_lines:
        # running labels beyond the far end can reach into the right
        # column: the notes go into the first gap under the end views that
        # holds them all, clear of those labels, above the title block
        busy = []
        for key, ds in out.items():
            for d_ in ds:
                if getattr(d_, "Type", "") != "DistanceX" or not isinstance(d_, Dim):
                    continue
                half = 0.36 * font * len("%.1f" % d_.value) + 1.0
                if d_.at[0] + half > col:
                    busy.append((d_.at[1] - 0.9 * font - 1.0, d_.at[1] + 0.9 * font + 1.0))
        floor = sheet.tb_box()[3] + 4.0
        need = 4.0 * len(note_lines) + 1.0
        top = note_lines[0][1] + 2.5
        while True:
            hit = [b_ for b_ in busy if b_[0] < top and b_[1] > top - need]
            if not hit or top - need < floor:
                break
            top = min(b_[0] for b_ in hit)
        if top - need < floor:            # no gap: under the lowest label
            top = min([note_lines[0][1] + 2.5] + [b_[0] for b_ in busy])
        shift = top - (note_lines[0][1] + 2.5)
        kept = [[x_, y_ + shift] + rest for x_, y_, *rest in note_lines
                if y_ + shift > floor]
        if len(kept) < len(note_lines) and kept:
            kept[-1][2] = "... %d more lines" % (len(note_lines) - len(kept) + 1)
        texts += kept
    if dims == "svg":
        import json
        data = dict(font=font, texts=texts,
                    dims={key: [d_.to_json() for d_ in ds] for key, ds in out.items()})
        sym = doc.addObject("TechDraw::DrawViewSymbol", name + "_Dims")
        sym.Label = "%s dimensions" % timber.Label
        sym.addProperty("App::PropertyString", "DimensionData", "Mortise",
                        "Dimensions, captions and notes of this overlay (JSON)")
        sym.DimensionData = json.dumps(data)
        sym.Symbol = sheet.svg(_prims_of(data))
        page.addView(sym)
        # a symbol is drawn centred on its X, Y: the overlay is the whole sheet
        sym.X, sym.Y = PAGE_W / 2, PAGE_H / 2
        sym.LockPosition = True
    yield list(views.values())             # caller: recompute, wait for the views
    page.KeepUpdated = False
    return page, views, out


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
    """DXF of the page: TechDraw writes the views (and annotations); the
    overlay (dimensions, captions, notes), the frame and the title block
    with its fields are added as LINE, SOLID and TEXT entities, since
    TechDraw.writeDXFPage leaves symbols and the template out (verified
    on 1.1.4)."""
    import TechDraw
    from . import sheet
    _ensure_projected(page)
    TechDraw.writeDXFPage(page, path)
    prims = overlay_prims(page)
    tpl = page.Template
    if tpl is not None and getattr(tpl, "Template", "") == TEMPLATE:
        prims += sheet.frame_lines() + sheet.title_block(dict(tpl.EditableTexts))
    if prims:
        sheet.inject_dxf(path, prims)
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
