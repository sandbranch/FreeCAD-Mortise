"""Plain pytest for the tie beam to plate laps (TRADA Fig 5.27: cog and
lapped dovetail), the jowl post (Fig 5.31, p116) and the English tying
joint composed of pairwise joints. No FreeCAD needed."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import core, joints, traditions  # noqa: E402
from freecad.mortise.core import Jowl, Vec, member_frame  # noqa: E402

TRADA = traditions.TRADA.name


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def plate(z=2900.0, w=200, h=200):
    return member_frame((0, -1500, z), (0, 1500, z), w, h)


def tie(bottom=2950.0, w=200, h=250, x0=-400.0, x1=5000.0):
    zc = bottom + h / 2
    return member_frame((x0, 0, zc), (x1, 0, zc), w, h)


def jowl_post(size=120.0, top=2950.0, w=200):
    return member_frame((0, 0, 0), (0, 0, top), w, w,
                        jowl=Jowl(True, "+z", size, 300.0, 600.0))


# ----------------------------------------------------------- tie laps
@pytest.mark.parametrize("jt", ["Cog", "LappedDovetail"])
def test_tie_lap_fills_zone_once_either_order(jt):
    for kw in ({}, {"LapDepth": 30}):
        r = joints.layout(jt, tie(), plate(), Tradition=TRADA, **kw)
        e = r.expected
        assert approx(e["removed_tie"] + e["removed_plate"], e["zone"])
        assert approx(e["zone"], 200 * 200 * 50)      # footprint x 50 mm sunk
        r2 = joints.layout(jt, plate(), tie(), Tradition=TRADA, **kw)
        assert not r2.expected["tie_is_first"]
        assert approx(r2.expected["removed_tie"], e["removed_tie"])
        # cuts follow the member order
        assert approx(sum(x.volume() for x in r2.cuts[1].regions), e["removed_tie"])


def test_cog_sizes_and_seat():
    r = joints.layout("Cog", tie(), plate(), Tradition=TRADA)
    assert approx(r.expected["cog_width"], 200 / 3)
    assert approx(r.expected["cog"], 200 / 3 * 200 * 50)
    assert approx(r.expected["removed_tie"], r.expected["cog"])     # no seat
    r = joints.layout("Cog", tie(), plate(), Tradition=TRADA, LapDepth=30, CogWidth=60,
                      CogOffset=-40)
    assert approx(r.expected["removed_tie"], 60 * 200 * 30 + 200 * 200 * 20)
    assert "tie seat 20.0" in r.summary
    assert traditions.TRADA.status("cog_width").startswith("inherited")
    assert traditions.TRADA.status("preferred_tie_lap") == "sourced"


def test_dovetail_widens_towards_the_tie_end():
    for x0, x1 in ((-400.0, 5000.0), (5000.0, -400.0)):    # tie drawn either way
        r = joints.layout("LappedDovetail", tie(x0=x0, x1=x1), plate(), Tradition=TRADA)
        dove = r.cuts[1].regions[0]
        outer = [v.y for v in dove.vertices if v.x < 0]    # the tie overhangs at -X
        inner = [v.y for v in dove.vertices if v.x > 0]
        assert approx(max(outer) - min(outer), 150)        # wide towards the tie's end
        assert approx(max(inner) - min(inner), 150 - 2 * 200 / 6)
        assert approx(r.expected["neck"], 150 - 2 * 200 / 6)
    half = joints.layout("LappedDovetail", tie(), plate(), Tradition=TRADA,
                         DovetailSides="One")
    assert approx(half.expected["neck"], 150 - 200 / 6)
    assert half.results["Variant"] == "half lapped dovetail"
    assert "dovetail narrows" in half.results["Drying"]


def test_tie_lap_errors():
    with pytest.raises(ValueError, match="same height"):
        joints.layout("Cog", member_frame((-400, 0, 2900), (5000, 0, 2900), 200, 200),
                      plate())
    with pytest.raises(ValueError, match="does not sit down"):
        joints.layout("Cog", tie(bottom=3010), plate())
    with pytest.raises(ValueError, match="housing depth"):
        joints.layout("Cog", tie(), plate(), LapDepth=60)
    with pytest.raises(ValueError, match="no housing beside"):
        joints.layout("Cog", tie(), plate(), CogWidth=200)
    with pytest.raises(ValueError, match="closes up"):
        joints.layout("LappedDovetail", tie(), plate(), DovetailWidth=60)


def test_tie_lap_skewed_crossing():
    sk = member_frame((-400, -300, 3075), (5000, 1500, 3075), 200, 250)
    r = joints.layout("Cog", sk, plate(), Tradition=TRADA)
    e = r.expected
    assert approx(e["removed_tie"] + e["removed_plate"], e["zone"])
    # the footprint of two strips crossing at an angle: w1 w2 / sin
    import math
    sin = Vec(5400, 1800, 0).normalized().cross(Vec(0, 1, 0)).length
    assert approx(e["zone"], 200 * 200 / sin * 50)
    assert math.isfinite(e["zone"])


# ----------------------------------------------------------- jowl post
def test_jowl_solid_and_contains():
    p = jowl_post()
    jw = core.jowl_solid(p)
    assert approx(jw.volume(), (120 * 300 + 120 * 600 / 2) * 200)
    assert p.contains(Vec(200, 0, 2900))          # in the full jowl
    assert p.contains(Vec(150, 0, 2050 + 300))    # in the taper: 120 * 300/600 = 60 out
    assert not p.contains(Vec(170, 0, 2350))
    assert not p.contains(Vec(-150, 0, 2900))     # the jowl is on +X only
    # clipped by a lower end plane: 100 mm of the full part gone
    jw2 = core.jowl_solid(p, None, core.Plane(Vec(0, 0, 2850), Vec(0, 0, 1)))
    assert approx(jw.volume() - jw2.volume(), 120 * 100 * 200)
    # extended past the nominal head, the full jowl runs on
    jw3 = core.jowl_solid(p, None, core.Plane(Vec(0, 0, 3050), Vec(0, 0, 1)))
    assert approx(jw3.volume() - jw.volume(), 120 * 100 * 200)
    # an oblique end plane cuts a wedge off
    n = Vec(0.3, 0, 1).normalized()
    jw4 = core.jowl_solid(p, None, core.Plane(Vec(0, 0, 2900), n))
    assert jw4 is not None and jw4.volume() < jw.volume()
    with pytest.raises(ValueError, match="longer than the member"):
        member_frame((0, 0, 0), (0, 0, 500), 200, 200, jowl=Jowl(True, "+z", 100, 300, 600))
    assert member_frame((0, 0, 0), (0, 0, 500), 200, 200,
                        jowl=Jowl(True, "+z", 0, 300, 600)).jowl is None


def test_clip_convex_box():
    b = core.member_body(member_frame((0, 0, 0), (100, 0, 0), 10, 10))
    half = core.clip_convex(b, core.Plane(Vec(50, 0, 0), Vec(1, 0, 0)), Vec(10, 0, 0))
    assert approx(half.volume(), 5000)
    diag = core.clip_convex(b, core.Plane(Vec(50, 0, 0), Vec(1, 1, 0).normalized()),
                            Vec(0, 0, 0))
    assert approx(diag.volume(), 5000)
    assert core.clip_convex(b, core.Plane(Vec(200, 0, 0), Vec(1, 0, 0)), Vec(300, 0, 0)) is None


# ------------------------------------------------- English tying joint
def tying_frames():
    return jowl_post(), plate(), tie()


def test_english_tying_joint_composition():
    post, pl, ti = tying_frames()
    teazle = joints.layout("MortiseTenon", post, pl, Tradition=TRADA, Through=False,
                           NotchAround=True, TenonAlign="Mortise member axis")
    up = joints.layout("MortiseTenon", post, ti, Tradition=TRADA, Through=False,
                       TenonFace="Jowl", TenonAlign="Mortise member axis", Pegs=1)
    cog = joints.layout("Cog", ti, pl, Tradition=TRADA)
    # teazle: turned so it is thin across the plate (38 along X), long along it
    lay = teazle.detail
    assert approx(lay.thickness, 38) and approx(abs(lay.tenon_frame.y.x), 1)
    assert teazle.cuts[0].end is None and teazle.cuts[0].pre_subs
    assert teazle.results["Variant"].startswith("notched around")
    # tie tenon: in the jowl, 38 thick across the tie, the full 120 jowl along it
    lu = up.detail
    assert approx(lu.thickness, 38) and approx(lu.tenon_width, 120)
    xs = [v.x for v in lu.tenon.vertices]
    assert approx(min(xs), 100) and approx(max(xs), 220)
    # the post: pairwise cuts compose without conflicts
    plan = core.plan_cuts(post, [("teazle", teazle.cuts[0]), ("up", up.cuts[0])])
    assert plan.errors == [] and plan.warnings == []
    assert len(plan.extras) == 1 and len(plan.pre_cuts) == 1
    # body ends at the tie underside (the up tenon's shoulder)
    assert approx(max(v.z for v in plan.body.vertices), 2950)
    # plate: teazle mortise and cog housing; tie: mortise and cog slot
    for m, items in ((pl, [("teazle", teazle.cuts[1]), ("cog", cog.cuts[1])]),
                     (ti, [("up", up.cuts[1]), ("cog", cog.cuts[0])])):
        pm = core.plan_cuts(m, items)
        assert pm.errors == [] and pm.warnings == [], pm.warnings


def test_tying_conflicts_are_caught():
    post, pl, ti = tying_frames()
    # tie tenon put back on the post axis: it now runs up through the plate
    teazle = joints.layout("MortiseTenon", post, pl, Tradition=TRADA, Through=False,
                           NotchAround=True, TenonAlign="Mortise member axis")
    up = joints.layout("MortiseTenon", post, ti, Tradition=TRADA, Through=False,
                       TenonAlign="Mortise member axis")
    plan = core.plan_cuts(post, [("teazle", teazle.cuts[0]), ("up", up.cuts[0])])
    assert any("notch of teazle cuts into the tenon of up" in w for w in plan.warnings)
    # a deep cog housing: clear of the teazle mortise while the cog stands
    # over it, cutting into it once the cog is moved aside
    deep_tie = tie(bottom=2860.0)
    cog = joints.layout("Cog", deep_tie, pl, Tradition=TRADA)
    pm = core.plan_cuts(pl, [("teazle", teazle.cuts[1]), ("cog", cog.cuts[1])])
    assert pm.warnings == []
    cog = joints.layout("Cog", deep_tie, pl, Tradition=TRADA, CogOffset=60)
    pm = core.plan_cuts(pl, [("teazle", teazle.cuts[1]), ("cog", cog.cuts[1])])
    assert any("collide" in w or "intersect" in w for w in pm.warnings), pm.warnings
    with pytest.raises(ValueError, match="needs a jowl"):
        joints.layout("MortiseTenon", member_frame((0, 0, 0), (0, 0, 2950), 200, 200),
                      tie(), TenonFace="Jowl")
    short = member_frame((0, 0, 0), (0, 0, 2700), 200, 200)
    with pytest.raises(ValueError, match="stops short"):
        joints.layout("MortiseTenon", short, pl, Through=False, NotchAround=True)


# ----------------------------------------------------------- bridle scarf
def plates(gap=0.0):
    return (member_frame((0, 0, 0), (2000, 0, 0), 150, 200),
            member_frame((2000 + gap, 0, 0), (4500, 0, 0), 150, 200))


def test_bridle_scarf_fills_once_and_leans():
    a, b = plates()
    r = joints.layout("BridleScarf", a, b, Tradition=TRADA, Pegs=2)
    e = r.expected
    assert approx(e["length"], 500) and approx(e["thickness"], 50) and approx(e["lean"], 0.5)
    assert approx(e["tongue"] + e["cheeks"], 150 * 200 * 500)
    tongue = r.cuts[0].adds[0]
    assert approx(tongue.volume(), e["tongue"])            # shear keeps volume
    # the abutment planes lean: x of the tongue end differs top and bottom by
    # depth / 2 = 100 mm
    xs_top = [v.x for v in tongue.vertices if v.z > 99]
    xs_bot = [v.x for v in tongue.vertices if v.z < -99]
    assert approx(max(xs_top) - max(xs_bot), 100)
    assert r.cuts[0].end_plane.normal.z != 0
    # bodies end on the leaning planes; body + tongue / cheeks + other body
    # covers the end-to-end length once
    ba = core.member_body(a, None, r.cuts[0].end_plane)
    bb = core.member_body(b, r.cuts[1].end_plane, None)
    assert approx(ba.volume() + bb.volume() + e["tongue"] + e["cheeks"], 150 * 200 * 4500)
    assert len(r.loose) == 2 and r.warnings == []


def test_bridle_scarf_options_and_errors():
    a, b = plates(300)
    sq = joints.layout("BridleScarf", a, b, Tradition=TRADA, SquareAbutments=True,
                       ScarfFlip=True, ScarfPlane="Width", ScarfLength=600,
                       BladeThickness=70)
    assert sq.expected["lean"] == 0 and not sq.expected["first_has_tongue"]
    assert approx(sq.expected["tongue"], 70 * 150 * 600)
    assert "square" in sq.summary
    with pytest.raises(ValueError, match="no cheeks"):
        joints.layout("BridleScarf", a, b, BladeThickness=150)
    with pytest.raises(ValueError, match="cross inside"):
        joints.layout("BridleScarf", a, b, ScarfLength=90, AbutmentSlope=2)
    with pytest.raises(ValueError, match="same section"):
        joints.layout("BridleScarf", a, member_frame((2000, 0, 0), (4500, 0, 0), 150, 180))


# ----------------------------------------------------------- notched lap
def lap_brace(sunk=50.0, deg=35.0, top=2000.0, w=150, t=100):
    """Brace in the XZ plane rising from the post at x = 100 (its +X edge)
    away to +X at deg, lying on the post's -Y face (post 200 x 200), sunk
    ``sunk`` into it."""
    import math
    yc = -100 - t / 2 + sunk
    run = 1200.0
    end = Vec(0, yc, top)
    start = Vec(run, yc, top + run * math.tan(math.radians(deg)))
    # unrolled, a sloping member's y is horizontal (here along Y): width t
    # is the thickness through the post face, height w lies in the frame
    return member_frame(start, end, t, w)


def test_notched_lap_polygon_and_checks():
    post = member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    br = lap_brace()
    r = joints.layout("NotchedLap", br, post, Tradition=TRADA, Pegs=1)
    e = r.expected
    assert approx(e["reach"], 100) and approx(e["depth"], 50)
    poly = e["polygon"]
    ws = [p[1] for p in poly]
    assert approx(min(ws), 0) and approx(max(ws), 100)        # end line .. near edge
    # the shoulder is square to the post: two polygon corners share u_shoulder
    us = sorted(p[0] for p in poly)
    assert approx(us[-1], us[-2]) and approx(us[-1], r.detail["u_shoulder"])
    assert approx(r.cuts[1].regions[0].volume(), e["area"] * 50)
    assert len(r.loose) == 1 and r.warnings == []
    # the notch is a third of the brace footprint on the post edge
    import math
    foot = 150 / math.cos(math.radians(35))
    assert approx(e["notch"], foot / 3)
    with pytest.raises(ValueError, match="stands"):
        joints.layout("NotchedLap", lap_brace(sunk=-5), post)
    with pytest.raises(ValueError, match="part way"):
        joints.layout("NotchedLap", br, post, NotchReach=200)
    with pytest.raises(ValueError, match="one peg"):
        joints.layout("NotchedLap", br, post, Pegs=2)


# ------------------------------------------------- collar brace (Fig 5.28)
def test_collar_brace_is_a_shallow_brace_tenon_with_several_pegs():
    import math
    collar = member_frame((0, 0, 4000), (3000, 0, 4000), 150, 200)
    run = 1100 / math.tan(math.radians(25))
    br = member_frame((1500 - run, 0, 2900), (1500, 0, 4000), 100, 150)
    r = joints.layout("BraceTenon", br, collar, Tradition=TRADA, Pegs=3)
    assert r.warnings == [] and len(r.loose) == 3
    assert approx(r.results["EntryAngle"], 65)
    assert "split a thin tenon" in r.summary and "bolt" in r.summary
    two = joints.layout("BraceTenon", br, collar, Tradition=TRADA, Pegs=2)
    assert "split" not in two.summary
    legacy = joints.layout("BraceTenon", br, collar, Tradition=traditions.LEGACY, Pegs=3)
    assert "split" not in legacy.summary
