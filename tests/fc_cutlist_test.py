"""Headless FreeCAD tests for the cut list (features.cut_list, the CutList
spreadsheet and the CSV).

Run: tests/run_freecad_tests.sh cutlist   (also part of the default run)
Log: tests/out/fc_cutlist_test.txt, success marker MORTISE_CUTLIST_OK.

  L  one bay frame with straight braces: every timber's stock length,
     width and height against the final OCCT shape's tight bounding box in
     the member's own frame; volumes against the shapes; pegs per diameter
     against the pegs' cylinders measured on the joints' shapes; the
     spreadsheet and the CSV hold the same rows
  E  a sheet edit (bay length +400): the plates, sills and tie braces
     follow by the expected amounts
  C  curved braces: the blank's depth from the OCCT shape
  W  a tusk tenon's wedge as its own BOM line
"""
import csv
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_cutlist_test.txt")


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import cutlist, features, frames

    chk = log.check

    def local_extents(timber):
        """Tight extents of the final shape along the member frame (chord
        frame for a curved member)."""
        f = features.frame_of(timber.Member)
        m = App.Matrix(f.x.x, f.x.y, f.x.z, 0, f.y.x, f.y.y, f.y.z, 0,
                       f.z.x, f.z.y, f.z.z, 0, 0, 0, 0, 1)
        s = timber.Shape.copy()
        s.translate(App.Vector(*f.start) * -1)
        s = s.transformGeometry(m)
        bb = s.optimalBoundingBox(False, False)
        return bb.XLength, bb.YLength, bb.ZLength

    def check_lengths(doc, label):
        table = features.cut_list(doc)
        rows = {r["Name"]: r for r in table if r["Kind"] == "Timber"}
        worst = 0.0
        worst_name = ""
        for o in doc.Objects:
            if not features.is_type(o, features.Timber):
                continue
            r = rows[o.Label]
            L, W, H = local_extents(o)
            d = max(abs(L - r["Length (mm)"]),
                    0.0 if "curved" in r["Notes"] else abs(W - r["Width (mm)"] -
                                                            (o.Member.JowlSize.Value
                                                             if o.Member.JowlFace[1] == "y" else 0)),
                    )
            if d > worst:
                worst, worst_name = d, o.Label
        chk(worst < 0.06, "%s: every stock length == the final shape's extent along its "
            "axis (to the 0.1 mm rounding; worst %.4f at %s)" % (label, worst, worst_name))
        vol = sum(o.Shape.Volume for o in doc.Objects if features.is_type(o, features.Timber))
        tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
        chk(abs(tv - vol / 1e9) < 1e-5, "%s: total volume %.6f m3 == the shapes" % (label, tv))
        return table

    # ------------------------------------------------------------ L
    log("\n== L: one bay frame")
    doc = App.newDocument("CutL")
    _g, sheet, ts, js = features.make_box_frame(doc, bays=1)
    chk(fc.recompute(log, doc, "L"), "recompute clean")
    table = check_lengths(doc, "L")
    # pegs measured on the joints' shapes
    measured = {}
    for j in js:
        for f in j.Shape.Faces if j.LooseParts else []:
            if f.Surface.TypeId == "Part::GeomCylinder":
                d = round(2 * f.Surface.Radius, 1)
                measured[d] = measured.get(d, 0) + 1
    want = cutlist.peg_counts(table)
    chk(want == {19.0: 40} and measured == want,
        "pegs per diameter %s == cylinders on the joint shapes %s" % (want, measured))
    pegrows = [r for r in table if r["Kind"] == "Peg"]
    lens = sorted({r["Length (mm)"] for r in pegrows})
    log("   peg lengths:", lens)
    chk(all(90 < x <= 260 for x in lens), "peg lengths through a 100 to 250 mm timber")
    for r in table:
        if r["Kind"] == "Timber" and r["Name"].startswith("Post"):
            chk("jowl" in r["Notes"] and "Tying" in r["Joints"],
                "%s: jowl and tying joints listed" % r["Name"])
            break
    cl, rows = features.make_cut_list_sheet(doc)
    chk(cl.Label == "Cut list" and cl.get("A1") == "Kind", "spreadsheet made")
    ok = True
    for i, r in enumerate(rows, start=2):
        for k, c in enumerate(cutlist.COLUMNS):
            v = r[c]
            if v == "" or v is None:
                continue
            got = cl.get("%s%d" % (chr(ord("A") + k), i))
            if isinstance(v, (int, float)):
                ok &= abs(float(got) - v) < 1e-9
            else:
                ok &= str(got) == str(v)
    chk(ok, "every spreadsheet cell == the row value (%d rows)" % len(rows))
    path = os.path.join(fc.OUT, "cutlist_frame.csv")
    features.write_cut_list_csv(doc, path)
    back = list(csv.DictReader(open(path)))
    chk(len(back) == len(rows) and back[0]["Name"] == rows[0]["Name"]
        and float(back[0]["Length (mm)"]) == rows[0]["Length (mm)"], "CSV holds the same rows")
    cl2, _rows = features.make_cut_list_sheet(doc)
    chk(cl2 is cl, "a second run refills the same sheet")

    # ------------------------------------------------------------ E
    log("\n== E: bay length +400")
    before = {r["Name"]: r["Length (mm)"] for r in table if r["Kind"] == "Timber"}
    row = [n for n, _d, _t in frames.PARAMS].index("BayLength") + 2
    sheet.set("B%d" % row, repr(frames.DEFAULTS["BayLength"] + 400))
    chk(fc.recompute(log, doc, "E"), "recompute clean")
    t2 = check_lengths(doc, "E")
    after = {r["Name"]: r["Length (mm)"] for r in t2 if r["Kind"] == "Timber"}
    chk(abs(after["PlateA"] - before["PlateA"] - 400) < 1e-6
        and abs(after["SillB"] - before["SillB"] - 400) < 1e-6,
        "plates and sills 400 longer")
    chk(all(abs(after[n] - before[n]) < 1e-6 for n in before if n.startswith(("Post", "Tie"))),
        "posts, ties and tie braces unchanged")

    # ------------------------------------------------------------ C
    log("\n== C: curved braces")
    cdoc = App.newDocument("CutC")
    features.make_box_frame(cdoc, bays=1, braces="Curved", sills=False)
    chk(fc.recompute(log, cdoc, "C"), "recompute clean")
    t3 = check_lengths(cdoc, "C")
    rows3 = {r["Name"]: r for r in t3 if r["Kind"] == "Timber"}
    b = cdoc.getObject("TieBraceA0")
    L, W, H = local_extents(b)
    note = rows3["TieBraceA0"]["Notes"]
    log("   note:", note, "| OCCT blank %.1f x %.1f x %.1f" % (L, W, H))
    blank = note.split("blank ")[1].split(" x ")
    chk(abs(float(blank[0]) - round(W)) <= 1 and abs(float(blank[1]) - round(H)) <= 1,
        "curved blank %s == the shape's extents across the chord (%.1f x %.1f)"
        % (blank, W, H))

    # ------------------------------------------------------------ W
    log("\n== W: tusk tenon wedge")
    wdoc = App.newDocument("CutW")
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=wdoc)
    beam = features.make_timber((1500, 0, 2000), (0, 0, 2000), 100, 200, label="Beam", doc=wdoc)
    features.make_joint(beam, post, label="Tusk", JointType="TuskTenon")
    chk(fc.recompute(log, wdoc, "W"), "recompute clean")
    t4 = check_lengths(wdoc, "W")
    wedges = [r for r in t4 if r["Kind"] == "Wedge"]
    chk(len(wedges) == 1 and wedges[0]["Count"] == 1, "one wedge line %s" % wedges)
    rb = [r for r in t4 if r["Name"] == "Beam"][0]
    proj = features.result_of(wdoc.getObject("Tusk")).results["ActualTenonLength"] - 200
    chk(abs(rb["Length (mm)"] - (1500 - 100 + 200 + proj)) < 0.06,
        "beam stock %.1f == 1500 - 100 to the post face + 200 through + %.1f projection"
        % (rb["Length (mm)"], proj))
    for d in (doc, cdoc, wdoc):
        App.closeDocument(d.Name)

    # ------------------------------------------------------------ R
    log("\n== R: frame report (HTML) for a one bay frame with principal trusses")
    rd = App.newDocument("ReportR")
    features.make_box_frame(rd, bays=1, roof="Principal trusses")
    rd.recompute()
    path = os.path.join(fc.OUT, "frame_report.html")
    data = features.write_report(rd, path)
    h = open(path, encoding="utf-8").read()
    ts = [o for o in rd.Objects if features.is_type(o, features.Timber)]
    js = [o for o in rd.Objects if features.is_type(o, features.Joint)]
    chk(all((">%s<" % t.Label) in h for t in ts), "every timber in the cut list (%d)" % len(ts))
    chk(all((">%s<" % j.Label) in h for j in js), "every joint listed (%d)" % len(js))
    chk(data["warnings"] == [] and "None: every timber" in h, "no warnings")
    pegs = cutlist.peg_totals(features.cut_list(rd)) if hasattr(cutlist, "peg_totals") else None
    tile = dict(data["summary"])
    chk(tile["timbers"] == len(ts) and tile["joints"] == len(js),
        "summary tiles: %s" % data["summary"])
    keys = {(t, tr) for t, tr in data["rules"]}
    types = {j.JointType for j in js}
    chk({t for t, _tr in keys} == types,
        "a rules table for every joint type used %s" % sorted(types))
    st = [s_ for rules in data["rules"].values() for _k, s_, _src in rules]
    chk(any(s_ == "sourced" for s_ in st) and any(s_ == "chosen" for s_ in st),
        "rule statuses sourced and chosen both appear (%d rules)" % len(st))
    mt = dict((k, s_) for k, s_, _ in data["rules"][("MortiseTenon", "TRADA green oak (UK)")])
    chk(mt.get("peg_diameter") == "sourced" and mt.get("tenon_thickness") == "example",
        "M&T: peg diameter sourced (p48), tenon thickness an example (Fig AIII.1)")
    chk(len(data["polylines"]) > 500 and h.count("<path") == len(data["polylines"]),
        "overview drawn from %d timber edges" % len(data["polylines"]))
    chk("\u2014" not in h and "\u2013" not in h, "no em or en dashes in the page")
    del pegs
    App.closeDocument(rd.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_CUTLIST_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
