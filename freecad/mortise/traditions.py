"""Joint layout traditions (pathway step 3): pure Python, no FreeCAD import.

A tradition supplies every "auto" proportion and detail convention a joint
type needs, through one interface: ``Tradition.get(key, **context)``. Joint
types never read a proportion table directly; they ask the joint's
tradition. Explicit joint parameters still win: a tradition is only asked
when a parameter is 0 (auto) or set to "Auto".

Each value is a ``Rule``: a function of the context (member sizes, tenon
thickness, peg diameter ...), a status and a source, so the documentation
and the tests can say for every number whether it is

- ``SOURCED``: a design rule the source states ("edge distance generally
  set at the peg diameter"),
- ``EXAMPLE``: read off a worked example or a dimensioned figure in the
  source and applied as the default (the source gives no general rule),
- ``CHOSEN``: our choice, no source (said so in ``source``),
- or inherited from the base tradition when this one is silent.

Profiles
    PLACEHOLDER  "Placeholder (step 2)": exactly the step 2 values
                 (``core.PLACEHOLDER_PROPORTIONS``), so files made before
                 step 3 rebuild identically.
    TRADA        "TRADA green oak (UK)": Ross, Mettem, Holloway, *Green oak
                 in construction*, TRADA Technology 2007, ISBN
                 978-1900510-45-5. Page numbers are the book's printed
                 page numbers. Where the book is silent the profile falls
                 back to the placeholder value and says so.
    HOLZER       "Historic German roofs (Holzer)": Holzer, *Statische
                 Beurteilung historischer Tragwerke* 2, Ernst & Sohn 2015.
                 Tenon a third of the timber, 24 mm pegs in an undersized
                 hole (no draw), cogs; falls back to TRADA elsewhere.

    JAPANESE     "Japanese (Nakahara)": Sato and Nakahara, *The Complete
                 Japanese Joinery*, Hartley & Marks 1995. 30 mm tenons, 15
                 mm square pins drawn 3 mm, the cogged cross lap and the
                 gooseneck splice; falls back to TRADA elsewhere.

Context keys used by the rules (all lengths in mm)
    width, height   the tenon (or first) member's section
    thickness       tenon thickness actually used
    available       length available for a blind tenon (along its axis,
                    or normal to the face for a brace)
    clearance       mortise clearance actually used
    diameter        peg diameter actually used
    depth           member depth across the scarf / halving
    length          scarf length actually used
    half            thickness of one half of a halved scarf
"""

from dataclasses import dataclass

from . import core

SOURCED = "sourced"
EXAMPLE = "example"
CHOSEN = "chosen"

INCH = core.INCH
P = core.PLACEHOLDER_PROPORTIONS


@dataclass(frozen=True)
class Rule:
    fn: object          # callable(**context) -> value (None: no such check)
    status: str
    source: str

    def __call__(self, **ctx):
        return self.fn(**ctx)


def const(v):
    return lambda **_: v


class Tradition:
    def __init__(self, name, citation, rules, base=None, notes=()):
        self.name = name
        self.citation = citation
        self.rules = dict(rules)
        self.base = base
        self.notes = tuple(notes)

    def rule(self, key):
        """(Rule, owning Tradition) for a key, walking the base chain."""
        t = self
        while t is not None:
            if key in t.rules:
                return t.rules[key], t
            t = t.base
        raise KeyError("no tradition defines %r" % key)

    def get(self, key, **ctx):
        return self.rule(key)[0](**ctx)

    def status(self, key):
        """Status of the value this tradition gives for a key; "inherited"
        when it comes from the base tradition."""
        r, owner = self.rule(key)
        return r.status if owner is self else "inherited (%s)" % owner.name

    def keys(self):
        out, t = [], self
        while t is not None:
            out += [k for k in t.rules if k not in out]
            t = t.base
        return out

    def __repr__(self):
        return "Tradition(%r)" % self.name


