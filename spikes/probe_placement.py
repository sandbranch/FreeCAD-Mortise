# Probe: a located shape assigned to obj.Shape inside a FeaturePython
# execute() loses its location (obj.Placement wins during recompute).
# Does baking the location into the geometry fix it?
import FreeCAD as App, Part, functools
print = functools.partial(print, flush=True)
V = App.Vector
PL = App.Placement(V(3600, 300, 0), App.Rotation(V(0, 1, 0), -90))

def located():
    b = Part.makeBox(3000, 200, 200, V(0, -100, -100))
    b.Placement = PL
    return b

def baked(shape):
    s = shape.copy()
    m = s.Placement.toMatrix()
    s.Placement = App.Placement()
    s.transformShape(m, True)   # copy=True: geometry rebuilt in place
    return s

class P:
    def __init__(self, obj, mode):
        obj.addProperty("App::PropertyString", "Mode").Mode = mode
        obj.Proxy = self
    def execute(self, obj):
        b = located()
        obj.Shape = baked(b) if obj.Mode == "baked" else b

doc = App.newDocument("pp")
print("expected bbox", located().BoundBox)
for mode in ("located", "baked"):
    o = doc.addObject("Part::FeaturePython", mode)
    P(o, mode)
doc.recompute()
for o in doc.Objects:
    s = o.Shape
    print(o.Name, "bbox", s.BoundBox, "obj.Placement", o.Placement)
b = baked(located())
print("baked faces planar:", all(f.Surface.TypeId == "Part::GeomPlane" for f in b.Faces))
print("SPIKE-OK")
