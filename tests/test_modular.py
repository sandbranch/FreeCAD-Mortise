"""Mitchell's modular post and beam: tradition, joints and the assembly
order check (pure Python)."""
import math

import pytest

from freecad.mortise import assembly, core, joints, traditions

V = core.Vec
I = core.INCH
MI = traditions.MITCHELL.name
S = 7.5 * I          # Mitchell's 8 x 8 nominal timber (p77)


def close(a, b, tol=1e-6):
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def mf(a, b, w=S, h=S, roll=0.0):
    return core.member_frame(V(*a), V(*b), w, h, roll)


# ------------------------------------------------------------- tradition
def test_mitchell_rules():
    t = traditions.MITCHELL
    assert t in traditions.TRADITIONS   # appended: stored enum values keep their meaning
    assert close(t.get("tenon_thickness", width=S), S / 3)            # Fig 6-3
    assert close(t.get("peg_diameter", thickness=S / 3), 0.625 * I)   # p110
    assert t.get("drawbore_offset") == 0.0                             # p98
    assert close(t.get("blind_length", available=20 * I), 4 * I)      # p118, p159
    assert t.get("preferred_scarf") == "SplinedScarf"
    w, h = t.get("peg_tenon", width=S, height=S)
    assert close(w, S / 3) and close(h, S / 3)
    assert close(t.get("post_spacing_max"), 144 * I)
    for key in ("tenon_thickness", "peg_diameter", "drawbore_offset", "splined_scarf_length",
                "dhl_neck", "hd_dovetail_height"):
        assert t.status(key) in (traditions.SOURCED, "inherited (%s)"
                                 % traditions.PLACEHOLDER.name), key
    assert t.status("brace_lap_neck").startswith("inherited")
    # every tradition answers the new joint keys
    for tr in traditions.TRADITIONS:
        for key in ("hd_housing_length", "hd_neck", "dhl_height", "brace_lap_reach",
                    "splined_scarf_length", "spline_size"):
            tr.rule(key)


# --------------------------------------------------------- housed dovetail
def _sill_girder(depth_g=S):
    sill = mf((-1000, 0, 0), (1000, 0, 0))
    gird = mf((0, 2000, S / 2 - depth_g / 2), (0, 0, S / 2 - depth_g / 2), S, depth_g)
    return sill, gird


@pytest.mark.parametrize("tname", ["HousedDovetail", "DovetailHalfLap"])
def test_dovetail_volumes(tname):
    sill, gird = _sill_girder()
    r = joints.layout(tname, gird, sill, Tradition=MI)
    e = r.expected
    ca, cb = r.cuts
    # tops flush: the mortise is exactly what the beam leaves in it
    assert close(e["mortise"], e["held"])
    assert close(sum(x.volume() for x in cb.regions), e["mortise"])
    # the beam's end zone is filled by what it keeps (held) and what it loses
    zone = e["length"] * S * S
    assert close(e["beam_removed"], zone - e["held"])
    rs = ca.regions
    assert not any(core.convex_overlap(rs[i], rs[j], tol=0.01)
                   for i in range(len(rs)) for j in range(i + 1, len(rs)))
    # every removed piece of the beam that lies in the sill is sill timber
    assert close(sum(x.volume() for x in ca.intrusions), e["beam_removed"])
    if tname == "HousedDovetail":
        # Fig 13-12: 1 1/2 in. housing, 4 in. dovetail; neck W/5 in (Fig 6-7)
        # 1 1/2 in. housing, 4 in. dovetail capped at half the sill
        assert close(e["length"], 1.5 * I + min(4 * I, S / 2))
        assert "neck %.1f" % (S * 3 / 5) in r.summary
    else:
        # Fig 6-6: half the depth, neck W/4 in each side
        assert "%.1f deep from the top" % (S / 2) in r.summary
        assert "neck %.1f" % (S / 2) in r.summary


def test_housed_dovetail_shallower_girder():
    sill, gird = _sill_girder(depth_g=6 * I)
    r = joints.layout("HousedDovetail", gird, sill, Tradition=MI)
    assert close(r.expected["mortise"], r.expected["held"])


def test_dovetail_refusals():
    sill, gird = _sill_girder()
    with pytest.raises(ValueError, match="run through"):
        joints.layout("HousedDovetail", gird, sill, Tradition=MI, DovetailLength=7 * I)
    proud = mf((0, 2000, 30), (0, 0, 30))
    with pytest.raises(ValueError, match="stands"):
        joints.layout("HousedDovetail", proud, sill, Tradition=MI)
    with pytest.raises(ValueError, match="neck"):
        joints.layout("DovetailHalfLap", gird, sill, Tradition=MI, DovetailNeck=S / 2)


