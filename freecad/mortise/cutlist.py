"""Cut list / bill of materials (pure Python, no FreeCAD import).

From each timber's member frame and machining plan (``core.plan_cuts``)
and the joints acting on it, this lists:

- one line per timber: section, stock length *including* its tenons, laps
  and scarf blades (the extent of everything added to the body along the
  member's axis), the jowl or curve it needs, the joints on it;
- one line per joint that has pegs: peg diameter, finished length (the
  hole's length through the timbers) and count; a line per wedge;
- totals: pegs per diameter (count and total length), stock per section
  (count and total length), timber volume.

Lengths are finished sizes from the model; a framer adds trimming
allowance (pegs are driven long and cut off, green oak is ordered over
length). Stock for a curved (arched axis) brace is given as the blank it
is cut from: length along the chord and the depth including the bow.
"""

import math

from . import core

COLUMNS = ("Kind", "Name", "Section (mm)", "Width (mm)", "Height (mm)",
           "Length (mm)", "Count", "Diameter (mm)", "Joints", "Notes", "Volume (m3)")


def _verts(s):
    if isinstance(s, core.Cyl):
        s = s.hull()
    return s.vertices


def stock_bounds(frame, plan):
    """((x0, x1), (y0, y1), (z0, z1)) of the stock along the member frame
    (see stock_extents)."""
    loc = [frame.to_local(p) for p in _stock_points(plan)]
    return tuple((min(v[i] for v in loc), max(v[i] for v in loc)) for i in range(3))


def _stock_points(plan):
    pts = []
    body = plan.body
    if isinstance(body, core.CurvedBody):
        leg0, _arc, leg1 = body.parts()
        f = body.frame
        pts += list(leg0.vertices) + list(leg1.vertices)
        # samples plus the exact extremes along the chord frame's axes, so
        # a box taken in that frame is exact for any bend
        pts += body.arc_points((f.x, f.y, f.z))
    else:
        pts += list(body.vertices)
    for s in list(plan.extras) + list(plan.tenons):
        pts += list(_verts(s))
    return pts


def stock_extents(frame, plan):
    """(length, width, height) of the stock a timber is cut from, along
    its member frame (chord frame for a curved member): the body, jowl and
    every added solid (tenons, laps, blades). Exact for these convex
    solids, curved bodies included."""
    loc = [frame.to_local(p) for p in _stock_points(plan)]
    ext = [max(v[i] for v in loc) - min(v[i] for v in loc) for i in range(3)]
    return tuple(ext)


def _loose_kind(s):
    if isinstance(s, core.Cyl):
        return "Peg"
    if isinstance(s, core.Spline):
        return "Spline"
    return "Pin" if isinstance(s, core.SquarePin) else "Wedge"


def _span(s):
    v = _verts(s)
    return max((p - q).length for p in v for q in v)


#: saw kerf between the two blades of a cruck pair sawn from one tree
#: (chosen; Charles in Alcock 1981 p26 and Law p4: pairs split from one
#: tree, no kerf given)
TREE_KERF = 5.0


