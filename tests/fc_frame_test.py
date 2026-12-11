"""Headless FreeCAD tests for the box frame generator (features.make_box_frame).

Run: tests/run_freecad_tests.sh frame   (also part of the default run)
Log: tests/out/fc_frame_test.txt, success marker MORTISE_FRAME_OK.

Sections
  F  one bay, straight braces, sills: built clean; every Member where the
     pure layout puts it; every timber a valid single solid; zero
     interference between any two timbers; no warnings; frame-level
     bookkeeping (union of the plain timbers == the timbers + every mortise
     clearance + the peg holes); then edits in the parameter sheet (bay
     length, span, post height, post size, brace drop, jowl) with the same
     checks after each, a bad value refused and recovered
  T  two bays, curved braces, no sills: the same checks, a bay length edit
  M  two bays with sills and a coupled rafter roof: plates and sills in
     scarfed pieces, rafters birdsmouthed over the plates, apex laps,
     collars; same checks, stock lengths within MaxPieceLength, edits of
     pitch, span, collar level and birdsmouth depth
  P  two bays, principal trusses with collars, trenched purlins, the ridge
     seated in the halved apex, wind braces; edits
  K  one bay, king post trusses, curved wind braces: the ridge in a slot in
     each king post head, measured on the OCCT post; edits of pitch, span,
     king post size, ridge seat and wind brace rise
  Q  two bays, queen post trusses: queen posts, straining beams, struts,
     the ridge seat measured on every OCCT principal; edits
  H  roof by span (Hodgson pp252-256): a 25 ft king post roof (two bays,
     curved braces) and a 40 ft queen post roof, Hodgson's sizes in the
     sheet, truss joints unpegged stub tenons, queens a third of the span
     in; the same frame checks, also after a pitch edit
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_frame_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, features, frames, shapes

    V = App.Vector
    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in frames.PARAMS}

    def set_param(doc, sheet, name, value):
        row = [n for n, _d, _t in frames.PARAMS].index(name) + 2
        sheet.set("B%d" % row, repr(float(value)))

    def plain_body(timber):
        """The timber's body between its joints' end planes, plus what its
        joints add past them where no partner body is (a scarf's tongue or
        half fills the gap between the two trimmed pieces; a tenon lies in
        its partner's body and changes nothing in the union)."""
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

    def check_frame(label, doc, sheet, timbers, bays, braces, sills, books=True,
                    roof="None", topo=None, stub=False):
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        # topology from the values the frame was made with, positions now
        ms, _js, _ts = frames.box_frame(bays, braces, sills, roof, topo, stub=stub)
        want = frames.member_frames(ms, vals)
        worst = 0.0
        for m in ms:
            got = features.frame_of(timbers[m.name].Member)
            w = want[m.name]
            worst = max(worst, (got.start - w.start).length, (got.end - w.end).length,
                        abs(got.width - w.width), abs(got.height - w.height),
                        (got.y - w.y).length * 1000.0)       # roll, incl. expressions
        ok &= chk(worst < 1e-6, "every Member where the layout puts it, rolled as it "
                  "(worst %.2e)" % worst)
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
            # peg holes left empty: the receiving timber's holes outside the
            # tenon, and the tenon's own (drawbored) holes inside it; the
            # crescent of the receiving hole that the offset tenon fills is
            # timber, not hole
            holes = []
            for j in js:
                ct, cm = features.result_of(j).cuts
                if j.JointType in ("BridleScarf", "HalvedScarf", "Scarf"):
                    # scarf pegs are not drawbored: each hole runs straight
                    # through both pieces, empty (their tools: the union clips
                    # the 1 mm overshoot)
                    holes += [shapes.solid(x) for c in (ct, cm) for x in c.subs
                              if isinstance(x, core.Cyl)]
                    continue
                intr = [shapes.solid(x) for x in cm.intrusions]
                adds = [shapes.solid(x) for x in ct.adds]
                for x in cm.regions:
                    if isinstance(x, core.Cyl):
                        h = shapes.solid(x)
                        holes.append(h.cut(intr) if intr else h)
                for x in ct.regions:
                    if isinstance(x, core.Cyl) and adds:
                        holes.append(shapes.solid(x).common(adds[0].fuse(adds[1:])
                                                            if len(adds) > 1 else adds[0]))
            holes = [h for h in holes if h.Volume > 1e-9]
            hole_space = union.common(holes[0].fuse(holes[1:])).Volume if holes else 0.0
            tot = sum(t.Shape.Volume for t in ts)
            ok &= chk(abs(union.Volume - tot - clear - hole_space) < 0.05,
                      "union of the plain timbers %.2f == timbers %.2f + clearances %.2f + "
                      "peg holes %.2f (diff %.2e)" % (union.Volume, tot, clear, hole_space,
                                                      union.Volume - tot - clear - hole_space))
        pegs = sum(j.LooseParts for j in js)
        log("   %d timbers, %d joints, %d pegs" % (len(ts), len(js), pegs))
        return ok

    # ------------------------------------------------------------ F
    log("\n== F: one bay, straight braces, sills")
    doc = App.newDocument("FrameF")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_box_frame(doc, bays=1)
    chk(len(timbers) == 18 and len(made) == 32, "18 timbers, 32 joints (%d, %d)"
        % (len(timbers), len(made)))
    from freecad.mortise import frameobj
    chk(frameobj.is_frame(group) and sheet in group.Group and group.Family == "box",
        "a Frame object holds the timbers and the sheet")
    chk(timbers["PostA0"].Member.ExpressionEngine != [], "members bound to the sheet")
    check_frame("F1 defaults", doc, sheet, timbers, 1, "Straight", True)
    pegs = sum(j.LooseParts for j in made)
    chk(pegs == 4 * 1 + 4 * 1 + 8 * 2 * 2, "pegs: 4 feet + 4 tie tenons + 2 per brace end "
        "(%d)" % pegs)
    for name, value in (("BayLength", 3000), ("Span", 4200), ("PostHeight", 2700),
                        ("PostSize", 225), ("WallBraceDrop", 550), ("JowlSize", 120)):
        set_param(doc, sheet, name, value)
        check_frame("F %s = %g" % (name, value), doc, sheet, timbers, 1, "Straight", True,
                    books=name in ("PostSize", "JowlSize"))
    log("\n-- F negative: brace foot below the sill top")
    set_param(doc, sheet, "TieBraceDrop", 3000)
    doc.recompute()
    bad = [o.Label for o in doc.Objects if "Invalid" in o.State]
    chk(bad != [], "refused: %s" % bad[:4])
    set_param(doc, sheet, "TieBraceDrop", 1000)
    check_frame("F recovered", doc, sheet, timbers, 1, "Straight", True, books=False)

    # ------------------------------------------------------------ T
    log("\n== T: two bays, curved braces, no sills")
    tdoc = App.newDocument("FrameT")
    _g, tsheet, ttimbers, tmade = features.make_box_frame(tdoc, bays=2, braces="Curved",
                                                          sills=False)
    chk(len(ttimbers) == 27, "27 timbers: both 7.8 m plates in two scarfed pieces (%d)"
        % len(ttimbers))
    curved = [t for t in ttimbers.values() if t.Member.Curve == "Arched axis"]
    chk(len(curved) == 14, "14 curved braces (%d)" % len(curved))
    check_frame("T1 defaults", tdoc, tsheet, ttimbers, 2, "Curved", False)
    set_param(tdoc, tsheet, "BayLength", 3300)
    set_param(tdoc, tsheet, "BraceRise", 90)
    tdoc.recompute()
    bad = sorted(o.Label for o in tdoc.Objects if "Invalid" in o.State)
    chk(bad and all(b.startswith("WallBrace") for b in bad),
        "rise 90 with auto straight ends: the steeper wall braces' shoulders land on "
        "the curve, refused: %s" % bad)
    set_param(tdoc, tsheet, "BraceStraightEnds", 250)
    check_frame("T2 bay 3300, rise 90, straight ends 250", tdoc, tsheet, ttimbers, 2,
                "Curved", False)

    # ------------------------------------------------------------ M
    log("\n== M: two bays, sills, scarfed plates and sills, coupled rafter roof")
    mdoc = App.newDocument("FrameM")
    roof = "Coupled rafters"
    _g, msheet, mtimbers, mmade = features.make_box_frame(mdoc, bays=2, roof=roof)
    names = sorted(mtimbers)
    rafters = [n for n in names if n.startswith("Rafter")]
    collars = [n for n in names if n.startswith("Collar")]
    scarfs = [j for j in mmade if j.JointType == "BridleScarf"]
    seats = [j for j in mmade if j.JointType == "Birdsmouth"]
    chk(len(rafters) == 20 and len(collars) == 10 and len(scarfs) == 4 and len(seats) == 20,
        "10 rafter pairs with collars, 4 bridle scarfs (plates and sills), 20 birdsmouths "
        "(%d, %d, %d, %d)" % (len(rafters), len(collars), len(scarfs), len(seats)))
    check_frame("M1 defaults", mdoc, msheet, mtimbers, 2, "Straight", True, roof=roof)
    from freecad.mortise import cutlist
    longest = max(r["Length (mm)"] for r in features.cut_list(mdoc)
                  if r["Kind"] == "Timber" and r["Name"].startswith(("Plate", "Sill")))
    chk(longest <= frames.DEFAULTS["MaxPieceLength"] + 0.1,
        "every plate and sill piece within 6 m of stock, scarf included (longest %.1f)"
        % longest)
    depth = [features.result_of(j).results["BirdsmouthCut"] for j in seats]
    chk(max(depth) <= frames.DEFAULTS["RafterDepth"] / 3,
        "birdsmouths within a third of the rafter depth (%.1f)" % max(depth))
    for name, value in (("RoofPitch", 50), ("Span", 5200), ("CollarLevel", 0.5),
                        ("BirdsmouthDepth", 40)):
        set_param(mdoc, msheet, name, value)
        check_frame("M %s = %g" % (name, value), mdoc, msheet, mtimbers, 2, "Straight", True,
                    roof=roof, books=name == "RoofPitch")
    r = features.frame_of(mtimbers["Rafter0_1A"].Member)
    import math
    chk(abs(math.degrees(math.asin(r.x.z)) - 50) < 1e-6, "rafters follow the pitch (%.4f)"
        % math.degrees(math.asin(r.x.z)))
    mdoc.saveAs(os.path.join(fc.OUT, "frame_m.FCStd"))
    App.closeDocument(mdoc.Name)

    # ------------------------------------------------------------ P
    log("\n== P: two bays, principal trusses, trenched purlins, ridge, wind braces")
    pdoc = App.newDocument("FrameP")
    roof = "Principal trusses"
    _g, psheet, ptimbers, pmade = features.make_box_frame(pdoc, bays=2, roof=roof)
    names = sorted(ptimbers)
    cnt = {k: len([n for n in names if n.startswith(k)])
           for k in ("Principal", "TrussCollar", "Purlin", "Ridge", "WindBrace", "Rafter")}
    trench = [j for j in pmade if j.JointType == "Trench" and j.Label.startswith("Trench")]
    chk(cnt["Principal"] == 6 and cnt["TrussCollar"] == 3 and cnt["WindBrace"] == 8
        and cnt["Purlin"] == 4 and cnt["Ridge"] == 2 and cnt["Rafter"] == 20
        and len(trench) == 6,
        "3 trusses (6 principals, 3 collars), purlins and ridge in scarfed pieces, 8 wind "
        "braces, 20 common rafters, 6 trenches %s" % cnt)
    check_frame("P1 defaults", pdoc, psheet, ptimbers, 2, "Straight", True, roof=roof)
    hd = [features.result_of(j).results["HousingDepth"] for j in trench]
    chk(all(abs(h - frames.DEFAULTS["PurlinTrench"]) < 1e-6 for h in hd),
        "every trench %.1f deep (PurlinTrench)" % hd[0])
    longest = max(r["Length (mm)"] for r in features.cut_list(pdoc)
                  if r["Kind"] == "Timber" and r["Name"].startswith(("Purlin", "Ridge")))
    chk(longest <= frames.DEFAULTS["MaxPieceLength"] + 0.1,
        "every purlin and ridge piece within 6 m (longest %.1f)" % longest)
    for name, value in (("RoofPitch", 50), ("Span", 5200), ("PurlinLevel", 0.4),
                        ("PurlinTrench", 60), ("WindBraceReach", 800)):
        set_param(pdoc, psheet, name, value)
        check_frame("P %s = %g" % (name, value), pdoc, psheet, ptimbers, 2, "Straight", True,
                    roof=roof, books=name in ("RoofPitch", "PurlinTrench"))
    pdoc.saveAs(os.path.join(fc.OUT, "frame_p.FCStd"))
    App.closeDocument(pdoc.Name)

    # ------------------------------------------------------------ K
    log("\n== K: one bay, king post trusses (Figs 5.35, 5.37a), curved wind braces")
    kdoc = App.newDocument("FrameK")
    roof = "King post trusses"
    _g, ksheet, ktimbers, kmade = features.make_box_frame(kdoc, bays=1, braces="Curved",
                                                          roof=roof)
    kn = sorted(ktimbers)
    chk(len([n for n in kn if n.startswith("KingPost")]) == 2
        and len([n for n in kn if n.startswith("Strut")]) == 4
        and not [n for n in kn if n.startswith("TrussCollar")],
        "two king posts, four struts, no collars")
    wb = [ktimbers[n] for n in kn if n.startswith("WindBrace")]
    chk(len(wb) == 4 and all(t.Member.Curve == "Arched axis" for t in wb),
        "four curved wind braces")
    check_frame("K1 defaults", kdoc, ksheet, ktimbers, 1, "Curved", True, roof=roof)
    slots = [j for j in kmade if j.Label.endswith("Ridge") and j.JointType == "Trench"]
    ridge = ktimbers["Ridge"].Member
    chk(len(slots) == 2 and all(j.Summary.startswith("Slot in the end") for j in slots)
        and all(abs(j.HousingDepth.Value - ridge.Height.Value) < 1e-6 for j in slots),
        "the ridge sits in a slot in each king post head, as deep as the ridge (%.1f)"
        % ridge.Height.Value)
    # the slot measured on the OCCT king post: what the ridge's box takes
    # out of the plain king post is exactly the ridge's section x the post
    # width, and the final post and ridge do not overlap
    kp = ktimbers["KingPost0"]
    plain = shapes.member_solid(features.frame_of(kp.Member))
    rbox = shapes.member_box(features.frame_of(ridge))
    taken = plain.common(rbox).Volume - kp.Shape.common(rbox).Volume
    want = ridge.Width.Value * ridge.Height.Value * frames.DEFAULTS["PrincipalWidth"]
    chk(abs(taken - want) < 1e-3, "slot in the OCCT king post %.1f == %.1f mm^3"
        % (taken, want))
    for name, value in (("RoofPitch", 50), ("Span", 5200), ("KingPostWidth", 225),
                        ("RidgeSeat", 40), ("WindBraceRise", 70)):
        set_param(kdoc, ksheet, name, value)
        check_frame("K %s = %g" % (name, value), kdoc, ksheet, ktimbers, 1, "Curved", True,
                    roof=roof, books=name in ("RoofPitch", "RidgeSeat"))
    kdoc.saveAs(os.path.join(fc.OUT, "frame_k.FCStd"))
    App.closeDocument(kdoc.Name)

    # ------------------------------------------------------------ Q
    log("\n== Q: two bays, queen post trusses (Fig 5.36), ridge seated in the apex")
    qdoc = App.newDocument("FrameQ")
    roof = "Queen post trusses"
    _g, qsheet, qtimbers, qmade = features.make_box_frame(qdoc, bays=2, roof=roof)
    qn = sorted(qtimbers)
    chk(len([n for n in qn if n.startswith("QueenPost")]) == 6
        and len([n for n in qn if n.startswith("StrainingBeam")]) == 3
        and len([n for n in qn if n.startswith("Strut")]) == 6,
        "six queen posts, three straining beams, six struts")
    check_frame("Q1 defaults", qdoc, qsheet, qtimbers, 2, "Straight", True, roof=roof)
    seats = [j for j in qmade if j.Label.startswith("RidgeSeat")]
    chk(len(seats) == 6 and all("seated" in j.Summary for j in seats),
        "the ridge seated in all three halved apexes (%d joints)" % len(seats))
    # the seat on the OCCT shapes: each seat joint removes a region of its
    # principal (pure volume), and nothing of the ridge's box is left in
    # the final principal (the plain principal's square end stops short of
    # the apex, so the region lies in the lap's extension past it)
    rname = [n for n in qn if n.startswith("Ridge")]
    boxes = [shapes.member_box(features.frame_of(qtimbers[n].Member)) for n in rname]
    for i in range(3):
        for sn in "AB":
            pr = qtimbers["Principal%d%s" % (i, sn)]
            j = [j for j in seats if j.Label == "RidgeSeat%d%s" % (i, sn)][0]
            cut = features.result_of(j).expected["housing"]
            left = sum(pr.Shape.common(b).Volume for b in boxes)
            chk(cut > 1000 and left < 1e-6,
                "Principal%d%s: the ridge seat takes %.0f mm^3, nothing of the ridge's box "
                "is left (%.2g)" % (i, sn, cut, left))
    for name, value in (("RoofPitch", 40), ("StrainingDrop", 250), ("StrutHead", 0.3),
                        ("PurlinLevel", 0.45), ("RidgeSeat", 20)):
        set_param(qdoc, qsheet, name, value)
        check_frame("Q %s = %g" % (name, value), qdoc, qsheet, qtimbers, 2, "Straight", True,
                    roof=roof, books=name in ("RoofPitch", "PurlinLevel"))
    qdoc.saveAs(os.path.join(fc.OUT, "frame_q.FCStd"))
    App.closeDocument(qdoc.Name)

    # ------------------------------------------------------------ H
    log("\n== H: roof form and truss sizes by span (Hodgson pp252-256)")
    from freecad.mortise import hodgson
    for hname, ft, bays, braces, want_roof in (("HK", 25, 2, "Curved", "King post trusses"),
                                              ("HQ", 40, 1, "Straight",
                                               "Queen post trusses")):
        hdoc = App.newDocument("Frame" + hname)
        span = ft * hodgson.FT
        _g, hsheet, htimbers, hmade = features.make_box_frame(
            hdoc, bays=bays, braces=braces, roof=hodgson.AUTO, values={"Span": span})
        roof, sizes, _notes = hodgson.roof_for_span(span)
        v = sheet_values(hsheet)
        chk(roof == want_roof and all(abs(v[k] - x) < 1e-6 for k, x in sizes.items()),
            "%d ft: %s, the sheet holds Hodgson's sizes (truss %.2f in. thick, tie "
            "%.2f in. deep)" % (ft, roof, v["TieWidth"] / hodgson.IN,
                                v["TieHeight"] / hodgson.IN))
        truss = [j for j in hmade if j.Label.startswith(("Principal", "KingPost",
                                                         "QueenPost", "Strut",
                                                         "StrainingBeam", "WindBrace"))]
        chk(truss and all(j.Pegs == 0 for j in truss),
            "%d truss and wind brace joints stub tenoned, unpegged (rule 9)" % len(truss))
        topo = dict(v)
        check_frame(hname + " built", hdoc, hsheet, htimbers, bays, braces, True,
                    roof=roof, topo=topo, stub=True)
        if roof == "Queen post trusses":
            ys = sorted(htimbers[n].Shape.BoundBox.Center.y for n in htimbers
                        if n.startswith("QueenPost"))
            chk(abs(ys[0] - span / 3) < 1e-3 and abs(ys[-1] - 2 * span / 3) < 1e-3,
                "queen posts a third of the span in (rule 27): %.1f, %.1f of %.1f"
                % (ys[0], ys[-1], span))
        set_param(hdoc, hsheet, "RoofPitch", 40)
        check_frame(hname + " RoofPitch = 40", hdoc, hsheet, htimbers, bays, braces, True,
                    roof=roof, topo=topo, stub=True)
        App.closeDocument(hdoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "frame_f.FCStd")
    vols = {n: t.Shape.Volume for n, t in timbers.items()}
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    App.closeDocument(tdoc.Name)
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
    doc.openTransaction("span")
    set_param(doc, sheet, "Span", 5000)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R span 5000"), "recompute clean")
    tie_len = timbers["Tie0"].Member.Length.Value
    chk(abs(tie_len - (5000 + 2 * 300)) < 1e-6, "tie beam follows the span (%.1f)" % tie_len)
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "undo restores every timber")
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Tie0"].Member.Length.Value - 5600) < 1e-6, "redo repeats")
    App.closeDocument(doc.Name)
    del V
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_FRAME_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
