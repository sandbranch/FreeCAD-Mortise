"""Screenshots of a Song hall (chinese_hall.py) (needs the GUI). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_chinese.py

Writes tests/out/*.png and tests/out/shots_chinese.txt (SHOTS_OK).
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
    from freecad.mortise import chinese_hall as ch
    from freecad.mortise import features
    Gui.getMainWindow().resize(1600, 1100)
    fen = ch.DEFAULTS["Fen"]
    B = ch.DEFAULTS["BayWidth"] * fen
    d = App.newDocument("SongHall")
    _g, _s, ts, _js = features.make_chinese_hall(d, 3, 13, 12)
    d.recompute()
    allt = list(ts.values())
    f.write("%s\n" % shot("frame_song_hall", allt, (1, 1.6, -0.8)))
    bare = [t for n, t in ts.items() if not n.startswith("Rafter")]
    f.write("%s\n" % shot("frame_song_hall_bare", bare, (1, 1.6, -0.8)))
    # a slice through an inner frame (#13) and through a gable frame (#12)
    for name, x in (("song_section_13", B), ("song_section_12", 0.0)):
        f.write("%s\n" % shot(name, allt, (-1, 0, 0), size=(1400, 1000),
                              clip=((x - 330, -2000, -100), (x + 330, 12000, 9000))))

    class Moved:
        def __init__(self, t, v):
            self.Shape = t.Shape.copy()
            self.Shape.translate(App.Vector(*v))
    # the ridge post of an inner frame with the two purlin pieces lifted:
    # each lies in its half of the seat
    y3 = 3 * ch.DEFAULTS["RafterStep"] * fen
    top = ts["Post1_3"].Shape.BoundBox.ZMax
    near = [ts["Post1_3"], ts["Beam1_2_4"], Moved(ts["Purlin3_0"], (-250, 0, 450)),
            Moved(ts["Purlin3_1"], (250, 0, 450))]
    f.write("%s\n" % shot("song_ridge_seat_apart", near, (1, 1.2, -0.9), size=(1200, 1000),
                          clip=((B - 1100, y3 - 900, top - 2200), (B + 1100, y3 + 900,
                                                                     top + 1200))))
    App.closeDocument(d.Name)
    # the eighteen frameworks as Fu Fig 9.4 lays them out: a column per
    # depth (10, 8, 6 and 4 rafters), one gable frame of a one bay hall each
    parts = []
    rows = {10: [1, 2, 3, 4, 5], 8: [6, 7, 8, 9, 10, 11], 6: [12, 13, 14], 4: [15, 16, 17, 18]}
    col_y = {10: 0.0, 8: 20000.0, 6: 37000.0, 4: 39200.0}
    for n, fws in rows.items():
        for r, fw in enumerate(fws):
            row = r if n != 4 else r + 3
            hd = App.newDocument("Fw%d" % fw)
            _g, _s, hts, _j = features.make_chinese_hall(hd, 1, fw, fw,
                                                         values={"RafterSpacing": 150})
            hd.recompute()
            import Part
            # thick enough to take a rafter of each step (they stand a
            # quarter and three quarters of the way to the next one)
            box = Part.makeBox(1900, 30000, 20000, App.Vector(-200, -3000, -100))
            for nm, t in hts.items():
                sh = t.Shape.common(box)
                if sh.isNull() or sh.Volume < 1.0:
                    continue
                sh.translate(App.Vector(0, col_y[n], -row * 9500.0))
                parts.append(type("P", (), {"Shape": sh})())
            App.closeDocument(hd.Name)
    f.write("%s\n" % shot("song_frameworks", parts, (-1, 0, 0), size=(1600, 1500)))


try:
    with open(os.path.join(fc.OUT, "shots_chinese.txt"), "w") as f:
        main(f)
        f.write("SHOTS_OK\n")
except Exception:
    traceback.print_exc()
os._exit(0)
