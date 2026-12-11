"""Roof form and truss sizes by span after Hodgson, Light and Heavy Timber
Framing Made Easy (1909) pp252-256 (hodgson.py), and the box frame built
with them (stub tenoned trusses)."""
import pytest

from freecad.mortise import core, frames, hodgson as h
from test_frames import lay_out

FT, IN = h.FT, h.IN


@pytest.mark.parametrize("ft,form,roof", [
    (10, "couple", "Coupled rafters"), (11, "couple", "Coupled rafters"),
    (12, "couple close", "Coupled rafters"), (14, "couple close", "Coupled rafters"),
    (16, "collar", "Coupled rafters"), (17, "collar", "Coupled rafters"),
    (18, "king post", "King post trusses"), (30, "king post", "King post trusses"),
    (31, "queen post", "Queen post trusses"), (46, "queen post", "Queen post trusses"),
])
def test_rule_8_forms(ft, form, roof):
    assert h.form_for_span(ft * FT) == (form, roof)


@pytest.mark.parametrize("ft,msg", [(50, "queen and princess"), (80, "compound")])
def test_forms_not_built(ft, msg):
    with pytest.raises(ValueError, match=msg):
        h.form_for_span(ft * FT)


@pytest.mark.parametrize("ft,t,tie,prin", [(20, 4, 9, 5), (25, 5, 10, 6), (30, 6, 11, 7)])
def test_rule_13_king(ft, t, tie, prin):
    s = h.king_sizes(ft * FT)
    assert abs(s["TieWidth"] - t * IN) < 1e-9 and abs(s["PrincipalWidth"] - t * IN) < 1e-9
    assert abs(s["TieHeight"] - tie * IN) < 1e-9
    assert abs(s["PrincipalDepth"] - prin * IN) < 1e-9
    # king post and struts square
    assert s["KingPostWidth"] == s["StrutWidth"] == s["StrutDepth"] == s["PrincipalWidth"]


@pytest.mark.parametrize("ft,cov,t,tie,prin", [
    (32, "tiles", 4, 11, 6), (40, "tiles", 5, 12.6, 7.6), (36, "tiles", 5, 11.8, 6.8),
    (36, "slates", 4, 11.8, 6.8), (40, "slates", 5, 12.6, 7.6)])
def test_rule_14_queen(ft, cov, t, tie, prin):
    s = h.queen_sizes(ft * FT, cov)
    assert abs(s["TieWidth"] - t * IN) < 1e-9
    assert abs(s["TieHeight"] - tie * IN) < 1e-9
    assert abs(s["PrincipalDepth"] - prin * IN) < 1e-9
    assert s["KingPostWidth"] == s["StrutWidth"] == s["StrutDepth"] == s["TieWidth"]


def test_rule_27_queens_a_third_in():
    span = 40 * FT
    roof, sizes, notes = h.roof_for_span(span)
    v = dict(sizes, Span=span)
    ms, _js, _ts = frames.box_frame(1, "None", False, roof, v, stub=True)
    F = frames.member_frames(ms, v)
    ys = sorted(F[m.name].start.y for m in ms if m.role == "queenpost")
    assert abs(ys[0] - span / 3) < 1e-4 and abs(ys[-1] - 2 * span / 3) < 1e-4


def _clean(bays, braces, v, roof):
    F, cuts, res = lay_out(bays, braces, True, v, roof, stub=True)
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
    return F, res


@pytest.mark.parametrize("ft,cov,bays,braces,extra", [
    (16, "tiles", 2, "Straight", {}), (20, "tiles", 1, "Straight", {}),
    (24, "tiles", 2, "Curved", {}), (24, "tiles", 3, "None", {}),
    (30, "tiles", 2, "Straight", {"RoofPitch": 40}),
    (33, "slates", 2, "Straight", {"BayLength": 4200}),
    (40, "tiles", 1, "Straight", {"RoofPitch": 50}), (46, "tiles", 2, "Curved", {}),
])
def test_hodgson_frames_lay_out_clean(ft, cov, bays, braces, extra):
    span = ft * FT
    roof, sizes, notes = h.roof_for_span(span, cov, extra)
    v = dict(extra)
    v.update(sizes)
    v["Span"] = span
    F, res = _clean(bays, braces, v, roof)
    assert notes and "rule 8" in notes[0]


def test_stub_tenons():
    span = 25 * FT
    roof, sizes, _n = h.roof_for_span(span)
    v = dict(sizes, Span=span)
    ms, js, _ts = frames.box_frame(1, "Straight", True, roof, v, stub=True)
    truss = [j for j in js if j.name.endswith(("Foot", "Head")) and
             j.name.startswith(("Principal", "KingPost"))] + \
            [j for j in js if j.name.startswith(("Strut", "WindBrace"))]
    assert truss and all(j.params["Pegs"] == 0 for j in truss)
    foot = [j for j in js if j.name == "Principal0AFoot"][0]
    assert frames.evaluate(foot.params["TenonLength"], dict(frames.DEFAULTS, **v)) == \
        pytest.approx(v["TieHeight"] / 3)
    # without stub the same frame keeps its pegs
    ms, js, _ts = frames.box_frame(1, "Straight", True, roof, v)
    assert [j for j in js if j.name == "Principal0AFoot"][0].params["Pegs"] == 1


@pytest.mark.parametrize("tie", [150.0, 101.6])
@pytest.mark.parametrize("bays", [2, 3])
def test_curved_brace_scarf_clear(tie, bays):
    """A plate scarf past a curved wall brace is placed by the real curved
    brace's mortise (it reaches further than a straight one's)."""
    F, cuts, res = lay_out(bays, "Curved", True, {"TieWidth": tie}, "None")
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
    v = dict(frames.DEFAULTS, TieWidth=tie)
    assert frames.scarf_offset(v, "plate", True, True)[0] > \
        frames.scarf_offset(v, "plate", True, False)[0]
    assert frames.scarf_offset(frames.DEFAULTS, "plate", True, True) == \
        frames.scarf_offset(frames.DEFAULTS, "plate", True, False)
