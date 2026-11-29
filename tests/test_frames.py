"""Box frame generator (pure): every joint lays out and no member has a
joint conflict, for several bay counts, brace kinds and parameter sets."""
import pytest

from freecad.mortise import core, frames, joints, traditions

TRADA = traditions.TRADA.name
TYING = (("PostPlate", "post", "plate", {"JointType": "MortiseTenon", "Through": False,
                                          "NotchAround": True,
                                          "TenonAlign": "Mortise member axis"}),
         ("PostTie", "post", "tie", {"JointType": "MortiseTenon", "Through": False,
                                      "TenonFace": "Jowl",
                                      "TenonAlign": "Mortise member axis", "Pegs": 1}),
         ("TiePlate", "tie", "plate", {"JointType": "Cog"}))


def lay_out(bays, braces, sills, values=None, roof="None"):
    """All joints of a generated frame laid out purely (curved members by
    their end frames, as features.joint_frames does). Returns (frames,
    {member: [(joint, MemberCut)]}, results)."""
    ms, js, ts = frames.box_frame(bays, braces, sills, roof, values)
    F = frames.member_frames(ms, values)
    cuts = {n: [] for n in F}
    results = {}

    def one(name, a, b, params):
        pr = {k: frames.evaluate(v, values) if isinstance(v, str) and frames.SHEET in v
              else v for k, v in params.items()}
        jt = pr.pop("JointType")
        fa, fb = F[a], F[b]
        c = core.connect(fa, fb)
        if fa.curve is not None and fa.curve.kind == core.ARCHED_AXIS:
            fa = core.end_frame(fa, c.a_end)
        if fb.curve is not None and fb.curve.kind == core.ARCHED_AXIS:
            fb = core.end_frame(fb, c.b_end)
        r = joints.layout(jt, fa, fb, Tradition=TRADA, **pr)
        cuts[a].append((name, r.cuts[0]))
        cuts[b].append((name, r.cuts[1]))
        results[name] = r

    for j in js:
        one(j.name, j.a, j.b, j.params)
    for t in ts:
        role = {"post": t.post, "plate": t.plate, "tie": t.tie}
        for suffix, a, b, params in TYING:
            one(t.name + suffix, role[a], role[b], params)
    return F, cuts, results


@pytest.mark.parametrize("bays,braces,sills", [(1, "Straight", True), (2, "Straight", True),
                                               (3, "Straight", False), (1, "Curved", True),
                                               (2, "Curved", True), (1, "None", True)])
def test_frame_lays_out_clean(bays, braces, sills):
    F, cuts, res = lay_out(bays, braces, sills)
    posts = [n for n in F if n.startswith("Post")]
    assert len(posts) == 2 * (bays + 1)
    nbr = {"Straight": 1, "Curved": 1, "None": 0}[braces]
    braces_n = sum(1 for n in F if "Brace" in n)
    assert braces_n == nbr * (2 * 2 * bays + 2 * (bays + 1))
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [], (n, plan.errors)
        assert plan.warnings == [], (n, plan.warnings)
    # every post head carries the jowl tenon into its tie, the tie cogged
    tying = [k for k in res if k.endswith("TiePlate")]
    assert len(tying) == 2 * (bays + 1)
    assert all(res[k].type_name == "Cog" for k in tying)


@pytest.mark.parametrize("values", [
    {"BayLength": 3000, "Span": 4000, "PostHeight": 2800, "PostSize": 225},
    {"BayLength": 4200, "Span": 5400, "PostHeight": 2200, "BraceDepth": 125,
     "WallBraceReach": 600, "TieBraceDrop": 1100},
])
def test_frame_other_parameters(values):
    F, cuts, _ = lay_out(2, "Straight", True, values)
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
    assert abs(F["PostA1"].start.x - values["BayLength"]) < 1e-9
    assert abs(F["PostB0"].start.y - values["Span"]) < 1e-9


