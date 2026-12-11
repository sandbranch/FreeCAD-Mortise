"""Headless FreeCAD tests for Sobon's New World Dutch barn
(features.make_dutch_barn, dutch_barn.py).

Run: tests/run_freecad_tests.sh dutch_barn   (also part of the default run)
Log: tests/out/fc_dutch_barn_test.txt, success marker MORTISE_DUTCH_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, and per timber the bookkeeping: its final
volume == its plain body (with what its joints add) less the union of the
exact regions its joints remove; every partner solid a joint seats in a
member's void is empty in that member's final shape; every anchorbeam
wedge clear of every timber; every pin in its holes.

Sections
  F  the 47 x 45 ft barn in four bays (the Root barn, HATJ p45): the
     anchorbeam tenon standing AnchorProjection past the post (Fig 14);
     edits of bay, width, nave span, wall height, anchor drop and pitch
     through the sheet
  N  two bays without sills
  E  exports: cut list (total volume == the shapes, 10 wedges), BTLx (a
     part per timber), IFC (an element per timber, 20 posts IfcColumn, 16
     studs, 5 anchorbeams, ifcopenshell.validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_dutch_barn_test.txt")
TOL = 1e-3
IN = 25.4


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, dutch_barn as db, features, frames, shapes, traditions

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
        ms, _js, _ts = db.dutch_barn(kw.get("bays", 4), vals, sills=kw.get("sills", True))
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
        nb = kw.get("bays", 4) + 1
        wedges = [shapes.solid(x) for j in js if j.JointType == "TuskTenon"
                  for x in features.result_of(j).loose if not isinstance(x, core.Cyl)]
        wv = sum(w.common(t.Shape).Volume for w in wedges for t in ts)
        ok &= chk(len(wedges) == 2 * nb and wv < TOL,
                  "%d anchorbeam wedges, clear of every timber (%.6f)" % (len(wedges), wv))
        pegs = [x for j in js for x in features.result_of(j).loose
                if isinstance(x, core.Cyl)]
        big = sum(1 for x in pegs if abs(2 * x.radius - 1.25 * IN) < 1e-6)
        ok &= chk(big == 4 * nb, "%d pins of 1 1/4 in. in the anchorbeams (Fig 14) of %d"
                  % (big, len(pegs)))
        # every pin in an empty hole: no pin overlaps a timber more than its
        # drawbore crescent (pins straight, holes offset 1/8 in.)
        bad = []
        for x in pegs:
            sv = shapes.solid(x)
            over = sum(sv.common(t.Shape).Volume for t in ts
                       if t.Shape.BoundBox.intersect(sv.BoundBox))
            if over > 0.1 * sv.Volume:
                bad.append(round(over, 1))
        ok &= chk(bad == [], "every pin in its holes (overlap only the drawbore) %s"
                  % bad[:4])
        log("   %d timbers, %d joints, %d pins" % (len(ts), len(js), len(pegs)))
        return ok


    # ------------------------------------------------------------ F
    log("\n== F: the 47 x 45 ft barn in four bays")
    doc = App.newDocument("DutchF")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_dutch_barn(doc)
    ms, js, _ = db.dutch_barn()
    chk(len(timbers) == len(ms) and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.AMERICAN.name for j in jobs),
        "every joint records the American tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["Birdsmouth", "CompoundBrace", "MortiseTenon", "TongueFork",
                  "TuskTenon"], "joint types %s" % kinds)
    check_frame("F1 defaults", doc, sheet, timbers)
    v = sheet_values(sheet)
    post = timbers["Post2S"].Shape.BoundBox
    anc = timbers["Anchor2"].Shape.BoundBox
    chk(abs(post.YMin - anc.YMin - v["AnchorProjection"]) < 1e-6,
        "anchorbeam tenon %.4f in. past the post's outside face (Fig 14: 24 in. from "
        "the shoulder)" % ((post.YMin - anc.YMin) / IN))
    pur = timbers["PurlinPlateS"].Shape.BoundBox
    chk(abs(anc.ZMax - (pur.ZMin - v["AnchorDrop"])) < 1e-6
        and abs(anc.ZMax - anc.ZMin - v["AnchorDepth"]) < 1e-6,
        "anchorbeam 24 in. deep, AnchorDrop under the purlin plate")
    rp = features.frame_of(timbers["Rafter3S"].Member)
    chk(abs(rp.x.z / rp.x.y - v["Pitch"] / 12) < 1e-9, "rafters at %.1f in 12" % v["Pitch"])
    for name, val in (("BayLength", 140 * IN), ("Width", 50 * 12 * IN),
                      ("NaveSpan", 28 * 12 * IN), ("WallHeight", 108 * IN),
                      ("AnchorDrop", 84 * IN), ("Pitch", 10.0)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("F %s %s" % (name, val), doc, sheet, timbers)
    try:
        db.dutch_barn(values={"NaveSpan": 42 * 12 * IN})
        refused = ""
    except ValueError as ex:
        refused = str(ex)
    chk("too narrow" in refused, "aisles too narrow for the tenons refused: %s" % refused)
    others = []

    # ------------------------------------------------------------ N
    log("\n== N: two bays, no sills")
    ndoc = App.newDocument("DutchN")
    _g, nsheet, ntimbers, _m = features.make_dutch_barn(ndoc, bays=2, sills=False)
    check_frame("N defaults", ndoc, nsheet, ntimbers, dict(bays=2, sills=False))
    others.append(ndoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports")
    from freecad.mortise import ifc
    edoc = App.newDocument("DutchE")
    _g, _es, etimbers, _m = features.make_dutch_barn(edoc)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    wedges = sum(r.get("Count", 0) for r in table if r["Kind"] == "Wedge")
    pegs = sum(r.get("Count", 0) for r in table if r["Kind"] == "Peg")
    loose = sum(1 for o in edoc.Objects if features.is_type(o, features.Joint)
                for x in features.result_of(o).loose if isinstance(x, core.Cyl))
    chk(wedges == 10 and pegs == loose, "cut list: %d pegs (== the joints' %d), %d wedges"
        % (pegs, loose, wedges))
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_dutch_barn.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "dutch_barn.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    studs = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "STUD"]
    anchors = [e for e in els if e.is_a("IfcBeam") and e.Name.startswith("Anchor")]
    chk(len(els) == len(etimbers) and len(cols) == 20 and len(studs) == 16
        and len(anchors) == 5,
        "an IFC element per timber (%d), 20 posts IfcColumn (%d), 16 studs STUD (%d), "
        "5 anchorbeams IfcBeam (%d)" % (len(els), len(cols), len(studs), len(anchors)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "dutch_barn_f.FCStd")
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
    # reopen or undo differs in the 14th digit (4.5e-6 mm^3 on a rafter)
    worst = max((abs(timbers[n].Shape.Volume - v) / v, n) for n, v in vols.items())
    chk(worst[0] < 1e-12, "every timber volume restored (worst %.2g relative, on %s)" % worst)
    sheet = doc.getObject(frames.SHEET)
    doc.UndoMode = 1
    doc.openTransaction("pitch")
    set_param(sheet, "Pitch", 13.0)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R pitch 13"), "recompute clean")
    chk(abs(timbers["Rafter2S"].Shape.Volume - vols["Rafter2S"]) > 1.0
        and abs(timbers["Post2S"].Shape.Volume - vols["Post2S"]) > 1.0,
        "rafters and posts follow the pitch")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    # relative: OCCT 7.8 (FreeCAD 1.1.4) re-running the booleans after a
    # reopen or undo differs in the 14th digit (4.5e-6 mm^3 on a rafter)
    worst = max((abs(timbers[n].Shape.Volume - v) / v, n) for n, v in vols.items())
    chk(worst[0] < 1e-12, "undo restores every timber (worst %.2g relative, on %s)" % worst)
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Rafter2S"].Shape.Volume - vols["Rafter2S"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_DUTCH_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
