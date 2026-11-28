# Spike A3: Member (definition) -> Joint -> Timber (machined output).
# Run: spikes/run.sh spikes/spike_a3_split.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD as App

import arch_a
import scenario
from checks import print

V = App.Vector


class Adapter:
    def setup(self, doc):
        pm = arch_a.make_member(doc, "PostMember", V(0, 0, 0), V(0, 0, 3000), 200, 200)
        bm = arch_a.make_member(doc, "BeamMember", V(2000, 0, 2500), V(0, 0, 2500), 150, 200)
        self.post = arch_a.make_timber(doc, "Post", pm)
        self.beam = arch_a.make_timber(doc, "Beam", bm)
        self.joint = arch_a.connect(doc, "Joint", self.beam, self.post)
        self.doc = doc

    def rebind(self, doc):
        self.doc = doc
        self.post, self.beam = doc.getObject("Post"), doc.getObject("Beam")
        self.joint = doc.getObject("Joint")

    def _m(self, which):
        return (self.post if which == "post" else self.beam).Member

    def set_member(self, which, **kw):
        m = self._m(which)
        for k, v in kw.items():
            setattr(m, k.capitalize(), v)

    def get_member(self, which):
        m = self._m(which)
        return dict(start=V(m.Start), end=V(m.End), width=m.Width.Value,
                    height=m.Height.Value, roll=m.Roll.Value)

    def set_joint(self, through=None, depth=None):
        if through is not None:
            self.joint.Through = through
        if depth is not None:
            self.joint.Depth = depth

    def shapes(self):
        return self.beam.Shape, self.post.Shape

    def geoms(self):
        return (arch_a.geom_of(self.beam.Member), arch_a.geom_of(self.post.Member),
                arch_a.joint_params(self.joint))


doc, fails = scenario.run(Adapter(), "spike_a3")
print("DAG order:", [o.Name for o in doc.TopologicalSortedObjects])
if not fails:
    print("SPIKE-OK")
