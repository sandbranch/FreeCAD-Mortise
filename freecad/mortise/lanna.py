"""Lanna (northern Thai) house frame on the tang yo system (pure Python, no
FreeCAD import): pathway step 4, piece 35. Sources and the basis of every
dimension are in docs/lanna-sources.md; the short version is below.

``lanna_frame(bays, values, ridge_post, floor)`` returns members and
joints like ``wagoya.wagoya_frame``: every coordinate and size an
expression in the parameters (``PARAMS``), bound to the FrameParams sheet
by ``features.make_lanna``, so the frame stays parametric (A3).

Source: Suchon Mallikamarl, *Techniken historischer Holzarchitektur in Lan
Na* (dissertation, TU Wien 2018, in English), chapter 4; page numbers are
the printed ones (PDF page = printed + 11).

What it is: the Tai Lue house of Chiang Kham (pp126-129) as one storey on
stilts. Each transverse frame is a pair of pillars carrying a crosswise
beam, 6 x 25 cm laid face up (p126), on a tenon cut from the pillar head.
On the beam stand two tang yo, inclined members about 5 x 20 cm (p115),
whose feet are tenoned into the beam (p126) and whose top ends cross like
scissors (p126; the granary's scissor joint, p130). They make the
angle-stable triangle of the system (p116): the beam holds the feet in, so
it works in tension, not compression (p115). A collar braces the pair
(p126, Fig 4.13). Purlins: the ridge purlin in the crossing; one purlin
notched onto the back of each tang yo a little above the collar, both
recessed a third of their depths (p119, at Nong Daeng; p126 gives the
position); the main purlin on the beam end over the pillar, its top 4 cm
above the beam, only the beam recessed (p126); the eaves purlin on an
eaves arm that runs through the pillar as a through tenon keyed by a
vertical wedge inside (p126). Their tops make the concave roof that a thin
bent board (gon) follows (p119, p126).

Departures (chosen, and why): pillars are square, not round; the
pillar's doubled-height tenon through beam and purlin (p126) is a through
tenon in the beam only, and the main purlin lies just outside the pillar
on the beam's end, so the pillar's tenon and the purlin's housing do not
meet; nails (square wooden nails, p126) are not modelled; the gon boards,
the floor boards, walls, the hanging posts (p126) and the corner pillars'
halved eaves arms (p126) are not built.

Options: ``ridge_post`` adds the rice granary's ridge post (p130, Fig
4.18): standing beside the crossed tang yo, under the ridge purlin, its
foot a key-wedged through tenon in the crosswise beam. ``floor`` adds a
floor beam between each pair of pillars at the stilt height (2.3 m, p126)
and joists on them (sizes chosen).

Every joint records the Lanna tradition, ``TRADITION``, with explicit
sizes (the source gives none).
"""

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _mul, _sum, p

TRADITION = traditions.LANNA.name

