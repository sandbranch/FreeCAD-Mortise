"""Notched lap: a brace (or tie) lapped onto the face of a post, its end
shaped with a notch that hooks behind a shoulder in the post's housing.

TRADA, Green oak in construction, p49 Fig 5.24: the notch gives the lap a
small tensile strength, usually not calculated since the compression
braces carry the wind load; p52: a lap's peg is often a square peg driven
into a round hole rather than drawbored. Read off the figure (no
dimensions): the brace lies on the post's face and is let in; inside the
post the lap is bounded by the brace's two edges, an end cut parallel to
the post axis part way across the post, and a shoulder square to the post
axis that cuts the brace's upper edge off where it meets the post's edge.
Above that shoulder the brace stops at the post's edge, so the brace
cannot be pulled out along its length. One peg through the lap.

Tile: frame (O, e_u = post axis, e_w, n) with n square to the plane of
both axes (the post face), e_w across the post in that plane pointing to
the side the brace comes from, and u oriented so the brace rises in +u.
In (u, w) the post band is |w| <= hb, the lap polygon is

    brace strip  and  w >= hb - reach  and  u <= u_shoulder

(a convex polygon) swept over the depth the brace is sunk into the post
(n from the overlap of the two members, as for the cog). The brace is
trimmed at the end line w = hb - reach and loses the band above the
shoulder through its whole thickness.
"""

import math

from .. import core, traditions
from .base import JointResult, JointType, auto, through_peg
from .half_lap import _depth_axis

TOOL = 1.0


