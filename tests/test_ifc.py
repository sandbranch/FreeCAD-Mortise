"""IFC class choice for timbers (freecad/mortise/ifc.py, pure part).

The export itself needs FreeCAD and IfcOpenShell: tests/fc_ifc_test.py.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import frames, ifc  # noqa: E402


def test_roles():
    assert ifc.classify("post", (0, 0, 1)) == ("IfcColumn", "COLUMN")
    assert ifc.classify("tie", (1, 0, 0)) == ("IfcBeam", "BEAM")
    assert ifc.classify("purlin", (1, 0, 0)) == ("IfcMember", "PURLIN")
    assert ifc.classify("principal", (0.7, 0, 0.7)) == ("IfcMember", "RAFTER")
    assert ifc.classify("collar", (1, 0, 0)) == ("IfcMember", "COLLAR")
    assert ifc.classify("windbrace", (0.5, 0.5, 0.7)) == ("IfcMember", "BRACE")


def test_by_axis_without_role():
    a = math.radians(4)
    assert ifc.classify("", (math.sin(a), 0, math.cos(a)))[0] == "IfcColumn"
    assert ifc.classify("", (math.cos(a), 0, math.sin(a)))[0] == "IfcBeam"
    assert ifc.classify("", (0.6, 0, 0.8)) == ("IfcMember", "BRACE")
    assert ifc.classify("something else", (0, 1, 0))[0] == "IfcBeam"


def test_every_frame_role_has_a_class():
    roles = set()
    for roof in ("None", "Coupled rafters", "Principal trusses"):
        members, _j, _t = frames.box_frame(2, "Curved", True, roof, dict(frames.DEFAULTS))
        roles |= {m.role for m in members}
    assert roles and roles <= set(ifc.ROLE_CLASS), roles - set(ifc.ROLE_CLASS)
