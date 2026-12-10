"""Pure geometry core for the Mortise workbench: no FreeCAD import.

Everything here is a function of plain numbers, so it can be tested with
plain pytest and so a Joint can be computed from Member *parameters* only
(never from a final Shape or a face), which is what keeps the document a
DAG (architecture A3, see CLAUDE.md "Spike: step 1 architecture").

Conventions
    A member is a rectangular timber along a straight axis. Its local frame:
    x along the axis (start to end), y across the width, z across the
    height. Its box spans x in [0, length], y in [-w/2, w/2],
    z in [-h/2, h/2].

    A joint has a tenon member (one of its ends enters) and a mortise member
    (its side receives). The joint picks the mortise member face that the
    tenon member meets. Depths into the mortise member are measured along
    that face's inward normal from the face ("normal depth"). Lengths along
    the tenon are measured along the tenon member axis. For a square entry
    they are the same; for an oblique entry, normal depth = length * cos.

    Every solid this module describes is a convex hexahedron: a straight
    prism (four parallel edges) clipped by two parallel or non-parallel
    planes. That covers the member body, the tenon, the mortise and the
    housing, including oblique entries, and lets the FreeCAD layer build
    exact solids from eight points with no half-space booleans.
"""

import math
from dataclasses import dataclass, field

EPS = 1e-9
TOL = 1e-6  # mm, containment and overlap tolerance


# --------------------------------------------------------------- vectors
class Vec(tuple):
    """Minimal immutable 3D vector."""

    def __new__(cls, x=0.0, y=0.0, z=0.0):
        return tuple.__new__(cls, (float(x), float(y), float(z)))

    @classmethod
    def of(cls, v):
        """From any object with x/y/z attributes or a 3-sequence."""
        if hasattr(v, "x"):
            return cls(v.x, v.y, v.z)
        return cls(*v)

    x = property(lambda s: s[0])
    y = property(lambda s: s[1])
    z = property(lambda s: s[2])

    def __add__(self, o):
        return Vec(self[0] + o[0], self[1] + o[1], self[2] + o[2])

    def __sub__(self, o):
        return Vec(self[0] - o[0], self[1] - o[1], self[2] - o[2])

    def __mul__(self, k):
        return Vec(self[0] * k, self[1] * k, self[2] * k)

    __rmul__ = __mul__

    def __truediv__(self, k):
        return Vec(self[0] / k, self[1] / k, self[2] / k)

    def __neg__(self):
        return Vec(-self[0], -self[1], -self[2])

    def dot(self, o):
        return self[0] * o[0] + self[1] * o[1] + self[2] * o[2]

    def cross(self, o):
        return Vec(self[1] * o[2] - self[2] * o[1],
                   self[2] * o[0] - self[0] * o[2],
                   self[0] * o[1] - self[1] * o[0])

    @property
    def length(self):
        return math.sqrt(self.dot(self))

    def normalized(self):
        n = self.length
        if n < EPS:
            raise ValueError("cannot normalise a zero vector")
        return self / n

    def rotated(self, axis, deg):
        """Rodrigues rotation about a unit axis through the origin."""
        k = Vec.of(axis).normalized()
        a = math.radians(deg)
        c, s = math.cos(a), math.sin(a)
        return self * c + k.cross(self) * s + k * (k.dot(self) * (1 - c))


# --------------------------------------------------------------- members
JOWL_FACES = ("+z", "-z", "+y", "-y")


@dataclass(frozen=True)
class Jowl:
    """Widened head of a post (TRADA p50, Fig 5.31; p116): the section
    grows by ``size`` on one face over the last ``length`` of the member at
    one end, with a straight taper of ``taper`` below that. Pure
    parameters; the solid comes from ``jowl_solid``."""
    at_end: bool = True     # True: at the member's End (a post head)
    face: str = "+z"        # face of the member section that grows
    size: float = 0.0       # extra section depth at the head (0 = no jowl)
    length: float = 300.0   # full-size part, from the head end
    taper: float = 600.0    # taper from full size back to the plain section

    def axis(self, f):
        """(unit direction of growth, half section size on that side,
        the other section axis, its full size)."""
        sign = 1.0 if self.face[0] == "+" else -1.0
        if self.face[1] == "z":
            return f.z * sign, f.height / 2, f.y, f.width
        return f.y * sign, f.width / 2, f.z, f.height

    def extra(self, f, lx):
        """Jowl depth beyond the plain face at axial coordinate lx (no
        limit beyond the head: an extended member keeps its jowl)."""
        u = (f.length - lx) if self.at_end else lx   # distance back from the head
        if u <= self.length:
            return self.size
        if self.taper > EPS and u < self.length + self.taper:
            return self.size * (self.length + self.taper - u) / self.taper
        return 0.0


@dataclass(frozen=True)
class MemberFrame:
    start: Vec
    x: Vec   # unit axis, start to end
    y: Vec   # unit, across width
    z: Vec   # unit, across height
    length: float
    width: float
    height: float
    jowl: object = None   # Jowl or None
    curve: object = None  # Curve or None (pathway step 4: curved braces)

    @property
    def end(self):
        return self.start + self.x * self.length

    def to_local(self, p):
        d = Vec.of(p) - self.start
        return Vec(d.dot(self.x), d.dot(self.y), d.dot(self.z))

    def contains(self, p, tol=TOL):
        lx, ly, lz = self.to_local(p)
        if not -tol <= lx <= self.length + tol:
            return False
        if abs(ly) <= self.width / 2 + tol and abs(lz) <= self.height / 2 + tol:
            return True
        j = self.jowl
        if j is None or j.size <= 0:
            return False
        g, half, o, osize = j.axis(self)
        d = Vec.of(p) - self.start
        along, across = d.dot(g), d.dot(o)
        return (abs(across) <= osize / 2 + tol
                and -half - tol <= along <= half + j.extra(self, lx) + tol)

    def turned(self):
        """The same box with y and z swapped (rolled 90 deg): z' = -y,
        y' = z. A tenon laid out in this frame has its thickness along the
        original z."""
        j = self.jowl
        if j is not None:
            face = {"+z": "+y", "-z": "-y", "+y": "-z", "-y": "+z"}[j.face]
            j = Jowl(j.at_end, face, j.size, j.length, j.taper)
        return MemberFrame(self.start, self.x, self.z, -self.y, self.length,
                           self.height, self.width, j)


def member_frame(start, end, width, height, roll_deg=0.0, jowl=None, curve=None):
    """Frame from two axis points. Reference 'up' is global Z, or global X
    for (near) vertical members. Roll turns the section about the axis.
    jowl: optional Jowl (a post with a widened head). curve: optional Curve
    (an arched brace); the frame then describes the chord from Start to
    End."""
    start, end = Vec.of(start), Vec.of(end)
    axis = end - start
    length = axis.length
    if length < 1e-6:
        raise ValueError("member start and end coincide")
    if width <= 0 or height <= 0:
        raise ValueError("member section must be positive (%g x %g)" % (width, height))
    x = axis / length
    ref = Vec(0, 0, 1) if abs(x.z) < 0.999 else Vec(1, 0, 0)
    z = (ref - x * ref.dot(x)).normalized()
    y = z.cross(x)
    if roll_deg:
        y = y.rotated(x, roll_deg)
        z = z.rotated(x, roll_deg)
    if jowl is not None:
        if jowl.face not in JOWL_FACES:
            raise ValueError("jowl face must be one of %s" % ", ".join(JOWL_FACES))
        if jowl.size < 0 or jowl.length < 0 or jowl.taper < 0:
            raise ValueError("jowl sizes must not be negative")
        if jowl.size <= 0:
            jowl = None
        elif jowl.length + jowl.taper > length + 1e-6:
            raise ValueError("jowl (%.1f full + %.1f taper) is longer than the member "
                             "(%.1f)" % (jowl.length, jowl.taper, length))
    f = MemberFrame(start, x, y, z, length, float(width), float(height), jowl)
    if curve is not None and curve.kind != STRAIGHT and curve.rise > 0:
        if jowl is not None:
            raise ValueError("a member cannot have both a jowl and a curve")
        if curve.toward not in JOWL_FACES:
            raise ValueError("curve face must be one of %s" % ", ".join(JOWL_FACES))
        f = MemberFrame(start, x, y, z, length, float(width), float(height), None, curve)
        if curve.kind == ARCHED_AXIS:
            arc_of(f)        # raises if the rise cannot be drawn
        elif curve.kind == CRUCK:
            bend_of(f)       # raises if the bend does not fit its legs
            taper_of(f)      # and if a tapered bend does not
        elif curve.kind == ARCHED_SOFFIT:
            soffit_of(f)
        else:
            raise ValueError("unknown curve kind %r" % curve.kind)
    return f




# ------------------------------------------------------------ hexahedra
@dataclass(frozen=True)
class Plane:
    point: Vec
    normal: Vec  # unit


