"""Box frame blocks (TRADA green oak; the geometry and sources are in
``frames``): the box frame bent, its wall plates and sills, wall braces and
the two roofs. ``presets.box_frame`` puts them together as
``frames.box_frame`` used to."""

from .. import core, frames
from ..frames import _mul, _sum, p
from . import Block, Family, block, family

TRUSS_ROOFS = {"Principal trusses": "collar", "King post trusses": "king",
               "Queen post trusses": "queen"}


@family
class BoxFamily(Family):
    NAME = "box"
    LABEL = "Box frame (TRADA green oak)"
    TRADITION = None          # the joints keep the document's default tradition
    PARAMS = frames.PARAMS
    OPTIONS = {"braces": frames.BRACES}
    GIVES = ("ground",)

    @classmethod
    def datums(cls, ctx):
        ctx.give("ground", z="0")

    @classmethod
    def normalise(cls, recipe):
        roof = "None"
        for b in recipe.blocks:
            if b["block"] == "BoxCoupledRoof":
                roof = "Coupled rafters"
            elif b["block"] == "BoxTrussRoof":
                roof = {v: k for k, v in TRUSS_ROOFS.items()}[b.get("truss", "collar")]
        recipe.options["roof"] = roof

    @classmethod
    def check(cls, recipe, vals):
        if recipe.bays < 1:
            raise ValueError("a frame needs at least one bay")
        o = recipe.options
        if o.get("braces", "Straight") not in frames.BRACES:
            raise ValueError("braces must be one of %s" % ", ".join(frames.BRACES))
        if o.get("roof", "None") not in frames.ROOFS:
            raise ValueError("roof must be one of %s" % ", ".join(frames.ROOFS))

    @classmethod
    def setup(cls, ctx):
        H = p("PostHeight")
        head = _sum(H, p("PlateHeight"), "-" + p("TieDrop"))   # post top = tie underside
        ctx.geo["box"] = {
            "H": H, "head": head,
            "plate_z": _sum(H, "%s / 2" % p("PlateHeight")),
            "tie_z": _sum(head, "%s / 2" % p("TieHeight")),
            # (row, y, inward, post roll)
            "rows": (("A", "0", +1.0, 90.0), ("B", p("Span"), -1.0, -90.0)),
        }


def braces_of(ctx):
    return ctx.options.get("braces", "Straight")


def split(ctx, base, y, z, w, h, role, roll=0.0):
    """A run of the box frame: plates, sills, purlins and the ridge,
    scarfed by bridle scarfs placed by ``frames.scarf_offset``."""
    v = ctx.vals
    br = braces_of(ctx)
    off_v, off_e = frames.scarf_offset(v, role, br != "None", br == "Curved")
    lo = ("-" + p("PlateOverhang"), -v["PlateOverhang"])
    hi = (_sum(_mul(ctx.bays, p("BayLength")), p("PlateOverhang")),
          ctx.bays * v["BayLength"] + v["PlateOverhang"])
    posts = [(i, ctx.grid_xv(i)) for i in range(ctx.bays + 1)]
    ctx.split_run(base, y, z, w, h, role, roll, off_v, off_e, lo, hi, posts,
                  {"JointType": "BridleScarf", "ScarfLength": p("ScarfLength"), "Pegs": 2})


@block
class BoxRuns(Block):
    """Wall plates on the post heads and, with ``sills``, sills under the
    feet, the length of the frame and past it by PlateOverhang."""
    NAME = "BoxRuns"
    LABEL = "Wall plates and sills"
    FAMILY = "box"
    KIND = "run"
    OPTIONS = {"sills": (True, False)}
    GIVES = ("plate", "sill")

    def emit(self, ctx, line=None):
        g = ctx.geo["box"]
        for rn, y, _inward, _roll in g["rows"]:
            split(ctx, "Plate" + rn, y, g["plate_z"], p("PlateWidth"), p("PlateHeight"),
                  "plate")
            ctx.give("plate", rn, run="Plate" + rn, y=y, z=g["plate_z"], w=p("PlateWidth"),
                     h=p("PlateHeight"))
            if self.opt(ctx, "sills"):
                z = "-%s / 2" % p("SillHeight")
                split(ctx, "Sill" + rn, y, z, p("SillWidth"), p("SillHeight"), "sill")
                ctx.give("sill", rn, run="Sill" + rn, y=y, z=z, w=p("SillWidth"),
                         h=p("SillHeight"))


