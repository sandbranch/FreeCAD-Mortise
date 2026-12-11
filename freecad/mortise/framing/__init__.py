"""The frame system (pure Python, no FreeCAD import): a frame is a grid
with building blocks on it, not a fixed building.

- **Grid**: the bent lines across the building (line 0 to ``bays``), the
  two sides (A and B, mirrored about the centre plane), the length.
- **Blocks**, each one kind of part a framer thinks in:
  - *bent* (``Block.PER_LINE``): what stands on one grid line, e.g. a box
    frame bent (jowl posts, tie beam), a cruck truss, a Dutch barn H-bent.
    Each line names its own bent, with its own options, so the trusses of
    one frame may differ (closed trusses at the ends, an open arch-braced
    one in the hall);
  - *run*: what runs along the building over the lines (sills, plates,
    purlins, the ridge), split into pieces with scarfs where the stock is
    too short;
  - *bay infill*: what lies between two lines (wall braces, studs, wind
    braces);
  - *roof*: rafters, trusses over the ties, purlins.
- **Slots**: blocks meet only through what they publish on the context
  (``Ctx.publish`` / ``Ctx.slot``) and through the runs' pieces
  (``Ctx.run_piece``). A bent makes the joints where its own members take
  a run (it knows its members; the run does not).
- **Family**: the proportions and derived geometry a group of blocks is
  written against (the parameter table, how values are prepared, the
  checks, shared datums such as a cruck's head-leg line). A recipe has one
  primary family; blocks of another family bring their parameters along
  (the table is the union).
- **Recipe**: plain data (JSON) naming the grid, the frame-wide options,
  the bent on each line and the other blocks. ``build(recipe, values)``
  returns members, joints and tying joints as expressions in the sheet's
  parameters (``frames.MemberDef`` etc.), exactly what the old one-building
  generators returned: ``frames.box_frame``, ``crucks.cruck_frame`` and
  ``dutch_barn.dutch_barn`` are now recipes (``presets``).

Building is two passes over the blocks in recipe order: ``emit`` (members,
and the joints that need only what exists by then) and ``emit_joints``
(joints that read the evaluated frames of every member). Each block stamps
its family's tradition on the joints it made (``Family.TRADITION``; None
leaves the document default, as the box frame always did).
"""

import copy
import json

from .. import core
from ..frames import JointDef, MemberDef, TyingDef, _sum, p  # noqa: F401

FAMILIES = {}
BLOCKS = {}

# The datums: what blocks of any family build against, published by the
# runs that make them and by the frame's primary family. A block written
# against datums works in any frame that gives them (a box frame bent
# closing a cruck hall); a side is "A" (y = 0 side) or "B".
DATUMS = {
    "ground": "where feet stand: z",
    "plate": "a wall plate (per side): run, y, z (centre), w, h",
    "sill": "a sill (per side): run, y, z (centre), w, h",
    "purlin": "a purlin (per side): run, y, z (centre), w, h, roll",
    "ridge": "the ridge: run, y, z (centre), w, h, seat (how it sits on what carries it)",
    "roof": "the roof plane of what carries the purlins: pitch, s, c, tn (expressions), "
            "back_y(z) and back_z(y) of the carriers' backs on side A, along(f) on their "
            "axis, my(y) to mirror a y to side B",
}


def family(cls):
    FAMILIES[cls.NAME] = cls
    return cls


def block(cls):
    BLOCKS[cls.NAME] = cls
    return cls


class Recipe:
    """A frame as data. ``lines``: one dict per grid line, ``{"bent": name,
    **options}`` (None for an empty line); ``blocks``: the other blocks,
    ``{"block": name, **options}``, built in this order after the runs
    they name; ``options``: frame-wide choices every block may read."""

    def __init__(self, family, bays, lines, blocks, options=None, label=""):
        self.family = family
        self.bays = int(bays)
        self.lines = [dict(x) if x else None for x in lines]
        self.blocks = [dict(b) for b in blocks]
        self.options = dict(options or {})
        self.label = label

    def to_json(self):
        return json.dumps({"family": self.family, "bays": self.bays, "lines": self.lines,
                           "blocks": self.blocks, "options": self.options,
                           "label": self.label}, sort_keys=True)

    @classmethod
    def from_json(cls, text):
        d = json.loads(text)
        return cls(d["family"], d["bays"], d["lines"], d["blocks"], d.get("options"),
                   d.get("label", ""))

    def copy(self):
        return copy.deepcopy(self)

    def __eq__(self, other):
        return isinstance(other, Recipe) and self.to_json() == other.to_json()

    def families(self):
        """Every family the recipe's blocks belong to, the primary first."""
        _load()
        out = [self.family]
        for spec in [x for x in self.lines if x] + self.blocks:
            name = spec.get("bent") or spec.get("block")
            fam = BLOCKS[name].FAMILY
            if fam not in out:
                out.append(fam)
        return out


