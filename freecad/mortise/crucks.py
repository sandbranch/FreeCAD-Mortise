"""Cruck frame generator (pure Python, no FreeCAD import): pathway step 4,
piece 18. Sources, types, apex forms and every dimension's basis are in
docs/cruck-sources.md; the short version is below.

``cruck_frame(bays, cruck, apex, plates, braces, roof, values, sills,
arch)`` returns members
and joints like ``frames.box_frame``: every coordinate and size an
expression in the parameters (``PARAMS``), bound to the FrameParams sheet
by ``features.make_cruck_frame``, so the frame stays parametric (A3:
joints read Member parameters only).

What a truss is (Charles in Alcock, Cruck Construction 1981, pp24-27): two
blades, mirror halves of one curved tree (Law p4, Charles p26), a cross
beam (tie) half lapped across them and pegged with up to four pegs,
staggered (p25), a collar likewise, purlins in trenches cut out of the
blades' backs, wall plates on the projecting ends of the tie (p25) or on
spurs from the blades' backs (HER thesaurus; Alcock and Woodward,
Bedfordshire, pp55, 62), wind braces between blades and purlins (p25), the
ridge in the apex. The trusses are linked by the plates, purlins and
ridge, scarfed just past a truss when longer than MaxPieceLength (p25:
scarfs at or just beyond each truss); common rafters between the trusses
lie on the purlins and are birdsmouthed over the plates and the ridge
(as the principal roof, frames.py).

Blade shape: a cruck blade member (core.CRUCK): a straight foot leg from
the foot to the elbow, a circular bend of BendRadius, a straight head leg
to the apex (Alcock p97 blade form E, elbowed; Charles p26: the elbow at
wall-head level). Joints sit on the straight legs (core.plan_cuts refuses
one on the bend).

cruck (Alcock pp2-4):
- "Full": blades from the ground (FootLevel) to the apex;
- "Raised": the same with the feet raised on a wall (FootLevel, default
  RaisedFootLevel when not given);
- "Base": blades rise to a tie beam at BaseTieLevel and stop there, tenoned
  into its underside; principal rafters on the line of the blades' head
  legs, tenoned into the tie's top, carry on to the apex (a base cruck
  with a collar truss above, Alcock p4, TRADA Fig 5.12). Plates on spurs.

apex (Alcock Fig 49, p95-97):
- "Crossed" (D): the blades (or principals) half lapped where they cross,
  running on past the crossing, the ridge seated in the fork (Charles p25);
- "Saddle" (C): blades end under a level saddle, tenoned into it, the
  ridge housed in the saddle's top;
- "Yoke" (H): a yoke half lapped across both blades, the blades rising
  past it on either side of the ridge, which sits housed in the yoke;
- "Butted" (A, B): the blades butt on the vertical centre plane, an apex
  tie (collar) half lapped across both just under the apex, a diagonal
  ridge housed in the blade tips.

sills (Charles in Alcock p26: trusses reared onto sill-beams so the feet
are level and securely tenoned against spreading; Addyman in Alcock p38:
with timber-framed walls the blades rest on sill-beams; Mercer via Alcock
p3: a blade may rise from a timber sill or a low stone base): a sill beam
under each row of blade feet, its top at FootLevel, the blade foot
tenoned into it (blind, one drawbored peg, the tenon's long side along the
sill), scarfed like the plates. Without sills the feet stand on padstones
(not modelled; Addyman p38: padstones in northern England).

arch (open trusses only, plates on spurs; Charles p26: blades and braces
joined by multi-pegged mortise and tenons continuous from the brace foot
to the centre of the cross beam, "the perfect open arched-truss"; Sobon,
Hand Hewn p70): "Curved" or "Straight" arch braces from each blade's
foot leg (ArchFoot) to the collar's underside, ArchGap clear of its
centre, a pegged brace tenon at each end; "None" by default.

The ridge's top reaches the common rafters (RidgeBirdsmouth into them),
so for the saddle and the yoke the ridge's depth follows from where the
apex sits (they need a deep ridge: the blades must stop before their inner
faces meet; see docs/cruck-sources.md).

Coordinates: length along +X, trusses at x = i * BayLength, span along +Y
with the blade feet at y = 0 (side A) and y = Span (side B), Z up.
"""

import math

from . import core, traditions
from .frames import (JointDef, MemberDef, SHEET, _mul, _sum, p, WIND_BOW_FACE)
from . import frames

