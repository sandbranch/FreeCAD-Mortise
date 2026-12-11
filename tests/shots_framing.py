"""Screenshots of the frame system (framing, frameobj): a cruck hall with
closed gable trusses and open arch-braced inner trusses, and a box frame
cross wing placed beside it (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_framing.py

Writes tests/out/*.png and tests/out/shots_framing.txt (SHOTS_OK).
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
    from freecad.mortise import frameobj
    from freecad.mortise.framing import presets
    Gui.getMainWindow().resize(1600, 1100)
    d = App.newDocument("HallAndWing")
    r = presets.cruck_frame(3, braces="Curved")
    for i in (1, 2):
        r.lines[i] = {"bent": "CruckTruss", "plates": "Spurs", "arch": "Curved"}
    hall, _s, hts, _j = frameobj.make_frame(d, r, None, "Hall")
    wing, _s2, wts, _j2 = frameobj.make_frame(
        d, presets.box_frame(2, "Curved", True, "Coupled rafters"),
        {"FrameAngle": 90.0, "FrameX": 18900.0, "FrameY": -1100.0}, "Cross wing")
    d.recompute()
    allt = list(hts.values()) + list(wts.values())
    f.write("%s\n" % shot("frame_system_hall_wing", allt, (1, 1.6, -0.8), size=(1600, 1100)))
    ht = list(hts.values())
    for name, x in (("frame_system_open_truss", 4200.0), ("frame_system_closed_truss", 0.0)):
        f.write("%s\n" % shot(name, ht, (-1, 0, 0), size=(1200, 1000),
                              clip=((x - 300, -3000, -500), (x + 300, 9000, 9000))))
    App.closeDocument(d.Name)
    from freecad.mortise.framing import library
    d = App.newDocument("BoxGables")
    e = library.BY_KEY["cruck-box-gables"]
    _f, _s, ts, _j = frameobj.make_frame(d, e.recipe(2), None, e.title)
    d.recompute()
    ts = list(ts.values())
    f.write("%s\n" % shot("frame_system_box_gables", ts, (1, 1.6, -0.8), size=(1600, 1100)))
    f.write("%s\n" % shot("frame_system_box_gable_truss", ts, (-1, 0, 0), size=(1200, 1000),
                          clip=((-300, -3000, -500), (300, 9000, 9000))))
    App.closeDocument(d.Name)
    for key, name in (("aframe", "frame_aframe"), ("aframe-ridge", "frame_aframe_ridge")):
        d = App.newDocument("AFrame")
        e = library.BY_KEY[key]
        _f, _s, ts, _j = frameobj.make_frame(d, e.recipe(), None, e.title)
        d.recompute()
        ts = list(ts.values())
        f.write("%s\n" % shot(name, ts, (1, 1.6, -0.8), size=(1400, 1100)))
        x = 7 * 304.8
        f.write("%s\n" % shot(name + "_couple", ts, (-1, 0, 0), size=(1100, 1100),
                              clip=((x - 300, -1000, -500), (x + 300, 7000, 7000))))
        App.closeDocument(d.Name)
    d = App.newDocument("AFrameApart")
    _f, _s, ts, _j = frameobj.make_frame(d, library.BY_KEY["aframe"].recipe(1), None, "A")
    d.recompute()
    import Part
    import FreeCAD as App2
    parts = []
    for n, t in ts.items():
        sh = t.Shape.copy()
        if n.startswith("Rafter0A") or n == "FloorTie0":
            off = {"Rafter0A": (0, -250, 250), "FloorTie0": (0, 0, -250)}[n]
            sh.translate(App2.Vector(*off))
        if n in ("Rafter0A", "Rafter0B", "FloorTie0", "SillA", "Collar0"):
            o = d.addObject("Part::Feature", "Apart" + n)
            o.Shape = sh
            parts.append(o)
    d.recompute()
    f.write("%s\n" % shot("aframe_foot_apart", parts, (1, 1.3, -0.6), size=(1200, 1000),
                          clip=((-400, -700, -400), (400, 1200, 1400))))
    App.closeDocument(d.Name)


try:
    with open(os.path.join(fc.OUT, "shots_framing.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