# ------------------------------------------------------------ placeholder
_PH = "step 2 placeholder (core.PLACEHOLDER_PROPORTIONS; sources in CLAUDE.md)"
PLACEHOLDER = Tradition(
    "Placeholder (step 2)",
    "Step 2 defaults: simple ratios plus figures from Sobon, TFG and TFEC "
    "research (CLAUDE.md, step 2)",
    {
        # mortise and tenon
        "tenon_thickness": Rule(lambda width, **_: width * P["thickness_of_width"],
                                CHOSEN, "width / 3 (" + _PH + ")"),
        "tenon_width": Rule(lambda height, **_: height * P["tenon_width_of_height"],
                            CHOSEN, "height x 2/3 (" + _PH + ")"),
        "tenon_face_distance": Rule(lambda width, thickness, **_: (width - thickness) / 2,
                                    CHOSEN, "centred: no face convention"),
        "blind_length": Rule(lambda available, **_: available * P["blind_length_of_available"],
                             CHOSEN, "2/3 of the depth behind the shoulder (" + _PH + ")"),
        "mortise_clearance": Rule(const(0.0), CHOSEN, "none (step 2 had no auto clearance)"),
        # pegs
        "peg_diameter": Rule(lambda thickness, **_: thickness * P["peg_diameter_of_thickness"],
                             SOURCED, "T / 2 (TFG tests: 1 in. pegs in 2 in. tenons)"),
        "peg_distance": Rule(lambda diameter, **_: diameter * P["peg_distance_of_diameter"],
                             SOURCED, "2.5 D centre to face (TFEC report 92 table 2-3)"),
        "peg_edge_min": Rule(const(None), CHOSEN, "no edge distance check in step 2"),
        "peg_relish_min": Rule(lambda diameter, **_: diameter * P["peg_relish_of_diameter"],
                               SOURCED, "2 D centre to tenon end (TFEC report 92)"),
        "peg_spacing_min": Rule(lambda diameter, **_: diameter * P["peg_spacing_of_diameter"],
                                SOURCED, "2.5 D between centres (TFEC report 92)"),
        "drawbore_offset": Rule(const(P["drawbore_offset"]), SOURCED,
                                "1/8 in. (Beemer, Fine Homebuilding 2012; TFG tests)"),
        "cross_grain_shrinkage": Rule(const(None), CHOSEN, "no drying checks in step 2"),
        # tusk tenon
        "tusk_projection": Rule(lambda thickness, **_: thickness * P["tusk_projection_of_thickness"],
                                CHOSEN, "2.5 T (Rettie: 4 or 5 in. to spare on 2 in. tenons)"),
        "wedge_hole_length": Rule(lambda thickness, **_: thickness * P["wedge_hole_length_of_thickness"],
                                  SOURCED, "1.1 T (TFEC Bulletin 2018-08A)"),
        "wedge_hole_width": Rule(lambda tenon_width, **_: tenon_width * P["wedge_hole_width_of_tenon_width"],
                                 CHOSEN, "a third of the tenon width"),
        "wedge_slope": Rule(const(P["wedge_slope"]), SOURCED, "1 in 12 (TFEC 2018-08A)"),
        "wedge_draw": Rule(const(P["wedge_draw"]), CHOSEN, "1/16 in. inside the far face"),
        "tusk_relish_min": Rule(const(P["tusk_relish_min"]), SOURCED,
                                "1/2 in. beyond the wedge hole (Woodsmith)"),
        # splayed scarf
        "scarf_length": Rule(lambda depth, **_: depth * P["scarf_length_of_depth"],
                             SOURCED, "4 x depth (Sobon pp.46-50, halved and bladed scarf)"),
        "scarf_butt": Rule(lambda depth, **_: min(P["scarf_butt"], depth * P["scarf_butt_max_of_depth"]),
                           SOURCED, "1 1/2 in. (Sobon), at most a quarter of the depth"),
        "scarf_peg_diameter": Rule(lambda width, **_: min(P["scarf_peg_diameter"], width / 4),
                                   SOURCED, "1 in. pins (Sobon), at most a quarter of the width"),
        # halved scarf (step 3 type, so no step 2 value to keep)
        "halved_scarf_length": Rule(lambda depth, **_: depth * P["scarf_length_of_depth"],
                                    SOURCED, "4 x depth (Sobon pp.46-50, halved and bladed scarf)"),
        "halved_scarf_ends": Rule(lambda plane, **_: "Bladed" if plane == "Width" else "Bridled",
                                  SOURCED, "face-halved and bladed, edge-halved with bridled "
                                  "abutments: the two common pairings (TRADA p50)"),
        "preferred_scarf": Rule(const("Scarf"), CHOSEN,
                                "the step 2 splayed scarf stays the default splice"),
        "blade_length": Rule(lambda depth, **_: depth / 4, CHOSEN, "a quarter of the depth"),
        # tie beam to wall plate (TRADA Fig 5.27 names them, gives no sizes)
        "peg_line_note": Rule(const(None), CHOSEN, "no note"),
        # bridle scarf (TRADA Fig 5.29a draws it, gives no sizes)
        "bridle_scarf_length": Rule(lambda depth, **_: 2.5 * depth, CHOSEN,
                                    "2.5 x the depth"),
        "bridle_tongue_thickness": Rule(lambda width, **_: width / 3, CHOSEN,
                                        "a third of the width (about as drawn in "
                                        "TRADA Fig 5.29a)"),
        "bridle_abutment_slope": Rule(const(2.0), CHOSEN,
                                      "abutments leaning 1 in 2 (TRADA Fig 5.29a draws "
                                      "them splayed, no angle)"),
        # notched lap (TRADA Fig 5.24 draws it, gives no sizes)
        "notch_reach": Rule(lambda post_width, **_: post_width / 2, CHOSEN,
                            "half way across the post (Fig 5.24 draws a little less)"),
        "notch_depth": Rule(lambda footprint, **_: footprint / 3, CHOSEN,
                            "a third of what the brace covers on the post edge (about "
                            "as drawn in Fig 5.24)"),
        "preferred_tie_lap": Rule(const("Cog"), CHOSEN,
                                  "the cog, for a tie beam crossing over a plate"),
        "cog_width": Rule(lambda plate_width, **_: plate_width / 3, CHOSEN,
                          "a third of the plate width, centred"),
        "dovetail_width": Rule(lambda tie_width, **_: tie_width * 0.75, CHOSEN,
                               "three quarters of the tie width at the wide end"),
        "dovetail_slope": Rule(const(6.0), CHOSEN, "each side splayed 1 in 6"),
        "blade_thickness": Rule(lambda half, **_: half / 2, CHOSEN,
                                "half the thickness it is cut from"),
        # pegs through a half lap (piece 18, cruck tie and collar laps):
        # Charles (Alcock 1981, p25): up to four pegs, driven from the top,
        # staggered, not in one line; Law (Roundwood Timber Framing pp79-82):
        # 1 in. oak pegs
        "lap_peg_diameter": Rule(lambda width, **_: min(P["scarf_peg_diameter"], width / 4),
                                 SOURCED, "1 in. (25.4 mm) oak pegs, Law pp79-82; at "
                                 "most a quarter of the thinner member (chosen cap)"),
        # Japanese splices (piece 24). Nakahara, The Complete Japanese
        # Joinery (Hartley & Marks 1995), printed pages; the only source for
        # these joints, so every tradition gets the book's values.
        "kama_length": Rule(const(150.0), SOURCED,
                            "gooseneck 120, 150 or 180 mm long, 150 and 180 the most "
                            "common, 120 for mudsills and roof joists, p176"),
        "kama_neck": Rule(const(30.0), SOURCED,
                          "neck and head tip a quarter of 120 mm, 30 mm; made that size "
                          "even when the timber is not 120 wide, p176"),
        "kama_flare": Rule(const(7.5), SOURCED,
                           "the head stands out 1/16 of 120 mm, 7.5 mm, each side, p176"),
        "kama_seat": Rule(const(15.0), SOURCED,
                          "the lap (koshikake) 15 mm, an eighth of 120 mm, p176"),
        "kama_taper": Rule(lambda depth, **_: depth / 10.0, SOURCED,
                           "the head's back face leans 1/10 of the depth of the cut-out, "
                           "p176"),
        "okkake_length": Rule(lambda width, **_: 3.0 * width, SOURCED,
                              "3 to 3.5 times the width, p178 (the lower end)"),
        "okkake_step": Rule(lambda width, **_: width / 8.0, EXAMPLE,
                            "the step in the middle, an eighth of the width (about 19 mm "
                            "drawn in the 120 mm figure, p178; 1/8 = 15 mm is the book's "
                            "usual unit, p199)"),
        "okkake_tongue": Rule(lambda width, **_: width / 8.0, SOURCED,
                              "15 mm at each tip in the 120 mm figure, p178"),
        "okkake_taper": Rule(lambda depth, **_: depth / 10.0, SOURCED,
                             "the step leans 1/20 to 1/10 of the depth, p178 (the figure "
                             "draws 1/10)"),
        # American square rule joints (American tradition piece). Beemer,
        # Learn to Timber Frame (Storey 2016), printed pages; the only source
        # for these joints, so every tradition gets the book's values.
        "whd_housing": Rule(const(1.0 * INCH), SOURCED,
                            "wedged half dovetail: diminished housing, a nominal 1 in. "
                            "shoulder at the tie's bottom, p98 and p115"),
        "whd_flare": Rule(const(1.5 * INCH), EXAMPLE,
                          "the dovetail's bottom from 6 in. under the top at the "
                          "housing to the tie's 7 1/2 in. at the far face, p100"),
        "whd_wedge_room": Rule(const(2.5 * INCH), SOURCED,
                               "mortise top 2 1/2 in. over the tie's top at the far "
                               "face, p101"),
        "whd_wedge_slope": Rule(const(8.0 / 0.75), SOURCED,
                                "mortise top and wedge falling 3/4 in. in 8, p102 and "
                                "p104"),
        "whd_wedge_length": Rule(const(12.0 * INCH), SOURCED,
                                 "six 12 in. hardwood wedges, p104"),
        "whd_wedge_wide": Rule(const(2.75 * INCH), SOURCED,
                               "wedge 2 3/4 in. at the wide end, timber list p88 (the "
                               "p104 drawing reads 2 1/2 in.; only 2 3/4 lets it stand "
                               "a few inches out of the outside face, p104, and exit on "
                               "the inside, p103)"),
        "whd_setback": Rule(const(0.25 * INCH), SOURCED,
                            "1/4 in. off the tenon's end so it will not stand out of the "
                            "post as the post shrinks, p115"),
        "whd_peg_diameter": Rule(const(1.0 * INCH), SOURCED,
                                 "1 in. pin, p80 and p103"),
        "whd_peg_back": Rule(const(2.0 * INCH), SOURCED,
                             "pin 2 in. off the housing, p103"),
        "whd_peg_drop": Rule(const(4.0 * INCH), SOURCED,
                             "pin 4 in. down from the tie's top, p103"),
        "steplap_lap": Rule(const(2.0 * INCH), SOURCED,
                            "step lap seat: lap 2 in. deep square to the roof, the "
                            "rafter tail 2 in. thick, p119 and p124 (5 x 5 rafters)"),
        "steplap_step": Rule(const(1.5 * INCH), SOURCED,
                             "step 1 1/2 in. deep square to the roof, p119"),
        "seat_relief": Rule(const(4.0 * INCH), SOURCED,
                            "reduction carried straight 4 in. to clear the timber's "
                            "inside face, p92 (joists; rafters the same way, p125)"),
        "seat_return": Rule(const(11.0 * INCH), EXAMPLE,
                            "then back to full depth over the next 10 to 12 in., p92 "
                            "(midpoint; drawn straight, the book curves it)"),
        "pocket_depth": Rule(lambda depth, **_: depth * 4.5 / 7.0, EXAMPLE,
                             "5 x 7 joists reduced to 4 1/2 in. from the top, p92"),
        "pocket_reach": Rule(lambda depth, **_: depth * 3.0 / 8.0, EXAMPLE,
                             "pocket backs 5 in. in from the outside of the 8 x 8 sill, "
                             "so 3 in. into it, p91"),
        "pocket_gap": Rule(const(INCH / 8.0), SOURCED,
                           "joists cut an extra 1/8 in. short at each end, p92"),
        "bridle_peg_distance": Rule(const(1.5 * INCH), SOURCED,
                                    "rafter peak: pin 1 1/2 in. off each shoulder, p123"),
        # modular post and beam joints (Mitchell, The Craft of Modular Post &
        # Beam, Hartley & Marks 1997, printed pages; docs/modular-sources.md);
        # the only source for these joints, so every tradition gets them
        "hd_housing_length": Rule(lambda depth, **_: min(1.5 * INCH, depth / 4), EXAMPLE,
                                  "housing 1 1/2 in. long on the girder template, Fig "
                                  "13-12 p271; at most a quarter of the receiving timber "
                                  "(chosen cap)"),
        "hd_housing_shoulder": Rule(lambda width, **_: width / 10, EXAMPLE,
                                    "3/4 in. in from each side of the girder, Fig 13-12 "
                                    "p271 (W/10 of a 7 1/2 in. beam)"),
        "hd_dovetail_length": Rule(lambda depth, **_: min(4.0 * INCH, depth / 2), EXAMPLE,
                                   "dovetail 4 in. long, Fig 13-12 p271; at most half the "
                                   "receiving timber (chosen cap)"),
        "hd_neck": Rule(lambda width, **_: width / 10, EXAMPLE,
                        "another 3/4 in. in at the neck (Fig 13-12 p271), so the neck is "
                        "W/5 in from each side, Fig 6-7 p81; widening to the full width "
                        "at the tip"),
        "hd_housing_height": Rule(lambda depth, receiver, **_: min(depth, receiver * 0.75),
                                  SOURCED, "D/4 of the receiving timber left under the "
                                  "housing, Fig 6-7 p81 (the whole beam when it is "
                                  "shallower)"),
        "hd_dovetail_height": Rule(lambda housing, **_: housing / 2, SOURCED,
                                   "dovetail TD/2 against the housing's TD, Fig 6-7 p81"),
        "dhl_dovetail_length": Rule(lambda depth, **_: min(4.0 * INCH, depth / 2), EXAMPLE,
                                    "dovetail 4 in. long on the joist template, Fig "
                                    "13-16 p276; at most half the receiving timber "
                                    "(chosen cap)"),
        "dhl_neck": Rule(lambda width, **_: width / 4, SOURCED,
                         "W/4 in at the neck on each side, Fig 6-6 p81"),
        "dhl_height": Rule(lambda depth, **_: depth / 2, SOURCED,
                           "half lap D/2, Fig 6-6 p81 and Fig 13-16 p276"),
        "brace_lap_reach": Rule(lambda post_width, **_: max(post_width / 2,
                                                            post_width - 2.0 * INCH),
                                EXAMPLE, "the lap's end 2 in. short of the far edge, as "
                                "read on Fig 7-13 p113; at least half way across "
                                "(chosen)"),
        "brace_lap_neck": Rule(lambda width, **_: width / 6, CHOSEN,
                               "a sixth of the brace's width each side at the neck; "
                               "Figs 6-10 and 7-13 draw the dovetail without a size"),
        "splined_scarf_length": Rule(lambda depth, **_: 2.5 * depth, SOURCED,
                                     "lap at least 2 1/2 D, Fig 6-8a p82"),
        "spline_size": Rule(lambda depth, **_: min(1.5 * INCH, depth / 4), SOURCED,
                            "hardwood splines 1 1/2 x 1 1/2 in., Fig 6-8a p82; at most "
                            "a quarter of the depth (chosen cap)"),
        "splice_pin": Rule(lambda width, **_: width / 8.0, EXAMPLE,
                           "square pins; a 15 mm square pin hole in the 120 mm kanawa "
                           "and shiribasami tsugi, p179-180"),
    })


