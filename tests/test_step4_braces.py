"""Pathway step 4 (pure core): compound-angle braces and curved braces."""
import math

import pytest

from freecad.mortise import core, joints
from freecad.mortise.core import Vec

POST = core.member_frame((0, 0, 0), (0, 0, 3000), 200, 200)


def _inside_quad(p, quad, n, tol=1e-6):
    """p and the quad's points on a plane with normal n: p inside (convex)."""
    sgn = None
    for i in range(4):
        a, b = quad[i], quad[(i + 1) % 4]
        s = (b - a).cross(p - a).dot(n)
        if abs(s) <= tol:
            continue
        if sgn is None:
            sgn = s > 0
        elif (s > 0) != sgn:
            return False
    return True


def _nested(hexa, n):
    """Every corner of the deep section, moved back along n onto the
    shallow section's plane, lies inside the shallow section: the solid can
    be withdrawn square to the face."""
    v = hexa.vertices
    top, bot = v[:4], v[4:]
    d = (top[0] - bot[0]).dot(n)
    return all(_inside_quad(p + n * d, top, n) for p in bot)


def _square_faces(hexa, n):
    """(unit normal, a point) of the side faces of a Hexa that are square
    to the plane with normal n."""
    out = []
    v = hexa.vertices
    for f in hexa.faces[2:]:
        a, b, c = v[f[0]], v[f[1]], v[f[3]]
        nn = (b - a).cross(c - a).normalized()
        if abs(nn.dot(n)) < 1e-9:
            out.append((nn, a))
    return out


@pytest.mark.parametrize("brace", [
    core.member_frame((800, 0, 1500), (0, 0, 2300), 100, 150),
    core.member_frame((500, 0, 2300 - 650 * math.tan(math.radians(60))), (-0, 0, 2300), 100, 150),
    core.member_frame((0, 650, 3100), (0, -100, 2300), 120, 180),
])
@pytest.mark.parametrize("kw", [{}, {"Pegs": 2}, {"Pegs": 1, "TenonDepth": 70,
                                                   "MortiseClearance": 5,
                                                   "ThicknessOffset": 10}])
def test_compound_equals_fig_523_in_plane(brace, kw):
    a = joints.layout("BraceTenon", brace, POST, **kw)
    b = joints.layout("CompoundBrace", brace, POST, **kw)
    assert abs(a.expected["tenon"] - b.expected["tenon"]) < 1e-6
    assert abs(a.expected["void"] - b.expected["void"]) < 1e-6
    ca, cb = a.expected["pegs"]["centres"], b.expected["pegs"]["centres"]
    assert len(ca) == len(cb) and all((p - q).length < 1e-9 for p, q in zip(ca, cb))
    assert a.warnings == b.warnings
    assert b.results["Variant"] == "in the frame plane"


SKEWED = [
    core.member_frame((700, 350, 1600), (100, 0, 2300), 100, 150),     # skewed in plan
    core.member_frame((600, -300, 1700), (100, 0, 2300), 100, 150, 25),  # and rolled
    core.member_frame((100, 0, 2300), (650, 250, 1500), 100, 150),     # falling, drawn from the post
]


@pytest.mark.parametrize("brace", SKEWED)
@pytest.mark.parametrize("sd", [0.0, 15.0])
def test_compound_tile_withdraws_square(brace, sd):
    r = joints.layout("CompoundBrace", brace, POST, Pegs=2, ShoulderDepth=sd)
    assert r.results["Variant"] == "compound"
    d = r.detail
    n = d["n"]
    assert _nested(d["tenon"], n) and _nested(d["region"], n)
    if sd:
        assert _nested(d["housing"], n)
        # the tenon starts inside the housing bottom
        hb = d["housing"].vertices[4:]
        assert all(_inside_quad(p, hb, n) for p in d["tenon"].vertices[:4])
    # cheeks square to the face and Thickness apart (measured in the face)
    sq = _square_faces(d["tenon"], n)
    T = d["thickness"]
    assert any(abs(abs(a.dot(b)) - 1) < 1e-9 and abs(abs((pa - pb).dot(a)) - T) < 1e-6
               for a, pa in sq for b, pb in sq if a is not b)
    t = d["tenon"].vertices
    # no tenon corner outside the post, the pegs inside the post
    assert all(POST.contains(p) for p in t)
    for pg in r.loose:
        assert POST.contains(pg.p0, tol=1e-3) and POST.contains(pg.p1, tol=1e-3)
        assert abs(pg.axis.dot(n)) < 1e-12           # square into the post side
    # drawbore: tenon hole nearer the face by the offset
    off = r.expected["pegs"]["offset"]
    for c, (ct, _span) in zip(r.expected["pegs"]["centres"],
                              r.expected["pegs"]["tenon_holes"]):
        assert abs((ct - c).dot(n) - off) < 1e-9


def test_compound_errors():
    with pytest.raises(ValueError, match="too obliquely"):
        joints.layout("CompoundBrace", core.member_frame((300, 0, 0), (100, 0, 2300),
                                                         100, 150), POST)
    l_max = joints.layout("CompoundBrace", SKEWED[0], POST).expected["l_max"]
    with pytest.raises(ValueError, match="too deep"):
        joints.layout("CompoundBrace", SKEWED[0], POST, TenonDepth=l_max - 5)
    with pytest.raises(ValueError, match="wider than the brace"):
        joints.layout("CompoundBrace", SKEWED[0], POST, Thickness=99, ThicknessOffset=20)
    with pytest.raises(ValueError, match="breaks into the shoulder"):
        joints.layout("CompoundBrace", SKEWED[0], POST, Pegs=1, ShoulderDepth=20,
                      PegDistance=25)
    # in-plane brace tenon refuses the skewed brace; the compound type makes it
    with pytest.raises(ValueError, match="plane"):
        joints.layout("BraceTenon", SKEWED[0], POST)


