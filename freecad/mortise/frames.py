"""Frame generator (pure Python, no FreeCAD import): a UK green oak box
frame laid out from a handful of parameters.

``box_frame(bays, braces, sills)`` returns the members and joints of a box
frame with jowl posts as plain data: every member coordinate and size is an
*expression* in the parameters (names from ``PARAMS``), so the FreeCAD
layer can bind them to a Spreadsheet (``FrameParams``) and the frame stays
parametric: change a bay length, the span or a height in the sheet and
every Member moves, every joint follows (A3: joints read Member
parameters only). ``evaluate`` computes the same expressions in plain
Python for the tests.

What the frame is (TRADA, Green oak in construction):
- posts are jowl posts, the jowl facing into the building (pp57-58, p116);
- each post head is an English tying joint: post tenoned up into the wall
  plate, the tie beam over the plate (cogged, p50: modern framers' choice
  over the lapped dovetail) and the jowl tenoned into the tie (p116,
  Fig 5.31) (``features.make_tying_joint``);
- braces in opposing pairs (p39), brace tenons (Fig 5.23), straight or
  curved stock (p57, p116);
- posts tenoned into sills (sole plates) when ``sills`` is set.
- plates and sills longer than MaxPieceLength (TRADA p17: pieces up to
  300 x 300 x 6-7 m are easily obtained) are made of pieces joined by
  bridle scarfs (Figs 5.29a, 5.33) placed by ``scarf_offset``: near the
  tying joint but not in it (p115), at low bending close to a brace
  support (p50);
- ``roof="Coupled rafters"``: common rafter pairs birdsmouthed over the
  plates, halved together at the apex, with a collar lapped to both
  (p46 close-coupled common rafters; Fig 5.33 collar-rafter lap; p116
  birdsmouth);
- ``roof="Principal trusses"``: a principal truss on each tie beam
  (principals tenoned into the tie, halved at the apex, a collar), purlins
  trenched into the principals' backs, a ridge seated in the apex, common
  rafters on the purlins and wind braces, curved with curved braces (p46,
  p52, p78, p116; ``_principal_roof``);
- ``roof="King post trusses"`` (Fig 5.35, joints Fig 5.37a) and ``"Queen
  post trusses"`` (Fig 5.36): the same roof on king or queen post trusses.

Coordinates: the length (bays) runs along +X, the span along +Y, Z up;
post rows at y = 0 and y = Span. Every default below is chosen (the book
gives no frame dimensions); see CLAUDE.md.
"""

import math
import re

from . import core

SHEET = "FrameParams"

