"""IFC4 export of the final timbers, through IfcOpenShell.

Why a direct export and not the C2 option from the step 1 spike (an Arch
Structure as the Member): C2 would change what a Member is, and with it
every saved document (tests/fc_legacy_test.py holds eight generations of
them), to get an IFC export that FreeCAD's BIM exporter would then write
from the Structure's *definition* (a plain extrusion), not from the
machined timber. Writing the final shapes ourselves keeps A3 untouched and
puts in the file what the frame really is: each Timber with its tenons,
mortises, laps and peg holes as an exact B-rep (``ifcopenshell.geom.
serialise``, the same call FreeCAD's own exportIFC uses, which writes
IfcAdvancedBrep with planes, cylinders and the tori of curved braces).

What goes in the file
    IfcProject (millimetres) > IfcSite > IfcBuilding > IfcBuildingStorey.
    Each Timber: IfcColumn (posts), IfcBeam (plates, sills, ties, girts,
    ridge) or IfcMember (braces, wind braces, rafters, principals,
    collars, purlins, king and queen posts, struts, straining beams) with
    a predefined type (``classify``), placed in its
    member frame (origin at Start, x along the axis, z the section's
    height direction), with a Body (B-rep) and, for straight members, an
    Axis representation; material through an IfcMaterialProfileSetUsage
    whose IfcMaterialProfileSet holds the wood material and the member's
    rectangular section (IfcRectangleProfileDef, named "150 x 200");
    Pset "Mortise_Timber" (section, stock length, joints, curve, jowl) and
    the IFC base quantities (Length = stock length, NetVolume).
    Each peg and wedge: IfcMechanicalFastener (DOWEL / USERDEFINED wedge)
    with the same material.
    Each Joint: IfcRelConnectsWithRealizingElements between its two
    timbers, its pegs as the realizing elements (IfcRelConnectsElements
    when it has none), the joint type as ConnectionType, the summary as
    Description.
    Each document group of timbers (the box frame's group): an
    IfcElementAssembly (PredefinedType RIGID_FRAME) aggregating its
    timbers and their pegs; loose timbers stay directly in the storey.

The material name is the joints' tradition's wood (TRADA: green oak), the
same for every element; a frame of mixed species would need a Member
property, which does not exist yet.
"""

import math

#: (IFC class, PredefinedType) per frame role (frames.MemberDef.role,
#: stored on the Member as Role by make_box_frame)
ROLE_CLASS = {
    "post": ("IfcColumn", "COLUMN"),
    "plate": ("IfcBeam", "BEAM"),
    "sill": ("IfcBeam", "BEAM"),
    "tie": ("IfcBeam", "BEAM"),
    "girt": ("IfcBeam", "BEAM"),
    "ridge": ("IfcBeam", "BEAM"),
    "brace": ("IfcMember", "BRACE"),
    "windbrace": ("IfcMember", "BRACE"),
    "rafter": ("IfcMember", "RAFTER"),
    "principal": ("IfcMember", "RAFTER"),
    "collar": ("IfcMember", "COLLAR"),
    "purlin": ("IfcMember", "PURLIN"),
    "kingpost": ("IfcMember", "POST"),
    "queenpost": ("IfcMember", "POST"),
    "strut": ("IfcMember", "STRUT"),
    "straining": ("IfcMember", "STRUT"),
    # cruck frames (piece 18): a blade is post and principal rafter in one
    # curved timber, which no IFC4 IfcMemberType names: USERDEFINED, with
    # ObjectType "cruck" (the role)
    "cruck": ("IfcMember", "USERDEFINED"),
    "spur": ("IfcBeam", "BEAM"),
    "saddle": ("IfcBeam", "BEAM"),
    "yoke": ("IfcMember", "COLLAR"),
    # wagoya (piece 25): the koya-zuka is a short roof post on a hari
    "koyazuka": ("IfcMember", "POST"),
    # American square rule frame (Beemer core frame)
    "joist": ("IfcBeam", "JOIST"),
    "summer": ("IfcBeam", "BEAM"),
    "doorpost": ("IfcMember", "STUD"),
    # English barn (piece 28): a short post on a tie under the purlin plate
    "purlinpost": ("IfcMember", "POST"),
    "anchorbeam": ("IfcBeam", "BEAM"),
    "stud": ("IfcMember", "STUD"),
    # Song hall (piece 34): the short post (shuzhu) on a beam under a purlin
    # or the ridge, and the architrave (lan'e) between the column tops
    "shuzhu": ("IfcMember", "POST"),
    "tangyo": ("IfcMember", "RAFTER"),
    "eavesarm": ("IfcBeam", "BEAM"),
    "architrave": ("IfcBeam", "BEAM"),
}

