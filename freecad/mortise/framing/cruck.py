"""Cruck frame blocks (sources and geometry in ``crucks``): the cruck
truss as a bent whose options (``plates``: tie ends or spurs, ``arch``:
arch braces) may differ from line to line, the runs it carries (plates,
sills, purlins, ridge), wind braces and common rafters.

The cruck type (full, raised, base) and the apex are frame-wide: they
fix the heights of the sills, purlins and ridge every truss shares."""

from .. import core, crucks, frames
from ..crucks import _G, upper_at
from ..frames import _mul, _sum, p
from . import Block, Family, block, family

SCARF = {"JointType": "BridleScarf", "ScarfLength": p("ScarfLength"), "Pegs": 2}
LAP = {"JointType": "HalfLap", "Pegs": crucks.LAP_PEGS}
SEAT = {"JointType": "Trench", "SeatInLap": True}
HOUSING = {"JointType": "Trench"}


@family
class CruckFamily(Family):
    NAME = "cruck"
    LABEL = "Cruck frame (Alcock, Charles; TRADA joints)"
    TRADITION = crucks.TRADITION
    PARAMS = crucks.PARAMS
    OPTIONS = {"cruck": crucks.CRUCKS, "apex": crucks.APEXES, "braces": crucks.BRACES}
    GIVES = ("ground", "roof")

    @classmethod
    def datums(cls, ctx):
        G = ctx.geo["cruck"]["G"]
        ctx.give("ground", z=G.fz)
        # the carriers of the purlins: the blades' head legs (a base
        # cruck's principals), their backs at the frame's roof plane
        ctx.give("roof", pitch=G.pitch, s=G.s, c=G.c, tn=G.tn, my=G.my,
                 back_y=G.back_y,
                 back_z=lambda y: _sum(G.head_z(y), "%s / %s" % (G.hd, G.c)),
                 along=G.along)

    @classmethod
    def normalise(cls, recipe):
        has = any(b["block"] == "CruckRafters" for b in recipe.blocks)
        recipe.options["roof"] = "Common rafters" if has else "None"

    @classmethod
    def prepare(cls, recipe, values):
        return crucks.values_for(recipe.options.get("cruck", "Full"), values)

    @classmethod
    def check(cls, recipe, vals):
        o = recipe.options
        if recipe.bays < 1:
            raise ValueError("a frame needs at least one bay")
        cruck, apex = o.get("cruck", "Full"), o.get("apex", "Crossed")
        trusses = [x for x in recipe.lines if x and x.get("bent") == "CruckTruss"] or [{}]
        checks = [(cruck, crucks.CRUCKS, "cruck"), (apex, crucks.APEXES, "apex")]
        for t in trusses:
            checks.append((t.get("plates", o.get("plates", "Tie ends")), crucks.PLATES,
                           "plates"))
        checks += [(o.get("braces", "Straight"), crucks.BRACES, "braces"),
                   (o.get("roof", "Common rafters"), crucks.ROOFS, "roof")]
        for t in trusses:
            checks.append((t.get("arch", o.get("arch", "None")), crucks.ARCHES, "arch"))
        for v, allowed, what in checks:
            if v not in allowed:
                raise ValueError("%s must be one of %s" % (what, ", ".join(allowed)))
        for t in trusses:
            plates = t.get("plates", o.get("plates", "Tie ends"))
            if t.get("arch", o.get("arch", "None")) != "None" and (
                    cruck == "Base" or plates != "Spurs"):
                raise ValueError("arch braces belong to an open truss (Charles p26, the "
                                 "open arched truss): put the plates on spurs, on a full "
                                 "or raised cruck")
        for t in trusses:
            if cruck == "Base" and t.get("plates", o.get("plates", "Tie ends")) != "Spurs":
                raise ValueError("a base cruck stops at a high tie beam: put the wall "
                                 "plates on spurs")
        G = _G("PrincipalDepth" if cruck == "Base" else "BladeHeadDepth")
        if apex == "Butted" and frames.evaluate(G.tn, vals) < 1.0 - 1e-9:
            raise ValueError("a butted apex with a diagonal ridge needs a roof pitch over "
                             "45 deg (raise ApexHeight or the elbow)")

    @classmethod
    def setup(cls, ctx):
        o = ctx.options
        cruck, apex = o.get("cruck", "Full"), o.get("apex", "Crossed")
        G = _G("PrincipalDepth" if cruck == "Base" else "BladeHeadDepth")
        g = {"G": G, "cruck": cruck, "apex": apex,
             "sides": (("A", lambda y: y), ("B", G.my))}
        # wall plate and what it sits on, from the rafter plane
        g["y_pc"] = y_pc = "-" + p("PlateOutset")
        g["y_po"] = y_po = _sum(y_pc, "-%s / 2" % p("PlateWidth"))
        g["z_pt"] = z_pt = _sum(G.rafter_z(y_po), p("BirdsmouthDepth"))   # plate top
        g["z_pc"] = _sum(z_pt, "-%s / 2" % p("PlateHeight"))
        g["z_under"] = _sum(z_pt, "-" + p("PlateHeight"), p("PlateDrop"))  # tie / spur top
        # purlins on the head legs' backs, faces square to the slope
        g["y_pa"], g["z_pa"] = y_pa, z_pa = G.along(p("PurlinLevel"))
        off = "(%s + %s / 2 - %s)" % (G.hd, p("PurlinDepth"), p("PurlinTrench"))
        g["y_pur"] = _sum(y_pa, "-%s * %s" % (G.s, off))
        g["z_pur"] = _sum(z_pa, "%s * %s" % (G.c, off))
        half = G.half
        wr = p("RidgeWidth")
        g["z_rr"] = z_rr = _sum(G.rafter_z(_sum(half, "-%s / 2" % wr)),
                                p("RidgeBirdsmouth"))                       # ridge top
        if apex == "Saddle":
            # saddle under where the blades' inner faces would meet
            z_meet = _sum(p("ApexHeight"), "-%s / %s" % (G.hd, G.c))
            g["z_su"] = z_su = _sum(z_meet, "-" + p("SaddleDrop"))          # its underside
            z_st = _sum(z_su, p("SaddleHeight"))
            g["z_rb"] = _sum(z_st, "-" + p("RidgeSeat"))
        elif apex == "Yoke":
            # blade tips: the inner corner YokeGap clear of the ridge's side
            y_in = _sum(half, "-%s / 2" % wr, "-" + p("YokeGap"))
            g["y_tip"] = y_tip = _sum(y_in, "-%s * %s" % (G.hd, G.s))     # axis at the tip
            g["z_tip"] = z_tip = G.head_z(y_tip)
            z_inner = _sum(z_tip, "-%s * %s" % (G.hd, G.c))
            g["z_yt"] = z_yt = _sum(z_inner, "-" + p("YokeDrop"))           # yoke top
            g["z_rb"] = _sum(z_yt, "-" + p("RidgeSeat"))
        ctx.geo["cruck"] = g


