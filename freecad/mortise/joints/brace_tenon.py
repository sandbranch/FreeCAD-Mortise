"""Brace tenon: an angled brace tenoned into the side of a post or beam,
the brace lying in the plane of the frame (pathway step 4's simplest case).

TRADA, Green oak in construction, p48 Fig 5.23 (and p55 Fig 5.42b):
the conventional brace joint is a mortise and tenon variant. In the
figure the tenon's end is cut parallel to the post face and the tenon edge
on the brace's acute side is cut square to the face instead of running on
at the brace angle, so the mortise ends square on that side and follows
the brace slope on the other; two pegs. The tenon keeps the full depth of
the brace (shoulders on the cheeks only).

Tile: in the plane of the frame, coordinates (nu, mu): nu is the normal
depth into the mortise member from the face it enters, mu runs along the
face, both from where the brace axis meets the face; omega (frame normal
w = brace axis x post axis) is across the frame. The brace's two edges
cross the face at mu_lo and mu_hi. Going deeper, the brace slope moves
an edge line by k = (tdir . u) / cos per unit depth. The edge on the side
the brace leans towards is cut square (its mu stays), the other follows
the slope, so the tenon is the quadrilateral

    (0, mu_lo), (0, mu_hi), (L, hi(L)), (L, lo(L))
    lo(nu) = mu_lo + max(k, 0) nu,   hi(nu) = mu_hi + min(k, 0) nu

swept across the thickness T in omega: one convex hexahedron. The mortise
is the same tile run deeper by the clearance; the cutting tool also runs
1 mm out of the face. A square entry gives a plain full-depth tenon.

Pegs go across the cheeks (along w), at normal depth PegDistance from the
face, spread along the face within the tenon; the hole in the tenon is
drawbored the offset nearer the face.
"""

import math

from .. import core, traditions
from .base import JointResult, JointType, auto, through_peg
from .mortise_tenon import drying_note, peg_setup

TOOL = 1.0


