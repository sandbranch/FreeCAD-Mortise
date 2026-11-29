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
  birdsmouth).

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
)
DEFAULTS = {k: v for k, v, _ in PARAMS}
BRACES = ("Straight", "Curved", "None")
ROOFS = ("None", "Coupled rafters")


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


def _scarf_clear(vals, off, braced):
    """True when a plate scarf ``off`` past a post meets neither the tying
    joint's teazle mortise nor the wall brace's head tenon: both laid out
    purely on a stand-in post, plate pieces and brace (the real joint
    types, the real conflict check)."""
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
            br = core.member_frame((face + vals["WallBraceReach"], 0, H),
                                   (face, 0, H - vals["WallBraceDrop"]),
                                   vals["BraceWidth"], vals["BraceDepth"])
            for nm, items, plate in (("B", items_b, b), ("B", items_a, a)):
                try:
                    r = joints.layout("BraceTenon", br, plate, Pegs=2,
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


def scarf_offset(vals, kind, braced):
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
    if kind == "sill":
        return (vals["PostSize"] / 2 + gap + half_l + vals["SillHeight"] / 4,
                _sum("%s / 2" % p("PostSize"), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                     "%s / 4" % p("SillHeight")))
    lean = vals["PlateHeight"] / 4
    a_val = vals["TieWidth"] / 2 + gap + half_l + lean
    a_expr = _sum("%s / 2" % p("TieWidth"), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                  "%s / 4" % p("PlateHeight"))
    if _scarf_clear(vals, a_val, braced):
        return a_val, a_expr
    drop, reach = vals["WallBraceDrop"], vals["WallBraceReach"]
    fp = vals["BraceDepth"] / 2 * math.hypot(drop, reach) / drop
    fp_expr = "(%s / 2) * sqrt((%s) * (%s) + (%s) * (%s)) / (%s)" % (
        p("BraceDepth"), p("WallBraceDrop"), p("WallBraceDrop"), p("WallBraceReach"),
        p("WallBraceReach"), p("WallBraceDrop"))
    return (vals["PostSize"] / 2 + reach + fp + gap + half_l + lean,
            _sum("%s / 2" % p("PostSize"), p("WallBraceReach"), fp_expr, p("ScarfGap"),
                 "%s / 2" % p("ScarfLength"), "%s / 4" % p("PlateHeight")))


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


def box_frame(bays=1, braces="Straight", sills=True, roof="None", values=None):
    """Members, joints and tying joints of a box frame (see module doc).
    ``values``: parameter values deciding the topology (where plates and
    sills are scarfed, how many rafters a bay gets); positions stay
    expressions in the sheet."""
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

    def split_runs(base, y, z, w, h, role):
        """One member per piece between scarfs, BridleScarf joints between."""
        off_v, off_e = scarf_offset(vals, role, braces != "None")
        splits = _pieces(lo_v, hi_v, posts_v, vals, off_v)
        xs = [length_lo] + [_sum(_mul(i, p("BayLength")), off_e)
                            for i, _x in splits] + [length_hi]
        xv = [lo_v] + [x for _i, x in splits] + [hi_v]
        names = [base] if len(xs) == 2 else ["%s%d" % (base, k + 1) for k in range(len(xs) - 1)]
        for k, nm in enumerate(names):
            members.append(MemberDef(nm, (xs[k], y, z), (xs[k + 1], y, z), w, h, role=role))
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
    if roof != "None":
        _coupled_roof(bays, vals, members, joints, piece)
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


# A brace is drawn from its head (on the beam) down to its foot (on the
# post). It falls towards the post, so its frame's z (square to the axis,
# upwards) leans towards the corner between beam and post: a curved brace
# bowing to +z bows into that corner, as arch braces do (Figs 5.16, 5.19).
BOW_FACE = "+z"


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
    if re.search(r"[A-Za-z_]", re.sub(r"\b(sin|cos|tan|sqrt)\(", "(",
                                       py.replace("e+", "").replace("e-", ""))):
        raise ValueError("unknown name in %r" % expr)
    # FreeCAD's expressions take a plain number in sin/cos/tan as degrees
    # (verified on 1.1.4: tan(45) = 1)
    fns = {"sqrt": math.sqrt, "sin": lambda a: math.sin(math.radians(a)),
           "cos": lambda a: math.cos(math.radians(a)),
           "tan": lambda a: math.tan(math.radians(a))}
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
                                        ev(m.height), m.roll, jowl, curve)
    return out
