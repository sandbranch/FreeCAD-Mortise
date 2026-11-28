# Probe for step 1 open questions (FreeCAD 1.1.4):
#  - App::FeaturePython (no Shape) upstream of Part::FeaturePython: does an
#    edit propagate through recompute?
#  - removeObject of a linked object: are links in a PropertyLinkList
#    dropped automatically? does undo bring them back?
#  - which proxy hooks fire on removal headless?
import FreeCAD as App
import Part

log = []
def p(*a):
    s = " ".join(str(x) for x in a); log.append(s); print(s, flush=True)

class M:
    def __init__(self, o):
        o.addProperty("App::PropertyLength", "W", "M", "")
        o.W = 10
        o.Proxy = self
    def execute(self, o):
        p("exec M")

class J:
    def __init__(self, o):
        o.addProperty("App::PropertyLink", "A", "J", "")
        o.Proxy = self
    def execute(self, o):
        p("exec J", o.A.W.Value)
    def onChanged(self, o, prop):
        if prop == "A":
            p("J.onChanged A restoring=%s" % o.Document.Restoring)
    def onRemovedFromDocument(self, o):
        p("J.onRemovedFromDocument")
    def unsetupObject(self, o):
        p("J.unsetupObject")
    def onBeforeDelete(self, o):
        p("J.onBeforeDelete")

class T:
    def __init__(self, o):
        o.addProperty("App::PropertyLink", "M", "T", "")
        o.addProperty("App::PropertyLinkList", "Js", "T", "")
        o.Proxy = self
    def execute(self, o):
        p("exec T", [j.Name for j in o.Js])
        o.Shape = Part.makeBox(o.M.W.Value, 1, 1)

doc = App.newDocument("probe")
doc.UndoMode = 1
m = doc.addObject("App::FeaturePython", "M"); M(m)
j1 = doc.addObject("App::FeaturePython", "J1"); J(j1); j1.A = m
j2 = doc.addObject("App::FeaturePython", "J2"); J(j2); j2.A = m
t = doc.addObject("Part::FeaturePython", "T"); T(t); t.M = m; t.Js = [j1, j2]
doc.recompute()
p("M has Shape attr:", hasattr(m, "Shape"), "M.State", m.State)
m.W = 20
p("touched after edit:", [o.Name for o in doc.Objects if "Touched" in o.State])
doc.recompute()
p("T box len", t.Shape.BoundBox.XLength)
doc.openTransaction("del")
doc.removeObject("J1")
doc.commitTransaction()
p("after remove J1: T.Js =", [j.Name for j in t.Js], "T.State", t.State)
doc.recompute()
doc.undo()
p("after undo: objects", [o.Name for o in doc.Objects], "T.Js =", [j.Name for j in t.Js])
doc.recompute()
p("states", [(o.Name, o.State) for o in doc.Objects])
import os
path = os.path.expanduser("~/store/code/sandbranch/FreeCAD-Mortise/spikes/out/probe_links.FCStd")
doc.saveAs(path); App.closeDocument("probe")
doc = App.openDocument(path)
p("reopened, states", [(o.Name, o.State) for o in doc.Objects])
p("PROBE-DONE")
