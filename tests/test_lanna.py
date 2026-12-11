"""Pure tests of the Lanna tang yo house generator (lanna.py). Source:
docs/lanna-sources.md (Mallikamarl, TU Wien 2018; printed pages)."""
import math

import pytest

from freecad.mortise import frames, ifc, lanna, traditions
from lanna_layout import lay_out, problems

VARIANTS = [{}, {"ridge_post": True}, {"floor": False},
            {"ridge_post": True, "floor": False}]

OTHER_PARAMETERS = [
    {"RoofPitch": 35},
    {"RoofPitch": 45},
    {"RoofPitch": 60},
    {"RoofPitch": 70, "TopProjection": 500},
    {"Span": 3000},
    {"Span": 5500},
    {"Span": 6500, "FootInset": 450},
    {"BayLength": 1500},
    {"BayLength": 3000},
    {"PillarSize": 250, "FootInset": 350, "BeamOverhang": 500},
    {"TangYoWidth": 60, "TangYoDepth": 240, "FootInset": 340},
    {"CollarLevel": 0.3, "UpperPurlinLevel": 0.55},
    {"CollarLevel": 0.55, "UpperPurlinLevel": 0.75},
    {"BeamDepth": 80, "PurlinDepth": 80},
    {"ArmReach": 1200, "ArmDrop": 500},
    {"RidgeWidth": 150, "RidgeDepth": 150, "RidgeSeat": 40},
    {"FloorHeight": 1800, "JoistSpacing": 450},
]


@pytest.mark.parametrize("kw", VARIANTS)
@pytest.mark.parametrize("bays", [1, 2, 3, 5])
def test_layout_clean(bays, kw):
    F, cuts, res, _v = lay_out(bays, None, **kw)
    assert problems(F, cuts, res) == []


@pytest.mark.parametrize("values", OTHER_PARAMETERS)
@pytest.mark.parametrize("kw", [{}, {"ridge_post": True}])
def test_layout_clean_other_parameters(values, kw):
    F, cuts, res, _v = lay_out(2, values, **kw)
    assert problems(F, cuts, res) == []


def test_every_joint_lanna():
    _ms, js, _ = lanna.lanna_frame(2, ridge_post=True)
    assert {j.params["Tradition"] for j in js} == {traditions.LANNA.name}
    kinds = {j.params["JointType"] for j in js}
    assert kinds == {"BraceTenon", "HalfLap", "MortiseTenon", "Trench", "TuskTenon"}


def test_geometry():
    """The Tai Lue house frame (p126): beam on the pillars, tang yo standing
    on it and crossing at mid span, main purlin 4 cm above the beam, the
    upper purlin and the tang yo each recessed a third (p119)."""
    F, _c, res, v = lay_out(2, None, ridge_post=True)
    a = math.radians(v["RoofPitch"])
    beam, ta, tb = F["Beam1"], F["TangYo1A"], F["TangYo1B"]
    beam_top = beam.start.z + v["BeamDepth"] / 2
    pil = F["Pillar1A"]
    assert pil.end.z == pytest.approx(beam_top - v["BeamDepth"])
    assert beam.width == 250 and beam.height == 60          # 6 x 25 face up
    # tang yo feet on the beam top, FootInset inside the pillars
    assert ta.start.z == pytest.approx(beam_top)
    assert ta.start.y == pytest.approx(v["FootInset"])
    assert tb.start.y == pytest.approx(v["Span"] - v["FootInset"])
    # pitch and the crossing at mid span
    d = ta.end - ta.start
    assert math.degrees(math.atan2(d.z, d.y)) == pytest.approx(v["RoofPitch"])
    zc = beam_top + (v["Span"] / 2 - v["FootInset"]) * math.tan(a)
    t = (v["Span"] / 2 - ta.start.y) / d.y
    assert ta.start.z + t * d.z == pytest.approx(zc)
    assert res["Scissor1"].summary.startswith("Cross lap")
    # main purlin top PurlinRise above the beam top, outside the pillar
    mp = F["MainPurlinA"]
    assert mp.start.z + v["PurlinDepth"] / 2 == pytest.approx(beam_top + v["PurlinRise"])
    assert mp.start.y + v["PurlinWidth"] / 2 < -v["PillarSize"] / 2
    # upper purlin: each recessed a third (p119)
    s = res["TangYo1AUpperPurlin"].summary
    assert "first member cut %.1f" % (v["TangYoDepth"] / 3) in s
    assert "second %.1f" % (v["UpperPurlinDepth"] / 3) in s
    # ridge between the tang yo ends, above the crossing
    r = F["Ridge"]
    assert r.start.y == pytest.approx(v["Span"] / 2)
    assert r.start.z - v["RidgeDepth"] / 2 > zc
    # eaves arm through the pillar with a wedge inside
    assert res["Arm1APillar"].loose and "wedge" in res["Arm1APillar"].summary
    # ridge post beside the crossing, standing on the beam
    rp = F["RidgePost1"]
    assert rp.start.z == pytest.approx(beam_top)
    assert abs(rp.start.x - beam.start.x) > v["TangYoWidth"] / 2 + rp.width / 2
    assert rp.end.z == pytest.approx(r.start.z - v["RidgeDepth"] / 2)


