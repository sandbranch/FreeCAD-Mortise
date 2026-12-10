"""Assembly order: can the frame be put together (and taken apart) by
straight moves, in which order, and which pieces come out again?

Pure Python, no FreeCAD import; works on the same member plans the
Timbers are built from (core.MemberPlan), so it sees exactly the final
geometry. Why this exists: Mitchell, The Craft of Modular Post & Beam
(1997), builds every member ahead and stores it until assembly, and
distinguishes joints by when they can go in: a knee brace with a half lap
dovetail "can be let in after" the frame is up, a tenoned one "must be
installed during assembly" (pp84, 112-113); infill is slid down the post
grooves before the plate goes on (p119). A frame generator should be able
to say that from the geometry instead of from a table.

Method
------
1. Contacts. For every pair of members that share a joint, faces of
   either member are sampled; where the point just inside a face is the
   member's material and the point just outside is the partner's, the two
   touch there, with the face's outward normal n. Material is decided by
   the plan's own pieces (body and jowl, less pre-cuts, plus every added
   solid, less every cutting tool), the order the OCCT shape is built in.
   Faces of the removed regions are sampled too (a mortise's walls).
2. Local freedom. Moving member A by a direction d relative to B is free
   at the contacts iff d . n <= 0 for every contact normal n of A against
   B (Wilson and Latombe's directional blocking, for translations).
3. Distant blocking. Members that share no joint block each other along d
   when A's body (and its added solids), swept along d by an escape
   distance (ESCAPE, 600 mm: far enough to clear any joint here, after
   which the piece is carried away), meets B's body: a separating axis test
   on the swept convex pieces (the Minkowski sum of a convex solid and a
   segment). Members that share a joint are judged by their contacts only.
   A piece boxed in by distant members beyond the escape distance is not
   noticed; frames are open, so that has not come up.
4. Sequence. For each candidate direction (every contact normal, every
   member axis and the global axes, both ways) a blocking graph: A -> B
   when B blocks A. A set of members can leave along d when nothing
   outside it blocks any of them (it is closed under the graph). The
   smallest such set over all directions is taken out; a bent that can only
   be lifted as a whole leaves as one set (a subassembly). Repeat until one
   member is left, or report what is locked together.

Pegs, wedges and splines are loose parts: knocked out first and driven
last, so they are not members here. Curved bodies: only the straight legs
are material for the contact sampling (joints sit on the legs, which
plan_cuts enforces); the bend is used for the sweep through its legs'
hull only.
"""

import math
from dataclasses import dataclass, field

from . import core

EPS_OFF = 0.02      # mm, sampling offset off a face
STEP = 12.0         # mm, sampling grid on a face
TOL_DIR = 1e-6
ESCAPE = 600.0      # mm: how far a piece slides along its move before it is clear
                    # of its joints and can be carried away


# ------------------------------------------------------------ convex helpers
def _poly(s):
    """(vertices, faces) of a convex solid; None for anything else."""
    if isinstance(s, core.Cyl):
        s = s.hull()
    if hasattr(s, "vertices") and hasattr(s, "faces"):
        return s.vertices, s.faces
    return None


