"""New England cape frame generator (pure Python, no FreeCAD import):
the worked example of Stewart Elliott and Eugenie Wallas, The Timber
Framing Book (Housesmiths Press 1977), "Frame Design and Your Timber Order"
(pp136-143): a 26 x 32 ft cape with a central chimney bay, a principal
rafter and purlin roof. Printed pages; PDF page = printed + 12 up to p75,
printed + 11 from p84. Sources and what is chosen: docs/cape-sources.md.

``cape_frame(values, ridge)`` returns members and joints like
``square_rule.core_frame``: every coordinate and size an expression in the
parameters (``PARAMS``), bound to the FrameParams sheet by
``features.make_cape``, so the frame stays parametric. The topology (the
number of joists, rafter pairs and purlins, which middle bay joists the
chimney opening leaves out) is fixed when the frame is generated.

Layout: x runs along the house from the west gable, y across it from the
front wall, z up from the sill top (the first floor deck). Every wall's
timbers are flush on the outside.

What is built (pp138-143, joints from ch. 6 and 7):
- sills 8 x 8, half lapped at the corners (p39), the long sills on top;
- two first floor chimney girts 8 x 10 across the house, 8 ft apart in the
  middle (p140), let into the long sills with the book's dovetail (a
  haunched half lap with the dovetail on top, pp46-49), through to the
  outside face;
- first floor joists 4 x 8 on 2 ft centres (p141) along the house between
  the end sills and the chimney girts, left out where they would fall in
  the chimney opening (the masonry, p139), each let in with an L-shaped
  half lap (the end reduced to half its depth, p39) half the receiving
  timber long; 3 in. into a timber fed from both sides (p41), here 2 in.
  into the 8 in. chimney girts (chosen: the book's 6 in. between the
  mortises cannot be had in an 8 in. girt);
- eight 7 x 9 posts, one at each major intersection (p141): the corner
  posts with full-width tenons (p31) into the long sills and up into the
  plates, the chimney posts with central tenons (p31: intermediate posts)
  down into the chimney girts' ends and up into the plates; tenons 4 in.
  long (p31), 3 in. thick by the 2 in. rule (p34), one peg a third of the
  tenon (p60) except at the chimney post feet (a peg there would run along
  the girt into the sill);
- plates and second floor girts 7 x 9 over the posts, half lapped where
  they meet (the girts on top, pp39, 44); two summers 8 x 12 laid flat
  (p13: 12 to 17 1/2 in. wide; the girts 1 in. deeper, p29) from the end
  girts to the chimney girts, dovetailed into both, through;
- second floor joists 6 x 6 on 2 ft centres across the house from the
  plates to the summers in the end bays (p142: 20 of 13 ft), L-shaped half
  laps, 3 in. into the summer from both sides (p41);
- braces 4 x 4, 4 ft long at 45 deg, two at each post (p143), flush with
  the outside, a central tenon 2 in. thick 1 in. off the outside face
  (p59), 3 in. long (p57 figure), one 1 in. peg;
- principal rafters 6 x 8 on 8 ft centres (five pairs, p142), birdsmouthed
  over the plates (pp98-101), joined at the peak with a mortise and tenon
  (TongueFork: the tenon 2 in. thick by the 2 in. rule, pegged, pp95-97),
  a collar tie 4 x 8 lapped onto every pair 7 ft above the deck (p143);
- purlins 4 x 4 on 4 ft centres down the slope from the peak (pp97-98,
  p142), their tops flush with the rafters', housed 2 in. into the
  rafters at each end (the shed's 4x4x2 pockets, p154); the ridge pole a 4
  x 4 corner up in the peak between the pairs (p90, pp102-106), housed
  likewise into both rafters of a pair (``ridge``; 12 / 12 only: at other
  pitches its top would be cut to the pitch, p103, not built, so a ridge
  pole is refused at generation. A later pitch edit in the sheet keeps the
  pole, its pockets then closed over it).

Not built: sill and plate splices (the order lists 12 and 13 ft sills and
plates, joined over posts, p40), the two small tenons that tie three
timbers over a corner post (p44), the half dovetail of the collar (a half
lap here), braces between rafters and purlins (p55, no sizes), the floor
decks, the chimney and stairs.
"""

import math

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _mul, _sum, p
from .joints.half_lap import _depth_axis

TRADITION = traditions.NEW_ENGLAND.name
IN = core.INCH
FT = 12 * IN

