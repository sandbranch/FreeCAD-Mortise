"""New World Dutch barn blocks (Sobon; sources and geometry in
``dutch_barn``): the H-bent with its aisle wall posts and ties, the sills
and plates, the stud walls between the bents, wind braces under the
purlin plates and the rafters.

The gable bents stand flush with the barn's outside faces, so a line's x
depends on the thickness of what stands on it (``bent_x``)."""

from .. import core, dutch_barn as db
from ..dutch_barn import IN, INCH8, pins
from ..frames import _sum, p
from ..square_rule import _face
from . import Block, Family, block, family

X, Y = core.Vec(1, 0, 0), core.Vec(0, 1, 0)


def half(e):
    return "(%s) / 2" % e


def neg(e):
    return "-(%s)" % e


@family
class DutchFamily(Family):
    NAME = "dutch"
    LABEL = "New World Dutch barn (Sobon)"
    TRADITION = db.TRADITION
    PARAMS = db.PARAMS

    @classmethod
    def check(cls, recipe, vals):
        if recipe.bays < 1:
            raise ValueError("a barn needs at least one bay")
        db._check(vals)

    @classmethod
    def setup(cls, ctx):
        bays = ctx.bays
        W, BL = p("Width"), p("BayLength")
        L = "(%d * %s)" % (bays, BL)
        PW = p("PostWidth")
        r = "(%s / 12)" % p("Pitch")
        g = {"W": W, "BL": BL, "L": L, "r": r, "k": "sqrt(1 + %s * %s)" % (r, r),
             "H": p("Housing")}

        def bent_x(i, d=None):
            """x of bent i's centre plane; at the gables a member of
            thickness d sits flush with the outside face."""
            if i == 0:
                return half(d or PW)
            if i == bays:
                return _sum(L, neg(half(d or PW)))
            return "(%d * %s)" % (i, BL)

        g["bent_x"] = bent_x
        # (name, y of a point d in from the south outside face mirrored to
        # this side, outward unit)
        g["sides"] = (("S", lambda d: d, -Y), ("N", lambda d: _sum(W, neg(d)), Y))
        g["y_post"] = y_post = "(%s - %s) / 2" % (W, p("NaveSpan"))  # south aisle post axis
        PL = p("PlateWidth")

        def under(y):
            """Rafter underside line: through the wall plate's outer top
            edge PlateSeat below its top."""
            return _sum(p("WallHeight"), neg(p("PlateSeat")), "%s * (%s)" % (r, y))

        g["under"] = under
        PUW, PUD = p("PurlinWidth"), p("PurlinDepth")
        y_po = _sum(y_post, neg(half(PUW)))                 # purlin plate outer edge
        g["z_put"] = z_put = _sum(under(y_po), p("PurlinSeat"))   # purlin plate top
        g["z_pub"] = z_pub = _sum(z_put, neg(PUD))          # its underside
        g["z_wp"] = _sum(p("WallHeight"), neg(half(PL)))
        g["z_wpb"] = _sum(p("WallHeight"), neg(PL))
        g["z_at"] = z_at = _sum(z_pub, neg(p("AnchorDrop")))  # anchorbeam top
        g["z_ab"] = _sum(z_at, neg(p("AnchorDepth")))
        g["z_an"] = _sum(z_at, neg(half(p("AnchorDepth"))))
        g["n_stud"] = db.studs_per_bay(ctx.vals)
        g["n_raft"] = db.rafter_count(bays, ctx.vals)
        ctx.geo["dutch"] = g


def mt(**kw):
    d = {"JointType": "MortiseTenon", "Through": False, "MortiseClearance": INCH8,
         "Pegs": 0}
    d.update(kw)
    return d


def leg(name, depth):
    return "(%s - %s / 2 * sqrt(2))" % (p(name), p(depth))


FLAT = "%s" % (1.5 * IN)


@block
class DutchRuns(Block):
    """Wall sills the full length and aisle sills (``sills``), wall plates
    and purlin plates."""
    NAME = "DutchRuns"
    LABEL = "Sills, wall plates and purlin plates"
    FAMILY = "dutch"
    KIND = "run"
    OPTIONS = {"sills": (True, False)}

    def emit(self, ctx, line=None):
        g = ctx.geo["dutch"]
        L, S = g["L"], p("SillWidth")
        z_sill = neg(half(S))
        if self.opt(ctx, "sills"):
            for sn, yy, _out in g["sides"]:
                ctx.whole_run("WallSill" + sn, ("0", yy(half(S)), z_sill),
                              (L, yy(half(S)), z_sill), S, S, "sill")
                ctx.whole_run("AisleSill" + sn, (half(S), yy(g["y_post"]), z_sill),
                              (_sum(L, neg(half(S))), yy(g["y_post"]), z_sill), S, S,
                              "sill")
        PL, PUW, PUD = p("PlateWidth"), p("PurlinWidth"), p("PurlinDepth")
        for sn, yy, _out in g["sides"]:
            ctx.whole_run("WallPlate" + sn, ("0", yy(half(PL)), g["z_wp"]),
                          (L, yy(half(PL)), g["z_wp"]), PL, PL, "plate")
            zc = _sum(g["z_put"], neg(half(PUD)))
            ctx.whole_run("PurlinPlate" + sn, ("0", yy(g["y_post"]), zc),
                          (L, yy(g["y_post"]), zc), PUW, PUD, "plate")


