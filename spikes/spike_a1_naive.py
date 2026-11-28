# Spike A1 / A2: one object per timber that both holds its parameters and
# carries its joints.
#   A1: Beam.Joints is a normal PropertyLinkList and Joint links both
#       beams: beam -> joint -> beam, a dependency cycle. This is the
#       shape of FreeCAD-Timber's design (machining in the beam's
#       Subtractions, machining linking the beam).
#   A2: same, but Beam.Joints is App::PropertyLinkListHidden, which the
#       probe showed is NOT a dependency edge. No cycle, but does the
#       tenon beam update when only the post moves?
# Run: spikes/run.sh spikes/spike_a1_naive.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD as App

import arch_a
import checks
import mortise_core as mc
from checks import check, print

V = App.Vector


def build(doc, joints_type):
    post = doc.addObject("Part::FeaturePython", "Post")
    beam = doc.addObject("Part::FeaturePython", "Beam")
    for o in (post, beam):
        # add Joints first with the chosen link type; NaiveBeam's own
        # _add then skips it
        arch_a._add(o, joints_type, "Joints", "Member", "joints")
        arch_a.NaiveBeam(o)
    post.Start, post.End, post.Width, post.Height = V(0, 0, 0), V(0, 0, 3000), 200, 200
    beam.Start, beam.End, beam.Width, beam.Height = V(2000, 0, 2500), V(0, 0, 2500), 150, 200
    j = doc.addObject("Part::FeaturePython", "Joint")
    arch_a.NaiveJoint(j)
    j.TenonMember, j.MortiseMember = beam, post
    post.Joints = [j]
    beam.Joints = [j]
    return post, beam, j


def fit(post, beam, j, label):
    jg = arch_a.joint_geom(j)
    ts, ms = beam.Shape, post.Shape
    return checks.joint_fit(label, ts, ms, arch_a.geom_of(post), jg)


for variant, jt in (("A1 LinkList (cycle)", "App::PropertyLinkList"),
                    ("A2 LinkListHidden back-link", "App::PropertyLinkListHidden")):
    print("\n==== %s" % variant)
    doc = App.newDocument("a1")
    post, beam, j = build(doc, jt)
    print("  Beam.OutList", [o.Name for o in beam.OutList],
          " Joint.OutList", [o.Name for o in j.OutList])
    checks.recompute(doc, "initial")
    fit(post, beam, j, "initial")
    print("  -- move post +100 x and widen to 260 (only the post is edited)")
    post.Start, post.End, post.Width = V(100, 0, 0), V(100, 0, 3000), 260
    print("  touched before recompute:",
          [o.Name for o in doc.Objects if "Touched" in o.State])
    checks.recompute(doc, "after post move")
    fit(post, beam, j, "after post move")
    App.closeDocument(doc.Name)

print("\nexpected failures above are the finding; spike ran to completion")
print("SPIKE-OK")