@dataclass(frozen=True)
class Hexa:
    """Convex hexahedron: four parallel prism edges clipped by two planes.
    vertices[k] for k in 0..3 lie on the first plane, vertices[k + 4] on
    the second; k runs around the section."""
    vertices: tuple

    @property
    def faces(self):
        return ((0, 1, 2, 3), (4, 5, 6, 7)) + tuple(
            (k, (k + 1) % 4, (k + 1) % 4 + 4, k + 4) for k in range(4))

    def volume(self):
        """Exact volume of the convex hull of the eight points (divergence
        theorem over triangulated faces, orientation-independent)."""
        c = sum(self.vertices, Vec()) / 8.0
        vol = 0.0
        for f in self.faces:
            p = [self.vertices[i] for i in f]
            for a, b in ((p[0], p[1]), (p[1], p[2]), (p[2], p[3]), (p[3], p[0])):
                # tetra (c, face centre, a, b)
                fc = (p[0] + p[1] + p[2] + p[3]) / 4.0
                vol += abs((a - c).dot((b - c).cross(fc - c))) / 6.0
        return vol

    def centroid_approx(self):
        return sum(self.vertices, Vec()) / 8.0


@dataclass(frozen=True)
class SquarePin(Hexa):
    """A loose square pin (the Japanese komisen or sen): a Hexa that the
    cut list and IFC export count as a pin. size: side of the square
    section; length: along the pin."""
    size: float = 0.0
    length: float = 0.0


@dataclass(frozen=True)
class Spline(Hexa):
    """A loose hardwood shear spline (Mitchell, The Craft of Modular Post &
    Beam pp98-99: let halfway into each member across the grain): a Hexa
    the cut list and IFC export count as a spline. size: side of its
    square section; length: across the members."""
    size: float = 0.0
    length: float = 0.0


def clipped_prism(origin, direction, u, v, corners, plane0, plane1):
    """Prism through `origin` along `direction` with section corners given
    as (a, b) offsets along u and v (in cyclic order), clipped by two
    planes. Raises if the planes cross inside the prism (too short)."""
    d = Vec.of(direction).normalized()
    p0, p1 = [], []
    for a, b in corners:
        e = origin + u * a + v * b
        s0 = _line_plane(e, d, plane0)
        s1 = _line_plane(e, d, plane1)
        if s1 - s0 < TOL:
            raise ValueError("clipping planes cross inside the prism "
                             "(member too short between its cuts)")
        p0.append(e + d * s0)
        p1.append(e + d * s1)
    return Hexa(tuple(p0 + p1))


def _line_plane(e, d, plane):
    den = d.dot(plane.normal)
    if abs(den) < EPS:
        raise ValueError("line parallel to clipping plane")
    return (plane.point - e).dot(plane.normal) / den


def rect_corners(cy, cz, w, h):
    return ((cy - w / 2, cz - h / 2), (cy + w / 2, cz - h / 2),
            (cy + w / 2, cz + h / 2), (cy - w / 2, cz + h / 2))


# --------------------------------------------------- other convex solids
@dataclass(frozen=True)
class Poly:
    """General convex polyhedron: vertices plus faces (cyclic vertex index
    tuples, planar, convex). Hexa is the eight-point special case."""
    vertices: tuple
    faces: tuple

    def volume(self):
        return _convex_volume(self.vertices, self.faces)


def _convex_volume(vertices, faces):
    c = sum(vertices, Vec()) / float(len(vertices))
    vol = 0.0
    for f in faces:
        p = [vertices[i] for i in f]
        fc = sum(p, Vec()) / float(len(p))
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            vol += abs((a - c).dot((b - c).cross(fc - c))) / 6.0
    return vol


def clip_convex(solid, plane, keep_point):
    """Convex solid (Hexa or Poly) clipped by a plane, keeping the side
    that contains keep_point. Returns a Poly, or None if nothing is left."""
    verts, faces = _convex(solid)
    n = plane.normal
    sgn = 1.0 if (Vec.of(keep_point) - plane.point).dot(n) >= 0 else -1.0

    def dist(p):
        return sgn * (p - plane.point).dot(n)

    if all(dist(v) >= -TOL for v in verts):
        return Poly(tuple(verts), tuple(tuple(f) for f in faces))
    if all(dist(v) <= TOL for v in verts):
        return None
    out_v, out_f, cap = [], [], []

    def idx(p):
        for i, q in enumerate(out_v):
            if (p - q).length < 1e-7:
                return i
        out_v.append(p)
        return len(out_v) - 1

    for f in faces:
        ring = [verts[i] for i in f]
        poly = []
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            da, db = dist(a), dist(b)
            if da >= -TOL:
                poly.append(a)
            if (da > TOL and db < -TOL) or (da < -TOL and db > TOL):
                q = a + (b - a) * (da / (da - db))
                poly.append(q)
                cap.append(q)
            elif abs(da) <= TOL:
                cap.append(a)
        ids = []
        for q in poly:
            k = idx(q)
            if k not in ids:
                ids.append(k)
        if len(ids) >= 3:
            out_f.append(tuple(ids))
    pts = []
    for q in cap:
        if all((q - r).length >= 1e-7 for r in pts):
            pts.append(q)
    if len(pts) >= 3:
        c = sum(pts, Vec()) / float(len(pts))
        ref = Vec(1, 0, 0) if abs(n.x) < 0.9 else Vec(0, 1, 0)
        u = (ref - n * ref.dot(n)).normalized()
        v = n.cross(u)
        pts.sort(key=lambda q: math.atan2((q - c).dot(v), (q - c).dot(u)))
        out_f.append(tuple(idx(q) for q in pts))
    if len(out_f) < 4:
        return None
    return Poly(tuple(out_v), tuple(out_f))


@dataclass(frozen=True)
class Cyl:
    """Round hole or peg: a cylinder from p0 to p1. The OCCT layer builds
    the exact cylinder; pure-Python overlap tests use ``hull()``, the
    circumscribed 16-sided prism (conservative by at most 2 % of the
    radius)."""
    p0: Vec
    p1: Vec
    radius: float

    @property
    def axis(self):
        return (self.p1 - self.p0).normalized()

    @property
    def length(self):
        return (self.p1 - self.p0).length

    def volume(self):
        return math.pi * self.radius ** 2 * self.length

    def hull(self, n=16):
        d = self.axis
        ref = Vec(1, 0, 0) if abs(d.x) < 0.9 else Vec(0, 1, 0)
        u = (ref - d * ref.dot(d)).normalized()
        v = d.cross(u)
        rc = self.radius / math.cos(math.pi / n)
        ring = [u * (rc * math.cos(2 * math.pi * k / n))
                + v * (rc * math.sin(2 * math.pi * k / n)) for k in range(n)]
        verts = tuple(self.p0 + r for r in ring) + tuple(self.p1 + r for r in ring)
        faces = (tuple(range(n)), tuple(range(n, 2 * n))) + tuple(
            (k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n))
        return Poly(verts, faces)


def _convex(s):
    """Vertices and faces of any core solid (Cyl through its hull)."""
    if isinstance(s, Cyl):
        s = s.hull()
    return s.vertices, s.faces


def solid_volume(s):
    return s.volume()


# ------------------------------------------------------------ curved members
# Pathway step 4: curved braces. TRADA, Green oak in construction: curved
# timbers were essential (wind braces, wall bracing; p57), green oak cannot
# be bent or laminated so the curve is grown stock (p57), braces of curved
# stock with the shaping parallel to the grain (p116), curved arch braces
# are cut by hand even in automated shops (p58), arched braces are curved
# paired braces forming an arch (glossary p172, Fig 5.19); the collar brace
# of Fig 5.28 (p49) has a straight back and a curved soffit. The book gives
# no geometry, so both shapes below are circular arcs (chosen) and stay
# pure functions of Member parameters (architecture A3).
STRAIGHT = "Straight"
ARCHED_AXIS = "Arched axis"       # curved stock: the whole section follows an arc
ARCHED_SOFFIT = "Arched soffit"   # straight timber, one face cut to an arc
CRUCK = "Cruck blade"             # elbowed stock: straight foot leg, bend, straight head
CURVE_KINDS = (STRAIGHT, ARCHED_AXIS, ARCHED_SOFFIT, CRUCK)
BENT_KINDS = (ARCHED_AXIS, CRUCK)


