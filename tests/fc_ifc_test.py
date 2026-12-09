"""Headless FreeCAD tests for the IFC export (freecad/mortise/ifc.py).

Run: tests/run_freecad_tests.sh ifc   (also part of the default run)
Log: tests/out/fc_ifc_test.txt, success marker MORTISE_IFC_OK.

Every check reads the written file back with IfcOpenShell (a fresh
``ifcopenshell.open``), never the objects the exporter built:

  F  one bay box frame with sills, curved braces and principal trusses:
     element counts per class (columns, beams, members by predefined
     type) equal to the timbers' roles; every timber's IFC body (read by
     IfcOpenShell's own geometry kernel, its faces closed into a solid and
     moved by the element's IFC placement) has the final timber's volume
     and bounding box; every
     peg is a DOWEL fastener of the peg's volume, as many as the cut list
     counts; material profile set usage with the member's section and the
     wood material; the frame's assembly holds every timber and peg and
     sits in the storey; one connection per joint with its pegs as the
     realizing elements; stock length and net volume in the pset / qto;
     the placement is the member frame; IfcOpenShell's schema validation
     finds no error
  T  loose timbers (no group) with a tusk tenon: the wedge as a
     USERDEFINED "wedge" fastener, elements directly in the storey
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_ifc_test.txt")


def main():
    fc.use_package()
    import FreeCAD as App
    import Part
    import ifcopenshell
    import ifcopenshell.geom
    import ifcopenshell.util.element as ue
    import ifcopenshell.util.placement as up
    import ifcopenshell.validate
    from freecad.mortise import cutlist, features, ifc

    chk = log.check
    log("IfcOpenShell", ifcopenshell.version)
    chk(ifc.available(), "IfcOpenShell available")

    # IfcOpenShell 0.8 (FreeCAD 1.1.4) serialises exact advanced B-reps;
    # 0.9.0 (the FreeCAD 26.3 Flatpak) has no serialiser, and ifc.export
    # writes tessellated bodies (ifc.TESSELLATION mm chordal error)
    exact = hasattr(ifcopenshell.geom, "serialise")
    tol_v, tol_b = (1e-6, 1e-3) if exact else (2e-4, ifc.TESSELLATION + 0.01)
    # (timbers: a 2e-4 relative volume bound covers the chordal loss of
    # peg holes and bends, measured worst under 1e-4)
    rep_type = "AdvancedBrep" if exact else "Tessellation"
    log("   bodies written as", rep_type)
    settings = ifcopenshell.geom.settings()
    settings.set("iterator-output", ifcopenshell.ifcopenshell_wrapper.SERIALIZED)

    def occ_of(el):
        """The element's body as IfcOpenShell's geometry kernel reads it
        (a set of faces in metres, local coordinates), closed into a solid,
        in millimetres and moved by the element's own IFC placement."""
        sh = ifcopenshell.geom.create_shape(settings, el)
        s = Part.Shape()
        s.importBrepFromString(sh.geometry.brep_data)
        shell = Part.Shell(s.scale(1000.0).Faces)
        if not shell.isClosed():
            return shell
        solid = Part.Solid(shell)
        m = up.get_local_placement(el.ObjectPlacement)
        solid.transformShape(App.Matrix(*[float(v) for row in m for v in row]), True)
        return solid

    def bbox_diff(a, b):
        return max(abs(x - y) for x, y in zip(
            (a.XMin, a.YMin, a.ZMin, a.XMax, a.YMax, a.ZMax),
            (b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax)))

    def validate(path, what):
        lg = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(ifcopenshell.open(path), lg)
        errs = [s for s in lg.statements if s.get("level", "").lower() == "error"]
        for e in errs[:5]:
            log("      ", str(e)[:300])
        chk(not errs, "%s: schema validation, %d statements, %d errors"
            % (what, len(lg.statements), len(errs)))

    def geometry(fi, by_guid, timbers, what):
        worst_v, worst_b = 0.0, 0.0
        bad = []
        for t in timbers:
            el = by_guid[t.Name]
            s = occ_of(el)
            dv = abs(s.Volume - t.Shape.Volume) / t.Shape.Volume
            db = bbox_diff(s.BoundBox, t.Shape.BoundBox)
            worst_v, worst_b = max(worst_v, dv), max(worst_b, db)
            if dv > tol_v or db > tol_b or not s.isValid() or s.ShapeType != "Solid":
                bad.append("%s dv %.2e db %.2e valid %s %s" % (t.Label, dv, db, s.isValid(),
                                                             s.ShapeType))
        for b in bad[:8]:
            log("      ", b)
        chk(not bad, "%s: every IFC body read back is a closed shell with the timber's volume (worst %.1e "
            "relative) and bounding box (worst %.1e mm)" % (what, worst_v, worst_b))

    # ------------------------------------------------------------- F
    log("\n== F: one bay frame, curved braces, sills, principal trusses")
    doc = App.newDocument("IfcF")
    group, _sheet, tmap, _js = features.make_box_frame(doc, bays=1, braces="Curved",
                                                       sills=True, roof="Principal trusses")
    doc.recompute()
    chk(not fc.bad_objects(doc), "frame built clean")
    timbers = [o for o in doc.Objects if features.is_type(o, features.Timber)]
    path = os.path.join(fc.OUT, "ifc_frame.ifc")
    n = ifc.export(doc, path)
    log("   exported:", {k: v for k, v in n.items() if k != "guids"})
    fi = ifcopenshell.open(path)
    chk(fi.schema == "IFC4", "IFC4 file")
    by_guid = {name: fi.by_guid(g) for name, g in n["guids"].items()}
    els = fi.by_type("IfcColumn") + fi.by_type("IfcBeam") + fi.by_type("IfcMember")
    chk(len(els) == len(timbers), "%d structural elements == %d timbers"
        % (len(els), len(timbers)))
    want = {}
    for t in timbers:
        fr = features.frame_of(t.Member)
        k = ifc.classify(t.Member.Role, (fr.x.x, fr.x.y, fr.x.z))
        want[k] = want.get(k, 0) + 1
    got = {}
    for e in els:
        k = (e.is_a(), e.PredefinedType)
        got[k] = got.get(k, 0) + 1
    log("   classes:", sorted(got.items()))
    chk(got == want, "classes and predefined types follow the roles")
    chk(got.get(("IfcColumn", "COLUMN")) == 4 and got.get(("IfcMember", "PURLIN"), 0) >= 2
        and got.get(("IfcMember", "BRACE"), 0) >= 8
        and got.get(("IfcMember", "RAFTER"), 0) >= 4,
        "four posts as columns, purlins, braces and rafters as members")
    chk(all(by_guid[t.Name].Name == t.Label for t in timbers), "element names = labels")
    geometry(fi, by_guid, timbers, "F")
    # pegs
    rows = features.cut_list(doc)
    pegs_cut = sum(r["Count"] for r in rows if r["Kind"] == "Peg")
    fas = fi.by_type("IfcMechanicalFastener")
    chk(len(fas) == pegs_cut == n["pegs"] and all(f_.PredefinedType == "DOWEL" for f_ in fas),
        "%d DOWEL fasteners == %d pegs in the cut list" % (len(fas), pegs_cut))
    # peg volumes: compare with the joints' loose solids, matched by name
    from freecad.mortise import shapes
    want_v = {}
    for j in doc.Objects:
        if features.is_type(j, features.Joint):
            for k, s in enumerate(features.result_of(j).loose):
                want_v["%s peg %d" % (j.Label, k + 1)] = shapes.solid(s).Volume
    want_b = {}
    for j in doc.Objects:
        if features.is_type(j, features.Joint):
            for k, s in enumerate(features.result_of(j).loose):
                want_b["%s peg %d" % (j.Label, k + 1)] = shapes.solid(s).BoundBox
    dv = max(abs(occ_of(f_).Volume - want_v[f_.Name]) / want_v[f_.Name] for f_ in fas)
    db = max(bbox_diff(occ_of(f_).BoundBox, want_b[f_.Name]) for f_ in fas)
    # a peg is all curved surface: a 0.05 mm chord loses up to about 1e-3
    # of a 19 mm peg's volume when tessellated
    chk(dv < (1e-6 if exact else 1e-3) and db < tol_b, "peg bodies read back at the pegs' volume (worst %.1e) "
        "and place (worst %.1e mm)" % (dv, db))
    # material and section
    bad = []
    for t in timbers:
        el = by_guid[t.Name]
        mat = ue.get_material(el)
        fr = features.frame_of(t.Member)
        ok = mat is not None and mat.is_a("IfcMaterialProfileSetUsage")
        if ok:
            prof = mat.ForProfileSet.MaterialProfiles[0]
            ok = (abs(prof.Profile.XDim - fr.width) < 1e-3
                  and abs(prof.Profile.YDim - fr.height) < 1e-3
                  and prof.Material.Name == "Oak (green, TRADA)"
                  and prof.Material.Category == "wood" and mat.CardinalPoint == 5)
        if not ok:
            bad.append(t.Label)
            if len(bad) == 1:
                log("      ", t.Label, mat, mat and getattr(mat, "ForProfileSet", None),
                    mat and mat.ForProfileSet.MaterialProfiles[0].Profile)
    chk(not bad, "every timber: profile set usage, section = member, green oak %s" % bad[:4])
    chk(all(ue.get_material(f_).Name == "Oak (green, TRADA)" for f_ in fas),
        "pegs in the same material")
    sets = fi.by_type("IfcMaterialProfileSet")
    secs = {(round(features.frame_of(t.Member).width, 3),
             round(features.frame_of(t.Member).height, 3)) for t in timbers}
    chk(len(sets) == len(secs), "one profile set per section (%d)" % len(sets))
    # assembly
    asm = fi.by_type("IfcElementAssembly")
    parts = [p for rel in asm[0].IsDecomposedBy for p in rel.RelatedObjects] if asm else []
    chk(len(asm) == 1 and asm[0].Name == group.Label
        and {p.GlobalId for p in parts} == {by_guid[t.Name].GlobalId for t in timbers} |
        {f_.GlobalId for f_ in fas},
        "one assembly %r with every timber and peg" % (asm[0].Name if asm else None))
    storey = fi.by_type("IfcBuildingStorey")[0]
    chk(ue.get_container(asm[0]) == storey, "assembly in the storey")
    chk(ue.get_aggregate(storey).is_a("IfcBuilding")
        and ue.get_aggregate(ue.get_aggregate(storey)).is_a("IfcSite"),
        "storey in building in site")
    # connections
    joints = [o for o in doc.Objects if features.is_type(o, features.Joint)]
    rels = fi.by_type("IfcRelConnectsElements")
    chk(len(rels) == len(joints), "%d connections == %d joints" % (len(rels), len(joints)))
    bad = []
    for j in joints:
        r = [r_ for r_ in rels if r_.Name == j.Label]
        nl = len(features.result_of(j).loose)
        a = [t for t in timbers if t.Member == j.TenonMember][0]
        b = [t for t in timbers if t.Member == j.MortiseMember][0]
        ok = len(r) == 1 and r[0].RelatingElement == by_guid[a.Name] and \
            r[0].RelatedElement == by_guid[b.Name]
        if ok and nl:
            ok = r[0].is_a("IfcRelConnectsWithRealizingElements") and \
                len(r[0].RealizingElements) == nl and r[0].ConnectionType == j.JointType
        if not ok:
            bad.append(j.Label)
    chk(not bad, "each joint connects its two timbers with its pegs %s" % bad[:4])
    # psets and quantities
    stock = {r["Name"]: r["Length (mm)"] for r in rows if r["Kind"] == "Timber"}
    bad = []
    for t in timbers:
        ps = ue.get_psets(by_guid[t.Name])
        q = [v for k, v in ps.items() if k.startswith("Qto_")][0]
        if abs(ps["Mortise_Timber"]["StockLength"] - stock[t.Label]) > 1e-6 or \
                abs(q["Length"] - stock[t.Label]) > 1e-6 or \
                abs(q["NetVolume"] - t.Shape.Volume / 1e9) > 1e-12 or \
                ps["Mortise_Timber"]["Role"] != t.Member.Role:
            bad.append(t.Label)
    chk(not bad, "stock length, net volume and role in the pset and qto %s" % bad[:4])
    # placement = member frame
    worst = 0.0
    for t in timbers:
        m = up.get_local_placement(by_guid[t.Name].ObjectPlacement)
        fr = features.frame_of(t.Member)
        for col, v in enumerate((fr.x, fr.y, fr.z, fr.start)):
            worst = max(worst, max(abs(m[i][col] - (v.x, v.y, v.z)[i]) for i in range(3)))
    chk(worst < 1e-6, "every placement is the member frame (worst %.1e)" % worst)
    curved = [t for t in timbers if t.Member.Curve == "Arched axis"]
    axes = [t for t in timbers if any(r.RepresentationIdentifier == "Axis" for r in
                                      by_guid[t.Name].Representation.Representations)]
    chk(curved and len(axes) == len(timbers) - len(curved),
        "an Axis representation on the %d straight timbers, none on %d curved"
        % (len(axes), len(curved)))
    brep = [r for t in curved for r in by_guid[t.Name].Representation.Representations
            if r.RepresentationIdentifier == "Body"]
    chk(brep and all(r.RepresentationType == rep_type for r in brep),
        "curved braces as %s bodies" % rep_type)
    validate(path, "F")
    App.closeDocument(doc.Name)

    # ------------------------------------------------------------- T
    log("\n== T: loose timbers, tusk tenon")
    tdoc = App.newDocument("IfcT")
    post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post", doc=tdoc)
    beam = features.make_timber((1500, 0, 2400), (0, 0, 2400), 150, 220, label="Beam", doc=tdoc)
    features.make_joint(beam, post, label="Tusk", JointType="TuskTenon")
    tdoc.recompute()
    tpath = os.path.join(fc.OUT, "ifc_tusk.ifc")
    n = ifc.export(tdoc, tpath)
    ft = ifcopenshell.open(tpath)
    fas = ft.by_type("IfcMechanicalFastener")
    chk(len(fas) == 1 and fas[0].PredefinedType == "USERDEFINED"
        and fas[0].ObjectType == "wedge", "the wedge as a USERDEFINED wedge fastener")
    j = tdoc.getObject("Tusk")
    wv = shapes.solid(features.result_of(j).loose[0]).Volume
    chk(abs(occ_of(fas[0]).Volume - wv) / wv < 1e-6, "wedge volume %.1f" % wv)
    st = ft.by_type("IfcBuildingStorey")[0]
    chk(not ft.by_type("IfcElementAssembly")
        and all(ue.get_container(e) == st for e in ft.by_type("IfcColumn") +
                ft.by_type("IfcBeam") + fas), "no assembly; everything in the storey")
    chk(ft.by_type("IfcColumn")[0].Name == "Post" and ft.by_type("IfcBeam")[0].Name == "Beam",
        "unassigned roles judged from the axis: post column, beam beam")
    tb = {"Post": post, "Beam": beam}
    geometry(ft, {k: ft.by_guid(g) for k, g in n["guids"].items()}, list(tb.values()), "T")
    validate(tpath, "T")
    App.closeDocument(tdoc.Name)
    del cutlist
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_IFC_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
