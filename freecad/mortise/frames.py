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
Plates and sills run in one length over all bays (no scarf yet).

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
)
DEFAULTS = {k: v for k, v, _ in PARAMS}
BRACES = ("Straight", "Curved", "None")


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


def box_frame(bays=1, braces="Straight", sills=True):
    """Members, joints and tying joints of a box frame (see module doc)."""
    if int(bays) < 1:
        raise ValueError("a frame needs at least one bay")
    if braces not in BRACES:
        raise ValueError("braces must be one of %s" % ", ".join(BRACES))
    bays = int(bays)
    H = p("PostHeight")
    head = _sum(H, p("PlateHeight"), "-" + p("TieDrop"))     # post top = tie underside
    plate_z = _sum(H, "%s / 2" % p("PlateHeight"))
    tie_z = _sum(head, "%s / 2" % p("TieHeight"))
    rows = (("A", "0", +1.0, 90.0), ("B", p("Span"), -1.0, -90.0))
    members, joints, tyings = [], [], []
    length_lo = "-" + p("PlateOverhang")
    length_hi = _sum(_mul(bays, p("BayLength")), p("PlateOverhang"))
    jowl = {"Size": p("JowlSize"), "Length": p("JowlLength"), "Taper": p("JowlTaper"),
            "Face": "+z", "End": "End"}
    for rn, y, inward, roll in rows:
        members.append(MemberDef("Plate" + rn, (length_lo, y, plate_z), (length_hi, y, plate_z),
                                 p("PlateWidth"), p("PlateHeight"), role="plate"))
        if sills:
            sz = "-%s / 2" % p("SillHeight")
            members.append(MemberDef("Sill" + rn, (length_lo, y, sz), (length_hi, y, sz),
                                     p("SillWidth"), p("SillHeight"), role="sill"))
        for i in range(bays + 1):
            x = _mul(i, p("BayLength"))
            # Roll turns the post so its +z (the jowl face) points into the
            # building: a vertical member's z is global X before Roll
            members.append(MemberDef("Post%s%d" % (rn, i), (x, y, "0"), (x, y, head),
                                     p("PostSize"), p("PostSize"), roll, jowl=dict(jowl),
                                     role="post"))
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
            tyings.append(TyingDef("Tying%s%d" % (rn, i), post, "Plate" + rn, "Tie%d" % i))
            if sills:
                joints.append(JointDef("Foot%s%d" % (rn, i), post, "Sill" + rn,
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
                joints.append(JointDef(nm + "Plate", nm, "Plate" + rn, dict(brace_kw)))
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
    return members, joints, tyings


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
    if re.search(r"[A-Za-z_]", py.replace("e+", "").replace("e-", "")):
        raise ValueError("unknown name in %r" % expr)
    return float(eval(py, {"__builtins__": {}}, {}))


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
