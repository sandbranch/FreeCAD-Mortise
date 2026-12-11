"""GUI test: register the workbench, drive the commands and task panels
programmatically, check undo/redo, write screenshots.

Run under Xvfb (offscreen Qt has no OpenGL in the Flatpak):
  tests/run_freecad_tests.sh gui
Log: tests/out/fc_gui_test.txt, success marker MORTISE_GUI_OK.
Images: tests/out/mortise_frame_iso.png, tests/out/mortise_frame_detail.png
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402
from fc_shots import shoot  # noqa: E402

log = fc.Log("fc_gui_test.txt")


def setup():
    fc.use_package()
    fc.pin_legacy()
    import FreeCAD as App
    import FreeCADGui as Gui
    import freecad.mortise.init_gui  # noqa: F401  registers the workbench

    log("GuiUp", App.GuiUp)
    Gui.activateWorkbench("MortiseWorkbench")
    log("workbench", Gui.activeWorkbench().name())


def run():
    import FreeCAD as App
    import FreeCADGui as Gui
    from PySide import QtGui

    from freecad.mortise import features, taskpanels

    V = App.Vector
    chk = log.check
    mw = Gui.getMainWindow()
    mw.resize(1600, 1100)
    mw.showMaximized()

    # safety net: a modal dialog would hang the test; reject and log it
    from PySide import QtCore

    def kill_modal():
        w = QtGui.QApplication.activeModalWidget()
        if w is not None:
            log("   !! modal dialog appeared and was rejected:", w.windowTitle())
            log.failures.append("unexpected modal dialog " + w.windowTitle())
            w.reject()
    guard = QtCore.QTimer()
    guard.timeout.connect(kill_modal)
    guard.start(500)

    doc = App.newDocument("MortiseGui")
    doc.UndoMode = 1
    Gui.updateGui()

    def tb(name):
        return [o for o in doc.Objects if features.is_type(o, features.Timber)
                and o.Label == name]

    # ---------------------------------------------------- New timber
    log("\n== New timber from a selected line")
    line = doc.addObject("Part::Line", "PostLine")
    line.X1, line.Y1, line.Z1 = 0, 0, 0
    line.X2, line.Y2, line.Z2 = 0, 0, 2800
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, line.Name, "Edge1")
    chk(Gui.Command.get("Mortise_NewTimber").isActive(), "New timber is active")
    Gui.runCommand("Mortise_NewTimber")
    Gui.updateGui()
    p = taskpanels.ACTIVE
    chk(isinstance(p, taskpanels.TimberPanel), "timber task panel open")
    chk(V(*[s.value() for s in p.end]) == V(0, 0, 2800), "end prefilled from the edge")
    p.width.setValue(200)
    p.height.setValue(200)
    Gui.updateGui()
    chk(abs(p.timber.Shape.BoundBox.XLength - 200) < 1e-6, "live preview follows the width field")
    p.name.setText("Post1")
    p.accept()
    Gui.updateGui()
    post1 = tb("Post1")[0]
    chk(taskpanels.ACTIVE is None and not Gui.Control.activeDialog(), "panel closed")
    chk(post1.Member.End == V(0, 0, 2800) and post1.Member.Width.Value == 200,
        "Post1 from the line, 200 wide")
    line.ViewObject.Visibility = False

    log("\n== New timber from two selected vertices")
    pts = doc.addObject("Part::Line", "PostLine2")
    pts.X1, pts.Y1, pts.Z1 = 3000, 0, 0
    pts.X2, pts.Y2, pts.Z2 = 3000, 0, 2800
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, pts.Name, "Vertex1")
    Gui.Selection.addSelection(doc.Name, pts.Name, "Vertex2")
    Gui.runCommand("Mortise_NewTimber")
    p = taskpanels.ACTIVE
    chk(V(*[s.value() for s in p.start]) == V(3000, 0, 0)
        and V(*[s.value() for s in p.end]) == V(3000, 0, 2800), "start/end from the vertices")
    p.width.setValue(200)
    p.height.setValue(200)
    p.name.setText("Post2")
    p.accept()
    pts.ViewObject.Visibility = False

    log("\n== New timber from points picked in the 3D view")
    Gui.Selection.clearSelection()
    Gui.runCommand("Mortise_NewTimber")
    p = taskpanels.ACTIVE
    # picking itself is a mouse click; drive the handler it calls
    p.set_point("start", V(-100, 0, 2300))
    p.set_point("end", V(3100, 0, 2300))
    p.width.setValue(150)
    p.height.setValue(220)
    p.name.setText("Girt")
    p.accept()
    girt = tb("Girt")[0]
    chk(girt.Member.Start == V(-100, 0, 2300), "girt from picked points")

    log("\n== New timber, cancelled")
    n_before = len(doc.Objects)
    Gui.runCommand("Mortise_NewTimber")
    taskpanels.ACTIVE.reject()
    doc.recompute()
    chk(len(doc.Objects) == n_before, "cancel left no objects behind (%d)" % len(doc.Objects))

    Gui.runCommand("Mortise_NewTimber")
    p = taskpanels.ACTIVE
    p.set_point("start", V(0, -2200, 1900))
    p.set_point("end", V(0, 0, 1900))
    p.width.setValue(150)
    p.height.setValue(180)
    p.name.setText("Tie")
    p.accept()
    tie = tb("Tie")[0]
    post2 = tb("Post2")[0]
    chk(fc.recompute(log, doc, "four timbers"), "clean")
    chk(doc.UndoNames[:1] == ["New timber"], "undo stack: %s" % doc.UndoNames)

    # ------------------------------------------------- Mortise and tenon
    log("\n== Mortise and tenon: girt into post 1 (tenon first)")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(girt)
    Gui.Selection.addSelection(post1)
    chk(Gui.Command.get("Mortise_MortiseTenon").isActive(), "command active with two timbers")
    full_post1 = post1.Shape.Volume
    Gui.runCommand("Mortise_MortiseTenon")
    Gui.updateGui()
    p = taskpanels.ACTIVE
    chk(isinstance(p, taskpanels.JointPanel), "joint task panel open")
    j1 = p.joint
    chk(j1.TenonMember == girt.Member and j1.MortiseMember == post1.Member,
        "tenon = first selected (girt)")
    chk(post1.Shape.Volume < full_post1 - 1, "live preview: post 1 already mortised")
    p.fields["Thickness"].setValue(40)
    Gui.updateGui()
    chk(abs(j1.ActualThickness.Value - 40) < 1e-9, "thickness field drives the joint")
    log("   panel status:", p.status.text())
    j1.Label = "GirtPost1"
    p.accept()
    fc.joint_fit(log, "GirtPost1", j1, girt, post1)

    log("\n== Mortise and tenon, cancelled")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(girt)
    Gui.Selection.addSelection(post2)
    v_post2 = post2.Shape.Volume
    Gui.runCommand("Mortise_MortiseTenon")
    taskpanels.ACTIVE.reject()
    chk(fc.recompute(log, doc, "cancelled joint"), "clean after cancel")
    chk(abs(post2.Shape.Volume - v_post2) < 1e-6 and len(girt.Joints) == 1,
        "cancel removed the joint and its links")

    log("\n== Mortise and tenon: girt into post 2, swapped then swapped back")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(post2)  # wrong order on purpose
    Gui.Selection.addSelection(girt)
    Gui.runCommand("Mortise_MortiseTenon")
    p = taskpanels.ACTIVE
    j2 = p.joint
    log("   wrong-order status:", p.status.text())
    p.do_swap()
    chk(j2.TenonMember == girt.Member and "Invalid" not in j2.State, "swap fixed the roles")
    p.fields["ShoulderDepth"].setValue(15)
    j2.Label = "GirtPost2"
    p.accept()
    fc.joint_fit(log, "GirtPost2", j2, girt, post2)

    log("\n== Mortise and tenon: blind tie into post 1")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(tie)
    Gui.Selection.addSelection(post1)
    Gui.runCommand("Mortise_MortiseTenon")
    p = taskpanels.ACTIVE
    j3 = p.joint
    p.through.setChecked(False)
    p.fields["TenonLength"].setValue(120)
    j3.Label = "TiePost1"
    p.accept()
    chk(fc.recompute(log, doc, "frame"), "frame clean")
    fc.joint_fit(log, "TiePost1", j3, tie, post1)
    chk(doc.UndoNames[:3] == ["Mortise and tenon"] * 3, "one undo step per joint: %s"
        % doc.UndoNames[:4])

    log("\n== edit a joint by setEdit (double click)")
    Gui.ActiveDocument.setEdit(j3.Name)
    Gui.updateGui()
    p = taskpanels.ACTIVE
    chk(isinstance(p, taskpanels.JointPanel) and p.joint == j3 and p.editing,
        "edit panel open for TiePost1")
    p.fields["TenonLength"].setValue(100)
    p.accept()
    chk(abs(j3.ActualTenonLength.Value - 100) < 1e-9 and doc.UndoNames[0] == "Edit joint",
        "edited, undo step 'Edit joint'")
    chk(Gui.ActiveDocument.getInEdit() is None, "edit mode left")

    log("\n== undo / redo through the commands' transactions")
    vol = {t.Label: t.Shape.Volume for t in (post1, post2, girt, tie)}
    j3_name = j3.Name
    doc.undo()  # edit joint
    doc.recompute()
    chk(abs(j3.ActualTenonLength.Value - 120) < 1e-9, "undo edit: tenon back to 120")
    doc.undo()  # TiePost1
    doc.recompute()
    chk(doc.getObject(j3_name) is None and [j.Label for j in post1.Joints] == ["GirtPost1"],
        "undo removed TiePost1 and unlisted it")
    chk(fc.recompute(log, doc, "undone"), "clean")
    doc.redo()
    doc.redo()
    doc.recompute()
    chk(fc.recompute(log, doc, "redone"), "clean after redo")
    chk(all(abs(t.Shape.Volume - vol[t.Label]) < 1e-6 for t in (post1, post2, girt, tie)),
        "volumes identical after undo x2 / redo x2")
    j3 = [o for o in doc.Objects if o.Label == "TiePost1"][0]

    log("\n== tree")
    kids = [o.Label for o in post1.ViewObject.claimChildren()]
    gk = [o.Label for o in girt.ViewObject.claimChildren()]
    log("   Post1 children:", kids, "| Girt children:", gk)
    chk(kids == ["Post1 member"], "post claims only its member")
    chk(gk == ["Girt member", "GirtPost1", "GirtPost2"], "girt claims member and its tenon joints")

    log("\n== conflict shown in the panel")
    Gui.ActiveDocument.setEdit(j3.Name)
    p = taskpanels.ACTIVE
    tie.Member.Start, tie.Member.End = V(0, -2200, 2300), V(0, 0, 2300)  # same height as girt
    p.through.setChecked(True)
    Gui.updateGui()
    log("   status:", p.status.text())
    chk("collide" in p.status.text(), "panel shows the colliding tenons")
    p.reject()
    chk(abs(tie.Member.Start.z - 1900) < 1e-9 and j3.Through is False,
        "Cancel aborted everything done while the panel was open")
    chk(fc.recompute(log, doc, "conflict cancelled") and list(post1.Warnings) == [],
        "back to clean: %s" % list(post1.Warnings))

    # ------------------------------------------------- screenshots
    log("\n== screenshots")
    for _ in range(5):
        Gui.updateGui()
    for t in (post1, post2, girt, tie):
        t.ViewObject.DisplayMode = "Flat Lines"
    view = Gui.ActiveDocument.ActiveView
    view.setCameraType("Orthographic")
    view.viewIsometric()
    for _ in range(3):
        Gui.updateGui()
        view.fitAll()
    iso = os.path.join(fc.OUT, "mortise_frame_iso.png")
    view.saveImage(iso, 1600, 1100, "White")
    log("saved", iso)
    # detail: post 1 alone, from the girt side, to see the mortises
    for t in (post2, girt, tie):
        t.ViewObject.Visibility = False
    view.setCameraOrientation(App.Rotation(V(0, 0, 1), 30).multiply(
        App.Rotation(V(1, 0, 0), 70)).Q)
    for _ in range(3):
        Gui.updateGui()
        view.fitAll()
    det = os.path.join(fc.OUT, "mortise_post1_detail.png")
    view.saveImage(det, 1000, 1100, "White")
    log("saved", det)
    for t in (post2, girt, tie):
        t.ViewObject.Visibility = True

    log("\n== delete a timber from the GUI (Std_Delete -> onDelete)")
    Gui.Selection.clearSelection()
    tie_name = tie.Name
    Gui.Selection.addSelection(tie)
    Gui.runCommand("Std_Delete")
    Gui.updateGui()
    chk(doc.getObject(tie_name) is None
        and not [o for o in doc.Objects if o.Label in ("Tie member", "TiePost1")],
        "tie, its member and its joint are gone")
    chk([j.Label for j in post1.Joints] == ["GirtPost1"], "post 1 lists only GirtPost1")
    chk(fc.recompute(log, doc, "after delete"), "clean")
    path = os.path.join(fc.OUT, "mortise_gui.FCStd")
    doc.saveAs(path)
    run_joints(chk)
    run_step3(chk)
    run_tying(chk)
    run_step4(chk)
    run_cruck(chk)
    run_german(chk)
    run_wagoya(chk)
    run_square_rule(chk)
    run_english_barn(chk)
    run_dutch_barn(chk)
    run_reciprocal(chk)
    run_cape(chk)
    run_chinese(chk)
    run_lanna(chk)
    run_edit_frame(chk)
    run_new_frame(chk)
    run_hodgson(chk)
    run_modular(chk)
    guard.stop()


def run_joints(chk):
    """Step 2: the Joint command detects how two timbers meet and offers
    only the joint types that fit; the panel switches type and rebuilds its
    rows; one screenshot per joint type (assembled and exploded)."""
    import FreeCAD as App
    import FreeCADGui as Gui
    import Part

    from freecad.mortise import core, features, taskpanels

    V = App.Vector
    log("\n== Joint command: type offered per topology")
    doc = App.newDocument("MortiseGuiJoints")
    doc.UndoMode = 1
    mk = features.make_timber
    post = mk((0, 0, 0), (0, 0, 2400), 200, 200, label="Post", doc=doc)
    beam = mk((1500, 0, 1800), (0, 0, 1800), 150, 200, label="Beam", doc=doc)
    ppost = mk((0, 2500, 0), (0, 2500, 2400), 200, 200, label="PegPost", doc=doc)
    pbeam = mk((1500, 2500, 1800), (0, 2500, 1800), 150, 200, label="PegBeam", doc=doc)
    xa = mk((3000, -800, 0), (4600, -800, 0), 150, 200, label="CrossA", doc=doc)
    xb = mk((3800, -1600, 0), (3800, 0, 0), 150, 200, label="CrossB", doc=doc)
    la = mk((3000, 1500, 0), (4400, 1500, 0), 150, 200, label="CornerA", doc=doc)
    lb = mk((3000, 2900, 0), (3000, 1500, 0), 150, 200, label="CornerB", doc=doc)
    sa = mk((6000, 0, 0), (7300, 0, 0), 150, 200, label="ScarfL", doc=doc)
    sb = mk((7300, 0, 0), (8600, 0, 0), 150, 200, label="ScarfR", doc=doc)
    par = mk((6000, 600, 0), (8600, 600, 0), 150, 200, label="Parallel", doc=doc)
    doc.recompute()

    def select(*ts):
        Gui.Selection.clearSelection()
        for t in ts:
            Gui.Selection.addSelection(t)
        Gui.updateGui()

    select(post, beam)   # side member first: the command orders them itself
    chk(Gui.Command.get("Mortise_Joint").isActive(), "Joint command active")
    Gui.runCommand("Mortise_Joint")
    Gui.updateGui()
    p = taskpanels.ACTIVE
    j = p.joint
    chk(p.type_names() == ["MortiseTenon", "TuskTenon", "HalfLap", "BraceTenon",
                           "Cog", "LappedDovetail", "NotchedLap", "CompoundBrace",
                           "Birdsmouth", "Trench", "WedgedHalfDovetail", "StepLap",
                           "DropInPocket", "HousedDovetail", "DovetailHalfLap",
                           "DovetailBraceLap", "EndHousing"],
        "end to side offers %s" % p.type_names())
    chk(j.TenonMember == beam.Member, "the beam (end) was made the tenon member")
    chk("end to side" in p.kind.text(), "panel names the topology: %s" % p.kind.text())
    p.set_type("TuskTenon")
    Gui.updateGui()
    chk(j.JointType == "TuskTenon" and "TuskProjection" in p.fields
        and "TenonLength" not in p.fields, "type switch rebuilt the rows (%s)"
        % sorted(p.fields))
    chk(j.LooseParts == 1 and j.ViewObject.Visibility, "the wedge is shown")
    p.fields["TuskProjection"].setValue(150)
    p.combos["WedgeThrough"].setCurrentIndex(1)
    Gui.updateGui()
    chk(j.WedgeThrough == "Width", "wedge direction combo drives the joint")
    log("   status:", p.status.text())
    j.Label = "Tusk"
    p.accept()
    chk(doc.UndoNames[0] == "New joint", "one undo step 'New joint': %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "tusk"), "clean")

    select(pbeam, ppost)
    Gui.runCommand("Mortise_MortiseTenon")
    p = taskpanels.ACTIVE
    chk(p.joint.JointType == "MortiseTenon" and "Pegs" in p.fields, "pegs offered on the M&T")
    p.fields["TenonWidth"].setValue(170)
    p.fields["Pegs"].setValue(2)
    p.fields["PegDiameter"].setValue(22)
    Gui.updateGui()
    chk(p.joint.LooseParts == 2, "two pegs built")
    p.joint.Label = "Pegged"
    p.accept()
    pegged = p.joint

    select(xa, xb)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    chk(p.type_names() == ["HalfLap", "Cog", "LappedDovetail", "Birdsmouth", "Trench",
                         "Butt", "StepLap", "EndHousing"]
        and p.joint.JointType == "HalfLap",
        "crossing offers %s, a level crossing picks the half lap" % p.type_names())
    chk("cross lap" in p.status.text().lower(), "status: %s" % p.status.text())
    p.joint.Label = "CrossLap"
    p.accept()

    select(la, lb)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    chk(p.type_names() == ["HalfLap", "Trench", "Butt", "TongueFork", "EndHousing"],
        "corner offers only %s" % p.type_names())
    p.checks["LapFlip"].setChecked(True)
    Gui.updateGui()
    chk(p.joint.LapFlip and p.joint.Variant == "end lap", "end lap, flipped")
    p.joint.Label = "EndLap"
    p.accept()

    select(sa, sb)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    chk(p.type_names() == ["Scarf", "HalvedScarf", "BridleScarf", "KamaTsugi",
                             "OkkakeDaisen", "SplinedScarf"]
        and p.joint.JointType == "Scarf",
        "collinear offers %s, the placeholder tradition picks the splayed scarf"
        % p.type_names())
    p.fields["Pegs"].setValue(4)
    p.joint.Label = "Scarf"
    p.accept()
    scarf = p.joint

    n_before = len(doc.Objects)
    select(sa, par)
    Gui.runCommand("Mortise_Joint")
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None and len(doc.Objects) == n_before,
        "parallel timbers: no panel, no joint")

    log("\n== edit the scarf, switch its splay plane, cancel restores")
    Gui.ActiveDocument.setEdit(scarf.Name)
    p = taskpanels.ACTIVE
    v0 = sa.Shape.Volume
    p.combos["ScarfPlane"].setCurrentIndex(1)
    Gui.updateGui()
    chk(scarf.ScarfPlane == "Width", "combo drove the scarf")
    p.reject()
    chk(scarf.ScarfPlane == "Height" and abs(sa.Shape.Volume - v0) < 1e-6, "cancel restored it")
    chk(fc.recompute(log, doc, "all joints"), "clean")
    timbers = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    for i in range(len(timbers)):
        for k in range(i + 1, len(timbers)):
            v = timbers[i].Shape.common(timbers[k].Shape).Volume
            if v > 1e-3:
                chk(False, "interference %s/%s %.3f" % (timbers[i].Label, timbers[k].Label, v))
    chk(all(not t.Warnings for t in timbers), "no warnings")
    doc.saveAs(os.path.join(fc.OUT, "mortise_gui_joints.FCStd"))

    log("\n== screenshots per joint type (assembled, and exploded beside it)")
    tusk = doc.getObject("Tusk") or [o for o in doc.Objects if o.Label == "Tusk"][0]
    cross = [o for o in doc.Objects if o.Label == "CrossLap"][0]
    endlap = [o for o in doc.Objects if o.Label == "EndLap"][0]
    # (name, joint, a, b, explode vector, camera direction, crop half size)
    shots = [("tusk_tenon", tusk, beam, post, V(1, 0, 0) * 260, V(1, 0.7, -0.45), 420),
             ("drawbore_pegs", pegged, pbeam, ppost, V(1, 0, 0) * 260, V(-0.6, 1, -0.5), 380),
             ("cross_lap", cross, xa, xb, V(0, 0, 1) * -200, V(-1, 0.8, -0.9), 420),
             ("end_lap", endlap, la, lb, V(0, 0, 1) * -200, V(-1, 0.8, -0.9), 420),
             ("scarf", scarf, sa, sb, V(0, 0, 1) * -170, V(0.35, 1, -0.35), 650)]
    vdoc = App.newDocument("Shots")
    for name, joint, a, b, explode, vdir, half in shots:
        for o in list(vdoc.Objects):
            vdoc.removeObject(o.Name)
        c = joint.Shape.BoundBox.Center   # loose parts, else the tenon / lap zone
        crop = Part.makeBox(2 * half, 2 * half, 2 * half, c - V(half, half, half))
        up = V(0, 0, 1)
        side = vdir.cross(up)
        side = side.normalize() * (2.6 * half) if side.Length > 1e-9 else V(2.6 * half, 0, 0)
        loose = joint.Shape if joint.LooseParts else None
        parts = [("A", a.Shape, V()), ("B", b.Shape, V())]
        if loose is not None:
            parts.append(("Loose", loose, V()))
        parts += [("Ax", a.Shape, side - explode), ("Bx", b.Shape, side)]
        if loose is not None:
            parts.append(("Lx", loose, side + explode * 0.6))
        for nm, shp, off in parts:
            s = shp if nm.startswith("L") else shp.common(crop)
            s = s.copy()
            s.translate(off)
            o = vdoc.addObject("Part::Feature", nm)
            o.Shape = s
            vo = o.ViewObject
            vo.DisplayMode = "Flat Lines"
            vo.ShapeColor = (0.45, 0.28, 0.14) if nm.startswith("L") else (
                (0.82, 0.66, 0.44) if nm.startswith("A") else (0.93, 0.83, 0.64))
        vdoc.recompute()
        view = Gui.getDocument(vdoc.Name).ActiveView
        view.setCameraType("Orthographic")
        view.setViewDirection((vdir.x, vdir.y, vdir.z))
        for _ in range(3):
            Gui.updateGui()
            view.fitAll()
        out = os.path.join(fc.OUT, "joint_%s.png" % name)
        view.saveImage(out, 1400, 900, "White")
        log("saved", out)
        chk(os.path.getsize(out) > 10000, "screenshot %s written" % name)
    del Part, core


def run_step3(chk):
    """Step 3: the tradition row in the joint panel, the document tradition
    command, the Joint command picking the brace and the tradition's
    scarf, and screenshots of the new types."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import commands, features, taskpanels, traditions

    V = App.Vector
    TRADA, LEGACY = traditions.TRADA.name, traditions.LEGACY
    log("\n== Step 3: traditions in the GUI, brace and halved scarf")
    doc = App.newDocument("MortiseGuiStep3")
    doc.UndoMode = 1
    commands.apply_tradition(doc, TRADA)
    log("   undo names after setting only the document default:", doc.UndoNames)
    chk(features.default_tradition(doc) == TRADA, "tradition command sets the document default")
    mk = features.make_timber
    post = mk((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=doc)
    brace = mk((800, 0, 1500), (0, 0, 2300), 100, 150, label="Brace", doc=doc)
    sa = mk((2000, 0, 0), (3300, 0, 0), 150, 200, label="PlateL", doc=doc)
    sb = mk((3300, 0, 0), (4800, 0, 0), 150, 200, label="PlateR", doc=doc)
    ea = mk((2000, 1500, 0), (3300, 1500, 0), 150, 200, label="EdgeL", doc=doc)
    eb = mk((3300, 1500, 0), (4800, 1500, 0), 150, 200, label="EdgeR", doc=doc)
    apost = mk((0, 3000, 0), (0, 3000, 2000), 200, 200, label="TestPost", doc=doc)
    abeam = mk((1500, 3000, 1000), (0, 3000, 1000), 100, 150, label="TestBeam", doc=doc)
    doc.recompute()

    def select(*ts):
        Gui.Selection.clearSelection()
        for t in ts:
            Gui.Selection.addSelection(t)
        Gui.updateGui()

    select(post, brace)
    Gui.runCommand("Mortise_Joint")
    Gui.updateGui()
    p = taskpanels.ACTIVE
    j = p.joint
    chk(j.JointType == "BraceTenon" and j.TenonMember == brace.Member,
        "an oblique end gets the brace tenon, the brace as tenon member (%s)" % j.JointType)
    chk(j.Tradition == TRADA and "Tradition" in p.combos,
        "the joint starts on the document tradition, shown as a combo")
    chk("TenonDepth" in p.fields and "PlainPinned" in p.checks, "brace rows %s" % sorted(p.fields))
    p.fields["Pegs"].setValue(2)
    Gui.updateGui()
    chk(abs(j.ActualThickness.Value - 38) < 1e-9, "TRADA tenon 38 mm")
    p.combos["Tradition"].setCurrentIndex(list(traditions.NAMES).index(LEGACY))
    Gui.updateGui()
    chk(j.Tradition == LEGACY and abs(j.ActualThickness.Value - 100 / 3) < 1e-6,
        "tradition combo drives the joint (thickness now %.2f)" % j.ActualThickness.Value)
    p.combos["Tradition"].setCurrentIndex(list(traditions.NAMES).index(TRADA))
    Gui.updateGui()
    chk("Drying" in p.status.text(), "status shows the drying note: %s" % p.status.text())
    j.Label = "BraceJoint"
    p.accept()
    bj = j

    select(sa, sb)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    chk(p.joint.JointType == "HalvedScarf", "TRADA document: collinear gets the halved scarf")
    chk("ScarfEnds" in p.combos and "BladeLength" in p.fields, "halved scarf rows")
    p.combos["ScarfPlane"].setCurrentIndex(1)       # Width: face-halved
    p.fields["Pegs"].setValue(4)
    Gui.updateGui()
    chk(p.joint.Variant == "face-halved and bladed scarf", "variant %s" % p.joint.Variant)
    p.joint.Label = "FaceHalved"
    p.accept()
    fj = p.joint

    select(ea, eb)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    p.fields["Pegs"].setValue(3)
    Gui.updateGui()
    chk(p.joint.Variant == "edge-halved scarf with bridled abutments", "variant %s" % p.joint.Variant)
    p.joint.Label = "EdgeHalved"
    p.accept()
    ej = p.joint

    aj = features.make_joint(abeam, apost, label="AIII1", doc=doc, Through=False, Pegs=1)
    chk(fc.recompute(log, doc, "step3 gui"), "clean")
    timbers = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(all(not t.Warnings for t in timbers), "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in timbers if t.Warnings])
    n = len([o for o in doc.Objects if features.is_type(o, features.Joint)])
    changed = commands.apply_tradition(doc, LEGACY, joints_too=True)
    chk(len(changed) == n, "tradition command can switch every joint (%d)" % len(changed))
    doc.undo()
    chk(all(o.Tradition == TRADA for o in doc.Objects if features.is_type(o, features.Joint)),
        "and undo switches them back")
    doc.recompute()
    doc.saveAs(os.path.join(fc.OUT, "mortise_gui_step3.FCStd"))

    log("\n== step 3 screenshots")
    from fc_shots import step3_shots
    for out in step3_shots(doc):
        chk(os.path.getsize(out) > 5000, "screenshot %s written" % os.path.basename(out))


def run_tying(chk):
    """Tie beam over plate (Joint command picks the cog), the jowl post and
    the English tying joint command, plus their screenshots."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import commands, features, taskpanels, traditions

    TRADA = traditions.TRADA.name
    log("\n== Tie laps, jowl post, English tying joint")
    doc = App.newDocument("MortiseGuiTying")
    doc.UndoMode = 1
    commands.apply_tradition(doc, TRADA)
    mk = features.make_timber
    plate = mk((0, -1500, 2900), (0, 1500, 2900), 200, 200, label="Plate", doc=doc)
    tie = mk((-400, 0, 3075), (3000, 0, 3075), 200, 250, label="Tie", doc=doc)
    post = mk((0, 0, 0), (0, 0, 2950), 200, 200, label="Post", doc=doc,
              jowl={"Size": 120})
    cplate = mk((0, 2500, 2900), (0, 4500, 2900), 200, 200, label="CogPlate", doc=doc)
    ctie = mk((-400, 3500, 3075), (2000, 3500, 3075), 200, 250, label="CogTie", doc=doc)
    dplate = mk((0, 5500, 2900), (0, 7500, 2900), 200, 200, label="DovePlate", doc=doc)
    dtie = mk((-400, 6500, 3075), (2000, 6500, 3075), 200, 250, label="DoveTie", doc=doc)
    bl = mk((0, -4000, 0), (2000, -4000, 0), 150, 200, label="BridleL", doc=doc)
    br = mk((2000, -4000, 0), (4500, -4000, 0), 150, 200, label="BridleR", doc=doc)
    lpost = mk((-3000, 0, 0), (-3000, 0, 3000), 200, 200, label="LapPost", doc=doc)
    lbrace = mk((-1800, -100, 2000 + 1200 * 0.7), (-3000, -100, 2000), 100, 150,
                label="LapBrace", doc=doc)
    doc.recompute()

    def select(*ts):
        Gui.Selection.clearSelection()
        for t in ts:
            Gui.Selection.addSelection(t)
        Gui.updateGui()

    select(cplate, ctie)
    Gui.runCommand("Mortise_Joint")
    Gui.updateGui()
    p = taskpanels.ACTIVE
    chk(p.joint.JointType == "Cog" and "Cog" in p.type_names(),
        "a raised crossing on TRADA gets the cog (%s, offered %s)"
        % (p.joint.JointType, p.type_names()))
    chk("CogWidth" in p.fields and "CogOffset" in p.fields, "cog rows %s" % sorted(p.fields))
    p.joint.Label = "CogJoint"
    p.accept()
    select(dplate, dtie)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    p.set_type("LappedDovetail")
    Gui.updateGui()
    chk("DovetailSides" in p.combos and "DovetailSlope" in p.fields,
        "dovetail rows %s" % sorted(list(p.fields) + list(p.combos)))
    p.joint.Label = "DoveJoint"
    p.accept()

    select(bl, br)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    chk("BridleScarf" in p.type_names(), "collinear offers the bridle scarf")
    p.set_type("BridleScarf")
    Gui.updateGui()
    chk("AbutmentSlope" in p.fields and "SquareAbutments" in p.checks,
        "bridle rows %s" % sorted(list(p.fields) + list(p.checks)))
    p.fields["Pegs"].setValue(2)
    Gui.updateGui()
    chk(p.joint.LooseParts == 2 and p.joint.Variant == "bridle scarf", "two pegs built")
    p.joint.Label = "BridleJoint"
    p.accept()

    select(lpost, lbrace)
    Gui.runCommand("Mortise_Joint")
    p = taskpanels.ACTIVE
    p.set_type("NotchedLap")
    Gui.updateGui()
    chk("NotchReach" in p.fields and "NotchDepth" in p.fields, "notched lap rows")
    p.fields["Pegs"].setValue(1)
    Gui.updateGui()
    chk(p.joint.TenonMember == lbrace.Member and p.joint.Variant == "notched lap"
        and p.joint.LooseParts == 1, "notched lap built, the brace first")
    p.joint.Label = "NotchedJoint"
    p.accept()

    select(tie, post, plate)
    chk(Gui.Command.get("Mortise_TyingJoint").isActive(), "tying joint command active")
    n0 = len(doc.UndoNames)
    Gui.runCommand("Mortise_TyingJoint")
    Gui.updateGui()
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)
          and o.Label.startswith("Tying")]
    chk(len(js) == 3, "three joints made: %s" % [j.Label for j in js])
    chk(doc.UndoNames[0] == "English tying joint" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "tying gui"), "clean")
    timbers = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(all(not t.Warnings for t in timbers), "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in timbers if t.Warnings])
    kids = post.ViewObject.Proxy.claimChildren()
    chk(sum(1 for k in kids if features.is_type(k, features.Joint)) == 2,
        "the post claims its two tenon joints in the tree")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if o.Label.startswith("Tying")], "undo removes all three")
    doc.redo()
    chk(fc.recompute(log, doc, "tying redo"), "redo clean")
    doc.saveAs(os.path.join(fc.OUT, "mortise_gui_tying.FCStd"))

    log("\n== tying screenshots")
    from fc_shots import tying_shots
    for out in tying_shots(doc):
        chk(os.path.getsize(out) > 5000, "screenshot %s written" % os.path.basename(out))


def run_step4(chk):
    """Step 4: the Joint command on a brace skewed in plan picks the compound
    brace; the Box frame command builds a frame in one undo step."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels

    log("\n== step 4: compound brace pick, box frame command")
    doc = App.newDocument("MortiseGuiStep4")
    doc.UndoMode = 1
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="SPost", doc=doc)
    br = features.make_timber((700, 350, 1600), (100, 0, 2300), 100, 150, label="SBrace",
                              doc=doc)
    doc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(post)
    Gui.Selection.addSelection(br)
    Gui.updateGui()
    Gui.runCommand("Mortise_Joint")
    Gui.updateGui()
    p = taskpanels.ACTIVE
    chk(p is not None and p.joint.JointType == "CompoundBrace"
        and p.joint.TenonMember == br.Member,
        "a brace skewed in plan gets the compound brace, the brace as tenon member (%s)"
        % (p.joint.JointType if p else None))
    chk("ShoulderDepth" in p.fields and "TenonDepth" in p.fields,
        "compound brace rows %s" % sorted(p.fields))
    p.fields["ShoulderDepth"].setValue(12)
    p.fields["Pegs"].setValue(2)
    Gui.updateGui()
    chk(p.joint.Variant == "compound" and abs(p.joint.ShoulderDepth.Value - 12) < 1e-9,
        "panel drives the housing (%s)" % p.joint.Summary)
    p.accept()
    chk(fc.recompute(log, doc, "compound gui"), "clean")
    chk(not post.Warnings and not br.Warnings, "no warnings")

    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_BoxFrame").isActive(), "Box frame command active")
    Gui.runCommand("Mortise_BoxFrame")
    Gui.updateGui()
    fp = taskpanels.ACTIVE
    chk(isinstance(fp, taskpanels.FramePanel), "frame panel shown")
    fp.bays.setValue(1)
    fp.fields["BayLength"].setValue(3000)
    fp.braces.setCurrentIndex(fp.braces.findText("None"))
    fp.sills.setChecked(False)
    fp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    timbers = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(len(timbers) == 2 + 8, "frame timbers made (%d)" % (len(timbers) - 2))
    chk(doc.UndoNames[0] == "Box frame" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "frame gui"), "clean")
    chk(abs(doc.getObject("PostA1").Member.Start.x - 3000) < 1e-9, "bay length from the panel")
    doc.undo()
    doc.recompute()
    chk(len([o for o in doc.Objects if features.is_type(o, features.Timber)]) == 2,
        "undo removes the frame")
    doc.redo()
    chk(fc.recompute(log, doc, "frame redo"), "redo clean")
    doc.saveAs(os.path.join(fc.OUT, "mortise_gui_step4.FCStd"))
    csvp = os.path.join(fc.OUT, "mortise_gui_step4_cutlist.csv")
    if os.path.exists(csvp):
        os.remove(csvp)
    Gui.runCommand("Mortise_CutList")
    Gui.updateGui()
    cl = doc.getObject("CutList")
    chk(cl is not None and cl.get("A1") == "Kind" and os.path.exists(csvp),
        "Cut list command: sheet and %s" % os.path.basename(csvp))
    ifcp = os.path.join(fc.OUT, "mortise_gui_step4.ifc")
    if os.path.exists(ifcp):
        os.remove(ifcp)
    Gui.runCommand("Mortise_ExportIFC")
    Gui.updateGui()
    try:
        import ifcopenshell
        nt = len([o for o in doc.Objects if features.is_type(o, features.Timber)])
        fi = ifcopenshell.open(ifcp)
        nel = sum(len(fi.by_type(c)) for c in ("IfcColumn", "IfcBeam", "IfcMember"))
        chk(nel == nt, "Export IFC command: %s with %d elements for %d timbers"
            % (os.path.basename(ifcp), nel, nt))
    except Exception as e:
        chk(False, "Export IFC command: %s" % e)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.getObject("PostA0"))
    Gui.runCommand("Mortise_ShopDrawings")
    Gui.updateGui()
    page = doc.getObject("Shop_PostA0")
    nviews = len([v for v in page.Views if v.TypeId == "TechDraw::DrawViewPart"]) \
        if page else 0
    chk(page is not None and nviews in (4, 6),
        "Shop drawings command: a page for the selected post (%d views: four faces or, "
        "when the rows do not fit, two, plus both ends)" % nviews)
    # with the GUI up TechDraw projects in a worker thread; the dimensions
    # read the views' vertices, so they need the wait in drawings
    from freecad.mortise import drawings
    dims = drawings.page_dims(page)
    ndims = sum(len(ds) for ds in dims.values())
    ov = dims["overall"][0] if dims.get("overall") else None
    stock = [r["Length (mm)"] for r in features.cut_list(doc)
             if r["Kind"] == "Timber" and r["Name"] == "PostA0"][0]
    chk(ndims > 10 and ov is not None and abs(ov.getRawValue() - stock) < 0.06
        and drawings.overlay_of(page) is not None,
        "the page made in the GUI has its dimensions in the overlay (%d), overall %.1f == "
        "stock %.1f" % (ndims, ov.getRawValue() if ov else 0, stock))
    chk(page.KeepUpdated is False, "the page is frozen (model edits do not re-project it)")
    from freecad.mortise import drawings
    svgp = drawings.export_svg(page, os.path.join(fc.OUT, "mortise_gui_shop_post.svg"))
    txt = open(svgp).read()
    chk("<svg" in txt and txt.count("<path") > 20,
        "page exported to SVG by TechDrawGui (%d bytes)" % len(txt))
    chk(os.path.exists(os.path.join(fc.OUT, "mortise_gui_step4_Shop_PostA0.dxf")),
        "DXF beside the saved document")
    # run again: the page is replaced, not duplicated
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.getObject("PostA0"))
    Gui.runCommand("Mortise_ShopDrawings")
    Gui.updateGui()
    pages = [o for o in doc.Objects if o.TypeId == "TechDraw::DrawPage"]
    chk(len(pages) == 1 and pages[0].Name == "Shop_PostA0",
        "running the command again replaces the page (%s)" % [p.Name for p in pages])
    # reopen: a frozen page is empty until it is selected, then projected
    path = os.path.join(fc.OUT, "mortise_gui_step4_pages.FCStd")
    doc.saveAs(path)
    name = doc.Name
    App.closeDocument(name)
    doc = App.openDocument(path)
    Gui.updateGui()
    page = doc.getObject("Shop_PostA0")
    views = [v for v in page.Views if v.TypeId == "TechDraw::DrawViewPart"]
    empty = not any(v.getVisibleEdges() for v in views)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(page)
    import time
    t0 = time.time()
    while time.time() - t0 < 30 and not all(v.getVisibleEdges() for v in views):
        Gui.updateGui()
        time.sleep(0.05)
    worst, nm = drawings.remeasure(page)
    ov = drawings.page_dims(page)["overall"][0]
    chk(empty and all(v.getVisibleEdges() for v in views) and nm > 10 and worst < 0.01
        and abs(ov.getRawValue() - stock) < 0.06 and page.KeepUpdated is False,
        "after reopening, selecting the page projects it (was empty: %s); the %d stored "
        "dimensions measured again on the new projection differ by %.4f; overall %.1f"
        % (empty, nm, worst, ov.getRawValue()))
    App.closeDocument(doc.Name)


