"""Joint type framework: pure Python, no FreeCAD import.

A joint type is a small module that knows three things and nothing about
documents or OCCT:

- its parameters (``USES``: names from the shared ``PROPS`` schema, which
  the FreeCAD layer turns into Joint properties),
- its geometry: ``layout(a, b, p, conn)`` returns a ``JointResult`` with one
  ``core.MemberCut`` per member (adds, cutting tools, exact regions, end
  trim) plus loose parts such as pegs and wedges, all described in a
  connection frame (``core.Frame``) and mapped in, the compas_wood "Tile"
  idea,
- its validity checks: ``layout`` raises ``ValueError`` with a readable
  message when the joint cannot be made, and puts softer problems in
  ``JointResult.warnings``.

Which pairs a type can join is declared by ``KINDS`` (connection kinds from
``core.connect``, with member a first). The GUI offers a type only when the
pair's kind is in ``KINDS``, or its mirror is (then the roles are swapped).
"""

from dataclasses import dataclass, field

from .. import core, traditions


@dataclass(frozen=True)
class Prop:
    """One joint parameter. kind: bool, length (>= 0), distance (signed),
    int, enum. For lengths 0 means "auto" unless the doc says otherwise."""
    name: str
    kind: str
    group: str
    doc: str
    default: object = None
    enum: tuple = ()


