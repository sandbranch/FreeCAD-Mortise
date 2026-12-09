"""Cruck frames (pure; step 4, piece 18): the cruck blade member, the
pegged half lap, the butt joint, the generator's layouts and geometry, the
cut list's tree lines and IFC roles."""
import math

import pytest

from freecad.mortise import core, crucks, cutlist, ifc, joints
from freecad.mortise.core import Vec

from cruck_layout import lay_out, problems


def blade(elbow=(0, 300, 2400), radius=1500.0, end=(0, 2500, 5500), head=0.0):
    straight = core.member_frame((0, 0, 0), end, 200, 300)
    return core.member_frame((0, 0, 0), end, 200, 300, 0.0, None,
                             core.cruck_curve(straight, elbow, radius, head=head))


# ------------------------------------------------------------ blade
def test_cruck_blade_geometry():
    f = blade()
    b = core.bend_of(f)
    knee = Vec(0, 300, 2400)
    assert (b.knee - knee).length < 1e-9
    t0 = (knee - f.start).normalized()
    t1 = (f.end - knee).normalized()
    assert abs(math.degrees(b.angle) - math.degrees(math.acos(t0.dot(t1)))) < 1e-9
    # tangent points on both legs, R from the centre, tangents square to it
    for p, t in ((b.p0, t0), (b.p1, t1)):
        assert abs((p - b.centre).length - b.radius) < 1e-9
        assert abs((p - b.centre).dot(t)) < 1e-9
    tl = b.radius * math.tan(b.angle / 2)
    assert abs((knee - b.p0).length - tl) < 1e-9
    want = (knee - f.start).length + (f.end - knee).length - 2 * tl + b.radius * b.angle
    assert abs(b.axis_length() - want) < 1e-9
    # the legs' frames run foot to knee and knee to head
    l0, l1 = core.leg_frame(f, 0), core.leg_frame(f, 1)
    assert (l0.start - f.start).length < 1e-9 and (l0.end - knee).length < 1e-9
    assert (l1.start - knee).length < 1e-9 and (l1.end - f.end).length < 1e-9


def test_cruck_blade_refusals():
    straight = core.member_frame((0, 0, 0), (0, 2500, 5500), 200, 300)
    with pytest.raises(ValueError, match="out of the plane"):
        core.cruck_curve(straight, (50, 300, 2400))
    assert core.cruck_curve(straight, (0, 2500 * 0.4, 5500 * 0.4)) is None  # on the chord
    with pytest.raises(ValueError):
        core.bend_of(blade(radius=100.0))                   # under half the depth
    with pytest.raises(ValueError):
        core.bend_of(blade(radius=20000.0))                 # tangent past a leg


def test_side_joints_on_the_legs_and_not_on_the_bend():
    f = blade()
    tie = core.member_frame((0, -500, 3000), (0, 3000, 3000), 200, 250)
    r = joints.layout_members("HalfLap", tie, f)
    assert r.cuts[1].leg == 1
    res = core.plan_cuts(f, [("tie", r.cuts[1])])
    assert res.errors == []
    # at the elbow itself the tie meets the foot leg's knee end: refused
    # when the joint frames are taken
    low = core.member_frame((0, -500, 2400), (0, 3000, 2400), 200, 250)
    with pytest.raises(ValueError, match="at the bend"):
        joints.layout_members("HalfLap", low, f)
    # just above, on the head leg but partly on the bend: refused by the plan
    near = core.member_frame((0, -500, 2700), (0, 3000, 2700), 200, 250)
    r = joints.layout_members("HalfLap", near, f)
    res = core.plan_cuts(f, [("tie", r.cuts[1])])
    assert any("onto the bend" in e for e in res.errors), res.errors


def _profile_polygon(tb, n=4000):
    """The tapered bend's profile as a fine polygon (arcs discretised)."""
    pts = []
    for pc in tb.loop:
        if pc[0] == "line":
            pts.append(pc[1])
            continue
        a, b, c = pc[1], pc[2], pc[3]
        u, w = a - c, b - c
        ang = math.atan2(u.cross(w).dot(tb.k), u.dot(w))
        pts += [c + u.rotated(tb.k, math.degrees(ang) * i / n) for i in range(n)]
    return pts


