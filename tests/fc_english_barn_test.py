"""Headless FreeCAD tests for Sobon's English barn
(features.make_english_barn, english_barn.py).

Run: tests/run_freecad_tests.sh english_barn   (also part of the default run)
Log: tests/out/fc_english_barn_test.txt, success marker MORTISE_BARN_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, and per timber the bookkeeping: its final
volume == its plain body (with what its joints add) less the union of the
exact regions its joints remove; every partner solid a joint seats in a
member's void is empty in that member's final shape; every wedge clear of
every timber.

Sections
  F  the 30 x 40 ft barn with purlin plates: the rafters' peak on the
     equilateral triangle from the sills' outside bottom corners (Hand Hewn
     p222), the tie's tenon through the post short by its set back, the
     door header at the tie's height; edits of bay, width, wall height, tie
     drop, brace leg and purlin seat through the sheet
  C  collar roof, and the peak from a 9/12 pitch
  E  exports: cut list (total volume == the shapes, 8 wedges), BTLx (a
     part per timber), IFC (an element per timber, 10 posts IfcColumn,
     8 purlin posts IfcMember POST, ifcopenshell.validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import math
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_english_barn_test.txt")
TOL = 1e-3
IN = 25.4


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, english_barn as eb, features, frames, shapes, traditions

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in eb.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in eb.PARAMS].index(name) + 2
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
        ms, _js, _ts = eb.english_barn(vals, **kw)
        want = eb.member_frames(ms, vals)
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
        wedges = [shapes.solid(x) for j in js if j.JointType == "WedgedHalfDovetail"
                  for x in features.result_of(j).loose if not isinstance(x, core.Cyl)]
        wv = sum(w.common(t.Shape).Volume for w in wedges for t in ts)
        ok &= chk(len(wedges) == 8 and wv < TOL,
                  "%d wedges, clear of every timber (%.6f)" % (len(wedges), wv))
        pegs = [x for j in js for x in features.result_of(j).loose
                if isinstance(x, core.Cyl)]
        big = sum(1 for x in pegs if abs(2 * x.radius - IN) < 1e-6)
        ok &= chk(big == (16 if kw.get("sills", True) else 8),
                  "%d one inch pins (ties and sill tenons) of %d" % (big, len(pegs)))
        log("   %d timbers, %d joints, %d pins" % (len(ts), len(js), len(pegs)))
        return ok

    # ------------------------------------------------------------ F
    log("\n== F: the 30 x 40 ft barn, purlin plates")
    doc = App.newDocument("BarnF")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_english_barn(doc)
    ms, js, _ = eb.english_barn()
    chk(len(timbers) == len(ms) == 112 and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.AMERICAN.name for j in jobs),
        "every joint records the American tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["Birdsmouth", "CompoundBrace", "MortiseTenon", "StepLap",
                  "TongueFork", "WedgedHalfDovetail"], "joint types %s" % kinds)
    check_frame("F1 defaults", doc, sheet, timbers)
    v = sheet_values(sheet)
    peak = max(timbers["Rafter%dS" % k].Shape.BoundBox.ZMax for k in range(2, 14))
    want = v["Width"] * math.sqrt(3) / 2 - v["SillWidth"]
    chk(abs(peak - want) < 1e-6, "rafter tops meet %.4f above the sill top == W sqrt(3) / 2 "
        "- sill (%.4f): the equilateral triangle" % (peak, want))
    sill = timbers["LongSillS"].Shape.BoundBox
    chk(abs(sill.ZMin + v["SillWidth"]) < 1e-6 and abs(sill.YMin) < 1e-6,
        "the triangle's corner is the sill's outside bottom edge")
    post = timbers["Post2S"].Shape.BoundBox
    tie = timbers["Tie2"].Shape.BoundBox
    chk(abs(tie.YMin - (post.YMin + 0.25 * IN)) < 1e-6,
        "tie tenon through the post, 1/4 in. short of its outside face (%.4f in.)"
        % ((tie.YMin - post.YMin) / IN))
    hd = timbers["HeaderS"].Shape.BoundBox
    chk(abs((hd.ZMin + hd.ZMax) - (tie.ZMin + tie.ZMax)) < 1e-6,
        "the door header centred on the tie's height (Fig 10)")
    for name, val in (("Bay1", 180 * IN), ("Width", 28 * 12 * IN),
                      ("PlateHeight", 15 * 12 * IN), ("TieDrop", 18 * IN),
                      ("BraceLeg", 34 * IN), ("PurlinSeat", 1.25 * IN)):
        doc.openTransaction(name)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_frame("F %s %s" % (name, val), doc, sheet, timbers)
    try:
        eb.english_barn({"TieDrop": 2 * IN})
        refused = ""
    except ValueError as ex:
        refused = str(ex)
    chk("wedge" in refused, "a tie with no room for its wedge refused: %s" % refused)
    others = []

    # ------------------------------------------------------------ C
    log("\n== C: collars, and a 9/12 pitch")
    cdoc = App.newDocument("BarnC")
    _g, csheet, ctimbers, _m = features.make_english_barn(cdoc, roof="Collars",
                                                          peak="Pitch")
    check_frame("C defaults", cdoc, csheet, ctimbers, dict(roof="Collars", peak="Pitch"))
    r = timbers and features.frame_of(ctimbers["Rafter3S"].Member)
    chk(abs(r.x.z / r.x.y - 0.75) < 1e-9, "rafters at 9 in 12 (%.6f)" % (r.x.z / r.x.y))
    cdoc.openTransaction("collar")
    set_param(csheet, "CollarDrop", 72 * IN)
    cdoc.commitTransaction()
    check_frame("C CollarDrop 72 in.", cdoc, csheet, ctimbers,
                dict(roof="Collars", peak="Pitch"))
    others.append(cdoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports")
    from freecad.mortise import ifc
    edoc = App.newDocument("BarnE")
    _g, _es, etimbers, _m = features.make_english_barn(edoc)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    wedges = sum(r.get("Count", 0) for r in table if r["Kind"] == "Wedge")
    pegs = sum(r.get("Count", 0) for r in table if r["Kind"] == "Peg")
    loose = sum(1 for o in edoc.Objects if features.is_type(o, features.Joint)
                for x in features.result_of(o).loose if isinstance(x, core.Cyl))
    chk(wedges == 8 and pegs == loose, "cut list: %d pegs (== the joints' %d), %d wedges"
        % (pegs, loose, wedges))
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_english_barn.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "english_barn.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    pps = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "POST"]
    chk(len(els) == len(etimbers) and len(cols) == 10 and len(pps) == 8,
        "an IFC element per timber (%d), 10 posts IfcColumn (%d), 8 purlin posts "
        "IfcMember POST (%d)" % (len(els), len(cols), len(pps)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "english_barn_f.FCStd")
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
    doc.openTransaction("wall")
    set_param(sheet, "PlateHeight", 14 * 12 * IN)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R wall 14 ft"), "recompute clean")
    chk(abs(timbers["Rafter2S"].Shape.Volume - vols["Rafter2S"]) > 1.0,
        "the rafters follow the wall height (the peak stays, the pitch changes)")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "undo restores every timber")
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
        log("MORTISE_BARN_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