def rows(timbers, joint_results, trees=None, kerf=TREE_KERF, marks=None):
    """timbers: [(name, frame, plan, [joint names], volume_m3 or None)].
    joint_results: [(joint name, JointResult)]. trees: optional {timber
    name: tree mark} of cruck blades sawn in pairs from one tree. marks:
    optional {timber name: grid mark} (gridmarks.py). Returns a list of
    dicts keyed by COLUMNS."""
    out = []
    stock = {}
    blanks = {}
    for name, frame, plan, jnames, vol in timbers:
        L, W, H = stock_extents(frame, plan)
        blanks[name] = (L, W, H, vol, frame)
        notes = []
        if marks and marks.get(name):
            notes.append("grid mark %s" % marks[name])
        if frame.jowl is not None:
            notes.append("jowl %.0f at the %s" % (frame.jowl.size,
                                                  "head" if frame.jowl.at_end else "foot"))
        cv = frame.curve
        if cv is not None and cv.kind == core.ARCHED_AXIS:
            notes.append("curved stock, rise %.0f, axis %.0f; blank %.0f x %.0f"
                         % (cv.rise, core.arc_of(frame).axis_length(), W, H))
        elif cv is not None and cv.kind == core.CRUCK:
            b = core.bend_of(frame)
            notes.append("cruck blade, elbow %.0f off the chord, bend %.1f deg at "
                         "radius %.0f, axis %.0f%s; blank %.0f x %.0f"
                         % (cv.rise, math.degrees(b.angle), b.radius, b.axis_length(),
                            ", tapered to %.0f at the head" % cv.head if cv.head > 0
                            else "", W, H))
        elif cv is not None and cv.kind == core.ARCHED_SOFFIT:
            notes.append("soffit arched %.0f deep" % cv.rise)
        sec = "%.0f x %.0f" % (frame.width, frame.height)
        out.append({"Kind": "Timber", "Name": name, "Section (mm)": sec,
                    "Width (mm)": round(frame.width, 1), "Height (mm)": round(frame.height, 1),
                    "Length (mm)": round(L, 1), "Count": 1, "Diameter (mm)": "",
                    "Joints": "; ".join(jnames), "Notes": "; ".join(notes),
                    "Volume (m3)": round(vol, 6) if vol is not None else ""})
        key = (sec, "curved" if core.is_bent(frame) else "")
        n, tot = stock.get(key, (0, 0.0))
        stock[key] = (n + 1, tot + L)
    pegs = {}
    for jname, res in joint_results:
        by = {}
        for s in res.loose:
            kind = _loose_kind(s)
            if kind == "Peg":
                k = ("Peg", round(2 * s.radius, 1), round(s.length, 0))
            elif kind in ("Pin", "Spline"):
                k = (kind, round(s.size, 1), round(s.length, 0))
            else:
                k = ("Wedge", None, round(_span(s), 0))
            by[k] = by.get(k, 0) + 1
        for (kind, d, length), n in sorted(by.items(), key=lambda kv: str(kv[0])):
            out.append({"Kind": kind, "Name": jname,
                        "Section (mm)": "%.0f x %.0f square" % (d, d)
                        if kind in ("Pin", "Spline") else "",
                        "Width (mm)": "", "Height (mm)": "", "Length (mm)": length,
                        "Count": n, "Diameter (mm)": d if d is not None else "",
                        "Joints": res.type_name,
                        "Notes": "finished length through the timbers"
                        if kind in ("Peg", "Pin") else "across the members"
                        if kind == "Spline" else "longest edge", "Volume (m3)": ""})
            if kind in ("Peg", "Pin", "Spline"):
                c, tl = pegs.get((kind, d), (0, 0.0))
                pegs[(kind, d)] = (c + n, tl + n * length)
    for kind, d in sorted(pegs):
        c, tl = pegs[(kind, d)]
        out.append({"Kind": {"Peg": "Total pegs", "Pin": "Total pins",
                             "Spline": "Total splines"}[kind],
                    "Name": "%.0f mm pegs" % d if kind == "Peg"
                    else "%.0f mm square %s" % (d, "pins" if kind == "Pin" else "splines"),
                    "Section (mm)": "",
                    "Width (mm)": "", "Height (mm)": "", "Length (mm)": round(tl, 0),
                    "Count": c, "Diameter (mm)": d, "Joints": "", "Notes": "total length",
                    "Volume (m3)": ""})
    for (sec, curved), (n, tot) in sorted(stock.items()):
        out.append({"Kind": "Total stock", "Name": sec + (" curved" if curved else ""),
                    "Section (mm)": sec, "Width (mm)": "", "Height (mm)": "",
                    "Length (mm)": round(tot, 0), "Count": n, "Diameter (mm)": "",
                    "Joints": "", "Notes": "total length", "Volume (m3)": ""})
    out += tree_rows(blanks, trees or {}, kerf)
    if blanks:
        longest = max(b[0] for b in blanks.values())
        name = max(blanks, key=lambda n: blanks[n][0])
        out.append({"Kind": "Total storage", "Name": "stickered pile",
                    "Section (mm)": "", "Width (mm)": "", "Height (mm)": "",
                    "Length (mm)": round(longest, 0), "Count": stickers(longest),
                    "Diameter (mm)": "", "Joints": name,
                    "Notes": "stickers per layer under the longest timber: uniform, in "
                             "line, every 5 ft (%.0f mm); ends sealed, pile off the "
                             "ground, covered but ventilated (Mitchell p44)" % STICKER,
                    "Volume (m3)": ""})
    vols = [t[4] for t in timbers if t[4] is not None]
    if vols:
        out.append({"Kind": "Total volume", "Name": "all timbers", "Section (mm)": "",
                    "Width (mm)": "", "Height (mm)": "", "Length (mm)": "",
                    "Count": len(vols), "Diameter (mm)": "", "Joints": "",
                    "Notes": "machined volume", "Volume (m3)": round(sum(vols), 6)})
    return out


STICKER = 5 * 12 * core.INCH     # Mitchell p44: stickers every 5 ft


def stickers(length, spacing=STICKER):
    """Stickers under one timber of this length laid in a stickered pile:
    one at each end and no more than ``spacing`` apart."""
    return int(math.ceil(length / spacing - 1e-9)) + 1


def tree_rows(blanks, trees, kerf=TREE_KERF):
    """One "Tree" line per tree mark: the log a pair of cruck blades is
    sawn from, halved through the plane of the bend (the blades' thickness
    side by side, a kerf between), as long and as deep as the longer and
    deeper blank. The pair must be mirror halves: equal blanks and machined
    volumes (to 0.5 mm and 1e-6 m3), else the note says how they differ."""
    by = {}
    for name, mark in trees.items():
        if mark and name in blanks:
            by.setdefault(mark, []).append(name)
    out = []
    for mark in sorted(by):
        names = sorted(by[mark])
        bl = [blanks[n] for n in names]
        L = max(b[0] for b in bl)
        H = max(b[2] for b in bl)
        W = sum(b[1] for b in bl) + kerf * (len(bl) - 1)
        notes = ["%d blades sawn from one tree, kerf %.0f" % (len(bl), kerf)]
        if len(bl) == 2:
            a, b = bl
            same = all(abs(a[i] - b[i]) <= 0.5 for i in range(3)) and (
                a[3] is None or b[3] is None or abs(a[3] - b[3]) <= 1e-6)
            notes.append("mirror halves" if same else
                         "NOT mirror halves: blanks %.0f x %.0f x %.0f and %.0f x %.0f x "
                         "%.0f" % (a[0], a[1], a[2], b[0], b[1], b[2]))
        elif len(bl) != 2:
            notes.append("a tree gives two blades; %d share this mark" % len(bl))
        out.append({"Kind": "Tree", "Name": mark, "Section (mm)": "%.0f x %.0f" % (W, H),
                    "Width (mm)": round(W, 1), "Height (mm)": round(H, 1),
                    "Length (mm)": round(L, 1), "Count": 1, "Diameter (mm)": "",
                    "Joints": "; ".join(names), "Notes": "; ".join(notes),
                    "Volume (m3)": ""})
    return out


def peg_counts(table):
    """{diameter: count} from the total rows."""
    return {r["Diameter (mm)"]: r["Count"] for r in table if r["Kind"] == "Total pegs"}


def to_csv(table, fh):
    import csv
    w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    for r in table:
        w.writerow(r)
