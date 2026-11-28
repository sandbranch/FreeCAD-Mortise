"""Halved scarfs: face-halved and bladed, edge-halved with bridled
abutments, and the plain (side-) halved scarf.

TRADA, Green oak in construction, p50 Figs 5.29b and 5.30 (also Fig 5.33,
the glossary's "halved joint" p177): the timber is simply divided along
the face (upper surface) or the side; the two bending scarfs in common
modern use are the edge-halved scarf with bridled abutments and the
face-halved and bladed scarf, the latter stiffer because each piece keeps
its full depth; both rely on pegs. The book gives no lengths or blade
sizes, so those come from the tradition (placeholder values, marked
chosen; the length is Sobon's 4 x depth for the halved and bladed scarf).

Tile: frame (C, d, k, v) with C the splice centre on the common axis, d
from the first member towards the second, k the halving normal (the
member's y when ScarfPlane is Width: face-halved, the cut seen on the
top; z when Height: edge-halved, seen on the side) and v across. Over the
splice x in [-L/2, L/2] the first member keeps one half of k, the second
the other. Each tip ends at the other member's abutment (x = +-L/2).

- Bladed: each tip carries a thin blade, length BladeLength, that runs on
  past the abutment into a matching slot in the other member's full
  section.
- Bridled: each abutment carries a thin tongue that runs back into the
  splice, inside the other member's half; that member's tip is slotted
  (forked) over it.
- Plain: neither.

Blades and tongues are thin along the member's y: for the face-halved
scarf the blade is centred in the half it belongs to and runs the full
depth (its slot shows on the top and bottom faces, as in Fig 5.30b); for
the edge-halved scarf the tongue is centred in the width and runs the
half's depth. Pegs go square to the halving plane through both halves.
"""

from .. import core, traditions
from .base import JointResult, JointType, auto
from .scarf import _match

TOOL = 1.0


