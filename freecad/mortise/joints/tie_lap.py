"""Tie beam to wall plate: the cogged joint and the lapped dovetail.

TRADA, Green oak in construction: tie beams are joined to wall plates by
the lapped dovetail (p49 Fig 5.27a) or a simple cog (Fig 5.27b); the
dovetail shrinks as the oak dries and may start a split in the post head,
so modern framers often use a cog instead (p50). Glossary (p174): in a
cogged joint one member is supported on another that it crosses, and part
of the width of one member is housed across the grain in the other. The
English tying joint has a half dovetail lap between tie and plate (p116).
The book gives no dimensions for either joint; every size below comes from
the tradition and is marked chosen there.

Topology: the tie crosses over the plate (a side-side crossing, or the
tie's end lying over the plate), their axes at different heights. The
upper member is the tie, whichever was picked first. The two overlap in
height by the shared depth (tie underside below the plate top); that
overlap, over the footprint where the two strips cross, is the zone the
joint shares out, so it is filled exactly once.

Tile (as the half lap): affine frame (O, e1 = tie axis, e2 = plate axis,
e3 = up), O on the crossing, so the footprint is the box |s| <= sb,
|t| <= ta and c is the height. lo = tie underside, hi = plate top. The
plate is housed ``LapDepth`` deep (auto: the whole shared depth) from its
top down to the floor f0; any shared depth left below f0 is a seat cut
across the tie's underside.

- Cog: inside the footprint a band of the plate's width (CogWidth, square
  to the plate axis, shifted by CogOffset) is left standing to the plate
  top; it is housed in a slot across the tie's underside.
- Lapped dovetail: the tie keeps a dovetail-shaped lap below f0... more
  exactly, between f0 and hi the tie keeps a trapezoid that runs across the
  plate and widens towards the tie's nearer end (so the tie cannot pull
  inwards off the plate); the plate gets the matching housing.
  DovetailSides One is the half dovetail (one edge square, the other
  splayed), the form of the English tying joint (p116).
"""

import math

from .. import core, traditions
from .base import JointResult, JointType
from .half_lap import _depth_axis

TOOL = 1.0


def _tie_frame(a, b):
    """Common set-up: which member is the tie (upper), the frame, the
    footprint and the shared depth. Returns a dict."""
    n = a.x.cross(b.x)
    if n.length < 1e-9:
        raise ValueError("tie and plate must cross")
    n = n.normalized()
    if n.z < -1e-9 or (abs(n.z) <= 1e-9 and (n.x, n.y) < (0, 0)):
        n = -n
    _, _, da = _depth_axis(a, n, "the first member")
    _, _, db = _depth_axis(b, n, "the second member")
    ha, wa = (a.height, a.width) if da == "height" else (a.width, a.height)
    hb, wb = (b.height, b.width) if db == "height" else (b.width, b.height)
    ca, cb = a.start.dot(n), b.start.dot(n)
    if abs(ca - cb) < core.TOL:
        raise ValueError("the members are at the same height: the tie beam must sit "
                         "over the plate (use a half lap for a level crossing)")
    swapped = ca < cb
    tie, plate = (b, a) if swapped else (a, b)
    h_tie, h_plate = (hb, ha) if swapped else (ha, hb)
    c_tie, c_plate = (cb, ca) if swapped else (ca, cb)
    lo, hi = c_tie - h_tie / 2, c_plate + h_plate / 2
    if hi - lo < core.TOL:
        raise ValueError("the tie beam does not sit down over the plate (it clears "
                         "the plate top by %.1f mm): lower it by the housing depth"
                         % (lo - hi))
    if lo <= c_plate - h_plate / 2 + core.TOL or hi >= c_tie + h_tie / 2 - core.TOL:
        raise ValueError("the tie beam sinks through the plate: the overlap (%.1f) must "
                         "be less than both depths" % (hi - lo))
    t_tie, t_plate = core._closest_params(tie.start, tie.x, plate.start, plate.x)
    pa = tie.start + tie.x * t_tie
    o = pa - n * pa.dot(n)
    w_tie, w_plate = (wb, wa) if swapped else (wa, wb)
    tie_perp, plate_perp = n.cross(tie.x), n.cross(plate.x)
    kt, kp = abs(plate.x.dot(tie_perp)), abs(tie.x.dot(plate_perp))
    ta, sb = w_tie / 2 / kt, w_plate / 2 / kp
    f = core.Frame(o, tie.x, plate.x, n)
    # the tie's nearer end lies towards +s if it is the End
    toward_end = 1.0 if t_tie > tie.length / 2 else -1.0
    return dict(n=n, tie=tie, plate=plate, swapped=swapped, lo=lo, hi=hi, f=f,
                ta=ta, sb=sb, kt=kt, kp=kp, w_tie=w_tie, w_plate=w_plate,
                h_tie=h_tie, h_plate=h_plate, toward_end=toward_end,
                area=tie.x.cross(plate.x).length, t_tie=t_tie, t_plate=t_plate)


