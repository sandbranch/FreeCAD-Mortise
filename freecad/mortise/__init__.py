"""Mortise: timber framing joinery workbench for FreeCAD.

The package root and ``core`` stay free of FreeCAD imports so the geometry
core can be tested with plain pytest. ``shapes`` (OCCT solids), ``features``
(document objects) and the GUI modules import FreeCAD.
"""

__version__ = "0.2.0"
