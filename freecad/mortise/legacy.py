"""Keep the geometry of documents saved by older Mortise versions.

Every Member, Joint and Timber builds its shape from its own properties
(architecture A3), so an old document rebuilds identically as long as

1. a property added later gets, on restore, a value that reproduces what
   the old code did without it, and
2. an "auto" value (0 or "Auto") still means what it meant: the tradition
   rules behind it and the joint geometry code do not change.

The FreeCAD objects call :func:`updates` in ``onDocumentRestored`` after
adding any missing properties with their defaults and before anything is
recomputed; it returns the property values that keep the old geometry.

A document is dated two ways (the pattern of FreeCAD-PaperFold's
``core/legacy.py``):

- a property that a step introduced and that is absent from the restored
  object (only for steps that predate the format number), and
- the hidden integer :data:`FORMAT_PROP` (absent means 0): later steps are
  keyed by the format that introduced them and apply to objects saved with
  a lower one.

Steps so far:

- ``Tradition`` absent (files before step 3, commit 4012e47): the auto
  values were the step 2 ones, so the joint gets the placeholder
  tradition, and a ``DrawboreOffset`` of 0 meant "no drawbore" then (now
  it means auto), so such a joint becomes ``PlainPinned``.
- Format 1 (2026-11-29, old-file audit): no change. Documents saved by
  eight commits from step 3 to the frame report (tests/fixtures/legacy/)
  rebuild with every timber's volume, bounding box and centre of mass
  equal (tests/fc_legacy_test.py), so no step was needed; the number marks
  where later steps start.
- Format 2 (2026-12-09, cruck frames, step 4 piece 18): the half lap
  takes pegs (``Pegs``, ``PegDiameter``). ``Pegs`` is shared by every
  joint type, so a half lap in an older file that was switched from a
  pegged mortise and tenon still holds that count, hidden, and would
  suddenly get pegs: such a half lap gets ``Pegs`` 0. Nothing else
  changed: ``lap_peg_diameter`` is a new tradition rule only half laps
  with pegs ask for.
- 3 (piece 29): tusk tenons take pins (``Pegs``); a tusk tenon saved
  before it with a hidden nonzero ``Pegs`` (left by a type switch) gets 0.

Rule for future changes: a new Member or Joint property whose default
changes the geometry of an object saved without it, a changed meaning of
an auto value, or a changed tradition rule needs a step here keyed by a new
FORMAT, plus fixtures from the commit before it (tests/fixtures/
make_legacy.sh). ``tests/test_legacy.py`` keeps snapshots of the joint
properties and of every tradition rule's value and fails when one changes,
as a reminder.

Pure Python (no FreeCAD import).
"""

from __future__ import annotations

#: Hidden integer property on Members, Joints and Timbers.
FORMAT_PROP = "MortiseFormat"
#: The current format (see the module docstring for what each one means).
FORMAT = 3

#: Placeholder tradition name (traditions.LEGACY), kept here as a literal
#: so a later rename of the tradition does not change what old files get.
STEP2_TRADITION = "Placeholder (step 2)"


def _before_traditions(get):
    out = {"Tradition": STEP2_TRADITION}
    if float(get("DrawboreOffset")) == 0.0:
        out["PlainPinned"] = True
    return out


#: (object kind, property whose absence dates the object or the format
#: number that introduced the step, function(get) -> {property: value},
#: note). ``get(name)`` returns a property's current value (lengths as
#: floats) after the missing properties were added with their defaults.
def _before_lap_pegs(get):
    if get("JointType") == "HalfLap" and int(get("Pegs")) != 0:
        return {"Pegs": 0}
    return {}


def _before_tusk_pins(get):
    if get("JointType") == "TuskTenon" and int(get("Pegs")) != 0:
        return {"Pegs": 0}
    return {}


STEPS = (
    ("Joint", "Tradition", _before_traditions,
     "before step 3: step 2 auto values, DrawboreOffset 0 meant no drawbore"),
    ("Joint", 2, _before_lap_pegs,
     "before piece 18: half laps had no pegs; a hidden Pegs count left from "
     "another type is cleared"),
    ("Joint", 3, _before_tusk_pins,
     "before piece 29: tusk tenons had no pins; a hidden Pegs count left from "
     "another type is cleared"),
)


def updates(kind, absent, fmt, get):
    """Property values that keep an old object's geometry.

    kind    "Member", "Joint" or "Timber"
    absent  names of the properties the restored object did not have
    fmt     its stored FORMAT_PROP (0 when absent)
    get     callable(name) -> current value
    """
    out = {}
    for k, key, fn, _note in STEPS:
        if k != kind:
            continue
        if isinstance(key, int):
            applies = fmt < key
        else:
            applies = key in absent
        if applies:
            out.update(fn(lambda n: out[n] if n in out else get(n)))
    return out
