"""Screenshots of the step 4 braces and frames for docs/images (compound
brace, wind brace into an upright purlin, arched brace, arched soffit, box
frames from the generator). Builds its own
documents. Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_step4.py
"""
import math
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


def frame_shot(name, timbers, vdir, extra=()):
    """All timbers (and loose parts) in one view, saved as
    tests/out/<name>.png."""
    import FreeCAD as App
    import FreeCADGui as Gui
    vdoc = App.newDocument("Shot_" + name)
    for i, t in enumerate(list(timbers) + list(extra)):
        o = vdoc.addObject("Part::Feature", "S%d" % i)
        o.Shape = t.Shape.copy()
        vo = o.ViewObject
        vo.DisplayMode = "Flat Lines"
        vo.ShapeColor = (0.45, 0.28, 0.14) if t in extra else (
            (0.82, 0.66, 0.44) if i % 2 == 0 else (0.93, 0.83, 0.64))
    vdoc.recompute()
    view = Gui.getDocument(vdoc.Name).ActiveView
    view.setCameraType("Orthographic")
    view.setViewDirection(vdir)
    for _ in range(3):
        Gui.updateGui()
        view.fitAll()
    out = os.path.join(fc.OUT, name + ".png")
    view.saveImage(out, 1400, 1000, "White")
    sys.stdout.write("saved %s\n" % out)
    App.closeDocument(vdoc.Name)


def main():
    fc.use_package()
    import FreeCAD as App
    import FreeCADGui as Gui
    import freecad.mortise.init_gui  # noqa: F401
    from freecad.mortise import features
    from fc_shots import shoot
    Gui.getMainWindow().resize(1600, 1100)
    V = App.Vector

    # compound brace, skewed in plan and housed
    d = App.newDocument("C")
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=d)
    br = features.make_timber((700, 350, 1600), (100, 0, 2300), 100, 150, label="Brace", doc=d)
    j = features.make_joint(br, post, label="CBrace", JointType="CompoundBrace", Pegs=2,
                            ShoulderDepth=15)
    d.recompute()
    shoot("compound_brace", j, br, post, V(300, 150, -250), V(1, -1.6, -0.7), 330,
          centre=V(100, 0, 2250))
    shoot("compound_brace_top", j, br, post, V(300, 150, 0), V(0, 0, -1), 330,
          centre=V(100, 0, 2250))
    App.closeDocument(d.Name)

    # wind brace in the roof plane into an upright purlin
    d = App.newDocument("W")
    pitch = math.radians(40)
    up = V(-math.cos(pitch), 0, math.sin(pitch))
    pc = V(3000, 0, 2500) + up * 1500
    pur = features.make_timber(pc + V(0, -500, 0), pc + V(0, 2000, 0), 125, 250,
                               label="Purlin", doc=d)
    a = 62.5 / math.cos(pitch)
    end = pc - up * a + V(0, 900, 0)
    wb = features.make_timber(end - up * 600 - V(0, 700, 0), end, 80, 125, label="Wind", doc=d)
    wj = features.make_joint(wb, pur, label="WindJ", JointType="CompoundBrace", Pegs=1)
    d.recompute()
    shoot("compound_wind_brace", wj, wb, pur, V(250, -150, -150), V(-1, 1.2, -0.9), 280,
          centre=end)
    App.closeDocument(d.Name)

    # arched brace (Fig 5.19) between a post and a tie beam
    d = App.newDocument("K")
    post = features.make_timber((0, 0, 0), (0, 0, 2275), 200, 200, label="Post", doc=d)
    tie = features.make_timber((-100, 0, 2400), (1600, 0, 2400), 200, 250, label="Tie", doc=d)
    kb = features.make_timber((900, 0, 2275), (100, 0, 1500), 100, 150, label="ArchBrace",
                              doc=d, curve={"Curve": "Arched axis", "Rise": 80,
                                            "CurveFace": "+z"})
    j1 = features.make_joint(kb, post, label="ArchPost", JointType="BraceTenon", Pegs=2)
    j2 = features.make_joint(kb, tie, label="ArchTie", JointType="BraceTenon", Pegs=2)
    d.recompute()
    frame_shot("brace_arched", (post, tie, kb), (0, 1, 0), extra=(j1, j2))
    shoot("brace_arched_post", j1, kb, post, V(250, 0, -150), V(0.4, 1, -0.3), 300,
          centre=V(100, 0, 1600))
    App.closeDocument(d.Name)

    # arched soffit (Fig 5.28 style), three pegs at the tie
    d = App.newDocument("S")
    post = features.make_timber((0, 0, 0), (0, 0, 2275), 200, 200, label="Post", doc=d)
    tie = features.make_timber((-100, 0, 2400), (1600, 0, 2400), 200, 250, label="Tie", doc=d)
    sb = features.make_timber((1000, 0, 2275), (100, 0, 1600), 100, 175, label="SoffitBrace",
                              doc=d, curve={"Curve": "Arched soffit", "Rise": 50,
                                            "CurveFace": "-z"})
    s1 = features.make_joint(sb, post, label="SPost", JointType="BraceTenon", Pegs=2)
    s2 = features.make_joint(sb, tie, label="STie", JointType="BraceTenon", Pegs=3)
    d.recompute()
    frame_shot("brace_arched_soffit", (post, tie, sb), (0, 1, 0), extra=(s1, s2))
    App.closeDocument(d.Name)

    # box frames from the generator
    for name, bays, braces in (("frame_box_1bay", 1, "Straight"),
                               ("frame_box_2bay_curved", 2, "Curved")):
        d = App.newDocument(name)
        _g, _s, ts, js = features.make_box_frame(d, bays=bays, braces=braces)
        d.recompute()
        pegs = [j for j in js if j.LooseParts]
        frame_shot(name, list(ts.values()), (-1, -1.6, -0.8), extra=pegs)
        App.closeDocument(d.Name)


def finish():
    with open(os.path.join(fc.OUT, "shots_step4.txt"), "w") as f:
        try:
            main()
            f.write("SHOTS_OK\n")
        except Exception:
            f.write(traceback.format_exc())
    os._exit(0)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
