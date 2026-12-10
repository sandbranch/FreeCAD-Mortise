"""Japanese wagoya frame generator (pure Python, no FreeCAD import):
pathway step 4, piece 25. Sources and the basis of every dimension are in
docs/japanese-sources.md; the short version is below.

``wagoya_frame(bays, values)`` returns members and joints like
``crucks.cruck_frame``: every coordinate and size an expression in the
parameters (``PARAMS``), bound to the FrameParams sheet by
``features.make_wagoya``, so the frame stays parametric (A3: joints read
Member parameters only).

What it is: a small gabled (kiri-zuma) house frame on the ken grid (Engel:
1 ken = 1818 mm, inaka-ma), framed by ori oki gumi (Nakahara p283): the
columns (hashira, 4 sun = 121 mm, Engel Fig 33) stand on the groundsill
(dodai) and carry the cross beams (koya-bari, hari) directly; the eaves
beam (noki-geta, keta) lies on the projecting hari ends, the two cogged
together (watari ago, p283, p201). On the hari stand the roof struts
(koya-zuka, 0.8 of the column, Engel Fig 33) at half ken spacing (Engel
Fig 24), carrying the purlins (moya) and the ridge (munagi); the rafters
(taruki) lie on keta and purlins, housed into them (taruki bori, the
groove to fit the rafter, p281), and meet in pairs over the ridge
(ogami awase, p285, the common way). The rafter slope is given in sun of
rise per shaku of run (RoofSlope; p298 works its example at 4.5 / 10).

Joints (every one recording the Japanese tradition, ``TRADITION``):
- groundsill corners: end laps (half laps; p231 gives wedged tenons and
  mitred forms for the best work, not modelled);
- column to sill and to hari: blind mortise and tenon, unpegged (chosen;
  the stacked tenon through the hari into the keta of p283 is not
  modelled), the foot tenon short (FootTenon) so a corner column's tenon
  stays in the upper half of the sill corner lap;
- keta on hari: cog (watari ago);
- koya-zuka to hari and to purlin or ridge: blind mortise and tenon,
  unpegged, the head tenon short (StrutTenon) so it stays clear of the
  rafter housings above it;
- rafter to keta and purlin: trenched housing in the keta or purlin
  (taruki bori), the rafter uncut;
- rafter pair over the ridge: butted on the vertical centre plane; the
  rafters rest on the ridge's top edges (the ridge's top is not bevelled to
  the roof slope as p285 draws it);
- splices just past a hari or column, only as far out as clears its joint
  (uchidashi tsugi, p174): kama tsugi in sills (p231: koshikake kama
  tsugi for medium quality sills), keta and purlins (chosen: it is short
  enough to fit between two rafter housings), okkake daisen tsugi in the
  ridge (no rafter housings there).

Not built: nuki (ties through the columns, Engel: about 600 mm apart),
koya sujikai (roof bracing, p281), hanging posts, the floor, verandas,
hipped and hipped gable roofs.
"""

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _mul, _sum, p

TRADITION = traditions.JAPANESE.name