def run_cruck(chk):
    """Piece 18: the Cruck frame command builds a cruck frame from its panel
    in one undo step; a base cruck switches the plates to spurs."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import core, features, taskpanels

    log("\n== piece 18: cruck frame command")
    doc = App.newDocument("MortiseGuiCruck")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_CruckFrame").isActive(), "Cruck frame command active")
    Gui.runCommand("Mortise_CruckFrame")
    Gui.updateGui()
    cp = taskpanels.ACTIVE
    chk(isinstance(cp, taskpanels.CruckFramePanel), "cruck panel shown")
    cp.combos["cruck"].setCurrentText("Base")
    chk(cp.combos["plates"].currentText() == "Spurs", "a base cruck puts the plates on "
        "spurs")
    cp.combos["cruck"].setCurrentText("Full")
    cp.combos["plates"].setCurrentText("Tie ends")
    cp.combos["arch"].setCurrentText("Curved")
    chk(cp.combos["plates"].currentText() == "Spurs", "arch braces put the plates on "
        "spurs (an open truss)")
    cp.combos["arch"].setCurrentText("None")
    cp.combos["plates"].setCurrentText("Tie ends")
    cp.combos["apex"].setCurrentText("Yoke")
    cp.combos["braces"].setCurrentText("None")
    cp.combos["roof"].setCurrentText("None")
    cp.fields["Span"].setValue(5200)
    sills_on = cp.sills.isChecked()
    cp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    blades = [t for t in ts if t.Member.Curve == core.CRUCK]
    chk(len(blades) == 4 and doc.getObject("Yoke0") is not None,
        "cruck frame made: %d timbers, %d blades, yokes" % (len(ts), len(blades)))
    chk(doc.UndoNames[0] == "Cruck frame" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "cruck gui"), "clean")
    chk(abs(doc.getObject("Blade0B").Member.Start.y - 5200) < 1e-9, "span from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    chk(sills_on and doc.getObject("SillA") is not None
        and doc.getObject("Blade0AFoot") is not None, "sills by default, blades tenoned in")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    doc.redo()
    chk(fc.recompute(log, doc, "cruck redo"), "redo clean")
    App.closeDocument(doc.Name)


def run_german(chk):
    """German collar roof: the command builds a roof from its panel in one
    undo step; Stuhl None disables the head brace option."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels, traditions

    log("\n== German collar roof command")
    doc = App.newDocument("MortiseGuiGerman")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_GermanRoof").isActive(), "Collar roof command active")
    Gui.runCommand("Mortise_GermanRoof")
    Gui.updateGui()
    gp = taskpanels.ACTIVE
    chk(isinstance(gp, taskpanels.GermanRoofPanel), "collar roof panel shown")
    gp.stuhl.setCurrentText("None")
    chk(not gp.headbraces.isEnabled(), "no Stuhl: head braces disabled")
    gp.stuhl.setCurrentText("Standing")
    chk(gp.headbraces.isEnabled(), "standing Stuhl: head braces enabled")
    gp.bays.setValue(1)
    gp.couples.setValue(2)
    gp.fields["CoupleSpacing"].setValue(1000)
    gp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    posts = [t for t in ts if t.Label.startswith("Post")]
    chk(len(posts) == 4 and doc.getObject("Rafter2A") is not None
        and doc.getObject("Rafter3A") is None,
        "roof made: %d timbers, 3 couples, posts at both ends (%d)" % (len(ts), len(posts)))
    chk(doc.UndoNames[0] == "Collar roof" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "german gui"), "clean")
    chk(abs(doc.getObject("Rafter1A").Member.Start.x - 1000) < 1e-9,
        "couple spacing from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(js and all(j.Tradition == traditions.HOLZER.name for j in js),
        "every joint Holzer, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the roof")
    # lying Stuhl from the panel
    Gui.runCommand("Mortise_GermanRoof")
    Gui.updateGui()
    gp = taskpanels.ACTIVE
    gp.stuhl.setCurrentText("Lying")
    chk(gp.headbraces.isEnabled(), "lying Stuhl: head braces enabled")
    gp.bays.setValue(1)
    gp.couples.setValue(2)
    gp.fields["LyingGap"].setValue(60)
    gp.accept()
    Gui.updateGui()
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(doc.getObject("Spannriegel0") is not None and doc.getObject("KneeBrace2B")
        is not None and doc.getObject("StuhlSillA") is None,
        "lying Stuhl made: %d timbers" % len(ts))
    import math
    sin_p = math.sin(math.atan(7500 / 5000))
    chk(abs(doc.getObject("Post0A").Member.Start.y - (80 + 150 + 60) / sin_p) < 1e-6,
        "LyingGap from the panel")
    chk(fc.recompute(log, doc, "german lying gui"), "clean")
    chk(not [t.Label for t in ts if t.Warnings], "lying: no warnings")
    App.closeDocument(doc.Name)


