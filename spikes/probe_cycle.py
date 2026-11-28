# Probe: how FreeCAD 1.1 reacts to a two-object link cycle, and whether
# App::PropertyLinkHidden counts as a dependency edge.
import FreeCAD as App, Part, sys, functools
print = functools.partial(print, flush=True)

class P:
    def __init__(self, obj, kind):
        obj.addProperty("App::PropertyLength", "Size").Size = 10
        obj.addProperty(kind, "Other")
        obj.Proxy = self
    def execute(self, obj):
        print("  execute", obj.Name)
        obj.Shape = Part.makeBox(obj.Size, obj.Size, obj.Size)

for kind in ("App::PropertyLink", "App::PropertyLinkHidden"):
    print("==", kind)
    doc = App.newDocument("probe")
    a = doc.addObject("Part::FeaturePython", "A"); P(a, kind)
    b = doc.addObject("Part::FeaturePython", "B"); P(b, kind)
    a.Other = b
    try:
        b.Other = a
        print("  assignment accepted")
    except Exception as e:
        print("  assignment raised:", type(e).__name__, e)
    r = doc.recompute()
    print("  recompute returned", r)
    print("  A.State", a.State, "B.State", b.State)
    print("  A.OutList", [o.Name for o in a.OutList])
    try:
        print("  A.OutListRecursive", [o.Name for o in a.OutListRecursive])
    except Exception as e:
        print("  A.OutListRecursive raised:", e)
    try:
        print("  doc.TopologicalSortedObjects",
              [o.Name for o in doc.TopologicalSortedObjects])
    except Exception as e:
        print("  TopologicalSortedObjects raised:", e)
    b.Size = 20
    r = doc.recompute()
    print("  after B.Size change recompute returned", r, "A.State", a.State)
    App.closeDocument(doc.Name)
print("SPIKE-OK")