class Convex:
    """A convex solid with outward face planes, for point tests."""

    def __init__(self, s):
        self.src = s
        self.cyl = s if isinstance(s, core.Cyl) else None
        vf = _poly(s)
        if vf is None:
            raise TypeError("not a convex solid: %r" % type(s).__name__)
        self.verts, self.faces = vf
        c = sum(self.verts, core.Vec()) / float(len(self.verts))
        self.centre = c
        self.planes = []
        for f in self.faces:
            n = core.Vec()
            for i in range(len(f)):
                a, b = self.verts[f[i]], self.verts[f[(i + 1) % len(f)]]
                n = n + core.Vec((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x),
                                 (a.x - b.x) * (a.y + b.y))
            if n.length < 1e-12:
                self.planes.append(None)
                continue
            n = n.normalized()
            p0 = self.verts[f[0]]
            if (c - p0).dot(n) > 0:
                n = -n
            self.planes.append((n, p0.dot(n)))
        xs = [v.x for v in self.verts]
        ys = [v.y for v in self.verts]
        zs = [v.z for v in self.verts]
        self.lo = core.Vec(min(xs), min(ys), min(zs))
        self.hi = core.Vec(max(xs), max(ys), max(zs))

    def contains(self, q, tol=1e-9):
        if not (self.lo.x - tol <= q.x <= self.hi.x + tol
                and self.lo.y - tol <= q.y <= self.hi.y + tol
                and self.lo.z - tol <= q.z <= self.hi.z + tol):
            return False
        if self.cyl is not None:
            c = self.cyl
            ax = c.axis
            t = (q - c.p0).dot(ax)
            if t < -tol or t > c.length + tol:
                return False
            r = (q - c.p0) - ax * t
            return r.length <= c.radius + tol
        for pl in self.planes:
            if pl is not None and q.dot(pl[0]) > pl[1] + tol:
                return False
        return True

    def face_samples(self, step=STEP, box=None):
        """[(point on a face, outward normal)], a grid on every face (and a
        point near each corner), optionally only inside an axis-aligned box
        (lo, hi)."""
        out = []
        for f, pl in zip(self.faces, self.planes):
            if pl is None:
                continue
            n = pl[0]
            pts = [self.verts[i] for i in f]
            fc = sum(pts, core.Vec()) / float(len(pts))
            u = (pts[1] - pts[0]).normalized() if (pts[1] - pts[0]).length > 1e-12 \
                else (pts[2] - pts[1]).normalized()
            w = n.cross(u)
            uv = [((p - fc).dot(u), (p - fc).dot(w)) for p in pts]
            u0, u1 = min(a for a, _ in uv), max(a for a, _ in uv)
            w0, w1 = min(b for _, b in uv), max(b for _, b in uv)
            cand = [fc] + [p + (fc - p) * 0.02 for p in pts] + \
                   [(pts[i] + pts[(i + 1) % len(pts)]) / 2 * 0.98 + fc * 0.02
                    for i in range(len(pts))]
            nu = max(1, int(math.ceil((u1 - u0) / step)))
            nw = max(1, int(math.ceil((w1 - w0) / step)))
            for i in range(nu):
                for j in range(nw):
                    a = u0 + (u1 - u0) * (i + 0.5) / nu
                    b = w0 + (w1 - w0) * (j + 0.5) / nw
                    if _in_poly2(uv, a, b):
                        cand.append(fc + u * a + w * b)
            for q in cand:
                if box is not None and not _in_box(q, box):
                    continue
                out.append((q, n))
        return out


def _in_box(q, box, pad=1.0):
    lo, hi = box
    return (lo.x - pad <= q.x <= hi.x + pad and lo.y - pad <= q.y <= hi.y + pad
            and lo.z - pad <= q.z <= hi.z + pad)


def _in_poly2(poly, a, b):
    sgn = 0
    m = len(poly)
    for i in range(m):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % m]
        c = (x1 - x0) * (b - y0) - (y1 - y0) * (a - x0)
        if abs(c) < 1e-12:
            continue
        s = 1 if c > 0 else -1
        if sgn == 0:
            sgn = s
        elif s != sgn:
            return False
    return True


# ------------------------------------------------------------- one member
class Body:
    """A member's final material as point tests over its plan's pieces."""

    def __init__(self, name, frame, plan):
        self.name = name
        self.frame = frame
        body = plan.body
        if isinstance(body, core.CurvedBody):
            leg0, _mid, leg1 = body.parts()
            base = [leg0, leg1]
        else:
            base = [body]
        self.base = [Convex(s) for s in base + list(plan.extras)]
        self.pre = [Convex(s) for s in plan.pre_cuts if _poly(s) is not None]
        self.adds = [Convex(s) for s in plan.tenons]
        self.cuts = [Convex(s) for s in plan.cuts if _poly(s) is not None]
        self.pieces = self.base + self.adds      # what can carry material
        pts = [v for c in self.pieces for v in c.verts]
        self.lo = core.Vec(min(p.x for p in pts), min(p.y for p in pts),
                           min(p.z for p in pts))
        self.hi = core.Vec(max(p.x for p in pts), max(p.y for p in pts),
                           max(p.z for p in pts))

    def material(self, q):
        if not _in_box(q, (self.lo, self.hi), pad=0.1):
            return False
        inside = any(c.contains(q) for c in self.adds)
        if not inside:
            inside = any(c.contains(q) for c in self.base) and \
                not any(c.contains(q) for c in self.pre)
        if not inside:
            return False
        return not any(c.contains(q) for c in self.cuts)

    def void_faces(self):
        """Convex pieces whose faces bound this member's material from the
        void side (cut tools and pre-cuts)."""
        return self.cuts + self.pre


def _dedupe(dirs, tol=1e-6):
    out = []
    for d in dirs:
        if not any((d - o).length < tol for o in out):
            out.append(d)
    return out