def runs(ctx, base, y, z, w, h, role, roll="0", depth_v=200.0):
    """A run split just past a truss (Charles p25: scarfs at or just beyond
    each truss)."""
    v = ctx.vals
    gap_v = v["BladeWidth"] / 2 + v["ScarfGap"] + v["ScarfLength"] / 2 + depth_v / 4
    gap_e = _sum("%s / 2" % p("BladeWidth"), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                 "%s / 4" % depth_v)
    lo = ("-" + p("PlateOverhang"), -v["PlateOverhang"])
    hi = (_sum(_mul(ctx.bays, p("BayLength")), p("PlateOverhang")),
          ctx.bays * v["BayLength"] + v["PlateOverhang"])
    posts = [(i, i * v["BayLength"]) for i in range(ctx.bays + 1)]
    ctx.split_run(base, y, z, w, h, role, roll, gap_v, gap_e, lo, hi, posts, SCARF)


@block
class CruckRuns(Block):
    """Wall plates (outboard, at the rafter plane), sills under the feet,
    purlins on the head legs' backs and the ridge (its section and height
    set by the apex)."""
    NAME = "CruckRuns"
    LABEL = "Plates, sills, purlins and ridge"
    FAMILY = "cruck"
    KIND = "run"
    OPTIONS = {"sills": (True, False)}
    GIVES = ("plate", "sill", "purlin", "ridge")

    def emit(self, ctx, line=None):
        g = ctx.geo["cruck"]
        G, v = g["G"], ctx.vals
        for sn, my in g["sides"]:
            runs(ctx, "Plate" + sn, my(g["y_pc"]), g["z_pc"], p("PlateWidth"),
                 p("PlateHeight"), "plate", depth_v=v["PlateHeight"])
            ctx.give("plate", sn, run="Plate" + sn, y=my(g["y_pc"]), z=g["z_pc"],
                     w=p("PlateWidth"), h=p("PlateHeight"))
            if self.opt(ctx, "sills"):
                z = _sum(G.fz, "-%s / 2" % p("SillHeight"))
                runs(ctx, "Sill" + sn, my("0"), z, p("SillWidth"), p("SillHeight"), "sill",
                     depth_v=v["SillHeight"])
                ctx.give("sill", sn, run="Sill" + sn, y=my("0"), z=z, w=p("SillWidth"),
                         h=p("SillHeight"))
        for sn, my in g["sides"]:
            roll = G.pitch if sn == "A" else "0 deg - %s" % G.pitch
            runs(ctx, "Purlin" + sn, my(g["y_pur"]), g["z_pur"], p("PurlinWidth"),
                 p("PurlinDepth"), "purlin", roll, depth_v=v["PurlinDepth"])
            ctx.give("purlin", sn, run="Purlin" + sn, y=my(g["y_pur"]), z=g["z_pur"],
                     w=p("PurlinWidth"), h=p("PurlinDepth"), roll=roll)
        half, wr, apex = G.half, p("RidgeWidth"), g["apex"]
        if apex == "Butted":
            # diagonal ridge: top corner RidgeBirdsmouth above the rafters'
            # apex underside, a square of side RidgeWidth (pitch over 45 deg:
            # the side corners touch the common rafters' undersides, the top
            # corner stands in the V between them; no birdsmouth)
            hw = "%s * sqrt(2) / 2" % wr
            z_top = _sum(G.rafter_z(_sum(half, "-" + hw)), hw)
            z_ridge = _sum(z_top, "-%s * sqrt(2) / 2" % wr)
            runs(ctx, "Ridge", half, z_ridge, wr, wr, "ridge", "45 deg",
                 depth_v=v["RidgeWidth"])
            ctx.give("ridge", run="Ridge", y=half, z=z_ridge, w=wr, h=wr, seat="butted")
        elif apex == "Crossed":
            z_ridge = _sum(g["z_rr"], "-%s / 2" % p("RidgeDepth"))
            runs(ctx, "Ridge", half, z_ridge, wr, p("RidgeDepth"), "ridge",
                 depth_v=v["RidgeDepth"])
            ctx.give("ridge", run="Ridge", y=half, z=z_ridge, w=wr, h=p("RidgeDepth"),
                     seat="crossed")
        else:
            z_rr, z_rb = g["z_rr"], g["z_rb"]
            rd = "((%s) - (%s))" % (z_rr, z_rb)
            runs(ctx, "Ridge", half, "((%s) + (%s)) / 2" % (z_rr, z_rb), wr, rd, "ridge",
                 depth_v=150.0)
            ctx.give("ridge", run="Ridge", y=half, z="((%s) + (%s)) / 2" % (z_rr, z_rb),
                     w=wr, h=rd, seat=apex.lower())