@pytest.mark.parametrize("values", [None, {"RoofPitch": 40}, {"RoofPitch": 60},
                                    {"Span": 5500}, {"ArmDrop": 200}])
def test_concave_roof(values):
    """The purlin tops make a concave roof that the gon board follows (p119,
    p126): from the ridge out to the eaves every segment is flatter than the
    one above it."""
    F, _c, _r, v = lay_out(1, values)
    up = F["UpperPurlinA"]
    pts = [(F["Ridge"].start.y, F["Ridge"].start.z + v["RidgeDepth"] / 2),
           (up.start.y + up.z.y * v["UpperPurlinDepth"] / 2,
            up.start.z + up.z.z * v["UpperPurlinDepth"] / 2),
           (F["MainPurlinA"].start.y, F["MainPurlinA"].start.z + v["PurlinDepth"] / 2),
           (F["EavesPurlinA"].start.y,
            F["EavesPurlinA"].start.z + v["EavesPurlinDepth"] / 2)]
    slopes = [math.atan2(pts[i][1] - pts[i + 1][1], pts[i][0] - pts[i + 1][0])
              for i in range(3)]
    assert slopes[0] > slopes[1] > slopes[2] > 0


def test_counts():
    ms, js, _ = lanna.lanna_frame(3)
    names = {m.name for m in ms}
    assert sum(n.startswith("Pillar") for n in names) == 8
    assert sum(n.startswith("TangYo") for n in names) == 8
    assert sum(n.startswith("Joist") for n in names) == lanna.joist_count()
    assert not any(n.startswith("RidgePost") for n in names)


@pytest.mark.parametrize("values,msg", [
    ({"FootInset": 150}, "over the pillar"),
    ({"FootInset": 1900}, "feet would meet"),
    ({"BeamOverhang": 200}, "BeamOverhang"),
    ({"PurlinRise": 0}, "PurlinRise"),
    ({"PurlinDepth": 120}, "cut through the beam"),
    ({"TopProjection": 100}, "TopProjection"),
    ({"CollarLevel": 0.8}, "CollarLevel"),
    ({"ArmReach": 250}, "ArmReach"),
    ({"RoofPitch": 80}, "RoofPitch"),
    ({"FloorHeight": 4200}, "floor"),
])
def test_refusals(values, msg):
    with pytest.raises(ValueError, match=msg):
        lanna.lanna_frame(2, values)


def test_ridge_post_refused_when_too_wide():
    with pytest.raises(ValueError, match="RidgePostSize"):
        lanna.lanna_frame(1, {"RidgePostSize": 120}, ridge_post=True)


def test_sheet_sources():
    """Every parameter says where its value comes from."""
    for n, _d, doc in lanna.PARAMS:
        assert "chosen" in doc or "p1" in doc, n
    sourced = {n for n, _d, doc in lanna.PARAMS if "chosen" not in doc}
    assert {"BeamWidth", "BeamDepth", "PurlinRise", "TangYoWidth", "TangYoDepth",
            "FloorHeight"} <= sourced


def test_tradition_and_roles():
    t = traditions.LANNA
    assert t.name in traditions.NAMES and t.base is traditions.PLACEHOLDER
    assert any("tension" in n for n in t.notes)
    ms, _js, _ = lanna.lanna_frame(1, ridge_post=True)
    roles = {m.role for m in ms}
    for r in roles:
        assert r in ifc.ROLE_CLASS, r
    assert ifc.ROLE_CLASS["tangyo"] == ("IfcMember", "RAFTER")


def test_evaluate():
    assert frames.evaluate("tan(45)", {}) == pytest.approx(1.0)
    assert lanna.evaluate("%s" % frames.p("Span")) == 4000
