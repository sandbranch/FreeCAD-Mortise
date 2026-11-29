"""BTLx export (pure): every exported processing rebuilds the joint's own
geometry through the reference reader, and the document validates against
the BTLx 2.3.1 schema."""
import pytest

from freecad.mortise import btlx, core, joints

from btlx_schema import validate
from test_frames import lay_out

TRADA = "TRADA green oak (UK)"


def _girt():
    p1 = core.member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    p2 = core.member_frame((2000, 0, 0), (2000, 0, 3000), 200, 200)
    g = core.member_frame((0, 0, 2000), (2000, 0, 2000), 100, 150)
    r1 = joints.layout("MortiseTenon", g, p1, Through=False, Tradition=TRADA, Pegs=1)
    r2 = joints.layout("MortiseTenon", g, p2, Through=False, Tradition=TRADA, Pegs=2,
                       TenonAlign="Mortise member axis")
    return {"Post1": (p1, [("J1", r1, 1)]), "Post2": (p2, [("J2", r2, 1)]),
            "Girt": (g, [("J1", r1, 0), ("J2", r2, 0)])}


def _export(members):
    out = []
    for k, (name, (f, js)) in enumerate(members.items(), start=1):
        items = [(lab, r.type_name, r.cuts[i], r.detail) for lab, r, i in js]
        plan = core.plan_cuts(f, [(lab, r.cuts[i]) for lab, r, i in js])
        out.append((btlx.export_part(name, k, f, plan, items), f, plan, js))
    return out


def _check_readers(pe, js):
    """Each processing rebuilt by the reader equals the joint's solid."""
    part = pe.part
    for kind, prm, label in pe.processings:
        r, i = [(r, i) for lab, r, i in js if lab == label][0]
        cut = r.cuts[i]
        if kind == "Tenon":
            box = btlx.tenon_box_from_params(part, prm["side"], prm["Orientation"],
                                             prm["StartX"], prm["StartY"], prm["StartDepth"],
                                             prm["Angle"], prm["Inclination"], prm["Rotation"],
                                             prm["Length"], prm["Width"], prm["Height"])
            want = [part.to_part(p) for p in cut.adds[0].vertices]
            assert btlx._same_points(box, want), label
            assert abs(prm["Height"] - r.results["ActualTenonLength"]) < 1e-9
        elif kind == "Mortise":
            box = btlx.mortise_box_from_params(part, prm["side"], prm["StartX"], prm["StartY"],
                                               prm["Angle"], prm["Length"], prm["Width"],
                                               prm["Depth"], prm.get("StartDepth", 0.0))
            regs = [s for s in cut.regions if not isinstance(s, core.Cyl)]
            assert any(btlx._same_points(box, [part.to_part(p) for p in reg.vertices])
                       for reg in regs), label
        elif kind == "Lap":
            limited = 'FaceLimitedFront="yes"' in prm["MachiningLimits"]
            box = btlx.lap_box_from_params(part, prm["side"], prm["Orientation"], prm["StartX"],
                                           prm["StartY"], prm["Angle"], prm["Inclination"],
                                           prm["Slope"], prm["Length"], prm["Width"],
                                           prm["Depth"], limited_front=limited)
            regs = [s for s in cut.regions if not isinstance(s, core.Cyl)]
            assert any(btlx._same_points(box, [part.to_part(p) for p in reg.vertices], 1e-5)
                       for reg in regs), label
        elif kind == "Drilling" and (prm["Angle"] != 0.0 or prm["Inclination"] != 90.0):
            p0, u = btlx.drill_axis_from_params(part, prm["side"], prm["StartX"],
                                                prm["StartY"], prm["Angle"], prm["Inclination"])
            hits = [s for s in cut.subs if isinstance(s, core.Cyl)
                    and (part.to_part(s.p0) - p0).cross(u).length < 1e-6
                    and (part.to_part(s.p1) - p0).cross(u).length < 1e-6
                    and abs(s.radius - prm["Diameter"] / 2) < 1e-12]
            assert hits, label
        elif kind == "Drilling":
            a, b = btlx.drill_line_from_params(part, prm["side"], prm["StartX"], prm["StartY"])
            hits = [s for s in cut.subs if isinstance(s, core.Cyl)
                    and (part.to_part(s.p0) - a).cross(b - a).length < 1e-6 * (b - a).length
                    and abs(s.radius - prm["Diameter"] / 2) < 1e-12]
            assert hits, label
            # through the whole part along a part axis
            assert abs((b - a).length - (part.height if prm["side"] in (0, 2)
                                         else part.width)) < 1e-9
        elif kind == "BirdsMouth":
            got = btlx.birdsmouth_region_from_params(
                part, prm["side"], prm["Orientation"], prm["StartX"], prm["StartY"],
                prm["StartDepth"], prm["Angle"], prm["Inclination1"], prm["Inclination2"],
                prm["Depth"], prm["Width"])
            regs = [s for s in cut.regions if not isinstance(s, core.Cyl)]
            assert got is not None and any(
                btlx._same_points(list(got.vertices), [part.to_part(p) for p in reg.vertices],
                                  1e-5) for reg in regs), label
        elif kind == "SimpleScarf":
            got = btlx.simple_scarf_region_from_params(
                part, prm["side"], prm["Orientation"], prm["StartX"], prm["Length"],
                prm["DepthRefSide"], prm["DepthOppSide"])
            regs = [s for s in cut.regions if not isinstance(s, core.Cyl)]
            assert got is not None and btlx._same_points(
                list(got.vertices), [part.to_part(p) for p in regs[0].vertices], 1e-5), label
        elif kind == "JackRafterCut":
            pt, n = btlx.jack_plane_from_params(part, prm["side"], prm["Orientation"],
                                                prm["StartX"], prm["Angle"], prm["Inclination"])
            pl = cut.end_plane
            nn = btlx.Vec(pl.normal.dot(part.X), pl.normal.dot(part.Y), pl.normal.dot(part.Z))
            assert abs(abs(n.dot(nn)) - 1) < 1e-9 and abs((pt - part.to_part(pl.point)).dot(nn)) < 1e-6


