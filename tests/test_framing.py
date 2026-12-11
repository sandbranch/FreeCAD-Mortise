"""The frame system (freecad/mortise/framing): recipes rebuild the old
generators exactly, recipes are data, placement turns a frame rigidly, and
lines of one frame can carry different bents."""
import json
import math

import pytest

import framing_golden
from framing_layout import lay_out, problems
from freecad.mortise import core, crucks, dutch_barn, framing, frames
from freecad.mortise.framing import presets


def test_recipes_rebuild_the_old_generators():
    """Every variant of the box frame, cruck frame and Dutch barn (2316,
    refusals included) gives what the one-building generators gave before
    they became recipes (tests/fixtures/framing_golden.json, written from
    the old code)."""
    with open(framing_golden.GOLDEN) as f:
        golden = json.load(f)
    cur = framing_golden.current()
    assert set(cur) == set(golden)
    diff = [n for n in golden if cur[n] != golden[n]]
    assert not diff, diff[:5]
    assert sum(1 for v in golden.values() if v["refused"]) > 0


def test_recipe_is_data():
    r = presets.cruck_frame(3, plates="Spurs", arch="Curved")
    r.lines[0] = {"bent": "CruckTruss", "plates": "Tie ends", "arch": "None"}
    back = framing.Recipe.from_json(r.to_json())
    assert back == r and back.lines[0]["plates"] == "Tie ends"
    assert framing.build(back) is not None


@pytest.mark.parametrize("recipe", [presets.box_frame(2, "Curved", True, "King post trusses"),
                                    presets.cruck_frame(2, braces="Curved"),
                                    presets.dutch_barn(2)])
def test_placement_turns_the_frame_rigidly(recipe):
    ms, _js, _ts = framing.build(recipe)
    vals = framing.defaults(recipe)
    vals.update({k: d for k, d, _ in framing.PLACEMENT})
    vals.update(framing.FAMILIES[recipe.family].prepare(recipe, None))
    f0 = framing.member_frames(ms, vals)
    moved = dict(vals, FrameX=1500.0, FrameY=-700.0, FrameZ=250.0, FrameAngle=-37.0)
    f1 = framing.member_frames(framing.place(ms, vals), moved)
    a = math.radians(-37.0)

    def rot(v):
        return core.Vec(v.x * math.cos(a) - v.y * math.sin(a),
                        v.x * math.sin(a) + v.y * math.cos(a), v.z)
    worst = 0.0
    for n, f in f0.items():
        g = f1[n]
        pairs = ((rot(f.start) + core.Vec(1500.0, -700.0, 250.0), g.start), (rot(f.x), g.x),
                 (rot(f.y), g.y), (rot(f.z), g.z))
        worst = max([worst] + [(u - w).length for u, w in pairs])
    assert worst < 1e-9
    # at the default placement nothing moves
    f2 = framing.member_frames(framing.place(ms, vals), vals)
    assert max((f0[n].start - f2[n].start).length for n in f0) < 1e-9


def hall(bays=3):
    """A cruck hall: closed trusses (tie beams, plates on their ends) at
    the gables, open arch-braced trusses (spurs) inside."""
    r = presets.cruck_frame(bays, braces="Curved")
    for i in range(1, bays):
        r.lines[i] = {"bent": "CruckTruss", "plates": "Spurs", "arch": "Curved"}
    return r


@pytest.mark.parametrize("bays", [2, 3, 4])
def test_trusses_differ_by_line(bays):
    r = hall(bays)
    F, cuts, results, _vals = lay_out(r)
    assert problems(F, cuts, results) == []
    ties = sorted(n for n in F if n.startswith("Tie"))
    assert ties == ["Tie0", "Tie%d" % bays]
    arch = sorted(n for n in F if n.startswith("ArchBrace"))
    assert arch == sorted("ArchBrace%d%s" % (i, s) for i in range(1, bays) for s in "AB")
    spurs = sorted(n for n in F if n.startswith("Spur"))
    assert spurs == sorted("Spur%d%s" % (i, s) for i in range(1, bays) for s in "AB")
    # every truss carries both plates: tie ends at the gables, spurs inside
    for i in range(bays + 1):
        for s in "AB":
            j = [x for x in results if x == "Plate%d%s" % (i, s)]
            assert j, (i, s)


def test_a_line_is_checked_on_its_own():
    r = presets.cruck_frame(2)
    r.lines[1] = {"bent": "CruckTruss", "plates": "Tie ends", "arch": "Curved"}
    with pytest.raises(ValueError, match="arch braces belong to an open truss"):
        framing.build(r)
    r.lines[1] = {"bent": "CruckTruss", "plates": "Rope"}
    with pytest.raises(ValueError, match="plates must be one of"):
        framing.build(r)


def test_box_frame_with_and_without_wall_braces():
    r = presets.box_frame(2)
    r.blocks = [b for b in r.blocks if b["block"] != "BoxWallBraces"]
    F, cuts, results, _vals = lay_out(r)
    assert problems(F, cuts, results) == []
    assert not [n for n in F if n.startswith("WallBrace")]
    assert [n for n in F if n.startswith("TieBrace")]


def test_parameter_table_is_the_union():
    r = presets.cruck_frame(1)
    t = framing.table(r)
    assert [k for k, _d, _m in t] == [k for k, _d, _m in crucks.PARAMS]
    r.blocks.append({"block": "DutchStudWalls"})
    names = [k for k, _d, _m in framing.table(r)]
    assert names[:len(crucks.PARAMS)] == [k for k, _d, _m in crucks.PARAMS]
    assert "StudSpacing" in names and names.count("BayLength") == 1
    assert [k for k, _d, _m in framing.sheet_table(r)][-4:] == ["FrameX", "FrameY",
                                                                  "FrameZ", "FrameAngle"]