PARAMS = (
    ("BayLength", 1818.0, "column spacing along the building (Engel: 1 ken = 6 shaku = "
                          "1818 mm, inaka-ma)"),
    ("Span", 3636.0, "column axes across the building, A side to B side (2 ken; Engel: "
                     "free spans up to 2.5 to 3 ken)"),
    ("PostSize", 121.0, "column (hashira) section (Engel Fig 33: 4 sun)"),
    ("PostHeight", 2900.0, "groundsill top to hari underside (chosen)"),
    ("SillWidth", 121.0, "groundsill (dodai) width (chosen: as the column)"),
    ("SillHeight", 121.0, "groundsill height (chosen)"),
    ("ColumnTenonWidth", 90.0, "column tenon width, foot and head (chosen: 3 sun, so a "
                               "corner column's mortise stays clear of the sill's end)"),
    ("FootTenon", 40.0, "column foot tenon length (chosen: a corner column's tenon "
                        "stays in the upper half of the sill corner lap)"),
    ("HariWidth", 150.0, "cross beam (hari) width (chosen; a squared log)"),
    ("HariDepth", 270.0, "cross beam depth (chosen)"),
    ("HariOverhang", 150.0, "hari end past the keta axis (chosen; ori oki gumi, Nakahara "
                            "p283: the keta lies on the hari end)"),
    ("KetaWidth", 121.0, "eaves beam (noki-geta) width (chosen)"),
    ("KetaDepth", 150.0, "eaves beam depth (chosen)"),
    ("KetaSeat", 30.0, "keta underside below the hari top: the watari ago cog's depth "
                       "(chosen)"),
    ("StrutSize", 97.0, "roof strut (koya-zuka) section (Engel Fig 33: 0.8 of the column)"),
    ("StrutTenon", 40.0, "koya-zuka head tenon length (chosen: clear of the rafter "
                         "housings above)"),
    ("PurlinSpacing", 909.0, "purlin spacing across the building (Engel Fig 24: half a "
                             "ken); rounded so the purlins share the half span evenly"),
    ("PurlinWidth", 105.0, "purlin (moya) width (chosen)"),
    ("PurlinDepth", 105.0, "purlin depth (chosen)"),
    ("RidgeWidth", 121.0, "ridge (munagi) width (chosen)"),
    ("RidgeDepth", 180.0, "ridge depth (chosen)"),
    ("RoofSlope", 4.5, "rafter slope, sun of rise per shaku of run (Nakahara p298: "
                       "4.5 / 10 in the worked example, about 24 deg)"),
    ("RafterWidth", 45.0, "rafter (taruki) width (chosen)"),
    ("RafterDepth", 54.0, "rafter depth (chosen)"),
    ("RafterSpacing", 455.0, "rafter spacing (chosen: a quarter ken); rounded so the "
                             "rafters share the building length evenly"),
    ("RafterHousing", 20.0, "rafter underside below the keta and purlin tops at their "
                            "axes (taruki bori, Nakahara p281; depth chosen)"),
    ("EavesOverhang", 600.0, "rafter tail past the keta axis, level (chosen)"),
    ("LongOverhang", 300.0, "keta, purlins and ridge past the end hari (chosen)"),
    ("SpliceGap", 30.0, "splice start past the face of the hari or column it follows "
                        "(Nakahara p174: only as far out as clears its joint; chosen)"),
    ("MaxPieceLength", 4000.0, "longest piece of stock (chosen)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}

#: kama tsugi reach past its joint plane (Nakahara p176: 150 long) and its
#: seat behind it (15); fixed here because the splice auto sizes are the
#: tradition's and every joint records the Japanese tradition
KAMA_REACH, KAMA_SEAT = 150.0, 15.0


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def counts(values=None, bays=3):
    """(purlins per side, rafter spacings along the building) from the
    parameter values: the topology, fixed when the frame is generated."""
    v = dict(DEFAULTS)
    v.update(values or {})
    m = max(1, int(round(v["Span"] / 2 / v["PurlinSpacing"])))
    n = max(1, int(round(int(bays) * v["BayLength"] / v["RafterSpacing"])))
    return m - 1, n


def wagoya_frame(bays=3, values=None):
    """Members and joints of a wagoya frame (see module doc), ``bays`` ken
    bays along the building. Returns (members, joints, [])."""
    bays = int(bays)
    if bays < 1:
        raise ValueError("a frame needs at least one bay")
    vals = dict(DEFAULTS)
    vals.update(values or {})
    _check(vals)
    n_purlins, n_rafters = counts(vals, bays)
    members, joints = [], []
    S, B = p("Span"), p("BayLength")
    half = "(%s / 2)" % S
    L = _mul(bays, B)
    slope = "(%s / 10)" % p("RoofSlope")

    def mirror(y):
        return _sum(S, "-(%s)" % y)
    sides = (("A", lambda y: y), ("B", mirror))

    # ---- levels (z = 0 on the groundsill top)
    z_sill = "-%s / 2" % p("SillHeight")
    z_ht = _sum(p("PostHeight"), p("HariDepth"))                          # hari top
    z_hari = _sum(p("PostHeight"), "%s / 2" % p("HariDepth"))
    z_kt = _sum(z_ht, "-" + p("KetaSeat"), p("KetaDepth"))              # keta top
    z_keta = _sum(z_kt, "-%s / 2" % p("KetaDepth"))

    def roof_top(y):
        """Top of a keta or purlin whose axis is at y (side A): the rafter
        underside passes RafterHousing below it there."""
        return _sum(z_kt, "%s * (%s)" % (slope, y))

    def under(y):
        """Rafter underside at y (side A)."""
        return _sum(roof_top(y), "-" + p("RafterHousing"))
    rafter_up = "(%s / 2) * sqrt(1 + %s * %s)" % (p("RafterDepth"), slope, slope)
    # ridge: its top edges on the rafter undersides (line contact)
    z_rt = under(_sum(half, "-%s / 2" % p("RidgeWidth")))
    z_ridge = _sum(z_rt, "-%s / 2" % p("RidgeDepth"))
    ys_purlin = ["(%d * %s / %d)" % (k, half, n_purlins + 1) for k in range(1, n_purlins + 1)]

    kama = {"JointType": "KamaTsugi"}
    okkake = {"JointType": "OkkakeDaisen"}
    mt = {"JointType": "MortiseTenon", "Through": False, "Pegs": 0}
    housing = {"JointType": "Trench"}
    piece_of = {}

    # ---- longitudinal members, split into pieces with splices
    def runs(base, y, z, w, h, role, lo, hi, joint, support_half_v, support_half_e, reach):
        """``joint``: the splice params; splits just past a column line,
        clear of the support (half its width) by SpliceGap."""
        lo_v, hi_v = evaluate(lo, vals), evaluate(hi, vals)
        if joint["JointType"] == "KamaTsugi":
            off_v = support_half_v + vals["SpliceGap"] + KAMA_SEAT
            off_e = _sum(support_half_e, p("SpliceGap"), KAMA_SEAT)
        else:
            off_v = support_half_v + vals["SpliceGap"] + reach / 2
            off_e = _sum(support_half_e, p("SpliceGap"), reach / 2)
        posts = [(i, i * vals["BayLength"]) for i in range(bays + 1)]
        splits = frames._pieces(lo_v, hi_v, posts,
                                {"MaxPieceLength": vals["MaxPieceLength"],
                                 "ScarfLength": reach}, off_v)
        xs = [lo] + [_sum(_mul(i, B), off_e) for i, _x in splits] + [hi]
        xv = [lo_v] + [x for _i, x in splits] + [hi_v]
        names = [base] if len(xs) == 2 else ["%s%d" % (base, k + 1)
                                             for k in range(len(xs) - 1)]
        for k, nm in enumerate(names):
            members.append(MemberDef(nm, (xs[k], y, z), (xs[k + 1], y, z), w, h,
                                     role=role))
        for k in range(len(names) - 1):
            joints.append(JointDef("Splice%s%d" % (base, k + 1), names[k], names[k + 1],
                                   dict(joint)))
        piece_of[base] = (names, xv)

    def piece(base, xval):
        names, xv = piece_of[base]
        for k, nm in enumerate(names):
            if xv[k] + 1e-9 < xval < xv[k + 1] - 1e-9:
                return nm
        return names[-1] if xval > xv[-1] - 1e-9 else names[0]

    lo_long, hi_long = "-" + p("LongOverhang"), _sum(L, p("LongOverhang"))
    sill_lo, sill_hi = "-%s / 2" % p("SillWidth"), _sum(L, "%s / 2" % p("SillWidth"))
    for sn, my in sides:
        runs("Sill" + sn, my("0"), z_sill, p("SillWidth"), p("SillHeight"), "sill",
             sill_lo, sill_hi, kama, vals["PostSize"] / 2, "%s / 2" % p("PostSize"),
             KAMA_REACH + KAMA_SEAT)
        runs("Keta" + sn, my("0"), z_keta, p("KetaWidth"), p("KetaDepth"), "plate",
             lo_long, hi_long, kama, vals["HariWidth"] / 2, "%s / 2" % p("HariWidth"),
             KAMA_REACH + KAMA_SEAT)
        for k, yk in enumerate(ys_purlin):
            runs("Purlin%s%d" % (sn, k + 1), my(yk),
                 _sum(roof_top(yk), "-%s / 2" % p("PurlinDepth")), p("PurlinWidth"),
                 p("PurlinDepth"), "purlin", lo_long, hi_long, kama,
                 vals["StrutSize"] / 2, "%s / 2" % p("StrutSize"), KAMA_REACH + KAMA_SEAT)
    runs("Ridge", half, z_ridge, p("RidgeWidth"), p("RidgeDepth"), "ridge", lo_long,
         hi_long, okkake, vals["StrutSize"] / 2, "%s / 2" % p("StrutSize"),
         3 * vals["RidgeWidth"] + 2 * vals["RidgeWidth"] / 8)
    # end sills across the building, end lapped with the long sills (the
    # long sill keeps the upper half at the corner, under the column)
    end_lo, end_hi = "-%s / 2" % p("SillWidth"), _sum(S, "%s / 2" % p("SillWidth"))
    for e, x in (("0", "0"), ("1", L)):
        nm = "EndSill" + e
        members.append(MemberDef(nm, (x, end_lo, z_sill), (x, end_hi, z_sill),
                                 p("SillWidth"), p("SillHeight"), role="sill"))
        xv = 0.0 if e == "0" else bays * vals["BayLength"]
        for sn, _my in sides:
            joints.append(JointDef("Corner%s%s" % (sn, e), piece("Sill" + sn, xv), nm,
                                   {"JointType": "HalfLap"}))

    # ---- column lines: hari, columns, struts
    for i in range(bays + 1):
        x = _mul(i, B)
        xv = i * vals["BayLength"]
        hari = "Hari%d" % i
        members.append(MemberDef(hari, (x, "-" + p("HariOverhang"), z_hari),
                                 (x, _sum(S, p("HariOverhang")), z_hari),
                                 p("HariWidth"), p("HariDepth"), role="tie"))
        for sn, my in sides:
            col = "Column%d%s" % (i, sn)
            members.append(MemberDef(col, (x, my("0"), "0"), (x, my("0"), p("PostHeight")),
                                     p("PostSize"), p("PostSize"), role="post"))
            ct = dict(mt, TenonWidth=p("ColumnTenonWidth"))
            joints.append(JointDef(col + "Foot", col, piece("Sill" + sn, xv),
                                   dict(ct, TenonLength=p("FootTenon"))))
            joints.append(JointDef(col + "Head", col, hari, dict(ct)))
            joints.append(JointDef("Keta%s%d" % (sn, i), piece("Keta" + sn, xv), hari,
                                   {"JointType": "Cog"}))
            for k, yk in enumerate(ys_purlin):
                st = "Strut%d%s%d" % (i, sn, k + 1)
                top = _sum(roof_top(yk), "-" + p("PurlinDepth"))
                members.append(MemberDef(st, (x, my(yk), z_ht), (x, my(yk), top),
                                         p("StrutSize"), p("StrutSize"), role="koyazuka"))
                joints.append(JointDef(st + "Foot", st, hari, dict(mt)))
                joints.append(JointDef(st + "Head", st,
                                       piece("Purlin%s%d" % (sn, k + 1), xv),
                                       dict(mt, TenonLength=p("StrutTenon"))))
        st = "RidgeStrut%d" % i
        members.append(MemberDef(st, (x, half, z_ht),
                                 (x, half, _sum(z_rt, "-" + p("RidgeDepth"))),
                                 p("StrutSize"), p("StrutSize"), role="koyazuka"))
        joints.append(JointDef(st + "Foot", st, hari, dict(mt)))
        joints.append(JointDef(st + "Head", st, piece("Ridge", xv), dict(mt)))

    # ---- rafters
    y_tail = "-" + p("EavesOverhang")
    for k in range(n_rafters + 1):
        x = "(%d * %s / %d)" % (k, L, n_rafters)
        xv = k * bays * vals["BayLength"] / n_rafters
        names = []
        for sn, my in sides:
            r = "Rafter%d%s" % (k, sn)
            names.append(r)
            members.append(MemberDef(r, (x, my(y_tail), _sum(under(y_tail), rafter_up)),
                                     (x, half, _sum(under(half), rafter_up)),
                                     p("RafterWidth"), p("RafterDepth"), role="rafter"))
            joints.append(JointDef(r + "Keta", piece("Keta" + sn, xv), r, dict(housing)))
            for j in range(n_purlins):
                joints.append(JointDef("%sPurlin%d" % (r, j + 1),
                                       piece("Purlin%s%d" % (sn, j + 1), xv), r,
                                       dict(housing)))
        joints.append(JointDef("Apex%d" % k, names[0], names[1], {"JointType": "Butt"}))
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _check(v):
    """Refuse a frame that cannot be built."""
    if v["RoofSlope"] <= 0:
        raise ValueError("RoofSlope must be positive")
    slope = v["RoofSlope"] / 10
    if v["KetaSeat"] >= v["KetaDepth"] or v["KetaSeat"] >= v["HariDepth"]:
        raise ValueError("KetaSeat must be less than the keta's and the hari's depth")
    # the rafter over a hari end must clear the hari's top
    clear = (v["KetaDepth"] - v["KetaSeat"]) - v["RafterHousing"] - slope * v["HariOverhang"]
    if clear <= 0:
        raise ValueError("the rafters would run into the hari ends: HariOverhang under "
                         "%.0f (or a deeper keta)"
                         % (((v["KetaDepth"] - v["KetaSeat"]) - v["RafterHousing"]) / slope))
    if v["HariOverhang"] < v["KetaWidth"] / 2:
        raise ValueError("the keta must lie on the hari end: HariOverhang at least %.0f"
                         % (v["KetaWidth"] / 2))
    if v["EavesOverhang"] < v["KetaWidth"] / 2 + v["RafterHousing"] / slope:
        raise ValueError("the rafter tail must reach past the keta: EavesOverhang at "
                         "least %.0f" % (v["KetaWidth"] / 2 + v["RafterHousing"] / slope))


def member_frames(members, values=None):
    """{name: core.MemberFrame} at the given parameter values."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    out = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        out[m.name] = core.member_frame(tuple(ev(c) for c in m.start),
                                        tuple(ev(c) for c in m.end),
                                        ev(m.width), ev(m.height), ev(m.roll))
    return out


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "wagoya_frame", "member_frames", "evaluate",
           "counts"]