def test_frame_geometry():
    F, _cuts, _res = lay_out(1, "Straight", True)
    d = frames.DEFAULTS
    head = d["PostHeight"] + d["PlateHeight"] - d["TieDrop"]
    post = F["PostA0"]
    assert abs(post.length - head) < 1e-9 and post.jowl is not None
    # the jowl faces into the building (+Y for row A, -Y for row B)
    assert post.z.y > 0.999 and F["PostB0"].z.y < -0.999
    tie = F["Tie0"]
    assert abs(tie.start.z - tie.height / 2 - head) < 1e-9
    plate = F["PlateA"]
    assert abs(plate.start.z - plate.height / 2 - d["PostHeight"]) < 1e-9
    # opposing wall braces in each bay (TRADA p39)
    assert {"WallBraceA0R", "WallBraceA1L", "WallBraceB0R", "WallBraceB1L"} <= set(F)


def test_frame_curved_braces_bow_into_the_corner():
    F, _c, _r = lay_out(1, "Curved", True)
    for n in ("WallBraceA0R", "WallBraceA1L", "TieBraceA0", "TieBraceB1"):
        f = F[n]
        a = core.arc_of(f)
        mid_chord = (f.start + f.end) * 0.5
        # corner: the head's height, the foot's position along the beam
        corner = core.Vec(f.end.x, f.end.y, f.start.z)
        assert (a.point(a.phi) - mid_chord).dot(corner - mid_chord) > 0, n


def test_evaluate_and_errors():
    assert frames.evaluate("(2.0) * (FrameParams.BayLength) + (FrameParams.Span)") == \
        2 * 3600 + 4800
    with pytest.raises(ValueError):
        frames.evaluate("FrameParams.BayLength + os")
    with pytest.raises(ValueError):
        frames.box_frame(0)
    with pytest.raises(ValueError):
        frames.box_frame(1, "Bent")


ROOF = "Coupled rafters"


@pytest.mark.parametrize("bays,braces,values", [
    (1, "Straight", None), (2, "Curved", None), (3, "Straight", None),
    (2, "Straight", {"RoofPitch": 50, "Span": 5400, "RafterSpacing": 500}),
    (2, "Straight", {"RoofPitch": 35, "CollarLevel": 0.5, "BayLength": 4200}),
])
def test_roof_and_scarfs_lay_out_clean(bays, braces, values):
    F, cuts, res = lay_out(bays, braces, True, values, ROOF)
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
    kinds = {k: r.kind for k, r in res.items()}
    assert all(kinds[k] == core.CORNER for k in res if k.startswith("Apex"))
    assert all(kinds[k] == core.END_SIDE for k in res if k.startswith("Collar"))
    assert all(r.type_name == "Birdsmouth" for k, r in res.items() if k.endswith("Seat"))
    assert all(r.type_name == "BridleScarf" for k, r in res.items() if k.startswith("Scarf"))


def test_scarf_placement_and_piece_lengths():
    """Plates and sills over 6 m are cut into pieces (TRADA p17: 6-7 m
    stock), each scarf just past a post: clear of the tying joint
    (the tie and its cog housing, p115) and short of the wall brace's head
    (low bending near a brace support, p50); every piece's stock length,
    scarf included, is within MaxPieceLength."""
    from freecad.mortise import cutlist
    d = frames.DEFAULTS
    for bays in (2, 3, 5):
        F, cuts, res = lay_out(bays, "Straight", True, None, ROOF)
        for base in ("PlateA", "PlateB", "SillA", "SillB"):
            pieces = sorted((n for n in F if n.startswith(base) and n != base),
                            key=lambda n: F[n].start.x)
            assert len(pieces) >= 2, (bays, base)
            for n in pieces:
                plan = core.plan_cuts(F[n], cuts[n])
                L = cutlist.stock_extents(F[n], plan)[0]
                assert L <= d["MaxPieceLength"] + 1e-6, (n, L)
            off, _e = frames.scarf_offset(d, "sill" if base.startswith("Sill") else "plate",
                                          True)
            for a, b in zip(pieces, pieces[1:]):
                x = F[a].end.x
                post = round(x / d["BayLength"]) * d["BayLength"]
                lo, hi = x - d["ScarfLength"] / 2, x + d["ScarfLength"] / 2
                assert abs(x - post - off) < 1e-9
                lean = (d["SillHeight"] if base.startswith("Sill") else d["PlateHeight"]) / 4
                assert lo - lean >= post + d["PostSize"] / 2 + d["ScarfGap"] - 1e-9
                if base.startswith("Plate"):
                    # clear of the tie and its cog, short of the brace head
                    assert lo - lean >= post + d["TieWidth"] / 2 + d["ScarfGap"] - 1e-9
                    head = post + d["PostSize"] / 2 + d["WallBraceReach"]
                    assert hi + lean < head
        tot = bays * d["BayLength"] + 2 * d["PlateOverhang"]
        n_pieces = sum(1 for n in F if n.startswith("PlateA"))
        assert n_pieces >= tot / d["MaxPieceLength"]


