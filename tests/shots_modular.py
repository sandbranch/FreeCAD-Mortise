"""Screenshots of Mitchell's modular post and beam frame and its joints
(needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_modular.py

Writes tests/out/*.png and tests/out/shots_modular.txt (SHOTS_OK).
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


# same helper as shots_square_rule.py (importing that script would start its own run)
def shot(name, timbers, vdir, extra=(), size=(1400, 1000), clip=None):
    import FreeCAD as App
    import FreeCADGui as Gui
    import Part
    vdoc = App.newDocument("Shot_" + name)
    box = None
    if clip:
        (x0, y0, z0), (x1, y1, z1) = clip
        box = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, App.Vector(x0, y0, z0))
    for i, t in enumerate(list(timbers) + list(extra)):
        sh = t.Shape.copy() if box is None else t.Shape.common(box)
        if sh.isNull() or sh.Volume < 1.0:
            continue
        o = vdoc.addObject("Part::Feature", "S%d" % i)
        o.Shape = sh
        vo = o.ViewObject
        vo.DisplayMode = "Flat Lines"
        vo.ShapeColor = (0.45, 0.28, 0.14) if t in extra else (
            (0.82, 0.66, 0.44) if i % 2 == 0 else (0.93, 0.83, 0.64))
    vdoc.recompute()
    view = Gui.getDocument(vdoc.Name).ActiveView
    view.setCameraType("Orthographic")
    from fc_shots import z_up_view
    z_up_view(view, vdir)
    for _ in range(3):
        Gui.updateGui()
        view.fitAll()
    out = os.path.join(fc.OUT, name + ".png")
    view.saveImage(out, size[0], size[1], "White")
    App.closeDocument(vdoc.Name)
    return out




def main(f):
    fc.use_package()
    import FreeCAD as App
    import FreeCADGui as Gui
    from freecad.mortise import features
    Gui.getMainWindow().resize(1600, 1100)
    d = App.newDocument("Modular")
    _g, _s, ts, js = features.make_modular_frame(d, 4, 3)
    d.recompute()
    loose = [j for j in js if j.LooseParts]
    f.write("%s\n" % shot("frame_modular", list(ts.values()), (1, 1.6, -0.8), extra=loose))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))

    zp = 2438.4 + 95.25
    # housed dovetail: tie 3 lifted out of plate A over post A3
    f.write("%s\n" % shot("joint_housed_dovetail_apart",
                          [ts["PlateA_1"], ts["PostA3"], Moved(ts["Tie3"], (0, 0, 350))],
                          (0.8, 1.0, -0.6), size=(1200, 1000),
                          clip=((5800, -150, zp - 500), (6400, 700, zp + 500))))
    f.write("%s\n" % shot("joint_housed_dovetail",
                          [ts["PlateA_1"], ts["PostA3"], ts["Tie3"]],
                          (0.8, 1.0, -0.6), size=(1200, 1000),
                          clip=((5800, -150, zp - 500), (6400, 700, zp + 150))))
    # dovetailed knee brace lap: brace A2E drawn off the inside faces
    br = [ts["PostA2"], ts["PlateA_1"]]
    clip = ((2900, -150, 1250), (4300, 500, zp + 120))
    f.write("%s\n" % shot("joint_dovetail_brace_lap",
                          br + [ts["BraceA2E"]], (0.5, -1.0, -0.35), size=(1200, 1000),
                          clip=clip))
    f.write("%s\n" % shot("joint_dovetail_brace_lap_apart",
                          br + [Moved(ts["BraceA2E"], (0, 260, 0))], (0.5, -1.0, -0.35),
                          size=(1200, 1000), clip=((2900, -150, 1250), (4300, 800,
                                                                         zp + 120))))
    # splined scarf in plate A, the second piece lifted off with the splines
    sj = d.getObject("ScarfPlateA1")
    f.write("%s\n" % shot("joint_splined_scarf_apart",
                          [ts["PlateA_1"], Moved(ts["PlateA_2"], (0, 0, 300))],
                          (0.8, 1.0, -0.6), extra=[Moved(sj, (0, -250, 150))],
                          size=(1200, 1000),
                          clip=((6150, -400, zp - 150), (7050, 300, zp + 500))))
    # corner A1: half lap of the plates over the post's peg tenon
    f.write("%s\n" % shot("joint_modular_corner_apart",
                          [ts["PostA1"], Moved(ts["PlateA_1"], (0, 0, 220)),
                           Moved(ts["Plate1_1"], (0, 0, 480))],
                          (1.0, 0.8, -0.7), size=(1200, 1000),
                          clip=((-150, -150, zp - 400), (500, 500, zp + 700))))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_modular.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