# The shared parameter schema. Several types may use the same property
# (the tusk tenon reuses the mortise and tenon sizes, scarf and mortise and
# tenon share the peg count and diameter). Names and groups of the step 1
# properties are unchanged so step 1 files open as they were.
PROPS = (
    Prop("Through", "bool", "Joint", "Through tenon (else blind)", True),
    Prop("Thickness", "length", "Joint",
         "Tenon thickness across the tenon member's width; 0 = auto (from the "
         "tradition)"),
    Prop("TenonWidth", "length", "Joint",
         "Tenon width across the tenon member's height; 0 = auto (from the "
         "tradition)"),
    Prop("TenonLength", "length", "Joint",
         "Blind tenon length along the tenon axis; 0 = auto (from the "
         "tradition). Ignored for a through tenon"),
    Prop("ThicknessOffset", "distance", "Joint",
         "Shift of the tenon centre along the tenon member's width"),
    Prop("WidthOffset", "distance", "Joint",
         "Shift of the tenon centre along the tenon member's height"),
    Prop("ShoulderDepth", "length", "Joint",
         "Housing: the whole tenon member section is let into the mortise "
         "member this deep (normal to its face); 0 = plain shoulder"),
    Prop("MortiseClearance", "length", "Joint",
         "Blind mortise cut this much deeper than the tenon; 0 = auto (from the "
         "tradition: none for the step 2 placeholder)"),
    # step 3: the tradition supplying every auto value and convention
    Prop("Tradition", "enum", "Joint",
         "Joint layout tradition that supplies the auto proportions and detail "
         "conventions; explicit parameters still win",
         traditions.DEFAULT, traditions.NAMES),
    Prop("TenonFace", "enum", "Joint",
         "Centre the tenon, or set it the tradition's face distance from the "
         "tenon member's +y or -y face (ignored when ThicknessOffset is set), or "
         "centre it in the tenon member's jowl (a jowl post's tenon into the tie "
         "beam)",
         "Centred", ("Centred", "+y face", "-y face", "Jowl")),
    Prop("TenonAlign", "enum", "Joint",
         "Member: tenon thickness along the tenon member's y (step 1). Mortise "
         "member axis: the tenon is turned so its long side runs along the "
         "mortise member (a post tenoned up into a plate or a tie beam)",
         "Member", ("Member", "Mortise member axis")),
    Prop("NotchAround", "bool", "Joint",
         "The tenon member keeps its own end instead of stopping at the "
         "shoulder and is notched around the mortise member (the jowl post "
         "head of an English tying joint, standing beside the plate)", False),
    # pegs (mortise and tenon: drawbored across the cheeks; scarf: through
    # the splay)
    Prop("Pegs", "int", "Pegs", "Number of pegs; 0 = none", 0),
    Prop("PegDiameter", "length", "Pegs",
         "Peg diameter; 0 = auto (from the tradition)"),
    Prop("PegDistance", "length", "Pegs",
         "Mortise and tenon: peg centre distance from the mortise member's face, "
         "along the tenon (brace: normal to the face); 0 = auto (from the "
         "tradition)"),
    Prop("DrawboreOffset", "length", "Pegs",
         "Mortise and tenon: the hole in the tenon is bored this much closer to "
         "the shoulder than the holes in the mortise member, so the peg draws "
         "the shoulder tight; 0 = auto (from the tradition)"),
    Prop("PlainPinned", "bool", "Pegs",
         "No drawbore: the holes line up (a plain pinned joint)", False),
    # tusk tenon
    Prop("TuskProjection", "length", "Tusk tenon",
         "How far the tenon stands out past the far face, along the tenon; "
         "0 = auto (from the tradition)"),
    Prop("WedgeThrough", "enum", "Tusk tenon",
         "The wedge passes through the tenon's thickness or its width",
         "Thickness", ("Thickness", "Width")),
    Prop("WedgeHoleWidth", "length", "Tusk tenon",
         "Wedge hole size across the tenon; 0 = auto (from the tradition)"),
    Prop("WedgeHoleLength", "length", "Tusk tenon",
         "Wedge hole length along the tenon at its narrow (exit) end; 0 = auto "
         "(from the tradition)"),
    Prop("WedgeSlope", "length", "Tusk tenon",
         "Wedge taper as 1 in n (n given here, unitless); 0 = auto (from the tradition)"),
    Prop("WedgeDraw", "length", "Tusk tenon",
         "The wedge hole's inner side sits this far inside the far face, so "
         "the wedge bears on the face and draws the joint; 0 = auto (from the tradition)"),
    # half lap
    Prop("LapDepth", "length", "Half lap",
         "Half lap: depth cut from the first member; 0 = auto (half the depth the "
         "two members share). Cog and lapped dovetail: depth the plate is housed "
         "from its top; 0 = auto (all of the depth the tie sits down over the "
         "plate; anything less leaves a seat cut across the tie's underside)"),
    Prop("LapFlip", "bool", "Half lap",
         "Cut the first member from its top (+ side) instead of its bottom", False),
    Prop("LapDovetail", "distance", "Half lap",
         "Tee lap only: shape the first member's end as a half dovetail, its "
         "edge on the second member's End side (negative: the Start side) "
         "narrowed this much at the shoulder and running out to full width at "
         "the end, so the end cannot be drawn out along its axis; 0 = a plain "
         "lap"),
    # scarf
    Prop("ScarfLength", "length", "Scarf",
         "Length of the splice along the axis; 0 = auto (from the tradition)"),
    Prop("ButtDepth", "length", "Scarf",
         "Depth of the square butt at each end of the splay; 0 = auto (from the tradition)"),
    Prop("ScarfOffset", "distance", "Scarf",
         "Shift of the splice centre along the axis, from midway between the "
         "two member ends"),
    Prop("ScarfPlane", "enum", "Scarf",
         "The splay is seen on the member's side (Height) or its top (Width)",
         "Height", ("Height", "Width")),
    Prop("ScarfFlip", "bool", "Scarf",
         "Give the first member the upper (+ side) half of the splay", False),
    # halved scarf (step 3)
    Prop("ScarfEnds", "enum", "Scarf",
         "Halved scarf ends: Bladed (a thin blade on each tip is housed in a "
         "slot in the other member's abutment), Bridled (each tip is slotted "
         "over a tongue on the abutment), Plain, or Auto (the tradition's "
         "pairing: face-halved and bladed, edge-halved and bridled)",
         "Auto", ("Auto", "Bladed", "Bridled", "Plain")),
    Prop("BladeLength", "length", "Scarf",
         "Halved scarf: length of each blade or tongue along the axis; 0 = auto "
         "(from the tradition)"),
    Prop("BladeThickness", "length", "Scarf",
         "Halved scarf: thickness of each blade or tongue. Bridle scarf: "
         "thickness of the tongue. 0 = auto (from the tradition)"),
    # bridle scarf (step 3, TRADA Fig 5.29a)
    Prop("AbutmentSlope", "length", "Scarf",
         "Bridle scarf: the abutments lean 1 in n off square (n given here, "
         "unitless); 0 = auto (from the tradition)"),
    Prop("SquareAbutments", "bool", "Scarf",
         "Bridle scarf: square abutments instead of splayed ones", False),
    # notched lap (step 3, TRADA Fig 5.24)
    Prop("NotchReach", "length", "Notched lap",
         "How far the lap reaches across the post from the edge the brace "
         "comes in over; 0 = auto (from the tradition)"),
    Prop("NotchDepth", "length", "Notched lap",
         "How far the shoulder sits below the brace's upper edge, along the "
         "post edge; 0 = auto (from the tradition)"),
    # tie beam to wall plate (step 3, TRADA Fig 5.27)
    Prop("CogWidth", "length", "Tie lap",
         "Cog: width of the cog left standing in the plate, square to the plate "
         "axis; 0 = auto (from the tradition)"),
    Prop("CogOffset", "distance", "Tie lap",
         "Cog: shift of the cog across the plate from the plate's centre line, "
         "towards the tie's +axis side"),
    Prop("DovetailWidth", "length", "Tie lap",
         "Lapped dovetail: width at its wide end (towards the tie's end); 0 = auto "
         "(from the tradition)"),
    Prop("DovetailSlope", "length", "Tie lap",
         "Lapped dovetail: splay of each side as 1 in n (n given here, unitless); "
         "0 = auto (from the tradition)"),
    Prop("DovetailSides", "enum", "Tie lap",
         "Lapped dovetail: Both sides splayed, or One (half dovetail, TRADA p116, "
         "the English tying joint)", "Both", ("Both", "One")),
    # brace (step 3)
    Prop("TenonDepth", "length", "Brace",
         "Brace tenon depth into the mortise member, normal to its face; 0 = auto "
         "(from the tradition)"),
    # Japanese splices (Nakahara, The Complete Japanese Joinery pp176-178)
    Prop("NeckWidth", "length", "Japanese splice",
         "Kama tsugi: width of the gooseneck's neck and of the head's tip; 0 = auto "
         "(from the tradition)"),
    Prop("HeadFlare", "length", "Japanese splice",
         "Kama tsugi: how far the head stands out past the neck on each side at "
         "its widest (where it meets the neck); 0 = auto (from the tradition)"),
    Prop("SeatLength", "length", "Japanese splice",
         "Kama tsugi: length of the seat (koshikake), the lower half of the female "
         "piece running under the male's shoulder; 0 = auto (from the tradition)"),
    Prop("HeadTaper", "length", "Japanese splice",
         "Kama tsugi: the head's back face leans this much over the half depth, so "
         "the joint draws tight as the male is dropped in; okkake daisen tsugi: "
         "the same lean of the step in the middle over the whole depth; 0 = auto "
         "(from the tradition)"),
    Prop("SpliceStep", "length", "Japanese splice",
         "Okkake daisen tsugi: the step in the middle between the two sloping "
         "faces, across the width; 0 = auto (from the tradition)"),
    Prop("TipTongue", "length", "Japanese splice",
         "Okkake daisen tsugi: each tip ends in a small square tongue this long "
         "and this wide, housed in the other piece past its shoulder; 0 = auto "
         "(from the tradition)"),
    Prop("Pins", "enum", "Japanese splice",
         "Okkake daisen tsugi: two square pins (sen) through the width at a "
         "quarter of the length from each end, or none",
         "Two", ("Two", "None")),
    Prop("PinSize", "length", "Japanese splice",
         "Side of the square pins; 0 = auto (from the tradition)"),
    # American square rule (Beemer, Learn to Timber Frame, ch. 6)
    Prop("DiminishDepth", "length", "Square rule",
         "Wedged half dovetail: the diminished housing, nothing at the tie's top and "
         "this deep at its bottom (the tie's seat); 0 = auto (from the tradition)"),
    Prop("DovetailFlare", "length", "Square rule",
         "Wedged half dovetail: how much deeper the tenon is at the post's far face "
         "than where it leaves the housing; 0 = auto (from the tradition)"),
    Prop("WedgeRoom", "length", "Square rule",
         "Wedged half dovetail: the mortise runs this far above the tie's top at the "
         "far face, falling 1 in WedgeSlope towards the inside; 0 = auto (from the "
         "tradition)"),
    Prop("TenonSetBack", "length", "Square rule",
         "Wedged half dovetail: the tenon stops this short of the post's far face; "
         "0 = auto (from the tradition)"),
    Prop("SeatLap", "length", "Square rule",
         "Step lap seat: the rafter keeps this much of its depth over the plate's "
         "outer edge (square to the roof); 0 = auto (from the tradition)"),
    Prop("SeatStep", "length", "Square rule",
         "Step lap seat: depth of the step behind the lap, square to the roof; 0 = "
         "auto (from the tradition)"),
    Prop("SeatRelief", "length", "Square rule",
         "Step lap seat and joist pocket: the reduced underside runs on this far past "
         "the timber it sits on; 0 = auto (from the tradition)"),
    Prop("SeatReturn", "length", "Square rule",
         "Step lap seat and joist pocket: length of the slope back to full depth; "
         "0 = auto (from the tradition)"),
    Prop("PocketDepth", "length", "Square rule",
         "Joist pocket: the joist keeps this much of its depth from the top at its "
         "end, and the pocket is that deep; 0 = auto (from the tradition)"),
    Prop("PocketReach", "length", "Square rule",
         "Joist pocket: how far the pocket runs into the sill from its face; 0 = auto "
         "(from the tradition)"),
    Prop("PocketGap", "length", "Square rule",
         "Joist pocket: the joist stops this short of the pocket's back; 0 = auto "
         "(from the tradition)"),
    # modular post and beam (Mitchell, The Craft of Modular Post & Beam)
    Prop("HousingLength", "length", "Modular",
         "Housed dovetail: how far the housing runs into the receiving timber "
         "before the dovetail starts; 0 = auto (from the tradition)"),
    Prop("HousingShoulder", "length", "Modular",
         "Housed dovetail: the housing is this much narrower than the beam on each "
         "side; 0 = auto (from the tradition)"),
    Prop("HousingHeight", "length", "Modular",
         "Housed dovetail: depth of the housed part, measured down from the beam's "
         "top; 0 = auto (from the tradition)"),
    Prop("DovetailLength", "length", "Modular",
         "Housed dovetail and dovetail half lap: length of the dovetail; 0 = auto "
         "(from the tradition)"),
    Prop("DovetailNeck", "length", "Modular",
         "Dovetail joints: how much narrower the neck is on each side than the next "
         "wider part (the housing, or the beam or brace itself); 0 = auto (from "
         "the tradition)"),
    Prop("DovetailHeight", "length", "Modular",
         "Housed dovetail and dovetail half lap: depth of the dovetail, measured "
         "down from the beam's top; 0 = auto (from the tradition)"),
    Prop("Splines", "int", "Modular",
         "Bladed splined scarf: number of hardwood shear splines across the lap", 2),
    Prop("SplineSize", "length", "Modular",
         "Side of the square splines; 0 = auto (from the tradition)"),
    Prop("SeatInLap", "bool", "Housing",
         "Trenched housing: the housed member is halved over another one here "
         "(a ridge seated in the apex of halved principal rafters), so the "
         "housing may overlap that half lap; the overlap is not reported. Housed "
         "end: the pocket lies in the peak joint of a rafter pair (a ridge pole)",
         False),
)
PROP = {p.name: p for p in PROPS}


