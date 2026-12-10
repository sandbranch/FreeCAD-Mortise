"""Pure tests of the Japanese wagoya frame generator (wagoya.py). Sources:
docs/japanese-sources.md."""
import math

import pytest

from freecad.mortise import frames, ifc, traditions, wagoya
from wagoya_layout import lay_out, problems

OTHER_PARAMETERS = [
    {"Span": 5454},
    {"Span": 4545},
    {"Span": 2727},
    {"RoofSlope": 3},
    {"RoofSlope": 6},
    {"BayLength": 909},
    {"BayLength": 2727},
    {"PostSize": 105, "StrutSize": 90, "KetaWidth": 105, "RidgeWidth": 105,
     "SillWidth": 105, "SillHeight": 105},
    {"PostSize": 150, "SillWidth": 150, "SillHeight": 150},
    {"RafterSpacing": 303},
    {"RafterSpacing": 606},
    {"HariDepth": 360, "KetaDepth": 180},
    {"RafterHousing": 10},
    {"RafterWidth": 60, "RafterDepth": 75},
    {"PurlinSpacing": 606},
    {"MaxPieceLength": 3000},
    {"MaxPieceLength": 6000},
    {"Span": 5454, "RoofSlope": 5},
]


@pytest.mark.parametrize("bays", [1, 2, 3, 4, 5])
def test_layout_clean(bays):
    F, cuts, res, _v = lay_out(bays)
    assert problems(F, cuts, res) == []


@pytest.mark.parametrize("values", OTHER_PARAMETERS)
@pytest.mark.parametrize("bays", [1, 3])
def test_layout_clean_other_parameters(bays, values):
    F, cuts, res, _v = lay_out(bays, values)
    assert problems(F, cuts, res) == []


def test_every_joint_japanese():
    _ms, js, _ = wagoya.wagoya_frame(2)
    assert {j.params["Tradition"] for j in js} == {traditions.JAPANESE.name}
    kinds = {j.params["JointType"] for j in js}
    assert kinds == {"Butt", "Cog", "HalfLap", "KamaTsugi", "MortiseTenon",
                     "OkkakeDaisen", "Trench"}


def test_geometry():
    """Ori oki gumi (Nakahara p283) and the roof (p281, p285, Engel)."""
    F, _c, res, v = lay_out(3)
    slope = v["RoofSlope"] / 10
    hari, keta = F["Hari1"], F["KetaA1"]
    hari_top = hari.start.z + v["HariDepth"] / 2
    # columns stand on the sill top and reach the hari underside, on the grid
    col = F["Column2B"]
    assert col.start.z == pytest.approx(0.0) and col.end.z == pytest.approx(v["PostHeight"])
    assert (col.start.x, col.start.y) == pytest.approx((2 * v["BayLength"], v["Span"]))
    # the keta lies on the hari ends, KetaSeat into them
    assert keta.start.z - v["KetaDepth"] / 2 == pytest.approx(hari_top - v["KetaSeat"])
    assert hari.start.y == pytest.approx(-v["HariOverhang"])
    # Engel: half ken purlin spacing, 2 ken span: one purlin a side at 909
    assert F["PurlinA11"].start.y == pytest.approx(909.0)
    k_top = keta.start.z + v["KetaDepth"] / 2
    p_top = F["PurlinA11"].start.z + v["PurlinDepth"] / 2
    assert p_top - k_top == pytest.approx(slope * 909.0)
    # the rafter underside RafterHousing under the keta and purlin tops at
    # their axes; the housings measured
    r = F["Rafter4A"]
    up = v["RafterDepth"] / 2 * math.sqrt(1 + slope * slope)

    def under(y):
        return r.start.z + (y - r.start.y) * (r.end.z - r.start.z) / (r.end.y - r.start.y) - up
    assert under(0.0) == pytest.approx(k_top - v["RafterHousing"])
    assert under(909.0) == pytest.approx(p_top - v["RafterHousing"])
    assert (r.end.z - r.start.z) / (r.end.y - r.start.y) == pytest.approx(slope)
    d = res["Rafter4AKeta"].results["HousingDepth"]
    assert d == pytest.approx(v["RafterHousing"] + slope * v["KetaWidth"] / 2)
    # rafter pairs meet over the ridge axis; the ridge's top edges on the
    # rafter undersides
    assert r.end.y == pytest.approx(v["Span"] / 2)
    ridge = F["Ridge1"]
    assert ridge.start.z + v["RidgeDepth"] / 2 == pytest.approx(
        under(v["Span"] / 2 - v["RidgeWidth"] / 2))
    # koya-zuka from the hari top to the purlin and ridge undersides
    st, rs = F["Strut1A1"], F["RidgeStrut1"]
    assert st.start.z == pytest.approx(hari_top)
    assert st.end.z == pytest.approx(p_top - v["PurlinDepth"])
    assert rs.end.z == pytest.approx(ridge.start.z - v["RidgeDepth"] / 2)
    assert st.width == pytest.approx(0.8 * v["PostSize"], abs=0.2)     # Engel Fig 33
    # rafters spread evenly, one on every column line
    xs = sorted({round(f.start.x, 6) for n, f in F.items() if n.startswith("Rafter")})
    assert len(xs) == 13 and xs[4] == pytest.approx(v["BayLength"])


