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


def lay_out(bays, braces, sills, values=None, roof="None", stub=False):
    """All joints of a generated frame laid out purely (curved members by
    their end frames, as features.joint_frames does). Returns (frames,
    {member: [(joint, MemberCut)]}, results)."""
    ms, js, ts = frames.box_frame(bays, braces, sills, roof, values, stub=stub)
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


TRUSS = "Principal trusses"


@pytest.mark.parametrize("bays,braces,sills,values", [
    (1, "Straight", True, None), (2, "Straight", True, None), (3, "Straight", True, None),
    (2, "Curved", True, None), (2, "None", False, None),
    (1, "Straight", True, {"RoofPitch": 50}), (1, "Straight", True, {"RoofPitch": 40}),
    (2, "Straight", True, {"Span": 5600, "PurlinLevel": 0.4, "CollarLevel": 0.7}),
    (2, "Straight", True, {"BayLength": 4200, "PurlinTrench": 60}),
])
def test_principal_roof_lays_out_clean(bays, braces, sills, values):
    F, cuts, res = lay_out(bays, braces, sills, values, TRUSS)
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
    assert sum(1 for n in F if n.startswith("Principal")) == 2 * (bays + 1)
    assert sum(1 for n in F if n.startswith("WindBrace")) == 2 * 2 * bays
    kinds = {k: r.kind for k, r in res.items()}
    assert all(kinds[k] == core.CORNER for k in res if k.startswith("TrussApex"))
    assert all(res[k].type_name == "Trench" for k in res if k.startswith("Trench"))
    assert all(res[k].type_name == "CompoundBrace" for k in res if k.startswith("WindBrace"))
    assert all(res[k].type_name == "Birdsmouth" for k in res if k.endswith("Ridge"))


def test_principal_roof_geometry():
    """The purlin sits on the principal's back by the trench depth, its top
    face carrying the common rafters; the ridge is seated RidgeSeat into the
    principals' halved apex with its top at the common rafters' apex underside; wind braces lie
    between the principal's back plane and the purlin's underside, their
    thickness square to the slope; the principal's foot is on the tie top."""
    import math
    v = dict(frames.DEFAULTS)
    F, cuts, res = lay_out(2, "Straight", True, None, TRUSS)
    th = math.radians(v["RoofPitch"])
    n_a = core.Vec(0, -math.sin(th), math.cos(th))
    pr, pu, raf = F["Principal1A"], F["PurlinA1"] if "PurlinA1" in F else F["PurlinA"], \
        F["Rafter0_1A"]
    assert abs(pu.z.dot(n_a) - 1) < 1e-9 and abs(pr.z.dot(n_a) - 1) < 1e-9
    back = pr.start.dot(n_a) + v["PrincipalDepth"] / 2
    pu_bottom = pu.start.dot(n_a) - v["PurlinDepth"] / 2
    pu_top = pu.start.dot(n_a) + v["PurlinDepth"] / 2
    raf_under = raf.start.dot(n_a) - v["RafterDepth"] / 2
    assert abs(back - pu_bottom - v["PurlinTrench"]) < 1e-6
    assert abs(pu_top - raf_under) < 1e-6
    for k in ("TrenchA1", "TrenchB0"):
        assert abs(res[k].results["HousingDepth"] - v["PurlinTrench"]) < 1e-6
    # ridge
    ri = F["Ridge"] if "Ridge" in F else F["Ridge1"]
    apex_top = F["Principal0A"].end.z + (v["PrincipalDepth"] / 2) / math.cos(th)
    assert abs(ri.start.z - ri.height / 2 - (apex_top - v["RidgeSeat"])) < 1e-6
    for k in ("RidgeSeat0A", "RidgeSeat1B"):
        assert res[k].type_name == "Trench" and "seated" in res[k].summary
        assert 0 < res[k].results["HousingDepth"] < v["PrincipalDepth"] / 2
    zt = v["PostHeight"] + v["PlateHeight"]
    common_apex = zt - v["BirdsmouthDepth"] + (v["Span"] / 2 + v["PlateWidth"] / 2) * math.tan(th)
    assert abs(ri.start.z + ri.height / 2 - common_apex) < 1e-6
    r = res["Rafter0_1ARidge"].results["BirdsmouthCut"]
    assert abs(r - v["RidgeWidth"] / 2 * math.tan(th) * math.cos(th)) < 1e-6
    # wind braces
    for nm in ("WindBraceA0R", "WindBraceA1L", "WindBraceB1R", "WindBraceB2L"):
        b = F[nm]
        n = n_a if nm[9] == "A" else core.Vec(0, math.sin(th), math.cos(th))
        assert abs(abs(b.y.dot(n)) - 1) < 1e-9 and abs(b.x.dot(n)) < 1e-9, nm
        p_ = F["Principal%s%s" % (nm[10], nm[9])]
        top = p_.start.dot(n) + v["PrincipalDepth"] / 2
        assert abs(b.start.dot(n) + v["PurlinTrench"] / 2 - top) < 1e-6, nm
    # foot on the tie top
    tie_top = zt - v["TieDrop"] + v["TieHeight"]
    assert abs(pr.start.z - tie_top) < 1e-6


