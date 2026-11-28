"""Screenshot helper for the GUI test (needs FreeCAD's GUI under Xvfb).
Imported by fc_gui_test.py; pictures land in tests/out/joint_<name>.png."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


def log(*a):
    sys.stdout.write(" ".join(str(x) for x in a) + "\n")


def shoot(name, joint, a, b, explode, vdir, half, centre=None, section=False):
    """Assembled joint plus an exploded copy beside it, cropped to a cube
    around the joint, saved as tests/out/joint_<name>.png."""
    import FreeCAD as App
    import FreeCADGui as Gui
    import Part
    V = App.Vector
    vdoc = App.newDocument("Shot_" + name)
    c = centre or joint.Shape.BoundBox.Center
    crop = Part.makeBox(2 * half, 2 * half, 2 * half, c - V(half, half, half))
    if section:   # keep y >= centre: the cut face looks at a camera on -y
        crop = Part.makeBox(2 * half, half, 2 * half, c - V(half, 0, half))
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
        s_ = shp.common(crop) if (section or not nm.startswith("L")) else shp
        s_ = s_.copy()
        s_.translate(off)
        o = vdoc.addObject("Part::Feature", nm)
        o.Shape = s_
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
    App.closeDocument(vdoc.Name)
    return out


def step3_shots(doc):
    """The step 3 pictures, from the document fc_gui_test.run_step3 saves.
    (name, joint, first, second, explode, view direction, crop half size,
    crop centre)."""
    import FreeCAD as App
    V = App.Vector
    plan = [("brace_tenon", "BraceJoint", "Brace", "Post",
             V(-1, 0, 1).normalize() * 200, V(0, 1, 0), 300, V(0, 0, 2250), True),
            ("brace_tenon_iso", "BraceJoint", "Brace", "Post",
             V(-1, 0, 1).normalize() * 220, V(-1, 0.6, -0.5), 330, V(0, 0, 2250), False),
            ("face_halved_scarf", "FaceHalved", "PlateL", "PlateR",
             V(0, 1, 0) * -260, V(0.25, 0.45, -1), 480, V(3300, 0, 0), False),
            ("edge_halved_scarf", "EdgeHalved", "EdgeL", "EdgeR",
             V(0, 0, 1) * -300, V(0.3, 1, -0.45), 480, V(3300, 1500, 0), False),
            ("trada_aiii1", "AIII1", "TestBeam", "TestPost",
             V(-1, 0, 0) * 150, V(0, 1, 0), 200, V(60, 3000, 1000), True)]
    out = []
    for name, j, a, b, ex, vd, half, c, sec in plan:
        joint = [o for o in doc.Objects if o.Label == j and hasattr(o, "JointType")][0]
        ta = [o for o in doc.Objects if o.Label == a and hasattr(o, "Joints")][0]
        tb = [o for o in doc.Objects if o.Label == b and hasattr(o, "Joints")][0]
        out.append(shoot(name, joint, ta, tb, ex, vd, half, c, sec))
    return out