def _floor(g, p):
    shared = g["hi"] - g["lo"]
    depth = float(p["LapDepth"]) or shared
    if depth > shared + core.TOL:
        raise ValueError("housing depth %.1f is more than the %.1f mm the tie sits "
                         "down over the plate" % (depth, shared))
    if depth < core.TOL:
        raise ValueError("housing depth must be positive")
    return g["hi"] - depth


def _check_inside(g, solids_by_member):
    for m, solids, label in solids_by_member:
        out = [v for s in solids for v in s.vertices if not m.contains(v)]
        if out:
            raise ValueError("the joint breaks out of the %s (it must run past the "
                             "crossing: %d corners outside)" % (label, len(out)))


class _TieLap(JointType):
    KINDS = (core.CROSSING, core.END_SIDE, core.SIDE_END)
    ROLES = ("tie beam / plate", "plate / tie beam")

    def cuts(self, g, p, trad):
        raise NotImplementedError

    def layout(self, a, b, p, conn):
        if conn.kind not in self.KINDS:
            raise ValueError("%s needs a tie beam crossing over a plate (these are %s)"
                             % (self.LABEL.lower(), core.KIND_LABELS[conn.kind]))
        trad = traditions.of(p)
        g = _tie_frame(a, b)
        f0 = _floor(g, p)
        g["f0"] = f0
        tie_cut, plate_cut, info = self.cuts(g, p, trad)
        _check_inside(g, ((g["tie"], tie_cut.regions, "tie beam"),
                          (g["plate"], plate_cut.regions, "plate")))
        cuts = (plate_cut, tie_cut) if g["swapped"] else (tie_cut, plate_cut)
        sh = trad.get("cross_grain_shrinkage")
        drying = ""
        if sh:
            drying = ("plate depth shrinks about %.1f mm and the tie %.1f mm drying "
                      "(%.0f %%)" % (sh * g["h_plate"], sh * g["h_tie"], 100 * sh))
            drying += info.pop("drying_extra", "")
        removed_tie = sum(r.volume() for r in tie_cut.regions)
        removed_plate = sum(r.volume() for r in plate_cut.regions)
        zone = g["area"] * (2 * g["sb"]) * (2 * g["ta"]) * (g["hi"] - g["lo"])
        res = {"Variant": info["variant"], "Drying": drying}
        exp = {"removed_tie": removed_tie, "removed_plate": removed_plate,
               "zone": zone, "tie_is_first": not g["swapped"]}
        exp.update(info.get("expected", {}))
        return JointResult(self.NAME, conn.kind, cuts,
                           display=list(info.get("display", [])),
                           summary=info["summary"], results=res,
                           warnings=list(info.get("warnings", [])), expected=exp,
                           detail=g)


def _overshoot(rng, face_lo, face_hi):
    c0 = rng[0] - TOOL if abs(rng[0] - face_lo) < core.TOL else rng[0]
    c1 = rng[1] + TOOL if abs(rng[1] - face_hi) < core.TOL else rng[1]
    return c0, c1


