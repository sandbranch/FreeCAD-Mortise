"""Birdsmouth: a rafter notched over a wall plate.

TRADA, Green oak in construction: the common rafters of the Abingdon
boathouse sit on the aisle wall top plate with a nailed birdsmouth (p116);
the book gives no proportions. What a birdsmouth is: a notch in the
rafter's underside, a seat cut lying on the plate's top and a plumb cut
against the plate's outer face (Wikipedia "Birdsmouth joint"). How deep:
"no more than one third of the depth of the rafter should be removed"
(Wikipedia, citing it as the general rule; AS 1684 per the RMIT build
right notes: birdsmouthed "to a depth not exceeding one third of the
rafter depth"); the US IRC allows a quarter (R802.7.1, as quoted by JLC;
the code text itself was not checked). A deeper notch is warned, not
refused.

Geometry (architecture A3, from Member parameters only): the notch is
exactly the part of the plate's section prism that the rafter's body
occupies, a convex solid (the plate's section prism over the rafter's
footprint clipped by the rafter's four long faces; the prism, not the
plate's own body, so a rafter landing where two scarfed plate pieces meet
is notched over both), so the seat and the plumb cut come out of where the rafter is
drawn: put the rafter's underside below the plate's outer top edge by the
plumb height. The plate is not cut (a nailed or pegged birdsmouth; a
trenched plate is not modelled).
"""

from .. import core
from .base import JointResult, JointType

TOOL = 1.0


def _long_faces(t, grow=0.0):
    """The rafter's four long faces as (plane, keep point), moved out by
    ``grow``."""
    c = t.start + t.x * (t.length / 2)
    out = []
    for ax, half in ((t.y, t.width / 2), (t.z, t.height / 2)):
        for s in (1.0, -1.0):
            out.append((core.Plane(c + ax * (s * (half + grow)), ax * s), c))
    return out


def _clip(solid, faces):
    for pl, keep in faces:
        if solid is None:
            return None
        solid = core.clip_convex(solid, pl, keep)
    return solid


class Birdsmouth(JointType):
    NAME = "Birdsmouth"
    LABEL = "Birdsmouth"
    KINDS = (core.CROSSING, core.END_SIDE, core.SIDE_END)
    ROLES = ("rafter", "plate")
    USES = ()
    TOOLTIP = "Rafter notched over a wall plate: seat on the plate top, plumb cut " \
              "against its outer face"

    def layout(self, a, b, p, conn):
        if conn.kind not in self.KINDS:
            raise ValueError("a birdsmouth needs the rafter to cross over the plate "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        if abs(a.x.dot(b.x)) > 1 - 1e-9:
            raise ValueError("rafter and plate are parallel")
        # the plate's section prism over the rafter's footprint (not the
        # plate's own ends: a rafter may land where two scarfed pieces meet)
        reach = [(v - b.start).dot(b.x) for v in core.member_body(a).vertices]
        plate = core.clipped_prism(b.start, b.x, b.y, b.z,
                                   core.rect_corners(0.0, 0.0, b.width, b.height),
                                   core.Plane(b.start + b.x * (min(reach) - 10.0), b.x),
                                   core.Plane(b.start + b.x * (max(reach) + 10.0), b.x))
        region = _clip(plate, _long_faces(a))
        if region is None or region.volume() < core.TOL:
            raise ValueError("the rafter does not reach down into the plate: draw its "
                             "underside below the plate's top edge")
        tool = _clip(plate, _long_faces(a, TOOL))
        # how much of the rafter's depth the notch takes, square to the axis
        # in the rafter's z (its depth across the roof plane)
        lo = a.start.dot(a.z) - a.height / 2
        cut = max(v.dot(a.z) for v in region.vertices) - lo
        # the seat lies on the plate top: the notch must not run down through
        # the plate (the rafter would then sit on nothing); heights in global Z
        bottom = min(v.z for v in plate.vertices)
        if min(v.z for v in region.vertices) <= bottom + core.TOL:
            raise ValueError("the rafter cuts right through the plate: raise it so its "
                             "underside meets the plate's outer face above the bottom")
        warns = []
        if cut > a.height / 3 + core.TOL:
            warns.append("birdsmouth takes %.1f of the %.1f mm rafter depth, more than "
                         "a third" % (cut, a.height))
        cut_a = core.MemberCut(subs=[tool], regions=[region], intrusions=[region],
                               add_noun="birdsmouth", cut_noun="birdsmouth",
                               warnings=list(warns))
        cut_b = core.MemberCut(add_noun="seat", cut_noun="seat")
        summary = "Birdsmouth %.1f deep (square to the rafter) over the plate" % cut
        return JointResult(self.NAME, conn.kind, (cut_a, cut_b), summary=summary,
                           results={"BirdsmouthCut": cut}, warnings=warns,
                           expected={"notch": region.volume()})
