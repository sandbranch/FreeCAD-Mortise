"""Chinese hall frame generator after the Song building manual (pure
Python, no FreeCAD import): pathway step 4, piece 34. Sources and the basis
of every dimension are in docs/chinese-sources.md; the short version is
below.

``hall_frame(bays, framework, end_framework, values)`` returns members and
joints like ``wagoya.wagoya_frame``: every coordinate and size an
expression in the parameters (``PARAMS``), bound to the FrameParams sheet
by ``features.make_chinese_hall``.

What it is: a tingtang hall (Fu p254: a hall of lower rank than the
palatial diantang) with an overhanging gable roof, its transverse frames
one of the eighteen frameworks of the Yingzao fashi (Fu Fig 9.4, pp259-262):
the depth is 4, 6, 8 or 10 rafters (purlin to purlin steps), and the
interior columns stand under chosen purlins (``FRAMEWORKS``). Frameworks of
the same rafter count interchange along one building (Fu p260): the end
frames may use another (``end_framework``; Fu p265 on the Kaishan Monastery
hall: the central bay with a two-rafter beam abutting a four-rafter beam,
the sides centrally divided).

The frame, after the beam-and-post (tailiang) stacking the figures draw:
- every size is in fen, multiplied by ``Fen`` (mm per fen; the grade of
  cai, Fu p220), so one cell scales the hall;
- the roof profile is the juzhe rule (Yingzao fashi juan 5): the ridge
  raised ``RaiseFraction`` of the depth between the eaves purlins, plus
  ``RaiseAdd`` (a tiled hall: a quarter, then 8 fen per chi), and each
  purlin under the ridge broken ``BreakFraction`` of the rise below the
  line from the purlin above it to the eaves purlin, half as much again for
  each lower one;
- between two neighbouring columns the beams stack in tiers, one per purlin
  height: a tier's beam spans the purlins at or above its height, carries
  the purlin at each of its ends that lies at its height, rests on a column
  top or a short post (shuzhu) on the tier below, and is tenoned into a
  column that rises higher (Fig 9.4); the top tier carries the ridge purlin
  on a short post, or the ridge stands on a column (fenxin);
- beam heights by span (juan 5): one rafter 21 fen (1 cai 1 zhi), two and
  three rafters 30 (2 cai), four or more 36 (2 cai 1 zhi); thickness two
  thirds of the height;
- purlins one bay long (juan 5: their length follows the bay), laid in a
  seat across the beam end, column top or post top that carries them
  (Trench); rafters one step long, housed into the purlins at both ends
  (the underside meets each purlin's downhill top edge RafterHousing down,
  so the housing is a shallow wedge), the rafters of neighbouring steps
  beside each other (chosen);
- architraves (lan'e, Table 7.1: 30 x 20 fen) between the column tops
  along the building, tenoned into the columns.

Not built: bracket sets (a tingtang often has few), chashou and tuojiao
braces, the corner rise (shengqi) and inward lean (cejiao) of the columns,
round sections (columns, purlins and rafters are drawn square), flying
rafters, hipped roofs, walls, platform and floor. Joints: unpegged mortise
and tenon (no tenon sizes in these sources; every joint records the Song
tradition, whose joint rules are the placeholder's).
"""

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _sum, p

TRADITION = traditions.SONG.name

