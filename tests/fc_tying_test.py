"""Headless FreeCAD tests for the tie beam to plate laps (TRADA Fig 5.27),
the jowl post (Fig 5.31, p116) and the English tying joint (p116).

Run: tests/run_freecad_tests.sh tying   (also part of the default run)
Log: tests/out/fc_tying_test.txt, success marker MORTISE_TYING_OK.

Sections
  C  cog: tie beam over a wall plate
  V  lapped dovetail and half dovetail
  J  jowl post on its own: volume from parameters, edits, both ends
  E  English tying joint: jowl post, plate, tie, three pairwise joints
  S  bridle scarf (Fig 5.29a)
  N  notched lap (Fig 5.24)
  R  save, reopen, undo, redo
"""
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_tying_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    import Part
    from freecad.mortise import core, features, shapes, traditions

    V = App.Vector
    chk = log.check
    TRADA = traditions.TRADA.name

    def set_member(t, **kw):
        for k, v in kw.items():
            setattr(t.Member, k, v)

    def nominal(t):
        return shapes.member_solid(features.frame_of(t.Member))

    def clean(label, doc, timbers, warnings_ok=False):
        ok = chk(fc.recompute(log, doc, label), "recompute clean (nothing touched/invalid, no cycle)")
        for t in timbers:
            s = t.Shape
            ok &= chk(s.isValid() and len(s.Solids) == 1,
                      "%s valid single solid (%d)" % (t.Label, len(s.Solids)))
        for i in range(len(timbers)):
            for k in range(i + 1, len(timbers)):
                inter = timbers[i].Shape.common(timbers[k].Shape).Volume
                ok &= chk(inter < TOL, "no interference %s / %s (%.6f)"
                          % (timbers[i].Label, timbers[k].Label, inter))
        if not warnings_ok:
            for t in timbers:
                ok &= chk(list(t.Warnings) == [], "%s no warnings %s" % (t.Label, list(t.Warnings)))
        return ok

    # ------------------------------------------------------------ C / V
    def tie_lap(sec, jtype, steps):
        log("\n== %s: %s (TRADA Fig 5.27)" % (sec, jtype))
        doc = App.newDocument("Tying" + sec)
        plate = features.make_timber((0, -1500, 2900), (0, 1500, 2900), 200, 200,
                                     label="Plate", doc=doc)
        tie = features.make_timber((-400, 0, 3075), (5000, 0, 3075), 200, 250,
                                   label="Tie", doc=doc)
        j = features.make_joint(tie, plate, label="TieLap", JointType=jtype)
        chk(j.Tradition == TRADA, "new joint on TRADA")

        def step(label):
            log("\n-- %s %s" % (sec, label))
            ok = clean(label, doc, [tie, plate])
            res = features.result_of(j)
            e = res.expected
            log("   summary:", j.Summary)
            log("   drying:", j.Drying)
            ta, tb = (tie, plate) if e["tie_is_first"] else (plate, tie)
            rt = nominal(ta).Volume - ta.Shape.Volume
            rp = nominal(tb).Volume - tb.Shape.Volume
            ok &= chk(abs(rt - e["removed_tie"]) < TOL,
                      "tie lost %.3f == expected %.3f" % (rt, e["removed_tie"]))
            ok &= chk(abs(rp - e["removed_plate"]) < TOL,
                      "plate lost %.3f == expected %.3f" % (rp, e["removed_plate"]))
            union = nominal(tie).fuse(nominal(plate)).Volume
            tot = tie.Shape.Volume + plate.Shape.Volume
            ok &= chk(abs(tot - union) < TOL,
                      "tie + plate %.3f == union of the plain timbers %.3f: the shared "
                      "zone is filled exactly once" % (tot, union))
            # the tie really sits down: it reaches below the plate top
            f = features.frame_of(plate.Member)
            top = (f.start + f.z * (f.height / 2)).z if abs(f.z.z) > 0.5 else None
            if top is not None:
                ok &= chk(tie.Shape.BoundBox.ZMin < top - 1,
                          "tie reaches %.1f below the plate top" % (top - tie.Shape.BoundBox.ZMin))
            return ok, res

        for item in steps:
            item(doc, tie, plate, j, step)
        return doc, tie, plate, j

    def c_steps():
        def s1(doc, tie, plate, j, step):
            ok, res = step("1 TRADA defaults: cog a third of the plate, housed 50")
            chk(j.Variant == "cogged joint" and abs(res.expected["cog_width"] - 200 / 3) < 1e-9,
                "variant %s, cog %.2f" % (j.Variant, res.expected["cog_width"]))
            # the cog stands to the plate top in the middle of the plate
            band = Part.makeBox(200 / 3 - 2, 100, 49, V(-100 / 3 + 1, -50, 2950.5))
            chk(abs(plate.Shape.common(band).Volume - band.Volume) < TOL,
                "plate material stands in the cog band up to its top")
            side = Part.makeBox(50, 100, 49, V(45, -50, 2950.5))
            chk(plate.Shape.common(side).Volume < TOL and
                abs(tie.Shape.common(side).Volume - side.Volume) < TOL,
                "beside the cog the plate is housed and the tie fills it")

        def s2(doc, tie, plate, j, step):
            set_member(tie, Start=V(-400, 600, 3075), End=V(5000, 600, 3075))
            step("2 tie moved 600 along the plate")

        def s3(doc, tie, plate, j, step):
            j.LapDepth = 30
            ok, res = step("3 plate housed 30, tie seat 20")
            chk("tie seat 20.0" in j.Summary, "summary names the seat")

        def s4(doc, tie, plate, j, step):
            j.LapDepth = 0
            j.CogWidth = 50
            j.CogOffset = 40
            step("4 cog 50 wide, 40 off centre")

        def s5(doc, tie, plate, j, step):
            set_member(tie, Start=V(-400, 0, 3075), End=V(4500, 2000, 3075))
            step("5 tie skewed in plan (about 22 deg)")

        def s6(doc, tie, plate, j, step):
            set_member(tie, Start=V(5000, 0, 3075), End=V(-400, 0, 3075))
            set_member(plate, Width=180, Height=220)
            step("6 tie reversed, plate 180 x 220 (tie sits 60 down)")

        def s7(doc, tie, plate, j, step):
            for t in (tie, plate):
                pl = t.Member
                pl.Start = pl.Start + V(300, -200, 1000)
                pl.End = pl.End + V(300, -200, 1000)
            step("7 both moved together")

        def s8(doc, tie, plate, j, step):
            set_member(tie, Start=tie.Member.Start + V(0, 0, 100),
                       End=tie.Member.End + V(0, 0, 100))
            doc.recompute()
            chk("Invalid" in j.State, "tie lifted clear of the plate: refused")
            try:
                features.result_of(j)
            except ValueError as e:
                log("   message:", e)
                chk("does not sit down" in str(e), "message says it does not sit down")
            set_member(tie, Start=tie.Member.Start - V(0, 0, 100),
                       End=tie.Member.End - V(0, 0, 100))
            step("8 lowered again")
        return [s1, s2, s3, s4, s5, s6, s7, s8]

    cdoc, ctie, cplate, cj = tie_lap("C", "Cog", c_steps())

    def v_steps():
        def s1(doc, tie, plate, j, step):
            ok, res = step("1 TRADA defaults: dovetail 150 wide at the tie end, 1 in 6")
            chk(j.Variant == "lapped dovetail", "variant %s" % j.Variant)
            # wide at the overhanging (outer, -X) side of the plate, narrow inside
            y_at = {}
            for x in (-99.0, 99.0):
                cut = plate.Shape.common(Part.makeBox(0.5, 400, 49, V(x, -200, 2950.5)))
                y_at[x] = cut.Volume / 0.5 / 49
            log("   plate solid across 400 at the housing level: outer %.2f, inner %.2f"
                % (y_at[-99.0], y_at[99.0]))
            # sample boxes centred 1.25 and 199.25 from the wide (outer) face
            chk(abs((400 - y_at[-99.0]) - (150 - 2 * 1.25 / 6)) < 0.01
                and abs((400 - y_at[99.0]) - (150 - 2 * 199.25 / 6)) < 0.01,
                "housing %.2f wide near the outer face, %.2f near the inner face"
                % (400 - y_at[-99.0], 400 - y_at[99.0]))

        def s2(doc, tie, plate, j, step):
            j.DovetailSides = "One"
            step("2 half dovetail (p116)")
            chk(j.Variant == "half lapped dovetail", "variant %s" % j.Variant)

        def s3(doc, tie, plate, j, step):
            j.LapDepth = 35
            j.DovetailWidth = 180
            j.DovetailSlope = 8
            step("3 housed 35, 180 wide, 1 in 8")

        def s4(doc, tie, plate, j, step):
            set_member(tie, Start=V(5000, 0, 3075), End=V(-400, 0, 3075))
            step("4 tie reversed: still wide at the overhang")

        def s5(doc, tie, plate, j, step):
            set_member(tie, Start=V(-400, -300, 3075), End=V(5000, 1500, 3075))
            set_member(plate, Width=160)
            step("5 skewed tie, plate 160 wide")

        def s6(doc, tie, plate, j, step):
            j.DovetailWidth = 20   # half dovetail at 1 in 8 over about 172: closes
            doc.recompute()
            chk("Invalid" in j.State, "a dovetail that closes up is refused")
            j.DovetailWidth = 0
            step("6 auto width again")
        return [s1, s2, s3, s4, s5, s6]

    vdoc, vtie, vplate, vj = tie_lap("V", "LappedDovetail", v_steps())

    # ------------------------------------------------------------ J
    log("\n== J: jowl post (TRADA Fig 5.31, p116)")
    jdoc = App.newDocument("TyingJ")
    jp = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="JowlPost", doc=jdoc,
                              jowl={"Size": 120})

    def jowl(label, size, full, taper, w, h):
        log("\n-- J " + label)
        ok = clean(label, jdoc, [jp])
        exp = w * h * 3000 + size * (full + taper / 2) * (w if jp.Member.JowlFace[1] == "z" else h)
        ok &= chk(abs(jp.Shape.Volume - exp) < TOL,
                  "volume %.3f == section x length + jowl (J x (full + taper/2) x side) %.3f"
                  % (jp.Shape.Volume, exp))
        ok &= chk(len(jp.Shape.Faces) == 8, "plain box + jowl: %d faces" % len(jp.Shape.Faces))
        return ok

    jowl("1 120 jowl on +z (global +X), 300 full, 600 taper", 120, 300, 600, 200, 200)
    bb = jp.Shape.BoundBox
    chk(abs(bb.XMax - 220) < 1e-6 and abs(bb.XMin + 100) < 1e-6, "widened towards +X to 220")
    jp.Member.JowlSize = 150
    jp.Member.JowlLength = 400
    jp.Member.JowlTaper = 800
    jowl("2 150, 400 full, 800 taper", 150, 400, 800, 200, 200)
    jp.Member.JowlFace = "-y"
    jp.Member.Width = 180
    jowl("3 on -y, post 180 wide", 150, 400, 800, 180, 200)
    jp.Member.JowlEnd = "Start"
    jowl("4 at the foot (Start), as the inverted jetty post (Fig 5.32)", 150, 400, 800, 180, 200)
    chk(jp.Shape.BoundBox.ZMin > -1e-6 and jp.Shape.common(
        Part.makeBox(500, 500, 100, V(-250, -400, 0))).Volume > 180 * 200 * 100 + 1,
        "the widened part is at the foot")
    set_member(jp, Start=V(1000, 500, 0), End=V(1000, 500 + 3000 * math.sin(0.3),
                                                 3000 * math.cos(0.3)))
    jowl("5 leaning post", 150, 400, 800, 180, 200)
    jp.Member.JowlTaper = 3000
    jdoc.recompute()
    chk("Invalid" in jp.Member.State or "Invalid" in jp.State, "a jowl longer than the post is refused")
    jp.Member.JowlTaper = 800
    jowl("6 taper back", 150, 400, 800, 180, 200)
    jp.Member.JowlSize = 0
    clean("7 no jowl", jdoc, [jp])
    chk(abs(jp.Shape.Volume - 180 * 200 * 3000) < TOL, "JowlSize 0 is a plain post")

    # ------------------------------------------------------------ E
    log("\n== E: English tying joint (TRADA p116, Fig 5.31)")
    edoc = App.newDocument("TyingE")
    edoc.UndoMode = 1
    post = features.make_timber((0, 0, 0), (0, 0, 2950), 200, 200, label="Post", doc=edoc,
                                jowl={"Size": 120})
    plate = features.make_timber((0, -1500, 2900), (0, 1500, 2900), 200, 200,
                                 label="Plate", doc=edoc)
    tie = features.make_timber((-400, 0, 3075), (5000, 0, 3075), 200, 250,
                               label="Tie", doc=edoc)
    roles = features.tying_roles(tie, post, plate)
    chk([m.Label for m in roles] == ["Post member", "Plate member", "Tie member"],
        "roles found from any order: %s" % [m.Label for m in roles])
    js = features.make_tying_joint(plate, tie, post, doc=edoc)
    jpp, jpt, jtp = js
    trio = [post, plate, tie]

    def tying(label, lap="Cog"):
        log("\n-- E " + label)
        ok = clean(label, edoc, trio)
        for j in js:
            log("   %s: %s" % (j.Label, j.Summary))
        rpp, rpt = features.result_of(jpp), features.result_of(jpt)
        # material bookkeeping over all three: the joints only move material
        # between the timbers, except the two blind mortise clearances and
        # the peg holes (through the tie's width, and through the tenon)
        # the post as drawn runs to wherever the tie tenon's shoulder puts it
        post0 = shapes.member_solid(features.frame_of(post.Member), None,
                                    rpt.cuts[0].end_plane)
        union = post0.fuse(nominal(plate)).fuse(nominal(tie)).Volume
        tot = sum(t.Shape.Volume for t in trio)
        pegs = rpt.expected["pegs"]
        n = len(pegs.get("centres", []))
        tie_w = tie.Member.Width.Value
        holes = n * math.pi * (pegs.get("diameter", 0) / 2) ** 2 * tie_w
        clear = rpp.expected["clearance"] + rpt.expected["clearance"]
        ok &= chk(abs(union - tot - clear - holes) < TOL,
                  "union of the plain timbers %.3f == post + plate + tie %.3f + mortise "
                  "clearances %.3f + peg holes %.3f (diff %.2e)"
                  % (union, tot, clear, holes, union - tot - clear - holes))
        # post head: inside the plate only the teazle tenon; beside it the jowl
        # rises to the tie underside, carrying the tie tenon
        fpl = features.frame_of(plate.Member)
        fpo = features.frame_of(post.Member)
        pbox = shapes.hexa_solid(core.member_body(fpl))
        inside = post.Shape.common(pbox).Volume
        ok &= chk(abs(inside - rpp.expected["tenon"]) < TOL,
                  "post inside the plate == teazle tenon %.3f (%.3f)"
                  % (rpp.expected["tenon"], inside))
        tbox = shapes.hexa_solid(core.member_body(features.frame_of(tie.Member)))
        hole_t = n * math.pi * (pegs.get("diameter", 0) / 2) ** 2 * rpt.detail.thickness
        ok &= chk(abs(post.Shape.common(tbox).Volume - (rpt.expected["tenon"] - hole_t)) < TOL,
                  "post inside the tie == tie tenon %.3f - peg hole across it %.3f"
                  % (rpt.expected["tenon"], hole_t))
        lay = rpt.detail
        tie_bottom = lay.shoulder_plane.point
        ok &= chk(abs(post.Shape.BoundBox.ZMax - (tie_bottom.z + lay.tenon_length)) < 1e-6,
                  "post top is the tie tenon end (%.2f)" % post.Shape.BoundBox.ZMax)
        jw = fpo.jowl
        ok &= chk(jw is not None and lay.tenon_width <= jw.size + 1e-9,
                  "tie tenon %.1f wide within the %.1f jowl" % (lay.tenon_width, jw.size))
        # pegs fill their holes and miss the other timbers
        if n:
            ok &= chk(all(s.common(t.Shape).Volume < TOL for s in jpt.Shape.Solids
                          for t in (plate, tie)), "tie peg sits in the tie's holes, clear "
                      "of the plate")
            lens = sum(s.common(post.Shape).Volume for s in jpt.Shape.Solids)
            ok &= chk(0 < lens < math.pi * (pegs["diameter"] / 2) ** 2 * rpt.detail.thickness / 2,
                      "the straight peg overlaps the tenon only by the drawbore (%.1f mm^3)" % lens)
        return ok

    tying("1 jowl post, plate, tie: cog, one drawbored peg in the tie tenon")
    chk(jpp.Variant.startswith("notched around") and jtp.Variant == "cogged joint"
        and abs(jpt.ActualTenonWidth.Value - 120) < 1e-9 and abs(jpt.ActualThickness.Value - 38) < 1e-9,
        "teazle notched around, cog, tie tenon 38 x 120")
    jtp.JointType = "LappedDovetail"
    jtp.DovetailSides = "One"
    tying("2 half lapped dovetail instead of the cog (p116)")
    jtp.JointType = "Cog"
    tying("3 back to the cog")
    for t in trio:
        m = t.Member
        m.Start, m.End = m.Start + V(2500, 4000, 500), m.End + V(2500, 4000, 500)
    tying("4 the whole assembly moved")
    post.Member.JowlSize = 150
    tying("5 jowl 150: the tie tenon follows")
    chk(abs(jpt.ActualTenonWidth.Value - 150) < 1e-9, "tie tenon now 150 wide")
    for t in (post, tie):
        m = t.Member
        m.Start, m.End = m.Start + V(0, 400, 0), m.End + V(0, 400, 0)
    tying("6 post and tie moved 400 along the plate")
    tie.Member.Start = tie.Member.Start + V(0, 0, 10)
    tie.Member.End = tie.Member.End + V(0, 0, 10)
    tying("7 tie raised 10 (sits 40 down): post extends to the new underside")
    jtp.LapDepth = 25
    tying("8 plate housed 25, tie seat 15")
    plate.Member.Height = 220
    plate.Member.Start = plate.Member.Start + V(0, 0, -10)
    plate.Member.End = plate.Member.End + V(0, 0, -10)
    tying("9 plate 220 deep, bottom 20 lower")
    log("\n-- E negative: tie tenon back on the post axis runs into the plate")
    jpt.TenonFace = "Centred"
    edoc.recompute()
    w = list(post.Warnings)
    log("   post warnings:", w)
    chk(any("notch of %s cuts into the tenon of %s" % (jpp.Label, jpt.Label) in x for x in w),
        "the conflict is reported on the post")
    jpt.TenonFace = "Jowl"
    tying("10 jowl tenon again")

    # ------------------------------------------------------------ S
    log("\n== S: bridle scarf (TRADA Fig 5.29a)")
    sdoc = App.newDocument("TyingS")
    sa = features.make_timber((0, 0, 0), (2000, 0, 0), 150, 200, label="ScarfL", doc=sdoc)
    sb = features.make_timber((2000, 0, 0), (4500, 0, 0), 150, 200, label="ScarfR", doc=sdoc)
    sj = features.make_joint(sa, sb, label="Bridle", JointType="BridleScarf", Pegs=2)

    def bridle(label):
        log("\n-- S " + label)
        ok = clean(label, sdoc, [sa, sb])
        res = features.result_of(sj)
        e = res.expected
        log("   summary:", sj.Summary)
        fa, fb = features.frame_of(sa.Member), features.frame_of(sb.Member)
        c = core.connect(fa, fb)
        far_a = fa.start if c.a_end else fa.end
        far_b = fb.start if c.b_end else fb.end
        span = (far_b - far_a).length
        area = sa.Member.Width.Value * sa.Member.Height.Value
        holes = e["pegs"] * e["peg"]
        tot = sa.Shape.Volume + sb.Shape.Volume
        ok &= chk(abs(tot - (area * span - holes)) < TOL,
                  "both together %.3f == section x end-to-end length - peg holes %.3f"
                  % (tot, area * span - holes))
        fused = sa.Shape.fuse(sb.Shape).removeSplitter()
        ok &= chk(len(fused.Solids) == 1, "the two form one continuous timber")
        if not e["pegs"]:
            for t, cut, k in ((sa, res.cuts[0], 0), (sb, res.cuts[1], 1)):
                f = features.frame_of(t.Member)
                planes = (None, cut.end_plane) if cut.end else (cut.end_plane, None)
                body = shapes.hexa_solid(core.member_body(f, *planes)).Volume
                mine = e["tongue"] if (k == 0) == e["first_has_tongue"] else e["cheeks"]
                ok &= chk(abs(t.Shape.Volume - body - mine) < TOL,
                          "%s == body to its leaning abutment + %s (%.3f)"
                          % (t.Label, "tongue" if mine == e["tongue"] else "cheeks",
                             t.Shape.Volume - body - mine))
        else:
            ok &= chk(all(pg.common(t.Shape).Volume < TOL for pg in sj.Shape.Solids
                          for t in (sa, sb)), "pegs fill their holes")
        return ok

    bridle("1 TRADA auto: 500 long, tongue 50, abutments 1 in 2, two pegs")
    bb = sa.Shape.BoundBox
    chk(abs(bb.XMax - (2000 + 250 + 50)) < 1e-6,
        "the tongue reaches the leaning abutment: top corner at %.1f" % bb.XMax)
    set_member(sb, Start=V(2300, 0, 0), End=V(4500, 0, 0))
    bridle("2 gap 300")
    sj.ScarfFlip = True
    sj.Pegs = 0
    bridle("3 tongue on the second member, no pegs")
    sj.ScarfPlane = "Width"
    bridle("4 splay seen on top")
    sj.SquareAbutments = True
    sj.ScarfLength = 450
    sj.BladeThickness = 60
    bridle("5 square abutments, 450 long, tongue 60")
    sj.SquareAbutments = False
    sj.AbutmentSlope = 3
    sj.ScarfPlane = "Height"
    dd = V(1, 1, 0.5).normalize()
    set_member(sa, Start=V(0, 0, 0), End=dd * 2000)
    set_member(sb, Start=dd * 4500, End=dd * 1900)
    bridle("6 3D diagonal, overlapping, reversed, 1 in 3")
    for t in (sa, sb):
        set_member(t, Width=180, Height=240)
    sj.Pegs = 3
    sj.ScarfOffset = -80
    bridle("7 180 x 240, three pegs, offset -80")
    sj.BladeThickness = 180
    sdoc.recompute()
    chk("Invalid" in sj.State, "a tongue as wide as the member is refused")
    sj.BladeThickness = 0
    bridle("8 auto tongue again")

    # ------------------------------------------------------------ N
    log("\n== N: notched lap (TRADA Fig 5.24)")
    ndoc = App.newDocument("TyingN")
    npost = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="LapPost", doc=ndoc)

    def brace_pts(deg, sunk, t=100, side=1.0, face=-1.0, top=2000.0, run=1200.0):
        yc = face * (100 + t / 2 - sunk)
        return (V(side * run, yc, top + run * math.tan(math.radians(deg))), V(0, yc, top))

    s0, e0 = brace_pts(35, 50)
    nbr = features.make_timber(s0, e0, 100, 150, label="LapBrace", doc=ndoc)
    nj = features.make_joint(nbr, npost, label="Notched", JointType="NotchedLap", Pegs=1)

    def notched(label):
        log("\n-- N " + label)
        ok = clean(label, ndoc, [nbr, npost])
        res = features.result_of(nj)
        e = res.expected
        log("   summary:", nj.Summary)
        r = math.sqrt(e["peg"] / math.pi) if e["peg"] else 0.0
        fpost = features.frame_of(npost.Member)
        fbr = features.frame_of(nbr.Member)
        # post depth along the peg line (square to the face) and brace thickness
        n = res.detail["frame"].e3
        post_d = fpost.width if abs(abs(fpost.y.dot(n)) - 1) < 1e-6 else fpost.height
        br_t = fbr.width if abs(abs(fbr.y.dot(n)) - 1) < 1e-6 else fbr.height
        hole_post = math.pi * r * r * (post_d - e["depth"]) if r else 0.0
        lost = nominal(npost).Volume - npost.Shape.Volume
        ok &= chk(abs(lost - e["housing"] - hole_post) < TOL,
                  "post lost %.3f == housing %.3f + peg hole beyond it %.3f"
                  % (lost, e["housing"], hole_post))
        cut = res.cuts[0]
        body = shapes.member_solid(fbr, *((None, cut.end_plane) if cut.end
                                         else (cut.end_plane, None)))
        chunk = body.common(shapes.solid(res.detail["shoulder_tool"])).Volume
        seat = (e["sunk"] - e["depth"]) * e["area"]
        hole_br = math.pi * r * r * (br_t - (e["sunk"] - e["depth"])) if r else 0.0  # less the part in the seat
        exp = body.Volume - chunk - seat - hole_br
        ok &= chk(abs(nbr.Shape.Volume - exp) < TOL,
                  "brace %.3f == body to its end cut - the band above the shoulder %.3f "
                  "- seat %.3f - peg hole %.3f (diff %.3f)"
                  % (nbr.Shape.Volume, chunk, seat, hole_br, nbr.Shape.Volume - exp))
        # the brace keeps exactly the lap polygon inside the post band
        f = res.detail["frame"]
        poly = e["polygon"]
        lo_n = min((v - f.origin).dot(n) for v in res.cuts[1].regions[0].vertices)
        band = shapes.solid(f.box(-5000, 5000, -res.detail["hb"], res.detail["hb"],
                                  lo_n, lo_n + e["depth"]))
        inside = nbr.Shape.common(band).Volume
        ok &= chk(abs(inside - (e["housing"] - (math.pi * r * r * e["depth"] if r else 0))) < TOL,
                  "brace inside the post band at the lap depth == housing (- peg) %.3f"
                  % inside)
        if r:
            ok &= chk(all(pg.common(t.Shape).Volume < TOL for pg in nj.Shape.Solids
                          for t in (nbr, npost)), "peg fills its holes")
        log("   polygon corners:", len(poly))
        return ok

    notched("1 TRADA auto: brace at 35 deg on the -Y face, sunk 50, one peg")
    us = sorted(pt[0] for pt in features.result_of(nj).expected["polygon"])
    chk(abs(us[-1] - us[-2]) < 1e-9, "the shoulder is square to the post")
    s0, e0 = brace_pts(50, 50)
    set_member(nbr, Start=s0, End=e0)
    notched("2 brace at 50 deg")
    nj.NotchReach = 140
    nj.NotchDepth = 40
    notched("3 reach 140, notch 40")
    nj.NotchReach = 0
    nj.NotchDepth = 0
    s0, e0 = brace_pts(35, 40, face=1.0)
    set_member(nbr, Start=s0, End=e0)
    notched("4 on the +Y face, sunk 40")
    s0, e0 = brace_pts(35, 50, side=-1.0)
    set_member(nbr, Start=s0, End=e0)
    notched("5 brace on the -X side")
    s0, e0 = brace_pts(-30, 50)
    set_member(nbr, Start=s0, End=e0)
    notched("6 falling brace (from above)")
    s0, e0 = brace_pts(35, 60)
    set_member(nbr, Start=s0, End=e0)
    nj.LapDepth = 40
    notched("7 sunk 60, housing 40: seat cut on the brace")
    nj.LapDepth = 0
    set_member(npost, Width=240, Height=220)
    s0, e0 = brace_pts(35, 50)
    s0, e0 = s0 + V(0, -10, 0), e0 + V(0, -10, 0)    # post face now at y = -110
    set_member(nbr, Start=s0, End=e0, Height=170)
    notched("8 post 240 x 220, brace 100 x 170")
    nbr.Member.Start = nbr.Member.Start + V(0, -60, 0)
    nbr.Member.End = nbr.Member.End + V(0, -60, 0)
    ndoc.recompute()
    chk("Invalid" in nj.State, "brace pulled off the face: refused")
    nbr.Member.Start = nbr.Member.Start + V(0, 60, 0)
    nbr.Member.End = nbr.Member.End + V(0, 60, 0)
    notched("9 back on the face")

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "tying_english.FCStd")
    vols = {t.Label: t.Shape.Volume for t in trio}
    edoc.saveAs(path)
    App.closeDocument(edoc.Name)
    edoc = App.openDocument(path)
    edoc.UndoMode = 1
    chk(fc.bad_objects(edoc) == [], "clean after open %s" % fc.bad_objects(edoc))
    for nm, vol in vols.items():
        chk(abs(edoc.getObject(nm).Shape.Volume - vol) < 1e-6, "%s volume restored" % nm)
    chk(edoc.getObject("Post").Member.JowlSize.Value == 150, "jowl saved")
    for o in edoc.Objects:
        o.touch()
    chk(fc.recompute(log, edoc, "R full recompute"), "full recompute clean")
    for nm, vol in vols.items():
        chk(abs(edoc.getObject(nm).Shape.Volume - vol) < 1e-6, "%s rebuilt identically" % nm)
    edoc.openTransaction("tying edit")
    edoc.getObject("Post").Member.JowlSize = 110
    edoc.getObject("TyingTiePlate").JointType = "LappedDovetail"
    edoc.commitTransaction()
    chk(fc.recompute(log, edoc, "R edited"), "recompute clean")
    ed = {nm: edoc.getObject(nm).Shape.Volume for nm in vols}
    edoc.undo()
    chk(fc.recompute(log, edoc, "R undone"), "recompute clean")
    chk(all(abs(edoc.getObject(nm).Shape.Volume - vol) < 1e-6 for nm, vol in vols.items()),
        "undo restores all three")
    edoc.redo()
    chk(fc.recompute(log, edoc, "R redone"), "recompute clean")
    chk(all(abs(edoc.getObject(nm).Shape.Volume - vol) < 1e-6 for nm, vol in ed.items()),
        "redo repeats")
    cpath = os.path.join(fc.OUT, "tying_laps.FCStd")
    cv = {t.Label: t.Shape.Volume for t in (ctie, cplate)}
    cdoc.saveAs(cpath)
    App.closeDocument(cdoc.Name)
    cdoc = App.openDocument(cpath)
    chk(fc.bad_objects(cdoc) == [] and all(
        abs(cdoc.getObject(n).Shape.Volume - v) < 1e-6 for n, v in cv.items()),
        "cog document reopens unchanged")
    spath = os.path.join(fc.OUT, "tying_bridle.FCStd")
    sv = {t.Label: t.Shape.Volume for t in (sa, sb)}
    sdoc.saveAs(spath)
    App.closeDocument(sdoc.Name)
    sdoc = App.openDocument(spath)
    chk(fc.bad_objects(sdoc) == [] and all(
        abs(sdoc.getObject(n).Shape.Volume - v) < 1e-6 for n, v in sv.items())
        and sdoc.getObject("Bridle").JointType == "BridleScarf",
        "bridle scarf document reopens unchanged")
    npath = os.path.join(fc.OUT, "tying_notched.FCStd")
    nv = {t.Label: t.Shape.Volume for t in (nbr, npost)}
    ndoc.saveAs(npath)
    App.closeDocument(ndoc.Name)
    ndoc = App.openDocument(npath)
    chk(fc.bad_objects(ndoc) == [] and all(
        abs(ndoc.getObject(n).Shape.Volume - v) < 1e-6 for n, v in nv.items()),
        "notched lap document reopens unchanged")
    for d in (cdoc, vdoc, jdoc, edoc, sdoc, ndoc):
        App.closeDocument(d.Name)
    del V
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_TYING_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
