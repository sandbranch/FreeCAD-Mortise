"""Sobon's New World Dutch barn generator (dutch_barn.py): pure layouts,
geometry against the sources (HATJ Figs 14, 15; TFC pp33-34), refusals."""
import math

import pytest

from freecad.mortise import core, dutch_barn as db, ifc, traditions
from dutch_layout import lay_out, problems

IN = 25.4


def close(a, b, tol=1e-3):
    return abs(a - b) <= tol


@pytest.mark.parametrize("bays", [1, 2, 3, 4, 5])
@pytest.mark.parametrize("sills", [True, False])
def test_barn_clean(bays, sills):
    F, cuts, res, vals = lay_out(bays=bays, sills=sills)
    assert problems(F, cuts, res) == []


SETS = [
    {"Width": 50 * 12 * IN, "NaveSpan": 28 * 12 * IN},
    {"Width": 45 * 12 * IN, "NaveSpan": 24 * 12 * IN},
    {"Pitch": 8.0},
    {"Pitch": 14.0},
    {"WallHeight": 8 * 12 * IN},
    {"WallHeight": 12 * 12 * IN},
    {"BayLength": 122 * IN},
    {"BayLength": 13 * 12 * IN},
    {"AnchorDepth": 20 * IN, "AnchorDrop": 60 * IN},
    {"AnchorDrop": 120 * IN},
    {"PostWidth": 12 * IN, "PostDepth": 16 * IN},          # TFC p33: up to 12 x 16
    {"RafterSize": 8 * IN},                                  # TFC p34: often 8 x 8
    {"StudSpacing": 60 * IN, "AisleTieTop": 72 * IN},
    {"AnchorProjection": 16 * IN, "AnchorBraceLeg": 60 * IN},
    {"RafterSpacing": 40 * IN, "WindBraceLeg": 48 * IN},
]


@pytest.mark.parametrize("values", SETS)
@pytest.mark.parametrize("bays", [3, 4])
def test_barn_clean_other_parameters(values, bays):
    F, cuts, res, vals = lay_out(values, bays=bays)
    assert problems(F, cuts, res) == []


def test_plan_and_bents():
    F, cuts, res, v = lay_out()
    # the Root barn, 47 x 45 ft (HATJ p45), four bays (chosen)
    assert close(F["Post1S"].start.x, 5.5 * IN)
    assert close(F["Post2S"].start.x, 135 * IN)
    assert close(F["Post5S"].start.x, 45 * 12 * IN - 5.5 * IN)
    assert close(F["WallSillS"].start.y - 6 * IN, 0.0)
    assert close(F["WallSillN"].start.y + 6 * IN, 47 * 12 * IN)
    # aisle posts 26 ft apart across the nave, 11 along x 12 across (Fig 14)
    assert close(F["Post1N"].start.y - F["Post1S"].start.y, 26 * 12 * IN)
    f = F["Post2S"]
    assert close(f.width, 12 * IN) and close(f.height, 11 * IN)
    assert abs(f.z.x) > 0.999
    # posts from the sill top to the purlin plate's underside
    pp = F["PurlinPlateS"]
    assert close(f.start.z, 0.0)
    assert close(f.end.z, pp.start.z - pp.height / 2)
    # the anchorbeam AnchorDrop under it, 11 x 24, running past both posts
    a = F["Anchor2"]
    assert close(a.width, 11 * IN) and close(a.height, 24 * IN)
    assert close(a.start.z + 12 * IN, f.end.z - 72 * IN)
    # studs at 45 in. (three spaces per 135 in. bay; TFC p34: 4 or 5 ft)
    assert db.studs_per_bay() == 3
    assert close(F["Stud1_1S"].start.x, 45 * IN)
    assert close(F["Stud1_2S"].start.x, 90 * IN)


def test_anchorbeam_joint_fig14():
    F, cuts, res, v = lay_out()
    r = res["Anchor2S"]
    tenon = r.cuts[0].adds[0]
    a = F["Anchor2"]
    # 24 in. from the shoulder (1 in. into the housing) to the tenon's end
    xs = [a.to_local(q).x for q in tenon.vertices]
    inner = F["Post2S"].start.y + 6 * IN              # the post's nave face
    shoulder = inner - 1 * IN - a.start.y
    assert close(max(xs), shoulder) and close(max(xs) - min(xs), 24 * IN)
    # 3 in. thick, 3 in. off the west face; 21 in. deep under a 3 in. top
    # shoulder (the top shoulder's size is chosen)
    gx = [q.x for q in tenon.vertices]
    west = a.start.x - 5.5 * IN
    assert close(min(gx) - west, 3 * IN) and close(max(gx) - min(gx), 3 * IN)
    gz = [q.z for q in tenon.vertices]
    top = a.start.z + 12 * IN
    assert close(top - max(gz), 3 * IN) and close(max(gz) - min(gz), 21 * IN)
    # one wedge and two 1 1/4 in. pins, 2 1/2 in. from the post face
    cyl = [s for s in r.loose if isinstance(s, core.Cyl)]
    assert len(r.loose) == 3 and len(cyl) == 2
    assert all(close(c.radius * 2, 1.25 * IN) for c in cyl)
    for c in cyl:
        mid = (c.p0 + c.p1) * 0.5
        assert close(inner - mid.y, 2.5 * IN)          # 1 1/2 in. past the housing
    assert r.warnings == []