# ------------------------------------------------------------------ TRADA
_BOOK = "Green oak in construction (TRADA 2007)"
TRADA = Tradition(
    "TRADA green oak (UK)",
    "Ross, Mettem, Holloway, Green oak in construction, TRADA Technology "
    "2007, ISBN 978-1900510-45-5",
    {
        # mortise and tenon. The book states no general tenon proportion;
        # its one dimensioned joint is the pull-out test joint of Fig AIII.1
        # (p163, after Shanks and Walker): 200 x 200 post, 150 x 100 beam,
        # 38 mm tenon set 38 mm from the face, 89 mm long, full beam depth,
        # 10-15 mm clearance at the tenon end, one 19 mm peg, 3 mm draw.
        "tenon_thickness": Rule(lambda width, **_: min(38.0, width / 2), EXAMPLE,
                                "38 mm (1 1/2 in.) tenon, Fig AIII.1 p163; at most half "
                                "the member width (chosen cap)"),
        "tenon_width": Rule(lambda height, **_: height, EXAMPLE,
                            "full depth of the tenon member, Fig AIII.1 p163 and "
                            "Fig 5.22b p48"),
        "tenon_face_distance": Rule(const(38.0), EXAMPLE,
                                    "tenon 38 mm from the reference face, Fig AIII.1 p163 "
                                    "(used only when TenonFace is set)"),
        "blind_length": Rule(lambda available, clearance=0.0, **_:
                             min(89.0, (available - clearance) * 2.0 / 3.0), EXAMPLE,
                             "89 mm (3 1/2 in.), Fig AIII.1 p163; at most 2/3 of the depth "
                             "behind the shoulder less clearance (chosen cap)"),
        "mortise_clearance": Rule(const(12.5), EXAMPLE,
                                  "10-15 mm clearance on the tenon end, Fig AIII.1 p163 "
                                  "(midpoint chosen)"),
        # pegs and draw boring
        "peg_diameter": Rule(const(19.0), SOURCED,
                             "19 mm (3/4 in.) pegs usual, p52; 19 mm dowel in Fig "
                             "5.22b p48; 25 mm (1 in.) for large pegs, p52"),
        "peg_distance": Rule(lambda diameter, **_: 1.5 * diameter, SOURCED,
                             "edge distance (solid timber between hole and face) "
                             "usually equal to the peg diameter, p52 and Fig 5.22b p48: "
                             "hole centre 1.5 D from the face"),
        "peg_edge_min": Rule(lambda diameter, **_: diameter, SOURCED,
                             "edge distance usually one peg diameter, p52; "
                             "applied to every face of the tenon and the mortise "
                             "member (our reading)"),
        "peg_relish_min": Rule(lambda diameter, **_: 1.5 * diameter, SOURCED,
                               "edge distance D from the hole to the tenon end, p52 "
                               "(centre 1.5 D)"),
        "peg_spacing_min": Rule(lambda diameter, **_: 2.0 * diameter, CHOSEN,
                                "edge distance rule applied between two holes: one "
                                "diameter of timber between them (centres 2 D)"),
        "drawbore_offset": Rule(const(3.0), SOURCED,
                                "hole in the tenon about 1/8 in. (3 mm) towards the "
                                "shoulder, p52; offset typically 3 mm, Fig 5.22b p48"),
        "cross_grain_shrinkage": Rule(const(0.04), SOURCED,
                                      "net shrinkage across the grain about 4 % of the "
                                      "face size, p54 (radial 4.5 %, tangential 7 %, "
                                      "p24); along the grain negligible, p24 and p54"),
        # splayed scarf: not in the book (it shows bridle, side-halved,
        # edge-halved and face-halved scarfs, p50); only the peg follows it
        "scarf_peg_diameter": Rule(lambda width, **_: min(19.0, width / 4), SOURCED,
                                   "19 mm pegs, p52 (book has no splayed scarf)"),
        "lap_peg_diameter": Rule(lambda width, **_: min(25.0, width / 4), SOURCED,
                                 "25 mm (1 in.) for large pegs, p52 (a cruck's tie and "
                                 "collar laps); at most a quarter of the thinner member "
                                 "(chosen cap)"),
        "preferred_scarf": Rule(const("HalvedScarf"), SOURCED,
                                "the book's bending scarfs are halved ones (p50 Fig "
                                "5.30); it has no splayed scarf"),
        "peg_line_note": Rule(const("several pegs in a line can split a thin tenon "
                                    "along the peg line; modern framers add a bolt "
                                    "(TRADA p49, collar brace Fig 5.28)"), SOURCED,
                              "collar brace: multiple pegs, thin tenon vulnerable to "
                              "splitting along the peg line, bolt along line X, p49"),
        "preferred_tie_lap": Rule(const("Cog"), SOURCED,
                                  "modern framers often use a cog instead of the "
                                  "lapped dovetail, which loosens and may split the "
                                  "post head as it dries, p50 (Figs 5.27, 5.31)"),
        "halved_scarf_ends": Rule(lambda plane, **_: "Bladed" if plane == "Width" else "Bridled",
                                  SOURCED, "edge-halved scarf with bridled abutments and "
                                  "face-halved and bladed scarf, the two in common modern "
                                  "use, p50 Fig 5.30"),
    },
    base=PLACEHOLDER,
    notes=(
        "Scarfs go where bending is low, e.g. near a brace support, p50; a top "
        "plate splice near the post head tying joint but clear of it, p115 "
        "Fig 9.4.6.",
        "Pegged scarfs give only some 15-25 % of the strength of an unjointed "
        "section, p50.",
        "Pegs are of seasoned (dried) oak, p48 and p52; a cleft peg tapers from "
        "25 mm to 20-22 mm over 300 mm, p52.",
        "A drawbored peg's grip takes up the small shrinkage of a square-cut "
        "joint; splayed brace and rafter ends open a tapering gap as they dry; "
        "dovetails loosen, p55 Fig 5.42.",
    ))


