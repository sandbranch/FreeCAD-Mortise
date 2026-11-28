"""Headless FreeCAD tests for the Mortise document objects.

Run (one FreeCAD at a time, memory capped):
  tests/run_freecad_tests.sh            (runs this and the GUI test)
or directly:
  flatpak run --command=FreeCADCmd org.freecad.FreeCAD tests/fc_headless_test.py
Log: tests/out/fc_headless_test.txt, success marker MORTISE_HEADLESS_OK
(FreeCADCmd exits 0 even on exceptions).

Sections
  A  the spike's 12-step post-and-beam scenario (moves, rotations, section
     changes, oblique entry, blind, tenon end swap, translation, offsets and
     housing, save/close/reopen, undo/redo)
  B  frame: two posts, girt with tenons on both ends, blind tie from a
     second face; edits; negative case (axis misses the post)
  C  Member is App::FeaturePython with no Shape
  D  joint deletion and undo/redo of it
  E  relinking a joint to another timber, and undo of the relink
  F  a joint missing from Joints is still used and reported; repair
  G  conflicts: two tenons meeting inside a post are reported, and the
     reported overlap is real (OCCT); blind tenons that clear do not warn
  H  two tenons on one member end: clear error
  I  delete_timber; no Placement drift for a joint-less timber
  J  Spreadsheet-driven member through an expression
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_headless_test.txt")


def main():
    fc.use_package()
    fc.pin_legacy()
    import FreeCAD as App
    from freecad.mortise import core, features, shapes

    V = App.Vector
    chk = log.check

    # ------------------------------------------------------------ A
    log("\n== A: post and beam scenario")
    doc = App.newDocument("MortiseA")
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=doc)
    beam = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam", doc=doc)
    joint = features.make_joint(beam, post, label="BeamPost")
    chk([j.Name for j in post.Joints] == ["BeamPost"]
        and [j.Name for j in beam.Joints] == ["BeamPost"],
        "make_joint registered the joint on both timbers")

    state = {"doc": doc, "post": post, "beam": beam, "joint": joint}

    def set_member(t, **kw):
        m = t.Member
        for k, v in kw.items():
            setattr(m, k, v)

    def step(label, post_kw=None, beam_kw=None, joint_kw=None):
        log("\n-- %s" % label)
        d, p, b, j = state["doc"], state["post"], state["beam"], state["joint"]
        if post_kw:
            set_member(p, **post_kw)
        if beam_kw:
            set_member(b, **beam_kw)
        for k, v in (joint_kw or {}).items():
            setattr(j, k, v)
        chk(fc.recompute(log, d, label), "recompute clean (nothing touched/invalid, no cycle)")
        fc.joint_fit(log, label, j, b, p)

    step("1 initial: through tenon, beam end at the post axis")
    step("2a post +100 along the beam axis (beam overlaps)",
         dict(Start=V(100, 0, 0), End=V(100, 0, 3000)))
    step("2b post to x=-300 (beam end short of the post)",
         dict(Start=V(-300, 0, 0), End=V(-300, 0, 3000)))
    step("3 post sideways y=+20 (mortise off centre)",
         dict(Start=V(-300, 20, 0), End=V(-300, 20, 3000)))
    step("4 beam rotated 90 deg about the post (enters another face)",
         dict(Start=V(0, 0, 0), End=V(0, 0, 3000)),
         dict(Start=V(0, 2000, 2500), End=V(0, 0, 2500)))
    step("5 sections: post 250x250, beam 120x240",
         dict(Width=250, Height=250), dict(Width=120, Height=240))
    step("6 both rotated 30 deg in plan, beam at z=2000",
         dict(Roll=30), dict(Start=V(1732.0508, 1000, 2000), End=V(0, 0, 2000)))
    step("7 post roll back to 0: beam enters 30 deg oblique", dict(Roll=0))
    step("8 blind tenon (still oblique)", joint_kw=dict(Through=False))
    step("9 beam start/end swapped (tenon now on the Start end)",
         beam_kw=dict(Start=V(0, 0, 2000), End=V(1732.0508, 1000, 2000)))
    step("10 both translated by (500,500,-100)",
         dict(Start=V(500, 500, -100), End=V(500, 500, 2900)),
         dict(Start=V(500, 500, 1900), End=V(2232.0508, 1500, 1900)))
    step("10b explicit tenon 40 x 120 x 90, offsets 20 / -30, clearance 15",
         joint_kw=dict(Thickness=40, TenonWidth=120, TenonLength=90,
                       ThicknessOffset=20, WidthOffset=-30, MortiseClearance=15))
    step("10c through again with a 25 mm housing (oblique: breaks out a side)",
         joint_kw=dict(Through=True, ShoulderDepth=25, MortiseClearance=0))
    chk(any(core.HOUSING_BREAKOUT in w for w in post.Warnings),
        "oblique housing wider than the post face is reported: %s" % list(post.Warnings))
    import math
    exp_len = (250 - 25) / math.cos(math.radians(30))
    chk(abs(joint.ActualTenonLength.Value - exp_len) < 1e-6
        and abs(joint.EntryAngle.Value - 30) < 1e-6 and joint.TenonEnd == "Start",
        "ActualTenonLength %.3f == 225/cos30, EntryAngle %.3f, TenonEnd %s"
        % (joint.ActualTenonLength.Value, joint.EntryAngle.Value, joint.TenonEnd))
    step("10d plain shoulder, auto sizes again",
         joint_kw=dict(ShoulderDepth=0, Thickness=0, TenonWidth=0,
                       ThicknessOffset=0, WidthOffset=0))

    log("\n-- 11 save, close, reopen")
    path = os.path.join(fc.OUT, "mortise_headless_A.FCStd")
    vt, vm = beam.Shape.Volume, post.Shape.Volume
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    post, beam, joint = doc.getObject("Post"), doc.getObject("Beam"), doc.getObject("BeamPost")
    state.update(doc=doc, post=post, beam=beam, joint=joint)
    chk(features.is_type(post, features.Timber) and features.is_type(joint, features.Joint)
        and features.is_type(post.Member, features.Member), "proxies restored after reopen")
    chk(abs(beam.Shape.Volume - vt) < 1e-6 and abs(post.Shape.Volume - vm) < 1e-6,
        "reopened shapes match saved (%.1f, %.1f)" % (beam.Shape.Volume, post.Shape.Volume))
    chk(fc.bad_objects(doc) == [], "all objects clean after open: %s" % fc.bad_objects(doc))
    step("11b after reopen: post back to the origin",
         dict(Start=V(0, 0, 0), End=V(0, 0, 3000)),
         dict(Start=V(0, 0, 2000), End=V(1732.0508, 1000, 2000)))

    log("\n-- 12 undo / redo")
    doc.UndoMode = 1
    vt, vm = beam.Shape.Volume, post.Shape.Volume
    before = (V(post.Member.Start), post.Member.Width.Value)
    doc.openTransaction("move post")
    set_member(post, Start=V(0, 30, 0), End=V(0, 30, 3000), Width=300, Height=300)
    doc.commitTransaction()
    fc.recompute(log, doc, "12 moved")
    fc.joint_fit(log, "12 moved", joint, beam, post)
    chk(abs(beam.Shape.Volume - vt) > 1, "the move changed the tenon timber")
    doc.undo()
    chk((V(post.Member.Start), post.Member.Width.Value) == before, "post restored by undo")
    chk(fc.recompute(log, doc, "12 undone"), "recompute clean after undo")
    chk(abs(beam.Shape.Volume - vt) < 1e-6 and abs(post.Shape.Volume - vm) < 1e-6,
        "both timbers back to the pre-move volume")
    fc.joint_fit(log, "12 undone", joint, beam, post)
    doc.redo()
    chk(fc.recompute(log, doc, "12 redone"), "recompute clean after redo")
    fc.joint_fit(log, "12 redone", joint, beam, post)
    log("DAG order:", [o.Name for o in doc.TopologicalSortedObjects])

    # ------------------------------------------------------------ C
    log("\n== C: Member is App::FeaturePython with no Shape")
    m = post.Member
    chk(m.TypeId == "App::FeaturePython" and not hasattr(m, "Shape"),
        "Member TypeId %s, has Shape: %s" % (m.TypeId, hasattr(m, "Shape")))
    chk(abs(m.Length.Value - 3000) < 1e-9, "Member.Length result = %.1f" % m.Length.Value)

    # ------------------------------------------------------------ D
    log("\n== D: delete the joint, undo, redo")
    full_post = shapes.member_box(features.frame_of(post.Member)).Volume
    nominal_beam = shapes.member_box(features.frame_of(beam.Member)).Volume
    doc.openTransaction("delete joint")
    doc.removeObject("BeamPost")
    doc.commitTransaction()
    chk(list(post.Joints) == [] and list(beam.Joints) == [],
        "FreeCAD dropped the deleted joint from both Joints lists")
    chk(fc.recompute(log, doc, "D deleted"), "recompute clean after delete")
    chk(abs(post.Shape.Volume - full_post) < 1e-3 and abs(beam.Shape.Volume - nominal_beam) < 1e-3,
        "post uncut (%.0f) and beam back to nominal length (%.0f)"
        % (post.Shape.Volume, beam.Shape.Volume))
    doc.undo()
    joint = doc.getObject("BeamPost")
    state["joint"] = joint
    chk(joint is not None and [j.Name for j in post.Joints] == ["BeamPost"]
        and [j.Name for j in beam.Joints] == ["BeamPost"], "undo brought joint and links back")
    chk(fc.recompute(log, doc, "D undone"), "recompute clean after undo")
    fc.joint_fit(log, "D undone", joint, beam, post)
    doc.redo()
    chk(doc.getObject("BeamPost") is None and list(post.Joints) == [], "redo deleted it again")
    chk(fc.recompute(log, doc, "D redone"), "recompute clean after redo")
    doc.undo()
    joint = doc.getObject("BeamPost")
    state["joint"] = joint
    fc.recompute(log, doc, "D undone again")

    # ------------------------------------------------------------ E
    log("\n== E: relink the joint to another post")
    post2 = features.make_timber((1732.0508, 1000, 0), (1732.0508, 1000, 3000), 200, 200,
                                 label="Post2", doc=doc)
    beam.Member.End = V(1732.0508 * 1.2, 1200, 2000)  # beam reaches past post 2
    fc.recompute(log, doc, "E post2 added")
    doc.openTransaction("relink")
    joint.MortiseMember = post2.Member
    doc.commitTransaction()
    chk([j.Name for j in post2.Joints] == ["BeamPost"] and list(post.Joints) == [],
        "onChanged moved the joint from Post to Post2 (Post %s, Post2 %s)"
        % ([j.Name for j in post.Joints], [j.Name for j in post2.Joints]))
    chk(fc.recompute(log, doc, "E relinked"), "recompute clean after relink")
    chk(joint.TenonEnd == "End", "tenon now on the beam End (towards Post2)")
    fc.joint_fit(log, "E relinked", joint, beam, post2)
    chk(abs(post.Shape.Volume - shapes.member_box(features.frame_of(post.Member)).Volume) < 1e-3,
        "old post uncut")
    doc.undo()
    chk(joint.MortiseMember == post.Member and [j.Name for j in post.Joints] == ["BeamPost"]
        and list(post2.Joints) == [], "undo restored link and both Joints lists")
    chk(fc.recompute(log, doc, "E undone"), "recompute clean after undo")
    fc.joint_fit(log, "E undone", joint, beam, post)
    doc.redo()
    chk(fc.recompute(log, doc, "E redone") and [j.Name for j in post2.Joints] == ["BeamPost"],
        "redo relinked again")
    doc.undo()
    fc.recompute(log, doc, "E final undo")

    # ------------------------------------------------------------ F
    log("\n== F: joint missing from Joints is still used, reported, repaired")
    post.Joints = []  # bypasses the sync, as a broken file might
    post.touch()
    doc.recompute()
    chk(any("not in Joints" in w for w in post.Warnings),
        "warning recorded: %s" % list(post.Warnings))
    chk(abs(post.Shape.Volume - (shapes.member_box(features.frame_of(post.Member)).Volume
                                 - features.layout_of(joint).expected_void)) < 1e-3,
        "the post is still mortised (derived from Member.InList)")
    n = features.sync_links(doc)
    chk(n == 1 and [j.Name for j in post.Joints] == ["BeamPost"], "sync_links repaired it")
    chk(fc.recompute(log, doc, "F repaired") and list(post.Warnings) == [], "warning cleared")

    # ------------------------------------------------------------ B
    log("\n== B: frame")
    fdoc = App.newDocument("MortiseFrame")
    p1 = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post1", doc=fdoc)
    p2 = features.make_timber((3000, 0, 0), (3000, 0, 3000), 200, 200, label="Post2", doc=fdoc)
    girt = features.make_timber((0, 0, 2400), (3000, 0, 2400), 150, 220, label="Girt", doc=fdoc)
    tie = features.make_timber((0, -2500, 2000), (0, 0, 2000), 150, 200, label="Tie", doc=fdoc)
    j1 = features.make_joint(girt, p1, label="GirtPost1")
    j2 = features.make_joint(girt, p2, label="GirtPost2")
    j3 = features.make_joint(tie, p1, label="TiePost1", Through=False)
    timbers = [p1, p2, girt, tie]
    pairs = [(j1, girt, p1), (j2, girt, p2), (j3, tie, p1)]

    def frame_checks(label):
        log("\n-- %s" % label)
        chk(fc.recompute(log, fdoc, label), "recompute clean")
        sh = {t.Name: t.Shape for t in timbers}
        for nme, s in sh.items():
            chk(s.isValid() and len(s.Solids) == 1, "%s valid single solid" % nme)
        names = list(sh)
        for i in range(len(names)):
            for k in range(i + 1, len(names)):
                v = sh[names[i]].common(sh[names[k]]).Volume
                chk(v < 1e-3, "no interference %s/%s (%.6f)" % (names[i], names[k], v))
        for t in timbers:
            chk(list(t.Warnings) == [], "%s no warnings %s" % (t.Name, list(t.Warnings)))
        for j, tt, mt in pairs:
            fc.joint_fit(log, label + " " + j.Name, j, tt, mt)

    frame_checks("frame as built")
    chk(sorted(j.Name for j in p1.Joints) == ["GirtPost1", "TiePost1"]
        and sorted(j.Name for j in girt.Joints) == ["GirtPost1", "GirtPost2"],
        "one post with two mortises, one girt with tenons at both ends")
    p2.Member.Start, p2.Member.End = V(3600, 0, 0), V(3600, 0, 3000)
    frame_checks("post 2 moved 600 out along the girt (girt NOT edited)")
    log("\n-- negative: post 2 moved 300 sideways, the girt axis misses it")
    p2.Member.Start, p2.Member.End = V(3600, 300, 0), V(3600, 300, 3000)
    fdoc.recompute()
    bad = dict(fc.bad_objects(fdoc))
    log("   invalid/touched:", bad)
    chk("Invalid" in bad.get("GirtPost2", []), "the joint reports the error (Invalid)")
    girt.Member.End = V(3600, 300, 2400)
    frame_checks("girt end moved onto post 2: errors clear, girt skewed in plan")
    p1.Member.Width = p1.Member.Height = 260
    girt.Member.Start, girt.Member.End = V(0, 0, 2600), V(3600, 300, 2600)
    girt.Member.Height = 250
    frame_checks("post 1 260x260, girt raised to 2600 and deepened to 250")
    tie.Member.Start = V(-1500, -2500, 2000)
    frame_checks("tie swung 31 deg in plan (oblique into post 1)")
    j2.ShoulderDepth = 20
    j1.ThicknessOffset = 25
    frame_checks("girt housed 20 mm into post 2, girt tenon at post 1 offset 25")
    fpath = os.path.join(fc.OUT, "mortise_headless_frame.FCStd")
    fdoc.saveAs(fpath)

    # ------------------------------------------------------------ G
    log("\n== G: two tenons meeting inside one post")
    tie.Member.Start, tie.Member.End = V(0, -2500, 2600), V(0, 0, 2600)
    j3.Through = True
    fdoc.recompute()
    w = list(p1.Warnings)
    log("   Post1 warnings:", w)
    chk(any("collide" in x and "GirtPost1" in x and "TiePost1" in x for x in w),
        "post reports the colliding tenons")
    chk(fc.bad_objects(fdoc) == [], "still recomputes (reported, not an error)")
    v = girt.Shape.common(tie.Shape).Volume
    chk(v > 1.0, "OCCT confirms the reported collision is real (girt/tie overlap %.0f mm^3)" % v)
    log("-- opposite blind tenons that clear each other")
    # put both at the same height from opposite faces of post 1
    tie.Member.Start, tie.Member.End = V(-2500, 0, 2600), V(0, 0, 2600)
    j1.Through, j1.TenonLength, j1.ThicknessOffset = False, 100, 0
    j3.Through, j3.TenonLength = False, 100
    fdoc.recompute()
    chk(list(p1.Warnings) == [] and fc.bad_objects(fdoc) == [],
        "two 100 mm blind tenons in a 260 post from opposite faces: no warning %s"
        % list(p1.Warnings))
    chk(girt.Shape.common(tie.Shape).Volume < 1e-3, "and no overlap")
    j3.TenonLength = 170
    fdoc.recompute()
    chk(any("collide" in x for x in p1.Warnings), "lengthened to 170: collision reported")
    chk(girt.Shape.common(tie.Shape).Volume > 1.0, "and real")
    j3.TenonLength = 100
    fdoc.recompute()

    # ------------------------------------------------------------ H
    log("\n== H: two tenons on one member end")
    extra = features.make_timber((-300, -300, 2600), (-300, 300, 2600), 200, 200,
                                 label="Extra", doc=fdoc)
    girt.Member.Start = V(-500, 0, 2600)
    jx = features.make_joint(girt, extra, label="GirtExtra")
    fdoc.recompute()
    log("   girt state", girt.State, "| GirtExtra state", jx.State)
    try:
        log("   girt status:", girt.getStatusString())
    except Exception as e:
        log("   (no getStatusString: %s)" % e)
    chk("Invalid" in girt.State or "Error" in girt.State,
        "girt with two tenons on its Start end is an error, not a silent mess")
    fdoc.removeObject(jx.Name)
    girt.Member.Start = V(0, 0, 2600)
    fdoc.recompute()
    chk("Invalid" not in girt.State, "clears when the extra joint goes")

    # ------------------------------------------------------------ I
    log("\n== I: delete_timber, placement")
    features.delete_timber(extra)
    chk(fdoc.getObject("Extra") is None and fdoc.getObject("ExtraMember") is None,
        "delete_timber removed timber and member")
    features.delete_timber(tie)
    chk(fdoc.getObject("TiePost1") is None and [j.Name for j in p1.Joints] == ["GirtPost1"],
        "deleting the tie removed its joint and unlisted it from post 1")
    chk(fc.recompute(log, fdoc, "I after deletes"), "recompute clean")
    lone = features.make_timber((5000, 5000, 100), (6000, 5000, 100), 100, 80,
                                label="Lone", doc=fdoc)
    fdoc.recompute()
    bb = lone.Shape.BoundBox
    chk(abs(bb.XMin - 5000) < 1e-6 and abs(bb.YMin - 4950) < 1e-6 and abs(bb.ZMin - 60) < 1e-6,
        "joint-less timber drawn where its member is (no Placement jump): %s" % bb)

    # ------------------------------------------------------------ J
    log("\n== J: spreadsheet drives a member")
    sdoc = App.newDocument("MortiseSheet")
    sheet = sdoc.addObject("Spreadsheet::Sheet", "Sheet")
    sheet.set("A1", "0")
    sheet.setAlias("A1", "postx")
    sp = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=sdoc)
    sb = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam", doc=sdoc)
    sj = features.make_joint(sb, sp, label="J")
    sp.Member.setExpression(".Start.x", "Sheet.postx")
    sp.Member.setExpression(".End.x", "Sheet.postx")
    chk(fc.recompute(log, sdoc, "J initial"), "recompute clean")
    for x in ("-250", "120"):
        sheet.set("A1", x)
        chk(fc.recompute(log, sdoc, "J postx=" + x), "recompute clean, postx=" + x)
        chk(abs(sp.Member.Start.x - float(x)) < 1e-9, "post followed the sheet")
        fc.joint_fit(log, "J postx=" + x, sj, sb, sp)

    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_HEADLESS_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
