"""Headless FreeCAD tests for Mitchell's modular post and beam joints
(joints/modular.py) and the assembly order check (assembly.py).

Run: tests/run_freecad_tests.sh modular   (also part of the default run)
Log: tests/out/fc_modular_test.txt, success marker MORTISE_MODULAR_OK.

Per step: clean recompute, valid single solids, zero interference between
the timbers, no warnings, and bookkeeping on the OCCT shapes: each timber
== its plain body (trimmed at the joint) + what the joint adds - the
joint's exact removed regions; every void the joint opens in the receiving
timber is filled exactly by the other timber (Mitchell's joints are cut to
fit, with no clearance).

Sections
  D  housed dovetail (Fig 13-12) and dovetail half lap (Fig 6-6): girder
     dropped into a sill; moves, a shallower girder, explicit sizes, a type
     switch; refused when it runs through, recovered
  B  dovetailed brace lap (Figs 6-10, 7-13): a knee brace let into a post
     face; angle, depth, reach; refused when buried
  S  splined scarf (Fig 6-8a): both together == section x span - spline
     grooves, splines fill their grooves, planes and flips, a 3D diagonal
  F  modular frame generator (Fig 6-15, 30 x 40 ft): built and through sheet
     edits (module, wall height, brace leg, 8 x 10 beams): clean recompute,
     Members where the pure layout puts them, valid single solids, zero
     interference between any two timbers, no warnings, every timber ==
     plain body - its joints' exact regions, partner solids in voids, grid
     marks in the cut list, the assembly order from the document (every
     knee brace can be let in last)
  A  assembly order: a post frame with a dovetailed brace (can go in last)
     and one with a tenoned brace (must go in during assembly), from the
     document; report section
  E  cut list (spline rows), IFC (splines as shear connectors)
  R  save, reopen, full recompute identical, undo and redo of an edit
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_modular_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import assembly, core, features, shapes, traditions

    chk = log.check
    V = App.Vector
    MI = traditions.MITCHELL.name
    S = 7.5 * 25.4

    def set_member(t, **kw):
        for k, v in kw.items():
            setattr(t.Member, k, v)

    def body_solid(timber, cut):
        f = features.frame_of(timber.Member)
        if cut.end_plane is None:
            return shapes.hexa_solid(core.member_body(f))
        planes = (None, cut.end_plane) if cut.end is True else (cut.end_plane, None)
        return shapes.hexa_solid(core.member_body(f, *planes))

    def check(label, doc, j, ta, tb, filled=(True, True)):
        log("\n-- " + label)
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        sa, sb = ta.Shape, tb.Shape
        ok &= chk(sa.isValid() and sb.isValid() and len(sa.Solids) == 1
                  and len(sb.Solids) == 1, "valid single solids (%d, %d)"
                  % (len(sa.Solids), len(sb.Solids)))
        inter = sa.common(sb).Volume
        ok &= chk(inter < TOL, "no interference between the timbers (%.6f)" % inter)
        ok &= chk(list(ta.Warnings) == [] and list(tb.Warnings) == [],
                  "no warnings %s %s" % (list(ta.Warnings), list(tb.Warnings)))
        log("   summary:", j.Summary)
        res = features.result_of(j)
        loose = [shapes.solid(p) for p in res.loose]
        for t, other, cut, fill_it in ((ta, sb, res.cuts[0], filled[0]),
                                       (tb, sa, res.cuts[1], filled[1])):
            body = body_solid(t, cut)
            adds = [shapes.solid(s) for s in cut.adds]
            whole = body.fuse(adds) if adds else body
            regs = [shapes.solid(s) for s in cut.regions]
            gone = whole.common(regs[0].fuse(regs[1:]) if len(regs) > 1 else regs[0]) \
                if regs else None
            exp = whole.Volume - (gone.Volume if gone else 0.0)
            ok &= chk(abs(t.Shape.Volume - exp) < TOL,
                      "%s %.3f == plain body + adds - regions %.3f"
                      % (t.Label, t.Shape.Volume, exp))
            if fill_it and gone is not None:
                fill = gone.common(other.fuse(loose) if loose else other).Volume
                ok &= chk(abs(fill - gone.Volume) < TOL,
                          "%s: what the joint removes is filled by the other timber "
                          "and the loose parts (%.3f of %.3f)"
                          % (t.Label, fill, gone.Volume))
        if loose:
            inside = sum(p.common(s).Volume for p in loose for s in (sa, sb))
            ok &= chk(inside < TOL, "loose parts sit in empty grooves (%.6f)" % inside)
        return ok, res

    # ------------------------------------------------------------ D
    log("\n== D: housed dovetail and dovetail half lap (Mitchell Figs 13-12, 6-6)")
    dd = App.newDocument("ModD")
    sill = features.make_timber((-1000, 0, 0), (1000, 0, 0), S, S, label="Sill", doc=dd)
    gird = features.make_timber((0, 2000, 0), (0, 0, 0), S, S, label="Girder", doc=dd)
    dj = features.make_joint(gird, sill, label="Dovetail", JointType="HousedDovetail",
                             Tradition=MI)
    ok, res = check("1 book sizes, 8 x 8 nominal", dd, dj, gird, sill)
    e = res.expected
    chk(abs(e["mortise"] - e["held"]) < 1e-6, "tops flush: the girder fills the mortise")
    set_member(gird, Start=V(300, 2000, 0), End=V(300, 0, 0))
    check("2 girder moved along the sill", dd, dj, gird, sill)
    set_member(gird, Height=6 * 25.4, Start=V(300, 2000, S / 2 - 3 * 25.4),
               End=V(300, 0, S / 2 - 3 * 25.4))
    check("3 shallower girder, tops flush", dd, dj, gird, sill)
    dj.HousingLength = 30
    dj.DovetailLength = 70
    dj.DovetailNeck = 25
    check("4 explicit housing 30, dovetail 70, neck 25", dd, dj, gird, sill)
    dj.JointType = "DovetailHalfLap"
    for k in ("HousingLength", "DovetailLength", "DovetailNeck"):
        setattr(dj, k, 0)
    set_member(gird, Height=S, Start=V(300, 2000, 0), End=V(300, 0, 0))
    check("5 switched to the dovetail half lap", dd, dj, gird, sill)
    dj.DovetailLength = 400
    dd.recompute()
    chk("Invalid" in dj.State, "a dovetail through the sill is refused")
    dj.DovetailLength = 0
    check("6 auto again", dd, dj, gird, sill)

    # ------------------------------------------------------------ B
    log("\n== B: dovetailed brace lap (Mitchell Figs 6-10, 7-13)")
    bd = App.newDocument("ModB")
    post = features.make_timber((0, 0, 0), (0, 0, 3000), S, S, label="Post", doc=bd)
    yc = S / 2 + 45 - 45
    brace = features.make_timber((0, yc, 2200), (800, yc, 3000), 90, 140,
                                 label="Brace", doc=bd)
    bj = features.make_joint(brace, post, label="BraceLap", JointType="DovetailBraceLap",
                             Tradition=MI)
    # the brace's dovetail sides run through its whole thickness, so only the
    # housing in the post is checked for being filled
    check("1 45 deg brace sunk half its thickness", bd, bj, brace, post, (False, True))
    set_member(brace, Start=V(0, yc, 2400), End=V(800, yc, 3000))
    check("2 brace at 37 deg", bd, bj, brace, post, (False, True))
    set_member(brace, Start=V(0, S / 2 + 45 - 30, 2400), End=V(800, S / 2 + 45 - 30, 3000))
    check("3 sunk 30", bd, bj, brace, post, (False, True))
    bj.NotchReach = 120
    bj.DovetailNeck = 30
    check("4 reach 120, neck 30", bd, bj, brace, post, (False, True))
    set_member(brace, Start=V(0, S / 2 - 50, 2400), End=V(800, S / 2 - 50, 3000))
    bd.recompute()
    chk("Invalid" in bj.State, "a brace buried under the face is refused")
    set_member(brace, Start=V(0, yc, 2400), End=V(800, yc, 3000))
    check("5 back", bd, bj, brace, post, (False, True))

    # ------------------------------------------------------------ S
    log("\n== S: splined scarf (Mitchell Fig 6-8a)")
    sd = App.newDocument("ModS")
    sa = features.make_timber((0, 0, 0), (2500, 0, 0), S, S, label="Plate1", doc=sd)
    sb = features.make_timber((2500, 0, 0), (5000, 0, 0), S, S, label="Plate2", doc=sd)
    sj = features.make_joint(sa, sb, label="Scarf", JointType="SplinedScarf", Tradition=MI)
    ok, res = check("1 book sizes: 2 1/2 D, two 1 1/2 in. splines", sd, sj, sa, sb)
    tot = sa.Shape.Volume + sb.Shape.Volume
    sp = sum(shapes.solid(p).Volume for p in res.loose)
    chk(abs(tot - (S * S * 5000 - sp)) < TOL,
        "both together == section x span - spline grooves (%.3f)" % tot)
    chk(abs(sa.Shape.fuse([sb.Shape] + [shapes.solid(p) for p in res.loose])
            .removeSplitter().Volume - S * S * 5000) < TOL,
        "timbers and splines fill the span exactly")
    sj.ScarfPlane = "Width"
    sj.ScarfFlip = True
    check("2 lap seen on the width, flipped", sd, sj, sa, sb)
    sj.Splines = 3
    sj.SplineSize = 30
    check("3 three 30 mm splines", sd, sj, sa, sb)
    d3 = V(1, 0.5, 0.3).normalize()
    set_member(sa, Start=V(0, 0, 0), End=d3 * 2500, Roll=20)
    set_member(sb, Start=d3 * 2500, End=d3 * 5000, Roll=20)
    check("4 3D diagonal, both rolled 20", sd, sj, sa, sb)
    sj.ScarfLength = 150
    sd.recompute()
    chk("Invalid" in sj.State, "a lap shorter than the depth is refused")
    sj.ScarfLength = 0
    check("5 auto again", sd, sj, sa, sb)

    # ------------------------------------------------------------ F
    from freecad.mortise import modular_frame

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in modular_frame.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in modular_frame.PARAMS].index(name) + 2
        sheet.set("B%d" % row, repr(float(value)))

    def cuts_on(m):
        return [(j, features.result_of(j).cuts[0 if j.TenonMember == m else 1])
                for j in features.joints_on(m)]

    def plain_body(m):
        sp = ep = None
        adds = []
        for _j, cut in cuts_on(m):
            if cut.end is True:
                ep = cut.end_plane
            elif cut.end is False:
                sp = cut.end_plane
            adds += [shapes.solid(x) for x in cut.adds]
        body = shapes.member_solid(features.frame_of(m), sp, ep)
        return body.fuse(adds) if adds else body

    def check_frame(label, doc, sheet, timbers, nx, ny):
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        # the topology (pieces, braces) is fixed when the frame is made; its
        # expressions evaluated at the sheet's values
        ms, _js, _ts = modular_frame.modular_frame(nx, ny)
        want = modular_frame.member_frames(ms, vals)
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
        worst = (0.0, "")
        seated = []
        for n, t in timbers.items():
            m = t.Member
            plain = plain_body(m)
            regs = [shapes.solid(r) for _j, c in cuts_on(m) for r in c.regions]
            gone = plain.common(regs[0].fuse(regs[1:]) if len(regs) > 1 else regs[0]) \
                if regs else None
            want_v = plain.Volume - (gone.Volume if gone else 0.0)
            d = abs(t.Shape.Volume - want_v)
            if d > worst[0]:
                worst = (d, n)
            for j, c in cuts_on(m):
                for x in c.intrusions:
                    v = t.Shape.common(shapes.solid(x)).Volume
                    if v > TOL:
                        seated.append((n, j.Name, round(v, 3)))
        ok &= chk(worst[0] < 0.05, "every timber == plain body - its joints' regions "
                  "(worst %.2e on %s)" % worst)
        ok &= chk(seated == [], "every partner solid lies in a void %s" % seated[:4])
        loose = [shapes.solid(x) for j in js for x in features.result_of(j).loose]
        lv = sum(x.common(t.Shape).Volume for x in loose for t in ts
                 if x.BoundBox.intersect(t.Shape.BoundBox))
        ok &= chk(lv < TOL, "%d pegs and splines sit in empty holes (%.6f)"
                  % (len(loose), lv))
        log("   %d timbers, %d joints, %d loose parts" % (len(ts), len(js), len(loose)))
        return ok

    log("\n== F: modular frame (Mitchell Fig 6-15)")
    fdoc = App.newDocument("ModF")
    fdoc.UndoMode = 1
    group, fsheet, ftimbers, fmade = features.make_modular_frame(fdoc, 4, 3)
    ms, js, _ = modular_frame.modular_frame(4, 3)
    chk(len(ftimbers) == len(ms) and len(fmade) == len(js),
        "%d timbers, %d joints as the layout" % (len(ftimbers), len(fmade)))
    jobs = [o for o in fdoc.Objects if features.is_type(o, features.Joint)]
    chk(all(j.Tradition == MI for j in jobs), "every joint records the Mitchell tradition")
    kinds = sorted({j.JointType for j in jobs})
    chk(kinds == ["DovetailBraceLap", "HalfLap", "HousedDovetail", "MortiseTenon",
                  "SplinedScarf"], "joint types %s" % kinds)
    check_frame("F1 defaults, 4 x 3 modules", fdoc, fsheet, ftimbers, 4, 3)
    bb = ftimbers["PostA2"].Shape.BoundBox
    chk(abs(bb.ZLength - (96 + 8) * 25.4) < 1e-6,
        "wall post 8 ft 8 in. with its two 4 in. tenons (p118: %.3f in.)"
        % (bb.ZLength / 25.4))
    rows = {r["Name"]: r for r in features.cut_list(fdoc) if r["Kind"] == "Timber"}
    chk("grid mark B3" in rows["PostB3"]["Notes"] and "grid mark A3-D3" in
        rows["Tie3"]["Notes"], "cut list carries the grid marks (%s; %s)"
        % (rows["PostB3"]["Notes"], rows["Tie3"]["Notes"]))
    t0 = time.time()
    _an, plan = features.assembly_plan(fdoc)
    log("   assembly order in %.1f s:\n   %s" % (time.time() - t0,
                                                  "\n   ".join(assembly.lines(plan))))
    braces = [n for n in ftimbers if n.startswith("Brace")]
    chk(plan.ok and all(plan.free[n] for n in braces),
        "assembly order found; every one of %d knee braces can be let in last"
        % len(braces))
    order = [m for ms_, _d in plan.assembly() for m in ms_]
    late = all(order.index("BraceA2EPost".replace("Post", "")) > order.index(x)
               for x in ("PostA2", "PlateA_1"))
    chk(late, "BraceA2E goes in after its post and plate")
    for name, value, what in (("Module", 3300, "module 3300"),
                              ("WallHeight", 2700, "wall height 2700"),
                              ("BraceLeg", 1000, "brace leg 1000"),
                              ("BeamDepth", 9.5 * 25.4, "8 x 10 plates, sills, tie (p77)")):
        set_param(fsheet, name, value)
        check_frame("F %s" % what, fdoc, fsheet, ftimbers, 4, 3)
    App.closeDocument(fdoc.Name)

    # ------------------------------------------------------------ A
    log("\n== A: assembly order from the document")
    for kind in ("lap", "tenon"):
        ad = App.newDocument("ModA_" + kind)
        mk = features.make_timber
        sl = mk((-400, 0, 0), (3400, 0, 0), S, S, label="Sill", doc=ad)
        p1 = mk((0, 0, 0), (0, 0, 2700), S, S, label="Post1", doc=ad)
        p2 = mk((3000, 0, 0), (3000, 0, 2700), S, S, label="Post2", doc=ad)
        pl = mk((-400, 0, 2700), (3400, 0, 2700), S, S, label="Plate", doc=ad)
        for p_, o_ in ((p1, sl), (p2, sl), (p1, pl), (p2, pl)):
            features.make_joint(p_, o_, JointType="MortiseTenon", Tradition=MI,
                                Through=False)
        if kind == "lap":
            br = mk((0, S / 2, 1800), (900, S / 2, 2700), 90, 140, label="Brace", doc=ad)
            jt = "DovetailBraceLap"
        else:
            br = mk((0, 0, 1800), (900, 0, 2700), 100, 140, label="Brace", doc=ad)
            jt = "BraceTenon"
        features.make_joint(br, p1, JointType=jt, Tradition=MI)
        features.make_joint(br, pl, JointType=jt, Tradition=MI)
        chk(fc.recompute(log, ad, kind), "%s frame recompute clean" % kind)
        bad = [o.Label for o in ad.Objects if hasattr(o, "Warnings") and list(o.Warnings)]
        chk(bad == [], "%s frame without warnings %s" % (kind, bad))
        inter = max(a.Shape.common(b.Shape).Volume for a in (sl, p1, p2, pl, br)
                    for b in (sl, p1, p2, pl, br) if a is not b)
        chk(inter < TOL, "%s frame: no interference (%.6f)" % (kind, inter))
        an, plan = features.assembly_plan(ad)
        log("   " + "\n   ".join(assembly.lines(plan)))
        chk(plan.ok and plan.last == ("Sill",), "%s: the sill is placed first" % kind)
        if kind == "lap":
            chk(len(plan.free["Brace"]) == 1 and abs(plan.free["Brace"][0].y - 1) < 1e-9,
                "the dovetailed brace comes out (goes in) square to the face, last")
            chk(plan.steps[0].members == ("Brace",), "the brace is the last piece in")
        else:
            chk(plan.free["Brace"] == [], "the tenoned brace cannot go in last")
            order = [s.members for s in plan.steps]
            chk(order.index(("Brace",)) > order.index(("Plate",)),
                "the tenoned brace goes in before the plate")
        data = features.frame_report(ad)
        chk(any("Brace" in line for line in data["assembly"]),
            "the report lists the assembly order")
        from freecad.mortise import report
        html = report.html(data)
        chk("Assembly order" in html, "report page has the assembly order section")
        App.closeDocument(ad.Name)

    # ------------------------------------------------------------ E
    log("\n== E: cut list and IFC")
    rows = features.cut_list(sd)
    spl = [r for r in rows if r["Kind"] == "Spline"]
    chk(len(spl) == 1 and spl[0]["Count"] == 3 and spl[0]["Section (mm)"] == "30 x 30 square",
        "cut list: one line of three 30 mm splines (%s)"
        % spl)
    vol = sum(r["Volume (m3)"] for r in rows if r["Kind"] == "Timber")
    shp = (sa.Shape.Volume + sb.Shape.Volume) / 1e9
    chk(abs(vol - shp) < 1e-6, "cut list volume == the shapes")
    try:
        from freecad.mortise import ifc
        path = os.path.join(fc.OUT, "modular_scarf.ifc")
        ifc.export(sd, path)
        import ifcopenshell
        import ifcopenshell.validate
        fi = ifcopenshell.open(path)
        sc = [e for e in fi.by_type("IfcMechanicalFastener")
              if e.PredefinedType == "SHEARCONNECTOR"]
        chk(len(sc) == 3, "IFC: three splines as shear connectors (%d)" % len(sc))
        lg = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(fi, lg)
        chk(lg.statements == [], "IFC validates (%s)" % lg.statements[:3])
    except ImportError as e:
        log("   IFC skipped:", e)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    paths, vols = {}, {}
    for d_ in (dd, bd, sd):
        p = os.path.join(fc.OUT, "modular_%s.FCStd" % d_.Name)
        vols[d_.Name] = {o.Label: o.Shape.Volume for o in d_.Objects
                         if hasattr(o, "Member")}
        d_.saveAs(p)
        paths[d_.Name] = p
    for name in list(paths):
        App.closeDocument(name)
    for name, p in paths.items():
        d_ = App.openDocument(p)
        chk(fc.bad_objects(d_) == [], "%s clean after open" % name)
        for o in d_.Objects:
            o.touch()
        d_.recompute()
        for lab, vol in vols[name].items():
            o = d_.getObjectsByLabel(lab)[0]
            chk(abs(o.Shape.Volume - vol) < 1e-6, "%s %s identical after a full "
                "recompute" % (name, lab))
        if name == "ModS":
            d_.UndoMode = 1
            j = d_.getObjectsByLabel("Scarf")[0]
            t = d_.getObjectsByLabel("Plate1")[0]
            before = t.Shape.Volume
            d_.openTransaction("scarf edit")
            j.ScarfOffset = 100     # a halved piece's volume moves with the centre
            d_.commitTransaction()
            chk(fc.recompute(log, d_, "R edited"), "recompute clean")
            edited = t.Shape.Volume
            chk(abs(edited - before) > 1, "moving the splice changes the plate")
            d_.undo()
            chk(fc.recompute(log, d_, "R undone"), "recompute clean")
            chk(abs(t.Shape.Volume - before) < 1e-6, "undo restores")
            d_.redo()
            chk(fc.recompute(log, d_, "R redone"), "recompute clean")
            chk(abs(t.Shape.Volume - edited) < 1e-6, "redo repeats")
        App.closeDocument(d_.Name)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_MODULAR_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