#: Yingzao fashi framework number (Fu Fig 9.4) -> (rafters, column purlin
#: indices from the front eaves, pinyin, English after Fu pp261-262)
FRAMEWORKS = {
    1: (10, (0, 5, 10), "Shijiachuanwu, fenxin, yong sanzhu",
        "ten rafters, centrally divided, three columns"),
    2: (10, (0, 3, 7, 10), "Shijiachuanwu, qianhou sanchuanfu, yong sizhu",
        "ten rafters, a three-rafter beam front and back, four columns"),
    3: (10, (0, 2, 5, 8, 10), "Shijiachuanwu, fenxin, qianhou rufu, yong wuzhu",
        "ten rafters, centrally divided, a two-rafter beam front and back, five columns"),
    4: (10, (0, 2, 4, 6, 8, 10), "Shijiachuanwu, qianhou bing rufu, yong liuzhu",
        "ten rafters, two two-rafter beams front and back, six columns"),
    5: (10, (0, 1, 3, 7, 9, 10), "Shijiachuanwu, qianhou ge zhaqian rufu, yong liuzhu",
        "ten rafters, a one-rafter and a two-rafter beam front and back, six columns"),
    6: (8, (0, 4, 8), "Bajiachuanwu, fenxin, yong sanzhu",
        "eight rafters, centrally divided, three columns"),
    7: (8, (0, 2, 8), "Bajiachuanwu, rufu dui liuchuanfu, yong sanzhu",
        "eight rafters, a two-rafter beam abutting a six-rafter beam, three columns"),
    8: (8, (0, 2, 6, 8), "Bajiachuanwu, qianhou rufu, yong sizhu",
        "eight rafters, a two-rafter beam front and back, four columns"),
    9: (8, (0, 3, 5, 8), "Bajiachuanwu, qianhou sanchuanfu, yong sizhu",
        "eight rafters, a three-rafter beam front and back, four columns"),
    10: (8, (0, 2, 4, 6, 8), "Bajiachuanwu, fenxin, qianhou rufu, yong wuzhu",
         "eight rafters, centrally divided, a two-rafter beam front and back, "
         "five columns"),
    11: (8, (0, 1, 7, 8), "Bajiachuanwu, qianhou zhaqian, yong liuzhu",
         "eight rafters, a one-rafter beam front and back (four columns as drawn)"),
    12: (6, (0, 3, 6), "Liujiachuanwu, fenxin, yong sanzhu",
         "six rafters, centrally divided, three columns"),
    13: (6, (0, 2, 6), "Liujiachuanwu, rufu dui sichuanfu, yong sanzhu",
         "six rafters, a two-rafter beam abutting a four-rafter beam, three columns"),
    14: (6, (0, 2, 5, 6), "Liujiachuanwu, qianhou rufu zhaqian, yong sizhu",
         "six rafters, a two-rafter beam in front and a one-rafter beam behind, "
         "four columns"),
    15: (4, (0, 2, 4), "Sijiachuanwu, fenxin, yong sanzhu",
         "four rafters, centrally divided, three columns"),
    16: (4, (0, 1, 4), "Sijiachuanwu, zhaqian dui sanchuanfu, yong sanzhu",
         "four rafters, a one-rafter beam abutting a three-rafter beam, three columns"),
    17: (4, (0, 1, 3, 4), "Sijiachuanwu, fenxin, qianhou zhaqian, yong sizhu",
         "four rafters, a one-rafter beam front and back, four columns"),
    18: (4, (0, 4), "Sijiachuanwu, tongyan, yong erzhu",
         "four rafters, clear span, two columns"),
}

#: 1 Northern Song chi in mm (Fu p215 takes 30.5 cm)
CHI = 305.0

