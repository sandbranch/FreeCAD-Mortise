"""Screenshots of a generated frame with scarfed plates and sills and a
coupled rafter roof (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_roof.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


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
    d = App.newDocument("Roof")
    _g, _s, ts, js = features.make_box_frame(d, bays=2, roof="Coupled rafters")
    d.recompute()
    pegs = [j for j in js if j.LooseParts]
    f.write("%s\n" % shot("frame_2bay_roof", list(ts.values()), (1, 1.6, -0.8), pegs))
    # a scarf in a plate and the rafters' birdsmouths on it, seen close up
    near = [t for n, t in ts.items() if n.startswith(("PlateA", "PostA1", "Rafter",
                                                     "WallBraceA1", "Tie1"))]
    f.write("%s\n" % shot("frame_scarf_birdsmouth", near, (0.5, 1, -0.45), size=(1400, 900),
                          clip=((3000, -700, 1900), (5300, 500, 3100))))
    one = [ts[n] for n in ("Rafter0_3A", "Rafter0_3B", "Collar0_3")]
    f.write("%s\n" % shot("roof_rafter_pair", one, (-1, 0, 0), size=(1200, 900)))
    App.closeDocument(d.Name)
    # principal trusses, trenched purlins, ridge and wind braces
    d = App.newDocument("Truss")
    _g, _s, ts, js = features.make_box_frame(d, bays=2, roof="Principal trusses")
    d.recompute()
    pegs = [j for j in js if j.LooseParts]
    f.write("%s\n" % shot("frame_principal_trusses", list(ts.values()), (1, 1.6, -0.8), pegs))
    # without the common rafters: trusses, purlins, ridge, wind braces
    bare = [t for n, t in ts.items() if not n.startswith("Rafter")]
    f.write("%s\n" % shot("frame_trusses_purlins", bare, (1, 1.6, -0.8)))
    # one truss seen along the building, with the purlins and ridge cut short
    truss = [t for n, t in ts.items() if n.startswith(("Principal1", "TrussCollar1",
                                                     "Tie1", "Purlin", "Ridge",
                                                     "WindBraceA1", "WindBraceB1"))]
    f.write("%s\n" % shot("roof_truss_section", truss, (-1, 0, 0), size=(1400, 1000),
                          clip=((3000, -700, 2500), (4300, 5500, 5500))))
    # a purlin trenched into a principal's back with its wind braces, from below
    near = [t for n, t in ts.items() if n.startswith(("Principal1A", "PurlinA",
                                                     "WindBraceA1"))]
    f.write("%s\n" % shot("roof_trench_windbrace", near, (0.3, -1, -0.6), size=(1400, 1000),
                          clip=((2400, 500, 3000), (4800, 2400, 4800))))
    App.closeDocument(d.Name)


def finish():
    with open(os.path.join(fc.OUT, "shots_roof.txt"), "w") as f:
        try:
            main(f)
            f.write("SHOTS_OK\n")
        except Exception:
            f.write(traceback.format_exc())
    os._exit(0)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
