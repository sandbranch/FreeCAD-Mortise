"""New World Dutch barn generator (pure Python, no FreeCAD import): the
aisled barn of New York and New Jersey, after Jack Sobon. Sources and what
is chosen: docs/dutch-barn-sources.md.

- Sobon, Historic American Timber Joinery (NCPTT 2004, PDF = printed + 3):
  the H-shaped bent of two aisle posts and an anchorbeam with heavy braces,
  the side aisles lean-tos taking their strength from it, the tying joint
  inside the building so its tenon can run on past the post (p6, p7 Fig
  15); the through mortise and extended tenon of a 47 x 45 ft barn in Root,
  New York: 11 x 24 anchorbeam, 11 x 12 post, tenon 3 in. thick set 3 in.
  off the face and 24 in. from the shoulder to its end, housed 1 in., one
  wedge through a 2 1/2 x 1 1/2 in. hole, two 1 1/4 in. pins (p6 Fig 14);
  the tenon end's shape varies (p7 Fig 16); braces as large as 9 x 12 under
  the anchorbeams (p31); interior sill girders joined to the end wall
  sills by a blind mortise and tenon with two pins, the commonest form
  (p21 Fig 4); rafters 7 x 7 birdsmouthed to an 8 x 8 plate in the Root
  barn (p45); a simple birdsmouth over the purlin plate common in Dutch
  barns (p38, p39 Fig 18); open mortise and tenon at the peak (p38 Fig 14).
- Sobon and Schroeder, Timber Frame Construction (Storey 1984, the EPUB's
  print page markers): square plans, steep roof, low side walls, three to
  five bays, anchorbeams spanning up to about 30 ft and up to 12 x 24,
  posts up to 12 x 16, full length purlin plates with long wind braces
  under them (p33); side walls of thick studs on 4 or 5 ft centres
  carrying the wall plate, rafters 30 ft or longer often 8 in. square
  balanced on the purlin plate, the anchorbeam tenon run a foot or more
  past the post and wedged (p34).
- Sobon, Hand Hewn (Storey 2019, PDF = printed + 1): anchorbeams up to
  12 x 24 and 32 ft long, usually four or five in a barn (p56).

``dutch_barn(bays, values, sills)`` returns members and joints like
``english_barn.english_barn``: every coordinate and size an expression in
the parameters (``PARAMS``), bound to the FrameParams sheet by
``features.make_dutch_barn``. The number of bays, of studs per bay and of
rafters is fixed when the frame is generated.

Layout: x along the building from the west gable, y across it from the
south wall's outside face, z up from the sill top. The gable bents and the
walls are flush outside.
"""

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _sum, p
from .square_rule import INCH8, _face, member_frames as _mf

TRADITION = traditions.AMERICAN.name
IN = core.INCH