class HalvedScarf(JointType):
    NAME = "HalvedScarf"
    LABEL = "Halved scarf (bladed / bridled)"
    KINDS = (core.COLLINEAR,)
    ROLES = ("first", "second")
    USES = ("Tradition", "ScarfPlane", "ScarfEnds", "ScarfLength", "BladeLength",
            "BladeThickness", "ScarfOffset", "ScarfFlip", "Pegs", "PegDiameter")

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
        plane = p["ScarfPlane"]
        face_halved = plane == "Width"
        if face_halved:
            k, hk, v, hv = a.y, a.width, a.z, a.height
        else:
            k, hk, v, hv = a.z, a.height, a.y, a.width
        ends = p["ScarfEnds"]
        if ends == "Auto":
            ends = trad.get("halved_scarf_ends", plane=plane)
        L = auto(p["ScarfLength"], trad.get("halved_scarf_length", depth=a.height))
        if L <= core.TOL:
            raise ValueError("scarf length must be positive")
        bl = bt = 0.0
        if ends != "Plain":
            bl = auto(p["BladeLength"], trad.get("blade_length", depth=a.height))
            room = hk / 2 if face_halved else hv
            bt = auto(p["BladeThickness"], trad.get("blade_thickness", half=room))
            if bt >= room - core.TOL:
                raise ValueError("%s %.1f mm thick leaves nothing beside it (%.1f "
                                 "available)" % ("blade" if ends == "Bladed" else "tongue",
                                                 bt, room))
            if ends == "Bridled" and bl >= L - core.TOL:
                raise ValueError("tongues %.1f mm long do not fit in a %.1f mm splice"
                                 % (bl, L))
        f = core.Frame(c, d, k, v)
        flip = bool(p["ScarfFlip"])
        ka = (0.0, hk / 2) if flip else (-hk / 2, 0.0)
        kb = (-hk / 2, 0.0) if flip else (0.0, hk / 2)
        x0, x1 = -L / 2, L / 2
        half_a = f.box(x0, x1, ka[0], ka[1], -hv / 2, hv / 2)
        half_b = f.box(x0, x1, kb[0], kb[1], -hv / 2, hv / 2)

        def thin(kr):
            """(k range, v range) of a blade or tongue living in half kr."""
            if face_halved:
                kc = (kr[0] + kr[1]) / 2
                return (kc - bt / 2, kc + bt / 2), (-hv / 2, hv / 2)
            return kr, (-bt / 2, bt / 2)

        def grow(rng, lo_open, hi_open):
            return (rng[0] - (TOOL if lo_open else 0.0), rng[1] + (TOOL if hi_open else 0.0))

        def open_k(kr, in_zone):
            """Which k faces of a slot in half-range kr are open: member faces
            always; the halving plane only inside the splice (partner side)."""
            lo_open = abs(kr[0] + hk / 2) < core.TOL or (in_zone and abs(kr[0]) < core.TOL)
            hi_open = abs(kr[1] - hk / 2) < core.TOL or (in_zone and abs(kr[1]) < core.TOL)
            return lo_open, hi_open

        adds_a, adds_b = [half_a], [half_b]
        subs_a, subs_b, reg_a, reg_b = [], [], [], []
        extra_a, extra_b = [], []    # blades/tongues each member adds
        if ends == "Bladed":
            # a's blade past b's abutment (x1), in a's half; b's past x0
            kr, vr = thin(ka)
            blade_a = f.box(x1, x1 + bl, kr[0], kr[1], vr[0], vr[1])
            kr2, vr2 = thin(kb)
            blade_b = f.box(x0 - bl, x0, kr2[0], kr2[1], vr2[0], vr2[1])
            adds_a.append(blade_a)
            adds_b.append(blade_b)
            extra_a, extra_b = [blade_a], [blade_b]
            for blade, kr_, vr_, subs, regs, xs in (
                    (blade_b, kr2, vr2, subs_a, reg_a, (x0 - bl, x0 + TOOL)),
                    (blade_a, kr, vr, subs_b, reg_b, (x1 - TOOL, x1 + bl))):
                ko = open_k(kr_, False) if not face_halved else (False, False)
                kk = grow(kr_, *ko)
                vv = grow(vr_, True, True) if face_halved else vr_
                subs.append(f.box(xs[0], xs[1], kk[0], kk[1], vv[0], vv[1]))
                regs.append(blade)
        elif ends == "Bridled":
            # b's tongue at b's abutment (x1) inside a's half; a's at x0
            kr, vr = thin(ka)
            tongue_b = f.box(x1 - bl, x1, kr[0], kr[1], vr[0], vr[1])
            kr2, vr2 = thin(kb)
            tongue_a = f.box(x0, x0 + bl, kr2[0], kr2[1], vr2[0], vr2[1])
            adds_b.append(tongue_b)
            adds_a.append(tongue_a)
            extra_a, extra_b = [tongue_a], [tongue_b]
            for tongue, kr_, vr_, subs, regs, xs in (
                    (tongue_b, kr, vr, subs_a, reg_a, (x1 - bl, x1 + TOOL)),
                    (tongue_a, kr2, vr2, subs_b, reg_b, (x0 - TOOL, x0 + bl))):
                if face_halved:
                    kk, vv = kr_, grow(vr_, True, True)
                else:
                    kk, vv = grow(kr_, *open_k(kr_, True)), vr_
                subs.append(f.box(xs[0], xs[1], kk[0], kk[1], vv[0], vv[1]))
                regs.append(tongue)
        elif ends != "Plain":
            raise ValueError("unknown scarf ends %r" % ends)

        plane_a = core.Plane(c - d * (L / 2), d)
        plane_b = core.Plane(c + d * (L / 2), d)
        far_a = a.start + a.x * (0.0 if conn.a_end else a.length)
        far_b = b.start if conn.b_end else b.end
        reach = bl if ends == "Bladed" else 0.0
        if (plane_a.point - far_a).dot(d) < reach + core.TOL:
            raise ValueError("the splice (%.1f mm long%s) swallows the whole first member"
                             % (L, " with blades" if reach else ""))
        if (far_b - plane_b.point).dot(d) < reach + core.TOL:
            raise ValueError("the splice (%.1f mm long%s) swallows the whole second member"
                             % (L, " with blades" if reach else ""))
        ca = core.MemberCut(end=conn.a_end, end_plane=plane_a, adds=adds_a, subs=subs_a,
                            regions=[half_b] + reg_a, intrusions=[half_b] + extra_b,
                            add_noun="scarf", cut_noun="scarf")
        cb = core.MemberCut(end=conn.b_end, end_plane=plane_b, adds=adds_b, subs=subs_b,
                            regions=[half_a] + reg_b, intrusions=[half_a] + extra_a,
                            add_noun="scarf", cut_noun="scarf")

        pegs, warns = [], []
        n_pegs = int(p["Pegs"])
        dia = auto(p["PegDiameter"], trad.get("scarf_peg_diameter", width=hv))
        r = dia / 2
        edge_min = trad.get("peg_edge_min", diameter=dia)
        for i in range(n_pegs):
            x = L * ((i + 1.0) / (n_pegs + 1.0) - 0.5)
            end_dist = L / 2 - abs(x) - r
            if end_dist < core.TOL or 2 * r >= hv:
                raise ValueError("%d pegs of %.1f mm do not fit in the splice"
                                 % (n_pegs, dia))
            if edge_min is not None and end_dist < edge_min - core.TOL:
                msg = ("peg edge distance to the scarf tip %.1f mm is under %.1f "
                       "(one peg diameter)" % (end_dist, edge_min))
                if msg not in warns:
                    warns.append(msg)
            tool = core.Cyl(f.pt(x, -hk / 2 - TOOL, 0), f.pt(x, hk / 2 + TOOL, 0), r)
            ca.subs.append(tool)
            cb.subs.append(tool)
            pegs.append(core.Cyl(f.pt(x, -hk / 2, 0), f.pt(x, hk / 2, 0), r))
        sp_min = trad.get("peg_spacing_min", diameter=dia)
        if n_pegs > 1 and L / (n_pegs + 1) < sp_min - core.TOL:
            warns.append("pegs are %.1f mm apart, under %g x their diameter"
                         % (L / (n_pegs + 1), sp_min / dia))
        if edge_min is not None and n_pegs and hv / 2 - r < edge_min - core.TOL:
            warns.append("peg edge distance to the member faces %.1f mm is under %.1f"
                         % (hv / 2 - r, edge_min))
        ca.warnings, cb.warnings = list(warns), list(warns)
        name = {"Bladed": "%s-halved and bladed scarf",
                "Bridled": "%s-halved scarf with bridled abutments",
                "Plain": "%s-halved scarf"}[ends] % ("face" if face_halved else "edge")
        sh = trad.get("cross_grain_shrinkage")
        drying = ("section shrinks about %.1f x %.1f mm drying (%.0f %%); pegs take "
                  "the load" % (sh * a.width, sh * a.height, 100 * sh)) if sh else ""
        summary = ("%s, %.1f mm long%s%s"
                   % (name[0].upper() + name[1:], L,
                      ", %s %.1f x %.1f mm" % ("blades" if ends == "Bladed" else "tongues",
                                               bl, bt) if ends != "Plain" else "",
                      ", %d peg(s) %.1f mm" % (n_pegs, dia) if n_pegs else ""))
        thin_area = 0.0
        if ends != "Plain":
            thin_area = bt * (hv if face_halved else hk / 2)
        return JointResult(self.NAME, conn.kind, (ca, cb), loose=pegs,
                           display=[half_a, half_b] + extra_a + extra_b, summary=summary,
                           results={"Variant": name, "Drying": drying}, warnings=warns,
                           expected={"half": hv * L * hk / 2, "length": L, "ends": ends,
                                     "blade": bl * thin_area, "blade_length": bl,
                                     "blade_thickness": bt,
                                     "peg": core.math.pi * r * r * hk if n_pegs else 0.0,
                                     "pegs": n_pegs, "face_halved": face_halved},
                           detail={"frame": f, "centre": c, "length": L,
                                   "halves": (half_a, half_b)})