@block
class DutchBent(Block):
    """The H-bent: two aisle posts and an anchorbeam with its tusk tenon
    run on past each post and wedged (HATJ Fig 14), anchor braces, and on
    the same line the side walls' wall posts and aisle ties; at the gables
    the end sill between the wall sills."""
    NAME = "DutchBent"
    LABEL = "Dutch barn H-bent"
    FAMILY = "dutch"
    KIND = "bent"
    PER_LINE = True

    def emit(self, ctx, i):
        g = ctx.geo["dutch"]
        bent_x, y_post, bays = g["bent_x"], g["y_post"], ctx.bays
        S, PW, PD, W = p("SillWidth"), p("PostWidth"), p("PostDepth"), g["W"]
        if i in (0, bays) and ctx.has_run("WallSillS"):
            x = half(S) if i == 0 else _sum(g["L"], neg(half(S)))
            z_sill = neg(half(S))
            ctx.member("EndSill%d" % (i + 1), (x, half(S), z_sill),
                       (x, _sum(W, neg(half(S))), z_sill), S, S, role="sill")
        # for vertical members the frame's width runs across the building
        # and its height along it
        AW, AD = p("AnchorWidth"), p("AnchorDepth")
        for sn, yy, _out in g["sides"]:
            ctx.member("Post%d%s" % (i + 1, sn), (bent_x(i), yy(y_post), "0"),
                       (bent_x(i), yy(y_post), g["z_pub"]), PD, PW, role="post")
        x = bent_x(i, AW)
        ctx.member("Anchor%d" % (i + 1), (x, y_post, g["z_an"]),
                   (x, _sum(W, neg(y_post)), g["z_an"]), AW, AD, role="anchorbeam")
        WP = p("WallPostSize")
        TW, TD = p("AisleTieWidth"), p("AisleTieDepth")
        z_tie = _sum(p("AisleTieTop"), neg(half(TD)))
        for sn, yy, _out in g["sides"]:
            ctx.member("WallPost%d%s" % (i + 1, sn), (bent_x(i, WP), yy(half(WP)), "0"),
                       (bent_x(i, WP), yy(half(WP)), g["z_wpb"]), WP, WP, role="post")
            xt = bent_x(i, TW)
            ctx.member("AisleTie%d%s" % (i + 1, sn), (xt, yy(half(WP)), z_tie),
                       (xt, yy(y_post), z_tie), TW, TD, role="tie")
        # braces: the outer edge from the leg below the corner to the leg
        # along the other timber, the corner on the housing bottoms
        lg = leg("AnchorBraceLeg", "AnchorBraceDepth")
        zc = _sum(g["z_ab"], g["H"])
        for sn, yy, _out in g["sides"]:
            face = yy(_sum(y_post, half(PD), neg(g["H"])))
            ctx.member("AnchorBrace%d%s" % (i + 1, sn), (x, face, _sum(zc, neg(lg))),
                       (x, yy(_sum(y_post, half(PD), neg(g["H"]), lg)), zc),
                       p("AnchorBraceWidth"), p("AnchorBraceDepth"), role="brace")
        ctx.publish(("dutch", i), True)

    def emit_joints(self, ctx, i):
        g = ctx.geo["dutch"]
        fr, bays, vals = ctx.frames(), ctx.bays, ctx.vals
        S, WP, H = p("SillWidth"), p("WallPostSize"), g["H"]
        sills = ctx.has_run("WallSillS")
        if sills and i in (0, bays):
            sill = "EndSill%d" % (i + 1)
            f = fr[sill]
            inx = X if i == 0 else -X
            for sn, _yy, _out in g["sides"]:
                ctx.joint(sill + sn, sill, "WallSill" + sn, mt(
                    TenonAlign="Mortise member axis", Thickness=FLAT,
                    TenonLength=p("SillTenon"), Pegs=1, PegDistance=p("PinDistance"),
                    TenonWidth=_sum(S, neg(p("Relish"))),
                    WidthOffset="%s * %s / 2" % (db._along_z(f, inx, X), p("Relish"))))
            for sn, _yy, _out in g["sides"]:
                tag = "W" if i == 0 else "E"
                ctx.joint("AisleSill" + sn + tag, "AisleSill" + sn, sill, mt(
                    TenonAlign="Mortise member axis", Thickness=FLAT,
                    TenonLength=p("SillTenon"), Pegs=2, PegDistance=p("PinDistance")))
        pdist = _sum(H, p("PinDistance"))
        for sn, _yy, out in g["sides"]:
            post = "Post%d%s" % (i + 1, sn)
            if sills:
                base = "EndSill%d" % (i + 1) if i in (0, bays) else "AisleSill" + sn
                ctx.joint(post + "Foot", post, base, mt(
                    TenonAlign="Mortise member axis", TenonLength=p("StubTenon")))
            ctx.joint(post + "Head", post, "PurlinPlate" + sn, mt(
                TenonAlign="Mortise member axis", TenonLength=p("PostTenon"),
                Pegs=pins(vals["PostWidth"]), PegDistance=p("PinDistance")))
            wp = "WallPost%d%s" % (i + 1, sn)
            wall_post_joints(ctx, wp, sn, out, gable=i if i in (0, bays) else None)
            tie = "AisleTie%d%s" % (i + 1, sn)
            for tag, other in (("Wall", wp), ("Post", post)):
                ctx.joint(tie + tag, tie, other, mt(
                    TenonLength=p("BraceTenon"), ShoulderDepth=H,
                    Pegs=pins(vals["AisleTieDepth"]), PegDistance=pdist))
        # anchorbeam: through, housed, extended and wedged, two pins (Fig 14)
        a = "Anchor%d" % (i + 1)
        f = fr[a]
        AW = p("AnchorWidth")
        # the tenon's cheek AnchorTenonSet from the beam's west face
        off = "%s * (%s / 2 - %s - %s / 2)" % (-db._sgn(f.y, X), AW, p("AnchorTenonSet"),
                                               p("AnchorTenon"))
        top = "%s * %s / 2" % (-db._sgn(f.z, core.Vec(0, 0, 1)), p("AnchorShoulder"))
        for sn, _yy, _out in g["sides"]:
            ctx.joint(a + sn, a, "Post%d%s" % (i + 1, sn), {
                "JointType": "TuskTenon", "Thickness": p("AnchorTenon"),
                "ThicknessOffset": off,
                "TenonWidth": _sum(p("AnchorDepth"), neg(p("AnchorShoulder"))),
                "WidthOffset": top,
                "ShoulderDepth": H, "TuskProjection": p("AnchorProjection"),
                "WedgeHoleLength": p("WedgeHoleLength"),
                "WedgeHoleWidth": p("WedgeHoleWidth"), "Pegs": 2,
                "PegDiameter": p("AnchorPin"), "PegDistance": p("AnchorPinDistance")})
        for sn, _yy, _out in g["sides"]:
            nm = "AnchorBrace%d%s" % (i + 1, sn)
            for tag, other in (("Foot", "Post%d%s" % (i + 1, sn)), ("Head", a)):
                brace(ctx, nm + tag, nm, other, p("AnchorBraceTenon"),
                      TenonDepth=p("AnchorBraceTenonLength"))