@dataclass(frozen=True)
class Curve:
    """A curved member from parameters. kind: ARCHED_AXIS or ARCHED_SOFFIT.
    toward: the section face the arch bows towards (axis) or the face cut
    to the arc (soffit). rise: the sagitta at mid length, of the axis from
    the chord (axis) or of the arc cut into the face (soffit). legs: the
    straight length at each end, where the joints are laid out along the
    end's tangent (0 = auto: the section size in the plane of the curve).

    CRUCK (a cruck blade, piece 18; docs/cruck-sources.md): two straight
    legs meeting at an elbow and a circular bend of ``radius`` between
    them, tangent to both. The elbow (where the leg lines meet) lies
    ``elbow`` along the chord from Start and ``rise`` off it towards the
    ``toward`` face; ``radius`` 0 = auto (CRUCK_RADIUS_OF_DEPTH x the
    section size in the plane of the bend, chosen). Joints may sit on the
    side of either straight leg, not on the bend.

    ``head`` (CRUCK only, piece 21): the head leg's depth, 0 = the member's
    own (a blade as deep at the head as at the foot). A smaller one tapers
    the blade: the foot leg keeps the full depth, the head leg is a prism
    of the head depth on the same axis, and the bend narrows between them,
    its outer and inner faces circular arcs each tangent to the faces of
    both legs (radii R + d / 2 and R - d / 2, d the foot depth), so every
    joint on either leg still sees a plain prism."""
    kind: str = STRAIGHT
    toward: str = "+z"
    rise: float = 0.0
    legs: float = 0.0
    elbow: float = 0.0
    radius: float = 0.0
    head: float = 0.0


CRUCK_RADIUS_OF_DEPTH = 5.0    # auto bend radius of a cruck blade (chosen)


def cruck_curve(straight, elbow, radius=0.0, label="member", head=0.0):
    """Curve of a cruck blade from its straight chord frame and its elbow
    point (global): None when the elbow lies on the chord. Raises when the
    elbow is out of the plane of the blade's depth (its y)."""
    d = Vec.of(elbow) - straight.start
    along, off_y, off_z = d.dot(straight.x), d.dot(straight.y), d.dot(straight.z)
    if abs(off_y) > 1e-6 * max(1.0, straight.length):
        raise ValueError("%s: the cruck blade's elbow lies %.3f mm out of the plane of "
                         "its depth (its y); put it in the blade's plane" % (label, off_y))
    if abs(off_z) <= TOL:
        return None
    if head < -TOL or head > straight.height + TOL:
        raise ValueError("%s: head depth %.1f must lie between 0 (no taper) and the "
                         "blade's depth %.1f" % (label, head, straight.height))
    if head >= straight.height - TOL:
        head = 0.0
    return Curve(CRUCK, "+z" if off_z > 0 else "-z", abs(off_z), 0.0, along, radius,
                 max(head, 0.0))


def is_bent(f):
    """True for a member whose axis bends (arched axis, cruck blade)."""
    return f.curve is not None and f.curve.kind in BENT_KINDS


def _face_axes(f, face):
    """(outward unit normal of a section face, half size there, the other
    section axis, its full size)."""
    sign = 1.0 if face[0] == "+" else -1.0
    if face[1] == "z":
        return f.z * sign, f.height / 2, f.y, f.width
    return f.y * sign, f.width / 2, f.z, f.height


def curve_legs(f):
    c = f.curve
    _g, half, _o, _os = _face_axes(f, c.toward)
    return c.legs if c.legs > 0 else 2 * half


@dataclass(frozen=True)
class Arc:
    """Axis of an ARCHED_AXIS member: straight leg Start -> p0 along t0,
    circular arc p0 -> p1 about ``centre`` (axis ``k``, radius, swept angle
    ``2 phi``), straight leg p1 -> End along t1. Beyond its ends the member
    runs on straight along the end tangent (a joint may extend it)."""
    g: Vec          # unit direction the arch bows towards (chord frame)
    k: Vec          # unit bend axis: t0 turned about k by 2 phi gives t1
    phi: float      # angle between each leg and the chord (radians)
    legs: float
    radius: float
    centre: Vec
    p0: Vec
    p1: Vec
    t0: Vec
    t1: Vec

    def point(self, theta):
        """Axis point at angle theta (0..2 phi) along the arc from p0."""
        return self.centre + (self.p0 - self.centre).rotated(self.k, math.degrees(theta))

    @property
    def arc_length(self):
        return self.radius * 2 * self.phi

    def axis_length(self):
        return 2 * self.legs + self.arc_length


def _arch_rise(c, e, phi):
    s, co = math.sin(phi), math.cos(phi)
    return e * s + (c - 2 * e * co) * (1 - co) / (2 * s)


def arc_of(f):
    """Arc of an ARCHED_AXIS member frame (raises ValueError if its rise
    cannot be drawn with its straight legs)."""
    cv = f.curve
    g, _half, _o, _os = _face_axes(f, cv.toward)
    c, e, rise = f.length, curve_legs(f), cv.rise
    if 2 * e >= c - TOL:
        raise ValueError("straight ends (2 x %.1f) leave no room for the arch on a "
                         "%.1f chord" % (e, c))
    hi = math.pi / 2 - 1e-9     # 2 e < c, so every leg angle leaves a chord
    if rise >= _arch_rise(c, e, hi) - TOL:
        raise ValueError("rise %.1f is too big for a %.1f chord with %.1f straight ends"
                         % (rise, c, e))
    lo = 1e-12
    for _ in range(200):
        mid = (lo + hi) / 2
        if _arch_rise(c, e, mid) < rise:
            lo = mid
        else:
            hi = mid
    phi = (lo + hi) / 2
    co, si = math.cos(phi), math.sin(phi)
    t0 = f.x * co + g * si
    t1 = f.x * co - g * si
    p0 = f.start + t0 * e
    p1 = f.end - t1 * e
    radius = (c - 2 * e * co) / (2 * si)
    centre = f.start + f.x * (c / 2) + g * (rise - radius)
    k = g.cross(f.x).normalized()
    return Arc(g, k, phi, e, radius, centre, p0, p1, t0, t1)


@dataclass(frozen=True)
class Bend:
    """Axis of a bent member (ARCHED_AXIS or CRUCK) as straight leg Start
    -> p0 along t0, circular arc p0 -> p1 about ``centre`` (axis ``k``,
    ``radius``, swept ``angle`` radians: t0 turned about k by angle gives
    t1), straight leg p1 -> End along t1. ``knee``: where the two leg lines
    meet (the elbow of a cruck blade). leg0 / leg1: the straight lengths."""
    k: Vec
    angle: float
    radius: float
    centre: Vec
    p0: Vec
    p1: Vec
    t0: Vec
    t1: Vec
    leg0: float
    leg1: float
    knee: Vec

    @property
    def arc_length(self):
        return self.radius * self.angle

    def axis_length(self):
        return self.leg0 + self.arc_length + self.leg1


def _signed_angle(u, v, k):
    return math.atan2(u.cross(v).dot(k), u.dot(v))


def bend_of(f):
    """Bend of a bent member frame (raises ValueError if it cannot be
    drawn)."""
    cv = f.curve
    if cv.kind == ARCHED_AXIS:
        a = arc_of(f)
        knee = a.p0 + a.t0 * (a.radius * math.tan(a.phi))
        return Bend(a.k, 2 * a.phi, a.radius, a.centre, a.p0, a.p1, a.t0, a.t1,
                    a.legs, a.legs, knee)
    if cv.kind != CRUCK:
        raise ValueError("member is not bent")
    g, half, _o, _os = _face_axes(f, cv.toward)
    if cv.rise <= TOL:
        raise ValueError("a cruck blade needs its elbow off the line from foot to head")
    knee = f.start + f.x * cv.elbow + g * cv.rise
    u0, u1 = knee - f.start, f.end - knee
    l0, l1 = u0.length, u1.length
    if l0 < TOL or l1 < TOL:
        raise ValueError("the elbow coincides with an end of the blade")
    t0, t1 = u0 / l0, u1 / l1
    k = t0.cross(t1)
    if k.length < 1e-9:
        raise ValueError("the elbow lies on the line from foot to head")
    k = k.normalized()
    angle = _signed_angle(t0, t1, k)
    radius = cv.radius if cv.radius > 0 else CRUCK_RADIUS_OF_DEPTH * 2 * half
    if radius <= half + TOL:
        raise ValueError("bend radius %.1f is not larger than half the blade's depth "
                         "(%.1f): the inside of the bend would fold" % (radius, half))
    tan_len = radius * math.tan(angle / 2)
    for leg, name in ((l0, "foot"), (l1, "head")):
        if tan_len >= leg - TOL:
            raise ValueError("bend radius %.1f needs %.1f of straight %s leg either side "
                             "of the elbow; that leg is only %.1f long"
                             % (radius, tan_len, name, leg))
    p0 = knee - t0 * tan_len
    p1 = knee + t1 * tan_len
    centre = p0 + k.cross(t0) * radius
    return Bend(k, angle, radius, centre, p0, p1, t0, t1, l0 - tan_len, l1 - tan_len,
                knee)