def test_old_entry_points_are_recipes():
    assert frames.box_frame(1)[0] and crucks.cruck_frame(1)[0] and dutch_barn.dutch_barn(1)[0]
    for name in ("BoxBent", "CruckTruss", "DutchBent"):
        assert framing.BLOCKS[name].PER_LINE and framing.BLOCKS[name].KIND == "bent"


# ------------------------------------------------------------ parts of other families
from freecad.mortise.framing import library  # noqa: E402


def gables(bays, inner=False, braces="Curved", **kw):
    """A cruck frame with box frame bents carrying principal rafters: on
    the end lines (timber-framed gables, Alcock p97 code T) or, with
    ``inner``, between cruck gables (Alcock p73)."""
    r = presets.cruck_frame(bays, braces=braces, **kw)
    for i in (range(1, bays) if inner else (0, bays)):
        r.lines[i] = {"bent": "BoxBent", "truss": "Principal rafters"}
    return r


@pytest.mark.parametrize("bays,inner,braces", [(1, False, "Curved"), (2, False, "Straight"),
                                               (3, False, "None"), (2, True, "Curved"),
                                               (3, True, "Straight")])
def test_box_bents_in_a_cruck_frame(bays, inner, braces):
    r = gables(bays, inner, braces)
    F, cuts, results, _vals = lay_out(r)
    assert problems(F, cuts, results) == []
    box_lines = list(range(1, bays)) if inner else [0, bays]
    for i in box_lines:
        assert {"PostA%d" % i, "PostB%d" % i, "Tie%d" % i, "Principal%dA" % i,
                "Principal%dB" % i} <= set(F)
        assert "Blade%dA" % i not in F
    # the purlins lie in trenches of the same depth in principals and blades,
    # so the principals' backs are in the cruck roof plane
    depths = {n: r_.results["HousingDepth"] for n, r_ in results.items()
              if n.startswith("Trench")}
    assert len(depths) == 2 * (bays + 1)
    assert max(depths.values()) - min(depths.values()) < 1e-9
    seats = [r_.results["HousingDepth"] for n, r_ in results.items()
             if n.startswith("RidgeSeat")]
    assert max(seats) - min(seats) < 1e-9
    # the posts stand under the cruck frame's plates
    for i in box_lines:
        for s in "AB":
            post, plate = F["Post%s%d" % (s, i)], [f for n, f in F.items()
                                                    if n.startswith("Plate" + s)][0]
            assert abs(post.start.y - plate.start.y) < 1e-9
    if braces != "None":   # wind braces from the principals as from the blades
        for i in box_lines:
            assert any(n.startswith("WindBrace%d" % i) for n in F)


def test_wall_braces_from_the_gable_posts():
    r = gables(2)
    r.blocks.append({"block": "BoxWallBraces"})
    F, cuts, results, _vals = lay_out(r)
    assert problems(F, cuts, results) == []
    assert sorted(n for n in F if n.startswith("WallBrace")) == [
        "WallBraceA0R", "WallBraceA2L", "WallBraceB0R", "WallBraceB2L"]


def test_parts_that_do_not_fit_are_refused():
    r = presets.cruck_frame(1, apex="Saddle")
    r.lines[0] = {"bent": "BoxBent", "truss": "Principal rafters"}
    with pytest.raises(ValueError, match="built for a crossed apex"):
        framing.build(r)
    r = presets.box_frame(1)
    r.lines[0] = {"bent": "CruckTruss"}
    with pytest.raises(ValueError, match="cannot go into"):
        framing.build(r)
    r = presets.box_frame(1)          # a box frame has no roof plane datum
    r.lines[0] = {"bent": "BoxBent", "truss": "Principal rafters"}
    with pytest.raises(ValueError, match="needs the frame's roof"):
        framing.build(r)


def test_parts_library():
    names = lambda r, k=None: [b.NAME for b in framing.parts(r, k)]  # noqa: E731
    cr = presets.cruck_frame(2)
    assert names(cr, "bent") == ["BoxBent", "CruckTruss"]
    assert "BoxWallBraces" in names(cr) and "BoxRuns" not in names(cr)
    assert "CruckTruss" not in names(presets.box_frame(1))
    assert "BoxBent" not in names(presets.dutch_barn(1))   # no plate datum (yet)


@pytest.mark.parametrize("key", [e.key for e in library.EXAMPLES])
def test_every_example_builds_clean(key):
    e = library.BY_KEY[key]
    r = e.recipe()
    assert r.label == e.title and e.source
    F, cuts, results, _vals = lay_out(r, e.values or None)
    assert problems(F, cuts, results) == []
    back = framing.Recipe.from_json(r.to_json())
    assert back == r


def test_a_part_follows_the_frames_tradition():
    """A box frame bent (no tradition of its own) in a cruck frame takes the
    cruck frame's, so it is sized as the frame was checked; in a box frame
    it keeps the document default."""
    from freecad.mortise import crucks
    _ms, js, ts = framing.build(gables(1))
    assert {j.params.get("Tradition") for j in js} == {crucks.TRADITION}
    assert ts and {t.tradition for t in ts} == {crucks.TRADITION}   # tying joints too
    _ms, js, ts = framing.build(presets.box_frame(1))
    assert {j.params.get("Tradition") for j in js} == {None}
    assert {t.tradition for t in ts} == {None}
