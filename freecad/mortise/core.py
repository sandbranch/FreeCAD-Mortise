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
@dataclass(frozen=True)
class MemberFrame:
    start: Vec
    x: Vec   # unit axis, start to end
    y: Vec   # unit, across width
    z: Vec   # unit, across height
    length: float
    width: float
    height: float

    @property
    def end(self):
        return self.start + self.x * self.length

    def to_local(self, p):
        d = Vec.of(p) - self.start
        return Vec(d.dot(self.x), d.dot(self.y), d.dot(self.z))

    def contains(self, p, tol=TOL):
        lx, ly, lz = self.to_local(p)
        return (-tol <= lx <= self.length + tol
                and abs(ly) <= self.width / 2 + tol
                and abs(lz) <= self.height / 2 + tol)


def member_frame(start, end, width, height, roll_deg=0.0):
    """Frame from two axis points. Reference 'up' is global Z, or global X
    for (near) vertical members. Roll turns the section about the axis."""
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
    return MemberFrame(start, x, y, z, length, float(width), float(height))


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


# ------------------------------------------------------------ SAT overlap
def _axes(h):
    vs = h.vertices
    normals = []
    for f in h.faces:
        n = (vs[f[1]] - vs[f[0]]).cross(vs[f[3]] - vs[f[0]])
        if n.length > EPS:
            normals.append(n.normalized())
    edges = []
    for f in h.faces:
        for i in range(4):
            e = vs[f[(i + 1) % 4]] - vs[f[i]]
            if e.length > EPS:
                edges.append(e.normalized())
    return normals, edges


def hexa_overlap(a, b, tol=TOL):
    """True if the two convex hexahedra share interior volume (touching
    faces do not count). Separating axis theorem."""
    na, ea = _axes(a)
    nb, eb = _axes(b)
    axes = na + nb
    for e1 in ea:
        for e2 in eb:
            c = e1.cross(e2)
            if c.length > 1e-6:
                axes.append(c.normalized())
    for ax in axes:
        pa = [ax.dot(p) for p in a.vertices]
        pb = [ax.dot(p) for p in b.vertices]
        if max(pa) <= min(pb) + tol or max(pb) <= min(pa) + tol:
            return False
    return True


# ------------------------------------------------------------- proportions
# PLACEHOLDER proportions. Step 3 of the pathway (joint layout traditions)
# replaces these with a swappable tradition/style object; until then every
# "0 = auto" joint parameter resolves through this table so the defaults
# live in one place. The ratios are simple and deliberately unopinionated,
# not taken from any one tradition:
#   tenon thickness = 1/3 of the tenon member width
#   tenon width     = 2/3 of the tenon member height
#   blind length    = 2/3 of the depth available behind the shoulder
PLACEHOLDER_PROPORTIONS = {
    "thickness_of_width": 1.0 / 3.0,
    "tenon_width_of_height": 2.0 / 3.0,
    "blind_length_of_available": 2.0 / 3.0,
}


@dataclass
class JointParams:
    """Square-cut mortise and tenon. Lengths in mm; 0 means 'auto' (see
    PLACEHOLDER_PROPORTIONS)."""
    through: bool = True
    thickness: float = 0.0        # tenon size along the tenon member's y
    tenon_width: float = 0.0      # tenon size along the tenon member's z
    tenon_length: float = 0.0     # blind only, along the tenon axis
    thickness_offset: float = 0.0  # tenon centre shift along member y
    width_offset: float = 0.0     # tenon centre shift along member z
    shoulder_depth: float = 0.0   # housing: whole section let in (normal depth)
    mortise_clearance: float = 0.0  # blind mortise deeper than the tenon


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