# ------------------------------------------------------------ Holzer
# Stefan M. Holzer, Statische Beurteilung historischer Tragwerke, Band 2:
# Holzkonstruktionen, Ernst & Sohn 2015, ISBN 978-3-433-03058-5. Printed page
# numbers (PDF page = printed + 4 in the copy read). A survey of historic
# German (mainly southern, oak and softwood) roof framing for engineers;
# joint geometry in sections 5.1 (laps), 5.2 (tenons) and 6. Where the book
# is silent the profile falls back to TRADA and says so.
HOLZER = Tradition(
    "Historic German roofs (Holzer)",
    "Stefan M. Holzer, Statische Beurteilung historischer Tragwerke, Band 2: "
    "Holzkonstruktionen, Ernst & Sohn 2015, ISBN 978-3-433-03058-5",
    {
        "tenon_thickness": Rule(lambda width, **_: width / 3.0, SOURCED,
                                "tenon about a third of the member's thickness, so about "
                                "two inches (5 cm), p131"),
        "peg_diameter": Rule(const(24.0), SOURCED,
                             "octagonal oak pegs 1 to 1.25 in. (2.4 to about 3 cm), the "
                             "mean of a large collection nearer 2.4 cm, thinner ones "
                             "hardly found, p145 (1 to 1.5 in., p124)"),
        "lap_peg_diameter": Rule(lambda width, **_: min(24.0, width / 4), SOURCED,
                                 "the same pegs in every lap joint (Blattverbindung), "
                                 "p145; at most a quarter of the thinner member (chosen cap)"),
        "drawbore_offset": Rule(const(0.0), SOURCED,
                                "no draw: the peg is driven into a round hole a little "
                                "smaller than itself and stays tight by that pressure, "
                                "also as the oak dries, p124"),
        "preferred_tie_lap": Rule(const("Cog"), SOURCED,
                                  "collars cogged (verkämmt) onto the Stuhl plate, p190"),
    },
    base=TRADA,
    notes=(
        "Rafter foot: until the 19th century usually a plain tenon without a "
        "Versatz (abgestirnter Zapfen), its end square to the tie's grain, the "
        "mortise close to the tie end with little timber beyond it, the peg "
        "often near the tie's top edge, often but not always pegged, p131.",
        "The oldest rafter roofs lap the rafters to the tie and to each other "
        "at the apex; the housing in the continuing timber only one or two "
        "inches deep, p123-124.",
        "Kopfbänder (head braces) are tenoned with a Versatz at both ends, "
        "often two pegs at the more acute end, p190-191 (the Versatz is not "
        "modelled).",
    ))


