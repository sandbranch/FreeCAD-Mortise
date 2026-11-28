"""Square-cut mortise and tenon (step 1), now with optional drawbored pegs.

The geometry of the tenon, mortise and housing is step 1's
``core.joint_layout``, unchanged: it already works in the connection frame
(shoulder point, face normal, tenon direction, the tenon member's y and z),
with prisms along the tenon direction clipped by planes parallel to the
mortise face, which is exactly a sheared tile.

Pegs: ``Pegs`` holes across the tenon cheeks (along the tenon member's y,
square to the cheeks), spread evenly across the tenon width, centred
``PegDistance`` from the mortise member's entry face along the tenon. The
holes in the mortise member go right through it; the hole in the tenon is
moved ``DrawboreOffset`` towards the shoulder (drawboring), so a driven peg
pulls the shoulder tight against the face. The loose peg is modelled
straight, in the mortise member's holes: it overlaps the tenon by the
drawbore offset, which is the bend a real peg takes.
"""

import math

from .. import core
from .base import JointResult, JointType, auto, through_peg

P = core.PLACEHOLDER_PROPORTIONS


def params(p):
    return core.JointParams(
        through=bool(p["Through"]), thickness=p["Thickness"],
        tenon_width=p["TenonWidth"], tenon_length=p["TenonLength"],
        thickness_offset=p["ThicknessOffset"], width_offset=p["WidthOffset"],
        shoulder_depth=p["ShoulderDepth"], mortise_clearance=p["MortiseClearance"])


def tenon_results(lay):
    return {"ActualThickness": lay.thickness,
            "ActualTenonWidth": lay.tenon_width,
            "ActualTenonLength": lay.tenon_length,
            "EntryAngle": math.degrees(math.acos(min(1.0, lay.cos_entry))),
            "TenonEnd": "End" if lay.tenon_at_end else "Start",
            "Face": lay.face_name}


def drawbore_pegs(t, m, lay, p, tenon_end_plane):
    """Peg holes for a pegged mortise and tenon. Returns (mortise tools,
    mortise regions, tenon tools, tenon regions, pegs, info) or raises."""
    n_pegs = int(p["Pegs"])
    if n_pegs <= 0:
        return [], [], [], [], [], {}
    d = auto(p["PegDiameter"], lay.thickness * P["peg_diameter_of_thickness"])
    r = d / 2.0
    dist = auto(p["PegDistance"], d * P["peg_distance_of_diameter"])
    off = float(p["DrawboreOffset"] or 0.0)
    if off < 0:
        raise ValueError("drawbore offset must not be negative")
    if 2 * r * n_pegs > lay.tenon_width - core.TOL:
        raise ValueError("%d pegs of %.1f mm do not fit across the %.1f mm wide "
                         "tenon" % (n_pegs, d, lay.tenon_width))
    face = core.Plane(lay.shoulder_plane.point + lay.face_normal * float(p["ShoulderDepth"]),
                      lay.face_normal)
    tdir, y, z = lay.tenon_dir, t.y, t.z
    warns = []
    spacing = lay.tenon_width / (n_pegs + 1.0)
    if n_pegs > 1 and spacing < P["peg_spacing_of_diameter"] * d - core.TOL:
        warns.append("pegs %.1f mm apart, under %.1f x their diameter"
                     % (spacing, P["peg_spacing_of_diameter"]))
    m_tools, m_regs, t_tools, t_regs, pegs, centres = [], [], [], [], [], []
    for k in range(n_pegs):
        zc = lay.tenon_width * ((k + 1.0) / (n_pegs + 1.0) - 0.5)
        line = lay.tenon_axis_point + z * zc
        s_face = core._line_plane(line, tdir, face)
        c = line + tdir * (s_face + dist)        # holes in the mortise member
        cd = c - tdir * off                      # hole in the tenon
        # edge distances inside the tenon, at both cheeks (they differ for
        # an oblique entry, where the shoulder slants across the tenon)
        for cheek in (-lay.thickness / 2, lay.thickness / 2):
            q = cd + y * cheek
            to_shoulder = core._line_plane(q, -tdir, lay.shoulder_plane)
            to_end = core._line_plane(q, tdir, tenon_end_plane)
            if to_shoulder < r + core.TOL:
                raise ValueError("peg hole in the tenon (%.1f mm from the face, "
                                 "drawbore %.1f) breaks into the shoulder"
                                 % (dist, off))
            if to_end < r + core.TOL:
                raise ValueError("peg hole %.1f mm from the face breaks out of the "
                                 "end of the %.1f mm tenon" % (dist, lay.tenon_length))
            relish = P["peg_relish_of_diameter"] * d
            if to_end < relish - core.TOL and not any('relish' in w for w in warns):
                warns.append("peg relish %.1f mm is less than %.1f (2 x peg diameter)"
                             % (to_end, relish))
        hole = through_peg(m, c, y, r)
        if hole is None:
            raise ValueError("peg line misses the mortise member")
        tool, region, peg, normals = hole
        if any(nn.dot(lay.face_normal) > 1 - 1e-9 for nn in normals):
            raise ValueError("peg hole would come out of the entry face, under "
                             "the tenon member (oblique entry): move the peg "
                             "deeper (PegDistance) or use fewer pegs")
        m_tools.append(tool)
        m_regs.append(region)
        pegs.append(peg)
        half = lay.thickness / 2
        t_tools.append(core.Cyl(cd - y * (half + 1.0), cd + y * (half + 1.0), r))
        t_regs.append(core.Cyl(cd - y * half, cd + y * half, r))
        centres.append(c)
    info = {"diameter": d, "distance": dist, "offset": off, "centres": centres,
            "warnings": warns}
    return m_tools, m_regs, t_tools, t_regs, pegs, info