@pytest.mark.parametrize("head", [260.0, 220.0, 150.0])
def test_tapered_blade(head):
    f = blade(head=head)
    b, tb = core.bend_of(f), core.taper_of(f)
    l0, l1 = core.leg_frame(f, 0), core.leg_frame(f, 1)
    assert l0.height == 300 and abs(l1.height - head) < 1e-12 and l1.width == 200
    # the head leg keeps the axis: same start and direction as untapered
    u1 = core.leg_frame(blade(), 1)
    assert (l1.start - u1.start).length < 1e-9 and (l1.x - u1.x).length < 1e-12
    # the arcs are tangent to both legs' faces: each arc's ends lie on the
    # face lines of the foot (depth 300) and head (depth head) legs
    n0, n1 = b.k.cross(b.t0), b.k.cross(b.t1)
    arcs = [pc for pc in tb.loop if pc[0] == "arc"]
    assert len(arcs) == 2
    for pc in arcs:
        a, e, c, r = pc[1], pc[2], pc[3], pc[4]
        assert abs((a - c).length - r) < 1e-9 and abs((e - c).length - r) < 1e-9
        if abs((a - c).dot(b.t0)) > 1e-6:       # the loop runs the inner arc backwards
            a, e = e, a
        off0 = (a - f.start).dot(n0)
        off1 = (e - b.knee).dot(n1)
        assert abs(abs(off0) - 150) < 1e-9 and abs(abs(off1) - head / 2) < 1e-9
        assert abs((a - c).dot(b.t0)) < 1e-9 and abs((e - c).dot(b.t1)) < 1e-9
    # area exact against a fine polygon, and the volume adds up
    poly = _profile_polygon(tb)
    e1 = b.t0
    e2 = b.k.cross(e1)
    P = [((p - b.knee).dot(e1), (p - b.knee).dot(e2)) for p in poly]
    A = 0.5 * abs(sum(P[i][0] * P[i - 1][1] - P[i - 1][0] * P[i][1] for i in range(len(P))))
    assert abs(A - tb.area()) / A < 1e-6
    body = core.CurvedBody(f)
    leg0, _mid, leg1 = body.parts()
    assert abs(body.volume() - (leg0.volume() + leg1.volume() + tb.area() * 200)) < 1e-6
    # leg1 is a prism of the head section; leg0 of the foot section
    assert abs(leg1.volume() / ((f.end - tb.q1).length * 200 * head) - 1) < 1e-9
    assert abs(leg0.volume() / ((tb.q0 - f.start).length * 200 * 300) - 1) < 1e-9
    # tapering removes timber
    assert body.volume() < core.CurvedBody(blade()).volume()
    # stock points cover the arcs' extremes and the whole profile
    pts = body.arc_points((f.x, f.y, f.z))
    assert max(p.dot(f.z) for p in pts) >= max(p.dot(f.z) for p in poly) - 1e-6


def test_tapered_blade_limits_and_refusals():
    straight = core.member_frame((0, 0, 0), (0, 2500, 5500), 200, 300)
    # head depth equal to (or 0 for) the blade's own: no taper, same body
    assert core.cruck_curve(straight, (0, 300, 2400), 1500, head=300).head == 0
    assert core.taper_of(blade(head=300.0)) is None
    assert abs(core.CurvedBody(blade(head=300.0)).volume()
               - core.CurvedBody(blade()).volume()) < 1e-9
    with pytest.raises(ValueError, match="head depth"):
        core.cruck_curve(straight, (0, 300, 2400), 1500, head=320)
    # the straight limits move to the ends of the narrowing bend
    f = blade(head=180.0)
    p0, _t0, p1, _t1 = core.straight_limits(f)
    b = core.bend_of(f)
    assert (p0 - f.start).length < (b.p0 - f.start).length + 1e-9
    assert (p1 - b.knee).length > (b.p1 - b.knee).length - 1e-9
    # a tie lapped on the head leg just beyond the bend: reaching into
    # the narrowing is refused like reaching onto the bend
    tb = core.taper_of(f)
    zq = tb.q1.z
    tie = core.member_frame((0, -500, zq + 80), (0, 3000, zq + 80), 200, 250)
    r = joints.layout_members("HalfLap", tie, f)
    res = core.plan_cuts(f, [("tie", r.cuts[1])])
    assert any("onto the bend" in e for e in res.errors), res.errors
    # a radius whose plain bend still fits but leaves no room for the
    # narrowing one
    blade(radius=9000.0)
    with pytest.raises(ValueError, match="tapered bend"):
        blade(radius=9000.0, head=150.0)


