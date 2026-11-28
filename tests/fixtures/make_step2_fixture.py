"""Makes tests/fixtures/step2_joints.FCStd and step2_volumes.json.

Run once at commit cf3b0e6 (step 2, before the tradition layer existed):
    flatpak run --command=FreeCADCmd org.freecad.FreeCAD \
        "$PWD/tests/fixtures/make_step2_fixture.py"
The file is the "old file" for the step 3 migration test: it must open
with every joint on the "Placeholder (step 2)" tradition and every timber
volume unchanged. It holds a joint of every step 2 type, a plain pinned
mortise and tenon (DrawboreOffset 0, which meant "no drawbore" in step 2)
and a blind tenon with no clearance.
"""
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
out = open(os.path.join(HERE, "make_step2_fixture.log"), "w")
try:
    import freecad
    freecad.__path__.append(os.path.join(ROOT, "freecad"))
    import FreeCAD as App
    from freecad.mortise import features
    doc = App.newDocument("Step2")
    p1 = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post1", doc=doc)
    p2 = features.make_timber((3000, 0, 0), (3000, 0, 3000), 200, 200, label="Post2", doc=doc)
    g1 = features.make_timber((0, 0, 2400), (1500, 0, 2400), 150, 220, label="GirtL", doc=doc)
    g2 = features.make_timber((1500, 0, 2400), (3000, 0, 2400), 150, 220, label="GirtR", doc=doc)
    sill = features.make_timber((-600, 0, -100), (3600, 0, -100), 200, 200, label="Sill", doc=doc)
    joist = features.make_timber((1500, -1000, -100), (1500, 1000, -100), 200, 200, label="Joist", doc=doc)
    tie = features.make_timber((0, 1500, 1200), (0, 0, 1200), 120, 160, label="Tie", doc=doc)
    rail = features.make_timber((3000, 1500, 1200), (3000, 0, 1200), 120, 160, label="Rail", doc=doc)
    features.make_joint(g1, p1, label="PegM", Pegs=2, TenonWidth=180, PegDiameter=22)
    features.make_joint(g2, p2, label="TuskM", JointType="TuskTenon")
    features.make_joint(g1, g2, label="ScarfM", JointType="Scarf", Pegs=2)
    features.make_joint(sill, joist, label="CrossM", JointType="HalfLap")
    features.make_joint(tie, p1, label="PlainPinned", Through=False, Pegs=1, DrawboreOffset=0)
    features.make_joint(rail, p2, label="BlindAuto", Through=False)
    doc.recompute()
    bad = [(o.Name, o.State) for o in doc.Objects if set(o.State) & {"Touched", "Invalid", "Error"}]
    vols = {o.Name: o.Shape.Volume for o in doc.Objects if o.Name in
            ("Post1", "Post2", "GirtL", "GirtR", "Sill", "Joist", "Tie", "Rail")}
    doc.saveAs(os.path.join(HERE, "step2_joints.FCStd"))
    json.dump({"volumes": vols}, open(os.path.join(HERE, "step2_volumes.json"), "w"), indent=1)
    out.write("bad=%s\nvols=%s\nFIXTURE_OK\n" % (bad, vols))
except Exception:
    out.write(traceback.format_exc())
out.close()