# ------------------------------------------------------------ Japanese
# Yasuo Nakahara, Japanese Joinery (Rikogakusha 1967), translated by Koichi
# Paul Nii in Sato and Nakahara, The Complete Japanese Joinery, Hartley &
# Marks 1995, ISBN 978-0-88179-121-1. Printed page numbers (PDF page =
# printed + 16 in the copy read). The figures are drawn for 120 mm (4 sun)
# timber, the standard post (Engel, Measure and Construction of the
# Japanese House, chapter 1). Where the book is silent the profile falls
# back to TRADA and says so.
JAPANESE = Tradition(
    "Japanese (Nakahara)",
    "Sato and Nakahara, The Complete Japanese Joinery, Hartley & Marks 1995, "
    "ISBN 978-0-88179-121-1 (Nakahara's Japanese Joinery, 1967)",
    {
        "tenon_thickness": Rule(lambda width, **_: min(30.0, width / 3), EXAMPLE,
                                "30 mm: the tenons of the figures are drawn a quarter "
                                "of the 120 mm timber, and a quarter always means 30 "
                                "mm whatever the timber's size, p199 notes 1-2"),
        "peg_diameter": Rule(const(15.0), EXAMPLE,
                             "pins (komisen) 15 mm square, the width of the carpenter's "
                             "square, p199 note 3 and p180; drawn here as a round peg "
                             "of the same size"),
        "drawbore_offset": Rule(const(3.0), SOURCED,
                                "about 3 mm, or the pin will not pull the tenon tight, "
                                "p202"),
        "preferred_tie_lap": Rule(const("Cog"), SOURCED,
                                  "watari ago, the cogged cross lap, p201; a cross beam on "
                                  "an eaves beam, p281 and p283"),
        "preferred_scarf": Rule(const("KamaTsugi"), SOURCED,
                                "koshikake kama tsugi for medium quality sills, kanawa "
                                "tsugi for the best, p231"),
    },
    base=TRADA,
    notes=(
        "Every distance is laid out from the centre line, p202 (Brackett's "
        "foreword, p vii).",
        "End joints sit just past a post, only as far out as clears the post's "
        "mortise and tenon, p174 (uchidashi tsugi).",
        "The joints must be tight; the structural ones carry the heavy roof, "
        "foreword.",
    ))


