# Probe: does removeSplitter() drop a shape's Placement in FreeCAD 1.1.4?
import FreeCAD as App, Part, functools
print = functools.partial(print, flush=True)
V = App.Vector
b = Part.makeBox(10, 10, 10)
b.Placement = App.Placement(V(100, 0, 0), App.Rotation(V(0, 1, 0), 90))
far = Part.makeBox(1, 1, 1, V(-500, -500, -500))
print("placed box        ", b.BoundBox)
print("removeSplitter    ", b.removeSplitter().BoundBox)
c = b.cut(far)
print("cut(disjoint)     ", c.BoundBox, "Placement", c.Placement)
print("cut.removeSplitter", c.removeSplitter().BoundBox)
t = b.copy(); t.transformShape(App.Matrix(), True)
print("baked via transformShape(identity, copy)", t.removeSplitter().BoundBox)
print("SPIKE-OK")
print("Solids[0] of placed box", b.Solids[0].BoundBox)
print("Solids[0] of removeSplitter", b.removeSplitter().Solids[0].BoundBox)
doc = App.newDocument("ps")
o = doc.addObject("Part::Feature", "F")
o.Shape = b
s = o.Shape
print("Part::Feature.Shape = placed box ->", s.BoundBox, "obj.Placement", o.Placement)
o.Shape = b.removeSplitter()
s = o.Shape
print("Part::Feature.Shape = placed box.removeSplitter() ->", s.BoundBox)
print("SPIKE-OK2")