PARAMS = (
    ("BayLength", 4200.0, "truss centres along the length (chosen)"),
    ("Span", 5000.0, "blade feet across the building, axis to axis (Alcock p58: "
                     "houses 4.9-5.5 m inside; chosen)"),
    ("ApexHeight", 5600.0, "where the blades' head-leg axes meet, above the ground "
                           "(Alcock p58: about as high as wide; chosen)"),
    ("FootLevel", 0.0, "blade feet above the ground (a raised cruck stands on a wall)"),
    ("RaisedFootLevel", 1200.0, "raised cruck: FootLevel when not given (chosen)"),
    ("ElbowRise", 2500.0, "the elbow (where the blade's straight legs meet) above the "
                          "foot (Charles p26: at wall-head level; chosen)"),
    ("ElbowInset", 250.0, "the elbow inside the foot, across the building (chosen)"),
    ("BendRadius", 1200.0, "radius of the blade's bend at the elbow, at the axis "
                           "(chosen)"),
    ("BladeWidth", 200.0, "blade thickness, along the building (chosen)"),
    ("BladeDepth", 300.0, "blade depth at the foot, in the truss (Alcock p58: "
                          "0.28-0.38 m across; chosen)"),
    ("BladeHeadDepth", 220.0, "blade depth along the head leg: the blade tapers "
                              "through the bend (Sobon, Hand Hewn p70: tapered "
                              "blades; the tree narrows from butt to top; amount "
                              "chosen). Equal to BladeDepth: no taper"),
    ("TieWidth", 200.0, "tie beam thickness"),
    ("TieHeight", 250.0, "tie beam depth"),
    ("TieBeyondPlate", 50.0, "tie beam past the wall plate's outer face"),
    ("BaseTieLevel", 3500.0, "base cruck: tie beam centre above the ground"),
    ("TieOverhang", 150.0, "base cruck: tie beam past the blades' backs"),
    ("PlateWidth", 200.0, "wall plate width"),
    ("PlateHeight", 200.0, "wall plate height"),
    ("PlateOutset", 350.0, "wall plate centre outside the blade feet's axis"),
    ("PlateDrop", 50.0, "wall plate let down over the tie end or spur (cog depth)"),
    ("PlateOverhang", 300.0, "plates, purlins, ridge and sills past the end trusses"),
    ("SillWidth", 350.0, "sill width, across the wall (room for the leaning blade "
                         "foot; chosen)"),
    ("SillHeight", 200.0, "sill height (chosen)"),
    ("SillPegDistance", 40.0, "blade foot peg centre above the sill top (one peg "
                              "diameter of timber over a 19 mm peg's hole, TRADA "
                              "p52; chosen)"),
    ("SpurWidth", 150.0, "spur thickness"),
    ("SpurHeight", 150.0, "spur depth"),
    ("SpurBeyondPlate", 50.0, "spur past the wall plate's outer face"),
    ("CollarLevel", 0.6, "collar along the head leg, elbow 0 to apex 1"),
    ("CollarWidth", 150.0, "collar thickness"),
    ("CollarDepth", 200.0, "collar depth"),
    ("CollarOverhang", 50.0, "collar and apex tie past the blades' backs"),
    ("ArchFoot", 0.4, "arch brace foot on the blade's inner face, along the foot "
                       "leg, foot 0 to elbow 1 (chosen: low enough for a raised cruck's short "
                      "foot leg)"),
    ("ArchGap", 50.0, "clear gap on the collar's underside between its centre and "
                      "each arch brace (chosen; Charles p26: the braces run on to "
                      "the centre)"),
    ("ArchBraceWidth", 150.0, "arch brace thickness (chosen)"),
    ("ArchBraceDepth", 200.0, "arch brace depth (chosen)"),
    ("ArchBraceRise", 120.0, "curved arch braces: bow into the corner (chosen)"),
    ("ArchStraightEnds", 400.0, "curved arch braces: straight length at each end "
                                "(chosen: shorter ones put the collar shoulder on "
                                "the curve for deeper braces or a bigger rise)"),
    ("PurlinLevel", 0.4, "purlin along the head leg, elbow 0 to apex 1"),
    ("PurlinWidth", 150.0, "purlin width, along the slope"),
    ("PurlinDepth", 175.0, "purlin depth, square to the slope"),
    ("PurlinTrench", 100.0, "purlin let into the blade's back (Charles p25: in "
                            "trenches cut out of the blades); also the wind brace "
                            "thickness"),
    ("RidgeWidth", 150.0, "ridge width (the diagonal ridge of a butted apex: its side)"),
    ("RidgeDepth", 130.0, "crossed apex: ridge depth (chosen: its seat in the "
                         "tapered heads stays under half their depth)"),
    ("RidgeBirdsmouth", 30.0, "common rafters notched over the ridge's top edge"),
    ("RidgeSeat", 30.0, "saddle and yoke: ridge let into their top"),
    ("ApexReach", 40.0, "crossed apex: blade tips past the ridge's far side"),
    ("SaddleDrop", 150.0, "saddle underside below where the blades' inner faces would "
                          "meet (deep enough that the two head tenons clear; chosen)"),
    ("SaddleWidth", 200.0, "saddle thickness"),
    ("SaddleHeight", 200.0, "saddle depth"),
    ("SaddleOverhang", 100.0, "saddle past the blades' backs"),
    ("YokeGap", 15.0, "yoke apex: ridge clear of the blade tips each side"),
    ("YokeDrop", 120.0, "yoke apex: yoke top below the blade tips' inner corners"),
    ("YokeWidth", 150.0, "yoke thickness"),
    ("YokeHeight", 200.0, "yoke depth"),
    ("ApexTieDrop", 600.0, "butted apex: apex tie centre below the apex"),
    ("ApexTieWidth", 150.0, "butted apex: apex tie thickness"),
    ("ApexTieDepth", 150.0, "butted apex: apex tie depth"),
    ("PrincipalDepth", 300.0, "base cruck: principal rafter depth (its back on the "
                              "blades' back line)"),
    ("RafterWidth", 100.0, "common rafter width"),
    ("RafterDepth", 150.0, "common rafter depth"),
    ("RafterSpacing", 600.0, "largest common rafter spacing along the length"),
    ("BirdsmouthDepth", 45.0, "common rafter underside below the plate's outer top edge"),
    ("RafterOverhang", 300.0, "eaves: rafter beyond the plate's outer face, level"),
    ("WindBraceDepth", 150.0, "wind brace depth, in the roof slope"),
    ("WindBraceReach", 900.0, "wind brace head along the purlin from the blade face"),
    ("WindBraceDrop", 700.0, "wind brace foot down the blade from the purlin"),
    ("WindBraceRise", 50.0, "curved wind braces: how far the brace bows into the corner"),
    ("BraceStraightEnds", 0.0, "curved wind braces: straight length at each end "
                               "(0 = auto)"),
    ("MaxPieceLength", 6000.0, "longest plate, purlin or ridge piece before a scarf "
                               "(TRADA p17)"),
    ("ScarfGap", 20.0, "clear distance from a scarf to the truss"),
    ("ScarfLength", 500.0, "bridle scarf length"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}
CRUCKS = ("Full", "Raised", "Base")
APEXES = ("Crossed", "Saddle", "Yoke", "Butted")
PLATES = ("Tie ends", "Spurs")
BRACES = ("Straight", "Curved", "None")
ARCHES = ("None", "Curved", "Straight")
ROOFS = ("Common rafters", "None")
BASE_LEVELS = {"PurlinLevel": 0.6, "CollarLevel": 0.8, "WindBraceDrop": 450.0,
               "WindBraceReach": 900.0, "BraceStraightEnds": 250.0}
LAP_PEGS = 2        # Charles p25: up to four; two chosen
# Every joint a cruck frame makes records this tradition: the defaults above
# were tuned and checked against it (zero conflicts and warnings). The
# Placeholder tradition (pre-tradition files) gives 2 in. pegs that do not
# fit these sizes. A joint can still be switched afterwards.
TRADITION = traditions.TRADA.name
ROLE = "cruck"


def values_for(cruck, values=None):
    """Full parameter values for a frame of this cruck type: the defaults,
    a raised cruck's FootLevel, then the caller's values."""
    vals = dict(DEFAULTS)
    given = values or {}
    if cruck == "Raised" and "FootLevel" not in given:
        # the feet on a wall; the elbow stays where a full cruck has it
        vals["FootLevel"] = vals["RaisedFootLevel"]
        if "ElbowRise" not in given:
            vals["ElbowRise"] = DEFAULTS["ElbowRise"] - vals["FootLevel"]
    if cruck == "Base":
        # purlins and collar on the principals above the high tie
        vals.update(BASE_LEVELS)
    vals.update(given)
    return vals


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


class _G:
    """Expression geometry of the truss (side A; ``my`` mirrors a y to
    side B)."""

    def __init__(self, upper_depth="BladeHeadDepth"):
        S = p("Span")
        self.half = "(%s / 2)" % S
        self.ky = p("ElbowInset")
        self.kz = _sum(p("FootLevel"), p("ElbowRise"))
        self.fz = p("FootLevel")
        self.dy = "(%s - %s)" % (self.half, self.ky)
        self.dz = "(%s - (%s))" % (p("ApexHeight"), self.kz)
        self.tn = "(%s / %s)" % (self.dz, self.dy)                # tan(pitch)
        self.pitch = "atan(%s)" % self.tn
        self.s = "sin(%s)" % self.pitch
        self.c = "cos(%s)" % self.pitch
        self.g = "(%s - %s)" % (p("PurlinDepth"), p("PurlinTrench"))
        # half depth of what carries the roof on the head-leg line: the
        # blades' head legs, or a base cruck's principals
        self.hd = "(%s / 2)" % p(upper_depth)
        self.fd = "(%s / 2)" % p("BladeDepth")          # foot leg

    def my(self, y):
        return _sum(p("Span"), "-(%s)" % y)

    def head_z(self, y):
        """Head-leg axis height at y."""
        return _sum(self.kz, "((%s) - %s) * %s" % (y, self.ky, self.tn))

    def head_y(self, z):
        return _sum(self.ky, "((%s) - (%s)) / %s" % (z, self.kz, self.tn))

    def foot_y(self, z):
        """Foot-leg axis y at height z (the foot at y = 0)."""
        return "%s * ((%s) - %s) / %s" % (self.ky, z, self.fz, p("ElbowRise"))

    def rafter_z(self, y):
        """Common rafters' underside at y: the head leg's back moved out by
        the purlins' projection (PurlinDepth - PurlinTrench)."""
        return _sum(self.kz, "(%s + %s + ((%s) - %s) * %s) / %s"
                    % (self.hd, self.g, y, self.ky, self.s, self.c))

    def back_y(self, z):
        """Head leg's back (outer face) at height z."""
        return _sum(self.head_y(z), "-%s / %s" % (self.hd, self.s))

    def along(self, frac):
        """Point of the head-leg axis, elbow 0 to apex 1."""
        return (_sum(self.ky, "(%s) * %s" % (frac, self.dy)),
                _sum(self.kz, "(%s) * %s" % (frac, self.dz)))


def _pieces(vals, bays, gap_e, gap_v):
    """Split x values (expressions and values) of a longitudinal member so
    no piece is longer than MaxPieceLength, each split just past a truss
    (Charles p25: scarfs at or just beyond each truss)."""
    lo_v, hi_v = -vals["PlateOverhang"], bays * vals["BayLength"] + vals["PlateOverhang"]
    posts = [(i, i * vals["BayLength"]) for i in range(bays + 1)]
    splits = frames._pieces(lo_v, hi_v, posts, vals, gap_v)
    xs = ["-" + p("PlateOverhang")] + [_sum(_mul(i, p("BayLength")), gap_e)
                                       for i, _x in splits] \
        + [_sum(_mul(bays, p("BayLength")), p("PlateOverhang"))]
    xv = [lo_v] + [x for _i, x in splits] + [hi_v]
    return xs, xv


def cruck_frame(bays=1, cruck="Full", apex="Crossed", plates="Tie ends",
                braces="Straight", roof="Common rafters", values=None, sills=True,
                arch="None"):
    """Members and joints of a cruck frame (see module doc). Returns
    (members, joints, [])."""
    if int(bays) < 1:
        raise ValueError("a frame needs at least one bay")
    for v, allowed, what in ((cruck, CRUCKS, "cruck"), (apex, APEXES, "apex"),
                             (plates, PLATES, "plates"), (braces, BRACES, "braces"),
                             (roof, ROOFS, "roof"), (arch, ARCHES, "arch")):
        if v not in allowed:
            raise ValueError("%s must be one of %s" % (what, ", ".join(allowed)))
    if arch != "None" and (cruck == "Base" or plates != "Spurs"):
        raise ValueError("arch braces belong to an open truss (Charles p26, the open "
                         "arched truss): put the plates on spurs, on a full or raised "
                         "cruck")
    if cruck == "Base" and plates != "Spurs":
        raise ValueError("a base cruck stops at a high tie beam: put the wall plates "
                         "on spurs")
    bays = int(bays)
    vals = values_for(cruck, values)
    G = _G("PrincipalDepth" if cruck == "Base" else "BladeHeadDepth")
    if apex == "Butted" and frames.evaluate(G.tn, vals) < 1.0 - 1e-9:
        raise ValueError("a butted apex with a diagonal ridge needs a roof pitch over "
                         "45 deg (raise ApexHeight or the elbow)")
    members, joints = [], []
    lap = {"JointType": "HalfLap", "Pegs": LAP_PEGS}
    seat = {"JointType": "Trench", "SeatInLap": True}
    housing = {"JointType": "Trench"}
    scarf = {"JointType": "BridleScarf", "ScarfLength": p("ScarfLength"), "Pegs": 2}

    # ---- wall plate and what it sits on, from the rafter plane
    y_pc = "-" + p("PlateOutset")
    y_po = _sum(y_pc, "-%s / 2" % p("PlateWidth"))
    z_pt = _sum(G.rafter_z(y_po), p("BirdsmouthDepth"))           # plate top
    z_pc = _sum(z_pt, "-%s / 2" % p("PlateHeight"))
    z_under = _sum(z_pt, "-" + p("PlateHeight"), p("PlateDrop"))   # tie / spur top
    sides = (("A", lambda y: y), ("B", G.my))

    # ---- longitudinal members, split into pieces with scarfs
    piece_of = {}

    def runs(base, y, z, w, h, role, roll="0", depth_v=200.0):
        gap_v = vals["BladeWidth"] / 2 + vals["ScarfGap"] + vals["ScarfLength"] / 2 \
            + depth_v / 4
        gap_e = _sum("%s / 2" % p("BladeWidth"), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                     "%s / 4" % depth_v)
        xs, xv = _pieces(vals, bays, gap_e, gap_v)
        names = [base] if len(xs) == 2 else ["%s%d" % (base, k + 1) for k in range(len(xs) - 1)]
        for k, nm in enumerate(names):
            members.append(MemberDef(nm, (xs[k], y, z), (xs[k + 1], y, z), w, h, roll,
                                     role=role))
        for k in range(len(names) - 1):
            joints.append(JointDef("Scarf%s%d" % (base, k + 1), names[k], names[k + 1],
                                   dict(scarf)))
        piece_of[base] = (names, xv)

    def piece(base, xval):
        names, xv = piece_of[base]
        for k, nm in enumerate(names):
            if xv[k] - 1e-9 <= xval <= xv[k + 1] + 1e-9:
                return nm
        return names[-1]

    for sn, my in sides:
        runs("Plate" + sn, my(y_pc), z_pc, p("PlateWidth"), p("PlateHeight"), "plate",
             depth_v=vals["PlateHeight"])
        if sills:
            runs("Sill" + sn, my("0"), _sum(G.fz, "-%s / 2" % p("SillHeight")),
                 p("SillWidth"), p("SillHeight"), "sill", depth_v=vals["SillHeight"])
    # purlins on the head legs' backs, faces square to the slope
    y_pa, z_pa = G.along(p("PurlinLevel"))
    off = "(%s + %s / 2 - %s)" % (G.hd, p("PurlinDepth"), p("PurlinTrench"))
    y_pur = _sum(y_pa, "-%s * %s" % (G.s, off))
    z_pur = _sum(z_pa, "%s * %s" % (G.c, off))
    for sn, my in sides:
        roll = G.pitch if sn == "A" else "0 deg - %s" % G.pitch
        runs("Purlin" + sn, my(y_pur), z_pur, p("PurlinWidth"), p("PurlinDepth"),
             "purlin", roll, depth_v=vals["PurlinDepth"])

    # ---- the ridge and the apex members' far ends
    half = G.half
    wr = p("RidgeWidth")
    z_rr = _sum(G.rafter_z(_sum(half, "-%s / 2" % wr)), p("RidgeBirdsmouth"))  # ridge top
    if apex == "Butted":
        # diagonal ridge: top corner RidgeBirdsmouth above the rafters'
        # apex underside, a square of side RidgeWidth
        # (pitch over 45 deg: the side corners touch the common rafters'
        # undersides, the top corner stands in the V between them; no
        # birdsmouth, as the principal roof's ridge on the apex)
        hw = "%s * sqrt(2) / 2" % wr
        z_top = _sum(G.rafter_z(_sum(half, "-" + hw)), hw)
        z_ridge = _sum(z_top, "-%s * sqrt(2) / 2" % wr)
        runs("Ridge", half, z_ridge, wr, wr, "ridge", "45 deg", depth_v=vals["RidgeWidth"])
    elif apex == "Crossed":
        z_ridge = _sum(z_rr, "-%s / 2" % p("RidgeDepth"))
        runs("Ridge", half, z_ridge, wr, p("RidgeDepth"), "ridge",
             depth_v=vals["RidgeDepth"])
    elif apex == "Saddle":
        # saddle under where the blades' inner faces would meet
        z_meet = _sum(p("ApexHeight"), "-%s / %s" % (G.hd, G.c))
        z_su = _sum(z_meet, "-" + p("SaddleDrop"))                     # saddle underside
        z_st = _sum(z_su, p("SaddleHeight"))
        z_rb = _sum(z_st, "-" + p("RidgeSeat"))
        rd = "((%s) - (%s))" % (z_rr, z_rb)
        runs("Ridge", half, "((%s) + (%s)) / 2" % (z_rr, z_rb), wr, rd, "ridge",
             depth_v=150.0)
    else:   # Yoke
        # blade tips: the inner corner YokeGap clear of the ridge's side
        y_in = _sum(half, "-%s / 2" % wr, "-" + p("YokeGap"))
        y_tip = _sum(y_in, "-%s * %s" % (G.hd, G.s))                   # axis at the tip
        z_tip = G.head_z(y_tip)
        z_inner = _sum(z_tip, "-%s * %s" % (G.hd, G.c))
        z_yt = _sum(z_inner, "-" + p("YokeDrop"))                      # yoke top
        z_rb = _sum(z_yt, "-" + p("RidgeSeat"))
        rd = "((%s) - (%s))" % (z_rr, z_rb)
        runs("Ridge", half, "((%s) + (%s)) / 2" % (z_rr, z_rb), wr, rd, "ridge",
             depth_v=150.0)

    # ---- trusses
    wb = {"JointType": "CompoundBrace", "Pegs": 1, "TenonDepth": "%s * 0.4" % p("BladeWidth")}
    for i in range(bays + 1):
        x = _mul(i, p("BayLength"))
        xv = i * vals["BayLength"]
        bl = {sn: "Blade%d%s" % (i, sn) for sn, _ in sides}
        upper = dict(bl)                 # the member on the head-leg line at the apex
        tie = "Tie%d" % i
        # --- blades
        for sn, my in sides:
            foot = (x, my("0"), G.fz)
            elbow = (x, my(G.ky), G.kz)
            curve = {"Curve": core.CRUCK, "Elbow": elbow, "BendRadius": p("BendRadius"),
                     "HeadDepth": p("BladeHeadDepth"), "Tree": "Truss%d" % i}
            members.append(MemberDef(bl[sn], foot, None, p("BladeWidth"), p("BladeDepth"),
                                     curve=curve, role=ROLE))
            if sills:
                joints.append(JointDef(bl[sn] + "Foot", bl[sn], piece("Sill" + sn, xv),
                                       {"JointType": "MortiseTenon", "Through": False,
                                        "Pegs": 1, "PegDistance": p("SillPegDistance"),
                                        "TenonAlign": "Mortise member axis"}))
        # --- tie beam (closed truss) and plates on its ends, or spurs
        if cruck == "Base":
            z_tc = p("BaseTieLevel")
            z_tt = _sum(z_tc, "%s / 2" % p("TieHeight"))
            y_te = _sum(G.back_y(_sum(z_tc, "-%s / 2" % p("TieHeight"))),
                        "-" + p("TieOverhang"))
        else:
            z_tc = _sum(z_under, "-%s / 2" % p("TieHeight"))
            y_te = _sum(y_po, "-" + p("TieBeyondPlate"))
        closed = cruck == "Base" or plates == "Tie ends"
        if closed:   # spurs on a full or raised cruck: an open truss, no tie beam
            members.append(MemberDef(tie, (x, y_te, z_tc), (x, G.my(y_te), z_tc),
                                     p("TieWidth"), p("TieHeight"), role="tie"))
        if cruck == "Base":
            # blades tenoned up into the tie's underside (drawn to its
            # centre: the joint decides the shoulder); principals from its
            # top on the head-leg line to the apex
            for m in members:
                if m.name in bl.values():
                    my_ = (lambda y: y) if m.name[-1] == "A" else G.my
                    m.end = (x, my_(G.head_y(z_tc)), z_tc)
            for sn, my in sides:
                joints.append(JointDef(bl[sn] + "Head", bl[sn], tie,
                                       {"JointType": "MortiseTenon", "Through": False,
                                        "Pegs": 1, "PegDistance": 40.0}))
                pr = "Principal%d%s" % (i, sn)
                members.append(MemberDef(pr, (x, my(G.head_y(z_tt)), z_tt), None,
                                         p("BladeWidth"), p("PrincipalDepth"),
                                         role="principal"))
                joints.append(JointDef(pr + "Foot", pr, tie,
                                       {"JointType": "MortiseTenon", "Through": False,
                                        "Pegs": 1, "PegDistance": 40.0}))
                upper[sn] = pr
        elif closed:
            for sn, _my in sides:
                joints.append(JointDef(tie + sn, tie, bl[sn], dict(lap)))
        for sn, my in sides:
            if plates == "Tie ends":
                joints.append(JointDef("Plate%d%s" % (i, sn), tie, piece("Plate" + sn, xv),
                                       {"JointType": "Cog"}))
            else:
                sp = "Spur%d%s" % (i, sn)
                z_sc = _sum(z_under, "-%s / 2" % p("SpurHeight"))
                ys = _sum(y_po, "-" + p("SpurBeyondPlate"))
                members.append(MemberDef(sp, (x, my(ys), z_sc), (x, my(G.foot_y(z_sc)), z_sc),
                                         p("SpurWidth"), p("SpurHeight"), role="spur"))
                joints.append(JointDef(sp + "Blade", sp, bl[sn],
                                       {"JointType": "MortiseTenon", "Through": False,
                                        "Pegs": 1, "PegDistance": 40.0}))
                joints.append(JointDef("Plate%d%s" % (i, sn), sp, piece("Plate" + sn, xv),
                                       {"JointType": "Cog"}))
        # --- collar, lapped across both (blades or principals); a base
        # cruck's short principals have no room for one under a saddle, a
        # yoke or an apex tie, which then do its work
        has_collar = not (cruck == "Base" and apex in ("Saddle", "Yoke", "Butted"))
        y_cl, z_cl = G.along(p("CollarLevel"))
        y_ce = _sum(G.back_y(_sum(z_cl, "-%s / 2" % p("CollarDepth"))),
                    "-" + p("CollarOverhang"))
        col = "Collar%d" % i
        if has_collar:
            members.append(MemberDef(col, (x, y_ce, z_cl), (x, G.my(y_ce), z_cl),
                                     p("CollarWidth"), p("CollarDepth"), role="collar"))
            for sn, _my in sides:
                joints.append(JointDef(col + sn, col, upper[sn], dict(lap)))
            if arch != "None":
                _arch_braces(i, x, arch, col, z_cl, upper, bl, sides, cruck, vals, G,
                             members, joints)
        # --- apex
        ridge = piece("Ridge", xv)
        ends = {}
        if apex == "Crossed":
            # the blades run past the crossing until their back corner is
            # ApexReach past the ridge's far side
            y_back_end = _sum(half, "%s / 2" % wr, p("ApexReach"))
            y_axis_end = _sum(y_back_end, "%s * %s" % (G.hd, G.s))
            for sn, my in sides:
                ends[sn] = (x, my(y_axis_end), G.head_z(y_axis_end))
            joints.append(JointDef("Apex%d" % i, upper["A"], upper["B"], dict(lap)))
            for sn, _my in sides:
                joints.append(JointDef("RidgeSeat%d%s" % (i, sn), upper[sn], ridge,
                                       dict(seat)))
        elif apex == "Saddle":
            sad = "Saddle%d" % i
            y_su = G.head_y(z_su)
            for sn, my in sides:
                ends[sn] = (x, my(y_su), z_su)
            y_se = _sum(G.back_y(z_su), "-" + p("SaddleOverhang"))
            z_sc2 = _sum(z_su, "%s / 2" % p("SaddleHeight"))
            members.append(MemberDef(sad, (x, y_se, z_sc2), (x, G.my(y_se), z_sc2),
                                     p("SaddleWidth"), p("SaddleHeight"), role="saddle"))
            for sn, _my in sides:
                joints.append(JointDef("%sHead%s" % (sad, sn), upper[sn], sad,
                                       {"JointType": "MortiseTenon", "Through": False,
                                        "Pegs": 1, "PegDistance": 40.0}))
            joints.append(JointDef("%sRidge" % sad, sad, ridge, dict(housing)))
        elif apex == "Yoke":
            yk = "Yoke%d" % i
            for sn, my in sides:
                ends[sn] = (x, my(y_tip), z_tip)
            z_yc = _sum(z_yt, "-%s / 2" % p("YokeHeight"))
            y_ye = _sum(G.back_y(_sum(z_yc, "-%s / 2" % p("YokeHeight"))),
                        "-" + p("CollarOverhang"))
            members.append(MemberDef(yk, (x, y_ye, z_yc), (x, G.my(y_ye), z_yc),
                                     p("YokeWidth"), p("YokeHeight"), role="yoke"))
            for sn, _my in sides:
                joints.append(JointDef("%s%s" % (yk, sn), yk, upper[sn], dict(lap)))
            joints.append(JointDef("%sRidge" % yk, yk, ridge, dict(housing)))
        else:   # Butted
            # each blade runs past the centre plane far enough that its
            # square end lies wholly beyond it; the butt joint trims both
            # on the plane
            y_ax = _sum(half, "%s * %s" % (G.hd, G.s))
            for sn, my in sides:
                ends[sn] = (x, my(y_ax), G.head_z(y_ax))
            at = "ApexTie%d" % i
            z_at = _sum(p("ApexHeight"), "-" + p("ApexTieDrop"))
            y_ae = _sum(G.back_y(_sum(z_at, "-%s / 2" % p("ApexTieDepth"))),
                        "-" + p("CollarOverhang"))
            members.append(MemberDef(at, (x, y_ae, z_at), (x, G.my(y_ae), z_at),
                                     p("ApexTieWidth"), p("ApexTieDepth"), role="collar"))
            joints.append(JointDef("Apex%d" % i, upper["A"], upper["B"],
                                   {"JointType": "Butt"}))
            for sn, _my in sides:
                joints.append(JointDef("%s%s" % (at, sn), at, upper[sn], dict(lap)))
                joints.append(JointDef("RidgeSeat%d%s" % (i, sn), upper[sn], ridge,
                                       dict(housing)))
        for m in members:
            if m.end is None and m.name in upper.values():
                sn = m.name[-1]
                m.end = ends[sn]
        # --- purlins in trenches in the head legs' backs, wind braces
        for sn, my in sides:
            joints.append(JointDef("Trench%d%s" % (i, sn), upper_at(upper, bl, sn, cruck,
                                                                    vals, "PurlinLevel"),
                                   piece("Purlin" + sn, xv), dict(housing)))
            if braces == "None":
                continue
            carrier = upper_at(upper, bl, sn, cruck, vals, "PurlinLevel")
            for d, ok in ((+1.0, i < bays), (-1.0, i > 0)):
                if not ok:
                    continue
                nm = "WindBrace%d%s%s" % (i, sn, "R" if d > 0 else "L")
                face = _sum(x, _mul(d, "%s / 2" % p("BladeWidth")))
                hx = _sum(face, _mul(d, p("WindBraceReach")))
                # the band point under the purlin's axis: half the trench
                # below the back, then along the slope
                bk = "(%s - %s / 2)" % (G.hd, p("PurlinTrench"))
                y_bb = _sum(y_pa, "-%s * %s" % (G.s, bk))
                z_bb = _sum(z_pa, "%s * %s" % (G.c, bk))
                down = "(%s / 2)" % p("PurlinWidth")
                foot_s = "(%s / 2 + %s)" % (p("PurlinWidth"), p("WindBraceDrop"))
                hy = _sum(y_bb, "-%s * %s" % (G.c, down))
                hz = _sum(z_bb, "-%s * %s" % (G.s, down))
                fy = _sum(y_bb, "-%s * %s" % (G.c, foot_s))
                fz = _sum(z_bb, "-%s * %s" % (G.s, foot_s))
                ux = "(%s) / sqrt(%s * %s + %s * %s)" % (
                    _mul(-d, p("WindBraceReach")), p("WindBraceReach"), p("WindBraceReach"),
                    p("WindBraceDrop"), p("WindBraceDrop"))
                roll = "90 deg %s atan((%s) * %s)" % ("+" if sn == "A" else "-", ux, G.tn)
                wcurve = None
                if braces == "Curved":
                    wcurve = {"Curve": core.ARCHED_AXIS, "Rise": p("WindBraceRise"),
                              "StraightEnds": p("BraceStraightEnds"),
                              "CurveFace": WIND_BOW_FACE[(sn, d > 0)]}
                members.append(MemberDef(nm, (hx, my(hy), hz), (face, my(fy), fz),
                                         p("PurlinTrench"), p("WindBraceDepth"), roll,
                                         curve=wcurve, role="windbrace"))
                joints.append(JointDef(nm + "Blade", nm, carrier, dict(wb)))
                hxv = xv + d * (vals["BladeWidth"] / 2 + vals["WindBraceReach"])
                joints.append(JointDef(nm + "Purlin", nm, piece("Purlin" + sn, hxv),
                                       dict(wb)))
    if roof == "Common rafters":
        _rafters(bays, vals, G, members, joints, piece, half, apex != "Butted")
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _arch_braces(i, x, arch, col, z_cl, upper, bl, sides, cruck, vals, G, members,
                 joints):
    """Arch braces of an open truss (Charles in Alcock p26: blades and
    braces joined by multi-pegged mortise and tenons, continuous from the
    brace foot to the centre of the cross beam, "the perfect open
    arched-truss"; Sobon, Hand Hewn p70: braces from the blades to the
    collar): from the blade's inner face at ArchFoot along the foot leg to
    the collar's underside ArchGap from its centre, a brace tenon with two
    pegs at each end. Curved ones bow ArchBraceRise into the corner between
    blade and collar."""
    rise, ky = p("ElbowRise"), p("ElbowInset")
    ln = "sqrt(%s * %s + %s * %s)" % (rise, rise, ky, ky)
    z_a = _sum(G.fz, "%s * %s" % (p("ArchFoot"), rise))
    y_a = "%s * %s" % (p("ArchFoot"), ky)
    # inward normal of the foot leg: (rise, -inset) / length
    foot = (_sum(y_a, "%s * %s / %s" % (G.fd, rise, ln)),
            _sum(z_a, "-%s * %s / %s" % (G.fd, ky, ln)))
    z_cu = _sum(z_cl, "-%s / 2" % p("CollarDepth"))
    # the brace's half footprint on the collar underside, from the angle of
    # the line from the foot to the collar's centre
    sa = "sin(atan(((%s) - (%s)) / ((%s) - (%s))))" % (z_cu, foot[1], G.half, foot[0])
    head = (_sum(G.half, "-" + p("ArchGap"), "-%s / 2 / %s" % (p("ArchBraceDepth"), sa)),
            z_cu)
    kw = {"JointType": "BraceTenon", "Pegs": 2}
    ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
    for sn, my in sides:
        nm = "ArchBrace%d%s" % (i, sn)
        curve = None
        if arch == "Curved":
            # bow into the corner between the blade's inner face and the
            # collar's underside: pick the member face that points there
            fy, fz, hy, hz = (ev(c) for c in (foot + head))
            sy = 1.0 if sn == "A" else -1.0
            f0 = core.member_frame((0.0, 0.0, fz), (0.0, sy * (hy - fy), hz), 1.0, 1.0)
            # the corner: where the blade's inner face line (through the
            # elbow) meets the collar underside; take the elbow's inner point
            kz, kyv = ev(G.kz), ev(G.ky)
            corner = (sy * (kyv - fy), kz + (hz - kz) * 0.5)
            mid = (sy * (hy - fy) / 2, (fz + hz) / 2)
            face = "+z" if (f0.z.y * (corner[0] - mid[0]) + f0.z.z * (corner[1] - mid[1])
                            > 0) else "-z"
            curve = {"Curve": core.ARCHED_AXIS, "Rise": p("ArchBraceRise"),
                     "StraightEnds": p("ArchStraightEnds"), "CurveFace": face}
        members.append(MemberDef(nm, (x, my(foot[0]), foot[1]), (x, my(head[0]), head[1]),
                                 p("ArchBraceWidth"), p("ArchBraceDepth"), curve=curve,
                                 role="brace"))
        joints.append(JointDef(nm + "Blade", nm, bl[sn], dict(kw)))
        joints.append(JointDef(nm + "Collar", nm, col, dict(kw)))


def upper_at(upper, blades, sn, cruck, vals, level):
    """The member carrying a point of the head-leg line at a fraction
    ``level`` (a parameter name) from elbow to apex: the blade, or for a
    base cruck the principal above the tie."""
    if cruck != "Base":
        return blades[sn]
    kz = vals["FootLevel"] + vals["ElbowRise"]
    z = kz + vals[level] * (vals["ApexHeight"] - kz)
    return upper[sn] if z > vals["BaseTieLevel"] else blades[sn]


def _rafters(bays, vals, G, members, joints, piece, half, ridge_notch=True):
    """Common rafters between the trusses, on the purlins (underside on
    their tops, no joint), birdsmouthed over the plates and the ridge,
    halved at the apex (as the principal roof)."""
    hd = "%s / 2" % p("RafterDepth")
    # axis = underside moved up square to the slope by half the depth
    def axis(y):
        return _sum(G.rafter_z(y), "%s / %s" % (hd, G.c))

    y_po = _sum("-" + p("PlateOutset"), "-%s / 2" % p("PlateWidth"))
    y_foot = _sum(y_po, "-" + p("RafterOverhang"))
    z_foot, z_apex = axis(y_foot), axis(half)
    n = max(2, int(math.ceil(vals["BayLength"] / vals["RafterSpacing"] - 1e-9)))
    lap = {"JointType": "HalfLap"}
    for i in range(bays):
        for k in range(1, n):
            x = _sum(_mul(i, p("BayLength")), "%s * %d / %d" % (p("BayLength"), k, n))
            xv = i * vals["BayLength"] + vals["BayLength"] * k / n
            ra, rb = "Rafter%d_%dA" % (i, k), "Rafter%d_%dB" % (i, k)
            members.append(MemberDef(ra, (x, y_foot, z_foot), (x, half, z_apex),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            members.append(MemberDef(rb, (x, G.my(y_foot), z_foot), (x, half, z_apex),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            for r, sn in ((ra, "A"), (rb, "B")):
                joints.append(JointDef(r + "Seat", r, piece("Plate" + sn, xv),
                                       {"JointType": "Birdsmouth"}))
                if ridge_notch:
                    joints.append(JointDef(r + "Ridge", r, piece("Ridge", xv),
                                           {"JointType": "Birdsmouth"}))
            joints.append(JointDef("RafterApex%d_%d" % (i, k), ra, rb, dict(lap)))


def member_frames(members, values=None):
    """{name: core.MemberFrame} at the given parameter values (cruck
    blades included)."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    out = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        start = tuple(ev(c) for c in m.start)
        end = tuple(ev(c) for c in m.end)
        w, h, roll = ev(m.width), ev(m.height), ev(m.roll)
        curve = None
        if m.curve and m.curve["Curve"] == core.CRUCK:
            straight = core.member_frame(start, end, w, h, roll)
            curve = core.cruck_curve(straight, tuple(ev(c) for c in m.curve["Elbow"]),
                                     ev(m.curve["BendRadius"]), m.name,
                                     ev(m.curve.get("HeadDepth", 0.0)))
        elif m.curve:
            curve = core.Curve(m.curve["Curve"], m.curve["CurveFace"], ev(m.curve["Rise"]),
                               ev(m.curve.get("StraightEnds", 0.0)))
        out[m.name] = core.member_frame(start, end, w, h, roll, None, curve)
    return out


__all__ = ["PARAMS", "DEFAULTS", "cruck_frame", "member_frames", "evaluate", "SHEET"]
