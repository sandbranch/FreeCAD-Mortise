"""Half lap: cross lap (crossing), end lap (corner), tee lap (end to side).

Tile: the lap lives in the affine frame (origin O, e1 = a.x, e2 = b.x,
e3 = n) where n = a.x x b.x is the lap face normal and O is where the
axes cross, projected to n-coordinate 0 (so c is the global n-coordinate).
In that frame the crossing zone, the intersection of the two members'
strips, is the rectangle |s| <= sb, |t| <= ta: one box, sheared onto any
crossing angle. Member a gives up the zone between the bottom of the
shared depth and the lap plane, member b the zone between the lap plane
and the top (LapFlip swaps), so the shared depth is filled exactly once.

At an end the member is trimmed at the partner's far side (the joint, not
the nominal end point, decides where the member stops, as for a tenon).
The lap face must be parallel to a face of each member: lap normal along
the member's y or z.
"""

from .. import core
from .base import JointResult, JointType

TOOL = 1.0  # mm, cutting tools reach this far past the member's own faces


def _depth_axis(m, n, label):
    for ax, size, name in ((m.z, m.height, "height"), (m.y, m.width, "width")):
        if abs(abs(ax.dot(n)) - 1.0) < 1e-6:
            return ax, size, name
    raise ValueError("%s is rolled against the lap: a lap needs one face of each "
                     "member square to the plane of both axes" % label)