PARAMS = (
    ("Length", 32 * FT, "outside length of the house along the ridge (p140: 26 x 32 cape)"),
    ("Width", 26 * FT, "outside width across the house (p140)"),
    ("ChimneyBay", 8 * FT, "centre to centre of the two chimney girts, the middle bay "
                           "(p140: 8 ft apart, 12 ft from each end)"),
    ("ChimneyOpening", 6 * FT, "width across the house of the chimney opening where the "
                               "middle bay's first floor joists are left out (p139 plan: "
                               "10 / 6 / 10 ft)"),
    ("SillWidth", 8 * IN, "sill width (p141: 8 x 8)"),
    ("SillDepth", 8 * IN, "sill depth"),
    ("SillSplice", 8 * IN, "length of each sill splice, a half lap with both halves "
                           "alike (p40); chosen: one sill width, the corner lap's "
                           "length (p39)"),
    ("SillSpliceGap", 0.0, "wood between a long sill's splice and the chimney girt's "
                           "housing (chosen: 0, so the middle piece is the order's 10 "
                           "ft)"),
    ("FloorGirtWidth", 8 * IN, "first floor chimney girt width (p141: 8 x 10)"),
    ("FloorGirtDepth", 10 * IN, "first floor chimney girt depth"),
    ("FloorJoistWidth", 4 * IN, "first floor joist width (p141: 4 x 8)"),
    ("FloorJoistDepth", 8 * IN, "first floor joist depth"),
    ("FloorJoistSpacing", 2 * FT, "first floor joist centres (p141: 2 ft)"),
    ("FloorJoistReach", 2 * IN, "first floor joist lap into a chimney girt fed from both "
                                "sides (chosen; p41 wants 6 in. between the mortises, "
                                "which an 8 in. girt cannot give)"),
    ("PostWidth", 7 * IN, "post size across the wall (p142: 7 x 9)"),
    ("PostDepth", 9 * IN, "post size along the wall"),
    ("PostHeight", 87 * IN, "sill top to the plate's underside (chosen: the order's 8 ft "
                            "posts, p142, hold the body and both 4 in. tenons)"),
    ("PlateWidth", 7 * IN, "plate width (p142: 7 x 9)"),
    ("PlateDepth", 9 * IN, "plate depth; the second floor girts are as deep"),
    ("GirtWidth", 7 * IN, "second floor girt width (p142: 7 x 9)"),
    ("SummerWidth", 12 * IN, "summer width, laid flat (p142: 8 x 12; p13: 12 to 17 1/2 in. "
                             "wide)"),
    ("SummerDepth", 8 * IN, "summer depth (the girts 1 in. deeper, p29)"),
    ("JoistWidth", 6 * IN, "second floor joist section, square (p142: 6 x 6)"),
    ("JoistSpacing", 2 * FT, "second floor joist centres (p142: 2 ft)"),
    ("Haunch", 1.5 * IN, "dovetail haunch: the whole section let in (pp28, 46-47: 1 1/2 "
                         "in.)"),
    ("PostTenon", 4 * IN, "post tenon length (p31: half the receiving timber, 4 in.)"),
    ("Relish", 2 * IN, "wood left beyond a corner post's tenon at the timber's end "
                       "(chosen; the book draws the tenon full width)"),
    ("Peg", 4 * IN / 3, "peg in the 4 in. post and peak tenons (p60: a third of the "
                        "tenon)"),
    ("BraceWidth", 4 * IN, "brace section, square (p143: 4 x 4)"),
    ("BraceLength", 4 * FT, "brace stock length, long point to long point (p143: 4 ft; "
                            "at 45 deg each leg is sqrt(8) ft from the inside corner, "
                            "p58)"),
    ("BraceTenon", 3 * IN, "brace tenon length (p57 figure: 3)"),
    ("BraceTenonThickness", 2 * IN, "brace tenon thickness (p59: a 2 in. mortise 1 in. "
                                    "off the outside of a 7 in. post)"),
    ("BracePeg", 1 * IN, "brace peg (p60: a third of the 3 in. tenon)"),
    ("RafterWidth", 6 * IN, "principal rafter width (p142: 6 x 8)"),
    ("RafterDepth", 8 * IN, "principal rafter depth"),
    ("RafterSpacing", 8 * FT, "principal rafter centres (p142: 8 ft, five pairs)"),
    ("Pitch", 12.0, "roof pitch, rise per 12 run (p143: 13 ft rise on the 26 ft width)"),
    ("RafterTail", 12 * IN, "rafter tail past the plate's outer face, level (chosen; p100 "
                            "draws an overhang without a size)"),
    ("BirdsmouthDepth", 8 * IN / 3, "rafter underside this far below the plate top at "
                                    "its outer face (chosen: a third of the rafter; the "
                                    "book seats the whole plate, pp98-99)"),
    ("PeakTenon", 2 * IN, "peak tenon thickness (2 in. rule, p34: 6 less 4)"),
    ("CollarWidth", 4 * IN, "collar tie section (p143: 4 x 8)"),
    ("CollarDepth", 8 * IN, "collar tie depth"),
    ("CollarHeight", 7 * FT, "deck (plate top) to the collar's underside (p143: 7 ft)"),
    ("CollarDovetail", 1 * IN, "half dovetail on each collar end (p22: collar ties join "
                               "the rafters with a half dovetail): the upper edge narrowed "
                               "this much at the shoulder (chosen; the book gives no "
                               "size); 0 = a plain half lap"),
    ("PurlinWidth", 4 * IN, "purlin and ridge pole section, square (p143: 4 x 4)"),
    ("PurlinSpacing", 4 * FT, "purlin centres down the rafter top from the peak (p142: 4 "
                              "ft; laid out from the peak, p97)"),
    ("RoofBraceReach", 2 * FT, "roof brace head along the purlin from the rafter's face "
                               "(chosen; p55 asks for braces between rafters and "
                               "purlins in a straight run gable roof, no sizes)"),
    ("RoofBraceDrop", 2 * FT, "roof brace foot down the rafter from the purlin's lower "
                              "face (chosen)"),
    ("RoofBraceTenon", 2 * IN, "roof brace tenon depth into rafter and purlin (chosen: "
                               "half the 4 in. purlin)"),
    ("PurlinPocket", 2 * IN, "purlin and ridge pole housing into the rafter (shed p154: "
                             "4x4x2 pockets)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def _slope(v):
    r = v["Pitch"] / 12.0
    return r, math.sqrt(1 + r * r)


def counts(values=None):
    """(rafter pair spaces, purlins per slope): the topology."""
    v = dict(DEFAULTS)
    v.update(values or {})
    n_raft = max(1, int(round(v["Length"] / v["RafterSpacing"])))
    r, k = _slope(v)
    run = v["Width"] / 2 * k                     # peak to the plate's outer top edge
    n_purl = max(0, int((run - v["PurlinWidth"]) / v["PurlinSpacing"]))
    return n_raft, n_purl


def floor_joists(values=None):
    """y of the first floor joists (all bays) and of the middle bay's,
    the chimney opening left out: the topology."""
    v = dict(DEFAULTS)
    v.update(values or {})
    n = max(2, int(round(v["Width"] / v["FloorJoistSpacing"])))
    ys = [kk * v["Width"] / n for kk in range(1, n)]
    mid = [kk for kk, y in enumerate(ys, start=1)
           if abs(y - v["Width"] / 2) >= v["ChimneyOpening"] / 2 - 1e-6]
    return n, list(range(1, n)), mid


def upper_joists(values=None):
    """x of the second floor joists in the west bay (the east bay mirrors
    them): multiples of JoistSpacing clear of both girts."""
    v = dict(DEFAULTS)
    v.update(values or {})
    x_girt = (v["Length"] - v["ChimneyBay"]) / 2
    lo = v["GirtWidth"] + v["JoistWidth"] / 2
    hi = x_girt - v["GirtWidth"] / 2 - v["JoistWidth"] / 2
    out, kk = [], 1
    while kk * v["JoistSpacing"] <= hi + 1e-6:
        if kk * v["JoistSpacing"] >= lo - 1e-6:
            out.append(kk)
        kk += 1
    return out


def _lap_flip(fr, a, b, a_on_top):
    """HalfLap's LapFlip so that member a keeps its upper part (a_on_top)
    or its lower part: HalfLap cuts a from below along a's depth axis
    turned to the lap normal, unless flipped."""
    fa, fb = fr[a], fr[b]
    n = fa.x.cross(fb.x).normalized()
    ax = _depth_axis(fa, n, "a")[0]
    if n.dot(ax) < 0:
        n = -n
    up = n.z > 0
    return up != a_on_top


def cape_frame(values=None, ridge=True, splices=True, roof_braces=False,
               brace_purlin=None):
    """Members and joints of Elliott and Wallas's cape (see module doc).
    ``splices``: sills in the order's pieces, spliced (p40); ``roof_braces``:
    braces between rafters and purlins (p55) to purlin ``brace_purlin``
    (1 = nearest the peak; None: ``roof_brace_purlin``). Returns
    (members, joints, [])."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    _check(vals, ridge)
    n_raft, n_purl = counts(vals)
    nfj, fj_all, fj_mid = floor_joists(vals)
    uj = upper_joists(vals)
    members, joints = [], []
    L, W = p("Length"), p("Width")
    S, SD = p("SillWidth"), p("SillDepth")
    PW, PD = p("PostWidth"), p("PostDepth")
    PH = p("PostHeight")
    r = "(%s / 12)" % p("Pitch")
    k = "sqrt(1 + %s * %s)" % (r, r)

    def h(e):
        return "(%s) / 2" % e

    def back(y):                      # mirror across the house
        return _sum(W, "-(%s)" % y)

    # ---- sills: the long sills on top at the corners
    zs = "-" + h(SD)
    # (splices: p40, the long sills in three pieces with the splices just
    # outside the chimney girts, the end sills in two between two joists;
    # the order's 12 / 10 / 12 and 13 / 13 ft pieces, p141)
    xg = [_sum(h(L), "-" + h(p("ChimneyBay"))), _sum(h(L), h(p("ChimneyBay")))]
    off = "(%s)" % _sum(h(p("FloorGirtWidth")), p("SillSpliceGap"), h(p("SillSplice")))
    xsp = [_sum(xg[0], "-" + off), _sum(xg[1], off)]
    km = nfj // 2
    ysp = "(%s * %s / %d)" % (km + 0.5, W, nfj)
    sill_splices = []

    def sill_run(name, a, b, cuts, at):
        # a, b: end points as functions of the run coordinate
        pts = ["0"] + (cuts if splices else []) + [at]
        names = [name] if len(pts) == 2 else ["%s%d" % (name, i + 1)
                                               for i in range(len(pts) - 1)]
        for i, nm in enumerate(names):
            members.append(MemberDef(nm, a(pts[i]), a(pts[i + 1]), S, SD, role="sill"))
        for i in range(len(names) - 1):
            sill_splices.append(("%sSplice%d" % (name, i + 1), names[i], names[i + 1]))
        return names

    pieces = {
        "SillFront": sill_run("SillFront", lambda x: (x, h(S), zs), None, xsp, L),
        "SillBack": sill_run("SillBack", lambda x: (x, back(h(S)), zs), None, xsp, L),
        "SillWest": sill_run("SillWest", lambda y: (h(S), y, zs), None, [ysp], W),
        "SillEast": sill_run("SillEast", lambda y: (_sum(L, "-" + h(S)), y, zs), None,
                             [ysp], W),
    }

    def sill_at(name, where):
        """The piece of a sill at 'start', 'middle' or 'end' (or a joist index
        kk on an end sill)."""
        ps = pieces[name]
        if len(ps) == 1:
            return ps[0]
        if where == "start":
            return ps[0]
        if where == "end":
            return ps[-1]
        if where == "middle":
            return ps[1]
        return ps[0] if where <= km else ps[1]
    # ---- first floor chimney girts, tops flush with the sills, through
    zfg = "-" + h(p("FloorGirtDepth"))
    for i, x in enumerate(xg, start=1):
        members.append(MemberDef("FloorGirt%d" % i, (x, "0", zfg), (x, W, zfg),
                                 p("FloorGirtWidth"), p("FloorGirtDepth"), role="girt"))
    # ---- first floor joists along the house, tops flush
    zfj = "-" + h(p("FloorJoistDepth"))
    fjy = {kk: "(%d * %s / %d)" % (kk, W, nfj) for kk in fj_all}
    bays = (("W", h(S), xg[0], fj_all, "SillWest", "FloorGirt1"),
            ("M", xg[0], xg[1], fj_mid, "FloorGirt1", "FloorGirt2"),
            ("E", xg[1], _sum(L, "-" + h(S)), fj_all, "FloorGirt2", "SillEast"))
    floor = []
    for tag, x0, x1, ks, m0, m1 in bays:
        for kk in ks:
            nm = "FloorJoist%s%d" % (tag, kk)
            members.append(MemberDef(nm, (x0, fjy[kk], zfj), (x1, fjy[kk], zfj),
                                     p("FloorJoistWidth"), p("FloorJoistDepth"),
                                     role="joist"))
            floor.append((nm, sill_at(m0, kk) if m0.startswith("Sill") else m0,
                          sill_at(m1, kk) if m1.startswith("Sill") else m1))
    # ---- posts: corners and chimney posts, the 7 in. across the wall
    xc = [h(PD), xg[0], xg[1], _sum(L, "-" + h(PD))]
    posts = []
    for sn, y in (("F", h(PW)), ("B", back(h(PW)))):
        for i, x in enumerate(xc):
            nm = "Post%s%d" % (sn, i + 1)
            posts.append((nm, sn, i))
            members.append(MemberDef(nm, (x, y, "0"), (x, y, PH), PW, PD, role="post"))
    # ---- plates and second floor girts on the posts, tops level
    zt = _sum(PH, p("PlateDepth"))                       # second floor deck
    zp = _sum(PH, h(p("PlateDepth")))
    PlW, GW = p("PlateWidth"), p("GirtWidth")
    members.append(MemberDef("PlateFront", ("0", h(PlW), zp), (L, h(PlW), zp), PlW,
                             p("PlateDepth"), role="plate"))
    members.append(MemberDef("PlateBack", ("0", back(h(PlW)), zp), (L, back(h(PlW)), zp),
                             PlW, p("PlateDepth"), role="plate"))
    xgirt = [h(GW), xg[0], xg[1], _sum(L, "-" + h(GW))]
    girts = ["GirtWest", "ChimneyGirt1", "ChimneyGirt2", "GirtEast"]
    for nm, x in zip(girts, xgirt):
        members.append(MemberDef(nm, (x, "0", zp), (x, W, zp), GW, p("PlateDepth"),
                                 role="girt"))
    # ---- summers, laid flat, tops flush, through both girts
    zsum = _sum(zt, "-" + h(p("SummerDepth")))
    members.append(MemberDef("SummerWest", ("0", h(W), zsum),
                             (_sum(xg[0], h(GW)), h(W), zsum), p("SummerWidth"),
                             p("SummerDepth"), role="summer"))
    members.append(MemberDef("SummerEast", (_sum(xg[1], "-" + h(GW)), h(W), zsum),
                             (L, h(W), zsum), p("SummerWidth"), p("SummerDepth"),
                             role="summer"))
    # ---- second floor joists across the house, plate to summer
    JW = p("JoistWidth")
    zj = _sum(zt, "-" + h(JW))
    upper = []
    for kk in uj:
        for tag, x in (("W", _mul(kk, p("JoistSpacing"))),
                       ("E", _sum(L, "-%d * %s" % (kk, p("JoistSpacing"))))):
            summer = "Summer" + ("West" if tag == "W" else "East")
            for sn, y0, y1, plate in (("F", h(PlW), h(W), "PlateFront"),
                                      ("B", back(h(PlW)), h(W), "PlateBack")):
                nm = "Joist%s%d%s" % (tag, kk, sn)
                members.append(MemberDef(nm, (x, y0, zj), (x, y1, zj), JW, JW,
                                         role="joist"))
                upper.append((nm, plate, summer))
    # ---- braces: legs to the long points sqrt(8) ft from the inside corner
    # (p58), the axis half the brace depth nearer the corner; flush outside
    BW = p("BraceWidth")
    leg = "(%s / sqrt(2) - %s / 2 * sqrt(2))" % (p("BraceLength"), BW)
    braces = []
    for nm, sn, i in posts:
        x = xc[i]
        yb = h(BW) if sn == "F" else back(h(BW))
        plate = "PlateFront" if sn == "F" else "PlateBack"
        for d in (1, -1):
            if (i == 0 and d < 0) or (i == 3 and d > 0):
                continue
            face = _sum(x, ("" if d > 0 else "-") + h(PD))
            x2 = _sum(face, ("" if d > 0 else "-") + leg)
            bn = "Brace%s%s" % (nm[4:], "E" if d > 0 else "W")
            members.append(MemberDef(bn, (face, yb, _sum(PH, "-" + leg)), (x2, yb, PH),
                                     BW, BW, role="brace"))
            braces.append((bn, nm, plate))
        if i in (0, 3):                        # along the end wall to the end girt
            xb = h(BW) if i == 0 else _sum(L, "-" + h(BW))
            y0 = PW if sn == "F" else back(PW)
            y2 = _sum(y0, leg) if sn == "F" else _sum(y0, "-" + leg)
            bn = "Brace%sEnd" % nm[4:]
            members.append(MemberDef(bn, (xb, y0, _sum(PH, "-" + leg)), (xb, y2, PH),
                                     BW, BW, role="brace"))
            braces.append((bn, nm, girts[i]))
    # ---- principal rafters: underside BirdsmouthDepth under the plate top
    # at its outer face, a level tail RafterTail past it, axes meeting over
    # the middle
    RD, RW = p("RafterDepth"), p("RafterWidth")
    z0 = _sum(zt, "-" + p("BirdsmouthDepth"), "%s * %s / 2" % (RD, k))   # axis at y = 0

    def za(y):
        return _sum(z0, "%s * (%s)" % (r, y))

    rx = [h(RW)] + ["(%d * %s / %d)" % (kk, L, n_raft) for kk in range(1, n_raft)] \
        + [_sum(L, "-" + h(RW))]
    tail = "-" + p("RafterTail")
    pairs = []
    for kk, x in enumerate(rx, start=1):
        a, b = "Rafter%dF" % kk, "Rafter%dB" % kk
        members.append(MemberDef(a, (x, tail, za(tail)), (x, h(W), za(h(W))), RW, RD,
                                 role="rafter"))
        members.append(MemberDef(b, (x, back(tail), za(tail)), (x, h(W), za(h(W))), RW,
                                 RD, role="rafter"))
        pairs.append((x, a, b))
    # collars: underside CollarHeight over the deck, flush with one rafter
    # face (the inside one at the gables, the west one elsewhere), from
    # rafter axis to rafter axis
    CW, CD = p("CollarWidth"), p("CollarDepth")
    zc = _sum(zt, p("CollarHeight"), h(CD))
    yc = "((%s) - (%s)) / %s" % (zc, z0, r)
    for kk, (x, a, b) in enumerate(pairs, start=1):
        s = "" if kk == 1 else "-"
        xcl = _sum(x, s + "(%s - %s) / 2" % (RW, CW))
        members.append(MemberDef("Collar%d" % kk, (xcl, yc, zc), (xcl, back(yc), zc), CW,
                                 CD, role="collar"))
    # purlins: tops flush with the rafter tops, PurlinSpacing apart down the
    # top from the peak; faces square to the slope
    PuW, PP = p("PurlinWidth"), p("PurlinPocket")
    ztop_peak = _sum(za(h(W)), "%s * %s / 2" % (RD, k))     # rafter tops meet here
    roll = "atan(%s)" % r
    purlins = []
    for kk in range(len(pairs) - 1):
        xa = _sum(pairs[kk][0], h(RW), "-" + PP)
        xb = _sum(pairs[kk + 1][0], "-" + h(RW), PP)
        for j in range(1, n_purl + 1):
            s_ = _mul(j, p("PurlinSpacing"))
            # the purlin's top centre s_ down the top line, its axis half a
            # purlin square to the slope below that
            yy = _sum(h(W), "-(%s) / %s" % (s_, k), "(%s) / 2 * %s / %s" % (PuW, r, k))
            zz = _sum(ztop_peak, "-(%s) * %s / %s" % (s_, r, k), "-(%s) / 2 / %s" % (PuW, k))
            for sn, y, rl, side in (("F", yy, roll, 1), ("B", back(yy), "-" + roll, 2)):
                nm = "Purlin%d%s%d" % (kk + 1, sn, j)
                members.append(MemberDef(nm, (xa, y, zz), (xb, y, zz), PuW, PuW, rl,
                                         role="purlin"))
                purlins.append((nm, pairs[kk][side], pairs[kk + 1][side]))
    # roof braces (p55: in a straight run gable roof braces must go between
    # the rafters and purlins; placed so they oppose each other, p55): in
    # each end bay and on each slope, from both rafters to the middle purlin,
    # in the purlins' band under the roof (tops flush), 4 x 4 like them;
    # thickness square to the slope (the wind brace roll of frames.py)
    rbraces = []
    if roof_braces:
        jm = brace_purlin or roof_brace_purlin(vals)
        if jm is None:
            raise ValueError("no purlin leaves room for the roof braces clear of the "
                             "collar's lap and the next purlin: shorten RoofBraceDrop "
                             "or move the collar (CollarHeight)")
        s_j = _mul(jm, p("PurlinSpacing"))
        yy = _sum(h(W), "-(%s) / %s" % (s_j, k), "(%s) / 2 * %s / %s" % (PuW, r, k))
        zz = _sum(ztop_peak, "-(%s) * %s / %s" % (s_j, r, k), "-(%s) / 2 / %s" % (PuW, k))
        R_, D_ = p("RoofBraceReach"), p("RoofBraceDrop")
        bays_b = sorted({0, len(pairs) - 2})
        for kk in bays_b:
            for d, (x, a_, b_) in ((1.0, pairs[kk]), (-1.0, pairs[kk + 1])):
                face = _sum(x, ("" if d > 0 else "-") + h(RW))
                hx = _sum(face, _mul(d, R_))
                hd_ = "(%s / 2)" % PuW
                fd_ = "(%s / 2 + %s)" % (PuW, D_)
                ux = "(%s) / sqrt(%s * %s + %s * %s)" % (_mul(-d, R_), R_, R_, D_, D_)
                for sn, side in (("F", 1), ("B", 2)):
                    def yz(dd, sn=sn):
                        y = _sum(yy, "-(%s) / %s" % (dd, k))
                        z = _sum(zz, "-(%s) * %s / %s" % (dd, r, k))
                        return (y if sn == "F" else back(y)), z
                    hy, hz = yz(hd_)
                    fy, fz = yz(fd_)
                    roll = "90 deg %s atan((%s) * %s)" % ("+" if sn == "F" else "-", ux, r)
                    nm = "RoofBrace%d%s%s" % (kk + 1, sn, "E" if d > 0 else "W")
                    members.append(MemberDef(nm, (hx, hy, hz), (face, fy, fz), PuW, PuW,
                                             roll, role="brace"))
                    rbraces.append((nm, (a_, b_)[side - 1],
                                    "Purlin%d%s%d" % (kk + 1, sn, jm)))
    ridges = []
    if ridge:
        # corner up, the top corner at the rafter tops' meeting line
        zr = _sum(ztop_peak, "-(%s) / sqrt(2)" % PuW)
        for kk in range(len(pairs) - 1):
            xa = _sum(pairs[kk][0], h(RW), "-" + PP)
            xb = _sum(pairs[kk + 1][0], "-" + h(RW), PP)
            nm = "Ridge%d" % (kk + 1)
            members.append(MemberDef(nm, (xa, h(W), zr), (xb, h(W), zr), PuW, PuW, "45",
                                     role="ridge"))
            ridges.append((nm, pairs[kk], pairs[kk + 1]))

    # ------------------------------------------------------------ joints
    fr = member_frames(members, vals)
    two = 2 * IN

    def mt(**kw):
        d = {"JointType": "MortiseTenon", "Through": False, "Pegs": 0}
        d.update(kw)
        return d

    def lap(a, b, a_on_top):
        return {"JointType": "HalfLap", "LapFlip": _lap_flip(fr, a, b, a_on_top)}

    for sill, end, xw, yw in (("SillFront", "SillWest", "start", "start"),
                              ("SillFront", "SillEast", "end", "start"),
                              ("SillBack", "SillWest", "start", "end"),
                              ("SillBack", "SillEast", "end", "end")):
        a_, b_ = sill_at(sill, xw), sill_at(end, yw)
        joints.append(JointDef("Corner%s%s" % (sill[4:], end[4:]), a_, b_,
                               lap(a_, b_, True)))
    for nm, a_, b_ in sill_splices:
        # p40: the two halves the same length and depth; no pins drawn
        joints.append(JointDef(nm, a_, b_, {
            "JointType": "HalvedScarf", "ScarfPlane": "Height", "ScarfEnds": "Plain",
            "ScarfLength": p("SillSplice"), "Pegs": 0}))

    def dovetail(recv_w):
        # pp46-49: a haunched half lap, the dovetail on top; tenon = the
        # receiving timber's width less the haunch, so it comes through;
        # the flare, lap depth and full-width haunch from the tradition
        return {"JointType": "HousedDovetail", "HousingLength": p("Haunch"),
                "DovetailLength": _sum(recv_w, "-" + p("Haunch"))}

    for i in (1, 2):
        g = "FloorGirt%d" % i
        for sn, sill in (("F", "SillFront"), ("B", "SillBack")):
            joints.append(JointDef(g + sn, g, sill_at(sill, "middle"), dovetail(S)))

    def pocket(depth, reach):
        # the L-shaped half lap, p39: the plain square end from the tradition
        return {"JointType": "DropInPocket", "PocketDepth": depth, "PocketReach": reach}

    fjd = h(p("FloorJoistDepth"))
    for nm, m0, m1 in floor:
        for tag, m in (("0", m0), ("1", m1)):
            reach = h(S) if m.startswith("Sill") else p("FloorJoistReach")
            joints.append(JointDef(nm + "_" + tag, nm, m, pocket(fjd, reach)))
    # posts
    T = _sum(PW, "-4 * %s" % IN)                         # 2 in. rule, p34
    for nm, sn, i in posts:
        corner = i in (0, 3)
        inward = 1.0 if i == 0 else -1.0                # along +x from the west end
        sz = 1.0 if fr[nm].z.x > 0 else -1.0             # post frame z runs along x
        plate = "PlateFront" if sn == "F" else "PlateBack"
        peg = dict(Pegs=1, PegDiameter=p("Peg"),
                   PegDistance="1.5 * %s" % p("Peg"))
        if corner:
            full = dict(Thickness=T, TenonWidth=_sum(PD, "-" + p("Relish")),
                        WidthOffset="%s * %s / 2" % (inward * sz, p("Relish")),
                        TenonLength=p("PostTenon"))
            sill = sill_at("SillFront" if sn == "F" else "SillBack",
                           "start" if i == 0 else "end")
            joints.append(JointDef(nm + "Foot", nm, sill, mt(**full, **peg)))
            joints.append(JointDef(nm + "Head", nm, plate, mt(**full, **peg)))
        else:
            central = dict(Thickness=T, TenonWidth=_sum(PD, "-4 * %s" % IN),
                           TenonLength=p("PostTenon"))
            joints.append(JointDef(nm + "Foot", nm, "FloorGirt%d" % i, mt(**central)))
            joints.append(JointDef(nm + "Head", nm, plate, mt(**central, **peg)))
    # plates and girts: the girts on top (p44)
    for g in girts:
        for plate in ("PlateFront", "PlateBack"):
            joints.append(JointDef("%s%s" % (g, plate[5:]), g, plate, lap(g, plate, True)))
    for summer, girt_pair in (("SummerWest", ("GirtWest", "ChimneyGirt1")),
                              ("SummerEast", ("ChimneyGirt2", "GirtEast"))):
        for g in girt_pair:
            joints.append(JointDef(summer + g, summer, g, dovetail(GW)))
    jd = h(JW)
    for nm, plate, summer in upper:
        joints.append(JointDef(nm + "Plate", nm, plate, pocket(jd, h(PlW))))
        joints.append(JointDef(nm + "Summer", nm, summer, pocket(jd, 3 * IN)))
    # braces: central tenon, 1 in. off the outside face (p59)
    for bn, post, top in braces:
        for tag, m in (("Foot", post), ("Head", top)):
            # an end wall brace's foot peg would cross the long wall brace's
            # in the corner post (both at the same height): left out
            pegs = 0 if (tag == "Foot" and bn.endswith("End")) else 1
            joints.append(JointDef(bn + tag, bn, m, {
                "JointType": "BraceTenon", "Thickness": p("BraceTenonThickness"),
                "TenonDepth": p("BraceTenon"), "Pegs": pegs,
                "PegDiameter": p("BracePeg")}))
    # rafters
    for kk, (x, a, b) in enumerate(pairs, start=1):
        joints.append(JointDef(a + "Seat", a, "PlateFront", {"JointType": "Birdsmouth"}))
        joints.append(JointDef(b + "Seat", b, "PlateBack", {"JointType": "Birdsmouth"}))
        joints.append(JointDef("Peak%d" % kk, a, b, {
            "JointType": "TongueFork", "Thickness": p("PeakTenon"), "Pegs": 1,
            "PegDiameter": p("Peg")}))
        c = "Collar%d" % kk
        dt = {"JointType": "HalfLap", "LapDovetail": p("CollarDovetail")}
        joints.append(JointDef(c + "F", c, a, dict(dt)))
        joints.append(JointDef(c + "B", c, b, dict(dt)))
    for nm, r0, r1 in purlins:
        joints.append(JointDef(nm + "_0", nm, r0, {"JointType": "EndHousing"}))
        joints.append(JointDef(nm + "_1", nm, r1, {"JointType": "EndHousing"}))
    for nm, raf, pur in rbraces:
        rb = {"JointType": "CompoundBrace", "TenonDepth": p("RoofBraceTenon"),
              "Pegs": 1, "PegDiameter": "%s / 3" % p("RoofBraceTenon"),   # p60
              "PegDistance": "%s / 2" % p("RoofBraceTenon")}
        joints.append(JointDef(nm + "Purlin", nm, pur, dict(rb)))
        joints.append(JointDef(nm + "Rafter", nm, raf, dict(rb)))
    for nm, pa, pb in ridges:
        for tag, pr in (("0", pa), ("1", pb)):
            joints.append(JointDef("%s_%sF" % (nm, tag), nm, pr[1],
                                   {"JointType": "EndHousing", "SeatInLap": True}))
            joints.append(JointDef("%s_%sB" % (nm, tag), nm, pr[2],
                                   {"JointType": "EndHousing", "SeatInLap": True}))
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _check(v, ridge=True):
    """Refuse a frame that cannot be built."""
    if v["Pitch"] <= 0:
        raise ValueError("Pitch must be positive")
    if ridge and abs(v["Pitch"] - 12.0) > 1e-9:
        # a square pole laid corner up has its upper faces in the rafter
        # tops only at 12 / 12; at other pitches the book cuts its top to
        # the pitch (p103), which is not built
        raise ValueError("a 4 x 4 ridge pole corner up fits a 12 / 12 roof only (its "
                         "top is cut to other pitches, p103, which is not built): "
                         "make the frame without the ridge pole")
    end_bay = (v["Length"] - v["ChimneyBay"]) / 2
    brace = v["BraceLength"] / math.sqrt(2)
    if v["ChimneyBay"] < v["PostDepth"] + 2 * brace:
        raise ValueError("the chimney bay must hold the two braces between its posts: "
                         "ChimneyBay at least %.0f" % (v["PostDepth"] + 2 * brace))
    if end_bay < v["PostDepth"] + 2 * brace:
        raise ValueError("the end bays must hold a brace from each post: Length at "
                         "least %.0f" % (v["ChimneyBay"] + 2 * (v["PostDepth"] + 2 * brace)))
    if v["PostHeight"] < brace + v["SillDepth"]:
        raise ValueError("the posts are too short for the braces")
    if v["ChimneyOpening"] >= v["Width"] - 2 * v["SillWidth"]:
        raise ValueError("the chimney opening leaves no joists in the middle bay")
    r, k = _slope(v)
    under = v["Width"] / 2 * r - v["BirdsmouthDepth"]   # rafter undersides meet, over deck
    if v["CollarHeight"] + v["CollarDepth"] >= under:
        raise ValueError("the collar must sit under the peak: CollarHeight under %.0f"
                         % (under - v["CollarDepth"]))
    if v["PurlinPocket"] * 2 >= v["RafterWidth"]:
        raise ValueError("purlin pockets from both sides meet in the rafter")
    # the collar's lap and a purlin's pocket share a rafter face: the band
    # the collar crosses in the rafter's top PurlinWidth must miss every
    # pocket (s measured down the rafter top from the peak)
    s0, s1 = _collar_band(v)
    for j in range(1, counts(v)[1] + 1):
        c = j * v["PurlinSpacing"]
        if c + v["PurlinWidth"] / 2 > s0 + 1e-6 and c - v["PurlinWidth"] / 2 < s1 - 1e-6:
            raise ValueError("the collar tie's lap runs into purlin %d's pocket in the "
                             "rafter: move the collar (CollarHeight) or the purlins "
                             "(PurlinSpacing)" % j)


def _collar_band(v):
    """(s0, s1): the stretch of the rafter's top PurlinWidth band, measured
    down the rafter top from the peak, that the collar's lap crosses."""
    r, k = _slope(v)
    sa, ca = r / k, 1 / k
    zpk = v["Width"] / 2 * r - v["BirdsmouthDepth"] + v["RafterDepth"] * k   # over deck
    zlo, zhi = v["CollarHeight"], v["CollarHeight"] + v["CollarDepth"]
    return (zpk - zhi - v["PurlinWidth"] * ca) / sa, (zpk - zlo) / sa


def roof_brace_purlin(values=None):
    """The purlin (1 = nearest the peak) the roof braces go to: the one
    nearest the middle of the slope whose braces' feet stay clear of the
    collar's lap and of the next purlin's pocket; None if none does."""
    v = dict(DEFAULTS)
    v.update(values or {})
    n = counts(v)[1]
    s0, s1 = _collar_band(v)
    w, sp = v["PurlinWidth"], v["PurlinSpacing"]
    ok = []
    for j in range(1, n + 1):
        c = j * sp
        lo = c + w / 2                                  # the purlin's lower face
        hi = lo + v["RoofBraceDrop"] + 1.5 * w          # past the brace foot
        if hi > s0 - 1e-6 and lo < s1 + 1e-6:
            continue
        if j < n and hi > (j + 1) * sp - w / 2 - 1e-6:
            continue
        r, k = _slope(v)
        if j == n and hi > v["Width"] / 2 * k - 1e-6:   # past the plate's outer face
            continue
        ok.append(j)
    if not ok:
        return None
    mid = (n + 1) / 2.0
    return min(ok, key=lambda j: (abs(j - mid), j))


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


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "cape_frame", "member_frames", "evaluate",
           "counts", "floor_joists", "upper_joists"]