# ------------------------------------------------------------ pegged lap, butt
def test_pegged_half_lap():
    tie = core.member_frame((0, -500, 3000), (0, 3000, 3000), 150, 250)
    post = core.member_frame((0, 1000, 0), (0, 1000, 5000), 200, 300)
    r3 = joints.layout("HalfLap", tie, post, Pegs=3, Tradition="TRADA green oak (UK)")
    assert any("apart" in w for w in r3.warnings), r3.warnings    # 40 mm < 2 D
    r = joints.layout("HalfLap", tie, post, Pegs=2, Tradition="TRADA green oak (UK)")
    assert len(r.loose) == 2 and all(abs(c.radius - 12.5) < 1e-9 for c in r.loose)
    assert r.warnings == []
    centres = [c for c, _a, _b in r.expected["holes"]]
    # staggered: not on one line along either member
    for i in range(2):
        for k in range(i + 1, 2):
            d = centres[i] - centres[k]
            assert abs(d.dot(tie.x)) > 1 and abs(d.dot(post.x)) > 1
    # the deeper post keeps a 25 mm bridge beyond the lap: its peg hole has
    # two pieces, the tie's one; together they run the peg's whole length
    # (each member's removed part is filled by the other)
    for (_c, ah, bh), peg in zip(r.expected["holes"], r.loose):
        assert len(ah) == 1 and len(bh) == 2
        assert abs(peg.length - 300.0) < 1e-9     # through both: the post's 300 across
        assert abs(sum(h.length for h in ah + bh) - peg.length) < 1e-9
    # placeholder tradition: 1 in. (Law), capped at a quarter of the tie
    r = joints.layout("HalfLap", tie, post, Pegs=1, Tradition="Placeholder (step 2)")
    assert abs(2 * r.loose[0].radius - min(25.4, 150 / 4)) < 1e-9
    assert joints.layout("HalfLap", tie, post).loose == []


def test_butt_on_the_bisecting_plane():
    a = core.member_frame((0, 0, 0), (0, 1000, 1200), 150, 200)
    b = core.member_frame((0, 2000, 0), (0, 1000, 1200), 150, 200)
    r = joints.layout("Butt", a, b)
    o, n = r.expected["plane"]
    assert abs(n.dot(Vec(0, 1, 0))) > 1 - 1e-9          # vertical centre plane
    assert abs(o.y - 1000) < 1e-9
    # members drawn past each other are cut at their nearer ends
    a2 = core.member_frame((0, 0, 0), (0, 1100, 1320), 150, 200)
    b2 = core.member_frame((0, 2000, 0), (0, 900, 1320), 150, 200)
    r2 = joints.layout("Butt", a2, b2)
    assert r2.cuts[0].end is True and r2.cuts[1].end is True
    body = core.member_body(a2, None, r2.cuts[0].end_plane)
    assert max(v.y for v in body.vertices) <= 1000 + 1e-6
    # a true crossing is refused
    c = core.member_frame((0, -1000, 600), (0, 3000, 600), 150, 200)
    with pytest.raises(ValueError, match="past the crossing"):
        joints.layout("Butt", c, b)


# ------------------------------------------------------------ generator
CASES = [dict(cruck=c, plates=p, apex=a)
         for c, p in (("Full", "Tie ends"), ("Full", "Spurs"), ("Raised", "Tie ends"),
                      ("Raised", "Spurs"), ("Base", "Spurs"))
         for a in crucks.APEXES]


@pytest.mark.parametrize("kw", CASES, ids=lambda kw: "-".join(kw.values()))
@pytest.mark.parametrize("bays,braces", [(1, "Straight"), (2, "Curved"), (3, "None")])
def test_cruck_frames_lay_out_clean(kw, bays, braces):
    F, cuts, results, _v = lay_out(bays=bays, braces=braces, **kw)
    assert problems(F, cuts, results) == []