def test_roof_geometry():
    import math
    d = frames.DEFAULTS
    F, cuts, res = lay_out(1, "Straight", True, None, ROOF)
    rafters = sorted(n for n in F if n.startswith("Rafter"))
    n = math.ceil(d["BayLength"] / d["RafterSpacing"])
    assert len(rafters) == 2 * (n - 1)
    zt = d["PostHeight"] + d["PlateHeight"]
    th = math.radians(d["RoofPitch"])
    for nm in rafters:
        f = F[nm]
        assert abs(math.degrees(math.asin(abs(f.x.z))) - d["RoofPitch"]) < 1e-9
        # underside meets the plate's outer face BirdsmouthDepth below its top
        outer = -d["PlateWidth"] / 2 if nm.endswith("A") else d["Span"] + d["PlateWidth"] / 2
        up = f.z if f.z.z > 0 else -f.z
        t = (outer - f.start.y) / f.x.y
        under = f.start + f.x * t - up * (f.height / 2 / 1.0)
        # under is on the underside plane, not necessarily at y = outer: walk
        # along the slope back to the face
        s = (outer - under.y) / f.x.y
        q = under + f.x * s
        assert abs(q.y - outer) < 1e-9 and abs(q.z - (zt - d["BirdsmouthDepth"])) < 1e-6
        # apex at mid span
        assert abs(f.end.y - d["Span"] / 2) < 1e-9
    seat = [r for k, r in res.items() if k.endswith("Seat")][0]
    # notch square to the rafter: plumb height x cos(pitch)
    assert abs(seat.results["BirdsmouthCut"] - d["BirdsmouthDepth"] * math.cos(th)) < 1e-6
    col = F["Collar0_1"]
    apex_under = zt - d["BirdsmouthDepth"] + (d["Span"] / 2 + d["PlateWidth"] / 2) * math.tan(th)
    assert col.start.z > zt and col.start.z < apex_under
    assert abs(col.x.z) < 1e-12 and abs(col.start.x - F["Rafter0_1A"].start.x) < 1e-12


def test_birdsmouth_errors():
    import math
    plate = core.member_frame((0, 0, 2500), (4000, 0, 2500), 200, 200)
    th = math.radians(45)

    def rafter(plumb, depth=150):
        u = core.Vec(0, math.cos(th), math.sin(th))
        nrm = core.Vec(0, -math.sin(th), math.cos(th))
        q = core.Vec(1000, -100, 2600 - plumb) + nrm * (depth / 2)
        return core.member_frame(q - u * 600, q + u * 3000, 100, depth)

    r = joints.layout("Birdsmouth", rafter(50), plate)
    assert r.warnings == [] and abs(r.expected["notch"] - 50 * 50 / 2 * 100) < 1e-6
    assert joints.layout("Birdsmouth", rafter(80), plate).warnings      # over a third
    with pytest.raises(ValueError):
        joints.layout("Birdsmouth", rafter(-20), plate)                  # does not reach
    with pytest.raises(ValueError):
        joints.layout("Birdsmouth", rafter(260), plate)                  # through the plate


def test_scarf_moves_past_a_brace_that_leaves_no_room():
    """WallBraceReach 600: the bridle scarf no longer fits between the tie
    and the brace's head tenon, so it goes just past the tenon (still near
    the brace support, TRADA p50)."""
    v = dict(frames.DEFAULTS, BayLength=4200, WallBraceReach=600)
    off, expr = frames.scarf_offset(v, "plate", True)
    assert off > v["PostSize"] / 2 + v["WallBraceReach"]
    assert abs(frames.evaluate(expr, v) - off) < 1e-9
    F, cuts, _ = lay_out(2, "Straight", True, {"BayLength": 4200, "WallBraceReach": 600}, ROOF)
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