def run_wagoya(chk):
    """Wagoya: the command builds a frame from its panel in one undo step,
    every joint Japanese whatever the document default; undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels, traditions

    log("\n== Wagoya command")
    doc = App.newDocument("MortiseGuiWagoya")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_Wagoya").isActive(), "Wagoya command active")
    Gui.runCommand("Mortise_Wagoya")
    Gui.updateGui()
    wp = taskpanels.ACTIVE
    chk(isinstance(wp, taskpanels.WagoyaPanel), "wagoya panel shown")
    wp.bays.setValue(2)
    wp.fields["RoofSlope"].setValue(5.0)
    wp.fields["PostHeight"].setValue(3000)
    wp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    cols = [t for t in ts if t.Label.startswith("Column")]
    chk(len(cols) == 6 and doc.getObject("Hari2") is not None,
        "frame made: %d timbers, 6 columns" % len(ts))
    chk(doc.UndoNames[0] == "Wagoya" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "wagoya gui"), "clean")
    chk(abs(doc.getObject("Column1A").Member.End.z - 3000) < 1e-9,
        "column height from the panel")
    r = doc.getObject("Rafter0A").Member
    chk(abs((r.End.z - r.Start.z) / (r.End.y - r.Start.y) - 0.5) < 1e-9,
        "roof slope 5 sun from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(js and all(j.Tradition == traditions.JAPANESE.name for j in js),
        "every joint Japanese, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    App.closeDocument(doc.Name)


def run_square_rule(chk):
    """Square rule frame: the command builds Beemer's core frame from its
    panel in one undo step, every joint American whatever the document
    default; undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels, traditions

    log("\n== Square rule frame command")
    doc = App.newDocument("MortiseGuiSquareRule")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_SquareRule").isActive(), "Square rule command active")
    Gui.runCommand("Mortise_SquareRule")
    Gui.updateGui()
    sp = taskpanels.ACTIVE
    chk(isinstance(sp, taskpanels.SquareRulePanel), "square rule panel shown")
    sp.bays.setValue(1)
    sp.fields["Pitch"].setValue(10.0)
    sp.fields["Width"].setValue(3962.4)
    sp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    posts = [t for t in ts if t.Label.startswith("Post")]
    chk(len(posts) == 4 and len(ts) == 43, "frame made: %d timbers, %d posts"
        % (len(ts), len(posts)))
    chk(doc.UndoNames[0] == "Square rule frame" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "square rule gui"), "clean")
    chk(abs(doc.getObject("ShortSillN").Member.End.y - (3962.4 - 101.6)) < 1e-6,
        "width from the panel")
    r = doc.getObject("Rafter2W").Member
    chk(abs((r.End.z - r.Start.z) / (r.End.y - r.Start.y) - 10.0 / 12) < 1e-9,
        "pitch 10 in 12 from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(js and all(j.Tradition == traditions.AMERICAN.name for j in js),
        "every joint American, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    App.closeDocument(doc.Name)


def run_dutch_barn(chk):
    """Dutch barn: the command builds Sobon's aisled barn from its panel in
    one undo step (two bays, pitch 10, no sills), every joint American;
    undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import dutch_barn, features, taskpanels, traditions

    log("\n== Dutch barn command")
    doc = App.newDocument("MortiseGuiDutch")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_DutchBarn").isActive(), "Dutch barn command active")
    Gui.runCommand("Mortise_DutchBarn")
    Gui.updateGui()
    bp = taskpanels.ACTIVE
    chk(isinstance(bp, taskpanels.DutchBarnPanel), "Dutch barn panel shown")
    bp.bays.setValue(2)
    bp.fields["Pitch"].setValue(10.0)
    bp.fields["NaveSpan"].setValue(7315.2)
    bp.sills.setChecked(False)
    bp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    want = len(dutch_barn.dutch_barn(2, {"Pitch": 10.0, "NaveSpan": 7315.2},
                                     sills=False)[0])
    chk(len(ts) == want and not any("Sill" in t.Label for t in ts),
        "two bay barn made without sills: %d timbers" % len(ts))
    chk(doc.UndoNames[0] == "Dutch barn" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "dutch gui"), "clean")
    r = doc.getObject("Rafter2S").Member
    chk(abs((r.End.z - r.Start.z) / (r.End.y - r.Start.y) - 10.0 / 12) < 1e-9,
        "pitch 10 in 12 from the panel")
    chk(abs(doc.getObject("Post1N").Member.Start.y - doc.getObject("Post1S").Member.Start.y
            - 7315.2) < 1e-6, "nave span from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(js and all(j.Tradition == traditions.AMERICAN.name for j in js),
        "every joint American, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the barn")
    App.closeDocument(doc.Name)


def run_reciprocal(chk):
    """Reciprocal frame roof: the command builds Larsen's roof from its
    panel in one undo step (six beams, rise 1500, no posts), every joint
    TRADA whatever the document default; undo removes it."""
    import math

    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, reciprocal, taskpanels, traditions

    log("\n== Reciprocal frame roof command")
    doc = App.newDocument("MortiseGuiRecip")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_Reciprocal").isActive(), "reciprocal command active")
    Gui.runCommand("Mortise_Reciprocal")
    Gui.updateGui()
    rp = taskpanels.ACTIVE
    chk(isinstance(rp, taskpanels.ReciprocalPanel), "reciprocal panel shown")
    rp.beams.setValue(6)
    rp.fields["Rise"].setValue(1500.0)
    rp.posts.setChecked(False)
    rp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(len(ts) == 6 and not any("Post" in t.Label for t in ts),
        "six beams, no posts: %d timbers" % len(ts))
    chk(doc.UndoNames[0] == "Reciprocal frame roof" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "reciprocal gui"), "clean")
    m = doc.getObject("Beam1").Member
    d = m.End - m.Start
    pitch = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
    want = reciprocal.geometry(6, {"Rise": 1500.0})["pitch"]
    chk(abs(pitch - want) < 1e-9, "rise from the panel: %.2f deg" % pitch)
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(len(js) == 6 and all(j.Tradition == traditions.TRADA.name for j in js),
        "six notches, every joint TRADA, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the roof")
    App.closeDocument(doc.Name)


def run_lanna(chk):
    """Lanna house: the command builds a two bay granary-style frame (ridge
    post, no floor) from its panel in one undo step, pitch from the panel,
    every joint Lanna whatever the document default; undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, lanna, taskpanels, traditions

    log("\n== Lanna house command")
    doc = App.newDocument("MortiseGuiLanna")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_Lanna").isActive(), "Lanna house command active")
    Gui.runCommand("Mortise_Lanna")
    Gui.updateGui()
    lp = taskpanels.ACTIVE
    chk(isinstance(lp, taskpanels.LannaPanel), "Lanna house panel shown")
    lp.bays.setValue(2)
    lp.fields["RoofPitch"].setValue(55)
    lp.ridge_post.setChecked(True)
    lp.floor.setChecked(False)
    lp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    ms, _js, _ = lanna.lanna_frame(2, {"RoofPitch": 55}, ridge_post=True, floor=False)
    chk(len(ts) == len(ms), "%d timbers as the layout (%d)" % (len(ts), len(ms)))
    chk(sum(t.Label.startswith("RidgePost") for t in ts) == 3
        and not any(t.Label.startswith("Joist") for t in ts),
        "a ridge post in each frame, no floor")
    chk(doc.UndoNames[0] == "Lanna house" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "lanna gui"), "clean")
    m = doc.getObject("TangYo0A").Member
    d = m.End - m.Start
    import math
    chk(abs(math.degrees(math.atan2(d.z, d.y)) - 55) < 1e-6, "tang yo at the panel's pitch")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.LANNA.name for j in js),
        "every joint Lanna, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    App.closeDocument(doc.Name)

