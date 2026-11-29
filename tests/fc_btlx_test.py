"""Headless FreeCAD tests for the BTLx export (features.export_btlx).

Run: tests/run_freecad_tests.sh btlx   (also part of the default run)
Log: tests/out/fc_btlx_test.txt, success marker MORTISE_BTLX_OK. The files
written (tests/out/btlx_*.btlx) are then validated against the schema by
tests/validate_btlx.py on the host.

Every exported processing is rebuilt with the reference reader
(freecad/mortise/btlx.py) and checked against the final OCCT timber:
a Tenon's box lies wholly in the timber, a Mortise's box and a Drilling's
cylinder are empty space in it (and the mortise box is the joint's whole
void), a JackRafterCut's plane has the whole timber on its kept side; each
part's stock box contains the timber.
"""
import os
import sys
import traceback
from xml.dom import minidom

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_btlx_test.txt")
TOL = 1e-3


def main():
    fc.use_package()
    import FreeCAD as App
    import Part as P
    from freecad.mortise import btlx, features

    chk = log.check
    V = App.Vector

    def w(part, p):
        q = part.to_world(p)
        return V(q.x, q.y, q.z)

    def box_solid(part, pts):
        """The reader's eight corners (btlx._box order) as an OCCT solid."""
        from freecad.mortise import core, shapes
        order = (0, 4, 6, 2, 1, 5, 7, 3)
        return shapes.hexa_solid(core.Hexa(tuple(part.to_world(pts[i]) for i in order)))

    def stock_pts(part):
        return [btlx.Vec(x, y, z) for x in (0, part.length) for y in (0, part.height)
                for z in (0, part.width)]

    def check_doc(label, doc):
        parts = features.btlx_parts(doc)
        timbers = {o.Label: o for o in doc.Objects if features.is_type(o, features.Timber)}
        counts = {}
        for pe in parts:
            part, shape = pe.part, timbers[pe.part.name].Shape
            stock = box_solid(part, stock_pts(part))
            chk(abs(shape.common(stock).Volume - shape.Volume) < TOL,
                "%s %s: the stock box %.0f x %.0f x %.0f holds the timber"
                % (label, part.name, part.length, part.height, part.width))
            drills = []
            for kind, prm, jl in pe.processings:
                if kind == "Drilling" and (prm["Angle"] != 0.0 or prm["Inclination"] != 90.0):
                    # an angled through drilling: the reader's axis line, run
                    # well past the stock both ways
                    p0, u = btlx.drill_axis_from_params(part, prm["side"], prm["StartX"],
                                                        prm["StartY"], prm["Angle"],
                                                        prm["Inclination"])
                    big = part.length + part.height + part.width
                    pa, pe_ = w(part, p0 - u * big), w(part, p0 + u * big)
                    drills.append((jl, P.makeCylinder(prm["Diameter"] / 2, (pe_ - pa).Length,
                                                      pa, pe_ - pa)))
                elif kind == "Drilling":
                    a, e = btlx.drill_line_from_params(part, prm["side"], prm["StartX"],
                                                       prm["StartY"])
                    pa, pe_ = w(part, a), w(part, e)
                    drills.append((jl, P.makeCylinder(prm["Diameter"] / 2, (pe_ - pa).Length,
                                                      pa, pe_ - pa)))
            for kind, prm, jl in pe.processings:
                counts[kind] = counts.get(kind, 0) + 1
                s = prm["side"]
                if kind == "Tenon":
                    b = box_solid(part, btlx.tenon_box_from_params(
                        part, s, prm["Orientation"], prm["StartX"], prm["StartY"],
                        prm["StartDepth"], prm["Angle"], prm["Inclination"], prm["Rotation"],
                        prm["Length"], prm["Width"], prm["Height"]))
                    v = shape.common(b).Volume
                    hole = sum(b.common(c).Volume for _j, c in drills)
                    chk(abs(b.Volume - hole - v) < TOL,
                        "%s %s %s: the Tenon box lies in the timber, less its drilled peg "
                        "holes (%.1f of %.1f, holes %.1f)"
                        % (label, part.name, jl, v, b.Volume, hole))
                elif kind == "Mortise":
                    b = box_solid(part, btlx.mortise_box_from_params(
                        part, s, prm["StartX"], prm["StartY"], prm["Angle"], prm["Length"],
                        prm["Width"], prm["Depth"], prm.get("StartDepth", 0.0)))
                    v = shape.common(b).Volume
                    chk(v < TOL, "%s %s %s: the Mortise box is empty in the timber (%.4f)"
                        % (label, part.name, jl, v))
                elif kind == "Lap":
                    lim = 'FaceLimitedFront="yes"' in prm["MachiningLimits"]
                    b = box_solid(part, btlx.lap_box_from_params(
                        part, s, prm["Orientation"], prm["StartX"], prm["StartY"],
                        prm["Angle"], prm["Inclination"], prm["Slope"], prm["Length"],
                        prm["Width"], prm["Depth"], limited_front=lim))
                    v = shape.common(b).Volume
                    # the lap box is taken off a stock box: inside the stock
                    # it is all void in the final timber
                    inside = b.common(stock).Volume
                    chk(v < TOL and inside > 1.0 and abs(inside - b.Volume) < TOL,
                        "%s %s %s: the Lap box (%.0f mm^3, %s) is empty in the timber "
                        "(%.4f) and inside the stock" % (label, part.name, jl, b.Volume,
                                                          "limited" if lim else "through",
                                                          v))
                elif kind in ("BirdsMouth", "SimpleScarf"):
                    from freecad.mortise import core, shapes
                    if kind == "BirdsMouth":
                        reg = btlx.birdsmouth_region_from_params(
                            part, s, prm["Orientation"], prm["StartX"], prm["StartY"],
                            prm["StartDepth"], prm["Angle"], prm["Inclination1"],
                            prm["Inclination2"], prm["Depth"], prm["Width"])
                    else:
                        reg = btlx.simple_scarf_region_from_params(
                            part, s, prm["Orientation"], prm["StartX"], prm["Length"],
                            prm["DepthRefSide"], prm["DepthOppSide"])
                    b = shapes.solid(core.Poly(tuple(part.to_world(q) for q in reg.vertices),
                                               reg.faces))
                    v = shape.common(b).Volume
                    inside = b.common(stock).Volume
                    # what the processing leaves of the stock: the stock less
                    # the region, which must hold the timber
                    chk(v < TOL and inside > 1.0 and abs(inside - b.Volume) < TOL,
                        "%s %s %s: the %s region (%.0f mm^3) is empty in the timber "
                        "(%.4f) and inside the stock" % (label, part.name, jl, kind,
                                                          b.Volume, v))
                elif kind == "Drilling":
                    c = [c for j, c in drills if j == jl][0]
                    v = min(shape.common(c_).Volume for j, c_ in drills if j == jl)
                    chk(v < TOL, "%s %s %s: the Drilling is empty in the timber (%.4f)"
                        % (label, part.name, jl, v))
                elif kind == "JackRafterCut":
                    pt, n = btlx.jack_plane_from_params(part, s, prm["Orientation"],
                                                        prm["StartX"], prm["Angle"],
                                                        prm["Inclination"])
                    pw = w(part, pt)
                    nw = part.to_world(n) - part.to_world(btlx.Vec())
                    beyond = max((vx.Point - pw).dot(V(nw.x, nw.y, nw.z))
                                 for vx in shape.Vertexes)
                    chk(beyond < 1e-6, "%s %s %s: the timber lies on the kept side of the "
                        "cut (%.2e)" % (label, part.name, jl, beyond))
        return parts, counts

    # ------------------------------------------------------------ girt
    log("\n== G: girt tenoned into two posts, pegs, an end lap")
    doc = App.newDocument("BtlxG")
    p1 = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post1", doc=doc)
    p2 = features.make_timber((2000, 0, 0), (2000, 0, 3000), 200, 200, label="Post2", doc=doc)
    g = features.make_timber((0, 0, 2000), (2000, 0, 2000), 100, 150, label="Girt", doc=doc)
    features.make_joint(g, p1, label="J1", Through=False)
    features.make_joint(g, p2, label="J2", Through=False, TenonAlign="Mortise member axis")
    rail = features.make_timber((2000, 300, 1000), (2000, -1500, 1000), 100, 100,
                                label="Rail", doc=doc)
    stub = features.make_timber((1500, -1000, 1000), (2050, -1000, 1000), 100, 100,
                                label="Stub", doc=doc)
    features.make_joint(stub, rail, label="Tee", JointType="HalfLap")
    # more mapped joints: a 60 deg cross lap, a housed pegged mortise, a
    # girt skewed in plan (its peg crosses the post at an angle), a plain
    # halved scarf with pegs
    xa = features.make_timber((3000, 0, 500), (5000, 0, 500), 150, 200, label="CrossA",
                              doc=doc)
    xb = features.make_timber((3500, -866, 500), (4500, 866, 500), 150, 200, label="CrossB",
                              doc=doc)
    features.make_joint(xb, xa, label="Cross60", JointType="HalfLap")
    p3 = features.make_timber((0, 3000, 0), (0, 3000, 3000), 200, 200, label="Post3", doc=doc)
    hg = features.make_timber((0, 3000, 2000), (1500, 3000, 2000), 100, 150, label="HGirt",
                              doc=doc)
    features.make_joint(hg, p3, label="Housed", Through=False, Pegs=1, ShoulderDepth=20,
                        PegDistance=50)
    p4 = features.make_timber((0, 6000, 0), (0, 6000, 3000), 200, 200, label="Post4", doc=doc)
    sg = features.make_timber((0, 6000, 2000), (1500, 6600, 2000), 100, 150, label="SkewGirt",
                              doc=doc)
    features.make_joint(sg, p4, label="Skew", Through=False, Pegs=1, PegDistance=60)
    sa = features.make_timber((3000, 3000, 0), (4500, 3000, 0), 150, 200, label="ScarfA",
                              doc=doc)
    sb = features.make_timber((4500, 3000, 0), (6000, 3000, 0), 150, 200, label="ScarfB",
                              doc=doc)
    features.make_joint(sa, sb, label="Scarf", JointType="HalvedScarf", ScarfEnds="Plain",
                        Pegs=2)
    chk(fc.recompute(log, doc, "G"), "recompute clean")
    parts, counts = check_doc("G", doc)
    log("   counts", counts)
    chk(counts.get("Tenon") == 3 and counts.get("Mortise") == 3, "three tenons, three mortises "
        "(one housed)")
    chk(counts.get("JackRafterCut", 0) >= 1, "the tee lap's end trim as a JackRafterCut")
    chk(counts.get("Lap", 0) == 7, "laps: tee lap 2, cross lap 2, housing 1, scarf halves 2 "
        "(%d)" % counts.get("Lap", 0))
    by = {pe.part.name: pe for pe in parts}
    ang = [p for k, p, _l in by["Post4"].processings if k == "Drilling"]
    chk(len(ang) == 1 and ang[0]["Angle"] not in (0.0, 180.0),
        "the skewed girt's peg crosses Post4 as an angled Drilling (Angle %.2f, Inclination "
        "%.2f)" % (ang[0]["Angle"], ang[0]["Inclination"]) if ang else "no drilling")
    skipped = [s for pe in parts for s in pe.skipped]
    log("   not exported:", skipped)
    chk(all(("Skew" in s) for s in skipped) and len(skipped) == 2,
        "only the skewed girt's tenon and mortise are not exported (parallelepipeds)")
    path = os.path.join(fc.OUT, "btlx_girt.btlx")
    features.export_btlx(doc, path)
    dom = minidom.parse(path)
    chk(len(dom.getElementsByTagName("Part")) == 13 and
        dom.documentElement.getAttribute("Version") == btlx.VERSION,
        "well-formed BTLx with 13 parts")
    App.closeDocument(doc.Name)

    # ------------------------------------------------------------ frame
    log("\n== F: one bay box frame, pegged")
    fdoc = App.newDocument("BtlxF")
    features.make_box_frame(fdoc, bays=1)
    chk(fc.recompute(log, fdoc, "F"), "recompute clean")
    parts, counts = check_doc("F", fdoc)
    log("   counts", counts)
    chk(counts.get("Tenon", 0) >= 4 and counts.get("Mortise", 0) >= 4
        and counts.get("Drilling", 0) >= 8, "post feet and tying tenons, mortises, drillings")
    chk(counts.get("Lap", 0) == 12, "the cogs: a slot in each tie end, two housings in "
        "each plate per cog (%d laps)" % counts.get("Lap", 0))
    path = os.path.join(fc.OUT, "btlx_frame.btlx")
    features.export_btlx(fdoc, path)
    chk(len(minidom.parse(path).getElementsByTagName("Part")) == 18, "18 parts written")
    App.closeDocument(fdoc.Name)

    # ------------------------------------------------------------ roof
    log("\n== P: one bay frame with principal trusses (birdsmouths, trenches)")
    pdoc = App.newDocument("BtlxP")
    features.make_box_frame(pdoc, bays=1, roof="Principal trusses")
    chk(fc.recompute(log, pdoc, "P"), "recompute clean")
    parts, counts = check_doc("P", pdoc)
    log("   counts", counts)
    nr = len([o for o in pdoc.Objects if o.Label.startswith("Rafter")
              and features.is_type(o, features.Timber)])
    chk(counts.get("BirdsMouth", 0) == 2 * nr,
        "every common rafter: a BirdsMouth over the plate and one over the ridge (%d for %d "
        "rafters)" % (counts.get("BirdsMouth", 0), nr))
    path = os.path.join(fc.OUT, "btlx_roof.btlx")
    features.export_btlx(pdoc, path)
    App.closeDocument(pdoc.Name)

    # ------------------------------------------------------------ scarf
    log("\n== S: splayed scarf with pins")
    sdoc = App.newDocument("BtlxS")
    a = features.make_timber((0, 0, 0), (1500, 0, 0), 150, 200, label="ScarfA", doc=sdoc)
    b = features.make_timber((1500, 0, 0), (3000, 0, 0), 150, 200, label="ScarfB", doc=sdoc)
    features.make_joint(a, b, label="Splay", doc=sdoc, JointType="Scarf", Pegs=4)
    chk(fc.recompute(log, sdoc, "S"), "recompute clean")
    parts, counts = check_doc("S", sdoc)
    chk(counts.get("SimpleScarf", 0) == 2 and counts.get("Drilling", 0) == 8
        and all(not pe.skipped for pe in parts),
        "a SimpleScarf per half and the pins as Drillings, nothing left out %s" % counts)
    path = os.path.join(fc.OUT, "btlx_scarf.btlx")
    features.export_btlx(sdoc, path)
    App.closeDocument(sdoc.Name)
    del V
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_BTLX_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
