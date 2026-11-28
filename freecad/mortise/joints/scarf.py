"""Splayed scarf with square butts, optionally pinned: splices two
collinear members of the same section end to end.

Sobon (Historic American Timber Joinery, NCPTT 2004, pp. 46-50): the plain
splayed scarf is "a pair of complementary straight sloping cuts"; stopping
the slope "before it feathers out to nothing" leaves square abutments,
"typically 1 1/2 in. or 2 in.", which take axial compression, while "pins
provide tensile and torsion resistance" (his Fig. 7: four pins).

Tile: frame (C, d, k, w) with C the splice centre on the common axis, d
the axis direction from the first member towards the second, k the depth
direction (the member's z for ScarfPlane = Height, y for Width) and w
across. In (along d, along k) the two halves are complementary
quadrilaterals over [-L/2, L/2] x [-h/2, h/2], meeting on the splay from
(-L/2, h/2 - butt) to (L/2, -h/2 + butt); each is swept across the width.
Each half is one convex hexahedron added to its member, whose body stops
at the near end of the splice. Both halves have volume w L h / 2.
Pins go through the depth (along k), so they cross the splay.
"""

from .. import core, traditions
from .base import JointResult, JointType, auto

TOOL = 1.0


def _match(a, b):
    """B's section must coincide with A's (axes parallel, same sizes)."""
    for ax, size in ((a.y, a.width), (a.z, a.height)):
        ok = any(abs(abs(ax.dot(bx)) - 1) < 1e-6 and abs(size - bs) < 1e-6
                 for bx, bs in ((b.y, b.width), (b.z, b.height)))
        if not ok:
            raise ValueError("a scarf needs two members of the same section, lined "
                             "up (first %.1f x %.1f, second %.1f x %.1f, roll %s)"
                             % (a.width, a.height, b.width, b.height,
                                "differs" if abs(abs(a.y.dot(b.y)) - 1) > 1e-6
                                and abs(a.y.dot(b.y)) > 1e-6 else "matches"))


class Scarf(JointType):
    NAME = "Scarf"
    LABEL = "Splayed scarf"
    KINDS = (core.COLLINEAR,)
    ROLES = ("first", "second")
    USES = ("Tradition", "ScarfLength", "ButtDepth", "ScarfOffset", "ScarfPlane", "ScarfFlip",
            "Pegs", "PegDiameter")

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
        if p["ScarfPlane"] == "Width":
            k, h, w, wv = a.y, a.width, a.height, a.z
        else:
            k, h, w, wv = a.z, a.height, a.width, a.y
        L = auto(p["ScarfLength"], trad.get("scarf_length", depth=h))
        butt = auto(p["ButtDepth"], trad.get("scarf_butt", depth=h))
        if butt * 2 >= h - core.TOL:
            raise ValueError("butts of %.1f mm leave no splay in a %.1f mm deep "
                             "member" % (butt, h))
        if L <= core.TOL:
            raise ValueError("scarf length must be positive")
        f = core.Frame(c, d, k, wv)
        lower = ((-L / 2, -h / 2), (L / 2, -h / 2), (L / 2, -h / 2 + butt),
                 (-L / 2, h / 2 - butt))
        upper = ((-L / 2, h / 2 - butt), (L / 2, -h / 2 + butt), (L / 2, h / 2),
                 (-L / 2, h / 2))
        qa, qb = (upper, lower) if p["ScarfFlip"] else (lower, upper)
        pa, pb = f.prism(qa, -w / 2, w / 2), f.prism(qb, -w / 2, w / 2)
        plane_a = core.Plane(c - d * (L / 2), d)
        plane_b = core.Plane(c + d * (L / 2), d)
        # each member must keep a body behind the splice
        far_a = a.start + a.x * (0.0 if conn.a_end else a.length)
        far_b = b.start if conn.b_end else b.end
        if (plane_a.point - far_a).dot(d) < core.TOL:
            raise ValueError("the splice (%.1f mm long) swallows the whole first "
                             "member" % L)
        if (far_b - plane_b.point).dot(d) < core.TOL:
            raise ValueError("the splice (%.1f mm long) swallows the whole second "
                             "member" % L)
        ca = core.MemberCut(end=conn.a_end, end_plane=plane_a, adds=[pa], regions=[pb],
                            intrusions=[pb], add_noun="scarf", cut_noun="scarf")
        cb = core.MemberCut(end=conn.b_end, end_plane=plane_b, adds=[pb], regions=[pa],
                            intrusions=[pa], add_noun="scarf", cut_noun="scarf")
        pegs = []
        n_pegs = int(p["Pegs"])
        dia = auto(p["PegDiameter"], trad.get("scarf_peg_diameter", width=w))
        r = dia / 2
        for i in range(n_pegs):
            x = L * ((i + 1.0) / (n_pegs + 1.0) - 0.5)
            if abs(x) + r > L / 2 - core.TOL or 2 * r >= w:
                raise ValueError("%d pegs of %.1f mm do not fit in the splice"
                                 % (n_pegs, dia))
            tool = core.Cyl(f.pt(x, -h / 2 - TOOL, 0), f.pt(x, h / 2 + TOOL, 0), r)
            peg = core.Cyl(f.pt(x, -h / 2, 0), f.pt(x, h / 2, 0), r)
            for cut in (ca, cb):
                cut.subs.append(tool)
            pegs.append(peg)
        if n_pegs > 1 and (L / (n_pegs + 1)) < 2.5 * dia:
            warn = "pegs are %.1f mm apart, under 2.5 x their diameter" % (L / (n_pegs + 1))
            ca.warnings.append(warn)
            cb.warnings.append(warn)
        summary = ("Splayed scarf %.1f mm long, butts %.1f mm, splay 1 in %.1f, seen on "
                   "the member's %s%s" % (L, butt, L / (h - 2 * butt),
                                           "side" if p["ScarfPlane"] != "Width" else "top",
                                           ", %d peg(s) %.1f mm" % (n_pegs, dia)
                                           if n_pegs else ""))
        return JointResult(self.NAME, conn.kind, (ca, cb), loose=pegs,
                           display=[pa, pb], summary=summary,
                           warnings=list(ca.warnings),
                           expected={"half": w * L * h / 2, "length": L, "butt": butt,
                                     "peg": core.math.pi * r * r * h if n_pegs else 0.0,
                                     "pegs": n_pegs},
                           detail={"frame": f, "centre": c, "length": L})
