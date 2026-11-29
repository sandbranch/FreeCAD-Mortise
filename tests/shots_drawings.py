"""Shop drawing pages exported to SVG with TechDrawGui (needs the GUI), from
the documents fc_drawings_test.py saves. Run under Xvfb:

  xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11 \\
      --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD tests/shots_drawings.py
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402


def main(f):
    fc.use_package()
    import FreeCAD as App
    import FreeCADGui as Gui
    from freecad.mortise import drawings
    Gui.getMainWindow().resize(1600, 1100)
    # the frame document's 18 pages took minutes to render in the GUI and
    # were not waited for; the girt page shows the layout
    import time
    for fn, pages in (("shop_girt.FCStd", ("Shop_Girt", "ShopChain_Girt")),
                      ("shop_frame.FCStd", ("Shop_PostA0", "Shop_PlateA", "Shop_Tie0",
                                            "Shop_TieBraceA0", "Shop_WallBraceA0R"))):
        t0 = time.time()
        doc = App.openDocument(os.path.join(fc.OUT, fn))
        f.write("open %s %.1f s\n" % (fn, time.time() - t0))
        doc.recompute()
        f.write("recompute %.1f s\n" % (time.time() - t0))
        f.flush()
        for name in pages:
            page = doc.getObject(name)
            Gui.getDocument(doc.Name).getObject(name).show()   # pages render in a view
            for _ in range(5):
                Gui.updateGui()
            out = drawings.export_svg(page, os.path.join(fc.OUT, name.lower() + ".svg"))
            f.write("saved %s %d (%.1f s)\n" % (out, os.path.getsize(out), time.time() - t0))
            f.flush()
        App.closeDocument(doc.Name)


def finish():
    with open(os.path.join(fc.OUT, "shots_drawings.txt"), "w") as f:
        try:
            main(f)
            f.write("SHOTS_OK\n")
        except Exception:
            f.write(traceback.format_exc())
    os._exit(0)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(2000, finish)
