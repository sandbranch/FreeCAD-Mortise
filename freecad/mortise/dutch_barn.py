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
from .square_rule import INCH8, member_frames as _mf  # noqa: F401 (INCH8 for framing.dutch)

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
    """Members and joints of the barn (see module doc), now the recipe
    ``framing.presets.dutch_barn`` built by ``framing.build`` (blocks in
    ``framing/dutch.py``). Returns (members, joints, [])."""
    from . import framing
    from .framing import presets
    return framing.build(presets.dutch_barn(bays, sills), values)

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
