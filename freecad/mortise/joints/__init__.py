"""Joint type registry. Order is the order the GUI lists them in, and
the first type that fits a connection is the default the command picks."""

from .base import PROP, PROPS, JointResult, JointType  # noqa: F401
from .birdsmouth import Birdsmouth
from .brace_tenon import BraceTenon
from .bridle_scarf import BridleScarf
from .compound_brace import CompoundBrace
from .half_lap import HalfLap
from .halved_scarf import HalvedScarf
from .mortise_tenon import MortiseTenon
from .notched_lap import NotchedLap
from .scarf import Scarf
from .tie_lap import Cog, LappedDovetail
from .trench import Trench
from .tusk_tenon import TuskTenon

# step 3 types are appended, so the step 2 order (and defaults) stay
TYPES = (MortiseTenon(), TuskTenon(), HalfLap(), Scarf(), BraceTenon(), HalvedScarf(),
         Cog(), LappedDovetail(), BridleScarf(), NotchedLap(), CompoundBrace(),
         Birdsmouth(), Trench())
BY_NAME = {t.NAME: t for t in TYPES}
DEFAULT = TYPES[0].NAME


def names():
    return [t.NAME for t in TYPES]


def get(name):
    try:
        return BY_NAME[name]
    except KeyError:
        raise ValueError("unknown joint type %r" % name) from None


def for_kind(kind):
    """[(type, "ok" | "swap")] for the types that can join a pair of this
    connection kind."""
    out = []
    for t in TYPES:
        how = t.accepts(kind)
        if how:
            out.append((t, how))
    return out


def defaults():
    """Parameter dict with every property's default (what a fresh Joint
    holds), for scripting and tests without FreeCAD."""
    out = {}
    for p in PROPS:
        if p.default is not None:
            out[p.name] = p.default
        elif p.kind == "enum":
            out[p.name] = p.enum[0]
        elif p.kind == "bool":
            out[p.name] = False
        elif p.kind == "int":
            out[p.name] = 0
        else:
            out[p.name] = 0.0
    return out


def layout(type_name, a, b, **params):
    """Pure entry point: lay out a joint of the named type between member
    frames a and b. params: property names, missing ones take defaults."""
    from .. import core
    p = defaults()
    unknown = set(params) - set(p)
    if unknown:
        raise ValueError("unknown joint parameters: %s" % ", ".join(sorted(unknown)))
    p.update(params)
    return get(type_name).layout(a, b, p, core.connect(a, b))
