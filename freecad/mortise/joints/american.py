"""American square rule joints from Will Beemer, Learn to Timber Frame
(Storey 2016), the core frame of chapter 6 (printed pages; PDF page =
printed + 1). Read at 100 dpi from the figures and the text, and the
numbers checked against the figures' own dimension chains.

Wedged half dovetail (pp97-104, p115): the tie beam's end passes through
the post. The tie keeps its top level and is let into the post by a
diminished housing: nothing at the top, 1 in. at the bottom, so the tie's
lower edge bears on a 1 in. seat. The tenon (1 1/2 in. thick, 1 1/2 in.
off the reference face) is a half dovetail seen from the side: its top is
the tie's top, its bottom runs from 6 in. under the top where it leaves
the housing down to the tie's full depth (7 1/2 in.) at the far face, so
the tie cannot pull out of the post towards the inside. The mortise is
cut taller than the tenon above it: its top runs from 2 1/2 in. over the
tie's top at the far face down towards the inside at 3/4 in. in 8, so
the tenon goes in raised, drops onto its sloping bottom, and a hardwood
wedge (1 ft long, 2 3/4 in. at the wide end, 3/4 in. in 8) driven over it
from the outside locks it down. The tenon is cut 1/4 in. short of the far face (shrinkage,
p115); one 1 in. pin across the post 2 in. off the housing and 4 in.
under the tie's top, drawbored 1/8 in. up and into the shoulder (p116).
The wedge is drawn where it seats (its top on the line of the mortise
top), trimmed flush with the outside face as the book does before the
siding goes on (p104); its narrow end then lies on the tie's top a little
inside the post, where the book says it exits (p103). The wide end is 2 3/4
in. in the timber list (p88), 2 1/2 in. in the wedge drawing (p104); only
the list's figure lets it stand out of the outside face as the text says,
so that one is used.

Step lap rafter seat (pp118-122, p124): the rafter's top runs through the
plate's outer top edge. The plate loses a triangular lap, everything of
it within 2 in. of the rafter's top (square to the roof), and behind it a
step: the face square to the rafter axis where that lap ends on the plate
top, 1 1/2 in. deeper. The rafter keeps a 2 in. thick tail past the step,
its square cut bears on the step, and it is reduced to 3 1/2 in. (2 +
1 1/2) from the step to past the plate, then back to full depth the way
the floor joists are (p125: straight 4 in. past the timber, then a curve
over 10 to 12 in., p92; drawn here as a straight taper over 11 in.). No
pin (p122). Tile: the rafter's (s, t, w) frame, s down the slope, t square
to the roof from its top, w across; every region is the plate's section
prism clipped by planes of that frame, so it works for any pitch and
plate section.

Tongue and fork (bridle) at the rafter peak (p123-124): an open mortise
and tenon over the corner where the two rafters overlap, the tongue 1 1/2
in. thick and 1 1/2 in. off the reference face, one pin 1 1/2 in. off
each shoulder, drawbored 1/8 in. up and into the shoulder. Tile: the half
lap's corner zone (an affine box) split into three bands across the
depth, the middle one the tongue.

Drop-in joist pocket (pp89-93): the joist end is reduced to 4 1/2 in. of
its 7 in. depth from the top, the reduction run straight 4 in. past the
sill's face and then curved back to full depth over 10 to 12 in. (drawn
straight here); the sill has a pocket open at the top, as wide as the
joist and 4 1/2 in. deep, its back 5 in. from the sill's outer face; the
joist is cut 1/8 in. short of the back.
"""

import math

from .. import core, traditions
from .base import JointResult, JointType, auto, through_peg
from .notched_lap import prism

TOOL = 1.0


def _sign(x):
    return 1.0 if x >= 0 else -1.0


def _entry(a, b, label):
    """Square entry of member a's end into a side face of member b.
    Returns (c, d, tdir, depth): c where a's axis meets b's face, d the
    unit normal into b, the direction of a's end, b's size along d."""
    t1, t2 = core._closest_params(a.start, a.x, b.start, b.x)
    tdir = a.x if t1 > a.length / 2 else -a.x
    q = b.start + b.x * t2
    faces = [(b.y, b.width / 2), (-b.y, b.width / 2), (b.z, b.height / 2),
             (-b.z, b.height / 2)]
    n, half = max(faces, key=lambda f: f[0].dot(-tdir))
    if -tdir.dot(n) < 1 - 1e-6:
        raise ValueError("a %s needs the member square to the face it enters "
                         "(%.1f deg off)" % (label, math.degrees(math.acos(
                             max(-1.0, min(1.0, -tdir.dot(n)))))))
    near = q + n * half
    s = core._line_plane(a.start, tdir, core.Plane(near, n))
    return a.start + tdir * s, -n, tdir, 2 * half