def _turned_frame(f, x_new, k, start, length, height=None):
    """f's section axes turned about k by the angle that takes f.x to
    x_new, as a straight frame from ``start`` along x_new."""
    deg = math.degrees(_signed_angle(f.x, x_new, k))
    return MemberFrame(start, x_new, f.y.rotated(k, deg), f.z.rotated(k, deg),
                       length, f.width, f.height if height is None else height)


def head_depth(f):
    """Depth of a cruck blade's head leg (its own depth when not tapered)."""
    cv = f.curve
    if cv is not None and cv.kind == CRUCK and cv.head > 0:
        return cv.head
    return f.height


def leg_frame(f, which):
    """Straight frame of one leg of a bent member: 0 the leg at Start, 1
    the leg at End. A cruck blade's leg frames run from the foot to the
    elbow (knee) and from the knee to the head, so a joint on the side of a
    leg is laid out in it exactly; an arched brace's are the chord-long
    tangent frames of ``end_frame``."""
    if f.curve is not None and f.curve.kind == ARCHED_AXIS:
        return end_frame(f, bool(which))
    b = bend_of(f)
    if which:
        return _turned_frame(f, b.t1, b.k, b.knee, (f.end - b.knee).length,
                             head_depth(f))
    return _turned_frame(f, b.t0, b.k, f.start, (b.knee - f.start).length)


def end_frame(f, at_end):
    """Straight frame a joint at one end of a member is laid out in. A
    straight member is its own frame; an arched member's end frame runs
    along the end's tangent (the straight leg), so every joint type works
    on curved braces unchanged; a cruck blade's is its leg frame."""
    if not is_bent(f):
        return f
    if f.curve.kind == CRUCK:
        return leg_frame(f, 1 if at_end else 0)
    a = arc_of(f)
    deg = math.degrees(a.phi) * (1.0 if at_end else -1.0)
    x = f.x.rotated(a.k, deg)
    y = f.y.rotated(a.k, deg)
    z = f.z.rotated(a.k, deg)
    start = f.end - x * f.length if at_end else f.start
    return MemberFrame(start, x, y, z, f.length, f.width, f.height)


def leg_of(f, partner):
    """Which leg (0 or 1) of a cruck blade a partner member meets: the leg
    whose segment (foot to knee, knee to head) the partner's axis passes
    nearest, measured at the closest points within the segments."""
    best = None
    for which in (0, 1):
        lf = leg_frame(f, which)
        cr = lf.x.cross(partner.x)
        if cr.length < 1e-9:
            off = partner.start - lf.start
            d = (off - lf.x * off.dot(lf.x)).length
            t = min(max(off.dot(lf.x), 0.0), lf.length)
        else:
            t, u = _closest_params(lf.start, lf.x, partner.start, partner.x)
            t = min(max(t, 0.0), lf.length)
            q = lf.start + lf.x * t
            d = ((q - partner.start) - partner.x * (q - partner.start).dot(partner.x)).length
        if best is None or d < best[0] - TOL:
            best = (d, which)
    return best[1]


def joint_frames(a, b, label="joint"):
    """The straight frames a joint between two member frames is laid out
    in, and the leg of each it sits on: (fa, fb, leg_a, leg_b). An arched
    brace is replaced by the tangent frame of the end that meets the other
    member (it takes joints at its ends only); a cruck blade by the frame
    of the leg the other member meets (ends or sides). Leg is None for a
    straight member."""
    def bent(f):
        return is_bent(f)
    if not (bent(a) or bent(b)):
        return a, b, None, None

    def straightened(f, other):
        if f.curve.kind == CRUCK:
            which = leg_of(f, other)
            return leg_frame(f, which), which
        return f, None
    sa, la = straightened(a, b) if bent(a) else (a, None)
    sb, lb = straightened(b, a) if bent(b) else (b, None)
    conn = connect(sa, sb)
    out = []
    for f, s, leg, at in ((a, sa, la, conn.a_end), (b, sb, lb, conn.b_end)):
        if bent(f) and f.curve.kind == ARCHED_AXIS:
            if at is None:
                raise ValueError("%s: a curved member takes joints at its ends only"
                                 % label)
            s, leg = end_frame(f, at), (1 if at else 0)
        elif bent(f) and at is not None and leg != (1 if at else 0):
            raise ValueError("%s: the joint sits at the %s end of the cruck blade's %s "
                             "leg, at the bend; move it onto a straight leg"
                             % (label, "upper" if at else "lower",
                                "head" if leg else "foot"))
        out.append((s, leg))
    return out[0][0], out[1][0], out[0][1], out[1][1]


@dataclass(frozen=True)
class TaperedBend:
    """The bend of a tapered cruck blade (Curve.head): a profile in the
    plane of the bend through the axis, extruded ``width`` across it along
    ``o`` (centred). ``loop``: the profile's boundary as ("line", a, b) and
    ("arc", a, b, centre, radius) pieces in order, closed. ``s0`` / ``s1``:
    where the foot leg's prism ends (along t0 from Start) and the head
    leg's begins (along t1 from the knee). ``arcs``: (start point, centre)
    of the outer and inner arc, each swept ``angle`` about ``k``."""
    loop: tuple
    o: Vec
    width: float
    k: Vec
    angle: float
    arcs: tuple
    s0: float
    s1: float
    q0: Vec
    q1: Vec

    def area(self):
        """Exact area of the profile (Green's theorem, arcs integrated)."""
        e1 = self.arcs[0][0] - self.arcs[0][1]
        e1 = e1.normalized()
        e2 = self.k.cross(e1)
        org = self.arcs[0][1]

        def uv(p):
            d = p - org
            return d.dot(e1), d.dot(e2)
        tot = 0.0
        for piece in self.loop:
            (ax, ay), (bx, by) = uv(piece[1]), uv(piece[2])
            if piece[0] == "line":
                tot += ax * by - bx * ay
                continue
            cx, cy = uv(piece[3])
            r = piece[4]
            fa = math.atan2(ay - cy, ax - cx)
            fb = math.atan2(by - cy, bx - cx)
            dphi = (fb - fa + math.pi) % (2 * math.pi) - math.pi
            fb = fa + dphi
            tot += (r * r * dphi + r * (cx * (math.sin(fb) - math.sin(fa))
                                        - cy * (math.cos(fb) - math.cos(fa))))
        return abs(tot) / 2.0


def taper_of(f):
    """TaperedBend of a tapered cruck blade, None when not tapered. Raises
    ValueError when the narrowing bend does not fit between the legs."""
    cv = f.curve
    if cv is None or cv.kind != CRUCK or cv.head <= 0:
        return None
    b = bend_of(f)
    g, half, o, osize = _face_axes(f, cv.toward)
    d0, dh = 2 * half, cv.head
    n0, n1 = b.k.cross(b.t0), b.k.cross(b.t1)
    R = b.radius
    s_n1t0 = b.t0.dot(n1)

    def centre(r, off0, off1):
        # distance r inside both face lines: off = the face's offset from
        # the axis along n (+ inner, - outer)
        u = off0 + r
        v = (off1 + r - u * n0.dot(n1)) / s_n1t0
        return b.knee + n0 * u + b.t0 * v
    l0 = (b.knee - f.start).length
    l1 = (f.end - b.knee).length
    ro, ri = R + d0 / 2, R - d0 / 2
    co = centre(ro, -d0 / 2, -dh / 2)
    ci = centre(ri, d0 / 2, dh / 2)
    to0, ti0 = co - n0 * ro, ci - n0 * ri          # tangent points on the foot leg
    to1, ti1 = co - n1 * ro, ci - n1 * ri          # and on the head leg
    s0 = min((to0 - f.start).dot(b.t0), (ti0 - f.start).dot(b.t0))
    s1 = max((to1 - b.knee).dot(b.t1), (ti1 - b.knee).dot(b.t1))
    if s0 <= TOL or s1 >= l1 - TOL or s0 >= l0 - TOL or s1 <= -(l0 - TOL):
        raise ValueError("the tapered bend (radius %.1f, depth %.1f to %.1f) does not "
                         "fit between the blade's legs; make the bend radius smaller"
                         % (R, d0, dh))
    q0 = f.start + b.t0 * s0
    q1 = b.knee + b.t1 * s1
    A = q0 - n0 * (d0 / 2)
    F = q0 + n0 * (d0 / 2)
    D = q1 - n1 * (dh / 2)
    E = q1 + n1 * (dh / 2)
    loop = []
    for piece in (("line", A, to0), ("arc", to0, to1, co, ro), ("line", to1, D),
                  ("line", D, E), ("line", E, ti1), ("arc", ti1, ti0, ci, ri),
                  ("line", ti0, F), ("line", F, A)):
        if piece[0] == "line" and (piece[2] - piece[1]).length < 1e-9:
            continue
        loop.append(piece)
    return TaperedBend(tuple(loop), o, osize, b.k, b.angle, ((to0, co), (ti0, ci)),
                       s0, s1, q0, q1)


