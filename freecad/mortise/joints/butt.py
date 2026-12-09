"""Butt: two member ends meeting at an angle, both cut on the plane that
bisects the angle between them, no interlocking part.

Cruck apex types A and B (Alcock, Cruck Construction 1981, pp95-97 and
Fig 49): the blades "hardly meet and are not jointed at the apex, being
held together by the collar" (A) or "meet on a vertical line, with a
collar below the apex" (B). The joint itself is only the cut; what holds
the blades is the apex tie (collar) lapped across both just below
(crucks.py), and the ridge housed in their tips. For two blades of a
symmetric truss the bisecting plane is the vertical centre plane.

Geometry (A3, parameters only): the plane passes through the point where
the two axes come closest and is equally inclined to both: its normal is
the difference of the two directions pointing into the joint. Each member
is trimmed there (it may be drawn longer or shorter: the joint, not the
end point, decides where it stops).
"""

from .. import core
from .base import JointResult, JointType


class Butt(JointType):
    NAME = "Butt"
    LABEL = "Butt (cut on the bisecting plane)"
    KINDS = (core.CORNER, core.CROSSING)
    ROLES = ("first member", "second member")
    USES = ()
    TOOLTIP = "Two ends cut to meet on the plane between them, e.g. cruck blades " \
              "butting at the apex, held by a collar"

    def layout(self, a, b, p, conn):
        if conn.kind not in self.KINDS:
            raise ValueError("a butt joint needs two member ends meeting at an angle "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        a_end, b_end = conn.a_end, conn.b_end
        if conn.kind == core.CROSSING:
            # members drawn past each other (e.g. both blades to beyond the
            # centre plane): each is cut at its nearer end, which must lie
            # within the partner's section size of the crossing
            a_end, b_end = conn.ta > a.length / 2, conn.tb > b.length / 2
            for m, t, at, o, label in ((a, conn.ta, a_end, b, "first"),
                                       (b, conn.tb, b_end, a, "second")):
                reach = (m.length - t) if at else t
                if reach > 2 * max(o.width, o.height) + core.TOL:
                    raise ValueError("the %s member runs %.0f mm past the crossing; a "
                                     "butt joint cuts member ends, not a crossing"
                                     % (label, reach))
        da = a.x if a_end else -a.x       # each pointing into the joint
        db = b.x if b_end else -b.x
        nrm = da - db
        if nrm.length < 1e-9:
            raise ValueError("the members are collinear")
        nrm = nrm.normalized()
        pa = a.start + a.x * conn.ta
        pb = b.start + b.x * conn.tb
        o = (pa + pb) * 0.5
        if conn.gap > core.TOL:
            raise ValueError("the axes pass %.1f mm apart; a butt joint needs them to "
                             "meet" % conn.gap)
        # a keeps the side its body lies on (against da), b the other
        cut_a = core.MemberCut(end=a_end, end_plane=core.Plane(o, nrm),
                               add_noun="butt", cut_noun="butt")
        cut_b = core.MemberCut(end=b_end, end_plane=core.Plane(o, -nrm),
                               add_noun="butt", cut_noun="butt")
        for m, cut, label in ((a, cut_a, "first"), (b, cut_b, "second")):
            # a trimmed body must keep some timber
            try:
                body = core.member_body(m, *((None, cut.end_plane) if cut.end
                                             else (cut.end_plane, None)))
            except ValueError:
                raise ValueError("the butt plane leaves nothing of the %s member"
                                 % label) from None
            if body.volume() < core.TOL:
                raise ValueError("nothing left of the %s member" % label)
        ang = core.math.degrees(core.math.acos(max(-1.0, min(1.0, da.dot(db)))))
        return JointResult(self.NAME, conn.kind, (cut_a, cut_b),
                           summary="Butted on the bisecting plane, %.1f deg between the "
                                   "members" % (180.0 - ang),
                           results={"Variant": "butt"},
                           expected={"plane": (o, nrm)})
