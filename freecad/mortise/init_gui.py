"""Mortise workbench registration (loaded by FreeCAD as freecad.mortise.init_gui)."""

import os

import FreeCADGui as Gui

ICON = os.path.join(os.path.dirname(__file__), "resources", "icons", "mortise.svg")


class MortiseWorkbench(Gui.Workbench):
    MenuText = "Mortise"
    ToolTip = "Timber framing: members and mortise-and-tenon joints"
    Icon = ICON

    def Initialize(self):
        from . import commands

        self.appendToolbar("Mortise", commands.TOOLBAR)
        self.appendMenu("Mortise", commands.MENU)

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(MortiseWorkbench())
