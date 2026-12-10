"""Pure tests of the American square rule tradition, its joints
(joints/american.py) and Beemer's core frame (square_rule.py). Sources:
docs/american-sources.md (Beemer, Learn to Timber Frame, printed pages)."""
import collections
import math

import pytest

from freecad.mortise import core, ifc, joints, square_rule, traditions
from square_rule_layout import lay_out, problems

I = core.INCH
AM = traditions.AMERICAN.name
mf = core.member_frame


def close(a, b, tol=1e-3):
    return abs(a - b) <= tol * max(1.0, abs(b))


# ------------------------------------------------------------ tradition

def test_tradition_rules():
    t = traditions.AMERICAN
    assert close(t.get("tenon_thickness", width=7 * I), 1.5 * I)
    assert close(t.get("tenon_thickness", width=8 * I), 1.5 * I)      # 8 x 8 sills, p107
    assert close(t.get("tenon_thickness", width=10 * I), 2 * I)
    assert close(t.get("tenon_thickness", width=2 * I), 1 * I)        # cap at half
    assert close(t.get("peg_diameter", thickness=1.5 * I, length=2.875 * I), 0.75 * I)
    assert close(t.get("peg_diameter", thickness=1.5 * I, length=4.875 * I), 1 * I)
    assert close(t.get("drawbore_offset"), I / 8)
    assert t.status("tenon_thickness") == traditions.SOURCED
    assert traditions.TRADITIONS.index(t) == 4   # appended after Japanese


# ------------------------------------------------------------ joints

def _tie_post():
    post = mf(core.Vec(0, 0, 0), core.Vec(0, 0, 104.5 * I), 7 * I, 7 * I)
    tie = mf(core.Vec(2000, 0, 90 * I), core.Vec(0, 0, 90 * I), 7 * I, 8 * I)
    return tie, post


def test_wedged_half_dovetail():
    """pp97-104, p115: 1 1/2 in. tenon through the post, dovetail from 6 in.
    under the tie top at the housing to 7 1/2 at the far face, housing 0 to
    1 in., a 12 in. wedge, one 1 in. pin."""
    tie, post = _tie_post()
    r = joints.layout("WedgedHalfDovetail", tie, post, Tradition=AM, Pegs=1,
                      TenonFace="+y face")
    assert "38.1 thick" in r.summary and "housing 0 to 25.4" in r.summary
    assert "25.4 mm pin" in r.summary and "drawbore 3.2" in r.summary
    e = r.expected
    for c, m in zip(r.cuts, (tie, post)):
        assert core.plan_cuts(m, [("j", c)]).errors == []
    # the mortise holds the tenon, the wedge's part inside the post and the
    # clearance, nothing else
    assert e["mortise"] > e["tenon"] > 0
    assert e["clearance"] > 0
    kinds = collections.Counter(type(x).__name__ for x in r.loose)
    assert kinds == {"Cyl": 1, "Poly": 1}
    peg = next(x for x in r.loose if isinstance(x, core.Cyl))
    assert close(2 * peg.radius, I)
    assert r.warnings == []


def test_wedged_half_dovetail_refusals():
    tie, post = _tie_post()
    with pytest.raises(ValueError):
        joints.layout("WedgedHalfDovetail", tie, post, Tradition=AM, Thickness=8 * I)


def _rafter_plate(pitch=12.0):
    plate = mf(core.Vec(0, -1000, -4 * I), core.Vec(0, 1000, -4 * I), 7 * I, 8 * I)
    a = math.atan(pitch / 12)
    n = core.Vec(math.sin(a), 0, math.cos(a))           # roof normal, up and out
    d = core.Vec(math.cos(a), 0, -math.sin(a))          # down the slope

    def pt(s):   # on the axis, s along the top from the plate's outer arris
        return core.Vec(3.5 * I, 0, 0) + d * s - n * (2.5 * I)
    return mf(pt(-2000), pt(18 * I + 200), 5 * I, 5 * I), plate


def test_step_lap():
    """pp118-122: lap 2 in. and step 1 1/2 in. square to the roof; at 12:12
    and a 5 in. rafter the lap takes 20 in.^3 and the step 5 5/8 in.^3 of the
    plate."""
    raf, plate = _rafter_plate()
    r = joints.layout("StepLap", raf, plate, Tradition=AM)
    assert close(r.expected["lap"], 20 * I ** 3)
    assert close(r.expected["step"], 5.625 * I ** 3)
    assert "lap 50.8 and step 38.1" in r.summary
    for c, m in zip(r.cuts, (raf, plate)):
        assert core.plan_cuts(m, [("j", c)]).errors == []
    assert r.loose == []


