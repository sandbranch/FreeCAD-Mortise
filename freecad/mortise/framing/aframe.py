"""A-frame blocks: couples of rafters that are wall and roof at once, on a
floor tie, with a collar at loft level, purlins on their backs and,
optionally, a ridge in a halved apex. Sources in ``docs/aframe-sources.md``.

- K. Nicole Lantz, *Everyone's Cabin in the Woods* (USDA Forest Service, Alaska
  Region, 2010) p43: rafters joined at the peak descend outward to the main
  floor level, the roof surface ties the rafters together, only the two
  end walls are vertical; p49: Outlying Cabin plan 29L (1963), the front an
  equilateral triangle 16 ft on all sides, four 4 x 6 x 20 ft floor joists
  on footings front, centre and rear (or 6 x 6 posts sunk 3 ft), a loft.
- Mulfinger, *Back to the Cabin* p89: built from standard milled lumber,
  often from kits, non-bearing end walls that can be fully glazed, rafter
  lengths in 4 ft steps, the midspan ties working as the loft's floor
  joists; p87: the rafters' continuity from ridge to floor is critical.
- Rahn, *The Modern A-Frame* (2018), A-Frame Reframe: Reemelin's 1953
  A-frame in Mill Valley has its frame beams every seven feet.

Every member size, the floor tie, the sills, the collar's height (a half
of the rise, after "midspan"), the purlin count and every joint are
chosen: the sources give the triangle, the spacing and the parts, not the
timbers. The parts are written as heavy timber couples on a grid, so a line
may carry another bent and a couple may stand in another family's frame
that gives the ground and sills it needs.
"""

from .. import frames, traditions
from ..frames import _mul, _sum, p
from . import Block, Family, block, family

FT, IN = 304.8, 25.4
TRADITION = traditions.AMERICAN.name
APEXES = ("Bridle", "Halved, ridge")

PARAMS = (
    ("Span", 16 * FT, "rafters' outer faces apart at the floor tie's top (Lantz p49: plan 29L "
                      "is an equilateral triangle 16 ft on all sides)"),
    ("Pitch", 60.0, "rafter pitch (deg; Lantz p49: equilateral, 60 deg)"),
    ("BayLength", 7 * FT, "couple spacing (Rahn, A-Frame Reframe: Reemelin's frame beams every "
                          "seven feet)"),
    ("MaxPieceLength", 6000.0, "longest sill or purlin piece before a scarf (chosen)"),
    ("ScarfLength", 500.0, "bridle scarf length in sills, purlins and the ridge (chosen)"),
    ("ScarfGap", 20.0, "clear distance from a scarf to the floor tie or rafter (chosen)"),
    ("RafterWidth", 150.0, "rafter thickness, along the building (chosen)"),
    ("RafterDepth", 250.0, "rafter depth, square to the slope (chosen)"),
    ("SillWidth", 200.0, "sill width; a sill under each row of rafter feet (chosen)"),
    ("SillHeight", 200.0, "sill height, on the ground (chosen)"),
    ("SillOverhang", 150.0, "sills past the end couples (chosen)"),
    ("TieWidth", 150.0, "floor tie width: the couple's bottom chord across the building, "
                        "carrying the floor (chosen)"),
    ("TieHeight", 250.0, "floor tie height (chosen)"),
    ("TieOverhang", 150.0, "floor tie past the rafter's outer face (chosen)"),
    ("CogDepth", 25.0, "floor tie let down over each sill by a cog (chosen)"),
    ("CollarLevel", 0.5, "collar height as a fraction of the rafter axes' rise over the tie "
                         "(Mulfinger p89: the midspan ties carry the loft floor; the fraction "
                         "is chosen)"),
    ("CollarWidth", 100.0, "collar thickness (chosen)"),
    ("CollarDepth", 250.0, "collar depth (chosen)"),
    ("PurlinWidth", 150.0, "purlin width, along the slope (chosen)"),
    ("PurlinDepth", 175.0, "purlin depth, square to the slope (chosen)"),
    ("PurlinTrench", 50.0, "purlin let into the rafters' backs (chosen)"),
    ("GableOverhang", 450.0, "purlins and ridge past the end couples (chosen)"),
    ("RidgeWidth", 150.0, "ridge width, with a halved apex (chosen)"),
    ("RidgeDepth", 175.0, "ridge depth (chosen)"),
    ("RidgeSeat", 30.0, "ridge let into the rafters' backs above the crossing (chosen)"),
    ("ApexReach", 75.0, "rafter backs past the ridge's sides (chosen)"),
    ("PeakTenon", 50.0, "bridle apex: tongue thickness (chosen)"),
    ("FootTenon", 100.0, "rafter foot: blind tenon length into the floor tie (chosen)"),
    ("FootPegDistance", 45.0, "rafter foot: peg centre from the tie's top face along the tenon "
                              "(chosen; the tenon enters at the pitch)"),
)


