"""Reciprocal frame roof generator (pure Python, no FreeCAD import): n
beams, each resting its inner end on the next, around a central opening,
after Olga Popovic Larsen, Reciprocal Frame Architecture (Architectural
Press 2008; PDF = printed + 11). Sources and what is chosen:
docs/reciprocal-sources.md.

Geometry (pp37-38, equations 4.1-4.7 after Chilton and Choo 1992): the
beams' centrelines in plan lie on the sides of a regular n-gon inscribed
in the circle of radius ``InnerRadius`` (the intersection points) and run
out to the circle of radius ``OuterRadius`` (the outer supports). With
theta = 360 / n:

    x2 = 2 ri sin(theta / 2)                 plan length between intersections
    x1 = sqrt(ro^2 - (ri cos(theta / 2))^2) - x2 / 2
                                             plan length support to first intersection
    x  = x1 + x2,  h1 = H x1 / x,  h2 = H - h1,  L = sqrt(x^2 + H^2)

Beam i rises from its outer support (centreline at z = 0) through its
first intersection point P_i, where it carries the end of beam i - 1, to
P_i+1, where its own end rests on beam i + 1 (centreline H above the
support, h2 above beam i + 1's centreline there). Worked example p39:
n = 5, ro = 8 m, ri = 2.4 m, H = 2 m gives h2 = 0.615 m. Where h2 is no
more than the beam depth the upper beam is notched on its underside (p38):
a ``Trench`` joint, the supporting beam uncut. Beam depth span / 15 in
the parametric study (p40, Fig 4.3). Each beam is carried at its outer
end by a ring beam or a column (p51): here a post under each outer end,
tenoned into the beam's underside.

``reciprocal_roof(n, values, posts)`` returns members and joints like the
other generators; every coordinate an expression in ``PARAMS``, bound to
the FrameParams sheet by ``features.make_reciprocal_roof``. The number of
beams is fixed when the roof is generated.

Layout: z up, z = 0 at the beams' centreline over the outer supports; the
opening centred on the origin.
"""

import math

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _sum, p
from .square_rule import member_frames as _mf

TRADITION = traditions.TRADA.name

