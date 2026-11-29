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
        leg0, (section, centre, axis, angle), leg1 = body.parts()
        pts += list(leg0.vertices) + list(leg1.vertices)
        for p in section:
            for k in range(0, 33):
                pts.append(centre + (p - centre).rotated(axis, math.degrees(angle) * k / 32))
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
    pts = []
    body = plan.body
    if isinstance(body, core.CurvedBody):
        leg0, (section, centre, axis, angle), leg1 = body.parts()
        pts += list(leg0.vertices) + list(leg1.vertices)
        # the arc's extreme across the chord is at mid length (k = 16), by
        # symmetry, so these samples catch it exactly
        for p in section:
            for k in range(0, 33):
                pts.append(centre + (p - centre).rotated(axis, math.degrees(angle) * k / 32))
    else:
        pts += list(body.vertices)
    for s in list(plan.extras) + list(plan.tenons):
        pts += list(_verts(s))
    loc = [frame.to_local(p) for p in pts]
    ext = [max(v[i] for v in loc) - min(v[i] for v in loc) for i in range(3)]
    return tuple(ext)


def _loose_kind(s):
    return "Peg" if isinstance(s, core.Cyl) else "Wedge"


def _span(s):
    v = _verts(s)
    return max((p - q).length for p in v for q in v)


def rows(timbers, joint_results):
    """timbers: [(name, frame, plan, [joint names], volume_m3 or None)].
    joint_results: [(joint name, JointResult)]. Returns a list of dicts
    keyed by COLUMNS."""
    out = []
    stock = {}
    for name, frame, plan, jnames, vol in timbers:
        L, W, H = stock_extents(frame, plan)
        notes = []
        if frame.jowl is not None:
            notes.append("jowl %.0f at the %s" % (frame.jowl.size,
                                                  "head" if frame.jowl.at_end else "foot"))
        cv = frame.curve
        if cv is not None and cv.kind == core.ARCHED_AXIS:
            notes.append("curved stock, rise %.0f, axis %.0f; blank %.0f x %.0f"
                         % (cv.rise, core.arc_of(frame).axis_length(), W, H))
        elif cv is not None and cv.kind == core.ARCHED_SOFFIT:
            notes.append("soffit arched %.0f deep" % cv.rise)
        sec = "%.0f x %.0f" % (frame.width, frame.height)
        out.append({"Kind": "Timber", "Name": name, "Section (mm)": sec,
                    "Width (mm)": round(frame.width, 1), "Height (mm)": round(frame.height, 1),
                    "Length (mm)": round(L, 1), "Count": 1, "Diameter (mm)": "",
                    "Joints": "; ".join(jnames), "Notes": "; ".join(notes),
                    "Volume (m3)": round(vol, 6) if vol is not None else ""})
        key = (sec, "curved" if cv is not None and cv.kind == core.ARCHED_AXIS else "")
        n, tot = stock.get(key, (0, 0.0))
        stock[key] = (n + 1, tot + L)
    pegs = {}
    for jname, res in joint_results:
        by = {}
        for s in res.loose:
            kind = _loose_kind(s)
            if kind == "Peg":
                k = ("Peg", round(2 * s.radius, 1), round(s.length, 0))
            else:
                k = ("Wedge", None, round(_span(s), 0))
            by[k] = by.get(k, 0) + 1
        for (kind, d, length), n in sorted(by.items(), key=lambda kv: str(kv[0])):
            out.append({"Kind": kind, "Name": jname, "Section (mm)": "",
                        "Width (mm)": "", "Height (mm)": "", "Length (mm)": length,
                        "Count": n, "Diameter (mm)": d if d is not None else "",
                        "Joints": res.type_name,
                        "Notes": "finished length through the timbers" if kind == "Peg"
                        else "longest edge", "Volume (m3)": ""})
            if kind == "Peg":
                c, tl = pegs.get(d, (0, 0.0))
                pegs[d] = (c + n, tl + n * length)
    for d in sorted(pegs):
        c, tl = pegs[d]
        out.append({"Kind": "Total pegs", "Name": "%.0f mm pegs" % d, "Section (mm)": "",
                    "Width (mm)": "", "Height (mm)": "", "Length (mm)": round(tl, 0),
                    "Count": c, "Diameter (mm)": d, "Joints": "", "Notes": "total length",
                    "Volume (m3)": ""})
    for (sec, curved), (n, tot) in sorted(stock.items()):
        out.append({"Kind": "Total stock", "Name": sec + (" curved" if curved else ""),
                    "Section (mm)": sec, "Width (mm)": "", "Height (mm)": "",
                    "Length (mm)": round(tot, 0), "Count": n, "Diameter (mm)": "",
                    "Joints": "", "Notes": "total length", "Volume (m3)": ""})
    vols = [t[4] for t in timbers if t[4] is not None]
    if vols:
        out.append({"Kind": "Total volume", "Name": "all timbers", "Section (mm)": "",
                    "Width (mm)": "", "Height (mm)": "", "Length (mm)": "",
                    "Count": len(vols), "Diameter (mm)": "", "Joints": "",
                    "Notes": "machined volume", "Volume (m3)": round(sum(vols), 6)})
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