def wind_brace(pitch_deg=40.0):
    """A purlin set upright (vertical faces) along Y, and a wind brace lying
    in the roof plane, rising 600 up the slope over 700 along the purlin
    into the purlin's eaves-side face: out of the plane square to that
    face. Returns (brace, purlin)."""
    pitch = math.radians(pitch_deg)
    up = Vec(-math.cos(pitch), 0, math.sin(pitch))        # up the slope
    pc = Vec(3000, 0, 2500) + up * 1500                     # purlin axis, in the roof plane
    purlin = core.member_frame(pc + Vec(0, -500, 0), pc + Vec(0, 3500, 0), 125, 250)
    a = 62.5 / math.cos(pitch)          # roof plane meets the purlin's eaves face
    end = pc - up * a + Vec(0, 900, 0)
    brace = core.member_frame(end - up * 600 - Vec(0, 700, 0), end, 80, 125)
    return brace, purlin


def test_wind_brace_into_upright_purlin():
    brace, purlin = wind_brace()
    r = joints.layout("CompoundBrace", brace, purlin, Pegs=1)
    assert r.results["Variant"] == "compound" and r.results["Face"] == "-y"
    assert _nested(r.detail["tenon"], r.detail["n"])
    with pytest.raises(ValueError, match="plane"):
        joints.layout("BraceTenon", brace, purlin)


# ------------------------------------------------------------ curves
def test_arched_axis_geometry():
    cv = core.Curve(core.ARCHED_AXIS, "-z", 120, 0)
    f = core.member_frame((800, 0, 1500), (0, 0, 2300), 100, 150, curve=cv)
    a = core.arc_of(f)
    assert a.legs == 150                                  # auto: depth in the bow plane
    mid = a.point(a.phi)
    assert abs((mid - (f.start + f.end) * 0.5).length - 120) < 1e-9
    assert abs((mid - f.start).dot(a.g) - 120) < 1e-9
    assert abs((a.p0 - a.centre).length - a.radius) < 1e-9
    assert (a.point(2 * a.phi) - a.p1).length < 1e-9
    # tangency: the leg directions are square to the radius at the joins
    assert abs(a.t0.dot(a.p0 - a.centre)) < 1e-6 and abs(a.t1.dot(a.p1 - a.centre)) < 1e-6
    body = core.CurvedBody(f)
    assert abs(body.volume() - 100 * 150 * a.axis_length()) < 1e-6
    f0, f1 = core.end_frame(f, False), core.end_frame(f, True)
    assert (f0.start - f.start).length < 1e-9 and (f1.end - f.end).length < 1e-9
    assert (f0.x - a.t0).length < 1e-12 and (f1.x - a.t1).length < 1e-12


def test_arched_axis_errors():
    with pytest.raises(ValueError, match="too big"):
        core.member_frame((0, 0, 0), (1000, 0, 0), 100, 150,
                          curve=core.Curve(core.ARCHED_AXIS, "+z", 800, 0))
    with pytest.raises(ValueError, match="leave no room"):
        core.member_frame((0, 0, 0), (250, 0, 0), 100, 150,
                          curve=core.Curve(core.ARCHED_AXIS, "+z", 10, 0))
    with pytest.raises(ValueError, match="jowl and a curve"):
        core.member_frame((0, 0, 0), (2000, 0, 0), 100, 150,
                          jowl=core.Jowl(size=50), curve=core.Curve(core.ARCHED_AXIS, "+z", 10))


def test_arched_soffit():
    cv = core.Curve(core.ARCHED_SOFFIT, "-z", 60, 0)
    f = core.member_frame((0, 0, 0), (1200, 0, 0), 100, 150, curve=cv)
    so = core.soffit_of(f)
    assert abs(so.chord - (1200 - 2 * 150)) < 1e-9
    # the arc leaves the face at the legs and is 60 deep at the middle
    top = so.centre - so.g * so.radius
    assert abs((top - f.start).dot(f.z) - (-75 + 60)) < 1e-9
    edge = f.start + f.x * 150 + so.g * 75
    assert abs((edge - so.centre).length - so.radius) < 1e-9
    # removed volume against a numerical integral of the segment
    n = 20000
    area = 0.0
    for i in range(n):
        x = -so.chord / 2 + so.chord * (i + 0.5) / n
        area += (math.sqrt(so.radius ** 2 - x * x) - (so.radius - 60)) * so.chord / n
    assert abs(so.removed - 100 * area) / so.removed < 1e-6
    with pytest.raises(ValueError, match="leaves no timber"):
        core.member_frame((0, 0, 0), (1200, 0, 0), 100, 150,
                          curve=core.Curve(core.ARCHED_SOFFIT, "-z", 150, 0))


def test_curved_member_side_joint_refused():
    cv = core.Curve(core.ARCHED_AXIS, "-z", 100, 0)
    f = core.member_frame((0, 0, 0), (1500, 0, 0), 100, 150, curve=cv)
    plan = core.plan_cuts(f, [("J", core.MemberCut(subs=[]))])
    assert any("ends only" in e for e in plan.errors)
    # a shoulder on the curve itself is refused with advice
    a = core.arc_of(f)
    far = core.Plane(a.point(a.phi), a.t1)
    plan = core.plan_cuts(f, [("J", core.MemberCut(end=True, end_plane=far))])
    assert any("straight ends longer" in e for e in plan.errors)