class MortiseTenon(JointType):
    NAME = "MortiseTenon"
    LABEL = "Mortise and tenon"
    KINDS = (core.END_SIDE,)
    ROLES = ("tenon", "mortise")
    USES = ("Through", "Thickness", "TenonWidth", "TenonLength", "ThicknessOffset",
            "WidthOffset", "ShoulderDepth", "MortiseClearance", "Pegs",
            "PegDiameter", "PegDistance", "DrawboreOffset")

    def layout(self, a, b, p, conn):
        lay = core.joint_layout(a, b, params(p))
        ct, cm = lay.tenon_cut(), lay.mortise_cut()
        # far end of the tenon, for peg relish: blind end or the far face
        end_plane = core.Plane(lay.shoulder_point + lay.tenon_dir * lay.tenon_length,
                               lay.face_normal)
        mt, mr, tt, tr, pegs, info = drawbore_pegs(a, b, lay, p, end_plane)
        cm.subs += mt
        cm.regions += mr
        ct.subs += tt
        ct.regions += tr
        ct.cut_noun = "peg hole"
        for w in info.get("warnings", []):
            ct.warnings.append(w)
            cm.warnings.append(w)
        res = tenon_results(lay)
        summary = ("Tenon %.1f x %.1f x %.1f mm, %s end, face %s, %.1f deg off square"
                   % (lay.thickness, lay.tenon_width, lay.tenon_length,
                      res["TenonEnd"], lay.face_name, res["EntryAngle"]))
        if pegs:
            summary += ("; %d peg(s) %.1f mm, %.1f mm from the face, drawbore %.1f mm"
                        % (len(pegs), info["diameter"], info["distance"], info["offset"]))
        return JointResult(self.NAME, conn.kind if conn else "", (ct, cm), loose=pegs,
                           display=[lay.tenon], summary=summary, results=res,
                           warnings=list(lay.warnings) + info.get("warnings", []),
                           expected={"tenon": lay.expected_tenon_volume,
                                     "void": lay.expected_void,
                                     "clearance": lay.clearance_volume,
                                     "pegs": info},
                           detail=lay)