def test_trench_depth_and_errors():
    """A purlin let into a principal's back: depth measured from the back,
    over half warned, not reaching refused, right through refused."""
    import math
    pr = core.member_frame((0, 0, 0), (0, 1000, 1000), 150, 200)

    def purlin(into, depth=175):
        mid = core.Vec(0, 500, 500) + pr.z * (100 + depth / 2 - into)
        return core.member_frame((mid.x - 800, mid.y, mid.z), (mid.x + 800, mid.y, mid.z),
                                 150, depth, 45)
    r = joints.layout("Trench", pr, purlin(50))
    assert abs(r.results["HousingDepth"] - 50) < 1e-9 and not r.warnings
    assert abs(r.expected["housing"] - 150 * 150 * 50) < 1e-6      # square crossing
    assert joints.layout("Trench", pr, purlin(120)).warnings          # over half
    with pytest.raises(ValueError):
        joints.layout("Trench", pr, purlin(-10))                       # does not reach
    with pytest.raises(ValueError):
        joints.layout("Trench", pr, purlin(230, 260))                  # right through
    # from the other face: housed from the principal's underside
    assert abs(joints.layout("Trench", pr, purlin(260)).results["HousingDepth"] - 115) < 1e-9
    assert math.isfinite(r.results["HousingDepth"])


KING, QUEEN = "King post trusses", "Queen post trusses"


@pytest.mark.parametrize("roof", [KING, QUEEN])
@pytest.mark.parametrize("bays,braces,values", [
    (1, "Straight", None), (2, "Curved", None), (3, "Straight", None), (2, "None", None),
    (1, "Straight", {"RoofPitch": 50}), (1, "Straight", {"RoofPitch": 40}),
    (2, "Curved", {"Span": 5600, "PurlinLevel": 0.45}),
    (2, "Straight", {"BayLength": 4200, "KingPostWidth": 225, "StrutFoot": 300}),
    (1, "Straight", {"RidgeSeat": 0}),
])
def test_king_queen_trusses_lay_out_clean(roof, bays, braces, values):
    F, cuts, res = lay_out(bays, braces, True, values, roof)
    for n, items in cuts.items():
        plan = core.plan_cuts(F[n], items)
        assert plan.errors == [] and plan.warnings == [], (n, plan.errors, plan.warnings)
    n_posts = sum(1 for n in F if n.startswith("KingPost" if roof == KING else "QueenPost"))
    assert n_posts == (1 if roof == KING else 2) * (bays + 1)
    assert sum(1 for n in F if n.startswith("Strut")) == 2 * (bays + 1)
    assert not any(n.startswith("TrussCollar") for n in F)
    assert sum(1 for n in F if n.startswith("StrainingBeam")) == \
        (bays + 1 if roof == QUEEN else 0)