def test_girt_tenons_mortises_drillings():
    ex = _export(_girt())
    kinds = {pe.part.name: sorted(k for k, _p, _l in pe.processings) for pe, *_ in ex}
    assert kinds["Girt"] == ["Drilling", "Drilling", "Drilling", "Tenon", "Tenon"]
    assert kinds["Post1"] == ["Drilling", "Mortise"]
    assert kinds["Post2"] == ["Drilling", "Drilling", "Mortise"]
    for pe, f, plan, js in ex:
        assert pe.skipped == []
        _check_readers(pe, js)
    girt = ex[2][0].part
    assert abs(girt.length - (2000 - 200 + 2 * 89)) < 1e-9
    assert abs(girt.height - 150) < 1e-9 and abs(girt.width - 100) < 1e-9


def test_jack_rafter_cut_round_trip():
    f = core.member_frame((0, 0, 0), (1000, 0, 0), 100, 150)
    part = btlx.Part("T", f, ((0, 1000), (-75, 75), (-50, 50)))
    for n in (btlx.Vec(1, 0, 0), btlx.Vec(1, 0.4, 0).normalized(),
              btlx.Vec(1, -0.3, 0.5).normalized(), btlx.Vec(-1, 0.2, -0.3).normalized()):
        pt = btlx.Vec(700 if n.x > 0 else 200, 40, 30)
        for side in range(4):
            o, sx, a, inc = btlx.jack_params(part, side, pt, n)
            p2, n2 = btlx.jack_plane_from_params(part, side, o, sx, a, inc)
            assert (n2 - n).length < 1e-9, (side, n, n2)
            assert abs((p2 - pt).dot(n)) < 1e-9


@pytest.mark.parametrize("braces", ["Straight", "Curved"])
def test_frame_export_validates(braces):
    F, cuts, res = lay_out(1, braces, True)
    members = {}
    for n, items in cuts.items():
        js = []
        for lab, c in items:
            r = res[lab]
            js.append((lab, r, 0 if r.cuts[0] is c else 1))
        members[n] = (F[n], js)
    ex = _export(members)
    for pe, f, plan, js in ex:
        _check_readers(pe, js)
    names = {pe.part.name: pe for pe, *_ in ex}
    # sill feet: a mortise and a drilling per post; posts: a tenon at the foot
    assert sorted(k for k, _p, _l in names["SillA"].processings) == \
        ["Drilling", "Drilling", "Mortise", "Mortise"]
    assert "Tenon" in [k for k, _p, _l in names["PostA0"].processings]
    assert any("BraceTenon" in s for s in names["PostA0"].skipped + names["PlateA"].skipped
               + [x for pe, *_ in ex for x in pe.skipped])
    xml = btlx.to_xml("Frame", [pe for pe, *_ in ex])
    try:
        ok, errors = validate(xml)
    except ImportError:
        pytest.skip("lxml not installed")
    if ok is None:
        pytest.skip("BTLx schema not reachable")
    assert ok, errors[:5]


