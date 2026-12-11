"""Knock-down joints of modular post and beam, from James Mitchell, The
Craft of Modular Post & Beam (Hartley & Marks 1997), printed pages (PDF
page = printed + 12 up to p150, + 18 from p151 on). Read off the rendered
figures; the book draws joints in proportions of the member's depth D and
width W. Sources and what is read how: docs/modular-sources.md.

What ties these together is the book's brief: members made ahead, stored,
moved and put together (and apart) by a small crew, so most of these
joints go together by a straight drop or push and lock without metal.

Housed dovetail (Fig 6-7 p81; the floor girder version Fig 13-12 p271,
cut as Figs 13-13 and 13-14 pp272-273): a girder or tie beam's end drops
into the side of a sill or plate from above. Seen from above the end is a
short housing, 1 1/2 in. long and a little narrower than the beam (3/4
in. in from each side on the template), then a dovetail 4 in. long whose
neck is another 3/4 in. in and which widens to the beam's full width at
its tip (W/5 at the neck in Fig 6-7). Seen from the side the housing and
the dovetail are the upper part of the beam: the bottom waste is cut off
(Fig 13-13, "roll timber upside down"), the housing leaves D/4 of the
receiving timber under it and the dovetail is half as deep as the housing
(Fig 6-7: D/4, TD and TD/2). The mortise is open at the top, so the beam
is dropped in; its weight holds it and no peg is needed (colour plate
caption after p150). Tile: frame (c, d into the receiver, w across, v
up), the housing a box and the dovetail a trapezoid in (d, w), each swept
up from its floor.

Dovetail half lap (Fig 6-6 p81, joist into a sill Fig 13-16 p276): the
same with no housing: the joist's end keeps its upper half (D/2), shaped
as a dovetail flaring W/4 each side, dropped into a dovetail mortise in
the top of the sill or girder. For secondary beams (ceiling joists) and
where in tension (purlins set flush into trusses, p276).

Dovetailed knee brace lap (Fig 6-10 p83, Fig 7-13 p113, "half lap
dovetail"): the brace lies on the faces of post and beam and is let into
each; inside the receiving member its end is a dovetail, narrow where it
crosses the member's edge and full width at its end, so it cannot be
pulled out along its length; it comes out only square to the face. That is
the book's point (pp84, 113): it can be "let in" after the frame is up,
where a tenoned brace must go in during assembly. A countersunk, plugged
lag screw holds it (p113; not modelled). Tile: the notched lap's frame (u
along the receiver, w across from the edge the brace comes in over, n out
of the face): the lap is the brace strip with its two sides flaring from
the neck at the edge to full width at the end line, swept over the depth
the brace is sunk.

Bladed splined scarf (Fig 6-8a p82): halved along the depth (D/2), the lap
at least 2 1/2 D long, each tip and abutment cut at 45 deg, with two
hardwood splines (1 1/2 x 1 1/2 in.) across the lap plane let half into
each member (shear arrestors, pp98-99). Over a post (p82). Tile: frame
(c, d towards the second member, k across the halving, v across); each
member adds a Z-shaped (x, k) section of two convex pieces swept across
the width. The 45 deg faces lean so the pieces go together square to the
lap plane (the other lean would hook both ends and could not be
assembled); the splines are pushed in across the width afterwards.
"""

import math

from .. import core, traditions
from .american import _bounds, _entry, _post_span, _section
from .base import JointResult, JointType, auto
from .half_lap import _depth_axis
from .notched_lap import _area2, _clip2, prism
from .scarf import _match

TOOL = 1.0


def _ccw(poly):
    """A 2D polygon in counter-clockwise order."""
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))
    return poly if area > 0 else poly[::-1]