def run_edit_frame(chk):
    """Edit frame: a two bay cruck frame made by its command is opened in
    the Edit frame panel by double click; three bays, the inner trusses open
    (spurs, curved arch braces), Apply rebuilds it in one undo step "Edit
    frame", keeping every timber that stays; the roof switched off; undo
    goes back; a box frame wing placed beside it through its sheet."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, frameobj, taskpanels

    log("\n== Edit frame")
    doc = App.newDocument("MortiseGuiEditFrame")
    doc.UndoMode = 1
    doc.openTransaction("Cruck frame")
    fr, sheet, ts, _js = features.make_cruck_frame(doc, bays=2, braces="Curved")
    doc.commitTransaction()
    doc.recompute()
    chk(frameobj.is_frame(fr) and fr.Bays == 2, "the cruck frame is a Frame object")
    chk(Gui.Command.get("Mortise_EditFrame") is not None, "Edit frame command registered")
    Gui.Selection.clearSelection()
    Gui.ActiveDocument.setEdit(fr.Name)
    Gui.updateGui()
    ep = taskpanels.ACTIVE
    chk(isinstance(ep, taskpanels.EditFramePanel), "Edit frame panel shown on setEdit")
    keep = {k: v.partition("|")[0] for k, v in fr.Keys.items() if k.startswith("m:")}
    ep.bays.setValue(3)
    Gui.updateGui()
    chk(len(ep.line_rows) == 4, "four grid lines in the panel (%d)" % len(ep.line_rows))
    for i in (1, 2):
        _combo, opts = ep.line_rows[i]
        opts["plates"].setCurrentText("Spurs")
        opts["arch"].setCurrentText("Curved")
    n0 = len(doc.UndoNames)
    chk(ep.apply(), "applied: %s" % ep.message.text())
    chk(doc.UndoNames[0] == "Edit frame" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "edit frame"), "clean")
    names = {o.Label for o in doc.Objects if features.is_type(o, features.Timber)}
    chk({"ArchBrace1A", "ArchBrace2B", "Spur1A", "Tie0", "Tie3"} <= names
        and "Tie1" not in names and "ArchBrace0A" not in names,
        "closed gable trusses, open arch-braced inner trusses")
    kept = [k for k, n in keep.items() if k in fr.Keys and fr.Keys[k].startswith(n + "|")]
    chk(len(kept) >= len(keep) - 6, "timbers that stay keep their objects (%d of %d)"
        % (len(kept), len(keep)))
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    ep.roof.setCurrentIndex(0)
    chk(ep.apply(), "roof off")
    doc.recompute()
    chk(not [o for o in doc.Objects if o.Label.startswith("Rafter")], "no rafters")
    ep.reject()
    Gui.updateGui()
    doc.undo()
    doc.recompute()
    chk(len([o for o in doc.Objects if o.Label.startswith("Rafter")
             and features.is_type(o, features.Timber)]) > 0, "undo brings the rafters back")
    wing = features.make_box_frame(doc, bays=1, values={"FrameAngle": 90.0,
                                                       "FrameX": 14000.0})[0]
    doc.recompute()
    post = [o for o in wing.Group if o.Label.startswith("PostA0")][0]
    bb = post.Shape.BoundBox
    chk(abs(bb.Center.x - 14000.0) < 120 and fc.recompute(log, doc, "wing"),
        "a second frame turned and moved by its sheet (%s)" % bb)
    App.closeDocument(doc.Name)

def run_new_frame(chk):
    """New frame from the library: the command shows the examples, the
    cruck house with timber-framed gables is made in one undo step "New
    frame"; in Edit frame the parts library offers the box frame bent on a
    cruck line, and line 1 turned into one with principal rafters is
    rebuilt."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, frameobj, taskpanels
    from freecad.mortise.framing import library

    log("\n== New frame from the library")
    doc = App.newDocument("MortiseGuiNewFrame")
    doc.UndoMode = 1
    chk(Gui.Command.get("Mortise_NewFrame").isActive(), "New frame command active")
    Gui.runCommand("Mortise_NewFrame")
    Gui.updateGui()
    np_ = taskpanels.ACTIVE
    chk(isinstance(np_, taskpanels.NewFramePanel), "New frame panel shown")
    chk(np_.list.count() == len(library.EXAMPLES), "every example listed (%d)"
        % np_.list.count())
    k = [e.key for e in library.EXAMPLES].index("cruck-box-gables")
    np_.list.setCurrentRow(k)
    Gui.updateGui()
    chk("Alcock p97" in np_.about.text() and np_.bays.value() == 2,
        "the example's source and bays shown")
    n0 = len(doc.UndoNames)
    np_.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    fr = frameobj.frames_in(doc)
    chk(len(fr) == 1 and fr[0].Label == "Cruck house with timber-framed gables",
        "the example made as a Frame %s" % [f.Label for f in fr])
    fr = fr[0]
    chk(doc.UndoNames[0] == "New frame" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "new frame"), "clean")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(not [t.Label for t in ts if t.Warnings], "no warnings")
    Gui.ActiveDocument.setEdit(fr.Name)
    Gui.updateGui()
    ep = taskpanels.ACTIVE
    chk(isinstance(ep, taskpanels.EditFramePanel), "Edit frame panel shown")
    combo, _opts = ep.line_rows[1]
    items = [combo.itemText(i) for i in range(combo.count())]
    chk("Box frame bent (jowl posts, tie beam) (box frame)" in items
        and "Cruck truss" in items, "the parts library offers both bents %s" % items)
    combo.setCurrentIndex(items.index("Box frame bent (jowl posts, tie beam) (box frame)"))
    Gui.updateGui()
    _combo, opts = ep.line_rows[1]
    opts["truss"].setCurrentText("Principal rafters")
    chk(ep.apply(), "applied: %s" % ep.message.text())
    chk(fc.recompute(log, doc, "box bent on line 1"), "clean")
    chk(doc.getObject(fr.Keys["m:Principal1A"].partition("|")[0]) is not None
        and "m:Blade1A" not in fr.Keys, "line 1 is a box frame bent with principals")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    ep.reject()
    Gui.updateGui()
    App.closeDocument(doc.Name)

