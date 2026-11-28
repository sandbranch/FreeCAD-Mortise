"""Plain pytest for the pure geometry core (no FreeCAD needed).

Run: python3 -m pytest tests
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import core  # noqa: E402
from freecad.mortise.core import JointParams, Vec, joint_layout, member_frame  # noqa: E402


def post(x=0.0, y=0.0, w=200, h=200, roll=0.0, z0=0.0, z1=3000.0):
    return member_frame((x, y, z0), (x, y, z1), w, h, roll)


def beam(a, b, w=150, h=200, roll=0.0):
    return member_frame(a, b, w, h, roll)


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


# ------------------------------------------------------------------ frames
def test_frame_horizontal_axes():
    f = member_frame((0, 0, 0), (1000, 0, 0), 100, 200)
    assert f.x == Vec(1, 0, 0) and f.z == Vec(0, 0, 1) and f.y == Vec(0, 1, 0)
    assert f.length == 1000


def test_frame_vertical_uses_global_x_as_up():
    f = member_frame((0, 0, 0), (0, 0, 3000), 100, 200)
    assert f.z == Vec(1, 0, 0)
    assert approx(f.y.dot(f.x), 0) and approx(f.y.length, 1)


def test_frame_roll_turns_section():
    f = member_frame((0, 0, 0), (1000, 0, 0), 100, 200, 90)
    assert approx(f.y.z, 1) and approx(f.z.y, -1)


def test_frame_rejects_degenerate():
    with pytest.raises(ValueError):
        member_frame((1, 2, 3), (1, 2, 3), 100, 100)
    with pytest.raises(ValueError):
        member_frame((0, 0, 0), (1, 0, 0), 0, 100)


# ------------------------------------------------------------------ joints
def test_through_tenon_defaults_are_placeholder_ratios():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    lay = joint_layout(t, post(), JointParams())
    assert lay.tenon_at_end
    assert approx(lay.thickness, 50) and approx(lay.tenon_width, 200 * 2 / 3)
    assert approx(lay.tenon_length, 200)  # through the 200 post
    assert approx(lay.tenon.volume(), 50 * 200 * 2 / 3 * 200)
    assert approx(lay.expected_void, lay.tenon.volume())
    # shoulder on the post face that faces the beam
    assert approx(lay.shoulder_point.x, 100) and lay.face_name in ("+y", "-y", "+z", "-z")


def test_tenon_at_start_end():
    t = beam((0, 0, 2500), (2000, 0, 2500))
    lay = joint_layout(t, post(), JointParams())
    assert not lay.tenon_at_end
    assert approx(lay.tenon_dir.x, -1)


def test_blind_default_and_explicit_length():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    lay = joint_layout(t, post(), JointParams(through=False))
    assert approx(lay.tenon_length, 200 * 2 / 3)
    lay = joint_layout(t, post(), JointParams(through=False, tenon_length=80,
                                              mortise_clearance=10))
    assert approx(lay.tenon_length, 80)
    assert approx(lay.mortise_region.volume(), 50 * 200 * 2 / 3 * 90)
    assert approx(lay.expected_void, 50 * 200 * 2 / 3 * 90)
    with pytest.raises(ValueError, match="far face"):
        joint_layout(t, post(), JointParams(through=False, tenon_length=200))


def test_offsets_move_tenon_in_member_frame():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    lay = joint_layout(t, post(), JointParams(thickness_offset=30, width_offset=-20))
    c = lay.tenon.centroid_approx() - lay.shoulder_point
    assert approx(c.dot(t.y), 30) and approx(c.dot(t.z), -20)
    # same offsets on a start-end tenon mean the same side of the member
    t2 = beam((0, 0, 2500), (2000, 0, 2500))
    lay2 = joint_layout(t2, post(), JointParams(thickness_offset=30, width_offset=-20))
    c2 = lay2.tenon.centroid_approx() - lay2.shoulder_point
    assert approx(c2.dot(t2.y), 30) and approx(c2.dot(t2.z), -20)
    with pytest.raises(ValueError, match="leaves"):
        joint_layout(t, post(), JointParams(thickness_offset=60))


def test_housing_shoulder_depth():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    lay = joint_layout(t, post(), JointParams(shoulder_depth=20))
    assert approx(lay.shoulder_point.x, 80)
    assert approx(lay.tenon_length, 180)
    assert approx(lay.housing_region.volume(), 150 * 200 * 20)
    assert approx(lay.expected_void, 50 * 200 * 2 / 3 * 180 + 150 * 200 * 20)


def test_oblique_entry():
    a = 30.0
    d = Vec(math.cos(math.radians(a)), math.sin(math.radians(a)), 0)
    t = beam(d * 2000 + Vec(0, 0, 2000), (0, 0, 2000))
    lay = joint_layout(t, post(), JointParams())
    assert approx(lay.cos_entry, math.cos(math.radians(a)))
    assert approx(lay.tenon_length, 200 / lay.cos_entry)
    assert approx(lay.tenon.volume(), lay.expected_tenon_volume)


def test_breakout_detected():
    t = beam((2000, 300, 2500), (0, 300, 2500))  # axis misses the post
    with pytest.raises(ValueError, match="breaks out"):
        joint_layout(t, post(), JointParams())
    t = beam((2000, 0, 2950), (0, 0, 2950))  # tenon past the post top
    with pytest.raises(ValueError, match="breaks out"):
        joint_layout(t, post(), JointParams())


def test_parallel_and_too_oblique_refused():
    with pytest.raises(ValueError, match="parallel"):
        joint_layout(post(x=500), post(), JointParams())
    # a steep rafter-like member nearly parallel to the post
    t = member_frame((100, 0, 4000), (0, 0, 2500), 150, 200)
    with pytest.raises(ValueError, match="obliquely"):
        joint_layout(t, post(), JointParams())


# ------------------------------------------------------------------ bodies
def test_member_body_trimmed_at_shoulder():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    lay = joint_layout(t, post(), JointParams())
    plan = core.plan_member(t, [("J", lay)], [])
    assert not plan.errors
    assert approx(plan.body.volume(), 150 * 200 * 1900)  # 2000 - half post


def test_member_body_extends_when_post_moves_away():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    lay = joint_layout(t, post(x=-300), JointParams())
    plan = core.plan_member(t, [("J", lay)], [])
    assert approx(plan.body.volume(), 150 * 200 * 2200)


def test_two_tenons_on_one_end_is_an_error():
    t = beam((2000, 0, 2500), (0, 0, 2500))
    l1 = joint_layout(t, post(), JointParams())
    l2 = joint_layout(t, post(x=-150, w=100, h=100), JointParams())
    plan = core.plan_member(t, [("A", l1), ("B", l2)], [])
    assert plan.errors and "one tenon per member end" in plan.errors[0]


def test_tenons_at_both_ends():
    g = beam((0, 0, 2400), (3000, 0, 2400))
    l1 = joint_layout(g, post(), JointParams())
    l2 = joint_layout(g, post(x=3000), JointParams())
    assert not l1.tenon_at_end and l2.tenon_at_end
    plan = core.plan_member(g, [("A", l1), ("B", l2)], [])
    assert not plan.errors and not plan.warnings
    assert approx(plan.body.volume(), 150 * 200 * 2800)


# --------------------------------------------------------------- conflicts
def test_overlap_basic():
    def box(x0, x1):
        return core.clipped_prism(Vec(0, 0, 0), Vec(1, 0, 0), Vec(0, 1, 0), Vec(0, 0, 1),
                                  core.rect_corners(0, 0, 10, 10),
                                  core.Plane(Vec(x0, 0, 0), Vec(1, 0, 0)),
                                  core.Plane(Vec(x1, 0, 0), Vec(1, 0, 0)))
    assert core.hexa_overlap(box(0, 10), box(5, 15))
    assert not core.hexa_overlap(box(0, 10), box(10, 20))  # touching only
    assert not core.hexa_overlap(box(0, 10), box(11, 20))


def test_two_through_tenons_same_height_collide():
    p = post()
    a = beam((2000, 0, 2400), (0, 0, 2400))
    b = beam((0, -2000, 2400), (0, 0, 2400))
    la = joint_layout(a, p, JointParams())
    lb = joint_layout(b, p, JointParams())
    msgs = core.conflicts([], [("A", la), ("B", lb)])
    assert msgs and "collide" in msgs[0]


def test_two_tenons_different_heights_do_not_conflict():
    p = post()
    a = beam((2000, 0, 2400), (0, 0, 2400))
    b = beam((0, -2000, 2000), (0, 0, 2000))
    la = joint_layout(a, p, JointParams())
    lb = joint_layout(b, p, JointParams(through=False))
    assert core.conflicts([], [("A", la), ("B", lb)]) == []


def test_opposite_blind_tenons_short_enough_pass():
    p = post()
    a = beam((2000, 0, 2400), (0, 0, 2400))
    b = beam((-2000, 0, 2400), (0, 0, 2400))
    la = joint_layout(a, p, JointParams(through=False, tenon_length=80))
    lb = joint_layout(b, p, JointParams(through=False, tenon_length=80))
    assert core.conflicts([], [("A", la), ("B", lb)]) == []
    lb = joint_layout(b, p, JointParams(through=False, tenon_length=130))
    msgs = core.conflicts([], [("A", la), ("B", lb)])
    assert msgs and "collide" in msgs[0]


def test_mortise_hitting_own_tenon_reported():
    # Post drawn from z=-200 (its nominal foot overlaps the sill). Its foot
    # tenon is cut where it meets the sill, so a mortise placed low in the
    # post's nominal box lands inside its own tenon.
    p = member_frame((0, 0, -200), (0, 0, 3000), 200, 200)
    sill = member_frame((-1000, 0, -100), (1000, 0, -100), 200, 200)
    foot = joint_layout(p, sill, JointParams(through=False))
    assert not foot.tenon_at_end
    b = beam((2000, 0, -140), (0, 0, -140), 150, 60)
    lb = joint_layout(b, p, JointParams())
    msgs = core.conflicts([("Foot", foot)], [("B", lb)])
    assert msgs and "cuts into the tenon of Foot" in msgs[0]
    b = beam((2000, 0, 500), (0, 0, 500), 150, 60)
    lb = joint_layout(b, p, JointParams())
    assert core.conflicts([("Foot", foot)], [("B", lb)]) == []
