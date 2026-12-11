"""The example library: ready made frames to start from (Mortise > New
frame). Each is only a recipe and some values: once made, every part of it
can be changed in Mortise > Edit frame, so an example is a starting point,
not a fixed building. The parts library is ``framing.parts(recipe)``:
every block usable in a frame, whichever family wrote it.
"""

from . import presets


class Example:
    def __init__(self, key, title, about, source, make, bays, values=None):
        self.key = key
        self.title = title
        self.about = about
        self.source = source
        self._make = make
        self.bays = bays
        self.values = dict(values or {})

    def recipe(self, bays=None):
        r = self._make(self.bays if bays is None else int(bays))
        r.label = self.title
        return r


def _cruck_hall(bays):
    """Closed trusses at the gables, open arch-braced trusses between."""
    r = presets.cruck_frame(bays, braces="Curved")
    for i in range(1, bays):
        r.lines[i] = {"bent": "CruckTruss", "plates": "Spurs", "arch": "Curved"}
    return r


def _cruck_box_gables(bays):
    """Timber-framed gables: a box frame bent with principal rafters on
    each end line, cruck trusses between."""
    r = presets.cruck_frame(bays, braces="Curved")
    for i in (0, bays):
        r.lines[i] = {"bent": "BoxBent", "truss": "Principal rafters"}
    return r


def _cruck_gables_box_hall(bays):
    """Crucks at the gables, tie-beam trusses between."""
    r = presets.cruck_frame(bays, braces="Curved")
    for i in range(1, bays):
        r.lines[i] = {"bent": "BoxBent", "truss": "Principal rafters"}
    return r


EXAMPLES = [
    Example("box", "Box frame",
            "UK green oak box frame: jowl posts, wall plates and tie beams with English "
            "tying joints, braces, sills.", "TRADA, Green oak in construction",
            lambda b: presets.box_frame(b), 1),
    Example("box-king", "Box frame with king post trusses",
            "Box frame with curved braces and a king post truss roof: purlins, ridge, "
            "common rafters and wind braces.", "TRADA; Hodgson",
            lambda b: presets.box_frame(b, "Curved", True, "King post trusses"), 2),
    Example("cruck", "Cruck house",
            "Full crucks with a crossed apex, tie beams carrying the wall plates, "
            "trenched purlins, wind braces and common rafters.", "Alcock; Charles",
            lambda b: presets.cruck_frame(b), 2),
    Example("cruck-hall", "Cruck hall with an open truss",
            "Closed trusses at the gables, open arch-braced trusses in the hall (plates on "
            "spurs).", "Charles in Alcock p26; Sobon, Hand Hewn p70", _cruck_hall, 3),
    Example("cruck-box-gables", "Cruck house with timber-framed gables",
            "Cruck trusses inside, a box frame bent with principal rafters closing each "
            "end: posts, tie beam, the cruck roof's purlins and ridge on the principals.",
            "Alcock p97, end wall code T (tie-beam and principal rafters)",
            _cruck_box_gables, 2),
    Example("cruck-gables-box-hall", "Cruck gables, tie-beam trusses between",
            "Cruck trusses at the ends, box frame bents with principal rafters between.",
            "Alcock p73 (Surrey: crucks only at the gable, central trusses of tie-beam "
            "type); p75 (cruck houses with box-frame trusses)",
            _cruck_gables_box_hall, 3),
    Example("aframe", "A-frame cabin",
            "Couples of rafters that are roof and wall at once, an equilateral triangle "
            "16 ft on every side, 7 ft apart: feet tenoned into floor ties cogged over the "
            "sills, a bridle at the apex, collars at loft height, purlins trenched into "
            "the backs.",
            "Lantz 2010 (USDA Forest Service plan 29L, p49); Rahn, The Modern A-Frame "
            "(Reemelin, 7 ft); Mulfinger, Back to the Cabin p89",
            lambda b: presets.a_frame(b), 3),
    Example("aframe-ridge", "A-frame with a ridge beam",
            "The A-frame with the rafters halved past each other at the apex and a ridge "
            "seated in the crossing, three purlins a side.",
            "as the A-frame cabin; apex and ridge chosen",
            lambda b: presets.a_frame(b, "Halved, ridge", 3), 3),
    Example("dutch", "New World Dutch barn",
            "H-bents with anchorbeams and tusk tenons, purlin plates, side walls of posts "
            "and studs, rafters.", "Sobon, Historic American Timber Joinery",
            lambda b: presets.dutch_barn(b), 4),
]

BY_KEY = {e.key: e for e in EXAMPLES}