class Cog(_TieLap):
    NAME = "Cog"
    LABEL = "Cog (tie beam over plate)"
    USES = ("Tradition", "LapDepth", "CogWidth", "CogOffset")

    def cuts(self, g, p, trad):
        f, ta, sb, kp, kt = g["f"], g["ta"], g["sb"], g["kp"], g["kt"]
        lo, hi, f0 = g["lo"], g["hi"], g["f0"]
        width = float(p["CogWidth"]) or trad.get("cog_width", plate_width=g["w_plate"])
        off = float(p["CogOffset"])
        if width <= core.TOL:
            raise ValueError("cog width must be positive")
        if abs(off) + width / 2 > g["w_plate"] / 2 - core.TOL:
            raise ValueError("cog %.1f wide (offset %.1f) leaves no housing beside it "
                             "on the %.1f plate" % (width, off, g["w_plate"]))
        c0, c1 = (off - width / 2) / kp, (off + width / 2) / kp
        da, db = TOOL / kp, TOOL / kt
        # plate: housed around the cog, from f0 to its top
        pr = (f0, hi)
        p_c = (f0, hi + TOOL)
        p_regs = [f.box(-sb, c0, -ta, ta, *pr), f.box(c1, sb, -ta, ta, *pr)]
        p_tools = [f.box(-sb - da, c0, -ta, ta, *p_c), f.box(c1, sb + da, -ta, ta, *p_c)]
        # tie: the cog slot across its underside, and a seat below f0
        t_regs = [f.box(c0, c1, -ta, ta, f0, hi)]
        t_tools = [f.box(c0, c1, -ta - db, ta + db, *_overshoot((f0, hi), lo, math.inf))]
        if f0 > lo + core.TOL:
            t_regs.append(f.box(-sb, sb, -ta, ta, lo, f0))
            t_tools.append(f.box(-sb, sb, -ta - db, ta + db, lo - TOOL, f0))
        # partner solids in each member's voids: the cog (and the plate under
        # a tie seat) in the tie; the tie's lap around the cog in the plate
        tie_cut = core.MemberCut(subs=t_tools, regions=t_regs, intrusions=list(t_regs),
                                 add_noun="cog", cut_noun="cog slot")
        plate_cut = core.MemberCut(subs=p_tools, regions=p_regs, intrusions=list(p_regs),
                                   add_noun="tie lap", cut_noun="cog housing")
        area = g["area"]
        summary = ("Cog %.1f wide in the %.1f plate (offset %.1f), plate housed %.1f "
                   "deep around it%s; tie sits %.1f mm down over the plate"
                   % (width, g["w_plate"], off, hi - f0,
                      ", tie seat %.1f" % (f0 - lo) if f0 > lo + core.TOL else "",
                      hi - lo))
        return tie_cut, plate_cut, {
            "variant": "cogged joint",
            "summary": summary,
            "display": [t_regs[0]],
            "drying_extra": "",
            "expected": {"cog": area * (c1 - c0) * (2 * ta) * (hi - f0),
                         "cog_width": width, "floor": f0}}


