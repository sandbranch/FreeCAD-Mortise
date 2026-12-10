"""Screenshots of a wagoya frame (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_wagoya.py

Writes tests/out/*.png and tests/out/shots_wagoya.txt (SHOTS_OK).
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
    d = App.newDocument("Wagoya")
    _g, _s, ts, js = features.make_wagoya(d, 3)
    d.recompute()
    pins = [j for j in js if j.LooseParts]
    allt = list(ts.values())
    f.write("%s\n" % shot("frame_wagoya", allt, (1, 1.6, -0.8), extra=pins))
    bare = [t for n, t in ts.items() if not n.startswith("Rafter")]
    f.write("%s\n" % shot("frame_wagoya_bare", bare, (1, 1.6, -0.8), extra=pins))
    # one column line seen along the building: sill, columns, hari, keta on
    # its ends, koya-zuka, purlins, ridge, a rafter pair
    line = [t for n, t in ts.items() if n.endswith(("1A", "1B", "1")) or
            n.startswith(("Keta", "Purlin", "Ridge", "Sill")) or n in ("Rafter4A",
                                                                         "Rafter4B")]
    f.write("%s\n" % shot("wagoya_section", line, (-1, 0, 0), size=(1400, 1000),
                          clip=((1700, -900, -300), (1950, 4600, 4400))))
    # the keta on a hari end (watari ago) with the column below and the
    # keta's kama tsugi just past it, seen from outside and above
    near = [t for n, t in ts.items() if n.startswith(("KetaA", "Hari1", "Column1A",
                                                     "Rafter4A", "Rafter5A"))]
    f.write("%s\n" % shot("wagoya_keta_hari", near, (0.5, 1.0, -0.7), size=(1200, 1000),
                          clip=((1500, -500, 2700), (2350, 500, 3500))))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))
    apart = [Moved(ts["KetaA1"], (0, 0, 300)), ts["KetaA2"], Moved(ts["Hari1"], (0, 0, 0))]
    f.write("%s\n" % shot("wagoya_keta_hari_apart", apart, (0.5, 1.0, -0.7),
                          size=(1200, 1000),
                          clip=((1500, -500, 2700), (2350, 500, 3800))))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_wagoya.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
