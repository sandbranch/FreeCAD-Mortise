"""Plain pytest for the step 3 joint types: brace tenon (TRADA Fig 5.23)
and halved scarfs (TRADA Fig 5.30). No FreeCAD needed."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import core, joints, traditions  # noqa: E402
from freecad.mortise.core import Vec, member_frame  # noqa: E402

TRADA, LEGACY = traditions.TRADA.name, traditions.LEGACY


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def post():
    return member_frame((0, 0, 0), (0, 0, 3000), 200, 200)


def brace(deg=45.0, up=True, w=100, h=150, top=2300.0):
    """Brace in the XZ plane ending on the post axis at z = top, rising
    (up) or falling towards the post at deg from the horizontal."""
    dz = math.tan(math.radians(deg)) * 800
    start = (800, 0, top - dz) if up else (800, 0, top + dz)
    return member_frame(start, (0, 0, top), w, h)


def local(f, s):
    """Tile (nu, mu, omega) coordinates of a solid's vertices."""
    o, e1, e2, e3 = f.origin, f.e1, f.e2, f.e3
    return [((v - o).dot(e1), (v - o).dot(e2), (v - o).dot(e3)) for v in s.vertices]


def test_brace_trada_defaults_45():
    r = joints.layout("BraceTenon", brace(), post(), Tradition=TRADA, Pegs=2)
    d = r.detail
    assert approx(d["thickness"], 38)                      # TRADA tenon thickness
    assert approx(d["L"], 89)                              # blind length rule
    lo, hi = d["mu"]
    assert approx(hi - lo, 150 / math.cos(math.radians(45)))   # footprint on the face
    assert approx(r.results["EntryAngle"], 45)
    # tile: one end square (constant mu), the other along the brace slope
    pts = local(d["frame"], r.display[0])
    deep = sorted({round(m, 6) for n, m, _ in pts if abs(n - 89) < 1e-6})
    face = sorted({round(m, 6) for n, m, _ in pts if abs(n) < 1e-6})
    assert len(deep) == 2 and len(face) == 2
    square = set(deep) & set(face)
    assert len(square) == 1                                # the acute side is square
    assert approx(abs(deep[1] - deep[0]), (hi - lo) - 89)  # the other edge runs at 45 deg
    # pegs: 19 mm, 28.5 from the face, along the frame normal (global y)
    info = r.expected["pegs"]
    assert approx(info["diameter"], 19) and approx(info["distance"], 28.5)
    assert approx(abs(d["w"].y), 1)
    assert all(approx(100 - c.x, 28.5) for c in info["centres"])
    assert r.warnings == []
    assert "tapering gap" in r.results["Drying"]
    assert approx(r.expected["tenon"], 38 * (89 * (hi - lo) - 89 * 89 / 2))


def test_brace_mirrors_and_square_entry():
    up = joints.layout("BraceTenon", brace(up=True), post(), Tradition=TRADA)
    down = joints.layout("BraceTenon", brace(up=False), post(), Tradition=TRADA)
    assert up.expected["k"] * down.expected["k"] < 0
    assert approx(up.expected["tenon"], down.expected["tenon"])
    sq = joints.layout("BraceTenon", brace(deg=0.0), post(), Tradition=TRADA)
    assert approx(sq.expected["tenon"], 38 * 150 * 89) and sq.results["Variant"] == "square entry"


def test_brace_errors():
    p = post()
    with pytest.raises(ValueError, match="too deep"):
        joints.layout("BraceTenon", brace(deg=60), p, Tradition=TRADA, TenonDepth=170)
    skew = member_frame((800, 300, 1500), (0, 0, 2300), 100, 150)
    with pytest.raises(ValueError, match="plane"):
        joints.layout("BraceTenon", skew, p)
    rolled = member_frame((800, 0, 1500), (0, 0, 2300), 100, 150, 20)
    with pytest.raises(ValueError, match="rolled"):
        joints.layout("BraceTenon", rolled, p)
    with pytest.raises(ValueError, match="breaks into"):
        joints.layout("BraceTenon", brace(), p, Tradition=TRADA, Pegs=1, PegDistance=8)
    r = joints.layout("BraceTenon", brace(), p, Tradition=TRADA, Pegs=1, PegDistance=20)
    assert any("edge distance to the mortise face" in w for w in r.warnings)


def scarf(**kw):
    a = member_frame((0, 0, 0), (2000, 0, 0), 150, 200)
    b = member_frame((2000, 0, 0), (4500, 0, 0), 150, 200)
    kw.setdefault("Tradition", TRADA)
    return a, b, joints.layout("HalvedScarf", a, b, **kw)


def total(r, i):
    c = r.cuts[i]
    return sum(s.volume() for s in c.adds)


@pytest.mark.parametrize("plane,ends", [("Width", "Bladed"), ("Height", "Bridled")])
def test_halved_scarf_auto_pairing(plane, ends):
    a, b, r = scarf(ScarfPlane=plane)
    assert r.expected["ends"] == ends                      # TRADA p50 pairing
    assert r.results["Variant"].startswith("face-halved" if plane == "Width" else "edge-halved")
    assert approx(r.expected["length"], 800)               # 4 x depth (Sobon)
    if ends == "Bladed":
        # nothing of a's adds overlaps b's adds (blade in its slot)
        for x in r.cuts[0].adds:
            for y in r.cuts[1].adds:
                assert not core.convex_overlap(x, y)
    else:
        # each tongue is carved out of the other member's half (its fork)
        assert r.cuts[1].adds[1] in r.cuts[0].regions
        assert r.cuts[0].adds[1] in r.cuts[1].regions


def test_halved_scarf_bladed_blade_in_slot():
    a, b, r = scarf(ScarfPlane="Width")
    blade_a = r.cuts[0].adds[1]
    assert blade_a in r.cuts[1].regions                    # b's slot is exactly a's blade
    xs = [(v - r.detail["centre"]).dot(Vec(1, 0, 0)) for v in blade_a.vertices]
    assert approx(min(xs), 400) and approx(max(xs), 450)   # past b's abutment
    assert approx(r.expected["blade"], 50 * 37.5 * 200)
    ys = [v.y for v in blade_a.vertices]
    assert approx(max(ys) - min(ys), 37.5)                 # half of the 75 mm half


def test_halved_scarf_errors_and_pegs():
    with pytest.raises(ValueError, match="thick"):
        scarf(ScarfPlane="Width", BladeThickness=80)
    with pytest.raises(ValueError, match="do not fit"):
        scarf(ScarfEnds="Bridled", BladeLength=900)
    _, _, r = scarf(ScarfPlane="Width", Pegs=4)
    assert approx(r.expected["peg"], math.pi * 9.5 ** 2 * 150)   # 19 mm through the width
    assert r.warnings == []
    _, _, r = scarf(ScarfPlane="Width", Pegs=4, ScarfLength=150)
    assert any("apart" in w or "tip" in w for w in r.warnings)
    _, _, r = scarf(ScarfEnds="Plain", Tradition=LEGACY)
    assert r.expected["blade"] == 0 and len(r.cuts[0].adds) == 1