class LappedDovetail(_TieLap):
    NAME = "LappedDovetail"
    LABEL = "Lapped dovetail (tie beam over plate)"
    USES = ("Tradition", "LapDepth", "DovetailWidth", "DovetailSlope", "DovetailSides")

    def cuts(self, g, p, trad):
        f, ta, sb, kp, kt = g["f"], g["ta"], g["sb"], g["kp"], g["kt"]
        lo, hi, f0 = g["lo"], g["hi"], g["f0"]
        wide = float(p["DovetailWidth"]) or trad.get("dovetail_width", tie_width=g["w_tie"])
        slope = float(p["DovetailSlope"]) or trad.get("dovetail_slope")
        half = p["DovetailSides"] == "One"
        if wide > g["w_tie"] + core.TOL or wide <= core.TOL:
            raise ValueError("dovetail %.1f wide does not fit the %.1f tie" % (wide, g["w_tie"]))
        if slope <= 0:
            raise ValueError("dovetail slope must be positive (1 in n)")
        e = g["toward_end"]
        hw = wide / 2 / kt
        run = 2 * sb                       # across the plate, in s
        narrow_drop = run / slope          # each splayed edge moves this much
        def from_wide(s):                  # distance back from the wide end, in s
            return (e * sb - s) * e

        def hi_edge(s):
            return hw - from_wide(s) / slope

        def lo_edge(s):
            # half dovetail: the -t edge square (constant), the +t edge splayed
            return -hw if half else -hi_edge(s)
        neck = hi_edge(-e * sb) - lo_edge(-e * sb)
        if neck <= core.TOL:
            raise ValueError("dovetail closes up across the plate (wide end %.1f, slope 1 "
                             "in %g over %.1f): make it wider or the slope shallower"
                             % (wide, slope, run))

        def trap(s0, s1):
            return ((s0, lo_edge(s0)), (s1, lo_edge(s1)), (s1, hi_edge(s1)), (s0, hi_edge(s0)))

        da, db = TOOL / kp, TOOL / kt
        dove = f.prism(trap(-sb, sb), f0, hi)
        p_regs = [dove]
        p_tools = [f.prism(trap(-sb - da, sb + da), f0, hi + TOOL)]
        # tie: everything in the zone above f0 outside the dovetail, plus a seat
        side_lo = ((-sb, -ta), (sb, -ta), (sb, lo_edge(sb)), (-sb, lo_edge(-sb)))
        side_hi = ((-sb, hi_edge(-sb)), (sb, hi_edge(sb)), (sb, ta), (-sb, ta))
        side_lo_t = ((-sb, -ta - db), (sb, -ta - db), (sb, lo_edge(sb)), (-sb, lo_edge(-sb)))
        side_hi_t = ((-sb, hi_edge(-sb)), (sb, hi_edge(sb)), (sb, ta + db), (-sb, ta + db))
        cz = _overshoot((f0, hi), lo, math.inf)
        t_regs, t_tools = [], []
        for reg, tool in ((side_lo, side_lo_t), (side_hi, side_hi_t)):
            if max(abs(reg[3][1] - reg[0][1]), abs(reg[2][1] - reg[1][1])) > core.TOL:
                t_regs.append(f.prism(reg, f0, hi))
                t_tools.append(f.prism(tool, *cz))
        if f0 > lo + core.TOL:
            t_regs.append(f.box(-sb, sb, -ta, ta, lo, f0))
            t_tools.append(f.box(-sb, sb, -ta - db, ta + db, lo - TOOL, f0))
        tie_cut = core.MemberCut(subs=t_tools, regions=t_regs, intrusions=list(t_regs),
                                 add_noun="lap", cut_noun="lap")
        plate_cut = core.MemberCut(subs=p_tools, regions=p_regs, intrusions=[dove],
                                   add_noun="dovetail", cut_noun="dovetail housing")
        variant = "half lapped dovetail" if half else "lapped dovetail"
        summary = ("%s, %.1f wide at the tie end narrowing to %.1f across the %.1f plate "
                   "(1 in %g), housed %.1f deep; tie sits %.1f mm down over the plate"
                   % (variant.capitalize(), wide, neck * kt, g["w_plate"], slope,
                      hi - f0, hi - lo))
        extra = ""
        sh = trad.get("cross_grain_shrinkage")
        if sh:
            extra = ("; the dovetail narrows about %.1f mm across its width as it dries "
                     "and the joint loosens (TRADA p50, p55); a cog avoids this"
                     % (sh * wide))
        return tie_cut, plate_cut, {
            "variant": variant, "summary": summary, "display": [dove],
            "drying_extra": extra,
            "warnings": [],
            "expected": {"dovetail": dove.volume(), "neck": neck * kt, "wide": wide,
                         "floor": f0, "narrow_drop": narrow_drop}}

