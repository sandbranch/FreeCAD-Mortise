# Probe: what a boolean with an empty result does in FreeCAD 1.1.4.
import FreeCAD as App, Part, functools
print = functools.partial(print, flush=True)
V = App.Vector
a = Part.makeBox(10, 10, 10)
b = Part.makeBox(20, 20, 20, V(-5, -5, -5))     # contains a
far = Part.makeBox(1, 1, 1, V(100, 0, 0))
for label, f in (("a.cut(b) (a fully removed)", lambda: a.cut(b)),
                 ("a.common(far) (disjoint)", lambda: a.common(far)),
                 ("a.cut(b).cut(far) (cut of empty)", lambda: a.cut(b).cut(far))):
    try:
        r = f()
        print(label, "->", r.ShapeType, "null", r.isNull(), "vol", r.Volume)
    except Exception as e:
        print(label, "-> raises", type(e).__name__, e)
print("SPIKE-OK")
