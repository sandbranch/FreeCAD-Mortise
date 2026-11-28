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


def shoot_parts(name, parts, vdir, crop=None):
    """parts: [(shape, offset vector, colour)], each cropped to the box
    ``crop`` (a Part shape) if given, saved as tests/out/joint_<name>.png."""
    import FreeCAD as App
    import FreeCADGui as Gui
    vdoc = App.newDocument("Shot_" + name)
    for i, (shp, off, col) in enumerate(parts):
        s_ = shp.common(crop) if crop is not None else shp.copy()
        s_ = s_.copy()
        s_.translate(off)
        o = vdoc.addObject("Part::Feature", "P%d" % i)
        o.Shape = s_
        o.ViewObject.DisplayMode = "Flat Lines"
        o.ViewObject.ShapeColor = col
    vdoc.recompute()
    view = Gui.getDocument(vdoc.Name).ActiveView
    view.setCameraType("Orthographic")
    z_up_view(view, vdir)
    for _ in range(3):
        Gui.updateGui()
        view.fitAll()
    out = os.path.join(fc.OUT, "joint_%s.png" % name)
    view.saveImage(out, 1400, 900, "White")
    log("saved", out)
    App.closeDocument(vdoc.Name)
    return out


def z_up_view(view, d):
    """Look along d with global Z up on the screen (setViewDirection alone
    leaves the screen's up direction arbitrary)."""
    import FreeCAD as App
    d = App.Vector(d).normalize()
    z = -d
    up = App.Vector(0, 0, 1)
    y = up - z * up.dot(z)
    y.normalize()
    x = y.cross(z)
    m = App.Matrix(x.x, y.x, z.x, 0, x.y, y.y, z.y, 0, x.z, y.z, z.z, 0, 0, 0, 0, 1)
    view.setCameraOrientation(App.Rotation(m))


def tying_shots(doc):
    """Cog, lapped dovetail, jowl post and the English tying joint, from
    the document fc_gui_test.run_tying saves (tests/shots_tying.py redraws
    them from the saved file). Each tie lap: assembled, the plate, and the
    tie turned over to show its underside."""
    import FreeCAD as App
    import Part
    V = App.Vector
    W1, W2, W3, PEG = (0.82, 0.66, 0.44), (0.93, 0.83, 0.64), (0.7, 0.52, 0.32), \
        (0.45, 0.28, 0.14)

    def get(label):
        return [o for o in doc.Objects if o.Label == label][0].Shape

    def box(c, hx, hy, hz):
        return Part.makeBox(2 * hx, 2 * hy, 2 * hz, c - V(hx, hy, hz))

    out = []
    for name, tl, pl, y in (("cog", "CogTie", "CogPlate", 3500),
                            ("lapped_dovetail", "DoveTie", "DovePlate", 6500)):
        crop = box(V(0, y, 3000), 420, 360, 260)
        t, p = get(tl).common(crop), get(pl).common(crop)
        tf = t.copy()
        tf.rotate(V(0, y, 3075), V(1, 0, 0), 180)    # tie turned over
        out.append(shoot_parts(name, [(t, V(0, 0, 0), W1), (p, V(0, 0, 0), W2),
                                      (p, V(0, 900, 0), W2), (tf, V(0, 1700, 0), W1)],
                               V(-0.9, 0.55, -1)))
    crop = box(V(2000, -4000, 0), 480, 200, 200)
    sl, sr = get("BridleL").common(crop), get("BridleR").common(crop)
    pg = get("BridleJoint")
    out.append(shoot_parts("bridle_scarf", [
        (sl, V(0, 0, 0), W1), (sr, V(0, 0, 0), W2), (pg, V(0, 0, 0), PEG),
        (sl, V(-350, 0, -650), W1), (sr, V(350, 0, -650), W2)],
        V(-0.45, 1, -0.6)))
    crop = box(V(-2850, -100, 2300), 420, 300, 520)
    lp, lb = get("LapPost").common(crop), get("LapBrace").common(crop)
    lpg = get("NotchedJoint")
    out.append(shoot_parts("notched_lap", [
        (lp, V(0, 0, 0), W3), (lb, V(0, 0, 0), W1), (lpg, V(0, 0, 0), PEG),
        (lp, V(1100, 0, 0), W3), (lb, V(1100, -350, 0), W1)],
        V(0.35, 1, -0.3)))
    crop = box(V(60, 0, 2850), 480, 420, 500)
    post, plate, tie = (get(n).common(crop) for n in ("Post", "Plate", "Tie"))
    pegs = get("TyingPostTie")
    out.append(shoot_parts("jowl_post", [(post, V(0, 0, 0), W3)], V(-0.6, 1, -0.35)))
    out.append(shoot_parts("english_tying", [(post, V(0, 0, 0), W3), (plate, V(0, 0, 0), W2),
                                             (tie, V(0, 0, 0), W1), (pegs, V(0, 0, 0), PEG)],
                           V(-1, 0.7, -0.6)))
    out.append(shoot_parts("english_tying_exploded", [
        (post, V(0, 0, 0), W3), (plate, V(0, 0, 450), W2), (tie, V(0, 0, 900), W1),
        (pegs, V(0, 250, 900), PEG)], V(-1, 0.7, -0.6)))
    out.append(shoot_parts("english_tying_below", [
        (post, V(0, 0, 0), W3), (plate, V(0, 0, 450), W2), (tie, V(0, 0, 900), W1)],
        V(-1, 0.7, 0.6)))
    return out
