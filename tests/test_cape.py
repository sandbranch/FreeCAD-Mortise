"""New England cape (cape.py, after Elliott and Wallas, The Timber Framing
Book pp136-143): the tradition, the joints it added or changed (housed
end, the plain L-shaped joist lap, the through dovetail), pure layouts,
the book's numbers and refusals."""
import math

import pytest

from freecad.mortise import cape, core, ifc, joints, traditions
from cape_layout import lay_out, problems

IN = core.INCH
FT = 12 * IN
NE = traditions.NEW_ENGLAND

CLEAN = [({}, True), ({}, False), ({"Pitch": 10}, False), ({"Pitch": 14}, False),
         ({"Pitch": 16}, False), ({"Width": 28 * FT}, True), ({"Length": 28 * FT}, True),
         ({"Length": 40 * FT}, True), ({"ChimneyBay": 10 * FT}, True),
         ({"ChimneyOpening": 4 * FT}, True), ({"ChimneyOpening": 8 * FT}, True),
         ({"PostHeight": 84 * IN}, True), ({"PostHeight": 96 * IN}, True),
         ({"RafterSpacing": 6 * FT}, True), ({"RafterSpacing": 10 * FT}, True),
         ({"PurlinSpacing": 5 * FT}, True), ({"SummerWidth": 14 * IN}, True),
         ({"RafterWidth": 7 * IN, "RafterDepth": 9 * IN}, True),
         ({"PostDepth": 8 * IN, "PostWidth": 8 * IN, "PlateWidth": 8 * IN,
           "GirtWidth": 8 * IN}, True),
         ({"CollarHeight": 6 * FT}, True), ({"JoistSpacing": 30 * IN}, True),
         ({"FloorJoistSpacing": 20 * IN}, True), ({"BraceLength": 5 * FT}, True),
         ({"BirdsmouthDepth": 2 * IN, "RafterTail": 18 * IN}, True)]


@pytest.fixture(scope="module")
def default():
    return lay_out()


# ---------------------------------------------------------------- tradition

def test_tradition_rules():
    assert NE.get("tenon_thickness", width=7 * IN) == pytest.approx(3 * IN)    # p34
    assert NE.get("tenon_thickness", width=4 * IN) == pytest.approx(4 * IN / 3)  # p32
    assert NE.get("tenon_width", height=9 * IN) == pytest.approx(9 * IN)       # p31
    assert NE.get("blind_length", available=8 * IN, clearance=0) == pytest.approx(4 * IN)
    assert NE.get("peg_diameter", thickness=3 * IN, length=3 * IN) == pytest.approx(IN)
    assert NE.get("drawbore_offset") == 0.0                                    # p61
    assert NE.get("hd_neck", width=12 * IN) == pytest.approx(2 * IN)           # p29
    assert NE.get("hd_dovetail_length", depth=7 * IN) == pytest.approx(5.5 * IN)
    assert NE.get("pocket_depth", depth=6 * IN) == pytest.approx(3 * IN)       # p39
    assert NE.status("tenon_thickness") == traditions.SOURCED
    assert NE.status("peg_distance") == traditions.CHOSEN
    assert traditions.TRADITIONS.index(NE) > traditions.TRADITIONS.index(traditions.MITCHELL)


# ---------------------------------------------------------------- joints

def _rafter_and_purlin(end_x):
    rafter = core.member_frame((0, -600, 0), (0, 600, 0), 6 * IN, 8 * IN, 0)
    purlin = core.member_frame((-1000, 0, 0), (end_x, 0, 0), 4 * IN, 4 * IN, 0)
    return purlin, rafter


def test_end_housing_pocket():
    a, b = _rafter_and_purlin(-3 * IN + 2 * IN)     # 2 in. into the 6 in. rafter
    r = joints.layout_members("EndHousing", a, b, Tradition=NE.name)
    vol = sum(s.volume() for s in r.cuts[1].regions)
    assert vol == pytest.approx(4 * IN * 4 * IN * 2 * IN, rel=1e-9)
    assert r.cuts[0].subs == [] and r.cuts[0].adds == [] and r.cuts[0].end is None
    assert r.results["HousingDepth"] == pytest.approx(2 * IN)


def test_end_housing_refusals():
    a, b = _rafter_and_purlin(4 * IN)                # past the far face
    with pytest.raises(ValueError):
        joints.layout_members("EndHousing", a, b, Tradition=NE.name)
    a, b = _rafter_and_purlin(-4 * IN)               # short of the rafter
    with pytest.raises(ValueError):
        joints.layout_members("EndHousing", a, b, Tradition=NE.name)


def test_plain_joist_lap(default):
    """The book's L-shaped half lap (p39): one region, a square shoulder."""
    F, cuts, res, v = default
    r = res["JoistW1FSummer"]
    assert r.summary.startswith("Half lap pocket 76.2 deep, 76.2 into")
    assert len(r.cuts[1].regions) == 1
    assert r.cuts[1].regions[0].volume() == pytest.approx(
        6 * IN * 3 * IN * 3 * IN, rel=1e-9)


def test_through_dovetail(default):
    """The summer's dovetail comes through the girt (p46: the tenon the
    girt's width less the haunch); one longer is refused."""
    F, cuts, res, v = default
    assert "dovetail 139.7 long, neck 203.2, tip 304.8" in res["SummerWestGirtWest"].summary
    a, b = F["SummerWest"], F["GirtWest"]
    with pytest.raises(ValueError, match="run through"):
        joints.layout_members("HousedDovetail", a, b, Tradition=NE.name,
                              HousingLength=1.5 * IN, DovetailLength=6 * IN)


# ---------------------------------------------------------------- layouts