@pytest.mark.parametrize("values", [{"Span": 5500, "ApexHeight": 6100},
                                    {"BayLength": 3600, "BendRadius": 900},
                                    {"ElbowRise": 2200, "ElbowInset": 350},
                                    {"BladeDepth": 340, "BladeWidth": 220},
                                    {"PurlinLevel": 0.5, "CollarLevel": 0.7},
                                    {"MaxPieceLength": 5000},
                                    {"BladeHeadDepth": 300},        # no taper
                                    {"BladeHeadDepth": 230, "BladeDepth": 340}])
@pytest.mark.parametrize("apex", crucks.APEXES)
def test_cruck_frames_other_parameters(values, apex):
    F, cuts, results, _v = lay_out(bays=2, apex=apex, values=values)
    assert problems(F, cuts, results) == []


def test_cruck_geometry():
    F, cuts, results, v = lay_out(bays=1)
    a, b = F["Blade0A"], F["Blade0B"]
    # feet on the ground at the span, the elbow inside, the head legs
    # meeting at the apex height on the centre line
    assert abs(a.start.y) < 1e-9 and abs(b.start.y - v["Span"]) < 1e-9
    assert abs(a.start.z) < 1e-9
    ka = core.bend_of(a).knee
    assert abs(ka.y - v["ElbowInset"]) < 1e-9 and abs(ka.z - v["ElbowRise"]) < 1e-9
    d = (a.end - ka).normalized()
    t = (v["Span"] / 2 - ka.y) / d.y
    assert abs(ka.z + t * d.z - v["ApexHeight"]) < 1e-6
    # mirror halves
    kb = core.bend_of(b).knee
    assert abs(ka.y + kb.y - v["Span"]) < 1e-9 and abs(ka.z - kb.z) < 1e-9
    assert abs(core.bend_of(a).axis_length() - core.bend_of(b).axis_length()) < 1e-9
    # the plate sits on the tie end, let down PlateDrop
    tie, plate = F["Tie0"], F["PlateA"]
    assert abs((plate.start.z - v["PlateHeight"] / 2)
               - (tie.start.z + v["TieHeight"] / 2 - v["PlateDrop"])) < 1e-6
    # purlin let PurlinTrench into the head leg's back
    leg = core.leg_frame(a, 1)
    pur = F["PurlinA"]
    n = leg.z if leg.z.dot(Vec(0, -1, 1)) > 0 else -leg.z      # outward
    assert abs(leg.height - v["BladeHeadDepth"]) < 1e-9        # tapered head leg
    back = (Vec(0, pur.start.y, pur.start.z) - leg.start).dot(n) - leg.height / 2
    assert abs(back - (v["PurlinDepth"] / 2 - v["PurlinTrench"])) < 1e-6
    # common rafters' underside on the purlins' top
    r = F["Rafter0_1A"]
    rn = r.z if r.z.dot(Vec(0, -1, 1)) > 0 else -r.z
    pt = Vec(0, pur.start.y, pur.start.z) + n * (v["PurlinDepth"] / 2)
    under = (pt - Vec(0, r.start.y, r.start.z)).dot(rn) + v["RafterDepth"] / 2
    assert abs(under) < 1e-6
    # trees: one mark per truss on both blades (cut list checks below)
    ms, _j, _t = crucks.cruck_frame(1)
    marks = {m.name: m.curve["Tree"] for m in ms if m.curve and m.curve["Curve"] == core.CRUCK}
    assert marks == {"Blade0A": "Truss0", "Blade0B": "Truss0", "Blade1A": "Truss1",
                     "Blade1B": "Truss1"}