def straight_limits(f):
    """Where a bent member's straight leg prisms end: (point on the foot
    leg's axis, unit t0, point on the head leg's axis, unit t1). The bend's
    tangent points, or for a tapered cruck blade the ends of the narrowing
    bend."""
    b = bend_of(f)
    tb = taper_of(f) if f.curve.kind == CRUCK else None
    if tb is None:
        return b.p0, b.t0, b.p1, b.t1
    return tb.q0, b.t0, tb.q1, b.t1


@dataclass(frozen=True)
class CurvedBody:
    """Body of a bent member (ARCHED_AXIS or CRUCK) between two planes
    (None: the nominal square end): leg prism, swept arc, leg prism. The
    planes must cut the legs (a shoulder on the curve itself raises
    ValueError)."""
    frame: MemberFrame
    start_plane: Plane = None
    end_plane: Plane = None

    def parts(self):
        f = self.frame
        b = bend_of(f)
        corners = rect_corners(0.0, 0.0, f.width, f.height)
        f0, f1 = end_frame(f, False), end_frame(f, True)
        sp = self.start_plane or Plane(f.start, b.t0)
        ep = self.end_plane or Plane(f.end, b.t1)
        tb = taper_of(f) if f.curve.kind == CRUCK else None
        q0, q1 = (b.p0, b.p1) if tb is None else (tb.q0, tb.q1)
        corners1 = corners if tb is None else rect_corners(0.0, 0.0, f1.width, f1.height)
        try:
            leg0 = clipped_prism(f.start, b.t0, f0.y, f0.z, corners, sp, Plane(q0, b.t0))
            leg1 = clipped_prism(f.end, b.t1, f1.y, f1.z, corners1, Plane(q1, b.t1), ep)
        except ValueError:
            raise ValueError("a joint's shoulder cuts into the curved part of the member; "
                             "make its straight %s longer (now %.1f and %.1f)"
                             % ("legs" if f.curve.kind == CRUCK else "ends",
                                b.leg0, b.leg1)) from None
        if tb is not None:
            return leg0, tb, leg1
        section = tuple(b.p0 + f0.y * u + f0.z * v for u, v in corners)
        return leg0, (section, b.centre, b.k, b.angle), leg1

    def volume(self):
        """Exact: the legs are hexahedra, the arc a rectangle swept about
        the bend axis with its centroid on the arc (Pappus)."""
        leg0, mid, leg1 = self.parts()
        if isinstance(mid, TaperedBend):
            return leg0.volume() + leg1.volume() + mid.area() * mid.width
        b = bend_of(self.frame)
        return (leg0.volume() + leg1.volume()
                + self.frame.width * self.frame.height * b.arc_length)

    def circles(self):
        """(point, centre, axis, angle): the bend's edges, each the point
        swept about the axis through the centre by the angle."""
        _l0, mid, _l1 = self.parts()
        if isinstance(mid, TaperedBend):
            out = []
            for p, c in mid.arcs:
                for sgn in (0.5, -0.5):
                    off = mid.o * (sgn * mid.width)
                    out.append((p + off, c + off, mid.k, mid.angle))
            return out
        section, centre, axis, angle = mid
        return [(p, centre, axis, angle) for p in section]

    def arc_points(self, dirs=(), n=32):
        """Points of the swept arc's corner circles: n + 1 samples each,
        plus, for every unit direction in ``dirs``, the exact extreme of
        each circle along it within the sweep (so a bounding box taken
        along those directions is exact)."""
        pts = []
        for p, centre, axis, angle in self.circles():
            for i in range(n + 1):
                pts.append(centre + (p - centre).rotated(axis, math.degrees(angle) * i / n))
            r = p - centre
            r = r - axis * r.dot(axis)
            c = p - r
            if r.length < EPS:
                continue
            e1 = r.normalized()
            e2 = axis.cross(e1)
            for d in dirs:
                for sgn in (1.0, -1.0):
                    th = math.atan2(sgn * d.dot(e2), sgn * d.dot(e1))
                    if th < 0:
                        th += 2 * math.pi
                    if th <= angle + 1e-12:
                        pts.append(c + (e1 * math.cos(th) + e2 * math.sin(th)) * r.length)
        return pts


@dataclass(frozen=True)
class Soffit:
    """Arc cut into one face of an ARCHED_SOFFIT member (Fig 5.28): the
    face is cut to a circular arc that leaves the face ``legs`` from each
    nominal end and is ``rise`` deep at mid length. ``tool`` is the cutting
    cylinder; ``removed`` the volume it takes out of the plain box."""
    tool: Cyl
    radius: float
    chord: float
    removed: float
    centre: Vec
    g: Vec


def soffit_of(f):
    cv = f.curve
    g, half, o, osize = _face_axes(f, cv.toward)
    e = curve_legs(f)
    chord = f.length - 2 * e
    if chord <= TOL:
        raise ValueError("straight ends (2 x %.1f) leave no room for the arched "
                         "soffit on a %.1f member" % (e, f.length))
    s = cv.rise
    if s >= 2 * half - TOL:
        raise ValueError("soffit rise %.1f leaves no timber (member %.1f deep there)"
                         % (s, 2 * half))
    radius = (chord * chord / 4 + s * s) / (2 * s)
    centre = f.start + f.x * (f.length / 2) + g * (half + radius - s)
    tool = Cyl(centre - o * (osize / 2 + 1.0), centre + o * (osize / 2 + 1.0), radius)
    theta = 2 * math.asin(min(1.0, chord / (2 * radius)))
    removed = osize * radius * radius * (theta - math.sin(theta)) / 2
    return Soffit(tool, radius, chord, removed, centre, g)


# ------------------------------------------------------------ tile frame
@dataclass(frozen=True)
class Frame:
    """Affine connection frame, the compas_wood "Tile" idea: a joint type
    describes its solids once in local (a, b, c) coordinates and the frame
    maps them onto the connection (shear and scale included, since the
    axes need not be orthogonal or unit length). An affine map keeps
    planar faces planar and convex solids convex."""
    origin: Vec
    e1: Vec
    e2: Vec
    e3: Vec

    def pt(self, a, b, c):
        return self.origin + self.e1 * a + self.e2 * b + self.e3 * c

    def prism(self, quad, c0, c1):
        """Hexa from a quadrilateral (four (a, b) corners in cyclic order)
        swept along e3 from c0 to c1."""
        return Hexa(tuple(self.pt(a, b, c0) for a, b in quad)
                    + tuple(self.pt(a, b, c1) for a, b in quad))

    def box(self, a0, a1, b0, b1, c0, c1):
        return self.prism(((a0, b0), (a1, b0), (a1, b1), (a0, b1)), c0, c1)


# ------------------------------------------------------------ SAT overlap
def _axes(verts, faces):
    normals, edges = [], []
    for f in faces:
        n = Vec()
        for i in range(len(f)):  # Newell's method, any planar polygon
            a, b = verts[f[i]], verts[f[(i + 1) % len(f)]]
            n = n + Vec((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x),
                        (a.x - b.x) * (a.y + b.y))
        if n.length > EPS:
            _add_dir(normals, n.normalized())
        for i in range(len(f)):
            e = verts[f[(i + 1) % len(f)]] - verts[f[i]]
            if e.length > EPS:
                _add_dir(edges, e.normalized())
    return normals, edges


def _add_dir(dirs, d):
    for o in dirs:
        if abs(abs(o.dot(d)) - 1.0) < 1e-9:
            return
    dirs.append(d)


def convex_overlap(a, b, tol=TOL):
    """True if two convex core solids (Hexa, Poly, Cyl) share interior
    volume; touching faces do not count. Separating axis theorem."""
    va, fa = _convex(a)
    vb, fb = _convex(b)
    na, ea = _axes(va, fa)
    nb, eb = _axes(vb, fb)
    axes = na + nb
    for e1 in ea:
        for e2 in eb:
            c = e1.cross(e2)
            if c.length > 1e-6:
                axes.append(c.normalized())
    for ax in axes:
        pa = [ax.dot(p) for p in va]
        pb = [ax.dot(p) for p in vb]
        if max(pa) <= min(pb) + tol or max(pb) <= min(pa) + tol:
            return False
    return True


hexa_overlap = convex_overlap  # step 1 name


def line_box_span(frame, p, d):
    """Parameter range (s0, s1) of the line p + s d inside a member's box
    (slab method), or None if the line misses it."""
    ex = line_box_exits(frame, p, d)
    return None if ex is None else (ex[0], ex[2])


