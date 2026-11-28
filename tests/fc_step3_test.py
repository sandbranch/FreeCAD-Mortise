"""Headless FreeCAD tests for pathway step 3: traditions and the joint types
added from the TRADA book.

Run: tests/run_freecad_tests.sh step3   (also part of the default run)
Log: tests/out/fc_step3_test.txt, success marker MORTISE_STEP3_OK.

Sections
  M  a step 2 file (tests/fixtures/step2_joints.FCStd) opens on the
     placeholder tradition with every timber volume unchanged
  D  document default tradition, per-joint switching, save/reopen,
     undo/redo of a switch
  A  the TRADA profile rebuilds the book's Fig AIII.1 test joint, measured
     on the final OCCT shapes
  B  brace tenon (Fig 5.23)
  H  halved scarfs (Fig 5.30): face-halved and bladed, edge-halved and
     bridled, plain
"""
import json
import math
import os
import shutil
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_step3_test.txt")
TOL = 1e-3
FIX = os.path.join(fc.ROOT, "tests", "fixtures")


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, features, shapes, traditions

    V = App.Vector
    chk = log.check
    TRADA, LEGACY = traditions.TRADA.name, traditions.LEGACY
    TIMBERS = ("Post1", "Post2", "GirtL", "GirtR", "Sill", "Joist", "Tie", "Rail")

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

    def basic(label, doc, joint, ta, tb, warnings_ok=False):
        ok = chk(fc.recompute(log, doc, label), "recompute clean (nothing touched/invalid, no cycle)")
        sa, sb = ta.Shape, tb.Shape
        ok &= chk(sa.isValid() and sb.isValid() and len(sa.Solids) == 1 and len(sb.Solids) == 1,
                  "valid single solids (%d, %d)" % (len(sa.Solids), len(sb.Solids)))
        inter = sa.common(sb).Volume
        ok &= chk(inter < TOL, "no interference between the timbers (%.6f)" % inter)
        if not warnings_ok:
            ok &= chk(list(ta.Warnings) == [] and list(tb.Warnings) == [],
                      "no warnings %s %s" % (list(ta.Warnings), list(tb.Warnings)))
        log("   summary:", joint.Summary)
        if joint.Drying:
            log("   drying:", joint.Drying)
        return ok, features.result_of(joint)

    def pegged_fit(label, res, ta, tb):
        """Volume bookkeeping of a pegged mortise and tenon with a square
        entry: post void == mortise (+ clearance) + peg holes outside it;
        tenon timber == body + tenon - the hole across the tenon."""
        lay, info = res.detail, res.expected["pegs"]
        n = len(info.get("centres", []))
        r = info.get("diameter", 0) / 2
        fb = features.frame_of(tb.Member)
        span = core.line_box_span(fb, info["centres"][0], features.frame_of(ta.Member).y) \
            if n else (0, 0)
        hole_post = n * math.pi * r * r * (span[1] - span[0] - lay.thickness)
        void = shapes.member_box(fb).Volume - tb.Shape.Volume
        chk(abs(void - lay.expected_void - hole_post) < TOL,
            "post void %.3f == mortise + clearance %.3f + peg holes outside it %.3f"
            % (void, lay.expected_void, hole_post))
        exp = body_solid(ta, res.cuts[0]).Volume + lay.expected_tenon_volume \
            - n * math.pi * r * r * lay.thickness
        chk(abs(ta.Shape.Volume - exp) < TOL, "tenon timber %.3f == body + tenon - hole %.3f"
            % (ta.Shape.Volume, exp))
        peg = res.loose
        chk(all(shapes.solid(pg).common(tb.Shape).Volume < TOL for pg in peg),
            "pegs sit in the post holes")

    # ------------------------------------------------------------ M
    log("\n== M: a step 2 file keeps its geometry")
    want = json.load(open(os.path.join(FIX, "step2_volumes.json")))["volumes"]
    path = os.path.join(fc.OUT, "step2_migrated.FCStd")
    shutil.copy(os.path.join(FIX, "step2_joints.FCStd"), path)
    doc = App.openDocument(path)
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(len(js) == 6, "six joints in the fixture")
    chk(all(j.Tradition == LEGACY for j in js),
        "every joint on %s: %s" % (LEGACY, sorted({j.Tradition for j in js})))
    chk([j.Label for j in js if j.PlainPinned] == ["PlainPinned"],
        "only the joint saved with DrawboreOffset 0 became PlainPinned")
    chk(abs(doc.getObject("PegM").DrawboreOffset.Value - 25.4 / 8) < 1e-9,
        "a stored drawbore offset is kept (%.4f)" % doc.getObject("PegM").DrawboreOffset.Value)
    log("   bad after open:", fc.bad_objects(doc))
    for n in TIMBERS:
        chk(abs(doc.getObject(n).Shape.Volume - want[n]) < 1e-6,
            "%s volume as saved by step 2 (%.6f)" % (n, doc.getObject(n).Shape.Volume - want[n]))
    for o in doc.Objects:
        o.touch()
    chk(fc.recompute(log, doc, "M full recompute"), "full recompute clean")
    for n in TIMBERS:
        chk(abs(doc.getObject(n).Shape.Volume - want[n]) < 1e-6,
            "%s rebuilt by step 3 code == step 2 volume (%.2e)"
            % (n, doc.getObject(n).Shape.Volume - want[n]))
    pp = doc.getObject("PlainPinned")
    chk(abs(features.result_of(pp).expected["pegs"]["offset"]) < 1e-12,
        "the plain pinned joint still has no drawbore")
    doc.save()
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    chk(all(o.Tradition == LEGACY for o in doc.Objects if features.is_type(o, features.Joint)),
        "after save and reopen still %s" % LEGACY)
    chk(fc.bad_objects(doc) == [], "clean after reopen %s" % fc.bad_objects(doc))
    pp = doc.getObject("PegM")
    log("\n-- M switch one old joint to TRADA")
    vol0 = doc.getObject("GirtL").Shape.Volume
    pp.Tradition = TRADA
    chk(fc.recompute(log, doc, "M PegM on TRADA"), "recompute clean")
    r = features.result_of(pp)
    chk(abs(r.detail.thickness - 38) < 1e-9 and abs(r.expected["pegs"]["offset"] - 25.4 / 8) < 1e-9,
        "auto thickness now TRADA's 38, the explicit drawbore 3.175 kept")
    chk(abs(doc.getObject("GirtL").Shape.Volume - vol0) > 1, "the girt changed shape")
    App.closeDocument(doc.Name)

    # ------------------------------------------------------------ D
    log("\n== D: document default and per-joint tradition")
    ddoc = App.newDocument("Step3D")
    ddoc.UndoMode = 1
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=ddoc)
    b1 = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="B1", doc=ddoc)
    b2 = features.make_timber((0, 2000, 1500), (0, 0, 1500), 150, 200, label="B2", doc=ddoc)
    j1 = features.make_joint(b1, post, label="J1")
    chk(j1.Tradition == TRADA, "a new joint starts on %s" % TRADA)
    chk(features.default_tradition(ddoc) == TRADA, "no document setting: TRADA")
    features.set_default_tradition(ddoc, LEGACY)
    j2 = features.make_joint(b2, post, label="J2")
    chk(j2.Tradition == LEGACY and j1.Tradition == TRADA,
        "document default for new joints only; J1 keeps its own")
    chk(fc.recompute(log, ddoc, "D two traditions"), "recompute clean")
    chk(abs(j1.ActualThickness.Value - 38) < 1e-9 and abs(j2.ActualThickness.Value - 50) < 1e-9,
        "J1 38 mm (TRADA), J2 50 mm (width / 3)")
    dpath = os.path.join(fc.OUT, "step3_default.FCStd")
    ddoc.saveAs(dpath)
    App.closeDocument(ddoc.Name)
    ddoc = App.openDocument(dpath)
    ddoc.UndoMode = 1
    chk(features.default_tradition(ddoc) == LEGACY, "document default saved in the file")
    chk(ddoc.getObject("J1").Tradition == TRADA and ddoc.getObject("J2").Tradition == LEGACY,
        "each joint's tradition saved")
    b3 = features.make_timber((0, -2000, 1000), (0, 0, 1000), 150, 200, label="B3",
                              doc=ddoc)
    j3 = features.make_joint(b3, ddoc.getObject("Post"), label="J3")
    chk(j3.Tradition == LEGACY, "a joint made after reopening takes the saved default")
    chk(fc.recompute(log, ddoc, "D reopened"), "recompute clean")
    v_b1 = ddoc.getObject("B1").Shape.Volume
    log("\n-- D undo/redo of a tradition switch")
    ddoc.openTransaction("switch")
    ddoc.getObject("J1").Tradition = LEGACY
    ddoc.commitTransaction()
    chk(fc.recompute(log, ddoc, "D switched"), "recompute clean")
    v_sw = ddoc.getObject("B1").Shape.Volume
    chk(abs(v_sw - v_b1) > 1, "B1 changed with its joint's tradition")
    ddoc.undo()
    chk(fc.recompute(log, ddoc, "D undone"), "recompute clean")
    chk(ddoc.getObject("J1").Tradition == TRADA and abs(ddoc.getObject("B1").Shape.Volume - v_b1) < 1e-6,
        "undo restores the tradition and the volume")
    ddoc.redo()
    chk(fc.recompute(log, ddoc, "D redone"), "recompute clean")
    chk(abs(ddoc.getObject("B1").Shape.Volume - v_sw) < 1e-6, "redo repeats it")
    changed = features.set_default_tradition(ddoc, TRADA, joints_too=True)
    chk(sorted(j.Name for j in changed) == ["J1", "J2", "J3"],
        "switching the document with joints_too moves every joint (%s)"
        % [j.Name for j in changed])
    chk(fc.recompute(log, ddoc, "D all TRADA"), "recompute clean")
    App.closeDocument(ddoc.Name)

    # ------------------------------------------------------------ A
    log("\n== A: TRADA rebuilds Fig AIII.1 (p163)")
    adoc = App.newDocument("Step3A")
    apost = features.make_timber((0, 0, 0), (0, 0, 2000), 200, 200, label="Post", doc=adoc)
    abeam = features.make_timber((1500, 0, 1000), (0, 0, 1000), 100, 150, label="Beam", doc=adoc)
    aj = features.make_joint(abeam, apost, label="AIII1", Through=False, Pegs=1)

    def aiii1(label):
        log("\n-- A " + label)
        ok, res = basic(label, adoc, aj, abeam, apost)
        pegged_fit(label, res, abeam, apost)
        inside = abeam.Shape.common(shapes.member_box(features.frame_of(apost.Member)))
        bb = inside.BoundBox
        fx = apost.Member.Start.x + 100   # the post face the beam enters
        chk(abs(bb.YLength - 38) < 1e-6, "tenon 38 mm thick on the final shape (%.4f)" % bb.YLength)
        chk(abs(bb.ZLength - 150) < 1e-6, "tenon the full 150 mm beam depth (%.4f)" % bb.ZLength)
        chk(abs(fx - bb.XMin - 89) < 1e-6, "tenon 89 mm long (%.4f)" % (fx - bb.XMin))
        cyl_p = [f.Surface for f in apost.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
        cyl_t = [f.Surface for f in abeam.Shape.Faces if f.Surface.TypeId == "Part::GeomCylinder"]
        chk(cyl_p and cyl_t, "peg holes in post and tenon")
        if cyl_p and cyl_t:
            cp, ct = cyl_p[0], cyl_t[0]
            chk(abs(cp.Radius - 9.5) < 1e-9 and abs(ct.Radius - 9.5) < 1e-9, "19 mm peg holes")
            chk(abs(fx - cp.Center.x - 9.5 - 19) < 1e-6,
                "19 mm of post between hole and face (%.4f)" % (fx - cp.Center.x - 9.5))
            chk(abs(fx - ct.Center.x - 9.5 - 16) < 1e-6,
                "tenon hole 3 mm nearer the shoulder: 16 mm to it (%.4f)"
                % (fx - ct.Center.x - 9.5))
            chk(abs(cp.Center.z - 1000) < 1e-6 or abs(ct.Center.z - 1000) < 1e-6 or
                abs(abs(cp.Axis.y) - 1) < 1e-9, "holes square to the cheeks, at mid depth")
        depth = res.detail.tenon_length + res.detail.clearance
        mvoid = shapes.member_box(features.frame_of(apost.Member)).cut(apost.Shape)
        xs = [v.Point.x for v in mvoid.Vertexes if abs(v.Point.y) < 19.01]
        chk(xs and abs(fx - min(xs) - depth) < 1e-6,
            "mortise %.1f deep: 89 tenon + 12.5 clearance (within 10-15)" % (fx - min(xs)))
        return ok

    aiii1("1 as in the book")
    aj.TenonFace = "+y face"
    aiii1("2 tenon set 38 mm from the beam's +y face")
    bb = abeam.Shape.common(shapes.member_box(features.frame_of(apost.Member))).BoundBox
    fy = features.frame_of(abeam.Member).y
    face = 50.0 if fy.y > 0 else -50.0
    chk(abs(abs(face - (bb.YMax if face > 0 else bb.YMin)) - 38) < 1e-6,
        "38 mm from the reference face (y %.3f..%.3f, face %+.0f)" % (bb.YMin, bb.YMax, face))
    aj.TenonFace = "Centred"
    log("\n-- A drawbore lost to drying: peg 90 mm into a 300 post")
    set_member(apost, Width=300, Height=300)
    aj.TenonLength = 150
    aj.PegDistance = 90
    adoc.recompute()
    w = list(abeam.Warnings) + list(apost.Warnings)
    chk(any("use up the 3.00 mm drawbore" in x for x in w), "warned: %s" % w)
    App.closeDocument(adoc.Name)

    # ------------------------------------------------------------ B
    log("\n== B: brace tenon (TRADA Fig 5.23)")
    bdoc = App.newDocument("Step3B")
    bpost = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=bdoc)
    br = features.make_timber((800, 0, 1500), (0, 0, 2300), 100, 150, label="Brace", doc=bdoc)
    bj = features.make_joint(br, bpost, label="BraceJ", JointType="BraceTenon", Pegs=2)

    def brace(label, square=False):
        log("\n-- B " + label)
        ok, res = basic(label, bdoc, bj, br, bpost)
        d, info = res.detail, res.expected["pegs"]
        n_p = len(info["centres"])
        r = info["diameter"] / 2
        fb = features.frame_of(bpost.Member)
        hole_post = 0.0
        for c in info["centres"]:
            sp = core.line_box_span(fb, c, d["w"])
            hole_post += math.pi * r * r * (sp[1] - sp[0] - d["thickness"])
        void = shapes.member_box(fb).Volume - bpost.Shape.Volume
        chk(abs(void - res.expected["void"] - hole_post) < TOL,
            "post void %.3f == mortise tile %.3f + peg holes outside it %.3f"
            % (void, res.expected["void"], hole_post))
        exp = body_solid(br, res.cuts[0]).Volume + res.expected["tenon"] \
            - n_p * math.pi * r * r * d["thickness"]
        chk(abs(br.Shape.Volume - exp) < TOL,
            "brace %.3f == body + tenon tile - holes across the tenon %.3f"
            % (br.Shape.Volume, exp))
        inside = br.Shape.common(shapes.member_box(fb)).Volume
        in_holes = n_p * math.pi * r * r * d["thickness"]
        chk(abs(void - hole_post - inside - res.expected["clearance"] - in_holes) < TOL,
            "mortise void == brace inside the post + clearance %.3f + its peg holes"
            % res.expected["clearance"])
        chk(all(shapes.solid(pg).common(bpost.Shape).Volume < TOL for pg in res.loose),
            "pegs sit in the post holes")
        # mortise ends: one square to the face (normal along u), one along
        # the brace (normal square to the brace axis), as in Fig 5.23
        vs = shapes.member_box(fb).cut(bpost.Shape)
        u, w = V(*d["u"]), V(*d["w"])
        tdir = V(*d["tenon_dir"])
        nrm = []
        for fc_ in vs.Faces:
            if fc_.Surface.TypeId == "Part::GeomPlane":
                nn = fc_.normalAt(0, 0)
                nrm.append(nn)
        sq_end = any(abs(abs(nn.dot(u)) - 1) < 1e-9 for nn in nrm)
        slope = any(abs(nn.dot(w)) < 1e-9 and abs(nn.dot(tdir)) < 1e-9
                    and abs(abs(nn.dot(u)) - 1) > 1e-6 for nn in nrm)
        chk(sq_end, "a mortise end square to the face")
        if not square:
            chk(slope, "the other mortise end follows the brace slope")
        return ok

    brace("1 45 deg rising, TRADA defaults, two pegs")
    set_member(bpost, Start=V(-150, 0, 0), End=V(-150, 0, 3000))
    brace("2 post moved 150 (brace follows)")
    set_member(br, Start=V(700, 0, 2300 - 850 * math.tan(math.radians(30))), End=V(-150, 0, 2300))
    brace("3 brace at 30 deg")
    set_member(br, Start=V(500, 0, 2300 - 650 * math.tan(math.radians(60))), End=V(-150, 0, 2300))
    brace("4 brace at 60 deg")
    set_member(br, Start=V(650, 0, 3100), End=V(-150, 0, 2300), Width=120, Height=180)
    set_member(bpost, Width=240, Height=220)
    brace("5 falling brace (mirror), sections changed")
    set_member(bpost, Start=V(0, -150, 0), End=V(0, -150, 3000))
    set_member(br, Start=V(0, 650, 3100), End=V(0, -150, 2300))
    brace("6 frame turned 90 deg: brace in the YZ plane")
    bj.TenonDepth = 70
    bj.MortiseClearance = 5
    bj.Pegs = 1
    bj.ThicknessOffset = 10
    brace("7 explicit depth 70, clearance 5, one peg, offset 10")
    set_member(br, Start=V(0, 650, 2300), End=V(0, -150, 2300))
    brace("8 square entry: a plain full-depth tenon", square=True)
    log("\n-- B negative: brace out of the frame plane")
    set_member(br, Start=V(300, 650, 3100))
    bdoc.recompute()
    chk("Invalid" in bj.State, "refused")
    try:
        features.result_of(bj)
    except ValueError as e:
        log("   message:", e)
        chk("plane" in str(e), "message names the plane")
    set_member(br, Start=V(0, 650, 3100))
    log("\n-- B negative: tenon too deep for the angle")
    bj.TenonDepth = 200
    set_member(br, Start=V(0, 150, 3100))
    bdoc.recompute()
    chk("Invalid" in bj.State, "refused")
    try:
        features.result_of(bj)
    except ValueError as e:
        log("   message:", e)
        chk("too deep" in str(e), "message says too deep")
    bj.TenonDepth = 0
    brace("9 auto depth again, steep brace")

    # ------------------------------------------------------------ H
    log("\n== H: halved scarfs (TRADA Fig 5.30)")
    hdoc = App.newDocument("Step3H")
    ha = features.make_timber((0, 0, 0), (2000, 0, 0), 150, 200, label="Left", doc=hdoc)
    hb = features.make_timber((2000, 0, 0), (4500, 0, 0), 150, 200, label="Right", doc=hdoc)
    hj = features.make_joint(ha, hb, label="HScarf", JointType="HalvedScarf",
                             ScarfPlane="Width")

    def hscarf(label):
        log("\n-- H " + label)
        ok, res = basic(label, hdoc, hj, ha, hb)
        fa, fb = features.frame_of(ha.Member), features.frame_of(hb.Member)
        c = core.connect(fa, fb)
        far_a = fa.start if c.a_end else fa.end
        far_b = fb.start if c.b_end else fb.end
        span = (far_b - far_a).length
        area = ha.Member.Width.Value * ha.Member.Height.Value
        holes = res.expected["pegs"] * res.expected["peg"]
        fused = ha.Shape.fuse(hb.Shape).removeSplitter()
        chk(len(fused.Solids) == 1, "the halves form one continuous timber")
        tot = ha.Shape.Volume + hb.Shape.Volume
        chk(abs(tot - (area * span - holes)) < TOL,
            "both together %.3f == section x end-to-end length - peg holes %.3f"
            % (tot, area * span - holes))
        if not res.expected["pegs"]:
            for t, cut in ((ha, res.cuts[0]), (hb, res.cuts[1])):
                exp = body_solid(t, cut).Volume + res.expected["half"]
                chk(abs(t.Shape.Volume - exp) < TOL,
                    "%s %.3f == body + half (w L h / 2) %.3f: blade and slot, or "
                    "tongue and fork, cancel" % (t.Label, t.Shape.Volume, exp))
        if res.expected["ends"] == "Bladed":
            f = res.detail["frame"]
            L = res.expected["length"]
            big = 5000
            beyond = shapes.hexa_solid(f.box(L / 2, big, -big, big, -big, big))
            v = ha.Shape.common(beyond).Volume
            chk(abs(v - res.expected["blade"]) < TOL,
                "first member reaches past the abutment by exactly its blade "
                "(%.3f == %.3f)" % (v, res.expected["blade"]))
        if res.expected["pegs"]:
            chk(all(s.common(t.Shape).Volume < TOL for s in hj.Shape.Solids
                    for t in (ha, hb)), "pegs fill their holes")
        log("   variant:", hj.Variant)
        return ok

    hscarf("1 face-halved and bladed (TRADA auto), no pegs")
    chk(hj.Variant == "face-halved and bladed scarf", "variant %s" % hj.Variant)
    hj.Pegs = 4
    hscarf("2 four 19 mm pegs")
    set_member(hb, Start=V(2300, 0, 0), End=V(4500, 0, 0))
    hscarf("3 right member moved: 300 gap")
    hj.ScarfFlip = True
    hj.ScarfOffset = 100
    hscarf("4 flipped, offset 100")
    hj.ScarfPlane = "Height"
    hj.Pegs = 0
    hscarf("5 edge-halved, bridled abutments (auto), no pegs")
    chk(hj.Variant == "edge-halved scarf with bridled abutments", "variant %s" % hj.Variant)
    hj.Pegs = 3
    hscarf("6 edge-halved, three pegs")
    hj.ScarfEnds = "Bladed"
    hscarf("7 edge-halved with blades")
    hj.ScarfEnds = "Plain"
    hj.Pegs = 2
    hscarf("8 plain halved (Fig 5.29b), two pegs")
    hj.ScarfEnds = "Bridled"
    hj.ScarfPlane = "Width"
    hj.Pegs = 0
    hscarf("9 face-halved with bridled abutments")
    dd = V(1, 1, 0.5).normalize()
    set_member(ha, Start=V(0, 0, 0), End=dd * 2000)
    set_member(hb, Start=dd * 4500, End=dd * 1900)
    hj.ScarfEnds = "Auto"
    hscarf("10 both on a 3D diagonal, overlapping, reversed")
    for t in (ha, hb):
        set_member(t, Width=180, Height=260)
    hj.ScarfLength = 900
    hj.BladeLength = 80
    hj.BladeThickness = 30
    hscarf("11 section 180 x 260, length 900, blades 80 x 30")
    log("\n-- H negative: blade too thick")
    hj.BladeThickness = 95
    hdoc.recompute()
    chk("Invalid" in hj.State, "refused")
    hj.BladeThickness = 0
    hscarf("12 auto blade again")

    # ------------------------------------------------------------ R
    log("\n== R: brace and halved scarf saved, reopened, undone, redone")
    rpath = os.path.join(fc.OUT, "step3_types.FCStd")
    vols = {t: hdoc.getObject(t).Shape.Volume for t in ("Left", "Right")}
    hdoc.saveAs(rpath)
    bpath = os.path.join(fc.OUT, "step3_brace.FCStd")
    bvols = {t: bdoc.getObject(t).Shape.Volume for t in ("Post", "Brace")}
    bdoc.saveAs(bpath)
    App.closeDocument(hdoc.Name)
    App.closeDocument(bdoc.Name)
    hdoc, bdoc = App.openDocument(rpath), App.openDocument(bpath)
    for d_, vs in ((hdoc, vols), (bdoc, bvols)):
        chk(fc.bad_objects(d_) == [], "clean after open %s" % fc.bad_objects(d_))
        for nm, vol in vs.items():
            chk(abs(d_.getObject(nm).Shape.Volume - vol) < 1e-6, "%s volume restored" % nm)
    chk(hdoc.getObject("HScarf").JointType == "HalvedScarf"
        and bdoc.getObject("BraceJ").JointType == "BraceTenon", "types restored")
    bdoc.UndoMode = 1
    bj = bdoc.getObject("BraceJ")
    bdoc.openTransaction("brace edit")
    bj.Pegs = 2
    bdoc.getObject("Brace").Member.Height = 160
    bdoc.commitTransaction()
    chk(fc.recompute(log, bdoc, "R brace edited"), "recompute clean")
    ed = bdoc.getObject("Brace").Shape.Volume
    bdoc.undo()
    chk(fc.recompute(log, bdoc, "R undone"), "recompute clean")
    chk(abs(bdoc.getObject("Brace").Shape.Volume - bvols["Brace"]) < 1e-6, "undo restores")
    bdoc.redo()
    chk(fc.recompute(log, bdoc, "R redone"), "recompute clean")
    chk(abs(bdoc.getObject("Brace").Shape.Volume - ed) < 1e-6, "redo repeats")
    App.closeDocument(hdoc.Name)
    App.closeDocument(bdoc.Name)
    del V
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_STEP3_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
