"""Headless FreeCAD tests for the frame system's independent parts and
the example library (freecad/mortise/framing, frameobj.py; step 4,
piece 37).

Run: tests/run_freecad_tests.sh framing   (also part of the default run)
Log: tests/out/fc_framing_test.txt, success marker MORTISE_FRAMING_OK.

Every check below runs after each build, sheet edit and rebuild: clean
recompute, every Member where the pure layout of the frame's recipe puts
it, every timber a valid single solid, zero interference between any two
timbers, no warnings, all joints valid, and the frame bookkeeping: union
of the plain timbers == the timbers + every mortise clearance + the peg
holes.

Sections
  G  a cruck house with timber-framed gables (box frame bents with
     principal rafters on the end lines, Alcock p97 code T), two bays: the
     principals' purlin trenches as deep as the blades' on the OCCT
     shapes; sheet edits of the bay length and the apex height
  B  the same frame rebuilt in place: cruck gables, a box frame bent
     between (Alcock p73), wall braces from the gable posts added; timbers
     that stay keep their objects
  L  every example of the library made as a Frame: recompute clean, valid
     single solids, no warnings, the timber count of the pure layout
  A  the A-frame cabin (framing/aframe.py), three bays: the rafters'
     outer faces meet at the apex Span tan(60) / 2 over the floor tie
     (Lantz p49: equilateral), each purlin housed PurlinTrench deep; sheet
     edits of the pitch and the span; rebuilt with a halved apex and a
     ridge, one couple without its collar
  R  save, reopen, full recompute, rebuild after reopening
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_framing_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, features, frameobj, framing, shapes
    from freecad.mortise.framing import library, presets

    chk = log.check

    def plain_body(timber):
        m = timber.Member
        sp = ep = None
        adds = []
        for j in features.joints_on(m):
            cut = features.result_of(j).cuts[0 if j.TenonMember == m else 1]
            if cut.end is True:
                ep = cut.end_plane
            elif cut.end is False:
                sp = cut.end_plane
            adds += [shapes.solid(x) for x in cut.adds]
        body = shapes.member_solid(features.frame_of(m), sp, ep)
        return body.fuse(adds) if adds else body

    def hole_solids(js):
        """Peg holes left empty (as fc_cruck_test): scarf and lap pegs run
        through both members; drawbored pegs leave the receiving holes
        outside the tenon (each tool clipped to its member) and the
        tenon's own holes."""
        holes = []
        for j in js:
            ct, cm = features.result_of(j).cuts
            if j.JointType in ("BridleScarf", "HalvedScarf", "Scarf"):
                holes += [shapes.solid(x) for c in (ct, cm) for x in c.subs
                          if isinstance(x, core.Cyl)]
                continue
            if j.JointType == "TongueFork":
                # the tongue is cut from its member, not added: its peg
                # hole is a region of that member (as the fork's holes are
                # of the other)
                for c, m in ((ct, j.TenonMember), (cm, j.MortiseMember)):
                    box = shapes.member_solid(features.frame_of(m), None, None)
                    holes += [shapes.solid(x).common(box) for x in c.regions
                              if isinstance(x, core.Cyl)]
                continue
            if j.JointType == "HalfLap":
                holes += [shapes.solid(x) for c in (ct, cm) for x in c.regions
                          if isinstance(x, core.Cyl)]
                continue
            intr = [shapes.solid(x) for x in cm.intrusions]
            adds = [shapes.solid(x) for x in ct.adds]
            box = shapes.member_solid(features.frame_of(j.MortiseMember), None, None)
            for x in cm.subs:
                if isinstance(x, core.Cyl):
                    h = shapes.solid(x).common(box)
                    holes.append(h.cut(intr) if intr else h)
            for x in ct.regions:
                if isinstance(x, core.Cyl) and adds:
                    holes.append(shapes.solid(x).common(adds[0].fuse(adds[1:])
                                                        if len(adds) > 1 else adds[0]))
        return [h for h in holes if h.Volume > 1e-9]

    def timbers_of(frame):
        doc = frame.Document
        out = {}
        for k, v in frame.Keys.items():
            if k.startswith("m:"):
                out[k[2:]] = doc.getObject(v.partition("|")[0])
        return out

    def check_frame(label, frame, books=True, topo=None):
        """``topo``: the values the frame was last built (or rebuilt) at,
        which decide its topology (rafters per bay, where runs split);
        a sheet edit moves the timbers but keeps the topology until the
        frame is rebuilt. Default: the sheet's values now."""
        doc = frame.Document
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        recipe = frameobj.recipe_of(frame)
        vals = frameobj.values_of(frame, recipe)
        ms, _js, _ts = framing.build(recipe, topo or vals)
        want = framing.member_frames(framing.place(ms, vals), vals)
        timbers = timbers_of(frame)
        ok &= chk(sorted(timbers) == sorted(want), "a timber for every member of the "
                  "recipe (%d)" % len(want))
        worst = 0.0
        for n, w in want.items():
            got = features.frame_of(timbers[n].Member)
            worst = max(worst, (got.start - w.start).length, (got.end - w.end).length,
                        abs(got.width - w.width), abs(got.height - w.height),
                        (got.y - w.y).length * 1000.0)
        ok &= chk(worst < 1e-6, "every Member where the layout puts it (worst %.2e)" % worst)
        ts = list(timbers.values())
        bad = [t.Label for t in ts if not (t.Shape.isValid() and len(t.Shape.Solids) == 1)]
        ok &= chk(bad == [], "every timber a valid single solid %s" % bad)
        warns = [(t.Label, list(t.Warnings)) for t in ts if t.Warnings]
        ok &= chk(warns == [], "no warnings %s" % warns[:3])
        js = [o for o in doc.Objects if features.is_type(o, features.Joint)
              and o.TenonMember in [t.Member for t in ts]]
        ok &= chk(all("Invalid" not in j.State for j in js), "all %d joints valid" % len(js))
        if not books:
            return ok
        clash = []
        for i in range(len(ts)):
            for k in range(i + 1, len(ts)):
                a, b = ts[i].Shape, ts[k].Shape
                bb = a.BoundBox
                bb.enlarge(1.0)
                if not bb.intersect(b.BoundBox):
                    continue
                v = a.common(b).Volume
                if v > TOL:
                    clash.append((ts[i].Label, ts[k].Label, round(v, 3)))
        ok &= chk(clash == [], "no interference between any two timbers %s" % clash)
        plain = [plain_body(t) for t in ts]
        union = plain[0].fuse(plain[1:])
        clear = sum(features.result_of(j).expected.get("clearance", 0.0) for j in js)
        holes = hole_solids(js)
        hole_space = union.common(holes[0].fuse(holes[1:])).Volume if holes else 0.0
        tot = sum(t.Shape.Volume for t in ts)
        diff = union.Volume - tot - clear - hole_space
        ok &= chk(abs(diff) < 0.05,
                  "union of the plain timbers %.2f == timbers %.2f + clearances %.2f + "
                  "peg holes %.2f (diff %.2e)" % (union.Volume, tot, clear, hole_space, diff))
        log("   %d timbers, %d joints, %d pegs" % (len(ts), len(js),
                                                  sum(j.LooseParts for j in js)))
        return ok

    def set_cell(frame, name, value):
        frame.Sheet.set(frame.Sheet.getCellFromAlias(name), repr(float(value)))

    def trench_depth(timber, purlin):
        """How far the purlin's box reaches into the plain body of the
        timber that carries it, measured square to the purlin's underside:
        the removed volume over the purlin's footprint on the carrier."""
        plain = plain_body(timber)
        cut = plain.common(shapes.member_solid(features.frame_of(purlin.Member), None, None))
        return cut.Volume

    # ------------------------------------------------------------ G
    log("\n== G: cruck house with timber-framed gables (Alcock p97, code T)")
    doc = App.newDocument("FramingG")
    doc.UndoMode = 1          # off by default in FreeCADCmd 1.1.4, on in 26.3
    ex = library.BY_KEY["cruck-box-gables"]
    fr, sheet, timbers, made = frameobj.make_frame(doc, ex.recipe(2), None, ex.title)
    chk(frameobj.is_frame(fr) and fr.Label == ex.title, "the example is a Frame")
    check_frame("G build", fr)
    t = timbers_of(fr)
    chk({"PostA0", "Tie0", "Principal0A", "Principal2B", "Blade1A"} <= set(t)
        and "Blade0A" not in t, "box bents on the gables, a cruck truss between")
    # the purlin sits as deep in the principal as in the blade: same volume
    # of the purlin's box taken from each carrier's plain body (the
    # carriers differ in width, so per mm of carrier width)
    pu = [o for n, o in t.items() if n.startswith("PurlinA")]
    pr, bl = t["Principal0A"], t["Blade1A"]
    pu_pr = [p_ for p_ in pu if p_.Shape.BoundBox.XMin < 1.0][0]
    pu_bl = [p_ for p_ in pu if p_.Shape.BoundBox.XMin < 4200.0 < p_.Shape.BoundBox.XMax
             or p_ is pu_pr][0]
    vp = trench_depth(pr, pu_pr) / pr.Member.Width
    vb = trench_depth(bl, pu_bl) / bl.Member.Width
    chk(abs(vp - vb) < 1e-3 and vp > 0, "purlin housed as deep in the principal as in the "
        "blade (%.4f == %.4f mm^2 of section)" % (vp, vb))
    built = frameobj.values_of(fr)
    for name, value in (("BayLength", 4600.0), ("ApexHeight", 5800.0)):
        doc.openTransaction(name)
        set_cell(fr, name, value)
        doc.commitTransaction()
        check_frame("G %s %g" % (name, value), fr, topo=built)

    # ------------------------------------------------------------ B
    log("\n== B: rebuilt: cruck gables, a box frame bent between, wall braces")
    keys = dict(fr.Keys)
    r = frameobj.recipe_of(fr)
    r.lines[0] = r.lines[2] = {"bent": "CruckTruss", "plates": "Tie ends", "arch": "None"}
    r.lines[1] = {"bent": "BoxBent", "truss": "Principal rafters"}
    r.blocks.append({"block": "BoxWallBraces"})
    doc.openTransaction("Edit frame")
    frameobj.rebuild_frame(fr, r)
    doc.commitTransaction()
    check_frame("B rebuilt", fr)
    t = timbers_of(fr)
    chk({"Blade0A", "Blade2B", "PostA1", "Principal1B", "WallBraceA1L", "WallBraceB1R"}
        <= set(t) and "PostA0" not in t, "cruck gables, the box bent between, its wall "
        "braces")
    kept = [k for k, v in keys.items() if k.startswith("m:Purlin") or k.startswith("m:Rafter")]
    same = [k for k in kept if k in fr.Keys and fr.Keys[k].partition("|")[0]
            == keys[k].partition("|")[0]]
    chk(len(same) == len(kept) and kept, "runs and rafters keep their objects (%d of %d)"
        % (len(same), len(kept)))
    doc.undo()
    chk(fc.recompute(log, doc, "B undo"), "undo clean")
    chk("PostA0" in timbers_of(fr), "undo brings the gables back")
    doc.redo()
    chk(fc.recompute(log, doc, "B redo"), "redo clean")
    path = os.path.join(fc.OUT, "framing_mixed.FCStd")
    doc.saveAs(path)
    App.closeDocument(doc.Name)

    # ------------------------------------------------------------ L
    log("\n== L: the example library")
    for e in library.EXAMPLES:
        d = App.newDocument("FramingL")
        f, _s, ts, _m = frameobj.make_frame(d, e.recipe(), e.values or None, e.title)
        ms, _js, _ts = framing.build(e.recipe(), e.values or None)
        chk(len(ts) == len(ms), "%s: %d timbers as the layout" % (e.key, len(ts)))
        check_frame("L " + e.key, f, books=False)
        App.closeDocument(d.Name)

    # ------------------------------------------------------------ A
    log("\n== A: A-frame cabin")
    import math
    d = App.newDocument("FramingA")
    d.UndoMode = 1
    e = library.BY_KEY["aframe"]
    fa, _s, _t, _m = frameobj.make_frame(d, e.recipe(), None, e.title)
    check_frame("A build", fa)
    t = timbers_of(fa)
    v = frameobj.values_of(fa)
    zt = v["SillHeight"] - v["CogDepth"] + v["TieHeight"]
    want = zt + v["Span"] / 2 * math.tan(math.radians(v["Pitch"]))
    got = max(t["Rafter1A"].Shape.BoundBox.ZMax, t["Rafter1B"].Shape.BoundBox.ZMax)
    chk(abs(got - want) < 1e-6, "outer faces meet at the apex %.3f over the ground "
        "(%.3f; equilateral)" % (want, got))
    tw = t["Rafter1A"].Member.Width.Value
    for k in (1, 2):
        pu = [o for n, o in t.items() if n.startswith("PurlinA%d" % k)]
        pu = [o for o in pu if o.Shape.BoundBox.XMin < 7 * 304.8 < o.Shape.BoundBox.XMax][0]
        vol = trench_depth(t["Rafter1A"], pu)
        exp = v["PurlinTrench"] * v["PurlinWidth"] * tw
        chk(abs(vol - exp) < 1e-3, "purlin %d housed %.0f deep (%.3f == %.3f mm^3)"
            % (k, v["PurlinTrench"], vol, exp))
    built = frameobj.values_of(fa)
    for name, value in (("Pitch", 55.0), ("Span", 5500.0)):
        d.openTransaction(name)
        set_cell(fa, name, value)
        d.commitTransaction()
        check_frame("A %s %g" % (name, value), fa, topo=built)
    r = frameobj.recipe_of(fa)
    r.options["apex"] = "Halved, ridge"
    r.lines[1] = {"bent": "AFrameCouple", "collar": False}
    d.openTransaction("Edit frame")
    frameobj.rebuild_frame(fa, r)
    d.commitTransaction()
    check_frame("A halved apex, ridge, no collar on line 1", fa)
    t = timbers_of(fa)
    chk("Ridge" in t or "Ridge1" in t, "the ridge is made")
    chk("Collar1" not in t and "Collar0" in t, "line 1 has no collar")
    App.closeDocument(d.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, rebuild")
    doc = App.openDocument(path)
    fr = frameobj.frames_in(doc)[0]
    chk(fc.bad_objects(doc) == [], "clean after open %s" % fc.bad_objects(doc))
    for o in doc.Objects:
        o.touch()
    chk(fc.recompute(log, doc, "R full"), "full recompute clean")
    r = frameobj.recipe_of(fr)
    chk(r.lines[1]["bent"] == "BoxBent" and {"block": "BoxWallBraces"} in r.blocks,
        "the recipe is stored with the frame")
    r.lines[1] = {"bent": "CruckTruss", "plates": "Spurs", "arch": "Curved"}
    r.blocks = [b for b in r.blocks if b["block"] != "BoxWallBraces"]
    frameobj.rebuild_frame(fr, r)
    check_frame("R open arch-braced hall truss", fr)
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_FRAMING_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