def contacts(A, B, step=STEP):
    """Contact normals of member A against member B (outward from A's
    material): [Vec]."""
    lo = core.Vec(max(A.lo.x, B.lo.x), max(A.lo.y, B.lo.y), max(A.lo.z, B.lo.z))
    hi = core.Vec(min(A.hi.x, B.hi.x), min(A.hi.y, B.hi.y), min(A.hi.z, B.hi.z))
    if lo.x > hi.x + 1 or lo.y > hi.y + 1 or lo.z > hi.z + 1:
        return []
    box = (lo, hi)
    normals = []
    # A's own faces (outward n), and the walls of A's voids (A's material
    # lies on the void face's outward side, so A's outward normal is -m)
    for pieces, sign in ((A.pieces, 1.0), (A.void_faces(), -1.0)):
        for c in pieces:
            if not (c.lo.x <= hi.x + 1 and c.hi.x >= lo.x - 1 and c.lo.y <= hi.y + 1
                    and c.hi.y >= lo.y - 1 and c.lo.z <= hi.z + 1 and c.hi.z >= lo.z - 1):
                continue
            for q, m in c.face_samples(step, box):
                n = m * sign
                if A.material(q - n * EPS_OFF) and B.material(q + n * EPS_OFF):
                    normals.append(n)
    return _dedupe(normals)


# --------------------------------------------------------------- sweeping
def _sweep_overlap(P, Q, d, length=ESCAPE, tol=1e-6):
    """True when convex P swept along d (0..length) meets convex Q with
    interior volume. Separating axes of the Minkowski sum of P and the
    segment against Q."""
    na, ea = core._axes(P.verts, P.faces)
    nb, eb = core._axes(Q.verts, Q.faces)
    axes = list(na) + list(nb)
    for e1 in list(ea) + [d]:
        for e2 in eb:
            c = e1.cross(e2)
            if c.length > 1e-6:
                axes.append(c.normalized())
    for e1 in ea:
        c = e1.cross(d)
        if c.length > 1e-6:
            axes.append(c.normalized())
    for ax in axes:
        pa = [ax.dot(p) for p in P.verts]
        lo, hi = min(pa), max(pa)
        s = ax.dot(d) * length
        lo, hi = min(lo, lo + s), max(hi, hi + s)
        pb = [ax.dot(p) for p in Q.verts]
        if hi <= min(pb) + tol or max(pb) <= lo + tol:
            return False
    return True


def _swept_box_hits(A, B, d, length=ESCAPE):
    lo = core.Vec(min(A.lo.x, A.lo.x + d.x * length), min(A.lo.y, A.lo.y + d.y * length),
                  min(A.lo.z, A.lo.z + d.z * length))
    hi = core.Vec(max(A.hi.x, A.hi.x + d.x * length), max(A.hi.y, A.hi.y + d.y * length),
                  max(A.hi.z, A.hi.z + d.z * length))
    return (lo.x < B.hi.x and hi.x > B.lo.x and lo.y < B.hi.y and hi.y > B.lo.y
            and lo.z < B.hi.z and hi.z > B.lo.z)


def sweep_blocked(A, B, d, length=ESCAPE):
    """A moved along d by ``length`` runs into B (members that share no
    joint)."""
    if not _swept_box_hits(A, B, d, length):
        return False
    for P in A.pieces:
        for Q in B.base:
            if _sweep_overlap(P, Q, d, length):
                return True
    return False


# --------------------------------------------------------------- planning
@dataclass
class Step:
    members: tuple       # names taken out together
    direction: object    # Vec they move along to come out
    why: str = ""


@dataclass
class Plan:
    steps: list = field(default_factory=list)   # disassembly order
    locked: tuple = ()                           # members that cannot be separated
    last: tuple = ()                             # what stays at the end
    free: dict = field(default_factory=dict)     # member -> [directions] it can leave
                                                 # the whole frame along, at the start

    @property
    def ok(self):
        return not self.locked

    def assembly(self):
        """Assembly order: (members, insertion direction) from the first
        piece placed to the last."""
        out = [(self.last, None)]
        for st in reversed(self.steps):
            out.append((st.members, -st.direction))
        return out


def _centre_z(body):
    return (body.lo.z + body.hi.z) / 2


def _closure(start, edges, alive):
    seen = {start}
    todo = [start]
    while todo:
        x = todo.pop()
        for y in edges.get(x, ()):
            if y in alive and y not in seen:
                seen.add(y)
                todo.append(y)
    return seen


def describe(d):
    """Words for a direction: up, down, +x ... (or the vector)."""
    names = ((core.Vec(0, 0, 1), "up"), (core.Vec(0, 0, -1), "down"),
             (core.Vec(1, 0, 0), "+x"), (core.Vec(-1, 0, 0), "-x"),
             (core.Vec(0, 1, 0), "+y"), (core.Vec(0, -1, 0), "-y"))
    for v, s in names:
        if (d - v).length < 1e-6:
            return s
    return "(%.3f, %.3f, %.3f)" % tuple(d)


