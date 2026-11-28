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


def lay_out(bays, braces, sills, values=None):
    """All joints of a generated frame laid out purely (curved members by
    their end frames, as features.joint_frames does). Returns (frames,
    {member: [(joint, MemberCut)]}, results)."""
    ms, js, ts = frames.box_frame(bays, braces, sills)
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
