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


def cyl_solid(c):
    """Part.Solid from a core.Cyl."""
    d = vec(c.p1) - vec(c.p0)
    return Part.makeCylinder(c.radius, d.Length, vec(c.p0), d)


def solid(s):
    """OCCT solid of any core solid."""
    if isinstance(s, core.Cyl):
        return cyl_solid(s)
    if isinstance(s, core.Hexa):
        return hexa_solid(s)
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


def member_shape(plan):
    """Final machined solid of one member from a core.MemberPlan."""
    shape = hexa_solid(plan.body)
    if plan.tenons:
        shape = shape.fuse([solid(h) for h in plan.tenons])
    if plan.cuts:
        shape = shape.cut([solid(h) for h in plan.cuts])
    if plan.tenons or plan.cuts:
        shape = shape.removeSplitter()
    if len(shape.Solids) == 1:
        shape = shape.Solids[0]
    return baked(shape)
