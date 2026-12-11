"""Screenshots of Sobon's New World Dutch barn and its joints
(needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_dutch_barn.py

Writes tests/out/*.png and tests/out/shots_dutch_barn.txt (SHOTS_OK).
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
    d = App.newDocument("Dutch")
    _g, _s, ts, js = features.make_dutch_barn(d)
    d.recompute()
    loose = [j for j in js if j.LooseParts]
    f.write("%s\n" % shot("frame_dutch_barn", list(ts.values()), (1, -1.6, -0.8),
                          extra=loose))
    # bent 2 seen along the building: the H-bent and the aisles (HATJ Fig 15)
    x2 = 3429.0
    f.write("%s\n" % shot("dutch_bent", list(ts.values()), (1, 0, 0), extra=loose,
                          clip=((x2 - 200, -800, -400), (x2 + 200, 16000, 12000))))
    # the low side wall from outside: studs, wall posts, plate
    f.write("%s\n" % shot("dutch_wall", list(ts.values()), (0, 1, 0),
                          clip=((-400, -10, -400), (14200, 230, 3200))))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))

    # the anchorbeam joint at post 2S (HATJ Fig 14), from the aisle
    clip = ((x2 - 450, 2300, 3100), (x2 + 450, 4300, 4300))
    f.write("%s\n" % shot("joint_anchorbeam", [ts["Post2S"], ts["Anchor2"]],
                          (0.45, 1.0, -0.45), extra=[d.getObject("Anchor2S")],
                          size=(1200, 1000), clip=clip))
    beam = Moved(ts["Anchor2"], (0, 900, 0))
    keys = Moved(d.getObject("Anchor2S"), (-500, 0, 300))
    f.write("%s\n" % shot("joint_anchorbeam_apart", [ts["Post2S"], beam],
                          (0.45, 1.0, -0.45), extra=[keys], size=(1200, 1000),
                          clip=((x2 - 1100, 2300, 3100), (x2 + 450, 5300, 4600))))
    # purlin plate, wind braces, post head and rafters at bent 2, south side
    f.write("%s\n" % shot("dutch_purlin", [ts[n] for n in ts if n.startswith(
        ("Purlin", "Rafter", "WindBrace", "Post2S", "Post3S"))], (0.8, -1.0, -0.3),
        clip=((x2 - 1700, 2500, 4300), (x2 + 1700, 3900, 6700))))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_dutch_barn.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
