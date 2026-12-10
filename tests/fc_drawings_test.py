"""Headless FreeCAD tests for the shop drawings (freecad/mortise/drawings.py).

Run: tests/run_freecad_tests.sh drawings   (also part of the default run)
Log: tests/out/fc_drawings_test.txt, success marker MORTISE_DRAWINGS_OK.

  G  a girt tenoned and pegged into two posts: a page with six views, all
     computed headless; the overall dimension == the cut list's stock
     length; each face view's chain dimensions add up to it; the first link
     of the chain on a face is the tenon length; the cross chain adds up to
     the section; DXF of the page written headless; the plain SVG fallback
  F  one bay frame: a page per timber, every overall dimension == the cut
     list's stock length (curved braces as their chord blank)
"""
import os
import re
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_drawings_test.txt")


EXT = []


def check_layout(chk, page, views, dims, what, strict=True):
    """Legibility on the sheet: no two dimension labels overlap (estimated
    text boxes, both directions, also between views), every label sits
    where the layout put it, every face view and its rows lie on the
    sheet and the face views do not overlap one another."""
    from freecad.mortise import dimlayout, drawings
    font = drawings.DIM_FONT if drawings.overlay_of(page) is not None else drawings._font()
    th = 1.25 * font                 # rendered text height (measured)
    boxes, lines = [], []
    for key, ds in dims.items():
        for d in ds:
            kind, (cx, cy), pa, pb, val = drawings.dim_geometry(d)
            w = dimlayout.text_width(val, font)
            if kind == "DistanceY":           # text runs up the sheet
                boxes.append((cx - th / 2, cy - w / 2, cx + th / 2, cy + w / 2, d.Name))
                lx = cx + 0.9 * font
                y0, y1 = min(pa[1], pb[1]), max(pa[1], pb[1])
                lines.append(("v", lx, min(y0, cy - w / 2), max(y1, cy + w / 2), d.Name))
            else:
                boxes.append((cx - w / 2, cy - th / 2, cx + w / 2, cy + th / 2, d.Name))
                ly = cy - 0.9 * font
                x0, x1 = min(pa[0], pb[0]), max(pa[0], pb[0])
                lines.append(("h", ly, min(x0, cx - w / 2), max(x1, cx + w / 2), d.Name))
    crossed = []
    for b in boxes:
        for kind, at, lo, hi, nm in lines:
            if nm == b[4]:
                continue
            if kind == "h" and b[1] < at < b[3] and lo < b[2] and b[0] < hi:
                crossed.append((b[4], nm))
            if kind == "v" and b[0] < at < b[2] and lo < b[3] and b[1] < hi:
                crossed.append((b[4], nm))
    chk(crossed == [], "%s: no dimension line runs through another dimension's label %s"
        % (what, crossed[:4]))
    # extension lines: from each measured point out to its dimension line
    ext = []
    for key, ds in dims.items():
        for d in ds:
            kind, (cx, cy), pa, pb, val = drawings.dim_geometry(d)
            for p_ in (pa, pb):
                if kind == "DistanceY":
                    lx = cx + 0.9 * font
                    ext.append(("h", p_[1], min(p_[0], lx), max(p_[0], lx), d.Name))
                else:
                    ly = cy - 0.9 * font
                    ext.append(("v", p_[0], min(p_[1], ly), max(p_[1], ly), d.Name))
    through = set()
    for b in boxes:
        for kind, at, lo, hi, nm in ext:
            if nm == b[4]:
                continue
            if kind == "v" and b[0] + 1e-6 < at < b[2] - 1e-6 and lo < b[3] and b[1] < hi:
                through.add((b[4], round(at, 3)))
            if kind == "h" and b[1] + 1e-6 < at < b[3] - 1e-6 and lo < b[2] and b[0] < hi:
                through.add((b[4], round(at, 3)))
    if strict:
        chk(not through, "%s: no extension line through a label (%d) %s"
            % (what, len(through), sorted(through)[:3]))
    else:
        log("   %s: %d extension lines through a label" % (what, len(through)))
    EXT.append(len(through))
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[0] < b[2] - 1e-6 and b[0] < a[2] - 1e-6 and a[1] < b[3] - 1e-6 \
                    and b[1] < a[3] - 1e-6:
                bad.append((a[4], b[4]))
    chk(bad == [], "%s: %d dimension labels, none overlapping %s" % (what, len(boxes), bad[:4]))
    off = [b[4] for b in boxes if b[0] < 0 or b[1] < 0 or b[2] > drawings.PAGE_W
           or b[3] > drawings.PAGE_H]
    chk(off == [], "%s: every label on the sheet %s" % (what, off[:4]))
    vb = []
    for lab in ("+y face", "-y face", "+z face", "-z face"):
        if lab not in views:
            continue
        v = views[lab]
        bb = v.getVisibleEdges()
        if not bb:
            continue
        pts = [p for e in bb for p in e.discretize(Deflection=0.5)]
        # view edges come scaled to the sheet with y down (vertices do not)
        x0 = v.X.Value + min(p.x for p in pts)
        x1 = v.X.Value + max(p.x for p in pts)
        y0 = v.Y.Value - max(p.y for p in pts)
        y1 = v.Y.Value - min(p.y for p in pts)
        vb.append((x0, y0, x1, y1, lab))
    inside = all(0 <= b[0] and b[2] <= drawings.PAGE_W and 0 <= b[1] and b[3] <= drawings.PAGE_H
                 for b in vb)
    chk(inside, "%s: face views on the sheet %s" % (what, [tuple(round(c) for c in b[:4])
                                                            for b in vb]))
    hit = [(a[4], b[4]) for k, a in enumerate(vb) for b in vb[k + 1:]
           if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]]
    lab_in_view = [(bx[4], b[4]) for bx in boxes for b in vb
                   if bx[0] < b[2] and b[0] < bx[2] and bx[1] < b[3] and b[1] < bx[3]]
    chk(hit == [] and lab_in_view == [], "%s: views apart, no label on a view %s %s"
        % (what, hit, lab_in_view[:4]))


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import drawings, features

    chk = log.check

    def stock(doc):
        return {r["Name"]: r["Length (mm)"] for r in features.cut_list(doc)
                if r["Kind"] == "Timber"}

    # ------------------------------------------------------------ G
    log("\n== G: girt between two posts")
    doc = App.newDocument("DrawG")
    p1 = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post1", doc=doc)
    p2 = features.make_timber((2000, 0, 0), (2000, 0, 3000), 200, 200, label="Post2", doc=doc)
    g = features.make_timber((0, 0, 2000), (2000, 0, 2000), 100, 150, label="Girt", doc=doc)
    features.make_joint(g, p1, label="J1", Through=False, Pegs=1)
    features.make_joint(g, p2, label="J2", Through=False, Pegs=1)
    chk(fc.recompute(log, doc, "G"), "recompute clean")
    page, views, dims = drawings.make_shop_drawing(g)
    chk(len(views) == 6, "six views (%d)" % len(views))
    bad = [v.Label for v in views.values() if "Invalid" in v.State or "Error" in v.State]
    chk(bad == [], "every view computed headless %s" % bad)
    chk(all(len(v.getVisibleEdges()) > 0 for v in views.values()), "every view has edges")
    L = stock(doc)["Girt"]
    ov = dims["overall"][0].getRawValue()
    chk(abs(ov - L) < 0.06, "overall dimension %.3f == stock length %.1f" % (ov, L))
    tl = features.result_of(doc.getObject("J1")).results["ActualTenonLength"]

    def chain_of(vals):
        v = sorted(vals)
        return [b - a for a, b in zip([0.0] + v, v)]

    for lab in ("+y face", "-y face", "+z face", "-z face"):
        xs = [d.getRawValue() for d in dims[lab + " x"]]
        chk(abs(max(xs) - L) < 0.06 and xs == sorted(xs),
            "%s: running dimensions from the start end %s, the last == %.1f"
            % (lab, [round(x, 1) for x in xs], L))
    xs = chain_of([d.getRawValue() for d in dims["+z face x"]])
    chk(abs(sum(xs[:3]) - tl) < 1e-6 and abs(sum(xs[-3:]) - tl) < 1e-6
        and abs(xs[1] - 19) < 1e-6 and abs(xs[2] - 16) < 1e-6,
        "top face: tenon end to hole, the 19 mm hole (hidden), 16 mm to the shoulder "
        "(Fig AIII.1) add up to the tenon length %.1f at both ends" % tl)
    ys = [d.getRawValue() for d in dims["+y face y"]]
    chk(abs(max(ys) - 150) < 1e-6 and any(abs(y - 75) < 1e-6 for y in ys),
        "cross dimensions on the side face from the lower edge: peg at 75, top at 150 "
        "(%s)" % [round(y, 1) for y in ys])
    yz = chain_of([d.getRawValue() for d in dims["+z face y"]])
    chk(abs(sum(yz) - 100) < 1e-6 and any(abs(y - 38) < 1e-6 for y in yz),
        "cross dimensions on the top face add up to 100 and show the 38 mm tenon (%s)"
        % [round(y, 1) for y in yz])
    check_layout(chk, page, views, dims, "girt")
    # convention: every face view has the start end at left, so running
    # values grow left to right (also on the -y and -z faces)
    for lab in ("+y face", "-y face", "+z face", "-z face"):
        pts = sorted((d.pb[0] if abs(d.pb[0] - d.pa[0]) > 0 else d.pa[0], d.getRawValue())
                     for d in dims[lab + " x"])
        chk([v_ for _x, v_ in pts] == sorted(v_ for _x, v_ in pts),
            "%s: running values grow left to right (start end at left)" % lab)
    worst, nm = drawings.remeasure(page)
    chk(nm > 20 and worst < 1e-9, "the %d overlay values measured again on the views: %.2g"
        % (nm, worst))
    sym = drawings.overlay_of(page)
    nd = sum(1 for v in page.Views if v.TypeId == "TechDraw::DrawViewDimension")
    chk(sym is not None and nd == 0 and "<text" in sym.Symbol
        and drawings.page_dims(page)["overall"][0].getRawValue() == ov,
        "one SVG overlay holds the dimensions (no dimension objects), read back by page_dims")
    et = page.Template.EditableTexts
    chk(et.get("Mark") in ("Girt", "Girt (A1-A2)") and et.get("Section") == "100 x 150"
        and et.get("StockLength") == "%.0f mm" % L and et.get("Scale") == "1:10"
        and et.get("DrawingNo", "").endswith("-03") and len(et.get("Date", "")) == 10,
        "title block fields filled %s" % dict(et))
    # per-joint (grouped) dimensions: values within a joint from its first feature
    pj, vj, dj = drawings.make_shop_drawing(g, name="ShopJoints_Girt", style="joints")
    tz = sorted(round(d.getRawValue(), 3) for d in dj["+z face x"])
    chk(any(abs(t - 19) < 1e-3 for t in tz) and any(abs(t - 35) < 1e-3 for t in tz)
        and any(abs(t - (L - tl)) < 0.06 for t in tz) and any(abs(t - tl) < 1e-3 for t in tz),
        "joints style, top face: 19 and 35 within the first joint (hole, shoulder from "
        "the near hole edge), the far joint placed from the start end (%.1f) and its "
        "tenon end %.0f from there, %s" % (L - tl, tl, tz))
    check_layout(chk, pj, vj, dj, "girt joints")
    # the old dimension objects stay available
    po, vo, do = drawings.make_shop_drawing(g, name="ShopObj_Girt", dims="objects")
    nd = sum(1 for v in po.Views if v.TypeId == "TechDraw::DrawViewDimension")
    chk(nd > 10 and abs(do["overall"][0].getRawValue() - L) < 0.06
        and all("Invalid" not in d.State for ds in do.values() for d in ds),
        "dims='objects': %d TechDraw dimensions, overall %.1f" % (nd, do["overall"][0].getRawValue()))
    # the chain style, same timber
    pc, vc, dc = drawings.make_shop_drawing(g, name="ShopChain_Girt", style="chain")
    for lab in ("+y face", "-y face", "+z face", "-z face"):
        xs = [d.getRawValue() for d in dc[lab + " x"]]
        chk(abs(sum(xs) - L) < 0.06, "chain style %s: chain along the axis %s adds up to %.1f"
            % (lab, [round(x, 1) for x in xs], L))
    check_layout(chk, pc, vc, dc, "girt chain", strict=False)   # chains do not avoid lines
    dxf = drawings.export_dxf(page, os.path.join(fc.OUT, "shop_girt.dxf"))
    txt = open(dxf).read()
    n_line, n_circ = len(re.findall(r"\nLINE\n", txt)), len(re.findall(r"\nCIRCLE\n", txt))
    n_text = len(re.findall(r"\nTEXT\n", txt))
    log("   DXF %d bytes, %d LINE, %d CIRCLE, %d TEXT" % (len(txt), n_line, n_circ, n_text))
    ndim = sum(len(ds) for ds in dims.values())
    chk(n_line > 20 and n_text >= ndim + 7 and "\n1\n1978\n" in txt and ("\n1\nGirt\n" in txt or "\n1\nGirt (A1-A2)\n" in txt),
        "DXF page written headless with the views, every dimension value (%d) and the "
        "title block" % ndim)
    try:
        import ezdxf  # noqa: F401
        doc_ = ezdxf.readfile(dxf)
        chk(len(doc_.modelspace()) > 0, "ezdxf reads the DXF back")
    except ImportError:
        log("   (ezdxf not available in FreeCAD; DXF read back not checked)")
    svgp, total = drawings.views_svg(views, dims, os.path.join(fc.OUT, "shop_girt_plain.svg"),
                                     "Girt")
    svg = open(svgp).read()
    chk(abs(total - L) < 0.06 and svg.count("<path") > 20 and "stroke-dasharray" in svg,
        "plain SVG: overall %.1f, %d paths, hidden edges dashed" % (total, svg.count("<path")))
    doc.saveAs(os.path.join(fc.OUT, "shop_girt.FCStd"))
    App.closeDocument(doc.Name)

    # ------------------------------------------------------------ F
    log("\n== F: one bay frame, a page per timber")
    fdoc = App.newDocument("DrawF")
    features.make_box_frame(fdoc, bays=1, braces="Curved")
    chk(fc.recompute(log, fdoc, "F"), "recompute clean")
    st = stock(fdoc)
    out = drawings.make_shop_drawings(fdoc)
    chk(len(out) == len(st), "%d pages" % len(out))
    pv = {p_.Label: (v_, d_) for p_, v_, d_ in out}
    drawings.views_svg(*pv["Shop drawing PostA0"], os.path.join(fc.OUT, "shop_posta0_plain.svg"),
                       "PostA0")
    drawings.views_svg(*pv["Shop drawing TieBraceA0"],
                       os.path.join(fc.OUT, "shop_tiebracea0_plain.svg"), "TieBraceA0")
    worst, wname = 0.0, ""
    for page, views, dims in out:
        t = views["+y face"].Source[0]
        ov = dims["overall"][0].getRawValue()
        if abs(ov - st[t.Label]) > worst:
            worst, wname = abs(ov - st[t.Label]), t.Label
    chk(worst < 0.06, "every overall dimension == the cut list (worst %.4f %s)"
        % (worst, wname))
    dump = {}
    for page, views, dims in out:
        check_layout(chk, page, views, dims, page.Label)
        dump[page.Label] = {lab: dict(scale=views[lab].Scale,
                                      along=[it["feature"] for it in al],
                                      across=[it["feature"] for it in ac],
                                      datum=[it["feature"] - it["value"] if True else 0
                                             for it in al][:1],
                                      crossings=[al[0]["crossings"] if al else 0,
                                                 ac[0]["crossings"] if ac else 0])
                            for lab, (al, ac) in dims.plans.items()}
    crossings = sum(sum(x["crossings"]) for v in dump.values() for x in v.values())
    nviews = sum(len(v) for v in dump.values())
    log("   labels over a feature line by the layout's count, whole frame: %d over %d "
        "views" % (crossings, nviews))
    chk(crossings == 0, "no label over an extension line anywhere in the frame (%d)" % crossings)
    import json
    json.dump(dump, open(os.path.join(fc.OUT, "drawings_layout.json"), "w"), indent=1)
    bad = [v.Label for _p, vs, _d in out for v in vs.values() if "Invalid" in v.State]
    chk(bad == [], "every view valid %s" % bad[:4])
    fdoc.saveAs(os.path.join(fc.OUT, "shop_frame.FCStd"))
    App.closeDocument(fdoc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_DRAWINGS_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
