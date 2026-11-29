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
    for lab in ("+y face", "-y face", "+z face", "-z face"):
        xs = [d.getRawValue() for d in dims[lab + " x"]]
        chk(abs(sum(xs) - L) < 0.06, "%s: chain along the axis %s adds up to %.1f"
            % (lab, [round(x, 1) for x in xs], L))
    tl = features.result_of(doc.getObject("J1")).results["ActualTenonLength"]
    xs = [d.getRawValue() for d in dims["+z face x"]]
    chk(abs(sum(xs[:3]) - tl) < 1e-6 and abs(sum(xs[-3:]) - tl) < 1e-6
        and abs(xs[1] - 19) < 1e-6 and abs(xs[2] - 16) < 1e-6,
        "top face: tenon end to hole, the 19 mm hole (hidden), 16 mm to the shoulder "
        "(Fig AIII.1) add up to the tenon length %.1f at both ends" % tl)
    ys = [d.getRawValue() for d in dims["+y face y"]]
    chk(abs(sum(ys) - 150) < 1e-6, "cross chain on the side face adds up to the depth "
        "150 (%s)" % [round(y, 1) for y in ys])
    yz = [d.getRawValue() for d in dims["+z face y"]]
    chk(abs(sum(yz) - 100) < 1e-6 and any(abs(y - 38) < 1e-6 for y in yz),
        "cross chain on the top face adds up to 100 and shows the 38 mm tenon (%s)"
        % [round(y, 1) for y in yz])
    chk(all("Invalid" not in d.State for ds in dims.values() for d in ds),
        "every dimension valid (%d)" % sum(len(ds) for ds in dims.values()))
    dxf = drawings.export_dxf(page, os.path.join(fc.OUT, "shop_girt.dxf"))
    txt = open(dxf).read()
    n_line, n_circ = len(re.findall(r"\nLINE\n", txt)), len(re.findall(r"\nCIRCLE\n", txt))
    log("   DXF %d bytes, %d LINE, %d CIRCLE" % (len(txt), n_line, n_circ))
    chk(n_line > 20, "DXF page written headless with lines")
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