# ------------------------------------------------- American square rule
# Will Beemer, Learn to Timber Frame, Storey 2016 (printed pages; PDF page =
# printed + 1), the rules of thumb of ch. 5 (pp78-80) and the core frame of
# ch. 6, which is Jack Sobon's garden shed (Timber Frame Construction,
# Storey 1984) with other sizes. Base: the placeholder, whose peg spacing
# and relish come from American sources (TFEC, Sobon, TFG); TRADA's green
# oak drying checks are left out (eastern white pine, no figure checked).
AMERICAN = Tradition(
    "US square rule (Beemer)",
    "Will Beemer, Learn to Timber Frame, Storey Publishing 2016",
    {
        "tenon_thickness": Rule(lambda width, **_: min(
            (2.0 if width > 8.0 * INCH + core.TOL else 1.5) * INCH, width / 2), SOURCED,
            "mortise width about a quarter of the timber, never over a third: 1 1/2 in. "
            "for 5 to 8 in. timbers, 2 in. only for bigger ones, p79 (the 8 x 8 sills "
            "take 1 1/2 in., p107); read off the tenon member here; at most half of it "
            "(chosen cap)"),
        "tenon_width": Rule(lambda height, **_: height, SOURCED,
                            "tenon usually the full width of the timber, p78"),
        "tenon_face_distance": Rule(const(1.5 * INCH), SOURCED,
                                    "mortises 1 1/2 in. off the reference face, p80, "
                                    "p107 (used only when TenonFace is set)"),
        "blind_length": Rule(lambda available, clearance=0.0, **_: min(
            3.0 * INCH - INCH / 8, (available - clearance) * 2.0 / 3.0), EXAMPLE,
            "braces and girts 3 in. nominal, cut 1/8 in. under, p80 (post feet 2 in., "
            "post tops 4 in., sill tenons 5 in.: set on the joint); at most 2/3 of "
            "the depth behind the shoulder (chosen cap)"),
        "mortise_clearance": Rule(const(INCH / 8), EXAMPLE,
                                  "tenons cut 1/8 in. under nominal, mortises slightly "
                                  "deeper, p80"),
        "peg_diameter": Rule(lambda thickness, length=0.0, **_: 1.0 * INCH
                             if length >= 5.0 * INCH - INCH / 4 else thickness / 2,
                             SOURCED, "pin diameter half the tenon thickness (3/4 in. "
                             "in 1 1/2 in. tenons), 1 in. for larger tenons (5 in. "
                             "sill tenons, the wedged half dovetail), p80"),
        "peg_distance": Rule(const(1.5 * INCH), SOURCED,
                             "pins 1 1/2 in. off the shoulder, centred on the tenon, "
                             "p80"),
        "drawbore_offset": Rule(const(INCH / 8), SOURCED,
                                "tenon hole offset 1/8 in. towards the shoulder, pp75-77 "
                                "(a heavy 1/8 for 3/4 in. pins in softwood, p76)"),
        "cross_grain_shrinkage": Rule(const(None), CHOSEN,
                                      "no drying check: TRADA's 4 % is for green oak, "
                                      "the book frames green eastern white pine (p82) "
                                      "and gives no figure"),
    },
    base=PLACEHOLDER,
    notes=(
        "Square rule: every joint is laid out from the reference faces to a "
        "smaller perfect timber within; members drawn here are exact, so the "
        "1/2 in. reductions are not modelled, only the housings, pp78-80.",
        "Tie beams and plates are 10 1/2 in. apart on the posts; no more than "
        "2 ft without a bigger post, p116.",
        "Braces: 30 in. legs here, 24 in. the least, 36 in. common, p108.",
    ))