class BraceTenon(JointType):
    NAME = "BraceTenon"
    LABEL = "Brace tenon (angled)"
    KINDS = (core.END_SIDE,)
    ROLES = ("brace", "mortise")
    USES = ("Tradition", "Thickness", "ThicknessOffset", "TenonDepth",
            "MortiseClearance", "Pegs", "PegDiameter", "PegDistance",
            "DrawboreOffset", "PlainPinned")

    def layout(self, a, b, p, conn):
        trad = traditions.of(p)
        t1, t2 = core._closest_params(a.start, a.x, b.start, b.x)
        at_end = t1 > a.length / 2
        tdir = a.x if at_end else -a.x
        q = b.start + b.x * t2
        faces = [(b.y, b.width / 2, "+y"), (-b.y, b.width / 2, "-y"),
                 (b.z, b.height / 2, "+z"), (-b.z, b.height / 2, "-z")]
        n, half, fname = max(faces, key=lambda f: f[0].dot(-tdir))
        cos = -tdir.dot(n)
        if cos < core.MIN_COS:
            raise ValueError("brace meets the member too obliquely (%.0f deg off square)"
                             % math.degrees(math.acos(max(-1.0, min(1.0, cos)))))
        w = a.x.cross(b.x).normalized()
        if abs(n.dot(w)) > 1e-6:
            raise ValueError("the brace does not lie in a plane square to the face it "
                             "enters (brace out of the frame plane, or member rolled)")
        if abs(abs(a.y.dot(w)) - 1) < 1e-6:
            tax, t_size, dax, depth = a.y, a.width, a.z, a.height
        elif abs(abs(a.z.dot(w)) - 1) < 1e-6:
            tax, t_size, dax, depth = a.z, a.height, a.y, a.width
        else:
            raise ValueError("the brace is rolled: one of its faces must lie in the "
                             "plane of the frame")
        u = w.cross(n)
        face = core.Plane(q + n * half, n)
        s = a.start + tdir * core._line_plane(a.start, tdir, face)   # axis on the face
        depth_total = 2 * half

        T = p["Thickness"] or trad.get("tenon_thickness", width=t_size)
        oy = float(p["ThicknessOffset"])
        if abs(oy) + T / 2 > t_size / 2 + core.TOL:
            raise ValueError("tenon thickness %.1f with offset %.1f leaves the %.1f "
                             "thick brace" % (T, oy, t_size))
        oc = oy * tax.dot(w)               # offset measured along w
        om0, om1 = oc - T / 2, oc + T / 2

        # where the brace's edges cross the face, along u
        dn, du = dax.dot(-n), dax.dot(u)
        tu = tdir.dot(u)
        mus = []
        for sgn in (-1.0, 1.0):
            lam = -sgn * depth / 2 * dn / cos
            mus.append(sgn * depth / 2 * du + lam * tu)
        mu_lo, mu_hi = min(mus), max(mus)
        k = tu / cos

        def lo(nu):
            return mu_lo + max(k, 0.0) * nu

        def hi(nu):
            return mu_hi + min(k, 0.0) * nu

        l_max = (mu_hi - mu_lo) / abs(k) if abs(k) > 1e-12 else math.inf
        clearance = float(p["MortiseClearance"] or trad.get("mortise_clearance"))
        L = p["TenonDepth"]
        if not L:
            L = trad.get("blind_length", available=depth_total, clearance=clearance)
            L = min(L, 0.8 * l_max)
        if L <= core.TOL:
            raise ValueError("no room for a brace tenon")
        if L + clearance > l_max - core.TOL:
            raise ValueError("tenon %.1f deep (+ %.1f clearance) is too deep for a brace "
                             "at this angle: its square-cut and sloping edges meet at "
                             "%.1f" % (L, clearance, l_max))
        if L + clearance >= depth_total - core.TOL:
            raise ValueError("brace tenon (%.1f) plus clearance reaches the far face "
                             "(%.1f deep)" % (L, depth_total))

        f = core.Frame(s, -n, u, w)

        def quad(nu0, nu1):
            return ((nu0, lo(nu0)), (nu0, hi(nu0)), (nu1, hi(nu1)), (nu1, lo(nu1)))

        tenon = f.prism(quad(0.0, L), om0, om1)
        region = f.prism(quad(0.0, L + clearance), om0, om1)
        tool = f.prism(quad(-TOOL, L + clearance), om0, om1)
        out = [v for v in region.vertices if not b.contains(v)]
        if out:
            raise ValueError("brace tenon breaks out of the mortise member "
                             "(%d of 8 corners outside)" % len(out))

        warns = []
        ct = core.MemberCut(end=at_end, end_plane=face, adds=[tenon])
        cm = core.MemberCut(subs=[tool], regions=[region], intrusions=[tenon])
        pegs, centres = [], []
        n_pegs = int(p["Pegs"])
        d = off = dist = 0.0
        if n_pegs > 0:
            d, off = peg_setup(p, trad, T)
            r = d / 2
            dist = auto(p["PegDistance"], trad.get("peg_distance", diameter=d))
            nu_t = dist - off                   # hole in the tenon, drawbored
            span = hi(nu_t) - lo(nu_t)
            if 2 * r * n_pegs > span - core.TOL:
                raise ValueError("%d pegs of %.1f mm do not fit along the %.1f mm of "
                                 "tenon at that depth" % (n_pegs, d, span))
            edge_min = trad.get("peg_edge_min", diameter=d)
            relish_min = trad.get("peg_relish_min", diameter=d)
            sp_min = trad.get("peg_spacing_min", diameter=d)
            if n_pegs > 1 and sp_min is not None \
                    and span / (n_pegs + 1) < sp_min - core.TOL:
                warns.append("pegs %.1f mm apart, under %.1f x their diameter"
                             % (span / (n_pegs + 1), sp_min / d))
            if edge_min is not None and dist - r < edge_min - core.TOL:
                warns.append("peg edge distance to the mortise face %.1f mm is under "
                             "%.1f (one peg diameter)" % (dist - r, edge_min))
            # the four edge lines of the tenon tile, as (point, unit normal
            # pointing into the tenon), for hole clearances
            lines = [((0.0, 0.0), (1.0, 0.0), "the shoulder"),
                     ((L, 0.0), (-1.0, 0.0), "the tenon end")]
            for mu0, slope, inward in ((mu_lo, max(k, 0.0), 1.0), (mu_hi, min(k, 0.0), -1.0)):
                nrm = (-slope * inward, inward)
                ln = math.hypot(*nrm)
                lines.append(((0.0, mu0), (nrm[0] / ln, nrm[1] / ln), "a tenon edge"))
            for i in range(n_pegs):
                mu_t = lo(nu_t) + span * (i + 1.0) / (n_pegs + 1.0)
                for (p0, nrm, what) in lines:
                    dd = (nu_t - p0[0]) * nrm[0] + (mu_t - p0[1]) * nrm[1]
                    if dd < r + core.TOL:
                        raise ValueError("peg hole in the brace tenon breaks into %s "
                                         "(%.1f from the face, drawbore %.1f)"
                                         % (what, dist, off))
                    # the shoulder side of the tenon hole is 3 mm short of
                    # the face distance by design (drawbore); the face
                    # itself is checked in the mortise member above
                    if what == "the tenon end":
                        lim = None if relish_min is None else relish_min - r
                    else:
                        lim = None if what == "the shoulder" else edge_min
                    if lim is not None and dd - r < lim - core.TOL:
                        msg = ("peg relish %.1f mm is less than %.1f" % (dd, relish_min)
                               if what == "the tenon end" else
                               "peg edge distance to %s %.1f mm is under %.1f "
                               "(one peg diameter)" % (what, dd - r, edge_min))
                        if msg not in warns:
                            warns.append(msg)
                c_post = f.pt(dist, mu_t, oc)
                c_ten = f.pt(nu_t, mu_t, oc)
                hole = through_peg(b, c_post, w, r)
                if hole is None:
                    raise ValueError("peg line misses the mortise member")
                htool, hreg, peg, _ = hole
                cm.subs.append(htool)
                cm.regions.append(hreg)
                pegs.append(peg)
                ct.subs.append(core.Cyl(f.pt(nu_t, mu_t, om0 - TOOL),
                                        f.pt(nu_t, mu_t, om1 + TOOL), r))
                ct.regions.append(core.Cyl(f.pt(nu_t, mu_t, om0), f.pt(nu_t, mu_t, om1), r))
                centres.append(c_post)
            ct.cut_noun = "peg hole"
        sh = trad.get("cross_grain_shrinkage")
        note, dwarn = drying_note(trad, dist if n_pegs else None, off, depth, "brace")
        if sh:
            note += ("; a tapering gap up to %.1f mm can open along the %.1f mm "
                     "shoulder (TRADA p55)" % (sh * depth / cos, mu_hi - mu_lo))
        warns += dwarn
        ct.warnings = list(warns)
        cm.warnings = list(warns)
        angle = math.degrees(math.acos(min(1.0, cos)))
        res = {"ActualThickness": T, "ActualTenonWidth": mu_hi - mu_lo,
               "ActualTenonLength": L, "EntryAngle": angle,
               "TenonEnd": "End" if at_end else "Start", "Face": fname,
               "Variant": "square entry" if abs(k) < 1e-9 else "angled",
               "Drying": note}
        summary = ("Brace tenon %.1f thick, %.1f deep into face %s, %.1f along the face, "
                   "brace %.1f deg off square%s"
                   % (T, L, fname, mu_hi - mu_lo, angle,
                      ", acute-side edge cut square" if abs(k) > 1e-9 else ""))
        if clearance:
            summary += ", %.1f mm clearance" % clearance
        if pegs:
            summary += ("; %d peg(s) %.1f mm, %.1f mm from the face, drawbore %.1f mm"
                        % (len(pegs), d, dist, off))
            note = trad.get("peg_line_note") if len(pegs) >= 3 else None
            if note:
                summary += "; " + note
        return JointResult(self.NAME, conn.kind if conn else "", (ct, cm), loose=pegs,
                           display=[tenon], summary=summary, results=res,
                           warnings=warns,
                           expected={"tenon": tenon.volume(), "void": region.volume(),
                                     "clearance": region.volume() - tenon.volume(),
                                     "pegs": {"diameter": d, "distance": dist,
                                              "offset": off, "centres": centres},
                                     "l_max": l_max, "k": k},
                           detail={"frame": f, "mu": (mu_lo, mu_hi), "k": k, "L": L,
                                   "thickness": T, "omega": (om0, om1), "w": w, "u": u,
                                   "n": n, "face": face, "tenon_at_end": at_end,
                                   "tenon_dir": tdir, "cos": cos})