def line_box_exits(frame, p, d):
    """(s0, n0, s1, n1): where the line p + s d enters and leaves a
    member's box and the outward normals of the faces it crosses there,
    or None if it misses the box."""
    axes = (frame.x, frame.y, frame.z)
    lo, hi, nlo, nhi = -math.inf, math.inf, None, None
    lp = frame.to_local(p)
    ld = Vec(d.dot(frame.x), d.dot(frame.y), d.dot(frame.z))
    bounds = ((0.0, frame.length), (-frame.width / 2, frame.width / 2),
              (-frame.height / 2, frame.height / 2))
    for k in range(3):
        a, b = bounds[k]
        if abs(ld[k]) < EPS:
            if not (a - TOL <= lp[k] <= b + TOL):
                return None
            continue
        s0, s1 = (a - lp[k]) / ld[k], (b - lp[k]) / ld[k]
        n0, n1 = -axes[k], axes[k]
        if s0 > s1:
            s0, s1, n0, n1 = s1, s0, n1, n0
        if s0 > lo:
            lo, nlo = s0, n0
        if s1 < hi:
            hi, nhi = s1, n1
    if hi - lo < TOL:
        return None
    return lo, nlo, hi, nhi




# ------------------------------------------------------------ connections
# How two members meet, from their parameters only. The joint library is
# organised by this (compas_wood categories): each joint type lists the
# kinds it can make, and the GUI offers only those.
END_SIDE = "end-side"      # the first member's end meets the second's side
SIDE_END = "side-end"      # mirror of END_SIDE
CROSSING = "side-side"     # members cross, both continue past the crossing
CORNER = "end-end"         # both ends meet at an angle (L corner)
COLLINEAR = "collinear"    # same axis, ends facing (splice)
PARALLEL = "parallel"      # parallel axes that are not collinear: no joint
KIND_LABELS = {
    END_SIDE: "end to side", SIDE_END: "side to end", CROSSING: "crossing",
    CORNER: "corner (end to end)", COLLINEAR: "collinear (end to end)",
    PARALLEL: "parallel, not collinear",
}
MIRROR = {END_SIDE: SIDE_END, SIDE_END: END_SIDE}


@dataclass(frozen=True)
class Connection:
    kind: str
    a_end: object      # True: A's End, False: A's Start, None: A's side
    b_end: object
    ta: float          # parameter of the closest point on A's axis
    tb: float
    gap: float         # distance between the axes at those points


def _half_extent(p, q):
    """Half length of p's axis inside q's (infinite) section prism."""
    lims = []
    for ax, half in ((q.y, q.width / 2), (q.z, q.height / 2)):
        c = abs(p.x.dot(ax))
        if c > EPS:
            lims.append(half / c)
    return min(lims) if lims else math.inf


def _end_or_side(p, t, e):
    """None if q crosses p's side clear of both ends, else the nearer end
    (True: End)."""
    if e + TOL < t < p.length - e - TOL:
        return None
    return t > p.length / 2


def connect(a, b):
    """Classify how members a and b meet (see the kind constants)."""
    cr = a.x.cross(b.x)
    if cr.length < 1e-9:
        off = (b.start - a.start)
        dist = (off - a.x * off.dot(a.x)).length
        if dist > 1e-3:
            return Connection(PARALLEL, None, None, 0.0, 0.0, dist)
        b0 = (b.start - a.start).dot(a.x)
        b1 = (b.end - a.start).dot(a.x)
        a_end = (b0 + b1) / 2 > a.length / 2
        # B's end nearer to A's facing end
        face = a.length if a_end else 0.0
        b_end = abs(b1 - face) < abs(b0 - face)
        return Connection(COLLINEAR, a_end, b_end, face, b1 if b_end else b0, dist)
    ta, tb = _closest_params(a.start, a.x, b.start, b.x)
    gap = ((a.start + a.x * ta) - (b.start + b.x * tb)).length
    ea = _end_or_side(a, ta, _half_extent(a, b))
    eb = _end_or_side(b, tb, _half_extent(b, a))
    if ea is None and eb is None:
        kind = CROSSING
    elif ea is None:
        kind = SIDE_END
    elif eb is None:
        kind = END_SIDE
    else:
        kind = CORNER
    return Connection(kind, ea, eb, ta, tb, gap)


# ------------------------------------------------------------- proportions
# PLACEHOLDER proportions: the step 2 defaults. Since step 3 no joint type
# reads this table directly; traditions.PLACEHOLDER ("Placeholder (step
# 2)") serves these values through the tradition interface, so files made
# before step 3 rebuild identically. The ratios are simple and deliberately unopinionated,
# not taken from any one tradition:
#   tenon thickness = 1/3 of the tenon member width
#   tenon width     = 2/3 of the tenon member height
#   blind length    = 2/3 of the depth available behind the shoulder
#
# Step 2 added the entries below. Each is a placeholder too, but anchored
# in a cited source where one was found (sources and what was verified
# versus chosen: CLAUDE.md, "Step 2 joint library").
INCH = 25.4
PLACEHOLDER_PROPORTIONS = {
    "thickness_of_width": 1.0 / 3.0,
    "tenon_width_of_height": 2.0 / 3.0,
    "blind_length_of_available": 2.0 / 3.0,
    # pegs: 1 in. pegs in 2 in. tenons are the TFG test standard -> D = T/2
    "peg_diameter_of_thickness": 0.5,
    # edge distance from the mortise face: 2D (oak, SYP) to 2.5D (Douglas
    # fir), TFEC research report 92 table 2-3; 2.5D chosen
    "peg_distance_of_diameter": 2.5,
    # relish behind the peg (end distance): 2D minimum (same table); less
    # is warned about, not refused
    "peg_relish_of_diameter": 2.0,
    # peg spacing 2.5D (same table, oak and Douglas fir); closer is warned
    "peg_spacing_of_diameter": 2.5,
    # drawbore 1/8 in. towards the shoulder (Beemer, FHB 2012; TFG tests)
    "drawbore_offset": INCH / 8,
    # tusk (keyed through) tenon: projection chosen as 2.5 T (Rettie: "4 or
    # 5 inches to spare" on 2 in. tenons); key through the thickness, hole
    # length along the tenon 1.1 T (TFEC 2018-08A key depth >= 1.1 T); hole
    # width a third of the tenon width (chosen); taper 1 in 12 (TFEC: 1:12
    # or shallower); inner side of the hole 1/16 in. inside the far face
    # (chosen: no source gives a figure)
    "tusk_projection_of_thickness": 2.5,
    "wedge_hole_length_of_thickness": 1.1,
    "wedge_hole_width_of_tenon_width": 1.0 / 3.0,
    "wedge_slope": 12.0,
    "wedge_draw": INCH / 16,
    "tusk_relish_min": INCH / 2,   # Woodsmith: 1/2 in. beyond the wedge hole
    # scarf: 4 x depth (Sobon, halved and bladed scarf, the only stated
    # ratio found); square butts 1 1/2 in. (Sobon, stop-splayed scarf),
    # at most a quarter of the depth; 1 in. pins (Sobon)
    "scarf_length_of_depth": 4.0,
    "scarf_butt": 1.5 * INCH,
    "scarf_butt_max_of_depth": 0.25,
    "scarf_peg_diameter": INCH,
}


@dataclass
class JointParams:
    """Square-cut mortise and tenon. Lengths in mm; 0 means 'auto': the
    joint's tradition (traditions.py) supplies the value; without one, the
    step 2 placeholder (PLACEHOLDER_PROPORTIONS)."""
    through: bool = True
    thickness: float = 0.0        # tenon size along the tenon member's y
    tenon_width: float = 0.0      # tenon size along the tenon member's z
    tenon_length: float = 0.0     # blind only, along the tenon axis
    thickness_offset: float = 0.0  # tenon centre shift along member y
    width_offset: float = 0.0     # tenon centre shift along member z
    shoulder_depth: float = 0.0   # housing: whole section let in (normal depth)
    mortise_clearance: float = 0.0  # blind mortise deeper than the tenon (0 = auto)
    tenon_face: str = "Centred"   # or "+y face" / "-y face": set the tenon
                                  # the tradition's face distance from that face;
                                  # "Jowl": centred in the tenon member's jowl
    tenon_align: str = "Member"   # "Member": thickness along the member's y
                                  # (step 1); "Mortise member axis": the tenon's
                                  # long side runs along the mortise member


