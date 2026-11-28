"""Headless FreeCAD tests for pathway step 4: braces at compound angles and
curved braces.

Run: tests/run_freecad_tests.sh step4   (also part of the default run)
Log: tests/out/fc_step4_test.txt, success marker MORTISE_STEP4_OK.

Sections
  X  CompoundBrace in the plane of the frame rebuilds BraceTenon exactly
  C  compound brace: skewed in plan, rolled, housed, falling, sections,
     post moved and rolled, explicit sizes; per step clean recompute, valid
     single solids, zero interference, volume bookkeeping, the brace
     withdrawn square to the face without touching the post
  W  wind brace in a roof plane into an upright purlin
  K  curved braces: arched axis (Fig 5.19) between post and tie with a
     brace tenon at each end, arched soffit (Fig 5.28), a curved wind brace
     with a compound tenon; Pappus volume, moves, rise and section changes,
     shoulder on the curve refused and recovered
  R  save, reopen, forced full recompute, undo and redo
"""
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_step4_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    import Part
    from freecad.mortise import core, features, shapes

    V = App.Vector
    chk = log.check

    def set_member(t, **kw):
        for k, v in kw.items():
            setattr(t.Member, k, v)

    def fuse(solids):
        s = solids[0]
        if len(solids) > 1:
            s = s.fuse(solids[1:])
        return s

    def plain_body(timber):
        """The timber's body between the end planes its joints set, with no
        joint solids or cuts (curved or straight)."""
        m = timber.Member
        sp = ep = None
        for j in features.joints_on(m):
            cut = features.result_of(j).cuts[0 if j.TenonMember == m else 1]
            if cut.end is True:
                ep = cut.end_plane
            elif cut.end is False:
                sp = cut.end_plane
        return shapes.member_solid(features.frame_of(m), sp, ep)

    def brace_books(j, brace, recv):
        """Volume bookkeeping of one brace joint (BraceTenon or
        CompoundBrace), from the joint's pure solids, against the final
        shapes. Returns (brace inside the receiving box, joint adds - holes)."""
        res = features.result_of(j)
        ct, cm = res.cuts
        adds = [shapes.solid(x) for x in ct.adds]
        add_u = fuse(adds)
        ten_holes = sum(shapes.solid(c).common(add_u).Volume
                        for c in ct.subs if isinstance(c, core.Cyl))
        mains = [shapes.solid(x) for x in cm.regions if not isinstance(x, core.Cyl)]
        main_u = fuse(mains)
        hole_out = 0.0
        for c in cm.regions:
            if isinstance(c, core.Cyl):
                hs = shapes.solid(c)
                hole_out += hs.Volume - hs.common(main_u).Volume
        box = shapes.member_box(features.frame_of(recv.Member))
        void = box.Volume - recv.Shape.Volume
        exp_void = sum(x.Volume for x in mains) + hole_out
        chk(abs(void - exp_void) < TOL,
            "%s: %s void %.3f == housing + mortise + peg holes outside them %.3f"
            % (j.Label, recv.Label, void, exp_void))
        inside = brace.Shape.common(box).Volume
        exp_in = add_u.Volume - ten_holes
        chk(abs(inside - exp_in) < TOL,
            "%s: brace inside %s %.3f == housing + tenon - holes in it %.3f"
            % (j.Label, recv.Label, inside, exp_in))
        clear = res.expected["clearance"]
        chk(abs(void - inside - clear - hole_out - ten_holes) < TOL,
            "%s: void - brace inside == clearance %.3f + holes" % (j.Label, clear))
        chk(all(shapes.solid(pg).common(recv.Shape).Volume < TOL for pg in res.loose),
            "%s: pegs sit in the holes of %s" % (j.Label, recv.Label))
        return inside, exp_in

    def basic(label, doc, ts, warnings_ok=False):
        ok = chk(fc.recompute(log, doc, label), "recompute clean (nothing touched/invalid, no cycle)")
        for t in ts:
            ok &= chk(t.Shape.isValid() and len(t.Shape.Solids) == 1,
                      "%s valid single solid (%d)" % (t.Label, len(t.Shape.Solids)))
        for i in range(len(ts)):
            for k in range(i + 1, len(ts)):
                inter = ts[i].Shape.common(ts[k].Shape).Volume
                ok &= chk(inter < TOL, "no interference %s / %s (%.6f)"
                          % (ts[i].Label, ts[k].Label, inter))
        if not warnings_ok:
            w = [x for t in ts for x in t.Warnings]
            ok &= chk(w == [], "no warnings %s" % w)
        return ok

    def withdraw(j, brace, recv):
        """The brace slides out square to the face without touching the
        post at any point of the way (every section nested)."""
        d = features.result_of(j).detail
        n = V(*d["n"])
        reach = d["L"] + d.get("housing_depth", 0.0) + 20
        worst = 0.0
        for k in (0.2, 1, 3, 10, 30, reach):
            s = brace.Shape.copy()
            s.translate(n * k)
            worst = max(worst, s.common(recv.Shape).Volume)
        chk(worst < TOL, "%s: brace withdrawn square to the face, max overlap %.6f"
            % (j.Label, worst))

    # ------------------------------------------------------------ X
    log("\n== X: CompoundBrace in the frame plane == BraceTenon")
    vols = {}
    for jt in ("BraceTenon", "CompoundBrace"):
        d_ = App.newDocument("X" + jt)
        p_ = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=d_)
        b_ = features.make_timber((800, 0, 1500), (0, 0, 2300), 100, 150, label="Brace", doc=d_)
        features.make_joint(b_, p_, label="J", JointType=jt, Pegs=2)
        chk(fc.recompute(log, d_, "X " + jt), "recompute clean")
        vols[jt] = (p_.Shape.Volume, b_.Shape.Volume)
        App.closeDocument(d_.Name)
    log("\n-- X control: an oblique plain mortise and tenon cannot be withdrawn square")
    d_ = App.newDocument("XControl")
    p_ = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=d_)
    b_ = features.make_timber((800, 0, 1500), (0, 0, 2300), 100, 150, label="Brace", doc=d_)
    j_ = features.make_joint(b_, p_, label="J", JointType="MortiseTenon", Through=False)
    chk(fc.recompute(log, d_, "X control"), "recompute clean")
    nn = V(*features.layout_of(j_).face_normal)
    s_ = b_.Shape.copy()
    s_.translate(nn * 10)
    ov = s_.common(p_.Shape).Volume
    chk(ov > 100, "sheared tenon pulled 10 mm square to the face hits the post (%.1f mm^3)" % ov)
    App.closeDocument(d_.Name)
    chk(abs(vols["BraceTenon"][0] - vols["CompoundBrace"][0]) < 1e-6
        and abs(vols["BraceTenon"][1] - vols["CompoundBrace"][1]) < 1e-6,
        "post and brace volumes identical: %s" % vols)

    # ------------------------------------------------------------ C
    log("\n== C: compound brace")
    cdoc = App.newDocument("Step4C")
    cpost = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=cdoc)
    cbr = features.make_timber((700, 350, 1600), (100, 0, 2300), 100, 150, label="Brace",
                               doc=cdoc)
    cj = features.make_joint(cbr, cpost, label="CBrace", JointType="CompoundBrace", Pegs=2)

    def compound(label, warnings_ok=False):
        log("\n-- C " + label)
        basic(label, cdoc, (cbr, cpost), warnings_ok)
        log("   summary:", cj.Summary)
        res = features.result_of(cj)
        inside, adds = brace_books(cj, cbr, cpost)
        exp = plain_body(cbr).Volume + adds
        chk(abs(cbr.Shape.Volume - exp) < TOL,
            "brace %.3f == body to the face + housing + tenon - holes %.3f"
            % (cbr.Shape.Volume, exp))
        withdraw(cj, cbr, cpost)
        return res

    r = compound("1 skewed 20.8 deg in plan, TRADA defaults, two pegs")
    chk(cj.Variant == "compound", "variant compound (%s)" % cj.Variant)
    cj.ShoulderDepth = 15
    r = compound("2 housed 15")
    chk(abs(r.expected["housing"]) > 1000, "housing volume %.1f" % r.expected["housing"])
    set_member(cbr, Start=V(600, -300, 1700), Roll=25)
    compound("3 skewed the other way and rolled 25 deg")
    set_member(cbr, Start=V(650, 500, 1800), Roll=0)
    compound("4 skewed 35 deg")
    set_member(cbr, Start=V(650, 300, 3000))
    compound("5 falling brace")
    set_member(cbr, Width=120, Height=170)
    set_member(cpost, Width=240, Height=220)
    compound("6 sections changed")
    set_member(cpost, Start=V(-20, 10, 0), End=V(-20, 10, 3000))
    compound("7 post moved (brace follows)", warnings_ok=True)
    set_member(cpost, Start=V(0, 0, 0), End=V(0, 0, 3000), Roll=20)
    set_member(cbr, Start=V(700, 450, 1600), End=V(0, 0, 2300))
    compound("8 post rolled 20 deg, brace aimed at its axis", warnings_ok=True)
    set_member(cpost, Roll=0)
    set_member(cbr, Start=V(700, 350, 1600), End=V(100, 0, 2300), Width=100, Height=150)
    set_member(cpost, Width=200, Height=200)
    cj.TenonDepth = 60
    cj.MortiseClearance = 5
    cj.Pegs = 1
    cj.ThicknessOffset = 8
    cj.ShoulderDepth = 10
    compound("9 explicit depth 60, clearance 5, one peg, offset 8, housed 10")
    cj.TenonDepth = 0
    cj.MortiseClearance = 0
    cj.ThicknessOffset = 0
    cj.ShoulderDepth = 0
    cj.Pegs = 2
    log("\n-- C negative: brace nearly parallel to the post")
    set_member(cbr, Start=V(300, 0, 0))
    cdoc.recompute()
    chk("Invalid" in cj.State, "refused")
    try:
        features.result_of(cj)
    except ValueError as e:
        log("   message:", e)
        chk("obliquely" in str(e), "message says too obliquely")
    set_member(cbr, Start=V(700, 350, 1600))
    log("\n-- C negative: tenon too deep for the angle")
    cj.TenonDepth = features.result_of(cj).expected["l_max"] - 5
    cdoc.recompute()
    chk("Invalid" in cj.State, "refused")
    try:
        features.result_of(cj)
    except ValueError as e:
        log("   message:", e)
        chk("too deep" in str(e), "message says too deep")
    cj.TenonDepth = 0
    compound("10 back to auto")

    # ------------------------------------------------------------ W
    log("\n== W: wind brace in the roof plane into an upright purlin")
    wdoc = App.newDocument("Step4W")
    pitch = math.radians(40)
    up = V(-math.cos(pitch), 0, math.sin(pitch))
    pc = V(3000, 0, 2500) + up * 1500
    wpur = features.make_timber(pc + V(0, -500, 0), pc + V(0, 3500, 0), 125, 250,
                                label="Purlin", doc=wdoc)
    a = 62.5 / math.cos(pitch)
    wend = pc - up * a + V(0, 900, 0)
    wbr = features.make_timber(wend - up * 600 - V(0, 700, 0), wend, 80, 125,
                               label="WindBrace", doc=wdoc)
    wj = features.make_joint(wbr, wpur, label="WindJ", JointType="CompoundBrace", Pegs=1)

    def windb(label):
        log("\n-- W " + label)
        basic(label, wdoc, (wbr, wpur))
        log("   summary:", wj.Summary)
        _i, adds = brace_books(wj, wbr, wpur)
        chk(abs(wbr.Shape.Volume - plain_body(wbr).Volume - adds) < TOL,
            "wind brace == body + tenon - hole")
        withdraw(wj, wbr, wpur)

    windb("1 40 deg pitch")
    chk(wj.Variant == "compound", "compound (%s)" % wj.Variant)
    log("\n-- W negative: a housing at 60 deg off square runs out of the purlin")
    wj.ShoulderDepth = 12
    wdoc.recompute()
    chk("Invalid" in wj.State, "housing refused")
    try:
        features.result_of(wj)
    except ValueError as e:
        log("   message:", e)
        chk("housing breaks out" in str(e), "message says the housing breaks out")
    wj.ShoulderDepth = 0
    wj.TenonDepth = 55
    wj.MortiseClearance = 6
    windb("2 explicit depth 55, clearance 6")
    for o in (wpur, wbr):
        set_member(o, Start=o.Member.Start + V(500, 200, 300), End=o.Member.End + V(500, 200, 300))
    windb("3 roof moved")

    # ------------------------------------------------------------ K
    log("\n== K: curved braces")
    kdoc = App.newDocument("Step4K")
    kpost = features.make_timber((0, 0, 0), (0, 0, 2275), 200, 200, label="Post", doc=kdoc)
    ktie = features.make_timber((-100, 0, 2400), (3000, 0, 2400), 200, 250, label="Tie", doc=kdoc)
    kbr = features.make_timber((900, 0, 2275), (100, 0, 1500), 100, 150, label="ArchBrace",
                               doc=kdoc, curve={"Curve": "Arched axis", "Rise": 80,
                                                "CurveFace": "+z"})
    kj1 = features.make_joint(kbr, kpost, label="ArchPost", JointType="BraceTenon", Pegs=2)
    kj2 = features.make_joint(kbr, ktie, label="ArchTie", JointType="BraceTenon", Pegs=2)
    plain = features.make_timber((0, 2000, 0), (1500, 2000, 900), 100, 150, label="Plain",
                                 doc=kdoc, curve={"Curve": "Arched axis", "Rise": 120,
                                                  "CurveFace": "-z"})

    def arch(label, warnings_ok=False):
        log("\n-- K " + label)
        basic(label, kdoc, (kbr, kpost, ktie), warnings_ok)
        log("   summary:", kj1.Summary, "|", kj2.Summary)
        f = features.frame_of(kbr.Member)
        a_ = core.arc_of(f)
        tot = 0.0
        for j, recv in ((kj1, kpost), (kj2, ktie)):
            _i, adds = brace_books(j, kbr, recv)
            tot += adds
        body = plain_body(kbr)
        exp = body.Volume + tot
        chk(abs(kbr.Shape.Volume - exp) < TOL,
            "arched brace %.3f == curved body + both tenons - holes %.3f"
            % (kbr.Shape.Volume, exp))
        sp = ep = None
        for j in (kj1, kj2):
            c_ = features.result_of(j).cuts[0]
            if c_.end is True:
                ep = c_.end_plane
            else:
                sp = c_.end_plane
        pure = core.CurvedBody(f, sp, ep).volume()
        chk(abs(body.Volume - pure) < TOL,
            "OCCT curved body %.3f == legs + Pappus arc %.3f" % (body.Volume, pure))
        # the brace's mid-length section sits on the arc
        mid = V(*a_.point(a_.phi))
        chk(kbr.Shape.isInside(mid, 1e-6, True), "arc midpoint inside the brace")
        g = V(*a_.g)
        chk(not kbr.Shape.isInside(mid + g * (f.height / 2 + 0.5), 1e-6, True)
            and kbr.Shape.isInside(mid + g * (f.height / 2 - 0.5), 1e-6, True),
            "brace face %.1f from the arc at mid length" % (f.height / 2))
        chk(kbr.Member.AxisLength.Value > f.length, "axis length %.2f > chord %.2f"
            % (kbr.Member.AxisLength.Value, f.length))

    chk(fc.recompute(log, kdoc, "K plain"), "recompute clean")
    pf = features.frame_of(plain.Member)
    pa = core.arc_of(pf)
    chk(abs(plain.Shape.Volume - 100 * 150 * pa.axis_length()) < 1e-6 * plain.Shape.Volume,
        "plain arched member == section x axis length (Pappus) %.3f / %.3f"
        % (plain.Shape.Volume, 100 * 150 * pa.axis_length()))
    chk(any(f_.Surface.TypeId in ("Part::GeomSurfaceOfRevolution", "Part::GeomCylinder",
                                  "Part::GeomToroid", "Part::GeomPlane")
            for f_ in plain.Shape.Faces), "faces built")
    cyl_faces = [f_ for f_ in plain.Shape.Faces if f_.Surface.TypeId != "Part::GeomPlane"]
    chk(len(cyl_faces) >= 2, "curved faces on the arc (%d)" % len(cyl_faces))
    arch("1 arched axis, rise 80, bowing to the corner, brace tenons both ends")
    log("   entry angles along the end tangents: %.2f / %.2f"
        % (kj1.EntryAngle.Value, kj2.EntryAngle.Value))
    set_member(kbr, Rise=140)
    kdoc.recompute()
    chk("Invalid" in kbr.State, "rise 140 with auto straight ends: a shoulder lands on "
        "the curve, refused")
    set_member(kbr, StraightEnds=220)
    arch("2 rise 140, straight ends 220")
    set_member(kbr, CurveFace="-z", Rise=60, StraightEnds=0)
    arch("3 bowing the other way, rise 60")
    set_member(kbr, Width=120, Height=160, CurveFace="+z", Rise=100)
    arch("4 section 120 x 160, rise 100")
    for o in (kpost, ktie, kbr):
        set_member(o, Start=o.Member.Start + V(300, -200, 150), End=o.Member.End + V(300, -200, 150))
    arch("5 whole frame moved")
    rot = App.Rotation(V(0, 0, 1), 35)
    for o in (kpost, ktie, kbr):
        set_member(o, Start=rot.multVec(o.Member.Start), End=rot.multVec(o.Member.End))
    set_member(kpost, Roll=35)      # a vertical member's faces turn by Roll, not by its axis
    arch("6 whole frame turned 35 deg about Z")
    log("\n-- K negative: straight ends too short, a shoulder on the curve")
    set_member(kbr, StraightEnds=10)
    kdoc.recompute()
    chk("Invalid" in kbr.State, "brace refused (%s)" % kbr.State)
    log("   state:", kbr.State)
    set_member(kbr, StraightEnds=0)
    arch("7 auto straight ends again")
    log("\n-- K negative: a joint on the side of a curved brace")
    side = features.make_timber((500, 1000, 1900), (500, -1000, 1900), 80, 80, label="Rail",
                                doc=kdoc)
    sj = features.make_joint(side, kbr, label="SideJ", JointType="HalfLap")
    kdoc.recompute()
    try:
        features.result_of(sj)
        chk(False, "side joint refused")
    except ValueError as e:
        log("   message:", e)
        chk("ends only" in str(e), "message: ends only")
    features.delete_timber(side)
    kdoc.recompute()

    log("\n-- K arched soffit (Fig 5.28)")
    sdoc = App.newDocument("Step4S")
    spost = features.make_timber((0, 0, 0), (0, 0, 2275), 200, 200, label="Post", doc=sdoc)
    stie = features.make_timber((-100, 0, 2400), (3000, 0, 2400), 200, 250, label="Tie", doc=sdoc)
    sbr = features.make_timber((1000, 0, 2275), (100, 0, 1600), 100, 175, label="SoffitBrace",
                               doc=sdoc, curve={"Curve": "Arched soffit", "Rise": 50,
                                                "CurveFace": "-z"})
    sj1 = features.make_joint(sbr, spost, label="SPost", JointType="BraceTenon", Pegs=2)
    sj2 = features.make_joint(sbr, stie, label="STie", JointType="BraceTenon", Pegs=3)

    def soffit(label):
        log("\n-- S " + label)
        basic(label, sdoc, (sbr, spost, stie))
        log("   summary:", sj2.Summary)
        tot = 0.0
        for j, recv in ((sj1, spost), (sj2, stie)):
            tot += brace_books(j, sbr, recv)[1]
        f = features.frame_of(sbr.Member)
        so = core.soffit_of(f)
        exp = plain_body(sbr).Volume + tot
        chk(abs(sbr.Shape.Volume - exp) < TOL, "soffit brace %.3f == body - arc + tenons "
            "- holes %.3f" % (sbr.Shape.Volume, exp))
        # the arc cut is all inside the body here: body = box - segment prism
        sp = ep = None
        for j in (sj1, sj2):
            c_ = features.result_of(j).cuts[0]
            if c_.end is True:
                ep = c_.end_plane
            else:
                sp = c_.end_plane
        box = shapes.hexa_solid(core.member_body(f, sp, ep)).Volume
        chk(abs(plain_body(sbr).Volume - (box - so.removed)) < TOL,
            "body == box %.3f - segment %.3f" % (box, so.removed))
        # depth at mid length: h - rise
        mid = V(*(f.start + f.x * (f.length / 2)))
        frm = App.Matrix(f.x.x, f.y.x, f.z.x, 0, f.x.y, f.y.y, f.z.y, 0,
                         f.x.z, f.y.z, f.z.z, 0, 0, 0, 0, 1)
        sl = Part.makeBox(0.02, f.width + 20, f.height + 20, V(-0.01, -f.width / 2 - 10,
                                                                 -f.height / 2 - 10))
        sl.transformShape(frm)
        sl.translate(mid)
        depth = sbr.Shape.common(sl).Volume / 0.02 / f.width
        chk(abs(depth - (f.height - sbr.Member.Rise.Value)) < 0.05,
            "depth at mid length %.3f == height - rise %.1f"
            % (depth, f.height - sbr.Member.Rise.Value))
        cyl = [f_ for f_ in sbr.Shape.Faces if f_.Surface.TypeId == "Part::GeomCylinder"
               and abs(f_.Surface.Radius - so.radius) < 1e-6]
        chk(len(cyl) == 1, "one cylindrical soffit face, radius %.2f (%d)"
            % (so.radius, len(cyl)))

    soffit("1 rise 50, tenons both ends, three pegs at the tie (Fig 5.28)")
    chk("split" in sj2.Summary, "TRADA p49 note on several pegs in a line")
    set_member(sbr, Rise=80)
    soffit("2 rise 80")
    set_member(sbr, StraightEnds=250)
    soffit("3 straight ends 250")
    set_member(sbr, Start=V(1200, 0, 2275))
    soffit("4 flatter brace")

    log("\n-- K curved wind brace with a compound tenon")
    kw = App.newDocument("Step4KW")
    kwp = features.make_timber(pc + V(0, -500, 0), pc + V(0, 3500, 0), 125, 250,
                               label="Purlin", doc=kw)
    kwb = features.make_timber(wend - up * 700 - V(0, 800, 0), wend, 80, 125,
                               label="CurvedWind", doc=kw,
                               curve={"Curve": "Arched axis", "Rise": 60, "CurveFace": "-y"})
    kwj = features.make_joint(kwb, kwp, label="CWJ", JointType="CompoundBrace", Pegs=1)
    for lab in ("1 curved wind brace", ):
        log("\n-- KW " + lab)
        basic(lab, kw, (kwb, kwp))
        log("   summary:", kwj.Summary)
        _i, adds = brace_books(kwj, kwb, kwp)
        chk(abs(kwb.Shape.Volume - plain_body(kwb).Volume - adds) < TOL,
            "curved wind brace == curved body + tenon - hole")
        withdraw(kwj, kwb, kwp)
        chk(kwj.Variant == "compound", "compound (%s)" % kwj.Variant)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    paths = {}
    vols = {}
    for d_ in (cdoc, wdoc, kdoc, sdoc, kw):
        p_ = os.path.join(fc.OUT, "step4_%s.FCStd" % d_.Name)
        d_.saveAs(p_)
        paths[d_.Name] = p_
        vols[d_.Name] = {o.Name: o.Shape.Volume for o in d_.Objects
                         if features.is_type(o, features.Timber)}
        App.closeDocument(d_.Name)
    for nm, p_ in paths.items():
        d_ = App.openDocument(p_)
        chk(fc.bad_objects(d_) == [], "%s clean after open %s" % (nm, fc.bad_objects(d_)))
        for o in d_.Objects:
            o.touch()
        chk(fc.recompute(log, d_, "R " + nm), "full recompute clean")
        for on, v in vols[nm].items():
            chk(abs(d_.getObject(on).Shape.Volume - v) < 1e-6, "%s %s volume restored"
                % (nm, on))
        if nm == "Step4K":
            d_.UndoMode = 1
            b_ = d_.getObject("ArchBrace")
            v0 = b_.Shape.Volume
            d_.openTransaction("rise")
            b_.Member.Rise = 50
            d_.commitTransaction()
            chk(fc.recompute(log, d_, "R rise edited"), "recompute clean")
            v1 = b_.Shape.Volume
            chk(abs(v1 - v0) > 1, "rise edit changed the brace")
            d_.undo()
            chk(fc.recompute(log, d_, "R undo"), "recompute clean")
            chk(abs(b_.Shape.Volume - v0) < 1e-6, "undo restores")
            d_.redo()
            chk(fc.recompute(log, d_, "R redo"), "recompute clean")
            chk(abs(b_.Shape.Volume - v1) < 1e-6, "redo repeats")
        if nm == "Step4C":
            d_.UndoMode = 1
            j_ = d_.getObject("CBrace")
            b_ = d_.getObject("Brace")
            v0 = b_.Shape.Volume
            d_.openTransaction("housing")
            j_.ShoulderDepth = 20
            d_.commitTransaction()
            chk(fc.recompute(log, d_, "R housed"), "recompute clean")
            v1 = b_.Shape.Volume
            d_.undo()
            chk(fc.recompute(log, d_, "R undo"), "recompute clean")
            chk(abs(b_.Shape.Volume - v0) < 1e-6 and abs(v1 - v0) > 1, "undo restores")
            d_.redo()
            chk(fc.recompute(log, d_, "R redo"), "recompute clean")
            chk(abs(b_.Shape.Volume - v1) < 1e-6, "redo repeats")
        App.closeDocument(d_.Name)
    del V
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_STEP4_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