def joint_layout(t, m, jp):
    """t, m: MemberFrame of the tenon and the mortise member. jp:
    JointParams. Raises ValueError with a readable message when the joint
    cannot be made."""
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

    P = PLACEHOLDER_PROPORTIONS
    thickness = jp.thickness or t.width * P["thickness_of_width"]
    twidth = jp.tenon_width or t.height * P["tenon_width_of_height"]
    oy, oz = float(jp.thickness_offset), float(jp.width_offset)
    if abs(oy) + thickness / 2 > t.width / 2 + TOL:
        raise ValueError("tenon thickness %.1f with offset %.1f leaves the "
                         "%.1f wide member" % (thickness, oy, t.width))
    if abs(oz) + twidth / 2 > t.height / 2 + TOL:
        raise ValueError("tenon width %.1f with offset %.1f leaves the "
                         "%.1f high member" % (twidth, oz, t.height))
    if jp.through:
        length = available
    else:
        length = jp.tenon_length or available * P["blind_length_of_available"]
        if length * cos_entry + jp.mortise_clearance >= depth_total - sd - TOL:
            raise ValueError("blind tenon (%.1f) plus clearance reaches the far face "
                             "(%.1f available)" % (length, available))
    ln = length * cos_entry  # normal depth of the tenon

    # tenon centre line: offsets in the tenon member's own y/z, so they
    # mean the same at either end of the member
    t_corners = rect_corners(oy, oz, thickness, twidth)
    tenon = clipped_prism(s_pt, tdir, t.y, t.z, t_corners,
                          plane_at(sd), plane_at(sd + ln))
    far_cut = depth_total + 1.0 if jp.through else sd + ln + jp.mortise_clearance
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
    clearance = 0.0
    if not jp.through:
        clearance = thickness * twidth * jp.mortise_clearance / cos_entry
        void += clearance
    axis_pt = s_pt + t.y * oy + t.z * oz
    return JointLayout(tenon_at_end, n, fname, tdir, cos_entry, sh_plane, s_pt,
                       axis_pt, available, thickness, twidth, length,
                       bool(jp.through), tenon, mortise, mortise_region,
                       housing, housing_region, tenon_vol, void, clearance,
                       warnings)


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


@dataclass
class MemberPlan:
    """Pure description of one machined member: body plus additions and
    removals, and what is wrong with it."""
    body: Hexa
    tenons: list
    cuts: list
    errors: list
    warnings: list


def plan_member(t, as_tenon, as_mortise):
    """t: MemberFrame. as_tenon / as_mortise: lists of (name, JointLayout)
    where this member carries the tenon / receives the mortise."""
    errors, warnings = [], []
    ends = {True: [], False: []}
    for name, lay in as_tenon:
        ends[lay.tenon_at_end].append(name)
    for at_end, ns in ends.items():
        if len(ns) > 1:
            errors.append("joints %s all put a tenon on the %s end; one "
                          "tenon per member end is supported in step 1"
                          % (", ".join(ns), "End" if at_end else "Start"))
    sp = ep = None
    for _name, lay in as_tenon:
        if lay.tenon_at_end and ep is None:
            ep = lay.shoulder_plane
        elif not lay.tenon_at_end and sp is None:
            sp = lay.shoulder_plane
    body = member_body(t, sp, ep)
    tenons = [lay.tenon for _, lay in as_tenon]
    cuts = []
    for _, lay in as_mortise:
        cuts.append(lay.mortise)
        if lay.housing is not None:
            cuts.append(lay.housing)
    warnings.extend(conflicts(as_tenon, as_mortise))
    for name, lay in as_tenon + as_mortise:
        warnings.extend("%s: %s" % (name, w) for w in lay.warnings)
    return MemberPlan(body, tenons, cuts, errors, warnings)


def conflicts(as_tenon, as_mortise):
    """Interference between the joints on one member, as readable strings.
    - tenons of two joints collide inside this (mortise) member
    - two mortises (or housings) in this member intersect
    - a mortise in this member cuts into one of its own tenons"""
    out = []
    ms = list(as_mortise)
    for i in range(len(ms)):
        for k in range(i + 1, len(ms)):
            (na, a), (nb, b) = ms[i], ms[k]
            if hexa_overlap(a.tenon, b.tenon):
                out.append("tenons of %s and %s collide inside this member" % (na, nb))
                continue
            ra = [a.mortise_region] + ([a.housing_region] if a.housing_region else [])
            rb = [b.mortise_region] + ([b.housing_region] if b.housing_region else [])
            if any(hexa_overlap(x, y) for x in ra for y in rb):
                out.append("mortises of %s and %s intersect inside this member" % (na, nb))
    for nm, a in ms:
        for nt, b in as_tenon:
            if hexa_overlap(a.mortise_region, b.tenon):
                out.append("mortise of %s cuts into the tenon of %s" % (nm, nt))
    return out