def test_king_post_geometry():
    """King post (Figs 5.35, 5.37a): from the tie top to the ridge top, the
    ridge in a slot in its head as deep as the ridge, the principals ending
    at its faces, struts from its foot to the principals' undersides under
    the purlins, the foot a double-pegged tenon."""
    import math
    v = dict(frames.DEFAULTS)
    F, cuts, res = lay_out(1, "Straight", True, None, KING)
    th = math.radians(v["RoofPitch"])
    kp, ri = F["KingPost0"], F["Ridge"]
    zt = v["PostHeight"] + v["PlateHeight"]
    tie_top = zt - v["TieDrop"] + v["TieHeight"]
    assert abs(kp.start.z - tie_top) < 1e-6
    assert abs(kp.end.z - (ri.start.z + ri.height / 2)) < 1e-6
    assert abs(kp.start.y - v["Span"] / 2) < 1e-9 and abs(kp.x.z - 1) < 1e-12
    slot = res["KingPost0Ridge"]
    assert slot.summary.startswith("Slot in the end")
    assert abs(slot.results["HousingDepth"] - ri.height) < 1e-6
    # the slot region is the ridge's section across the post's width
    assert abs(slot.expected["housing"] - ri.width * ri.height * v["PrincipalWidth"]) < 1e-3
    for sn, sgn in (("A", -1), ("B", 1)):
        pr = F["Principal0" + sn]
        assert abs(pr.end.y - (v["Span"] / 2 + sgn * v["KingPostWidth"] / 2)) < 1e-6
        st = F["Strut0" + sn]
        assert abs(abs(st.end.y - v["Span"] / 2) - v["KingPostWidth"] / 2) < 1e-6
        assert abs(st.end.z - (tie_top + v["StrutFoot"])) < 1e-6
        # strut head on the principal's underside
        n = core.Vec(0, sgn * math.sin(th), math.cos(th))
        under = pr.start.dot(n) - v["PrincipalDepth"] / 2
        assert abs(st.start.dot(n) - under) < 1e-6
        assert res["Strut0%sPost" % sn].type_name == "BraceTenon"
    assert len(res["KingPost0Foot"].loose) == 2


def test_queen_post_geometry():
    """Queen post truss (Fig 5.36): queen posts under the purlins, tenoned
    into the tie and up into the principals' undersides, a level straining
    beam between them StrainingDrop below the principals, struts from their
    feet out to the principals, the principals halved at the apex with the
    ridge seated in it."""
    import math
    v = dict(frames.DEFAULTS)
    F, cuts, res = lay_out(1, "Straight", True, None, QUEEN)
    th = math.radians(v["RoofPitch"])
    zt = v["PostHeight"] + v["PlateHeight"]
    tie_top = zt - v["TieDrop"] + v["TieHeight"]
    sb = F["StrainingBeam0"]
    assert abs(sb.x.z) < 1e-12
    for sn, sgn in (("A", -1), ("B", 1)):
        qp, pr, pu = F["QueenPost0" + sn], F["Principal0" + sn], F["Purlin" + sn]
        n = core.Vec(0, sgn * math.sin(th), math.cos(th))
        assert abs(qp.start.z - tie_top) < 1e-6
        under = pr.start.dot(n) - v["PrincipalDepth"] / 2
        assert abs(qp.end.dot(n) - under) < 1e-6
        # under the purlin: the purlin's axis lies on the queen post's line
        # projected square to the slope
        foot = pr.start + pr.x * (v["PurlinLevel"] * pr.length)
        assert abs(foot.y - qp.start.y) < 1e-6
        # straining beam between the inner faces
        inner = qp.start.y - sgn * v["KingPostWidth"] / 2
        assert min(abs(sb.start.y - inner), abs(sb.end.y - inner)) < 1e-6
        assert res["StrainingBeam0" + sn].type_name == "MortiseTenon"
        assert res["QueenPost0%sHead" % sn].kind == core.END_SIDE
        st = F["Strut0" + sn]
        assert abs(st.end.z - (tie_top + v["StrutFoot"])) < 1e-6
        assert abs(st.start.dot(n) - under) < 1e-6
        del pu
    zi = F["Principal0A"].start.z + 0  # noqa: F841
    assert res["TrussApex0"].kind == core.CORNER
    assert all("seated" in res["RidgeSeat0" + s_].summary for s_ in "AB")


def test_curved_wind_braces():
    """Curved wind braces (p116) bow in the roof slope into the corner
    between principal and purlin, by WindBraceRise."""
    import math
    v = dict(frames.DEFAULTS)
    th = math.radians(v["RoofPitch"])
    for roof in (TRUSS, KING, QUEEN):
        ms, _js, _ts = frames.box_frame(2, "Curved", False, roof)
        F = frames.member_frames(ms)
        wb = [n for n in F if n.startswith("WindBrace")]
        assert len(wb) == 8
        for nm in wb:
            f = F[nm]
            assert f.curve is not None and f.curve.kind == core.ARCHED_AXIS
            a = core.arc_of(f)
            mid_c = f.start + f.x * (f.length / 2)
            mid_a = a.point(a.phi)
            dev = mid_a - mid_c
            n = core.Vec(0, (-1 if nm[9] == "A" else 1) * math.sin(th), math.cos(th))
            assert abs(dev.length - v["WindBraceRise"]) < 1e-6, nm
            assert abs(dev.dot(n)) < 1e-6, nm                   # in the slope
            corner = core.Vec(f.end.x, f.start.y, f.start.z)
            assert (mid_a - corner).length < (mid_c - corner).length, nm
