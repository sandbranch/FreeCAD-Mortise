# Pure geometry for the step 1 spike: member frames, member boxes, and a
# square-cut end-to-side mortise and tenon. No FreeCAD document objects
# here, only functions of plain parameters, so every architecture under
# test computes identical geometry and only the object/dependency model
# differs.
#
# Conventions
#   A member is a rectangular timber along a straight axis. Its local
#   frame: X along the axis (start to end), Y across the width, Z across
#   the height. The box spans x in [0, length], y in [-w/2, w/2],
#   z in [-h/2, h/2].
#   A joint has a tenon member (its end enters) and a mortise member (its
#   side receives). The tenon member is trimmed at the shoulder plane (the
#   mortise member's face it meets) and gains a tenon prism; the mortise
#   member loses the same prism.

import math
from dataclasses import dataclass

import FreeCAD as App
import Part

V = App.Vector
BIG = 20000.0  # half-space box size, mm


@dataclass
class MemberGeom:
    start: App.Vector
    xdir: App.Vector
    ydir: App.Vector
    zdir: App.Vector
    length: float
    width: float   # along ydir
    height: float  # along zdir

    @property
    def end(self):
        return self.start + self.xdir * self.length

    def rotation(self, xdir=None):
        x = xdir or self.xdir
        return rotation_from_axes(x, self.ydir, x.cross(self.ydir))


def rotation_from_axes(x, y, z):
    m = App.Matrix(x.x, y.x, z.x, 0,
                   x.y, y.y, z.y, 0,
                   x.z, y.z, z.z, 0,
                   0, 0, 0, 1)
    return App.Rotation(m)


def member_from_points(start, end, width, height, roll_deg=0.0):
    """Frame from two axis points. Reference 'up' is global Z, or global X
    for (near) vertical members. Roll turns the section about the axis."""
    start = V(start)
    axis = V(end) - start
    length = axis.Length
    if length < 1e-6:
        raise ValueError("member start and end coincide")
    x = V(axis).normalize()
    ref = V(0, 0, 1) if abs(x.dot(V(0, 0, 1))) < 0.999 else V(1, 0, 0)
    z = ref - x * ref.dot(x)
    z.normalize()
    y = z.cross(x)
    if roll_deg:
        r = App.Rotation(x, roll_deg)
        y = r.multVec(y)
        z = r.multVec(z)
    return MemberGeom(start, x, y, z, length, float(width), float(height))


def baked(shape):
    """Return a copy with its Placement built into the geometry.
    Needed because a FeaturePython that assigns obj.Shape inside execute()
    gets the shape's Placement overwritten by obj.Placement (verified in
    probe_placement.py on 1.1.4). Boolean results are already baked, but a
    boolean that changes nothing (e.g. a member with no joints, or a
    disjoint cut) hands back the original located solid, which then
    silently jumps to the origin."""
    s = shape.copy()
    m = s.Placement.toMatrix()
    s.Placement = App.Placement()
    s.transformShape(m, True)
    return s


def member_box(m, extend_start=0.0, extend_end=0.0):
    length = m.length + extend_start + extend_end
    box = Part.makeBox(length, m.width, m.height,
                       V(-extend_start, -m.width / 2, -m.height / 2))
    box.Placement = App.Placement(m.start, m.rotation())
    return box


def _closest_params(p1, d1, p2, d2):
    """Line-line closest points: returns (t1, t2) on p1+t1*d1, p2+t2*d2."""
    w = p1 - p2
    a, b, c = d1.dot(d1), d1.dot(d2), d2.dot(d2)
    d, e = d1.dot(w), d2.dot(w)
    den = a * c - b * b
    if abs(den) < 1e-12:
        raise ValueError("member axes are parallel: no end-to-side joint")
    return (b * e - c * d) / den, (a * e - b * d) / den


def _halfspace(point, normal):
    """Solid occupying the side of the plane the normal points into."""
    n = V(normal).normalize()
    tmp = V(0, 0, 1) if abs(n.z) < 0.9 else V(1, 0, 0)
    u = tmp.cross(n).normalize()
    w = n.cross(u)
    box = Part.makeBox(BIG, BIG, BIG, V(-BIG / 2, -BIG / 2, 0))
    box.Placement = App.Placement(point, rotation_from_axes(u, w, n))
    return box


@dataclass
class JointParams:
    through: bool = True
    thickness: float = 0.0    # across tenon member width; 0 = width / 3
    tenon_width: float = 0.0  # across tenon member height; 0 = height * 2/3
    depth: float = 0.0        # blind tenon length; 0 = 2/3 of through
    extra_depth: float = 0.0  # blind mortise deeper than tenon (clearance)


