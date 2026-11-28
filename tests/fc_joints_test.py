"""Headless FreeCAD tests for the step 2 joint library.

Run: tests/run_freecad_tests.sh joints   (also part of the default run)
Log: tests/out/fc_joints_test.txt, success marker MORTISE_JOINTS_OK.

Per joint type: a scenario of moves, rotations and section changes with,
at every step, a clean recompute (no touched/invalid object, no cycle),
valid single solids, zero interference between the final timbers, and the
type's own volume bookkeeping (what one member gives up the other fills,
or the analytic volume of holes and additions). Then type switching,
save/close/reopen and undo/redo on a document holding every type.

Sections
  P  mortise and tenon with drawbored pegs
  K  tusk tenon (wedged through tenon)
  X  cross lap, L end lap, T tee lap
  S  splayed scarf
  W  switching the type of one joint, offered types per connection
  R  save, close, reopen, edit; undo/redo of edits and of a type switch
"""
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_joints_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    fc.pin_legacy()
    import FreeCAD as App
    import Part
    from freecad.mortise import core, features, joints, shapes

    V = App.Vector
    chk = log.check

    def set_member(t, **kw):
        for k, v in kw.items():
            setattr(t.Member, k, v)

    def body_solid(timber, cut):
        f = features.frame_of(timber.Member)
        planes = (None, None)
        if cut.end is True:
            planes = (None, cut.end_plane)
        elif cut.end is False:
            planes = (cut.end_plane, None)
        return shapes.hexa_solid(core.member_body(f, *planes))

    def basic(label, doc, joint, ta, tb):
        ok = chk(fc.recompute(log, doc, label), "recompute clean (nothing touched/invalid, no cycle)")
        sa, sb = ta.Shape, tb.Shape
        ok &= chk(sa.isValid() and sb.isValid() and len(sa.Solids) == 1 and len(sb.Solids) == 1,
                  "valid single solids (%d, %d)" % (len(sa.Solids), len(sb.Solids)))
        inter = sa.common(sb).Volume
        ok &= chk(inter < TOL, "no interference between the timbers (%.6f)" % inter)
        ok &= chk(list(ta.Warnings) == [] and list(tb.Warnings) == [],
                  "no warnings %s %s" % (list(ta.Warnings), list(tb.Warnings)))
        log("   summary:", joint.Summary)
        return ok, features.result_of(joint)

    # ------------------------------------------------------------ P
    log("\n== P: mortise and tenon with drawbored pegs")
    doc = App.newDocument("JointsP")
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=doc)
    beam = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam", doc=doc)
    j = features.make_joint(beam, post, label="Pegged", Pegs=1, Thickness=50, PegDiameter=25)

    def pegged(label, square=True):
        log("\n-- P " + label)
        ok, res = basic(label, doc, j, beam, post)
        lay = res.detail
        info = res.expected["pegs"]
        r = info["diameter"] / 2
        tenon_cyls = [f for f in beam.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
        post_cyls = [f for f in post.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
        chk(len(tenon_cyls) >= 1 and len(post_cyls) >= 2,
            "round holes in the tenon (%d faces) and the post (%d faces)"
            % (len(tenon_cyls), len(post_cyls)))
        if tenon_cyls and post_cyls:
            ct, cp = tenon_cyls[0].Surface, post_cyls[0].Surface
            d = ct.Center - cp.Center
            along = d.dot(V(*lay.tenon_dir))
            chk(abs(ct.Radius - r) < 1e-6 and abs(cp.Radius - r) < 1e-6,
                "hole radius %.3f / %.3f == peg diameter / 2" % (ct.Radius, cp.Radius))
            chk(abs(along + info["offset"]) < 1e-6,
                "tenon hole %.4f mm from the post holes, towards the shoulder "
                "(drawbore %.4f)" % (-along, info["offset"]))
            chk(abs(abs(ct.Axis.dot(V(*features.frame_of(beam.Member).y))) - 1) < 1e-9,
                "holes square to the tenon cheeks")
        peg = j.Shape
        chk(peg.common(post.Shape).Volume < TOL, "peg sits in the post holes (no overlap with the post)")
        lens = peg.common(beam.Shape).Volume
        chk(lens > 0 if info["offset"] > 0 else lens < TOL,
            "peg overlaps the tenon by the drawbore (%.1f mm^3): the bend of a real peg" % lens)
        if square:
            base = shapes.member_box(features.frame_of(post.Member))
            wpost = abs(core.line_box_span(features.frame_of(post.Member),
                                           info["centres"][0], features.frame_of(beam.Member).y)[1]
                        - core.line_box_span(features.frame_of(post.Member),
                                             info["centres"][0], features.frame_of(beam.Member).y)[0])
            n_pegs = len(info["centres"])
            hole_post = n_pegs * math.pi * r * r * (wpost - lay.thickness)
            void = base.Volume - post.Shape.Volume
            chk(abs(void - lay.expected_void - hole_post) < TOL,
                "post void %.3f == mortise %.3f + peg holes outside the mortise %.3f"
                % (void, lay.expected_void, hole_post))
            tb = body_solid(beam, res.cuts[0])
            exp = tb.Volume + lay.expected_tenon_volume - n_pegs * math.pi * r * r * lay.thickness
            chk(abs(beam.Shape.Volume - exp) < TOL,
                "beam volume %.3f == body + tenon - hole across the tenon %.3f"
                % (beam.Shape.Volume, exp))
        return ok

    pegged("1 one drawbored peg")
    j.Pegs = 2
    j.TenonWidth = 170
    j.PegDiameter = 22
    pegged("2 two pegs, 170 wide tenon, 22 mm pegs")
    set_member(post, Start=V(-150, 40, 0), End=V(-150, 40, 3000))
    pegged("3 post moved along and across the beam")
    set_member(post, Width=240, Height=260)
    set_member(beam, Width=160, Height=220)
    pegged("4 sections changed")
    set_member(post, Start=V(0, 0, 0), End=V(0, 0, 3000))
    set_member(beam, Start=V(0, 2000, 2500), End=V(0, 0, 2500))
    pegged("5 beam rotated 90 deg into another face")
    d30 = V(math.cos(math.radians(30)), math.sin(math.radians(30)), 0)
    set_member(beam, Start=d30 * 2000 + V(0, 0, 2000), End=V(0, 0, 2000))
    doc.recompute()
    log("\n-- P negative: oblique entry, auto peg distance")
    chk("Invalid" in j.State, "a peg square to the cheeks would leave the post "
        "through the face under the beam: refused")
    try:
        features.result_of(j)
    except ValueError as e:
        log("   message:", e)
        chk("entry face" in str(e), "message names the entry face")
    j.PegDistance = 120
    pegged("6 beam enters 30 deg oblique, pegs 120 from the face", square=False)
    j.PlainPinned = True
    pegged("7 plain pinned (no drawbore)", square=False)
    log("\n-- P negative: peg too close to the shoulder")
    j.PlainPinned = False
    j.PegDistance = 10
    doc.recompute()
    chk("Invalid" in j.State, "joint invalid with a clear message")
    try:
        features.result_of(j)
    except ValueError as e:
        log("   message:", e)
        chk("shoulder" in str(e), "message names the shoulder")
    j.PegDistance = 120
    pegged("8 distance 120 again", square=False)

    # ------------------------------------------------------------ K
    log("\n== K: tusk tenon")
    kdoc = App.newDocument("JointsK")
    kpost = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=kdoc)
    kbeam = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam", doc=kdoc)
    kj = features.make_joint(kbeam, kpost, label="Tusk", JointType="TuskTenon")

    def tusk(label, square=True):
        log("\n-- K " + label)
        ok, res = basic(label, kdoc, kj, kbeam, kpost)
        lay = res.detail
        wedge = kj.Shape
        chk(len(wedge.Solids) == 1, "the wedge is the joint's shape")
        for t in (kbeam, kpost):
            v = wedge.common(t.Shape).Volume
            chk(v < TOL, "wedge does not overlap %s (%.6f)" % (t.Label, v))
        chk(kbeam.Shape.common(shapes.member_box(features.frame_of(kpost.Member))).Volume
            < kbeam.Shape.Volume, "tenon timber reaches past the post")
        base = shapes.member_box(features.frame_of(kpost.Member))
        void = base.Volume - kpost.Shape.Volume
        inside = kbeam.Shape.common(base).Volume
        # the wedge hole starts WedgeDraw inside the far face, so that sliver
        # of the post's mortise is left empty on purpose
        hole = shapes.solid(res.cuts[0].subs[0])
        sliver = hole.common(shapes.solid(res.cuts[0].adds[0])).common(base).Volume
        chk(abs(void - inside - sliver) < TOL,
            "post void %.3f == tenon timber inside the post %.3f + wedge hole "
            "sliver inside the far face %.3f" % (void, inside, sliver))
        if square:
            chk(abs(void - res.expected["void"]) < TOL,
                "void == T x W x depth (+ housing) %.3f" % res.expected["void"])
            body = body_solid(kbeam, res.cuts[0]).Volume
            exp = body + res.expected["void"] - (lay.expected_void - lay.expected_tenon_volume) \
                + res.expected["projection"] - res.expected["hole_in_tenon"]
            chk(abs(kbeam.Shape.Volume - exp) < TOL,
                "beam %.3f == body + tenon in post + projection - wedge hole %.3f"
                % (kbeam.Shape.Volume, exp))
        # the wedge bears on the far face: its inner face lies in that plane
        fn = V(*lay.face_normal)
        far_pt = V(*lay.shoulder_plane.point) - fn * (lay.available_length * lay.cos_entry)
        dmin = min((v.Point - far_pt).dot(-fn) for v in wedge.Vertexes)
        chk(abs(dmin) < 1e-6, "wedge's inner face on the post's far face (%.2e)" % dmin)
        return ok

    tusk("1 defaults")
    set_member(kpost, Start=V(-200, 30, 0), End=V(-200, 30, 3000), Width=240)
    tusk("2 post moved and widened")
    kj.WedgeThrough = "Width"
    tusk("3 wedge through the tenon width")
    kj.ShoulderDepth = 15
    tusk("4 housed 15 mm")
    kj.ShoulderDepth = 0   # an oblique housing breaks out (step 1 behaviour)
    set_member(kbeam, Start=V(-200 + 1732.05, 1030, 2000), End=V(-200, 30, 2000))
    tusk("5 beam oblique 30 deg", square=False)
    set_member(kbeam, Start=V(-200, 2030, 2000), End=V(-200, 30, 2000), Roll=90)
    kj.WedgeThrough = "Thickness"
    tusk("6 beam into another face, rolled 90")
    log("\n-- K negative: projection too short for the wedge hole")
    kj.TuskProjection = 40
    kdoc.recompute()
    chk("Invalid" in kj.State, "joint invalid")
    kj.TuskProjection = 0
    tusk("7 auto projection again")

    # ------------------------------------------------------------ laps
    def lap(label, d, jt, ta, tb):
        log("\n-- " + label)
        ok, res = basic(label, d, jt, ta, tb)
        ba, bb = body_solid(ta, res.cuts[0]), body_solid(tb, res.cuts[1])
        union = ba.fuse(bb).Volume
        tot = ta.Shape.Volume + tb.Shape.Volume
        chk(abs(tot - union) < TOL,
            "timbers together %.3f == union of the trimmed bodies %.3f (zone filled once)"
            % (tot, union))
        ra, rb = ba.Volume - ta.Shape.Volume, bb.Volume - tb.Shape.Volume
        chk(abs(ra - res.expected["removed_a"]) < TOL and abs(rb - res.expected["removed_b"]) < TOL,
            "removed %.3f / %.3f == zone area x cut depth %.3f / %.3f"
            % (ra, rb, res.expected["removed_a"], res.expected["removed_b"]))
        fused = ta.Shape.fuse(tb.Shape).removeSplitter()
        chk(len(fused.Solids) == 1, "the two timbers form one connected solid")
        return res

    log("\n== X: cross lap")
    xdoc = App.newDocument("JointsX")
    xa = features.make_timber((-1000, 0, 0), (1000, 0, 0), 150, 200, label="A", doc=xdoc)
    xb = features.make_timber((0, -1000, 0), (0, 1000, 0), 150, 200, label="B", doc=xdoc)
    xj = features.make_joint(xa, xb, label="Cross", JointType="HalfLap")
    chk(features.connection_of(xj).kind == core.CROSSING, "detected as a crossing")
    lap("X1 square cross lap", xdoc, xj, xa, xb)
    chk(xj.Variant == "cross lap", "Variant = %s" % xj.Variant)
    set_member(xb, Start=V(300, -1000, 0), End=V(300, 1000, 0))
    lap("X2 B moved along A", xdoc, xj, xa, xb)
    d60 = V(math.cos(math.radians(60)), math.sin(math.radians(60)), 0)
    set_member(xb, Start=V(300, 0, 0) - d60 * 1000, End=V(300, 0, 0) + d60 * 1000)
    lap("X3 B turned to 60 deg", xdoc, xj, xa, xb)
    set_member(xb, Width=120, Height=150, Start=V(300, 0, 25) - d60 * 1000,
               End=V(300, 0, 25) + d60 * 1000)
    lap("X4 B 120 x 150, flush top", xdoc, xj, xa, xb)
    xj.LapFlip = True
    xj.LapDepth = 50
    lap("X5 flipped, 50 deep in A", xdoc, xj, xa, xb)
    set_member(xa, Start=V(-1000, 0, 500), End=V(1000, 0, 500))
    set_member(xb, Start=V(300, 0, 525) - d60 * 1000, End=V(300, 0, 525) + d60 * 1000)
    lap("X6 both raised 500", xdoc, xj, xa, xb)
    log("\n-- X negative: B rolled 20 deg")
    xb.Member.Roll = 20
    xdoc.recompute()
    chk("Invalid" in xj.State, "joint invalid")
    xb.Member.Roll = 0
    lap("X7 roll back", xdoc, xj, xa, xb)

    log("\n== L: end lap")
    ldoc = App.newDocument("JointsL")
    la = features.make_timber((0, 0, 0), (1500, 0, 0), 150, 200, label="A", doc=ldoc)
    lb = features.make_timber((0, 1500, 0), (0, 0, 0), 150, 200, label="B", doc=ldoc)
    lj = features.make_joint(la, lb, label="Corner", JointType="HalfLap")
    chk(features.connection_of(lj).kind == core.CORNER, "detected as a corner")
    lap("L1 square corner", ldoc, lj, la, lb)
    chk(abs(la.Shape.BoundBox.XMin + 75) < 1e-6 and abs(lb.Shape.BoundBox.YMin + 75) < 1e-6,
        "each member runs to the other's outer face (%.3f, %.3f)"
        % (la.Shape.BoundBox.XMin, lb.Shape.BoundBox.YMin))
    set_member(lb, Start=V(-200, 1500, 0), End=V(-200, 0, 0))
    lap("L2 B moved 200 out (A extends to it)", ldoc, lj, la, lb)
    d70 = V(math.cos(math.radians(70)), math.sin(math.radians(70)), 0)
    set_member(lb, Start=V(-200, 0, 0) + d70 * 1500, End=V(-200, 0, 0))
    lap("L3 corner opened to 70 deg", ldoc, lj, la, lb)
    set_member(la, Width=180, Height=240)
    set_member(lb, Width=180, Height=240)
    lap("L4 both 180 x 240", ldoc, lj, la, lb)

    log("\n== T: tee lap")
    tdoc = App.newDocument("JointsT")
    ta = features.make_timber((0, 1500, 0), (0, 0, 0), 150, 200, label="Stem", doc=tdoc)
    tb = features.make_timber((-1500, 0, 0), (1500, 0, 0), 150, 200, label="Bar", doc=tdoc)
    tj = features.make_joint(ta, tb, label="Tee", JointType="HalfLap")
    lap("T1 tee", tdoc, tj, ta, tb)
    chk(tj.Variant == "tee lap", "Variant = %s" % tj.Variant)
    set_member(tb, Start=V(-1500, -300, 0), End=V(1500, -300, 0))
    lap("T2 bar moved away, stem follows", tdoc, tj, ta, tb)

    # ------------------------------------------------------------ S
    log("\n== S: splayed scarf")
    sdoc = App.newDocument("JointsS")
    sa = features.make_timber((0, 0, 0), (2000, 0, 0), 150, 200, label="Left", doc=sdoc)
    sb = features.make_timber((2000, 0, 0), (4500, 0, 0), 150, 200, label="Right", doc=sdoc)
    sj = features.make_joint(sa, sb, label="Scarf", JointType="Scarf")

    def scarf(label):
        log("\n-- S " + label)
        ok, res = basic(label, sdoc, sj, sa, sb)
        fa, fb = features.frame_of(sa.Member), features.frame_of(sb.Member)
        c = core.connect(fa, fb)
        far_a = fa.start if c.a_end else fa.end
        far_b = fb.start if c.b_end else fb.end
        span = (far_b - far_a).length
        m = sa.Member
        area = m.Width.Value * m.Height.Value
        n_pegs = res.expected["pegs"]
        holes = n_pegs * res.expected["peg"]
        fused = sa.Shape.fuse(sb.Shape).removeSplitter()
        chk(len(fused.Solids) == 1, "the halves form one continuous timber")
        tot = sa.Shape.Volume + sb.Shape.Volume
        chk(abs(tot - (area * span - holes)) < TOL,
            "both together %.3f == section x end-to-end length - peg holes %.3f"
            % (tot, area * span - holes))
        half = res.expected["half"]
        pa = shapes.hexa_solid(res.cuts[0].adds[0])
        pegs_in_a = sum(shapes.solid(p).common(pa).Volume for p in res.loose)
        body_a = body_solid(sa, res.cuts[0]).Volume
        chk(abs(sa.Shape.Volume - (body_a + half - pegs_in_a)) < TOL,
            "first member %.3f == body + half (w L h / 2 = %.3f) - its share of the "
            "peg holes" % (sa.Shape.Volume, half))
        if n_pegs:
            chk(all(sj.Shape.Solids[i].common(t.Shape).Volume < TOL
                    for i in range(len(sj.Shape.Solids)) for t in (sa, sb)),
                "pegs fill their holes without overlapping either half")
        return ok

    scarf("1 defaults, ends touching")
    set_member(sb, Start=V(2300, 0, 0), End=V(4500, 0, 0))
    scarf("2 right member moved: 300 gap, splice centred in it")
    set_member(sb, Start=V(4500, 0, 0), End=V(1700, 0, 0))
    scarf("3 right member reversed and overlapping by 300")
    sj.Pegs = 4
    scarf("4 four pegs")
    sj.ScarfPlane = "Width"
    sj.ScarfFlip = True
    scarf("5 splay seen from the top, flipped")
    dd = V(1, 1, 0.5).normalize()
    set_member(sa, Start=V(0, 0, 0), End=dd * 2000)
    set_member(sb, Start=dd * 4500, End=dd * 1900)
    scarf("6 both on a 3D diagonal")
    for t in (sa, sb):
        set_member(t, Width=180, Height=260)
    sj.ScarfLength = 700
    sj.ButtDepth = 50
    scarf("7 section 180 x 260, length 700, butts 50")
    log("\n-- S negative: sections differ")
    sb.Member.Height = 240
    sdoc.recompute()
    chk("Invalid" in sj.State, "joint invalid")
    sb.Member.Height = 260
    scarf("8 sections equal again")

    # ------------------------------------------------------------ W
    log("\n== W: switching types")
    wdoc = App.newDocument("JointsW")
    wp = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=wdoc)
    wb = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam", doc=wdoc)
    wj = features.make_joint(wb, wp, label="J")
    for name in ("MortiseTenon", "TuskTenon", "HalfLap", "MortiseTenon"):
        wj.JointType = name
        log("\n-- W as %s" % name)
        basic("W " + name, wdoc, wj, wb, wp)
        used = set(joints.get(name).USES)
        hidden = [p.name for p in joints.PROPS if "Hidden" in wj.getEditorMode(p.name)]
        chk(not (used & set(hidden)) and set(hidden) == {p.name for p in joints.PROPS} - used,
            "only %s's parameters shown" % name)
    wj.JointType = "Scarf"
    wdoc.recompute()
    chk("Invalid" in wj.State, "a scarf between post and beam is refused")
    try:
        features.result_of(wj)
    except ValueError as e:
        log("   message:", e)
        chk("collinear" in str(e), "message says why")
    wj.JointType = "MortiseTenon"
    chk(fc.recompute(log, wdoc, "W back"), "clean again")

    # ------------------------------------------------------------ R
    log("\n== R: one document with every type: save, reopen, undo, redo")
    rdoc = App.newDocument("JointsAll")
    p1 = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post1", doc=rdoc)
    p2 = features.make_timber((3000, 0, 0), (3000, 0, 3000), 200, 200, label="Post2", doc=rdoc)
    g1 = features.make_timber((0, 0, 2400), (1500, 0, 2400), 150, 220, label="GirtL", doc=rdoc)
    g2 = features.make_timber((1500, 0, 2400), (3000, 0, 2400), 150, 220, label="GirtR", doc=rdoc)
    sill = features.make_timber((-600, 0, -100), (3600, 0, -100), 200, 200, label="Sill", doc=rdoc)
    joist = features.make_timber((1500, -1000, -100), (1500, 1000, -100), 200, 200, label="Joist", doc=rdoc)
    for _ in [features.make_joint(g1, p1, label="PegM", Pegs=2, TenonWidth=180, PegDiameter=22),
          features.make_joint(g2, p2, label="TuskM", JointType="TuskTenon"),
          features.make_joint(g1, g2, label="ScarfM", JointType="Scarf", Pegs=2, ScarfLength=600),
          features.make_joint(sill, joist, label="CrossM", JointType="HalfLap")]:
        pass
    timbers = [p1, p2, g1, g2, sill, joist]

    def all_clean(label):
        ok = chk(fc.recompute(log, rdoc, label), "recompute clean")
        sh = [t.Shape for t in timbers]
        for i in range(len(sh)):
            chk(sh[i].isValid() and len(sh[i].Solids) == 1, "%s valid single solid" % timbers[i].Label)
            for k in range(i + 1, len(sh)):
                v = sh[i].common(sh[k]).Volume
                if v >= TOL or not ok:
                    chk(False, "interference %s/%s %.6f" % (timbers[i].Label, timbers[k].Label, v))
        warns = [(t.Label, list(t.Warnings)) for t in timbers if t.Warnings]
        chk(not warns, "no warnings %s" % warns)
        return {t.Name: t.Shape.Volume for t in timbers}

    log("\n-- R as built")
    vols = all_clean("R as built")
    chk(sorted(j.Name for j in g1.Joints) == ["PegM", "ScarfM"], "GirtL carries a tenon and a scarf")
    path = os.path.join(fc.OUT, "mortise_joints_all.FCStd")
    rdoc.saveAs(path)
    App.closeDocument(rdoc.Name)
    rdoc = App.openDocument(path)
    timbers = [rdoc.getObject(n) for n in ("Post1", "Post2", "GirtL", "GirtR", "Sill", "Joist")]
    p1, p2, g1, g2, sill, joist = timbers
    chk(fc.bad_objects(rdoc) == [], "clean after open: %s" % fc.bad_objects(rdoc))
    chk(all(abs(t.Shape.Volume - vols[t.Name]) < 1e-6 for t in timbers),
        "reopened volumes match")
    chk([rdoc.getObject(n).JointType for n in ("PegM", "TuskM", "ScarfM", "CrossM")]
        == ["MortiseTenon", "TuskTenon", "Scarf", "HalfLap"], "joint types restored")
    log("\n-- R after reopen: post 2 moved out 300, joist moved")
    set_member(p2, Start=V(3300, 0, 0), End=V(3300, 0, 3000))
    set_member(joist, Start=V(1200, -1000, -100), End=V(1200, 1000, -100))
    vols2 = all_clean("R edited after reopen")
    chk(abs(vols2["GirtR"] - vols["GirtR"] - 150 * 220 * 300) < TOL,
        "GirtR grew by exactly the 300 mm post 2 moved (%.1f)" % (vols2["GirtR"] - vols["GirtR"]))
    rdoc.UndoMode = 1
    log("\n-- R undo/redo of an edit")
    rdoc.openTransaction("move")
    set_member(p1, Start=V(-250, 0, 0), End=V(-250, 0, 3000))
    rdoc.commitTransaction()
    moved = all_clean("R moved")
    rdoc.undo()
    back = all_clean("R undone")
    chk(all(abs(back[k] - vols2[k]) < 1e-6 for k in back), "undo restores every volume")
    rdoc.redo()
    again = all_clean("R redone")
    chk(all(abs(again[k] - moved[k]) < 1e-6 for k in again), "redo repeats it")
    log("\n-- R undo/redo of a type switch (tusk -> mortise and tenon)")
    tm = rdoc.getObject("TuskM")
    rdoc.openTransaction("switch")
    tm.JointType = "MortiseTenon"
    rdoc.commitTransaction()
    sw = all_clean("R switched")
    chk(sw["GirtR"] < again["GirtR"], "girt lost its projecting tusk")
    rdoc.undo()
    chk(tm.JointType == "TuskTenon", "undo restored the type")
    un = all_clean("R switch undone")
    chk(all(abs(un[k] - again[k]) < 1e-6 for k in un), "and every volume")
    chk("Hidden" not in tm.getEditorMode("TuskProjection"), "tusk parameters visible again")
    rdoc.redo()
    re_ = all_clean("R switch redone")
    chk(tm.JointType == "MortiseTenon" and all(abs(re_[k] - sw[k]) < 1e-6 for k in re_),
        "redo switched again")
    rdoc.saveAs(path)
    del Part
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_JOINTS_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
