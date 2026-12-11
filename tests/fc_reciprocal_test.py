"""Headless FreeCAD tests for the reciprocal frame roof after Larsen
(features.make_reciprocal_roof, reciprocal.py).

Run: tests/run_freecad_tests.sh reciprocal   (also part of the default run)
Log: tests/out/fc_reciprocal_test.txt, success marker MORTISE_RECIPROCAL_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, and per timber the bookkeeping: its final
volume == its plain body (with what its joints add) less the union of the
exact regions its joints remove; every partner solid a joint seats in a
member's void is empty in that member's final shape; each beam's notch
touches the beam it rests on (distance 0) without overlapping it; every
peg in its holes.

Sections
  F  five beams, 9 m across with a 4 m opening (Fig 4.3's 600 x 120 beams):
     edits of inner radius, rise, beam depth, outer radius, post height and
     beam width through the sheet; a rise that parts the beams makes the
     notch joints invalid, and going back clears them
  N  six beams without posts
  E  exports: cut list (total volume == the shapes, 5 pegs), BTLx (a part
     per timber), IFC (5 posts IfcColumn, 5 beams RAFTER, validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import math
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_reciprocal_test.txt")
TOL = 1e-3
IN = 25.4


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, reciprocal as db, features, frames, shapes, traditions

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
        ms, _js, _ts = db.reciprocal_roof(kw.get("n", 5), vals, posts=kw.get("posts", True))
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
        n = kw.get("n", 5)
        touch, over = [], []
        for i in range(n):
            up = timbers["Beam%d" % (i + 1)].Shape
            lo = timbers["Beam%d" % ((i + 1) % n + 1)].Shape
            touch.append(up.distToShape(lo)[0])
        ok &= chk(max(touch) < 1e-6, "every beam's notch sits on the next beam "
                  "(worst gap %.2e)" % max(touch))
        notch = [features.result_of(j).results["HousingDepth"] for j in js
                 if j.JointType == "Trench"]
        ok &= chk(len(notch) == n, "%d notches, %.1f mm deep" % (len(notch), notch[0]))
        pegs = [x for j in js for x in features.result_of(j).loose
                if isinstance(x, core.Cyl)]
        bad = []
        for x in pegs:
            sv = shapes.solid(x)
            over = sum(sv.common(t.Shape).Volume for t in ts
                       if t.Shape.BoundBox.intersect(sv.BoundBox))
            if over > 0.1 * sv.Volume:
                bad.append(round(over, 1))
        ok &= chk(len(pegs) == (n if kw.get("posts", True) else 0) and bad == [],
                  "%d pegs, each in its holes (overlap only the drawbore) %s"
                  % (len(pegs), bad[:4]))
        log("   %d timbers, %d joints, %d pegs" % (len(ts), len(js), len(pegs)))
        return ok


    # ------------------------------------------------------------ F
    log("\n== F: five beams, 9 m across, 4 m opening")
    doc = App.newDocument("RecipF")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_reciprocal_roof(doc)
    ms, js, _ = db.reciprocal_roof(5)
    chk(len(timbers) == len(ms) == 10 and len(made) == len(js) == 10,
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.TRADA.name for j in jobs),
        "every joint records the TRADA tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["MortiseTenon", "Trench"], "joint types %s" % kinds)
    check_frame("F1 defaults", doc, sheet, timbers)
    v = sheet_values(sheet)
    g = db.geometry(5, v)
    # equation 4.6 on the shapes: the upper beam's underside meets the lower
    # beam's top where it rests; the centrelines are h2 apart there
    up = features.frame_of(timbers["Beam1"].Member)
    chk(abs(math.degrees(math.atan2(up.x.z, math.hypot(up.x.x, up.x.y))) - g["pitch"])
        < 1e-9, "beams at %.2f deg (equations 4.1-4.7)" % g["pitch"])
    bb = timbers["Post1"].Shape.BoundBox
    chk(abs(bb.ZMin + v["PostHeight"] + v["BeamDepth"] / 2
            / math.cos(math.radians(g["pitch"]))) < 1e-6,
        "post foot PostHeight under the beam's underside")
    for name, val in (("InnerRadius", 1900.0), ("Rise", 1300.0), ("BeamDepth", 650.0),
                      ("OuterRadius", 4800.0), ("PostHeight", 2600.0),
                      ("BeamWidth", 140.0)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("F %s %s" % (name, val), doc, sheet, timbers)
    set_param(sheet, "Rise", 2500.0)
    doc.recompute()
    bad = [j.Name for j in jobs if j.JointType == "Trench" and "Invalid" in j.State]
    chk(len(bad) == 5, "a rise that parts the beams leaves the notches invalid %s" % bad)
    set_param(sheet, "Rise", 1300.0)
    check_frame("F back", doc, sheet, timbers)
    others = []

    # ------------------------------------------------------------ N
    log("\n== N: six beams, no posts")
    ndoc = App.newDocument("RecipN")
    _g, nsheet, ntimbers, _m = features.make_reciprocal_roof(ndoc, n=6, posts=False)
    check_frame("N defaults", ndoc, nsheet, ntimbers, dict(n=6, posts=False))
    others.append(ndoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports")
    from freecad.mortise import ifc
    edoc = App.newDocument("RecipE")
    _g, _es, etimbers, _m = features.make_reciprocal_roof(edoc)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    pegs = sum(r.get("Count", 0) for r in table if r["Kind"] == "Peg")
    chk(pegs == 5, "cut list: %d pegs" % pegs)
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_reciprocal.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "reciprocal.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    raf = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "RAFTER"]
    chk(len(els) == 10 and len(cols) == 5 and len(raf) == 5,
        "an IFC element per timber (%d), 5 posts IfcColumn (%d), 5 beams RAFTER (%d)"
        % (len(els), len(cols), len(raf)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "reciprocal_f.FCStd")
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
    doc.openTransaction("rise")
    set_param(sheet, "Rise", 1200.0)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R rise 1200"), "recompute clean")
    chk(abs(timbers["Beam2"].Shape.Volume - vols["Beam2"]) > 1.0
        and abs(timbers["Post2"].Shape.Volume - vols["Post2"]) < 1e-6,
        "the beams follow the rise, the posts keep their height")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    # relative: OCCT 7.8 (FreeCAD 1.1.4) re-running the booleans after a
    # reopen or undo differs in the 14th digit (4.5e-6 mm^3 on a rafter)
    worst = max((abs(timbers[n].Shape.Volume - v) / v, n) for n, v in vols.items())
    chk(worst[0] < 1e-12, "undo restores every timber (worst %.2g relative, on %s)" % worst)
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Beam2"].Shape.Volume - vols["Beam2"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_RECIPROCAL_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
