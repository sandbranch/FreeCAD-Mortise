"""Reciprocal frame roof generator (reciprocal.py, after Larsen,
Reciprocal Frame Architecture): Larsen's equations 4.1-4.7 and worked
example (pp37-39), pure layouts, the notch, refusals."""
import math

import pytest

from freecad.mortise import core, ifc, joints, reciprocal as rf, traditions
from rf_layout import lay_out, problems

SMALL = {"OuterRadius": 3000.0, "InnerRadius": 1000.0, "BeamDepth": 400.0,
         "BeamWidth": 90.0, "Rise": 800.0}                       # Fig 4.3: 6 m, 400 x 90
LARGE = {"OuterRadius": 6000.0, "InnerRadius": 2500.0, "BeamDepth": 800.0,
         "BeamWidth": 180.0, "Rise": 1500.0}                     # Fig 4.3: 12 m, 800 x 180
CLEAN = [(3, SMALL), (3, LARGE), (4, SMALL), (4, LARGE), (5, {}), (5, SMALL),
         (5, LARGE), (6, {}), (6, {"Rise": 1500.0}), (6, SMALL), (6, LARGE),
         (7, {}), (7, {"Rise": 1500.0}), (7, LARGE), (8, {}), (8, {"Rise": 1500.0}),
         (8, LARGE), (9, {}), (9, {"Rise": 1500.0}), (12, {"Rise": 1500.0})]


def test_worked_example_p39():
    # n = 5, ro = 8 m, ri = 2.4 m (ri / ro = 0.3), H = 2 m: h2 = 0.615 m
    g = rf.geometry(5, {"OuterRadius": 8000.0, "InnerRadius": 2400.0, "Rise": 2000.0})
    assert g["theta"] == 72.0
    assert round(g["h2"]) == 615
    assert abs(g["x1"] + g["x2"] - g["x"]) < 1e-9
    assert abs(g["L"] - math.hypot(g["x"], 2000.0)) < 1e-9


@pytest.mark.parametrize("n,vals", CLEAN)
def test_layouts_clean(n, vals):
    F, cuts, res, v = lay_out(values=vals, n=n)
    assert problems(F, cuts, res) == []
    assert sum(1 for k in F if k.startswith("Beam")) == n
    assert sum(1 for k in F if k.startswith("Post")) == n


def _height_at(f, px, py):
    """Height of a straight member's axis over the plan point (px, py),
    which lies on its plan line."""
    plan = (px - f.start.x) * f.x.x + (py - f.start.y) * f.x.y
    return f.start.z + plan * f.x.z / (f.x.x ** 2 + f.x.y ** 2)


@pytest.mark.parametrize("n,vals", [(5, {}), (7, {}), (3, SMALL), (6, LARGE)])
def test_geometry_equations(n, vals):
    """The centrelines follow equations 4.1-4.7: the beams pass through the
    polygon of radius ri, start their slope at radius ro at height 0, and
    beam i sits h2 above beam i + 1 where it rests on it."""
    F, cuts, res, v = lay_out(values=vals, n=n)
    g = rf.geometry(n, vals)
    ri, ro = v["InnerRadius"], v["OuterRadius"]
    for i in range(n):
        f = F["Beam%d" % (i + 1)]
        nxt = F["Beam%d" % ((i + 1) % n + 1)]
        # the plan line's distance from the centre: ri cos(theta / 2)
        d = core.Vec(f.x.x, f.x.y, 0.0).normalized()
        dist = abs(f.start.x * d.y - f.start.y * d.x)
        assert abs(dist - ri * math.cos(math.radians(g["theta"] / 2))) < 1e-6
        # the intersection point P_i+1 on the polygon
        phi = math.radians(90.0 + ((i + 1) % n) * g["theta"])
        px, py = ri * math.cos(phi), ri * math.sin(phi)
        hi = _height_at(f, px, py)
        lo = _height_at(nxt, px, py)
        assert abs(hi - v["Rise"]) < 1e-6
        assert abs(hi - lo - g["h2"]) < 1e-6
        # the outer support at radius ro, height 0, x1 before P_i
        phi0 = math.radians(90.0 + i * g["theta"])
        sx = ri * math.cos(phi0) - d.x * g["x1"]
        sy = ri * math.sin(phi0) - d.y * g["x1"]
        assert abs(math.hypot(sx, sy) - ro) < 1e-6
        assert abs(_height_at(f, sx, sy)) < 1e-6
        # pitch
        assert abs(math.degrees(math.atan2(f.x.z, math.hypot(f.x.x, f.x.y)))
                   - g["pitch"]) < 1e-9