@family
class AFrameFamily(Family):
    NAME = "aframe"
    LABEL = "A-frame (couples on a floor tie)"
    TRADITION = TRADITION
    PARAMS = PARAMS
    OPTIONS = {"apex": APEXES, "purlins": (2, 0, 1, 3, 4)}
    GIVES = ("ground", "roof")

    @classmethod
    def check(cls, recipe, vals):
        if recipe.bays < 1:
            raise ValueError("an A-frame needs at least one bay")
        if recipe.options.get("apex", APEXES[0]) not in APEXES:
            raise ValueError("apex must be one of %s" % ", ".join(APEXES))
        if not 30.0 <= vals["Pitch"] <= 75.0:
            raise ValueError("Pitch must lie between 30 and 75 deg (A-frames are steep: the "
                             "roof is the wall; Lantz p43)")
        if not 0.15 <= vals["CollarLevel"] <= 0.8:
            raise ValueError("CollarLevel must lie between 0.15 and 0.8 of the rise")
        g = _geometry(vals)
        if g["half"] <= g["foot"] + vals["RafterDepth"]:
            raise ValueError("the span is too small for rafters %.0f deep at this pitch"
                             % vals["RafterDepth"])

    @classmethod
    def setup(cls, ctx):
        s, c, t = ("%s(%s)" % (f, p("Pitch")) for f in ("sin", "cos", "tan"))
        hd = "(%s / 2)" % p("RafterDepth")
        tb = "(%s)" % _sum(p("SillHeight"), "-" + p("CogDepth"))   # floor tie's underside
        zt = "(%s)" % _sum(tb, p("TieHeight"))                      # and its top
        half = "(%s / 2)" % p("Span")
        my = lambda y: _sum(p("Span"), "-(%s)" % y)          # noqa: E731

        def back_z(y):        # rafter back (outer face), side A
            return _sum(zt, "(%s) * %s" % (y, t))

        def back_y(z):
            return "((%s) - (%s)) / %s" % (z, zt, t)

        def axis_z(y):        # rafter axis, side A: half a depth inside the back
            return _sum(zt, "((%s) - %s / %s) * %s" % (y, hd, s, t))
        ctx.geo["aframe"] = {
            "tb": tb, "s": s, "c": c, "t": t, "hd": hd, "zt": zt, "half": half, "my": my,
            "back_z": back_z, "back_y": back_y, "axis_z": axis_z,
            "foot": "(%s / %s)" % (hd, s),                   # axis y at the tie's top
            "sides": (("A", lambda y: y), ("B", my)),
        }

    @classmethod
    def datums(cls, ctx):
        g = ctx.geo["aframe"]
        ctx.give("ground", z="0")
        ctx.give("roof", pitch=p("Pitch"), s=g["s"], c=g["c"], tn=g["t"], my=g["my"],
                 back_y=g["back_y"], back_z=g["back_z"], along=None)


def _geometry(vals):
    """Plain numbers for the checks (same formulas as ``setup``)."""
    import math
    s = math.sin(math.radians(vals["Pitch"]))
    return {"half": vals["Span"] / 2, "foot": vals["RafterDepth"] / 2 / s}


def _collar_z(g):
    """The collar's axis height: CollarLevel of the rafter axes' rise."""
    rise = "(%s - %s)" % (g["axis_z"](g["half"]), g["zt"])
    return _sum(g["zt"], "%s * %s" % (p("CollarLevel"), rise))