@dataclass
class JointGeom:
    tenon_at_end: bool
    shoulder_point: App.Vector
    shoulder_normal: App.Vector   # points from mortise member to tenon member
    tenon_dir: App.Vector         # direction the tenon points (into mortise)
    tenon_length: float
    thickness: float
    tenon_width: float
    tenon: Part.Shape             # prism added to the tenon member
    mortise_cut: Part.Shape       # prism removed from the mortise member
    trim: Part.Shape              # half-space removed from the tenon member
    expected_volume: float        # tenon volume, exact for a square cut


def joint_geometry(t, m, jp):
    """t, m: MemberGeom for tenon and mortise member. jp: JointParams."""
    # which end of the tenon member meets the mortise member
    t1, t2 = _closest_params(t.start, t.xdir, m.start, m.xdir)
    tenon_at_end = t1 > t.length / 2
    tdir = V(t.xdir) if tenon_at_end else -t.xdir  # points into the joint
    q = m.start + m.xdir * t2                          # on the mortise axis
    # mortise member face that faces the tenon member
    faces = [(m.ydir, m.width / 2), (-m.ydir, m.width / 2),
             (m.zdir, m.height / 2), (-m.zdir, m.height / 2)]
    n, half = max(faces, key=lambda f: f[0].dot(-tdir))
    cosang = -tdir.dot(n)
    if cosang < 0.2:
        raise ValueError("tenon member meets the mortise member too obliquely")
    near = q + n * half
    far = q - n * half
    a = t.start
    s_par = (near - a).dot(n) / tdir.dot(n)
    f_par = (far - a).dot(n) / tdir.dot(n)
    s_pt = a + tdir * s_par
    through_len = abs(f_par - s_par)

    thickness = jp.thickness or t.width / 3.0
    twidth = jp.tenon_width or t.height * 2.0 / 3.0
    if jp.through:
        length = through_len
    else:
        length = jp.depth or through_len * 2.0 / 3.0
        if length >= through_len:
            raise ValueError("blind tenon depth reaches the far face")

    rot = t.rotation(tdir)
    pad = t.width + t.height + m.width + m.height  # covers oblique entries

    def prism():
        box = Part.makeBox(through_len + 2 * pad, thickness, twidth,
                           V(-pad, -thickness / 2, -twidth / 2))
        box.Placement = App.Placement(s_pt, rot)
        return box

    def slab(d0, d1):
        """Region between planes parallel to the near face, at depths d0
        and d1 (measured from the near face into the mortise member)."""
        return _halfspace(near - n * d0, -n).common(_halfspace(near - n * d1, n))

    depth_n = length * cosang  # tenon depth measured normal to the face
    tenon = prism().common(slab(0.0, depth_n))
    if jp.through:
        cut = prism().common(slab(-1.0, 2 * half + 1.0))  # 1 mm past faces
    else:
        cut = prism().common(slab(-1.0, depth_n + jp.extra_depth))
    # the tenon must land wholly inside the mortise member (catches axes
    # that no longer meet, or a tenon breaking out of a side face). Volume
    # comparison via common(), not a cut: a chain of cuts ending empty
    # raised "Null shape" in proof_frame.py (not reproduced in isolation,
    # see probe_emptybool.py), so avoid relying on empty cut results.
    inside = tenon.common(member_box(m)).Volume
    if inside < tenon.Volume - 1e-6:
        raise ValueError("tenon breaks out of the mortise member "
                         "(%.0f of %.0f mm^3 inside)" % (inside, tenon.Volume))
    trim = _halfspace(near, -n)
    return JointGeom(tenon_at_end, s_pt, n, tdir, length, thickness, twidth,
                     tenon, cut, trim, thickness * twidth * length)


def member_shape(t, joints_as_tenon, joints_as_mortise):
    """Final shape of one member given the joint geometries touching it.
    joints_as_tenon: JointGeom where this member carries the tenon.
    joints_as_mortise: JointGeom where this member is mortised."""
    ext_s = ext_e = 0.0
    for j in joints_as_tenon:
        # extend the member past the shoulder so the joint, not the
        # member's nominal end point, decides where the shoulder is
        if j.tenon_at_end:
            ext_e = max(ext_e, j.tenon_length + 2000.0)
        else:
            ext_s = max(ext_s, j.tenon_length + 2000.0)
    shape = member_box(t, ext_s, ext_e)
    for j in joints_as_tenon:
        shape = shape.cut(j.trim)
    for j in joints_as_tenon:
        shape = shape.fuse(j.tenon)
    for j in joints_as_mortise:
        shape = shape.cut(j.mortise_cut)
    shape = shape.removeSplitter()
    if len(shape.Solids) == 1:
        shape = shape.Solids[0]
    return baked(shape)