class Ctx:
    """What the blocks of one build share."""

    def __init__(self, recipe, vals):
        self.recipe = recipe
        self.vals = vals
        self.bays = recipe.bays
        self.options = recipe.options
        self.members, self.joints, self.tyings = [], [], []
        self.slots = {}
        self.runs = {}            # base name -> (piece names, x values of their ends)
        self.geo = {}             # family name -> its derived geometry
        self._frames = None

    # ------------------------------------------------------------ output
    def member(self, *args, **kw):
        m = MemberDef(*args, **kw)
        self.members.append(m)
        self._frames = None
        return m

    def joint(self, name, a, b, params):
        j = JointDef(name, a, b, params)
        self.joints.append(j)
        return j

    def tying(self, name, post, plate, tie):
        self.tyings.append(TyingDef(name, post, plate, tie))

    # ------------------------------------------------------------ slots
    def publish(self, key, value):
        self.slots[key] = value

    def slot(self, key, default=None):
        return self.slots.get(key, default)

    def line_spec(self, i):
        return self.recipe.lines[i] or {}

    # ------------------------------------------------------------ datums
    def give(self, name, side=None, **d):
        """Publish a datum (see DATUMS): what other blocks may build
        against, whichever family made it."""
        self.slots[("datum", name, side)] = d

    def datum(self, name, side=None, need=None):
        """A datum, or None. With ``need`` (the asking block's label) a
        missing datum is an error saying what is missing."""
        d = self.slots.get(("datum", name, side))
        if d is None and need:
            raise ValueError("%s needs the frame's %s%s (%s), which this frame does not "
                             "have" % (need, name, " on side %s" % side if side else "",
                                       DATUMS.get(name, "")))
        return d

    # ------------------------------------------------------------ runs
    def split_run(self, base, y, z, w, h, role, roll, off_v, off_e, lo, hi, posts,
                  scarf_kw):
        """One member per piece of a run, split just past a line so no piece
        is longer than MaxPieceLength (``frames._pieces``), scarfed together.
        ``lo``, ``hi``: (expression, value) of the run's ends; ``posts``:
        [(line, x value)]; ``off_v``, ``off_e``: the split's distance past
        the line."""
        from .. import frames
        splits = frames._pieces(lo[1], hi[1], posts, self.vals, off_v)
        xs = [lo[0]] + [_sum(self.grid_x(i), off_e) for i, _x in splits] + [hi[0]]
        xv = [lo[1]] + [x for _i, x in splits] + [hi[1]]
        names = [base] if len(xs) == 2 else ["%s%d" % (base, k + 1)
                                             for k in range(len(xs) - 1)]
        for k, nm in enumerate(names):
            self.member(nm, (xs[k], y, z), (xs[k + 1], y, z), w, h, roll, role=role)
        for k in range(len(names) - 1):
            self.joint("Scarf%s%d" % (base, k + 1), names[k], names[k + 1], dict(scarf_kw))
        self.runs[base] = (names, xv)

    def whole_run(self, base, start, end, w, h, role, roll=0.0):
        """A run of one piece."""
        self.member(base, start, end, w, h, roll, role=role)
        self.runs[base] = ([base], [None, None])

    def run_piece(self, base, xval):
        """The piece of a run at x value ``xval``."""
        names, xv = self.runs[base]
        if len(names) == 1:
            return names[0]
        for k, nm in enumerate(names):
            if xv[k] - 1e-9 <= xval <= xv[k + 1] + 1e-9:
                return nm
        return names[-1]

    def has_run(self, base):
        return base in self.runs

    # ------------------------------------------------------------ grid
    def grid_x(self, i):
        """x of line i's centre plane (expression), evenly spaced bays."""
        from ..frames import _mul
        return _mul(i, p("BayLength"))

    def grid_xv(self, i):
        return i * self.vals["BayLength"]

    # ------------------------------------------------------------ evaluation
    def ev(self, expr):
        from .. import frames
        return frames.evaluate(expr, self.vals)

    def frames(self):
        """{name: core.MemberFrame} of every member made so far."""
        if self._frames is None:
            self._frames = member_frames(self.members, self.vals)
        return self._frames