def _purlin_us(ctx):
    """Distances along the rafter back, from its outer foot corner, of each
    purlin's axis (``purlins`` per side). A collar's half lap takes the
    rafter's whole depth over its band, so the purlins keep off it: they
    are spread evenly over the stretch below the band and the stretch above
    it up to the apex joint, each purlin going to whichever stretch then
    has the wider spacing (decided at the values the frame is built with,
    like any count; chosen)."""
    g = ctx.geo["aframe"]
    s, c, t = g["s"], g["c"], g["t"]
    n = int(ctx.options.get("purlins", 2))
    # the collar's band where the trenches are: between the back and the
    # trench's depth (a point d under the back at height z lies at
    # u = (z - zt + d cos) / sin along it)
    u_col = "((%s) - %s + %s * %s / 2) / %s" % (_collar_z(g), g["zt"], p("PurlinTrench"), c,
                                               s)
    zone = "(%s / (2 * %s) + %s / (2 * %s))" % (p("CollarDepth"), s, p("PurlinTrench"), t)
    top = "(%s / %s - %s * (1 + %s) / %s)" % (g["half"], c, p("RafterDepth"), c, s)
    hw = "%s / 2" % p("PurlinWidth")          # a purlin's half footprint on the back
    parts = [["0", "(%s - %s - %s)" % (u_col, zone, hw), 0],
             ["(%s + %s + %s)" % (u_col, zone, hw), "(%s - %s)" % (top, hw), 0]]
    lens = [max(ctx.ev(b) - ctx.ev(a), 0.0) for a, b, _m in parts]
    for _ in range(n):
        k = max((0, 1), key=lambda j: (lens[j] / (parts[j][2] + 2), j))
        parts[k][2] += 1
    for (a, b, m), ln in zip(parts, lens):
        if m and ln / (m + 1) < ctx.vals["PurlinWidth"]:
            raise ValueError("%d purlins per side do not fit the rafters' backs clear of the "
                             "collar and the apex (%.0f mm between them, a purlin is %.0f "
                             "wide): use fewer purlins" % (n, ln / (m + 1),
                                                           ctx.vals["PurlinWidth"]))
    out = []
    for a, b, m in parts:
        for k in range(1, m + 1):
            out.append(_sum(a, "((%s) - (%s)) * %d / %d" % (b, a, k, m + 1)))
    return out


def _split(ctx, base, y, z, w, h, role, roll, lo_name, near, depth):
    """A run along the building, split into pieces no longer than
    MaxPieceLength just past a couple (clear of the couple by ScarfGap),
    bridle scarfed."""
    v = ctx.vals
    off_e = _sum("%s / 2" % p(near), p("ScarfGap"), "%s / 2" % p("ScarfLength"),
                 "%s / 4" % p(depth))
    off_v = v[near] / 2 + v["ScarfGap"] + v["ScarfLength"] / 2 + v[depth] / 4
    lo = ("-" + p(lo_name), -v[lo_name])
    hi = (_sum(_mul(ctx.bays, p("BayLength")), p(lo_name)),
          ctx.bays * v["BayLength"] + v[lo_name])
    posts = [(i, ctx.grid_xv(i)) for i in range(ctx.bays + 1)]
    ctx.split_run(base, y, z, w, h, role, roll, off_v, off_e, lo, hi, posts,
                  {"JointType": "BridleScarf", "ScarfLength": p("ScarfLength"), "Pegs": 2})


@block
class AFrameRuns(Block):
    """Sills under each row of rafter feet, purlins on the rafters' backs
    (rolled to the slope, trenched into every couple) and, with a halved
    apex, the ridge in the crossing."""
    NAME = "AFrameRuns"
    LABEL = "Sills, purlins and ridge"
    FAMILY = "aframe"
    KIND = "run"
    OPTIONS = {"sills": (True, False)}
    GIVES = ("sill", "purlin", "ridge")

    def emit(self, ctx, line=None):
        g = ctx.geo["aframe"]
        s, c = g["s"], g["c"]
        if self.opt(ctx, "sills"):
            z = "%s / 2" % p("SillHeight")
            for sn, my in g["sides"]:
                y = my(g["foot"])
                _split(ctx, "Sill" + sn, y, z, p("SillWidth"), p("SillHeight"), "sill", 0.0,
                       "SillOverhang", "TieWidth", "SillHeight")
                ctx.give("sill", sn, run="Sill" + sn, y=y, z=z, w=p("SillWidth"),
                         h=p("SillHeight"))
        # purlin axis: the back point u along the slope, then out square to
        # the slope by half its depth less the trench
        out = "(%s / 2 - %s)" % (p("PurlinDepth"), p("PurlinTrench"))
        for k, u in enumerate(_purlin_us(ctx), 1):
            yb, zb = "(%s) * %s" % (u, c), _sum(g["zt"], "(%s) * %s" % (u, s))
            y = _sum(yb, "-%s * %s" % (out, s))
            z = _sum(zb, "%s * %s" % (out, c))
            for sn, my in g["sides"]:
                roll = p("Pitch") if sn == "A" else "-(%s)" % p("Pitch")
                base = "Purlin%s%d" % (sn, k)
                _split(ctx, base, my(y), z, p("PurlinWidth"), p("PurlinDepth"), "purlin",
                       roll, "GableOverhang", "RafterWidth", "PurlinDepth")
                if k == 1:
                    ctx.give("purlin", sn, run=base, y=my(y), z=z, w=p("PurlinWidth"),
                             h=p("PurlinDepth"), roll=roll)
        ctx.publish("aframe purlins", len(_purlin_us(ctx)))
        if ctx.options.get("apex", APEXES[0]) == "Halved, ridge":
            # lower corners on the backs above the crossing, let in RidgeSeat
            wr = p("RidgeWidth")
            z_c = g["back_z"](_sum(g["half"], "%s / 2" % wr))
            z = _sum(z_c, "-" + p("RidgeSeat"), "%s / 2" % p("RidgeDepth"))
            _split(ctx, "Ridge", g["half"], z, wr, p("RidgeDepth"), "ridge", 0.0,
                   "GableOverhang", "RafterWidth", "RidgeDepth")
            ctx.give("ridge", run="Ridge", y=g["half"], z=z, w=wr, h=p("RidgeDepth"),
                     seat="crossed")


