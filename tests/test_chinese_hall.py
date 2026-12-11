"""Pure tests of the Song hall generator (chinese_hall.py). Sources:
docs/chinese-sources.md (Yingzao fashi juan 5; Fu, Traditional Chinese
Architecture, Table 7.1 and Fig 9.4)."""
import math

import pytest

from freecad.mortise import chinese_hall as ch
from freecad.mortise import frames, ifc, traditions
from chinese_layout import lay_out, problems

OTHER_PARAMETERS = [
    {"Fen": 10.0},
    {"Fen": 16.0, "RafterStep": 110},
    {"BayWidth": 250},
    {"RafterStep": 100},
    {"RafterStep": 136},
    {"ColumnHeight": 300},
    {"RaiseFraction": 1 / 3, "RaiseAdd": 0.0},
    {"RaiseAdd": 0.03},
    {"BreakFraction": 0.05},
    {"PurlinSize": 18, "PurlinSeat": 3},
    {"RafterSpacing": 40},
    {"Beam4Depth": 42},
    {"ColumnSize": 42, "BeamOverhang": 22},
    {"RafterSize": 7},
]


@pytest.mark.parametrize("fw", sorted(ch.FRAMEWORKS))
def test_every_framework_clean(fw):
    F, cuts, res, _v = lay_out(1, fw, values={"RafterSpacing": 100})
    assert problems(F, cuts, res) == []


@pytest.mark.parametrize("fw,end", [(13, 12), (7, 6), (2, 1), (16, 15), (5, 3), (14, 13)])
def test_two_bays_mixed_ends_clean(fw, end):
    """Frameworks of the same depth interchange along a hall (Fu p260); the
    purlins, a bay long, meet over the supports of the middle frame."""
    F, cuts, res, _v = lay_out(2, fw, end, values={"RafterSpacing": 75})
    assert problems(F, cuts, res) == []


@pytest.mark.parametrize("values", OTHER_PARAMETERS)
@pytest.mark.parametrize("fw", [13, 4, 18])
def test_other_parameters_clean(fw, values):
    v = dict(values)
    v.setdefault("RafterSpacing", 100)
    F, cuts, res, _v = lay_out(2, fw, values=v)
    assert problems(F, cuts, res) == []


def test_juzhe_worked_example():
    """Yingzao fashi juan 5 (juzhe): a rise of 2 zhang breaks the purlins
    2 chi, 1 chi, 5 cun and 2.5 cun below their lines, each line from the
    purlin just set to the eaves purlin. Rebuilt with straight lines."""
    n, m = 10, 5
    zhang = 3050.0
    # a depth for which the rise is 2 zhang: R = D / 4 * 1.08
    D = 2 * zhang * 4 / 1.08
    vals = {"RafterStep": D / n / 13.42, "Fen": 13.42}
    H = ch.heights(n, vals)
    R = H[m]
    assert R == pytest.approx(2 * zhang)
    step = D / n
    drops = []
    for k in range(1, m):                       # purlin k below the ridge
        i_above, i = m - (k - 1), m - k
        x_above, x = i_above * step, i * step
        line = H[i_above] * x / x_above         # to the eaves purlin at 0
        drops.append(line - H[i])
    chi = zhang / 10
    assert drops == pytest.approx([2 * chi, chi, chi / 2, chi / 4])
    # symmetric and concave: steeper towards the ridge
    assert H == pytest.approx(H[::-1])
    slopes = [H[j + 1] - H[j] for j in range(m)]
    assert all(b > a for a, b in zip(slopes, slopes[1:]))