@pytest.mark.parametrize("n,vals", [(5, {}), (8, {}), (3, SMALL)])
def test_notch_on_the_upper_beams_underside(n, vals):
    """Larsen p38: the upper beam is notched on its underside; the beam it
    rests on is uncut."""
    F, cuts, res, v = lay_out(values=vals, n=n)
    for i in range(n):
        r = res["Notch%d" % (i + 1)]
        a = F["Beam%d" % (i + 1)]
        ca, cb = r.cuts
        assert cb.subs == [] and cb.regions == [] and cb.adds == []
        (region,) = ca.regions
        c = a.start + a.x * (a.length / 2)
        zs = [(p - c).dot(a.z) for p in region.vertices]
        assert abs(min(zs) + a.height / 2) < 1e-6          # opens on the underside
        assert max(zs) < 0.0                                # less than half the beam
        assert r.results["HousingDepth"] < a.height / 2


def test_posts_under_outer_ends():
    F, cuts, res, v = lay_out()
    g = rf.geometry(5)
    for i in range(5):
        post, beam = F["Post%d" % (i + 1)], F["Beam%d" % (i + 1)]
        assert abs(math.hypot(post.start.x, post.start.y) - v["OuterRadius"]) < 1e-6
        # top on the beam's underside at the axis, height PostHeight
        under = -v["BeamDepth"] / 2 / math.cos(math.radians(g["pitch"]))
        assert abs(post.end.z - under) < 1e-6
        assert abs(post.length - v["PostHeight"]) < 1e-6
        # the post's depth runs along the beam in plan
        d = core.Vec(beam.x.x, beam.x.y, 0.0).normalized()
        assert abs(abs(post.z.dot(d)) - 1.0) < 1e-9
        r = res["Post%dHead" % (i + 1)]
        assert r.warnings == []


def test_no_posts():
    F, cuts, res, v = lay_out(posts=False)
    assert not [k for k in F if k.startswith("Post")]
    assert problems(F, cuts, res) == []


def test_tradition():
    ms, js, _ = rf.reciprocal_roof(5)
    assert {j.params["Tradition"] for j in js} == {traditions.TRADA.name}
    assert {j.params["JointType"] for j in js} == {"Trench", "MortiseTenon"}


@pytest.mark.parametrize("n,vals,msg", [
    (2, {}, "at least three"),
    (5, {"InnerRadius": 5000.0}, "larger than the inner"),
    (5, {"Rise": 0.0}, "rise must be positive"),
    (5, {"Rise": 10000.0, "BeamDepth": 3000.0}, "impractical"),
    (3, {}, "do not touch"),
    (5, {"Rise": 1500.0}, "do not touch"),
])
def test_refusals(n, vals, msg):
    with pytest.raises(ValueError, match=msg):
        rf.reciprocal_roof(n, vals)


def test_notch_too_deep_warned():
    F, cuts, res, v = lay_out(values=SMALL, n=7)
    assert any("more than half" in w for _, w in problems(F, cuts, res))


def test_ifc_roles():
    ms, js, _ = rf.reciprocal_roof(5)
    for m in ms:
        assert m.role in ifc.ROLE_CLASS
