"""Compound brace: a brace tenoned (and optionally housed) into a face of a
post, plate or rafter at any angle, also out of the plane square to that
face (pathway step 4): a dragon or corner brace skewed in plan, a wind
brace in a roof plane entering an upright purlin.

Source and what is chosen
    TRADA, Green oak in construction, p48 Fig 5.23: the brace tenon's end is
    parallel to the face, the edge on the acute side is cut square to the
    face instead of running on at the brace angle, full brace depth. The
    book shows only braces in the plane of the frame; how that rule carries
    over to a brace out of that plane is our generalisation, chosen so the
    in-plane case is exactly Fig 5.23 (and exactly ``BraceTenon``):

    - Edges (the brace's two faces across its depth): each either follows
      the brace or is cut square to the face, whichever keeps the tenon
      inside the shoulder footprint (Fig 5.23's acute-side rule, applied
      per edge).
    - Cheeks: cut square to the face, ``Thickness`` apart measured in the
      face, so the mortise is an ordinary slot with walls square to the face
      however the brace is skewed. In the plane of the frame the cheeks are
      the brace's own faces, as in Fig 5.23.
    - Housing (``ShoulderDepth``): the whole brace section is let in that
      deep, by the same rule (sides follow the brace or are cut square,
      whichever stays inside the footprint on the face).

    Consequence, checked in the tests: every section of the joint parallel
    to the face lies inside the one above it, so the brace can be pushed in
    (and pulled out) square to the face, the way a post is dropped onto its
    braces when a frame is reared. compas_wood (Vestartas) treats such a
    connection as a "side-to-end" tile mapped into the connection zone; here
    the tile is written once in the face frame (nu normal depth, mu along
    the receiving member, omega across it) and each side is a half-plane
    whose offset changes linearly with depth, so the joint stays one convex
    hexahedron for the housing and one for the tenon at any angle.

Pegs run square into the receiving member's side (along omega, across the
receiving member and parallel to the face), spread along the receiving
member, at normal depth ``PegDistance``; the tenon hole is drawbored the
offset nearer the face.
"""

import math

from .. import core, traditions
from .base import JointResult, JointType, auto, through_peg
from .mortise_tenon import drying_note, peg_setup

TOOL = 1.0


class _Side:
    """Half-plane of the joint section in face coordinates at normal depth
    nu: a * mu + b * omega <= c0 - slope * nu."""

    def __init__(self, a, b, c0, slope, what):
        self.a, self.b, self.c0, self.slope, self.what = a, b, c0, slope, what

    def c(self, nu):
        return self.c0 - self.slope * nu


def _meet(s1, s2, nu):
    det = s1.a * s2.b - s1.b * s2.a
    c1, c2 = s1.c(nu), s2.c(nu)
    return ((c1 * s2.b - s1.b * c2) / det, (s1.a * c2 - c1 * s2.a) / det)


def _section(sides, nu):
    """Corners (mu, omega) of the parallelogram the four sides (in cyclic
    order) bound at depth nu."""
    return [_meet(sides[k], sides[(k + 1) % 4], nu) for k in range(4)]


def _brace_side(m, h, n, u, w, what, square=False):
    """Side of the brace face with outward normal m at distance h from the
    axis point on the face: follows the brace or is cut square to the face,
    whichever is the tighter (Fig 5.23). square=True: always square."""
    g = -m.dot(n)                 # m . (-n): how the following plane moves
    slope = 0.0 if square else max(g, 0.0)
    return _Side(m.dot(u), m.dot(w), h, slope, what)