def run_chinese(chk):
    """Song hall: the command builds a one bay hall from its panel in one
    undo step (framework 18 inside and at the gables, the fourth grade),
    every joint Song whatever the document default; undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import chinese_hall, features, taskpanels, traditions

    log("\n== Song hall command")
    doc = App.newDocument("MortiseGuiSong")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_ChineseHall").isActive(), "Song hall command active")
    Gui.runCommand("Mortise_ChineseHall")
    Gui.updateGui()
    cp = taskpanels.ACTIVE
    chk(isinstance(cp, taskpanels.ChineseHallPanel), "Song hall panel shown")
    cp.bays.setValue(1)
    cp.framework.setCurrentIndex(17)
    cp.end_framework.setCurrentIndex(17)
    cp.fields["Fen"].setValue(14.64)
    cp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    ms, _js, _ = chinese_hall.hall_frame(1, 18, 18, {"Fen": 14.64})
    chk(len(ts) == len(ms), "%d timbers as the layout (%d)" % (len(ts), len(ms)))
    chk(sum(t.Label.startswith("Column") for t in ts) == 4, "two columns a frame (#18)")
    chk(doc.UndoNames[0] == "Song hall" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "song gui"), "clean")
    m = doc.getObject("Column0_0").Member
    chk(abs((m.End - m.Start).Length - 250 * 14.64) < 1e-6,
        "column 250 fen at the panel's grade")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.SONG.name for j in js),
        "every joint Song, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    App.closeDocument(doc.Name)


def run_cape(chk):
    """Cape: the command builds Elliott and Wallas's cape from its panel in
    one undo step (pitch 10 without the ridge pole, posts 90 in.), every
    joint New England whatever the document default; undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels, traditions

    log("\n== Cape command")
    doc = App.newDocument("MortiseGuiCape")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_Cape").isActive(), "cape command active")
    Gui.runCommand("Mortise_Cape")
    Gui.updateGui()
    cp = taskpanels.ACTIVE
    chk(isinstance(cp, taskpanels.CapePanel), "cape panel shown")
    cp.pitch.setValue(10.0)
    cp.ridge.setChecked(False)
    cp.roof_braces.setChecked(True)
    cp.fields["PostHeight"].setValue(90 * 25.4)
    cp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(len(ts) == 153 and not any(t.Label.startswith("Ridge") for t in ts),
        "153 timbers (spliced sills, 8 roof braces), no ridge pole: %d" % len(ts))
    chk(sum(t.Label.startswith("RoofBrace") for t in ts) == 8, "roof braces from the panel")
    chk(doc.UndoNames[0] == "Cape" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "cape gui"), "clean")
    m = doc.getObject("PostF1").Member
    chk(abs((m.End - m.Start).Length - 90 * 25.4) < 1e-6, "post height from the panel")
    m = doc.getObject("Rafter1F").Member
    d = m.End - m.Start
    chk(abs(d.z / d.y - 10.0 / 12.0) < 1e-9, "pitch 10 in 12 from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.NEW_ENGLAND.name for j in js),
        "every joint New England, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    App.closeDocument(doc.Name)


def run_hodgson(chk):
    """Box frame with the roof by span (Hodgson): from the panel, a 25 ft
    span gives king post trusses with Hodgson's sizes in the sheet."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, frames, hodgson, taskpanels

    log("\n== Box frame, roof by span (Hodgson)")
    doc = App.newDocument("MortiseGuiHodgson")
    doc.UndoMode = 1
    Gui.runCommand("Mortise_BoxFrame")
    Gui.updateGui()
    fp = taskpanels.ACTIVE
    chk(isinstance(fp, taskpanels.FramePanel), "frame panel shown")
    fp.fields["Span"].setValue(25 * hodgson.FT)
    fp.braces.setCurrentIndex(fp.braces.findText("None"))
    fp.sills.setChecked(False)
    i = fp.roof.findText(hodgson.AUTO)
    chk(i >= 0, "roof choice '%s' offered" % hodgson.AUTO)
    fp.roof.setCurrentIndex(i)
    fp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    chk(doc.UndoNames[:1] == ["Box frame"], "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "hodgson gui"), "clean")
    kp = [o for o in doc.Objects if features.is_type(o, features.Timber)
          and o.Label.startswith("KingPost")]
    sheet = doc.getObject(frames.SHEET)
    chk(len(kp) == 2 and abs(float(sheet.get("TieWidth")) - 5 * hodgson.IN) < 1e-6,
        "king post trusses, truss 5 in. thick (rule 13)")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    App.closeDocument(doc.Name)


def run_english_barn(chk):
    """English barn: the command builds Sobon's barn from its panel in one
    undo step (collars, peak from the pitch, no sills), every joint
    American; undo removes it."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels, traditions

    log("\n== English barn command")
    doc = App.newDocument("MortiseGuiBarn")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_EnglishBarn").isActive(), "English barn command active")
    Gui.runCommand("Mortise_EnglishBarn")
    Gui.updateGui()
    bp = taskpanels.ACTIVE
    chk(isinstance(bp, taskpanels.EnglishBarnPanel), "English barn panel shown")
    bp.roof.setCurrentText("Collars")
    bp.peak.setCurrentText("Pitch")
    bp.fields["Pitch"].setValue(9.0)
    bp.fields["Bay3"].setValue(3352.8)
    bp.sills.setChecked(False)
    bp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    chk(len(ts) == 97 and not any(t.Label.startswith("Purlin") for t in ts)
        and not any("Sill" in t.Label for t in ts),
        "barn made with collars and no sills: %d timbers" % len(ts))
    chk(doc.UndoNames[0] == "English barn" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "barn gui"), "clean")
    r = doc.getObject("Rafter2S").Member
    chk(abs((r.End.z - r.Start.z) / (r.End.y - r.Start.y) - 9.0 / 12) < 1e-9,
        "pitch 9 in 12 from the panel")
    chk(abs(doc.getObject("Post4S").Member.Start.x - (4876.8 + 4267.2 + 3352.8 - 114.3))
        < 1e-6, "Bay3 from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(js and all(j.Tradition == traditions.AMERICAN.name for j in js),
        "every joint American, whatever the document default")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the barn")
    App.closeDocument(doc.Name)