class HalfLap(JointType):
    NAME = "HalfLap"
    LABEL = "Half lap"
    KINDS = (core.CROSSING, core.CORNER, core.END_SIDE, core.SIDE_END)
    ROLES = ("first", "second")
    USES = ("Tradition", "LapDepth", "LapFlip")
    VARIANTS = {core.CROSSING: "cross lap", core.CORNER: "end lap",
                core.END_SIDE: "tee lap", core.SIDE_END: "tee lap"}

    def layout(self, a, b, p, conn):
        if conn.kind not in self.KINDS:
            raise ValueError("a half lap needs two members that cross or meet at "
                             "an angle (these are %s)" % core.KIND_LABELS[conn.kind])
        n = a.x.cross(b.x).normalized()
        a_ax, a_depth, a_dname = _depth_axis(a, n, "the first member")
        _b_ax, b_depth, _ = _depth_axis(b, n, "the second member")
        if n.dot(a_ax) < 0:
            n = -n
        pa = a.start + a.x * conn.ta
        o = pa - n * pa.dot(n)
        ca, cb = a.start.dot(n), b.start.dot(n)  # axes are square to n
        lo = max(ca - a_depth / 2, cb - b_depth / 2)
        hi = min(ca + a_depth / 2, cb + b_depth / 2)
        if hi - lo < core.TOL:
            raise ValueError("the members do not overlap across the lap "
                             "(they pass %.1f mm apart)" % (lo - hi))
        flip = bool(p["LapFlip"])
        depth = p["LapDepth"]
        if depth:
            if depth >= hi - lo - core.TOL:
                raise ValueError("lap depth %.1f leaves nothing of the second member "
                                 "(the members share %.1f mm)" % (depth, hi - lo))
            plane = hi - depth if flip else lo + depth
        else:
            plane = (lo + hi) / 2
        # strips: a_perp, b_perp in the lap plane, square to each axis
        a_perp, b_perp = n.cross(a.x), n.cross(b.x)
        wa = a.width if a_dname == "height" else a.height
        wb = b.height if abs(abs(b.z.dot(n)) - 1.0) >= 1e-6 else b.width
        ka, kb = abs(b.x.dot(a_perp)), abs(a.x.dot(b_perp))
        ta, sb = wa / 2 / ka, wb / 2 / kb   # half extents along e2, e1
        f = core.Frame(o, a.x, b.x, n)
        # which end trims where: a's end at b's far side, b's at a's
        kind = conn.kind
        a_trim = kind in (core.CORNER, core.END_SIDE)
        b_trim = kind in (core.CORNER, core.SIDE_END)
        # far side of b seen from a's body: a's body lies towards -a.x if the
        # end is a's End, so b's far side is at s = +sb (else -sb)
        a_far = sb if conn.a_end else -sb
        b_far = ta if conn.b_end else -ta
        da, db = TOOL / ka, TOOL / kb     # 1 mm square to a face, in s / t
        # a: cut from below (lo..plane) unless flipped; b the other part
        a_rng = (plane, hi) if flip else (lo, plane)
        b_rng = (lo, plane) if flip else (plane, hi)

        def c_tool(rng, depth_lo, depth_hi):
            # overshoot only where the range ends on the member's own face
            c0 = rng[0] - TOOL if abs(rng[0] - depth_lo) < core.TOL else rng[0]
            c1 = rng[1] + TOOL if abs(rng[1] - depth_hi) < core.TOL else rng[1]
            return c0, c1

        a_lo, a_hi = ca - a_depth / 2, ca + a_depth / 2
        b_lo, b_hi = cb - b_depth / 2, cb + b_depth / 2
        # tools: widen the member's own strip edges; partner strip edges are
        # shoulders (exact) except where this member is trimmed there
        s0, s1 = -sb, sb
        if a_trim:
            s0, s1 = (s0, s1 + da) if a_far > 0 else (s0 - da, s1)
        a_tool = f.box(s0, s1, -ta - db, ta + db, *c_tool(a_rng, a_lo, a_hi))
        t0, t1 = -ta, ta
        if b_trim:
            t0, t1 = (t0, t1 + db) if b_far > 0 else (t0 - db, t1)
        b_tool = f.box(-sb - da, sb + da, t0, t1, *c_tool(b_rng, b_lo, b_hi))
        a_reg = f.box(-sb, sb, -ta, ta, *a_rng)
        b_reg = f.box(-sb, sb, -ta, ta, *b_rng)

        # trims: plane through the partner's far side, square to its strip
        def far_plane(sign_vec, value, along):
            pt = o + along * value
            return core.Plane(pt, sign_vec)

        cut_a = core.MemberCut(subs=[a_tool], regions=[a_reg], intrusions=[a_reg],
                               add_noun="lap", cut_noun="lap")
        cut_b = core.MemberCut(subs=[b_tool], regions=[b_reg], intrusions=[b_reg],
                               add_noun="lap", cut_noun="lap")
        if a_trim:
            cut_a.end, cut_a.end_plane = conn.a_end, far_plane(b_perp, a_far, a.x)
        if b_trim:
            cut_b.end, cut_b.end_plane = conn.b_end, far_plane(a_perp, b_far, b.x)
        # a member that runs past the crossing must contain the whole zone
        for m, cut, trimmed, label in ((a, cut_a, a_trim, "first"),
                                       (b, cut_b, b_trim, "second")):
            if not trimmed:
                out = [q for q in cut.regions[0].vertices if not m.contains(q)]
                if out:
                    raise ValueError("the lap breaks out of the %s member (its end "
                                     "is too close to the crossing)" % label)
            body = core.member_body(m, *((None, cut.end_plane) if cut.end
                                         else (cut.end_plane, None)))
            if body.volume() < core.TOL:
                raise ValueError("nothing left of the %s member" % label)
        area = a.x.cross(b.x).length * (2 * sb) * (2 * ta)
        variant = self.VARIANTS[kind]
        summary = ("%s, lap face %.1f mm from the bottom of the shared depth, "
                   "first member cut %.1f, second %.1f, %.1f deg between axes"
                   % (variant.capitalize(), plane - lo, a_rng[1] - a_rng[0],
                      b_rng[1] - b_rng[0],
                      core.math.degrees(core.math.acos(min(1.0, abs(a.x.dot(b.x)))))))
        return JointResult(self.NAME, kind, (cut_a, cut_b), display=[a_reg, b_reg],
                           summary=summary,
                           results={"Variant": variant},
                           expected={"removed_a": area * (a_rng[1] - a_rng[0]),
                                     "removed_b": area * (b_rng[1] - b_rng[0]),
                                     "zone_area": area, "plane": plane,
                                     "shared": hi - lo},
                           detail={"frame": f, "plane": plane, "lo": lo, "hi": hi})