def _dist_to_axis(f, y, z):
    # distance of the point (x on the member's plane, y, z) from the axis,
    # in the bent plane
    dy, dz = f.x.y, f.x.z
    n = math.hypot(dy, dz)
    return abs((y - f.start.y) * dz - (z - f.start.z) * dy) / n


def test_rafters_over_both_plates():
    F, cuts, res, v = lay_out()
    f = F["Rafter3S"]
    r = v["Pitch"] / 12
    assert close(f.x.z / f.x.y, r, 1e-9)
    # the underside passes PlateSeat under the wall plate's outer top edge
    # and PurlinSeat under the purlin plate's (HATJ p39 Fig 18)
    assert close(_dist_to_axis(f, 0.0, v["WallHeight"] - v["PlateSeat"]), 3.5 * IN)
    pp = F["PurlinPlateS"]
    yo = pp.start.y - pp.width / 2
    zt = pp.start.z + pp.height / 2
    assert close(_dist_to_axis(f, yo, zt - v["PurlinSeat"]), 3.5 * IN)
    # the pair meets over the middle
    assert close(f.end.y, v["Width"] / 2) and close(F["Rafter3N"].end.y, v["Width"] / 2)
    for nm in ("Rafter3SSeat", "Rafter3SPurlin"):
        assert res[nm].cuts[0].regions        # notched over each plate


def test_braces():
    F, cuts, res, v = lay_out()
    js = {j.name: j for j in db.dutch_barn()[1]}
    # wind braces along the purlin plates, inward only at the gables
    assert "WindBrace1SW" not in F and "WindBrace1SE" in F and "WindBrace5SE" not in F
    f = F["WindBrace2SE"]
    assert close(f.start.y, F["Post2S"].start.y) and f.x.x > 0 and f.x.z > 0
    # anchorbeam braces: full 2 in. tenons twice as long as thick (HATJ p31)
    j = js["AnchorBrace2SFoot"].params
    assert j["JointType"] == "CompoundBrace"
    f = F["AnchorBrace2S"]
    assert f.x.y > 0 and f.x.z > 0


def test_pins_and_tradition():
    js = {j.name: j for j in db.dutch_barn()[1]}
    assert js["AisleTie2SPost"].params["Pegs"] == 2          # 8 in. ties (HATJ p3)
    assert js["Post2SHead"].params["Pegs"] == 3               # 11 in. posts
    assert js["AisleSillSW"].params["Pegs"] == 2              # HATJ p21 Fig 4
    assert js["Anchor2S"].params["Pegs"] == 2                 # Fig 14
    assert all(j.params["Tradition"] == traditions.AMERICAN.name for j in js.values())


@pytest.mark.parametrize("values, msg", [
    ({"Pitch": 0.0}, "Pitch"),
    ({"NaveSpan": 42 * 12 * IN}, "too narrow"),
    ({"AisleTieTop": 115 * IN}, "under the wall plate"),
    ({"AnchorDrop": 48 * IN}, "wind braces"),
    ({"BayLength": 120 * IN}, "too short"),
    ({"AnchorTenonSet": 9 * IN}, "does not fit"),
    ({"WallHeight": 60 * IN, "AnchorDrop": 140 * IN}, "aisle ties"),
])
def test_refusals(values, msg):
    with pytest.raises(ValueError, match=msg):
        db.dutch_barn(values=values)


def test_bad_bays():
    with pytest.raises(ValueError):
        db.dutch_barn(0)


def test_limit_caught():
    # a long anchor brace tenon meets the aisle tie's from the post's other
    # face once the tie is raised to its height
    F, cuts, res, v = lay_out({"AisleTieTop": 96 * IN, "AnchorBraceTenonLength": 8 * IN})
    pr = problems(F, cuts, res)
    assert any(w.startswith("Post") and "AisleTie" in m and "AnchorBrace" in m
               for w, m in pr)


def test_ifc_roles():
    for m in db.dutch_barn()[0]:
        assert m.role in ifc.ROLE_CLASS, m.role
    assert ifc.ROLE_CLASS["anchorbeam"] == ("IfcBeam", "BEAM")
    assert ifc.ROLE_CLASS["stud"] == ("IfcMember", "STUD")