@block
class CruckTruss(Block):
    """A pair of cruck blades (mirror halves of one tree) with a tie beam
    carrying the plates on its ends or spurs (``plates``), a collar, the
    apex (frame-wide ``apex``), optional arch braces (``arch``, an open
    truss), the feet tenoned into the sills and the purlins trenched into
    the backs (crucks module doc)."""
    NAME = "CruckTruss"
    LABEL = "Cruck truss"
    FAMILY = "cruck"
    KIND = "bent"
    PER_LINE = True
    OPTIONS = {"plates": crucks.PLATES, "arch": crucks.ARCHES}

    def emit(self, ctx, i):
        g = ctx.geo["cruck"]
        G, vals, sides = g["G"], ctx.vals, g["sides"]
        cruck, apex = g["cruck"], g["apex"]
        plates, arch = self.opt(ctx, "plates"), self.opt(ctx, "arch")
        x = _mul(i, p("BayLength"))
        xv = i * vals["BayLength"]
        bl = {sn: "Blade%d%s" % (i, sn) for sn, _ in sides}
        upper = dict(bl)                 # the member on the head-leg line at the apex
        tie = "Tie%d" % i
        new = []

        def member(*a, **kw):
            new.append(ctx.member(*a, **kw))
        # --- blades
        for sn, my in sides:
            foot = (x, my("0"), G.fz)
            elbow = (x, my(G.ky), G.kz)
            curve = {"Curve": core.CRUCK, "Elbow": elbow, "BendRadius": p("BendRadius"),
                     "HeadDepth": p("BladeHeadDepth"), "Tree": "Truss%d" % i}
            member(bl[sn], foot, None, p("BladeWidth"), p("BladeDepth"), curve=curve,
                   role=crucks.ROLE)
            if ctx.has_run("Sill" + sn):
                ctx.joint(bl[sn] + "Foot", bl[sn], ctx.run_piece("Sill" + sn, xv),
                          {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
                           "PegDistance": p("SillPegDistance"),
                           "TenonAlign": "Mortise member axis"})
        # --- tie beam (closed truss) and plates on its ends, or spurs
        if cruck == "Base":
            z_tc = p("BaseTieLevel")
            z_tt = _sum(z_tc, "%s / 2" % p("TieHeight"))
            y_te = _sum(G.back_y(_sum(z_tc, "-%s / 2" % p("TieHeight"))),
                        "-" + p("TieOverhang"))
        else:
            z_tc = _sum(g["z_under"], "-%s / 2" % p("TieHeight"))
            y_te = _sum(g["y_po"], "-" + p("TieBeyondPlate"))
        closed = cruck == "Base" or plates == "Tie ends"
        if closed:   # spurs on a full or raised cruck: an open truss, no tie beam
            member(tie, (x, y_te, z_tc), (x, G.my(y_te), z_tc), p("TieWidth"),
                   p("TieHeight"), role="tie")
        if cruck == "Base":
            # blades tenoned up into the tie's underside (drawn to its
            # centre: the joint decides the shoulder); principals from its
            # top on the head-leg line to the apex
            for m in new:
                if m.name in bl.values():
                    my_ = (lambda y: y) if m.name[-1] == "A" else G.my
                    m.end = (x, my_(G.head_y(z_tc)), z_tc)
            for sn, my in sides:
                ctx.joint(bl[sn] + "Head", bl[sn], tie,
                          {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
                           "PegDistance": 40.0})
                pr = "Principal%d%s" % (i, sn)
                member(pr, (x, my(G.head_y(z_tt)), z_tt), None, p("BladeWidth"),
                       p("PrincipalDepth"), role="principal")
                ctx.joint(pr + "Foot", pr, tie, {"JointType": "MortiseTenon",
                                                 "Through": False, "Pegs": 1,
                                                 "PegDistance": 40.0})
                upper[sn] = pr
        elif closed:
            for sn, _my in sides:
                ctx.joint(tie + sn, tie, bl[sn], dict(LAP))
        for sn, my in sides:
            if plates == "Tie ends":
                if ctx.has_run("Plate" + sn):
                    ctx.joint("Plate%d%s" % (i, sn), tie, ctx.run_piece("Plate" + sn, xv),
                              {"JointType": "Cog"})
            else:
                sp = "Spur%d%s" % (i, sn)
                z_sc = _sum(g["z_under"], "-%s / 2" % p("SpurHeight"))
                ys = _sum(g["y_po"], "-" + p("SpurBeyondPlate"))
                member(sp, (x, my(ys), z_sc), (x, my(G.foot_y(z_sc)), z_sc),
                       p("SpurWidth"), p("SpurHeight"), role="spur")
                ctx.joint(sp + "Blade", sp, bl[sn], {"JointType": "MortiseTenon",
                                                    "Through": False, "Pegs": 1,
                                                    "PegDistance": 40.0})
                if ctx.has_run("Plate" + sn):
                    ctx.joint("Plate%d%s" % (i, sn), sp, ctx.run_piece("Plate" + sn, xv),
                              {"JointType": "Cog"})
        # --- collar, lapped across both (blades or principals); a base
        # cruck's short principals have no room for one under a saddle, a
        # yoke or an apex tie, which then do its work
        has_collar = not (cruck == "Base" and apex in ("Saddle", "Yoke", "Butted"))
        _y_cl, z_cl = G.along(p("CollarLevel"))
        y_ce = _sum(G.back_y(_sum(z_cl, "-%s / 2" % p("CollarDepth"))),
                    "-" + p("CollarOverhang"))
        col = "Collar%d" % i
        if has_collar:
            member(col, (x, y_ce, z_cl), (x, G.my(y_ce), z_cl), p("CollarWidth"),
                   p("CollarDepth"), role="collar")
            for sn, _my in sides:
                ctx.joint(col + sn, col, upper[sn], dict(LAP))
            if arch != "None":
                crucks._arch_braces(i, x, arch, col, z_cl, upper, bl, sides, cruck, vals,
                                    G, ctx.members, ctx.joints)
        # --- apex
        ridge = ctx.run_piece("Ridge", xv)
        half, wr = G.half, p("RidgeWidth")
        ends = {}
        if apex == "Crossed":
            # the blades run past the crossing until their back corner is
            # ApexReach past the ridge's far side
            y_back_end = _sum(half, "%s / 2" % wr, p("ApexReach"))
            y_axis_end = _sum(y_back_end, "%s * %s" % (G.hd, G.s))
            for sn, my in sides:
                ends[sn] = (x, my(y_axis_end), G.head_z(y_axis_end))
            ctx.joint("Apex%d" % i, upper["A"], upper["B"], dict(LAP))
            for sn, _my in sides:
                ctx.joint("RidgeSeat%d%s" % (i, sn), upper[sn], ridge, dict(SEAT))
        elif apex == "Saddle":
            sad = "Saddle%d" % i
            z_su = g["z_su"]
            y_su = G.head_y(z_su)
            for sn, my in sides:
                ends[sn] = (x, my(y_su), z_su)
            y_se = _sum(G.back_y(z_su), "-" + p("SaddleOverhang"))
            z_sc2 = _sum(z_su, "%s / 2" % p("SaddleHeight"))
            member(sad, (x, y_se, z_sc2), (x, G.my(y_se), z_sc2), p("SaddleWidth"),
                   p("SaddleHeight"), role="saddle")
            for sn, _my in sides:
                ctx.joint("%sHead%s" % (sad, sn), upper[sn], sad,
                          {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
                           "PegDistance": 40.0})
            ctx.joint("%sRidge" % sad, sad, ridge, dict(HOUSING))
        elif apex == "Yoke":
            yk = "Yoke%d" % i
            for sn, my in sides:
                ends[sn] = (x, my(g["y_tip"]), g["z_tip"])
            z_yc = _sum(g["z_yt"], "-%s / 2" % p("YokeHeight"))
            y_ye = _sum(G.back_y(_sum(z_yc, "-%s / 2" % p("YokeHeight"))),
                        "-" + p("CollarOverhang"))
            member(yk, (x, y_ye, z_yc), (x, G.my(y_ye), z_yc), p("YokeWidth"),
                   p("YokeHeight"), role="yoke")
            for sn, _my in sides:
                ctx.joint("%s%s" % (yk, sn), yk, upper[sn], dict(LAP))
            ctx.joint("%sRidge" % yk, yk, ridge, dict(HOUSING))
        else:   # Butted
            # each blade runs past the centre plane far enough that its
            # square end lies wholly beyond it; the butt joint trims both
            # on the plane
            y_ax = _sum(half, "%s * %s" % (G.hd, G.s))
            for sn, my in sides:
                ends[sn] = (x, my(y_ax), G.head_z(y_ax))
            at = "ApexTie%d" % i
            z_at = _sum(p("ApexHeight"), "-" + p("ApexTieDrop"))
            y_ae = _sum(G.back_y(_sum(z_at, "-%s / 2" % p("ApexTieDepth"))),
                        "-" + p("CollarOverhang"))
            member(at, (x, y_ae, z_at), (x, G.my(y_ae), z_at), p("ApexTieWidth"),
                   p("ApexTieDepth"), role="collar")
            ctx.joint("Apex%d" % i, upper["A"], upper["B"], {"JointType": "Butt"})
            for sn, _my in sides:
                ctx.joint("%s%s" % (at, sn), at, upper[sn], dict(LAP))
                ctx.joint("RidgeSeat%d%s" % (i, sn), upper[sn], ridge, dict(HOUSING))
        for m in new:
            if m.end is None and m.name in upper.values():
                m.end = ends[m.name[-1]]
        # --- purlins in trenches in the head legs' backs
        for sn, _my in sides:
            if ctx.has_run("Purlin" + sn):
                ctx.joint("Trench%d%s" % (i, sn),
                          upper_at(upper, bl, sn, cruck, vals, "PurlinLevel"),
                          ctx.run_piece("Purlin" + sn, xv), dict(HOUSING))
        ctx.publish(("cruck", i), {"blades": bl, "upper": upper})
        ctx.publish(("carrier", i), {sn: upper_at(upper, bl, sn, cruck, vals, "PurlinLevel")
                                     for sn, _my in sides} | {"width": p("BladeWidth")})


