"""Bridle scarf: a tongue on one member's end in a fork (slot) on the other's.

TRADA, Green oak in construction, p50 Fig 5.29a: at a point of low bending
stress (near a brace support) a scarf carries mainly shear, which the
bridle scarf (or the simple side-halved scarf) resists; Fig 5.33 shows one
in a wall plate. Glossary p173: in a bridle joint a slot cut in the end of
one member fits over part of the other. The figure draws the tongue the
full depth of the member, a third or so of its width, with splayed
abutments and pegs across the cheeks; the book gives no dimensions, so
length, tongue thickness and splay come from the tradition (chosen).

Tile: affine frame (C, d, k, e3) with C the splice centre on the common
axis, d from the first member towards the second, k across the slot (the
tongue's thickness direction) and e3 = v + d / n, where v is the other
section axis and the abutments lean 1 in n off square (the splay seen on
the side when ScarfPlane is Height, on the top when Width). The
abutments are the planes x = -L/2 and x = +L/2; they lean because e3
does. Over the splice the first member keeps the tongue |k| <= T/2, the
second the two cheeks |k| >= T/2 (ScarfFlip swaps), so the splice is
filled exactly once and no cutting tool is needed except the peg holes.
"""

import math

from .. import core, traditions
from .base import JointResult, JointType, auto
from .scarf import _match

TOOL = 1.0


