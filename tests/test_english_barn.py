"""Sobon's English barn generator (english_barn.py): pure layouts, geometry
against the sources, refusals."""
import math

import pytest

from freecad.mortise import english_barn as eb, frames, ifc, traditions
from barn_layout import lay_out, problems

IN = 25.4


def close(a, b, tol=1e-3):
    return abs(a - b) <= tol


def mid(f):
    return (f.start + f.end) * 0.5


VARIANTS = [dict(roof=r, peak=k, sills=s) for r in eb.ROOFS for k in eb.PEAKS
            for s in (True, False)]


@pytest.mark.parametrize("kw", VARIANTS)
def test_barn_clean(kw):
    F, cuts, res, vals = lay_out(**kw)
    assert problems(F, cuts, res) == []


SETS = [
    {"Width": 24 * 12 * IN, "Bay1": 12 * 12 * IN, "Bay2": 14 * 12 * IN,
     "Bay3": 10 * 12 * IN},
    {"Width": 30 * 12 * IN, "Bay1": 16 * 12 * IN, "Bay2": 16 * 12 * IN,
     "Bay3": 16 * 12 * IN},
    {"PlateHeight": 16 * 12 * IN},
    {"PlateHeight": 12 * 12 * IN, "GirtTop2": 72 * IN},
    {"TieDrop": 20 * IN},
    {"BraceLeg": 30 * IN, "PurlinBraceLeg": 30 * IN},
    {"BraceLeg": 48 * IN},
    {"RafterSpacing": 36 * IN},
    {"RafterSpacing": 48 * IN, "RafterDepth": 7 * IN},
    {"PostSize": 10 * IN, "TieSize": 10 * IN},
    {"PurlinSeat": 1.0 * IN, "PurlinWidth": 7 * IN},
    {"SillWidth": 10 * IN},
]


@pytest.mark.parametrize("values", SETS)
@pytest.mark.parametrize("roof", eb.ROOFS)
def test_barn_clean_other_parameters(values, roof):
    F, cuts, res, vals = lay_out(values, roof=roof)
    assert problems(F, cuts, res) == []


def test_pitch_rule():
    F, cuts, res, v = lay_out()
    r = frames.evaluate(eb.rise_run(), v)
    # Hand Hewn p222: the peak on the equilateral triangle from the sills'
    # outside bottom corners; the rafter tops pass over the plates' outer
    # top edges
    peak = v["PlateHeight"] + r * v["Width"] / 2 + v["SillWidth"]
    assert close(peak, v["Width"] * math.sqrt(3) / 2)
    assert close(r, math.sqrt(3) - 1, 1e-9)            # at the defaults
    for kk in range(1, 6):
        f = F["Rafter%dS" % kk]
        assert close(math.degrees(math.atan2(f.x.z, f.x.y)), math.degrees(math.atan(r)),
                     1e-6)
    _, _, _, v2 = lay_out({"Pitch": 9.0}, peak="Pitch")
    assert close(frames.evaluate(eb.rise_run("Pitch"), v2), 0.75)


def test_plan_and_bents():
    F, cuts, res, v = lay_out()
    # TFC p22, p33: 16, 14, 10 ft bays; the inner bents on the bay lines,
    # the end bents flush with the ends; 30 x 40 ft outside
    assert close(F["Post1S"].start.x, 4.5 * IN)
    assert close(F["Post2S"].start.x, 16 * 12 * IN)
    assert close(F["Post3S"].start.x, 30 * 12 * IN)
    assert close(F["Post4S"].start.x, 40 * 12 * IN - 4.5 * IN)
    assert close(F["Post1N"].start.y, 30 * 12 * IN - 4.5 * IN)
    assert close(F["LongSillS"].length, 40 * 12 * IN)
    assert close(F["PlateS"].length, 40 * 12 * IN + 24 * IN)    # one piece (TFC p23)
    # end bents have a middle post under the tie; inner bents are open
    assert "EndPost1" in F and "EndPost4" in F and "EndPost2" not in F