# -------------------------------------------------------- housed dovetail
class HousedDovetail(JointType):
    NAME = "HousedDovetail"
    LABEL = "Housed dovetail (drop-in girder or tie beam)"
    KINDS = (core.END_SIDE,)
    ROLES = ("girder", "sill or plate")
    USES = ("Tradition", "HousingLength", "HousingShoulder", "HousingHeight",
            "DovetailLength", "DovetailNeck", "DovetailHeight")
    TOOLTIP = "Mitchell: a beam end dropped from above into a housing and a dovetail " \
              "open at the top of the sill or plate; held by its weight"
    HALF_LAP = False

    def _sizes(self, p, trad, Hj, Wj, Ds, Hs):
        if self.HALF_LAP:
            Lh, sh = 0.0, 0.0
            Ld = auto(p["DovetailLength"], trad.get("dhl_dovetail_length", depth=Ds))
            neck = auto(p["DovetailNeck"], trad.get("dhl_neck", width=Wj))
            Td = auto(p["DovetailHeight"], trad.get("dhl_height", depth=Hj))
            Th = Td
        else:
            Lh = auto(p["HousingLength"], trad.get("hd_housing_length", depth=Ds))
            sh = auto(p["HousingShoulder"], trad.get("hd_housing_shoulder", width=Wj))
            Ld = auto(p["DovetailLength"], trad.get("hd_dovetail_length", depth=Ds))
            neck = auto(p["DovetailNeck"], trad.get("hd_neck", width=Wj))
            Th = auto(p["HousingHeight"], trad.get("hd_housing_height", depth=Hj,
                                                   receiver=Hs))
            Td = auto(p["DovetailHeight"], trad.get("hd_dovetail_height", housing=Th))
        return Lh, sh, Ld, neck, Th, Td

    def layout(self, a, b, p, conn):
        if conn is not None and conn.kind != core.END_SIDE:
            raise ValueError("a %s takes a beam's end into the side of another (these "
                             "are %s)" % (self.LABEL.split(" (")[0].lower(),
                                          core.KIND_LABELS[conn.kind]))
        trad = traditions.of(p)
        c, d, tdir, Ds = _entry(a, b, self.LABEL.split(" (")[0].lower())
        up = a.z if abs(a.z.z) >= abs(a.y.z) else a.y
        v = up if up.z > 0 else -up
        if abs(v.dot(d)) > 1e-6:
            raise ValueError("the beam must enter level")
        Hj, Wj, _ = _section(a, v, "the beam")
        w = v.cross(d)
        y_lo, y_hi = _bounds(core.member_body(b), c, v)
        Hs = y_hi - y_lo
        Lh, sh, Ld, neck, Th, Td = self._sizes(p, trad, Hj, Wj, Ds, Hs)
        Le = Lh + Ld
        top = Hj / 2
        vh, vd = top - Th, top - Td            # floors of housing and dovetail
        if Ld <= core.TOL:
            raise ValueError("the dovetail needs a length")
        if Le > Ds + core.TOL:
            raise ValueError("housing %.1f and dovetail %.1f run through the %.1f "
                             "receiving timber and past it" % (Lh, Ld, Ds))
        # a dovetail as long as the receiver is deep comes through its far
        # face (Elliott and Wallas pp46-49: a summer's tenon is the girt's
        # width less the haunch)
        through = Le >= Ds - core.TOL
        if 2 * (sh + neck) >= Wj - core.TOL or sh < 0 or neck < 0:
            raise ValueError("a %.1f neck leaves nothing of the %.1f wide beam"
                             % (Wj - 2 * (sh + neck), Wj))
        if Td > Th + core.TOL or Th > Hj + core.TOL or Td <= core.TOL:
            raise ValueError("dovetail %.1f and housing %.1f must fit the %.1f deep "
                             "beam, the dovetail no deeper than the housing"
                             % (Td, Th, Hj))
        if top > y_hi + core.TOL:
            raise ValueError("the beam stands %.1f above the receiving timber; its "
                             "top must be flush or lower to drop in" % (top - y_hi))
        if min(vh, vd) <= y_lo + core.TOL:
            raise ValueError("the housing runs through the bottom of the receiving "
                             "timber")
        wb0, wb1 = _post_span(b, c, w)
        if -Wj / 2 < wb0 - core.TOL or Wj / 2 > wb1 + core.TOL:
            raise ValueError("the beam is wider than the receiving timber is long there")
        f = core.Frame(c, d, w, v)             # pt(x along d, w, v)
        Wh, Wn = Wj - 2 * sh, Wj - 2 * (sh + neck)
        dove = [(Lh, -Wn / 2), (Le, -Wj / 2), (Le, Wj / 2), (Lh, Wn / 2)]
        # receiver: open at the top, exact shoulders
        regs_b, tools_b, held = [], [], []
        if Lh > core.TOL:
            regs_b.append(f.box(0.0, Lh, -Wh / 2, Wh / 2, vh, y_hi))
            tools_b.append(f.box(-TOOL, Lh, -Wh / 2, Wh / 2, vh, y_hi + TOOL))
            held.append(f.box(0.0, Lh, -Wh / 2, Wh / 2, vh, top))
        regs_b.append(prism(f, dove, vd, y_hi))
        kf = (Wj - Wn) / 2 / Ld                # the dovetail sides' flare along d
        x0 = Lh if Lh > core.TOL else -TOOL    # neck at the face: tool runs out of it
        x1 = Le + TOOL if through else Le      # through: and out of the far face
        tools_b.append(prism(f, [(x0, -(Wn / 2 + kf * (x0 - Lh))),
                                 (x1, -(Wj / 2 + kf * (x1 - Le))),
                                 (x1, Wj / 2 + kf * (x1 - Le)),
                                 (x0, Wn / 2 + kf * (x0 - Lh))], vd, y_hi + TOOL))
        held.append(prism(f, dove, vd, top))
        # beam: trimmed at the dovetail's tip, everything round the tenon cut
        regs_a, tools_a = [], []
        big = TOOL
        if Lh > core.TOL:
            if sh > core.TOL:
                for sg in (-1.0, 1.0):
                    regs_a.append(f.box(0.0, Lh, *sorted((sg * Wh / 2, sg * Wj / 2)),
                                        -top, top))
                    tools_a.append(f.box(0.0, Lh, *sorted((sg * Wh / 2,
                                                           sg * (Wj / 2 + big))),
                                         -top - big, top + big))
            if Th < Hj - core.TOL:
                regs_a.append(f.box(0.0, Lh, -Wh / 2, Wh / 2, -top, vh))
                tools_a.append(f.box(0.0, Lh + TOOL, -Wh / 2 - big, Wh / 2 + big,
                                     -top - big, vh))
        if Td < Hj - core.TOL:
            regs_a.append(f.box(Lh, Le, -Wj / 2, Wj / 2, -top, vd))
            tools_a.append(f.box(Lh, Le + TOOL, -Wj / 2 - big, Wj / 2 + big,
                                 -top - big, vd))
        for sg in (-1.0, 1.0):
            regs_a.append(prism(f, _ccw([(Lh, sg * Wn / 2), (Lh, sg * Wj / 2),
                                         (Le, sg * Wj / 2)]), vd, top))
            tools_a.append(prism(f, _ccw([(Lh, sg * Wn / 2), (Lh, sg * (Wj / 2 + big)),
                                          (Le + TOOL, sg * (Wj / 2 + big)),
                                          (Le + TOOL, sg * (Wj / 2 + kf * TOOL))]),
                                 vd, top + big))
        end_plane = core.Plane(f.pt(Le, 0.0, 0.0), d)
        # the receiver's timber sitting in the beam's voids: the regions above
        # the receiver's underside
        under = []
        for r in regs_a:
            q = core.clip_convex(r, core.Plane(f.pt(0.0, 0.0, y_lo), v), f.pt(0.0, 0.0, y_hi))
            if q is not None and q.volume() > core.TOL:
                under.append(q)
        cut_a = core.MemberCut(end=conn.a_end if conn else None, end_plane=end_plane,
                               subs=tools_a, regions=regs_a, intrusions=under,
                               add_noun="dovetail", cut_noun="dovetail")
        cut_b = core.MemberCut(subs=tools_b, regions=regs_b, intrusions=held,
                               add_noun="dovetail", cut_noun="dovetail mortise")
        out = [q for r in regs_b for q in r.vertices if not b.contains(q)]
        if out:
            raise ValueError("the dovetail mortise breaks out of the receiving timber")
        far = a.start if (conn is None or conn.a_end) else a.end
        if (c - far).dot(tdir) < core.TOL:
            raise ValueError("the beam does not reach the receiving timber")
        name = "Dovetail half lap" if self.HALF_LAP else "Housed dovetail"
        summary = ("%s: %s dovetail %.1f long, neck %.1f, tip %.1f, %.1f deep from the "
                   "top; dropped in from above"
                   % (name, ("housing %.1f long, %.1f wide, %.1f deep from the top;"
                             % (Lh, Wh, Th)) if Lh > core.TOL else "",
                      Ld, Wn, Wj, Td))
        vol_h = Lh * Wh * (y_hi - vh) if Lh > core.TOL else 0.0
        vol_d = (Wn + Wj) / 2 * Ld * (y_hi - vd)
        return JointResult(self.NAME, conn.kind if conn else "", (cut_a, cut_b),
                           display=regs_b, summary=summary,
                           results={"Variant": name.lower()},
                           expected={"mortise": vol_h + vol_d,
                                     "held": sum(h.volume() for h in held),
                                     "beam_removed": sum(r.volume() for r in regs_a),
                                     "length": Le},
                           detail={"frame": f, "up": v, "insert": -v})


