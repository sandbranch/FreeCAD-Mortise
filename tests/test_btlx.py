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
                                               prm["Depth"])
            reg = [s for s in cut.regions if not isinstance(s, core.Cyl)][0]
            assert btlx._same_points(box, [part.to_part(p) for p in reg.vertices]), label
        elif kind == "Drilling":
            a, b = btlx.drill_line_from_params(part, prm["side"], prm["StartX"], prm["StartY"])
            hits = [s for s in cut.subs if isinstance(s, core.Cyl)
                    and (part.to_part(s.p0) - a).cross(b - a).length < 1e-6 * (b - a).length
                    and abs(s.radius - prm["Diameter"] / 2) < 1e-12]
            assert hits, label
            # through the whole part along a part axis
            assert abs((b - a).length - (part.height if prm["side"] in (0, 2)
                                         else part.width)) < 1e-9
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