@block
class AFrameCouple(Block):
    """One couple: a floor tie across the building, cogged over the sills;
    two rafters tenoned and pegged into its top, meeting at a bridle
    (tongue and fork) or halved past each other with the ridge seated in
    the crossing; a collar lapped to both at loft level; every purlin
    trenched into the rafters' backs."""
    NAME = "AFrameCouple"
    LABEL = "A-frame couple (rafters, floor tie, collar)"
    FAMILY = "aframe"
    KIND = "bent"
    PER_LINE = True
    OPTIONS = {"collar": (True, False)}

    def emit(self, ctx, i):
        g = ctx.geo["aframe"]
        s, t, hd, zt, half = g["s"], g["t"], g["hd"], g["zt"], g["half"]
        x, xv = ctx.grid_x(i), ctx.grid_xv(i)
        tie = "FloorTie%d" % i
        tz = _sum(g["tb"], "%s / 2" % p("TieHeight"))
        ctx.member(tie, (x, "-" + p("TieOverhang"), tz),
                   (x, _sum(p("Span"), p("TieOverhang")), tz),
                   p("TieWidth"), p("TieHeight"), role="tie")
        apex = ctx.options.get("apex", APEXES[0])
        if apex == "Bridle":
            y_end = half
        else:
            y_back_end = _sum(half, "%s / 2" % p("RidgeWidth"), p("ApexReach"))
            y_end = _sum(y_back_end, "%s * %s" % (hd, s))
        r = {}
        for sn, my in g["sides"]:
            r[sn] = nm = "Rafter%d%s" % (i, sn)
            ctx.member(nm, (x, my(g["foot"]), zt), (x, my(y_end), g["axis_z"](y_end)),
                       p("RafterWidth"), p("RafterDepth"), role="rafter")
            ctx.joint(nm + "Foot", nm, tie,
                      {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
                       "TenonLength": p("FootTenon"), "PegDistance": p("FootPegDistance")})
            sill = ctx.datum("sill", sn)
            if sill:
                ctx.joint("Cog%d%s" % (i, sn), tie, ctx.run_piece(sill["run"], xv),
                          {"JointType": "Cog"})
        if apex == "Bridle":
            ctx.joint("Apex%d" % i, r["A"], r["B"],
                      {"JointType": "TongueFork", "Thickness": p("PeakTenon"), "Pegs": 1})
        else:
            ctx.joint("Apex%d" % i, r["A"], r["B"], {"JointType": "HalfLap", "Pegs": 1})
            rg = ctx.datum("ridge")
            if rg:
                for sn in "AB":
                    ctx.joint("RidgeSeat%d%s" % (i, sn), r[sn], ctx.run_piece(rg["run"], xv),
                              {"JointType": "Trench", "SeatInLap": True})
        if self.opt(ctx, "collar"):
            zc = _collar_z(g)
            yc = _sum(g["foot"], "(%s - %s) / %s" % (zc, zt, t))   # rafter A's axis there
            col = "Collar%d" % i
            ctx.member(col, (x, yc, zc), (x, g["my"](yc), zc), p("CollarWidth"),
                       p("CollarDepth"), role="collar")
            for sn in "AB":
                ctx.joint(col + sn, col, r[sn], {"JointType": "HalfLap", "Pegs": 1})
        for k in range(1, (ctx.slot("aframe purlins") or 0) + 1):
            for sn in "AB":
                base = "Purlin%s%d" % (sn, k)
                if ctx.has_run(base):
                    ctx.joint("Trench%d%s%d" % (i, sn, k), r[sn], ctx.run_piece(base, xv),
                              {"JointType": "Trench"})
        ctx.publish(("carrier", i), {"A": r["A"], "B": r["B"], "width": p("RafterWidth")})
        ctx.publish(("tie", i), tie)
