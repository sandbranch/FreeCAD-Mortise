"""Refresh a frozen shop drawing page when it is selected (GUI only).

Shop drawing pages are made frozen (``drawings._page_steps``): TechDraw
keeps no projection in the file and does not recompute a frozen page when
the document opens, so after opening a document its pages would show
empty. Instead of recomputing every page on open (what made a frame with
18 pages slow, see CLAUDE.md), a page is projected the first time it, or
one of its views, is selected in the tree (double-clicking a page to open
it selects it first). Installed once, when a Mortise document's objects
load with the GUI up.
"""

import FreeCAD as App

_OBSERVER = None


def _page_of(obj):
    if obj is None:
        return None
    if obj.TypeId == "TechDraw::DrawPage":
        return obj if obj.Name.startswith("Shop_") else None
    for o in getattr(obj, "InList", []):
        if o.TypeId == "TechDraw::DrawPage" and o.Name.startswith("Shop_"):
            return o
    return None


def needs_refresh(page):
    views = [v for v in page.Views if v.TypeId == "TechDraw::DrawViewPart"]
    return bool(views) and not all(v.getVisibleEdges() for v in views)


class _Observer:
    def __init__(self):
        self.busy = False

    def addSelection(self, doc, obj, sub, pnt):
        if self.busy:
            return
        try:
            d = App.getDocument(doc)
            page = _page_of(d.getObject(obj))
        except Exception:
            return
        if page is None or not needs_refresh(page):
            return
        from PySide import QtCore
        QtCore.QTimer.singleShot(0, lambda: self.refresh(d, page.Name))

    def refresh(self, doc, name):
        from . import drawings
        page = doc.getObject(name)
        if page is None or self.busy:
            return
        self.busy = True
        try:
            drawings.refresh_shop_drawings(doc, [page])
            App.Console.PrintMessage("Mortise: projected shop drawing %s\n" % page.Label)
        finally:
            self.busy = False


def install():
    global _OBSERVER
    if _OBSERVER is not None or not App.GuiUp:
        return _OBSERVER
    import FreeCADGui as Gui
    _OBSERVER = _Observer()
    Gui.Selection.addObserver(_OBSERVER)
    return _OBSERVER
