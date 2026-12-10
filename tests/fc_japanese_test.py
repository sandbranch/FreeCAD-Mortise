"""Headless FreeCAD tests for the Japanese splices (joints/japanese.py):
kama tsugi and okkake daisen tsugi (Nakahara pp176-178).

Run: tests/run_freecad_tests.sh japanese   (also part of the default run)
Log: tests/out/fc_japanese_test.txt, success marker MORTISE_JAPANESE_OK.

Per step: clean recompute, valid single solids, zero interference between
the two timbers, no warnings, and bookkeeping on the OCCT shapes: both
timbers together == section x end-to-end length - pin holes; each ==
its plain body + what the joint adds - what it cuts; pins fill their holes
exactly once.

Sections
  K  kama tsugi: book sizes (Japanese tradition), the gooseneck measured on
     the final male (its upper half past the shoulder == the tongue), moves,
     a gap, flip, offset, a larger section with the 180 mm gooseneck, a 3D
     diagonal; refused when the head does not fit, recovered
  O  okkake daisen tsugi: book sizes, the female's shape past the centre,
     pins, no pins, slide along the width, flip, a rolled 3D diagonal, sizes;
     refused when the step does not fit
  E  cut list (pin rows), IFC (pins as dowels)
  R  save, reopen, full recompute identical, undo and redo of an edit
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_japanese_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, cutlist, features, shapes, traditions

    chk = log.check
    V = App.Vector
    JP = traditions.JAPANESE.name

    def set_member(t, **kw):
        for k, v in kw.items():
            setattr(t.Member, k, v)

    def body_solid(timber, cut):
        f = features.frame_of(timber.Member)
        planes = (None, cut.end_plane) if cut.end is True else (cut.end_plane, None)
        return shapes.hexa_solid(core.member_body(f, *planes))

    def check(label, doc, j, ta, tb):
        log("\n-- " + label)
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        sa, sb = ta.Shape, tb.Shape
        ok &= chk(sa.isValid() and sb.isValid() and len(sa.Solids) == 1
                  and len(sb.Solids) == 1, "valid single solids (%d, %d)"
                  % (len(sa.Solids), len(sb.Solids)))
        inter = sa.common(sb).Volume
        ok &= chk(inter < TOL, "no interference between the timbers (%.6f)" % inter)
        ok &= chk(list(ta.Warnings) == [] and list(tb.Warnings) == [],
                  "no warnings %s %s" % (list(ta.Warnings), list(tb.Warnings)))
        log("   summary:", j.Summary)
        res = features.result_of(j)
        fa, fb = features.frame_of(ta.Member), features.frame_of(tb.Member)
        c = core.connect(fa, fb)
        far_a = fa.start if c.a_end else fa.end
        far_b = fb.start if c.b_end else fb.end
        span = (far_b - far_a).length
        area = ta.Member.Width.Value * ta.Member.Height.Value
        pins = [shapes.solid(p) for p in res.loose]
        holes = sum(p.Volume for p in pins)
        tot = sa.Volume + sb.Volume
        ok &= chk(abs(tot - (area * span - holes)) < TOL,
                  "both together %.3f == section x end-to-end length - pin holes %.3f"
                  % (tot, area * span - holes))
        fused = sa.fuse(sb).removeSplitter()
        ok &= chk(len(fused.Solids) == 1, "the two pieces form one continuous timber")
        for t, cut in ((ta, res.cuts[0]), (tb, res.cuts[1])):
            body = body_solid(t, cut)
            adds = sum(shapes.solid(s).Volume for s in cut.adds)
            regs = sum(shapes.solid(s).common(body).Volume for s in cut.regions)
            pin_in = sum(p.common(body.fuse([shapes.solid(s) for s in cut.adds])).Volume
                         for p in pins)
            exp = body.Volume + adds - regs - pin_in
            ok &= chk(abs(t.Shape.Volume - exp) < TOL,
                      "%s %.3f == body + adds - cut regions - pin holes %.3f"
                      % (t.Label, t.Shape.Volume, exp))
        if pins:
            filled = sum(p.common(s).Volume for p in pins for s in (sa, sb))
            ok &= chk(filled < TOL, "pins sit in empty holes (%.6f)" % filled)
            each = [p.common(sa.fuse(sb).fuse(pins)).Volume for p in pins]
            ok &= chk(all(abs(v - p.Volume) < TOL for v, p in zip(each, pins)),
                      "each pin wholly inside the timbers")
        return ok, res

    # ------------------------------------------------------------ K
    log("\n== K: kama tsugi (Nakahara p176)")
    kd = App.newDocument("JapanK")
    ka = features.make_timber((0, 0, 0), (2000, 0, 0), 120, 120, label="Male", doc=kd)
    kb = features.make_timber((2000, 0, 0), (4000, 0, 0), 120, 120, label="Female", doc=kd)
    kj = features.make_joint(ka, kb, label="Kama", JointType="KamaTsugi", Tradition=JP)
    ok, res = check("1 book sizes, 120 x 120", kd, kj, ka, kb)
    f = res.detail["frame"]
    big = 5000
    past = shapes.hexa_solid(f.box(0, big, -big, big, 0, big))
    v = ka.Shape.common(past).Volume
    chk(abs(v - res.expected["tongue"]) < TOL,
        "the male's upper half past the shoulder is the gooseneck (%.3f == %.3f)"
        % (v, res.expected["tongue"]))
    under = shapes.hexa_solid(f.box(-big, 0, -big, big, -big, 0))
    v = kb.Shape.common(under).Volume
    chk(abs(v - res.expected["seat"]) < TOL,
        "the female's lower half reaches the 15 mm seat under the male (%.3f == %.3f)"
        % (v, res.expected["seat"]))
    set_member(kb, Start=V(2150, 0, 0), End=V(4000, 0, 0))
    check("2 female moved: 150 gap, splice centred", kd, kj, ka, kb)
    kj.ScarfFlip = True
    kj.ScarfOffset = -60
    check("3 flipped (dropped from below), offset -60", kd, kj, ka, kb)
    for t in (ka, kb):
        set_member(t, Width=150, Height=180)
    kj.ScarfLength = 180
    kj.ScarfFlip = False
    check("4 150 x 180, the 180 mm gooseneck", kd, kj, ka, kb)
    dd = V(1, 0.6, 0.4).normalize()
    set_member(ka, Start=V(0, 0, 0), End=dd * 2000)
    set_member(kb, Start=dd * 4000, End=dd * 2100)
    check("5 3D diagonal, female drawn reversed", kd, kj, ka, kb)
    kj.HeadFlare = 60
    kd.recompute()
    chk("Invalid" in kj.State, "a head wider than the member is refused")
    try:
        features.result_of(kj)
    except ValueError as e:
        log("   message:", e)
        chk("does not fit" in str(e), "message says the head does not fit")
    kj.HeadFlare = 0
    check("6 auto flare again", kd, kj, ka, kb)

    # ------------------------------------------------------------ O
    log("\n== O: okkake daisen tsugi (Nakahara p178)")
    od = App.newDocument("JapanO")
    oa = features.make_timber((0, 0, 0), (2500, 0, 0), 120, 150, label="Keta1", doc=od)
    ob = features.make_timber((2500, 0, 0), (5000, 0, 0), 120, 150, label="Keta2", doc=od)
    oj = features.make_joint(oa, ob, label="Okkake", JointType="OkkakeDaisen", Tradition=JP)
    ok, res = check("1 book sizes, 120 wide 150 deep, two pins", od, oj, oa, ob)
    chk(oj.LooseParts == 2 and len(oj.Shape.Solids) == 2, "two pins on the joint")
    f = res.detail["frame"]
    L = res.expected["length"]
    chk(abs(L - 360) < 1e-9, "length 3 x the width (%.1f)" % L)
    beyond = shapes.hexa_solid(f.box(L / 2, big, -big, big, -big, big))
    v = oa.Shape.common(beyond).Volume
    chk(abs(v - res.expected["tongue"]) < TOL,
        "the first piece reaches past the second's shoulder by its tongue only "
        "(%.3f)" % v)
    oj.Pins = "None"
    check("2 no pins", od, oj, oa, ob)
    oj.Pins = "Two"
    oj.ScarfPlane = "Width"
    check("3 slid in along the width", od, oj, oa, ob)
    oj.ScarfFlip = True
    oj.ScarfOffset = 80
    check("4 flipped, offset 80", od, oj, oa, ob)
    set_member(ob, Start=V(2700, 0, 0))
    check("5 second member moved: 200 gap", od, oj, oa, ob)
    for t in (oa, ob):
        set_member(t, Roll=30)
    dd = V(-1, 2, 0.7).normalize()
    set_member(oa, Start=V(0, 0, 0), End=dd * 2500)
    set_member(ob, Start=dd * 2600, End=dd * 5000)
    check("6 rolled 30, 3D diagonal", od, oj, oa, ob)
    oj.ScarfLength = 450
    oj.SpliceStep = 20
    oj.TipTongue = 20
    oj.PinSize = 18
    oj.HeadTaper = 8
    check("7 length 450, step 20, tongues 20, 18 mm pins, lean 8", od, oj, oa, ob)
    oj.SpliceStep = 200
    od.recompute()
    chk("Invalid" in oj.State, "a step wider than the member is refused")
    oj.SpliceStep = 0
    check("8 auto step again", od, oj, oa, ob)

    # ------------------------------------------------------------ E
    log("\n== E: cut list and IFC")
    rows = features.cut_list(od)
    pins = [r for r in rows if r["Kind"] == "Pin"]
    chk(len(pins) == 1 and pins[0]["Count"] == 2 and pins[0]["Section (mm)"] ==
        "18 x 18 square" and pins[0]["Length (mm)"] == 150,
        "cut list: two 18 mm square pins 150 long, through the width the splice is "
        "seen on (%s)" % pins)
    vol = sum(r["Volume (m3)"] for r in rows if r["Kind"] == "Timber")
    shp = (oa.Shape.Volume + ob.Shape.Volume) / 1e9
    chk(abs(vol - shp) < 1e-6, "cut list volume == the shapes (%.6f, %.6f)" % (vol, shp))
    try:
        from freecad.mortise import ifc
        path = os.path.join(fc.OUT, "japanese_splice.ifc")
        ifc.export(od, path)
        import ifcopenshell
        fi = ifcopenshell.open(path)
        dowels = [e for e in fi.by_type("IfcMechanicalFastener")
                  if e.PredefinedType == "DOWEL"]
        chk(len(dowels) == 2, "IFC: two pins as dowels (%d)" % len(dowels))
        els = fi.by_type("IfcBeam") + fi.by_type("IfcMember") + fi.by_type("IfcColumn")
        chk(len(els) == 2, "IFC: an element per timber (%d)" % len(els))
    except ImportError as e:
        log("   IFC skipped:", e)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    paths = {}
    vols = {}
    for d_ in (kd, od):
        p = os.path.join(fc.OUT, "japanese_%s.FCStd" % d_.Name)
        vols[d_.Name] = {o.Label: o.Shape.Volume for o in d_.Objects
                         if hasattr(o, "Member")}
        d_.saveAs(p)
        paths[d_.Name] = p
    for name in list(paths):
        App.closeDocument(name)
    for name, p in paths.items():
        d_ = App.openDocument(p)
        chk(fc.bad_objects(d_) == [], "%s clean after open" % name)
        for o in d_.Objects:
            o.touch()
        d_.recompute()
        for lab, vol in vols[name].items():
            o = d_.getObjectsByLabel(lab)[0]
            chk(abs(o.Shape.Volume - vol) < 1e-6, "%s %s identical after a full "
                "recompute" % (name, lab))
        if name == "JapanK":
            d_.UndoMode = 1
            j = d_.getObjectsByLabel("Kama")[0]
            male = d_.getObjectsByLabel("Male")[0]
            before = male.Shape.Volume
            d_.openTransaction("kama edit")
            j.ScarfLength = 120
            d_.commitTransaction()
            chk(fc.recompute(log, d_, "R edited"), "recompute clean")
            edited = male.Shape.Volume
            chk(abs(edited - before) > 1, "the 120 mm gooseneck changes the male")
            d_.undo()
            chk(fc.recompute(log, d_, "R undone"), "recompute clean")
            chk(abs(male.Shape.Volume - before) < 1e-6, "undo restores")
            d_.redo()
            chk(fc.recompute(log, d_, "R redone"), "recompute clean")
            chk(abs(male.Shape.Volume - edited) < 1e-6, "redo repeats")
        App.closeDocument(d_.Name)
    del cutlist
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_JAPANESE_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