def test_tie_and_header():
    F, cuts, res, v = lay_out()
    tie = F["Tie2"]
    z_pb = v["PlateHeight"] - v["PlateWidth"]
    assert close(mid(tie).z + tie.height / 2, z_pb - v["TieDrop"])    # tie top
    assert close(tie.width, 9 * IN) and close(tie.height, 9 * IN)
    r = res["Tie2S"]
    assert r.type_name == "WedgedHalfDovetail"
    assert close(r.results["ActualThickness"], 3 * IN)     # Fig 10: 3 in. tenon
    # Fig 10: the door header joins the post at the tie's height
    assert close(mid(F["HeaderS"]).z, mid(tie).z)
    assert close(F["HeaderS"].length, 14 * 12 * IN)            # post centre to centre
    assert "HeaderS" in F and "GirtS2L" not in F               # no girts in the door bay


def test_purlin_plates():
    F, cuts, res, v = lay_out()
    W = v["Width"]
    # Hodgson p191: under the middle of the rafters
    assert close(mid(F["PurlinS"]).y, W / 4)
    assert close(mid(F["PurlinN"]).y, 3 * W / 4)
    for i in range(1, 5):
        pp = F["PurlinPost%dS" % i]
        assert abs(pp.x.z - 1) < 1e-9                         # upright
        assert close(pp.start.z, v["PlateHeight"] - v["PlateWidth"] - v["TieDrop"])
    cut = res["Rafter3SPurlin"].results["BirdsmouthCut"]
    assert 0 < cut < v["RafterDepth"] / 3
    # longitudinal braces under the purlin plates, none outward at the ends
    assert "PurlinBrace1SE" in F and "PurlinBrace1SW" not in F
    assert "PurlinBrace4SW" in F and "PurlinBrace4SE" not in F


def test_collars():
    F, cuts, res, v = lay_out(roof="Collars")
    assert not any(n.startswith("Purlin") for n in F)
    n = len([k for k in F if k.startswith("Rafter") and k.endswith("S")])
    assert len([k for k in F if k.startswith("Collar")]) == n - 2


def test_pins():
    assert eb.pins(6 * IN) == 1 and eb.pins(8 * IN) == 2 and eb.pins(12 * IN) == 3
    F, cuts, res, v = lay_out()
    js = {j.name: j for j in eb.english_barn()[1]}
    assert js["GirtS1LW"].params["Pegs"] == 2                 # 8 in. girts (HATJ p3)
    assert js["Post1SHead"].params["Pegs"] == 2               # 9 in. posts
    assert js["WallBrace1SFoot"].params["Pegs"] == 1
    assert js["HeaderSW"].params["Pegs"] == 0
    assert all(j.params["Tradition"] == traditions.AMERICAN.name for j in js.values())


@pytest.mark.parametrize("values, msg", [
    ({"TieDrop": 2 * IN}, "wedge"),
    ({"HeaderTenon": 3 * IN}, "header"),
    ({"GirtTop2": 110 * IN}, "tie braces"),
    ({"Bay3": 72 * IN}, "too short"),
    ({"PlateHeight": 25 * 12 * IN}, "flat"),
    ({"GirtTop2": 40 * IN}, "above the lower"),
])
def test_refusals(values, msg):
    with pytest.raises(ValueError, match=msg):
        eb.english_barn(values)


def test_bad_options():
    with pytest.raises(ValueError):
        eb.english_barn(roof="Thatch")
    with pytest.raises(ValueError):
        eb.english_barn(peak="Golden")


def test_limit_caught():
    # end wall girts level with the long wall girts: their mortises meet in
    # the corner posts (why EndGirtDrop exists)
    F, cuts, res, v = lay_out({"EndGirtDrop": 0.0})
    pr = problems(F, cuts, res)
    assert any(w == "Post1S" and "intersect" in m for w, m in pr)


def test_ifc_roles():
    ms = eb.english_barn()[0]
    for m in ms:
        assert m.role in ifc.ROLE_CLASS, m.role
    assert ifc.ROLE_CLASS["purlinpost"] == ("IfcMember", "POST")
