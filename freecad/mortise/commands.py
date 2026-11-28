"""GUI commands. Each one ends in a single undo step (the task panels open
and commit or abort a document transaction)."""

import FreeCAD as App
import FreeCADGui as Gui

from . import features, taskpanels


def _selected_timbers():
    out = []
    for o in Gui.Selection.getSelection():  # in selection order
        if features.is_type(o, features.Member):
            o = features.timber_of(o) or o
        if features.is_type(o, features.Timber) and o not in out:
            out.append(o)
    return out


class NewTimberCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("timber"),
                "MenuText": "New timber",
                "ToolTip": "New timber along a selected line or edge, between two "
                           "selected vertices, or from two points picked in the "
                           "3D view; set its section in the task panel"}

    def IsActive(self):
        return not Gui.Control.activeDialog()

    def Activated(self):
        doc = App.ActiveDocument or App.newDocument("Frame")
        preset = taskpanels.preset_from_selection()
        kw = {}
        if preset:
            kw = {"start": preset[0], "end": preset[1]}
        Gui.Selection.clearSelection()
        taskpanels.show_timber_panel(doc=doc, **kw)


class MortiseTenonCommand:
    def GetResources(self):
        return {"Pixmap": features.icon("joint"),
                "MenuText": "Mortise and tenon",
                "ToolTip": "Square-cut mortise and tenon between two selected "
                           "timbers: select the tenon timber first, then the one "
                           "that receives the mortise"}

    def IsActive(self):
        return len(_selected_timbers()) == 2 and not Gui.Control.activeDialog()

    def Activated(self):
        tenon, mortise = _selected_timbers()[:2]
        Gui.Selection.clearSelection()
        taskpanels.show_joint_panel(tenon=tenon, mortise=mortise)


class RepairLinksCommand:
    def GetResources(self):
        return {"MenuText": "Repair joint links",
                "ToolTip": "Make every timber's Joints list match the joints that "
                           "reference its member (normally automatic)"}

    def IsActive(self):
        return App.ActiveDocument is not None

    def Activated(self):
        doc = App.ActiveDocument
        doc.openTransaction("Repair joint links")
        n = features.sync_links(doc)
        doc.commitTransaction()
        doc.recompute()
        App.Console.PrintMessage("Mortise: %d timber(s) relinked\n" % n)


Gui.addCommand("Mortise_NewTimber", NewTimberCommand())
Gui.addCommand("Mortise_MortiseTenon", MortiseTenonCommand())
Gui.addCommand("Mortise_RepairLinks", RepairLinksCommand())

TOOLBAR = ["Mortise_NewTimber", "Mortise_MortiseTenon"]
MENU = TOOLBAR + ["Separator", "Mortise_RepairLinks"]