class DovetailHalfLap(HousedDovetail):
    NAME = "DovetailHalfLap"
    LABEL = "Dovetail half lap (drop-in joist)"
    ROLES = ("joist", "sill or girder")
    USES = ("Tradition", "DovetailLength", "DovetailNeck", "DovetailHeight")
    TOOLTIP = "Mitchell: the joist's upper half shaped as a dovetail, dropped into a " \
              "dovetail mortise in the top of the sill or girder"
    HALF_LAP = True


# ------------------------------------------------- dovetailed knee brace lap
class DovetailBraceLap(JointType):
    NAME = "DovetailBraceLap"
    LABEL = "Dovetailed brace lap (let in after raising)"
    KINDS = (core.END_SIDE,)
    ROLES = ("brace", "post or beam")
    USES = ("Tradition", "LapDepth", "NotchReach", "DovetailNeck")
    TOOLTIP = "Mitchell: a knee brace let into the face of post and beam with a " \
              "dovetailed end; goes in square to the face after the frame is up"

    def layout(self, a, b, p, conn):
        if conn.kind != core.END_SIDE:
            raise ValueError("a brace lap needs the brace's end on the face of the "
                             "post or beam (these are %s)" % core.KIND_LABELS[conn.kind])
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
        if ca < cb:
            n, ca, cb = -n, -ca, -cb
        lo, hi = ca - ta_ / 2, cb + tb_ / 2    # the brace is sunk from hi down to lo
        if hi - lo < core.TOL:
            raise ValueError("the brace does not sit into the face (it stands %.1f mm "
                             "off): move it in by the lap depth" % (lo - hi))
        if lo <= cb - tb_ / 2 + core.TOL:
            raise ValueError("the brace passes through: a lap needs it on one face")
        if ca + ta_ / 2 < hi - core.TOL:
            raise ValueError("the brace is buried %.1f under the face: a lap needs it "
                             "flush with the face or standing out" % (hi - ca - ta_ / 2))
        depth = float(p["LapDepth"]) or (hi - lo)
        if abs(depth - (hi - lo)) > core.TOL:
            raise ValueError("lap depth %.1f differs from the %.1f mm the brace is sunk; "
                             "move the brace instead" % (depth, hi - lo))
        t1, t2 = core._closest_params(a.start, a.x, b.start, b.x)
        at_end = t1 > a.length / 2
        g3 = -(a.x if at_end else -a.x)       # along the brace, away from the post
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
        mu, mw = -gw, gu                       # in-plane normal of the brace axis
        c0 = mu * p0[0] + mw * p0[1]
        reach = auto(p["NotchReach"], trad.get("brace_lap_reach", post_width=wb))
        if reach <= core.TOL or reach >= wb - core.TOL:
            raise ValueError("the lap must reach part way across the %.1f mm member "
                             "(%.1f given)" % (wb, reach))
        neck = auto(p["DovetailNeck"], trad.get("brace_lap_neck", width=wa))
        if neck < 0 or neck >= wa / 2 - core.TOL:
            raise ValueError("a %.1f neck leaves nothing of the %.1f brace" % (neck, wa))
        w_end = hb - reach
        # side lines: +-(mu u + mw w - c0) <= wa/2 - neck (w - w_end) / reach,
        # measured square to the brace axis (|(mu, mw)| = 1 in the face plane)
        k = neck / reach
        big = 10.0 * (wa + wb + a.length)

        def lap_poly(w_near, w_far, widen=0.0, flare=True):
            poly = [(-big, w_far), (big, w_far), (big, w_near), (-big, w_near)]
            kk = k if flare else 0.0
            poly = _clip2(poly, mu, mw + kk, c0 + wa / 2 + widen + kk * w_end)
            return _clip2(poly, -mu, -mw + kk, -c0 + wa / 2 + widen + kk * w_end)

        poly = lap_poly(hb, w_end)
        if len(poly) < 3 or _area2(poly) < core.TOL:
            raise ValueError("the brace does not reach the lap's end line inside the "
                             "member")
        housing = prism(f, poly, lo, hi)
        face_open = abs(hi - (cb + tb_ / 2)) < core.TOL
        tool_b = prism(f, lap_poly(hb + TOOL, w_end), lo, hi + (TOOL if face_open else 0))
        # brace: trimmed at the end line; two side wedges through its thickness
        a_lo, a_hi = ca - ta_ / 2, ca + ta_ / 2
        regs_a, tools_a, sides = [], [], []
        strip = lap_poly(hb, w_end, flare=False)
        for s in (1.0, -1.0):
            # the part of the strip outside the flared side s
            side = _clip2(strip, -s * mu, -s * mw - k, -s * c0 - wa / 2 - k * w_end)
            if len(side) >= 3 and _area2(side) > core.TOL:
                regs_a.append(prism(f, side, a_lo, a_hi))
                sides.append(side)
                wide = lap_poly(hb, w_end - TOOL, widen=TOOL, flare=False)
                tside = _clip2(wide, -s * mu, -s * mw - k, -s * c0 - wa / 2 - k * w_end)
                tools_a.append(prism(f, tside, a_lo - TOOL, a_hi + TOOL))
        end_plane = core.Plane(o + ew * w_end, ew)
        out = [v for v in housing.vertices if not b.contains(v)]
        if out:
            raise ValueError("the lap breaks out of the member (%d corners outside)"
                             % len(out))
        held = [prism(f, [(x, y) for x, y in _side] , lo, hi) for _side in sides]
        cut_a = core.MemberCut(end=at_end, end_plane=end_plane, subs=tools_a,
                               regions=regs_a, intrusions=held, add_noun="lap",
                               cut_noun="dovetail")
        cut_b = core.MemberCut(subs=[tool_b], regions=[housing], intrusions=[housing],
                               add_noun="lap", cut_noun="dovetail housing")
        area = _area2(poly)
        summary = ("Dovetailed brace lap %.1f deep, reaching %.1f into the %.1f member, "
                   "neck %.1f narrower each side; goes in square to the face (lag "
                   "screw not modelled)" % (hi - lo, reach, wb, neck))
        return JointResult(self.NAME, conn.kind, (cut_a, cut_b), display=[housing],
                           summary=summary, results={"Variant": "dovetailed brace lap"},
                           expected={"housing": area * (hi - lo), "area": area,
                                     "polygon": poly, "reach": reach, "depth": hi - lo,
                                     "brace_removed": sum(r.volume() for r in regs_a)},
                           detail={"frame": f, "insert": -n, "w_end": w_end})