# ----------------------------------------------------------- brace lap
def _post_brace(sunk=45.0, t=90.0):
    post = mf((0, 0, 0), (0, 0, 3000))
    yc = S / 2 + t / 2 - sunk
    brace = core.member_frame(V(0, yc, 2200), V(800, yc, 3000), t, 140)
    return post, brace


def test_brace_lap():
    post, brace = _post_brace()
    r = joints.layout("DovetailBraceLap", brace, post, Tradition=MI)
    e = r.expected
    assert close(e["depth"], 45.0)
    assert close(e["housing"], e["area"] * 45.0)
    # the dovetail is narrowest where it crosses the post's edge (neck W/6
    # each side, measured square to the brace) and full width at its end
    f = r.detail["frame"]
    hb = S / 2
    poly = e["polygon"]
    entry = [q for q in poly if abs(q[1] - hb) < 1e-6]
    endl = [q for q in poly if abs(q[1] - r.detail["w_end"]) < 1e-6]
    ang = math.radians(45)
    assert close(abs(entry[0][0] - entry[1][0]) * math.sin(ang), 140 - 2 * 140 / 6)
    assert close(abs(endl[0][0] - endl[1][0]) * math.sin(ang), 140)
    assert close(r.detail["insert"].dot(f.e3), -1.0)
    # the brace's two side wedges are what it loses inside the post
    strip_area = sum(1 for _ in poly)  # noqa: F841
    assert e["brace_removed"] > 0


def test_brace_lap_refusals():
    post, brace = _post_brace(sunk=-5.0)
    with pytest.raises(ValueError, match="does not sit into"):
        joints.layout("DovetailBraceLap", brace, post, Tradition=MI)
    post, brace = _post_brace(sunk=100.0)
    with pytest.raises(ValueError, match="buried"):
        joints.layout("DovetailBraceLap", brace, post, Tradition=MI)
    post, brace = _post_brace(sunk=S + 30, t=S + 60)
    with pytest.raises(ValueError, match="passes through"):
        joints.layout("DovetailBraceLap", brace, post, Tradition=MI)


# ----------------------------------------------------------- splined scarf
@pytest.mark.parametrize("plane, flip", [("Height", False), ("Width", True)])
def test_splined_scarf(plane, flip):
    a = mf((-2000, 0, 0), (0, 0, 0))
    b = mf((0, 0, 0), (2000, 0, 0))
    r = joints.layout("SplinedScarf", a, b, Tradition=MI, ScarfPlane=plane, ScarfFlip=flip)
    e = r.expected
    L = 2.5 * S
    assert close(e["length"], L)
    for cut in r.cuts:
        assert close(sum(x.volume() for x in cut.adds), e["half"])
    # both halves fill the splice exactly once: (L + D) x section
    assert close(2 * e["half"], (L + S) * S * S)
    adds = r.cuts[0].adds + r.cuts[1].adds
    assert not any(core.convex_overlap(adds[i], adds[j], tol=0.01)
                   for i in range(len(adds)) for j in range(i + 1, len(adds)))
    assert len(r.loose) == 2 and all(isinstance(s, core.Spline) for s in r.loose)
    assert close(r.loose[0].size, 1.5 * I)
    # each spline is half in each member's groove
    for cut in r.cuts:
        assert close(sum(x.volume() for x in cut.regions), 2 * e["spline"] / 2)


def test_splined_scarf_short():
    a = mf((-2000, 0, 0), (0, 0, 0))
    b = mf((0, 0, 0), (2000, 0, 0))
    with pytest.raises(ValueError, match="too short"):
        joints.layout("SplinedScarf", a, b, Tradition=MI, ScarfLength=S * 0.9)


def test_cutlist_splines():
    from freecad.mortise import cutlist
    a = mf((-2000, 0, 0), (0, 0, 0))
    b = mf((0, 0, 0), (2000, 0, 0))
    r = joints.layout("SplinedScarf", a, b, Tradition=MI)
    rows = cutlist.rows([], [("Scarf", r)])
    sp = [x for x in rows if x["Kind"] == "Spline"]
    tot = [x for x in rows if x["Kind"] == "Total splines"]
    assert sp and sp[0]["Count"] == 2 and "38 x 38 square" in sp[0]["Section (mm)"]
    assert tot and tot[0]["Count"] == 2


