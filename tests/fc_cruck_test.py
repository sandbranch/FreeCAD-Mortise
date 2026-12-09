"""Headless FreeCAD tests for the cruck frame generator
(features.make_cruck_frame, crucks.py; step 4, piece 18).

Run: tests/run_freecad_tests.sh cruck   (also part of the default run)
Log: tests/out/fc_cruck_test.txt, success marker MORTISE_CRUCK_OK.

Every check below runs after each build and each sheet edit: clean
recompute, every Member where the pure layout puts it (start, end, sizes,
roll and, for blades, the elbow and the bend), every timber a valid single
solid, zero interference between any two timbers, no warnings, all joints
valid, and the frame bookkeeping: union of the plain timbers == the
timbers + every mortise clearance + the peg holes.

Sections
  C  one bay, full cruck, crossed apex, plates on the tie ends: the blades
     are bent (one cylindrical face each), mirror halves (equal volume, one
     Tree mark per truss), each blade's bend measured on the OCCT shape;
     lap pegs counted; edits of span, apex height, elbow, bend radius,
     blade depth, collar level; a bend radius that pushes the tie lap onto
     the bend is refused and recovering clears it
  A  saddle, yoke and butted apexes (one bay each), one edit each
  S  two bays, plates on spurs, curved wind braces: scarfed plates,
     purlins and ridge; an edit
  B  base cruck (blades tenoned into a high tie, principals above), and a
     raised yoke cruck
  E  exports of a one bay frame with spurs and a yoke apex: cut list (every
     stock length == the final shape's extent along its axis, total volume,
     one Tree line per truss, mirror halves), a shop drawing page per
     timber (overall dimension == the cut list, remeasured), BTLx (blades
     as blanks with their joints listed as not exported; written for the
     schema check on the host), IFC (an element per timber, blades
     IfcMember USERDEFINED "cruck", bodies with the timbers' volumes,
     ifcopenshell.validate clean)
  R  save, reopen, forced full recompute, undo and redo of a sheet edit
"""
import json
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_cruck_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import core, crucks, features, frames, shapes

    chk = log.check

    def sheet_values(sheet):
        return {n: float(sheet.get(n)) for n, _d, _t in crucks.PARAMS}

    def set_param(sheet, name, value):
        row = [n for n, _d, _t in crucks.PARAMS].index(name) + 2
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
        """Peg holes left empty: scarf and lap pegs run straight through
        both members (each cut's own hole region); drawbored M&T pegs: the
        receiving holes outside the tenon and the tenon's own holes. A
        receiving hole is its cutting tool clipped to the member: a peg
        tilted to the face (a leaning blade foot in its sill) has flat ends
        that the stored region cylinder leaves poking out on one side and
        short on the other (114 mm^3 for the default foot)."""
        holes = []
        for j in js:
            ct, cm = features.result_of(j).cuts
            if j.JointType in ("BridleScarf", "HalvedScarf", "Scarf"):
                holes += [shapes.solid(x) for c in (ct, cm) for x in c.subs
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

    def check_frame(label, doc, sheet, timbers, topo, books=True):
        """topo: the cruck_frame keyword arguments the frame was made with."""
        log("\n-- " + label)
        t0 = time.time()
        ok = chk(fc.recompute(log, doc, label), "recompute clean")
        log("   recompute %.1f s" % (time.time() - t0))
        vals = sheet_values(sheet)
        ms, _js, _ts = crucks.cruck_frame(**topo)
        want = crucks.member_frames(ms, vals)
        worst = 0.0
        for m in ms:
            got = features.frame_of(timbers[m.name].Member)
            w = want[m.name]
            worst = max(worst, (got.start - w.start).length, (got.end - w.end).length,
                        abs(got.width - w.width), abs(got.height - w.height),
                        (got.y - w.y).length * 1000.0)
            if core.is_bent(w):
                gb, wb = core.bend_of(got), core.bend_of(w)
                worst = max(worst, (gb.knee - wb.knee).length, abs(gb.radius - wb.radius),
                            abs(gb.angle - wb.angle) * 1000.0)
        ok &= chk(worst < 1e-6, "every Member where the layout puts it, blades bent as it "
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
            holes = hole_solids(js)
            hole_space = union.common(holes[0].fuse(holes[1:])).Volume if holes else 0.0
            tot = sum(t.Shape.Volume for t in ts)
            diff = union.Volume - tot - clear - hole_space
            ok &= chk(abs(diff) < 0.05,
                      "union of the plain timbers %.2f == timbers %.2f + clearances %.2f + "
                      "peg holes %.2f (diff %.2e)" % (union.Volume, tot, clear, hole_space,
                                                      diff))
        pegs = sum(j.LooseParts for j in js)
        log("   %d timbers, %d joints, %d pegs" % (len(ts), len(js), pegs))
        return ok

    def blades_of(timbers):
        return {n: t for n, t in timbers.items() if t.Member.Curve == core.CRUCK}

    # ------------------------------------------------------------ C
    log("\n== C: one bay, full cruck, crossed apex, plates on the tie ends")
    topo = dict(bays=1)
    doc = App.newDocument("CruckC")
    doc.UndoMode = 1
    group, sheet, timbers, made = features.make_cruck_frame(doc, **topo)
    ms, js, _ = crucks.cruck_frame(**topo)
    chk(len(timbers) == len(ms) and len(made) == len(js),
        "%d timbers, %d joints as the layout" % (len(timbers), len(made)))
    chk(sheet in group.Group, "frame group holds the timbers and the sheet")
    bl = blades_of(timbers)
    chk(sorted(bl) == ["Blade0A", "Blade0B", "Blade1A", "Blade1B"], "four blades %s"
        % sorted(bl))
    chk(bl["Blade0A"].Member.ExpressionEngine != [], "blades bound to the sheet")
    trees = {n: t.Member.Tree for n, t in bl.items()}
    chk(trees["Blade0A"] == trees["Blade0B"] == "Truss0" and trees["Blade1A"] == "Truss1",
        "one Tree mark per truss %s" % trees)
    check_frame("C1 defaults", doc, sheet, timbers, topo)
    # sills (Charles p26): each blade stands on its sill and enters it only
    # with its tenon: the blade below the sill top == the tenon's volume
    import Part
    sv = sheet_values(sheet)
    chk(all(("Sill" + s_) in timbers for s_ in "AB"), "a sill under each row of feet")
    for n in ("Blade0A", "Blade1B"):
        foot = doc.getObject(n + "Foot")
        ct = features.result_of(foot).cuts[0]
        tsol = [shapes.solid(x) for x in ct.adds]
        ten = sum(t_.Volume for t_ in tsol) - sum(
            shapes.solid(x).common(tsol[0]).Volume for x in ct.regions
            if isinstance(x, core.Cyl))
        below = Part.makeBox(1e5, 1e5, 1e4, App.Vector(-5e4, -5e4, sv["FootLevel"] - 1e4))
        vin = timbers[n].Shape.common(below).Volume
        chk(abs(vin - ten) < 1e-3 and ten > 0, "%s below the sill top %.3f == its tenon "
            "less its peg hole %.3f mm^3" % (n, vin, ten))
    va, vb = bl["Blade0A"].Shape.Volume, bl["Blade0B"].Shape.Volume
    chk(abs(va - vb) < 1e-3, "the two blades of a truss are mirror halves: equal volume "
        "(%.3f, %.3f)" % (va, vb))
    # the bend measured on the OCCT blade: one toroidal or cylindrical face
    # family of the bend's radius +- half the depth
    f = features.frame_of(bl["Blade0A"].Member)
    bend = core.bend_of(f)
    radii = sorted({round(fc_.Surface.Radius, 3) for fc_ in bl["Blade0A"].Shape.Faces
                    if hasattr(fc_.Surface, "Radius")
                    and abs(fc_.Surface.Radius - bend.radius) <= f.height / 2 + 1}
                   - {round(r, 3) for r in ()})
    want = sorted({round(bend.radius - f.height / 2, 3), round(bend.radius + f.height / 2, 3)})
    chk(all(r in radii for r in want), "bend faces of radius R -+ depth/2 on the OCCT blade "
        "%s (found %s)" % (want, radii))
    # tapered blade (piece 21): the plain OCCT body equals the pure one,
    # and a slice square to the head leg is the head section
    plain = shapes.member_solid(f)
    pv = core.CurvedBody(f).volume()
    chk(abs(plain.Volume - pv) / pv < 1e-9 and plain.isValid(),
        "tapered blade body: OCCT %.3f == pure %.3f mm^3" % (plain.Volume, pv))
    hl = core.leg_frame(f, 1)
    tb = core.taper_of(f)
    mid = tb.q1 + hl.x * ((f.end - tb.q1).length / 2)
    sl = plain.slice(App.Vector(*hl.x), App.Vector(*mid).dot(App.Vector(*hl.x)))
    area = Part.Face(sl[0]).Area if sl else 0.0
    chk(abs(area - sv["BladeWidth"] * sv["BladeHeadDepth"]) < 1e-6,
        "head leg section %.4f == %g x %g" % (area, sv["BladeWidth"], sv["BladeHeadDepth"]))
    sl0 = plain.slice(App.Vector(*core.bend_of(f).t0),
                      App.Vector(*(f.start + core.bend_of(f).t0 * 300)).dot(
                          App.Vector(*core.bend_of(f).t0)))
    a0 = Part.Face(sl0[0]).Area if sl0 else 0.0
    chk(abs(a0 - sv["BladeWidth"] * sv["BladeDepth"]) < 1e-6,
        "foot leg section %.4f == %g x %g" % (a0, sv["BladeWidth"], sv["BladeDepth"]))
    pegs = sum(j.LooseParts for j in made if j.JointType == "HalfLap")
    laps = [j for j in made if j.JointType == "HalfLap" and j.Pegs > 0]
    chk(pegs == 2 * len(laps) and len(laps) > 0, "two pegs in each pegged lap (%d in %d)"
        % (pegs, len(laps)))
    for name, value in (("Span", 5400), ("ApexHeight", 6000), ("ElbowRise", 2300),
                        ("BendRadius", 1000), ("BladeDepth", 320), ("CollarLevel", 0.65),
                        ("BladeHeadDepth", 320), ("BladeHeadDepth", 240)):
        set_param(sheet, name, value)
        check_frame("C %s = %g" % (name, value), doc, sheet, timbers, topo,
                    books=name in ("BladeDepth", "BendRadius", "BladeHeadDepth"))
    log("\n-- C negative: a bend radius that reaches the tie lap")
    set_param(sheet, "BendRadius", 4000)
    doc.recompute()
    bad = [o.Label for o in doc.Objects if "Invalid" in o.State]
    msgs = [w for t in bl.values() for w in t.Warnings]
    chk(bad != [], "refused: %s" % bad[:4])
    set_param(sheet, "BendRadius", 1200)
    check_frame("C recovered", doc, sheet, timbers, topo, books=False)

    # ------------------------------------------------------------ A
    others = []
    for apex, edit in (("Saddle", ("SaddleHeight", 240)), ("Yoke", ("YokeDrop", 160)),
                       ("Butted", ("ApexTieDrop", 700))):
        log("\n== A: %s apex" % apex)
        topo_a = dict(bays=1, apex=apex)
        adoc = App.newDocument("Cruck" + apex)
        _g, asheet, atimbers, _m = features.make_cruck_frame(adoc, **topo_a)
        check_frame("A %s defaults" % apex, adoc, asheet, atimbers, topo_a)
        set_param(asheet, *edit)
        check_frame("A %s %s = %g" % ((apex,) + edit), adoc, asheet, atimbers, topo_a,
                    books=False)
        others.append(adoc)

    # ------------------------------------------------------------ S
    log("\n== S: two bays, plates on spurs, curved wind braces")
    topo_s = dict(bays=2, plates="Spurs", braces="Curved")
    sdoc = App.newDocument("CruckS")
    _g, ssheet, stimbers, _m = features.make_cruck_frame(sdoc, **topo_s)
    pieces = sorted(n for n in stimbers if n.startswith(("Plate", "Purlin", "Ridge")))
    chk(any(n.endswith("2") for n in pieces), "plates, purlins, ridge scarfed: %s" % pieces)
    chk(not any(n.startswith("Tie") for n in stimbers), "open trusses: no tie beam")
    check_frame("S defaults", sdoc, ssheet, stimbers, topo_s)
    set_param(ssheet, "BayLength", 3900)
    check_frame("S BayLength = 3900", sdoc, ssheet, stimbers, topo_s, books=False)
    others.append(sdoc)

    # ------------------------------------------------------------ B
    for cr, apex, plates in (("Base", "Crossed", "Spurs"), ("Raised", "Yoke", "Tie ends")):
        log("\n== B: %s cruck, %s apex" % (cr, apex))
        topo_b = dict(bays=1, cruck=cr, apex=apex, plates=plates)
        bdoc = App.newDocument("Cruck" + cr)
        _g, bsheet, btimbers, _m = features.make_cruck_frame(bdoc, **topo_b)
        check_frame("B %s defaults" % cr, bdoc, bsheet, btimbers, topo_b)
        if cr == "Base":
            chk(all(("Principal%d%s" % (i, s)) in btimbers for i in (0, 1) for s in "AB"),
                "principals above the tie")
            set_param(bsheet, "BaseTieLevel", 3400)
        else:
            f0 = features.frame_of(btimbers["Blade0A"].Member)
            chk(abs(f0.start.z - crucks.DEFAULTS["RaisedFootLevel"]) < 1e-9,
                "raised blade feet at %.0f" % f0.start.z)
            set_param(bsheet, "FootLevel", 1000)
        check_frame("B %s edited" % cr, bdoc, bsheet, btimbers, topo_b, books=False)
        others.append(bdoc)

    # ------------------------------------------------------------ H
    for cr, arch, edit in (("Full", "Curved", ("ArchBraceRise", 160)),
                           ("Raised", "Straight", ("ArchFoot", 0.3))):
        log("\n== H: %s cruck, open truss with %s arch braces" % (cr, arch.lower()))
        topo_h = dict(bays=1, cruck=cr, plates="Spurs", arch=arch)
        hdoc = App.newDocument("CruckArch" + cr)
        _g, hsheet, htimbers, _m = features.make_cruck_frame(hdoc, **topo_h)
        arches = sorted(n for n in htimbers if n.startswith("ArchBrace"))
        chk(len(arches) == 4, "an arch brace from each blade to the collar %s" % arches)
        if arch == "Curved":
            chk(all(htimbers[n].Member.Curve == core.ARCHED_AXIS for n in arches),
                "curved arch braces")
        check_frame("H %s defaults" % cr, hdoc, hsheet, htimbers, topo_h)
        set_param(hsheet, *edit)
        check_frame("H %s %s = %g" % ((cr,) + edit), hdoc, hsheet, htimbers, topo_h,
                    books=False)
        others.append(hdoc)

    # ------------------------------------------------------------ E
    log("\n== E: exports of a one bay frame, spurs, yoke apex")
    from freecad.mortise import cutlist, drawings, ifc
    edoc = App.newDocument("CruckE")
    _g, _es, etimbers, _m = features.make_cruck_frame(edoc, bays=1, plates="Spurs",
                                                     apex="Yoke")
    chk(fc.recompute(log, edoc, "E"), "recompute clean")

    def local_extents(timber):
        f = features.frame_of(timber.Member)
        m = App.Matrix(f.x.x, f.x.y, f.x.z, 0, f.y.x, f.y.y, f.y.z, 0,
                       f.z.x, f.z.y, f.z.z, 0, 0, 0, 0, 1)
        sh = timber.Shape.copy()
        sh.translate(App.Vector(*f.start) * -1)
        sh = sh.transformGeometry(m)
        bb = sh.optimalBoundingBox(False, False)
        return bb.XLength, bb.YLength, bb.ZLength

    table = features.cut_list(edoc)
    rows = {r["Name"]: r for r in table if r["Kind"] == "Timber"}
    worst, wn = 0.0, ""
    for n, t in etimbers.items():
        L, W, H = local_extents(t)
        r = rows[n]
        d = abs(L - r["Length (mm)"])
        if "cruck blade" in r["Notes"]:
            # the bent blade's blank depth: its tree's line (0.1 mm)
            tr = [x for x in table if x["Kind"] == "Tree" and n in x["Joints"].split("; ")]
            d = max(d, abs(H - tr[0]["Height (mm)"]))
        if d > worst:
            worst, wn = d, n
    chk(worst < 0.06, "every stock length == the final shape's extent along its axis, "
        "blade blanks as deep as the shape (worst %.4f at %s)" % (worst, wn))
    vol = sum(t.Shape.Volume for t in etimbers.values())
    tv = [r for r in table if r["Kind"] == "Total volume"][0]["Volume (m3)"]
    chk(abs(tv - vol / 1e9) < 1e-5, "total volume %.6f m3 == the shapes" % tv)
    trees = [r for r in table if r["Kind"] == "Tree"]
    blank = rows["Blade0A"]
    chk(len(trees) == 2 and all("mirror halves" in r["Notes"] for r in trees)
        and all(abs(r["Width (mm)"] - 2 * blank["Width (mm)"] - cutlist.TREE_KERF) < 0.2
                for r in trees),
        "one Tree line per truss, mirror halves, two blade thicknesses and a kerf wide: %s"
        % [(r["Name"], r["Section (mm)"], r["Length (mm)"]) for r in trees])
    log("   blade blank: %s x %s x %s, %s" % (blank["Length (mm)"], blank["Width (mm)"],
                                            blank["Height (mm)"], blank["Notes"]))
    # shop drawings
    out = drawings.make_shop_drawings(edoc, [etimbers["Blade0A"], etimbers["Yoke0"],
                                             etimbers["Spur0A"], etimbers["Collar0"]])
    worst, wn = 0.0, ""
    for page, views, dims in out:
        t = views["+y face"].Source[0]
        ov = dims["overall"][0].getRawValue()
        if abs(ov - rows[t.Label]["Length (mm)"]) > worst:
            worst, wn = abs(ov - rows[t.Label]["Length (mm)"]), t.Label
    chk(len(out) == 4 and worst < 0.06, "%d pages, every overall dimension == the cut "
        "list (worst %.4f %s)" % (len(out), worst, wn))
    rm = max(drawings.remeasure(p_)[0] for p_, _v, _d in out)
    chk(rm < 1e-6, "every dimension measured again on the projection (worst %.2e)" % rm)
    bad = [v.Label for _p, vs, _d in out for v in vs.values() if "Invalid" in v.State]
    chk(bad == [], "every view valid %s" % bad[:4])
    # the right column of each page: the joint notes overlap no dimension
    # label and no end view, and stay above the title block (a bent blade's
    # end views are tall and its far-end labels reach into the column)
    from freecad.mortise import dimlayout, sheet
    clash = []
    for p_, vs, ds in out:
        data = json.loads(drawings.overlay_of(p_).DimensionData)
        font = data["font"]
        tx = [t_ for t_ in data["texts"]]
        k0 = next(i for i, t_ in enumerate(tx) if t_[2] == "Joints:")
        notes = [(t_[0], t_[1] - 0.3 * t_[3], t_[0] + 0.62 * t_[3] * len(t_[2]),
                  t_[1] + t_[3], t_[2]) for t_ in tx[k0:]]
        boxes = []
        for key, dl in ds.items():
            for d_ in dl:
                kind, (cx, cy), _pa, _pb, val = drawings.dim_geometry(d_)
                w = dimlayout.text_width(val, font)
                th = 1.25 * font
                boxes.append((cx - w / 2, cy - th / 2, cx + w / 2, cy + th / 2, d_.Name)
                             if kind == "DistanceX" else
                             (cx - th / 2, cy - w / 2, cx + th / 2, cy + w / 2, d_.Name))
        for lab in ("start end", "end end"):
            v = vs[lab]
            bx = drawings._extent(v)
            sc_ = v.Scale
            x, y = drawings._val(v.X), drawings._val(v.Y)
            boxes.append((x + bx[0] * sc_, y + bx[2] * sc_, x + bx[1] * sc_,
                          y + bx[3] * sc_, lab))
        floor = sheet.tb_box()[3]
        for nb in notes:
            if nb[1] < floor:
                clash.append((p_.Label, nb[4], "title block"))
            for b_ in boxes:
                if nb[0] < b_[2] and b_[0] < nb[2] and nb[1] < b_[3] and b_[1] < nb[3]:
                    clash.append((p_.Label, nb[4], b_[4]))
    chk(clash == [], "joint notes clear of labels, end views and the title block %s"
        % clash[:4])
    for p_, _v, _d in out:
        if "Blade0A" in p_.Label:
            drawings.export_dxf(p_, os.path.join(fc.OUT, "shop_cruck_blade.dxf"))
    # BTLx
    parts = features.btlx_parts(edoc)
    blades = [pe for pe in parts if pe.part.name.startswith("Blade")]
    chk(len(parts) == len(etimbers) and len(blades) == 4
        and all(any("cruck blade" in s for s in pe.skipped) for pe in blades),
        "a part per timber; the four blades as blanks, their joints listed: %s"
        % blades[0].skipped[:2])
    features.export_btlx(edoc, os.path.join(fc.OUT, "btlx_cruck.btlx"))
    # IFC
    import ifcopenshell
    import ifcopenshell.validate
    path = os.path.join(fc.OUT, "cruck.ifc")
    ifc.export(edoc, path)
    f_ = ifcopenshell.open(path)
    els = [e for e in f_.by_type("IfcBuildingElement") if e.Name in etimbers]
    crk = [e for e in els if e.is_a("IfcMember") and e.PredefinedType == "USERDEFINED"
           and e.ObjectType == "cruck"]
    chk(len(els) == len(etimbers) and len(crk) == 4,
        "an IFC element per timber (%d), the 4 blades IfcMember USERDEFINED cruck (%d)"
        % (len(els), len(crk)))
    lg = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f_, lg)
    errs = [x for x in lg.statements if x.get("level", "").lower() == "error"]
    chk(errs == [], "ifcopenshell.validate: no errors (%d statements) %s"
        % (len(lg.statements), errs[:3]))
    App.closeDocument(edoc.Name)

    # ------------------------------------------------------------ R
    log("\n== R: save, reopen, undo, redo")
    path = os.path.join(fc.OUT, "cruck_c.FCStd")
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
    doc.openTransaction("apex")
    set_param(sheet, "ApexHeight", 5800)
    doc.commitTransaction()
    chk(fc.recompute(log, doc, "R apex 5800"), "recompute clean")
    changed = abs(timbers["Blade0A"].Shape.Volume - vols["Blade0A"]) > 1.0
    chk(changed, "the blades follow the apex height")
    doc.undo()
    chk(fc.recompute(log, doc, "R undo"), "recompute clean")
    chk(all(abs(timbers[n].Shape.Volume - v) < 1e-6 for n, v in vols.items()),
        "undo restores every timber")
    doc.redo()
    chk(fc.recompute(log, doc, "R redo"), "recompute clean")
    chk(abs(timbers["Blade0A"].Shape.Volume - vols["Blade0A"]) > 1.0, "redo repeats")
    App.closeDocument(doc.Name)
    del msgs
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_CRUCK_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