def wall_post_joints(ctx, nm, sn, out, gable=None):
    """A wall post or stud: stub foot into the wall sill, pinned head into
    the wall plate, 1 1/2 in. off the outside face; at a gable the corner
    post's foot tenon kept Relish from the end."""
    f = ctx.frames()[nm]
    WP = p("WallPostSize")
    if ctx.has_run("WallSill" + sn):
        foot = mt(TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                  TenonLength=p("StubTenon"))
        if gable is not None:
            inx = X if gable == 0 else -X
            foot.update(TenonWidth=_sum(WP, neg(p("Relish"))),
                        WidthOffset="%s * %s / 2" % (db._along_z(f, inx, X), p("Relish")))
        ctx.joint(nm + "Foot", nm, "WallSill" + sn, foot)
    ctx.joint(nm + "Head", nm, "WallPlate" + sn, mt(
        TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
        TenonLength=p("PostTenon"), Pegs=1, PegDistance=p("PinDistance")))


def brace(ctx, nm, a, b, thickness, **kw):
    d = {"JointType": "CompoundBrace", "Thickness": thickness,
         "TenonDepth": p("BraceTenon"), "ShoulderDepth": p("Housing"),
         "MortiseClearance": INCH8, "Pegs": 1}
    d.update(kw)
    ctx.joint(nm, a, b, d)


