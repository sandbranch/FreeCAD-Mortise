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

    def emit(self, ctx, line=None):
        g = ctx.geo["box"]
        for rn, y, _inward, _roll in g["rows"]:
            split(ctx, "Plate" + rn, y, g["plate_z"], p("PlateWidth"), p("PlateHeight"),
                  "plate")
            if self.opt(ctx, "sills"):
                split(ctx, "Sill" + rn, y, "-%s / 2" % p("SillHeight"), p("SillWidth"),
                      p("SillHeight"), "sill")


@block
class BoxBent(Block):
    """Jowl posts (the jowl facing in, TRADA pp57-58, p116) and a tie beam,
    the English tying joint at each post head (post into the plate, tie
    cogged over the plate, jowl into the tie), the feet tenoned into the
    sills, a tie brace from each post (frames module doc)."""
    NAME = "BoxBent"
    LABEL = "Box frame bent (jowl posts, tie beam)"
    FAMILY = "box"
    KIND = "bent"
    PER_LINE = True

    def emit(self, ctx, i):
        g = ctx.geo["box"]
        x, xv = ctx.grid_x(i), ctx.grid_xv(i)
        jowl = {"Size": p("JowlSize"), "Length": p("JowlLength"), "Taper": p("JowlTaper"),
                "Face": "+z", "End": "End"}
        for rn, y, _inward, roll in g["rows"]:
            # Roll turns the post so its +z (the jowl face) points into the
            # building: a vertical member's z is global X before Roll
            ctx.member("Post%s%d" % (rn, i), (x, y, "0"), (x, y, g["head"]),
                       p("PostSize"), p("PostSize"), roll, jowl=dict(jowl), role="post")
        ctx.member("Tie%d" % i, (x, "-" + p("TieOverhang"), g["tie_z"]),
                   (x, _sum(p("Span"), p("TieOverhang")), g["tie_z"]),
                   p("TieWidth"), p("TieHeight"), role="tie")
        braces = braces_of(ctx)
        curve = None
        if braces == "Curved":
            curve = {"Curve": core.ARCHED_AXIS, "Rise": p("BraceRise"),
                     "StraightEnds": p("BraceStraightEnds")}
        brace_kw = {"JointType": "BraceTenon", "Pegs": 2,
                    "TenonDepth": p("BraceTenonDepth")}
        for rn, y, inward, _roll in g["rows"]:
            post = "Post%s%d" % (rn, i)
            if ctx.has_run("Plate" + rn):
                ctx.tying("Tying%s%d" % (rn, i), post, ctx.run_piece("Plate" + rn, xv),
                          "Tie%d" % i)
            if ctx.has_run("Sill" + rn):
                ctx.joint("Foot%s%d" % (rn, i), post, ctx.run_piece("Sill" + rn, xv),
                          {"JointType": "MortiseTenon", "Through": False, "Pegs": 1,
                           "TenonAlign": "Mortise member axis"})
            if braces == "None":
                continue
            # tie brace, in the cross frame, inwards
            nm = "TieBrace%s%d" % (rn, i)
            face = _sum(y, _mul(inward, "%s / 2" % p("PostSize")))
            top = (x, _sum(face, _mul(inward, p("TieBraceReach"))), g["head"])
            foot = (x, face, _sum(g["head"], "-" + p("TieBraceDrop")))
            ctx.member(nm, top, foot, p("BraceWidth"), p("BraceDepth"),
                       curve=dict(curve, CurveFace=frames.BOW_FACE) if curve else None,
                       role="brace")
            ctx.joint(nm + "Post", nm, post, dict(brace_kw))
            ctx.joint(nm + "Tie", nm, "Tie%d" % i, dict(brace_kw))
        ctx.publish(("posts", i), {"A": "PostA%d" % i, "B": "PostB%d" % i})
        ctx.publish(("tie", i), "Tie%d" % i)


@block
class BoxWallBraces(Block):
    """Wall braces in opposing pairs (TRADA p39) from each post of a box
    bent towards each neighbouring bay, brace tenons into post and plate."""
    NAME = "BoxWallBraces"
    LABEL = "Wall braces"
    FAMILY = "box"

    def emit(self, ctx, line=None):
        braces = braces_of(ctx)
        if braces == "None":
            return
        g = ctx.geo["box"]
        curve = None
        if braces == "Curved":
            curve = {"Curve": core.ARCHED_AXIS, "Rise": p("BraceRise"),
                     "StraightEnds": p("BraceStraightEnds")}
        brace_kw = {"JointType": "BraceTenon", "Pegs": 2,
                    "TenonDepth": p("BraceTenonDepth")}
        bays = ctx.bays
        for rn, y, _inward, _roll in g["rows"]:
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
                    top = (_sum(face, _mul(d, p("WallBraceReach"))), y, g["H"])
                    foot = (face, y, _sum(g["H"], "-" + p("WallBraceDrop")))
                    ctx.member(nm, top, foot, p("BraceWidth"), p("BraceDepth"),
                               curve=dict(curve, CurveFace=frames.BOW_FACE)
                               if curve else None, role="brace")
                    ctx.joint(nm + "Post", nm, post, dict(brace_kw))
                    hx = xv + d * (ctx.vals["PostSize"] / 2 + ctx.vals["WallBraceReach"])
                    ctx.joint(nm + "Plate", nm, ctx.run_piece("Plate" + rn, hx),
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