ROWS = (("A", +1.0, 90.0), ("B", -1.0, -90.0))   # (side, inward, post roll)
LAP = {"JointType": "HalfLap", "Pegs": 2}
SEAT = {"JointType": "Trench", "SeatInLap": True}
PEGGED = {"JointType": "MortiseTenon", "Through": False, "Pegs": 1, "PegDistance": 40.0}


def on(ctx, run, y, w):
    """Whether a member of width ``w`` at ``y`` stands on the run datum
    ``run`` (its footprint inside the run's width): evaluated, so it is
    decided when the frame is built, like any other topology."""
    return abs(ctx.ev(y) - ctx.ev(run["y"])) + ctx.ev(w) / 2 <= ctx.ev(run["w"]) / 2 + 1e-6


@block
class BoxBent(Block):
    """Jowl posts (the jowl facing in, TRADA pp57-58, p116) and a tie beam,
    the English tying joint at each post head (post into the plate, tie
    cogged over the plate, jowl into the tie), the feet tenoned into the
    sills, a tie brace from each post (frames module doc).

    Built against the frame's datums (the plates, the sills, the ground),
    so it stands on a line of any frame that has wall plates: the posts
    under the plates, the tie over them. With ``truss`` "Principal
    rafters" it carries the roof too: principal rafters from the tie to
    the apex, their backs in the frame's roof plane, the purlins trenched
    into them and the ridge seated in their crossing, as the timber-framed
    end wall or hall truss of a cruck house (Alcock p97, end wall code T:
    tie-beam and principal rafters; p75: cruck houses with box-frame
    trusses; p73: crucks at the gables, tie-beam trusses between)."""
    NAME = "BoxBent"
    LABEL = "Box frame bent (jowl posts, tie beam)"
    FAMILY = "box"
    KIND = "bent"
    PER_LINE = True
    OPTIONS = {"truss": ("None", "Principal rafters")}

    @classmethod
    def needs(cls, spec):
        if spec.get("truss", "None") == "Principal rafters":
            return ("plate", "ground", "roof", "ridge")
        return ("plate", "ground")

    def emit(self, ctx, i):
        need = self.LABEL
        pl = {rn: ctx.datum("plate", rn, need=need) for rn, _d, _r in ROWS}
        ground = ctx.datum("ground", need=need)["z"]
        x, xv = ctx.grid_x(i), ctx.grid_xv(i)
        a = pl["A"]
        head = _sum(a["z"], "%s / 2" % a["h"], "-" + p("TieDrop"))   # post top = tie underside
        tie_z = _sum(head, "%s / 2" % p("TieHeight"))
        jowl = {"Size": p("JowlSize"), "Length": p("JowlLength"), "Taper": p("JowlTaper"),
                "Face": "+z", "End": "End"}
        for rn, _inward, roll in ROWS:
            # Roll turns the post so its +z (the jowl face) points into the
            # building: a vertical member's z is global X before Roll
            y = pl[rn]["y"]
            ctx.member("Post%s%d" % (rn, i), (x, y, ground), (x, y, head),
                       p("PostSize"), p("PostSize"), roll, jowl=dict(jowl), role="post")
        ctx.member("Tie%d" % i, (x, _sum(a["y"], "-" + p("TieOverhang")), tie_z),
                   (x, _sum(pl["B"]["y"], p("TieOverhang")), tie_z),
                   p("TieWidth"), p("TieHeight"), role="tie")
        braces = braces_of(ctx)
        curve = None
        if braces == "Curved":
            curve = {"Curve": core.ARCHED_AXIS, "Rise": p("BraceRise"),
                     "StraightEnds": p("BraceStraightEnds")}
        brace_kw = {"JointType": "BraceTenon", "Pegs": 2,
                    "TenonDepth": p("BraceTenonDepth")}
        for rn, inward, _roll in ROWS:
            post, y = "Post%s%d" % (rn, i), pl[rn]["y"]
            ctx.tying("Tying%s%d" % (rn, i), post, ctx.run_piece(pl[rn]["run"], xv),
                      "Tie%d" % i)
            sill = ctx.datum("sill", rn)
            if sill and on(ctx, sill, y, p("PostSize")):
                ctx.joint("Foot%s%d" % (rn, i), post, ctx.run_piece(sill["run"], xv),
                          {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
                           "TenonAlign": "Mortise member axis"})
            if braces == "None":
                continue
            # tie brace, in the cross frame, inwards
            nm = "TieBrace%s%d" % (rn, i)
            face = _sum(y, _mul(inward, "%s / 2" % p("PostSize")))
            top = (x, _sum(face, _mul(inward, p("TieBraceReach"))), head)
            foot = (x, face, _sum(head, "-" + p("TieBraceDrop")))
            ctx.member(nm, top, foot, p("BraceWidth"), p("BraceDepth"),
                       curve=dict(curve, CurveFace=frames.BOW_FACE) if curve else None,
                       role="brace")
            ctx.joint(nm + "Post", nm, post, dict(brace_kw))
            ctx.joint(nm + "Tie", nm, "Tie%d" % i, dict(brace_kw))
        if self.opt(ctx, "truss") == "Principal rafters":
            self.principals(ctx, i, x, xv, tie_z)
        ctx.publish(("posts", i), {"A": "PostA%d" % i, "B": "PostB%d" % i})
        ctx.publish(("tie", i), "Tie%d" % i)

    def principals(self, ctx, i, x, xv, tie_z):
        """Principal rafters on the tie: tenoned into its top, their backs
        on the roof plane's carrier line (so the purlins lie in their
        trenches as on the frame's other carriers), halved past each other
        at the apex like a crossed cruck apex, the ridge seated in the
        crossing."""
        need = self.LABEL + " with principal rafters"
        R = ctx.datum("roof", need=need)
        rg = ctx.datum("ridge", need=need)
        if rg.get("seat") != "crossed":
            raise ValueError("%s are built for a crossed apex (the ridge seated in their "
                             "crossing); this frame's ridge sits on a %s"
                             % (need, rg.get("seat")))
        hd = "(%s / 2)" % p("PrincipalDepth")
        s, c = R["s"], R["c"]

        def axis_y(z):        # the principal's axis y at height z (side A)
            return _sum(R["back_y"](z), "%s / %s" % (hd, s))

        def axis_z(y):
            return _sum(R["back_z"](y), "-%s / %s" % (hd, c))
        z_tt = _sum(tie_z, "%s / 2" % p("TieHeight"))
        y_back_end = _sum(rg["y"], "%s / 2" % rg["w"], p("ApexReach"))
        y_end = _sum(y_back_end, "%s * %s" % (hd, s))
        tie, pr = "Tie%d" % i, {}
        for sn, my in (("A", lambda y: y), ("B", R["my"])):
            pr[sn] = nm = "Principal%d%s" % (i, sn)
            ctx.member(nm, (x, my(axis_y(z_tt)), z_tt), (x, my(y_end), axis_z(y_end)),
                       p("PrincipalWidth"), p("PrincipalDepth"), role="principal")
            ctx.joint(nm + "Foot", nm, tie, dict(PEGGED))
        ctx.joint("Apex%d" % i, pr["A"], pr["B"], dict(LAP))
        for sn in "AB":
            ctx.joint("RidgeSeat%d%s" % (i, sn), pr[sn], ctx.run_piece(rg["run"], xv),
                      dict(SEAT))
            pu = ctx.datum("purlin", sn)
            if pu:
                ctx.joint("Trench%d%s" % (i, sn), pr[sn], ctx.run_piece(pu["run"], xv),
                          {"JointType": "Trench"})
        ctx.publish(("carrier", i), {"A": pr["A"], "B": pr["B"],
                                     "width": p("PrincipalWidth")})


