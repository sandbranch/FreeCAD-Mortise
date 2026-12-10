"""Screenshots of Beemer's square rule core frame (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_square_rule.py

Writes tests/out/*.png and tests/out/shots_square_rule.txt (SHOTS_OK).
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


# same helper as shots_crucks.py (importing that script would start its own run)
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
    d = App.newDocument("SquareRule")
    _g, _s, ts, js = features.make_square_rule_frame(d, 2)
    d.recompute()
    loose = [j for j in js if j.LooseParts]
    allt = list(ts.values())
    f.write("%s\n" % shot("frame_square_rule", allt, (1, 1.6, -0.8), extra=loose))
    bare = [t for n, t in ts.items() if not n.startswith(("Rafter", "Collar"))]
    bare_loose = [j for j in loose if not j.TenonMember.Name.startswith(("Rafter",
                                                                         "Collar"))]
    f.write("%s\n" % shot("frame_square_rule_bare", bare, (1, 1.6, -0.8),
                          extra=bare_loose))
    # Bent 1 seen along the building: sills, posts, tie, braces, girt, the
    # gable rafter pair and its collar
    bent = [t for n, t in ts.items() if n.startswith(("Post1", "Tie1", "TieBrace1",
                                                     "Girt1", "Rafter2", "Collar2",
                                                     "ShortSillN", "LongSill", "Plate"))]
    f.write("%s\n" % shot("square_rule_bent", bent, (1, 0, 0),
                          clip=((-50, -600, -300), (260, 4300, 5000))))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))
    # wedged half dovetail: tie 1 drawn back out of post 1W with its wedge
    # and pin
    tdj = d.getObject("Tie1W")
    clip = ((-60, -120, 2000), (300, 800, 2950))
    f.write("%s\n" % shot("joint_wedged_half_dovetail", [ts["Post1W"], ts["Tie1"]],
                          (0.8, 1.0, -0.6), extra=[tdj], size=(1200, 1000), clip=clip))
    f.write("%s\n" % shot("joint_wedged_half_dovetail_apart",
                          [ts["Post1W"], Moved(ts["Tie1"], (0, 350, 0))],
                          (0.8, 1.0, -0.6), extra=[Moved(tdj, (0, -120, 0))],
                          size=(1200, 1000), clip=((-60, -300, 2000), (300, 1150, 2950))))
    # step lap: a common rafter seated on the west plate
    clip = ((680, -450, 2550), (950, 450, 3150))
    f.write("%s\n" % shot("joint_step_lap_apart",
                          [ts["PlateW"], Moved(ts["Rafter3W"], (0, -150, 150))],
                          (0.8, 1.0, -0.6), size=(1200, 1000),
                          clip=((680, -600, 2550), (950, 450, 3350))))
    f.write("%s\n" % shot("joint_step_lap", [ts["PlateW"], ts["Rafter3W"]],
                          (1, 0, 0), size=(1200, 1000), clip=clip))
    # tongue and fork at the peak with its pin
    pk = d.getObject("Peak3")
    f.write("%s\n" % shot("joint_tongue_fork_apart",
                          [ts["Rafter3W"], Moved(ts["Rafter3E"], (0, 200, 100))],
                          (0.8, 1.0, -0.6), extra=[Moved(pk, (-150, 0, 0))],
                          size=(1200, 1000),
                          clip=((520, 1500, 4300), (950, 2250, 4950))))
    # drop-in pocket: a joist lifted out of the west sill
    f.write("%s\n" % shot("joint_drop_in_pocket_apart",
                          [ts["LongSillW"], Moved(ts["Joist1"], (0, 0, 250))],
                          (0.8, 1.0, -0.6), size=(1200, 1000),
                          clip=((620, -60, -260), (1000, 650, 300))))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_square_rule.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
