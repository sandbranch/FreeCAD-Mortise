"""OCCT solids from the pure core descriptions. Imports FreeCAD/Part.

Every solid is built directly from the eight corner points of a core.Hexa,
so no half-space booleans are needed; the only booleans are the final fuse
of tenons onto a member body and the cut of mortises out of it.
"""

import FreeCAD as App
import Part

from . import core


def vec(v):
    return App.Vector(v[0], v[1], v[2])


def baked(shape):
    """Copy with its Placement built into the geometry.

    A FeaturePython that assigns obj.Shape inside execute() gets the shape's
    Placement replaced by obj.Placement (verified on FreeCAD 1.1.4, see
    spikes/probe_placement.py). Boolean results carry an identity Placement
    and hide this; a boolean that changes nothing can hand back a located
    input, which then jumps to the origin. Bake every shape assigned in
    execute()."""
    s = shape.copy()
    m = s.Placement.toMatrix()
    s.Placement = App.Placement()
    s.transformShape(m, True)
    return s


def hexa_solid(h):
    """Part.Solid from a core.Hexa (convex, planar faces)."""
    pts = [vec(p) for p in h.vertices]
    faces = []
    for f in h.faces:
        ring = [pts[i] for i in f]
        faces.append(Part.Face(Part.makePolygon(ring + [ring[0]])))
    solid = Part.Solid(Part.Shell(faces))
    if solid.Volume < 0:
        solid.reverse()
    return solid


def poly_solid(pl):
    """Part.Solid from a core.Poly (convex, planar faces)."""
    pts = [vec(p) for p in pl.vertices]
    faces = []
    for f in pl.faces:
        ring = [pts[i] for i in f]
        faces.append(Part.Face(Part.makePolygon(ring + [ring[0]])))
    shell = Part.Shell(faces)
    solid = Part.Solid(shell)
    if not solid.isValid():
        sewn = shell.copy()
        sewn.sewShape()
        solid = Part.Solid(sewn)
    if solid.Volume < 0:
        solid.reverse()
    return solid


def cyl_solid(c):
    """Part.Solid from a core.Cyl."""
    d = vec(c.p1) - vec(c.p0)
    return Part.makeCylinder(c.radius, d.Length, vec(c.p0), d)


def tapered_bend_solid(tb):
    """Part.Solid of a core.TaperedBend: its profile (lines and exact
    circular arcs) extruded across the blade's width."""
    off = tb.o * (-tb.width / 2)
    edges = []
    for piece in tb.loop:
        a, b = vec(piece[1] + off), vec(piece[2] + off)
        if piece[0] == "line":
            edges.append(Part.LineSegment(a, b).toShape())
        else:
            c, r = piece[3] + off, piece[4]
            m = c + ((piece[1] + piece[2]) * 0.5 + off - c).normalized() * r
            edges.append(Part.Arc(a, vec(m), b).toShape())
    face = Part.Face(Part.Wire(edges))
    solid = face.extrude(vec(tb.o * tb.width))
    if solid.Volume < 0:
        solid.reverse()
    return solid


def curved_solid(cb):
    """Part.Solid of a core.CurvedBody: leg prism + rectangle swept about
    the bend axis + leg prism, fused (the sweep is an exact surface of
    revolution, so the arc is not faceted)."""
    leg0, mid, leg1 = cb.parts()
    import math
    if isinstance(mid, core.TaperedBend):
        arc = tapered_bend_solid(mid)
    else:
        section, centre, axis, angle = mid
        pts = [vec(p) for p in section]
        face = Part.Face(Part.makePolygon(pts + [pts[0]]))
        arc = face.revolve(vec(centre), vec(axis), math.degrees(angle))
        if arc.ShapeType != "Solid":
            arc = Part.Solid(arc) if arc.ShapeType == "Shell" else arc.Solids[0]
    parts = [arc]
    for leg in (leg0, leg1):
        parts.append(hexa_solid(leg))
    shape = parts[0].fuse(parts[1:]).removeSplitter()
    if len(shape.Solids) == 1:
        shape = shape.Solids[0]
    return shape


def solid(s):
    """OCCT solid of any core solid."""
    if isinstance(s, core.CurvedBody):
        return curved_solid(s)
    if isinstance(s, core.Cyl):
        return cyl_solid(s)
    if isinstance(s, core.Hexa):
        return hexa_solid(s)
    if isinstance(s, core.Poly):
        return poly_solid(s)
    raise TypeError("no OCCT builder for %r" % type(s).__name__)


def compound_of(solids):
    """One solid as itself, several as a compound, baked."""
    built = [solid(s) for s in solids]
    if len(built) == 1:
        return baked(built[0])
    return baked(Part.makeCompound(built))


def member_box(frame):
    """The member's nominal box (no joints), for checks and display."""
    return hexa_solid(core.member_body(frame))


def member_solid(frame, start_plane=None, end_plane=None):
    """Body plus jowl (or its curve), unmachined, between two planes
    (default: the nominal ends)."""
    cv = frame.curve
    if core.is_bent(frame):
        return curved_solid(core.CurvedBody(frame, start_plane, end_plane))
    shape = hexa_solid(core.member_body(frame, start_plane, end_plane))
    if cv is not None and cv.kind == core.ARCHED_SOFFIT:
        shape = shape.cut(cyl_solid(core.soffit_of(frame).tool)).removeSplitter()
        if len(shape.Solids) == 1:
            shape = shape.Solids[0]
        return shape
    jw = core.jowl_solid(frame, start_plane, end_plane)
    if jw is not None:
        shape = shape.fuse(poly_solid(jw)).removeSplitter()
        if len(shape.Solids) == 1:
            shape = shape.Solids[0]
    return shape


def member_shape(plan):
    """Final machined solid of one member from a core.MemberPlan: body and
    jowl, minus the pre-cuts, plus tenons and laps, minus every other cut."""
    shape = solid(plan.body)
    extras = getattr(plan, "extras", [])
    pre = getattr(plan, "pre_cuts", [])
    if extras:
        shape = shape.fuse([solid(h) for h in extras])
    if pre:
        shape = shape.cut([solid(h) for h in pre])
    if extras or pre:
        shape = shape.removeSplitter()
    if plan.tenons:
        shape = shape.fuse([solid(h) for h in plan.tenons])
    if plan.cuts:
        shape = shape.cut([solid(h) for h in plan.cuts])
    if plan.tenons or plan.cuts:
        shape = shape.removeSplitter()
    if len(shape.Solids) == 1:
        shape = shape.Solids[0]
    return baked(shape)
