"""Headless FreeCAD tests for the Japanese wagoya frame generator
(features.make_wagoya, wagoya.py; step 4, piece 25).

Run: tests/run_freecad_tests.sh wagoya   (also part of the default run)
Log: tests/out/fc_wagoya_test.txt, success marker MORTISE_WAGOYA_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, and the frame bookkeeping: union of the plain
timbers (with what their joints add) == the timbers + every mortise
clearance + the splice pin holes.

Sections
  W  three bays (the keta, purlins, sills and ridge spliced past a column
     line): every joint records the Japanese tradition; the keta lies on
     the hari ends, KetaSeat into them; the rafters touch the ridge's top
     edges and nothing else of it; edits of roof slope, span, bay length,
     column height, eaves overhang, hari depth and rafter housing; a slope
     whose rafters would hit the hari ends is refused before anything is
     made
  O  one bay, no splices
  E  exports: cut list (total volume == the shapes, the ridge splice's
     square pins), BTLx (a part per timber), IFC (an element per timber,
     columns IfcColumn, koya-zuka IfcMember POST, ifcopenshell.validate
     clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_wagoya_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import features, frames, shapes, traditions, wagoya

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in wagoya.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in wagoya.PARAMS].index(name) + 2
        sheet.set("B%d" % row, repr(float(value)))

    def plain_body(timber):
        m = timber.Member
        sp = ep = None
        adds = []
        for j in features.joints_on(m):
            cut = features.result_of(j).cuts[0 if j.TenonMember == m else 1]
            if cut.end is True:
                ep = cut.end_plane
            elif cut.end is False:
                sp = cut.end_plane
            adds += [shapes.solid(x) for x in cut.adds]
        body = shapes.member_solid(features.frame_of(m), sp, ep)
        return body.fuse(adds) if adds else body

    def pin_holes(js):
        return [shapes.solid(x) for j in js if j.JointType == "OkkakeDaisen"
                for x in features.result_of(j).loose]

    def check_frame(label, doc, sheet, timbers, bays):
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        ms, _js, _ts = wagoya.wagoya_frame(bays, vals)
        want = wagoya.member_frames(ms, vals)
        ok &= chk(sorted(m.name for m in ms) == sorted(timbers),
                  "the layout at these values has the same timbers")
        worst = 0.0
        for m in ms:
            if m.name not in timbers:
                continue
            got = features.frame_of(timbers[m.name].Member)
            w = want[m.name]
            worst = max(worst, (got.start - w.start).length, (got.end - w.end).length,
                        abs(got.width - w.width), abs(got.height - w.height),
                        (got.y - w.y).length * 1000.0)
        ok &= chk(worst < 1e-6, "every Member where the layout puts it (worst %.2e)"
                  % worst)
        ts = list(timbers.values())
        bad = [t.Label for t in ts if not (t.Shape.isValid() and len(t.Shape.Solids) == 1)]
        ok &= chk(bad == [], "every timber a valid single solid %s" % bad)
        clash = []
        for i in range(len(ts)):
            for k in range(i + 1, len(ts)):
                a, b = ts[i].Shape, ts[k].Shape
                bb = a.BoundBox
                bb.enlarge(1.0)
                if not bb.intersect(b.BoundBox):
                    continue
                v = a.common(b).Volume
                if v > TOL:
                    clash.append((ts[i].Label, ts[k].Label, round(v, 3)))
        ok &= chk(clash == [], "no interference between any two timbers %s" % clash)
        warns = [(t.Label, list(t.Warnings)) for t in ts if t.Warnings]
        ok &= chk(warns == [], "no warnings %s" % warns)
        js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
        ok &= chk(all("Invalid" not in j.State for j in js), "all %d joints valid" % len(js))
        plain = [plain_body(t) for t in ts]
        union = plain[0].fuse(plain[1:])
        clear = sum(features.result_of(j).expected.get("clearance", 0.0) for j in js)
        holes = pin_holes(js)
        hole_space = sum(h.Volume for h in holes)
        tot = sum(t.Shape.Volume for t in ts)
        diff = union.Volume - tot - clear - hole_space
        ok &= chk(abs(diff) < 0.05,
                  "union of the plain timbers %.2f == timbers %.2f + clearances %.2f + "
                  "pin holes %.2f (diff %.2e)" % (union.Volume, tot, clear, hole_space,
                                                  diff))
        if holes:
            filled = sum(h.common(t.Shape).Volume for h in holes for t in ts)
            ok &= chk(filled < TOL, "the splice pins' holes are empty (%.6f)" % filled)
        # keta on the hari ends: the keta's lowest point KetaSeat under the
        # hari top; the rafters touch the ridge along its top edges only
        hari_top = max(t.Shape.BoundBox.ZMax for n, t in timbers.items()
                       if n.startswith("Hari"))
        keta_low = min(t.Shape.BoundBox.ZMin for n, t in timbers.items()
                       if n.startswith("Keta"))
        ok &= chk(abs(hari_top - keta_low - vals["KetaSeat"]) < 1e-6,
                  "keta seated %.3f into the hari tops (KetaSeat %.1f)"
                  % (hari_top - keta_low, vals["KetaSeat"]))
        ridges = [t.Shape for n, t in timbers.items() if n.startswith("Ridge")
                  and not n.startswith("RidgeStrut")]
        far = []
        for n, t in timbers.items():
            if n.startswith("Rafter"):
                d = min(t.Shape.distToShape(r)[0] for r in ridges)
                if d > 1e-6:
                    far.append((n, round(d, 4)))
        ok &= chk(far == [], "every rafter rests on the ridge's top edge %s" % far[:4])
        pins = sum(j.LooseParts for j in js)
        log("   %d timbers, %d joints, %d pins" % (len(ts), len(js), pins))
        return ok

    # ------------------------------------------------------------ W
    log("\n== W: three bays, spliced")
    doc = App.newDocument("WagoyaW")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_wagoya(doc, 3)
    ms, js, _ = wagoya.wagoya_frame(3)
    chk(len(timbers) == len(ms) and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.JAPANESE.name for j in jobs),
        "every joint records the Japanese tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["Butt", "Cog", "HalfLap", "KamaTsugi", "MortiseTenon", "OkkakeDaisen",
                  "Trench"], "joint types %s" % kinds)
    chk(all(n in timbers for n in ("KetaA1", "KetaA2", "SillB2", "Ridge2", "PurlinA12")),
        "keta, sills, purlins and ridge in two pieces each")
    check_frame("W1 defaults", doc, sheet, timbers, 3)
    col = doc.getObject("Column1AHead")
    chk(abs(float(col.ActualThickness) - 30.0) < 1e-9
        and abs(float(col.ActualTenonWidth) - 90.0) < 1e-9,
        "column tenon 30 x 90 (Nakahara p199; 3 sun wide, chosen)")
    for name, val in (("RoofSlope", 5.5), ("Span", 4000), ("BayLength", 1850),
                      ("PostHeight", 3100), ("EavesOverhang", 750), ("HariDepth", 300),
                      ("RafterHousing", 15)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("W %s %s" % (name, val), doc, sheet, timbers, 3)
    try:
        wagoya.wagoya_frame(3, {"RoofSlope": 7})
        refused = ""
    except ValueError as e:
        refused = str(e)
    chk("hari ends" in refused, "a slope whose rafters hit the hari ends refused: %s"
        % refused)
    others = []

    # ------------------------------------------------------------ O
    log("\n== O: one bay")
    odoc = App.newDocument("WagoyaO")
    _g, osheet, otimbers, _m = features.make_wagoya(odoc, 1)
    chk(not any(n[-1].isdigit() and n.startswith(("Keta", "Sill")) for n in otimbers),
        "no splices in a one bay frame")
    check_frame("O defaults", odoc, osheet, otimbers, 1)
    others.append(odoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports of a two bay frame")
    from freecad.mortise import ifc
    edoc = App.newDocument("WagoyaE")
    _g, _es, etimbers, _m = features.make_wagoya(edoc, 2)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    pins = sum(r.get("Count", 0) for r in table if r["Kind"] == "Pin")
    lp = sum(o.LooseParts for o in edoc.Objects if features.is_type(o, features.Joint))
    chk(pins == lp and pins == 2, "cut list pins %d == the joints' pins %d (the ridge "
        "splice's two)" % (pins, lp))
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_wagoya.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "wagoya.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    zuka = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "POST"]
    chk(len(els) == len(etimbers) and len(cols) == 6 and len(zuka) == 9,
        "an IFC element per timber (%d), 6 columns IfcColumn (%d), 9 koya-zuka "
        "IfcMember POST (%d)" % (len(els), len(cols), len(zuka)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "wagoya_w.FCStd")
    vols = {n: t.Shape.Volume for n, t in timbers.items()}
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    for d in others:
        App.closeDocument(d.Name)
    doc = App.openDocument(path)
    chk(fc.bad_objects(doc) == [], "clean after open %s" % fc.bad_objects(doc))
    for o in doc.Objects:
        o.touch()
    chk(fc.recompute(log, doc, "R full"), "full recompute clean")
    timbers = {n: doc.getObject(n) for n in vols}
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "every timber volume restored")
    sheet = doc.getObject(frames.SHEET)
    doc.UndoMode = 1
    doc.openTransaction("slope")
    set_param(sheet, "RoofSlope", 5.0)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R slope 5"), "recompute clean")
    chk(abs(timbers["Rafter0A"].Shape.Volume - vols["Rafter0A"]) > 1.0,
        "the rafters follow the slope")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "undo restores every timber")
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Rafter0A"].Shape.Volume - vols["Rafter0A"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_WAGOYA_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
