# Probe: Arch/BIM Structure conventions in FreeCAD 1.1.4 (axis, nodes, section).
import FreeCAD as App, functools
print = functools.partial(print, flush=True)
import Arch
doc = App.newDocument("parch")
col = Arch.makeStructure(length=150, width=200, height=3000)
beam = Arch.makeStructure(length=4000, width=150, height=250)
doc.recompute()
for s in (col, beam):
    sh = s.Shape
    print(s.Name, "Role", getattr(s, "IfcType", None), "L W H", s.Length, s.Width, s.Height)
    print("  valid", sh.isValid(), "bbox", sh.BoundBox)
    print("  Nodes", list(s.Nodes), "Placement", s.Placement)
    print("  Normal", s.Normal, "Tool", getattr(s, "Tool", None), "Base", s.Base)
    print("  props", [p for p in s.PropertiesList if p in ("Additions","Subtractions","Nodes","Profile","ComputedLength","FaceMaker","ExtrusionPath","BasePerpendicularToTool")])
print("SPIKE-OK")
