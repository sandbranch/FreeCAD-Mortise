"""English barn generator (pure Python, no FreeCAD import): the three bay,
side entrance 30 x 40 ft barn of New England and New York, after Jack
Sobon. Sources and what is chosen: docs/barn-sources.md.

- Sobon and Schroeder, Timber Frame Construction (Storey 1984; the EPUB's
  print page markers): a typical 30 x 40 ft barn in three bays of 10, 14
  and 16 ft, the 14 ft threshing floor in the middle with the wagon doors,
  the 10 ft bay for the animals, the 16 ft mow (p22, p33); braces 2 to 4 ft
  each way from the joint (p24); full length plates (p23).
- Sobon, Hand Hewn (Storey 2019, PDF = printed + 1): in about 90 % of the
  English barns he measured an equilateral triangle from the outside
  corners of the sills reaches the peak of the roof frame (p222); a 9/12
  pitch common (p221); girts 3, 4 and 5 ft apart in some barns (p221);
  measurements to the outside (reference) faces (p223).
- Sobon, Historic American Timber Joinery (NCPTT 2004, PDF = printed +
  3): after about 1800 the barn has dropped tie beams (tie below plate)
  and its rafters are carried at midspan by continuous purlin plates
  (p3, Fig 2); the tie beam joined by a wedged dovetail through mortise
  and tenon, dimensioned in a late 1700s 30 x 40 barn in Adams,
  Massachusetts: 9 x 9 posts and tie, 8 x 8 plate, 3 in. tenon in the
  middle of the post, 2 in. dovetail, 1 in. housing, the mortise 3 in.
  over the tie at the outside face, a 5 x 6 door header joining the post
  at the tie's height (p5, Figs 9, 10); housings commonly 1 in. (p3); one
  pin in members up to 6 in. deep, two for 7 to 10 in., three over 10 in.
  (p3, Fig 5).
- Hodgson, Light and Heavy Timber Framing Made Easy (1909, PDF = printed
  + 6): sizes for a 30 x 40 barn: sills 12 x 12, purlin plates 6 x 6,
  purlin posts and small girders 6 x 8 (p189); braces on a 3 ft run, pins
  2 in. from the shoulder (p190); purlin plates under the middle of the
  rafters (p191).

``english_barn(values, roof, peak, sills)`` returns members and joints
like ``square_rule.core_frame``: every coordinate and size an expression in
the parameters (``PARAMS``), bound to the FrameParams sheet by
``features.make_english_barn``.

Layout: x along the building from the west end (bent 1, the mow) to the
east end, y across it from the front wall (the wagon doors face both long
walls in the middle bay), z up from the sill top. Outside faces flush, as
the square rule frame.
"""

import math

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _mul, _sum, p
from .joints.half_lap import _depth_axis
from .square_rule import INCH8, _along, _face, _thick_axis, member_frames as _mf

TRADITION = traditions.AMERICAN.name
IN = core.INCH

ROOFS = ("Purlin plates", "Collars")
PEAKS = ("Equilateral triangle", "Pitch")

