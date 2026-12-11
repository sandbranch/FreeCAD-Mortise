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

from .. import core, traditions
from .base import JointResult, JointType, auto, through_peg


def params(p):
    return core.JointParams(
        through=bool(p["Through"]), thickness=p["Thickness"],
        tenon_width=p["TenonWidth"], tenon_length=p["TenonLength"],
        thickness_offset=p["ThicknessOffset"], width_offset=p["WidthOffset"],
        shoulder_depth=p["ShoulderDepth"], mortise_clearance=p["MortiseClearance"],
        tenon_face=p.get("TenonFace", "Centred"),
        tenon_align=p.get("TenonAlign", "Member"))


def peg_setup(p, trad, thickness):
    """(diameter, drawbore offset) of a pegged joint from its parameters
    and tradition."""
    d = auto(p["PegDiameter"], trad.get("peg_diameter", thickness=thickness))
    if p.get("PlainPinned"):
        off = 0.0
    else:
        off = float(p["DrawboreOffset"] or trad.get("drawbore_offset", diameter=d))
    if off < 0:
        raise ValueError("drawbore offset must not be negative")
    return d, off


def drying_note(trad, d_face, off, member_depth=None, what="tenon member"):
    """Green oak drying checks that follow from the tradition's cross-grain
    shrinkage (TRADA p54: about 4 %). Returns (note text, warnings).

    d_face: normal distance from the mortise face to the peg centre; the
    mortise member's timber in between shrinks across its grain, which
    takes up the draw (TRADA p55: a drawbored peg's grip covers the small
    shrinkage of a square-cut joint, so the draw must exceed it)."""
    s = trad.get("cross_grain_shrinkage")
    if not s:
        return "", []
    parts, warns = [], []
    if member_depth:
        parts.append("%s depth shrinks about %.1f mm drying (%.0f %%)"
                     % (what, s * member_depth, 100 * s))
    if d_face is not None:
        loss = s * d_face
        parts.append("timber between face and peg centre shrinks %.2f mm vs %.2f mm draw"
                     % (loss, off))
        if off > 0 and loss >= off - core.TOL:
            warns.append("drying shrinkage between the face and the peg (%.2f mm) "
                         "would use up the %.2f mm drawbore: move the peg nearer "
                         "the face" % (loss, off))
    return "; ".join(parts), warns


def tenon_results(lay):
    return {"ActualThickness": lay.thickness,
            "ActualTenonWidth": lay.tenon_width,
            "ActualTenonLength": lay.tenon_length,
            "EntryAngle": math.degrees(math.acos(min(1.0, lay.cos_entry))),
            "TenonEnd": "End" if lay.tenon_at_end else "Start",
            "Face": lay.face_name}


def drawbore_pegs(t, m, lay, p, tenon_end_plane, trad=None):
    """Peg holes for a pegged mortise and tenon. Returns (mortise tools,
    mortise regions, tenon tools, tenon regions, pegs, info) or raises."""
    trad = trad or traditions.of(p)
    n_pegs = int(p["Pegs"])
    if n_pegs <= 0:
        return [], [], [], [], [], {}
    d, off = peg_setup(p, trad, lay.thickness)
    r = d / 2.0
    dist = auto(p["PegDistance"], trad.get("peg_distance", diameter=d))
    if 2 * r * n_pegs > lay.tenon_width - core.TOL:
        raise ValueError("%d pegs of %.1f mm do not fit across the %.1f mm wide "
                         "tenon" % (n_pegs, d, lay.tenon_width))
    face = core.Plane(lay.shoulder_plane.point + lay.face_normal * float(p["ShoulderDepth"]),
                      lay.face_normal)
    t = lay.tenon_frame or t
    tdir, y, z = lay.tenon_dir, t.y, t.z
    warns = []
    spacing = lay.tenon_width / (n_pegs + 1.0)
    sp_min = trad.get("peg_spacing_min", diameter=d)
    if n_pegs > 1 and sp_min is not None and spacing < sp_min - core.TOL:
        warns.append("pegs %.1f mm apart, under %.1f x their diameter"
                     % (spacing, sp_min / d))
    edge_min = trad.get("peg_edge_min", diameter=d)
    relish_min = trad.get("peg_relish_min", diameter=d)
    if edge_min is not None:
        # solid timber between the hole and the mortise face (TRADA p52)
        e_face = dist * lay.cos_entry - r
        if e_face < edge_min - core.TOL:
            warns.append("peg edge distance to the mortise face %.1f mm is under "
                         "%.1f (one peg diameter)" % (e_face, edge_min))
        # ... and the tenon's edges across its width
        e_side = spacing - r if n_pegs >= 1 else None
        if e_side is not None and e_side < edge_min - core.TOL:
            warns.append("peg edge distance to the tenon edge %.1f mm is under "
                         "%.1f (one peg diameter)" % (e_side, edge_min))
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
            if relish_min is not None and to_end < relish_min - core.TOL \
                    and not any('relish' in w for w in warns):
                warns.append("peg relish %.1f mm is less than %.1f (%g x peg diameter)"
                             % (to_end, relish_min, relish_min / d))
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
    note, dwarn = drying_note(trad, dist * lay.cos_entry, off)
    warns += dwarn
    info = {"diameter": d, "distance": dist, "offset": off, "centres": centres,
            "warnings": warns, "drying": note}
    return m_tools, m_regs, t_tools, t_regs, pegs, info