class BridleScarf(JointType):
    NAME = "BridleScarf"
    LABEL = "Bridle scarf"
    KINDS = (core.COLLINEAR,)
    ROLES = ("first", "second")
    USES = ("Tradition", "ScarfPlane", "ScarfLength", "BladeThickness", "AbutmentSlope",
            "SquareAbutments", "ScarfOffset", "ScarfFlip", "Pegs", "PegDiameter")

    def layout(self, a, b, p, conn):
        if conn.kind != core.COLLINEAR:
            raise ValueError("a scarf joins two collinear members end to end "
                             "(these are %s)" % core.KIND_LABELS[conn.kind])
        _match(a, b)
        trad = traditions.of(p)
        d = a.x if conn.a_end else -a.x
        face_a = a.start + a.x * (a.length if conn.a_end else 0.0)
        face_b = b.end if conn.b_end else b.start
        c = (face_a + face_b) / 2 + d * float(p["ScarfOffset"])
        # Height: the splay is seen on the side, the slot runs through the
        # depth and is open top and bottom (Fig 5.29a)
        if p["ScarfPlane"] == "Height":
            k, hk, v, hv = a.y, a.width, a.z, a.height
        else:
            k, hk, v, hv = a.z, a.height, a.y, a.width
        L = auto(p["ScarfLength"], trad.get("bridle_scarf_length", depth=a.height))
        T = auto(p["BladeThickness"], trad.get("bridle_tongue_thickness", width=hk))
        if L <= core.TOL:
            raise ValueError("scarf length must be positive")
        if T >= hk - 2 * core.TOL or T <= core.TOL:
            raise ValueError("tongue %.1f mm thick leaves no cheeks in the %.1f mm member"
                             % (T, hk))
        if p["SquareAbutments"]:
            slope = math.inf
        else:
            slope = float(p["AbutmentSlope"]) or trad.get("bridle_abutment_slope")
            if slope <= 0:
                raise ValueError("abutment slope must be positive (1 in n)")
        lean = 0.0 if math.isinf(slope) else 1.0 / slope
        if hv * lean >= L - core.TOL:
            raise ValueError("abutments leaning 1 in %g over %.1f mm cross inside a "
                             "%.1f mm splice" % (slope, hv, L))
        e3 = v + d * lean
        f = core.Frame(c, d, k, e3)
        flip = bool(p["ScarfFlip"])
        x0, x1 = -L / 2, L / 2
        tongue = f.box(x0, x1, -T / 2, T / 2, -hv / 2, hv / 2)
        cheeks = [f.box(x0, x1, -hk / 2, -T / 2, -hv / 2, hv / 2),
                  f.box(x0, x1, T / 2, hk / 2, -hv / 2, hv / 2)]
        n = (d - v * lean).normalized()
        plane_a = core.Plane(c - d * (L / 2), n)
        plane_b = core.Plane(c + d * (L / 2), n)
        adds_a, adds_b = ([tongue], cheeks) if not flip else (cheeks, [tongue])
        far_a = a.start + a.x * (0.0 if conn.a_end else a.length)
        far_b = b.start if conn.b_end else b.end
        reach = hv * lean / 2
        if (plane_a.point - far_a).dot(d) < reach + core.TOL:
            raise ValueError("the splice (%.1f mm long) swallows the whole first member" % L)
        if (far_b - plane_b.point).dot(d) < reach + core.TOL:
            raise ValueError("the splice (%.1f mm long) swallows the whole second member" % L)
        ca = core.MemberCut(end=conn.a_end, end_plane=plane_a, adds=list(adds_a),
                            regions=list(adds_b), intrusions=list(adds_b),
                            add_noun="scarf", cut_noun="scarf")
        cb = core.MemberCut(end=conn.b_end, end_plane=plane_b, adds=list(adds_b),
                            regions=list(adds_a), intrusions=list(adds_a),
                            add_noun="scarf", cut_noun="scarf")
        pegs, warns = [], []
        n_pegs = int(p["Pegs"])
        dia = auto(p["PegDiameter"], trad.get("scarf_peg_diameter", width=hv))
        r = dia / 2
        edge_min = trad.get("peg_edge_min", diameter=dia)
        cos = 1.0 / math.sqrt(1.0 + lean * lean)
        for i in range(n_pegs):
            x = L * ((i + 1.0) / (n_pegs + 1.0) - 0.5)
            # staggered across the depth as in Fig 5.29a (chosen: +-hv/6)
            cc = 0.0 if n_pegs == 1 else (hv / 6 if i % 2 == 0 else -hv / 6)
            end_dist = (L / 2 - abs(x)) * cos - r
            if end_dist < core.TOL or 2 * r >= hv / 2:
                raise ValueError("%d pegs of %.1f mm do not fit in the splice" % (n_pegs, dia))
            if edge_min is not None and end_dist < edge_min - core.TOL:
                msg = ("peg edge distance to an abutment %.1f mm is under %.1f "
                       "(one peg diameter)" % (end_dist, edge_min))
                if msg not in warns:
                    warns.append(msg)
            if edge_min is not None and hv / 2 - abs(cc) - r < edge_min - core.TOL:
                msg = ("peg edge distance to the member faces %.1f mm is under %.1f"
                       % (hv / 2 - abs(cc) - r, edge_min))
                if msg not in warns:
                    warns.append(msg)
            tool = core.Cyl(f.pt(x, -hk / 2 - TOOL, cc), f.pt(x, hk / 2 + TOOL, cc), r)
            ca.subs.append(tool)
            cb.subs.append(tool)
            pegs.append(core.Cyl(f.pt(x, -hk / 2, cc), f.pt(x, hk / 2, cc), r))
        sp_min = trad.get("peg_spacing_min", diameter=dia)
        if n_pegs > 1 and sp_min is not None and L / (n_pegs + 1) < sp_min - core.TOL:
            warns.append("pegs are %.1f mm apart along the splice, under %g x their "
                         "diameter" % (L / (n_pegs + 1), sp_min / dia))
        ca.cut_noun = cb.cut_noun = "scarf"
        ca.warnings, cb.warnings = list(warns), list(warns)
        sh = trad.get("cross_grain_shrinkage")
        drying = ("section shrinks about %.1f x %.1f mm drying (%.0f %%); the tongue "
                  "and cheeks shrink together across the slot, the pegs hold the joint"
                  % (sh * a.width, sh * a.height, 100 * sh)) if sh else ""
        angle = 0.0 if lean == 0 else math.degrees(math.atan(lean))
        summary = ("Bridle scarf %.1f mm long, tongue %.1f of %.1f, abutments %s%s"
                   % (L, T, hk, "square" if lean == 0 else
                      "splayed 1 in %g (%.1f deg)" % (slope, angle),
                      ", %d peg(s) %.1f mm" % (n_pegs, dia) if n_pegs else ""))
        return JointResult(self.NAME, conn.kind, (ca, cb), loose=pegs,
                           display=[tongue] + cheeks, summary=summary,
                           results={"Variant": "bridle scarf", "Drying": drying},
                           warnings=warns,
                           expected={"tongue": T * hv * L, "cheeks": (hk - T) * hv * L,
                                     "length": L, "thickness": T, "lean": lean,
                                     "peg": math.pi * r * r * hk if n_pegs else 0.0,
                                     "pegs": n_pegs, "first_has_tongue": not flip},
                           detail={"frame": f, "centre": c, "length": L, "normal": n})