@pytest.mark.parametrize("pitch", [9.0, 14.0])
def test_step_lap_other_pitches(pitch):
    raf, plate = _rafter_plate(pitch)
    r = joints.layout("StepLap", raf, plate, Tradition=AM)
    assert r.expected["lap"] > 0 and r.expected["step"] > 0


def test_tongue_fork():
    """p123: 1 1/2 in. tongue, pin 1 1/2 in. off each shoulder, drawbored."""
    a = mf(core.Vec(-2000, 0, 0), core.Vec(0, 0, 2000), 5 * I, 5 * I)
    b = mf(core.Vec(2000, 0, 0), core.Vec(0, 0, 2000), 5 * I, 5 * I)
    r = joints.layout("TongueFork", a, b, Tradition=AM, Pegs=1)
    e = r.expected
    assert close(e["tongue"], e["zone_area"] * 1.5 * I)
    assert close(e["cheeks"], e["zone_area"] * 3.5 * I)
    assert "19.0 mm pin 38.1 off each shoulder" in r.summary
    for c, m in zip(r.cuts, (a, b)):
        pl = core.plan_cuts(m, [("j", c)])
        assert pl.errors == [] and pl.warnings == []


def test_drop_in_pocket():
    """pp89-92: pocket 4 1/2 in. deep, back 5 in. from the outside of the
    8 in. sill (3 in. into it), the joist 5 in. wide, cut 1/8 short."""
    sill = mf(core.Vec(0, -1000, -4 * I), core.Vec(0, 1000, -4 * I), 8 * I, 8 * I)
    j = mf(core.Vec(-2000, 0, -3.5 * I), core.Vec(0, 0, -3.5 * I), 5 * I, 7 * I)
    r = joints.layout("DropInPocket", j, sill, Tradition=AM)
    assert close(r.expected["pocket"], 4.5 * 3 * 5 * I ** 3)
    assert close(r.expected["gap"], 4.5 * 0.125 * 5 * I ** 3)
    for c, m in zip(r.cuts, (j, sill)):
        assert core.plan_cuts(m, [("j", c)]).errors == []


def test_offers():
    names = {t.NAME for t, _h in joints.for_kind(core.END_SIDE)}
    assert {"WedgedHalfDovetail", "StepLap", "DropInPocket"} <= names
    assert "TongueFork" in {t.NAME for t, _h in joints.for_kind(core.CORNER)}


# ------------------------------------------------------------ frame

OTHER_PARAMETERS = [
    {"BayLength": 120 * I}, {"BayLength": 84 * I}, {"Width": 168 * I},
    {"Pitch": 9}, {"Pitch": 14}, {"PlateHeight": 120 * I, "TieHeight": 102 * I},
    {"JoistSpacing": 24 * I}, {"RafterSpacing": 24 * I}, {"BraceLeg": 36 * I},
    {"PostSize": 8 * I, "SillWidth": 9 * I}, {"RafterTail": 12 * I},
    {"CollarDrop": 48 * I}, {"DoorSide": 48 * I}, {"WallGirtTop": 44 * I},
    {"TieHeight": 90 * I}, {"PlateOverhang": 18 * I},
]


@pytest.mark.parametrize("bays", [1, 2, 3, 4])
def test_frame_clean(bays):
    F, cuts, res, _v = lay_out(bays)
    assert problems(F, cuts, res) == []


@pytest.mark.parametrize("values", OTHER_PARAMETERS)
@pytest.mark.parametrize("bays", [1, 3])
def test_frame_clean_other_parameters(bays, values):
    F, cuts, res, _v = lay_out(bays, values)
    assert problems(F, cuts, res) == []


@pytest.mark.parametrize("values,where", [
    ({"Width": 120 * I}, "seat of Rafter2WSeat and mortise and housing of Collar2W"),
    ({"BraceLeg": 24 * I}, "dovetail of Tie2W and tenon of WallBrace2WNFoot"),
    ({"Housing": 0.75 * I}, "tenons of GirtW1S and GirtW2N collide"),
])
def test_frame_limits_caught(values, where):
    """Choices that do not fit are reported by the conflict checks."""
    F, cuts, res, _v = lay_out(2, values)
    assert any(where in m for _n, m in problems(F, cuts, res))