# ------------------------------------------------------- bladed splined scarf
class SplinedScarf(JointType):
    NAME = "SplinedScarf"
    LABEL = "Bladed splined scarf"
    KINDS = (core.COLLINEAR,)
    ROLES = ("first", "second")
    USES = ("Tradition", "ScarfLength", "ScarfOffset", "ScarfPlane", "ScarfFlip",
            "Splines", "SplineSize")
    TOOLTIP = "Mitchell: halved scarf with 45 deg ends and hardwood shear splines " \
              "across the lap; over a post"

    def layout(self, a, b, p, conn):
        if conn.kind != core.COLLINEAR:
            raise ValueError("a scarf joins two collinear members end to end "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        _match(a, b)
        trad = traditions.of(p)
        d = a.x if conn.a_end else -a.x
        face_a = a.start + a.x * (a.length if conn.a_end else 0.0)
        face_b = b.end if conn.b_end else b.start
        c = (face_a + face_b) / 2 + d * float(p["ScarfOffset"])
        if p["ScarfPlane"] == "Width":
            k, h, v, hv = a.y, a.width, a.z, a.height
        else:
            k, h, v, hv = a.z, a.height, a.y, a.width
        if p["ScarfFlip"]:
            k = -k
        L = auto(p["ScarfLength"], trad.get("splined_scarf_length", depth=h))
        if L < h + core.TOL:
            raise ValueError("a %.1f lap is too short for 45 deg ends on a %.1f deep "
                             "timber" % (L, h))
        ns = int(p["Splines"])
        s = auto(p["SplineSize"], trad.get("spline_size", depth=h))
        if ns < 0 or (ns and (s >= h - core.TOL or s <= core.TOL)):
            raise ValueError("splines %.1f mm square do not fit a %.1f deep timber"
                             % (s, h))
        f = core.Frame(c, d, k, v)           # pt(x, k, across)
        x0, x1, e = -L / 2, L / 2, h / 2
        lower = [(x0 - e, -e), (x1 + e, -e), (x1, 0.0), (x0 - e, 0.0)]
        tip = [(x0 - e, 0.0), (x0, 0.0), (x0 - e, e)]
        upper = [(x1 + e, e), (x0 - e, e), (x0, 0.0), (x1 + e, 0.0)]
        tip_b = [(x1 + e, 0.0), (x1, 0.0), (x1 + e, -e)]
        adds_a = [prism(f, lower, -hv / 2, hv / 2), prism(f, tip, -hv / 2, hv / 2)]
        adds_b = [prism(f, upper, -hv / 2, hv / 2), prism(f, tip_b, -hv / 2, hv / 2)]
        plane_a = core.Plane(f.pt(x0 - e, 0, 0), d)
        plane_b = core.Plane(f.pt(x1 + e, 0, 0), d)
        far_a = a.start + a.x * (0.0 if conn.a_end else a.length)
        far_b = b.start if conn.b_end else b.end
        if (plane_a.point - far_a).dot(d) < core.TOL or (far_b - plane_b.point).dot(d) \
                < core.TOL:
            raise ValueError("the %.1f mm scarf swallows a whole member" % (L + h))
        ca = core.MemberCut(end=conn.a_end, end_plane=plane_a, adds=adds_a,
                            add_noun="scarf", cut_noun="scarf")
        cb = core.MemberCut(end=conn.b_end, end_plane=plane_b, adds=adds_b,
                            add_noun="scarf", cut_noun="scarf")
        splines = []
        for i in range(ns):
            xs = L * ((i + 1.0) / (ns + 1.0) - 0.5) * (2.0 / 3.0)   # in the middle third
            if abs(xs) + s / 2 > L / 2 - core.TOL:
                raise ValueError("%d splines do not fit the lap" % ns)
            for cut, kr in ((ca, (-s / 2, 0.0)), (cb, (0.0, s / 2))):
                cut.regions.append(f.box(xs - s / 2, xs + s / 2, kr[0], kr[1],
                                         -hv / 2, hv / 2))
                cut.subs.append(f.box(xs - s / 2, xs + s / 2,
                                      kr[0] - (TOOL if kr[0] == 0.0 else 0.0),
                                      kr[1] + (TOOL if kr[1] == 0.0 else 0.0),
                                      -hv / 2 - TOOL, hv / 2 + TOOL))
            sp = core.Spline(f.box(xs - s / 2, xs + s / 2, -s / 2, s / 2,
                                   -hv / 2, hv / 2).vertices, size=s, length=hv)
            splines.append(sp)
        summary = ("Bladed splined scarf, lap %.1f long (%.1f D), 45 deg ends%s; over a "
                   "post (Mitchell p82)" % (L, L / h,
                                            ", %d spline%s %.1f mm square" %
                                            (ns, "s" if ns > 1 else "", s) if ns else ""))
        half = (L * h / 2 + h * h / 2) * hv
        return JointResult(self.NAME, conn.kind, (ca, cb), loose=splines,
                           display=adds_a + adds_b, summary=summary,
                           results={"Variant": "bladed splined scarf"},
                           expected={"half": half, "length": L, "span": L + h,
                                     "spline": s * s * hv if ns else 0.0, "splines": ns},
                           detail={"frame": f, "insert": -k})
