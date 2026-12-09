"""Pure tests of the German collar beam roof generator (german_roofs.py)
and the Holzer tradition. Sources: docs/german-roof-sources.md."""
import itertools
import math
import re

import pytest

from freecad.mortise import german_roofs, ifc, traditions
from german_layout import lay_out, problems

VARIANTS = [(b, st, cp, wp, hb)
            for b, st, cp, wp, hb in itertools.product((1, 2, 3), german_roofs.STUHLS,
                                                       (2, 3, 4), (True, False),
                                                       (True, False))
            if st != "None" or hb]

OTHER_PARAMETERS = [
    {"Span": 8000, "RidgeHeight": 6000, "CollarHeight": 3000, "PostInset": 2240,
     "StrutFoot": 900, "HeadBraceDrop": 400, "HeadBraceReach": 400},
    {"RidgeHeight": 8500, "StrutFoot": 1600},
    {"RidgeHeight": 6500, "PostInset": 3300, "StrutFoot": 1300},
    {"CoupleSpacing": 1000, "TieOverhang": 300},
    {"RafterDepth": 180, "CollarDepth": 180, "StrutDepth": 180, "TieDepth": 320},
    {"CogDepth": 30},
    {"HeadBraceDrop": 450, "HeadBraceReach": 600},
    {"CollarHeight": 4000, "PostInset": 3000, "StrutFoot": 1200},
    {"Span": 9000, "PostInset": 2600, "StrutFoot": 1400, "RidgeHeight": 8000,
     "CoupleSpacing": 1000, "CollarHeight": 3500, "CogDepth": 30},
]


# lying Stuhl: the sets above where they apply, plus its own parameters
LYING_PARAMETERS = [
    {"Span": 8000, "RidgeHeight": 6000, "CollarHeight": 3000, "KneeBraceFoot": 1900,
     "KneeBraceHead": 3200},
    {"RidgeHeight": 8500},
    {"RidgeHeight": 6500},
    {"CoupleSpacing": 1000, "TieOverhang": 300},
    {"RafterDepth": 180, "CollarDepth": 180, "TieDepth": 320},
    {"CogDepth": 30},
    {"CollarHeight": 4000},
    {"KneeBraceFoot": 2200, "KneeBraceHead": 3600},
    {"LyingGap": 0},
    {"LyingGap": 150},
    {"SpannriegelDrop": 89},
    {"LyingPostWidth": 180, "LyingPostDepth": 260},
    {"Span": 9000, "RidgeHeight": 8000, "CoupleSpacing": 1000, "CollarHeight": 3500,
     "CogDepth": 30, "KneeBraceHead": 3800},
]


@pytest.mark.parametrize("variant", VARIANTS, ids=lambda v: "-".join(map(str, v)))
def test_every_variant_lays_out_clean(variant):
    F, cuts, results, _v = lay_out(*variant)
    assert problems(F, cuts, results) == []


@pytest.mark.parametrize("values", OTHER_PARAMETERS, ids=lambda v: ",".join(v))
def test_other_parameters_lay_out_clean(values):
    for bays, couples in ((1, 2), (2, 3), (3, 4)):
        F, cuts, results, _v = lay_out(bays, "Standing", couples, values=values)
        assert problems(F, cuts, results) == [], (bays, couples)


@pytest.mark.parametrize("values", LYING_PARAMETERS, ids=lambda v: ",".join(v))
def test_lying_parameters_lay_out_clean(values):
    for bays, couples in ((1, 2), (2, 3), (3, 4)):
        F, cuts, results, _v = lay_out(bays, "Lying", couples, values=values)
        assert problems(F, cuts, results) == [], (bays, couples)


def _pts(reg):
    for a in ("points", "vertices", "pts"):
        if hasattr(reg, a):
            return list(getattr(reg, a))
    return [q for h in reg.parts for q in _pts(h)]


def _xrange(f):
    h = abs(f.y.x) * f.width / 2 + abs(f.z.x) * f.height / 2
    return f.start.x - h, f.start.x + h