@block
class DutchStudWalls(Block):
    """Studs between the bents on about StudSpacing centres (TFC p34),
    stub tenoned into the wall sill and pinned into the wall plate."""
    NAME = "DutchStudWalls"
    LABEL = "Stud side walls"
    FAMILY = "dutch"

    def emit(self, ctx, line=None):
        g = ctx.geo["dutch"]
        SW, SD, BL, n = p("StudWidth"), p("StudDepth"), g["BL"], g["n_stud"]
        for sn, yy, _out in g["sides"]:
            for b in range(ctx.bays):
                for s in range(1, n):
                    x = _sum("(%d * %s)" % (b, BL), "%d * %s / %d" % (s, BL, n))
                    ctx.member("Stud%d_%d%s" % (b + 1, s, sn), (x, yy(half(SD)), "0"),
                               (x, yy(half(SD)), g["z_wpb"]), SD, SW, role="stud")

    def emit_joints(self, ctx, line=None):
        g = ctx.geo["dutch"]
        for sn, _yy, out in g["sides"]:
            for b in range(ctx.bays):
                for s in range(1, g["n_stud"]):
                    wall_post_joints(ctx, "Stud%d_%d%s" % (b + 1, s, sn), sn, out)


@block
class DutchWindBraces(Block):
    """Long wind braces from the aisle posts up to the purlin plates, one
    each way (TFC p33), compound braces with flat tenons."""
    NAME = "DutchWindBraces"
    LABEL = "Wind braces under the purlin plates"
    FAMILY = "dutch"

    def emit(self, ctx, line=None):
        g = ctx.geo["dutch"]
        bays, H, PW = ctx.bays, g["H"], p("PostWidth")
        wl = leg("WindBraceLeg", "WindBraceDepth")
        self.made = []
        for sn, yy, _out in g["sides"]:
            for i in range(bays + 1):
                if not ctx.slot(("dutch", i)):
                    continue
                for tag, dirn in (("E", 1), ("W", -1)):
                    if (i == 0 and dirn < 0) or (i == bays and dirn > 0):
                        continue
                    sgn = "" if dirn > 0 else "-"
                    face = _sum(g["bent_x"](i), sgn + "(%s / 2 - %s)" % (PW, H))
                    x2 = _sum(face, sgn + wl)
                    zc = _sum(g["z_pub"], H)
                    nm = "WindBrace%d%s%s" % (i + 1, sn, tag)
                    ctx.member(nm, (face, yy(g["y_post"]), _sum(zc, neg(wl))),
                               (x2, yy(g["y_post"]), zc), p("WindBraceWidth"),
                               p("WindBraceDepth"), role="windbrace")
                    self.made.append((nm, "Post%d%s" % (i + 1, sn), "PurlinPlate" + sn))

    def emit_joints(self, ctx, line=None):
        for nm, post, plate in self.made:
            brace(ctx, nm + "Foot", nm, post, FLAT)
            brace(ctx, nm + "Head", nm, plate, FLAT)


@block
class DutchRafters(Block):
    """Rafters birdsmouthed over the wall plate and the purlin plate (HATJ
    p38, Fig 18), open mortise and tenon at the peak."""
    NAME = "DutchRafters"
    LABEL = "Rafters"
    FAMILY = "dutch"
    KIND = "roof"

    def emit(self, ctx, line=None):
        g = ctx.geo["dutch"]
        r, k, L, W, RS = g["r"], g["k"], g["L"], g["W"], p("RafterSize")
        n_raft = g["n_raft"]
        self.xs = [half(RS)] + ["(%d * %s / %d)" % (kk, L, n_raft)
                                for kk in range(1, n_raft)]
        self.xs += [_sum(L, neg(half(RS)))]

        def axis_pt(yu):
            # the axis point over the underside point at horizontal yu
            return (_sum(yu, "-%s * %s / (2 * %s)" % (r, RS, k)),
                    _sum(g["under"](yu), "%s / (2 * %s)" % (RS, k)))

        peak = half(W)
        yu_peak = _sum(peak, "%s * %s / (2 * %s)" % (r, RS, k))
        y_tail = "-(%s / %s)" % (p("RafterTail"), k)
        for kk, x in enumerate(self.xs):
            ty, tz = axis_pt(y_tail)
            _py, pz = axis_pt(yu_peak)
            for sn, yy, _out in g["sides"]:
                ctx.member("Rafter%d%s" % (kk + 1, sn), (x, yy(ty), tz), (x, peak, pz),
                           RS, RS, role="rafter")

    def emit_joints(self, ctx, line=None):
        T = p("PeakTenon")
        for kk in range(len(self.xs)):
            a, b = "Rafter%dS" % (kk + 1), "Rafter%dN" % (kk + 1)
            for nm, sn in ((a, "S"), (b, "N")):
                ctx.joint(nm + "Seat", nm, "WallPlate" + sn, {"JointType": "Birdsmouth"})
                ctx.joint(nm + "Purlin", nm, "PurlinPlate" + sn,
                          {"JointType": "Birdsmouth"})
            ctx.joint("Peak%d" % (kk + 1), a, b, {"JointType": "TongueFork",
                                                  "Thickness": T, "Pegs": 1})