def test_raise_by_roof():
    """A tiled hall: a quarter of the depth and 8 fen per chi added; a
    palace hall a third (juan 5)."""
    for n in (4, 6, 8, 10):
        D = n * ch.DEFAULTS["RafterStep"] * ch.DEFAULTS["Fen"]
        assert ch.heights(n)[n // 2] == pytest.approx(D / 4 * 1.08)
        assert ch.heights(n, {"RaiseFraction": 1 / 3, "RaiseAdd": 0})[n // 2] == \
            pytest.approx(D / 3)


def test_tiers_framework_13():
    """Fig 9.4 #13: a two-rafter beam abutting a four-rafter beam, three
    columns (Fu p262)."""
    t = ch.tiers(6, (0, 2, 6))
    spans = {(L, R): ten for (L, R, _h, ten) in t["beams"]}
    assert spans == {(0, 2): (False, True), (1, 2): (False, True),
                     (2, 6): (True, False), (2, 5): (True, False),
                     (2, 4): (False, False)}
    assert t["rest"] == {0: (0, 2), 6: (2, 6), 2: (2, 4)}
    assert sorted((i, below, above) for i, below, above in t["posts"]) == [
        (1, (0, 2), (1, 2)), (3, (2, 4), None), (4, (2, 5), (2, 4)), (5, (2, 6), (2, 5))]
    assert t["direct"] == []


def test_tiers_fenxin_and_clear_span():
    t = ch.tiers(6, (0, 3, 6))                 # #12: the ridge on the column
    assert 3 in t["direct"]
    assert all(i != 3 for i, _b, _a in t["posts"])
    t = ch.tiers(4, (0, 4))                    # #18: clear span
    assert [(L, R) for L, R, _h, _t in t["beams"]] == [(0, 4), (1, 3)]
    assert [(i, a) for i, _b, a in t["posts"]] == [(1, (1, 3)), (3, (1, 3)), (2, None)]


def test_every_purlin_carried_in_every_framework():
    for k, (n, cols, _py, _en) in ch.FRAMEWORKS.items():
        t = ch.tiers(n, cols)
        assert sorted(t["carried"]) == list(range(n + 1)), k


def test_geometry():
    """Columns on the grid, purlins on the juzhe profile, beams by span,
    two thirds thick, rafters one step long."""
    F, _c, res, v = lay_out(2, 13, 12, values={"RafterSpacing": 75})
    fen, s = v["Fen"], v["RafterStep"] * v["Fen"]
    H = ch.heights(6, v)
    p0 = (v["ColumnHeight"] + v["Beam4Depth"] + v["PurlinSize"] - v["PurlinSeat"]) * fen
    for i in range(7):
        pu = F["Purlin%d_0" % i]
        assert pu.start.y == pytest.approx(i * s)
        assert pu.start.z + v["PurlinSize"] * fen / 2 == pytest.approx(p0 + H[i])
    # the middle frame is #13 (columns under purlins 0, 2, 6), the ends #12
    assert {nm for nm in F if nm.startswith("Column1_")} == {"Column1_0", "Column1_2",
                                                             "Column1_6"}
    assert {nm for nm in F if nm.startswith("Column0_")} == {"Column0_0", "Column0_3",
                                                             "Column0_6"}
    # the eaves column under the four-rafter beam is ColumnHeight tall
    assert F["Column1_6"].length == pytest.approx(v["ColumnHeight"] * fen)
    # beams by span, thickness two thirds
    for nm, depth in (("Beam1_0_2", "Beam3Depth"), ("Beam1_2_6", "Beam4Depth"),
                      ("Beam1_2_4", "Beam3Depth"), ("Beam1_1_2", "Beam1Depth")):
        b = F[nm]
        assert b.height == pytest.approx(v[depth] * fen)
        assert b.width == pytest.approx(v[depth] * fen * v["BeamThickness"])
    # purlins one bay long (the end ones run over the gable)
    assert F["Purlin3_1"].start.x == pytest.approx(v["BayWidth"] * fen)
    assert F["Purlin3_1"].length == pytest.approx((v["BayWidth"] + v["GableOverhang"])
                                                  * fen)
    # a rafter rises from purlin 0 to purlin 1 on the profile
    r = F["Rafter0_0_0"]
    sl = (H[1] - H[0]) / s
    assert (r.end.z - r.start.z) / (r.end.y - r.start.y) == pytest.approx(sl)
    # the purlins seat PurlinSeat into whatever carries them
    seats = [r_.results["HousingDepth"] for nm, r_ in res.items()
             if nm.startswith("Beam") and "Purlin" in nm]
    assert seats and all(d == pytest.approx(v["PurlinSeat"] * fen) for d in seats)


def test_rafters_beside_each_other():
    """The rafters of neighbouring steps lie side by side over a purlin."""
    F, _c, _r, v = lay_out(1, 18, values={"RafterSpacing": 100})
    a, b = F["Rafter0_0_0"], F["Rafter0_1_0"]
    gap = abs(a.start.x - b.start.x) - v["RafterSize"] * v["Fen"]
    assert gap > 0


def test_every_joint_song():
    _ms, js, _ = ch.hall_frame(1, 13)
    assert {j.params["Tradition"] for j in js} == {traditions.SONG.name}
    assert {j.params["JointType"] for j in js} == {"MortiseTenon", "Trench"}
    assert all(j.params["Pegs"] == 0 for j in js if j.params["JointType"] == "MortiseTenon")


def test_counts():
    ms, _js, _ = ch.hall_frame(3, 13, 12)
    names = [m.name for m in ms]
    nr = ch.counts()
    assert nr == 10
    assert sum(nm.startswith("Rafter") for nm in names) == 3 * 6 * nr
    assert sum(nm.startswith("Purlin") for nm in names) == 3 * 7
    assert sum(nm.startswith("Column") for nm in names) == 4 * 3
    # architraves only where both frames have the column line (the rear
    # eaves columns of #12 and #13 differ in height: hung from the lower)
    arch = sorted(nm for nm in names if nm.startswith("Architrave"))
    assert arch == ["Architrave0_0", "Architrave0_1", "Architrave0_2", "Architrave2_1",
                    "Architrave6_0", "Architrave6_1", "Architrave6_2"]


@pytest.mark.parametrize("values,message", [
    ({"RafterStep": 140}, "6 chi"),
    ({"BeamOverhang": 15}, "BeamOverhang at least"),
    ({"BeamOverhang": 45}, "rafters would run into"),
    ({"Beam3Depth": 80}, "stack too tight"),
    ({"BreakFraction": 0.9}, "BreakFraction"),
    ({"EavesOverhang": 10}, "EavesOverhang"),
])
def test_refusals(values, message):
    with pytest.raises(ValueError, match=message):
        ch.hall_frame(1, 13, values=values)


def test_framework_refusals():
    with pytest.raises(ValueError, match="1 to 18"):
        ch.hall_frame(1, 19)
    with pytest.raises(ValueError, match="same number of rafters"):
        ch.hall_frame(2, 13, 6)
    with pytest.raises(ValueError, match="at least one bay"):
        ch.hall_frame(0)


def test_sheet_sources():
    for name, _d, doc in ch.PARAMS:
        assert "—" not in doc and "–" not in doc
        assert any(w in doc for w in ("juan 5", "Fu", "chosen")), name


def test_tradition_and_ifc_roles():
    assert traditions.SONG in traditions.TRADITIONS
    assert traditions.SONG.status("tenon_thickness").startswith("inherited")
    assert ifc.classify("shuzhu", (0, 0, 1)) == ("IfcMember", "POST")
    assert ifc.classify("architrave", (1, 0, 0)) == ("IfcBeam", "BEAM")
    ms, _js, _ = ch.hall_frame(1, 13)
    assert {m.role for m in ms} <= set(ifc.ROLE_CLASS)


def test_tenon_sizes_inside_members():
    """Two beams entering a column from opposite faces and the architraves
    from the other two stay apart (the conflict check would say)."""
    F, cuts, res, v = lay_out(2, 4, values={"RafterSpacing": 100})
    assert 2 * v["ColumnTenon"] < v["ColumnSize"]
    assert problems(F, cuts, res) == []
    assert math.isclose(frames.evaluate("1 + 1"), 2)