def _clip2(poly, a, b, c):
    """Keep the part of a convex 2D polygon where a u + b w <= c."""
    out = []
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        dp = a * p[0] + b * p[1] - c
        dq = a * q[0] + b * q[1] - c
        if dp <= core.TOL:
            out.append(p)
        if (dp < -core.TOL and dq > core.TOL) or (dp > core.TOL and dq < -core.TOL):
            t = dp / (dp - dq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    clean = []
    for p in out:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-9:
            clean.append(p)
    if len(clean) > 1 and math.hypot(clean[0][0] - clean[-1][0],
                                     clean[0][1] - clean[-1][1]) <= 1e-9:
        clean.pop()
    return clean


def _area2(poly):
    return abs(sum(p[0] * q[1] - q[0] * p[1]
                   for p, q in zip(poly, poly[1:] + poly[:1]))) / 2


def prism(f, poly, c0, c1):
    """core.Poly: a convex (u, w) polygon swept along the frame's third axis."""
    m = len(poly)
    verts = tuple(f.pt(u, w, c0) for u, w in poly) + tuple(f.pt(u, w, c1) for u, w in poly)
    faces = (tuple(range(m)), tuple(range(m, 2 * m))) + tuple(
        (i, (i + 1) % m, (i + 1) % m + m, i + m) for i in range(m))
    return core.Poly(verts, faces)


class NotchedLap(JointType):
    NAME = "NotchedLap"
    LABEL = "Notched lap (brace on a post face)"
    KINDS = (core.END_SIDE,)
    ROLES = ("brace", "post")
    USES = ("Tradition", "LapDepth", "NotchReach", "NotchDepth", "Pegs", "PegDiameter")

    def layout(self, a, b, p, conn):
        if conn.kind != core.END_SIDE:
            raise ValueError("a notched lap needs the brace's end on the post's side "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        trad = traditions.of(p)
        n = a.x.cross(b.x)
        if n.length < 1e-9:
            raise ValueError("brace and post are parallel")
        n = n.normalized()
        _, _, da = _depth_axis(a, n, "the brace")
        _, _, db = _depth_axis(b, n, "the post")
        ta_, wa = (a.height, a.width) if da == "height" else (a.width, a.height)
        tb_, wb = (b.height, b.width) if db == "height" else (b.width, b.height)
        ca, cb = a.start.dot(n), b.start.dot(n)
        if ca < cb:                       # n points from the post to the brace
            n, ca, cb = -n, -ca, -cb
        lo, hi = ca - ta_ / 2, cb + tb_ / 2
        if hi - lo < core.TOL:
            raise ValueError("the brace does not sit into the post face (it stands "
                             "%.1f mm off): move it in by the lap depth" % (lo - hi))
        if ca - ta_ / 2 <= cb - tb_ / 2 + core.TOL:
            raise ValueError("the brace passes through the post: a lap needs it on "
                             "one face")
        depth = float(p["LapDepth"]) or (hi - lo)
        if depth > hi - lo + core.TOL:
            raise ValueError("lap depth %.1f is more than the %.1f mm the brace is sunk "
                             "into the post" % (depth, hi - lo))
        floor = hi - depth                # post housing from floor to hi
        t1, t2 = core._closest_params(a.start, a.x, b.start, b.x)
        at_end = t1 > a.length / 2
        g3 = -(a.x if at_end else -a.x)   # along the brace, away from the post
        eu = b.x if g3.dot(b.x) >= 0 else -b.x
        ew = n.cross(eu)
        if g3.dot(ew) < 0:
            ew = -ew
        q = b.start + b.x * t2
        o = q - n * q.dot(n)
        f = core.Frame(o, eu, ew, n)
        hb = wb / 2
        pa = a.start + a.x * t1
        p0 = ((pa - o).dot(eu), (pa - o).dot(ew))
        gu, gw = g3.dot(eu), g3.dot(ew)
        if gw < 1e-6:
            raise ValueError("the brace runs along the post")
        mu, mw = -gw, gu                  # in-plane normal of the brace axis
        reach = auto(p["NotchReach"], trad.get("notch_reach", post_width=wb))
        if reach <= core.TOL or reach >= wb - core.TOL:
            raise ValueError("the lap must reach part way across the %.1f mm post "
                             "(%.1f given)" % (wb, reach))
        w_end = hb - reach

        def edge_u(off, w):
            s = (w - (p0[1] + mw * off)) / gw
            return p0[0] + mu * off + gu * s

        u_hi = max(edge_u(wa / 2, hb), edge_u(-wa / 2, hb))
        u_lo = min(edge_u(wa / 2, hb), edge_u(-wa / 2, hb))
        notch = auto(p["NotchDepth"], trad.get("notch_depth", footprint=u_hi - u_lo))
        if notch <= core.TOL or notch >= u_hi - u_lo - core.TOL:
            raise ValueError("notch %.1f leaves nothing of the %.1f mm the brace covers "
                             "on the post edge" % (notch, u_hi - u_lo))
        u_sh = u_hi - notch
        big = 10.0 * (wa + wb + a.length)

        def lap_poly(w_near, widen=0.0, w_far=None):
            w0 = w_end if w_far is None else w_far
            poly = [(-big, w0), (big, w0), (big, w_near), (-big, w_near)]
            c0 = mu * p0[0] + mw * p0[1]
            poly = _clip2(poly, mu, mw, c0 + wa / 2 + widen)
            poly = _clip2(poly, -mu, -mw, -(c0 - wa / 2 - widen))
            return _clip2(poly, 1.0, 0.0, u_sh)

        poly = lap_poly(hb)
        if len(poly) < 3 or _area2(poly) < core.TOL:
            raise ValueError("the brace does not reach the lap's end line inside the post")
        tool_poly = lap_poly(hb + TOOL)
        housing = prism(f, poly, floor, hi)
        c_tool = (floor, hi + TOOL) if abs(hi - (cb + tb_ / 2)) < core.TOL else (floor, hi)
        h_tool = prism(f, tool_poly, *c_tool)
        # brace: end trim, the band above the shoulder through its thickness,
        # and a seat if the brace is sunk deeper than the housing
        a_lo, a_hi = ca - ta_ / 2, ca + ta_ / 2
        u_top = max(edge_u(o_, w) for o_ in (wa / 2, -wa / 2) for w in (w_end, hb)) + TOOL
        sh_tool = f.box(u_sh, u_top, w_end - TOOL, hb, a_lo - TOOL, a_hi + TOOL)
        sh_poly = _clip2(_clip2([(u_sh, w_end), (u_top, w_end), (u_top, hb), (u_sh, hb)],
                                mu, mw, mu * p0[0] + mw * p0[1] + wa / 2),
                         -mu, -mw, -(mu * p0[0] + mw * p0[1] - wa / 2))
        brace_subs, brace_regs, seats = [sh_tool], [], []
        if len(sh_poly) >= 3:
            brace_regs.append(prism(f, sh_poly, a_lo, a_hi))
        if floor > lo + core.TOL:
            seats.append(prism(f, poly, lo, floor))
            # the seat stops at the post edge (the brace runs on outside the
            # post); it reaches past the brace's own edges and end
            brace_subs.append(prism(f, lap_poly(hb, TOOL, w_end - TOOL), lo - TOOL, floor))
            brace_regs += seats
        end_plane = core.Plane(o + ew * w_end, ew)
        ca_cut = core.MemberCut(end=at_end, end_plane=end_plane, subs=brace_subs,
                                regions=brace_regs, intrusions=seats,
                                add_noun="lap", cut_noun="notch")
        cb_cut = core.MemberCut(subs=[h_tool], regions=[housing], intrusions=[housing],
                                add_noun="lap", cut_noun="lap housing")
        out = [v for v in housing.vertices if not b.contains(v)]
        if out:
            raise ValueError("the lap breaks out of the post (%d corners outside)" % len(out))
        pegs, warns = [], []
        n_pegs = int(p["Pegs"])
        dia = 0.0
        if n_pegs:
            if n_pegs > 1:
                raise ValueError("the notched lap takes one peg (TRADA Fig 5.24)")
            dia = auto(p["PegDiameter"], trad.get("peg_diameter", thickness=ta_ / 2))
            r = dia / 2
            cu = sum(pt[0] for pt in poly) / len(poly)
            cw = sum(pt[1] for pt in poly) / len(poly)
            # stay one diameter of timber from every edge of the lap polygon
            edge = min(abs((poly[(i + 1) % len(poly)][0] - poly[i][0]) * (cw - poly[i][1])
                           - (poly[(i + 1) % len(poly)][1] - poly[i][1]) * (cu - poly[i][0]))
                       / math.hypot(poly[(i + 1) % len(poly)][0] - poly[i][0],
                                    poly[(i + 1) % len(poly)][1] - poly[i][1])
                       for i in range(len(poly)))
            if edge < r + core.TOL:
                raise ValueError("a %.1f mm peg does not fit in the lap" % dia)
            emin = trad.get("peg_edge_min", diameter=dia)
            if emin is not None and edge - r < emin - core.TOL:
                warns.append("peg edge distance in the lap %.1f mm is under %.1f "
                             "(one peg diameter)" % (edge - r, emin))
            c = f.pt(cu, cw, (lo + hi) / 2)
            hb_ = through_peg(b, c, n, r)
            ha_ = through_peg(a, c, n, r)
            if hb_ is None or ha_ is None:
                raise ValueError("peg line misses a member")
            cb_cut.subs.append(hb_[0])
            cb_cut.regions.append(hb_[1])
            ca_cut.subs.append(ha_[0])
            ca_cut.regions.append(ha_[1])
            s0 = min((hb_[2].p0 - c).dot(n), (ha_[2].p0 - c).dot(n),
                     (hb_[2].p1 - c).dot(n), (ha_[2].p1 - c).dot(n))
            s1 = max((hb_[2].p0 - c).dot(n), (ha_[2].p0 - c).dot(n),
                     (hb_[2].p1 - c).dot(n), (ha_[2].p1 - c).dot(n))
            pegs.append(core.Cyl(c + n * s0, c + n * s1, r))
        ca_cut.warnings, cb_cut.warnings = list(warns), list(warns)
        area = _area2(poly)
        sh = trad.get("cross_grain_shrinkage")
        drying = ("lap depth shrinks about %.1f mm drying (%.0f %%); a square peg in a "
                  "round hole holds a lap (TRADA p52)" % (sh * depth, 100 * sh)) if sh else ""
        summary = ("Notched lap %.1f deep, reaching %.1f into the %.1f post, notch %.1f "
                   "on the %.1f mm the brace covers on the post edge%s"
                   % (depth, reach, wb, notch, u_hi - u_lo,
                      ", one %.1f mm peg" % dia if pegs else ""))
        return JointResult(self.NAME, conn.kind, (ca_cut, cb_cut), loose=pegs,
                           display=[housing], summary=summary,
                           results={"Variant": "notched lap", "Drying": drying},
                           warnings=warns,
                           expected={"housing": area * depth, "area": area,
                                     "polygon": poly, "notch": notch, "reach": reach,
                                     "depth": depth, "sunk": hi - lo,
                                     "peg": math.pi * dia * dia / 4 if pegs else 0.0},
                           detail={"frame": f, "u_shoulder": u_sh, "w_end": w_end,
                                   "hb": hb, "shoulder_tool": sh_tool})
