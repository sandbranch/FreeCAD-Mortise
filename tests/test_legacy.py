"""Old-file migration steps (freecad/mortise/legacy.py) and the reminder
snapshots: a change to a joint property's default or to any tradition
rule's value fails here, so whoever changes it decides whether old files
need a legacy step (a new FORMAT) and fixtures from the commit before.

After such a deliberate change: ``python3 tests/test_legacy.py --update``
rewrites tests/fixtures/legacy/snapshot.json.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from freecad.mortise import joints, legacy, traditions  # noqa: E402

SNAP = os.path.join(ROOT, "tests", "fixtures", "legacy", "snapshot.json")

# one context with every key a rule may ask for (traditions.py docstring)
CONTEXT = dict(width=150.0, height=220.0, thickness=38.0, available=120.0,
               clearance=12.0, diameter=19.0, depth=200.0, length=800.0, half=100.0,
               plane="Width", tie_width=200.0, tenon_width=150.0, post_width=200.0,
               plate_width=200.0, footprint=300.0)


def _value(v):
    if isinstance(v, float):
        return round(v, 9)
    if isinstance(v, (list, tuple)):
        return [_value(x) for x in v]
    return v


def snapshot():
    props = {p.name: {"kind": p.kind, "default": _value(p.default),
                      "enum": list(p.enum) if p.enum else None}
             for p in joints.PROPS}
    rules = {}
    for name in traditions.NAMES:
        t = traditions.get(name)
        vals = {}
        for key in t.keys():
            try:
                vals[key] = _value(t.get(key, **CONTEXT))
            except Exception as e:  # a rule that needs another context
                vals[key] = "raises %s" % type(e).__name__
            if not isinstance(vals[key], (int, float, str, list, type(None), bool)):
                vals[key] = repr(vals[key])
        rules[name] = vals
    return {"format": legacy.FORMAT, "joint_props": props, "rules": rules}


def test_before_traditions_step():
    vals = {"DrawboreOffset": 0.0, "Tradition": "TRADA green oak (UK)"}
    up = legacy.updates("Joint", {"Tradition", "PlainPinned"}, 0, vals.get)
    assert up == {"Tradition": traditions.LEGACY, "PlainPinned": True}
    vals["DrawboreOffset"] = 3.175
    up = legacy.updates("Joint", {"Tradition", "PlainPinned"}, 0, vals.get)
    assert up == {"Tradition": traditions.LEGACY}


def test_current_objects_untouched():
    vals = {"DrawboreOffset": 0.0}
    assert legacy.updates("Joint", set(), legacy.FORMAT, vals.get) == {}
    assert legacy.updates("Joint", {"SomeNewProp"}, legacy.FORMAT, vals.get) == {}
    assert legacy.updates("Member", {"Curve"}, 0, vals.get) == {}


def test_step2_tradition_name_is_current():
    assert legacy.STEP2_TRADITION == traditions.LEGACY


def test_snapshot_unchanged():
    want = json.load(open(SNAP))
    got = json.loads(json.dumps(snapshot()))
    for section in ("joint_props", "rules"):
        changed = sorted(k for k in set(want[section]) | set(got[section])
                         if want[section].get(k) != got[section].get(k))
        assert not changed, (
            "%s changed: %s. Old documents rebuild with these values: decide "
            "whether freecad/mortise/legacy.py needs a step (new FORMAT) and "
            "fixtures (tests/fixtures/make_legacy.sh), then run "
            "python3 tests/test_legacy.py --update" % (section, changed))
    assert want["format"] == legacy.FORMAT, "FORMAT changed: update the snapshot"


if __name__ == "__main__" and "--update" in sys.argv:
    with open(SNAP, "w") as fh:
        json.dump(snapshot(), fh, indent=1, sort_keys=True)
    print("wrote", SNAP)


def test_lap_pegs_step():
    """Format 2: an old half lap holding a hidden peg count from another
    type gets none; other joints and newer files are left alone."""
    vals = {"JointType": "HalfLap", "Pegs": 2, "DrawboreOffset": 3.0}
    get = vals.__getitem__
    assert legacy.updates("Joint", set(), 1, get) == {"Pegs": 0}
    assert legacy.updates("Joint", set(), 2, get) == {}
    vals["JointType"] = "MortiseTenon"
    assert legacy.updates("Joint", set(), 1, get) == {}
