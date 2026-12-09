"""Screenshots of German collar roofs (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_german.py

Writes tests/out/*.png and tests/out/shots_german.txt (SHOTS_OK).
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
    pegs_of = lambda js: [j for j in js if j.LooseParts]  # noqa: E731
    d = App.newDocument("german")
    _g, _s, ts, js = features.make_german_roof(d, bays=2)
    d.recompute()
    f.write("%s\n" % shot("roof_german_stuhl", list(ts.values()), (1, 1.6, -0.8)))
    # the Binder seen along the building (Bild 5.51's cross section)
    binder = [t for n, t in ts.items() if n.endswith(("3A", "3B", "3")) and
              not n.startswith("HeadBrace")] + \
        [t for n, t in ts.items() if n.startswith(("WallPlate", "StuhlSill", "StuhlPlate"))]
    f.write("%s\n" % shot("roof_german_binder", binder, (-1, 0, 0), extra=pegs_of(js),
                          size=(1300, 1000), clip=((2450, -600, -700), (2950, 10600, 7700))))
    # an empty couple
    couple = [t for n, t in ts.items() if n.endswith(("1A", "1B", "1"))] + \
        [t for n, t in ts.items() if n.startswith(("WallPlate", "StuhlSill", "StuhlPlate"))]
    f.write("%s\n" % shot("roof_german_couple", couple, (-1, 0, 0), size=(1300, 1000),
                          clip=((650, -600, -700), (1150, 10600, 7700))))
    # the Stuhl lengthwise: posts, sill, plate, head braces, collars on top
    stuhl = [t for n, t in ts.items() if n.startswith(("Post", "StuhlSill", "StuhlPlate",
                                                       "HeadBrace", "Collar", "Tie"))
             and not n.endswith("B")]
    f.write("%s\n" % shot("roof_german_stuhl_long", stuhl, (0, -1, 0),
                          size=(1400, 800), clip=((-600, 2500, -500), (6000, 3100, 4000))))
    # the Steigstrebe over the post, from the Bundseite, close up, and
    # pulled apart along x so the housings show
    near = [ts[n] for n in ("Post3A", "Strut3A", "Tie3", "Collar3", "StuhlPlateA",
                            "StuhlSillA")]
    f.write("%s\n" % shot("roof_german_strut_lap", near, (1, -0.35, 0.25),
                          size=(1100, 1200), clip=((2300, 500, -400), (3300, 3800, 3900))))
    import Part  # noqa: F401
    apart = []
    for t in near:
        o = d.addObject("Part::Feature", "Apart_" + t.Name)
        sh = t.Shape.copy()
        if t.Name.startswith("Strut"):
            sh.translate(App.Vector(400, 0, 0))
        o.Shape = sh
        apart.append(o)
    f.write("%s\n" % shot("roof_german_strut_lap_apart", apart, (1, -0.35, 0.25),
                          size=(1100, 1200), clip=((2300, 500, -400), (3700, 3800, 3900))))
    # rafter foot on the tie and the wall plate
    foot = [ts[n] for n in ("Rafter3A", "Tie3", "WallPlateA", "Strut3A")]
    f.write("%s\n" % shot("roof_german_foot", foot, (1, -0.8, 0.5), extra=pegs_of(js),
                          size=(1100, 900), clip=((2400, -500, -600), (3000, 1500, 900))))
    App.closeDocument(d.Name)
    # lying Stuhl (Bild 6.40)
    d = App.newDocument("germanlying")
    _g, _s, ts, js = features.make_german_roof(d, bays=2, stuhl="Lying")
    d.recompute()
    f.write("%s\n" % shot("roof_german_lying", list(ts.values()), (1, 1.6, -0.8)))
    binder = [t for n, t in ts.items() if n.endswith(("3A", "3B", "3"))] + \
        [t for n, t in ts.items() if n.startswith(("WallPlate", "StuhlPlate"))]
    f.write("%s\n" % shot("roof_german_lying_binder", binder, (-1, 0, 0),
                          extra=pegs_of(js), size=(1300, 1000),
                          clip=((2450, -600, -700), (2950, 10600, 7700))))
    head = [ts[n] for n in ("Post3A", "Spannriegel3", "KneeBrace3A", "StuhlPlateA",
                            "Collar3", "Rafter3A", "Collar2", "Collar4")]
    f.write("%s\n" % shot("roof_german_lying_head", head, (1, -0.9, 0.35),
                          extra=pegs_of(js), size=(1200, 1000),
                          clip=((1700, 1700, 2000), (3700, 4400, 4200))))
    App.closeDocument(d.Name)


def finish():
    with open(os.path.join(fc.OUT, "shots_german.txt"), "w") as f:
        try:
            main(f)
            f.write("SHOTS_OK\n")
        except Exception:
            f.write(traceback.format_exc())
    os._exit(0)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