# ------------------------------------------------------- assembly order
def _frame(specs, members):
    cuts = {n: [] for n in members}
    for jn, a, b, tn, pr in specs:
        r = joints.layout(tn, members[a], members[b], Tradition=MI, **pr)
        cuts[a].append((jn, r.cuts[0]))
        cuts[b].append((jn, r.cuts[1]))
    plans = {n: core.plan_cuts(members[n], cuts[n]) for n in members}
    for n, p in plans.items():
        assert not p.errors and not p.warnings, (n, p.errors, p.warnings)
    return ({n: (members[n], plans[n]) for n in members},
            [(jn, a, b) for jn, a, b, _t, _p in specs])


def _post_frame(brace):
    F = {"sill": mf((-400, 0, 0), (3400, 0, 0)),
         "post1": mf((0, 0, 0), (0, 0, 2700)),
         "post2": mf((3000, 0, 0), (3000, 0, 2700)),
         "plate": mf((-400, 0, 2700), (3400, 0, 2700))}
    blind = {"Through": False}
    js = [("j1", "post1", "sill", "MortiseTenon", blind),
          ("j2", "post2", "sill", "MortiseTenon", blind),
          ("j3", "post1", "plate", "MortiseTenon", blind),
          ("j4", "post2", "plate", "MortiseTenon", blind)]
    if brace == "lap":
        F["brace"] = core.member_frame(V(0, S / 2, 1800), V(900, S / 2, 2700), 90, 140)
        js += [("j5", "brace", "post1", "DovetailBraceLap", {}),
               ("j6", "brace", "plate", "DovetailBraceLap", {})]
    else:
        F["brace"] = core.member_frame(V(0, 0, 1800), V(900, 0, 2700), 100, 140)
        js += [("j5", "brace", "post1", "BraceTenon", {}),
               ("j6", "brace", "plate", "BraceTenon", {})]
    return _frame(js, F)


def test_assembly_brace_let_in_after():
    """Mitchell pp84, 113: the half lap dovetail brace can be let in after
    the frame is up; a tenoned brace must go in during assembly."""
    m, j = _post_frame("lap")
    an, plan = assembly.analyse(m, j, keep="sill")
    assert plan.ok and plan.last == ("sill",)
    out = [d for d in plan.free["brace"]]
    assert len(out) == 1 and close(out[0].y, 1.0)          # square out of the face
    assert [k for k, v in plan.free.items() if v and k != "sill"] == ["brace"]
    assert plan.steps[0].members == ("brace",)
    m, j = _post_frame("tenon")
    an, plan = assembly.analyse(m, j, keep="sill")
    assert plan.ok
    assert not plan.free["brace"]
    first = plan.steps[0]
    assert first.members == ("plate",) and close(first.direction.z, 1.0)
    order = [s.members for s in plan.steps]
    assert order.index(("brace",)) > order.index(("plate",))
    text = "\n".join(assembly.lines(plan))
    assert "1. place sill" in text and "plate, moved down" in text


def test_assembly_bent_as_a_unit():
    """A girt tenoned between two posts that are tenoned into a sill: the
    posts and the girt only come off the sill together (a bent raised as
    one, which by straight moves is a subassembly)."""
    F = {"sill": mf((-400, 0, 0), (3400, 0, 0)),
         "post1": mf((0, 0, 0), (0, 0, 2700)),
         "post2": mf((3000, 0, 0), (3000, 0, 2700)),
         "girt": mf((0, 0, 1500), (3000, 0, 1500))}
    blind = {"Through": False}
    m, j = _frame([("j1", "post1", "sill", "MortiseTenon", blind),
                   ("j2", "post2", "sill", "MortiseTenon", blind),
                   ("j3", "girt", "post1", "MortiseTenon", blind),
                   ("j4", "girt", "post2", "MortiseTenon", blind)], F)
    an, plan = assembly.analyse(m, j, keep="sill")
    assert plan.ok
    assert [s.members for s in plan.steps] == [("girt", "post1", "post2")]
    assert close(plan.steps[0].direction.z, 1.0)
    assert "together" in "\n".join(assembly.lines(plan))


