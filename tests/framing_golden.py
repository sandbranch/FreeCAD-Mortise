"""Golden output of the box frame, cruck and Dutch barn generators, kept
while they move onto the frame system (freecad/mortise/framing): every
variant's members, joints and tying joints, or its refusal, as a hash of a
canonical JSON dump.

  python3 tests/framing_golden.py --update   # write tests/fixtures/framing_golden.json
  python3 tests/framing_golden.py VARIANT    # print one variant's dump
"""
import hashlib
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from freecad.mortise import crucks, dutch_barn, frames  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
GOLDEN = os.path.join(HERE, "fixtures", "framing_golden.json")

BOX_VALUES = (None, {"MaxPieceLength": 4000.0}, {"BayLength": 4200.0, "RafterSpacing": 500.0},
              {"TieHeight": 180.0, "WallBraceReach": 600.0})
CRUCK_VALUES = (None, {"BayLength": 4200.0, "MaxPieceLength": 5000.0},
                {"ApexHeight": 7000.0})
DUTCH_VALUES = (None, {"BayLength": 3500.0, "StudSpacing": 1000.0},
                {"Width": 15000.0, "RafterSpacing": 800.0})


def variants():
    for bays, br, sills, roof, stub, vi in itertools.product(
            (1, 2, 3), frames.BRACES, (True, False), frames.ROOFS, (False, True),
            range(len(BOX_VALUES))):
        if vi and (bays != 2 or stub):
            continue
        yield ("box|%d|%s|%s|%s|%s|%d" % (bays, br, sills, roof, stub, vi),
               lambda bays=bays, br=br, sills=sills, roof=roof, stub=stub, vi=vi:
               frames.box_frame(bays, br, sills, roof, BOX_VALUES[vi], stub=stub))
    for (bays, ck, apex, plates, br, roof, sills, arch, vi) in itertools.product(
            (1, 2), crucks.CRUCKS, crucks.APEXES, crucks.PLATES, crucks.BRACES,
            crucks.ROOFS, (True, False), crucks.ARCHES, range(len(CRUCK_VALUES))):
        if vi and (bays != 2 or br != "Curved" or roof != "Common rafters"):
            continue
        yield ("cruck|%d|%s|%s|%s|%s|%s|%s|%s|%d" % (bays, ck, apex, plates, br, roof, sills,
                                                   arch, vi),
               lambda a=(bays, ck, apex, plates, br, roof, CRUCK_VALUES[vi], sills, arch):
               crucks.cruck_frame(*a))
    for bays, sills, vi in itertools.product((1, 2, 3, 4, 5), (True, False),
                                             range(len(DUTCH_VALUES))):
        yield ("dutch|%d|%s|%d" % (bays, sills, vi),
               lambda bays=bays, sills=sills, vi=vi:
               dutch_barn.dutch_barn(bays, DUTCH_VALUES[vi], sills))


def _plain(v):
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    if isinstance(v, dict):
        return {k: _plain(v[k]) for k in sorted(v)}
    if isinstance(v, float):
        return repr(v)
    return v


def dump(fn):
    try:
        ms, js, ts = fn()
    except ValueError as e:
        return {"refused": str(e)}
    return {
        "members": sorted([_plain([m.name, m.start, m.end, m.width, m.height, m.roll,
                                   m.jowl, m.curve, m.role]) for m in ms],
                          key=lambda r: r[0]),
        "joints": sorted([_plain([j.name, j.a, j.b, j.params]) for j in js],
                         key=lambda r: r[0]),
        "tyings": sorted([[t.name, t.post, t.plate, t.tie] for t in ts]),
    }


def digest(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


def current():
    out = {}
    for name, fn in variants():
        d = dump(fn)
        out[name] = {"hash": digest(d), "members": len(d.get("members", [])),
                     "joints": len(d.get("joints", [])),
                     "refused": d.get("refused")}
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--update"]:
        cur = current()
        with open(GOLDEN, "w") as f:
            json.dump(cur, f, indent=0, sort_keys=True)
        print("wrote %d variants, %d refused" % (len(cur),
                                                 sum(1 for v in cur.values() if v["refused"])))
    elif sys.argv[1:]:
        for name, fn in variants():
            if name == sys.argv[1]:
                print(json.dumps(dump(fn), indent=1, sort_keys=True))
