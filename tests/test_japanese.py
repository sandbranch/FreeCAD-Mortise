"""Plain pytest for the Japanese splices (joints/japanese.py) and the
Japanese tradition (Nakahara, The Complete Japanese Joinery pp176-178).
No FreeCAD needed."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import core, cutlist, joints, traditions  # noqa: E402
from freecad.mortise.core import Vec, member_frame  # noqa: E402

JP = traditions.JAPANESE.name


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def pair(w=120, h=120, gap=0.0, axis=(1, 0, 0), roll=0.0):
    d = Vec(*axis).normalized()
    a = member_frame((0, 0, 0), tuple(d * 2000), w, h, roll)
    b = member_frame(tuple(d * (2000 + gap)), tuple(d * (4000 + gap)), w, h, roll)
    return a, b


def local(f, pts):
    o = f.origin
    return [((p - o).dot(f.e1), (p - o).dot(f.e2), (p - o).dot(f.e3)) for p in pts]


def clean(a, b, res, name):
    for m, cut in ((a, res.cuts[0]), (b, res.cuts[1])):
        pl = core.plan_cuts(m, [(name, cut)])
        assert pl.errors == [] and pl.warnings == [], (pl.errors, pl.warnings)


def disjoint(xs, ys):
    return all(not core.convex_overlap(x, y) for x in xs for y in ys)


# ------------------------------------------------------------ kama tsugi
def test_kama_tsugi_book_proportions():
    a, b = pair()
    r = joints.layout("KamaTsugi", a, b, Tradition=JP)
    clean(a, b, r, "KamaTsugi")
    e = r.expected
    assert (e["length"], e["neck"], e["head"]) == (150.0, 30.0, 45.0)   # p176
    assert approx(e["lean"], 6.0)                  # 1/10 of the 60 mm cut-out depth
    f = r.detail["frame"]
    neck, head = r.cuts[0].adds
    pts = local(f, head.vertices)
    tip = sorted(s for x, s, z in pts if approx(x, 150))
    assert approx(tip[-1] - tip[0], 30.0)          # head tip a quarter of 120
    top = sorted((x, s) for x, s, z in pts if approx(z, 60))
    bottom = sorted((x, s) for x, s, z in pts if approx(z, 0))
    assert approx(top[0][0], 75.0)                 # back face at half the length at the top
    assert approx(bottom[0][0], 81.0)              # leaning 6 mm at the lap plane
    assert approx(abs(top[0][1]) * 2, 45.0)        # widest where it meets the neck
    # everything of the gooseneck lies in the upper half; the seat in the lower
    assert all(-1e-9 <= z <= 60 + 1e-9 for s in r.cuts[0].adds
               for _x, _s, z in local(f, s.vertices))
    seat = r.cuts[1].adds[0]
    sx = [x for x, s, z in local(f, seat.vertices)]
    sz = [z for x, s, z in local(f, seat.vertices)]
    assert approx(min(sx), -15) and approx(max(sx), 0) and approx(min(sz), -60) \
        and approx(max(sz), 0)
    # the male's additions and the female's seat never meet
    assert disjoint(r.cuts[0].adds, r.cuts[1].adds)


def test_kama_tsugi_volume():
    a, b = pair()
    r = joints.layout("KamaTsugi", a, b)
    nw, hb, G, H, tp = 30.0, 45.0, 150.0, 60.0, 6.0
    # neck: 30 wide from 0 to the leaning back face (75 at the top, 81 below)
    neck = nw * H * (75 + 81) / 2
    # head: trapezoid in plan from the back face to the tip, integrated over z
    import math
    head = 0.0
    n = 2000
    for i in range(n):
        z = (i + 0.5) / n * H
        xb = 75 + tp * (1 - z / H)

        def side(x):
            return hb / 2 + (nw / 2 - hb / 2) * (x - 75) / 75
        head += (G - xb) * (side(xb) + nw / 2) * H / n
    assert approx(r.expected["tongue"], neck + head, 1e-5)
    assert math.isclose(r.expected["seat"], 15 * 120 * 60)


def test_kama_tsugi_options_and_flip():
    a, b = pair(w=150, h=180)
    r = joints.layout("KamaTsugi", a, b, ScarfLength=180, NeckWidth=36, HeadFlare=9,
                      SeatLength=20, ScarfFlip=True, ScarfOffset=40)
    clean(a, b, r, "KamaTsugi")
    f = r.detail["frame"]
    assert approx(r.detail["centre"].x, 2040)
    zs = [z for s in r.cuts[0].adds for _x, _s, z in local(f, s.vertices)]
    assert max(zs) < 90 + 1e-9                     # half of 180
    assert approx(f.e3.z, -1)                      # flipped: dropped in from below
    assert r.expected["head"] == 54.0


def test_kama_tsugi_refusals():
    a, b = pair(w=40, h=120)
    with pytest.raises(ValueError, match="does not fit"):
        joints.layout("KamaTsugi", a, b)
    a, b = pair()
    with pytest.raises(ValueError, match="leaves no neck"):
        joints.layout("KamaTsugi", a, b, HeadTaper=80)
    a = member_frame((0, 0, 0), (2000, 0, 0), 120, 120)
    b = member_frame((2000, 0, 0), (4000, 0, 0), 120, 150)
    with pytest.raises(ValueError, match="same section"):
        joints.layout("KamaTsugi", a, b)
    a = member_frame((1900, 0, 0), (2000, 0, 0), 120, 120)
    b = member_frame((2000, 0, 0), (4000, 0, 0), 120, 120)
    with pytest.raises(ValueError, match="swallows"):
        joints.layout("KamaTsugi", b, a, SeatLength=150)


# ------------------------------------------------------------ okkake daisen
def test_okkake_book_proportions():
    a, b = pair()
    r = joints.layout("OkkakeDaisen", a, b, Tradition=JP)
    clean(a, b, r, "OkkakeDaisen")
    e = r.expected
    assert e["length"] == 360.0                      # 3 x the width, p178
    assert approx(e["half"], 120 * 360 * 120 / 2)
    assert approx(sum(s.volume() for s in r.cuts[0].adds), e["half"] + e["tongue"])
    assert approx(sum(s.volume() for s in r.cuts[1].adds), e["half"] + e["tongue"])
    assert disjoint(r.cuts[0].adds, r.cuts[1].adds)
    f = r.detail["frame"]
    # the split crosses the centre line at both shoulders and steps by 15 in
    # the middle
    a1, a2, ta = r.cuts[0].adds
    p1 = local(f, a1.vertices)
    assert any(approx(x, -180) and approx(s, 0) for x, s, z in p1)
    assert any(approx(s, -7.5 - 0.0) or s < -7.5 for x, s, z in p1 if x > -1)
    p2 = local(f, a2.vertices)
    assert any(approx(x, 180) and approx(s, 0) for x, s, z in p2)
    # the step leans 12 mm over the depth (1/10 of 120), the male narrower below
    xs_bottom = [x for x, s, z in p2 if approx(z, -60) and x < 1]
    xs_top = [x for x, s, z in p2 if approx(z, 60) and x < 7]
    assert approx(min(xs_bottom), -6) and approx(min(xs_top), 6)
    # tongues 15 x 15 past each shoulder
    tx = [x for x, s, z in local(f, ta.vertices)]
    ts = [s for x, s, z in local(f, ta.vertices)]
    assert approx(min(tx), 180) and approx(max(tx), 195)
    assert approx(min(ts), -15) and approx(max(ts), 0)
    # two square pins through the width at a quarter of the length from each end
    assert len(r.loose) == 2 and all(isinstance(p, core.SquarePin) for p in r.loose)
    cx = sorted(sum(x for x, s, z in local(f, p.vertices)) / 8 for p in r.loose)
    assert approx(cx[0], -90) and approx(cx[1], 90)
    assert all(p.size == 15 and p.length == 120 for p in r.loose)


def test_okkake_point_symmetric():
    """The two pieces are the same shape turned half round about the depth
    axis through the centre (Nakahara: identical, exactly opposite)."""
    a, b = pair()
    r = joints.layout("OkkakeDaisen", a, b)
    f = r.detail["frame"]

    def turned(x, s, z):
        return (round(-x, 6), round(-s, 6), round(z, 6))

    a_pts = sorted(turned(*p) for s in r.cuts[0].adds for p in local(f, s.vertices))
    b_pts = sorted(tuple(round(v, 6) for v in p) for s in r.cuts[1].adds
                   for p in local(f, s.vertices))
    # the turned piece leans the other way, so compare the footprints in plan
    plan = lambda pts: sorted({(x, s) for x, s, z in pts})  # noqa: E731
    assert plan([(x, s, z) for x, s, z in a_pts if z == -60]) == \
        plan([(x, s, z) for x, s, z in b_pts if z == 60]) or \
        plan([(x, s, z) for x, s, z in a_pts if z == 60]) == \
        plan([(x, s, z) for x, s, z in b_pts if z == -60])


def test_okkake_variants():
    for kw in ({"ScarfPlane": "Width"}, {"ScarfFlip": True}, {"Pins": "None"},
               {"ScarfLength": 420, "SpliceStep": 20, "TipTongue": 18, "PinSize": 18},
               {"HeadTaper": 6}):
        a, b = pair(w=120, h=150)
        r = joints.layout("OkkakeDaisen", a, b, **kw)
        clean(a, b, r, "OkkakeDaisen")
        assert disjoint(r.cuts[0].adds, r.cuts[1].adds)
        assert len(r.loose) == (0 if kw.get("Pins") == "None" else 2)
    # 3D diagonal and rolled
    a, b = pair(axis=(1, 1, 0.5), roll=25)
    r = joints.layout("OkkakeDaisen", a, b)
    clean(a, b, r, "OkkakeDaisen")


def test_okkake_refusals():
    a, b = pair()
    with pytest.raises(ValueError, match="do not fit"):
        joints.layout("OkkakeDaisen", a, b, SpliceStep=130)
    with pytest.raises(ValueError, match="too short"):
        joints.layout("OkkakeDaisen", a, b, ScarfLength=40)
    with pytest.raises(ValueError, match="pins do not fit"):
        joints.layout("OkkakeDaisen", a, b, ScarfLength=200, TipTongue=10, HeadTaper=90)


# ------------------------------------------------------------ tradition, cut list
def test_japanese_tradition():
    t = traditions.JAPANESE
    assert t.get("tenon_thickness", width=120) == 30.0
    assert t.get("peg_diameter") == 15.0 and t.get("drawbore_offset") == 3.0
    assert t.get("preferred_scarf") == "KamaTsugi"
    assert t.get("preferred_tie_lap") == "Cog"
    assert t.status("drawbore_offset") == traditions.SOURCED
    assert t.status("tenon_thickness") == traditions.EXAMPLE
    assert t.status("kama_length").startswith("inherited")
    assert t.status("blind_length").startswith("inherited")
    # every tradition answers the splice keys (the book is the only source)
    for tr in traditions.TRADITIONS:
        assert tr.get("kama_length") == 150.0
        assert tr.get("okkake_length", width=100) == 300.0
    assert traditions.PLACEHOLDER.status("kama_neck") == traditions.SOURCED


def test_offers_and_cut_list_pins():
    offered = [t.NAME for t, how in joints.for_kind(core.COLLINEAR)]
    assert "KamaTsugi" in offered and "OkkakeDaisen" in offered
    a, b = pair()
    r = joints.layout("OkkakeDaisen", a, b)
    rows = cutlist.rows([], [("Splice", r)])
    pins = [x for x in rows if x["Kind"] == "Pin"]
    assert len(pins) == 1 and pins[0]["Count"] == 2 and pins[0]["Length (mm)"] == 120
    assert pins[0]["Section (mm)"] == "15 x 15 square"
    tot = [x for x in rows if x["Kind"] == "Total pins"]
    assert tot and tot[0]["Count"] == 2
    assert not [x for x in rows if x["Kind"] in ("Wedge", "Peg")]