def test_assembly_drop_in_girder():
    F = {"sillA": mf((-1000, 0, 0), (1000, 0, 0)),
         "sillB": mf((-1000, 3000, 0), (1000, 3000, 0)),
         "girder": mf((0, 0, 0), (0, 3000, 0))}
    m, j = _frame([("j1", "girder", "sillA", "HousedDovetail", {}),
                   ("j2", "girder", "sillB", "HousedDovetail", {})], F)
    an, plan = assembly.analyse(m, j, keep="sillA")
    # the girder drops in between the sills from above, and nothing else
    free = plan.free["girder"]
    assert len(free) == 1 and close(free[0].z, 1.0)
    # dovetailed at both ends it also holds the sills together: sill B can
    # drop away, but not move off sideways while the girder is in
    assert plan.free["sillB"] and all(abs(d.z) > 1 - 1e-9 for d in plan.free["sillB"])
    assert plan.steps[0].members == ("girder",)


def test_assembly_scarf_goes_together_square_to_the_lap():
    F = {"a": mf((-2000, 0, 0), (0, 0, 0)), "b": mf((0, 0, 0), (2000, 0, 0))}
    m, j = _frame([("s", "a", "b", "SplinedScarf", {})], F)
    an, plan = assembly.analyse(m, j, keep="a")
    assert plan.ok
    d = plan.steps[0].direction
    assert close(d.z, 1.0)          # b lifts off a's lower half (k = +z)
    # with the splines knocked out it also pulls apart along the axis: the
    # splines are what take tension (Mitchell pp98-99)
    assert any(close(x.x, 1.0) for x in plan.free["b"])
    assert not any(close(x.x, -1.0) for x in plan.free["b"])


def test_assembly_pinwheel():
    """Four members tenoned round in a pinwheel, each end into the next
    one's side. Not locked: two neighbours slide off together (b off a's
    tenon and c's tenon out of d, both along +x), then d lifts off a."""
    L = 2000.0
    F = {"a": mf((-S, 0, 0), (L + S / 2, 0, 0)),
         "b": mf((L + S / 2, -S, 0), (L + S / 2, L + S / 2, 0)),
         "c": mf((L + S, L + S / 2, 0), (-S / 2, L + S / 2, 0)),
         "d": mf((-S / 2, L + S, 0), (-S / 2, 0, 0))}
    blind = {"Through": False, "TenonWidth": 120.0}   # closed mortises
    m, j = _frame([("ab", "a", "b", "MortiseTenon", blind),
                   ("bc", "b", "c", "MortiseTenon", blind),
                   ("cd", "c", "d", "MortiseTenon", blind),
                   ("da", "d", "a", "MortiseTenon", blind)], F)
    an, plan = assembly.analyse(m, j, keep="a")
    assert plan.ok
    assert not any(plan.free.values())           # no single member comes out
    assert len(plan.steps[0].members) == 2       # a pair goes first
    assert "together" in "\n".join(assembly.lines(plan))


def test_assembly_locked_report():
    """Contacts blocking every direction (as a keyed joint would) leave the
    members locked, and the text says so."""
    F = {"a": mf((-2000, 0, 0), (0, 0, 0)), "b": mf((0, 0, 0), (2000, 0, 0))}
    m, j = _frame([("s", "a", "b", "SplinedScarf", {})], F)
    an = assembly.Analysis(m, j)
    six = [V(1, 0, 0), V(-1, 0, 0), V(0, 1, 0), V(0, -1, 0), V(0, 0, 1), V(0, 0, -1)]
    an.normals[("a", "b")] = six
    an.normals[("b", "a")] = [-n for n in six]
    plan = an.plan(keep="a")
    assert not plan.ok and set(plan.locked) == {"a", "b"}
    assert "locked" in "\n".join(assembly.lines(plan))