# ---------------------------------------------------------------- Mitchell
MITCHELL = Tradition(
    "Modular post and beam (Mitchell)",
    "James Mitchell, The Craft of Modular Post & Beam, Hartley & Marks 1997, "
    "ISBN 0-88179-131-8",
    {
        "tenon_thickness": Rule(lambda width, **_: width / 3, SOURCED,
                                "full mortise and tenon W/3 thick, Fig 6-3 p78"),
        "tenon_width": Rule(lambda height, **_: height, EXAMPLE,
                            "the tenon runs the full depth of the post, Fig 6-3 p78"),
        "blind_length": Rule(lambda available, clearance=0.0, **_: min(
            4.0 * INCH, (available - clearance) * 2.0 / 3.0), EXAMPLE,
            "post tenons 4 in. long (an 8 ft wall: posts 8 ft 8 in.), p118 and p159; at "
            "most 2/3 of the depth behind the shoulder (chosen cap)"),
        "peg_diameter": Rule(lambda thickness, **_: min(0.625 * INCH, thickness / 2),
                             SOURCED, "5/8 in. hardwood dowels for frame assembly, p110 "
                             "(5/8 to 1 in., two small pegs bind better than one large, "
                             "p98); at most half the tenon (chosen cap)"),
        "drawbore_offset": Rule(const(0.0), SOURCED,
                                "no drawbore: a slightly undersized hole (or the peg "
                                "soaked in linseed oil) gives the tight fit, p98"),
        "lap_peg_diameter": Rule(lambda width, **_: min(0.625 * INCH, width / 4), SOURCED,
                                 "5/8 in. dowels, p110"),
        "preferred_scarf": Rule(const("SplinedScarf"), SOURCED,
                                "the bladed splined scarf, over a post, Fig 6-8a p82"),
        "peg_tenon": Rule(lambda width, height, **_: (width / 3, height / 3), SOURCED,
                          "where two beams lap over a post its tenon is reduced to a "
                          "peg tenon D/3 x W/3, Fig 6-4a p78 and pp87-88"),
        "post_spacing_max": Rule(const(12.0 * 12 * INCH), SOURCED,
                                 "posts no more than 12 ft apart, p28"),
        "grid_module": Rule(const(10.0 * 12 * INCH), EXAMPLE,
                            "10 ft grid module, pp86-87 Fig 6-15"),
    },
    base=PLACEHOLDER,
    notes=(
        "Layout from the centreline, not from reference faces: the infill sits "
        "between the posts, and log or rough timber has no true faces, p86.",
        "Every member made ahead, its joints pretested with templates, stored "
        "stickered (stickers every 5 ft, in line) until assembly, p44, p90, p106.",
        "A knee brace with a half lap dovetail can be let in after the frame is "
        "up; a tenoned one must go in during assembly, p84, p112-113.",
    ))


# --------------------------------------------------- New England (Elliott)
NEW_ENGLAND = Tradition(
    "New England (Elliott and Wallas)",
    "Stewart Elliott and Eugenie Wallas, The Timber Framing Book, Housesmiths Press "
    "1977, ISBN 0-916236-01-3",
    {
        "tenon_thickness": Rule(lambda width, **_: width - 4.0 * INCH
                                if width >= 6.0 * INCH - core.TOL else width / 3,
                                SOURCED, "the framing square's 2 in. blade laid in from "
                                "each edge: a 7 x 7 post gets a 3 in. tenon, a 6 x 8 a 4 "
                                "in. one, p34; the traditional third (2 in. from a 6 in. "
                                "timber, p32) for timbers under 6 in., where the two "
                                "agree"),
        "tenon_width": Rule(lambda height, **_: height, SOURCED,
                            "full-width tenons for the major posts into sills, girts and "
                            "plates and for rafters at the ridge, p31 (a central tenon, "
                            "shouldered all round, for intermediate posts and studs: set "
                            "on the joint)"),
        "blind_length": Rule(lambda available, clearance=0.0, **_: available / 2,
                             SOURCED, "the tenon half the width of the timber it enters: "
                             "4 in. into a 6 x 8 sill, p31"),
        "peg_diameter": Rule(lambda thickness, length=0.0, **_: length / 3
                             if length > core.TOL else thickness / 2, SOURCED,
                             "a third of the tenon's length: a 3 in. tenon takes a 1 in. "
                             "peg, a 2 in. one a 5/8 in. pin, p60 (half the thickness "
                             "where the length is not known: chosen)"),
        "peg_distance": Rule(lambda diameter, **_: 1.5 * diameter, CHOSEN,
                             "the book gives no peg position; 1.5 D from the shoulder "
                             "puts the peg in the middle of a tenon three pegs long"),
        "peg_edge_min": Rule(const(None), CHOSEN, "no edge distance in the book"),
        "peg_relish_min": Rule(const(None), CHOSEN,
                               "no relish rule in the book (a peg a third of the tenon "
                               "in its middle leaves one diameter)"),
        "peg_spacing_min": Rule(const(None), CHOSEN, "no peg spacing in the book"),
        "drawbore_offset": Rule(const(0.0), SOURCED,
                                "no drawbore: square oak pegs knocked to a rough octagon "
                                "are driven into round holes bored a hair smaller, p61"),
        "cross_grain_shrinkage": Rule(const(None), CHOSEN,
                                      "no drying check: the book frames green pine (p10) "
                                      "and gives no figure"),
        # the dovetail of a summer into a girt (or a girt into a sill): a
        # haunched half lap with the dovetail on top, pp46-49
        "hd_housing_length": Rule(const(1.5 * INCH), SOURCED,
                                  "the haunch 1 1/2 to 2 in., pp28, 46-47"),
        "hd_housing_shoulder": Rule(const(0.0), SOURCED,
                                    "the haunch is the whole timber beyond the shoulder "
                                    "let in, p28"),
        "hd_dovetail_length": Rule(lambda depth, **_: depth - 1.5 * INCH, SOURCED,
                                   "the tenon the receiving timber's width less the "
                                   "haunch (5 1/2 in. into a 7 x 9 girt), p46; through"),
        "hd_neck": Rule(lambda width, **_: width / 6, SOURCED,
                        "the dovetail flares a sixth of the summer's width each side "
                        "(Z = T / 6: 2 in. on a 12 in. summer), p29"),
        "hd_housing_height": Rule(lambda depth, **_: depth / 2, SOURCED,
                                  "the lap half the summer's depth, p47 figure"),
        "hd_dovetail_height": Rule(lambda housing, **_: housing, SOURCED,
                                   "the dovetail on the top of the half lap, p46"),
        # joists: the L-shaped half lap ("L-shaped tenon"), p39
        "pocket_depth": Rule(lambda depth, **_: depth / 2, SOURCED,
                             "a joist's end lapped to half its depth, p39"),
        "pocket_reach": Rule(lambda depth, **_: depth / 2, SOURCED,
                             "the lap half the thickness of the receiving timber, p39 (3 "
                             "in., not 4, into an 8 x 12 summer fed from both sides, "
                             "p41: set on the joint)"),
        "pocket_gap": Rule(const(0.0), CHOSEN, "no gap at the end of the lap given"),
        "seat_relief": Rule(const(0.0), SOURCED,
                            "the joist reduced square from the face of the receiving "
                            "timber, p39 figure"),
        "seat_return": Rule(const(0.0), SOURCED,
                            "no tapered return: the lap's shoulder is square, p39 "
                            "figure"),
    },
    base=PLACEHOLDER,
    notes=(
        "Girts 1 to 2 in. deeper than the summer; 1 to 2 in. of wood left under "
        "any joist pocket, p29, p139.",
        "Joists from both sides of one timber: the mortises at least 6 in. apart "
        "(a 3 in. tenon, not 4, into an 8 x 12 summer), p41.",
        "Braces about half the post long at 45 deg, opposing, in the top third of "
        "the post, p55.",
    ))


