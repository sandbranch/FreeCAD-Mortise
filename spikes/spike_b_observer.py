# Spike B: joint data on the timbers + document-level solver (observer).
# Runs the full scenario twice: B0 without the solver (to show what the
# DAG alone does), B1 with it.
# Run: spikes/run.sh spikes/spike_b_observer.py
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD as App

import arch_a
import arch_b
import checks
import scenario
from checks import print

V = App.Vector


class Adapter:
    def setup(self, doc):
        self.doc = doc
        self.post = doc.addObject("Part::FeaturePython", "Post")
        self.beam = doc.addObject("Part::FeaturePython", "Beam")
        arch_b.BTimber(self.post)
        arch_b.BTimber(self.beam)
        self.post.Start, self.post.End = V(0, 0, 0), V(0, 0, 3000)
        self.post.Width = self.post.Height = 200
        self.beam.Start, self.beam.End = V(2000, 0, 2500), V(0, 0, 2500)
        self.beam.Width, self.beam.Height = 150, 200
        self.beam.Joints = json.dumps([dict(id="J1", role="tenon", partner="Post",
                                            through=True)])
        self.post.Joints = json.dumps([dict(id="J1", role="mortise", partner="Beam")])

    def rebind(self, doc):
        self.doc = doc
        self.post, self.beam = doc.getObject("Post"), doc.getObject("Beam")

    def _o(self, which):
        return self.post if which == "post" else self.beam

    def set_member(self, which, **kw):
        o = self._o(which)
        for k, v in kw.items():
            setattr(o, k.capitalize(), v)

    def get_member(self, which):
        m = self._o(which)
        return dict(start=V(m.Start), end=V(m.End), width=m.Width.Value,
                    height=m.Height.Value, roll=m.Roll.Value)

    def set_joint(self, through=None, depth=None):
        es = arch_b.entries(self.beam)
        if through is not None:
            es[0]["through"] = through
        if depth is not None:
            es[0]["depth"] = depth
        self.beam.Joints = json.dumps(es)

    def shapes(self):
        return self.beam.Shape, self.post.Shape

    def geoms(self):
        e = arch_b.entries(self.beam)[0]
        return (arch_a.geom_of(self.beam), arch_a.geom_of(self.post),
                arch_b._params(e))


print("######## B0: joint data on timbers, NO solver")
checks._failures.clear()
doc, f0 = scenario.run(Adapter(), "spike_b0", do_save=False, do_undo=False)
App.closeDocument(doc.Name)

print("\n######## B1: joint data on timbers + observer solver")
checks._failures.clear()
solver = arch_b.install_solver()
doc, f1 = scenario.run(Adapter(), "spike_b1")
print("solver touches (first 10):", solver.log[:10], "total", len(solver.log))
print("\nB0 failed checks: %d, B1 failed checks: %d" % (len(f0), len(f1)))
if not f1:
    print("SPIKE-OK")
