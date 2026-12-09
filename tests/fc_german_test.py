"""Headless FreeCAD tests for the German collar beam roof generator
(features.make_german_roof, german_roofs.py; step 4).

Run: tests/run_freecad_tests.sh german   (also part of the default run)
Log: tests/out/fc_german_test.txt, success marker MORTISE_GERMAN_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it, every timber a
valid single solid, zero interference between any two timbers, no
warnings, all joints valid, and the roof bookkeeping: union of the plain
timbers == the timbers + every mortise clearance + the peg holes.

Sections
  G  two bays with a standing Stuhl (Holzer Bild 5.51): every joint records
     the Holzer tradition; the Steigstreben's housings in tie, post and
     collar open onto the Bundseite (+x) and the strut's face lies in it;
     the rafter foot tenon is a third of the rafter thick (Holzer p131) and
     its peg 24 mm (p145) with no draw (p124); edits of span (with the posts
     moved in), ridge height (with the strut foot), couple spacing, collar
     height, cog depth; a post moved out from under the collar is refused
     before anything is made
  N  one bay without a Stuhl, couples only
  E  exports: cut list (total volume == the shapes), BTLx (a part per
     timber, written for the schema check), IFC (an element per timber,
     posts IfcColumn, ifcopenshell.validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_german_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    import Part
    from freecad.mortise import core, features, frames, german_roofs, shapes, traditions

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in german_roofs.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in german_roofs.PARAMS].index(name) + 2
        sheet.set("B%d" % row, repr(float(value)))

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
        """Peg holes left empty: lap pegs run straight through both members
        (each cut's own hole region); M&T and brace pegs (no draw in this
        tradition, but counted the general way): the receiving holes clipped
        to the member outside the tenon and the tenon's own holes."""
        holes = []
        for j in js:
            ct, cm = features.result_of(j).cuts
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

    def check_roof(label, doc, sheet, timbers, topo, books=True):
        """topo: the collar_roof keyword arguments the roof was made with."""
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        ms, _js, _ts = german_roofs.collar_roof(values=vals, **topo)
        want = german_roofs.member_frames(ms, vals)
        worst = 0.0
        for m in ms:
            got = features.frame_of(timbers[m.name].Member)
            w = want[m.name]
            worst = max(worst, (got.start - w.start).length, (got.end - w.end).length,
                        abs(got.width - w.width), abs(got.height - w.height),
                        (got.y - w.y).length * 1000.0)
        ok &= chk(worst < 1e-6, "every Member where the layout puts it (worst %.2e)"
                  % worst)
        ts = list(timbers.values())
        bad = [t.Label for t in ts if not (t.Shape.isValid() and len(t.Shape.Solids) == 1)]
        ok &= chk(bad == [], "every timber a valid single solid %s" % bad)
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
        warns = [(t.Label, list(t.Warnings)) for t in ts if t.Warnings]
        ok &= chk(warns == [], "no warnings %s" % warns)
        js = [o for o in doc.Objects if features.is_type(o, features.Joint)]
        ok &= chk(all("Invalid" not in j.State for j in js), "all %d joints valid" % len(js))
        if books:
            plain = [plain_body(t) for t in ts]
            union = plain[0].fuse(plain[1:])
            clear = sum(features.result_of(j).expected.get("clearance", 0.0) for j in js)
            holes = hole_solids(js)
            hole_space = union.common(holes[0].fuse(holes[1:])).Volume if holes else 0.0
            tot = sum(t.Shape.Volume for t in ts)
            diff = union.Volume - tot - clear - hole_space
            ok &= chk(abs(diff) < 0.05,
                      "union of the plain timbers %.2f == timbers %.2f + clearances %.2f + "
                      "peg holes %.2f (diff %.2e)" % (union.Volume, tot, clear, hole_space,
                                                      diff))
        if topo.get("stuhl", "Standing") == "Standing":
            ok &= check_bundseite(timbers)
        pegs = sum(j.LooseParts for j in js)
        log("   %d timbers, %d joints, %d pegs" % (len(ts), len(js), pegs))
        return ok

    def check_bundseite(timbers):
        """Each Steigstrebe's housing in tie, post and collar opens onto the
        +x face (the Bundseite), and the strut's +x face lies in that face.
        The housing is what the plain partner loses inside the strut (as its
        joints extend it), less the lap's peg holes, which run through."""
        bad = []
        doc_ = next(iter(timbers.values())).Document
        for n, t in timbers.items():
            if not n.startswith("Strut"):
                continue
            i, sd = n[5:-1], n[-1]
            strut = plain_body(t)
            sx = t.Shape.BoundBox.XMax
            for kind, part in (("Tie", "Tie" + i), ("Post", "Post" + i + sd),
                               ("Collar", "Collar" + i)):
                p_ = timbers[part]
                f = features.frame_of(p_.Member)
                hx = abs(f.y.x) * f.width / 2 + abs(f.z.x) * f.height / 2
                face = f.start.x + hx
                res = features.result_of(doc_.getObject(n + kind))
                pegs = [shapes.solid(x) for c in res.cuts for x in c.regions
                        if isinstance(x, core.Cyl)]
                lost = shapes.member_solid(f, None, None).common(strut).cut(p_.Shape)
                if pegs:
                    lost = lost.cut(pegs[0].fuse(pegs[1:]) if len(pegs) > 1 else pegs[0])
                if lost.Volume < 1.0:
                    bad.append((part, "nothing housed"))
                    continue
                bb = lost.BoundBox
                if abs(bb.XMax - face) > 1e-6 or bb.XMin < f.start.x - hx + 1.0:
                    bad.append((part, round(bb.XMin, 3), round(bb.XMax, 3), round(face, 3)))
            if abs(sx - face) > 1e-6:
                bad.append((n, "strut face %.3f off the Bundseite %.3f" % (sx, face)))
        return chk(bad == [], "every Steigstrebe housing opens onto the Bundseite, the "
                   "strut flush with it %s" % bad[:4])

    # ------------------------------------------------------------ G
    log("\n== G: two bays, standing Stuhl (Holzer Bild 5.51)")
    topo = dict(bays=2, stuhl="Standing")
    doc = App.newDocument("GermanG")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_german_roof(doc, **topo)
    ms, js, _ = german_roofs.collar_roof(**topo)
    chk(len(timbers) == len(ms) and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "roof group holds the timbers and the sheet")
    posts = sorted(n for n in timbers if n.startswith("Post"))
    chk(posts == ["Post0A", "Post0B", "Post3A", "Post3B", "Post6A", "Post6B"],
        "posts in every third couple (Holzer p165) %s" % posts)
    jobs = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == traditions.HOLZER.name for j in jobs),
        "every joint records the Holzer tradition")
    foot = doc.getObject("Rafter0AFoot")
    ct = features.result_of(foot).cuts[0]
    cyl = [x for x in ct.regions if isinstance(x, core.Cyl)]
    chk(len(cyl) == 1 and abs(cyl[0].radius * 2 - 24.0) < 1e-9,
        "one 24 mm peg (Holzer p145)")
    cm = features.result_of(foot).cuts[1]
    mcyl = [x for x in cm.subs if isinstance(x, core.Cyl)]
    ax = mcyl[0].p1 - mcyl[0].p0 if mcyl else None
    d_axes = (cyl[0].p0 - mcyl[0].p0).cross(ax).length / ax.length if mcyl else 99.0
    chk(d_axes < 1e-6, "no draw: tenon hole on the mortise hole's axis (%.2e, p124)"
        % d_axes)
    check_roof("G1 defaults", doc, sheet, timbers, topo)
    chk(abs(float(foot.ActualThickness) - 160.0 / 3) < 1e-6,
        "rafter foot tenon a third of the rafter (%.2f, Holzer p131)"
        % float(foot.ActualThickness))
    for name, val, extra in (("Span", 9000, {"PostInset": 2600, "StrutFoot": 1200}),
                             ("RidgeHeight", 8000, {"StrutFoot": 1400}),
                             ("CoupleSpacing", 1000, {}),
                             ("CollarHeight", 3500, {}),
                             ("CogDepth", 30, {})):
        doc.openTransaction(name)
        for k, v in extra.items():
            set_param(sheet, k, v)
        set_param(sheet, name, val)
        doc.commitTransaction()
        check_roof("G %s %s %s" % (name, val, extra or ""), doc, sheet, timbers, topo)
    try:
        german_roofs.collar_roof(values={"PostInset": 2300}, **topo)
        refused = ""
    except ValueError as e:
        refused = str(e)
    chk("under the collar" in refused, "posts outside the collar refused: %s" % refused)
    others = []

    # ------------------------------------------------------------ N
    log("\n== N: one bay, no Stuhl")
    ntopo = dict(bays=1, stuhl="None")
    ndoc = App.newDocument("GermanN")
    _g, nsheet, ntimbers, _m = features.make_german_roof(ndoc, **ntopo)
    chk(not any(n.startswith(("Post", "Strut", "Stuhl", "HeadBrace")) for n in ntimbers),
        "no Stuhl timbers")
    check_roof("N defaults", ndoc, nsheet, ntimbers, ntopo)
    others.append(ndoc)

    # ------------------------------------------------------------ L
    log("\n== L: two bays, lying Stuhl (Holzer Bild 6.40)")
    ltopo = dict(bays=2, stuhl="Lying")
    ldoc = App.newDocument("GermanL")
    ldoc.UndoMode = 1
    _g, lsheet, ltimbers, lmade = features.make_german_roof(ldoc, **ltopo)
    lms, ljs, _ = german_roofs.collar_roof(**ltopo)
    chk(len(ltimbers) == len(lms) and len(lmade) == len(ljs),
        "%d timbers, %d joints as the layout" % (len(ltimbers), len(lmade)))
    chk(not any(n.startswith(("StuhlSill", "Strut", "HeadBrace")) for n in ltimbers)
        and "Spannriegel3" in ltimbers and "KneeBrace6B" in ltimbers,
        "lying Stuhl timbers, no sill or Steigstreben")

    def check_heads(label):
        """Above the plate's underside a lying post is exactly its head
        tenon; the Spannriegel stays clear under the collar."""
        bad = []
        for n, t in ltimbers.items():
            if not n.startswith("Post"):
                continue
            pf = features.frame_of(ltimbers["StuhlPlate" + n[-1]].Member)
            zb = pf.start.z - pf.height / 2
            bb = t.Shape.BoundBox
            top = Part.makeBox(bb.XLength + 20, bb.YLength + 20, bb.ZMax - zb + 10,
                               App.Vector(bb.XMin - 10, bb.YMin - 10, zb))
            above = t.Shape.common(top).Volume
            res = features.result_of(ldoc.getObject(n + "Head"))
            ten = sum(shapes.solid(x).Volume for x in res.cuts[0].adds)
            if abs(above - ten) > 1e-3 or ten < 1.0:
                bad.append((n, round(above, 3), round(ten, 3)))
        for n, t in ltimbers.items():
            if n.startswith("Spannriegel"):
                col = ltimbers["Collar" + n[11:]]
                if t.Shape.BoundBox.ZMax >= col.Shape.BoundBox.ZMin - 1.0:
                    bad.append((n, "touches the collar"))
        return chk(bad == [], "%s: each post above the plate's underside == its head "
                   "tenon; Spannriegel clear of the collar %s" % (label, bad[:4]))

    check_roof("L1 defaults", ldoc, lsheet, ltimbers, ltopo)
    check_heads("L1")
    chk(abs(float(ldoc.getObject("Post3AHead").ActualThickness) - 60.0) < 1e-9,
        "post head tenon 60 thick across the plate")
    for name, val in (("LyingGap", 120), ("SpannriegelDrop", 140),
                      ("KneeBraceFoot", 2200), ("RidgeHeight", 8500),
                      ("CollarHeight", 4000)):
        ldoc.openTransaction(name)
        set_param(lsheet, name, val)
        ldoc.commitTransaction()
        check_roof("L %s %s" % (name, val), ldoc, lsheet, ltimbers, ltopo)
        check_heads("L %s" % name)
    try:
        german_roofs.collar_roof(values={"SpannriegelDrop": 80}, **ltopo)
        refused = ""
    except ValueError as e:
        refused = str(e)
    chk("above the post's head" in refused, "Spannriegel at the post head refused: %s"
        % refused)
    others.append(ldoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports of a one bay roof with a Stuhl")
    from freecad.mortise import ifc
    edoc = App.newDocument("GermanE")
    _g, _es, etimbers, _m = features.make_german_roof(edoc, bays=1)
    chk(fc.recompute(log, edoc, "E"), "recompute clean")
    table = features.cut_list(edoc)
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "cut list total volume %.6f m3 == the shapes" % tv)
    pegs = sum(r.get("Count", 0) for r in table if r["Kind"] == "Peg")
    lp = sum(o.LooseParts for o in edoc.Objects if features.is_type(o, features.Joint))
    chk(pegs == lp, "cut list pegs %d == the joints' pegs %d" % (pegs, lp))
    parts = features.btlx_parts(edoc)
    chk(len(parts) == len(etimbers), "a BTLx part per timber (%d)" % len(parts))
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_german.btlx"))
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "german.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    cols = [e for e in els if e.is_a("IfcColumn")]
    chk(len(els) == len(etimbers) and len(cols) == 4,
        "an IFC element per timber (%d), the 4 Stuhl posts IfcColumn (%d)"
        % (len(els), len(cols)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "german_g.FCStd")
    vols = {n: t.Shape.Volume for n, t in timbers.items()}
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    for d in others:
        App.closeDocument(d.Name)
    doc = App.openDocument(path)
    chk(fc.bad_objects(doc) == [], "clean after open %s" % fc.bad_objects(doc))
    for o in doc.Objects:
        o.touch()
    chk(fc.recompute(log, doc, "R full"), "full recompute clean")
    timbers = {n: doc.getObject(n) for n in vols}
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "every timber volume restored")
    sheet = doc.getObject(frames.SHEET)
    doc.UndoMode = 1
    doc.openTransaction("ridge")
    set_param(sheet, "RidgeHeight", 7800)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R ridge 7800"), "recompute clean")
    chk(abs(timbers["Rafter0A"].Shape.Volume - vols["Rafter0A"]) > 1.0,
        "the rafters follow the ridge height")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "undo restores every timber")
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Rafter0A"].Shape.Volume - vols["Rafter0A"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_GERMAN_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