WOOD = {"TRADA green oak (UK)": "Oak (green, TRADA)"}
#: chordal tolerance (mm) of the tessellated body written when IfcOpenShell
#: cannot serialise a B-rep (see ``export``)
TESSELLATION = 0.05
DEFAULT_WOOD = "Timber"


def classify(role, axis):
    """(IFC class, PredefinedType) for a member: by its role when it has
    one, else by its axis direction (unit (x, y, z)): within 5 deg of
    vertical a column, within 5 deg of level a beam, otherwise a brace."""
    if role in ROLE_CLASS:
        return ROLE_CLASS[role]
    s = abs(axis[2])
    if s > math.cos(math.radians(5)):
        return ("IfcColumn", "COLUMN")
    if s < math.sin(math.radians(5)):
        return ("IfcBeam", "BEAM")
    return ("IfcMember", "BRACE")


def available():
    """True when IfcOpenShell can be imported (it ships with FreeCAD's BIM
    workbench in the 1.x Flatpak and AppImage)."""
    try:
        import ifcopenshell  # noqa: F401
        import ifcopenshell.geom  # noqa: F401
        return True
    except ImportError:
        return False


def export(doc, path, timbers=None):
    """Write the document's timbers (or the given ones), their pegs and
    joints to an IFC4 file. Returns a summary dict (counts, the GlobalId of
    every timber by Name)."""
    import numpy as np
    import ifcopenshell
    import ifcopenshell.api
    import ifcopenshell.geom
    import ifcopenshell.guid
    import ifcopenshell.util.element
    import FreeCAD as App
    from . import core, features, shapes

    run = ifcopenshell.api.run
    ts = timbers or [o for o in doc.Objects if features.is_type(o, features.Timber)]
    tnames = {t.Name for t in ts}
    f = run("project.create_file", version="IFC4")
    project = run("root.create_entity", f, ifc_class="IfcProject", name=doc.Label)
    run("unit.assign_unit", f)             # mm, m2, m3
    model = run("context.add_context", f, context_type="Model")
    body = run("context.add_context", f, context_type="Model", context_identifier="Body",
               target_view="MODEL_VIEW", parent=model)
    axis_ctx = run("context.add_context", f, context_type="Model",
                   context_identifier="Axis", target_view="GRAPH_VIEW", parent=model)
    site = run("root.create_entity", f, ifc_class="IfcSite", name="Site")
    building = run("root.create_entity", f, ifc_class="IfcBuilding", name=doc.Label)
    storey = run("root.create_entity", f, ifc_class="IfcBuildingStorey", name="Frame")
    run("aggregate.assign_object", f, products=[site], relating_object=project)
    run("aggregate.assign_object", f, products=[building], relating_object=site)
    run("aggregate.assign_object", f, products=[storey], relating_object=building)

    trads = sorted({getattr(j, "Tradition", "") for j in doc.Objects
                    if features.is_type(j, features.Joint)} - {""})
    wood = WOOD.get(trads[0], DEFAULT_WOOD) if len(trads) == 1 else DEFAULT_WOOD
    material = run("material.add_material", f, name=wood, category="wood")
    profile_sets = {}

    def profile_set(w, h):
        key = (round(w, 3), round(h, 3))
        if key not in profile_sets:
            name = "%g x %g" % key
            ps = run("material.add_material_set", f, name=name,
                     set_type="IfcMaterialProfileSet")
            prof = f.create_entity("IfcRectangleProfileDef", ProfileType="AREA",
                                   ProfileName=name, XDim=key[0], YDim=key[1])
            run("material.add_profile", f, profile_set=ps, material=material, profile=prof)
            profile_sets[key] = ps
        return profile_sets[key]

    def placement_matrix(fr):
        m = np.eye(4)
        for col, v in enumerate((fr.x, fr.y, fr.z)):
            m[0:3, col] = (v.x, v.y, v.z)
        m[0:3, 3] = (fr.start.x, fr.start.y, fr.start.z)
        return m

    def body_rep(shape, m):
        """The shape moved into the placement's frame, as an IFC B-rep."""
        inv = App.Matrix(*[float(v) for v in np.linalg.inv(m).flatten()])
        sh = shape.copy()
        sh.transformShape(inv, True)
        if not hasattr(ifcopenshell.geom, "serialise"):
            return mesh_rep(sh)
        pds = ifcopenshell.geom.serialise(f.schema, sh.exportBrepToString())
        if pds is None:
            raise ValueError("IfcOpenShell could not serialise the shape")
        pds = f.add(pds)
        for rep in pds.Representations:
            rep.ContextOfItems = body
        return pds

    def mesh_rep(sh):
        """Fallback when IfcOpenShell has no B-rep serialiser (0.9.0, as in
        the FreeCAD 26.3 Flatpak: ``serialise`` is commented out there):
        the shape tessellated to TESSELLATION mm as an IfcTriangulatedFaceSet,
        what FreeCAD 26.3's own exporter falls back to as well. Planar faces
        stay exact; curved ones (peg holes, bends) are chordal."""
        pts, tris = sh.tessellate(TESSELLATION)
        plist = f.create_entity("IfcCartesianPointList3D",
                                CoordList=[(p.x, p.y, p.z) for p in pts])
        fs = f.create_entity("IfcTriangulatedFaceSet", Coordinates=plist, Closed=True,
                             CoordIndex=[(a + 1, b + 1, c + 1) for a, b, c in tris])
        rep = f.create_entity("IfcShapeRepresentation", ContextOfItems=body,
                              RepresentationIdentifier="Body",
                              RepresentationType="Tessellation", Items=[fs])
        return f.create_entity("IfcProductDefinitionShape", Representations=[rep])

    def element(cls, name, ptype, shape, m, userdefined=None):
        el = run("root.create_entity", f, ifc_class=cls, name=name,
                 predefined_type=ptype)
        if userdefined:
            el.ObjectType = userdefined
        # edit_object_placement scales the matrix it is given in place
        run("geometry.edit_object_placement", f, product=el, matrix=m.copy(), is_si=False)
        el.Representation = body_rep(shape, m)
        return el

    def fill_pset(el, name, props):
        ps = run("pset.add_pset", f, product=el, name=name)
        run("pset.edit_pset", f, pset=ps, properties=props)

    cut = {r["Name"]: r for r in features.cut_list(doc) if r["Kind"] == "Timber"}
    by_name, out_counts = {}, {"IfcColumn": 0, "IfcBeam": 0, "IfcMember": 0}
    for t in ts:
        mem = t.Member
        fr = features.frame_of(mem)
        role = getattr(mem, "Role", "")
        cls, ptype = classify(role, (fr.x.x, fr.x.y, fr.x.z))
        m = placement_matrix(fr)
        el = element(cls, t.Label, ptype, t.Shape, m)
        if role:
            el.ObjectType = role
        out_counts[cls] += 1
        straight = not core.is_bent(fr)
        if straight:
            line = f.create_entity("IfcPolyline", Points=[
                f.create_entity("IfcCartesianPoint", Coordinates=(0.0, 0.0, 0.0)),
                f.create_entity("IfcCartesianPoint", Coordinates=(float(fr.length), 0.0, 0.0))])
            ax = f.create_entity("IfcShapeRepresentation", ContextOfItems=axis_ctx,
                                 RepresentationIdentifier="Axis",
                                 RepresentationType="Curve3D", Items=[line])
            el.Representation.Representations = [ax] + list(el.Representation.Representations)
        run("material.assign_material", f, products=[el], type="IfcMaterialProfileSetUsage",
            material=profile_set(fr.width, fr.height))
        usage = ifcopenshell.util.element.get_material(el)
        usage.CardinalPoint = 5          # mid-depth centre: the member axis
        row = cut.get(t.Label, {})
        fill_pset(el, "Mortise_Timber", {
            "Section": "%g x %g" % (round(fr.width, 3), round(fr.height, 3)),
            "StockLength": float(row.get("Length (mm)", fr.length)),
            "Joints": row.get("Joints", ""),
            "Notes": row.get("Notes", ""),
            "Role": role})
        qname = {"IfcColumn": "Qto_ColumnBaseQuantities", "IfcBeam": "Qto_BeamBaseQuantities",
                 "IfcMember": "Qto_MemberBaseQuantities"}[cls]
        qto = run("pset.add_qto", f, product=el, name=qname)
        run("pset.edit_qto", f, qto=qto, properties={
            "Length": float(row.get("Length (mm)", fr.length)),
            "CrossSectionArea": fr.width * fr.height / 1e6,
            "NetVolume": t.Shape.Volume / 1e9})
        by_name[t.Name] = el

    # pegs, wedges and the joints as connections
    fasteners_of, n_pegs, n_wedges, n_splines, n_conn = {}, 0, 0, 0, 0
    for j in doc.Objects:
        if not features.is_type(j, features.Joint):
            continue
        a = [t for t in ts if t.Member == j.TenonMember]
        b = [t for t in ts if t.Member == j.MortiseMember]
        if not a or not b or a[0].Name not in tnames or b[0].Name not in tnames:
            continue
        try:
            res = features.result_of(j)
        except ValueError:
            continue
        loose = []
        for k, s in enumerate(res.loose):
            pin = type(s).__name__ == "SquarePin"
            spline = type(s).__name__ == "Spline"
            peg = type(s).__name__ == "Cyl" or pin
            solid = shapes.baked(shapes.solid(s))
            m = np.eye(4)
            bb = solid.BoundBox
            m[0:3, 3] = (bb.Center.x, bb.Center.y, bb.Center.z)
            el = element("IfcMechanicalFastener", "%s %s %d" % (
                j.Label, "peg" if peg else "spline" if spline else "wedge", k + 1),
                "DOWEL" if peg else "SHEARCONNECTOR" if spline else "USERDEFINED",
                solid, m, userdefined=None if (peg or spline) else "wedge")
            run("material.assign_material", f, products=[el], material=material)
            if peg:
                n_pegs += 1
                fill_pset(el, "Mortise_Peg", {"Square": s.size, "Length": s.length}
                          if pin else {"Diameter": 2 * s.radius, "Length": s.length})
            elif spline:
                n_splines += 1
                fill_pset(el, "Mortise_Spline", {"Square": s.size, "Length": s.length})
            else:
                n_wedges += 1
            loose.append(el)
        fasteners_of[j.Name] = (a[0].Name, loose)
        rel = f.create_entity(
            "IfcRelConnectsWithRealizingElements" if loose else "IfcRelConnectsElements",
            GlobalId=ifcopenshell.guid.new(), Name=j.Label,
            Description=(getattr(j, "Summary", "") or "")[:250],
            RelatingElement=by_name[a[0].Name], RelatedElement=by_name[b[0].Name])
        if loose:
            rel.RealizingElements = loose
            rel.ConnectionType = j.JointType
        n_conn += 1

    # assemblies: one per document group holding timbers
    in_assembly, n_asm = set(), 0
    for g in doc.Objects:
        if not g.isDerivedFrom("App::DocumentObjectGroup"):
            continue
        members = [o.Name for o in g.Group if o.Name in by_name]
        if not members:
            continue
        asm = run("root.create_entity", f, ifc_class="IfcElementAssembly", name=g.Label,
                  predefined_type="RIGID_FRAME")
        asm.AssemblyPlace = "FACTORY"
        run("geometry.edit_object_placement", f, product=asm, matrix=np.eye(4), is_si=False)
        parts = [by_name[n] for n in members]
        for jn, (tname, loose) in fasteners_of.items():
            if tname in members:
                parts += loose
        run("aggregate.assign_object", f, products=parts, relating_object=asm)
        run("spatial.assign_container", f, products=[asm], relating_structure=storey)
        in_assembly.update(id(p) for p in parts)
        n_asm += 1
    rest = [e for e in list(by_name.values()) +
            [e for _t, ls in fasteners_of.values() for e in ls] if id(e) not in in_assembly]
    if rest:
        run("spatial.assign_container", f, products=rest, relating_structure=storey)
    f.write(path)
    out_counts.update({"IfcMechanicalFastener": n_pegs + n_wedges + n_splines,
                       "pegs": n_pegs, "splines": n_splines,
                       "wedges": n_wedges, "connections": n_conn, "assemblies": n_asm,
                       "guids": {n: e.GlobalId for n, e in by_name.items()}})
    return out_counts