@block
class CruckWindBraces(Block):
    """Wind braces from each truss towards each neighbouring bay, in the
    slope between the head leg's back and the purlin (CompoundBrace),
    curved with ``braces`` "Curved"."""
    NAME = "CruckWindBraces"
    LABEL = "Wind braces"
    FAMILY = "cruck"
    GIVES = ()

    def emit(self, ctx, line=None):
        braces = ctx.options.get("braces", "Straight")
        if braces == "None":
            return
        g = ctx.geo["cruck"]
        G, vals, cruck, bays = g["G"], ctx.vals, g["cruck"], ctx.bays
        y_pa, z_pa = g["y_pa"], g["z_pa"]
        for i in range(bays + 1):
            carriers = ctx.slot(("carrier", i))
            if not carriers:
                continue
            cw = carriers["width"]
            wb = {"JointType": "CompoundBrace", "Pegs": 1, "TenonDepth": "%s * 0.4" % cw}
            x = _mul(i, p("BayLength"))
            xv = i * vals["BayLength"]
            for sn, my in g["sides"]:
                carrier = carriers[sn]
                for d, ok in ((+1.0, i < bays), (-1.0, i > 0)):
                    if not ok:
                        continue
                    nm = "WindBrace%d%s%s" % (i, sn, "R" if d > 0 else "L")
                    face = _sum(x, _mul(d, "%s / 2" % cw))
                    hx = _sum(face, _mul(d, p("WindBraceReach")))
                    # the band point under the purlin's axis: half the trench
                    # below the back, then along the slope
                    bk = "(%s - %s / 2)" % (G.hd, p("PurlinTrench"))
                    y_bb = _sum(y_pa, "-%s * %s" % (G.s, bk))
                    z_bb = _sum(z_pa, "%s * %s" % (G.c, bk))
                    down = "(%s / 2)" % p("PurlinWidth")
                    foot_s = "(%s / 2 + %s)" % (p("PurlinWidth"), p("WindBraceDrop"))
                    hy = _sum(y_bb, "-%s * %s" % (G.c, down))
                    hz = _sum(z_bb, "-%s * %s" % (G.s, down))
                    fy = _sum(y_bb, "-%s * %s" % (G.c, foot_s))
                    fz = _sum(z_bb, "-%s * %s" % (G.s, foot_s))
                    ux = "(%s) / sqrt(%s * %s + %s * %s)" % (
                        _mul(-d, p("WindBraceReach")), p("WindBraceReach"),
                        p("WindBraceReach"), p("WindBraceDrop"), p("WindBraceDrop"))
                    roll = "90 deg %s atan((%s) * %s)" % ("+" if sn == "A" else "-", ux,
                                                          G.tn)
                    wcurve = None
                    if braces == "Curved":
                        wcurve = {"Curve": core.ARCHED_AXIS, "Rise": p("WindBraceRise"),
                                  "StraightEnds": p("BraceStraightEnds"),
                                  "CurveFace": frames.WIND_BOW_FACE[(sn, d > 0)]}
                    ctx.member(nm, (hx, my(hy), hz), (face, my(fy), fz), p("PurlinTrench"),
                               p("WindBraceDepth"), roll, curve=wcurve, role="windbrace")
                    ctx.joint(nm + "Blade", nm, carrier, dict(wb))
                    hxv = xv + d * (ctx.ev(cw) / 2 + vals["WindBraceReach"])
                    ctx.joint(nm + "Purlin", nm, ctx.run_piece("Purlin" + sn, hxv),
                              dict(wb))


@block
class CruckRafters(Block):
    """Common rafters between the trusses on the purlins, birdsmouthed over
    the plates and (unless the apex is butted) the ridge."""
    NAME = "CruckRafters"
    LABEL = "Common rafters"
    FAMILY = "cruck"
    KIND = "roof"

    def emit(self, ctx, line=None):
        g = ctx.geo["cruck"]
        crucks._rafters(ctx.bays, ctx.vals, g["G"], ctx.members, ctx.joints,
                        ctx.run_piece, g["G"].half, g["apex"] != "Butted")