def test_splices():
    """Splices just past a column line (Nakahara p174), each piece within
    MaxPieceLength; kama tsugi in sills, keta and purlins (p231 for sills),
    okkake in the ridge."""
    ms, js, _ = wagoya.wagoya_frame(3)
    v = dict(wagoya.DEFAULTS)
    F = wagoya.member_frames(ms, v)
    spl = {j.name: j for j in js if j.name.startswith("Splice")}
    assert spl["SpliceSillA1"].params["JointType"] == "KamaTsugi"
    assert spl["SpliceKetaB1"].params["JointType"] == "KamaTsugi"
    assert spl["SplicePurlinA11"].params["JointType"] == "KamaTsugi"
    assert spl["SpliceRidge1"].params["JointType"] == "OkkakeDaisen"
    for j in spl.values():
        a = F[j.a]
        x = a.end.x
        post = round(x / v["BayLength"]) * v["BayLength"]
        assert 0 < x - post < 600
    for n, f in F.items():
        if n[:4] in ("Keta", "Sill", "Ridg", "Purl") and not n.startswith("RidgeStrut"):
            assert (f.end - f.start).length < v["MaxPieceLength"]
    # one bay: no splices
    ms1, js1, _ = wagoya.wagoya_frame(1)
    assert not [j for j in js1 if j.name.startswith("Splice")]


def test_counts():
    assert wagoya.counts(None, 3) == (1, 12)
    assert wagoya.counts({"Span": 5454}, 3) == (2, 12)
    assert wagoya.counts({"RafterSpacing": 303}, 1) == (1, 6)


def test_refusals():
    with pytest.raises(ValueError, match="hari ends"):
        wagoya.wagoya_frame(2, {"RoofSlope": 7})
    with pytest.raises(ValueError, match="at least one bay"):
        wagoya.wagoya_frame(0)
    with pytest.raises(ValueError, match="keta must lie on the hari"):
        wagoya.wagoya_frame(1, {"HariOverhang": 50})
    with pytest.raises(ValueError, match="KetaSeat"):
        wagoya.wagoya_frame(1, {"KetaSeat": 200})
    with pytest.raises(ValueError, match="rafter tail"):
        wagoya.wagoya_frame(1, {"EavesOverhang": 80})


def test_bad_parameters_caught_by_the_conflict_checks():
    """The limits the chosen sizes keep, shown by the conflict checks."""
    for vals, where in (({"SpliceGap": 250}, "Splice"),
                        ({"StrutTenon": 80}, "Strut"),
                        ({"FootTenon": 70}, "Corner")):
        F, c, r, _v = lay_out(3, vals)
        pr = problems(F, c, r)
        assert pr and all(where in m for _n, m in pr), (vals, pr[:3])


def test_sources_in_the_sheet():
    doc = {k: d for k, _v, d in wagoya.PARAMS}
    assert "Engel" in doc["BayLength"] and "1818" in doc["BayLength"]
    assert "Fig 33" in doc["PostSize"] and "Fig 33" in doc["StrutSize"]
    assert "p298" in doc["RoofSlope"]
    assert all(("chosen" in d) or any(s in d for s in ("Engel", "Nakahara"))
               for d in doc.values())
    assert frames.evaluate("FrameParams.Span / 2", wagoya.DEFAULTS) == 1818.0


def test_ifc_roles():
    ms, _js, _ = wagoya.wagoya_frame(1)
    for m in ms:
        assert m.role in ifc.ROLE_CLASS
    assert ifc.classify("koyazuka", (0, 0, 1)) == ("IfcMember", "POST")