def _section(a, v, label):
    """(height along v, width across, the member's axis across): the
    member's section seen with v up; refuses a rolled member."""
    if abs(abs(a.z.dot(v)) - 1) < 1e-6:
        return a.height, a.width, a.y
    if abs(abs(a.y.dot(v)) - 1) < 1e-6:
        return a.width, a.height, a.z
    raise ValueError("%s is rolled: one of its faces must be level" % label)


def _bounds(solid, f_origin, axis):
    vs = [(v - f_origin).dot(axis) for v in core._convex(solid)[0]]
    return min(vs), max(vs)


def _edge_dist(poly, x, y):
    """Distance from (x, y) to the nearest edge of a convex polygon (inside:
    positive)."""
    best = None
    m = len(poly)
    area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1]))
    s = 1.0 if area > 0 else -1.0
    for i in range(m):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % m]
        ex, ey = x1 - x0, y1 - y0
        ln = math.hypot(ex, ey)
        dist = s * (ex * (y - y0) - ey * (x - x0)) / ln
        best = dist if best is None else min(best, dist)
    return best


# ----------------------------------------------------- wedged half dovetail
class WedgedHalfDovetail(JointType):
    NAME = "WedgedHalfDovetail"
    LABEL = "Wedged half dovetail (tie beam through the post)"
    KINDS = (core.END_SIDE,)
    ROLES = ("tie beam", "post")
    USES = ("Tradition", "Thickness", "ThicknessOffset", "TenonFace", "DiminishDepth",
            "DovetailFlare", "WedgeRoom", "WedgeSlope", "TenonSetBack", "Pegs",
            "PegDiameter", "PegDistance", "DrawboreOffset", "PlainPinned")
    TOOLTIP = "Beemer's tie beam to post joint: through half dovetail, diminished " \
              "housing, a wedge over the tenon and a drawbored pin"

    def layout(self, a, b, p, conn):
        if conn is not None and conn.kind != core.END_SIDE:
            raise ValueError("a wedged half dovetail takes the tie beam's end into the "
                             "side of the post (these are %s)"
                             % core.KIND_LABELS[conn.kind])
        trad = traditions.of(p)
        c, d, tdir, Dp = _entry(a, b, "wedged half dovetail")
        # v: up the post, oriented to the tie's top
        v = b.x - d * b.x.dot(d)
        if v.length < 1e-6:
            raise ValueError("the tie must enter the side of the post")
        v = v.normalized()
        H, W, across = _section(a, v, "the tie beam")
        up = a.z if abs(abs(a.z.dot(v)) - 1) < 1e-6 else a.y
        if up.z < 0:
            up = -up
        v = up if up.dot(v) > 0 else -up
        w = d.cross(v)
        T = auto(p["Thickness"], trad.get("tenon_thickness", width=W))
        hd = auto(p["DiminishDepth"], trad.get("whd_housing", depth=H))
        fl = auto(p["DovetailFlare"], trad.get("whd_flare", depth=H))
        room = auto(p["WedgeRoom"], trad.get("whd_wedge_room", depth=H))
        slope = auto(p["WedgeSlope"], trad.get("whd_wedge_slope"))
        back = auto(p["TenonSetBack"], trad.get("whd_setback"))
        wl = trad.get("whd_wedge_length")
        wide = trad.get("whd_wedge_wide")
        # tenon across the width: offset as the mortise and tenon's
        oy = float(p["ThicknessOffset"])
        if not oy and p.get("TenonFace") in ("+y face", "-y face"):
            fd = trad.get("tenon_face_distance", width=W, thickness=T)
            oy = W / 2 - fd - T / 2
            if p["TenonFace"] == "-y face":
                oy = -oy
        ow = oy * across.dot(w)
        if abs(ow) + T / 2 > W / 2 + core.TOL:
            raise ValueError("tenon %.1f thick at offset %.1f leaves the %.1f mm tie"
                             % (T, oy, W))
        if hd >= Dp - core.TOL or fl >= H - core.TOL or back >= Dp - core.TOL:
            raise ValueError("housing %.1f, flare %.1f or set back %.1f do not fit a "
                             "%.1f deep tie in a %.1f post" % (hd, fl, back, H, Dp))
        if slope <= 0 or room - Dp / slope <= core.TOL:
            raise ValueError("the wedge room (%.1f at the far face, falling 1 in %.1f) "
                             "closes before the inside face of the %.1f post"
                             % (room, slope, Dp))
        f = core.Frame(c, d, v, w)
        h2 = H / 2

        def xh(y):           # housing line: 0 at the tie's top, hd at its bottom
            return hd * (h2 - y) / H

        ys = -h2 + fl        # the dovetail's bottom leaves the housing here
        xs = xh(ys)

        def yb(x):           # dovetail bottom: (xs, ys) to (Dp, -H/2)
            return ys + (x - xs) * (-h2 - ys) / (Dp - xs)

        def yt(x):           # mortise top: room over the tie at the far face
            return h2 + room - (Dp - x) / slope

        xe = Dp - back
        if xe <= xs + core.TOL:
            raise ValueError("the tenon set back leaves no tenon")
        tenon_p = [(0.0, h2), (xe, h2), (xe, yb(xe)), (xs, ys)]
        mort_p = [(0.0, yt(0.0)), (0.0, h2), (xs, ys), (Dp, -h2), (Dp, yt(Dp))]
        mort_t = [(-TOOL, yt(-TOOL)), (-TOOL, h2), (xs, ys), (Dp + TOOL, yb(Dp + TOOL)),
                  (Dp + TOOL, yt(Dp + TOOL))]
        house_p = [(0.0, h2), (0.0, -h2), (hd, -h2)]
        # across the post: pocket walls are exact unless they reach its faces
        wb0, wb1 = _post_span(b, c, w)
        w0, w1 = -W / 2, W / 2
        tw0 = w0 - TOOL if w0 <= wb0 + core.TOL else w0
        tw1 = w1 + TOOL if w1 >= wb1 - core.TOL else w1
        house_t = [(-TOOL, h2 + TOOL * H / hd), (-TOOL, -h2), (hd, -h2)]
        t0, t1 = ow - T / 2, ow + T / 2
        tenon = prism(f, tenon_p, t0, t1)
        house = prism(f, house_p, w0, w1)
        mortise = prism(f, mort_p, t0, t1)
        tools = [prism(f, house_t, tw0, tw1), prism(f, mort_t, t0, t1)]
        for s in (tenon, house):
            out = [q for q in s.vertices if not b.contains(q)]
            if out:
                raise ValueError("the dovetail breaks out of the post (%d corners "
                                 "outside)" % len(out))
        # the wedge, seated: its top on the line of the mortise top, the wide
        # end where that line is the wedge's width; trimmed flush with the
        # far face (p104)
        xo = Dp + (wide - room) * slope
        xw = xo - wl
        x1 = min(xo, Dp)
        if yt(xw) <= h2 + core.TOL:
            raise ValueError("the %.0f mm wedge runs to nothing before its end" % wl)
        if x1 <= max(xw, 0.0) + core.TOL:
            raise ValueError("the wedge does not reach into the post")
        wedge_p = [(xw, h2), (x1, h2), (x1, yt(x1)), (xw, yt(xw))]
        wedge = prism(f, wedge_p, t0, t1)
        x0 = max(xw, 0.0)
        wedge_in = [(x0, h2), (x1, h2), (x1, yt(x1)), (x0, yt(x0))]
        # the tie stops on the sloping housing face
        n_sh = (d * H + v * hd).normalized()
        plane = core.Plane(c + v * h2, n_sh)
        ca = core.MemberCut(end=conn.a_end if conn else None, end_plane=plane,
                            adds=[tenon], add_noun="dovetail", cut_noun="peg hole")
        cb = core.MemberCut(subs=tools, regions=[house, mortise],
                            intrusions=[house, tenon, wedge], add_noun="dovetail",
                            cut_noun="dovetail mortise")
        loose = [wedge]
        info = {}
        if int(p["Pegs"]) > 0:
            info = self._peg(a, b, p, trad, f, T, H, ow, xh, tenon_p, ca, cb, d, v, w)
            loose = info["pegs"] + loose
        warns = info.get("warnings", [])
        ca.warnings += warns
        summary = ("Wedged half dovetail: tenon %.1f thick, %.1f deep at the shoulder "
                   "to %.1f at the far face, housing 0 to %.1f, wedge room %.1f "
                   "falling 1 in %.1f, tenon %.1f short of the far face"
                   % (T, H - fl, H, hd, room, slope, back))
        if info.get("pegs"):
            summary += ("; %.1f mm pin %.1f off the housing, drawbore %.1f"
                        % (info["diameter"], info["distance"], info["offset"]))
        areas = {k: abs(_area(q)) for k, q in (("tenon", tenon_p), ("mortise", mort_p),
                                               ("house", house_p), ("wedge", wedge_p))}
        return JointResult(self.NAME, conn.kind if conn else "", (ca, cb), loose=loose,
                           display=[tenon, wedge], summary=summary, warnings=warns,
                           results={"ActualThickness": T},
                           expected={"tenon": areas["tenon"] * T,
                                     "mortise": areas["mortise"] * T,
                                     "house": areas["house"] * W,
                                     "wedge": areas["wedge"] * T,
                                     "clearance": (areas["mortise"] - areas["tenon"]
                                                   - abs(_area(wedge_in))) * T,
                                     "pegs": info},
                           detail={"frame": f, "tenon": tenon_p, "mortise": mort_p,
                                   "house": house_p, "wedge": wedge_p, "band": (t0, t1),
                                   "depth": Dp, "width": W})

    def _peg(self, a, b, p, trad, f, T, H, ow, xh, tenon_p, ca, cb, d, v, w):
        dia = auto(p["PegDiameter"], trad.get("whd_peg_diameter"))
        r = dia / 2
        dist = auto(p["PegDistance"], trad.get("whd_peg_back"))
        drop = trad.get("whd_peg_drop")
        off = 0.0 if p.get("PlainPinned") else float(
            p["DrawboreOffset"] or trad.get("drawbore_offset", diameter=dia))
        y = H / 2 - drop
        x = xh(y) + dist
        c = f.pt(x, y, 0.0)
        # up and into the shoulder (p116): the hole in the tenon
        dx, dy = -off / math.sqrt(2), off / math.sqrt(2)
        if _edge_dist(tenon_p, x + dx, y + dy) < r + core.TOL:
            raise ValueError("the %.1f mm pin does not fit in the dovetail tenon "
                             "%.1f off the housing" % (dia, dist))
        hole = through_peg(b, c, w, r)
        if hole is None:
            raise ValueError("pin line misses the post")
        tool, region, peg, _n = hole
        cb.subs.append(tool)
        cb.regions.append(region)
        ct = f.pt(x + dx, y + dy, 0.0)
        half = T / 2
        ctr = ct + w * ow
        ca.subs.append(core.Cyl(ctr - w * (half + TOOL), ctr + w * (half + TOOL), r))
        ca.regions.append(core.Cyl(ctr - w * half, ctr + w * half, r))
        warns = []
        edge = trad.get("peg_edge_min", diameter=dia)
        e = _edge_dist(tenon_p, x + dx, y + dy) - r
        if edge is not None and e < edge - core.TOL:
            warns.append("the pin has %.1f mm of timber to the tenon's edge, less than "
                         "%.1f" % (e, edge))
        return {"diameter": dia, "distance": dist, "offset": off, "pegs": [peg],
                "centres": [c], "warnings": warns}