def test_schema_rejects_a_broken_document():
    ex = _export(_girt())
    xml = btlx.to_xml("Girt", [pe for pe, *_ in ex])
    try:
        ok, _e = validate(xml)
    except ImportError:
        pytest.skip("lxml not installed")
    if ok is None:
        pytest.skip("BTLx schema not reachable")
    assert ok
    # parameters out of order and an out-of-range angle must be refused
    bad = xml.replace("<Angle>90</Angle><Inclination>90</Inclination>",
                      "<Inclination>90</Inclination><Angle>90</Angle>", 1)
    assert bad != xml and validate(bad)[0] is False
    bad2 = xml.replace("<Rotation>90</Rotation>", "<Rotation>200</Rotation>", 1)
    assert bad2 != xml and validate(bad2)[0] is False


def _two(a, b, jtype, **kw):
    r = joints.layout(jtype, a, b, **kw)
    return {"A": (a, [("J", r, 0)]), "B": (b, [("J", r, 1)])}


def _kinds_and_check(members):
    ex = _export(members)
    for pe, f, plan, js in ex:
        _check_readers(pe, js)
    return ({pe.part.name: sorted(k for k, _p, _l in pe.processings) for pe, *_ in ex},
            {pe.part.name: pe.skipped for pe, *_ in ex}, ex)


def _valid(ex):
    xml = btlx.to_xml("T", [pe for pe, *_ in ex])
    try:
        ok, errors = validate(xml)
    except ImportError:
        pytest.skip("lxml not installed")
    if ok is None:
        pytest.skip("BTLx schema not reachable")
    assert ok, errors[:5]


@pytest.mark.parametrize("deg", [90, 60, 120])
def test_cross_lap_is_a_lap_on_each_part(deg):
    import math
    a = core.member_frame((0, 0, 0), (2000, 0, 0), 150, 200)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    b = core.member_frame((1000 - 1000 * c, -1000 * s, 0), (1000 + 1000 * c, 1000 * s, 0),
                          150, 200)
    kinds, skipped, ex = _kinds_and_check(_two(a, b, "HalfLap"))
    assert kinds == {"A": ["Lap"], "B": ["Lap"]} and skipped == {"A": [], "B": []}
    lap = ex[0][0].processings[0][1]
    assert abs(lap["Depth"] - 100) < 1e-9
    assert abs(lap["Angle"] - deg) < 1e-6 or abs(lap["Angle"] - (180 - deg)) < 1e-6
    # an angled lap is a parallelogram: front and back are the part's faces
    assert ('FaceLimitedFront="no"' in lap["MachiningLimits"]) or deg == 90
    _valid(ex)


def test_tee_lap_cut_and_lap():
    a = core.member_frame((0, 0, 0), (2000, 0, 0), 150, 200)
    t = core.member_frame((1000, 0, 0), (1000, 1000, 0), 150, 200)
    kinds, skipped, ex = _kinds_and_check(_two(t, a, "HalfLap"))
    assert kinds == {"A": ["JackRafterCut", "Lap"], "B": ["Lap"]}
    assert skipped == {"A": [], "B": []}
    _valid(ex)


def test_housed_mortise_lap_and_mortise():
    p1 = core.member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    g = core.member_frame((0, 0, 2000), (1500, 0, 2000), 100, 150)
    kinds, skipped, ex = _kinds_and_check(_two(g, p1, "MortiseTenon", Through=False, Pegs=1,
                                               ShoulderDepth=20, PegDistance=50,
                                               Tradition=TRADA))
    assert kinds == {"A": ["Drilling", "Tenon"], "B": ["Drilling", "Lap", "Mortise"]}
    assert skipped == {"A": [], "B": []}
    lap = [p for k, p, _l in ex[1][0].processings if k == "Lap"][0]
    assert abs(lap["Depth"] - 20) < 1e-9
    _valid(ex)


def test_oblique_peg_is_an_angled_drilling():
    """A girt skewed 21.8 deg in plan into a post: the peg runs square to
    the tenon cheeks, so it crosses the post at an angle (Drilling with
    Angle); the oblique tenon itself (a parallelepiped) has no exact BTLx
    Tenon and is listed."""
    p1 = core.member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    g = core.member_frame((0, 0, 2000), (1500, 600, 2000), 100, 150)
    kinds, skipped, ex = _kinds_and_check(_two(g, p1, "MortiseTenon", Through=False, Pegs=1,
                                               PegDistance=60, Tradition=TRADA))
    post = ex[1][0]
    drills = [p for k, p, _l in post.processings if k == "Drilling"]
    assert len(drills) == 1 and drills[0]["Angle"] not in (0.0, 180.0)
    assert any("end" in x for x in skipped["A"]) and any("mortise" in x for x in skipped["B"])
    _valid(ex)