def test_cruck_variants_and_errors():
    ms, js, _ = crucks.cruck_frame(1, plates="Spurs")
    names = {m.name for m in ms}
    assert "Tie0" not in names and "Spur0A" in names           # open truss
    F, _c, _r, v = lay_out(cruck="Raised")
    assert abs(F["Blade0A"].start.z - v["RaisedFootLevel"]) < 1e-9
    assert abs(core.bend_of(F["Blade0A"]).knee.z - crucks.DEFAULTS["ElbowRise"]) < 1e-9
    F, _c, r, v = lay_out(cruck="Base", plates="Spurs")
    assert "Principal0A" in F and r["Blade0AHead"].type_name == "MortiseTenon"
    with pytest.raises(ValueError, match="spurs"):
        crucks.cruck_frame(1, cruck="Base")
    with pytest.raises(ValueError, match="45 deg"):
        crucks.cruck_frame(1, apex="Butted", values={"ApexHeight": 4200})
    with pytest.raises(ValueError):
        crucks.cruck_frame(1, apex="Hammer")
    # a bend radius that pushes the tie lap onto the bend is refused
    F, cuts, results, _v = lay_out(values={"BendRadius": 4000})
    assert any("bend" in m for _w, m in problems(F, cuts, results))


def test_cruck_sills():
    """Charles in Alcock p26: trusses reared onto sill-beams, the feet level
    and tenoned against spreading."""
    for cruck, plates in (("Full", "Tie ends"), ("Raised", "Spurs"), ("Base", "Spurs")):
        F, cuts, results, v = lay_out(bays=2, cruck=cruck, plates=plates)
        for sn, y in (("A", 0.0), ("B", v["Span"])):
            pieces = sorted((n for n in F if n.startswith("Sill" + sn)),
                            key=lambda n: F[n].start.x)
            assert len(pieces) == 2                     # 9000 long, scarfed once
            assert abs(F[pieces[0]].start.x + v["PlateOverhang"]) < 1e-9
            assert abs(F[pieces[-1]].end.x - 2 * v["BayLength"] - v["PlateOverhang"]) < 1e-9
            for n in pieces:
                f = F[n]
                assert f.end.x - f.start.x + v["ScarfLength"] / 2 <= v["MaxPieceLength"]
                # sill top at the feet's level, centred under the feet
                assert abs(f.start.z + v["SillHeight"] / 2 - v["FootLevel"]) < 1e-9
                assert abs(f.start.y - y) < 1e-9
            for i in range(3):
                blade = F["Blade%d%s" % (i, sn)]
                assert abs(blade.start.z - v["FootLevel"]) < 1e-9
                r = results["Blade%d%sFoot" % (i, sn)]
                assert r.type_name == "MortiseTenon"
                # the tenon's long side runs along the sill, one drawbored peg
                assert "x %.1f x" % v["BladeWidth"] in r.summary
                assert "1 peg(s)" in r.summary
                # the blade foot's footprint lies on the sill's top
                tilt = abs(blade.x.y)
                assert v["BladeDepth"] / math.sqrt(1 - tilt * tilt) < v["SillWidth"]
        assert not problems(F, cuts, results)
    # every joint records the tradition the sizes were tuned with
    _ms, js, _ = crucks.cruck_frame(2, cruck=cruck, plates=plates)
    assert {j.params["Tradition"] for j in js} == {crucks.TRADITION}
    ms, js, _ = crucks.cruck_frame(1, sills=False)
    assert not any(m.name.startswith("Sill") for m in ms)
    assert not any(j.name.endswith("Foot") and j.name.startswith("Blade") for j in js)


@pytest.mark.parametrize("cruck", ["Full", "Raised"])
@pytest.mark.parametrize("apex", crucks.APEXES)
@pytest.mark.parametrize("arch", ["Curved", "Straight"])
def test_arch_braces_lay_out_clean(cruck, apex, arch):
    F, cuts, results, v = lay_out(2, cruck, apex, "Spurs", "Curved", arch=arch)
    assert problems(F, cuts, results) == []
    assert results["ArchBrace1ABlade"].type_name == "BraceTenon"
    assert "2 peg" in results["ArchBrace1ACollar"].summary


@pytest.mark.parametrize("values", [{"ArchBraceRise": 200}, {"ArchGap": 150},
                                    {"ArchBraceDepth": 240, "ArchBraceWidth": 120},
                                    {"ArchFoot": 0.3}, {"Span": 5500, "ApexHeight": 6100},
                                    {"BladeDepth": 340, "BladeWidth": 220}])