# (alias, default, description); all lengths in mm
PARAMS = (
    ("BayLength", 3600.0, "post centres along the length"),
    ("Span", 4800.0, "post centres across the building"),
    ("PostHeight", 2400.0, "ground (sill top) to the wall plate underside"),
    ("PostSize", 200.0, "post section (square)"),
    ("PlateWidth", 200.0, "wall plate width"),
    ("PlateHeight", 200.0, "wall plate height"),
    ("TieWidth", 200.0, "tie beam width"),
    ("TieHeight", 250.0, "tie beam height"),
    ("TieDrop", 50.0, "how far the tie beam sits down over the plate (cog depth)"),
    ("TieOverhang", 300.0, "tie beam beyond the post line, outside"),
    ("PlateOverhang", 300.0, "wall plate and sill beyond the end posts"),
    ("JowlSize", 100.0, "jowl: extra post section at the head, inwards"),
    ("JowlLength", 350.0, "jowl: full-size length below the post head"),
    ("JowlTaper", 250.0, "jowl: taper below that"),
    ("BraceWidth", 100.0, "brace thickness"),
    ("BraceDepth", 150.0, "brace depth"),
    ("WallBraceDrop", 600.0, "wall brace foot below the plate underside"),
    ("WallBraceReach", 700.0, "wall brace head along the plate from the post face"),
    ("TieBraceDrop", 1000.0, "tie brace foot below the tie underside"),
    ("TieBraceReach", 900.0, "tie brace head along the tie from the post face"),
    ("BraceTenonDepth", 70.0, "brace tenon depth into the post or beam"),
    ("BraceRise", 60.0, "curved braces: how far the brace bows towards the corner"),
    ("BraceStraightEnds", 0.0, "curved braces: straight length at each end (0 = auto)"),
    ("SillWidth", 200.0, "sill width"),
    ("SillHeight", 200.0, "sill height"),
    # plates and sills over several bays (TRADA p17, p50, p115)
    ("MaxPieceLength", 6000.0, "longest plate or sill piece before a scarf (stock length)"),
    ("ScarfGap", 20.0, "clear distance from a scarf to the tie, post or brace tenon"),
    ("ScarfLength", 500.0, "bridle scarf length in plates and sills"),
    # roof: coupled common rafters with collars
    ("RoofPitch", 45.0, "roof pitch in degrees"),
    ("RafterWidth", 100.0, "rafter width"),
    ("RafterDepth", 150.0, "rafter depth"),
    ("RafterSpacing", 600.0, "largest rafter spacing along the length"),
    ("BirdsmouthDepth", 45.0, "rafter underside below the plate's outer top edge"),
    ("RafterOverhang", 300.0, "eaves: rafter beyond the plate's outer face, level"),
    ("CollarLevel", 0.6, "collar height as a fraction of the rise from plate top to apex"),
    ("CollarWidth", 100.0, "collar width"),
    ("CollarDepth", 150.0, "collar depth"),
    # roof: principal trusses over the tie beams, trenched purlins, ridge,
    # wind braces (TRADA p46, p52 Figs 5.35-5.36, p78 Example 1, p116)
    ("PrincipalWidth", 150.0, "principal rafter width"),
    ("PrincipalDepth", 200.0, "principal rafter depth"),
    ("PurlinWidth", 150.0, "purlin width, along the slope"),
    ("PurlinDepth", 175.0, "purlin depth, square to the slope"),
    ("PurlinTrench", 50.0, "purlin let into the principal's back (trench depth); "
                           "also the wind brace thickness"),
    ("PurlinLevel", 0.5, "purlin position along the principal, foot 0 to apex 1"),
    ("RidgeWidth", 100.0, "ridge width"),
    ("WindBraceDepth", 150.0, "wind brace depth, in the roof slope"),
    ("WindBraceReach", 900.0, "wind brace head along the purlin from the principal face"),
    ("WindBraceDrop", 700.0, "wind brace foot down the principal from the purlin"),
    # seated ridge, curved wind braces, king and queen post trusses (TRADA
    # p52 Figs 5.35-5.37, p116)
    ("RidgeSeat", 30.0, "ridge let down into the principals' apex (or the king post head)"),
    ("WindBraceRise", 50.0, "curved wind braces: how far the brace bows towards the corner"),
    ("KingPostWidth", 200.0, "king and queen post size along the span (across it: the "
                             "principal width)"),
    ("StrutWidth", 100.0, "truss strut thickness"),
    ("StrutDepth", 150.0, "truss strut depth"),
    ("StrutFoot", 250.0, "strut foot above the tie top, on the king or queen post"),
    ("StrutHead", 0.2, "queen post truss: strut head along the principal, foot 0 to apex 1"),
    ("StrainingDepth", 200.0, "queen post truss: straining beam depth"),
    ("StrainingDrop", 300.0, "queen post truss: straining beam top below the principal's "
                             "underside at the queen post"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}
BRACES = ("Straight", "Curved", "None")
ROOFS = ("None", "Coupled rafters", "Principal trusses", "King post trusses",
         "Queen post trusses")
TRUSSES = {"Principal trusses": "collar", "King post trusses": "king",
           "Queen post trusses": "queen"}


def p(name):
    return "%s.%s" % (SHEET, name)


def _sum(*terms):
    """Expression for a sum of terms (strings or numbers), parenthesised."""
    out = []
    for t in terms:
        if isinstance(t, (int, float)):
            if t == 0:
                continue
            t = repr(float(t))
        out.append("(%s)" % t)
    return " + ".join(out) if out else "0"


def _mul(k, term):
    return "0" if k == 0 else "(%s) * (%s)" % (repr(float(k)), term)


class MemberDef:
    def __init__(self, name, start, end, width, height, roll=0.0, jowl=None, curve=None,
                 role=""):
        self.name, self.start, self.end = name, start, end
        self.width, self.height, self.roll = width, height, roll
        self.jowl, self.curve, self.role = jowl, curve, role


class JointDef:
    def __init__(self, name, a, b, params):
        self.name, self.a, self.b, self.params = name, a, b, params


class TyingDef:
    def __init__(self, name, post, plate, tie):
        self.name, self.post, self.plate, self.tie = name, post, plate, tie


def _scarf_clear(vals, off, braced, curved=False):
    """True when a plate scarf ``off`` past a post meets neither the tying
    joint's teazle mortise nor the wall brace's head tenon: both laid out
    purely on a stand-in post, plate pieces and brace (the real joint
    types, the real conflict check; a curved brace as the arched member
    the frame draws, its head laid out on its end frame)."""
    from . import joints
    trad = "TRADA green oak (UK)"
    H, ph, ps = vals["PostHeight"], vals["PlateHeight"], vals["PostSize"]
    head = H + ph - vals["TieDrop"]
    pz = H + ph / 2
    post = core.member_frame((0, 0, 0), (0, 0, head), ps, ps, 90.0)
    a = core.member_frame((-2000, 0, pz), (off, 0, pz), vals["PlateWidth"], ph)
    b = core.member_frame((off, 0, pz), (off + 2000, 0, pz), vals["PlateWidth"], ph)
    items_a, items_b = [], []
    try:
        r = joints.layout("BridleScarf", a, b, ScarfLength=vals["ScarfLength"], Pegs=2,
                          Tradition=trad)
        items_a.append(("S", r.cuts[0]))
        items_b.append(("S", r.cuts[1]))
        r = joints.layout("MortiseTenon", post, a, Through=False, NotchAround=True,
                          TenonAlign="Mortise member axis", Tradition=trad)
        items_a.append(("T", r.cuts[1]))
        if braced:
            face = ps / 2
            curve = (core.Curve(core.ARCHED_AXIS, BOW_FACE, vals["BraceRise"],
                                vals["BraceStraightEnds"]) if curved else None)
            br = core.member_frame((face + vals["WallBraceReach"], 0, H),
                                   (face, 0, H - vals["WallBraceDrop"]),
                                   vals["BraceWidth"], vals["BraceDepth"], 0.0, None, curve)
            for nm, items, plate in (("B", items_b, b), ("B", items_a, a)):
                try:
                    bf = br
                    if curved:
                        bf = core.end_frame(br, core.connect(br, plate).a_end)
                    r = joints.layout("BraceTenon", bf, plate, Pegs=2,
                                      TenonDepth=vals["BraceTenonDepth"], Tradition=trad)
                except ValueError:
                    continue
                items.append((nm, r.cuts[1]))
    except ValueError:
        return False
    for f, items in ((a, items_a), (b, items_b)):
        plan = core.plan_cuts(f, items)
        if plan.errors or plan.warnings:
            return False
    return True


def scarf_offset(vals, kind, braced, curved=False):
    """Where a scarf sits past a post: (offset value, offset expression).
    TRADA p50: a scarf at low bending stress, close to a brace support;
    p115: near the post head's tying joint but not in it. Sills: just past
    the post. Plates: just past the tie (and its cog housing) when that is
    clear of the teazle mortise and the wall brace's head tenon
    (``_scarf_clear``, checked on the real joint solids), else just past
    the brace tenon. The bridle scarf reaches ScarfLength / 2 + depth / 4
    each way from its centre (its abutments lean 1 in 2 over half the
    depth; measured on the layout)."""
    gap, half_l = vals["ScarfGap"], vals["ScarfLength"] / 2
    if kind in ("purlin", "ridge"):
        # just past the principal truss, short of the wind brace head (the
        # roof tests lay every joint out and check the conflicts)
        return (vals["PrincipalWidth"] / 2 + gap + half_l + vals["PurlinDepth"] / 4,
                _sum("%s / 2" % p("PrincipalWidth"), p("ScarfGap"),
                     "%s / 2" % p("ScarfLength"), "%s / 4" % p("PurlinDepth")))
    if kind == "sill":
        return (vals["PostSize"] / 2 + gap + half_l + vals["SillHeight"] / 4,
                _sum("%s / 2" % p("PostSize"), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                     "%s / 4" % p("SillHeight")))
    lean = vals["PlateHeight"] / 4
    a_val = vals["TieWidth"] / 2 + gap + half_l + lean
    a_expr = _sum("%s / 2" % p("TieWidth"), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                  "%s / 4" % p("PlateHeight"))
    if _scarf_clear(vals, a_val, braced, curved):
        return a_val, a_expr
    drop, reach = vals["WallBraceDrop"], vals["WallBraceReach"]
    fp = vals["BraceDepth"] / 2 * math.hypot(drop, reach) / drop
    fp_expr = "(%s / 2) * sqrt((%s) * (%s) + (%s) * (%s)) / (%s)" % (
        p("BraceDepth"), p("WallBraceDrop"), p("WallBraceDrop"), p("WallBraceReach"),
        p("WallBraceReach"), p("WallBraceDrop"))
    b_val = vals["PostSize"] / 2 + reach + fp + gap + half_l + lean
    b_expr = _sum("%s / 2" % p("PostSize"), p("WallBraceReach"), fp_expr, p("ScarfGap"),
                  "%s / 2" % p("ScarfLength"), "%s / 4" % p("PlateHeight"))
    if curved and braced:
        # a curved brace's head leg meets the plate at another angle than
        # the chord, so its mortise reaches further: step past it until the
        # real conflict check is clear (the extra is fixed when the frame
        # is made, like the split points)
        extra = 0.0
        while not _scarf_clear(vals, b_val + extra, braced, curved) and extra < 2000.0:
            extra += 10.0
        if extra:
            return b_val + extra, _sum(b_expr, repr(extra))
    return b_val, b_expr


def _pieces(total_lo, total_hi, posts, vals, off):
    """Split points of a plate or sill (x values, evaluated) so no piece is
    longer than MaxPieceLength, each split ``off`` past a post (see
    ``scarf_offset``). Greedy: each piece runs to the last post whose
    split still keeps it short enough. Returns [(post index, x)]."""
    mx, sl = vals["MaxPieceLength"], vals["ScarfLength"]
    out, start = [], total_lo
    while total_hi - start + (sl / 2 if out else 0.0) > mx + 1e-9:
        cands = [(i, x + off) for i, x in posts
                 if start + sl < x + off < total_hi - sl]
        fits = [c for c in cands if c[1] - start + sl / 2 * (2 if out else 1) <= mx + 1e-9]
        if not fits:
            fits = cands[:1]            # a bay longer than the stock: the next post
            if not fits:
                break
        i, x = fits[-1]
        if out and x <= out[-1][1] + 1e-9:
            later = [c for c in cands if c[1] > out[-1][1] + 1e-9]
            if not later:
                break
            i, x = later[0]
        out.append((i, x))
        start = x
    return out


def box_frame(bays=1, braces="Straight", sills=True, roof="None", values=None,
              stub=False):
    """Members, joints and tying joints of a box frame (see module doc).
    ``values``: parameter values deciding the topology (where plates and
    sills are scarfed, how many rafters a bay gets); positions stay
    expressions in the sheet. ``stub``: the truss joints are unpegged stub
    tenons a third of the timber they enter, and the wind braces
    unpegged (Hodgson p252 rule 9: trusses stub-tenoned, held by iron
    straps and bolts, which are not modelled; the third is chosen)."""
    if int(bays) < 1:
        raise ValueError("a frame needs at least one bay")
    if braces not in BRACES:
        raise ValueError("braces must be one of %s" % ", ".join(BRACES))
    if roof not in ROOFS:
        raise ValueError("roof must be one of %s" % ", ".join(ROOFS))
    vals = dict(DEFAULTS)
    vals.update(values or {})
    bays = int(bays)
    H = p("PostHeight")
    head = _sum(H, p("PlateHeight"), "-" + p("TieDrop"))     # post top = tie underside
    plate_z = _sum(H, "%s / 2" % p("PlateHeight"))
    tie_z = _sum(head, "%s / 2" % p("TieHeight"))
    rows = (("A", "0", +1.0, 90.0), ("B", p("Span"), -1.0, -90.0))
    members, joints, tyings = [], [], []
    length_lo = "-" + p("PlateOverhang")
    length_hi = _sum(_mul(bays, p("BayLength")), p("PlateOverhang"))
    lo_v, hi_v = -vals["PlateOverhang"], bays * vals["BayLength"] + vals["PlateOverhang"]
    posts_v = [(i, i * vals["BayLength"]) for i in range(bays + 1)]
    scarf_kw = {"JointType": "BridleScarf", "ScarfLength": p("ScarfLength"), "Pegs": 2}
    jowl = {"Size": p("JowlSize"), "Length": p("JowlLength"), "Taper": p("JowlTaper"),
            "Face": "+z", "End": "End"}
    piece_of = {}

    def split_runs(base, y, z, w, h, role, roll=0.0):
        """One member per piece between scarfs, BridleScarf joints between."""
        off_v, off_e = scarf_offset(vals, role, braces != "None", braces == "Curved")
        splits = _pieces(lo_v, hi_v, posts_v, vals, off_v)
        xs = [length_lo] + [_sum(_mul(i, p("BayLength")), off_e)
                            for i, _x in splits] + [length_hi]
        xv = [lo_v] + [x for _i, x in splits] + [hi_v]
        names = [base] if len(xs) == 2 else ["%s%d" % (base, k + 1) for k in range(len(xs) - 1)]
        for k, nm in enumerate(names):
            members.append(MemberDef(nm, (xs[k], y, z), (xs[k + 1], y, z), w, h, roll,
                                     role=role))
        for k in range(len(names) - 1):
            joints.append(JointDef("Scarf%s%d" % (base, k + 1), names[k], names[k + 1],
                                   dict(scarf_kw)))
        piece_of[base] = (names, xv)

    for rn, y, inward, roll in rows:
        split_runs("Plate" + rn, y, plate_z, p("PlateWidth"), p("PlateHeight"), "plate")
        if sills:
            sz = "-%s / 2" % p("SillHeight")
            split_runs("Sill" + rn, y, sz, p("SillWidth"), p("SillHeight"), "sill")
        for i in range(bays + 1):
            x = _mul(i, p("BayLength"))
            # Roll turns the post so its +z (the jowl face) points into the
            # building: a vertical member's z is global X before Roll
            members.append(MemberDef("Post%s%d" % (rn, i), (x, y, "0"), (x, y, head),
                                     p("PostSize"), p("PostSize"), roll, jowl=dict(jowl),
                                     role="post"))

    def piece(base, xval):
        names, xv = piece_of[base]
        for k, nm in enumerate(names):
            if xv[k] - 1e-9 <= xval <= xv[k + 1] + 1e-9:
                return nm
        return names[-1]

    for i in range(bays + 1):
        x = _mul(i, p("BayLength"))
        members.append(MemberDef("Tie%d" % i, (x, "-" + p("TieOverhang"), tie_z),
                                 (x, _sum(p("Span"), p("TieOverhang")), tie_z),
                                 p("TieWidth"), p("TieHeight"), role="tie"))
    brace_kw = {"JointType": "BraceTenon", "Pegs": 2,
                "TenonDepth": p("BraceTenonDepth")}
    curve = None
    if braces == "Curved":
        curve = {"Curve": core.ARCHED_AXIS, "Rise": p("BraceRise"),
                 "StraightEnds": p("BraceStraightEnds")}
    for rn, y, inward, _roll in rows:
        for i in range(bays + 1):
            post = "Post%s%d" % (rn, i)
            x = _mul(i, p("BayLength"))
            xv = i * vals["BayLength"]
            tyings.append(TyingDef("Tying%s%d" % (rn, i), post, piece("Plate" + rn, xv),
                                   "Tie%d" % i))
            if sills:
                joints.append(JointDef("Foot%s%d" % (rn, i), post, piece("Sill" + rn, xv),
                                       {"JointType": "MortiseTenon", "Through": False,
                                        "Pegs": 1, "TenonAlign": "Mortise member axis"}))
            if braces == "None":
                continue
            # wall braces, in the wall plane, towards each neighbouring bay
            for d, ok in ((+1.0, i < bays), (-1.0, i > 0)):
                if not ok:
                    continue
                nm = "WallBrace%s%d%s" % (rn, i, "R" if d > 0 else "L")
                face = _sum(x, _mul(d, "%s / 2" % p("PostSize")))
                top = (_sum(face, _mul(d, p("WallBraceReach"))), y, H)
                foot = (face, y, _sum(H, "-" + p("WallBraceDrop")))
                members.append(MemberDef(nm, top, foot, p("BraceWidth"), p("BraceDepth"),
                                         curve=dict(curve, CurveFace=BOW_FACE)
                                         if curve else None, role="brace"))
                joints.append(JointDef(nm + "Post", nm, post, dict(brace_kw)))
                hx = xv + d * (vals["PostSize"] / 2 + vals["WallBraceReach"])
                joints.append(JointDef(nm + "Plate", nm, piece("Plate" + rn, hx),
                                       dict(brace_kw)))
            # tie brace, in the cross frame, inwards
            nm = "TieBrace%s%d" % (rn, i)
            face = _sum(y, _mul(inward, "%s / 2" % p("PostSize")))
            top = (x, _sum(face, _mul(inward, p("TieBraceReach"))), head)
            foot = (x, face, _sum(head, "-" + p("TieBraceDrop")))
            members.append(MemberDef(nm, top, foot, p("BraceWidth"), p("BraceDepth"),
                                     curve=dict(curve, CurveFace=BOW_FACE)
                                     if curve else None, role="brace"))
            joints.append(JointDef(nm + "Post", nm, post, dict(brace_kw)))
            joints.append(JointDef(nm + "Tie", nm, "Tie%d" % i, dict(brace_kw)))
    if roof == "Coupled rafters":
        _coupled_roof(bays, vals, members, joints, piece)
    elif roof in TRUSSES:
        _principal_roof(bays, vals, members, joints, piece, split_runs, braces,
                        TRUSSES[roof], stub)
    return members, joints, tyings


def _coupled_roof(bays, vals, members, joints, piece):
    """Common rafter pairs on the wall plates, birdsmouthed over them,
    halved together at the apex, with a collar lapped to both (TRADA p46:
    close-coupled common rafters are the simplest roof form; Fig 5.33: a
    lap joint between collar and rafter; p116: common rafters birdsmouthed
    over the plate). Rafters stand between the tie beams, RafterSpacing
    apart at most; the tie beams' frames carry no rafters (a principal
    truss there is not modelled)."""
    t = "tan(%s)" % p("RoofPitch")
    s_ = "sin(%s)" % p("RoofPitch")
    c = "cos(%s)" % p("RoofPitch")
    zt = _sum(p("PostHeight"), p("PlateHeight"))
    hw = "%s / 2" % p("PlateWidth")
    hd = "%s / 2" % p("RafterDepth")
    # rafter axis height over a level distance d from the plate's outer face:
    # underside through (outer face, plate top - BirdsmouthDepth), axis half
    # a depth above it, square to the slope
    base = _sum(zt, "-" + p("BirdsmouthDepth"), "(%s) * (%s) * (%s)" % (s_, hd, t),
                "(%s) * (%s)" % (c, hd))

    def axis_z(d):
        return _sum(base, "(%s) * (%s)" % (d, t))

    half = "%s / 2" % p("Span")
    foot_d = "-" + p("RafterOverhang")
    apex_d = _sum(half, hw)
    z_foot, z_apex = axis_z(foot_d), axis_z(apex_d)
    y_foot_a = _sum("-" + hw, foot_d)
    y_foot_b = _sum(p("Span"), hw, p("RafterOverhang"))
    z_col = _sum(zt, "(%s) * ((%s) - (%s))" % (p("CollarLevel"), z_apex, zt))
    d_col = "((%s) - (%s)) / (%s)" % (z_col, base, t)
    y_col_a = _sum("-" + hw, d_col)
    y_col_b = _sum(p("Span"), hw, "-(%s)" % d_col)
    n = max(2, int(math.ceil(vals["BayLength"] / vals["RafterSpacing"] - 1e-9)))
    lap = {"JointType": "HalfLap"}
    for i in range(bays):
        for k in range(1, n):
            x = _sum(_mul(i, p("BayLength")), "%s * %d / %d" % (p("BayLength"), k, n))
            xv = i * vals["BayLength"] + vals["BayLength"] * k / n
            ra, rb, col = "Rafter%d_%dA" % (i, k), "Rafter%d_%dB" % (i, k), \
                "Collar%d_%d" % (i, k)
            members.append(MemberDef(ra, (x, y_foot_a, z_foot), (x, half, z_apex),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            members.append(MemberDef(rb, (x, y_foot_b, z_foot), (x, half, z_apex),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            members.append(MemberDef(col, (x, y_col_a, z_col), (x, y_col_b, z_col),
                                     p("CollarWidth"), p("CollarDepth"), role="collar"))
            joints.append(JointDef(ra + "Seat", ra, piece("PlateA", xv),
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef(rb + "Seat", rb, piece("PlateB", xv),
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef("Apex%d_%d" % (i, k), ra, rb, dict(lap)))
            joints.append(JointDef(col + "A", col, ra, dict(lap)))
            joints.append(JointDef(col + "B", col, rb, dict(lap)))


def _principal_roof(bays, vals, members, joints, piece, split_runs, braces="Straight",
                    truss="collar", stub=False):
    """Principal trusses over the tie beams with trenched purlins, a ridge,
    common rafters and wind braces.

    Sources (TRADA, Green oak in construction): roofs from close-coupled
    common rafters to principal trusses with purlins spanning between them
    (p46); a truss usually carries purlins that carry the common rafters
    (glossary p183); king and queen post trusses, members in one plane
    joined by pegged mortises and tenons (p52, Figs 5.35-5.37); the roof
    detail of Example 1 (p78): a principal rafter with the purlin on its
    back, faces square to the slope, the oak common rafters over the purlin,
    a collar below the purlin, the principal's foot on the tie beam; the
    Weald and Downland roof: trenched purlins and curved wind braces above
    the principal rafters (p116); rafters halved at the apex and a lap
    between collar and rafter (Fig 5.33); purlins scarfed close to a support
    (p50); the longitudinal stability a modern roof needs (p46), which the
    wind braces give. No sizes, levels or trench depths are given: every
    value is chosen (PARAMS).

    What is built at each tie beam, per ``truss``:
    - "collar": two principal rafters, each tenoned (blind, one drawbored
      peg) into the tie's top, halved together at the apex (HalfLap, Fig
      5.33), and a collar tenoned into both (Example 1 draws a pegged
      collar).
    - "king" (Fig 5.35, joints Fig 5.37a): a king post from the tie top to
      the ridge top, tenoned into the tie with a long double-pegged tenon
      (p52), the principals tenoned into its sides (the tenon two thirds of
      the principal's depth from its underside, clear of the head), the
      ridge in a slot in its head (Trench, slot from the end), struts from
      its foot to the principals' undersides under the purlins. The flared
      head of Fig 5.37a is not modelled (the post is as deep as
      KingPostWidth all the way).
    - "queen" (Fig 5.36): queen posts on the tie under the purlins (the
      queen post's axis through the principal's purlin point), tenoned into
      the tie (double-pegged) and up into the principals' undersides, a
      level straining beam tenoned between them StrainingDrop below the
      principals, struts from their feet out to the principals at
      StrutHead, the principals halved at the apex.
    Halved apexes ("collar", "queen") take the ridge seated RidgeSeat into
    them (Trench with SeatInLap on each principal).
    Along each slope a purlin, its faces square to the slope, let into the
    principals' backs by PurlinTrench (Trench); the purlins and the ridge
    are scarfed like the plates. Common rafters between the trusses lie on
    the purlins (their undersides on the purlins' tops, no joint), are
    birdsmouthed over the plates as in the coupled roof, halved at the apex,
    and birdsmouthed over the ridge, which sits in the angle under their
    apex, its depth chosen so its underside lies RidgeSeat below the
    principals' apex. Wind braces lie in the slope between each
    principal and the purlin, towards each neighbouring bay, as thick as
    the trench so they sit between the principal's back plane and the
    purlin's underside, tenoned into the principal's side and the purlin's
    lower face (CompoundBrace); with ``braces="Curved"`` they are curved
    stock (p116) bowing in the slope into the corner between principal and
    purlin by WindBraceRise (``WIND_BOW_FACE``)."""
    t = "tan(%s)" % p("RoofPitch")
    s_ = "sin(%s)" % p("RoofPitch")
    c = "cos(%s)" % p("RoofPitch")
    zt = _sum(p("PostHeight"), p("PlateHeight"))
    hw = "%s / 2" % p("PlateWidth")
    half = "%s / 2" % p("Span")
    span = p("Span")
    # the common rafters' underside: through (plate outer face, plate top -
    # BirdsmouthDepth), at the pitch; the principal's back lies the purlin's
    # projection (depth - trench, square to the slope) below it
    g = "(%s - %s)" % (p("PurlinDepth"), p("PurlinTrench"))
    z_u0 = _sum(zt, "-" + p("BirdsmouthDepth"))
    z_b0 = _sum(z_u0, "-(%s) / (%s)" % (g, c))
    z_p0 = _sum(z_b0, "-(%s / 2) / (%s)" % (p("PrincipalDepth"), c))   # axis at y = -hw

    def zp(y):          # principal axis height at y (side A)
        return _sum(z_p0, "((%s) + %s) * (%s)" % (y, hw, t))

    z_tt = _sum(zt, "-" + p("TieDrop"), p("TieHeight"))                 # tie top
    y_f = "((%s) - (%s)) / (%s) - %s" % (z_tt, z_p0, t, hw)             # foot on the tie top
    z_ap = zp(half)
    # collar: at CollarLevel of the rise from the plate top to the
    # principals' apex (axis), as the coupled roof's
    z_col = _sum(zt, "(%s) * ((%s) - (%s))" % (p("CollarLevel"), z_ap, zt))
    y_col = "((%s) - (%s)) / (%s) - %s" % (z_col, z_p0, t, hw)
    # purlin: at PurlinLevel along the principal's axis, foot to apex; its
    # centre square to the slope from there: half the principal depth to
    # the back, then half the purlin depth less the trench
    lam = p("PurlinLevel")
    y_pa = _sum(y_f, "(%s) * ((%s) - (%s))" % (lam, half, y_f))
    z_pa = _sum(z_tt, "(%s) * ((%s) - (%s))" % (lam, z_ap, z_tt))
    off = "(%s / 2 + %s / 2 - %s)" % (p("PrincipalDepth"), p("PurlinDepth"),
                                      p("PurlinTrench"))
    y_pc = _sum(y_pa, "-(%s) * (%s)" % (s_, off))
    z_pc = _sum(z_pa, "(%s) * (%s)" % (c, off))
    # back of the principal under the purlin's axis, and the wind brace band
    # (half the trench below the back)
    bk = "(%s / 2 - %s / 2)" % (p("PrincipalDepth"), p("PurlinTrench"))
    y_bb = _sum(y_pa, "-(%s) * (%s)" % (s_, bk))
    z_bb = _sum(z_pa, "(%s) * (%s)" % (c, bk))
    # ridge: top at the common rafters' apex underside, deep enough to rest
    # on the principals' apex
    z_ua = _sum(z_u0, "(%s + %s) * (%s)" % (half, hw, t))
    rd = _sum("(%s) / (%s)" % (g, c), p("RidgeSeat"))
    z_r = _sum(z_ua, "-(%s) / 2" % rd)

    def mirror(y):
        return _sum(span, "-(%s)" % y)

    sides = (("A", lambda y: y, 1.0), ("B", mirror, -1.0))
    # purlins and the ridge, scarfed like the plates
    for sn, my, sg in sides:
        split_runs("Purlin" + sn, my(y_pc), z_pc, p("PurlinWidth"), p("PurlinDepth"),
                   "purlin", _mul(sg, p("RoofPitch")))
    split_runs("Ridge", half, z_r, p("RidgeWidth"), rd, "ridge")
    # the feet and collar ends enter at the pitch: the peg goes deeper along
    # the tenon than the TRADA default so it keeps one diameter of timber
    # to the (oblique) mortise face
    mt = {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
          "PegDistance": "30 / sin(%s)" % p("RoofPitch")}
    lap = {"JointType": "HalfLap"}
    # wind brace tenons from both sides of an inner principal must not meet
    wb = {"JointType": "CompoundBrace", "Pegs": 1,
          "TenonDepth": "%s * 0.4" % p("PrincipalWidth")}
    # underside of the principal at a point of its axis (side A): down the
    # slope's normal by half its depth
    def under(y, z):
        return (_sum(y, "(%s) * %s / 2" % (s_, p("PrincipalDepth"))),
                _sum(z, "-(%s) * %s / 2" % (c, p("PrincipalDepth"))))

    def along(frac):    # point of principal A's axis, foot 0 to apex 1
        return (_sum(y_f, "(%s) * ((%s) - (%s))" % (frac, half, y_f)),
                _sum(z_tt, "(%s) * ((%s) - (%s))" % (frac, z_ap, z_tt)))

    kw2 = "%s / 2" % p("KingPostWidth")
    # posts into the tie: the tenon's long side along the tie, pegs across it
    post_mt = {"JointType": "MortiseTenon", "Through": False, "Pegs": 2,
               "TenonAlign": "Mortise member axis"}
    # queen post heads into the principals' undersides, the same way round;
    # they and the principal heads into a king post enter at the pitch off
    # square (the feet at 90 - pitch), hence the peg depth
    head_mt = dict(mt, TenonAlign="Mortise member axis",
                   PegDistance="30 / cos(%s)" % p("RoofPitch"))
    # principal heads into the king post: the tenon two thirds of the
    # principal's depth, from its underside, so the sloping tenon stays
    # clear of the ridge slot above
    king_mt = dict(head_mt, TenonAlign="Member",
                   TenonWidth="%s * 2 / 3" % p("PrincipalDepth"),
                   WidthOffset="-%s / 6" % p("PrincipalDepth"))
    strut_kw = {"JointType": "BraceTenon", "Pegs": 1, "TenonDepth": p("BraceTenonDepth")}
    seat = {"JointType": "Trench", "SeatInLap": True}
    # stub tenons (Hodgson): per receiving timber, a third of its depth
    # the tenon enters
    foot_kw = dict(mt)
    tie_post_kw, prin_head_kw, king_head_kw = dict(post_mt), dict(head_mt), dict(king_mt)
    strain_kw, strut_post_kw, strut_prin_kw = dict(mt), dict(strut_kw), dict(strut_kw)
    if stub:
        third = "%s / 3"
        for kw, into in ((foot_kw, "TieHeight"), (tie_post_kw, "TieHeight"),
                         (prin_head_kw, "PrincipalDepth"), (king_head_kw, "KingPostWidth"),
                         (strain_kw, "KingPostWidth")):
            kw.update(Pegs=0, TenonLength=third % p(into))
            kw.pop("PegDistance", None)
        strut_post_kw.update(Pegs=0, TenonDepth=third % p("KingPostWidth"))
        strut_prin_kw.update(Pegs=0, TenonDepth=third % p("PrincipalDepth"))
        # unpegged, a third into the principal (two from both sides of an
        # inner principal then stay apart)
        wb = dict(wb, Pegs=0, TenonDepth=third % p("PrincipalWidth"))
    for i in range(bays + 1):
        x = _mul(i, p("BayLength"))
        xv = i * vals["BayLength"]
        pa, pb, col = "Principal%dA" % i, "Principal%dB" % i, "TrussCollar%d" % i
        ridge = piece("Ridge", xv)
        if truss == "king":
            # principals stop at the king post's faces (Fig 5.35, 5.37a)
            y_e = _sum(half, "-" + kw2)
            end_a = (x, y_e, zp(y_e))
            end_b = (x, mirror(y_e), zp(y_e))
        else:
            end_a = end_b = (x, half, z_ap)
        members.append(MemberDef(pa, (x, y_f, z_tt), end_a, p("PrincipalWidth"),
                                 p("PrincipalDepth"), role="principal"))
        members.append(MemberDef(pb, (x, mirror(y_f), z_tt), end_b,
                                 p("PrincipalWidth"), p("PrincipalDepth"), role="principal"))
        joints.append(JointDef(pa + "Foot", pa, "Tie%d" % i, dict(foot_kw)))
        joints.append(JointDef(pb + "Foot", pb, "Tie%d" % i, dict(foot_kw)))
        if truss == "collar":
            members.append(MemberDef(col, (x, y_col, z_col), (x, mirror(y_col), z_col),
                                     p("CollarWidth"), p("CollarDepth"), role="collar"))
            joints.append(JointDef(col + "A", col, pa, dict(mt)))
            joints.append(JointDef(col + "B", col, pb, dict(mt)))
        if truss in ("collar", "queen"):
            # principals halved at the apex (Fig 5.33), the ridge seated in it
            joints.append(JointDef("TrussApex%d" % i, pa, pb, dict(lap)))
            if vals["RidgeSeat"] > 0:    # 0: the ridge just rests on the apex
                joints.append(JointDef("RidgeSeat%dA" % i, pa, ridge, dict(seat)))
                joints.append(JointDef("RidgeSeat%dB" % i, pb, ridge, dict(seat)))
        if truss == "king":
            # king post from the tie to the ridge top: long double-pegged
            # tenon into the tie (p52), principals tenoned into its sides,
            # the ridge in a slot in its head (Fig 5.37a), struts from its
            # foot to the principals under the purlins (Fig 5.35)
            kp = "KingPost%d" % i
            members.append(MemberDef(kp, (x, half, z_tt), (x, half, z_ua),
                                     p("KingPostWidth"), p("PrincipalWidth"), role="kingpost"))
            joints.append(JointDef(kp + "Foot", kp, "Tie%d" % i, dict(tie_post_kw)))
            joints.append(JointDef(pa + "Head", pa, kp, dict(king_head_kw)))
            joints.append(JointDef(pb + "Head", pb, kp, dict(king_head_kw)))
            joints.append(JointDef(kp + "Ridge", kp, ridge, {"JointType": "Trench"}))
            hy, hz = under(y_pa, z_pa)
            fz = _sum(z_tt, p("StrutFoot"))
            for sn, my, post_y in (("A", lambda y: y, _sum(half, "-" + kw2)),
                                   ("B", mirror, _sum(half, "-" + kw2))):
                st = "Strut%d%s" % (i, sn)
                members.append(MemberDef(st, (x, my(hy), hz), (x, my(post_y), fz),
                                         p("StrutWidth"), p("StrutDepth"), role="strut"))
                joints.append(JointDef(st + "Post", st, kp, dict(strut_post_kw)))
                joints.append(JointDef(st + "Principal", st, pa if sn == "A" else pb,
                                       dict(strut_prin_kw)))
        if truss == "queen":
            # queen posts under the purlins, tenoned into the tie and up into
            # the principals; a straining beam between their heads; struts
            # from their feet out to the principals (Fig 5.36)
            yq = y_pa

            def under_at(y):    # principal A's underside height at y
                return _sum(zp(y), "-(%s / 2) / (%s)" % (p("PrincipalDepth"), c))
            zq_top = under_at(yq)
            yi = _sum(yq, kw2)                       # inner face
            zi = under_at(yi)
            z_sb = _sum(zi, "-" + p("StrainingDrop"), "-%s / 2" % p("StrainingDepth"))
            sb = "StrainingBeam%d" % i
            members.append(MemberDef(sb, (x, yi, z_sb), (x, mirror(yi), z_sb),
                                     p("PrincipalWidth"), p("StrainingDepth"),
                                     role="straining"))
            sy, sz = along(p("StrutHead"))
            hy, hz = under(sy, sz)
            fz = _sum(z_tt, p("StrutFoot"))
            for sn, my in (("A", lambda y: y), ("B", mirror)):
                qp = "QueenPost%d%s" % (i, sn)
                prin = pa if sn == "A" else pb
                members.append(MemberDef(qp, (x, my(yq), z_tt), (x, my(yq), zq_top),
                                         p("KingPostWidth"), p("PrincipalWidth"),
                                         role="queenpost"))
                joints.append(JointDef(qp + "Foot", qp, "Tie%d" % i, dict(tie_post_kw)))
                joints.append(JointDef(qp + "Head", qp, prin, dict(prin_head_kw)))
                joints.append(JointDef(sb + sn, sb, qp, dict(strain_kw)))
                st = "Strut%d%s" % (i, sn)
                members.append(MemberDef(st, (x, my(hy), hz),
                                         (x, my(_sum(yq, "-" + kw2)), fz),
                                         p("StrutWidth"), p("StrutDepth"), role="strut"))
                joints.append(JointDef(st + "Post", st, qp, dict(strut_post_kw)))
                joints.append(JointDef(st + "Principal", st, prin, dict(strut_prin_kw)))
        for sn, my, sg in sides:
            prin = pa if sn == "A" else pb
            joints.append(JointDef("Trench%s%d" % (sn, i), prin, piece("Purlin" + sn, xv),
                                   {"JointType": "Trench"}))
            # wind braces towards each neighbouring bay, drawn head (on the
            # purlin's lower face) to foot (on the principal's side)
            for d, ok in ((+1.0, i < bays), (-1.0, i > 0)):
                if not ok:
                    continue
                nm = "WindBrace%s%d%s" % (sn, i, "R" if d > 0 else "L")
                face = _sum(x, _mul(d, "%s / 2" % p("PrincipalWidth")))
                hx = _sum(face, _mul(d, p("WindBraceReach")))
                # along the slope (up-slope unit (cos, sin) in y, z on side
                # A) from the band point under the purlin's axis
                down = "(%s / 2)" % p("PurlinWidth")
                foot_s = "(%s / 2 + %s)" % (p("PurlinWidth"), p("WindBraceDrop"))
                hy = _sum(y_bb, "-(%s) * (%s)" % (c, down))
                hz = _sum(z_bb, "-(%s) * (%s)" % (s_, down))
                fy = _sum(y_bb, "-(%s) * (%s)" % (c, foot_s))
                fz = _sum(z_bb, "-(%s) * (%s)" % (s_, foot_s))
                # roll so the brace's thickness runs square to the slope:
                # 90 + atan(u_x tan(pitch)) on side A, 90 - ... on side B,
                # u_x the brace's direction cosine along X (derived in
                # CLAUDE.md piece 11, checked by the tests)
                ux = "(%s) / sqrt(%s * %s + %s * %s)" % (
                    _mul(-d, p("WindBraceReach")), p("WindBraceReach"), p("WindBraceReach"),
                    p("WindBraceDrop"), p("WindBraceDrop"))
                # (FreeCAD needs the unit: atan gives an angle, 90 alone is a
                # number; verified on 1.1.4, "90 + atan(1)" is invalid)
                roll = "90 deg %s atan((%s) * (%s))" % ("+" if sg > 0 else "-", ux, t)
                wcurve = None
                if braces == "Curved":
                    # curved wind braces (p116), bowing in the slope into the
                    # corner between principal and purlin
                    wcurve = {"Curve": core.ARCHED_AXIS, "Rise": p("WindBraceRise"),
                              "StraightEnds": p("BraceStraightEnds"),
                              "CurveFace": WIND_BOW_FACE[(sn, d > 0)]}
                members.append(MemberDef(nm, (hx, my(hy), hz), (face, my(fy), fz),
                                         p("PurlinTrench"), p("WindBraceDepth"), roll,
                                         curve=wcurve, role="windbrace"))
                joints.append(JointDef(nm + "Principal", nm, prin, dict(wb)))
                hxv = xv + d * (vals["PrincipalWidth"] / 2 + vals["WindBraceReach"])
                joints.append(JointDef(nm + "Purlin", nm, piece("Purlin" + sn, hxv), dict(wb)))
    # common rafters between the trusses (as the coupled roof, no collars),
    # on the purlins, birdsmouthed over plate and ridge, halved at the apex
    hd = "%s / 2" % p("RafterDepth")
    base = _sum(z_u0, "(%s) * (%s) * (%s)" % (s_, hd, t), "(%s) * (%s)" % (c, hd))

    def axis_z(dd):
        return _sum(base, "(%s) * (%s)" % (dd, t))

    foot_d = "-" + p("RafterOverhang")
    apex_d = _sum(half, hw)
    z_foot, z_apex = axis_z(foot_d), axis_z(apex_d)
    y_foot_a = _sum("-" + hw, foot_d)
    y_foot_b = _sum(span, hw, p("RafterOverhang"))
    n = max(2, int(math.ceil(vals["BayLength"] / vals["RafterSpacing"] - 1e-9)))
    for i in range(bays):
        for k in range(1, n):
            x = _sum(_mul(i, p("BayLength")), "%s * %d / %d" % (p("BayLength"), k, n))
            xv = i * vals["BayLength"] + vals["BayLength"] * k / n
            ra, rb = "Rafter%d_%dA" % (i, k), "Rafter%d_%dB" % (i, k)
            members.append(MemberDef(ra, (x, y_foot_a, z_foot), (x, half, z_apex),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            members.append(MemberDef(rb, (x, y_foot_b, z_foot), (x, half, z_apex),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            joints.append(JointDef(ra + "Seat", ra, piece("PlateA", xv),
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef(rb + "Seat", rb, piece("PlateB", xv),
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef(ra + "Ridge", ra, piece("Ridge", xv),
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef(rb + "Ridge", rb, piece("Ridge", xv),
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef("Apex%d_%d" % (i, k), ra, rb, dict(lap)))


# A brace is drawn from its head (on the beam) down to its foot (on the
# post). It falls towards the post, so its frame's z (square to the axis,
# upwards) leans towards the corner between beam and post: a curved brace
# bowing to +z bows into that corner, as arch braces do (Figs 5.16, 5.19).
BOW_FACE = "+z"
# Wind braces lie in the slope with their depth (member z) in it too; which
# way +z points there depends on the side and the direction, so the face is
# per (side, towards +X) (checked by tests/test_frames.py: the arc's middle
# lies nearer the corner between principal and purlin than the chord's).
WIND_BOW_FACE = {("A", True): "+z", ("A", False): "-z", ("B", True): "-z",
                 ("B", False): "+z"}


# ------------------------------------------------------------ evaluation
_NAME = re.compile(r"%s\.([A-Za-z_]\w*)" % SHEET)


def evaluate(expr, values=None):
    """Value of a generator expression with the given parameter values
    (defaults for missing ones). Numbers pass through."""
    if isinstance(expr, (int, float)):
        return float(expr)
    vals = dict(DEFAULTS)
    vals.update(values or {})
    py = _NAME.sub(lambda m: repr(float(vals[m.group(1)])), expr)
    py = re.sub(r"(\d)\s*deg\b", r"\1", py)      # angles in degrees, as FreeCAD's
    if re.search(r"[A-Za-z_]", re.sub(r"\b(sin|cos|tan|atan|sqrt)\(", "(",
                                       py.replace("e+", "").replace("e-", ""))):
        raise ValueError("unknown name in %r" % expr)
    # FreeCAD's expressions take a plain number in sin/cos/tan as degrees
    # (verified on 1.1.4: tan(45) = 1)
    fns = {"sqrt": math.sqrt, "sin": lambda a: math.sin(math.radians(a)),
           "cos": lambda a: math.cos(math.radians(a)),
           "tan": lambda a: math.tan(math.radians(a)),
           "atan": lambda v: math.degrees(math.atan(v))}
    return float(eval(py, {"__builtins__": {}}, fns))


def member_frames(members, values=None):
    """{name: core.MemberFrame} of the generator's members at the given
    parameter values."""
    out = {}
    for m in members:
        ev = lambda e: evaluate(e, values)  # noqa: E731
        jowl = None
        if m.jowl:
            jowl = core.Jowl(m.jowl["End"] == "End", m.jowl["Face"], ev(m.jowl["Size"]),
                             ev(m.jowl["Length"]), ev(m.jowl["Taper"]))
        curve = None
        if m.curve:
            curve = core.Curve(m.curve["Curve"], m.curve["CurveFace"], ev(m.curve["Rise"]),
                               ev(m.curve.get("StraightEnds", 0.0)))
        out[m.name] = core.member_frame(tuple(ev(c) for c in m.start),
                                        tuple(ev(c) for c in m.end), ev(m.width),
                                        ev(m.height), ev(m.roll), jowl, curve)
    return out
