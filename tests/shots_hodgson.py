"""Screenshots of box frame roofs chosen by span after Hodgson
(needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_hodgson.py

Writes tests/out/*.png and tests/out/shots_hodgson.txt (SHOTS_OK).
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
    from freecad.mortise import features, hodgson
    Gui.getMainWindow().resize(1600, 1100)
    for name, ft in (("roof_hodgson_king", 25), ("roof_hodgson_queen", 40)):
        d = App.newDocument("H%d" % ft)
        _g, _s, ts, js = features.make_box_frame(
            d, bays=1, braces="Straight", roof=hodgson.AUTO,
            values={"Span": ft * hodgson.FT})
        d.recompute()
        span = ft * hodgson.FT
        f.write("%s\n" % shot(name, list(ts.values()), (1, 0, 0),
                              clip=((-150, -800, -400), (150, span + 800, 9000))))
        if ft == 25:
            f.write("%s\n" % shot("frame_hodgson_king", list(ts.values()),
                                  (1, -1.6, -0.8)))
        App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_hodgson.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