def test_arch_braces_other_parameters(values):
    for arch in ("Curved", "Straight"):
        F, cuts, results, _v = lay_out(2, "Full", "Crossed", "Spurs", "Curved",
                                       values=values, arch=arch)
        assert problems(F, cuts, results) == []


def test_arch_brace_geometry():
    F, _c, _r, v = lay_out(1, "Full", "Crossed", "Spurs", "None", arch="Curved")
    for sn, sy in (("A", 1.0), ("B", -1.0)):
        br, blade, col = F["ArchBrace0" + sn], F["Blade0" + sn], F["Collar0"]
        leg = core.leg_frame(blade, 0)
        # foot on the foot leg's inner face at ArchFoot of the way to the elbow
        t = (br.start - leg.start).dot(leg.x)
        knee = core.bend_of(blade).knee
        assert abs(t - v["ArchFoot"] * (knee - blade.start).length) < 1e-6
        off = (br.start - leg.start) - leg.x * t
        assert abs(off.length - v["BladeDepth"] / 2) < 1e-6 and off.y * sy > 0
        # head on the collar's underside
        assert abs(br.end.z - (col.start.z - v["CollarDepth"] / 2)) < 1e-6
        # bows into the corner: the arc's middle lies nearer the elbow
        a = core.arc_of(br)
        mid = a.centre + (((a.p0 + a.p1) * 0.5) - a.centre).normalized() * a.radius
        chord = (br.start + br.end) * 0.5
        assert (mid - knee).length < (chord - knee).length - 50
    # the two heads clear of each other by 2 x ArchGap on the collar underside
    ya, yb = F["ArchBrace0A"].end.y, F["ArchBrace0B"].end.y
    assert yb - ya > 2 * v["ArchGap"] + v["ArchBraceDepth"]
    with pytest.raises(ValueError, match="open truss"):
        crucks.cruck_frame(1, arch="Curved")                   # tie ends: closed
    with pytest.raises(ValueError, match="open truss"):
        crucks.cruck_frame(1, cruck="Base", plates="Spurs", arch="Straight")
    ms, _j, _t = crucks.cruck_frame(1, plates="Spurs")
    assert not any(m.name.startswith("Arch") for m in ms)     # none by default


def test_tree_lines_in_the_cut_list():
    F, cuts, results, v = lay_out(bays=1)
    ts = []
    for name, f in F.items():
        plan = core.plan_cuts(f, cuts[name])
        ts.append((name, f, plan, [], None))
    ms, _j, _t = crucks.cruck_frame(1)
    trees = {m.name: m.curve["Tree"] for m in ms if m.curve and "Tree" in m.curve}
    table = cutlist.rows(ts, [], trees)
    tl = [r for r in table if r["Kind"] == "Tree"]
    assert [r["Name"] for r in tl] == ["Truss0", "Truss1"]
    blank = [r for r in table if r["Name"] == "Blade0A"][0]
    for r in tl:
        assert "mirror halves" in r["Notes"]
        assert abs(r["Width (mm)"] - (2 * blank["Width (mm)"] + cutlist.TREE_KERF)) < 0.2
        assert abs(r["Length (mm)"] - blank["Length (mm)"]) < 1e-9
    # a pair that is not congruent says so
    F2, cuts2, _r2, _v2 = lay_out(bays=1, values={"BladeDepth": 320})
    ts2 = [t for t in ts if t[0] != "Blade0B"]
    f = F2["Blade0B"]
    ts2.append(("Blade0B", f, core.plan_cuts(f, cuts2["Blade0B"]), [], None))
    tl2 = [r for r in cutlist.rows(ts2, [], trees) if r["Kind"] == "Tree"]
    assert "NOT mirror halves" in tl2[0]["Notes"]


def test_every_cruck_role_has_an_ifc_class():
    roles = set()
    for kw in CASES:
        ms, _j, _t = crucks.cruck_frame(2, braces="Curved", **kw)
        roles |= {m.role for m in ms}
    assert roles <= set(ifc.ROLE_CLASS), roles - set(ifc.ROLE_CLASS)
    assert ifc.classify("cruck", (0, 0.5, 0.8)) == ("IfcMember", "USERDEFINED")
