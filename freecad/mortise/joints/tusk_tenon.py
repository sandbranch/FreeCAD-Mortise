"""Tusk tenon: a through tenon standing out past the far face, locked by a
tapered wedge (key) driven through a hole in the projecting part.

Meaning used here is the keyed through tenon (TFEC Bulletin 2018-08A
"Keyed Through Tenon Joints"; Woodsmith and Woodcraft furniture articles),
not the British floor-framing tusk tenon with a bearing tusk below the
tenon (see CLAUDE.md for both).

Built on the step 1 mortise and tenon layout (forced through, housing
allowed). Tile: frame (Q, -n, a, b) where Q is where the tenon centre line
leaves the far face, -n points out of that face, a is the wedge's
direction of travel (across the tenon thickness by default, projected into
the face plane) and b = a x (-n). In (depth past the face, a) the hole is
a trapezoid: inner side ``WedgeDraw`` inside the face (so the wedge bears
on the face, not on the hole, and pulls the shoulder up), outer side
sloping 1 in ``WedgeSlope``; swept across b by ``WedgeHoleWidth``. The
wedge is the same trapezoid from the face outwards, longer than the hole
so it stands out on both sides of the tenon.
"""

from .. import core, traditions
from .base import JointResult, JointType, auto
from .mortise_tenon import drawbore_pegs, drying_note, params, tenon_results
TOOL = 1.0