class CompoundBrace(JointType):
    NAME = "CompoundBrace"
    LABEL = "Brace tenon, compound angle (housed)"
    KINDS = (core.END_SIDE,)
    ROLES = ("brace", "mortise")
    USES = ("Tradition", "Thickness", "ThicknessOffset", "TenonDepth", "ShoulderDepth",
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
        depth_total = 2 * half
        face = core.Plane(q + n * half, n)
        s = a.start + tdir * core._line_plane(a.start, tdir, face)   # axis on the face
        # face frame: nu = depth along -n, mu along the receiving member,
        # omega across it (the peg direction)
        w = n.cross(b.x).normalized()
        ref = a.x.cross(b.x)
        if ref.length > 1e-9 and ref.dot(w) < 0:
            w = -w
        u = w.cross(n)
        # the brace section axis that runs across the pegs is the tenon's
        # thickness axis
        def in_face(v):
            vf = v - n * v.dot(n)
            return vf, vf.length
        cand = []
        for ax, size, other, osize in ((a.y, a.width, a.z, a.height),
                                       (a.z, a.height, a.y, a.width)):
            vf, ln = in_face(ax)
            cand.append((abs(vf.dot(w)) / ln if ln > 1e-9 else 0.0, ax, size, other, osize))
        _score, tax, t_size, dax, depth = max(cand, key=lambda c: c[0])
        tf, tl = in_face(tax)
        pc = tf / tl                        # cheek normal in the face
        sgn = 1.0                           # ThicknessOffset runs along the brace's own axis
        if pc.dot(w) < 0:
            pc, tax, sgn = -pc, -tax, -1.0
        if pc.dot(w) < 0.3:
            raise ValueError("the brace is turned so far that pegs square into the "
                             "member's side would run along its tenon (roll the brace)")
        T = p["Thickness"] or trad.get("tenon_thickness", width=t_size)
        oc = sgn * float(p["ThicknessOffset"])     # measured in the face
        if T <= core.TOL:
            raise ValueError("tenon thickness must be positive")
        sd = float(p["ShoulderDepth"])
        if sd < 0:
            raise ValueError("housing depth must not be negative")
        # sides in cyclic order: cheek +, edge +, cheek -, edge -
        edge_p = _brace_side(dax, depth / 2, n, u, w, "a tenon edge")
        edge_m = _brace_side(-dax, depth / 2, n, u, w, "a tenon edge")
        ten = [_Side(pc.dot(u), pc.dot(w), oc + T / 2, 0.0, "a cheek"), edge_p,
               _Side(-pc.dot(u), -pc.dot(w), -(oc - T / 2), 0.0, "a cheek"), edge_m]
        hou = [_brace_side(tax, t_size / 2, n, u, w, "the housing"), edge_p,
               _brace_side(-tax, t_size / 2, n, u, w, "the housing"), edge_m]
        gd = abs(dax.dot(n))
        l_max = depth / gd if gd > 1e-12 else math.inf      # the two edges meet
        clearance = float(p["MortiseClearance"] or trad.get("mortise_clearance"))
        L = p["TenonDepth"]
        if not L:
            L = trad.get("blind_length", available=depth_total - sd, clearance=clearance)
            L = min(L, 0.8 * (l_max - sd))
        if L <= core.TOL:
            raise ValueError("no room for a brace tenon")
        if sd + L + clearance > l_max - core.TOL:
            raise ValueError("tenon %.1f deep (+ %.1f housing, + %.1f clearance) is too deep "
                             "for a brace at this angle: its square-cut and sloping edges "
                             "meet at %.1f" % (L, sd, clearance, l_max))
        if sd + L + clearance >= depth_total - core.TOL:
            raise ValueError("brace tenon (%.1f) plus housing and clearance reaches the far "
                             "face (%.1f deep)" % (L, depth_total))
        f = core.Frame(s, -n, u, w)

        def tile(sides, nu0, nu1):
            c0, c1 = _section(sides, nu0), _section(sides, nu1)
            return core.Hexa(tuple(f.pt(nu0, m_, o_) for m_, o_ in c0)
                             + tuple(f.pt(nu1, m_, o_) for m_, o_ in c1))

        # the tenon must start inside the brace's footprint (housed or not)
        for m_, o_ in _section(ten, sd):
            for sde in (hou[0], hou[2]):
                if sde.a * m_ + sde.b * o_ > sde.c(sd) + core.TOL:
                    raise ValueError("tenon %.1f thick (offset %.1f) is wider than the "
                                     "brace's footprint on the face" % (T, oc))
        tenon = tile(ten, sd, sd + L)
        region = tile(ten, sd, sd + L + clearance)
        tool = tile(ten, (sd - TOOL / 2) if sd > TOOL else -TOOL, sd + L + clearance)
        adds = [tenon]
        subs, regs = [tool], [region]
        housing = None
        if sd > 0:
            housing = tile(hou, 0.0, sd)
            adds.insert(0, housing)
            subs.insert(0, tile(hou, -TOOL, sd))
            regs.insert(0, housing)
        for solid, what in ((region, "brace tenon"), (housing, "housing")):
            if solid is None:
                continue
            out = [v for v in solid.vertices if not b.contains(v)]
            if out:
                raise ValueError("%s breaks out of the mortise member (%d of 8 corners "
                                 "outside)" % (what, len(out)))

        warns = []
        ct = core.MemberCut(end=at_end, end_plane=face, adds=list(adds))
        cm = core.MemberCut(subs=subs, regions=regs, intrusions=list(adds))
        if housing is not None:
            cm.cut_noun = "mortise and housing"
        pegs, centres, ten_holes = [], [], []
        n_pegs = int(p["Pegs"])
        d = off = dist = 0.0
        if n_pegs > 0:
            d, off = peg_setup(p, trad, T)
            r = d / 2
            dist = auto(p["PegDistance"], sd + trad.get("peg_distance", diameter=d))
            nu_t = dist - off                         # hole in the tenon, drawbored
            # tenon centre line at that depth: the cheek mid-plane
            pa, pb = pc.dot(u), pc.dot(w)

            def om_c(mu):
                return (oc - pa * mu) / pb

            lo, hi = -math.inf, math.inf
            for sde in (ten[1], ten[3]):
                # sde.a mu + sde.b om_c(mu) <= c  ->  linear in mu
                k = sde.a - sde.b * pa / pb
                c = sde.c(nu_t) - sde.b * oc / pb
                if abs(k) < 1e-12:
                    continue
                if k > 0:
                    hi = min(hi, c / k)
                else:
                    lo = max(lo, c / k)
            span = hi - lo
            if not span > 2 * r * n_pegs:
                raise ValueError("%d pegs of %.1f mm do not fit along the tenon at that "
                                 "depth" % (n_pegs, d))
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
            if nu_t - r < sd + core.TOL:
                raise ValueError("peg hole in the brace tenon breaks into the shoulder "
                                 "(%.1f from the face, drawbore %.1f)" % (dist, off))
            rel = sd + L - nu_t
            if rel - r < core.TOL:
                raise ValueError("peg hole in the brace tenon breaks into the tenon end "
                                 "(%.1f from the face, drawbore %.1f)" % (dist, off))
            if relish_min is not None and rel < relish_min - core.TOL:
                warns.append("peg relish %.1f mm is less than %.1f" % (rel, relish_min))
            for i in range(n_pegs):
                mu_i = lo + span * (i + 1.0) / (n_pegs + 1.0)
                # the hole runs along omega between the cheeks; it must stay
                # clear of both edges over that run (edges may lean in omega)
                oms = []
                for chk in (ten[0], ten[2]):
                    oms.append((chk.c(nu_t) - chk.a * mu_i) / chk.b)
                for sde in (ten[1], ten[3]):
                    # sde as a 3D plane in (nu, mu, omega): slope*nu + a mu + b om <= c0
                    ln = math.sqrt(sde.slope ** 2 + sde.a ** 2 + sde.b ** 2)
                    rad = r * math.sqrt(sde.slope ** 2 + sde.a ** 2) / ln
                    clear = min((sde.c0 - sde.slope * nu_t - sde.a * mu_i - sde.b * om) / ln
                                for om in oms) - rad
                    if clear < core.TOL:
                        raise ValueError("peg hole in the brace tenon breaks into a tenon "
                                         "edge (%.1f from the face, drawbore %.1f)"
                                         % (dist, off))
                    if edge_min is not None and clear < edge_min - core.TOL:
                        msg = ("peg edge distance to a tenon edge %.1f mm is under %.1f "
                               "(one peg diameter)" % (clear, edge_min))
                        if msg not in warns:
                            warns.append(msg)
                c_post = f.pt(dist, mu_i, om_c(mu_i))
                c_ten = f.pt(nu_t, mu_i, om_c(mu_i))
                hole = through_peg(b, c_post, w, r)
                if hole is None:
                    raise ValueError("peg line misses the mortise member")
                htool, hreg, peg, _ = hole
                cm.subs.append(htool)
                cm.regions.append(hreg)
                pegs.append(peg)
                shift = c_ten - c_post
                ct.subs.append(core.Cyl(htool.p0 + shift, htool.p1 + shift, r))
                o0, o1 = min(oms), max(oms)
                lean = r * abs(pa) / abs(pb)            # oblique cheek: r tan
                reg = core.Cyl(f.pt(nu_t, mu_i, o0 - lean), f.pt(nu_t, mu_i, o1 + lean), r)
                ct.regions.append(reg)
                ten_holes.append((c_ten, (o1 - o0)))
                centres.append(c_post)
            ct.cut_noun = "peg hole"
        sh = trad.get("cross_grain_shrinkage")
        note, dwarn = drying_note(trad, dist if n_pegs else None, off, depth, "brace")
        foot = max(m_ for m_, _o in _section(hou, 0.0)) - min(m_ for m_, _o in _section(hou, 0.0))
        if sh:
            note += ("; a tapering gap up to %.1f mm can open along the %.1f mm "
                     "shoulder (TRADA p55)" % (sh * depth / cos, foot))
        warns += dwarn
        ct.warnings = list(warns)
        cm.warnings = list(warns)
        angle = math.degrees(math.acos(min(1.0, cos)))
        skew = math.degrees(math.asin(min(1.0, abs(tdir.dot(w)))))
        variant = ("square entry" if angle < 1e-6 else
                   "in the frame plane" if skew < 1e-6 else "compound")
        res = {"ActualThickness": T, "ActualTenonWidth": foot,
               "ActualTenonLength": L, "EntryAngle": angle,
               "TenonEnd": "End" if at_end else "Start", "Face": fname,
               "Variant": variant, "Drying": note}
        summary = ("Brace tenon %.1f thick, %.1f deep into face %s, brace %.1f deg off "
                   "square, %.1f deg out of the plane square to the face%s"
                   % (T, L, fname, angle, skew,
                      "" if housing is None else ", housed %.1f" % sd))
        if clearance:
            summary += ", %.1f mm clearance" % clearance
        if pegs:
            summary += ("; %d peg(s) %.1f mm, %.1f mm from the face, drawbore %.1f mm"
                        % (len(pegs), d, dist, off))
            pnote = trad.get("peg_line_note") if len(pegs) >= 3 else None
            if pnote:
                summary += "; " + pnote
        expected = {"tenon": tenon.volume(), "void": region.volume(),
                    "clearance": region.volume() - tenon.volume(),
                    "housing": housing.volume() if housing is not None else 0.0,
                    "pegs": {"diameter": d, "distance": dist, "offset": off,
                             "centres": centres, "tenon_holes": ten_holes},
                    "l_max": l_max}
        return JointResult(self.NAME, conn.kind if conn else "", (ct, cm), loose=pegs,
                           display=list(adds), summary=summary, results=res,
                           warnings=warns, expected=expected,
                           detail={"frame": f, "L": L, "thickness": T, "w": w, "u": u,
                                   "n": n, "face": face, "tenon_at_end": at_end,
                                   "tenon_dir": tdir, "cos": cos, "housing_depth": sd,
                                   "tenon": tenon, "region": region, "housing": housing,
                                   "skew": skew})
