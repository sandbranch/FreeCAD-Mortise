"""Trenched housing: one member let into a face of another it crosses,
the crossing member uncut.

TRADA, Green oak in construction: the main roof of the Weald and Downland
building is carried by trenched purlins with curved wind braces above the
principal rafters (p116), and the roof detail of Example 1 (p78) draws the
purlin sitting on the back of the principal rafter, its faces square to the
slope, with the common rafters over it. The book gives no trench depth;
"trenched" is read here as the principal's back housed for the purlin
(the purlin itself is not cut). The depth is wherever the purlin is drawn:
put it into the principal's back by the trench depth (the frame generator
does, ``PurlinTrench``).

Geometry (architecture A3, from Member parameters only): as the
birdsmouth, the housing is exactly the part of the crossing member's
section prism that lies inside the housed member's body (a convex solid),
so its depth and seat follow from where the members are drawn. The housing
must enter from one face and stop inside the member: a crossing member
that runs right through is refused (that is a mortise or a lap), and a
housing deeper than half the member is warned.
"""

from .. import core
from .base import JointResult, JointType
from .birdsmouth import TOOL, _clip, _long_faces


class Trench(JointType):
    NAME = "Trench"
    LABEL = "Trenched housing"
    KINDS = (core.CROSSING, core.END_SIDE, core.SIDE_END)
    ROLES = ("housed member", "crossing member")
    USES = ()
    TOOLTIP = "A crossing member (a purlin) let into the face of another (a principal " \
              "rafter's back), the crossing member uncut"

    def layout(self, a, b, p, conn):
        if conn.kind not in self.KINDS:
            raise ValueError("a trenched housing needs the members to cross "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        if abs(a.x.dot(b.x)) > 1 - 1e-9:
            raise ValueError("the members are parallel")
        reach = [(v - b.start).dot(b.x) for v in core.member_body(a).vertices]
        prism = core.clipped_prism(b.start, b.x, b.y, b.z,
                                   core.rect_corners(0.0, 0.0, b.width, b.height),
                                   core.Plane(b.start + b.x * (min(reach) - 10.0), b.x),
                                   core.Plane(b.start + b.x * (max(reach) + 10.0), b.x))
        region = _clip(prism, _long_faces(a))
        if region is None or region.volume() < core.TOL:
            raise ValueError("the crossing member does not reach into the housed one: "
                             "draw it into the face by the housing depth")
        # depth below each of the housed member's long faces; the housing
        # enters from the face it is shallowest under
        c = a.start + a.x * (a.length / 2)
        best = None
        for ax, half in ((a.y, a.width / 2), (a.z, a.height / 2)):
            for s in (1.0, -1.0):
                face = c.dot(ax) * s + half
                depths = [face - v.dot(ax) * s for v in region.vertices]
                if min(depths) < core.TOL:
                    d = max(depths)
                    if best is None or d < best[0]:
                        best = (d, 2 * half)
        if best is None:
            raise ValueError("the crossing member lies inside the housed one without "
                             "reaching a face")
        depth, size = best
        if depth >= size - core.TOL:
            raise ValueError("the crossing member runs right through the housed one "
                             "(%.1f of %.1f mm): that is a lap or a mortise, not a "
                             "housing" % (depth, size))
        warns = []
        if depth > size / 2 + core.TOL:
            warns.append("housing takes %.1f of the %.1f mm member, more than half"
                         % (depth, size))
        tool = _clip(prism, _long_faces(a, TOOL))
        cut_a = core.MemberCut(subs=[tool], regions=[region], intrusions=[region],
                               add_noun="housing", cut_noun="housing",
                               warnings=list(warns))
        cut_b = core.MemberCut(add_noun="seat", cut_noun="seat")
        summary = "Trenched housing %.1f deep" % depth
        return JointResult(self.NAME, conn.kind, (cut_a, cut_b), summary=summary,
                           results={"HousingDepth": depth}, warnings=warns,
                           expected={"housing": region.volume()})