def _shoulders(F, cuts, name):
    f = F[name]
    return sorted((c.end_plane.point - f.start).dot(f.x) / I
                  for _j, c in cuts[name] if c.end_plane is not None)


def test_frame_against_the_book():
    """Shoulder-to-shoulder lengths of Beemer's core frame (printed pages)."""
    F, cuts, res, v = lay_out(2)

    def s2s(n):
        s = _shoulders(F, cuts, n)
        return s[-1] - s[0]
    assert close(s2s("ShortSillN"), 129)          # 10 ft 9 in., p90
    assert close(s2s("Girt1"), 131)               # 10 ft 11 in., p105
    assert close(s2s("GirtW1"), 86.5)             # 7 ft 2 1/2 in., p105
    assert close(s2s("GirtW2"), 86.5)
    assert close(s2s("DoorGirtW"), 40)            # 3 ft 4 in., p105
    # posts 104 (the book's 104 1/2 includes the plate's reduction to 7 1/2,
    # which is not modelled)
    assert close(s2s("Post2W"), 104)
    # rafter: 8 ft 5 13/16 in. along the top from the peak to the plate's
    # outer arris plus the 1 ft 6 in. tail (pp124-125): 9 ft 11 13/16 in.
    r = F["Rafter2W"]
    peak = _shoulders(F, cuts, "Rafter2W")[-1]
    assert abs(peak - (72 * math.sqrt(2) + 18)) < 0.05
    assert r.width == pytest.approx(5 * I)
    # braces: long points 42 7/16 in. apart on the housing bottoms (p108);
    # the end planes are the faces, 1/2 in. outside them at 45 deg
    b = F["WallBrace1WS"]
    lp = []
    for sgn in (1, -1):
        e0 = b.start + b.z * (sgn * b.height / 2)
        lp.append([((c.end_plane.point - e0).dot(c.end_plane.normal)
                    / b.x.dot(c.end_plane.normal)) / I for _j, c in cuts["WallBrace1WS"]])
    longest = max(abs(t[1] - t[0]) for t in lp)
    assert abs(longest + math.sqrt(2) - 30 * math.sqrt(2)) < 0.01
    # collar: long points 6 ft 6 1/2 in. apart on the housing bottoms (p112)
    c = F["Collar2"]
    e0 = c.start + core.Vec(0, 0, c.height / 2)
    t = [((cu.end_plane.point - e0).dot(cu.end_plane.normal)
          / c.x.dot(cu.end_plane.normal)) / I for _j, cu in cuts["Collar2"]]
    assert abs(abs(t[1] - t[0]) + math.sqrt(2) - 55.5 * math.sqrt(2)) < 0.01


def test_frame_counts():
    """Timber list p88: 12 one-inch pins and 6 wedges; 18 rafters, 14
    braces, 5 joists. The book lists 75 3/4 in. pins; the joints its text
    pins give 63 (see docs/american-sources.md)."""
    F, cuts, res, _v = lay_out(2)
    pins = collections.Counter()
    wedges = 0
    for r in res.values():
        for x in r.loose:
            if isinstance(x, core.Cyl):
                pins[round(2 * x.radius / I, 3)] += 1
            else:
                wedges += 1
    assert pins == {1.0: 12, 0.75: 63}
    assert wedges == 6
    ms, js, _ = square_rule.core_frame(2)
    roles = collections.Counter(m.role for m in ms)
    assert roles == {"rafter": 18, "brace": 14, "girt": 7, "post": 6, "joist": 5,
                     "sill": 4, "tie": 3, "plate": 2, "doorpost": 2, "collar": 2}
    assert {j.params["Tradition"] for j in js} == {AM}


def test_frame_refusals():
    with pytest.raises(ValueError):
        square_rule.core_frame(0)
    with pytest.raises(ValueError):
        square_rule.core_frame(2, {"TieHeight": 110 * I})
    with pytest.raises(ValueError):
        square_rule.core_frame(2, {"DoorSide": 30 * I})
    with pytest.raises(ValueError):
        square_rule.core_frame(2, {"WallGirtTop": 38 * I})
    with pytest.raises(ValueError):
        square_rule.core_frame(2, {"Pitch": 0})


def test_ifc_roles():
    ms, _js, _ = square_rule.core_frame(2)
    for role in {m.role for m in ms}:
        assert role in ifc.ROLE_CLASS