def test_cog_laps_and_dovetail_listed():
    plate = core.member_frame((0, 0, 3000), (3000, 0, 3000), 200, 200)
    tie = core.member_frame((1000, -100, 3150), (1000, 3000, 3150), 200, 250)
    kinds, skipped, ex = _kinds_and_check(_two(tie, plate, "Cog", Tradition=TRADA))
    assert kinds == {"A": ["Lap"], "B": ["Lap", "Lap"]}       # slot; housings each side
    _valid(ex)
    kinds, skipped, ex = _kinds_and_check(_two(tie, plate, "LappedDovetail", Tradition=TRADA))
    assert kinds["B"] == [] and skipped["B"]                    # trapezoid: no Lap
    _valid(ex)


def test_plain_halved_scarf_is_one_lap_per_half():
    a = core.member_frame((0, 0, 0), (1500, 0, 0), 150, 200)
    b = core.member_frame((1500, 0, 0), (3000, 0, 0), 150, 200)
    for ends, pegs in (("Plain", 0), ("Plain", 2)):
        kinds, skipped, ex = _kinds_and_check(_two(a, b, "HalvedScarf", ScarfEnds=ends,
                                                   Pegs=pegs))
        assert kinds["A"] == sorted(["Lap"] + ["Drilling"] * pegs) and skipped["A"] == []
        assert kinds["B"] == sorted(["Lap"] + ["Drilling"] * pegs) and skipped["B"] == []
        _valid(ex)
    kinds, skipped, ex = _kinds_and_check(_two(a, b, "HalvedScarf", ScarfEnds="Bladed"))
    assert skipped["A"] and skipped["B"]            # blades: not mapped


def test_birdsmouth_over_plate_and_ridge():
    """A rafter over a wall plate (and a ridge): one BirdsMouth each, the
    reader's notch equal to the joint's (seat and plumb cut across the
    rafter's width), at several pitches and depths."""
    import math
    for deg, bd in ((45, 45), (35, 40), (55, 30)):
        th = math.radians(deg)
        plate = core.member_frame((-1000, 0, 2500), (1000, 0, 2500), 200, 200)
        # underside through (plate outer face y = -100, top - bd)
        hd = 75.0
        z0 = 2600 - bd + hd / math.cos(th)
        y0 = -100 - 400
        z_at = z0 - 400 * math.tan(th)
        r = core.member_frame((0, y0, z_at), (0, 1500, z0 + 1600 * math.tan(th)), 100, 150)
        kinds, skipped, ex = _kinds_and_check(_two(r, plate, "Birdsmouth"))
        assert kinds["A"] == ["BirdsMouth"] and skipped["A"] == [], (deg, skipped["A"])
        assert kinds["B"] == []
        _valid(ex)
    # the roof generator's rafters: seat on the plate and on the ridge
    F, cuts, res = lay_out(1, "Straight", True, None, "Principal trusses")
    f = F["Rafter0_1A"]
    js = [(k, res[k], 0) for k in ("Rafter0_1ASeat", "Rafter0_1ARidge", "Apex0_1")]
    ex = _export({"Rafter": (f, js)})
    pe = ex[0][0]
    _check_readers(pe, js)
    assert sorted(k for k, _p, _l in pe.processings).count("BirdsMouth") == 2
    _valid(ex)


def test_trench_is_a_lap_on_the_principal():
    F, cuts, res = lay_out(1, "Straight", True, None, "Principal trusses")
    js = [("TrenchA0", res["TrenchA0"], 0)]
    ex = _export({"Principal": (F["Principal0A"], js)})
    pe = ex[0][0]
    _check_readers(pe, js)
    assert [k for k, _p, _l in pe.processings] == ["Lap"] and pe.skipped == []
    _valid(ex)


def test_splayed_scarf_is_a_simple_scarf_per_half():
    a = core.member_frame((0, 0, 0), (1500, 0, 0), 150, 200)
    b = core.member_frame((1500, 0, 0), (3000, 0, 0), 150, 200)
    for pegs in (0, 4):
        kinds, skipped, ex = _kinds_and_check(_two(a, b, "Scarf", Pegs=pegs))
        for k in ("A", "B"):
            assert kinds[k] == sorted(["SimpleScarf"] + ["Drilling"] * pegs), kinds[k]
            assert skipped[k] == []
        _valid(ex)
    # a 3D diagonal scarf is still mapped (part frames follow the members)
    a = core.member_frame((0, 0, 0), (1000, 800, 600), 150, 200, 20)
    b = core.member_frame((1000, 800, 600), (2000, 1600, 1200), 150, 200, 20)
    kinds, skipped, ex = _kinds_and_check(_two(a, b, "Scarf"))
    assert kinds["A"] == ["SimpleScarf"] and kinds["B"] == ["SimpleScarf"]
    _valid(ex)
