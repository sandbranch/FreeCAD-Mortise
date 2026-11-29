"""Screenshots of king and queen post trusses, the seated ridge and curved
wind braces (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_trusses.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


# same helper as shots_roof.py (importing that script would start its own run)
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
    for roof, tag in (("King post trusses", "king"), ("Queen post trusses", "queen")):
        d = App.newDocument(tag)
        _g, _s, ts, js = features.make_box_frame(d, bays=2, braces="Curved", roof=roof)
        d.recompute()
        bare = [t for n, t in ts.items() if not n.startswith("Rafter")]
        f.write("%s\n" % shot("frame_%s_trusses" % tag, bare, (1, 1.6, -0.8)))
        truss = [t for n, t in ts.items() if n.startswith(
            ("Principal1", "KingPost1", "QueenPost1", "Strut1", "StrainingBeam1", "Tie1",
             "Purlin", "Ridge"))]
        f.write("%s\n" % shot("roof_%s_section" % tag, truss, (-1, 0, 0), size=(1400, 1000),
                              clip=((3000, -700, 2500), (4300, 5500, 5600))))
        if tag == "queen":
            # the ridge seated in the halved apex, seen from below at an angle
            near = [t for n, t in ts.items() if n.startswith(("Principal1", "Ridge"))]
            f.write("%s\n" % shot("roof_ridge_seat", near, (0.6, 0.5, 0.4), size=(1200, 900),
                                  clip=((3300, 1900, 4300), (3900, 2900, 5300))))
        else:
            near = [t for n, t in ts.items() if n.startswith(("KingPost1", "Ridge",
                                                             "Principal1"))]
            f.write("%s\n" % shot("roof_king_head", near, (0.8, 0.6, 0.5), size=(1200, 900),
                                  clip=((3350, 1900, 4100), (3850, 2900, 5300))))
            wb = [t for n, t in ts.items() if n.startswith(("WindBraceA", "PurlinA",
                                                           "Principal0A", "Principal1A",
                                                           "Principal2A"))]
            f.write("%s\n" % shot("roof_curved_windbraces", wb, (0.1, -1, 1.0),
                                  size=(1400, 900)))
        App.closeDocument(d.Name)


def finish():
    with open(os.path.join(fc.OUT, "shots_trusses.txt"), "w") as f:
        try:
            main(f)
            f.write("SHOTS_OK\n")
        except Exception:
            f.write(traceback.format_exc())
    os._exit(0)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