@pytest.mark.parametrize("vals,ridge", CLEAN)
def test_layouts_clean(vals, ridge):
    F, cuts, res, v = lay_out(vals, ridge=ridge)
    assert problems(F, cuts, res) == []
    assert all(r.warnings == [] for r in res.values())


def test_counts_after_the_order(default):
    """pp141-142: 5 rafter pairs on 8 ft centres, 20 second floor joists of
    13 ft (plate to summer), eight posts, two summers, 16 braces (p143)."""
    F, cuts, res, v = default
    names = list(F)
    assert sum(n.startswith("Rafter") for n in names) == 10
    assert sum(n.startswith("Collar") for n in names) == 5
    assert sum(n.startswith("Joist") for n in names) == 20
    assert sum(n.startswith("Post") for n in names) == 8
    assert sum(n.startswith("Summer") for n in names) == 2
    assert sum(n.startswith("Brace") for n in names) == 16
    assert sum(n.startswith("Ridge") for n in names) == 4
    assert sum(n.startswith("Purlin") for n in names) == 4 * 2 * 4
    # the chimney opening leaves the two middle bay joists nearest the
    # middle out
    assert cape.floor_joists()[2] == [1, 2, 3, 4, 5, 8, 9, 10, 11, 12]
    assert all(j.params["Tradition"] == NE.name for j in cape.cape_frame()[1])


def _verts(f):
    return core._convex(core.member_body(f))[0]


def test_geometry_after_the_book(default):
    F, cuts, res, v = default
    zt = v["PostHeight"] + v["PlateDepth"]                    # second floor deck
    r = v["Pitch"] / 12
    k = math.sqrt(1 + r * r)
    z0 = zt - v["BirdsmouthDepth"] + v["RafterDepth"] * k / 2
    ztop = lambda y: z0 + r * y + v["RafterDepth"] * k / 2  # noqa: E731
    # the rafter tops meet at the middle; rise 13 ft over the 26 ft width
    # less what the seat takes (p143)
    a = F["Rafter1F"]
    assert a.end.y == pytest.approx(v["Width"] / 2)
    # p143: rafters 18 ft 5 in. along the top from the plate's outer face
    # to the peak; purlins and ridge 36 pieces of 4 x 4 (here 32 + 4)
    run = math.hypot(v["Width"] / 2, ztop(v["Width"] / 2) - ztop(0.0))
    assert abs(run - (18 * FT + 5 * IN)) < 0.5 * IN
    assert sum(n.startswith(("Purlin", "Ridge")) for n in F) == 36
    # collar underside 7 ft over the deck (p143)
    c = _verts(F["Collar2"])
    assert min(p.z for p in c) == pytest.approx(zt + 7 * FT)
    # purlins: two top corners on the rafter top line, nothing above it
    for nm in ("Purlin1F1", "Purlin2F4"):
        d = [(p.z - ztop(p.y)) / k for p in _verts(F[nm])]
        assert max(d) == pytest.approx(0.0, abs=1e-6)
        assert sum(abs(x) < 1e-6 for x in d) == 4          # two corners, both ends
    for nm in ("Purlin1B1",):
        d = [(p.z - ztop(v["Width"] - p.y)) / k for p in _verts(F[nm])]
        assert max(d) == pytest.approx(0.0, abs=1e-6)
    # the ridge pole corner up in the peak (p90)
    rv = _verts(F["Ridge2"])
    top = max(p.z for p in rv)
    assert top == pytest.approx(ztop(v["Width"] / 2))
    assert all(abs(p.y - v["Width"] / 2) < 1e-6 for p in rv if abs(p.z - top) < 1e-6)
    # braces: the outer edge meets the post sqrt(8) ft below the plate (p58)
    b = F["BraceF2E"]
    low = b.start.z - v["BraceWidth"] / 2 * math.sqrt(2)
    assert low == pytest.approx(v["PostHeight"] - v["BraceLength"] / math.sqrt(2))
    # every timber flush outside: plates, posts, sills and braces at y = 0
    for nm in ("SillFront", "PlateFront", "PostF2", "BraceF2E"):
        assert min(p.y for p in _verts(F[nm])) == pytest.approx(0.0, abs=1e-9)


def test_joint_sizes(default):
    F, cuts, res, v = default
    assert res["PostF1Foot"].summary.startswith("Tenon 76.2 x 177.8 x 101.6 mm")
    assert "1 peg(s) 33.9 mm" in res["PostF1Foot"].summary              # p60
    assert "peg" not in res["PostF2Foot"].summary
    assert res["BraceF1EFoot"].summary.startswith("Brace tenon 50.8 thick, 76.2 deep")
    assert "1 peg(s) 25.4 mm" in res["BraceF1EFoot"].summary
    assert "tongue 50.8 thick" in res["Peak1"].summary
    assert res["Purlin1F1_0"].results["HousingDepth"] == pytest.approx(2 * IN)


# ---------------------------------------------------------------- refusals

@pytest.mark.parametrize("vals,match", [
    ({"Width": 24 * FT}, "collar tie's lap runs into purlin"),
    ({"PurlinSpacing": 3 * FT}, "collar tie's lap runs into purlin"),
    ({"Pitch": 0}, "Pitch"),
    ({"Pitch": 10}, "ridge pole"),
    ({"ChimneyBay": 6 * FT}, "chimney bay"),
    ({"Length": 18 * FT}, "end bays"),
    ({"ChimneyOpening": 25 * FT}, "chimney opening"),
    ({"CollarHeight": 13 * FT}, "under the peak"),
    ({"PurlinPocket": 3 * IN}, "pockets"),
])
def test_refusals(vals, match):
    with pytest.raises(ValueError, match=match):
        cape.cape_frame(vals)


def test_ifc_roles():
    ms = cape.cape_frame()[0]
    for m in ms:
        assert m.role in ifc.ROLE_CLASS, m.role
