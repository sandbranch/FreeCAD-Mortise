"""Screenshots of the Japanese splices for docs/images: each joint
assembled, and pulled apart the way it goes together (the male lifted
straight up, the pins drawn out sideways). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_japanese.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

DARK, LIGHT, PIN = (0.82, 0.66, 0.44), (0.93, 0.83, 0.64), (0.45, 0.28, 0.14)


def main():
    fc.use_package()
    import FreeCAD as App
    import FreeCADGui as Gui
    import Part
    import freecad.mortise.init_gui  # noqa: F401
    from freecad.mortise import features, traditions
    from fc_shots import shoot_parts
    V = App.Vector
    Gui.getMainWindow().resize(1600, 1100)
    JP = traditions.JAPANESE.name
    doc = App.newDocument("JapanShots")
    km = features.make_timber((0, 0, 0), (1000, 0, 0), 120, 120, label="Male", doc=doc)
    kf = features.make_timber((1000, 0, 0), (2000, 0, 0), 120, 120, label="Female", doc=doc)
    kj = features.make_joint(km, kf, label="Kama", JointType="KamaTsugi", Tradition=JP)
    oa = features.make_timber((0, 600, 0), (1000, 600, 0), 120, 150, label="Keta1", doc=doc)
    ob = features.make_timber((1000, 600, 0), (2000, 600, 0), 120, 150, label="Keta2",
                              doc=doc)
    oj = features.make_joint(oa, ob, label="Okkake", JointType="OkkakeDaisen", Tradition=JP)
    doc.recompute()
    crop = Part.makeBox(700, 400, 400, V(650, -200, -200))
    iso = V(-0.45, 0.75, -0.85)
    shoot_parts("kama_tsugi", [(km.Shape, V(), DARK), (kf.Shape, V(), LIGHT),
                               (km.Shape, V(0, -650, 220), DARK),
                               (kf.Shape, V(0, -650, 0), LIGHT)],
                iso, crop)
    shoot_parts("kama_tsugi_top", [(km.Shape, V(), DARK), (kf.Shape, V(), LIGHT)],
                V(0, 0.03, -1), crop)
    ocrop = Part.makeBox(800, 400, 400, V(600, 400, -200))
    pins = kj and oj.Shape
    shoot_parts("okkake_daisen", [(oa.Shape, V(), LIGHT), (ob.Shape, V(), DARK),
                                  (pins, V(), PIN),
                                  (oa.Shape, V(0, -700, 0), LIGHT),
                                  (ob.Shape, V(0, -700, 330), DARK),
                                  (pins, V(0, -980, 0), PIN)],
                iso, ocrop)
    shoot_parts("okkake_daisen_top", [(oa.Shape, V(), LIGHT), (ob.Shape, V(), DARK),
                                      (pins, V(), PIN)], V(0, 0.03, -1), ocrop)
    App.closeDocument(doc.Name)


try:
    main()
except Exception:
    traceback.print_exc()
os._exit(0)
