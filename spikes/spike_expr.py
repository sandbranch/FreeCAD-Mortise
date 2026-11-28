# Spike: parameters driven by a Spreadsheet through expressions, the
# normal way a parametric frame is driven. Expression values are applied
# DURING recompute, so this tests whether each architecture propagates a
# change that never passes through a user-level property edit.
# Run: spikes/run.sh spikes/spike_expr.py
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import FreeCAD as App

import arch_a
import arch_b
import checks
import mortise_core as mc
from checks import check, print

V = App.Vector


def sheet(doc):
    s = doc.addObject("Spreadsheet::Sheet", "Params")
    s.set("A1", "200")
    s.setAlias("A1", "post_w")
    s.set("A2", "0")
    s.setAlias("A2", "post_x")
    return s


def run_a3():
    print("\n==== A3 split, post driven by spreadsheet")
    doc = App.newDocument("ea3")
    s = sheet(doc)
    pm = arch_a.make_member(doc, "PostMember", V(0, 0, 0), V(0, 0, 3000), 200, 200)
    bm = arch_a.make_member(doc, "BeamMember", V(2000, 0, 2500), V(0, 0, 2500), 150, 200)
    post = arch_a.make_timber(doc, "Post", pm)
    beam = arch_a.make_timber(doc, "Beam", bm)
    j = arch_a.connect(doc, "Joint", beam, post)
    pm.setExpression("Width", "Params.post_w")
    pm.setExpression("Height", "Params.post_w")
    pm.setExpression(".Start.x", "Params.post_x")
    pm.setExpression(".End.x", "Params.post_x")
    checks.recompute(doc, "initial")
    for w, x in ((260, 0), (260, 150), (180, -250)):
        s.set("post_w", str(w))
        s.set("post_x", str(x))
        print(" -- sheet: post_w=%s post_x=%s" % (w, x))
        check(checks.recompute(doc, "sheet change"), "recompute clean")
        check(abs(pm.Width.Value - w) < 1e-9 and abs(pm.Start.x - x) < 1e-9,
              "expressions applied (Width %.1f, Start.x %.1f)" % (pm.Width.Value, pm.Start.x))
        checks.joint_fit("A3 w=%s x=%s" % (w, x), beam.Shape, post.Shape,
                         arch_a.geom_of(pm), arch_a.joint_geom(j))
    App.closeDocument(doc.Name)


def run_b1(beam_first):
    print("\n==== B1 observer, post driven by spreadsheet, %s created first"
          % ("Beam" if beam_first else "Post"))
    arch_b.install_solver()
    doc = App.newDocument("eb1")
    if beam_first:
        beam = doc.addObject("Part::FeaturePython", "Beam")
        s = sheet(doc)
        post = doc.addObject("Part::FeaturePython", "Post")
    else:
        s = sheet(doc)
        post = doc.addObject("Part::FeaturePython", "Post")
        beam = doc.addObject("Part::FeaturePython", "Beam")
    arch_b.BTimber(post)
    arch_b.BTimber(beam)
    post.Start, post.End, post.Width, post.Height = V(0, 0, 0), V(0, 0, 3000), 200, 200
    beam.Start, beam.End, beam.Width, beam.Height = V(2000, 0, 2500), V(0, 0, 2500), 150, 200
    beam.Joints = json.dumps([dict(id="J1", role="tenon", partner="Post")])
    post.Joints = json.dumps([dict(id="J1", role="mortise", partner="Beam")])
    post.setExpression("Width", "Params.post_w")
    post.setExpression("Height", "Params.post_w")
    post.setExpression(".Start.x", "Params.post_x")
    post.setExpression(".End.x", "Params.post_x")
    checks.recompute(doc, "initial")
    print("  DAG order:", [o.Name for o in doc.TopologicalSortedObjects])
    for w, x in ((260, 0), (260, 150), (180, -250)):
        s.set("post_w", str(w))
        s.set("post_x", str(x))
        print(" -- sheet: post_w=%s post_x=%s" % (w, x))
        clean = checks.recompute(doc, "sheet change (one recompute)")
        check(clean, "one recompute leaves nothing touched")
        jg = mc.joint_geometry(arch_a.geom_of(beam), arch_a.geom_of(post),
                               arch_b._params(arch_b.entries(beam)[0]))
        checks.joint_fit("B1 w=%s x=%s after ONE recompute" % (w, x),
                         beam.Shape, post.Shape, arch_a.geom_of(post), jg)
        if not clean:
            checks.recompute(doc, "second recompute")
            checks.joint_fit("B1 after SECOND recompute", beam.Shape, post.Shape,
                             arch_a.geom_of(post), jg)
    App.closeDocument(doc.Name)


run_a3()
fa3 = len(checks.failures())
run_b1(False)
fb = len(checks.failures())
run_b1(True)
print("\nA3 failed checks: %d, B1 (post first): %d, B1 (beam first): %d"
      % (fa3, fb - fa3, len(checks.failures()) - fb))
print("SPIKE-OK")