class Analysis:
    """Contacts and blocking for a set of members. members: {name: (frame,
    plan)}; joints: [(joint name, member a, member b)]."""

    def __init__(self, members, joints, step=STEP, escape=ESCAPE):
        self.escape = escape
        self.bodies = {n: Body(n, f, p) for n, (f, p) in members.items()}
        self.names = list(members)
        self.adjacent = {}
        for _j, a, b in joints:
            self.adjacent.setdefault(a, set()).add(b)
            self.adjacent.setdefault(b, set()).add(a)
        self.normals = {}
        for _j, a, b in joints:
            for x, y in ((a, b), (b, a)):
                if (x, y) not in self.normals:
                    self.normals[(x, y)] = contacts(self.bodies[x], self.bodies[y], step)
        self._sweep = {}

    def directions(self):
        dirs = [core.Vec(1, 0, 0), core.Vec(0, 1, 0), core.Vec(0, 0, 1)]
        for b in self.bodies.values():
            dirs.append(b.frame.x)
        for ns in self.normals.values():
            dirs.extend(ns)
        out = []
        for d in dirs:
            for s in (d, -d):
                if not any((s - o).length < 1e-6 for o in out):
                    out.append(s)
        return out

    def blocked(self, a, b, d):
        """Member a moving along d is blocked by member b."""
        if b in self.adjacent.get(a, ()):
            return any(d.dot(n) > TOL_DIR for n in self.normals.get((a, b), ()))
        key = (a, b, round(d.x, 9), round(d.y, 9), round(d.z, 9))
        if key not in self._sweep:
            self._sweep[key] = sweep_blocked(self.bodies[a], self.bodies[b], d,
                                             self.escape)
        return self._sweep[key]

    def plan(self, keep=None):
        """Disassembly plan. keep: a member to leave till last (e.g. a sill
        on the ground); default the first member."""
        alive = set(self.names)
        keep = keep if keep is not None else self.names[0]
        dirs = self.directions()
        out = Plan()
        for a in self.names:
            out.free[a] = [d for d in dirs
                           if not any(self.blocked(a, b, d) for b in alive if b != a)]
        zc = {n: _centre_z(b) for n, b in self.bodies.items()}

        def cat(d):
            # lifted out (placed from above) first, then sideways, then a
            # downward move (lifted up into place from below) last
            return 0 if d.z > 1 - 1e-9 else (2 if d.z < -1e-9 else 1)

        while len(alive) > 1:
            best, best_key = None, None
            for d in dirs:
                edges = {a: [b for b in alive if b != a and self.blocked(a, b, d)]
                         for a in alive}
                seen_sets = set()
                for a in sorted(alive):
                    if a == keep:
                        continue
                    s = _closure(a, edges, alive)
                    fs = frozenset(s)
                    if keep in s or s == alive or fs in seen_sets:
                        continue
                    seen_sets.add(fs)
                    key = (cat(d) == 2, len(s), cat(d), -max(zc[n] for n in s),
                           sorted(s))
                    if best_key is None or key < best_key:
                        best, best_key = (s, d), key
            if best is None:
                out.locked = tuple(sorted(alive))
                return out
            s, d = best
            out.steps.append(Step(tuple(sorted(s)), d, describe(d)))
            alive -= s
        out.last = tuple(sorted(alive))
        return out


def lines(plan):
    """The plan as numbered assembly steps (first piece placed first)."""
    out = []
    asm = plan.assembly()
    k = 0
    for members, d in asm:
        k += 1
        if d is None:
            out.append("%d. place %s" % (k, ", ".join(members)))
        elif len(members) == 1:
            out.append("%d. %s, moved %s" % (k, members[0], describe(d)))
        else:
            out.append("%d. together (a subassembly put together first): %s, moved %s"
                       % (k, ", ".join(members), describe(d)))
    if plan.locked:
        out.append("locked: %s cannot be separated by straight moves (they go "
                   "together by rotating, or as one)" % ", ".join(plan.locked))
    # pieces the finished frame lets in or out, not counting one lifted up
    # into place from below (a sill dropped out under its posts)
    late = [(m, [d for d in ds if d.z > -1e-9])
            for m, ds in plan.free.items() if m not in plan.last]
    late = [(m, ds) for m, ds in late if ds]
    if late:
        out.append("can go in last, into the finished frame: " + "; ".join(
            "%s (%s)" % (m, ", ".join(describe(-d) for d in ds[:3])) for m, ds in late))
    return out


def analyse(members, joints, keep=None, step=STEP):
    """Convenience: (Analysis, Plan)."""
    an = Analysis(members, joints, step)
    return an, an.plan(keep)