def run_modular(chk):
    """Modular frame: the command builds Mitchell's grid frame from its panel
    in one undo step, every joint Mitchell; the Assembly order command
    reports an order; undo removes the frame."""
    import FreeCAD as App
    import FreeCADGui as Gui

    from freecad.mortise import features, taskpanels, traditions

    log("\n== Modular frame command")
    doc = App.newDocument("MortiseGuiModular")
    doc.UndoMode = 1
    n0 = len(doc.UndoNames)
    chk(Gui.Command.get("Mortise_ModularFrame").isActive(), "Modular frame command active")
    Gui.runCommand("Mortise_ModularFrame")
    Gui.updateGui()
    mp = taskpanels.ACTIVE
    chk(isinstance(mp, taskpanels.ModularPanel), "modular panel shown")
    mp.nx.setValue(2)
    mp.ny.setValue(1)
    mp.fields["WallHeight"].setValue(2700.0)
    mp.accept()
    Gui.updateGui()
    chk(taskpanels.ACTIVE is None, "panel closed")
    ts = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    posts = [t for t in ts if t.Label.startswith("Post")]
    chk(len(posts) == 6, "frame made: %d timbers, %d posts" % (len(ts), len(posts)))
    chk(doc.UndoNames[0] == "Modular frame" and len(doc.UndoNames) == n0 + 1,
        "one undo step: %s" % doc.UndoNames[:2])
    chk(fc.recompute(log, doc, "modular gui"), "clean")
    pa = doc.getObject("PlateA").Member
    chk(abs(pa.Start.z - pa.Height.Value / 2 - 2700.0) < 1e-6, "wall height from the panel")
    chk(not [t.Label for t in ts if t.Warnings], "no warnings %s"
        % [(t.Label, list(t.Warnings)) for t in ts if t.Warnings][:3])
    js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(js and all(j.Tradition == traditions.MITCHELL.name for j in js),
        "every joint Mitchell, whatever the document default")
    Gui.runCommand("Mortise_AssemblyOrder")
    Gui.updateGui()
    _an, plan = features.assembly_plan(doc)
    chk(plan is not None and plan.ok, "assembly order found")
    doc.undo()
    doc.recompute()
    chk(not [o for o in doc.Objects if features.is_type(o, features.Timber)],
        "undo removes the frame")
    App.closeDocument(doc.Name)


def finish():
    try:
        run()
        log("\n== %d failed checks" % len(log.failures))
        for f in log.failures:
            log("   FAILED:", f)
        if not log.failures:
            log("MORTISE_GUI_OK")
    except Exception:
        log("EXCEPTION")
        log(traceback.format_exc())
    log.close()
    os._exit(0)


try:
    setup()
except Exception:
    log("EXCEPTION in setup")
    log(traceback.format_exc())

from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
