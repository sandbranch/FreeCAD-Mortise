"""Headless FreeCAD tests for the Song hall generator
(features.make_chinese_hall, chinese_hall.py; step 4, piece 34).

Run: tests/run_freecad_tests.sh chinese   (also part of the default run)
Log: tests/out/fc_chinese_test.txt, success marker MORTISE_CHINESE_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, the frame bookkeeping (union of the plain
timbers with what their joints add == the timbers + every mortise
clearance), every purlin top on the juzhe profile (Yingzao fashi juan 5)
and every purlin seat PurlinSeat deep.

Sections
  F  two bays, Fig 9.4 #13 inside and #12 at the gables (the Kaishan
     Monastery hall's mix, Fu p265): every joint records the Song
     tradition; the purlins, a bay long, meet over the middle frame's
     beams, columns and posts; edits of the grade (Fen), a palace roof (a
     third, nothing added), rafter step, column height, break fraction and
     bay width
  A  one bay of frameworks 4, 7, 14, 16 and 18 (every depth, two to six
     columns)
  E  exports: cut list (total volume == the shapes), BTLx (a part per
     timber), IFC (an element per timber, columns IfcColumn, short posts
     IfcMember POST, architraves IfcBeam, ifcopenshell.validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_chinese_test.txt")
TOL = 1e-3
SPACING = {"RafterSpacing": 75.0}


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import chinese_hall as ch
    from freecad.mortise import features, frames, shapes, traditions

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in ch.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in ch.PARAMS].index(name) + 2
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

    def check_frame(label, doc, sheet, timbers, bays, fw, end=None, rafters=None):
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        ms, _js, _ts = ch.hall_frame(bays, fw, end, vals, rafters)
        want = ch.member_frames(ms, vals)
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
        tot = sum(t.Shape.Volume for t in ts)
        diff = union.Volume - tot - clear
        ok &= chk(abs(diff) < 1e-9 * max(1.0, tot),
                  "union of the plain timbers %.2f == timbers %.2f + clearances %.2f "
                  "(diff %.2e)" % (union.Volume, tot, clear, diff))
        # the juzhe profile on the shapes: every purlin's top where the
        # Yingzao fashi puts it, every seat PurlinSeat deep
        fen = vals["Fen"]
        n = ch.FRAMEWORKS[fw][0]
        H = ch.heights(n, vals)
        lays = {k: ch.tiers(n, ch.FRAMEWORKS[k][1]) for k in {fw, end or fw}}
        p0 = (vals["ColumnHeight"] + vals[ch.eaves_depth_name(n, lays)]
              + vals["PurlinSize"] - vals["PurlinSeat"]) * fen
        worst = max(abs(t.Shape.BoundBox.ZMax - (p0 + H[int(nm.split("_")[0][6:])]))
                    for nm, t in timbers.items() if nm.startswith("Purlin"))
        ok &= chk(worst < 1e-6, "purlin tops on the juzhe profile (worst %.2e)" % worst)
        seats = []
        for j in js:
            if j.JointType == "Trench" and j.TenonMember.Name.startswith(("Beam", "Column",
                                                                          "Post")):
                seats.append(abs(float(j.HousingDepth) - vals["PurlinSeat"] * fen))
        ok &= chk(seats and max(seats) < 1e-6,
                  "%d purlin seats PurlinSeat deep (worst %.2e)" % (len(seats), max(seats)))
        log("   %d timbers, %d joints" % (len(ts), len(js)))
        return ok

    # ------------------------------------------------------------ F
    log("\n== F: two bays, #13 inside, #12 at the gables")
    doc = App.newDocument("HallF")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_chinese_hall(doc, 2, 13, 12,
                                                             values=SPACING)
    ms, js, _ = ch.hall_frame(2, 13, 12, SPACING)
    chk(len(timbers) == len(ms) and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.SONG.name for j in jobs),
        "every joint records the Song tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["MortiseTenon", "Trench"], "joint types %s" % kinds)
    check_frame("F1 defaults", doc, sheet, timbers, 2, 13, 12)
    corner = [j for j in jobs if j.Name.startswith(("Column1_", "Post1_"))
              and j.JointType == "Trench"]
    chk(len(corner) == 2 and all(j.Summary.startswith("Slot") for j in corner),
        "the ridge post of the middle frame seats two purlin pieces, each in its "
        "half of the slot (%d)" % len(corner))
    fen = ch.DEFAULTS["Fen"]
    chk(abs(features.frame_of(timbers["Column1_6"].Member).length - 250 * fen) < 1e-6,
        "the rear eaves column under the four-rafter beam is 250 fen (Fu Table 7.1)")
    # (the rafter step comes down first: at the third grade, 0.5 cun, 125 fen
    # would be more than 6 chi)
    for name, val in (("RafterStep", 110), ("Fen", 15.25), ("RaiseFraction", 1 / 3),
                      ("RaiseAdd", 0.0), ("ColumnHeight", 280), ("BreakFraction", 0.05),
                      ("BayWidth", 260)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("F %s %s" % (name, val), doc, sheet, timbers, 2, 13, 12,
                    rafters=ch.counts(SPACING))
    try:
        ch.hall_frame(2, 13, 12, {"RafterStep": 140})
        refused = ""
    except ValueError as e:
        refused = str(e)
    chk("6 chi" in refused, "rafters more than 6 chi apart refused: %s" % refused)
    others = []

    # ------------------------------------------------------------ A
    for fw in (4, 7, 14, 16, 18):
        log("\n== A: framework %d, one bay" % fw)
        adoc = App.newDocument("HallA%d" % fw)
        vals = {"RafterSpacing": 150.0}
        _g, asheet, atimbers, _m = features.make_chinese_hall(adoc, 1, fw, fw,
                                                              values=vals)
        cols = sum(n.startswith("Column0_") for n in atimbers)
        chk(cols == len(ch.FRAMEWORKS[fw][1]), "%d columns per frame as Fig 9.4" % cols)
        check_frame("A%d" % fw, adoc, asheet, atimbers, 1, fw, fw)
        App.closeDocument(adoc.Name)

    # ------------------------------------------------------------ E
    log("\n== E: exports of a one bay hall")
    from freecad.mortise import ifc
    edoc = App.newDocument("HallE")
    _g, _es, etimbers, _m = features.make_chinese_hall(edoc, 1, 13, 13,
                                                       values={"RafterSpacing": 150.0})
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_chinese.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "chinese_hall.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    posts = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "POST"]
    arch = [e for e in els if e.is_a("IfcBeam") and e.Name.startswith("Architrave")]
    chk(len(els) == len(etimbers) and len(cols) == 6 and len(posts) == 8 and len(arch) == 3,
        "an IFC element per timber (%d), 6 columns IfcColumn (%d), 8 short posts "
        "IfcMember POST (%d), 3 architraves IfcBeam (%d)"
        % (len(els), len(cols), len(posts), len(arch)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "chinese_hall_f.FCStd")
    vols = {n: t.Shape.Volume for n, t in timbers.items()}

    def same(a, b):
        return abs(a - b) <= 1e-12 * max(1.0, abs(b))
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
    worst = max(abs(timbers[n].Shape.Volume - v) / max(1.0, v) for n, v in vols.items())
    chk(all(same(timbers[n].Shape.Volume, v) for n, v in vols.items()),
        "every timber volume restored (worst %.1e relative)" % worst)
    sheet = doc.getObject(frames.SHEET)
    doc.UndoMode = 1
    doc.openTransaction("raise")
    set_param(sheet, "RaiseFraction", 0.3)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R raise 0.3"), "recompute clean")
    chk(abs(timbers["Rafter0_2_0"].Shape.Volume - vols["Rafter0_2_0"]) > 1.0,
        "the rafters follow the roof")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(all(same(timbers[n].Shape.Volume, v) for n, v in vols.items()),
        "undo restores every timber")
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Rafter0_2_0"].Shape.Volume - vols["Rafter0_2_0"]) > 1.0,
        "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_CHINESE_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