@dataclass
class JointLayout:
    """Everything the FreeCAD layer needs to build and check one joint."""
    tenon_at_end: bool          # True: tenon on the member's End side
    face_normal: Vec            # outward normal of the receiving face
    face_name: str              # "+y", "-y", "+z", "-z" of the mortise member
    tenon_dir: Vec              # direction the tenon points (into the mortise)
    cos_entry: float            # 1 for a square entry
    shoulder_plane: Plane       # normal = face_normal, body ends here
    shoulder_point: Vec         # tenon member axis on the shoulder plane
    tenon_axis_point: Vec       # tenon centre line (offsets applied) on it
    available_length: float     # along the axis, shoulder to far face
    thickness: float
    tenon_width: float
    tenon_length: float
    through: bool
    tenon: Hexa                 # added to the tenon member
    mortise: Hexa               # removed from the mortise member (extended)
    mortise_region: Hexa        # same, clipped to the member faces (checks)
    housing: Hexa = None        # removed from the mortise member, if any
    housing_region: Hexa = None
    expected_tenon_volume: float = 0.0
    expected_void: float = 0.0  # mortise + housing volume inside the member
    clearance_volume: float = 0.0  # part of the void the tenon leaves empty
    warnings: list = field(default_factory=list)
    clearance: float = 0.0      # blind mortise clearance used
    thickness_offset: float = 0.0  # tenon centre shift along the member y used
    tenon_frame: object = None  # the tenon member frame the tenon was laid out
                                # in (turned 90 deg by TenonAlign)
    width_offset: float = 0.0   # tenon centre shift along the member z used

    def tenon_cut(self):
        return MemberCut(end=self.tenon_at_end, end_plane=self.shoulder_plane,
                         adds=[self.tenon], warnings=list(self.warnings))

    def mortise_cut(self):
        subs = [self.mortise] + ([self.housing] if self.housing is not None else [])
        regs = [self.mortise_region] + (
            [self.housing_region] if self.housing_region is not None else [])
        return MemberCut(subs=subs, regions=regs, intrusions=[self.tenon],
                         warnings=list(self.warnings))


def _closest_params(p1, d1, p2, d2):
    w = p1 - p2
    a, b, c = d1.dot(d1), d1.dot(d2), d2.dot(d2)
    d, e = d1.dot(w), d2.dot(w)
    den = a * c - b * b
    if abs(den) < 1e-12:
        raise ValueError("member axes are parallel: no end-to-side joint")
    return (b * e - c * d) / den, (a * e - b * d) / den


MIN_COS = 0.2
HOUSING_BREAKOUT = "housing breaks out of a side of the mortise member"  # about 78 deg off square: steeper is refused


def joint_layout(t, m, jp, trad=None):
    """t, m: MemberFrame of the tenon and the mortise member. jp:
    JointParams. trad: the traditions.Tradition that supplies auto values
    (default: the step 2 placeholder). Raises ValueError with a readable
    message when the joint cannot be made."""
    if trad is None:
        from . import traditions
        trad = traditions.PLACEHOLDER
    if jp.tenon_align == "Mortise member axis" and \
            abs(t.y.dot(m.x)) > abs(t.z.dot(m.x)) + 1e-9:
        t = t.turned()
    t1, t2 = _closest_params(t.start, t.x, m.start, m.x)
    tenon_at_end = t1 > t.length / 2
    tdir = t.x if tenon_at_end else -t.x
    q = m.start + m.x * t2
    faces = [(m.y, m.width / 2, "+y"), (-m.y, m.width / 2, "-y"),
             (m.z, m.height / 2, "+z"), (-m.z, m.height / 2, "-z")]
    n, half, fname = max(faces, key=lambda f: f[0].dot(-tdir))
    cos_entry = -tdir.dot(n)
    if cos_entry < MIN_COS:
        raise ValueError("tenon member meets the mortise member too obliquely "
                         "(%.0f deg off square)" % math.degrees(math.acos(max(-1, min(1, cos_entry)))))
    depth_total = 2 * half
    near = q + n * half

    def plane_at(depth):
        return Plane(near - n * depth, n)

    sd = float(jp.shoulder_depth)
    if sd < 0:
        raise ValueError("shoulder depth must not be negative")
    if sd >= depth_total - TOL:
        raise ValueError("shoulder depth %.1f leaves no room for a tenon "
                         "(mortise member is %.1f deep there)" % (sd, depth_total))
    sh_plane = plane_at(sd)
    s_par = _line_plane(t.start, tdir, sh_plane)
    s_pt = t.start + tdir * s_par
    available = (depth_total - sd) / cos_entry

    thickness = jp.thickness or trad.get("tenon_thickness", width=t.width)
    twidth = jp.tenon_width or trad.get("tenon_width", height=t.height)
    oy, oz = float(jp.thickness_offset), float(jp.width_offset)
    if not oy and jp.tenon_face in ("+y face", "-y face"):
        fd = trad.get("tenon_face_distance", width=t.width, thickness=thickness)
        oy = t.width / 2 - fd - thickness / 2
        if jp.tenon_face == "-y face":
            oy = -oy
    # room across the section: the plain section, plus the jowl on its side
    ylim = [-t.width / 2, t.width / 2]
    zlim = [-t.height / 2, t.height / 2]
    jw = t.jowl
    if jw is not None and jw.at_end == tenon_at_end:
        k = (0 if jw.face[0] == "-" else 1)
        lim = zlim if jw.face[1] == "z" else ylim
        lim[k] += jw.size if k else -jw.size
    if jp.tenon_face == "Jowl":
        # TRADA p50 Fig 5.31: the jowl carries the tenon into the tie beam
        if jw is None or jw.at_end != tenon_at_end:
            raise ValueError("TenonFace Jowl needs a jowl at the tenon end of the "
                             "tenon member")
        sgn = 1.0 if jw.face[0] == "+" else -1.0
        if jw.face[1] == "z":
            twidth = jp.tenon_width or min(trad.get("tenon_width", height=jw.size), jw.size)
            if not oz:
                oz = sgn * (t.height / 2 + jw.size / 2)
        else:
            thickness = jp.thickness or min(trad.get("tenon_thickness", width=jw.size),
                                            jw.size)
            if not oy:
                oy = sgn * (t.width / 2 + jw.size / 2)
    if oy - thickness / 2 < ylim[0] - TOL or oy + thickness / 2 > ylim[1] + TOL:
        raise ValueError("tenon thickness %.1f with offset %.1f leaves the "
                         "%.1f wide member" % (thickness, oy, t.width))
    if oz - twidth / 2 < zlim[0] - TOL or oz + twidth / 2 > zlim[1] + TOL:
        raise ValueError("tenon width %.1f with offset %.1f leaves the "
                         "%.1f high member" % (twidth, oz, t.height))
    clearance = 0.0
    if jp.through:
        length = available
    else:
        clearance = float(jp.mortise_clearance or trad.get("mortise_clearance"))
        length = jp.tenon_length or trad.get("blind_length", available=available,
                                             clearance=clearance)
        if length <= TOL:
            raise ValueError("no room for a blind tenon (%.1f available)" % available)
        if length * cos_entry + clearance >= depth_total - sd - TOL:
            raise ValueError("blind tenon (%.1f) plus clearance reaches the far face "
                             "(%.1f available)" % (length, available))
    ln = length * cos_entry  # normal depth of the tenon

    # tenon centre line: offsets in the tenon member's own y/z, so they
    # mean the same at either end of the member
    t_corners = rect_corners(oy, oz, thickness, twidth)
    tenon = clipped_prism(s_pt, tdir, t.y, t.z, t_corners,
                          plane_at(sd), plane_at(sd + ln))
    far_cut = depth_total + 1.0 if jp.through else sd + ln + clearance
    far_region = depth_total if jp.through else far_cut
    # mortise starts 1 mm outside the face so the cut never leaves a skin
    mortise = clipped_prism(s_pt, tdir, t.y, t.z, t_corners,
                            plane_at(-1.0), plane_at(far_cut))
    mortise_region = clipped_prism(s_pt, tdir, t.y, t.z, t_corners,
                                   plane_at(0.0), plane_at(far_region))
    housing = housing_region = None
    s_corners = rect_corners(0.0, 0.0, t.width, t.height)
    if sd > 0:
        housing = clipped_prism(s_pt, tdir, t.y, t.z, s_corners,
                                plane_at(-1.0), plane_at(sd))
        housing_region = clipped_prism(s_pt, tdir, t.y, t.z, s_corners,
                                       plane_at(0.0), plane_at(sd))

    # the tenon must land wholly inside the mortise member (catches axes
    # that no longer meet, or a tenon breaking out of a side face or past
    # the member's end). Convex, so checking the vertices is enough.
    out = [p for p in tenon.vertices if not m.contains(p)]
    if out:
        raise ValueError("tenon breaks out of the mortise member "
                         "(%d of 8 tenon corners outside)" % len(out))
    warnings = []
    if housing_region is not None:
        hout = sum(1 for p in housing_region.vertices if not m.contains(p))
        if hout:
            warnings.append(HOUSING_BREAKOUT)

    tenon_vol = thickness * twidth * length
    void = tenon_vol + t.width * t.height * sd / cos_entry
    clear_vol = 0.0
    if not jp.through:
        clear_vol = thickness * twidth * clearance / cos_entry
        void += clear_vol
    axis_pt = s_pt + t.y * oy + t.z * oz
    return JointLayout(tenon_at_end, n, fname, tdir, cos_entry, sh_plane, s_pt,
                       axis_pt, available, thickness, twidth, length,
                       bool(jp.through), tenon, mortise, mortise_region,
                       housing, housing_region, tenon_vol, void, clear_vol,
                       warnings, clearance, oy, t, oz)


