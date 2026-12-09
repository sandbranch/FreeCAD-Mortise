"""German collar beam roof (Kehlbalkendach) generator, pure Python, no
FreeCAD import: pathway step 4. Sources and the basis of every dimension
are in docs/german-roof-sources.md; the short version is below.

``collar_roof(bays, stuhl, couples, wallplates, headbraces, values)``
returns members and joints like ``crucks.cruck_frame``: every coordinate
and size an expression in the parameters (``PARAMS``), bound to the
FrameParams sheet by ``features.make_german_roof``, so the roof stays
parametric (A3: joints read Member parameters only).

What it is (Holzer, Statische Beurteilung historischer Tragwerke 2, 2015):
a rafter roof (Sparrendach) of rafter couples, each pair standing on its
own tie beam (Zerrbalken, Dachbalken) and joined by a collar
(Kehlbalken); no ridge, no purlins. The worked example (pp162-166, Bild
5.45, 5.51): 10 m span, 7.50 m high (about 56 deg), couples 0.90 m apart,
every timber 16/16 except the ties 24/36, the collar at half height (5.00
m long between the rafter axes). With a standing Stuhl (stehender Stuhl,
Bild 5.51) every third couple is a Binder (2.70 m): two upright posts 2.80
m in from the feet stand on a sill (Schwelle) lying on the ties and carry
a plate (Rähm) under the collars, tenoned into both (p166); rafter
parallel struts (Steigstreben) run from the tie 1.00 m in from the foot to
the collar 0.70 m inside the post, lapped over the post (p166). Collars are
cogged onto the plate (p190); head braces (Kopfbänder) between post and
plate brace it lengthwise (p140).

Joints (all recording the Holzer tradition, ``TRADITION``):
- rafter foot: blind tenon into the tie top, one peg (p131: the standard
  rafter foot until the 19th century, a plain tenon without Versatz, the
  mortise close to the tie end);
- apex: rafters halved together, pegged (p124, Bild 5.12);
- collar to rafter: half lapped (Anblattung), pegged (p123-124: the oldest
  roofs lap their joints; laps always pegged);
- Steigstrebe: lapped onto the tie and the collar at its ends and over the
  post where it crosses it, pegged (p166, Anblattungen);
- collar on plate, sill on tie, tie on wall plate (Mauerlatte): cogs
  (Verkämmung, p190; Opderbecke, Der Holzbau, p45: the housings
  2 to 3 cm deep; Bild 5.10: tie and wall plate);
- post foot and head: tenoned into sill and plate, pegged (p166);
- head brace: BraceTenon both ends, pegged (p190-191 tenoned with a
  Versatz; the Versatz is not modelled).

The Binder timbers share one face (the Bundseite, +x): the tie, wider than
the rest, is set back so its +x face is flush with the rafters', and the
Steigstreben are lapped in from that face, flush with it (half their
thickness let into tie, post and collar).

Longitudinal timbers (wall plates, sill, plate) are one piece each; no
scarf yet.
"""

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _mul, _sum, p

STUHLS = ("Standing", "Lying", "None")
TRADITION = traditions.HOLZER.name

