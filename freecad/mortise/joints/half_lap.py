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

Pegs (piece 18, the half laps of a cruck truss's tie beam and collar):
F. W. B. Charles (Alcock, Cruck Construction 1981, p25) describes up to
four pegs per lap, driven in from the top, not on one horizontal line but
scattered so the beam does not split along the grain. Here the pegs run
square to the lap face through both members, spread along the diagonal of
the crossing zone (so no two share a line along either member: chosen),
their diameter from the tradition (``lap_peg_diameter``). The skew Charles
describes is not modelled; holes line up (no drawbore).
"""

from .. import core, traditions
from .base import JointResult, JointType, auto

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
    USES = ("Tradition", "LapDepth", "LapFlip", "LapDovetail", "Pegs", "PegDiameter")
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

        a_subs, a_regs = [a_tool], [a_reg]
        wedge = 0.0
        fl = float(p.get("LapDovetail") or 0.0)
        if abs(fl) > core.TOL:
            # half dovetail (Elliott and Wallas p22: collar ties to rafters):
            # the first member's tongue narrowed by |fl| at the shoulder on
            # one edge, full width at its end; the second member keeps that
            # sliver, so the tongue cannot be drawn out along its axis
            if kind != core.END_SIDE:
                raise ValueError("a half dovetail lap needs the first member's end on "
                                 "the second member's side (a tee lap)")
            tsg = 1.0 if fl > 0 else -1.0
            fl = abs(fl)
            if fl >= ta - core.TOL:
                raise ValueError("the half dovetail narrows the tongue by %.1f mm, "
                                 "more than half its width (%.1f)" % (fl, ta))
            s_end, s_neck = a_far, -a_far
            p1 = f.pt(s_neck, tsg * (ta - fl), 0.0)
            p2 = f.pt(s_end, tsg * ta, 0.0)
            pl = core.Plane(p1, (p2 - p1).cross(n).normalized())
            out_pt = f.pt(s_neck, tsg * ta, 0.0)
            in_pt = f.pt(0.0, 0.0, 0.0)
            s_lo, s_hi = min(s_neck, s_end), max(s_neck, s_end)
            t_in, t_out = tsg * (ta - fl), tsg * ta
            w_reg = core.clip_convex(f.box(s_lo, s_hi, min(t_in, t_out), max(t_in, t_out),
                                           *b_rng), pl, out_pt)
            t_tool = tsg * (ta + db)
            # the shoulder at the neck is exact; the end side is trimmed anyway
            t_lo, t_hi = (s_lo, s_hi + da) if s_end > s_neck else (s_lo - da, s_hi)
            w_tool = core.clip_convex(
                f.box(t_lo, t_hi, min(t_in, t_tool), max(t_in, t_tool),
                      *c_tool(b_rng, a_lo, a_hi)), pl, out_pt)
            b_reg = core.clip_convex(b_reg, pl, in_pt)
            b_tool = core.clip_convex(b_tool, pl, in_pt)
            a_subs.append(w_tool)
            a_regs.append(w_reg)
            wedge = 0.5 * (2 * sb) * fl * a.x.cross(b.x).length * (b_rng[1] - b_rng[0])
        cut_a = core.MemberCut(subs=a_subs, regions=a_regs, intrusions=list(a_regs),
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
                out = [q for r in cut.regions for q in r.vertices if not m.contains(q)]
                if out:
                    raise ValueError("the lap breaks out of the %s member (its end "
                                     "is too close to the crossing)" % label)
            body = core.member_body(m, *((None, cut.end_plane) if cut.end
                                         else (cut.end_plane, None)))
            if body.volume() < core.TOL:
                raise ValueError("nothing left of the %s member" % label)
        pegs, warns, holes = self._pegs(a, b, p, f, n, sb, ta, a_perp, b_perp, wa, wb,
                                        (a_lo, a_hi), (b_lo, b_hi), a_rng, b_rng,
                                        cut_a, cut_b)
        area = a.x.cross(b.x).length * (2 * sb) * (2 * ta)
        variant = self.VARIANTS[kind]
        summary = ("%s, lap face %.1f mm from the bottom of the shared depth, "
                   "first member cut %.1f, second %.1f, %.1f deg between axes"
                   % (variant.capitalize(), plane - lo, a_rng[1] - a_rng[0],
                      b_rng[1] - b_rng[0],
                      core.math.degrees(core.math.acos(min(1.0, abs(a.x.dot(b.x)))))))
        if pegs:
            summary += ", %d peg%s of %.1f mm" % (len(pegs), "s" if len(pegs) > 1 else "",
                                                  2 * pegs[0].radius)
        if wedge:
            summary += ", half dovetail %.1f mm" % fl
        return JointResult(self.NAME, kind, (cut_a, cut_b), display=a_regs + [b_reg],
                           loose=pegs, summary=summary, warnings=warns,
                           results={"Variant": variant},
                           expected={"removed_a": area * (a_rng[1] - a_rng[0]) + wedge,
                                     "removed_b": area * (b_rng[1] - b_rng[0]) - wedge,
                                     "zone_area": area, "plane": plane,
                                     "shared": hi - lo, "holes": holes},
                           detail={"frame": f, "plane": plane, "lo": lo, "hi": hi})

    def _pegs(self, a, b, p, f, n, sb, ta, a_perp, b_perp, wa, wb, a_c, b_c, a_rng, b_rng,
              cut_a, cut_b):
        """Pegs square to the lap face through both members, on the
        diagonal of the crossing zone. Adds the hole tools and regions to
        the cuts; returns (pegs, warnings, [(centre, member a hole, member
        b hole)])."""
        count = int(p.get("Pegs") or 0)
        if count <= 0:
            return [], [], []
        trad = traditions.get(p.get("Tradition") or traditions.DEFAULT)
        d = auto(p.get("PegDiameter"),
                 trad.get("lap_peg_diameter", width=min(wa, wb)))
        r = d / 2
        edge = trad.get("peg_edge_min", diameter=d)
        lo = min(a_c[0], b_c[0])
        hi = max(a_c[1], b_c[1])
        pegs, warns, holes = [], [], []
        spots = [(-1.0 + 2.0 * (k + 1) / (count + 1)) for k in range(count)]
        # the longer of the zone's two diagonals (an oblique crossing makes
        # a parallelogram; the short one would crowd the pegs)
        long_d = (f.pt(sb * 0.5, ta * 0.5, 0.0) - f.pt(-sb * 0.5, -ta * 0.5, 0.0)).length
        other = (f.pt(sb * 0.5, -ta * 0.5, 0.0) - f.pt(-sb * 0.5, ta * 0.5, 0.0)).length
        if other > long_d + core.TOL:
            ta = -ta
        centres = [f.pt(sb * u * 0.5, ta * u * 0.5, 0.0) for u in spots]
        # the zone diagonal, inset to half the zone so a peg keeps its
        # timber at the zone's edges; spread evenly along it
        for c in centres:
            c = c - n * c.dot(n)
            for m, cut, (m_lo, m_hi), rng, perp, w, name in (
                    (a, cut_a, a_c, a_rng, a_perp, wa, "first"),
                    (b, cut_b, b_c, b_rng, b_perp, wb, "second")):
                off = abs((c - m.start).dot(perp))
                if edge is not None and w / 2 - off - r < edge - core.TOL:
                    warns.append("a lap peg has %.1f mm of timber to the %s member's "
                                 "edge, less than %.1f" % (w / 2 - off - r, name, edge))
            ah = self._hole(c, n, r, a_c, a_rng)
            bh = self._hole(c, n, r, b_c, b_rng)
            for cut, h in ((cut_a, ah), (cut_b, bh)):
                if h is not None:
                    cut.subs.append(h[0])
                    cut.regions.extend(h[1])
            pegs.append(core.Cyl(c + n * lo, c + n * hi, r))
            holes.append((c, ah[1] if ah else None, bh[1] if bh else None))
        if len(centres) > 1:
            gap = min((centres[i] - centres[i + 1]).length for i in range(len(centres) - 1))
            sp = trad.get("peg_spacing_min", diameter=d)
            if sp is not None and gap < sp - core.TOL:
                warns.append("lap pegs %.1f mm apart (centres), less than %.1f"
                             % (gap, sp))
        return pegs, warns, holes

    @staticmethod
    def _hole(c, n, r, m_c, removed):
        """(tool, [regions]) of a peg hole through a member across the lap:
        the tool runs right through it (1 mm past both faces); the regions
        are what is left of the member along the peg: the part beyond the
        lap and, when the member is deeper than the lap (a dado), the
        bridge on the other side too."""
        m_lo, m_hi = m_c
        keep = [(lo, hi) for lo, hi in ((m_lo, removed[0]), (removed[1], m_hi))
                if hi - lo > core.TOL]
        if not keep:
            return None
        return (core.Cyl(c + n * (m_lo - TOOL), c + n * (m_hi + TOOL), r),
                [core.Cyl(c + n * lo, c + n * hi, r) for lo, hi in keep])