def _post_span(b, c, w):
    """Extent of member b's section along w, relative to c."""
    vals = [(q - c).dot(w) for q in core.member_body(b).vertices]
    return min(vals), max(vals)


def _area(poly):
    return sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(poly, poly[1:] + poly[:1])) / 2


# ----------------------------------------------------------- step lap seat
class StepLap(JointType):
    NAME = "StepLap"
    LABEL = "Step lap rafter seat"
    KINDS = (core.CROSSING, core.END_SIDE, core.SIDE_END)
    ROLES = ("rafter", "plate")
    USES = ("Tradition", "SeatLap", "SeatStep", "SeatRelief", "SeatReturn")
    TOOLTIP = "Rafter seated in the plate's top edge: a lap and a step square to " \
              "the rafter, the tail running on 2 in. thick"

    def layout(self, a, b, p, conn):
        if conn.kind not in self.KINDS:
            raise ValueError("a step lap needs the rafter to cross over the plate "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        if abs(a.x.dot(b.x)) > 1 - 1e-9:
            raise ValueError("rafter and plate are parallel")
        trad = traditions.of(p)
        u = a.x if a.x.z < 0 else -a.x          # down the slope
        if abs(u.z) < 1e-6:
            raise ValueError("the rafter is level: a step lap seats a sloping rafter")
        up = core.Vec(0, 0, 1)
        vv = (up - u * up.dot(u)).normalized()  # square to the roof, upwards
        D, Wr, _across = _section(a, vv, "the rafter")
        w = u.cross(vv)
        lap = auto(p["SeatLap"], trad.get("steplap_lap", depth=D))
        step = auto(p["SeatStep"], trad.get("steplap_step", depth=D))
        relief = auto(p["SeatRelief"], trad.get("seat_relief"))
        ret = auto(p["SeatReturn"], trad.get("seat_return"))
        if lap + step >= D - core.TOL:
            raise ValueError("lap %.1f and step %.1f leave nothing of the %.1f mm "
                             "rafter" % (lap, step, D))
        pa = a.start + a.x * conn.ta
        o = pa + vv * (D / 2)                   # on the rafter's top face
        g = core.Frame(o, u, vv, w)
        reach = [(q - b.start).dot(b.x) for q in core.member_body(a).vertices]
        plate = core.clipped_prism(b.start, b.x, b.y, b.z,
                                   core.rect_corners(0.0, 0.0, b.width, b.height),
                                   core.Plane(b.start + b.x * (min(reach) - 10.0), b.x),
                                   core.Plane(b.start + b.x * (max(reach) + 10.0), b.x))

        def clip(s, axis, val, keep_sign):
            if s is None:
                return None
            pt = o + axis * val
            return core.clip_convex(s, core.Plane(pt, axis), pt + axis * keep_sign)

        slab = clip(clip(plate, w, Wr / 2, -1), w, -Wr / 2, 1)
        top = clip(slab, vv, 0.0, -1)
        lap_r = clip(top, vv, -lap, 1)
        if lap_r is None or lap_r.volume() < core.TOL:
            raise ValueError("the rafter does not reach down into the plate: draw its "
                             "top through the plate's outer top edge")
        s_back = _bounds(lap_r, o, u)[0]
        step_r = clip(clip(top, u, s_back, -1), vv, -(lap + step), 1)
        if step_r is not None and step_r.volume() < core.TOL:
            step_r = None
        deep = clip(top, vv, -D, 1)
        s_r = _bounds(deep, o, u)[0] - relief
        s_lo, s_hi = _bounds(slab, o, u)
        # the plate must not be cut through
        bottom = min(q.z for q in plate.vertices)
        for r in (lap_r, step_r):
            if r is not None and min(q.z for q in r.vertices) <= bottom + core.TOL:
                raise ValueError("the seat cuts right through the plate: raise the "
                                 "rafter")
        t_hi = _bounds(slab, o, vv)[1] + TOOL
        plate_regions = [r for r in (lap_r, step_r) if r is not None]
        plate_tools = [g.box(s_back, s_hi + TOOL, -lap, max(t_hi, TOOL), -Wr / 2, Wr / 2)]
        if step_r is not None:
            plate_tools.append(g.box(s_lo - TOOL, s_back, -(lap + step), max(t_hi, TOOL),
                                     -Wr / 2, Wr / 2))
        # the rafter: tail past the step, reduction back to past the plate,
        # then a straight return to full depth
        r_lo, r_hi = _bounds(core.member_body(a), o, u)
        if r_hi - s_back < core.TOL:
            raise ValueError("the rafter stops before its seat")
        if s_r - ret < r_lo - core.TOL:
            raise ValueError("the rafter is too short for its seat and return")
        tail = g.box(s_back, r_hi, -D, -lap, -Wr / 2, Wr / 2)
        seat = g.box(s_r, s_back, -D, -(lap + step), -Wr / 2, Wr / 2)
        taper = prism(g, [(s_r, -(lap + step)), (s_r, -D), (s_r - ret, -D)],
                      -Wr / 2, Wr / 2)
        k = (D - lap - step) / ret                   # taper slope, t per s
        x_ext = s_r - ret - TOOL / max(k, 1e-9)
        r_tools = [g.box(s_back, r_hi + TOOL, -D - TOOL, -lap, -Wr / 2 - TOOL,
                         Wr / 2 + TOOL),
                   g.box(s_r, s_back + TOOL, -D - TOOL, -(lap + step), -Wr / 2 - TOOL,
                         Wr / 2 + TOOL),
                   # the slope on the region's own line, run on below the
                   # underside; the TOOL overlap with the seat box lies
                   # inside the seat
                   prism(g, [(s_r, -(lap + step)), (s_r + TOOL, -(lap + step)),
                             (s_r + TOOL, -D - TOOL), (x_ext, -D - TOOL)],
                         -Wr / 2 - TOOL, Wr / 2 + TOOL)]
        under = [clip(clip(clip(slab, vv, -lap, -1), vv, -D, 1), u, s_back, 1),
                 clip(clip(clip(slab, vv, -(lap + step), -1), vv, -D, 1), u, s_back, -1)]
        under = [s for s in under if s is not None and s.volume() > core.TOL]
        cut_a = core.MemberCut(subs=r_tools, regions=[tail, seat, taper],
                               intrusions=under, add_noun="seat", cut_noun="seat")
        cut_b = core.MemberCut(subs=plate_tools, regions=plate_regions,
                               intrusions=list(plate_regions), add_noun="rafter seat",
                               cut_noun="step lap")
        summary = ("Step lap seat: lap %.1f and step %.1f square to the roof, the "
                   "rafter reduced to %.1f over the plate and back to full depth over "
                   "%.1f" % (lap, step, lap + step, ret))
        return JointResult(self.NAME, conn.kind, (cut_a, cut_b), summary=summary,
                           display=plate_regions,
                           expected={"lap": lap_r.volume(),
                                     "step": step_r.volume() if step_r else 0.0,
                                     "tail": tail.volume(), "seat": seat.volume(),
                                     "taper": taper.volume()},
                           detail={"frame": g, "s_back": s_back, "s_reduce": s_r})


# --------------------------------------------------------- tongue and fork
class TongueFork(JointType):
    NAME = "TongueFork"
    LABEL = "Tongue and fork (bridle at a corner)"
    KINDS = (core.CORNER,)
    ROLES = ("tongue (tenon)", "fork (mortise)")
    USES = ("Tradition", "Thickness", "ThicknessOffset", "Pegs", "PegDiameter",
            "PegDistance", "DrawboreOffset", "PlainPinned")
    TOOLTIP = "Open mortise and tenon over the corner where two members' ends " \
              "overlap: a rafter peak"

    def layout(self, a, b, p, conn):
        from .half_lap import _depth_axis
        if conn.kind != core.CORNER:
            raise ValueError("a tongue and fork joins two member ends at a corner "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        trad = traditions.of(p)
        n = a.x.cross(b.x).normalized()
        a_ax, a_depth, a_dname = _depth_axis(a, n, "the tongue member")
        _b_ax, b_depth, _ = _depth_axis(b, n, "the fork member")
        if n.dot(a_ax) < 0:
            n = -n
        pa = a.start + a.x * conn.ta
        o = pa - n * pa.dot(n)
        ca_, cb_ = a.start.dot(n), b.start.dot(n)
        lo = max(ca_ - a_depth / 2, cb_ - b_depth / 2)
        hi = min(ca_ + a_depth / 2, cb_ + b_depth / 2)
        if hi - lo < core.TOL:
            raise ValueError("the members do not overlap across the joint")
        T = auto(p["Thickness"], trad.get("tenon_thickness", width=hi - lo))
        m = (lo + hi) / 2 + float(p["ThicknessOffset"])
        m0, m1 = m - T / 2, m + T / 2
        if m0 < lo + core.TOL or m1 > hi - core.TOL:
            raise ValueError("a %.1f mm tongue at offset %.1f leaves no fork cheek "
                             "(the members share %.1f mm)" % (T, float(p["ThicknessOffset"]),
                                                              hi - lo))
        a_perp, b_perp = n.cross(a.x), n.cross(b.x)
        wa = a.width if a_dname == "height" else a.height
        wb = b.height if abs(abs(b.z.dot(n)) - 1.0) >= 1e-6 else b.width
        ka, kb = abs(b.x.dot(a_perp)), abs(a.x.dot(b_perp))
        ta, sb = wa / 2 / ka, wb / 2 / kb
        f = core.Frame(o, a.x, b.x, n)
        a_far = sb if conn.a_end else -sb
        b_far = ta if conn.b_end else -ta
        da, db = TOOL / ka, TOOL / kb
        a_lo, a_hi = ca_ - a_depth / 2, ca_ + a_depth / 2
        b_lo, b_hi = cb_ - b_depth / 2, cb_ + b_depth / 2

        s0, s1 = (-sb, sb + da) if a_far > 0 else (-sb - da, sb)
        t0, t1 = (-ta, ta + db) if b_far > 0 else (-ta - db, ta)
        a_regs = [f.box(-sb, sb, -ta, ta, lo, m0), f.box(-sb, sb, -ta, ta, m1, hi)]
        b_reg = f.box(-sb, sb, -ta, ta, m0, m1)
        a_tools = [f.box(s0, s1, -ta - db, ta + db,
                         lo - TOOL if abs(lo - a_lo) < core.TOL else lo, m0),
                   f.box(s0, s1, -ta - db, ta + db, m1,
                         hi + TOOL if abs(hi - a_hi) < core.TOL else hi)]
        b_tool = f.box(-sb - da, sb + da, t0, t1, m0, m1)
        tongue = b_reg
        cut_a = core.MemberCut(end=conn.a_end, subs=a_tools, regions=a_regs,
                               intrusions=list(a_regs), add_noun="tongue",
                               cut_noun="fork cheek seat",
                               end_plane=core.Plane(o + a.x * a_far, b_perp))
        cut_b = core.MemberCut(end=conn.b_end, subs=[b_tool], regions=[b_reg],
                               intrusions=[tongue], add_noun="fork", cut_noun="fork slot",
                               end_plane=core.Plane(o + b.x * b_far, a_perp))
        for mm, cut, label in ((a, cut_a, "tongue"), (b, cut_b, "fork")):
            body = core.member_body(mm, *((None, cut.end_plane) if cut.end
                                          else (cut.end_plane, None)))
            if body.volume() < core.TOL:
                raise ValueError("nothing left of the %s member" % label)
        loose, info = [], {}
        if int(p["Pegs"]) > 0:
            dia = auto(p["PegDiameter"], trad.get("peg_diameter", thickness=T))
            r = dia / 2
            dist = auto(p["PegDistance"], trad.get("bridle_peg_distance", diameter=dia))
            off = 0.0 if p.get("PlainPinned") else float(
                p["DrawboreOffset"] or trad.get("drawbore_offset", diameter=dia))
            # 1 1/2 in. off each shoulder: the tongue's shoulder is the
            # zone's side towards the tongue member's body, the fork's its
            # side towards the fork member's body
            sa, sbn = _sign(a_far), _sign(b_far)
            ps = -sa * sb + sa * dist / kb
            pt = -sbn * ta + sbn * dist / ka
            if abs(ps) > sb - r / kb + core.TOL or abs(pt) > ta - r / ka + core.TOL:
                raise ValueError("a %.1f mm pin %.1f off the shoulders does not fit the "
                                 "joint" % (dia, dist))
            # drawbore: the hole in the tongue up and into its shoulder
            dvec = (a.x * (-sa) + b.x * sbn)
            dvec = dvec * (off / dvec.length) if dvec.length > 1e-9 else dvec
            cpt = f.pt(ps, pt, 0.0)
            cpt = cpt - n * cpt.dot(n)
            cut_b.subs.append(core.Cyl(cpt + n * (b_lo - TOOL), cpt + n * (b_hi + TOOL), r))
            cut_b.regions += [core.Cyl(cpt + n * b_lo, cpt + n * m0, r),
                              core.Cyl(cpt + n * m1, cpt + n * b_hi, r)]
            ct = cpt + dvec
            cut_a.subs.append(core.Cyl(ct + n * (m0 - TOOL), ct + n * (m1 + TOOL), r))
            cut_a.regions.append(core.Cyl(ct + n * m0, ct + n * m1, r))
            cut_a.cut_noun = "fork cheek seat"
            loose.append(core.Cyl(cpt + n * b_lo, cpt + n * b_hi, r))
            info = {"diameter": dia, "distance": dist, "offset": off, "centres": [cpt]}
        area = a.x.cross(b.x).length * (2 * sb) * (2 * ta)
        summary = ("Tongue and fork, tongue %.1f thick (%.1f mm shared depth), %.1f deg "
                   "between the members" % (T, hi - lo, math.degrees(math.acos(
                       min(1.0, abs(a.x.dot(b.x)))))))
        if loose:
            summary += ("; %.1f mm pin %.1f off each shoulder, drawbore %.1f"
                        % (info["diameter"], info["distance"], info["offset"]))
        return JointResult(self.NAME, conn.kind, (cut_a, cut_b), loose=loose,
                           display=[tongue], summary=summary,
                           results={"ActualThickness": T},
                           expected={"zone_area": area, "tongue": area * T,
                                     "cheeks": area * (hi - lo - T), "pegs": info},
                           detail={"frame": f, "bands": (lo, m0, m1, hi)})


# --------------------------------------------------------- drop-in pocket
class DropInPocket(JointType):
    NAME = "DropInPocket"
    LABEL = "Drop-in joist pocket"
    KINDS = (core.END_SIDE,)
    ROLES = ("joist", "sill")
    USES = ("Tradition", "PocketDepth", "PocketReach", "PocketGap", "SeatRelief",
            "SeatReturn")
    TOOLTIP = "Joist end reduced from below and dropped into a pocket open at the " \
              "top of the sill"

    def layout(self, a, b, p, conn):
        if conn is not None and conn.kind != core.END_SIDE:
            raise ValueError("a joist pocket takes the joist's end into the side of "
                             "the sill (these are %s)" % core.KIND_LABELS[conn.kind])
        trad = traditions.of(p)
        c, d, tdir, Ds = _entry(a, b, "joist pocket")
        up = a.z if abs(a.z.z) >= abs(a.y.z) else a.y
        v = up if up.z > 0 else -up
        if abs(v.dot(d)) > 1e-6:
            raise ValueError("the joist must enter the sill level")
        Hj, Wj, _across = _section(a, v, "the joist")
        w = d.cross(v)
        P = auto(p["PocketDepth"], trad.get("pocket_depth", depth=Hj))
        R = auto(p["PocketReach"], trad.get("pocket_reach", depth=Ds))
        gap = auto(p["PocketGap"], trad.get("pocket_gap"))
        relief = auto(p["SeatRelief"], trad.get("seat_relief"))
        ret = auto(p["SeatReturn"], trad.get("seat_return"))
        if P >= Hj - core.TOL:
            raise ValueError("a %.1f deep pocket leaves nothing to reduce on a %.1f "
                             "joist" % (P, Hj))
        if R - gap <= core.TOL or R >= Ds - core.TOL:
            raise ValueError("pocket reach %.1f does not fit the %.1f sill" % (R, Ds))
        f = core.Frame(c, d, v, w)
        y_lo, y_hi = _bounds(core.member_body(b), c, v)
        yb = Hj / 2 - P                       # pocket bottom = joist's reduced underside
        if yb <= y_lo + core.TOL:
            raise ValueError("the pocket runs through the bottom of the sill")
        if yb >= y_hi - core.TOL:
            raise ValueError("the joist's reduced end sits above the sill")
        wb0, wb1 = _post_span(b, c, w)
        if -Wj / 2 < wb0 - core.TOL or Wj / 2 > wb1 + core.TOL:
            raise ValueError("the joist is wider than the sill is long there")
        pocket = f.box(0.0, R, yb, y_hi, -Wj / 2, Wj / 2)
        p_tool = f.box(-TOOL, R, yb, y_hi + TOOL, -Wj / 2, Wj / 2)
        xe = R - gap
        end_plane = core.Plane(f.pt(xe, 0.0, 0.0), d)
        band = f.box(-relief, xe, -Hj / 2, yb, -Wj / 2, Wj / 2)
        tools = [f.box(-relief, xe + TOOL, -Hj / 2 - TOOL, yb, -Wj / 2 - TOOL,
                       Wj / 2 + TOOL)]
        if ret > core.TOL:
            taper = prism(f, [(-relief, yb), (-relief, -Hj / 2),
                              (-relief - ret, -Hj / 2)], -Wj / 2, Wj / 2)
            k = (Hj - P) / ret
            x_ext = -relief - ret - TOOL / max(k, 1e-9)
            # the slope on the region's own line (see StepLap)
            tools.append(prism(f, [(-relief, yb), (-relief + TOOL, yb),
                                   (-relief + TOOL, -Hj / 2 - TOOL),
                                   (x_ext, -Hj / 2 - TOOL)],
                               -Wj / 2 - TOOL, Wj / 2 + TOOL))
        else:
            # a plain L-shaped half lap: the end reduced square to the face
            # (Elliott and Wallas p39); the band's tool runs out of the
            # underside and back past the shoulder line only if relieved
            taper = None
        far = a.start if (conn is None or conn.a_end) else a.end
        if (c - far).dot(tdir) < relief + ret + core.TOL:
            raise ValueError("the joist is too short for its reduced end")
        held = f.box(0.0, xe, yb, min(Hj / 2, y_hi), -Wj / 2, Wj / 2)
        under = f.box(0.0, xe, max(-Hj / 2, y_lo), yb, -Wj / 2, Wj / 2)
        cut_a = core.MemberCut(end=conn.a_end if conn else None, end_plane=end_plane,
                               subs=tools, regions=[band] + ([taper] if taper else []),
                               intrusions=[under],
                               add_noun="joist end", cut_noun="reduced end")
        cut_b = core.MemberCut(subs=[p_tool], regions=[pocket], intrusions=[held],
                               add_noun="joist end", cut_noun="joist pocket")
        if taper is None and relief <= core.TOL:
            summary = ("Half lap pocket %.1f deep, %.1f into the receiving timber; "
                       "joist end lapped to %.1f, square shoulder at the face%s"
                       % (y_hi - yb, R, P, (", %.1f short of the back" % gap)
                          if gap > core.TOL else ""))
        else:
            summary = ("Drop-in pocket %.1f deep, %.1f into the sill; joist end reduced "
                       "to %.1f, %.1f short of the back, run %.1f past the face and back "
                       "to full depth over %.1f" % (y_hi - yb, R, P, gap, relief, ret))
        return JointResult(self.NAME, conn.kind if conn else "", (cut_a, cut_b),
                           display=[pocket], summary=summary,
                           expected={"pocket": pocket.volume(), "held": held.volume(),
                                     "band": band.volume(),
                                     "taper": taper.volume() if taper else 0.0,
                                     "gap": gap * Wj * (min(Hj / 2, y_hi) - yb)},
                           detail={"frame": f, "reduced": yb, "reach": R})