def member_frames(members, vals):
    """{name: core.MemberFrame} at the values (jowls, arched and cruck
    members included)."""
    from .. import frames
    out = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        start = tuple(ev(c) for c in m.start)
        end = tuple(ev(c) for c in m.end)
        w, h, roll = ev(m.width), ev(m.height), ev(m.roll)
        jowl = curve = None
        if m.jowl:
            jowl = core.Jowl(m.jowl["End"] == "End", m.jowl["Face"], ev(m.jowl["Size"]),
                             ev(m.jowl["Length"]), ev(m.jowl["Taper"]))
        if m.curve and m.curve["Curve"] == core.CRUCK:
            straight = core.member_frame(start, end, w, h, roll)
            curve = core.cruck_curve(straight, tuple(ev(c) for c in m.curve["Elbow"]),
                                     ev(m.curve["BendRadius"]), m.name,
                                     ev(m.curve.get("HeadDepth", 0.0)))
        elif m.curve:
            curve = core.Curve(m.curve["Curve"], m.curve["CurveFace"], ev(m.curve["Rise"]),
                               ev(m.curve.get("StraightEnds", 0.0)))
        out[m.name] = core.member_frame(start, end, w, h, roll, jowl, curve)
    return out


class Family:
    """Parameters, value preparation, checks and shared geometry of a
    group of blocks."""
    NAME = ""
    LABEL = ""
    TRADITION = None          # stamped on every joint its blocks make
    PARAMS = ()
    OPTIONS = {}              # frame-wide option -> allowed values (first = default)
    GIVES = ()                # datums it gives as a frame's primary family

    @classmethod
    def datums(cls, ctx):
        """Publish the frame-wide datums (only for the primary family)."""

    @classmethod
    def defaults(cls):
        return {k: v for k, v, _ in cls.PARAMS}

    @classmethod
    def prepare(cls, recipe, values):
        vals = cls.defaults()
        vals.update(values or {})
        return vals

    @classmethod
    def check(cls, recipe, vals):
        """Raise ValueError for a recipe that cannot be built."""

    @classmethod
    def setup(cls, ctx):
        """Derived geometry shared by the family's blocks (``ctx.geo``)."""

    @classmethod
    def normalise(cls, recipe):
        """Options that follow from the blocks (e.g. which roof), set after
        the blocks were changed by hand."""


def gives(recipe):
    """The datums a recipe's frame gives (its family and its blocks)."""
    _load()
    out = set(FAMILIES[recipe.family].GIVES)
    for spec in [x for x in recipe.lines if x] + recipe.blocks:
        out.update(BLOCKS[spec.get("bent") or spec.get("block")].GIVES)
    return out


def usable(cls, recipe, spec=None):
    """Whether a block can go into this recipe's frame: one of its own
    family's, or one built against datums the frame gives."""
    if cls.FAMILY == recipe.family:
        return True
    need = cls.needs(spec or {})
    return need is not None and set(need) <= gives(recipe)


def parts(recipe, kind=None):
    """Every registered block (of a kind) usable in this frame: the parts
    library offered by the Edit frame panel."""
    _load()
    return [b for b in BLOCKS.values() if (kind is None or b.KIND == kind)
            and usable(b, recipe)]


def blocks_of(family_name, kind=None):
    """The registered blocks of a family (optionally of one kind), in
    registration order."""
    _load()
    return [b for b in BLOCKS.values() if b.FAMILY == family_name
            and (kind is None or b.KIND == kind)]


class Block:
    """One building block. PER_LINE blocks (bents) are made once per grid
    line that names them; the others once per frame."""
    NAME = ""
    LABEL = ""
    FAMILY = ""
    KIND = "bay"              # "bent", "run", "bay" or "roof"
    PER_LINE = False
    OPTIONS = {}              # option name -> allowed values (first = default)
    NEEDS = None              # datums it is built against; None = only its own family
    GIVES = ()                # datums it publishes

    @classmethod
    def needs(cls, spec):
        """The datums this block needs with these options (None: it is
        written against its own family and works only in such a frame)."""
        return cls.NEEDS

    def __init__(self, spec):
        self.spec = dict(spec)

    def opt(self, ctx, name):
        """An option: the block's own (a line's, for a bent), else the
        frame's."""
        if name in self.spec:
            return self.spec[name]
        if name in ctx.options:
            return ctx.options[name]
        allowed = self.OPTIONS.get(name)
        return allowed[0] if allowed else None

    def emit(self, ctx, line=None):
        """Members, and joints needing only what exists."""

    def emit_joints(self, ctx, line=None):
        """Joints needing every member (evaluated frames)."""


def table(recipe):
    """The parameter table of a recipe: its primary family's, then any
    parameter another family's blocks bring that it lacks."""
    out, seen = [], set()
    for fam in recipe.families():
        for row in FAMILIES[fam].PARAMS:
            if row[0] not in seen:
                seen.add(row[0])
                out.append(row)
    return tuple(out)


def defaults(recipe):
    return {k: v for k, v, _ in table(recipe)}


