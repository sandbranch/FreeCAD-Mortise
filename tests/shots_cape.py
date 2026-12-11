"""Screenshots of the New England cape after Elliott and Wallas
(needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_cape.py

Writes tests/out/*.png and tests/out/shots_cape.txt (SHOTS_OK).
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
    d = App.newDocument("Cape")
    _g, _s, ts, js = features.make_cape(d)
    d.recompute()
    IN = 25.4
    loose = [j for j in js if j.LooseParts]
    allt = list(ts.values())
    f.write("%s\n" % shot("frame_cape", allt, (1, 1.6, -0.8), extra=loose))
    # the west gable bent seen from outside
    f.write("%s\n" % shot("cape_gable", allt, (1, 0.0001, 0),
                          clip=((-10, -400, -400), (40 * IN, 9000, 7000))))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))

    # the peak at rafter pair 2: ridge pole and the top purlins in pockets
    peak = ((70 * IN, 120 * IN, 215 * IN), (122 * IN, 192 * IN, 266 * IN))
    near = [t for n, t in ts.items() if n.startswith(("Rafter2", "Ridge", "Purlin"))]
    f.write("%s\n" % shot("cape_peak", near, (0.7, 1.0, -0.6), size=(1200, 1000),
                          clip=peak))
    f.write("%s\n" % shot("cape_peak_pockets", [ts["Rafter2F"], ts["Rafter2B"]],
                          (0.7, 1.0, -0.6), size=(1200, 1000), clip=peak))
    # the summer dovetailed through the west girt, lifted out
    clip = ((-10, 130 * IN, 80 * IN), (40 * IN, 182 * IN, 120 * IN))
    f.write("%s\n" % shot("joint_cape_summer_apart",
                          [ts["GirtWest"], Moved(ts["SummerWest"], (0, 0, 10 * IN))],
                          (1, 0.8, -0.7), size=(1200, 1000), clip=clip))
    # the front corner post with its braces and the corner of plate and girt
    clip = ((-10, -10, 40 * IN), (50 * IN, 50 * IN, 100 * IN))
    corner = [t for n, t in ts.items()
              if n.startswith(("PostF1", "BraceF1", "PlateFront", "GirtWest"))]
    f.write("%s\n" % shot("cape_corner", corner, (0.6, 1.0, -0.4), size=(1200, 1000),
                          clip=clip, extra=[j for j in loose if "F1" in j.Name]))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_cape.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