PARAMS = (
    ("Span", 10000.0, "rafter axes on the tie top, A side to B side (Holzer p162: "
                      "10 m)"),
    ("RidgeHeight", 7500.0, "rafter axes' apex above the tie top (p162: 7.50 m, "
                            "about 56 deg)"),
    ("CoupleSpacing", 900.0, "rafter couple spacing (p162: 0.90 m; p191: 3 Fuss, "
                             "about 90 cm)"),
    ("RafterWidth", 160.0, "rafter thickness (p162: 16/16)"),
    ("RafterDepth", 160.0, "rafter depth"),
    ("TieWidth", 240.0, "tie beam thickness (p162: 24/36)"),
    ("TieDepth", 360.0, "tie beam depth"),
    ("TieOverhang", 400.0, "tie past the rafter axis's foot point (p131: the "
                           "mortise close to the tie end; chosen)"),
    ("CollarHeight", 3750.0, "collar axis above the tie top (Bild 5.45: half the "
                             "height)"),
    ("CollarWidth", 160.0, "collar thickness"),
    ("CollarDepth", 160.0, "collar depth"),
    ("CogDepth", 25.0, "depth of every cog housing (Opderbecke, Der Holzbau p45: 2 to 3 cm; "
                       "Holzer p190: about one inch)"),
    ("WallPlateInset", 0.0, "wall plate axis from the foot point (chosen: under the "
                            "rafter foot)"),
    ("WallPlateWidth", 160.0, "wall plate (Mauerlatte) width (chosen)"),
    ("WallPlateHeight", 160.0, "wall plate height (chosen)"),
    ("PostInset", 2800.0, "Stuhl post axis from the foot point (Bild 5.51: 2.80 m)"),
    ("PostWidth", 160.0, "Stuhl post size along the building"),
    ("PostDepth", 160.0, "Stuhl post size across the building"),
    ("SillWidth", 160.0, "Stuhl sill (Schwelle) width"),
    ("SillHeight", 160.0, "Stuhl sill height"),
    ("PlateWidth", 160.0, "Stuhl plate (Rähm) width"),
    ("PlateHeight", 160.0, "Stuhl plate height"),
    ("StrutFoot", 1000.0, "Steigstrebe axis on the tie top from the foot point "
                          "(Bild 5.51: 1.00 m); it runs parallel to the rafters"),
    ("StrutWidth", 160.0, "Steigstrebe thickness"),
    ("StrutDepth", 160.0, "Steigstrebe depth"),
    ("HeadBraceDrop", 500.0, "head brace foot on the post below the plate (chosen: "
                             "clear of the Steigstrebe's lap)"),
    ("HeadBraceReach", 500.0, "head brace head along the plate from the post face "
                              "(chosen)"),
    ("HeadBraceWidth", 160.0, "head brace thickness"),
    ("HeadBraceDepth", 160.0, "head brace depth"),
    ("LyingGap", 20.0, "lying Stuhl: air gap between the Binder rafter's underside "
                       "and the post's back (Holzer p187: the rafter often lies "
                       "directly on the post, sometimes with an air gap; 20 chosen)"),
    ("LyingPostWidth", 200.0, "lying Stuhl post thickness (p220: 20/30, strong "
                              "timbers usual)"),
    ("LyingPostDepth", 300.0, "lying Stuhl post depth"),
    ("SpannriegelDrop", 100.0, "Spannriegel top below the plate's underside (chosen: "
                               "the plate sits on the post head; Holzer only keeps "
                               "Spannriegel and collar apart, p220)"),
    ("SpannriegelWidth", 160.0, "Spannriegel thickness"),
    ("SpannriegelDepth", 160.0, "Spannriegel depth"),
    ("KneeBraceFoot", 2400.0, "lying Stuhl head brace: its axis meets the post axis at "
                              "this height (Bild 6.40: about 2.6 m; chosen lower with "
                              "the lower Spannriegel)"),
    ("KneeBraceHead", 4000.0, "lying Stuhl head brace: its axis meets the Spannriegel "
                              "axis this far from the foot point (Bild 6.40: about "
                              "4.0 m)"),
    ("KneeBraceWidth", 160.0, "lying Stuhl head brace thickness"),
    ("KneeBraceDepth", 160.0, "lying Stuhl head brace depth"),
    ("LongOverhang", 300.0, "wall plates, sill and plate past the end couples "
                            "(chosen)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}
LAP_PEGS = 1        # Holzer p124: laps always pegged; one chosen


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def collar_roof(bays=2, stuhl="Standing", couples=3, wallplates=True, headbraces=True,
                values=None):
    """Members and joints of a collar beam roof (see module doc). ``bays``
    Binder intervals, ``couples`` rafter couple spacings per bay (Holzer
    p165: every third couple a Binder; p191: two to four empty couples
    between). Without a Stuhl every couple is alike. Returns
    (members, joints, [])."""
    bays, couples = int(bays), int(couples)
    if bays < 1:
        raise ValueError("a roof needs at least one bay")
    if couples < 1:
        raise ValueError("a bay needs at least one couple spacing")
    if stuhl not in STUHLS:
        raise ValueError("stuhl must be one of %s" % ", ".join(STUHLS))
    vals = dict(DEFAULTS)
    vals.update(values or {})
    if stuhl == "Standing":
        _check_stuhl(vals)
    elif stuhl == "Lying":
        _check_lying(vals)
    members, joints = [], []
    span, half = p("Span"), "%s / 2" % p("Span")
    t = "(%s / (%s))" % (p("RidgeHeight"), half)          # tan(pitch)
    sin_ = "sin(atan(%s))" % t

    def mirror(y):
        return _sum(span, "-(%s)" % y)

    n_couples = bays * couples + 1
    x_lo = "-" + p("LongOverhang")
    x_hi = _sum(_mul(n_couples - 1, p("CoupleSpacing")), p("LongOverhang"))
    # tie: top at z = 0, set back so its +x face is flush with the rafters'
    tie_dx = "-(%s - %s) / 2" % (p("TieWidth"), p("RafterWidth"))
    z_tie = "-%s / 2" % p("TieDepth")
    z_col = p("CollarHeight")
    y_col = "(%s) / %s" % (z_col, t)                       # collar end on the axis
    # Stuhl: plate top CogDepth above the collar underside, sill bottom
    # CogDepth below the tie top
    z_plate_top = _sum(z_col, "-%s / 2" % p("CollarDepth"), p("CogDepth"))
    z_plate = _sum(z_plate_top, "-%s / 2" % p("PlateHeight"))
    z_plate_bot = _sum(z_plate_top, "-" + p("PlateHeight"))
    z_sill = _sum("-" + p("CogDepth"), "%s / 2" % p("SillHeight"))
    z_sill_top = _sum("-" + p("CogDepth"), p("SillHeight"))
    z_wp = _sum("-" + p("TieDepth"), p("CogDepth"), "-%s / 2" % p("WallPlateHeight"))
    sides = (("A", lambda y: y), ("B", mirror))

    cog = {"JointType": "Cog"}
    lap = {"JointType": "HalfLap", "Pegs": LAP_PEGS}
    # the rafter enters the tie top at the pitch: the peg goes deeper along
    # the tenon so it keeps one 24 mm diameter of timber (centre 1.5 D) to
    # the oblique mortise face
    foot = {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
            "PegDistance": "36 / %s" % sin_}
    post_mt = {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
               "TenonAlign": "Mortise member axis"}
    # head braces: at the plate the tradition's tenon; at the post two of
    # them enter an inner post from opposite faces, so each tenon is at most
    # 0.45 of the post deep with a 5 mm clearance (two of them leave 6 mm
    # between at 160), still long enough for the peg's relish
    brace = {"JointType": "BraceTenon", "Pegs": 1}
    brace_foot = dict(brace, TenonDepth="%s * 0.45" % p("PostWidth"),
                      MortiseClearance=5.0)

    # ---- longitudinal timbers
    if wallplates:
        for sn, my in sides:
            members.append(MemberDef("WallPlate" + sn, (x_lo, my(p("WallPlateInset")), z_wp),
                                     (x_hi, my(p("WallPlateInset")), z_wp),
                                     p("WallPlateWidth"), p("WallPlateHeight"), role="plate"))
    # lying Stuhl: posts parallel to the rafters, LyingGap under them; the plate
    # centred on the post axis half a tenon above its underside, so the
    # short tenon turned along the plate stays inside its width
    # the post's axis meets the tie top this far in from the foot point
    lying_foot = "(%s / 2 + %s / 2 + %s) / %s" % (p("RafterDepth"), p("LyingPostDepth"),
                                                  p("LyingGap"), sin_)

    def y_lying(z):
        return _sum(lying_foot, "(%s) / %s" % (z, t))

    z_sr = _sum(z_plate_bot, "-" + p("SpannriegelDrop"), "-%s / 2" % p("SpannriegelDepth"))
    if stuhl == "Lying":
        for sn, my in sides:
            y = my(y_lying(_sum(z_plate_bot, "30")))
            members.append(MemberDef("StuhlPlate" + sn, (x_lo, y, z_plate),
                                     (x_hi, y, z_plate), p("PlateWidth"),
                                     p("PlateHeight"), role="plate"))
    if stuhl == "Standing":
        for sn, my in sides:
            y = my(p("PostInset"))
            members.append(MemberDef("StuhlSill" + sn, (x_lo, y, z_sill), (x_hi, y, z_sill),
                                     p("SillWidth"), p("SillHeight"), role="sill"))
            members.append(MemberDef("StuhlPlate" + sn, (x_lo, y, z_plate),
                                     (x_hi, y, z_plate), p("PlateWidth"),
                                     p("PlateHeight"), role="plate"))

    # ---- couples
    for i in range(n_couples):
        x = _mul(i, p("CoupleSpacing"))
        binder = stuhl != "None" and i % couples == 0
        tie, col = "Tie%d" % i, "Collar%d" % i
        ra, rb = "Rafter%dA" % i, "Rafter%dB" % i
        xt = _sum(x, tie_dx)
        members.append(MemberDef(tie, (xt, "-" + p("TieOverhang"), z_tie),
                                 (xt, _sum(span, p("TieOverhang")), z_tie),
                                 p("TieWidth"), p("TieDepth"), role="tie"))
        members.append(MemberDef(ra, (x, "0", "0"), (x, half, p("RidgeHeight")),
                                 p("RafterWidth"), p("RafterDepth"), role="rafter"))
        members.append(MemberDef(rb, (x, span, "0"), (x, half, p("RidgeHeight")),
                                 p("RafterWidth"), p("RafterDepth"), role="rafter"))
        members.append(MemberDef(col, (x, y_col, z_col), (x, mirror(y_col), z_col),
                                 p("CollarWidth"), p("CollarDepth"), role="collar"))
        joints.append(JointDef(ra + "Foot", ra, tie, dict(foot)))
        joints.append(JointDef(rb + "Foot", rb, tie, dict(foot)))
        joints.append(JointDef("Apex%d" % i, ra, rb, dict(lap)))
        joints.append(JointDef(col + "A", col, ra, dict(lap)))
        joints.append(JointDef(col + "B", col, rb, dict(lap)))
        for sn, _my in sides:
            if wallplates:
                joints.append(JointDef(tie + "Wall" + sn, tie, "WallPlate" + sn, dict(cog)))
            if stuhl == "Standing":
                joints.append(JointDef(tie + "Sill" + sn, "StuhlSill" + sn, tie, dict(cog)))
            if stuhl != "None":
                joints.append(JointDef(col + "Plate" + sn, col, "StuhlPlate" + sn,
                                       dict(cog)))
        if not binder:
            continue
        if stuhl == "Lying":
            _lying_binder(i, x, tie, sides, members, joints, headbraces, y_lying, z_sr,
                          z_plate_bot, foot, lying_foot)
            continue
        # ---- Binder: posts, Steigstreben, head braces
        for sn, my in sides:
            post, strut = "Post%d%s" % (i, sn), "Strut%d%s" % (i, sn)
            y = my(p("PostInset"))
            members.append(MemberDef(post, (x, y, z_sill_top), (x, y, z_plate_bot),
                                     p("PostWidth"), p("PostDepth"), role="post"))
            joints.append(JointDef(post + "Foot", post, "StuhlSill" + sn, dict(post_mt)))
            joints.append(JointDef(post + "Head", post, "StuhlPlate" + sn, dict(post_mt)))
            # Steigstrebe: parallel to the rafters, from StrutFoot on the tie
            # top to the collar; lapped from the Bundseite (+x), flush with it
            ys = my(p("StrutFoot"))
            yc = my(_sum(p("StrutFoot"), "(%s) / %s" % (z_col, t)))
            members.append(MemberDef(strut, (x, ys, "0"), (x, yc, z_col),
                                     p("StrutWidth"), p("StrutDepth"), role="brace"))
            # (LapFlip: the strut keeps its +x half, so tie, post and collar
            # are housed from their +x faces; the other way the tie's
            # housing would lie inside it, behind its +x face. The lap's
            # normal follows the strut's direction, so the mirrored B side
            # needs the opposite flip; tests check every strut lap)
            flush = dict(lap, LapFlip=(sn == "A"))
            joints.append(JointDef(strut + "Tie", strut, tie, dict(flush)))
            joints.append(JointDef(strut + "Post", strut, post, dict(flush)))
            joints.append(JointDef(strut + "Collar", strut, col, dict(flush)))
            if not headbraces:
                continue
            for k, sg in ((0, -1.0), (1, 1.0)):
                if (i == 0 and sg < 0) or (i == n_couples - 1 and sg > 0):
                    continue         # gable Binder: inwards only
                hb = "HeadBrace%d%s%d" % (i, sn, k)
                xf = _sum(x, _mul(sg, "%s / 2" % p("PostWidth")))
                xh = _sum(x, _mul(sg, _sum("%s / 2" % p("PostWidth"),
                                           p("HeadBraceReach"))))
                members.append(MemberDef(hb, (xf, y, _sum(z_plate_bot,
                                                          "-" + p("HeadBraceDrop"))),
                                         (xh, y, z_plate_bot), p("HeadBraceWidth"),
                                         p("HeadBraceDepth"), role="brace"))
                joints.append(JointDef(hb + "Foot", hb, post, dict(brace_foot)))
                joints.append(JointDef(hb + "Head", hb, "StuhlPlate" + sn, dict(brace)))
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _lying_binder(i, x, tie, sides, members, joints, headbraces, y_lying, z_sr,
                  z_plate_bot, foot, lying_foot):
    """A Binder's lying Stuhl (Holzer Bild 6.40): two posts lying parallel to
    the rafters, each tenoned into the tie and up into the plate, a level
    Spannriegel tenoned between them under the plate, head braces from the
    posts to the Spannriegel. The post's foot tenon is not pegged (p187);
    the Spannriegel's tenon runs through a slot in the post head, a third of
    the post thick, pegged (p189), 36 / sin(pitch) along it since it enters
    at the pitch off square."""
    # into the plate's underside at the pitch: a short tenon turned along
    # the plate, so it stays inside the plate's width; too short to keep a
    # 24 mm peg's relish, so unpegged (chosen; the collars cogged on top hold
    # the plate down)
    # Thickness 60, not the tradition's third (67): across a 160 plate the
    # sloping tenon drifts 34 mm over its 60 mm and a third breaks out
    up = {"JointType": "MortiseTenon", "Through": False, "Pegs": 0,
          "TenonAlign": "Mortise member axis", "TenonLength": 60.0, "Thickness": 60.0}
    brace = {"JointType": "BraceTenon", "Pegs": 1}
    post_foot = dict(foot, Pegs=0)
    sr_tenon = dict(foot, Through=True)
    sr = "Spannriegel%d" % i
    ya, yb = sides[0][1](y_lying(z_sr)), sides[1][1](y_lying(z_sr))
    members.append(MemberDef(sr, (x, ya, z_sr), (x, yb, z_sr), p("SpannriegelWidth"),
                             p("SpannriegelDepth"), role="strut"))
    for sn, my in sides:
        post = "Post%d%s" % (i, sn)
        members.append(MemberDef(post, (x, my(lying_foot), "0"),
                                 (x, my(y_lying(z_plate_bot)), z_plate_bot),
                                 p("LyingPostWidth"), p("LyingPostDepth"), role="post"))
        joints.append(JointDef(post + "Foot", post, tie, post_foot))
        joints.append(JointDef(post + "Head", post, "StuhlPlate" + sn, dict(up)))
        joints.append(JointDef(sr + sn, sr, post, dict(sr_tenon)))
        if headbraces:
            kb = "KneeBrace%d%s" % (i, sn)
            members.append(MemberDef(kb, (x, my(y_lying(p("KneeBraceFoot"))),
                                          p("KneeBraceFoot")),
                                     (x, my(p("KneeBraceHead")), z_sr),
                                     p("KneeBraceWidth"), p("KneeBraceDepth"), role="brace"))
            joints.append(JointDef(kb + "Foot", kb, post, dict(brace)))
            joints.append(JointDef(kb + "Head", kb, sr, dict(brace)))


def _check_lying(v):
    """Refuse a lying Stuhl that cannot be built: the post must stay clear
    of the rafter above it, and its plate under the collar."""
    tn = v["RidgeHeight"] / (v["Span"] / 2)
    sin_ = tn / (1 + tn * tn) ** 0.5
    if v["LyingGap"] < 0:
        raise ValueError("the lying Stuhl post would run into the rafter above it: "
                         "LyingGap at least 0")
    foot = (v["RafterDepth"] / 2 + v["LyingPostDepth"] / 2 + v["LyingGap"]) / sin_
    z_top = v["CollarHeight"] - v["CollarDepth"] / 2 + v["CogDepth"]
    z_mid = z_top - v["PlateHeight"] / 2
    plate_out = foot + (z_mid - v["PlateHeight"] / 2 + 30) / tn - v["PlateWidth"] / 2
    rafter_in = z_top / tn + v["RafterDepth"] / 2 / sin_
    if plate_out < rafter_in:
        raise ValueError("the lying Stuhl plate runs into the rafters: LyingGap at "
                         "least %.0f" % (v["LyingGap"] + (rafter_in - plate_out) * sin_))
    # the post's end is square to its axis, so at its inner face the post
    # stops (depth / 2) cos(pitch) under the plate: the Spannriegel's tenon
    # must enter below that
    cos_ = 1 / (1 + tn * tn) ** 0.5
    need = v["LyingPostDepth"] / 2 * cos_ + 5
    if v["SpannriegelDrop"] < need:
        raise ValueError("the Spannriegel's tenon would reach above the post's head: "
                         "SpannriegelDrop at least %.0f" % need)
    if v["KneeBraceHead"] >= v["Span"] / 2:
        raise ValueError("the head braces would meet past the middle: KneeBraceHead "
                         "under %.0f" % (v["Span"] / 2))


def _check_stuhl(v):
    """Refuse a standing Stuhl that cannot be built: the plate must lie
    under the collar clear of the rafters, the Steigstrebe must cross the
    post and reach the collar between the post and the middle."""
    tn = v["RidgeHeight"] / (v["Span"] / 2)
    sin_ = tn / (1 + tn * tn) ** 0.5
    z_under = v["CollarHeight"] - v["CollarDepth"] / 2
    rafter_in = z_under / tn + v["RafterDepth"] / 2 / sin_     # rafter's inner face
    plate_out = v["PostInset"] - v["PlateWidth"] / 2
    if plate_out < rafter_in + v["RafterDepth"] / 2:
        raise ValueError("the Stuhl plate must lie under the collar clear of the "
                         "rafters: PostInset at least %.0f (or a lower collar)"
                         % (rafter_in + v["RafterDepth"] / 2 + v["PlateWidth"] / 2))
    top = v["StrutFoot"] + v["CollarHeight"] / tn
    if not v["StrutFoot"] < v["PostInset"] < top:
        raise ValueError("the Steigstrebe (StrutFoot %.0f, on the collar at %.0f) "
                         "must cross the post at %.0f" % (v["StrutFoot"], top,
                                                          v["PostInset"]))
    if top + v["StrutDepth"] / sin_ > v["Span"] / 2:
        raise ValueError("the Steigstrebe reaches the collar past the middle: make "
                         "StrutFoot smaller")


def member_frames(members, values=None):
    """{name: core.MemberFrame} at the given parameter values."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    out = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        out[m.name] = core.member_frame(tuple(ev(c) for c in m.start),
                                        tuple(ev(c) for c in m.end),
                                        ev(m.width), ev(m.height), ev(m.roll))
    return out


__all__ = ["PARAMS", "DEFAULTS", "STUHLS", "collar_roof", "member_frames", "evaluate"]