@pytest.mark.parametrize("values", [{}, OTHER_PARAMETERS[0], OTHER_PARAMETERS[1]])
def test_steigstreben_housed_from_the_bundseite(values):
    """Every strut lap's housing in tie, post and collar is open to the +x
    face (the Bundseite) and does not reach the other face; the strut keeps
    its +x half (flush)."""
    F, _c, results, _v = lay_out(2, values=values)
    n = 0
    for jn, res in results.items():
        m = re.match(r"Strut(\d+)([AB])(Tie|Post|Collar)$", jn)
        if not m:
            continue
        i, sd, kind = m.groups()
        part = {"Tie": "Tie" + i, "Post": "Post" + i + sd, "Collar": "Collar" + i}[kind]
        lo, hi = _xrange(F[part])
        xs = [q.x for r in res.cuts[1].regions if type(r).__name__ != "Cyl"
              for q in _pts(r)]
        assert abs(max(xs) - hi) < 1e-6 and min(xs) > lo + 1e-6, jn
        sx = [q.x for r in res.cuts[0].regions if type(r).__name__ != "Cyl"
              for q in _pts(r)]
        slo, shi = _xrange(F["Strut%s%s" % (i, sd)])
        assert abs(min(sx) - slo) < 1e-6 and abs(shi - hi) < 1e-6, jn
        n += 1
    assert n == 18


def test_geometry_of_bild_5_51():
    """Holzer pp162-166: 10 m span, 7.50 m high, couples 0.90 m, Binder every
    third couple, collar at half height (5.00 m between the rafter axes),
    posts 2.80 m in, Steigstreben parallel to the rafters from 1.00 m on the
    tie to 0.70 m inside the post on the collar, crossing the post 1.05 m
    under the collar; ties 24/36, the rest 16/16."""
    F, _c, _r, v = lay_out(2)
    ra = F["Rafter0A"]
    pitch = math.degrees(math.atan2(ra.end.z - ra.start.z, ra.end.y - ra.start.y))
    assert abs(pitch - math.degrees(math.atan(7500 / 5000))) < 1e-9
    assert abs(pitch - 56.31) < 0.01
    assert abs(ra.end.z - 7500) < 1e-9 and abs(ra.end.y - 5000) < 1e-9
    col = F["Collar0"]
    assert abs(col.start.z - 3750) < 1e-9
    assert abs(abs(col.end.y - col.start.y) - 5000) < 1e-6
    assert abs(F["Rafter1A"].start.x - 900) < 1e-9
    assert sorted(n for n in F if n.startswith("Post")) == \
        ["Post0A", "Post0B", "Post3A", "Post3B", "Post6A", "Post6B"]
    post = F["Post3A"]
    assert abs(post.start.y - 2800) < 1e-9 and abs(post.x.z - 1.0) < 1e-12
    assert abs(F["Post3B"].start.y - 7200) < 1e-9
    st = F["Strut3A"]
    assert abs(st.start.y - 1000) < 1e-9 and abs(st.start.z) < 1e-9
    assert abs(st.x.cross(ra.x).length) < 1e-12           # parallel to the rafters
    assert abs(st.end.z - 3750) < 1e-9 and abs(st.end.y - 3500) < 1e-9   # 0.70 inside
    z_cross = (2800 - 1000) * 7500 / 5000
    assert abs(3750 - z_cross - 1050) < 1e-9
    tie = F["Tie0"]
    assert (tie.width, tie.height) == (240, 360)
    assert all((F[n].width, F[n].height) == (160, 160)
               for n in ("Rafter0A", "Collar0", "Post0A", "Strut0A", "StuhlPlateA"))
    # Stuhl plate under the collars, cogged: its top CogDepth into the collar
    plate = F["StuhlPlateA"]
    assert abs(plate.start.z + 80 - (3750 - 80 + v["CogDepth"])) < 1e-9
    sill = F["StuhlSillA"]
    assert abs(sill.start.z - 80 - (-v["CogDepth"])) < 1e-9