PARAMS = (
    ("Fen", 13.42, "mm per fen: the grade of cai (Fu p220: fifth grade, 0.44 cun, 1 cun "
                   "a tenth of a 305 mm chi); every other size here is in fen"),
    ("BayWidth", 300.0, "column spacing along the building, fen (Fu pp212, 221: a tingtang "
                        "bay up to 300 fen)"),
    ("RafterStep", 125.0, "horizontal purlin spacing across the building, fen (juan 5: "
                          "not more than 6 chi; chosen: 125 fen = 1678 mm at the fifth "
                          "grade)"),
    ("ColumnHeight", 250.0, "eaves column height, fen, under the deepest eaves beam (Fu "
                            "Table 7.1: 250)"),
    ("ColumnSize", 36.0, "column section, fen (juan 5: hall columns 2 cai 1 zhi; drawn "
                         "square)"),
    ("Beam1Depth", 21.0, "one-rafter beam (zhaqian) height, fen (juan 5: not bracketed "
                         "out, not more than 1 cai 1 zhi)"),
    ("Beam3Depth", 30.0, "two- and three-rafter beam height, fen (juan 5: a hall's "
                         "three-rafter beam 2 cai; Table 7.1 top beam 30 x 20)"),
    ("Beam4Depth", 36.0, "beam height for four rafters or more, fen (juan 5: a hall's "
                         "four- or five-rafter beam not more than 2 cai 1 zhi; longer "
                         "spans chosen the same)"),
    ("BeamThickness", 0.6667, "beam thickness as a fraction of its height (juan 5: two "
                              "thirds)"),
    ("BeamOverhang", 20.0, "beam end past the axis of the purlin it carries, fen "
                           "(chosen: past the column or post under it)"),
    ("PurlinSize", 21.0, "purlin section, fen (juan 5: hall purlins cai plus 3 fen up to "
                         "1 zhi, 18 to 21; drawn square)"),
    ("PurlinSeat", 4.0, "purlin let into the beam end, column or post top under it, fen "
                        "(chosen)"),
    ("PostSize", 24.0, "short post (shuzhu) section, fen (juan 5: palace halls 1.5 cai, "
                       "22.5 fen, others by the beam; chosen: wider than the purlin, so "
                       "its seat leaves a cheek each side)"),
    ("PostTenon", 8.0, "short post tenon length into a beam, fen (chosen)"),
    ("ColumnTenon", 12.0, "column head tenon into a beam, and a beam's tenon into a "
                          "column, fen (chosen: two from opposite faces stay apart)"),
    ("ArchitraveDepth", 30.0, "architrave (lan'e) height, fen (Fu Table 7.1: 30)"),
    ("ArchitraveWidth", 20.0, "architrave thickness, fen (Fu Table 7.1: 20)"),
    ("ArchitraveTenon", 12.0, "architrave tenon length into a column, fen (chosen)"),
    ("RafterSize", 8.0, "rafter section, fen (juan 5: hall rafters 7 to 8 fen across; "
                        "drawn square)"),
    ("RafterSpacing", 30.0, "rafter spacing along the building, fen (chosen); rounded so "
                            "the rafters share the bay evenly"),
    ("RafterHousing", 1.5, "rafter underside below the purlin top at its axis, fen "
                           "(chosen)"),
    ("RafterReach", 14.0, "rafter end past the axis of a purlin it is housed into, fen "
                          "(chosen: past the purlin's face)"),
    ("EavesOverhang", 82.0, "rafter tail past the eaves purlin axis, fen (juan 5: a 3 cun "
                            "rafter projects 3.5 chi, a 5 cun one 4 to 4.5; interpolated "
                            "for an 8 fen rafter, chosen)"),
    ("GableOverhang", 60.0, "purlins past the end frames, fen (chosen)"),
    ("RaiseFraction", 0.25, "ridge rise as a fraction of the depth between the eaves "
                            "purlins (juan 5: a third for palace halls, a quarter for "
                            "halls)"),
    ("RaiseAdd", 0.08, "added to the rise per unit of it (juan 5: a hall with cylinder "
                       "tiles 8 fen per chi, flat tiles 5, corridors 3)"),
    ("BreakFraction", 0.1, "drop of the purlin under the ridge below the straight line, "
                           "as a fraction of the rise; halved for each lower purlin "
                           "(juan 5: a tenth)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}

#: framework numbers by rafter count, for the panel and the tests
BY_RAFTERS = {n: [k for k, f in FRAMEWORKS.items() if f[0] == n] for n in (4, 6, 8, 10)}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def raise_coeffs(n):
    """[(alpha, beta)] per purlin from the front eaves (index 0) to the rear
    (index n): its height above the eaves purlin is R (alpha - BreakFraction
    beta), R the total rise. Yingzao fashi juan 5 (juzhe): the purlin under
    the ridge lies a tenth of the rise under the line from the ridge to the
    eaves purlin, each lower one under the line from the purlin just set to
    the eaves purlin by half the previous drop. Linear in R and in the
    break fraction, so the heights stay sheet expressions."""
    m = n // 2
    by_k = {0: (1.0, 0.0)}
    a, b = 1.0, 0.0
    for k in range(1, m):
        f = (m - k) / (m - k + 1)
        a, b = a * f, b * f + 1.0 / 2 ** (k - 1)
        by_k[k] = (a, b)
    by_k[m] = (0.0, 0.0)
    return [by_k[abs(m - i)] for i in range(n + 1)]


def _rank(i, n):
    """Height order of purlin i (higher nearer the ridge)."""
    return -abs(n // 2 - i)


def beam_depth_name(span):
    return "Beam1Depth" if span <= 1 else ("Beam3Depth" if span <= 3 else "Beam4Depth")


def tiers(n, cols):
    """The beam stacks of one framework (see the module doc), from the
    topology alone: {"beams": [(L, R, rank, tenoned (L?, R?))], "posts":
    [(i, beam below, beam above or None: the ridge)], "rest": {column:
    beam}, "direct": {column purlin indices carrying their purlin}}. A beam
    is (L, R) in purlin indices; its rank is the height of the purlins it
    carries."""
    cols = sorted(cols)
    beams, posts, rest = [], [], {}
    carried = {}
    for a, b in zip(cols, cols[1:]):
        levels = sorted({_rank(i, n) for i in range(a, b + 1)})
        prev = None
        for h in levels:
            idx = [i for i in range(a, b + 1) if _rank(i, n) >= h]
            L, R = idx[0], idx[-1]
            if L == R:
                if L not in (a, b):            # the ridge on a post
                    posts.append((L, prev, None))
                    carried[L] = ("post", L)
                break
            tl, tr = _rank(L, n) > h, _rank(R, n) > h
            beam = (L, R, h, (tl, tr))
            beams.append(beam)
            for end, ten in ((L, tl), (R, tr)):
                if ten:
                    continue
                carried[end] = ("beam", (L, R))
                if end in (a, b):
                    rest[end] = (L, R)
                else:
                    posts.append((end, prev, (L, R)))
            prev = (L, R)
    direct = [c for c in cols if c not in rest]
    for c in direct:
        carried[c] = ("column", c)
    missing = [i for i in range(n + 1) if i not in carried]
    if missing:
        raise ValueError("purlins %s have no support" % missing)
    return {"beams": beams, "posts": posts, "rest": rest, "direct": direct,
            "carried": carried}


def counts(values=None):
    """Rafters per bay (topology, fixed when the frame is generated)."""
    v = dict(DEFAULTS)
    v.update(values or {})
    return max(1, int(round(v["BayWidth"] / v["RafterSpacing"])))


def eaves_depth_name(n, layouts):
    """The deepest beam on the eaves tier of the frameworks used: it sets
    the eaves purlins' height (ColumnHeight is the column under it)."""
    return max((beam_depth_name(R - L) for lay in layouts.values()
                for (L, R, h, _t) in lay["beams"] if h == _rank(0, n)),
               key=lambda nm: DEFAULTS[nm])


def hall_frame(bays=3, framework=13, end_framework=None, values=None, rafters=None):
    """Members and joints of a Song hall (see module doc), ``bays`` bays
    along the building, ``framework`` (Fu Fig 9.4 number) for every
    transverse frame, ``end_framework`` for the two gable frames (same
    rafter count); ``rafters`` per bay and step (topology; default from
    RafterSpacing). Returns (members, joints, [])."""
    bays = int(bays)
    if bays < 1:
        raise ValueError("a hall needs at least one bay")
    if framework not in FRAMEWORKS:
        raise ValueError("framework must be one of 1 to 18 (Fu Fig 9.4)")
    end_framework = framework if end_framework in (None, 0) else end_framework
    if end_framework not in FRAMEWORKS:
        raise ValueError("end framework must be one of 1 to 18 (Fu Fig 9.4)")
    n = FRAMEWORKS[framework][0]
    if FRAMEWORKS[end_framework][0] != n:
        raise ValueError("the end framework must have the same number of rafters "
                         "(%d) as the others (Fu p260)" % n)
    vals = dict(DEFAULTS)
    vals.update(values or {})
    fw_of = [end_framework if f in (0, bays) else framework for f in range(bays + 1)]
    layouts = {k: tiers(n, FRAMEWORKS[k][1]) for k in set(fw_of)}
    _check(vals, n, layouts)
    nr = int(rafters) if rafters else counts(vals)
    members, joints = [], []
    m = n // 2

    def F(term):
        """A fen expression in mm."""
        return "(%s) * %s" % (term, p("Fen"))
    B = F(p("BayWidth"))
    s = p("RafterStep")

    def y(i):
        return F("%d * %s" % (i, s))

    # ---- heights (fen): purlin tops on the juzhe profile
    eaves_depth = eaves_depth_name(n, layouts)
    p0 = _sum(p("ColumnHeight"), p(eaves_depth), p("PurlinSize"), "-" + p("PurlinSeat"))
    rise = "(%d * %s * %s * (1 + %s))" % (n, s, p("RaiseFraction"), p("RaiseAdd"))
    coef = raise_coeffs(n)

    def ptop(i):
        a, b = coef[i]
        if a == 0 and b == 0:
            return p0
        return _sum(p0, "%s * (%r - %s * %r)" % (rise, a, p("BreakFraction"), b))

    def seat(i):
        """Top of a beam, column or post carrying purlin i (fen)."""
        return _sum(ptop(i), "-" + p("PurlinSize"), p("PurlinSeat"))

    def x_of(f):
        return F("%d * %s" % (f, p("BayWidth")))

    # ---- purlins, one bay long
    def purlin(i, k):
        return "Purlin%d_%d" % (i, k)
    for i in range(n + 1):
        z = F(_sum(ptop(i), "-%s / 2" % p("PurlinSize")))
        for k in range(bays):
            x0 = x_of(k) if k > 0 else _sum(x_of(0), "-" + F(p("GableOverhang")))
            x1 = (x_of(k + 1) if k < bays - 1
                  else _sum(x_of(bays), F(p("GableOverhang"))))
            members.append(MemberDef(purlin(i, k), (x0, y(i), z), (x1, y(i), z),
                                     F(p("PurlinSize")), F(p("PurlinSize")),
                                     role="purlin"))

    def pieces_at(i, f):
        return [purlin(i, k) for k in (f - 1, f) if 0 <= k < bays]

    mt = {"JointType": "MortiseTenon", "Through": False, "Pegs": 0}
    seat_j = {"JointType": "Trench"}

    # ---- transverse frames
    for f in range(bays + 1):
        x = x_of(f)
        lay = layouts[fw_of[f]]
        cols = FRAMEWORKS[fw_of[f]][1]
        bname = {}
        btop = {}
        for (L, R, h, (tl, tr)) in lay["beams"]:
            nm = "Beam%d_%d_%d" % (f, L, R)
            bname[(L, R)] = nm
            d = p(beam_depth_name(R - L))
            carry = R if tl else L
            top = seat(carry)
            btop[(L, R)] = top
            zc = F(_sum(top, "-%s / 2" % d))
            ya = y(L) if tl else _sum(y(L), "-" + F(p("BeamOverhang")))
            yb = y(R) if tr else _sum(y(R), F(p("BeamOverhang")))
            members.append(MemberDef(nm, (x, ya, zc), (x, yb, zc),
                                     F("%s * %s" % (d, p("BeamThickness"))), F(d),
                                     role="tie"))
            for end, ten in ((L, tl), (R, tr)):
                if ten:
                    joints.append(JointDef("%sCol%d" % (nm, end), nm,
                                           "Column%d_%d" % (f, end),
                                           dict(mt, TenonLength=F(p("ColumnTenon")))))
                else:
                    for pc in pieces_at(end, f):
                        joints.append(JointDef("%s%s" % (nm, pc), nm, pc, dict(seat_j)))
        for c in cols:
            nm = "Column%d_%d" % (f, c)
            if c in lay["rest"]:
                L, R = lay["rest"][c]
                top = _sum(btop[(L, R)], "-" + p(beam_depth_name(R - L)))
                joints.append(JointDef(nm + "Head", nm, bname[(L, R)],
                                       dict(mt, TenonLength=F(p("ColumnTenon")),
                                            TenonAlign="Mortise member axis")))
            else:
                top = seat(c)
                for pc in pieces_at(c, f):
                    joints.append(JointDef("%s%s" % (nm, pc), nm, pc, dict(seat_j)))
            members.append(MemberDef(nm, (x, y(c), "0"), (x, y(c), F(top)),
                                     F(p("ColumnSize")), F(p("ColumnSize")), role="post"))
        for (i, below, above) in lay["posts"]:
            nm = "Post%d_%d" % (f, i)
            foot = btop[below]
            if above is None:
                top = seat(i)
            else:
                L, R = above
                top = _sum(btop[above], "-" + p(beam_depth_name(R - L)))
            members.append(MemberDef(nm, (x, y(i), F(foot)), (x, y(i), F(top)),
                                     F(p("PostSize")), F(p("PostSize")), role="shuzhu"))
            pt = dict(mt, TenonLength=F(p("PostTenon")))
            pt["TenonAlign"] = "Mortise member axis"
            joints.append(JointDef(nm + "Foot", nm, bname[below], dict(pt)))
            if above is None:
                for pc in pieces_at(i, f):
                    joints.append(JointDef("%s%s" % (nm, pc), nm, pc, dict(seat_j)))
            else:
                joints.append(JointDef(nm + "Head", nm, bname[above], dict(pt)))

    # ---- architraves between column tops along the building
    def col_top(f, c):
        lay = layouts[fw_of[f]]
        if c in lay["rest"]:
            L, R = lay["rest"][c]
            return _sum(seat(L if _rank(L, n) <= _rank(R, n) else R),
                        "-" + p(beam_depth_name(R - L)))
        return seat(c)
    for f in range(bays):
        for c in sorted(set(FRAMEWORKS[fw_of[f]][1]) & set(FRAMEWORKS[fw_of[f + 1]][1])):
            t0, t1 = col_top(f, c), col_top(f + 1, c)
            # columns of different heights (gable frames of another
            # framework): the architrave hangs from the lower top (chosen
            # when the hall is generated)
            if evaluate(F(t1), vals) < evaluate(F(t0), vals):
                t0 = t1
            nm = "Architrave%d_%d" % (c, f)
            z = F(_sum(t0, "-%s / 2" % p("ArchitraveDepth")))
            members.append(MemberDef(nm, (x_of(f), y(c), z), (x_of(f + 1), y(c), z),
                                     F(p("ArchitraveWidth")), F(p("ArchitraveDepth")),
                                     role="architrave"))
            at = dict(mt, TenonLength=F(p("ArchitraveTenon")),
                      TenonWidth=F("%s / 2" % p("ArchitraveDepth")))
            joints.append(JointDef(nm + "A", nm, "Column%d_%d" % (f, c), dict(at)))
            joints.append(JointDef(nm + "B", nm, "Column%d_%d" % (f + 1, c), dict(at)))

    # ---- rafters, one per step, housed into the purlins at both ends
    h = p("RafterHousing")
    for k in range(bays):
        for j in range(n):
            slope = "(((%s) - (%s)) / %s)" % (ptop(j + 1), ptop(j), s)
            up = "(%s / 2) * sqrt(1 + %s * %s)" % (p("RafterSize"), slope, slope)
            lo = p("EavesOverhang") if j == 0 else p("RafterReach")
            hi = p("EavesOverhang") if j == n - 1 else p("RafterReach")

            # the underside meets each purlin's downhill top edge RafterHousing
            # down, so the housing is a shallow wedge at any pitch
            edge = "%s%s * %s / 2" % ("" if j < m else "-", slope, p("PurlinSize"))

            def zat(dy):
                """Rafter axis (fen) at dy fen past purlin j's axis."""
                return _sum(ptop(j), "%s * (%s)" % (slope, dy), edge, "-" + h, up)
            for r in range(nr):
                off = 0.25 if j % 2 == 0 else -0.25
                xr = _sum(x_of(k), F("(%r) * %s / %d" % (r + 0.5 + off, p("BayWidth"), nr)))
                nm = "Rafter%d_%d_%d" % (k, j, r)
                members.append(MemberDef(
                    nm, (xr, _sum(y(j), "-" + F(lo)), F(zat("-" + lo))),
                    (xr, _sum(y(j + 1), F(hi)), F(zat(_sum(s, hi)))),
                    F(p("RafterSize")), F(p("RafterSize")), role="rafter"))
                for i in (j, j + 1):
                    joints.append(JointDef("%sP%d" % (nm, i), purlin(i, k), nm,
                                           dict(seat_j)))
    for jd in joints:
        jd.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def heights(n, values=None):
    """Purlin tops above the eaves purlin top (mm), front eaves to rear."""
    v = dict(DEFAULTS)
    v.update(values or {})
    R = n * v["RafterStep"] * v["RaiseFraction"] * (1 + v["RaiseAdd"])
    return [R * (a - v["BreakFraction"] * b) * v["Fen"] for a, b in raise_coeffs(n)]


def _check(v, n, layouts):
    """Refuse a hall that cannot be built."""
    if v["Fen"] <= 0 or v["RafterStep"] <= 0 or v["BayWidth"] <= 0:
        raise ValueError("Fen, RafterStep and BayWidth must be positive")
    if v["RafterStep"] * v["Fen"] > 6 * CHI + 1e-6:
        raise ValueError("rafters more than 6 chi apart (%.0f mm): Yingzao fashi juan 5 "
                         "allows 6 chi (%.0f mm); a smaller RafterStep"
                         % (v["RafterStep"] * v["Fen"], 6 * CHI))
    if v["RaiseFraction"] <= 0:
        raise ValueError("RaiseFraction must be positive")
    H = [h / v["Fen"] for h in heights(n, v)]
    m = n // 2
    if any(H[i + 1] <= H[i] + 1e-9 for i in range(m)):
        raise ValueError("BreakFraction too large: a purlin would not lie above the one "
                         "below it")
    depth = {nm: v[nm] for nm in ("Beam1Depth", "Beam3Depth", "Beam4Depth")}
    for lay in layouts.values():
        for (i, below, above) in lay["posts"]:
            if above is None:
                continue
            L, R = above
            k_below = next(b for b in lay["beams"] if (b[0], b[1]) == below)
            gap = (H[i] - H[k_below[0] if not k_below[3][0] else k_below[1]]
                   - depth[beam_depth_name(R - L)])
            if gap < 2 * 1e-9 + 1.0:
                raise ValueError("the beams stack too tight: a short post under purlin %d "
                                 "would be %.1f fen long; shallower beams or a steeper "
                                 "roof (RaiseFraction)" % (i, gap))
    # rafters pass over beam ends, column and post tops under the purlins:
    # on the purlin's downhill side the rafter drops over the support's reach
    clear = v["PurlinSize"] - v["PurlinSeat"] - v["RafterHousing"]
    reach = {"beam": v["BeamOverhang"], "column": v["ColumnSize"] / 2,
             "post": v["PostSize"] / 2}
    slopes = [(H[j + 1] - H[j]) / v["RafterStep"] for j in range(n)]
    for lay in layouts.values():
        for i, (kind, _what) in lay["carried"].items():
            if i == 0:
                down = [slopes[0]]
            elif i == n:
                down = [slopes[-1]]
            else:
                down = ([slopes[i - 1]] if i <= m else []) + ([slopes[i]] if i >= m else [])
            e = reach[kind]
            for sl in down:
                if abs(sl) * (e - v["PurlinSize"] / 2) >= clear:
                    raise ValueError(
                        "the rafters would run into the %s under purlin %d: purlin %.0f "
                        "deep seated %.0f leaves %.1f fen, the rafter drops %.1f over "
                        "%.0f fen; a larger PurlinSize or a smaller %s"
                        % ({"beam": "beam end"}.get(kind, kind + " top"), i,
                           v["PurlinSize"], v["PurlinSeat"], clear,
                           abs(sl) * (e - v["PurlinSize"] / 2), e,
                           {"beam": "BeamOverhang", "column": "ColumnSize",
                            "post": "PostSize"}[kind]))
    if v["BeamOverhang"] < v["ColumnSize"] / 2:
        raise ValueError("a beam resting on a column must reach past it: BeamOverhang at "
                         "least %.0f fen" % (v["ColumnSize"] / 2))
    if v["EavesOverhang"] <= v["RafterReach"]:
        raise ValueError("EavesOverhang must be longer than RafterReach")


def member_frames(members, values=None):
    """{name: core.MemberFrame} at the given parameter values."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    out = {}
    for mdef in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        out[mdef.name] = core.member_frame(tuple(ev(c) for c in mdef.start),
                                           tuple(ev(c) for c in mdef.end),
                                           ev(mdef.width), ev(mdef.height), ev(mdef.roll))
    return out


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "FRAMEWORKS", "hall_frame", "member_frames",
           "evaluate", "counts", "tiers", "raise_coeffs", "heights", "eaves_depth_name"]
