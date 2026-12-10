"""Screenshots of Sobon's English barn and its joints
(needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_english_barn.py

Writes tests/out/*.png and tests/out/shots_english_barn.txt (SHOTS_OK).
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
    d = App.newDocument("Barn")
    _g, _s, ts, js = features.make_english_barn(d)
    d.recompute()
    loose = [j for j in js if j.LooseParts]
    f.write("%s\n" % shot("frame_english_barn", list(ts.values()), (1, -1.6, -0.8),
                          extra=loose))
    # bent 2 seen along the building: the slab of the bent
    x2 = 4876.8
    f.write("%s\n" % shot("barn_bent", list(ts.values()), (1, 0, 0), extra=loose,
                          clip=((x2 - 130, -800, -400), (x2 + 330, 10000, 9000))))
    # the long wall from outside: bays, door header, girts, braces
    f.write("%s\n" % shot("barn_wall", list(ts.values()), (0, 1, 0),
                          clip=((-400, -10, -400), (12600, 260, 4400))))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))

    # the Adams tying joint at post 2S: the tie drawn back with its wedge
    tz = 4064.0 - 304.8
    clip = ((x2 - 400, -150, tz - 700), (x2 + 400, 900, tz + 500))
    tie = Moved(ts["Tie2"], (-550, 350, 0))
    wedge = Moved(d.getObject("Tie2S"), (0, -300, 250))
    f.write("%s\n" % shot("joint_barn_tying_apart", [ts["Post2S"], tie, ts["HeaderS"]],
                          (0.45, 1.0, -0.45), extra=[wedge], size=(1200, 1000),
                          clip=((x2 - 1100, -500, tz - 700), (x2 + 900, 1100, tz + 500))))
    f.write("%s\n" % shot("joint_barn_tying", [ts["Post2S"], ts["Tie2"], ts["HeaderS"]],
                          (0.45, 1.0, -0.45), extra=[d.getObject("Tie2S")],
                          size=(1200, 1000), clip=clip))
    # purlin post, purlin plate, braces and rafters at bent 2, south side
    f.write("%s\n" % shot("barn_purlin", [ts[n] for n in ts if n.startswith(
        ("Purlin", "Rafter", "Tie2"))], (0.8, -1.0, -0.3),
        clip=((x2 - 1300, 1200, 3700), (x2 + 1300, 3300, 6300))))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_english_barn.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
