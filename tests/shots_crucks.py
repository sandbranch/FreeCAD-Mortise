"""Screenshots of cruck frames (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_crucks.py

Writes tests/out/*.png and tests/out/shots_crucks.txt (SHOTS_OK).
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


# same helper as shots_trusses.py (importing that script would start its own run)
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
    pegs_of = lambda js: [j for j in js if j.LooseParts]  # noqa: E731
    for apex, tag, kw in (("Crossed", "crossed", dict(bays=2, braces="Curved")),
                          ("Saddle", "saddle", dict(bays=1)),
                          ("Yoke", "yoke", dict(bays=1, plates="Spurs")),
                          ("Butted", "butted", dict(bays=1)),
                          ("Crossed", "base", dict(bays=1, cruck="Base", plates="Spurs")),
                          ("Yoke", "raised", dict(bays=1, cruck="Raised")),
                          ("Crossed", "arch", dict(bays=2, plates="Spurs", braces="Curved",
                                                   arch="Curved"))):
        d = App.newDocument(tag)
        _g, _s, ts, js = features.make_cruck_frame(d, apex=apex, **kw)
        d.recompute()
        bare = [t for n, t in ts.items() if not n.startswith("Rafter")]
        if tag == "arch":
            f.write("%s\n" % shot("frame_cruck_arch", bare, (1, 1.6, -0.8)))
        if tag == "crossed":
            f.write("%s\n" % shot("frame_cruck_2bay", list(ts.values()), (1, 1.6, -0.8)))
            f.write("%s\n" % shot("frame_cruck_2bay_bare", bare, (1, 1.6, -0.8)))
        # the truss on its own, seen along the building, with its pegs
        truss = [t for n, t in ts.items() if n.endswith(("0A", "0B", "0")) and not
                 n.startswith(("Rafter", "WindBrace"))] + \
            [t for n, t in ts.items() if n.startswith(("Plate", "Purlin", "Ridge", "Sill"))]
        f.write("%s\n" % shot("cruck_truss_%s" % tag, truss, (-1, 0, 0),
                              extra=pegs_of(js), size=(1200, 1200),
                              clip=((-260, -900, -400), (260, 5900, 7000))))
        if tag in ("crossed", "saddle", "yoke", "butted"):
            # the apex close up, from above at an angle
            near = [t for n, t in ts.items() if n.startswith(("Blade0", "Ridge", "Saddle0",
                                                             "Yoke0", "ApexTie0",
                                                             "Collar0"))]
            f.write("%s\n" % shot("cruck_apex_%s" % tag, near, (-0.9, 0.5, 0.45),
                                  extra=pegs_of(js), size=(1200, 1000),
                                  clip=((-300, 1500, 4300), (300, 3500, 6300))))
        if tag == "crossed":
            # the blade foot tenoned and pegged into its sill (Charles p26),
            # assembled and with the blade lifted 400 to show the mortise
            import FreeCAD as App_

            class Moved:
                def __init__(self, t, dz):
                    self.Shape = t.Shape.copy()
                    self.Shape.translate(App_.Vector(0, 0, dz))
            near = [t for n, t in ts.items() if n.startswith(("Blade0A", "SillA"))]
            f.write("%s\n" % shot("cruck_sill_foot", near, (-0.9, 0.7, -0.6),
                                  extra=pegs_of([d.getObject("Blade0AFoot")]),
                                  size=(1200, 1000),
                                  clip=((-450, -500, -260), (450, 500, 900))))
            lifted = [ts[n] for n in ts if n.startswith("SillA")] + [
                Moved(ts["Blade0A"], 400)]
            f.write("%s\n" % shot("cruck_sill_foot_apart", lifted, (-0.9, 0.7, -0.6),
                                  size=(1200, 1000),
                                  clip=((-450, -500, -260), (450, 500, 1300))))
            # the tie lapped and pegged across the blade foot, the plate on it
            near = [t for n, t in ts.items() if n.startswith(("Blade0A", "Tie0", "PlateA"))]
            f.write("%s\n" % shot("cruck_tie_lap", near, (-0.9, -0.6, 0.5),
                                  extra=pegs_of(js), size=(1200, 1000),
                                  clip=((-350, -900, 1100), (350, 700, 2300))))
            # trench and wind braces seen from below the roof slope
            near = [t for n, t in ts.items() if n.startswith(("Blade0A", "Blade1A",
                                                             "Blade2A", "PurlinA",
                                                             "WindBrace"))
                    and not n.startswith("WindBrace0B") and "B" not in n[9:]]
            f.write("%s\n" % shot("cruck_purlin_windbraces", near, (0.1, 1.0, -0.6),
                                  size=(1400, 900),
                                  clip=((-500, -200, 2500), (8900, 2200, 5200))))
        App.closeDocument(d.Name)


def finish():
    with open(os.path.join(fc.OUT, "shots_crucks.txt"), "w") as f:
        try:
            main(f)
            f.write("SHOTS_OK\n")
        except Exception:
            f.write(traceback.format_exc())
    os._exit(0)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
