"""Pure tests of the A-frame family (freecad/mortise/framing/aframe.py,
sources in docs/aframe-sources.md)."""
import itertools
import math

import pytest

from framing_layout import lay_out, problems
from freecad.mortise import framing, traditions
from freecad.mortise.framing import aframe, library, presets

FT = 304.8
SETS = [{}, {"Pitch": 45}, {"Pitch": 52}, {"Pitch": 68}, {"Span": 4000}, {"Span": 7000},
        {"Span": 7000, "Pitch": 50}, {"CollarLevel": 0.35}, {"CollarLevel": 0.65},
        {"RafterWidth": 200, "RafterDepth": 300}, {"BayLength": 1220},
        {"BayLength": 2600}, {"RafterDepth": 200, "CollarDepth": 200, "PurlinDepth": 150}]


def frames_of(recipe, values=None):
    F, cuts, res, vals = lay_out(recipe, values)
    return F, cuts, res, vals


@pytest.mark.parametrize("vals", SETS)
def test_every_variant_lays_out_clean(vals):
    for apex, pur, bays, sills in itertools.product(aframe.APEXES, (0, 1, 2, 3, 4), (1, 3),
                                                    (True, False)):
        r = presets.a_frame(bays, apex, pur, sills)
        pr = problems(*lay_out(r, vals)[:3])
        assert pr == [], (vals, apex, pur, bays, sills, pr[:3])


def test_scarfed_runs_on_a_long_frame():
    F, cuts, res, vals = frames_of(presets.a_frame(5, "Halved, ridge", 2))
    for base in ("SillA", "PurlinA1", "Ridge"):
        pieces = [n for n in F if n.startswith(base) and n[len(base):].isdigit()]
        assert len(pieces) >= 2, base
        assert all(F[n].length <= vals["MaxPieceLength"] + 1e-6 for n in pieces)
    assert problems(F, cuts, res) == []


def test_equilateral_triangle_after_plan_29l():
    """Lantz p49: the front an equilateral triangle 16 ft on all sides; the
    rafters' outer faces meet at the apex and stand Span apart at the
    floor tie's top."""
    F, _c, _r, v = frames_of(presets.a_frame(1))
    a, b = F["Rafter0A"], F["Rafter0B"]
    s = math.sin(math.radians(60.0))
    assert v["Span"] == pytest.approx(16 * FT)
    assert abs(a.x.z) == pytest.approx(s) and abs(b.x.z) == pytest.approx(s)
    zt = v["SillHeight"] - v["CogDepth"] + v["TieHeight"]
    # back (outer face) of A through (y 0, zt) and of B through (Span, zt)
    for f, y0, sign in ((a, 0.0, -1.0), (b, v["Span"], 1.0)):
        out = f.start + f.z * (v["RafterDepth"] / 2) if (f.z.y * sign) > 0 \
            else f.start - f.z * (v["RafterDepth"] / 2)
        # the outer face's line at the tie's top
        t = (zt - out.z) / f.x.z
        q = out + f.x * t
        assert q.y == pytest.approx(y0, abs=1e-6)
    # both axes end at the apex point on the centre line
    assert a.end.y == pytest.approx(v["Span"] / 2) and b.end.y == pytest.approx(v["Span"] / 2)
    rise_out = v["Span"] / 2 * math.tan(math.radians(60.0))
    side = math.hypot(v["Span"] / 2, rise_out)
    assert side == pytest.approx(v["Span"])          # equilateral


def test_couples_seven_feet_apart_and_collar_at_half_the_rise():
    F, _c, _r, v = frames_of(presets.a_frame(3))
    assert v["BayLength"] == pytest.approx(7 * FT)
    for i in range(4):
        assert F["Rafter%dA" % i].start.x == pytest.approx(i * 7 * FT)
    a, col = F["Rafter0A"], F["Collar0"]
    zt = a.start.z
    assert col.start.z - zt == pytest.approx(0.5 * (a.end.z - zt))
    assert col.start.y == pytest.approx(a.start.y + (col.start.z - zt) / math.tan(
        math.radians(60.0)))


def test_purlins_trenched_and_clear_of_the_collar():
    F, cuts, _r, v = frames_of(presets.a_frame(2, "Bridle", 2))
    a = F["Rafter1A"]
    for k in (1, 2):
        pu = F["PurlinA%d" % k]
        # the purlin's underside lies PurlinTrench under the rafter's back
        n = a.z if a.z.y < 0 else a.z * -1.0      # outward normal of the back
        back = (a.start + n * (v["RafterDepth"] / 2)).dot(n)
        under = (pu.start - n * (v["PurlinDepth"] / 2)).dot(n)
        assert back - under == pytest.approx(v["PurlinTrench"])
    us = [p for p in ("PurlinA1", "PurlinA2")]
    zc = F["Collar1"].start.z
    assert F[us[0]].start.z < zc < F[us[1]].start.z   # one below the collar, one above


def test_halved_apex_ridge_seat():
    F, _c, _r, v = frames_of(presets.a_frame(1, "Halved, ridge", 2))
    rg = F["Ridge"]
    t = math.tan(math.radians(60.0))
    zt = F["Rafter0A"].start.z
    corner = zt + (v["Span"] / 2 + v["RidgeWidth"] / 2) * t
    assert rg.start.z - v["RidgeDepth"] / 2 == pytest.approx(corner - v["RidgeSeat"])
    assert F["Rafter0A"].end.y > v["Span"] / 2 + v["RidgeWidth"] / 2


def test_joints_and_tradition():
    ms, js, _ts = framing.build(presets.a_frame(1, "Bridle", 2))
    kinds = {j.name: j.params["JointType"] for j in js}
    assert kinds["Rafter0AFoot"] == "MortiseTenon" and kinds["Apex0"] == "TongueFork"
    assert kinds["Collar0A"] == "HalfLap" and kinds["Cog0A"] == "Cog"
    assert kinds["Trench0A1"] == "Trench"
    assert {j.params["Tradition"] for j in js} == {traditions.AMERICAN.name}
    assert {m.role for m in ms} == {"rafter", "tie", "collar", "sill", "purlin"}


def test_refusals():
    with pytest.raises(ValueError, match="Pitch"):
        framing.build(presets.a_frame(1), {"Pitch": 80})
    with pytest.raises(ValueError, match="CollarLevel"):
        framing.build(presets.a_frame(1), {"CollarLevel": 0.9})
    with pytest.raises(ValueError, match="do not fit"):
        framing.build(presets.a_frame(1, "Bridle", 4), {"Span": 1800, "RafterDepth": 120,
                                                        "CollarDepth": 120,
                                                        "PurlinWidth": 200})
    with pytest.raises(ValueError, match="apex"):
        framing.build(presets.a_frame(1, "Pointy"))


def test_parts_and_examples():
    r = presets.a_frame(2)
    names = {c.NAME for c in framing.parts(r)}
    assert {"AFrameCouple", "AFrameRuns"} <= names
    assert "AFrameCouple" not in {c.NAME for c in framing.parts(presets.box_frame(1))}
    for key in ("aframe", "aframe-ridge"):
        e = library.BY_KEY[key]
        assert problems(*lay_out(e.recipe(), e.values or None)[:3]) == []
