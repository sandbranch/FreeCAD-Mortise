"""Plain pytest for the step 3 tradition layer (no FreeCAD needed).

The TRADA tests rebuild the book's own dimensioned joints (Ross, Mettem,
Holloway, Green oak in construction, TRADA 2007; printed page numbers):
Fig AIII.1 (p163), the pull-out test joint after Shanks and Walker, and
Fig 5.22b (p48), the pegged mortise and tenon.

Run: python3 -m pytest tests
"""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad.mortise import core, joints, traditions  # noqa: E402
from freecad.mortise.core import member_frame  # noqa: E402

TRADA = traditions.TRADA.name
LEGACY = traditions.LEGACY


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def aiii1(**kw):
    """Fig AIII.1: 8 x 8 in. (200 x 200) post, 6 x 4 in. (150 deep x 100
    wide) beam tenoned into its side, blind, one peg."""
    post = member_frame((0, 0, 0), (0, 0, 2000), 200, 200)
    beam = member_frame((1500, 0, 1000), (0, 0, 1000), 100, 150)
    kw.setdefault("Tradition", TRADA)
    kw.setdefault("Through", False)
    kw.setdefault("Pegs", 1)
    return beam, post, joints.layout("MortiseTenon", beam, post, **kw)


# ------------------------------------------------------------ the profiles
def test_profiles_and_default():
    assert traditions.NAMES[0] == TRADA and traditions.DEFAULT == TRADA
    assert traditions.of({}) is traditions.TRADA
    assert traditions.of({"Tradition": LEGACY}) is traditions.PLACEHOLDER
    with pytest.raises(ValueError):
        traditions.get("Japanese (later)")
    assert joints.PROP["Tradition"].enum == traditions.NAMES


def test_every_rule_has_status_and_source():
    for t in traditions.TRADITIONS:
        for k in t.keys():
            r, owner = t.rule(k)
            assert r.status in (traditions.SOURCED, traditions.EXAMPLE, traditions.CHOSEN)
            assert r.source
            if t is traditions.TRADA:
                assert t.status(k).startswith("inherited") == (owner is not t)
    # TRADA's own values cite the book's pages
    for k, r in traditions.TRADA.rules.items():
        assert "p" in r.source and any(ch.isdigit() for ch in r.source), k


def test_placeholder_is_step_2():
    P = core.PLACEHOLDER_PROPORTIONS
    t = traditions.PLACEHOLDER
    assert t.get("tenon_thickness", width=150) == 150 * P["thickness_of_width"]
    assert t.get("tenon_width", height=200) == 200 * P["tenon_width_of_height"]
    assert t.get("blind_length", available=200, clearance=0) == 200 * P["blind_length_of_available"]
    assert t.get("mortise_clearance") == 0.0
    assert t.get("drawbore_offset", diameter=25) == P["drawbore_offset"]
    assert t.get("peg_edge_min", diameter=25) is None
    assert t.get("cross_grain_shrinkage") is None
    assert t.get("scarf_length", depth=200) == 800


# ------------------------------------------------------- TRADA: Fig AIII.1
def test_trada_reproduces_fig_aiii1():
    beam, post, r = aiii1()
    lay, info = r.detail, r.expected["pegs"]
    assert approx(lay.thickness, 38)               # 38 mm tenon thickness
    assert approx(lay.tenon_width, 150)            # full depth of the 6 in. beam
    assert approx(lay.tenon_length, 89)            # 89 mm tenon
    assert 10 <= lay.clearance <= 15               # 10-15 mm clearance on the end
    assert approx(lay.clearance, 12.5)
    assert approx(info["diameter"], 19)            # 19 mm peg
    assert approx(info["offset"], 3)               # 3 mm draw (offset)
    # edge distance: one peg diameter of timber between hole and post face
    c = info["centres"][0]
    face_x = 100.0                                  # the post's +x face
    assert approx(c.x - 9.5, face_x - 19) or approx(face_x - (c.x + 9.5), 19)
    assert approx(abs(face_x - c.x) - 9.5, 19)
    # in the tenon the hole is 3 mm nearer the shoulder: 16 mm of timber
    assert approx(abs(face_x - c.x) - 3 - 9.5, 16)
    # the peg sits at mid depth: 75 + 75 (Fig AIII.1)
    assert approx(c.z - (1000 - 75), 75) and approx((1000 + 75) - c.z, 75)
    # mortise depth: tenon + clearance, about half the post (the figure's 100)
    assert approx(lay.tenon_length + lay.clearance, 101.5)
    assert r.warnings == []
    assert "1.14 mm vs 3.00 mm draw" in r.results["Drying"]


def test_trada_face_distance_convention():
    """Fig AIII.1 sets the tenon 38 mm from the beam's face."""
    beam, post, r = aiii1(TenonFace="+y face")
    lay = r.detail
    assert approx(lay.thickness_offset, 100 / 2 - 38 - 38 / 2)
    ys = [beam.to_local(v).y for v in lay.tenon.vertices]
    assert approx(50 - max(ys), 38) and approx(max(ys) - min(ys), 38)
    _, _, r2 = aiii1(TenonFace="-y face")
    ys = [beam.to_local(v).y for v in r2.detail.tenon.vertices]
    assert approx(min(ys) + 50, 38)
    # an explicit offset wins over the convention
    _, _, r3 = aiii1(TenonFace="+y face", ThicknessOffset=5)
    assert approx(r3.detail.thickness_offset, 5)