# ------------------------------------------------- Song (Yingzao fashi)
# Li Jie, Yingzao fashi (1103), juan 5 (Chinese Wikisource), with Fu Xinian,
# Traditional Chinese Architecture (Princeton 2017), Table 7.1 and Fig 9.4.
# The book's rules are member sizes in fen of the cai (the generator
# chinese_hall.py uses them); it gives no tenon sizes, so the joint rules
# are the placeholder's. Base: the placeholder (no pegs, no drying checks).
LANNA = Tradition(
    "Lanna (Mallikamarl)",
    "Suchon Mallikamarl, Techniken historischer Holzarchitektur in Lan Na, "
    "dissertation, TU Wien 2018 (in English), ch. 4",
    {},
    base=PLACEHOLDER,
    notes=(
        "Tang yo: pairs of inclined members standing on the crosswise beam, which "
        "ties their feet and so works in tension, not compression (p115, p116).",
        "Tang yo about 5 x 20 cm, the upper end mortised to a kingpost or crossed, the "
        "lower end on the crosswise beam or tenoned into it (p115, quoting the "
        "Encyclopedia of Northern Thai).",
        "Purlins notched onto the tang yo, both recessed a third of their depths and "
        "secured by a wooden nail (p119).",
        "Tai Lue house: crosswise beam 6 x 25 cm laid face up, tenoned on the round "
        "pillars; scissor-crossed tang yo carrying the ridge purlin in the crossing, "
        "a collar between them; the purlin over the pillar 4 cm above the beam; the "
        "eaves arm a through tenon in the pillar keyed by a vertical wedge inside "
        "(p126).",
        "No tenon or nail sizes in the source: the joints carry chosen sizes.",
    ))

SONG = Tradition(
    "Song (Yingzao fashi)",
    "Li Jie, Yingzao fashi, 1103, juan 5 (zh.wikisource.org); Fu Xinian, "
    "Traditional Chinese Architecture, Princeton UP 2017",
    {},
    base=PLACEHOLDER,
    notes=(
        "Sizes are in fen: the cai is 15 fen high and 10 wide, one fen 0.3 to 0.6 "
        "cun by the grade (Fu p220).",
        "Beam thickness two thirds of its height (juan 5, beams).",
        "Hall beams of four or five rafters not more than 2 cai 1 zhi high (36 fen), "
        "three rafters 2 cai (30 fen); a one-rafter beam not bracketed out not more "
        "than 1 cai 1 zhi (21 fen) (juan 5).",
        "Hall columns 2 cai 1 zhi (36 fen), hall purlins cai plus 3 fen up to 1 zhi, "
        "hall rafters 7 to 8 fen (juan 5); rafters not more than 6 chi apart "
        "horizontally (juan 5, rafters).",
        "Roof: raised a quarter of the depth for a tiled hall and 8 fen added per "
        "chi, then each purlin broken below the line, a tenth of the rise under the "
        "ridge and half as much for each lower one (juan 5, juzhe).",
        "No tenon, peg or joint sizes in these sources: the joints keep the "
        "placeholder's rules.",
    ))


TRADITIONS = (TRADA, PLACEHOLDER, HOLZER, JAPANESE, AMERICAN, MITCHELL,
              NEW_ENGLAND, SONG, LANNA)
BY_NAME = {t.name: t for t in TRADITIONS}
NAMES = tuple(t.name for t in TRADITIONS)
DEFAULT = TRADA.name          # new joints (David, 2026-11-28: TRADA for now)
LEGACY = PLACEHOLDER.name     # files made before step 3


def get(name):
    try:
        return BY_NAME[name]
    except KeyError:
        raise ValueError("unknown tradition %r (known: %s)" % (name, ", ".join(NAMES))) from None


def of(p):
    """Tradition of a joint parameter dict (missing key: the default)."""
    return get(p.get("Tradition") or DEFAULT)


class _Recorder:
    """A tradition that notes every rule key asked for (report)."""

    def __init__(self, t):
        self._t = t
        self.used = []

    def __getattr__(self, name):
        return getattr(self._t, name)

    def get(self, key, **ctx):
        if key not in self.used:
            self.used.append(key)
        return self._t.get(key, **ctx)


class recording:
    """Context manager: while active, joints laid out with this tradition
    use a recorder (``.used``: the rule keys asked for, in order)."""

    def __init__(self, name):
        self.name = name
        self.rec = None

    def __enter__(self):
        t = get(self.name)
        self.rec = _Recorder(t)
        BY_NAME[self.name] = self.rec
        return self.rec

    def __exit__(self, *exc):
        BY_NAME[self.name] = self.rec._t
        return False
