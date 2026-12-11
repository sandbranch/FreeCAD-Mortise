"""Housed end: one member's whole section let into the side of another,
the entering member drawn to its real end.

Elliott and Wallas, The Timber Framing Book (1977): purlins between the
principal rafters sit in pockets in the rafters' tops, "square-cut or
haunched half-laps" (pp97-98); the 12 x 16 ft shed's schedule draws them as
"4x4x2 MORTISE" pockets, the 4 x 4 purlin housed 2 in. into each rafter
with its top flush, and orders the purlins and ridge pole 7 ft 7 in. long,
which is the clear span between the rafters plus 2 in. at each end (p154).
The ridge pole likewise sits in pockets at the peak (pp102-106).

Geometry (architecture A3, from Member parameters only): the housing is
exactly the entering member's body clipped to the receiving member's four
long faces (a convex solid), so its depth is wherever the member is drawn
to end: draw it into the receiver by the housing depth. Nothing is
trimmed, so a member whose end straddles two receivers (a ridge pole whose
pocket runs across the peak joint of a rafter pair) takes one housed end
joint with each, every receiver losing the part inside it. The cutting
tool grows past every face of the entering member that is flush with or
outside a parallel face of the receiver (a purlin top flush with the
rafter top), so no skin is left there.
"""

from .. import core
from .base import JointResult, JointType
from .birdsmouth import TOOL, _clip, _long_faces


def _grown_body(a, b):
    """Member a's body with each long face pushed out by TOOL where it is
    flush with or outside a parallel long face of the receiver b (a purlin
    top flush with the rafter top), so no skin is left there; its far end
    left where it is. Other faces are not grown: where a face of a crosses
    b's section the pocket's wall there is a's own face, and the receiver
    may carry material past it that its body does not show (the cheeks of
    a fork at a rafter peak)."""
    cb = b.start + b.x * (b.length / 2)
    bfaces = [(ax * s, cb.dot(ax) * s + half)
              for ax, half in ((b.y, b.width / 2), (b.z, b.height / 2))
              for s in (1.0, -1.0)]
    c = a.start + a.x * (a.length / 2)
    grow = {}
    for ax, half in ((a.y, a.width / 2), (a.z, a.height / 2)):
        for s in (1.0, -1.0):
            n = ax * s
            face = c.dot(ax) * s + half
            grow[(id(ax), s)] = TOOL if any(
                n.dot(nb) > 1 - 1e-9 and face >= off - core.TOL
                for nb, off in bfaces) else 0.0
    gy0, gy1 = grow[(id(a.y), -1.0)], grow[(id(a.y), 1.0)]
    gz0, gz1 = grow[(id(a.z), -1.0)], grow[(id(a.z), 1.0)]
    corners = ((-a.width / 2 - gy0, -a.height / 2 - gz0),
               (a.width / 2 + gy1, -a.height / 2 - gz0),
               (a.width / 2 + gy1, a.height / 2 + gz1),
               (-a.width / 2 - gy0, a.height / 2 + gz1))
    return core.clipped_prism(a.start, a.x, a.y, a.z, corners,
                              core.Plane(a.start, a.x), core.Plane(a.end, a.x))


class EndHousing(JointType):
    NAME = "EndHousing"
    LABEL = "Housed end (purlin or ridge pocket)"
    KINDS = (core.END_SIDE, core.CORNER, core.CROSSING)
    ROLES = ("entering member", "receiving member")
    USES = ("Tradition", "SeatInLap")
    TOOLTIP = "A member's whole end let into a pocket in another's side (purlins and a " \
              "ridge pole housed into principal rafters); draw it into the receiver " \
              "by the housing depth"

    def layout(self, a, b, p, conn):
        if abs(a.x.dot(b.x)) > 1 - 1e-9:
            raise ValueError("the members are parallel")
        # the entering end: the one nearer the receiver's axis
        def dist(q):
            r = q - b.start
            return (r - b.x * r.dot(b.x)).length
        at_end = dist(a.end) <= dist(a.start)
        tip = a.end if at_end else a.start
        tdir = a.x if at_end else -a.x
        region = _clip(core.member_body(a), _long_faces(b))
        if region is None or region.volume() < core.TOL:
            raise ValueError("the member does not reach into the receiving one: draw "
                             "its end into it by the housing depth")
        depths = [(tip - v).dot(tdir) for v in region.vertices]
        depth = max(depths)
        if depth >= a.length - core.TOL:
            raise ValueError("the member lies inside the receiving one")
        # how deep the pocket goes into the receiver's section, across it
        size = None
        for ax, half in ((b.y, b.width / 2), (b.z, b.height / 2)):
            if abs(ax.dot(tdir)) > 1 - 1e-6:
                size = 2 * half
        if size is not None and depth >= size - core.TOL:
            raise ValueError("the pocket runs right through the receiving member "
                             "(%.1f of %.1f mm): that is a through mortise"
                             % (depth, size))
        tool = _clip(_grown_body(a, b), _long_faces(b, TOOL))
        # SeatInLap: the pocket lies in the receiver's joint with a third
        # member (a ridge pole in a rafter pair's peak), whose pocket in the
        # partner is cut by the joint with that partner: not reported
        shares = ("lap", "fork cheek seat", "fork slot") if p.get("SeatInLap") else ()
        cut_b = core.MemberCut(subs=[tool], regions=[region], intrusions=[region],
                               add_noun="housed end", cut_noun="pocket", shares=shares)
        cut_a = core.MemberCut(add_noun="housed end", cut_noun="housed end")
        summary = "Housed end, %.1f deep into the receiving member" % depth
        return JointResult(self.NAME, conn.kind if conn else "", (cut_a, cut_b),
                           display=[region], summary=summary,
                           results={"HousingDepth": depth},
                           expected={"pocket": region.volume(), "depth": depth})
