"""Headless FreeCAD tests for the New England cape after Elliott and Wallas
(features.make_cape, cape.py).

Run: tests/run_freecad_tests.sh cape   (also part of the default run)
Log: tests/out/fc_cape_test.txt, success marker MORTISE_CAPE_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, and per timber the bookkeeping: its final
volume == its plain body (with what its joints add) less the union of the
exact regions its joints remove; every partner solid a joint seats in a
member's void is empty in that member's final shape; every peg in its
holes.

Sections
  F  the 26 x 32 ft cape (pp136-143): edits of post height, chimney bay,
     collar height, length and the purlin pocket through the sheet
  N  no ridge pole, roof braces (p55), pitch 10 and 14 and the brace reach
     through the sheet
  E  exports: cut list (total volume == the shapes, the pegs), BTLx (a part
     per timber), IFC (8 posts IfcColumn, validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import math
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_cape_test.txt")
TOL = 1e-3
IN = 25.4


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, cape as db, features, frames, shapes, traditions

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in db.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in db.PARAMS].index(name) + 2
        sheet.set("B%d" % row, repr(float(value)))

    def cuts_on(m):
        out = []
        for j in features.joints_on(m):
            out.append((j, features.result_of(j).cuts[0 if j.TenonMember == m else 1]))
        return out

    def plain_body(m):
        sp = ep = None
        adds = []
        for _j, cut in cuts_on(m):
            if cut.end is True:
                ep = cut.end_plane
            elif cut.end is False:
                sp = cut.end_plane
            adds += [shapes.solid(x) for x in cut.adds]
        body = shapes.member_solid(features.frame_of(m), sp, ep)
        return body.fuse(adds) if adds else body

    def check_frame(label, doc, sheet, timbers, kw=None):
        kw = kw or {}
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        ms, _js, _ts = db.cape_frame(vals, **kw)
        want = db.member_frames(ms, vals)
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
        # per timber: final == plain body - union of the exact regions
        worst = (0.0, "")
        seated = []
        for n, t in timbers.items():
            m = t.Member
            plain = plain_body(m)
            regs = [shapes.solid(r) for _j, c in cuts_on(m) for r in c.regions]
            gone = plain.common(regs[0].fuse(regs[1:]) if len(regs) > 1 else regs[0]) \
                if regs else None
            want_v = plain.Volume - (gone.Volume if gone else 0.0)
            d = abs(t.Shape.Volume - want_v)
            if d > worst[0]:
                worst = (d, n)
            for j, c in cuts_on(m):
                for x in c.intrusions:
                    v = t.Shape.common(shapes.solid(x)).Volume
                    if v > TOL:
                        seated.append((n, j.Name, round(v, 3)))
        ok &= chk(worst[0] < 0.05, "every timber == plain body - its joints' regions "
                  "(worst %.2e on %s)" % worst)
        ok &= chk(seated == [], "every seated partner solid lies in a void %s"
                  % seated[:4])
        pegs = [x for j in js for x in features.result_of(j).loose
                if isinstance(x, core.Cyl)]
        bad = []
        for x in pegs:
            sv = shapes.solid(x)
            over = sum(sv.common(t.Shape).Volume for t in ts
                       if t.Shape.BoundBox.intersect(sv.BoundBox))
            if over > 0.1 * sv.Volume:
                bad.append(round(over, 1))
        ok &= chk(len(pegs) > 0 and bad == [],
                  "%d pegs, each in its holes (overlap only the drawbore) %s"
                  % (len(pegs), bad[:4]))
        log("   %d timbers, %d joints, %d pegs" % (len(ts), len(js), len(pegs)))
        return ok


    # ------------------------------------------------------------ F
    log("\n== F: the 26 x 32 ft cape")
    doc = App.newDocument("CapeF")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_cape(doc)
    ms, js, _ = db.cape_frame()
    chk(len(timbers) == len(ms) == 149 and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.NEW_ENGLAND.name for j in jobs),
        "every joint records the New England tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["Birdsmouth", "BraceTenon", "DropInPocket", "EndHousing", "HalfLap",
                  "HalvedScarf", "HousedDovetail", "MortiseTenon", "TongueFork"],
        "joint types %s" % kinds)
    check_frame("F1 defaults", doc, sheet, timbers)
    v = sheet_values(sheet)
    zt = v["PostHeight"] + v["PlateDepth"]
    bb = timbers["PostF1"].Shape.BoundBox
    chk(abs(bb.ZLength - (v["PostHeight"] + 2 * v["PostTenon"])) < 1e-6
        and bb.ZLength <= 96 * IN, "corner post %.1f in. with both tenons, out of 8 ft "
        "stock (p142)" % (bb.ZLength / IN))
    bb = timbers["Collar2"].Shape.BoundBox
    chk(abs(bb.ZMin - (zt + 84 * IN)) < 1e-6, "collar underside 7 ft over the deck (p143)")
    bb = timbers["SillFront2"].Shape.BoundBox
    chk(abs(bb.XLength - 120 * IN) < 1e-6, "middle sill piece 10 ft with both splice "
        "halves (p141 order): %.3f in." % (bb.XLength / IN))
    bb = timbers["SillWest1"].Shape.BoundBox
    chk(abs(bb.YLength - 160 * IN) < 1e-6, "end sill piece 13 ft 4 in.: %.3f in."
        % (bb.YLength / IN))
    for j in jobs:
        if j.Label in ("Collar2F", "Collar2B"):
            chk(abs(j.LapDovetail.Value - IN) < 1e-9, "%s half dovetail 1 in." % j.Label)
    bb = timbers["SummerWest"].Shape.BoundBox
    chk(abs(bb.XMin) < 1e-6, "the summer's dovetail comes through the end girt (p46)")
    for name, val in (("PostHeight", 90 * IN), ("ChimneyBay", 100 * IN),
                      ("CollarHeight", 78 * IN), ("Length", 390 * IN),
                      ("PurlinPocket", 1.5 * IN)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("F %s %s" % (name, val), doc, sheet, timbers)
    others = []

    # ------------------------------------------------------------ N
    log("\n== N: no ridge pole")
    ndoc = App.newDocument("CapeN")
    _g, nsheet, ntimbers, _m = features.make_cape(ndoc, ridge=False, roof_braces=True)
    kw = dict(ridge=False, roof_braces=True, brace_purlin=db.roof_brace_purlin())
    chk(sum(n.startswith("RoofBrace") for n in ntimbers) == 8, "8 roof braces (p55)")
    check_frame("N defaults", ndoc, nsheet, ntimbers, kw)
    for name, val in (("Pitch", 10.0), ("Pitch", 14.0), ("RoofBraceReach", 30 * IN)):
        set_param(nsheet, name, val)
        check_frame("N %s %s" % (name, val), ndoc, nsheet, ntimbers, kw)
    others.append(ndoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports")
    from freecad.mortise import ifc
    edoc = App.newDocument("CapeE")
    _g, _es, etimbers, _m = features.make_cape(edoc)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    pegs = sum(r.get("Count", 0) for r in table if r["Kind"] == "Peg")
    cyl = sum(1 for o in edoc.Objects if features.is_type(o, features.Joint)
              for x in features.result_of(o).loose if isinstance(x, core.Cyl))
    chk(pegs == cyl and pegs > 0, "cut list: %d pegs == the joints' pegs" % pegs)
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_cape.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "cape.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    joi = [e for e in els if e.is_a("IfcBeam") and e.PredefinedType == "JOIST"]
    chk(len(els) == len(etimbers) and len(cols) == 8 and len(joi) == 54,
        "an IFC element per timber (%d), 8 posts IfcColumn (%d), 54 joists (%d)"
        % (len(els), len(cols), len(joi)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "cape_f.FCStd")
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
    # relative: OCCT 7.8 (FreeCAD 1.1.4) re-running the booleans after a
    # reopen or undo differs in the 14th digit
    worst = max((abs(timbers[n].Shape.Volume - v) / v, n) for n, v in vols.items())
    chk(worst[0] < 1e-12, "every timber volume restored (worst %.2g relative, on %s)" % worst)
    sheet = doc.getObject(frames.SHEET)
    doc.UndoMode = 1
    doc.openTransaction("pitch")
    set_param(sheet, "Pitch", 11.0)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R pitch 11"), "recompute clean")
    chk(abs(timbers["Rafter2F"].Shape.Volume - vols["Rafter2F"]) > 1.0
        and abs(timbers["PostF2"].Shape.Volume - vols["PostF2"]) < 1e-6,
        "the rafters follow the pitch, the posts keep their height")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    worst = max((abs(timbers[n].Shape.Volume - v) / v, n) for n, v in vols.items())
    chk(worst[0] < 1e-12, "undo restores every timber (worst %.2g relative, on %s)" % worst)
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Rafter2F"].Shape.Volume - vols["Rafter2F"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_CAPE_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