def test_geometry_of_bild_6_40():
    """Holzer p220, Bild 6.40: the same 10 m by 7.50 m roof with a lying
    Stuhl: posts 20/30, a Spannriegel between their heads under the plate,
    the collar above it (not touching), head braces from the posts to the
    Spannriegel. The Binder rafter lies on the post's back, here with a
    LyingGap of air (p187), so the post is parallel to it; the figure's
    system lines are steeper (see docs/german-roof-sources.md)."""
    F, cuts, r, v = lay_out(2, "Lying")
    ra, post = F["Rafter3A"], F["Post3A"]
    assert (post.width, post.height) == (200, 300)
    assert abs(post.start.z) < 1e-9
    assert abs(post.x.cross(ra.x).length) < 1e-12
    dist = abs((post.start - ra.start).cross(ra.x).length)
    assert abs(dist - (160 / 2 + 300 / 2 + v["LyingGap"])) < 1e-9
    plate, col, sr = F["StuhlPlateA"], F["Collar3"], F["Spannriegel3"]
    assert abs(plate.start.z + 80 - (3750 - 80 + v["CogDepth"])) < 1e-9
    assert abs(sr.start.z + 80 - (plate.start.z - 80 - v["SpannriegelDrop"])) < 1e-9
    assert col.start.z - 80 > sr.start.z + 80                   # collar clear above
    assert abs(post.end.z - (plate.start.z - 80)) < 1e-9        # head on the plate
    assert abs(sr.start.y - (10000 - sr.end.y)) < 1e-9          # symmetric
    kb = F["KneeBrace3A"]
    assert abs(kb.start.z - v["KneeBraceFoot"]) < 1e-9
    assert abs(kb.end.y - v["KneeBraceHead"]) < 1e-9 and abs(kb.end.z - sr.start.z) < 1e-9
    assert sorted(n for n in F if n.startswith("Post")) == \
        ["Post0A", "Post0B", "Post3A", "Post3B", "Post6A", "Post6B"]
    assert not any(n.startswith(("StuhlSill", "Strut", "HeadBrace")) for n in F)
    # the plate is cogged to every collar, the post head tenon is turned
    assert "Collar1PlateA" in r and r["Post3AHead"].results["ActualThickness"] == 60
    # foot tenon not pegged (p187); Spannriegel tenon through the post, a
    # third of the post thick (p189), pegged
    assert not r["Post3AFoot"].loose
    sr_j = r["Spannriegel3A"]
    assert len(sr_j.loose) == 1 and abs(sr_j.results["ActualThickness"] - 160 / 3) < 1e-9


def test_no_stuhl_and_refusals():
    F, _c, _r, _v = lay_out(1, "None")
    assert not any(n.startswith(("Post", "Strut", "Stuhl", "HeadBrace")) for n in F)
    with pytest.raises(ValueError, match="under the collar"):
        german_roofs.collar_roof(values={"PostInset": 2300})
    with pytest.raises(ValueError, match="must cross the post"):
        german_roofs.collar_roof(values={"StrutFoot": 2900})
    with pytest.raises(ValueError, match="past the middle"):
        german_roofs.collar_roof(values={"StrutFoot": 2700, "PostInset": 4000})
    with pytest.raises(ValueError, match="stuhl must be"):
        german_roofs.collar_roof(stuhl="Leaning")
    with pytest.raises(ValueError, match="run into the rafter above"):
        german_roofs.collar_roof(stuhl="Lying", values={"LyingGap": -5})
    with pytest.raises(ValueError, match="above the post's head"):
        german_roofs.collar_roof(stuhl="Lying", values={"SpannriegelDrop": 80})
    with pytest.raises(ValueError, match="meet past the middle"):
        german_roofs.collar_roof(stuhl="Lying", values={"Span": 8000, "RidgeHeight": 6000})
    german_roofs.collar_roof(stuhl="Lying", values={"SpannriegelDrop": 89})
    with pytest.raises(ValueError):
        german_roofs.collar_roof(bays=0)


def test_joints_record_holzer_and_its_rules():
    _ms, js, _t = german_roofs.collar_roof()
    assert {j.params["Tradition"] for j in js} == {traditions.HOLZER.name}
    h = traditions.HOLZER
    assert h.get("tenon_thickness", width=160) == pytest.approx(160 / 3)
    assert h.get("peg_diameter") == 24.0
    assert h.get("lap_peg_diameter", width=160) == 24.0
    assert h.get("drawbore_offset", diameter=24) == 0.0
    assert h.status("peg_diameter") == "sourced"
    assert h.status("blind_length").startswith("inherited (TRADA")
    _F, _c, r, _v = lay_out(1)
    foot = r["Rafter0AFoot"]
    assert foot.results["ActualThickness"] == pytest.approx(160 / 3)


def test_ifc_roles():
    ms, _j, _t = german_roofs.collar_roof()
    assert {m.role for m in ms} <= set(ifc.ROLE_CLASS)
