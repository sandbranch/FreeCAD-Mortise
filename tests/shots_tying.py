"""Screenshots of the tie laps, the jowl post and the English tying joint
for docs/images, from the document the GUI test saves
(tests/out/mortise_gui_tying.FCStd). Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_tying.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


def main():
    fc.use_package()
    import FreeCAD as App
    import FreeCADGui as Gui
    import freecad.mortise.init_gui  # noqa: F401
    Gui.getMainWindow().resize(1600, 1100)
    doc = App.openDocument(os.path.join(fc.OUT, "mortise_gui_tying.FCStd"))
    doc.recompute()
    from fc_shots import tying_shots
    tying_shots(doc)
    App.closeDocument(doc.Name)


try:
    main()
except Exception:
    traceback.print_exc()
os._exit(0)