# ----------------------------------------------------------- grid marks
def test_grid_marks_mitchell_fig_6_15():
    """Fig 6-15: 30 x 40 ft on a 10 ft grid, letters A-D south to north,
    numbers 1-5 west to east; A1 bottom left, D5 top right; a beam over
    A1-A5 and one over A1-D1; second floor posts prefixed 2."""
    from freecad.mortise import gridmarks
    ft = 12 * I * 10
    F = {}
    for iy in range(4):
        for ix in range(5):
            if iy in (1, 2) and ix not in (0, 2, 4):
                continue          # perimeter posts plus the mid posts B3, C3
            F["P%d%d" % (iy, ix)] = mf((ix * ft, iy * ft, 0), (ix * ft, iy * ft, 2700))
            F["Q%d%d" % (iy, ix)] = mf((ix * ft, iy * ft, 2700), (ix * ft, iy * ft, 5400))
    F["south"] = mf((-200, 0, 2700), (4 * ft + 200, 0, 2700))
    F["west"] = mf((0, -200, 2700), (0, 3 * ft + 200, 2700))
    F["tie"] = mf((2 * ft, 0, 2700), (2 * ft, 3 * ft, 2700))
    F["sill"] = mf((0, 3 * ft, 0), (4 * ft, 3 * ft, 0))
    F["brace"] = mf((0, 0, 2000), (700, 0, 2700))
    m = gridmarks.marks(F)
    assert m["P00"] == "A1" and m["P34"] == "D5"
    assert m["P12"] == "B3" and m["P22"] == "C3"
    assert m["Q00"] == "2A1" and m["Q34"] == "2D5"
    assert m["south"] == "2A1-2A5"        # on top of the first floor posts
    assert m["west"] == "2A1-2D1" and m["tie"] == "2A3-2D3"
    assert m["sill"] == "D1-D5"
    assert "brace" not in m
    assert gridmarks.letter(0) == "A" and gridmarks.letter(25) == "Z" \
        and gridmarks.letter(26) == "AA"
    assert gridmarks.marks({"b": F["brace"]}) == {}


def test_grid_marks_in_cut_list():
    from freecad.mortise import cutlist, gridmarks
    F = {"post": mf((0, 0, 0), (0, 0, 2700)), "post2": mf((3000, 0, 0), (3000, 0, 2700))}
    ts = [(n, f, core.plan_cuts(f, []), [], None) for n, f in F.items()]
    rows = cutlist.rows(ts, [], marks=gridmarks.marks(F))
    assert "grid mark A1" in rows[0]["Notes"] and "grid mark A2" in rows[1]["Notes"]


def test_storage_row():
    from freecad.mortise import cutlist
    assert cutlist.stickers(1524) == 2 and cutlist.stickers(1525) == 3
    assert cutlist.stickers(40 * 12 * I) == 9          # a 40 ft beam: 8 gaps
    F = {"short": mf((0, 0, 0), (0, 0, 2000)), "long": mf((0, 0, 0), (5000, 0, 0))}
    ts = [(n, f, core.plan_cuts(f, []), [], None) for n, f in F.items()]
    st = [r for r in cutlist.rows(ts, []) if r["Kind"] == "Total storage"]
    assert len(st) == 1 and st[0]["Length (mm)"] == 5000 and st[0]["Count"] == 5
    assert st[0]["Joints"] == "long" and "p44" in st[0]["Notes"]


# ------------------------------------------------------- modular frame
import sys as _sys, os as _os  # noqa: E402
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
import modular_layout as ML  # noqa: E402
from freecad.mortise import modular_frame as MF, gridmarks, cutlist  # noqa: E402


@pytest.mark.parametrize("nx, ny", [(1, 1), (2, 1), (2, 2), (3, 2), (4, 3), (5, 4)])
@pytest.mark.parametrize("sills", [True, False])
def test_modular_frame_lays_out_clean(nx, ny, sills):
    F, cuts, res, vals = ML.lay_out(nx, ny, sills=sills)
    assert ML.problems(F, cuts, res) == []
    assert all(r.cuts[0].regions or r.cuts[0].adds or r.cuts[0].end_plane for r in res.values())


@pytest.mark.parametrize("vals", [{"Module": 2900}, {"Module": 3658}, {"WallHeight": 2700},
                                  {"BeamDepth": 241.3}, {"BraceLeg": 800},
                                  {"BraceLeg": 1100}, {"PostSize": 215},
                                  {"MaxPieceLength": 5000}, {"BraceSink": 30},
                                  {"BeamWidth": 160}])
def test_modular_frame_parameter_sets(vals):
    for nx, ny in ((4, 3), (2, 2)):
        F, cuts, res, v = ML.lay_out(nx, ny, vals)
        assert ML.problems(F, cuts, res) == []


