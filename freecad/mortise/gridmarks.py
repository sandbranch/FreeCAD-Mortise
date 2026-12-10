"""Grid marks for posts and beams (pure Python).

Mitchell, The Craft of Modular Post & Beam (1997), pp86-88 and Fig 6-15:
the frame is laid out on a grid with the north wall at the top of the
plan; from the bottom left corner, grid lines are lettered A, B, C ...
going up (south to north) and numbered 1, 2, 3 ... going across (west to
east). A post stands where two lines cross and takes their names (A1 at
the bottom left); the mark goes on the post's outside face. With more than
one floor the floor number comes first (A1 on the second floor is 2A1).
A beam is marked with the posts it spans (a beam from A1 to A5), and the
post symbols are marked along it where its joints are.

Here the grid comes from the posts themselves: plan positions of the
upright members, grouped within a tolerance, give the numbered lines (by
x, west to east, x being east) and the lettered lines (by y, south to
north). Floors are the distinct levels the posts stand on. A level beam
lying on a grid line gets the marks of the first and last grid crossings
it passes over. Other members (braces, rafters) get no mark: Mitchell
marks posts and beams only.
"""

import math
import string

VERTICAL_DEG = 5.0
LEVEL_DEG = 5.0


def _groups(values, tol):
    """Sorted cluster centres of numbers that lie within tol of each other."""
    out = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= tol:
            out[-1].append(v)
        else:
            out.append([v])
    return [sum(g) / len(g) for g in out]


def _nearest(lines, v, tol):
    best = None
    for i, c in enumerate(lines):
        if abs(v - c) <= tol and (best is None or abs(v - c) < abs(v - lines[best])):
            best = i
    return best


def letter(i):
    """A, B, ... Z, AA, AB ..."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = string.ascii_uppercase[r] + s
    return s


def _angle_to_z(f):
    return math.degrees(math.acos(min(1.0, abs(f.x.z))))


class Grid:
    def __init__(self, xs, ys, floors, tol):
        self.xs, self.ys, self.floors, self.tol = xs, ys, floors, tol

    def name(self, ix, iy, floor=0):
        base = "%s%d" % (letter(iy), ix + 1)
        return ("%d%s" % (floor + 1, base)) if floor > 0 else base

    def floor_of(self, z):
        k = 0
        for i, lv in enumerate(self.floors):
            if z >= lv - self.tol:
                k = i
        return k


def grid_of(frames, tol=150.0):
    """The grid from the upright members of {name: MemberFrame}; None
    without posts."""
    posts = [f for f in frames.values() if _angle_to_z(f) <= VERTICAL_DEG]
    if not posts:
        return None
    xs = _groups([(f.start.x + f.end.x) / 2 for f in posts], tol)
    ys = _groups([(f.start.y + f.end.y) / 2 for f in posts], tol)
    floors = _groups([min(f.start.z, f.end.z) for f in posts], tol)
    return Grid(xs, ys, floors, tol)


def marks(frames, tol=150.0):
    """{name: mark} for the posts and level beams of {name: MemberFrame}
    that sit on the grid; others are left out."""
    g = grid_of(frames, tol)
    if g is None:
        return {}
    out = {}
    for name, f in frames.items():
        if _angle_to_z(f) <= VERTICAL_DEG:
            ix = _nearest(g.xs, (f.start.x + f.end.x) / 2, tol)
            iy = _nearest(g.ys, (f.start.y + f.end.y) / 2, tol)
            if ix is not None and iy is not None:
                out[name] = g.name(ix, iy, g.floor_of(min(f.start.z, f.end.z)))
            continue
        if abs(90.0 - _angle_to_z(f)) > LEVEL_DEG:
            continue
        z = (f.start.z + f.end.z) / 2
        fl = g.floor_of(z)
        # a beam lying on a lettered line (running west-east) or on a
        # numbered line (running south-north)
        a, b = f.start, f.end
        if abs(a.y - b.y) <= tol:
            iy = _nearest(g.ys, (a.y + b.y) / 2, tol)
            lo, hi = sorted((a.x, b.x))
            hit = [i for i, x in enumerate(g.xs) if lo - tol <= x <= hi + tol]
            if iy is not None and len(hit) >= 1:
                ends = sorted({hit[0], hit[-1]})
                out[name] = "-".join(g.name(i, iy, fl) for i in ends)
        elif abs(a.x - b.x) <= tol:
            ix = _nearest(g.xs, (a.x + b.x) / 2, tol)
            lo, hi = sorted((a.y, b.y))
            hit = [i for i, y in enumerate(g.ys) if lo - tol <= y <= hi + tol]
            if ix is not None and len(hit) >= 1:
                ends = sorted({hit[0], hit[-1]})
                out[name] = "-".join(g.name(ix, i, fl) for i in ends)
    return out
