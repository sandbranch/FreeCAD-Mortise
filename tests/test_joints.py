"""Plain pytest for the step 2 joint library (no FreeCAD needed).

Run: python3 -m pytest tests
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import core, joints, traditions  # noqa: E402
from freecad.mortise.core import Vec, member_frame  # noqa: E402

P = core.PLACEHOLDER_PROPORTIONS


def layout(name, a, b, **kw):
    """The step 2 tests check the step 2 placeholder values."""
    kw.setdefault("Tradition", traditions.LEGACY)
    return joints.layout(name, a, b, **kw)


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def post(x=0.0, y=0.0, w=200, h=200):
    return member_frame((x, y, 0), (x, y, 3000), w, h)


def beam(a, b, w=150, h=200, roll=0.0):
    return member_frame(a, b, w, h, roll)


# --------------------------------------------------------------- topology
def test_connection_kinds():
    p = post()
    assert core.connect(beam((2000, 0, 2500), (0, 0, 2500)), p).kind == core.END_SIDE
    # step 1 case: beam end 300 short of the post axis is still end-to-side
    assert core.connect(beam((2000, 0, 2500), (300, 0, 2500)), p).kind == core.END_SIDE
    assert core.connect(p, beam((2000, 0, 2500), (0, 0, 2500))).kind == core.SIDE_END
    a = beam((-1000, 0, 0), (1000, 0, 0))
    assert core.connect(a, beam((0, -1000, 0), (0, 1000, 0))).kind == core.CROSSING
    c = core.connect(beam((0, 0, 0), (1000, 0, 0)), beam((0, 1000, 0), (0, 0, 0)))
    assert c.kind == core.CORNER and c.a_end is False and c.b_end is True
    c = core.connect(beam((0, 0, 0), (1000, 0, 0)), beam((1200, 0, 0), (3000, 0, 0)))
    assert c.kind == core.COLLINEAR and c.a_end is True and c.b_end is False
    assert core.connect(beam((0, 0, 0), (1000, 0, 0)),
                        beam((0, 500, 0), (1000, 500, 0))).kind == core.PARALLEL
    # a beam that runs on past the post's far face crosses it
    assert core.connect(beam((2000, 0, 2500), (-200, 0, 2500)), p).kind == core.CROSSING


def test_types_offered_per_kind():
    names = {k: [(t.NAME, how) for t, how in joints.for_kind(k)]
             for k in core.KIND_LABELS}
    tie = [("Cog", "ok"), ("LappedDovetail", "ok")]   # step 3, TRADA Fig 5.27
    assert names[core.END_SIDE] == [("MortiseTenon", "ok"), ("TuskTenon", "ok"),
                                    ("HalfLap", "ok"), ("BraceTenon", "ok")] + tie + [
                                        ("NotchedLap", "ok"), ("CompoundBrace", "ok"),
                                        ("Birdsmouth", "ok"), ("Trench", "ok"),
                                        ("WedgedHalfDovetail", "ok"), ("StepLap", "ok"),
                                        ("DropInPocket", "ok"), ("HousedDovetail", "ok"),
                                        ("DovetailHalfLap", "ok"),
                                        ("DovetailBraceLap", "ok"), ("EndHousing", "ok")]
    assert names[core.SIDE_END] == [("MortiseTenon", "swap"), ("TuskTenon", "swap"),
                                    ("HalfLap", "ok"), ("BraceTenon", "swap")] + tie + [
                                        ("NotchedLap", "swap"), ("CompoundBrace", "swap"),
                                        ("Birdsmouth", "ok"), ("Trench", "ok"),
                                        ("WedgedHalfDovetail", "swap"), ("StepLap", "ok"),
                                        ("DropInPocket", "swap"), ("HousedDovetail", "swap"),
                                        ("DovetailHalfLap", "swap"),
                                        ("DovetailBraceLap", "swap"),
                                        ("EndHousing", "swap")]
    assert names[core.CROSSING] == [("HalfLap", "ok")] + tie + [("Birdsmouth", "ok"),
                                                                ("Trench", "ok"),
                                                                ("Butt", "ok"),
                                                                ("StepLap", "ok"),
                                                                ("EndHousing", "ok")]
    assert names[core.CORNER] == [("HalfLap", "ok"), ("Trench", "ok"), ("Butt", "ok"),
                                  ("TongueFork", "ok"), ("EndHousing", "ok")]
    assert names[core.COLLINEAR] == [("Scarf", "ok"), ("HalvedScarf", "ok"),
                                     ("BridleScarf", "ok"), ("KamaTsugi", "ok"),
                                     ("OkkakeDaisen", "ok"), ("SplinedScarf", "ok")]
    assert names[core.PARALLEL] == []


# ------------------------------------------------------------ primitives
def test_cylinder_overlap_and_line_span():
    box = core.Frame(Vec(), Vec(1, 0, 0), Vec(0, 1, 0), Vec(0, 0, 1)).box(0, 10, 0, 10, 0, 10)
    c = core.Cyl(Vec(-5, 5, 5), Vec(15, 5, 5), 2)
    assert core.convex_overlap(box, c)
    assert not core.convex_overlap(box, core.Cyl(Vec(-5, 13, 5), Vec(15, 13, 5), 2))
    assert approx(c.hull().volume(), 16 * math.tan(math.pi / 16) * 4 * 20)
    f = beam((0, 0, 0), (1000, 0, 0), 100, 200)
    assert core.line_box_span(f, Vec(500, 0, 0), Vec(0, 1, 0)) == (-50, 50)
    assert core.line_box_span(f, Vec(500, 0, 300), Vec(0, 1, 0)) is None


def test_frame_is_affine():
    f = core.Frame(Vec(1, 2, 3), Vec(2, 0, 0), Vec(1, 1, 0), Vec(0, 0, 3))
    h = f.box(0, 1, 0, 1, 0, 1)
    assert approx(h.volume(), 2 * 1 * 3)   # |det| of the frame


# --------------------------------------------------------- M&T with pegs
def test_mortise_tenon_type_matches_step1():
    t, p = beam((2000, 0, 2500), (0, 0, 2500)), post()
    r = layout("MortiseTenon", t, p)
    lay = core.joint_layout(t, p, core.JointParams())
    assert r.detail == lay and r.loose == []
    assert r.cuts[0].adds == [lay.tenon] and r.cuts[1].subs == [lay.mortise]


def test_drawbore_pegs():
    t, p = beam((2000, 0, 2500), (0, 0, 2500)), post()
    r = layout("MortiseTenon", t, p, Pegs=1, Thickness=50, PegDiameter=25)
    info = r.expected["pegs"]
    assert approx(info["distance"], 25 * P["peg_distance_of_diameter"])
    assert approx(info["offset"], 25.4 / 8)
    (mt,), (tt,) = r.cuts[1].subs[1:], r.cuts[0].subs
    # mortise member hole: through the 200 post along the beam's y, 62.5
    # from the face at x = 100; tenon hole 1/8 in. nearer the shoulder
    assert approx(mt.p0.x, 100 - 62.5) and approx(abs(mt.p1.y - mt.p0.y), 202)
    assert approx(tt.p0.x, 100 - 62.5 + 25.4 / 8)
    assert approx(abs(tt.p1.y - tt.p0.y), 52)
    assert len(r.loose) == 1 and approx(r.loose[0].length, 200)


def test_peg_errors_and_warnings():
    t, p = beam((2000, 0, 2500), (0, 0, 2500)), post()
    with pytest.raises(ValueError, match="shoulder"):
        layout("MortiseTenon", t, p, Pegs=1, PegDiameter=25, PegDistance=14)
    with pytest.raises(ValueError, match="do not fit"):
        layout("MortiseTenon", t, p, Pegs=6, PegDiameter=25)
    with pytest.raises(ValueError, match="end of the"):
        layout("MortiseTenon", t, p, Pegs=1, Through=False, TenonLength=60,
                      PegDiameter=25, PegDistance=55)
    r = layout("MortiseTenon", t, p, Pegs=1, Through=False, TenonLength=80,
                      PegDiameter=25, PegDistance=50)
    assert any("relish" in w for w in r.warnings)
    r = layout("MortiseTenon", t, p, Pegs=2, PegDiameter=25)
    assert any("apart" in w for w in r.warnings)


def test_pegs_on_oblique_entry():
    d = Vec(math.cos(math.radians(30)), math.sin(math.radians(30)), 0)
    t = beam(d * 2000 + Vec(0, 0, 2000), (0, 0, 2000))
    # square to the cheeks, a shallow peg would leave the post through the
    # face the beam covers
    with pytest.raises(ValueError, match="entry face"):
        layout("MortiseTenon", t, post(), Pegs=1)
    r = layout("MortiseTenon", t, post(), Pegs=1, PegDistance=120)
    assert len(r.loose) == 1
    # the tool clears the oblique side face by r tan(angle) + 1 mm, the peg
    # stops r tan(angle) short of it
    tool, peg = r.cuts[1].subs[-1], r.loose[0]
    assert tool.length - peg.length > 2 + 4 * 12.5 * math.tan(math.radians(30)) - 1e-6
    hole = r.cuts[0].subs[0]
    assert approx(abs(hole.axis.dot(t.y)), 1.0)


# --------------------------------------------------------------- tusk
def test_tusk_tenon_geometry():
    t, p = beam((2000, 0, 2500), (0, 0, 2500)), post()
    r = layout("TuskTenon", t, p)
    T, W = 50.0, 200 * 2 / 3
    proj = T * P["tusk_projection_of_thickness"]
    tenon = r.cuts[0].adds[0]
    assert approx(tenon.volume(), T * W * (200 + proj))
    xs = [v.x for v in tenon.vertices]
    assert approx(min(xs), -100 - proj) and approx(max(xs), 100)
    hole, wedge = r.cuts[0].subs[0], r.loose[0]
    # the wedge sits outside the post (touching its far face) and inside
    # the hole where it passes the tenon
    post_box = core.member_body(p)
    assert not core.convex_overlap(wedge, post_box)
    assert max(v.x for v in wedge.vertices) <= -100 + 1e-9
    # inner side of the hole 1/16 in. inside the far face
    assert approx(max(v.x for v in hole.vertices), -100 + 25.4 / 16)
    assert r.expected["relish"] > P["tusk_relish_min"]
    assert r.cuts[1].intrusions[0].volume() == pytest.approx(T * W * 200)


def test_tusk_errors():
    t, p = beam((2000, 0, 2500), (0, 0, 2500)), post()
    with pytest.raises(ValueError, match="breaks out of the end"):
        layout("TuskTenon", t, p, TuskProjection=40)
    with pytest.raises(ValueError, match="no wood beside"):
        layout("TuskTenon", t, p, WedgeHoleWidth=140)
    r = layout("TuskTenon", t, p, TuskProjection=68)
    assert any("beyond the wedge hole" in w for w in r.warnings)
    r = layout("TuskTenon", t, p, WedgeThrough="Width")
    assert r.loose and not core.convex_overlap(r.loose[0], core.member_body(p))


# ------------------------------------------------------------- half lap
def _total_removed(r):
    return sum(c.regions[0].volume() for c in r.cuts)


def test_cross_lap_halves():
    a = beam((-1000, 0, 0), (1000, 0, 0), 150, 200)
    b = beam((0, -1000, 0), (0, 1000, 0), 150, 200)
    r = layout("HalfLap", a, b)
    assert r.results["Variant"] == "cross lap"
    assert approx(r.expected["removed_a"], 150 * 150 * 100)
    assert approx(_total_removed(r), 150 * 150 * 200)
    ra, rb = r.cuts[0].regions[0], r.cuts[1].regions[0]
    assert max(v.z for v in ra.vertices) == pytest.approx(0)      # a cut from below
    assert min(v.z for v in rb.vertices) == pytest.approx(0)
    assert not core.convex_overlap(ra, rb)
    assert r.cuts[0].end is None and r.cuts[1].end is None
    r = layout("HalfLap", a, b, LapFlip=True, LapDepth=60)
    ra = r.cuts[0].regions[0]
    assert min(v.z for v in ra.vertices) == pytest.approx(40)


def test_cross_lap_oblique_and_unequal_depths():
    a = beam((-1000, 0, 0), (1000, 0, 0), 150, 200)
    d = Vec(math.cos(math.radians(60)), math.sin(math.radians(60)), 0)
    b = beam(d * -1000 + Vec(0, 0, 25), d * 1000 + Vec(0, 0, 25), 120, 150)  # flush top
    r = layout("HalfLap", a, b)
    area = 150 * 120 / math.sin(math.radians(60))
    assert approx(r.expected["zone_area"], area)
    assert approx(r.expected["shared"], 150)
    assert approx(_total_removed(r), area * 150)


def test_lap_needs_aligned_faces_and_overlap():
    a = beam((-1000, 0, 0), (1000, 0, 0))
    with pytest.raises(ValueError, match="rolled"):
        layout("HalfLap", a, beam((0, -1000, 0), (0, 1000, 0), roll=20))
    with pytest.raises(ValueError, match="do not overlap"):
        layout("HalfLap", a, beam((0, -1000, 300), (0, 1000, 300)))
    with pytest.raises(ValueError, match="half lap needs"):
        layout("HalfLap", a, beam((1000, 0, 0), (2000, 0, 0)))


def test_end_lap_trims_both():
    a = beam((0, 0, 0), (1000, 0, 0), 150, 200)
    b = beam((0, 1000, 0), (0, 0, 0), 150, 200)
    r = layout("HalfLap", a, b)
    assert r.results["Variant"] == "end lap"
    ca, cb = r.cuts
    assert ca.end is False and approx(ca.end_plane.point.x, -75)
    assert cb.end is True and approx(cb.end_plane.point.y, -75)
    body_a = core.member_body(a, ca.end_plane, None)
    assert approx(body_a.volume(), 150 * 200 * 1075)


def test_tee_lap():
    a = beam((0, 1000, 0), (0, 0, 0), 150, 200)       # end
    b = beam((-1000, 0, 0), (1000, 0, 0), 150, 200)   # side
    r = layout("HalfLap", a, b)
    assert r.results["Variant"] == "tee lap"
    assert r.cuts[0].end is True and r.cuts[1].end is None


# ---------------------------------------------------------------- scarf
def test_scarf_halves():
    a = beam((0, 0, 0), (1000, 0, 0), 150, 200)
    b = beam((1100, 0, 0), (3000, 0, 0), 150, 200)   # 100 mm gap
    r = layout("Scarf", a, b)
    L = 200 * P["scarf_length_of_depth"]
    pa, pb = r.cuts[0].adds[0], r.cuts[1].adds[0]
    assert approx(pa.volume(), 150 * L * 200 / 2) and approx(pb.volume(), pa.volume())
    assert not core.convex_overlap(pa, pb)
    assert approx(r.cuts[0].end_plane.point.x, 1050 - L / 2)
    assert approx(r.cuts[1].end_plane.point.x, 1050 + L / 2)
    assert r.cuts[0].end is True and r.cuts[1].end is False
    assert approx(r.expected["butt"], 38.1)


def test_scarf_options_and_errors():
    a = beam((0, 0, 0), (1000, 0, 0), 150, 200)
    b = beam((3000, 0, 0), (1000, 0, 0), 150, 200)   # reversed direction
    r = layout("Scarf", a, b, ScarfPlane="Width", Pegs=3, ScarfOffset=50)
    assert approx(r.cuts[0].end_plane.point.x, 1050 - 150 * 4 / 2)
    assert len(r.loose) == 3 and approx(r.loose[0].length, 150)
    assert r.cuts[1].end is True
    with pytest.raises(ValueError, match="same section"):
        layout("Scarf", a, beam((1000, 0, 0), (3000, 0, 0), 150, 220))
    with pytest.raises(ValueError, match="swallows"):
        layout("Scarf", a, b, ScarfLength=2100)
    with pytest.raises(ValueError, match="collinear"):
        layout("Scarf", a, beam((500, -1000, 0), (500, 1000, 0)))
