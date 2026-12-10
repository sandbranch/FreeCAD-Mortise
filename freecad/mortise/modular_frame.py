"""Modular post and beam frame generator (pure Python, no FreeCAD import)
after James Mitchell, The Craft of Modular Post & Beam (Hartley & Marks
1997): the grid plan of Fig 6-15 (pp86-88), the joinery layout of Fig 6-19
(p90) and the assembly of Fig 7-9 (pp109-113). Printed pages; sources and
what is chosen: docs/modular-sources.md.

``modular_frame(nx, ny, values)`` returns members and joints like the
other generators: every coordinate and size an expression in ``PARAMS``,
bound to the FrameParams sheet by ``features.make_modular_frame``.

Layout (Fig 6-15): a grid of ``Module`` squares, ``nx`` along x (east,
numbered lines 1, 2, 3 ... from the west) and ``ny`` along y (north,
lettered lines A, B, C ... from the south); z up from the sill top (the
floor). Centre to centre throughout (p86: the infill sits between the
posts, so the layout runs from centrelines, not faces). Posts stand on
the perimeter grid crossings and, on each tie line (the middle numbered
line by default, Fig 6-15's line 3), inside the building under the tie.

Joints (every one recording the Mitchell tradition, ``TRADITION``):
- posts into the plates and sills: full mortise and tenon, W/3 thick, the
  post's full depth wide along the beam, 4 in. long (Fig 6-3, p118), two
  5/8 in. pegs (Fig 6-3, p110);
- where two beams meet over a post (corners, the tie over a wall post):
  the post tenon reduced to a peg tenon D/3 x W/3 (Fig 6-4a, pp87-88):
  2 1/2 in. long with one peg at a corner, where it stays in the half of
  the lap on its side (the long wall beam: below at the plates, above at
  the sills); 1 1/2 in. and unpegged under a tie, under the dovetail
  housing (lengths chosen; the book gives none);
- corners of plates and sills: half laps (Fig 6-4a; Fig 6-19 has a half
  lap at A5 and a corner dovetail at A1, which is not built);
- tie beams: housed dovetails into the plates, tops flush (Figs 6-7,
  6-19, 13-12);
- long plates and sills: bladed splined scarfs just past a post (Fig 6-8a,
  p90: a 46 ft beam is too long), ``MaxPieceLength`` (chosen, the book
  gives none);
- knee braces at 45 deg, let into the inside faces with half lap
  dovetails after the frame is up (pp111-113, Fig 7-13), legs ``BraceLeg``
  from the inside corner (p111's example: 36 in.). No brace in a bay side
  that holds a scarf, none from a corner post along an end wall (it would
  meet the long wall brace's housing in the corner post), and a post
  braced from both sides gets laps reaching just short of its middle.

Not built: floors (joists, girders: ch. 13), the roof (ch. 12), the corner
dovetail, infill panels, anchors and foundations; posts on a tie line
inside the building stand on the subfloor (Fig 6-28) with no foot joint.
"""

from . import core, frames, gridmarks, traditions
from .frames import JointDef, MemberDef, _sum, p

TRADITION = traditions.MITCHELL.name
IN = core.INCH

