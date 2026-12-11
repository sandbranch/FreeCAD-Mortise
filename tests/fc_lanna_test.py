"""Headless FreeCAD tests for the Lanna tang yo house generator
(features.make_lanna, lanna.py; step 4, piece 35).

Run: tests/run_freecad_tests.sh lanna   (also part of the default run)
Log: tests/out/fc_lanna_test.txt, success marker MORTISE_LANNA_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, every timber == its plain body less the union
of its joints' exact regions, every seated partner solid in a void, the
wedges clear of every timber; on the OCCT shapes the main purlin's top
PurlinRise above the beam top, the upper purlin recessed a third into the
tang yo back, and the tang yo feet tenoned into the beam top.

Sections
  H  three bays with the floor: every joint records the Lanna tradition;
     edits of pitch, span, bay length, pillar height, foot inset, collar
     level and stilt height; a foot over the pillar refused
  G  two bays with the granary's ridge post and no floor
  E  exports: cut list (wedges), BTLx (a part per timber), IFC (an element
     per timber, pillars IfcColumn, tang yo IfcMember RAFTER,
     ifcopenshell.validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_lanna_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import features, frames, lanna, shapes, traditions

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in lanna.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in lanna.PARAMS].index(name) + 2
        sheet.set("B%d" % row, repr(float(value)))

    def cuts_on(m):
        return [(j, features.result_of(j).cuts[0 if j.TenonMember == m else 1])
                for j in features.joints_on(m)]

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

    def check_frame(label, doc, sheet, timbers, bays, kw, joists):
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        ms, _js, _ts = lanna.lanna_frame(bays, vals, joists=joists, **kw)
        want = lanna.member_frames(ms, vals)
        ok &= chk(sorted(m.name for m in ms) == sorted(timbers),
                  "the layout at these values has the same timbers")
        worst = 0.0
        for m in ms:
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
        worst = (0.0, "")
        seated = []
        for n, t in timbers.items():
            m = t.Member
            plain = plain_body(m)
            regs = [shapes.solid(r) for _j, c in cuts_on(m) for r in c.regions]
            gone = plain.common(regs[0].fuse(regs[1:]) if len(regs) > 1 else regs[0]) \
                if regs else None
            d = abs(t.Shape.Volume - (plain.Volume - (gone.Volume if gone else 0.0)))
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
        wedges = [shapes.solid(x) for j in js if j.JointType == "TuskTenon"
                  for x in features.result_of(j).loose]
        wv = sum(w.common(t.Shape).Volume for w in wedges for t in ts)
        n_tusk = len([j for j in js if j.JointType == "TuskTenon"])
        ok &= chk(len(wedges) == n_tusk and wv < TOL,
                  "%d wedges, one per keyed tenon, clear of every timber (%.6f)"
                  % (len(wedges), wv))
        # main purlin PurlinRise above the beam top
        beam_top = timbers["Beam0"].Shape.BoundBox.ZMax
        mp_top = timbers["MainPurlinA"].Shape.BoundBox.ZMax
        ok &= chk(abs(mp_top - beam_top - vals["PurlinRise"]) < 1e-6,
                  "main purlin top %.3f above the beam top (PurlinRise %.1f)"
                  % (mp_top - beam_top, vals["PurlinRise"]))
        # upper purlin: a third of the tang yo's depth cut from its back,
        # over the purlin's width (they cross square in the roof plane)
        ty = timbers["TangYo0A"]
        pb = shapes.member_solid(features.frame_of(timbers["UpperPurlinA"].Member),
                                 None, None)
        lost = plain_body(ty.Member).common(pb).Volume - ty.Shape.common(pb).Volume
        cut = vals["TangYoWidth"] * vals["UpperPurlinWidth"] * vals["TangYoDepth"] / 3
        ok &= chk(abs(lost - cut) < 1e-3,
                  "tang yo back recessed a third under the upper purlin (%.1f == %.1f)"
                  % (lost, cut))
        # tang yo feet: tenon below the beam top, inside the beam
        foot = [n for n in timbers if n.startswith("TangYo")]
        low = min(timbers[n].Shape.BoundBox.ZMin for n in foot)
        ok &= chk(abs(beam_top - low - vals["TangYoTenonDepth"]) < 1e-6,
                  "tang yo foot tenons %.3f into the beam (TangYoTenonDepth %.1f)"
                  % (beam_top - low, vals["TangYoTenonDepth"]))
        log("   %d timbers, %d joints, %d wedges" % (len(ts), len(js), len(wedges)))
        return ok

    # ------------------------------------------------------------ H
    log("\n== H: three bays with the floor")
    doc = App.newDocument("LannaH")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_lanna(doc, 3)
    nj = lanna.joist_count()
    ms, js, _ = lanna.lanna_frame(3)
    chk(len(timbers) == len(ms) and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.LANNA.name for j in jobs),
        "every joint records the Lanna tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["BraceTenon", "HalfLap", "MortiseTenon", "Trench", "TuskTenon"],
        "joint types %s" % kinds)
    check_frame("H1 defaults", doc, sheet, timbers, 3, {}, nj)
    for name, val in (("RoofPitch", 58), ("Span", 4600), ("BayLength", 2300),
                      ("PillarHeight", 4900), ("FootInset", 360), ("CollarLevel", 0.35),
                      ("FloorHeight", 2100)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("H %s %s" % (name, val), doc, sheet, timbers, 3, {}, nj)
    try:
        lanna.lanna_frame(3, {"FootInset": 150})
        refused = ""
    except ValueError as e:
        refused = str(e)
    chk("over the pillar" in refused, "a tang yo foot over the pillar refused: %s"
        % refused)

    # ------------------------------------------------------------ G
    log("\n== G: two bays, granary ridge post, no floor")
    gdoc = App.newDocument("LannaG")
    _g, gsheet, gtimbers, _m = features.make_lanna(gdoc, 2, ridge_post=True, floor=False)
    chk(all("RidgePost%d" % i in gtimbers for i in range(3))
        and not any(n.startswith(("Joist", "FloorBeam")) for n in gtimbers),
        "a ridge post in every frame, no floor")
    kw = {"ridge_post": True, "floor": False}
    check_frame("G defaults", gdoc, gsheet, gtimbers, 2, kw, nj)
    post = gtimbers["RidgePost1"].Shape.BoundBox
    beam = gtimbers["Beam1"].Shape.BoundBox
    chk(post.ZMin < beam.ZMin - 1.0, "the ridge post's tenon comes through under the "
        "beam (%.1f below)" % (beam.ZMin - post.ZMin))
    for name, val in (("RoofPitch", 60), ("RidgeSeat", 40)):
        set_param(gsheet, name, val)
        check_frame("G %s %s" % (name, val), gdoc, gsheet, gtimbers, 2, kw, nj)
    App.closeDocument(gdoc.Name)

    # ------------------------------------------------------------ E
    log("\n== E: exports of a two bay house")
    from freecad.mortise import ifc
    edoc = App.newDocument("LannaE")
    _g, _es, etimbers, _m = features.make_lanna(edoc, 2, ridge_post=True)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    wedges = sum(r.get("Count", 0) for r in table if r["Kind"] == "Wedge")
    chk(wedges == 9, "cut list: %d wedges (6 eaves arms, 3 ridge posts)" % wedges)
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_lanna.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "lanna.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    ty = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "RAFTER"]
    chk(len(els) == len(etimbers) and len(cols) == 6 and len(ty) == 6,
        "an IFC element per timber (%d), 6 pillars IfcColumn (%d), 6 tang yo "
        "IfcMember RAFTER (%d)" % (len(els), len(cols), len(ty)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "lanna_h.FCStd")
    vols = {n: t.Shape.Volume for n, t in timbers.items()}
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    chk(fc.bad_objects(doc) == [], "clean after open %s" % fc.bad_objects(doc))
    for o in doc.Objects:
        o.touch()
    chk(fc.recompute(log, doc, "R full"), "full recompute clean")
    timbers = {n: doc.getObject(n) for n in vols}

    def same():
        return all(abs(timbers[n].Shape.Volume - v) <= 1e-12 * max(v, 1.0)
                   for n, v in vols.items())
    chk(same(), "every timber volume restored")
    sheet = doc.getObject(frames.SHEET)
    doc.UndoMode = 1
    doc.openTransaction("pitch")
    set_param(sheet, "RoofPitch", 45)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R pitch 45"), "recompute clean")
    chk(abs(timbers["TangYo0A"].Shape.Volume - vols["TangYo0A"]) > 1.0,
        "the tang yo follow the pitch")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(same(), "undo restores every timber")
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["TangYo0A"].Shape.Volume - vols["TangYo0A"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_LANNA_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
