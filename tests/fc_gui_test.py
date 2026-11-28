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

log = fc.Log("fc_gui_test.txt")


def setup():
    fc.use_package()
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
    guard.stop()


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