def notch_around(t, m, lay):
    """The mortise member's box over the tenon member's reach along it: cut
    from the tenon member before its tenon is added (``MemberCut.pre_subs``),
    so a member that runs on past the shoulder keeps only what stands beside
    the mortise member (a jowl standing beside the plate, TRADA Fig 5.31).
    The tenon member must reach the face it enters."""
    end = t.end if lay.tenon_at_end else t.start
    if (end - lay.shoulder_plane.point).dot(lay.face_normal) > -core.TOL:
        raise ValueError("NotchAround: the tenon member stops short of the face it "
                         "enters (its end must run past the shoulder)")
    xs = [m.to_local(v).x for v in core.member_body(t).vertices]
    jw = core.jowl_solid(t)
    if jw is not None:
        xs += [m.to_local(v).x for v in jw.vertices]
    x0, x1 = max(0.0, min(xs) - 1.0), min(m.length, max(xs) + 1.0)
    if x1 - x0 < core.TOL:
        raise ValueError("NotchAround: the tenon member does not reach along the "
                         "mortise member")
    return core.clipped_prism(m.start, m.x, m.y, m.z,
                              core.rect_corners(0.0, 0.0, m.width, m.height),
                              core.Plane(m.start + m.x * x0, m.x),
                              core.Plane(m.start + m.x * x1, m.x))


class MortiseTenon(JointType):
    NAME = "MortiseTenon"
    LABEL = "Mortise and tenon"
    KINDS = (core.END_SIDE,)
    ROLES = ("tenon", "mortise")
    USES = ("Tradition", "Through", "Thickness", "TenonWidth", "TenonLength",
            "ThicknessOffset", "TenonFace", "TenonAlign", "WidthOffset",
            "ShoulderDepth", "MortiseClearance", "NotchAround", "Pegs",
            "PegDiameter", "PegDistance", "DrawboreOffset", "PlainPinned")

    def layout(self, a, b, p, conn):
        trad = traditions.of(p)
        lay = core.joint_layout(a, b, params(p), trad)
        ct, cm = lay.tenon_cut(), lay.mortise_cut()
        # far end of the tenon, for peg relish: blind end or the far face
        end_plane = core.Plane(lay.shoulder_point + lay.tenon_dir * lay.tenon_length,
                               lay.face_normal)
        mt, mr, tt, tr, pegs, info = drawbore_pegs(a, b, lay, p, end_plane, trad)
        cm.subs += mt
        cm.regions += mr
        ct.subs += tt
        ct.regions += tr
        ct.cut_noun = "peg hole"
        for w in info.get("warnings", []):
            ct.warnings.append(w)
            cm.warnings.append(w)
        notch = None
        if p.get("NotchAround"):
            notch = notch_around(a, b, lay)
            ct.end, ct.end_plane = None, None
            ct.pre_subs.append(notch)
            ct.regions.append(notch)
            ct.cut_noun = "notch"
        res = tenon_results(lay)
        res["Drying"] = info.get("drying", "") or drying_note(trad, None, 0.0)[0]
        summary = ("Tenon %.1f x %.1f x %.1f mm, %s end, face %s, %.1f deg off square"
                   % (lay.thickness, lay.tenon_width, lay.tenon_length,
                      res["TenonEnd"], lay.face_name, res["EntryAngle"]))
        if not lay.through and lay.clearance:
            summary += ", %.1f mm clearance" % lay.clearance
        if pegs:
            summary += ("; %d peg(s) %.1f mm, %.1f mm from the face, drawbore %.1f mm"
                        % (len(pegs), info["diameter"], info["distance"], info["offset"]))
        if notch is not None:
            summary += "; tenon member notched around the mortise member"
            res["Variant"] = "notched around (post head)"
        return JointResult(self.NAME, conn.kind if conn else "", (ct, cm), loose=pegs,
                           display=[lay.tenon], summary=summary, results=res,
                           warnings=list(lay.warnings) + info.get("warnings", []),
                           expected={"tenon": lay.expected_tenon_volume,
                                     "void": lay.expected_void,
                                     "clearance": lay.clearance_volume,
                                     "pegs": info, "notch": notch},
                           detail=lay)