PARAMS = (
    ("BayLength", 135 * IN, "bent to bent along the building (chosen: the Root barn's "
                            "45 ft in four bays, HATJ p45; TFC p33: three to five bays)"),
    ("Width", 564 * IN, "outside to outside across the building (HATJ p45: the Root "
                        "barn, 47 ft)"),
    ("NaveSpan", 312 * IN, "aisle post centre to centre, the anchorbeam's span (chosen "
                           "26 ft; TFC p33: up to about 30 ft; Hand Hewn p56: anchorbeams "
                           "up to 32 ft long)"),
    ("SillWidth", 12 * IN, "sill section, square (chosen)"),
    ("PostWidth", 11 * IN, "aisle post along the building (HATJ p6 Fig 14: 11 x 12)"),
    ("PostDepth", 12 * IN, "aisle post across the building"),
    ("AnchorWidth", 11 * IN, "anchorbeam thickness (HATJ p6 Fig 14: 11 x 24)"),
    ("AnchorDepth", 24 * IN, "anchorbeam depth"),
    ("AnchorDrop", 72 * IN, "purlin plate underside to the anchorbeam top (chosen)"),
    ("AnchorTenon", 3 * IN, "anchorbeam tenon thickness (HATJ p6 Fig 14: 3 in.)"),
    ("AnchorTenonSet", 3 * IN, "the tenon's cheek this far from the anchorbeam's west "
                               "face (HATJ p6 Fig 14: 3 in.)"),
    ("AnchorShoulder", 3 * IN, "shoulder over the tenon at the top (Fig 14 shows one, "
                               "unsized: chosen 3 in.)"),
    ("AnchorProjection", 13 * IN, "tenon past the post's outside face (HATJ p6 Fig 14: "
                                  "24 in. from the shoulder through the 12 in. post less "
                                  "the 1 in. housing; TFC p34: a foot or more)"),
    ("AnchorPin", 1.25 * IN, "anchorbeam pins (HATJ p6 Fig 14: two of 1 1/4 in.)"),
    ("AnchorPinDistance", 2.5 * IN, "anchorbeam pin centres from the post's face (HATJ p6 "
                                    "Fig 14: 2 1/2 in., i.e. 1 1/2 in. past the housing, "
                                    "as HATJ p3's 1 1/2 in. from the shoulder)"),
    ("WedgeHoleLength", 2.5 * IN, "wedge hole along the tenon (HATJ p6 Fig 14: 2 1/2 in.)"),
    ("WedgeHoleWidth", 1.5 * IN, "wedge hole across it (HATJ p6 Fig 14: 1 1/2 in.)"),
    ("Housing", 1 * IN, "housing of the anchorbeam, ties and braces (HATJ p6 Fig 14, "
                        "p3: 1 in.)"),
    ("AnchorBraceWidth", 8 * IN, "anchorbeam brace thickness (chosen; HATJ p31: as large "
                                 "as 9 x 12)"),
    ("AnchorBraceDepth", 10 * IN, "anchorbeam brace depth (chosen)"),
    ("AnchorBraceLeg", 48 * IN, "anchorbeam brace leg along the post and the beam to its "
                                "outer edge (chosen; TFC p34: short, thick braces)"),
    ("AnchorBraceTenon", 2 * IN, "anchorbeam brace tenon thickness, centred (chosen; "
                                 "HATJ p31: a full tenon for heavy loads)"),
    ("AnchorBraceTenonLength", 3.875 * IN, "anchorbeam brace tenon length (HATJ p31: "
                                           "pinned braces have tenons twice as long as "
                                           "they are thick; cut 1/8 under)"),
    ("PurlinWidth", 12 * IN, "purlin plate across the building (chosen, as the post)"),
    ("PurlinDepth", 10 * IN, "purlin plate depth (chosen)"),
    ("WindBraceWidth", 6 * IN, "wind brace thickness (chosen)"),
    ("WindBraceDepth", 8 * IN, "wind brace depth (chosen)"),
    ("WindBraceLeg", 54 * IN, "wind brace leg along the post and the purlin plate (chosen; "
                              "TFC p33, HATJ p33: long braces)"),
    ("WallHeight", 120 * IN, "sill top to wall plate top (chosen: the low side wall, "
                             "TFC p33)"),
    ("PlateWidth", 8 * IN, "wall plate section, square (HATJ p45: 8 x 8 in the Root barn)"),
    ("WallPostSize", 8 * IN, "wall posts at the bents, square (chosen)"),
    ("StudWidth", 6 * IN, "studs along the wall (chosen; TFC p34: thick studs)"),
    ("StudDepth", 8 * IN, "studs across the wall (chosen)"),
    ("StudSpacing", 48 * IN, "stud spacing (TFC p34: 4 or 5 ft); rounded so each bay "
                             "divides evenly"),
    ("AisleTieTop", 84 * IN, "sill top to the aisle ties' top (chosen)"),
    ("AisleTieWidth", 6 * IN, "aisle tie thickness (chosen)"),
    ("AisleTieDepth", 8 * IN, "aisle tie depth (chosen)"),
    ("RafterSize", 7 * IN, "rafter section, square (HATJ p45: 7 x 7; TFC p34: often 8 x 8)"),
    ("RafterSpacing", 45 * IN, "rafter spacing (chosen); rounded so the rafters share the "
                               "length evenly"),
    ("Pitch", 12.0, "roof pitch, rise per 12 run (chosen; TFC p33: a steep roof)"),
    ("PlateSeat", 2 * IN, "rafters birdsmouthed over the wall plate: its outer top edge "
                          "this far up into the rafter (chosen; HATJ p45)"),
    ("PurlinSeat", 2 * IN, "the same over the purlin plate (chosen; HATJ p39 Fig 18)"),
    ("RafterTail", 18 * IN, "rafter tail past the wall plate's outside edge, along the "
                            "underside (chosen)"),
    ("PeakTenon", 2 * IN, "tongue thickness of the open mortise and tenon at the peak "
                          "(chosen; HATJ p38 Fig 14)"),
    ("StubTenon", 1.875 * IN, "post and stud foot stub tenon length (Beemer p80: 2 in., cut "
                              "1/8 under)"),
    ("PostTenon", 3.875 * IN, "post and stud head tenon length (Beemer p80: 4 in.)"),
    ("SillTenon", 4.875 * IN, "sill tenon length (Beemer p90: 5 in.)"),
    ("BraceTenon", 2.875 * IN, "brace and tie tenon length (TFC p121: 3 in., cut 1/8 under)"),
    ("Relish", 2 * IN, "relish at sill ends (Beemer p78: 2 in.)"),
    ("PinDistance", 1.5 * IN, "pin centre from the shoulder (HATJ p3 Fig 5: 1 1/2 or 2 in.)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def member_frames(members, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return _mf(members, vals)


def pins(depth):
    """Pins by member depth (HATJ p3 Fig 5), as english_barn.pins."""
    if depth <= 6.5 * IN:
        return 1
    return 2 if depth <= 10.5 * IN else 3


def studs_per_bay(values=None):
    """Stud spacings in one bay (topology)."""
    v = dict(DEFAULTS)
    v.update(values or {})
    return max(1, int(v["BayLength"] / v["StudSpacing"] + 0.5))


def rafter_count(bays, values=None):
    """Rafter spacings over the length (topology)."""
    v = dict(DEFAULTS)
    v.update(values or {})
    return max(1, int(bays * v["BayLength"] / v["RafterSpacing"] + 0.5))


def dutch_barn(bays=4, values=None, sills=True):
    """Members and joints of the barn (see module doc). Returns (members,
    joints, [])."""
    bays = int(bays)
    if bays < 1:
        raise ValueError("a barn needs at least one bay")
    vals = dict(DEFAULTS)
    vals.update(values or {})
    _check(vals)
    n_stud = studs_per_bay(vals)
    n_raft = rafter_count(bays, vals)
    members, joints = [], []
    X, Y = core.Vec(1, 0, 0), core.Vec(0, 1, 0)
    W, BL = p("Width"), p("BayLength")
    L = "(%d * %s)" % (bays, BL)
    S, PW, PD = p("SillWidth"), p("PostWidth"), p("PostDepth")
    H = p("Housing")
    r = "(%s / 12)" % p("Pitch")
    k = "sqrt(1 + %s * %s)" % (r, r)

    def half(e):
        return "(%s) / 2" % e

    def neg(e):
        return "-(%s)" % e

    def sides():
        # (name, y of a point d in from the south outside face mirrored to
        # this side, outward unit)
        return (("S", lambda d: d, -Y), ("N", lambda d: _sum(W, neg(d)), Y))

    def bent_x(i, d=None):
        """x of bent i's centre plane; at the gables a member of thickness
        d sits flush with the outside face."""
        if i == 0:
            return half(d or PW)
        if i == bays:
            return _sum(L, neg(half(d or PW)))
        return "(%d * %s)" % (i, BL)

    y_post = "(%s - %s) / 2" % (W, p("NaveSpan"))        # south aisle post axis
    # ---- sills: wall sills the full length, end sills between them, aisle
    # sills tenoned into the end sills (HATJ p21 Fig 4)
    z_sill = neg(half(S))
    if sills:
        for sn, yy, out in sides():
            members.append(MemberDef("WallSill" + sn, ("0", yy(half(S)), z_sill),
                                     (L, yy(half(S)), z_sill), S, S, role="sill"))
            members.append(MemberDef("AisleSill" + sn, (half(S), yy(y_post), z_sill),
                                     (_sum(L, neg(half(S))), yy(y_post), z_sill), S, S,
                                     role="sill"))
        for i in (0, bays):
            x = half(S) if i == 0 else _sum(L, neg(half(S)))
            members.append(MemberDef("EndSill%d" % (i + 1), (x, half(S), z_sill),
                                     (x, _sum(W, neg(half(S))), z_sill), S, S,
                                     role="sill"))
    # ---- wall plates, purlin plates
    PL = p("PlateWidth")
    z_wp = _sum(p("WallHeight"), neg(half(PL)))
    # rafter underside line: through the wall plate's outer top edge
    # PlateSeat below its top
    def under(y):
        return _sum(p("WallHeight"), neg(p("PlateSeat")), "%s * (%s)" % (r, y))

    PUW, PUD = p("PurlinWidth"), p("PurlinDepth")
    y_po = _sum(y_post, neg(half(PUW)))                   # purlin plate outer edge
    z_put = _sum(under(y_po), p("PurlinSeat"))             # purlin plate top
    z_pub = _sum(z_put, neg(PUD))                          # its underside
    for sn, yy, out in sides():
        members.append(MemberDef("WallPlate" + sn, ("0", yy(half(PL)), z_wp),
                                 (L, yy(half(PL)), z_wp), PL, PL, role="plate"))
        members.append(MemberDef("PurlinPlate" + sn, ("0", yy(y_post),
                                                      _sum(z_put, neg(half(PUD)))),
                                 (L, yy(y_post), _sum(z_put, neg(half(PUD)))), PUW, PUD,
                                 role="plate"))
    # ---- H-bents: aisle posts and anchorbeams. For vertical members the
    # frame's width runs across the building and its height along it.
    AW, AD = p("AnchorWidth"), p("AnchorDepth")
    z_at = _sum(z_pub, neg(p("AnchorDrop")))               # anchorbeam top
    z_ab = _sum(z_at, neg(AD))
    z_an = _sum(z_at, neg(half(AD)))
    for i in range(bays + 1):
        for sn, yy, out in sides():
            members.append(MemberDef("Post%d%s" % (i + 1, sn), (bent_x(i), yy(y_post), "0"),
                                     (bent_x(i), yy(y_post), z_pub), PD, PW, role="post"))
        x = bent_x(i, AW)
        members.append(MemberDef("Anchor%d" % (i + 1), (x, y_post, z_an),
                                 (x, _sum(W, neg(y_post)), z_an), AW, AD,
                                 role="anchorbeam"))
    # ---- side walls: wall posts at the bents, studs between, aisle ties
    WP, SW, SD = p("WallPostSize"), p("StudWidth"), p("StudDepth")
    z_wpb = _sum(p("WallHeight"), neg(PL))
    TW, TD = p("AisleTieWidth"), p("AisleTieDepth")
    z_tie = _sum(p("AisleTieTop"), neg(half(TD)))
    for sn, yy, out in sides():
        for i in range(bays + 1):
            members.append(MemberDef("WallPost%d%s" % (i + 1, sn),
                                     (bent_x(i, WP), yy(half(WP)), "0"),
                                     (bent_x(i, WP), yy(half(WP)), z_wpb), WP, WP,
                                     role="post"))
            x = bent_x(i, TW)
            members.append(MemberDef("AisleTie%d%s" % (i + 1, sn), (x, yy(half(WP)), z_tie),
                                     (x, yy(y_post), z_tie), TW, TD, role="tie"))
        for b in range(bays):
            for s in range(1, n_stud):
                x = _sum("(%d * %s)" % (b, BL), "%d * %s / %d" % (s, BL, n_stud))
                members.append(MemberDef("Stud%d_%d%s" % (b + 1, s, sn),
                                         (x, yy(half(SD)), "0"), (x, yy(half(SD)), z_wpb),
                                         SD, SW, role="stud"))
    # ---- braces: the brace's outer edge runs from the leg below the corner
    # to the leg along the other timber, the corner on the housing bottoms
    def leg(name, depth):
        return "(%s - %s / 2 * sqrt(2))" % (p(name), p(depth))

    lg = leg("AnchorBraceLeg", "AnchorBraceDepth")
    for i in range(bays + 1):
        x = bent_x(i, AW)
        zc = _sum(z_ab, H)
        for sn, yy, out in sides():
            face = yy(_sum(y_post, half(PD), neg(H)))
            members.append(MemberDef("AnchorBrace%d%s" % (i + 1, sn),
                                     (x, face, _sum(zc, neg(lg))),
                                     (x, yy(_sum(y_post, half(PD), neg(H), lg)), zc),
                                     p("AnchorBraceWidth"), p("AnchorBraceDepth"),
                                     role="brace"))
    wl = leg("WindBraceLeg", "WindBraceDepth")
    for sn, yy, out in sides():
        for i in range(bays + 1):
            for tag, dirn in (("E", 1), ("W", -1)):
                if (i == 0 and dirn < 0) or (i == bays and dirn > 0):
                    continue
                sgn = "" if dirn > 0 else "-"
                face = _sum(bent_x(i), sgn + "(%s / 2 - %s)" % (PW, H))
                x2 = _sum(face, sgn + wl)
                zc = _sum(z_pub, H)
                members.append(MemberDef("WindBrace%d%s%s" % (i + 1, sn, tag),
                                         (face, yy(y_post), _sum(zc, neg(wl))),
                                         (x2, yy(y_post), zc), p("WindBraceWidth"),
                                         p("WindBraceDepth"), role="windbrace"))
    # ---- rafters: underside over both plates' outer top edges
    RS = p("RafterSize")
    rafter_x = [half(RS)] + ["(%d * %s / %d)" % (kk, L, n_raft) for kk in range(1, n_raft)]
    rafter_x += [_sum(L, neg(half(RS)))]

    def axis_pt(yu):
        # the axis point over the underside point at horizontal yu
        return (_sum(yu, "-%s * %s / (2 * %s)" % (r, RS, k)),
                _sum(under(yu), "%s / (2 * %s)" % (RS, k)))

    peak = half(W)
    yu_peak = _sum(peak, "%s * %s / (2 * %s)" % (r, RS, k))
    y_tail = "-(%s / %s)" % (p("RafterTail"), k)
    for kk, x in enumerate(rafter_x):
        ty, tz = axis_pt(y_tail)
        _py, pz = axis_pt(yu_peak)
        for sn, yy, out in sides():
            members.append(MemberDef("Rafter%d%s" % (kk + 1, sn), (x, yy(ty), tz),
                                     (x, peak, pz), RS, RS, role="rafter"))

    # ------------------------------------------------------------ joints
    fr = member_frames(members, vals)

    def mt(**kw):
        d = {"JointType": "MortiseTenon", "Through": False,
             "MortiseClearance": INCH8, "Pegs": 0}
        d.update(kw)
        return d

    pdist = _sum(H, p("PinDistance"))
    flat = "%s" % (1.5 * IN)
    if sills:
        for i in (0, bays):
            sill = "EndSill%d" % (i + 1)
            f = fr[sill]
            inx = X if i == 0 else -X
            for sn, yy, out in sides():
                joints.append(JointDef(sill + sn, sill, "WallSill" + sn, mt(
                    TenonAlign="Mortise member axis", Thickness=flat,
                    TenonLength=p("SillTenon"), Pegs=1, PegDistance=p("PinDistance"),
                    TenonWidth=_sum(S, neg(p("Relish"))),
                    WidthOffset="%s * %s / 2" % (_along_z(f, inx, X), p("Relish")))))
        for sn, yy, out in sides():
            sill = "AisleSill" + sn
            for i, tag in ((0, "W"), (bays, "E")):
                joints.append(JointDef(sill + tag, sill, "EndSill%d" % (i + 1), mt(
                    TenonAlign="Mortise member axis", Thickness=flat,
                    TenonLength=p("SillTenon"), Pegs=2, PegDistance=p("PinDistance"))))
    for sn, yy, out in sides():
        for i in range(bays + 1):
            post = "Post%d%s" % (i + 1, sn)
            f = fr[post]
            if sills:
                base = "EndSill%d" % (i + 1) if i in (0, bays) else "AisleSill" + sn
                joints.append(JointDef(post + "Foot", post, base, mt(
                    TenonAlign="Mortise member axis", TenonLength=p("StubTenon"))))
            joints.append(JointDef(post + "Head", post, "PurlinPlate" + sn, mt(
                TenonAlign="Mortise member axis", TenonLength=p("PostTenon"),
                Pegs=pins(vals["PostWidth"]), PegDistance=p("PinDistance"))))
            # wall posts and studs: stub foot, pinned head, 1 1/2 in. off the
            # outside face
            wp = "WallPost%d%s" % (i + 1, sn)
            names = [wp] + (["Stud%d_%d%s" % (i + 1, s, sn) for s in range(1, n_stud)]
                            if i < bays else [])
            for nm in names:
                f = fr[nm]
                if sills:
                    foot = mt(TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                              TenonLength=p("StubTenon"))
                    if nm == wp and i in (0, bays):
                        inx = X if i == 0 else -X
                        foot.update(TenonWidth=_sum(WP, neg(p("Relish"))),
                                    WidthOffset="%s * %s / 2" % (_along_z(f, inx, X),
                                                                 p("Relish")))
                    joints.append(JointDef(nm + "Foot", nm, "WallSill" + sn, foot))
                joints.append(JointDef(nm + "Head", nm, "WallPlate" + sn, mt(
                    TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                    TenonLength=p("PostTenon"), Pegs=1, PegDistance=p("PinDistance"))))
            tie = "AisleTie%d%s" % (i + 1, sn)
            for tag, other in (("Wall", wp), ("Post", post)):
                joints.append(JointDef(tie + tag, tie, other, mt(
                    TenonLength=p("BraceTenon"), ShoulderDepth=H,
                    Pegs=pins(vals["AisleTieDepth"]), PegDistance=pdist)))
    # anchorbeams: through, housed, extended and wedged, two pins (Fig 14)
    for i in range(bays + 1):
        a = "Anchor%d" % (i + 1)
        f = fr[a]
        # the tenon's cheek AnchorTenonSet from the beam's west face
        off = "%s * (%s / 2 - %s - %s / 2)" % (-_sgn(f.y, X), AW, p("AnchorTenonSet"),
                                               p("AnchorTenon"))
        top = "%s * %s / 2" % (-_sgn(f.z, core.Vec(0, 0, 1)), p("AnchorShoulder"))
        for sn, yy, out in sides():
            joints.append(JointDef(a + sn, a, "Post%d%s" % (i + 1, sn), {
                "JointType": "TuskTenon", "Thickness": p("AnchorTenon"),
                "ThicknessOffset": off,
                "TenonWidth": _sum(AD, neg(p("AnchorShoulder"))), "WidthOffset": top,
                "ShoulderDepth": H, "TuskProjection": p("AnchorProjection"),
                "WedgeHoleLength": p("WedgeHoleLength"),
                "WedgeHoleWidth": p("WedgeHoleWidth"), "Pegs": 2,
                "PegDiameter": p("AnchorPin"), "PegDistance": p("AnchorPinDistance")}))

    def brace(nm, a, b, thickness, **kw):
        d = {"JointType": "CompoundBrace", "Thickness": thickness,
             "TenonDepth": p("BraceTenon"), "ShoulderDepth": H,
             "MortiseClearance": INCH8, "Pegs": 1}
        d.update(kw)
        joints.append(JointDef(nm, a, b, d))

    for i in range(bays + 1):
        for sn, yy, out in sides():
            nm = "AnchorBrace%d%s" % (i + 1, sn)
            for tag, other in (("Foot", "Post%d%s" % (i + 1, sn)),
                               ("Head", "Anchor%d" % (i + 1))):
                brace(nm + tag, nm, other, p("AnchorBraceTenon"),
                      TenonDepth=p("AnchorBraceTenonLength"))
            for tag in ("E", "W"):
                nm = "WindBrace%d%s%s" % (i + 1, sn, tag)
                if nm in fr:
                    brace(nm + "Foot", nm, "Post%d%s" % (i + 1, sn), flat)
                    brace(nm + "Head", nm, "PurlinPlate" + sn, flat)
    # rafters: birdsmouth over both plates, open mortise and tenon at the peak
    T = p("PeakTenon")
    for kk in range(len(rafter_x)):
        a, b = "Rafter%dS" % (kk + 1), "Rafter%dN" % (kk + 1)
        for nm, sn in ((a, "S"), (b, "N")):
            joints.append(JointDef(nm + "Seat", nm, "WallPlate" + sn,
                                   {"JointType": "Birdsmouth"}))
            joints.append(JointDef(nm + "Purlin", nm, "PurlinPlate" + sn,
                                   {"JointType": "Birdsmouth"}))
        joints.append(JointDef("Peak%d" % (kk + 1), a, b, {
            "JointType": "TongueFork", "Thickness": T, "Pegs": 1}))
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


def _sgn(axis, v):
    return 1.0 if axis.dot(v) > 0 else -1.0


def _along_z(frame, v, mx=None):
    from .square_rule import _along_z as az
    return az(frame, v, mx)


def _check(v):
    """Refuse a barn that cannot be built."""
    if v["Pitch"] <= 0:
        raise ValueError("Pitch must be positive")
    aisle = (v["Width"] - v["NaveSpan"]) / 2 - v["PostDepth"] / 2 - v["WallPostSize"]
    if aisle < 2 * v["AnchorProjection"]:
        raise ValueError("the side aisles are too narrow for the anchorbeam tenons: widen "
                         "the barn or narrow the NaveSpan")
    rise = (v["Pitch"] / 12.0) * ((v["Width"] - v["NaveSpan"] - v["PurlinWidth"]) / 2)
    post_top = v["WallHeight"] - v["PlateSeat"] + v["PurlinSeat"] + rise - v["PurlinDepth"]
    anchor_bottom = post_top - v["AnchorDrop"] - v["AnchorDepth"]
    if anchor_bottom < v["AisleTieTop"] + 1 * IN:
        raise ValueError("the anchorbeam's tenon comes down onto the aisle ties: raise "
                         "the roof or lower AisleTieTop or AnchorDrop")
    if v["AisleTieTop"] > v["WallHeight"] - v["PlateWidth"]:
        raise ValueError("the aisle ties must sit under the wall plate")
    if v["AnchorDrop"] < v["WindBraceLeg"]:
        raise ValueError("the wind braces come down onto the anchorbeam: AnchorDrop at "
                         "least WindBraceLeg")
    if v["BayLength"] - v["PostWidth"] < 2 * v["WindBraceLeg"] + 2 * v["Housing"]:
        raise ValueError("the bays are too short for two wind braces of %.0f mm legs"
                         % v["WindBraceLeg"])
    if v["AnchorTenonSet"] + v["AnchorTenon"] > v["AnchorWidth"]:
        raise ValueError("the anchorbeam tenon does not fit in its thickness")


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "dutch_barn", "member_frames", "evaluate",
           "pins", "studs_per_bay", "rafter_count"]