PARAMS = (
    ("BayLength", 2000.0, "transverse frame spacing along the building (chosen)"),
    ("Span", 4000.0, "pillar axes across the building (chosen; the Tai Lue house's "
                     "span is not given)"),
    ("PillarSize", 200.0, "pillar section (chosen; the pillars are round, drawn square)"),
    ("PillarHeight", 4600.0, "ground to the crosswise beam's underside (chosen: the "
                             "stilts 2.3 m, p126, and a storey above)"),
    ("PillarTenon", 60.0, "pillar head tenon thickness (chosen)"),
    ("PillarTenonWidth", 100.0, "pillar head tenon width (chosen)"),
    ("BeamWidth", 250.0, "crosswise beam width, laid face up (p126: 6 x 25 cm)"),
    ("BeamDepth", 60.0, "crosswise beam depth (p126: 6 x 25 cm)"),
    ("BeamOverhang", 450.0, "crosswise beam end past the pillar axis (chosen: room "
                            "for the main purlin)"),
    ("PurlinWidth", 120.0, "main purlin width (chosen)"),
    ("PurlinDepth", 70.0, "main purlin depth (chosen: the beam is recessed 30, half its depth)"),
    ("PurlinRise", 40.0, "main purlin top above the beam top (p126: 4 cm); the beam "
                         "is recessed for the rest of its depth"),
    ("PurlinGap", 10.0, "main purlin's inner face past the pillar face (chosen)"),
    ("TangYoWidth", 50.0, "tang yo width (p115: about 5 x 20 cm)"),
    ("TangYoDepth", 200.0, "tang yo depth (p115: about 5 x 20 cm)"),
    ("RoofPitch", 50.0, "tang yo pitch, degrees (chosen; no section drawing is "
                        "dimensioned)"),
    ("FootInset", 300.0, "tang yo axis on the beam top, inside the pillar axis "
                         "(chosen)"),
    ("TangYoTenon", 25.0, "tang yo foot tenon thickness (chosen: half its width)"),
    ("TangYoTenonDepth", 40.0, "tang yo foot tenon depth into the beam, square to its "
                               "top (chosen)"),
    ("TopProjection", 350.0, "tang yo end past the crossing, along its axis (chosen)"),
    ("RidgeWidth", 120.0, "ridge purlin width (chosen)"),
    ("RidgeDepth", 120.0, "ridge purlin depth (chosen)"),
    ("RidgeSeat", 30.0, "ridge purlin's lower edges below the tang yo backs, "
                        "vertically (chosen)"),
    ("CollarLevel", 0.45, "collar axis, as a fraction of the rise from the beam top "
                          "to the crossing (chosen)"),
    ("CollarDepth", 120.0, "collar depth (chosen; as wide as the tang yo)"),
    ("UpperPurlinLevel", 0.65, "upper purlin on the tang yo back, as a fraction of the "
                               "rise (p126: a little above the collar; chosen)"),
    ("UpperPurlinWidth", 100.0, "upper purlin width (chosen)"),
    ("UpperPurlinDepth", 100.0, "upper purlin depth (chosen)"),
    ("ArmDrop", 350.0, "eaves arm top below the beam's underside (chosen)"),
    ("ArmWidth", 60.0, "eaves arm width (chosen)"),
    ("ArmDepth", 150.0, "eaves arm depth (chosen)"),
    ("ArmTenon", 30.0, "eaves arm tenon thickness (chosen)"),
    ("ArmTenonWidth", 110.0, "eaves arm tenon width (chosen)"),
    ("ArmReach", 900.0, "eaves arm end past the pillar axis (chosen)"),
    ("EavesPurlinWidth", 100.0, "eaves purlin width (chosen)"),
    ("EavesPurlinDepth", 80.0, "eaves purlin depth (chosen)"),
    ("EavesPurlinInset", 100.0, "eaves purlin axis inside the arm's end (chosen)"),
    ("EavesSeat", 20.0, "eaves arm recessed under its purlin (chosen)"),
    ("LongOverhang", 500.0, "purlins and ridge past the end frames (chosen)"),
    ("RidgePostSize", 80.0, "granary ridge post section (chosen)"),
    ("RidgePostGap", 10.0, "ridge post clear of the tang yo (p130: beside them, not "
                           "touching; chosen)"),
    ("FloorHeight", 2300.0, "joist tops above the ground (p126: stilts about 2.3 m)"),
    ("FloorBeamWidth", 100.0, "floor beam width (chosen)"),
    ("FloorBeamDepth", 200.0, "floor beam depth (chosen)"),
    ("JoistWidth", 60.0, "joist width (chosen)"),
    ("JoistDepth", 100.0, "joist depth (chosen)"),
    ("JoistSeat", 15.0, "floor beam recessed under each joist (chosen)"),
    ("JoistSpacing", 600.0, "joist spacing (chosen); rounded so the joists share the "
                            "room between the pillars evenly"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def joist_count(values=None):
    """Joists across the building (topology, fixed at generation)."""
    v = dict(DEFAULTS)
    v.update(values or {})
    room = v["Span"] - v["PillarSize"] - v["JoistWidth"] - 2 * 50.0
    return max(2, int(round(room / v["JoistSpacing"])) + 1)


def lanna_frame(bays=3, values=None, ridge_post=False, floor=True, joists=None):
    """Members and joints of a Lanna tang yo house frame (module doc).
    ``joists``: the joist count (topology; default from JoistSpacing).
    Returns (members, joints, [])."""
    bays = int(bays)
    if bays < 1:
        raise ValueError("a frame needs at least one bay")
    vals = dict(DEFAULTS)
    vals.update(values or {})
    _check(vals, ridge_post, floor)
    members, joints = [], []
    S, B = p("Span"), p("BayLength")
    half = "(%s / 2)" % S
    L = _mul(bays, B)
    pitch = p("RoofPitch")
    t, sn_, cs = "tan(%s)" % pitch, "sin(%s)" % pitch, "cos(%s)" % pitch
    td = p("TangYoDepth")

    def mirror(y):
        return _sum(S, "-(%s)" % y)
    sides = (("A", lambda y: y, 1), ("B", mirror, -1))

    # ---- levels
    z_bb = p("PillarHeight")                                   # beam underside
    z_bt = _sum(z_bb, p("BeamDepth"))                          # beam top
    z_beam = _sum(z_bb, "%s / 2" % p("BeamDepth"))
    z_c = _sum(z_bt, "(%s - %s) * %s" % (half, p("FootInset"), t))   # crossing
    rise = "((%s) - (%s))" % (z_c, z_bt)
    z_v = _sum(z_c, "%s / (2 * %s)" % (td, cs))                # V of the backs
    z_ridge = _sum(z_v, "%s / 2 * %s" % (p("RidgeWidth"), t), "-" + p("RidgeSeat"),
                   "%s / 2" % p("RidgeDepth"))
    z_col = _sum(z_bt, "%s * %s" % (p("CollarLevel"), rise))
    z_up = _sum(z_bt, "%s * %s" % (p("UpperPurlinLevel"), rise))
    z_arm = _sum(z_bb, "-" + p("ArmDrop"), "-%s / 2" % p("ArmDepth"))
    lo_long, hi_long = "-" + p("LongOverhang"), _sum(L, p("LongOverhang"))

    def y_on_axis(z):
        """Side A tang yo axis at height z."""
        return _sum(p("FootInset"), "((%s) - (%s)) / %s" % (z, z_bt, t))

    mt = {"JointType": "MortiseTenon", "Pegs": 0}
    housing = {"JointType": "Trench"}

    # ---- longitudinal members
    y_mp = "-(%s / 2 + %s + %s / 2)" % (p("PillarSize"), p("PurlinGap"), p("PurlinWidth"))
    z_mp = _sum(z_bt, p("PurlinRise"), "-%s / 2" % p("PurlinDepth"))
    # upper purlin: on the tang yo back, both recessed a third (p119)
    ov = "(%s + %s) / 3" % (td, p("UpperPurlinDepth"))
    off = "(%s / 2 + %s / 2 - %s)" % (td, p("UpperPurlinDepth"), ov)
    y_up = _sum(y_on_axis(z_up), "-(%s) * %s" % (off, sn_))
    z_upc = _sum(z_up, "(%s) * %s" % (off, cs))
    y_ep = "-(%s - %s)" % (p("ArmReach"), p("EavesPurlinInset"))
    z_ep = _sum(z_arm, "%s / 2" % p("ArmDepth"), "-" + p("EavesSeat"),
                "%s / 2" % p("EavesPurlinDepth"))
    for sn, my, sg in sides:
        members.append(MemberDef("MainPurlin" + sn, (lo_long, my(y_mp), z_mp),
                                 (hi_long, my(y_mp), z_mp), p("PurlinWidth"),
                                 p("PurlinDepth"), role="purlin"))
        members.append(MemberDef("UpperPurlin" + sn, (lo_long, my(y_up), z_upc),
                                 (hi_long, my(y_up), z_upc), p("UpperPurlinWidth"),
                                 p("UpperPurlinDepth"), _mul(sg, pitch), role="purlin"))
        members.append(MemberDef("EavesPurlin" + sn, (lo_long, my(y_ep), z_ep),
                                 (hi_long, my(y_ep), z_ep), p("EavesPurlinWidth"),
                                 p("EavesPurlinDepth"), role="purlin"))
    members.append(MemberDef("Ridge", (lo_long, half, z_ridge), (hi_long, half, z_ridge),
                             p("RidgeWidth"), p("RidgeDepth"), role="ridge"))

    # ---- floor joists
    n_j = int(joists) if joists else joist_count(vals)
    if floor:
        y0 = "(%s / 2 + %s / 2 + 50)" % (p("PillarSize"), p("JoistWidth"))
        z_j = _sum(p("FloorHeight"), "-%s / 2" % p("JoistDepth"))
        jo = "-%s / 2" % p("BeamWidth")
        for k in range(n_j):
            y = _sum(y0, "%d * (%s - 2 * %s) / %d" % (k, S, y0, n_j - 1))
            members.append(MemberDef("Joist%d" % k, (jo, y, z_j),
                                     (_sum(L, "%s / 2" % p("BeamWidth")), y, z_j),
                                     p("JoistWidth"), p("JoistDepth"), role="joist"))

    # ---- transverse frames
    x_post = "(%s / 2 + %s + %s / 2)" % (p("TangYoWidth"), p("RidgePostGap"),
                                         p("RidgePostSize"))
    for i in range(bays + 1):
        x = _mul(i, B)
        beam = "Beam%d" % i
        members.append(MemberDef(beam, (x, "-" + p("BeamOverhang"), z_beam),
                                 (x, _sum(S, p("BeamOverhang")), z_beam),
                                 p("BeamWidth"), p("BeamDepth"), role="tie"))
        ty = {}
        for sn, my, sg in sides:
            pil = "Pillar%d%s" % (i, sn)
            members.append(MemberDef(pil, (x, my("0"), "0"), (x, my("0"), z_bb),
                                     p("PillarSize"), p("PillarSize"), role="post"))
            joints.append(JointDef(pil + "Head", pil, beam,
                                   dict(mt, Through=True, Thickness=p("PillarTenon"),
                                        TenonWidth=p("PillarTenonWidth"))))
            joints.append(JointDef("MainPurlin%s%d" % (sn, i), beam, "MainPurlin" + sn,
                                   dict(housing)))
            # tang yo: foot on the beam top, crossing at mid span
            nm = "TangYo%d%s" % (i, sn)
            ty[sn] = nm
            y_end = _sum(half, "%s * %s" % (p("TopProjection"), cs))
            z_end = _sum(z_c, "%s * %s" % (p("TopProjection"), sn_))
            members.append(MemberDef(nm, (x, my(p("FootInset")), z_bt),
                                     (x, my(y_end), z_end), p("TangYoWidth"), td,
                                     role="tangyo"))
            joints.append(JointDef(nm + "Foot", nm, beam,
                                   {"JointType": "BraceTenon", "Pegs": 0,
                                    "Thickness": p("TangYoTenon"),
                                    "TenonDepth": p("TangYoTenonDepth")}))
            joints.append(JointDef(nm + "Ridge", nm, "Ridge", dict(housing)))
            joints.append(JointDef(nm + "UpperPurlin", nm, "UpperPurlin" + sn,
                                   {"JointType": "HalfLap", "LapDepth": "%s / 3" % td,
                                    "LapFlip": True}))
            # eaves arm through the pillar, keyed inside (p126)
            arm = "Arm%d%s" % (i, sn)
            members.append(MemberDef(arm, (x, my("-" + p("ArmReach")), z_arm),
                                     (x, my("0"), z_arm), p("ArmWidth"), p("ArmDepth"),
                                     role="eavesarm"))
            joints.append(JointDef(arm + "Pillar", arm, pil,
                                   {"JointType": "TuskTenon", "Pegs": 0,
                                    "Thickness": p("ArmTenon"),
                                    "TenonWidth": p("ArmTenonWidth"),
                                    "WedgeThrough": "Width"}))
            joints.append(JointDef("EavesPurlin%s%d" % (sn, i), arm, "EavesPurlin" + sn,
                                   dict(housing)))
        joints.append(JointDef("Scissor%d" % i, ty["A"], ty["B"], {"JointType": "HalfLap"}))
        # collar between the tang yo, flush with their outer faces
        y_ce = _sum(y_on_axis(z_col), "-%s / (2 * %s)" % (td, sn_))
        col = "Collar%d" % i
        members.append(MemberDef(col, (x, y_ce, z_col), (x, mirror(y_ce), z_col),
                                 p("TangYoWidth"), p("CollarDepth"), role="collar"))
        for sn, _my, _sg in sides:
            joints.append(JointDef("%s%s" % (col, sn), col, ty[sn],
                                   {"JointType": "HalfLap"}))
        if ridge_post:
            rp = "RidgePost%d" % i
            members.append(MemberDef(rp, (_sum(x, x_post), half, z_bt),
                                     (_sum(x, x_post), half,
                                      _sum(z_ridge, "-%s / 2" % p("RidgeDepth"))),
                                     p("RidgePostSize"), p("RidgePostSize"),
                                     role="kingpost"))
            joints.append(JointDef(rp + "Foot", rp, beam,
                                   {"JointType": "TuskTenon", "Pegs": 0,
                                    "Thickness": "%s / 3" % p("RidgePostSize"),
                                    "TenonWidth": "%s * 0.6" % p("RidgePostSize"),
                                    "WedgeThrough": "Width"}))
            joints.append(JointDef(rp + "Head", rp, "Ridge",
                                   dict(mt, Through=False,
                                        TenonLength="%s / 2" % p("RidgeDepth"))))
        if floor:
            fb = "FloorBeam%d" % i
            z_fb = _sum(p("FloorHeight"), "-" + p("JoistDepth"), p("JoistSeat"),
                        "-%s / 2" % p("FloorBeamDepth"))
            members.append(MemberDef(fb, (x, "0", z_fb), (x, S, z_fb),
                                     p("FloorBeamWidth"), p("FloorBeamDepth"),
                                     role="tie"))
            for sn, _my, _sg in sides:
                joints.append(JointDef("%s%s" % (fb, sn), fb, "Pillar%d%s" % (i, sn),
                                       dict(mt, Through=True,
                                            Thickness="%s / 2.5" % p("FloorBeamWidth"),
                                            TenonWidth="%s * 0.75" % p("FloorBeamDepth"))))
            for k in range(n_j):
                joints.append(JointDef("Joist%d_%d" % (k, i), fb, "Joist%d" % k,
                                       dict(housing)))
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _check(v, ridge_post=False, floor=True):
    """Refuse a frame that cannot be built."""
    import math
    for k in ("Span", "BayLength", "PillarHeight", "TangYoDepth", "BeamDepth"):
        if v[k] <= 0:
            raise ValueError("%s must be positive" % k)
    if not 20 <= v["RoofPitch"] <= 75:
        raise ValueError("RoofPitch must be between 20 and 75 degrees")
    a = math.radians(v["RoofPitch"])
    foot = v["TangYoDepth"] / (2 * math.sin(a))
    if v["FootInset"] - foot < v["PillarSize"] / 2:
        raise ValueError("the tang yo foot would stand over the pillar: FootInset at "
                         "least %.0f" % (v["PillarSize"] / 2 + foot))
    if v["FootInset"] + foot >= v["Span"] / 2 - 50:
        raise ValueError("the tang yo feet would meet: FootInset under %.0f"
                         % (v["Span"] / 2 - 50 - foot))
    need = v["PillarSize"] / 2 + v["PurlinGap"] + v["PurlinWidth"] + 20
    if v["BeamOverhang"] < need:
        raise ValueError("the main purlin must lie on the beam end: BeamOverhang at "
                         "least %.0f" % need)
    if not 0 < v["PurlinRise"] < v["PurlinDepth"]:
        raise ValueError("PurlinRise must be between 0 and the purlin depth")
    if v["PurlinDepth"] - v["PurlinRise"] >= v["BeamDepth"]:
        raise ValueError("the main purlin's housing would cut through the beam: "
                         "PurlinRise over %.0f" % (v["PurlinDepth"] - v["BeamDepth"]))
    corner = v["TopProjection"] * math.cos(a) - v["TangYoDepth"] / 2 * math.sin(a)
    if corner < v["RidgeWidth"] / 2 + 10:
        raise ValueError("the tang yo ends must reach past the ridge purlin: "
                         "TopProjection at least %.0f"
                         % ((v["RidgeWidth"] / 2 + 10 + v["TangYoDepth"] / 2
                             * math.sin(a)) / math.cos(a)))
    if not 0 < v["CollarLevel"] < v["UpperPurlinLevel"] < 1:
        raise ValueError("0 < CollarLevel < UpperPurlinLevel < 1")
    if v["ArmReach"] < v["PillarSize"] / 2 + v["EavesPurlinInset"] \
            + v["EavesPurlinWidth"] / 2 + 20:
        raise ValueError("the eaves purlin must lie on the arm, outside the pillar: "
                         "ArmReach too short")
    if not 0 < v["EavesSeat"] < v["EavesPurlinDepth"]:
        raise ValueError("EavesSeat must be between 0 and the eaves purlin depth")
    if ridge_post and v["TangYoWidth"] / 2 + v["RidgePostGap"] + v["RidgePostSize"] \
            > v["BeamWidth"] / 2:
        raise ValueError("the ridge post must stand on the beam beside the tang yo: "
                         "RidgePostSize at most %.0f"
                         % (v["BeamWidth"] / 2 - v["TangYoWidth"] / 2 - v["RidgePostGap"]))
    if floor and v["FloorHeight"] + 100 > v["PillarHeight"] - v["ArmDrop"] - v["ArmDepth"]:
        raise ValueError("the floor must lie below the eaves arms")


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


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "lanna_frame", "member_frames", "evaluate",
           "joist_count"]