def test_trada_fig_5_22b_two_pegs():
    """Fig 5.22b: two 19 mm pegs, 19 mm edge distance, 3 mm draw."""
    post = member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    beam = member_frame((2000, 0, 2500), (0, 0, 2500), 150, 200)
    r = joints.layout("MortiseTenon", beam, post, Tradition=TRADA, Pegs=2)
    info = r.expected["pegs"]
    assert approx(info["diameter"], 19) and approx(info["offset"], 3)
    for c in info["centres"]:
        assert approx(100 - c.x - 9.5, 19)
    assert r.warnings == []


def test_explicit_values_override_the_tradition():
    beam, post, r = aiii1(Thickness=50, TenonWidth=120, TenonLength=70, MortiseClearance=5,
                          PegDiameter=25, PegDistance=40, DrawboreOffset=2)
    lay, info = r.detail, r.expected["pegs"]
    assert (lay.thickness, lay.tenon_width, lay.tenon_length, lay.clearance) == (50, 120, 70, 5)
    assert (info["diameter"], info["distance"], info["offset"]) == (25, 40, 2)
    _, _, r = aiii1(PlainPinned=True)
    assert r.expected["pegs"]["offset"] == 0.0


def test_switching_tradition_changes_only_auto_values():
    beam, post, rt = aiii1()
    _, _, rp = aiii1(Tradition=LEGACY)
    assert approx(rp.detail.thickness, 100 / 3) and approx(rp.detail.tenon_width, 100)
    assert rp.detail.clearance == 0.0
    assert approx(rp.expected["pegs"]["offset"], 25.4 / 8)
    assert rp.results["Drying"] == ""
    _, _, rp2 = aiii1(Tradition=LEGACY, Thickness=38)
    assert rp2.detail.thickness == rt.detail.thickness


# ----------------------------------------------------------- peg checks
def test_trada_peg_edge_distance_warnings():
    _, _, r = aiii1(PegDistance=20)        # 10.5 mm of timber to the face
    assert any("edge distance to the mortise face 10.5" in w for w in r.warnings)
    _, _, r = aiii1(Pegs=3, Through=True)  # 150 / 4 = 37.5 to the first peg
    assert not any("tenon edge" in w for w in r.warnings)
    post = member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    beam = member_frame((2000, 0, 2500), (0, 0, 2500), 100, 100)
    r = joints.layout("MortiseTenon", beam, post, Tradition=TRADA, Pegs=3)
    assert any("tenon edge" in w for w in r.warnings)       # 25 - 9.5 < 19
    assert any("apart" in w for w in r.warnings)            # 25 < 2 D
    # the placeholder never had these checks
    r = joints.layout("MortiseTenon", beam, post, Tradition=LEGACY, Pegs=1,
                      PegDiameter=19, PegDistance=20)
    assert not any("edge distance" in w for w in r.warnings)


def test_trada_relish_and_shrinkage():
    # peg 80 mm from the face of a blind 89 mm tenon: hole 9.5 mm from the end
    _, _, r = aiii1(PegDistance=80, TenonLength=95)
    assert any("relish" in w for w in r.warnings)
    # drying: 4 % of the 90 mm between face and peg is 3.6 mm > 3 mm draw
    post = member_frame((0, 0, 0), (0, 0, 3000), 300, 300)
    beam = member_frame((2000, 0, 2500), (0, 0, 2500), 150, 200)
    r = joints.layout("MortiseTenon", beam, post, Tradition=TRADA, Pegs=1, PegDistance=90)
    assert any("use up the 3.00 mm drawbore" in w for w in r.warnings)
    r = joints.layout("MortiseTenon", beam, post, Tradition=TRADA, Pegs=1, PegDistance=70)
    assert not any("drawbore" in w for w in r.warnings)


def test_tusk_and_scarf_follow_the_tradition():
    post = member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    beam = member_frame((2000, 0, 2500), (0, 0, 2500), 150, 200)
    r = joints.layout("TuskTenon", beam, post, Tradition=TRADA)
    assert approx(r.detail.thickness, 38) and approx(r.detail.tenon_width, 200)
    assert "re-driven" in r.results["Drying"]
    a = member_frame((0, 0, 0), (2000, 0, 0), 150, 200)
    b = member_frame((2000, 0, 0), (4000, 0, 0), 150, 200)
    rt = joints.layout("Scarf", a, b, Tradition=TRADA, Pegs=2)
    rp = joints.layout("Scarf", a, b, Tradition=LEGACY, Pegs=2)
    assert rt.expected["length"] == rp.expected["length"] == 800   # book silent
    assert approx(rt.expected["peg"], math.pi * 9.5 ** 2 * 200)     # 19 mm pegs
    assert approx(rp.expected["peg"], math.pi * 12.7 ** 2 * 200)    # 1 in. pins