PARAMS = (
    ("Module", 120 * IN, "grid module (pp86-87, Fig 6-15: 10 ft)"),
    ("PostSize", 7.5 * IN, "post section, square (p77: 8 x 8 nominal, 7 1/2 x 7 1/2 in.)"),
    ("BeamWidth", 7.5 * IN, "plate, sill and tie width (p77)"),
    ("BeamDepth", 7.5 * IN, "plate, sill and tie depth (p77)"),
    ("WallHeight", 96 * IN, "sill top to plate underside (p118: an 8 ft wall)"),
    ("PostTenon", 4 * IN, "full post tenon length (p118: 4 in. tenons)"),
    ("PegTenon", 2.5 * IN, "peg tenon length into a corner lap (chosen: the book gives "
                           "D/3 x W/3, no length; it stays in the lower half of the lap "
                           "and leaves 2 pegs' diameters of relish)"),
    ("TiePegTenon", 1.5 * IN, "peg tenon length under a tie's dovetail (chosen: D/4 is "
                              "left under the housing, Fig 6-7); unpegged, too short for "
                              "a peg's relish"),
    ("Peg", 0.625 * IN, "peg diameter (p110: 5/8 in. dowels)"),
    ("BraceWidth", 3.5 * IN, "knee brace thickness (chosen: 4 x 6 nominal; the book "
                             "gives no brace size)"),
    ("BraceDepth", 5.5 * IN, "knee brace depth (chosen)"),
    ("BraceLeg", 36 * IN, "knee brace leg along post and plate from their inside "
                          "corner (p111: 36 in. in the example)"),
    ("BraceSink", 1.75 * IN, "how far the brace is let into the faces (chosen: half "
                             "its thickness)"),
    ("MaxPieceLength", 288 * IN, "longest plate or sill piece before a scarf (chosen, "
                                 "24 ft; p90: a 46 ft beam is too long)"),
    ("ScarfGap", 2 * IN, "post face to the near end of a scarf (chosen)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def _scarf_offset(vals):
    """Scarf centre past a post axis: the post's half width, the gap, then
    half the splice (lap 2 1/2 D plus the two 45 deg ends, D / 2 each)."""
    d = vals["BeamDepth"]
    return vals["PostSize"] / 2 + vals["ScarfGap"] + (2.5 * d + d) / 2


def _scarf_expr():
    return _sum("%s / 2" % p("PostSize"), p("ScarfGap"), "1.75 * %s" % p("BeamDepth"))


def _splits(length, posts, vals):
    """Scarf positions along a beam from 0 to ``length`` over post
    positions ``posts`` (sorted): greedy, each piece within
    MaxPieceLength, each scarf just past a post. [(post index, centre)]."""
    mx = vals["MaxPieceLength"]
    off = _scarf_offset(vals)
    half = 1.75 * vals["BeamDepth"]
    w2 = vals["BeamWidth"] / 2
    out, start = [], -w2
    while length + w2 - start > mx + 1e-9:
        cands = [(i, x + off) for i, x in enumerate(posts)
                 if start + 2 * half < x + off < length - 2 * half]
        fits = [c for c in cands if c[1] + half - start <= mx + 1e-9]
        if not fits:
            fits = cands[:1]
            if not fits:
                break
        i, x = fits[-1]
        if out and x <= out[-1][1] + 1e-9:
            later = [c for c in cands if c[1] > out[-1][1] + 1e-9]
            if not later:
                break
            i, x = later[0]
        out.append((i, x))
        start = x - half
    return out


def tie_lines(nx):
    """Numbered lines (0 based) carrying a tie beam: the middle one when
    there is one (Fig 6-15: line 3 of 1-5)."""
    return [nx // 2] if nx >= 2 and nx % 2 == 0 else ([nx // 2] if nx >= 3 else [])


def modular_frame(nx=4, ny=3, values=None, sills=True, braces=True, ties=None):
    """Members and joints of a modular post and beam frame on an nx by ny
    grid. ``ties``: numbered lines (0 based) with a tie beam, default
    ``tie_lines(nx)``. Returns (members, joints, [])."""
    nx, ny = int(nx), int(ny)
    if nx < 1 or ny < 1:
        raise ValueError("a modular frame needs at least one module each way")
    vals = dict(DEFAULTS)
    vals.update(values or {})
    ties = tie_lines(nx) if ties is None else sorted(set(int(t) for t in ties))
    for t in ties:
        if not 0 < t < nx:
            raise ValueError("a tie line must lie inside the building (1..%d, got %d)"
                             % (nx - 1, t))
    _check(vals)
    M = p("Module")
    W, D, S = p("BeamWidth"), p("BeamDepth"), p("PostSize")
    H = p("WallHeight")

    def gx(i):
        return "%d * %s" % (i, M) if i else "0"

    z_plate = _sum(H, "%s / 2" % D)
    z_sill = "-%s / 2" % D
    members, joints = [], []

    def mt(**kw):
        d = {"JointType": "MortiseTenon", "Tradition": TRADITION}
        d.update(kw)
        return d

    # ------------------------------------------------------------ posts
    posts = {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            edge = i in (0, nx) or j in (0, ny)
            if not edge and i not in ties:
                continue
            nm = "Post" + gridmarks.letter(j) + str(i + 1)
            foot = z_sill if (sills and edge) else "0"
            members.append(MemberDef(nm, (gx(i), gx(j), foot), (gx(i), gx(j), z_plate),
                                     S, S, role="post"))
            posts[(i, j)] = nm

    # ----------------------------------------- plates and sills, in pieces
    beams = {}   # (level, line kind, index) -> [(name, lo, hi)] pieces along the line

    def lay_line(level, along, idx, n_posts, z):
        """A beam along x (along == "x", on lettered line idx) or y."""
        length = n_posts * vals["Module"]
        posts_at = [k * vals["Module"] for k in range(n_posts + 1)]
        cuts = _splits(length, posts_at, vals)
        line = gridmarks.letter(idx) if along == "x" else str(idx + 1)
        base = ("Plate" if level == "plate" else "Sill") + line
        ends = ["-%s / 2" % W] + [_sum(gx(k), _scarf_expr()) for k, _x in cuts] + \
               [_sum(gx(n_posts), "%s / 2" % W)]
        pieces = []
        for q in range(len(ends) - 1):
            nm = base if len(ends) == 2 else "%s_%d" % (base, q + 1)
            a, b = ends[q], ends[q + 1]
            if along == "x":
                s, e = (a, gx(idx), z), (b, gx(idx), z)
            else:
                s, e = (gx(idx), a, z), (gx(idx), b, z)
            members.append(MemberDef(nm, s, e, W, D, role="plate" if level == "plate"
                                     else "sill"))
            lo = -vals["BeamWidth"] / 2 if q == 0 else cuts[q - 1][1]
            hi = length + vals["BeamWidth"] / 2 if q == len(ends) - 2 else cuts[q][1]
            pieces.append((nm, lo, hi))
        for q, (k, _x) in enumerate(cuts):
            joints.append(JointDef("Scarf%s%d" % (base, q + 1), pieces[q][0],
                                   pieces[q + 1][0], {"JointType": "SplinedScarf",
                                                      "Tradition": TRADITION}))
        beams[(level, along, idx)] = pieces
        return cuts

    def piece_at(level, along, idx, pos):
        for nm, lo, hi in beams[(level, along, idx)]:
            if lo - 1e-6 <= pos <= hi + 1e-6:
                return nm
        raise ValueError("no piece at %.1f" % pos)

    scarfs_near = set()      # (level, along, idx, post k, side +1) bays a scarf sits in
    levels = [("plate", z_plate)] + ([("sill", z_sill)] if sills else [])
    for level, z in levels:
        for j in (0, ny):
            for k, _x in lay_line(level, "x", j, nx, z):
                scarfs_near.add((level, "x", j, k))
        for i in (0, nx):
            for k, _x in lay_line(level, "y", i, ny, z):
                scarfs_near.add((level, "y", i, k))

    # corners: half laps, the end wall beams over the long wall beams
    for level, _z in levels:
        for i in (0, nx):
            for j in (0, ny):
                a = piece_at(level, "y", i, j * vals["Module"])
                b = piece_at(level, "x", j, i * vals["Module"])
                joints.append(JointDef("Corner%s%s%d" % (level.title(), gridmarks.letter(j),
                                                         i + 1), a, b,
                                       {"JointType": "HalfLap", "Tradition": TRADITION,
                                        "LapFlip": level == "sill"}))

    # tie beams over the tie lines, dovetailed into the long plates
    for t in ties:
        nm = "Tie%d" % (t + 1)
        members.append(MemberDef(nm, (gx(t), "0", z_plate), (gx(t), gx(ny), z_plate), W, D,
                                 role="tie"))
        for j in (0, ny):
            joints.append(JointDef("%s%s" % (nm, gridmarks.letter(j)), nm,
                                   piece_at("plate", "x", j, t * vals["Module"]),
                                   {"JointType": "HousedDovetail", "Tradition": TRADITION}))

    # post joints
    peg_tenon = dict(Thickness="%s / 3" % S, TenonWidth="%s / 3" % S,
                     TenonLength=p("PegTenon"), Through=False, Pegs=1,
                     PegDiameter=p("Peg"),
                     PegDistance=_sum(p("PegTenon"), "-2 * %s" % p("Peg")))
    tie_tenon = dict(Thickness="%s / 3" % S, TenonWidth="%s / 3" % S,
                     TenonLength=p("TiePegTenon"), Through=False, Pegs=0)
    full = dict(TenonAlign="Mortise member axis", Through=False,
                TenonLength=p("PostTenon"), Pegs=2, PegDiameter=p("Peg"))
    for (i, j), nm in posts.items():
        corner = i in (0, nx) and j in (0, ny)
        edge = i in (0, nx) or j in (0, ny)
        under_tie = i in ties and j in (0, ny)
        # head
        if j in (0, ny):
            beam = piece_at("plate", "x", j, i * vals["Module"])
        elif i in (0, nx):
            beam = piece_at("plate", "y", i, j * vals["Module"])
        else:
            beam = "Tie%d" % (i + 1)
        if corner:
            # the half of the corner lap on the post's side is the long wall
            # beam's (LapFlip at the sills keeps it on top there)
            beam = piece_at("plate", "x", j, i * vals["Module"])
        kw = peg_tenon if corner else (tie_tenon if under_tie else full)
        joints.append(JointDef(nm + "Head", nm, beam, mt(**kw)))
        # foot
        if sills and edge:
            if j in (0, ny):
                sill = piece_at("sill", "x", j, i * vals["Module"])
            else:
                sill = piece_at("sill", "y", i, j * vals["Module"])
            joints.append(JointDef(nm + "Foot", nm, sill,
                                   mt(**(peg_tenon if corner else full))))

    # knee braces
    if braces:
        _knee_braces(nx, ny, ties, vals, posts, members, joints, piece_at, scarfs_near)
    return members, joints, []


def _knee_braces(nx, ny, ties, vals, posts, members, joints, piece_at, scarfs_near):
    """Half lap dovetail knee braces (Fig 7-13) in the walls and under the
    ties, let into the inside faces."""
    W, S = p("BeamWidth"), p("PostSize")
    M = p("Module")
    z_top = p("WallHeight")
    leg = p("BraceLeg")

    def gx(i):
        return "%d * %s" % (i, M) if i else "0"

    # (post (i, j), direction along the line (dx, dy), inside normal (nx_, ny_),
    #  beam line (along, idx), level line position of the post along the beam)
    plan = []
    for j, inward in ((0, 1), (ny, -1)):
        for i in range(nx + 1):
            for dx in (-1, 1):
                if 0 <= i + dx <= nx:
                    plan.append(((i, j), (dx, 0), (0, inward), ("x", j), i))
    for i, inward in ((0, 1), (nx, -1)):
        for j in range(1, ny):
            for dy in (-1, 1):
                if 0 <= j + dy <= ny:
                    plan.append(((i, j), (0, dy), (inward, 0), ("y", i), j))
    for t in ties:
        for j in range(1, ny):
            for dy in (-1, 1):
                if 0 <= j + dy <= ny:
                    plan.append(((t, j), (0, dy), (1, 0), ("tie", t), j))
    # drop the bay sides that hold a scarf in the plate
    keep = []
    for post, d, n, (along, idx), k in plan:
        if along != "tie":
            side = d[0] if along == "x" else d[1]
            k_bay = k if side > 0 else k - 1
            if ("plate", along, idx, k_bay) in scarfs_near:
                continue
        keep.append((post, d, n, (along, idx), k))
    sides = {}
    for post, d, n, line, k in keep:
        sides.setdefault(post, set()).add(d)
    for post, d, n, (along, idx), k in keep:
        i, j = post
        pname = posts[post]
        if along == "tie":
            beam = "Tie%d" % (idx + 1)
        else:
            beam = piece_at("plate", along, idx, k * vals["Module"]
                            + d[0 if along == "x" else 1] * vals["Module"] / 2)
        tag = "%s%s" % ({(1, 0): "E", (-1, 0): "W", (0, 1): "N", (0, -1): "S"}[d],
                        "" if along != "tie" else "T")
        nm = "Brace%s%s" % (pname[4:], tag)
        # the brace's mid-plane: half its thickness out from the face, less the sink
        off = _sum("%s / 2" % W, "%s / 2" % p("BraceWidth"), "-" + p("BraceSink"))
        cx, cy = gx(i), gx(j)
        if n[0]:
            cx = _sum(cx, "%s * (%s)" % (n[0], off))
        else:
            cy = _sum(cy, "%s * (%s)" % (n[1], off))
        foot_dz = _sum(z_top, "%s / 2" % W, "-(%s)" % leg, "-%s / 2" % S)
        reach = _sum(leg, "%s / 2" % S)
        hx = _sum(cx, "%d * (%s)" % (d[0], reach)) if d[0] else cx
        hy = _sum(cy, "%d * (%s)" % (d[1], reach)) if d[1] else cy
        z_beam = _sum(z_top, "%s / 2" % p("BeamDepth"))
        members.append(MemberDef(nm, (cx, cy, foot_dz), (hx, hy, z_beam),
                                 p("BraceWidth"), p("BraceDepth"),
                                 roll=0.0 if n[0] == 0 else 90.0, role="brace"))
        both = len(sides[post]) > 1
        kw = {"JointType": "DovetailBraceLap", "Tradition": TRADITION}
        if both:
            kw["NotchReach"] = _sum("%s / 2" % S, "-6.35")
        joints.append(JointDef(nm + "Post", nm, pname, kw))
        joints.append(JointDef(nm + "Beam", nm, beam,
                               {"JointType": "DovetailBraceLap", "Tradition": TRADITION}))


def _check(v):
    if v["Module"] < 2 * v["BraceLeg"] + v["PostSize"] + 4 * v["BraceDepth"]:
        raise ValueError("a %.0f module has no room for two knee braces of %.0f legs "
                         "in one bay" % (v["Module"], v["BraceLeg"]))
    if v["TiePegTenon"] >= v["BeamDepth"] / 4:
        raise ValueError("a peg tenon of %.1f under a tie runs into its dovetail housing "
                         "(%.1f left under it)" % (v["TiePegTenon"], v["BeamDepth"] / 4))
    if v["PegTenon"] >= v["BeamDepth"] / 2:
        raise ValueError("a corner peg tenon of %.1f runs past the half of the lap it "
                         "enters (%.1f)" % (v["PegTenon"], v["BeamDepth"] / 2))
    if v["BraceSink"] <= 0 or v["BraceSink"] >= v["BraceWidth"]:
        raise ValueError("the brace must be let in by less than its thickness")


def member_frames(members, values=None):
    """{name: core.MemberFrame} at the given parameter values."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    out = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        out[m.name] = core.member_frame(tuple(ev(c) for c in m.start),
                                        tuple(ev(c) for c in m.end),
                                        ev(m.width), ev(m.height), ev(m.roll))
    return out