# ----------------------------------------------------------- member body
def member_body(t, start_plane=None, end_plane=None):
    """Hexahedron of the member section between two planes. None means the
    nominal square end at Start / End. A joint's shoulder plane replaces
    the nominal end, so the joint (not the member's end point) decides
    where the member stops: moving a post lengthens or shortens a beam."""
    sp = start_plane or Plane(t.start, t.x)
    ep = end_plane or Plane(t.end, t.x)
    return clipped_prism(t.start, t.x, t.y, t.z,
                         rect_corners(0.0, 0.0, t.width, t.height), sp, ep)


def jowl_solid(t, start_plane=None, end_plane=None):
    """The jowl of a member as a convex solid (a trapezoid in the plane of
    the axis and the growth direction, swept across the section), clipped
    by the same planes as the body; None without a jowl. It shares the
    plain face with the body, so a fuse merges the two."""
    j = t.jowl
    if j is None or j.size <= 0:
        return None
    g, half, o, osize = j.axis(t)
    far = t.length + 10.0 * (t.length + t.width + t.height)   # past any extension
    if j.at_end:
        x_full, x_root, x_out = t.length - j.length, t.length - j.length - j.taper, far
    else:
        x_full, x_root, x_out = j.length, j.length + j.taper, t.length - far
    quad = ((x_root, half), (x_full, half + j.size), (x_out, half + j.size), (x_out, half))
    pts = []
    for oc in (-osize / 2, osize / 2):
        for lx, lg in quad:
            pts.append(t.start + t.x * lx + g * lg + o * oc)
    s = Hexa(tuple(pts))
    sp = start_plane or Plane(t.start, t.x)
    ep = end_plane or Plane(t.end, t.x)
    s0 = _line_plane(t.start, t.x, sp)
    s1 = _line_plane(t.start, t.x, ep)
    mid = t.start + t.x * ((s0 + s1) / 2)
    for pl in (sp, ep):
        s = clip_convex(s, pl, mid)
        if s is None:
            return None
    return s


@dataclass
class MemberCut:
    """What one joint does to one of its members (compas_wood's "Cut").
    Every joint type reduces to one of these per member, so the Timber
    needs no knowledge of joint types."""
    end: object = None           # True: trims/extends the End, False: the Start
    end_plane: Plane = None      # the body stops here instead of the nominal end
    adds: list = field(default_factory=list)        # exact solids fused on
    subs: list = field(default_factory=list)        # cutting tools (may overshoot faces)
    regions: list = field(default_factory=list)     # exact removed regions (checks)
    intrusions: list = field(default_factory=list)  # partner solids in this member's voids
    pre_subs: list = field(default_factory=list)    # cut from the body before any adds
                                                    # are fused (a post head notched
                                                    # around a plate, keeping its tenon)
    add_noun: str = "tenon"      # words for conflict messages
    cut_noun: str = "mortise"
    warnings: list = field(default_factory=list)
    shares: tuple = ()           # cut nouns of other joints this cut may overlap
                                 # (a ridge seat in a halved apex: ("lap",))
    leg: object = None           # cruck blade: the leg (0 foot, 1 head) the joint
                                 # was laid out on (set by the caller)


@dataclass
class MemberPlan:
    """Pure description of one machined member: body plus additions and
    removals, and what is wrong with it."""
    body: Hexa
    tenons: list   # every added solid (tenons, laps, scarf blades)
    cuts: list     # every cutting tool
    errors: list
    warnings: list
    extras: list = field(default_factory=list)     # fused onto the body first (jowl)
    pre_cuts: list = field(default_factory=list)   # cut before the tenons are fused


def plan_cuts(t, items):
    """t: MemberFrame. items: list of (joint name, MemberCut) for the
    joints on this member."""
    errors, warnings = [], []
    ends = {True: [], False: []}
    for name, cut in items:
        if cut.end is not None:
            ends[bool(cut.end)].append(name)
    for at_end, ns in ends.items():
        if len(ns) > 1:
            errors.append("joints %s all put a joint on the %s end; one tenon "
                          "per member end is supported (one end joint of any "
                          "type)" % (", ".join(ns), "End" if at_end else "Start"))
    sp = ep = None
    for _name, cut in items:
        if cut.end is True and ep is None:
            ep = cut.end_plane
        elif cut.end is False and sp is None:
            sp = cut.end_plane
    cv = t.curve
    if cv is not None and cv.kind in BENT_KINDS:
        for name, cut in items:
            if cut.end is not None:
                continue
            if cv.kind == ARCHED_AXIS:
                errors.append("joint %s acts on the side of a curved member; a curved "
                              "member takes joints at its ends only" % name)
            else:
                errors.extend(_cruck_side_errors(t, name, cut))
        body = CurvedBody(t, sp, ep)
        try:
            body.parts()
        except ValueError as e:
            errors.append(str(e))
            body = member_body(t, sp, ep)
    else:
        body = member_body(t, sp, ep)
    jw = jowl_solid(t, sp, ep)
    adds = [s for _, c in items for s in c.adds]
    subs = [s for _, c in items for s in c.subs]
    pre = [s for _, c in items for s in c.pre_subs]
    if cv is not None and cv.kind == ARCHED_SOFFIT:
        pre = [soffit_of(t).tool] + pre
    warnings.extend(cut_conflicts(items))
    for name, cut in items:
        warnings.extend("%s: %s" % (name, w) for w in cut.warnings)
    return MemberPlan(body, adds, subs, errors, warnings,
                      extras=[jw] if jw is not None else [], pre_cuts=pre)


def _solid_points(s):
    if isinstance(s, Cyl):
        return list(s.hull().vertices)
    return list(s.vertices)


def _cruck_side_errors(t, name, cut):
    """A side joint on a cruck blade must lie on the straight leg it was
    laid out on: every point of what it removes or adds on the near side
    of that leg's end of the bend (exact: the solids are convex and lie in
    the leg's prism)."""
    if cut.leg not in (0, 1):
        return ["joint %s acts on the side of the cruck blade but no leg was "
                "chosen for it" % name]
    try:
        p0, t0, p1, t1 = straight_limits(t)
    except ValueError as e:
        return [str(e)]
    pts = []
    for s in list(cut.regions) + list(cut.adds):
        pts += _solid_points(s)
    if cut.leg == 0:
        over = max([(q - p0).dot(t0) for q in pts] or [0.0])
    else:
        over = max([(p1 - q).dot(t1) for q in pts] or [0.0])
    if over > TOL:
        return ["joint %s reaches %.1f mm onto the bend of the cruck blade; joints "
                "on a blade's side must sit on a straight leg (move it, or make the "
                "bend radius smaller)" % (name, over)]
    return []


def _plural(noun):
    return noun + ("es" if noun.endswith("h") else "s")


def _any_overlap(xs, ys):
    return any(convex_overlap(x, y) for x in xs for y in ys)


def cut_conflicts(items):
    """Interference between the joints on one member, as readable strings.
    - partner solids of two joints collide inside this member
    - removed regions of two joints intersect
    - a region removed by one joint cuts into a solid another joint adds"""
    out = []

    def shared(a, b):
        return b.cut_noun in a.shares or a.cut_noun in b.shares
    for i in range(len(items)):
        for k in range(i + 1, len(items)):
            (na, a), (nb, b) = items[i], items[k]
            if shared(a, b):
                continue
            if _any_overlap(a.intrusions, b.intrusions):
                if a.add_noun == b.add_noun:
                    out.append("%s of %s and %s collide inside this member"
                               % (_plural(a.add_noun), na, nb))
                else:
                    out.append("%s of %s and %s of %s collide inside this member"
                               % (a.add_noun, na, b.add_noun, nb))
                continue
            if _any_overlap(a.regions, b.regions):
                if a.cut_noun == b.cut_noun:
                    out.append("%s of %s and %s intersect inside this member"
                               % (_plural(a.cut_noun), na, nb))
                else:
                    out.append("%s of %s and %s of %s intersect inside this member"
                               % (a.cut_noun, na, b.cut_noun, nb))
    for nm, a in items:
        for nt, b in items:
            if a is b or b.add_noun in a.shares or a.cut_noun in b.shares:
                continue
            if _any_overlap(a.regions, b.adds):
                out.append("%s of %s cuts into the %s of %s"
                           % (a.cut_noun, nm, b.add_noun, nt))
    return out


# Step 1 entry points, kept: lists of (name, JointLayout) by role.
def plan_member(t, as_tenon, as_mortise):
    return plan_cuts(t, [(n, lay.tenon_cut()) for n, lay in as_tenon]
                     + [(n, lay.mortise_cut()) for n, lay in as_mortise])


def conflicts(as_tenon, as_mortise):
    return cut_conflicts([(n, lay.tenon_cut()) for n, lay in as_tenon]
                         + [(n, lay.mortise_cut()) for n, lay in as_mortise])