@block
class BoxWallBraces(Block):
    """Wall braces in opposing pairs (TRADA p39) from each post of a box
    bent towards each neighbouring bay, brace tenons into post and plate."""
    NAME = "BoxWallBraces"
    LABEL = "Wall braces"
    FAMILY = "box"
    NEEDS = ("plate",)

    def emit(self, ctx, line=None):
        braces = braces_of(ctx)
        if braces == "None":
            return
        curve = None
        if braces == "Curved":
            curve = {"Curve": core.ARCHED_AXIS, "Rise": p("BraceRise"),
                     "StraightEnds": p("BraceStraightEnds")}
        brace_kw = {"JointType": "BraceTenon", "Pegs": 2,
                    "TenonDepth": p("BraceTenonDepth")}
        bays = ctx.bays
        for rn, _inward, _roll in ROWS:
            pl = ctx.datum("plate", rn, need=self.LABEL)
            y, top_z = pl["y"], _sum(pl["z"], "-%s / 2" % pl["h"])   # plate underside
            for i in range(bays + 1):
                posts = ctx.slot(("posts", i))
                if not posts:
                    continue
                post = posts[rn]
                x, xv = ctx.grid_x(i), ctx.grid_xv(i)
                for d, ok in ((+1.0, i < bays), (-1.0, i > 0)):
                    if not ok:
                        continue
                    nm = "WallBrace%s%d%s" % (rn, i, "R" if d > 0 else "L")
                    face = _sum(x, _mul(d, "%s / 2" % p("PostSize")))
                    top = (_sum(face, _mul(d, p("WallBraceReach"))), y, top_z)
                    foot = (face, y, _sum(top_z, "-" + p("WallBraceDrop")))
                    ctx.member(nm, top, foot, p("BraceWidth"), p("BraceDepth"),
                               curve=dict(curve, CurveFace=frames.BOW_FACE)
                               if curve else None, role="brace")
                    ctx.joint(nm + "Post", nm, post, dict(brace_kw))
                    hx = xv + d * (ctx.vals["PostSize"] / 2 + ctx.vals["WallBraceReach"])
                    ctx.joint(nm + "Plate", nm, ctx.run_piece(pl["run"], hx),
                              dict(brace_kw))


@block
class BoxCoupledRoof(Block):
    """Common rafter pairs on the wall plates with collars
    (``frames._coupled_roof``)."""
    NAME = "BoxCoupledRoof"
    LABEL = "Coupled rafters"
    FAMILY = "box"
    KIND = "roof"

    def emit(self, ctx, line=None):
        frames._coupled_roof(ctx.bays, ctx.vals, ctx.members, ctx.joints, ctx.run_piece)


@block
class BoxTrussRoof(Block):
    """Principal, king post or queen post trusses on the tie beams with
    trenched purlins, a ridge, common rafters and wind braces
    (``frames._principal_roof``)."""
    NAME = "BoxTrussRoof"
    LABEL = "Trusses, purlins and common rafters"
    FAMILY = "box"
    KIND = "roof"
    OPTIONS = {"truss": ("collar", "king", "queen")}

    def emit(self, ctx, line=None):
        frames._principal_roof(
            ctx.bays, ctx.vals, ctx.members, ctx.joints, ctx.run_piece,
            lambda base, y, z, w, h, role, roll=0.0: split(ctx, base, y, z, w, h, role,
                                                           roll),
            braces_of(ctx), self.opt(ctx, "truss"), bool(ctx.options.get("stub")))
