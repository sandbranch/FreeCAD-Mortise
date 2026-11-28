# Spike C: Arch/BIM Structure objects as the timber base.
#   C1: FreeCAD-Timber's own pattern, reproduced: a tenon/mortise
#       "machining" object links a face of the post Structure (LinkSub,
#       as TimberMachiningTenon.Face does) and is put in the post's
#       Subtractions. Post -> machining -> post.
#   C2: Arch Structure used only as the member definition (axis +
#       section, IFC semantics), then Joint -> Timber output objects as
#       in A3. Joints read Structure parameters, never Structure.Shape
#       faces.
# Run: spikes/run.sh spikes/spike_c_arch.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD as App

import Arch
import arch_a
import arch_c
import checks
import mortise_core as mc
import scenario
from checks import check, print

V = App.Vector

# ------------------------------------------------------------------ C1
print("==== C1: FreeCAD-Timber pattern (machining in Subtractions, links post face)")
doc = App.newDocument("c1")
post = Arch.makeStructure(length=200, width=200, height=3000, name="Post")
beam = Arch.makeStructure(length=2000, width=150, height=200, name="Beam")
beam.Placement = App.Placement(V(100, 0, 2400), App.Rotation())
doc.recompute()
m = doc.addObject("Part::FeaturePython", "MortiseMachining")
arch_c.FaceMachining(m)
# the post face the beam meets (+X face), picked by index as Timber did
pshape = post.Shape
fidx = [i for i, f in enumerate(pshape.Faces)
        if f.normalAt(0, 0).isEqual(V(1, 0, 0), 1e-9)][0]
m.Face = (post, "Face%d" % (fidx + 1))
m.Structure = beam
post.Subtractions = [m]
print("  post.OutList", [o.Name for o in post.OutList],
      " machining.OutList", [o.Name for o in m.OutList])
v0 = pshape.Volume
checks.recompute(doc, "C1 initial")
pshape = post.Shape
print("  post volume before %.0f after %.0f (mortise %s)"
      % (v0, pshape.Volume, "cut" if pshape.Volume < v0 - 1 else "NOT cut"))
post.Width = 260
checks.recompute(doc, "C1 after post width change")
pshape = post.Shape
print("  post volume now %.0f" % pshape.Volume)
App.closeDocument(doc.Name)

# ------------------------------------------------------------------ C2
print("\n==== C2: Arch Structure as member definition + Joint + Timber")
checks._failures.clear()


class Adapter:
    def setup(self, doc):
        ps = arch_c.make_structure_member(doc, "PostStructure", V(0, 0, 0), V(0, 0, 3000), 200, 200)
        bs = arch_c.make_structure_member(doc, "BeamStructure", V(2000, 0, 2500), V(0, 0, 2500), 150, 200)
        doc.recompute()
        for s in (ps, bs):
            sh = s.Shape
            box = mc.member_box(arch_c.geom_of_structure(s))
            check(abs(sh.Volume - box.Volume) < 1e-6 and sh.common(box).Volume > sh.Volume - 1e-3,
                  "%s: Arch shape coincides with geometry read from its properties" % s.Name)
        self.post = arch_c.make_timber(doc, "Post", ps)
        self.beam = arch_c.make_timber(doc, "Beam", bs)
        self.joint = arch_c.connect(doc, "Joint", self.beam, self.post)

    def rebind(self, doc):
        self.post, self.beam = doc.getObject("Post"), doc.getObject("Beam")
        self.joint = doc.getObject("Joint")

    def _s(self, which):
        return (self.post if which == "post" else self.beam).Member

    def set_member(self, which, **kw):
        s = self._s(which)
        cur = self.get_member(which)
        cur.update(kw)
        arch_c.set_structure(s, cur["start"], cur["end"], cur["width"],
                             cur["height"], cur["roll"])

    def get_member(self, which):
        return arch_c.structure_params(self._s(which))

    def set_joint(self, through=None, depth=None):
        if through is not None:
            self.joint.Through = through
        if depth is not None:
            self.joint.Depth = depth

    def shapes(self):
        return self.beam.Shape, self.post.Shape

    def geoms(self):
        return (arch_c.geom_of_structure(self.beam.Member),
                arch_c.geom_of_structure(self.post.Member),
                arch_a.joint_params(self.joint))


doc, fails = scenario.run(Adapter(), "spike_c2")
if not fails:
    print("SPIKE-OK")