def build(recipe, values=None):
    """Members, joints and tying joints of a recipe at the given parameter
    values (expressions bound to the sheet; the values decide the topology:
    where runs are split, how many rafters a bay takes)."""
    _load()
    fam = FAMILIES[recipe.family]
    vals = defaults(recipe)
    vals.update(fam.prepare(recipe, values))
    fam.check(recipe, vals)
    ctx = Ctx(recipe, vals)
    for name in recipe.families():
        FAMILIES[name].setup(ctx)
    fam.datums(ctx)
    for spec in [x for x in recipe.lines if x] + recipe.blocks:
        cls = BLOCKS[spec.get("bent") or spec.get("block")]
        if not usable(cls, recipe, spec):
            raise ValueError("%s (%s) cannot go into a %s: it is written against its own "
                             "family's geometry" % (cls.LABEL, cls.FAMILY,
                                                    FAMILIES[recipe.family].LABEL))
    made = []
    for spec in recipe.blocks:
        if BLOCKS[spec["block"]].KIND == "run":
            made.append((BLOCKS[spec["block"]](spec), None))
    for i, spec in enumerate(recipe.lines):
        if spec:
            made.append((BLOCKS[spec["bent"]](spec), i))
    for spec in recipe.blocks:
        if BLOCKS[spec["block"]].KIND != "run":
            made.append((BLOCKS[spec["block"]](spec), None))
    for b, i in made:
        n0, t0 = len(ctx.joints), len(ctx.tyings)
        b.emit(ctx, i)
        _stamp(ctx, b, n0, t0)
    for b, i in made:
        n0, t0 = len(ctx.joints), len(ctx.tyings)
        b.emit_joints(ctx, i)
        _stamp(ctx, b, n0, t0)
    return ctx.members, ctx.joints, ctx.tyings


def _stamp(ctx, b, n0, t0=0):
    """The frame's tradition if one is set, else the block's family's,
    else the frame's family's (a box frame bent in a cruck frame follows
    the cruck frame's), else the document default."""
    trad = (ctx.options.get("tradition") or FAMILIES[b.FAMILY].TRADITION
            or FAMILIES[ctx.recipe.family].TRADITION)
    if trad:
        for j in ctx.joints[n0:]:
            j.params.setdefault("Tradition", trad)
        for t in ctx.tyings[t0:]:
            if t.tradition is None:
                t.tradition = trad


def _load():
    from . import aframe, box, cruck, dutch  # noqa: F401  (register the blocks)


# ------------------------------------------------------------ placement
# Every frame made as a Frame object stands where these four cells put it:
# the layout is drawn about the origin and turned about the vertical by
# FrameAngle, then moved by FrameX, FrameY, FrameZ. In the sheet, so a frame
# moves like any other parameter edit and several frames share a document.
PLACEMENT = (
    ("FrameX", 0.0, "Placement: x of the frame's origin (mm)"),
    ("FrameY", 0.0, "Placement: y of the frame's origin (mm)"),
    ("FrameZ", 0.0, "Placement: z of the frame's origin (mm)"),
    ("FrameAngle", 0.0, "Placement: turn about the vertical (deg)"),
)


def sheet_table(recipe):
    """The parameter table of a Frame object's sheet: the recipe's, then
    the placement."""
    return table(recipe) + PLACEMENT


def place(members, vals):
    """The members moved and turned by the PLACEMENT cells: new MemberDefs
    whose points are wrapped in the placement (identical values at the
    defaults). A member's roll keeps its meaning for members off the
    vertical (their reference is global Z); a vertical member's reference
    is global X, which turns with the frame, so its roll gains the angle
    (with the sign of its direction, as evaluated now)."""
    c, s = "cos(%s)" % p("FrameAngle"), "sin(%s)" % p("FrameAngle")

    def pt(q):
        x, y, z = ("(%s)" % e if isinstance(e, str) else repr(float(e)) for e in q)
        return (_sum(p("FrameX"), "%s * %s" % (x, c), "-%s * %s" % (y, s)),
                _sum(p("FrameY"), "%s * %s" % (x, s), "%s * %s" % (y, c)),
                _sum(p("FrameZ"), z))

    fr = member_frames(members, vals)
    out = []
    for m in members:
        n = copy.copy(m)
        n.start, n.end = pt(m.start), pt(m.end)
        f = fr[m.name]
        if abs(f.x.z) >= 0.999:
            sign = "+" if f.x.z > 0 else "-"
            unit = " * 1 deg" if isinstance(m.roll, str) and "deg" in m.roll else ""
            n.roll = "(%s) %s %s%s" % (m.roll, sign, p("FrameAngle"), unit)
        if m.curve and "Elbow" in m.curve:
            n.curve = dict(m.curve, Elbow=pt(m.curve["Elbow"]))
        out.append(n)
    return out