@dataclass
class JointResult:
    type_name: str
    kind: str                       # connection kind (core.connect)
    cuts: tuple                     # (MemberCut for member a, for member b)
    loose: list = field(default_factory=list)     # pegs, wedges: own solids
    display: list = field(default_factory=list)   # Joint shape if no loose parts
    summary: str = ""
    results: dict = field(default_factory=dict)   # result property -> value
    warnings: list = field(default_factory=list)
    expected: dict = field(default_factory=dict)  # named volumes, for tests
    detail: object = None           # type-specific layout object


class JointType:
    NAME = None          # stored in Joint.JointType, never change it
    LABEL = None         # shown in the GUI
    KINDS = ()           # connection kinds with member a first
    ROLES = ("first member", "second member")
    USES = ()            # property names from PROPS
    MENU_TEXT = None
    TOOLTIP = ""

    def layout(self, a, b, p, conn):
        raise NotImplementedError

    def accepts(self, kind):
        """"ok", "swap" (valid with the members the other way round) or None."""
        if kind in self.KINDS:
            return "ok"
        if core.MIRROR.get(kind) in self.KINDS:
            return "swap"
        return None


def auto(value, fallback):
    return value if value else fallback


def through_peg(frame, centre, direction, radius, overshoot=1.0):
    """Peg hole through a whole member box along a line. Returns (tool,
    region, peg, exit normals): the tool reaches past both faces far enough
    that its flat end clears a face it meets obliquely (r tan of the angle,
    plus ``overshoot``), the region runs to where the axis crosses the
    faces, and the peg stops short so no part of its end pokes out. None if
    the line misses the member."""
    ex = core.line_box_exits(frame, centre, direction)
    if ex is None:
        return None
    s0, n0, s1, n1 = ex

    def lean(n):
        c = min(1.0, abs(n.dot(direction)))   # rounding can give 1 + 1e-16
        return radius * (1.0 - c * c) ** 0.5 / c if c > core.EPS else 0.0

    l0, l1 = lean(n0), lean(n1)
    tool = core.Cyl(centre + direction * (s0 - overshoot - l0),
                    centre + direction * (s1 + overshoot + l1), radius)
    region = core.Cyl(centre + direction * s0, centre + direction * s1, radius)
    peg = core.Cyl(centre + direction * (s0 + l0), centre + direction * (s1 - l1), radius)
    return tool, region, peg, (n0, n1)