PARAMS = (
    ("OuterRadius", 4500.0, "radius through the outer supports, r(o) (Larsen p37; "
                            "default Fig 4.3's 9 m span)"),
    ("InnerRadius", 2000.0, "radius through the beam intersection points, r(i) (Larsen "
                            "p37; Fig 4.3: S(i) 4 m)"),
    ("Rise", 1360.0, "vertical rise H from the outer supports to the intersection "
                     "points, on the centrelines (Larsen p37; chosen so five beams lie at "
                     "Fig 4.3's 14.2 deg rafter pitch for this span and opening)"),
    ("BeamDepth", 600.0, "beam depth (Larsen p40, Fig 4.3: span / 15, 600 x 120 for "
                         "9 m)"),
    ("BeamWidth", 120.0, "beam width (Fig 4.3)"),
    ("EndOverhang", 150.0, "each beam's inner end runs this far past the far face of "
                           "the beam it rests on, in plan (chosen)"),
    ("Tail", 450.0, "beam tail past the outer support, in plan (chosen)"),
    ("PostHeight", 2400.0, "floor to the beam's underside at the post's axis (chosen)"),
    ("PostWidth", 120.0, "post across the beam (chosen: the beam's width)"),
    ("PostDepth", 200.0, "post along the beam (chosen)"),
    ("PostTenon", 80.0, "post tenon length into the beam (chosen)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def member_frames(members, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return _mf(members, vals)


def geometry(n, values=None):
    """Larsen's equations 4.1-4.7 at these values: dict theta, x1, x2, x,
    h1, h2, L and the rafter pitch in degrees."""
    v = dict(DEFAULTS)
    v.update(values or {})
    ro, ri, H = v["OuterRadius"], v["InnerRadius"], v["Rise"]
    th = 360.0 / n
    x2 = 2 * ri * math.sin(math.radians(th / 2))
    x1 = math.sqrt(ro ** 2 - (ri * math.cos(math.radians(th / 2))) ** 2) - x2 / 2
    x = x1 + x2
    h1 = H * x1 / x
    return {"theta": th, "x1": x1, "x2": x2, "x": x, "h1": h1, "h2": H - h1,
            "L": math.hypot(x, H), "pitch": math.degrees(math.atan2(H, x))}


def exprs(n):
    """Expressions of x1, x2, x (Larsen 4.2-4.4) in the sheet's names."""
    half = 180.0 / n
    x2 = "(2 * %s * %r)" % (p("InnerRadius"), math.sin(math.radians(half)))
    x1 = "(sqrt(%s * %s - (%s * %r) * (%s * %r)) - %s / 2)" % (
        p("OuterRadius"), p("OuterRadius"), p("InnerRadius"), math.cos(math.radians(half)),
        p("InnerRadius"), math.cos(math.radians(half)), x2)
    return x1, x2, "(%s + %s)" % (x1, x2)


def reciprocal_roof(n=5, values=None, posts=True):
    """Members and joints of the roof (see module doc). Returns (members,
    joints, [])."""
    n = int(n)
    if n < 3:
        raise ValueError("a reciprocal frame needs at least three beams (Larsen p51)")
    vals = dict(DEFAULTS)
    vals.update(values or {})
    _check(n, vals)
    x1, x2, x = exprs(n)
    H, D, W = p("Rise"), p("BeamDepth"), p("BeamWidth")
    slope = "(%s / %s)" % (H, x)                         # rise per plan length
    cosa = "(%s / sqrt(%s * %s + %s * %s))" % (x, x, x, H, H)
    th = 360.0 / n
    # in plan the beam crosses the next one at the polygon's exterior angle
    ext = "(%s / (2 * %r) + %s)" % (W, math.sin(math.radians(th)), p("EndOverhang"))
    members, joints = [], []
    for i in range(n):
        phi = math.radians(90.0 + i * th)
        cx, cy = math.cos(phi), math.sin(phi)             # P_i / ri
        ux = math.cos(phi + math.radians(90.0 + th / 2))  # along the chord P_i -> P_i+1
        uy = math.sin(phi + math.radians(90.0 + th / 2))

        def at(s):
            # plan point s along the beam from P_i, and its centreline height
            px = _sum("%r * %s" % (cx, p("InnerRadius")), "%r * (%s)" % (ux, s))
            py = _sum("%r * %s" % (cy, p("InnerRadius")), "%r * (%s)" % (uy, s))
            pz = "%s * (%s + %s)" % (slope, x1, s)
            return px, py, pz

        start = at("-(%s) - %s" % (x1, p("Tail")))
        end = at("%s + %s" % (x2, ext))
        members.append(MemberDef("Beam%d" % (i + 1), start, end, W, D, role="rafter"))
        if posts:
            sx, sy, _sz = at("-(%s)" % x1)
            top = "-(%s) / (2 * %s)" % (D, cosa)
            members.append(MemberDef("Post%d" % (i + 1), (sx, sy, _sum(top, "-" + p("PostHeight"))),
                                     (sx, sy, top), p("PostWidth"), p("PostDepth"),
                                     roll=repr(_post_roll(ux, uy)), role="post"))
    for i in range(n):
        a, b = "Beam%d" % (i + 1), "Beam%d" % ((i + 1) % n + 1)
        joints.append(JointDef("Notch%d" % (i + 1), a, b, {"JointType": "Trench"}))
        if posts:
            joints.append(JointDef("Post%dHead" % (i + 1), "Post%d" % (i + 1), a, {
                "JointType": "MortiseTenon", "Through": False,
                "TenonAlign": "Mortise member axis", "TenonLength": p("PostTenon"),
                # the tenon enters at the pitch off square: keep one peg
                # diameter of timber to the sloping face (TRADA p52)
                "Pegs": 1, "PegDistance": "30 / %s" % cosa}))
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _post_roll(ux, uy):
    """Roll of a vertical member so its depth (height) runs along (ux, uy):
    found on core.member_frame, whose vertical members have z = global X at
    roll 0."""
    best = None
    for sgn in (1.0, -1.0):
        r = sgn * math.degrees(math.atan2(uy, ux))
        f = core.member_frame((0, 0, 0), (0, 0, 1), 1.0, 1.0, r)
        d = abs(f.z.x * ux + f.z.y * uy)
        if best is None or d > best[0]:
            best = (d, r)
    return best[1]


def _check(n, v):
    """Refuse a roof that cannot be built."""
    ro, ri = v["OuterRadius"], v["InnerRadius"]
    if ri <= 0 or ro <= ri:
        raise ValueError("the outer radius must be larger than the inner radius")
    if v["Rise"] <= 0:
        raise ValueError("the rise must be positive (the inner ends above the supports)")
    g = geometry(n, v)
    if g["pitch"] > 60.0:
        raise ValueError("the beams rise at %.1f deg: past 50 to 60 deg a reciprocal frame "
                         "is impractical to build (Larsen p40)" % g["pitch"])
    vert = v["BeamDepth"] / math.cos(math.radians(g["pitch"]))
    if g["h2"] >= vert:
        raise ValueError("the beams do not touch: their centrelines are %.0f mm apart "
                         "at the intersections, more than a beam is deep (%.0f mm "
                         "plumb); deepen the beams, lower the rise or use packing "
                         "pieces (Larsen p39)" % (g["h2"], vert))


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "reciprocal_roof", "geometry", "exprs",
           "member_frames", "evaluate"]
