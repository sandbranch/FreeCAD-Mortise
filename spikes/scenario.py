# The common post-and-beam test sequence, run against any architecture
# through a small adapter:
#   adapter.setup(doc)                 create post, beam, joint
#   adapter.rebind(doc)                re-find objects after reopen
#   adapter.set_member(which, **kw)    which in ("post", "beam"); kw any of
#                                      start, end, width, height, roll
#   adapter.get_member(which) -> dict  same keys
#   adapter.set_joint(**kw)            through, depth
#   adapter.shapes() -> (tenon_final, mortise_final)
#   adapter.geoms() -> (tenon MemberGeom, mortise MemberGeom, JointParams)

import os

import FreeCAD as App

import checks
import mortise_core as mc
from checks import check, print

V = App.Vector
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def _fit(ad, label, formula=True):
    t, m, jp = ad.geoms()
    jg = mc.joint_geometry(t, m, jp)
    ts, ms = ad.shapes()
    return checks.joint_fit(label, ts, ms, m, jg, formula)


def step(doc, ad, label, formula=True, **changes):
    print("\n-- %s" % label)
    for which, kw in changes.items():
        ad.set_member(which, **kw)
    ok = checks.recompute(doc, label)
    check(ok, "recompute clean (no touched/invalid objects, no cycle)")
    _fit(ad, label, formula)


def run(ad, name, do_save=True, do_undo=True):
    os.makedirs(OUT, exist_ok=True)
    doc = App.newDocument(name)
    ad.setup(doc)
    step(doc, ad, "1 initial: through tenon, beam end at post axis")
    step(doc, ad, "2a move post +100 along beam axis (beam overlaps)",
         post=dict(start=V(100, 0, 0), end=V(100, 0, 3000)))
    step(doc, ad, "2b move post to x=-300 (beam end short of post)",
         post=dict(start=V(-300, 0, 0), end=V(-300, 0, 3000)))
    step(doc, ad, "3 move post sideways y=+20 (mortise off centre)",
         post=dict(start=V(-300, 20, 0), end=V(-300, 20, 3000)))
    step(doc, ad, "4 rotate beam 90 deg about post axis (enters other face)",
         post=dict(start=V(0, 0, 0), end=V(0, 0, 3000)),
         beam=dict(start=V(0, 2000, 2500), end=V(0, 0, 2500)))
    step(doc, ad, "5 change sections: post 250x250, beam 120x240",
         post=dict(width=250, height=250), beam=dict(width=120, height=240))
    step(doc, ad, "6 rotate BOTH 30 deg in plan (post roll 30, beam at 30 deg), beam to z=2000",
         post=dict(roll=30),
         beam=dict(start=V(1732.0508, 1000, 2000), end=V(0, 0, 2000)))
    step(doc, ad, "7 roll post back to 0: beam now enters 30 deg oblique",
         post=dict(roll=0))
    print("\n-- 8 blind tenon (still oblique)")
    ad.set_joint(through=False)
    check(checks.recompute(doc, "8"), "recompute clean")
    _fit(ad, "8 blind")
    step(doc, ad, "9 swap beam start/end (tenon now on start end)",
         beam=dict(start=V(0, 0, 2000), end=V(1732.0508, 1000, 2000)))
    step(doc, ad, "10 translate both timbers by (500,500,-100)",
         post=dict(start=V(500, 500, -100), end=V(500, 500, 2900)),
         beam=dict(start=V(500, 500, 1900), end=V(2232.0508, 1500, 1900)))

    if do_save:
        print("\n-- 11 save, close, reopen")
        path = os.path.join(OUT, name + ".FCStd")
        ts, ms = ad.shapes()
        vt, vm = ts.Volume, ms.Volume
        doc.saveAs(path)
        App.closeDocument(doc.Name)
        doc = App.openDocument(path)
        ad.rebind(doc)
        ts, ms = ad.shapes()
        check(abs(ts.Volume - vt) < 1e-6 and abs(ms.Volume - vm) < 1e-6,
              "reopened shapes match saved (%.1f, %.1f)" % (ts.Volume, ms.Volume))
        bad = [(o.Name, o.State) for o in doc.Objects if o.State not in ([], ["Up-to-date"])]
        print("   states after open:", bad or "all clean")
        step(doc, ad, "11b after reopen: move post to (0,0,0)",
             post=dict(start=V(0, 0, 0), end=V(0, 0, 3000)),
             beam=dict(start=V(0, 0, 2000), end=V(1732.0508, 1000, 2000)))

    if do_undo:
        print("\n-- 12 undo")
        doc.UndoMode = 1
        ts, ms = ad.shapes()
        vt, vm = ts.Volume, ms.Volume
        before = ad.get_member("post")
        doc.openTransaction("move post")
        ad.set_member("post", start=V(0, 30, 0), end=V(0, 30, 3000),
                      width=300, height=300)
        doc.commitTransaction()
        checks.recompute(doc, "12 moved")
        _fit(ad, "12 moved")
        ts, ms = ad.shapes()
        check(abs(ts.Volume - vt) > 1, "move changed the tenon timber")
        doc.undo()
        after_undo = ad.get_member("post")
        check(after_undo == before, "post parameters restored by undo")
        check(checks.recompute(doc, "12 undone"), "recompute clean after undo")
        ts, ms = ad.shapes()
        check(abs(ts.Volume - vt) < 1e-6 and abs(ms.Volume - vm) < 1e-6,
              "both timbers back to pre-move volume after undo+recompute")
        _fit(ad, "12 undone")
        doc.redo()
        checks.recompute(doc, "12 redone")
        _fit(ad, "12 redone")

    fails = checks.failures()
    print("\n== %s: %d failed checks" % (name, len(fails)))
    for f in fails:
        print("   FAILED:", f)
    return doc, fails
