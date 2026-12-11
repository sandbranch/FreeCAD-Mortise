"""Screenshots of a Lanna tang yo house (lanna.py) (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_lanna.py

Writes tests/out/*.png and tests/out/shots_lanna.txt (SHOTS_OK).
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
    from freecad.mortise import features, lanna
    Gui.getMainWindow().resize(1600, 1100)
    V = lanna.DEFAULTS
    B = V["BayLength"]

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))

    d = App.newDocument("LannaHouse")
    _g, _s, ts, _js = features.make_lanna(d, 3)
    d.recompute()
    allt = list(ts.values())
    f.write("%s\n" % shot("frame_lanna_house", allt, (1, 1.6, -0.8)))
    # a slice through an inner frame
    f.write("%s\n" % shot("lanna_section", allt, (-1, 0, 0), size=(1400, 1100),
                          clip=((B - 200, -3000, -100), (B + 200, 9000, 12000))))
    # the scissor crossing with the ridge purlin and the upper purlins
    top = ts["TangYo1A"].Shape.BoundBox.ZMax
    S = V["Span"]
    f.write("%s\n" % shot("lanna_scissor", allt, (1, 1.4, -0.7), size=(1200, 1000),
                          clip=((B - 700, S / 2 - 1300, top - 1500),
                                (B + 700, S / 2 + 1300, top + 200))))
    # the tang yo pair lifted off the beam, the ridge purlin lifted off them
    near = [ts["Beam1"], Moved(ts["TangYo1A"], (0, 0, 400)),
            Moved(ts["TangYo1B"], (0, 0, 400)), Moved(ts["Collar1"], (0, 0, 400)),
            Moved(ts["Ridge"], (0, 0, 900))]
    f.write("%s\n" % shot("lanna_tangyo_apart", near, (1, 1.4, -0.7), size=(1400, 1100),
                          clip=((B - 700, -1000, 0), (B + 700, S + 1000, 20000))))
    # the eaves arm keyed through the pillar, the eaves purlin on its end
    zb = V["PillarHeight"]
    wedge = [features.result_of(d.getObject("Arm1APillar"))]
    import Part
    from freecad.mortise import shapes
    wsol = [type("P", (), {"Shape": shapes.solid(x)})() for r in wedge for x in r.loose]
    near = [ts["Pillar1A"], ts["Arm1A"], ts["EavesPurlinA"], ts["Beam1"],
            ts["MainPurlinA"]]
    f.write("%s\n" % shot("lanna_eaves_arm", near, (1, -1.2, -0.6), extra=wsol,
                          size=(1200, 1000),
                          clip=((B - 600, -1100, zb - 900), (B + 600, 600, zb + 250))))
    near = [ts["Pillar1A"], Moved(ts["Arm1A"], (0, -500, 0))]
    wsol = [type("P", (), {"Shape": shapes.solid(x).translated(App.Vector(0, 0, 400))})()
            for r in wedge for x in r.loose]
    f.write("%s\n" % shot("lanna_eaves_arm_apart", near, (1, -1.2, -0.6), extra=wsol,
                          size=(1200, 1000),
                          clip=((B - 600, -1700, zb - 900), (B + 600, 700, zb + 600))))
    App.closeDocument(d.Name)
    g = App.newDocument("LannaGranary")
    _g, _s, gts, _js = features.make_lanna(g, 2, ridge_post=True, floor=False)
    g.recompute()
    f.write("%s\n" % shot("lanna_granary_section", list(gts.values()), (-1, 0.25, -0.15),
                          size=(1400, 1100),
                          clip=((B - 300, -3000, -100), (B + 300, 9000, 12000))))
    App.closeDocument(g.Name)


try:
    with open(os.path.join(fc.OUT, "shots_lanna.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