class TuskTenon(JointType):
    NAME = "TuskTenon"
    LABEL = "Tusk tenon (wedged through)"
    KINDS = (core.END_SIDE,)
    ROLES = ("tenon", "mortise")
    USES = ("Tradition", "Thickness", "TenonWidth", "ThicknessOffset", "WidthOffset",
            "ShoulderDepth", "TuskProjection", "WedgeThrough", "WedgeHoleWidth",
            "WedgeHoleLength", "WedgeSlope", "WedgeDraw", "Pegs", "PegDiameter",
            "PegDistance", "DrawboreOffset", "PlainPinned")

    def layout(self, a, b, p, conn):
        trad = traditions.of(p)
        jp = params(p)
        jp.through, jp.tenon_length, jp.mortise_clearance = True, 0.0, 0.0
        jp.tenon_face = "Centred"
        lay = core.joint_layout(a, b, jp, trad)   # validates the part inside b
        n, tdir, cos = lay.face_normal, lay.tenon_dir, lay.cos_entry
        sd = float(p["ShoulderDepth"])
        depth_total = lay.available_length * cos + sd
        near = lay.shoulder_plane.point + n * sd
        T, W = lay.thickness, lay.tenon_width
        proj = auto(p["TuskProjection"], trad.get("tusk_projection", thickness=T))
        proj_n = proj * cos

        def plane_at(depth):
            return core.Plane(near - n * depth, n)

        corners = core.rect_corners(float(p["ThicknessOffset"]), float(p["WidthOffset"]), T, W)
        tenon = core.clipped_prism(lay.shoulder_point, tdir, a.y, a.z, corners,
                                   plane_at(sd), plane_at(depth_total + proj_n))
        # wedge frame
        far = plane_at(depth_total)
        q = lay.tenon_axis_point + tdir * core._line_plane(lay.tenon_axis_point, tdir, far)
        u = -n
        a0 = a.y if p["WedgeThrough"] != "Width" else a.z
        av = (a0 - n * a0.dot(n)).normalized()
        bv = av.cross(u)
        f = core.Frame(q, u, av, bv)
        # tenon extents along a and b, beyond the far face
        outside = [v for v in tenon.vertices if (v - q).dot(u) > -core.TOL]
        ea = [(v - q).dot(av) for v in outside]
        eb = [(v - q).dot(bv) for v in outside]
        ea0, ea1, eb0, eb1 = min(ea), max(ea), min(eb), max(eb)
        span_b = eb1 - eb0
        hw = auto(p["WedgeHoleWidth"], trad.get("wedge_hole_width",
                                                tenon_width=W if a0 == a.y else T))
        L0 = auto(p["WedgeHoleLength"], trad.get("wedge_hole_length", thickness=T))
        slope = auto(p["WedgeSlope"], trad.get("wedge_slope"))
        draw = auto(p["WedgeDraw"], trad.get("wedge_draw"))
        if hw >= span_b - core.TOL:
            raise ValueError("wedge hole %.1f mm wide leaves no wood beside it in "
                             "the %.1f mm tenon" % (hw, span_b))
        if slope < 1.0:
            raise ValueError("wedge slope 1 in %.2f is steeper than 1 in 1" % slope)
        if draw >= proj_n:
            raise ValueError("wedge draw %.1f is more than the projection" % draw)
        amin, amax = ea0 - TOOL, ea1 + TOOL

        def dout(av_):
            return -draw + L0 + (av_ - amin) / slope

        relish = proj_n - dout(amax)
        if relish < core.TOL:
            raise ValueError("wedge hole breaks out of the end of the tenon "
                             "(projection %.1f mm too short)" % proj)
        warnings = list(lay.warnings)
        relish_min = trad.get("tusk_relish_min")
        if relish < relish_min:
            warnings.append("only %.1f mm of tenon beyond the wedge hole (keep at "
                            "least %.1f)" % (relish, relish_min))
        bc = (eb0 + eb1) / 2
        hole = f.prism(((-draw, amin), (dout(amin), amin), (dout(amax), amax),
                        (-draw, amax)), bc - hw / 2, bc + hw / 2)
        over = L0
        w0, w1 = amin - over, amax + over
        if dout(w0) < core.TOL:
            raise ValueError("wedge too steep for its length")
        wedge = f.prism(((0.0, w0), (dout(w0), w0), (dout(w1), w1), (0.0, w1)),
                        bc - hw / 2, bc + hw / 2)
        # pins through the mortise member as in a mortise and tenon (the
        # Dutch barn anchorbeam, HATJ p6 Fig 14: two pins and a wedge)
        mt, mr, tt, tr, pegs, info = drawbore_pegs(a, b, lay, p,
                                                   plane_at(depth_total + proj_n), trad)
        warnings += info.get("warnings", [])
        ct = core.MemberCut(end=lay.tenon_at_end, end_plane=lay.shoulder_plane,
                            adds=[tenon], subs=[hole] + tt, regions=[hole] + tr,
                            cut_noun="wedge hole", warnings=list(warnings))
        cm = lay.mortise_cut()
        cm.subs += mt
        cm.regions += mr
        cm.warnings = list(warnings)
        # hole volume inside the tenon, exact for a square entry
        hole_in = hw * ((ea1 - ea0) * L0
                        + ((ea1 - amin) ** 2 - (ea0 - amin) ** 2) / (2 * slope))
        res = tenon_results(lay)
        res["ActualTenonLength"] = lay.tenon_length + proj
        note = drying_note(trad, None, 0.0, a.height, "tenon member")[0]
        res["Drying"] = (note + "; the wedge can be re-driven to take up shrinkage "
                         "(TRADA p49)") if note else ""
        summary = ("Tusk tenon %.1f x %.1f, projects %.1f mm; wedge hole %.1f x %.1f "
                   "mm, 1 in %.0f, %.1f mm inside the far face; %s end, face %s"
                   % (T, W, proj, hw, L0, slope, draw, res["TenonEnd"], lay.face_name))
        if pegs:
            summary += ("; %d pin(s) %.1f mm, %.1f mm from the face, drawbore %.1f mm"
                        % (len(pegs), info["diameter"], info["distance"], info["offset"]))
        return JointResult(self.NAME, conn.kind if conn else "", (ct, cm),
                           loose=[wedge] + pegs,
                           display=[tenon], summary=summary, results=res,
                           warnings=warnings,
                           expected={"void": lay.expected_void,
                                     "projection": T * W * proj,
                                     "hole_in_tenon": hole_in,
                                     "wedge": wedge.volume(), "relish": relish,
                                     "pegs": info},
                           detail=lay)
