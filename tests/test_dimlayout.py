"""Dimension label placement (pure): running dimensions from a datum and
chains, no two labels overlapping, no label over a line that reaches its
row, real feature clusters from the shop drawings of a one bay frame."""
import json
import os

from freecad.mortise import dimlayout as d

GIRT = [0, 54, 73, 89, 1889, 1905, 1924, 1978]       # Fig AIII.1 tenons, pegs


def _crossings(items, datum, scale, font=5.0):
    out = []
    for it in items:
        w = d.text_width(it["value"], font)
        lo, hi = it["at"] - w / 2, it["at"] + w / 2
        for jt in items:
            if jt is not it and jt["row"] >= it["row"] and lo < jt["feature"] * scale < hi:
                out.append((it["feature"], jt["feature"]))
    return out


def test_fmt_matches_techdraw_spec():
    assert d.fmt(63.5) == "63.5" and d.fmt(1978.0) == "1978" and d.fmt(1503.63) == "1503.6"


def test_girt_running_dimensions_staircase():
    for datum in (0, 1978):
        b = d.baseline(datum, GIRT, 0.1)
        assert sorted(it["value"] for it in b) == sorted(abs(g - datum) for g in GIRT if g != datum)
        assert d.overlaps(b) == []
        assert _crossings(b, datum, 0.1) == []
        assert max(it["row"] for it in b) <= 2       # two clusters of three
        assert b[0]["crossings"] == 0


def test_short_span_label_goes_beyond_the_arrow():
    b = {it["feature"]: it for it in d.baseline(0, GIRT, 0.1)}
    assert not b[54]["inside"] and b[54]["at"] > 5.4     # 5.4 mm span, 10 mm label
    assert b[1889]["inside"] and b[1889]["at"] < 188.9


def test_chain_outward_and_keep_low():
    c = d.chain(GIRT, 0.1)
    assert [round(it["value"], 6) for it in c] == [54, 19, 16, 1800, 16, 19, 54]
    assert d.overlaps(c) == []
    k = d.chain(GIRT, 0.1, keep_low=True)
    assert all(it["at"] - d.text_width(it["value"]) / 2 >= -1e-9 for it in k)
    assert d.overlaps(k) == []


def test_frame_clusters_never_overlap():
    """Positions dumped by fc_drawings_test.py from the one bay frame (posts
    with brace, plate and tie mortises; curved braces; ties with cogs)."""
    p = os.path.join(os.path.dirname(__file__), "fixtures", "drawings_layout.json")
    data = json.load(open(p))
    total = 0
    for page, views in data.items():
        for lab, v in views.items():
            b = d.baseline(v["datum"][0], v["along"], v["scale"])
            assert d.overlaps(b) == [], (page, lab)
            total += b[0]["crossings"] if b else 0
    assert total <= 110     # 106 now, dense clusters only (regression guard)