PARAMS = (
    ("Bay1", 192 * IN, "west bay, the mow (TFC p22: 16 ft)"),
    ("Bay2", 168 * IN, "middle bay, the threshing floor with the wagon doors (TFC p22, "
                       "p33: 14 ft)"),
    ("Bay3", 120 * IN, "east bay, the animals (TFC p33: 10 ft)"),
    ("Width", 360 * IN, "outside to outside across the building (TFC p33, Hand Hewn "
                        "p221: 30 ft)"),
    ("SillWidth", 12 * IN, "sill section, square (Hodgson p189: 12 x 12)"),
    ("PostSize", 9 * IN, "post section (HATJ p5 Fig 10: 9 x 9)"),
    ("PlateHeight", 168 * IN, "sill top to plate top (chosen: 14 ft; with the "
                              "equilateral peak the pitch comes to about 8 3/4 in 12)"),
    ("PlateWidth", 8 * IN, "plate section, square (HATJ p5 Fig 10: 8 x 8)"),
    ("PlateOverhang", 12 * IN, "plates, purlin plates and the gable rafters past the end "
                               "bents' outside faces (chosen, as the square rule frame)"),
    ("TieDrop", 12 * IN, "plate underside to tie top (HATJ p2: the plate a foot or two "
                         "over the tie; chosen 1 ft)"),
    ("TieSize", 9 * IN, "tie beam section, square (HATJ p5 Fig 10: 9 x 9)"),
    ("TieTenon", 3 * IN, "tie tenon thickness, in the middle of the post (HATJ p5 Fig 10: "
                         "3 in., 3 in. off each face)"),
    ("Dovetail", 2 * IN, "dovetail rise at the tenon's bottom (HATJ p5 Fig 10: 2 in.)"),
    ("WedgeRoom", 3 * IN, "mortise top over the tie at the outside face (HATJ p5 Fig 10: "
                          "3 in.)"),
    ("WedgeFall", 1 * IN, "the mortise top falls this much across the post (HATJ p5 Fig "
                          "10: 3 in. outside, 2 in. inside)"),
    ("Housing", 1 * IN, "housing of ties, girts, braces and headers (HATJ p3: commonly "
                        "1 in.)"),
    ("BraceWidth", 4 * IN, "brace thickness (chosen 4 x 6, as Sobon's shed braces, TFC "
                           "p121; Hodgson p189 4 x 4)"),
    ("BraceDepth", 6 * IN, "brace depth"),
    ("BraceLeg", 36 * IN, "brace leg along each timber to the brace's outer edge "
                          "(Hodgson p190: a 3 ft run; TFC p24: 2 to 4 ft)"),
    ("BraceTenon", 2.875 * IN, "brace, girt, purlin post and collar tenon length (TFC "
                               "p121: 3 in., cut 1/8 under as Beemer p80)"),
    ("GirtWidth", 6 * IN, "girt thickness (Hodgson p189: small girders 6 x 8)"),
    ("GirtDepth", 8 * IN, "girt depth"),
    ("GirtTop1", 36 * IN, "sill top to the lower girts' top (Hand Hewn p221: girts 3, 4 "
                          "and 5 ft apart; chosen 3 ft)"),
    ("GirtTop2", 84 * IN, "sill top to the upper girts' top (3 + 4 ft; the tie 5 ft above "
                          "at the defaults)"),
    ("EndGirtDrop", 12 * IN, "end wall girts this much below the long wall girts, so "
                             "their mortises in a corner post do not meet (chosen, as "
                             "Beemer p104)"),
    ("HeaderWidth", 5 * IN, "door header thickness (HATJ p5 Fig 10: 5 x 6)"),
    ("HeaderDepth", 6 * IN, "door header depth; centred on the tie's height (Fig 10)"),
    ("HeaderTenon", 2.5 * IN, "door header tenon length, not housed (chosen: short of the "
                              "tie's tenon 3 in. in from the post's face, Fig 10)"),
    ("RafterWidth", 5 * IN, "rafter thickness (chosen)"),
    ("RafterDepth", 6 * IN, "rafter depth (chosen)"),
    ("RafterSpacing", 40 * IN, "rafter spacing (chosen; Hand Hewn p221 saw 3, 4 and 5 ft in "
                               "one barn); rounded so the rafters share the length evenly"),
    ("Pitch", 9.0, "roof pitch, rise per 12 run, used when the peak follows the pitch "
                   "(Hand Hewn p221: 9/12 common)"),
    ("RafterTail", 18 * IN, "rafter tail past the plate's outside edge, along the top "
                            "(chosen, as the square rule frame)"),
    ("PurlinWidth", 6 * IN, "purlin plate section, square (Hodgson p189: 6 x 6)"),
    ("PurlinSeat", 1.5 * IN, "rafters notched over the purlin plate: its outer top edge "
                             "this far up into the rafter (chosen)"),
    ("PurlinPostWidth", 6 * IN, "purlin post across the building (Hodgson p189: 6 x 8)"),
    ("PurlinPostDepth", 8 * IN, "purlin post along the building"),
    ("PurlinBraceLeg", 36 * IN, "purlin brace leg (as BraceLeg)"),
    ("CollarDrop", 84 * IN, "collar roof: the collar's top edge this far down the rafter "
                            "top from the peak (chosen)"),
    ("CollarWidth", 4 * IN, "collar thickness (chosen)"),
    ("CollarDepth", 6 * IN, "collar depth"),
    ("StubTenon", 1.875 * IN, "post foot stub tenon length (Beemer p80: 2 in., cut 1/8 "
                              "under)"),
    ("PostTenon", 3.875 * IN, "post top tenon length (Beemer p80: 4 in.)"),
    ("SillTenon", 4.875 * IN, "bent sill tenon length into the long sills (Beemer p90: "
                              "5 in.)"),
    ("Relish", 2 * IN, "relish at sill ends (Beemer p78: 2 in.)"),
    ("Pin", 0.75 * IN, "pin diameter in 1 1/2 in. tenons (Beemer p80: half the tenon)"),
    ("BigPin", 1 * IN, "pin in the tie and sill tenons (HATJ p7 Fig 17: 1 in. pins; "
                       "Hodgson p190: 1 to 1 1/2 in.)"),
    ("PinDistance", 1.5 * IN, "pin centre from the shoulder (HATJ p3 Fig 5: 1 1/2 or 2 "
                              "in.; Beemer p80: 1 1/2 in.)"),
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


def pins(depth):
    """Pins in a tenon of a member this deep (HATJ p3 Fig 5): up to 6 in.
    one, 7 to 10 in. two, over 10 in. three (in between: the nearer)."""
    if depth <= 6.5 * IN:
        return 1
    return 2 if depth <= 10.5 * IN else 3


def length(values=None):
    v = dict(DEFAULTS)
    v.update(values or {})
    return v["Bay1"] + v["Bay2"] + v["Bay3"]


def rafter_count(values=None):
    """Rafter spacings between the end bents (topology)."""
    v = dict(DEFAULTS)
    v.update(values or {})
    return max(1, int(round(length(v) / v["RafterSpacing"])))


def rise_run(peak="Equilateral triangle"):
    """Expression of the roof's rise per unit run (the tangent of the
    pitch). Equilateral: the rafters' top lines meet over the middle at
    Width * sqrt(3) / 2 above the sills' underside (Hand Hewn p222) and pass
    over the plates' outside top edges."""
    if peak == "Pitch":
        return "(%s / 12)" % p("Pitch")
    return "((%s * sqrt(3) / 2 - %s - %s) / (%s / 2))" % (
        p("Width"), p("SillWidth"), p("PlateHeight"), p("Width"))


def english_barn(values=None, roof="Purlin plates", peak="Equilateral triangle",
                 sills=True):
    """Members and joints of the barn (see module doc). Returns (members,
    joints, [])."""
    if roof not in ROOFS:
        raise ValueError("roof must be one of %s" % ", ".join(ROOFS))
    if peak not in PEAKS:
        raise ValueError("peak must be one of %s" % ", ".join(PEAKS))
    vals = dict(DEFAULTS)
    vals.update(values or {})
    r = rise_run(peak)
    _check(vals, roof, frames.evaluate(r, vals))
    n_raft = rafter_count(vals)
    members, joints = [], []
    W = p("Width")
    bays = 3
    L = "(%s)" % _sum(p("Bay1"), p("Bay2"), p("Bay3"))
    k = "sqrt(1 + %s * %s)" % (r, r)
    S, P = p("SillWidth"), p("PostSize")
    X, Y, Z = core.Vec(1, 0, 0), core.Vec(0, 1, 0), core.Vec(0, 0, 1)

    def half(e):
        return "(%s) / 2" % e

    def sides():
        # (name, y of a point d in from the outside face, outward unit)
        return (("S", lambda d: d, -Y), ("N", lambda d: _sum(W, "-(%s)" % d), Y))

    bent_x = [half(P), p("Bay1"), _sum(p("Bay1"), p("Bay2")), _sum(L, "-" + half(P))]
    bent_out = [-X, -X, -X, X]

    def bent_face(i, d):
        x0 = _sum(bent_x[i], "-" + half(P)) if i < bays else _sum(bent_x[i], half(P))
        return _sum(x0, d) if i < bays else _sum(x0, "-(%s)" % d)

    # ---- sills
    z_sill = "-" + half(S)
    if sills:
        for sn, yy, out in sides():
            members.append(MemberDef("LongSill" + sn, ("0", yy(half(S)), z_sill),
                                     (L, yy(half(S)), z_sill), S, S, role="sill"))
        for i in range(bays + 1):
            x = (half(S) if i == 0 else _sum(L, "-" + half(S)) if i == bays
                 else bent_x[i])
            members.append(MemberDef("BentSill%d" % (i + 1), (x, half(S), z_sill),
                                     (x, _sum(W, "-" + half(S)), z_sill), S, S,
                                     role="sill"))

    # ---- plates, posts, ties
    PW = p("PlateWidth")
    z_pb = _sum(p("PlateHeight"), "-" + PW)                       # plate underside
    z_pl = _sum(p("PlateHeight"), "-" + half(PW))
    for sn, yy, out in sides():
        members.append(MemberDef("Plate" + sn, ("-" + p("PlateOverhang"), yy(half(PW)), z_pl),
                                 (_sum(L, p("PlateOverhang")), yy(half(PW)), z_pl), PW, PW,
                                 role="plate"))
        for i in range(bays + 1):
            members.append(MemberDef("Post%d%s" % (i + 1, sn), (bent_x[i], yy(half(P)), "0"),
                                     (bent_x[i], yy(half(P)), z_pb), P, P, role="post"))
    TS = p("TieSize")
    z_tt = _sum(z_pb, "-" + p("TieDrop"))                         # tie top
    z_tb = _sum(z_tt, "-" + TS)                                    # tie underside
    z_tie = _sum(z_tt, "-" + half(TS))
    for i in range(bays + 1):
        x = bent_face(i, half(TS))
        members.append(MemberDef("Tie%d" % (i + 1), (x, half(P), z_tie),
                                 (x, _sum(W, "-" + half(P)), z_tie), TS, TS, role="tie"))
    # middle posts in the end bents, sill to tie
    for i in (0, bays):
        members.append(MemberDef("EndPost%d" % (i + 1), (bent_x[i], half(W), "0"),
                                 (bent_x[i], half(W), z_tb), P, P, role="post"))
    # ---- girts: long walls in the outer bays, end walls between the
    # corner posts and the middle post
    GW, GD = p("GirtWidth"), p("GirtDepth")
    levels = (("L", p("GirtTop1")), ("U", p("GirtTop2")))
    for sn, yy, out in sides():
        for b in (0, 2):
            for lv, top in levels:
                gz = _sum(top, "-" + half(GD))
                members.append(MemberDef("Girt%s%d%s" % (sn, b + 1, lv),
                                         (bent_x[b], yy(half(GW)), gz),
                                         (bent_x[b + 1], yy(half(GW)), gz), GW, GD,
                                         role="girt"))
    for i in (0, bays):
        xg = bent_face(i, half(GW))
        for sn, yy, out in sides():
            for lv, top in levels:
                gz = _sum(top, "-" + p("EndGirtDrop"), "-" + half(GD))
                members.append(MemberDef("EndGirt%d%s%s" % (i + 1, sn, lv),
                                         (xg, yy(half(P)), gz), (xg, half(W), gz), GW, GD,
                                         role="girt"))
    # door headers over the wagon doors, at the tie's height (Fig 10)
    for sn, yy, out in sides():
        members.append(MemberDef("Header" + sn, (bent_x[1], yy(half(p("HeaderWidth"))),
                                                 z_tie),
                                 (bent_x[2], yy(half(p("HeaderWidth"))), z_tie),
                                 p("HeaderWidth"), p("HeaderDepth"), role="girt"))

    # ---- rafters: top through the plate's outside top edge
    RW, D = p("RafterWidth"), p("RafterDepth")
    rafter_x = [_sum("-" + p("PlateOverhang"), half(RW)), half(RW)]
    rafter_x += ["(%d * %s / %d)" % (kk, L, n_raft) for kk in range(1, n_raft)]
    rafter_x += [_sum(L, "-" + half(RW)), _sum(L, p("PlateOverhang"), "-" + half(RW))]
    y_tail = "-(%s / %s)" % (p("RafterTail"), k)

    def top(y):
        return _sum(p("PlateHeight"), "%s * (%s)" % (r, y))

    def axis_pt(y):
        return (_sum(y, "%s * %s / (2 * %s)" % (r, D, k)),
                _sum(top(y), "-(%s) / (2 * %s)" % (D, k)))

    peak_y = half(W)
    z_axis_peak = _sum(top(peak_y), "-(%s) * %s / 2" % (D, k))
    for kk, x in enumerate(rafter_x):
        for sn, yy, out in sides():
            ty, tz = axis_pt(y_tail)
            members.append(MemberDef("Rafter%d%s" % (kk + 1, sn), (x, yy(ty), tz),
                                     (x, peak_y, z_axis_peak), RW, D, role="rafter"))
    collars = []
    if roof == "Collars":
        last = len(rafter_x) - 2
        for kk in range(1, last + 1):
            x = rafter_x[kk]
            z_ce = _sum(top(peak_y), "-(%s) * %s / %s" % (p("CollarDrop"), r, k),
                        "-(%s - %s) / %s" % (D, p("Housing"), k))
            z_c = _sum(z_ce, "-" + half(p("CollarDepth")))
            # where the collar axis meets the rafter underside
            y_c = "((%s) - (%s) + (%s) * %s) / %s" % (z_c, p("PlateHeight"), D, k, r)
            sgn = 1.0 if kk == last else -1.0
            xc = _sum(x, ("" if sgn > 0 else "-") + "(%s - %s) / 2"
                      % (RW, p("CollarWidth")))
            members.append(MemberDef("Collar%d" % (kk + 1), (xc, y_c, z_c),
                                     (xc, _sum(W, "-(%s)" % y_c), z_c), p("CollarWidth"),
                                     p("CollarDepth"), role="collar"))
            collars.append((kk, -sgn * X))
    # ---- purlin plates on purlin posts standing on the ties, under the
    # middle of the rafters (Hodgson p191)
    PU, PPW, PPD = p("PurlinWidth"), p("PurlinPostWidth"), p("PurlinPostDepth")
    if roof == "Purlin plates":
        y_pc = half(half(W))
        y_o = _sum(y_pc, "-" + half(PU))
        z_put = _sum(top(y_o), "-(%s) * %s" % (D, k), p("PurlinSeat"))   # purlin top
        z_pub = _sum(z_put, "-" + PU)
        for sn, yy, out in sides():
            members.append(MemberDef("Purlin" + sn, ("-" + p("PlateOverhang"), yy(y_pc),
                                                     _sum(z_put, "-" + half(PU))),
                                     (_sum(L, p("PlateOverhang")), yy(y_pc),
                                      _sum(z_put, "-" + half(PU))), PU, PU, role="purlin"))
            for i in range(bays + 1):
                x = bent_face(i, half(TS))
                members.append(MemberDef("PurlinPost%d%s" % (i + 1, sn), (x, yy(y_pc), z_tt),
                                         (x, yy(y_pc), z_pub), PPW, PPD, role="purlinpost"))

    # ---- braces: the brace's outer edge runs from BraceLeg below the
    # corner to BraceLeg along the other timber, the corner taken on the
    # housing bottoms (as the square rule frame)
    H = p("Housing")

    def leg(name):
        return "(%s - %s / 2 * sqrt(2))" % (p(name), p("BraceDepth"))

    lg = leg("BraceLeg")
    for sn, yy, out in sides():
        yb = yy(half(p("BraceWidth")))
        for i, dirn in ((0, 1), (1, -1), (2, 1), (3, -1)):
            face = (_sum(bent_x[i], half(P), "-" + H) if dirn > 0
                    else _sum(bent_x[i], "-" + half(P), H))
            x2 = _sum(face, lg) if dirn > 0 else _sum(face, "-" + lg)
            zc = _sum(z_pb, H)
            members.append(MemberDef("WallBrace%d%s" % (i + 1, sn),
                                     (face, yb, _sum(zc, "-" + lg)), (x2, yb, zc),
                                     p("BraceWidth"), p("BraceDepth"), role="brace"))
    for i in range(bays + 1):
        xb = bent_face(i, half(p("BraceWidth")))
        zc = _sum(z_tb, H)
        for sn, yy, out in sides():
            face = yy(_sum(P, "-" + H))
            members.append(MemberDef("TieBrace%d%s" % (i + 1, sn),
                                     (xb, face, _sum(zc, "-" + lg)),
                                     (xb, yy(_sum(P, "-" + H, lg)), zc),
                                     p("BraceWidth"), p("BraceDepth"), role="brace"))
        if i in (0, bays):
            for sn, dy in (("S", -1), ("N", 1)):
                face = _sum(half(W), ("" if dy > 0 else "-") + "(%s / 2 - %s)" % (P, H))
                y2 = _sum(face, ("" if dy > 0 else "-") + lg)
                members.append(MemberDef("EndBrace%d%s" % (i + 1, sn),
                                         (xb, face, _sum(zc, "-" + lg)), (xb, y2, zc),
                                         p("BraceWidth"), p("BraceDepth"), role="brace"))
    if roof == "Purlin plates":
        plg = leg("PurlinBraceLeg")
        for sn, yy, out in sides():
            for i in range(bays + 1):
                xp = bent_face(i, half(TS))
                for tag, dirn in (("E", 1), ("W", -1)):
                    if (i == 0 and dirn < 0) or (i == bays and dirn > 0):
                        continue
                    face = _sum(xp, ("" if dirn > 0 else "-") + "(%s / 2 - %s)" % (PPD, H))
                    x2 = _sum(face, ("" if dirn > 0 else "-") + plg)
                    zc = _sum(z_pub, H)
                    members.append(MemberDef("PurlinBrace%d%s%s" % (i + 1, sn, tag),
                                             (face, yy(y_pc), _sum(zc, "-" + plg)),
                                             (x2, yy(y_pc), zc), p("BraceWidth"),
                                             p("BraceDepth"), role="brace"))

    # ------------------------------------------------------------ joints
    fr = member_frames(members, vals)
    pin = p("Pin")
    pdist = _sum(H, p("PinDistance"))

    def mt(**kw):
        d = {"JointType": "MortiseTenon", "Through": False,
             "MortiseClearance": INCH8, "Pegs": 0}
        d.update(kw)
        return d

    def pinned(depth_name, housed=True, **kw):
        n = pins(vals[depth_name])
        return dict(Pegs=n, PegDiameter=pin, PegDistance=pdist if housed
                    else p("PinDistance"), **kw)

    # sills: bent sills tenoned flat into the long sills, centred in depth
    if sills:
        for i in range(bays + 1):
            sill = "BentSill%d" % (i + 1)
            f = fr[sill]
            for sn, yy, out in sides():
                kw = dict(TenonAlign="Mortise member axis", Thickness="%s" % (1.5 * IN),
                          TenonLength=p("SillTenon"), ShoulderDepth=H, Pegs=1,
                          PegDiameter=p("BigPin"), PegDistance=pdist)
                if i in (0, bays):
                    inx = -bent_out[i]
                    kw.update(TenonWidth=_sum(S, "-" + p("Relish")),
                              WidthOffset="%s * %s / 2" % (_along_z(f, inx, X),
                                                           p("Relish")))
                joints.append(JointDef("%s%s" % (sill, sn), sill, "LongSill" + sn, mt(**kw)))
    # posts
    for sn, yy, out in sides():
        for i in range(bays + 1):
            post = "Post%d%s" % (i + 1, sn)
            f = fr[post]
            if sills:
                foot = mt(TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                          TenonLength=p("StubTenon"))
                if i in (0, bays):
                    inx = -bent_out[i]
                    foot.update(TenonWidth=_sum(P, "-" + p("Relish")),
                                WidthOffset="%s * %s / 2" % (_along_z(f, inx, X),
                                                             p("Relish")))
                joints.append(JointDef(post + "Foot", post, "LongSill" + sn, foot))
            joints.append(JointDef(post + "Head", post, "Plate" + sn, mt(
                TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                TenonLength=p("PostTenon"), **pinned("PostSize", False))))
    for i in (0, bays):
        ep = "EndPost%d" % (i + 1)
        f = fr[ep]
        if sills:
            joints.append(JointDef(ep + "Foot", ep, "BentSill%d" % (i + 1), mt(
                TenonAlign="Mortise member axis", TenonFace=_face(f, bent_out[i], Y),
                TenonLength=p("StubTenon"))))
        joints.append(JointDef(ep + "Head", ep, "Tie%d" % (i + 1), mt(
            TenonAlign="Mortise member axis", TenonLength=p("BraceTenon"), ShoulderDepth=H,
            **pinned("PostSize"))))
    # tie beams: wedged dovetail through the posts (Adams barn, Fig 10)
    for i in range(bays + 1):
        tie = "Tie%d" % (i + 1)
        for sn, yy, out in sides():
            joints.append(JointDef("%s%s" % (tie, sn), tie, "Post%d%s" % (i + 1, sn), {
                "JointType": "WedgedHalfDovetail", "Thickness": p("TieTenon"),
                "DiminishDepth": H, "DovetailFlare": p("Dovetail"),
                "WedgeRoom": p("WedgeRoom"),
                "WedgeSlope": "%s / %s" % (P, p("WedgeFall")), "Pegs": 1,
                "PegDiameter": p("BigPin")}))

    def brace(nm, a, b, inside, normal, **kw):
        # barefaced on the brace's inside face, housed both ends
        T = "%s" % (1.5 * IN)
        ax = _thick_axis(fr[a], normal)
        off = "%s * (%s - %s) / 2" % (1.0 if ax.dot(inside) > 0 else -1.0,
                                       p("BraceWidth"), T)
        d = {"JointType": "CompoundBrace", "Thickness": T, "ThicknessOffset": off,
             "TenonDepth": p("BraceTenon"), "ShoulderDepth": H,
             "MortiseClearance": INCH8, "Pegs": 1, "PegDiameter": pin}
        d.update(kw)
        joints.append(JointDef(nm, a, b, d))

    for sn, yy, out in sides():
        for i in range(bays + 1):
            nm = "WallBrace%d%s" % (i + 1, sn)
            brace(nm + "Foot", nm, "Post%d%s" % (i + 1, sn), -out, Y)
            brace(nm + "Head", nm, "Plate" + sn, -out, Y)
    for i in range(bays + 1):
        tie = "Tie%d" % (i + 1)
        inside = -bent_out[i]
        for sn, yy, out in sides():
            nm = "TieBrace%d%s" % (i + 1, sn)
            brace(nm + "Foot", nm, "Post%d%s" % (i + 1, sn), inside, X)
            brace(nm + "Head", nm, tie, inside, X)
            if i in (0, bays):
                nm = "EndBrace%d%s" % (i + 1, sn)
                brace(nm + "Foot", nm, "EndPost%d" % (i + 1), inside, X)
                brace(nm + "Head", nm, tie, inside, X)
    # girts and headers: housed, tenons centred, pinned by depth
    def girt(nm, a, b, depth_name, tl=None, housed=True):
        kw = pinned(depth_name)
        if not housed:
            # the door header (Fig 10 pins it from outside; a pin through
            # the whole post would cross the tie's housing: left unpinned)
            kw["Pegs"] = 0
        joints.append(JointDef(nm, a, b, mt(TenonLength=tl or p("BraceTenon"),
                                            ShoulderDepth=H if housed else "0", **kw)))

    for sn, yy, out in sides():
        for b in (0, 2):
            for lv, _t in levels:
                g = "Girt%s%d%s" % (sn, b + 1, lv)
                girt(g + "W", g, "Post%d%s" % (b + 1, sn), "GirtDepth")
                girt(g + "E", g, "Post%d%s" % (b + 2, sn), "GirtDepth")
        hd = "Header" + sn
        girt(hd + "W", hd, "Post2" + sn, "HeaderDepth", p("HeaderTenon"), False)
        girt(hd + "E", hd, "Post3" + sn, "HeaderDepth", p("HeaderTenon"), False)
    for i in (0, bays):
        for sn, yy, out in sides():
            for lv, _t in levels:
                g = "EndGirt%d%s%s" % (i + 1, sn, lv)
                girt(g + "Post", g, "Post%d%s" % (i + 1, sn), "GirtDepth")
                girt(g + "Mid", g, "EndPost%d" % (i + 1), "GirtDepth")
    # rafters: step lap on the plates, tongue and fork at the peak
    T = "%s" % (1.5 * IN)
    for kk in range(len(rafter_x)):
        a, b = "Rafter%dS" % (kk + 1), "Rafter%dN" % (kk + 1)
        for nm, sn in ((a, "S"), (b, "N")):
            joints.append(JointDef(nm + "Seat", nm, "Plate" + sn, {"JointType": "StepLap"}))
            if roof == "Purlin plates":
                joints.append(JointDef(nm + "Purlin", nm, "Purlin" + sn,
                                       {"JointType": "Birdsmouth"}))
        n = fr[a].x.cross(fr[b].x).normalized()
        a_ax = _depth_axis(fr[a], n, "rafter")[0]
        if n.dot(a_ax) < 0:
            n = -n
        s = 1.0 if n.dot(-X) > 0 else -1.0
        joints.append(JointDef("Peak%d" % (kk + 1), a, b, {
            "JointType": "TongueFork", "Thickness": T, "Pegs": 1, "PegDiameter": pin,
            "ThicknessOffset": "%s * (%s / 2 - %s - %s / 2)" % (s, RW, 1.5 * IN, T)}))
    for kk, inside in collars:
        c = "Collar%d" % (kk + 1)
        brace(c + "S", c, "Rafter%dS" % (kk + 1), inside, X)
        brace(c + "N", c, "Rafter%dN" % (kk + 1), inside, X)
    if roof == "Purlin plates":
        for sn, yy, out in sides():
            for i in range(bays + 1):
                pp = "PurlinPost%d%s" % (i + 1, sn)
                joints.append(JointDef(pp + "Foot", pp, "Tie%d" % (i + 1), mt(
                    TenonAlign="Mortise member axis", TenonLength=p("BraceTenon"),
                    **pinned("PurlinPostDepth", False))))
                joints.append(JointDef(pp + "Head", pp, "Purlin" + sn, mt(
                    TenonAlign="Mortise member axis", TenonLength=p("BraceTenon"),
                    **pinned("PurlinPostDepth", False))))
                for tag, dirn in (("E", X), ("W", -X)):
                    nm = "PurlinBrace%d%s%s" % (i + 1, sn, tag)
                    if nm not in fr:
                        continue
                    brace(nm + "Foot", nm, pp, Y, Y)
                    brace(nm + "Head", nm, "Purlin" + sn, Y, Y)
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _along_z(frame, v, mx=None):
    from .square_rule import _along_z as az
    return az(frame, v, mx)


def _check(v, roof, rr):
    """Refuse a barn that cannot be built."""
    if rr <= 0.05:
        raise ValueError("the roof comes out flat or inverted (rise %.2f per unit run): "
                         "lower PlateHeight or raise the Pitch" % rr)
    if v["TieDrop"] < v["WedgeRoom"] + 1.0:
        raise ValueError("the tie's wedge needs room under the plate: TieDrop at least "
                         "%.0f" % (v["WedgeRoom"] + 1.0))
    if v["GirtTop2"] - v["GirtDepth"] <= v["GirtTop1"]:
        raise ValueError("the upper girts must sit above the lower ones")
    tie_bottom = v["PlateHeight"] - v["PlateWidth"] - v["TieDrop"] - v["TieSize"]
    if v["GirtTop2"] >= tie_bottom - v["BraceLeg"]:
        raise ValueError("the upper girts must stay under the tie braces: GirtTop2 under "
                         "%.0f" % (tie_bottom - v["BraceLeg"]))
    room = (v["PostSize"] - v["TieTenon"]) / 2 - INCH8
    if v["HeaderTenon"] >= room:
        raise ValueError("the door header's tenon would reach the tie's mortise: "
                         "HeaderTenon under %.1f" % room)
    for b in ("Bay1", "Bay3"):
        if v[b] - v["PostSize"] < 2 * v["BraceLeg"] + 1.0:
            raise ValueError("%s is too short for two wall braces of %.0f legs"
                             % (b, v["BraceLeg"]))
    if roof == "Purlin plates":
        if v["PurlinPostWidth"] > v["PurlinWidth"] + 1e-6:
            raise ValueError("the purlin post must not be wider than the purlin plate")


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "ROOFS", "PEAKS", "english_barn",
           "member_frames", "evaluate", "pins", "rafter_count", "rise_run"]