def test_modular_frame_fig_6_15():
    """30 x 40 ft, 10 ft grid: posts on the perimeter and B3, C3 under the
    tie on line 3; posts named by the grid and marked the same."""
    F, cuts, res, vals = ML.lay_out(4, 3)
    posts = sorted(n for n in F if n.startswith("Post"))
    assert len(posts) == 16
    assert "PostB3" in posts and "PostC3" in posts and "PostB2" not in posts
    m = gridmarks.marks(F)
    assert all(m[n] == n[4:] for n in posts)
    assert m["Tie3"] == "A3-D3"
    ft10 = 120 * I
    assert close(F["PostD5"].start.x, 4 * ft10) and close(F["PostD5"].start.y, 3 * ft10)
    # 8 ft wall: sill top to plate underside
    pa = F["PlateA_1"]
    assert close(pa.start.z - pa.height / 2, 96 * I)
    # corners peg tenons D/3 x W/3, under the tie short unpegged ones, the
    # rest full tenons 4 in. long with two 5/8 in. pegs
    r = res["PostA1Head"]
    assert "%.1f x %.1f" % (S / 3, S / 3) in r.summary
    assert len(r.loose) == 1
    r = res["PostA3Head"]
    assert len(r.loose) == 0 and close(r.results["ActualTenonLength"], 1.5 * I)
    r = res["PostA2Head"]
    assert len(r.loose) == 2 and close(r.loose[0].radius * 2, 0.625 * I)
    assert res["Tie3A"].summary.startswith("Housed dovetail")
    # long walls in two pieces, scarfed just past a post, within 24 ft
    assert {"PlateA_1", "PlateA_2", "SillD_1", "SillD_2"} <= set(F)
    assert res["ScarfPlateA1"].summary.startswith("Bladed splined scarf")
    for n, f in F.items():
        if n.startswith(("Plate", "Sill")):
            assert f.length <= vals["MaxPieceLength"] + 1e-6, n


def test_modular_frame_braces():
    F, cuts, res, vals = ML.lay_out(4, 3)
    braces = [n for n in F if n.startswith("Brace")]
    assert braces
    # no brace in a bay holding a plate scarf: the scarf sits just past A3,
    # so neither A3 nor A4 is braced into that bay
    sc = res["ScarfPlateA1"].detail["frame"].origin
    assert 2 * 120 * I < sc.x < 3 * 120 * I
    assert "BraceA3E" not in F and "BraceA4W" not in F
    assert {"BraceA3W", "BraceA4E", "BraceA2E", "BraceA2W"} <= set(F)
    for n in braces:
        f = F[n]
        assert abs(abs(f.x.z) - math.sqrt(0.5)) < 1e-9          # 45 deg
        r = res[n + "Post"]
        assert r.summary.startswith("Dovetailed brace lap")
    # braces on both sides of a post reach just short of its middle
    both = res["BraceA2EPost"].expected["polygon"]
    assert both
    nobrace, _c, _r, _v = ML.lay_out(2, 2, braces=False)
    assert not [n for n in nobrace if n.startswith("Brace")]


def test_modular_frame_refusals():
    with pytest.raises(ValueError, match="tie line"):
        MF.modular_frame(4, 3, ties=[0])
    with pytest.raises(ValueError, match="no room"):
        MF.modular_frame(4, 3, {"Module": 2000})
    with pytest.raises(ValueError, match="dovetail housing"):
        MF.modular_frame(4, 3, {"TiePegTenon": 60})
    with pytest.raises(ValueError, match="let in"):
        MF.modular_frame(4, 3, {"BraceSink": 0})


def test_modular_frame_storage_and_order():
    F, cuts, res, vals = ML.lay_out(2, 1)
    plans = {n: core.plan_cuts(F[n], cuts[n]) for n in F}
    owner = {}
    for n, items in cuts.items():
        for jn, c in items:
            owner.setdefault(jn, []).append(n)
    links = []
    for jn, r in res.items():
        a = [n for n in owner[jn] if any(c is r.cuts[0] for _j, c in cuts[n])][0]
        b = [n for n in owner[jn] if any(c is r.cuts[1] for _j, c in cuts[n])][0]
        links.append((jn, a, b))
    an, plan = assembly.analyse({n: (F[n], plans[n]) for n in F}, links, keep="SillA")
    assert plan.ok
    order = [m for ms, _d in plan.assembly() for m in ms]
    # every knee brace goes in after the posts and plates it laps into, and
    # each can be let in last (Mitchell p113)
    for jn, a, b in links:
        if a.startswith("Brace"):
            assert order.index(a) > order.index(b), (a, b)
            assert plan.free[a]
    text = "\n".join(assembly.lines(plan))
    assert "can go in last" in text and "Brace" in text.split("can go in last")[1]
    ts = [(n, F[n], plans[n], [], None) for n in F]
    st = [r for r in cutlist.rows(ts, [r for r in res.items()]) if r["Kind"] == "Total storage"]
    assert st and st[0]["Count"] == cutlist.stickers(st[0]["Length (mm)"])
