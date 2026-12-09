"""BTLx export (pure Python, no FreeCAD import).

BTLx is design2machine's XML exchange format for timber CNC machining
(cadwork, Hundegger and others); schema and manual are published at
https://www.design2machine.com/btlx/ (this targets BTLx 2.3.1,
``BTLx_2_3_1.xsd``; the manual ``btlx_2_3_0.pdf``). Neither file is copied
into this repository: the tests download the schema to validate against.

Coordinates (manual p5, "ReferenceSide"): a part's own system has X along
its length, Y across its height and Z across its width, origin at a corner
of the stock (``ReferencePoint``); its ``Transformation`` places it in the
project. Reference sides RS1 to RS4 run round the part (RS1 the face y = 0,
RS2 the face z = 0, RS3 the face y = height, RS4 the face z = width), RS5
and RS6 are the start and end faces; each processing is given in the
coordinates of one reference side (``ReferencePlaneID``).

How each processing's parameters map to geometry follows the manual's
figures; where those leave a sign or an origin open, the reading of
compas_timber (Gramazio Kohler Research, MIT licence,
github.com/gramaziokohler/compas_timber, ``base.py`` ref_sides and
``fabrication/{jack_cut,drilling,mortise,tenon}.py``) is used. That
reading is ported below as a small "reader" (``*_from_params``) that
rebuilds a processing's geometry from its parameters; the exporter chooses
parameters and then checks that the reader rebuilds the joint's own solid
exactly, so every exported processing is verified geometrically.

Exported where the mapping is clear:
- JackRafterCut: a plain planar end trim (a joint end with nothing added
  past it).
- Tenon: a square-entry mortise and tenon's tenon (a rectangular box,
  square to the part axis, tenon end square).
- Mortise: the same joint's mortise (rectangular, square to the face),
  also when it is housed.
- Lap: box-shaped removals open on one face with walls square to it:
  half laps (cross, tee, end; at any crossing angle, then a parallelogram
  with the part's own faces as front and back), the housing of a housed
  mortise and tenon, the cog's housings in the plate and its slot in the
  tie, and each half of a plain halved scarf (the stock runs to the tip).
- Drilling: peg holes, square to a part face or at an angle (Angle and
  Inclination), through.
Anything else is not exported and is listed per part in a UserAttribute
and in the returned report, never silently dropped: tenons that are not
rectangular boxes (oblique entries: a parallelepiped; brace tenons: one
edge square, one along the brace; compound braces), the lapped dovetail
(a trapezoid), notched laps, bladed and bridled scarfs, splayed and
bridle scarfs, NotchAround notches, tusk wedge holes, jowls (the part is
its stock box) and curved parts (exported as their blank). BTLx has
dedicated processings for some of these (DovetailTenon/Mortise for
dovetail connectors, SimpleScarf, ScarfJoint, House, FreeContour); they
are not used until a reader rebuilds the joint from their parameters
exactly.
"""

import math
import uuid
from xml.sax.saxutils import quoteattr

from . import core
from .core import Vec

VERSION = "2.3.1"
NS = "https://www.design2machine.com"
TOL = 1e-6


# ------------------------------------------------------------ small frames
class Frame3:
    """Point and right-handed orthonormal axes (compas Frame semantics:
    the y axis is made square to x, z = x cross y)."""

    def __init__(self, point, xaxis, yaxis):
        x = Vec.of(xaxis).normalized()
        y = Vec.of(yaxis)
        y = (y - x * y.dot(x)).normalized()
        self.point, self.x, self.y = Vec.of(point), x, y
        self.z = x.cross(y)

    def rotated(self, axis, angle, about):
        """The frame turned by angle (radians) about an axis through a point."""
        deg = math.degrees(angle)
        p = about + (self.point - about).rotated(axis, deg)
        return Frame3(p, self.x.rotated(axis, deg), self.y.rotated(axis, deg))

    def at(self, a, b, c=0.0):
        return self.point + self.x * a + self.y * b + self.z * c


def signed_angle(u, v, n):
    """Angle from u to v in degrees, positive counter-clockwise about n
    (compas angle_vectors_signed: the unsigned angle, signed by n)."""
    u, v = u.normalized(), v.normalized()
    a = math.degrees(math.acos(max(-1.0, min(1.0, u.dot(v)))))
    return -a if u.cross(v).dot(n) < 0 else a


# ------------------------------------------------------------ parts
class Part:
    """A timber's BTLx part: its stock box and reference sides, from the
    member frame and the stock bounds along it."""

    def __init__(self, name, frame, bounds):
        # part X = member x, Y = member z (height), Z = -member y (width):
        # right-handed, Y across the height as in the manual
        self.name = name
        self.X, self.Y, self.Z = frame.x, frame.z, -frame.y
        (x0, x1), (y0, y1), (z0, z1) = bounds          # along X, Y, Z
        self.length, self.height, self.width = x1 - x0, y1 - y0, z1 - z0
        self.origin = frame.start + self.X * x0 + self.Y * y0 + self.Z * z0

    def to_part(self, p):
        d = Vec.of(p) - self.origin
        return Vec(d.dot(self.X), d.dot(self.Y), d.dot(self.Z))

    def to_world(self, p):
        return self.origin + self.X * p[0] + self.Y * p[1] + self.Z * p[2]

    def ref_sides(self):
        """RS1..RS6 as Frame3 in part coordinates (manual p5; compas_timber
        Beam.ref_sides)."""
        X, Y, Z = Vec(1, 0, 0), Vec(0, 1, 0), Vec(0, 0, 1)
        L, H, W = self.length, self.height, self.width
        return (Frame3(Vec(0, 0, 0), X, Z),
                Frame3(Vec(0, H, 0), X, -Y),
                Frame3(Vec(0, H, W), X, -Z),
                Frame3(Vec(0, 0, W), X, Y),
                Frame3(Vec(0, 0, 0), Z, Y),
                Frame3(Vec(L, H, 0), Z, -Y))

    def side_size(self, i):
        """(size along the side's x, along its y) of RS i (0-based)."""
        if i in (0, 2):
            return self.length, self.width
        if i in (1, 3):
            return self.length, self.height
        return self.width, self.height


# ------------------------------------------------------------ readers
# Ported from compas_timber (MIT): geometry from BTLx parameters, in part
# coordinates. Used to choose and to verify the exported parameters.
def jack_plane_from_params(part, side, orientation, start_x, angle, inclination):
    """(point, outward normal of the kept... cut) plane of a JackRafterCut:
    the normal points away from the material kept (towards the end cut
    off)."""
    rs = part.ref_sides()[side]
    p0 = rs.at(start_x, 0.0)
    f = Frame3(p0, rs.x, rs.y)
    if orientation == "end":
        ha, va = math.radians(90 - angle), math.radians(90 - inclination)
    else:
        ha, va = math.radians(angle - 90), math.radians(inclination - 90)
    # compas: frame.transform(rot_a * rot_b): rot_b (about the initial y)
    # first, then rot_a (about the initial z)
    z0, y0 = f.z, f.y
    f = f.rotated(y0, va, p0).rotated(z0, ha, p0)
    n = f.x if orientation == "end" else -f.x
    return f.point, n


def jack_params(part, side, point, normal):
    """JackRafterCut parameters for a plane (point, normal pointing to the
    material cut off), on reference side ``side``; compas_timber
    JackRafterCut.from_plane_and_beam."""
    rs = part.ref_sides()[side]
    n = Vec.of(normal).normalized()
    orientation = "end" if Vec(1, 0, 0).dot(n) > 0 else "start"
    d = n.dot(rs.x)
    if abs(d) < 1e-12:
        raise ValueError("cut plane parallel to the part axis")
    # the ref edge (side origin along its x) meets the plane
    t = (Vec.of(point) - rs.point).dot(n) / d
    start_x = t
    av = rs.z.cross(n)
    angle = 180 - abs(signed_angle(rs.x, av, rs.z))
    incl = 180 - abs(signed_angle(rs.z, n, av))
    return orientation, start_x, angle, incl


def tenon_box_from_params(part, side, orientation, start_x, start_y, start_depth,
                          angle, inclination, rotation, length, width, height):
    """The eight corners of a Tenon's box (compas_timber
    Tenon.frame_from_params_and_beam / volume_from_params_and_beam):
    Width across the frame x, Length down the frame y from the reference
    point, Height out along the normal (the tenon's protrusion)."""
    rs = part.ref_sides()[side]
    base = Frame3(rs.point - rs.z * start_depth, rs.x, rs.y)
    p0 = base.at(start_x, start_y)
    incl = math.radians(inclination)
    yaxis = base.y if orientation == "end" else -base.y
    if orientation != "end":
        incl += math.pi
    f = Frame3(p0, -base.x, yaxis)
    z0, y0 = f.z, f.y
    f = f.rotated(y0, incl, p0).rotated(z0, math.radians(angle + 90), p0)
    f = Frame3(f.point, -f.y, f.x)
    rot = math.radians(rotation - 90)
    if orientation == "start":
        rot = -rot
    f = f.rotated(f.z, rot, f.point)
    return _box(f, width, length, height, sign_len=-1.0, sign_h=1.0)


def mortise_box_from_params(part, side, start_x, start_y, angle, length, width, depth,
                            start_depth=0.0):
    """The eight corners of a Mortise's box (compas_timber
    Mortise.frame_from_params_and_beam / volume_from_params_and_beam):
    Width across the frame x, Length down the frame y, Depth into the side.
    ``start_depth``: the mortise starts that far below the reference side
    (manual p52 figure: StartDepth measured from the side down to the
    mortise's top; compas_timber does not use it)."""
    rs = part.ref_sides()[side]
    p0 = rs.at(start_x, start_y) - rs.z * start_depth
    f = Frame3(p0, rs.x, rs.y).rotated(rs.z, math.radians(angle + 90), p0)
    return _box(f, width, length, depth, sign_len=-1.0, sign_h=-1.0)


def _box(f, w, l, h, sign_len, sign_h):
    pts = []
    for a in (-w / 2, w / 2):
        for b in (0.0, sign_len * l):
            for c in (0.0, sign_h * h):
                pts.append(f.at(a, b, c))
    return pts


def drill_line_from_params(part, side, start_x, start_y, depth=None):
    """A perpendicular Drilling (Angle 0, Inclination 90): from the point
    on the side straight in (DepthLimited no: through the part)."""
    rs = part.ref_sides()[side]
    p0 = rs.at(start_x, start_y)
    through = {0: part.height, 1: part.width, 2: part.height, 3: part.width,
               4: part.length, 5: part.length}[side]
    return p0, p0 - rs.z * (through if depth is None else depth)


def _plane3(p1, p2, p3):
    """Point where three planes (point, normal) meet."""
    (a1, n1), (a2, n2), (a3, n3) = p1, p2, p3
    den = n1.dot(n2.cross(n3))
    if abs(den) < 1e-12:
        raise ValueError("planes do not meet in a point")
    return (n2.cross(n3) * n1.dot(a1) + n3.cross(n1) * n2.dot(a2)
            + n1.cross(n2) * n3.dot(a3)) / den


def lap_box_from_params(part, side, orientation, start_x, start_y, angle, inclination,
                        slope, length, width, depth, lead_angle=90.0, limited_front=True):
    """The eight corners of a Lap, FaceLimitedStart/End/Bottom yes, Top no,
    Front and Back both ``limited_front`` (no: the part's own faces next to
    the reference side), LeadAngleParallel and LeadInclinationParallel yes.
    Port of compas_timber Lap._start_frame_from_params_and_beam /
    _planes_from_params_and_beam / volume_from_params_and_beam (MIT), with
    the top plane on the reference side itself (compas lifts it by 1e-3 to
    cut cleanly). In that reading a limited front face is the bottom turned
    by LeadAngle about the start plane's normal, i.e. square to the start
    plane, so an angled lap (Angle not 90) is a parallelogram only with
    unlimited front and back: those are the laps exported that way."""
    rs = part.ref_sides()[side]
    p0 = rs.at(start_x, start_y)
    f = Frame3(p0, -rs.y, rs.x)
    a = angle if orientation == "end" else 180.0 - angle
    f = f.rotated(f.z, math.radians(a), p0)
    axis = f.y if orientation == "end" else -f.y
    f = f.rotated(axis, math.radians(inclination), p0)
    f = f.rotated(f.z, math.radians(slope), p0)
    start = (f.point, f.z)
    end = (f.point - f.z * length, -f.z)
    top = (rs.point, rs.z)
    bf = Frame3(f.point, f.z, f.y)
    ang = math.radians(signed_angle(rs.x, -f.x, rs.y))
    bottom = (bf.point + bf.z * (depth / math.sin(ang)), bf.z)
    bfr = Frame3(bottom[0], bf.x, bf.y)
    if limited_front:
        ff = bfr.rotated(bfr.x, math.radians(lead_angle), bfr.point)
        front = (ff.point, ff.z)
        back = (ff.point - ff.z * width, -ff.z)
    else:
        sides = part.ref_sides()
        fs, bs = sides[(side + 1) % 4], sides[(side - 1) % 4]
        front, back = (fs.point, fs.z), (bs.point, bs.z)
    out = []
    for sp in (start, end):
        for tb in (bottom, top):
            for fb in (front, back):
                out.append(_plane3(sp, tb, fb))
    return out


def fit_lap(part, region, tol=1e-6):
    """Lap parameters (Inclination 90, Slope 0, lead faces parallel, all
    faces limited but the top) whose reader box equals the region (a
    core.Hexa, world) exactly; None when no reference side and orientation
    rebuild it. The region's open face must lie on a reference side and its
    walls be square to it (a lap, housing, cog housing or slot)."""
    pts = [part.to_part(p) for p in region.vertices]
    if len(pts) != 8:
        return None
    for side, rs in enumerate(part.ref_sides()[:4]):
        hs = [(q - rs.point).dot(rs.z) for q in pts]
        top = [q for q, h in zip(pts, hs) if abs(h) < tol]
        if len(top) != 4:
            continue
        depth = -min(hs)
        if depth < tol:
            continue
        uv = [((q - rs.point).dot(rs.x), (q - rs.point).dot(rs.y)) for q in top]
        v0, v1 = min(v for _u, v in uv), max(v for _u, v in uv)
        lo = sorted(uv, key=lambda t: (t[1], t[0]))[:2]       # front edge (v = v0)
        if abs(lo[0][1] - v0) > tol or abs(lo[1][1] - v0) > tol:
            continue
        hi = [t for t in uv if abs(t[1] - v1) < tol]
        if len(hi) != 2:
            continue
        lo.sort()
        hi.sort()
        # the walls: lo[0]-hi[0] and lo[1]-hi[1]
        dx, dy = hi[0][0] - lo[0][0], hi[0][1] - lo[0][1]
        theta = math.degrees(math.atan2(dy, dx))
        n = (dy, -dx)
        nl = math.hypot(*n)
        if nl < tol:
            continue
        length = abs((lo[1][0] - lo[0][0]) * n[0] / nl)
        full = abs(v0) < tol and abs(v1 - part.side_size(side)[1]) < tol
        for limited in ((False, True) if full else (True,)):
            for orientation, (sx, sy) in (("start", lo[0]), ("end", lo[1])):
                for angle in (theta, 180.0 - theta):
                    if not 0.1 <= angle <= 179.9:
                        continue
                    try:
                        box = lap_box_from_params(part, side, orientation, sx, sy, angle,
                                                  90.0, 0.0, length, v1 - v0, depth,
                                                  limited_front=limited)
                    except ValueError:
                        continue
                    if _same_points(box, pts, 1e-5):
                        return {"side": side, "Orientation": orientation, "StartX": sx,
                                "StartY": sy, "Angle": angle, "Inclination": 90.0,
                                "Slope": 0.0, "Length": length, "Width": v1 - v0,
                                "Depth": depth, "MachiningLimits": lap_limits(limited)}
    return None


def drill_axis_from_params(part, side, start_x, start_y, angle, inclination):
    """(entry point, unit direction of the axis line) of a Drilling; port of
    compas_timber Drilling.cylinder_from_params_and_element (MIT). The
    reader builds a line, so the direction's sign carries no meaning."""
    rs = part.ref_sides()[side]
    p0 = rs.at(start_x, start_y)
    f = Frame3(p0, rs.z, -rs.y)
    f = f.rotated(-rs.z, math.radians(angle), p0)
    f = f.rotated(f.y, math.radians(inclination), p0)
    return p0, f.z


def drill_params(part, side, entry, direction):
    """Angle and Inclination of a drill line entering ``side`` at ``entry``
    along ``direction`` (into the part); compas_timber Drilling
    _calculate_angle / _calculate_inclination (MIT)."""
    rs = part.ref_sides()[side]
    d = Vec.of(direction).normalized()
    horiz = d - rs.z * d.dot(rs.z)
    if horiz.length < 1e-12:
        angle = 0.0
    else:
        angle = signed_angle(-rs.x, horiz, -rs.z)
        if angle < 0:
            angle += 360.0
    ref = Frame3(entry, -rs.x, -rs.y).rotated(-rs.z, math.radians(angle), entry)
    incl = signed_angle(ref.x, d, ref.y)
    return angle, incl


def _same_points(a, b, tol=1e-6):
    return len(a) == len(b) and all(min((p - q).length for q in b) < tol for p in a)


# ------------------------------------------------------------ BirdsMouth
def _stock_box(part):
    """The part's stock box as a core.Hexa in part coordinates."""
    L, H, W = part.length, part.height, part.width
    sec = ((0, 0), (H, 0), (H, W), (0, W))
    return core.Hexa(tuple(Vec(0, y, z) for y, z in sec) + tuple(Vec(L, y, z) for y, z in sec))


def _keep(solid, point, normal):
    """solid clipped to the half-space normal . (x - point) >= 0."""
    if solid is None:
        return None
    return core.clip_convex(solid, core.Plane(point, normal.normalized()), point + normal)


def birdsmouth_region_from_params(part, side, orientation, start_x, start_y, start_depth,
                                  angle, inclination1, inclination2, depth, width):
    """The notch of a BirdsMouth (part coordinates, a convex solid or None):
    port of compas_timber BirdsMouth._get_ridge_line_from_params_and_element
    and planes_from_params_and_element (MIT). The ridge runs from the apex
    (StartX, StartY on the reference side, StartDepth in) to the rear point
    (Width further across, the ridge's run along x set by Angle, Depth in);
    plane 1 is the reference side's inward normal at the rear point turned
    by Inclination2 about the ridge (its direction at the end orientation,
    reversed at the start), plane 2 the outward normal at the apex turned
    by Inclination1; the notch is the stock in front of both planes (compas
    trims the element with each plane flipped, and its Brep.trim keeps the
    part behind a plane: compas_occ OCCBrep.trim, is_point_behind_plane)."""
    rs = part.ref_sides()[side]
    apex = rs.at(start_x, start_y) - rs.z * start_depth
    a = angle if orientation == "end" else 180.0 - angle
    t = math.tan(math.radians(a))
    if abs(t) < 1e-12:
        return None
    dx = width / t
    rear = rs.at(start_x + dx, start_y + width) - rs.z * depth
    ridge = (rear - apex)
    if ridge.length < 1e-9:
        return None
    rd = ridge.normalized()
    axis = rd if orientation == "end" else -rd
    n1 = (-rs.z).rotated(axis, inclination2)
    n2 = rs.z.rotated(axis, inclination1)
    reg = _keep(_stock_box(part), rear, n1)
    return _keep(reg, apex, n2)


def _poly_planes(solid, tol=1e-9):
    """(point, outward normal) of each face of a convex solid."""
    verts = list(solid.vertices)
    c = sum(verts, Vec()) / float(len(verts))
    out = []
    for f in solid.faces:
        p0, p1, p2 = verts[f[0]], verts[f[1]], verts[f[2]]
        n = (p1 - p0).cross(p2 - p0)
        k = 3
        while n.length < tol and k < len(f):
            p2 = verts[f[k]]
            n = (p1 - p0).cross(p2 - p0)
            k += 1
        if n.length < tol:
            continue
        n = n.normalized()
        if n.dot(c - p0) > 0:
            n = -n
        out.append((p0, n))
    return out


def fit_birdsmouth(part, region, tol=1e-5):
    """BirdsMouth parameters whose reader notch equals the region (world,
    a convex solid with two faces inside the stock: the seat and the plumb
    cut, across the whole part width); None when no reference side,
    orientation and pair of inclinations rebuild it."""
    pts = [part.to_part(p) for p in region.vertices]
    reg_p = core.Poly(tuple(pts), tuple(tuple(f) for f in region.faces)) \
        if hasattr(region, "faces") else None
    if reg_p is None:
        return None
    box = [(Vec(0, 0, 0), Vec(-1, 0, 0)), (Vec(part.length, 0, 0), Vec(1, 0, 0)),
           (Vec(0, 0, 0), Vec(0, -1, 0)), (Vec(0, part.height, 0), Vec(0, 1, 0)),
           (Vec(0, 0, 0), Vec(0, 0, -1)), (Vec(0, 0, part.width), Vec(0, 0, 1))]
    inner = [(q, n) for q, n in _poly_planes(reg_p)
             if not any(abs(n.dot(bn) - 1) < 1e-9 and abs((q - bq).dot(bn)) < tol
                        for bq, bn in box)]
    if len(inner) != 2:
        return None
    for side, rs in enumerate(part.ref_sides()[:4]):
        hs = [-(q - rs.point).dot(rs.z) for q in pts]       # depth below the side
        if min(hs) > tol:
            continue
        sw = part.side_size(side)[1]
        # ridge: the region's vertices on both inner planes
        ridge = [q for q in pts if all(abs((q - pq).dot(pn)) < tol for pq, pn in inner)]
        if len(ridge) != 2:
            continue
        uv = sorted(((q - rs.point).dot(rs.x), (q - rs.point).dot(rs.y),
                     -(q - rs.point).dot(rs.z)) for q in ridge)
        uv.sort(key=lambda t: t[1])
        (u0, v0, d0), (u1, v1, d1) = uv
        if abs(v0) > tol or abs(v1 - sw) > tol:
            continue                     # only notches across the whole side
        width = v1 - v0
        dx = u1 - u0
        a = math.degrees(math.atan2(width, dx))
        for orientation in ("start", "end"):
            angle = a if orientation == "end" else 180.0 - a
            if not 0.1 <= angle <= 179.9:
                continue
            axis_dir = Vec(*_ridge_dir(rs, u0, v0, d0, u1, v1, d1))
            axis = axis_dir if orientation == "end" else -axis_dir
            cands = []
            for _q, n in inner:
                for base, which in ((-rs.z, 2), (rs.z, 1)):
                    for sg in (1.0, -1.0):
                        inc = signed_angle(base, -n * sg, axis) % 360.0
                        cands.append((which, inc))
            inc1 = sorted({round(c, 9) for w, c in cands if w == 1 and c <= 180.0})
            inc2 = sorted({round(c, 9) for w, c in cands if w == 2 and c <= 180.0})
            for i1 in inc1:
                for i2 in inc2:
                    got = birdsmouth_region_from_params(part, side, orientation, u0, v0, d0,
                                                        angle, i1, i2, d1, width)
                    if got is not None and _same_points(list(got.vertices), pts, tol):
                        return {"side": side, "Orientation": orientation, "StartX": u0,
                                "StartY": v0, "StartDepth": d0, "Angle": angle,
                                "Inclination1": i1, "Inclination2": i2, "Depth": d1,
                                "Width": width}
    return None


def _ridge_dir(rs, u0, v0, d0, u1, v1, d1):
    d = rs.x * (u1 - u0) + rs.y * (v1 - v0) - rs.z * (d1 - d0)
    d = d.normalized()
    return (d.x, d.y, d.z)


# ------------------------------------------------------------ SimpleScarf
def simple_scarf_region_from_params(part, side, orientation, start_x, length,
                                    depth_ref, depth_opp):
    """The stock a SimpleScarf removes, within the part (convex solid, part
    coordinates): port of compas_timber SimpleScarf._planes_from_params_and_beam
    and volume_from_params_and_beam (MIT). In the side view: the full
    section from the end cut outwards (the part is trimmed at StartX), and
    inwards from it the stock on the far side of the splay, which runs from
    DepthRefSide under the reference side at StartX to DepthOppSide above
    the opposite side at Length in, where it steps down to that side. So
    the part keeps DepthRefSide at its tip and steps by DepthOppSide at
    the abutment (manual 2.3.0 p70)."""
    rs = part.ref_sides()[side]
    sides = part.ref_sides()
    opp = sides[(side + 2) % 4]
    top_p = rs.point + rs.x * start_x
    n_top = rs.z
    out_dir = -rs.x if orientation == "start" else rs.x      # start plane normal
    start_p = top_p
    # polygon in the plane square to the reference side's y: (along out_dir
    # from start, depth below the top)
    H = abs((opp.point - rs.point).dot(rs.z))
    # compas' volume is the union of two quadrilateral prisms (its front
    # faces 1 and 2): the full section from StartX outwards, which only
    # trims the part at StartX, and the stock beyond the splay; within the
    # stock only the second has volume
    prof = ((length / 2, H), (-length, H), (-length, H - depth_opp), (0.0, depth_ref))
    sw = part.side_size(side)[1]
    verts = []
    for v in (0.0, sw):
        for a, d in prof:
            verts.append(start_p + out_dir * a + rs.y * v - n_top * d)
    n = len(prof)
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + \
        [(k, (k + 1) % n, (k + 1) % n + n, k + n) for k in range(n)]
    poly = core.Poly(tuple(verts), tuple(faces))
    # within the stock
    reg = poly
    for q, nn in ((Vec(0, 0, 0), Vec(1, 0, 0)), (Vec(part.length, 0, 0), Vec(-1, 0, 0))):
        reg = _keep(reg, q, nn)
    return reg


def fit_simple_scarf(part, region, tol=1e-5):
    """SimpleScarf parameters whose reader, within the stock, removes
    exactly the region (world; the partner's half of a splayed scarf with
    square butts at a part end). None when no side and end rebuild it."""
    pts = [part.to_part(p) for p in region.vertices]
    if len(pts) != 8:
        return None
    for side, rs in enumerate(part.ref_sides()[:4]):
        sides = part.ref_sides()
        H = abs((sides[(side + 2) % 4].point - rs.point).dot(rs.z))
        us = [(q - rs.point).dot(rs.x) for q in pts]
        ds = [-(q - rs.point).dot(rs.z) for q in pts]
        for orientation in ("start", "end"):
            sx = 0.0 if orientation == "start" else part.length
            tip = [d for u, d in zip(us, ds) if abs(u - sx) < tol]
            if len(tip) != 4:
                continue
            far = [u for u in us if abs(u - sx) > tol]
            if not far:
                continue
            length = max(abs(u - sx) for u in far)
            ab = [d for u, d in zip(us, ds) if abs(abs(u - sx) - length) < tol]
            if len(ab) != 4:
                continue
            depth_ref = min(tip)
            depth_opp = H - min(ab)
            if not (tol < depth_ref < H - tol and tol < depth_opp < H - tol):
                continue
            got = simple_scarf_region_from_params(part, side, orientation, sx, length,
                                                  depth_ref, depth_opp)
            if got is not None and _same_points(list(got.vertices), pts, tol):
                return {"side": side, "Orientation": orientation, "StartX": sx,
                        "Length": length, "DepthRefSide": depth_ref,
                        "DepthOppSide": depth_opp, "NumDrillHole": 0}
    return None


# ------------------------------------------------------------ fitting
def fit_tenon(part, tenon, at_end):
    """Tenon parameters on the side that rebuilds the joint's tenon box
    (a core.Hexa, in world coordinates) exactly; None if no side does."""
    pts = [part.to_part(p) for p in tenon.vertices]
    orientation = "end" if at_end else "start"
    for side in range(4):
        # axes of the reader's box for unit parameters
        probe = tenon_box_from_params(part, side, orientation, 0, 0, 0, 90, 90, 90, 1, 1, 1)
        o = probe[0]
        ex = probe[4] - o     # +width
        ey = probe[2] - o     # +length (down)
        ez = probe[1] - o     # +height (out)
        ext = []
        for e in (ex, ey, ez):
            u = e.normalized()
            vals = [p.dot(u) for p in pts]
            ext.append((min(vals), max(vals), u))
        w, l, h = [hi - lo for lo, hi, _u in ext]
        if min(w, l, h) < TOL:
            continue
        # reference point: centre across the width, top of the length, at
        # the shoulder (start of the height)
        c = sum(pts, Vec()) / 8.0
        ux, uy, uz = ext[0][2], ext[1][2], ext[2][2]
        p_ref = c - ux * ux.dot(c) + ux * (ext[0][0] + ext[0][1]) / 2
        p_ref = p_ref - uy * uy.dot(p_ref) + uy * ext[1][0]
        p_ref = p_ref - uz * uz.dot(p_ref) + uz * ext[2][0]
        rs = part.ref_sides()[side]
        d = p_ref - rs.point
        sx, sy, sd = d.dot(rs.x), d.dot(rs.y), -d.dot(rs.z)
        box = tenon_box_from_params(part, side, orientation, sx, sy, sd, 90, 90, 90, l, w, h)
        if _same_points(box, pts):
            return {"side": side, "Orientation": orientation, "StartX": sx, "StartY": sy,
                    "StartDepth": sd, "Angle": 90.0, "Inclination": 90.0, "Rotation": 90.0,
                    "Length": l, "Width": w, "Height": h}
    return None


def fit_mortise(part, region, face_normal, start_depth=0.0):
    """Mortise parameters on the side whose outward normal is the face's,
    rebuilding the mortise region (core.Hexa, world) exactly; None if the
    mapping does not hold (oblique walls)."""
    pts = [part.to_part(p) for p in region.vertices]
    n = Vec(face_normal.dot(part.X), face_normal.dot(part.Y), face_normal.dot(part.Z))
    for side, rs in enumerate(part.ref_sides()[:4]):
        if (rs.z - n).length > 1e-9:
            continue
        for angle in (0.0, 90.0, -90.0, 180.0):
            probe = mortise_box_from_params(part, side, 0, 0, angle, 1, 1, 1)
            o = probe[0]
            ux = (probe[4] - o).normalized()
            uy = (probe[2] - o).normalized()
            uz = (probe[1] - o).normalized()
            ext = []
            for u in (ux, uy, uz):
                vals = [p.dot(u) for p in pts]
                ext.append((min(vals), max(vals)))
            w, l, dep = [hi - lo for lo, hi in ext]
            c = sum(pts, Vec()) / 8.0
            p_ref = c - ux * ux.dot(c) + ux * (ext[0][0] + ext[0][1]) / 2
            p_ref = p_ref - uy * uy.dot(p_ref) + uy * ext[1][0]
            p_ref = p_ref - uz * uz.dot(p_ref) + uz * ext[2][0]
            d = p_ref - rs.point
            if abs(d.dot(rs.z) + start_depth) > 1e-6:
                continue                       # must start on the face (or the housing)
            sx, sy = d.dot(rs.x), d.dot(rs.y)
            box = mortise_box_from_params(part, side, sx, sy, angle, l, w, dep, start_depth)
            if _same_points(box, pts):
                return {"side": side, "StartX": sx, "StartY": sy, "StartDepth": start_depth,
                        "Angle": angle, "Length": l, "Width": w, "Depth": dep}
    return None


def fit_drilling_angled(part, cyl):
    """Through Drilling with Angle and Inclination for a hole not square to
    a face: the axis line enters a reference side inside its bounds;
    verified by the reader (same axis line)."""
    a0, b0 = part.to_part(cyl.p0), part.to_part(cyl.p1)
    d = (b0 - a0).normalized()
    best = None
    for side, rs in enumerate(part.ref_sides()[:4]):
        den = d.dot(rs.z)
        if abs(den) < 1e-9:
            continue
        t = (rs.point - a0).dot(rs.z) / den
        e = a0 + d * t
        q = e - rs.point
        sx, sy = q.dot(rs.x), q.dot(rs.y)
        sxs, sys_ = part.side_size(side)
        if not (-TOL <= sx <= sxs + TOL and -TOL <= sy <= sys_ + TOL):
            continue
        into = d if den < 0 else -d
        ang, inc = drill_params(part, side, e, into)
        if not 0.1 <= inc <= 179.9:
            continue
        p, u = drill_axis_from_params(part, side, sx, sy, ang, inc)
        if (p - a0).cross(d).length > 1e-6 or u.cross(d).length > 1e-9:
            continue
        cand = {"side": side, "StartX": sx, "StartY": sy, "Angle": ang, "Inclination": inc,
                "DepthLimited": "no", "Depth": 0.0, "Diameter": 2 * cyl.radius}
        if best is None or abs(t) < best[0]:
            best = (abs(t), cand)
    return best[1] if best else None


def fit_drilling(part, cyl):
    """Perpendicular through Drilling for a hole (core.Cyl, world) square
    to a part face, entered from the face it leaves through at either end;
    None if the hole is not square to a face."""
    for p0w, p1w in ((cyl.p0, cyl.p1), (cyl.p1, cyl.p0)):
        a, b = part.to_part(p0w), part.to_part(p1w)
        d = (b - a).normalized()
        for side, rs in enumerate(part.ref_sides()[:4]):
            if abs(rs.z.dot(d) + 1) > 1e-9:
                continue                      # drill into the side, along -its normal
            q = a - rs.point
            sx, sy = q.dot(rs.x), q.dot(rs.y)
            sxs, sys_ = part.side_size(side)
            if not (-TOL <= sx <= sxs + TOL and -TOL <= sy <= sys_ + TOL):
                continue
            e0, _e1 = drill_line_from_params(part, side, sx, sy)
            if (e0 - a).cross(d).length > 1e-6:
                continue                      # the drill line runs on the hole's axis
            return {"side": side, "StartX": sx, "StartY": sy, "Angle": 0.0,
                    "Inclination": 90.0, "DepthLimited": "no", "Depth": 0.0,
                    "Diameter": 2 * cyl.radius}
    return None


# ------------------------------------------------------------ export
class PartExport:
    def __init__(self, part, processings, skipped, single_member_number):
        self.part, self.processings, self.skipped = part, processings, skipped
        self.number = single_member_number


def part_processings(part, items):
    """items: [(joint label, joint type name, MemberCut, detail)] on one
    timber. Returns (processings, skipped): processings are (kind, params)
    with params including "side" (0-based); skipped are readable notes."""
    procs, skipped = [], []
    for label, jtype, cut, detail in items:
        adds = list(cut.adds)
        done_adds = False
        cut_regions_done = False
        if cut.end is not None and cut.end_plane is not None:
            if not adds:
                pl = cut.end_plane
                n = Vec(pl.normal.dot(part.X), pl.normal.dot(part.Y), pl.normal.dot(part.Z))
                pp = part.to_part(pl.point)
                mid = Vec(part.length / 2, part.height / 2, part.width / 2)
                if n.dot(mid - pp) > 0:
                    n = -n                    # point at the end cut off
                o, sx, ang, inc = jack_params(part, 0, pp, n)
                procs.append(("JackRafterCut", {"side": 0, "Orientation": o, "StartX": sx,
                                                "StartY": 0.0, "StartDepth": 0.0,
                                                "Angle": ang, "Inclination": inc},
                              label))
            elif len(adds) == 1 and len(_solid_regions(cut)) == 1 and \
                    _halving_lap(part, adds[0], _solid_regions(cut)[0]) is not None:
                # a plain halved scarf or end halving: the stock runs to the
                # tip and one Lap takes off the other half on both sides of
                # the abutment
                fit = fit_lap(part, _solid_regions(cut)[0])
                if fit:
                    procs.append(("Lap", fit, label))
                    done_adds = True
                    cut_regions_done = True
            elif jtype == "Scarf" and len(adds) == 1 and len(_solid_regions(cut)) == 1:
                # a splayed scarf with square butts: the stock runs to the
                # tip and a SimpleScarf takes off the partner's half
                fit = fit_simple_scarf(part, _solid_regions(cut)[0])
                if fit:
                    procs.append(("SimpleScarf", fit, label))
                    done_adds = True
                    cut_regions_done = True
            elif jtype == "MortiseTenon" and len(adds) == 1 and _is_square(detail):
                fit = fit_tenon(part, adds[0], bool(cut.end))
                if fit:
                    procs.append(("Tenon", fit, label))
                    done_adds = True
            if adds and not done_adds:
                skipped.append("%s: %s end (not mapped)" % (label, jtype))
        elif adds:
            skipped.append("%s: %s additions (not mapped)" % (label, jtype))
        for s in cut.subs:
            if isinstance(s, core.Cyl):
                fit = fit_drilling(part, s) or fit_drilling_angled(part, s)
                if fit:
                    procs.append(("Drilling", fit, label))
                else:
                    skipped.append("%s: a peg hole that enters no reference side" % label)
        main = [s for s in cut.regions if not isinstance(s, core.Cyl)]
        if main and not cut_regions_done:
            housing = getattr(detail, "housing_region", None)
            if jtype == "MortiseTenon" and _is_square(detail):
                mreg = [r for r in main if r is not housing]
                hd = 0.0
                if housing is not None:
                    hfit = fit_lap(part, housing)
                    if hfit:
                        procs.append(("Lap", hfit, label))
                        hd = hfit["Depth"]
                    else:
                        skipped.append("%s: housing (not mapped)" % label)
                fit = None
                if len(mreg) == 1:
                    # the mortise region runs from the face through the
                    # housing (StartDepth 0); one starting at the housing's
                    # floor would take StartDepth = housing depth
                    fit = fit_mortise(part, mreg[0], detail.face_normal) or \
                        (fit_mortise(part, mreg[0], detail.face_normal, hd) if hd else None)
                if fit:
                    procs.append(("Mortise", fit, label))
                else:
                    skipped.append("%s: mortise (not mapped)" % label)
            elif jtype == "Birdsmouth":
                for r in main:
                    fit = fit_birdsmouth(part, r)
                    if fit:
                        procs.append(("BirdsMouth", fit, label))
                    else:
                        skipped.append("%s: birdsmouth (not mapped)" % label)
            else:
                for r in main:
                    fit = fit_lap(part, r) if len(r.vertices) == 8 else None
                    if fit:
                        procs.append(("Lap", fit, label))
                    else:
                        skipped.append("%s: %s %s (not mapped)" % (label, jtype, cut.cut_noun))
        if cut.pre_subs:
            skipped.append("%s: notch (not mapped)" % label)
    return procs, skipped


def export_part(name, number, frame, plan, items):
    """PartExport of one timber. items: [(joint label, type name, MemberCut,
    detail)]. A curved (arched axis) timber is exported as its blank with
    no processings (not mapped)."""
    from . import cutlist
    (x0, x1), (y0, y1), (z0, z1) = cutlist.stock_bounds(frame, plan)
    part = Part(name, frame, ((x0, x1), (z0, z1), (-y1, -y0)))
    if core.is_bent(frame):
        return PartExport(part, [], ["%s: exported as its blank, joints not mapped"
                                     % ("cruck blade" if frame.curve.kind == core.CRUCK
                                        else "curved part")], number)
    procs, skipped = part_processings(part, items)
    if frame.curve is not None and frame.curve.kind == core.ARCHED_SOFFIT:
        skipped.append("arched soffit (not mapped)")
    if frame.jowl is not None:
        skipped.append("jowl (not mapped: the part is its stock box)")
    return PartExport(part, procs, skipped, number)


def _solid_regions(cut):
    return [r for r in cut.regions if not isinstance(r, core.Cyl)]


def _aabb(part, solid, tol=1e-6):
    """((x0, x1), (y0, y1), (z0, z1)) in part coordinates when the solid is
    a box square to the part axes, else None."""
    pts = [part.to_part(p) for p in solid.vertices]
    if len(pts) != 8:
        return None
    rng = [(min(p[k] for p in pts), max(p[k] for p in pts)) for k in range(3)]
    for p in pts:
        if any(min(abs(p[k] - rng[k][0]), abs(p[k] - rng[k][1])) > tol for k in range(3)):
            return None
    return rng


def _halving_lap(part, add, region, tol=1e-6):
    """The box a Lap takes off for a halving at a part end (a plain halved
    scarf): the add (the half that runs on past the abutment) and the
    removed region (the other half, where the partner lies) are boxes
    square to the part over the same stretch, reaching the part's end, and
    split the section between them. The stock runs to the tip, so the Lap
    is the region itself. Returns it, or None for other shapes."""
    A, R = _aabb(part, add), _aabb(part, region)
    if A is None or R is None:
        return None
    if abs(A[0][0] - R[0][0]) > tol or abs(A[0][1] - R[0][1]) > tol:
        return None
    if not (abs(A[0][0]) < tol or abs(A[0][1] - part.length) < tol):
        return None
    full = {1: (0.0, part.height), 2: (0.0, part.width)}
    for k in (1, 2):
        o = 3 - k
        if any(abs(X[o][i] - full[o][i]) > tol for X in (A, R) for i in (0, 1)):
            continue
        lo, hi = full[k]
        (a0, a1), (r0, r1) = A[k], R[k]
        if (abs(a0 - lo) < tol and abs(a1 - r0) < tol and abs(r1 - hi) < tol) or \
                (abs(r0 - lo) < tol and abs(r1 - a0) < tol and abs(a1 - hi) < tol):
            return region
    return None


def _is_square(detail):
    return detail is not None and abs(getattr(detail, "cos_entry", 0.0) - 1.0) < 1e-9


_ORDER = {
    "JackRafterCut": ("Orientation", "StartX", "StartY", "StartDepth", "Angle", "Inclination"),
    "Drilling": ("StartX", "StartY", "Angle", "Inclination", "DepthLimited", "Depth",
                 "Diameter"),
    "Tenon": ("Orientation", "StartX", "StartY", "StartDepth", "Angle", "Inclination",
              "Rotation", "LengthLimitedTop", "LengthLimitedBottom", "Length", "Width",
              "Height", "Shape"),
    "Lap": ("Orientation", "StartX", "StartY", "Angle", "Inclination", "Slope", "Length",
            "Width", "Depth", "LeadAngleParallel", "LeadAngle", "LeadInclinationParallel",
            "LeadInclination", "MachiningLimits"),
    "BirdsMouth": ("Orientation", "StartX", "StartY", "StartDepth", "Angle",
                   "Inclination1", "Inclination2", "Depth", "Width", "FaceLimitedFront",
                   "FaceLimitedBack"),
    "SimpleScarf": ("Orientation", "StartX", "Length", "DepthRefSide", "DepthOppSide",
                    "NumDrillHole"),
    "Mortise": ("StartX", "StartY", "StartDepth", "Angle", "Slope", "Inclination",
                "LengthLimitedTop", "LengthLimitedBottom", "Length", "Width", "Depth",
                "Shape"),
}
# the faces the reader limits (lap_box_from_params), written out
def lap_limits(limited_front):
    yn = "yes" if limited_front else "no"
    return ('<MachiningLimits FaceLimitedStart="yes" FaceLimitedEnd="yes" '
            'FaceLimitedFront="%s" FaceLimitedBack="%s" FaceLimitedTop="no" '
            'FaceLimitedBottom="yes"/>' % (yn, yn))
_FIXED = {"BirdsMouth": {"FaceLimitedFront": "no", "FaceLimitedBack": "no"},
          "Tenon": {"LengthLimitedTop": "yes", "LengthLimitedBottom": "yes",
                    "Shape": "square"},
          "Lap": {"LeadAngleParallel": "yes", "LeadAngle": 90.0,
                  "LeadInclinationParallel": "yes", "LeadInclination": 90.0},
          "Mortise": {"StartDepth": 0.0, "Slope": 90.0, "Inclination": 90.0,
                      "LengthLimitedTop": "yes", "LengthLimitedBottom": "yes",
                      "Shape": "square"}}


def _num(v):
    if isinstance(v, str):
        return v
    v = 0.0 if abs(v) < 5e-7 else v
    return ("%.6f" % v).rstrip("0").rstrip(".")


def _guid():
    return "{%s}" % str(uuid.uuid4())


def to_xml(project_name, parts, program="FreeCAD Mortise workbench"):
    """BTLx document text for a list of PartExport."""
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           '<BTLx xmlns="%s" Version="%s" Language="en">' % (NS, VERSION),
           '  <FileHistory><InitialExportProgram ProgramName=%s/></FileHistory>'
           % quoteattr(program),
           '  <Project Name=%s>' % quoteattr(project_name), '    <Parts>']
    for pe in parts:
        p = pe.part
        out.append('      <Part SingleMemberNumber="%d" Designation=%s Length="%s" '
                   'Height="%s" Width="%s" Material="Oak">'
                   % (pe.number, quoteattr(p.name), _num(p.length), _num(p.height),
                      _num(p.width)))
        o, X, Y = p.origin, p.X, p.Y
        out.append('        <Transformations><Transformation GUID="%s"><Position>'
                   '<ReferencePoint X="%s" Y="%s" Z="%s"/><XVector X="%s" Y="%s" Z="%s"/>'
                   '<YVector X="%s" Y="%s" Z="%s"/></Position></Transformation>'
                   '</Transformations>'
                   % ((_guid(),) + tuple(_num(c) for c in (o.x, o.y, o.z, X.x, X.y, X.z,
                                                           Y.x, Y.y, Y.z))))
        if pe.skipped:
            out.append('        <UserAttributes><UserAttribute Name="NotExported" '
                       'Value=%s/></UserAttributes>' % quoteattr("; ".join(pe.skipped)))
        if pe.processings:
            out.append('        <Processings>')
            for pid, (kind, prm, label) in enumerate(pe.processings, start=1):
                vals = dict(_FIXED.get(kind, {}))
                vals.update(prm)
                inner = "".join(vals[k] if k == "MachiningLimits"
                                else "<%s>%s</%s>" % (k, _num(vals[k]), k)
                                for k in _ORDER[kind] if k in vals)
                out.append('          <%s Name=%s ProcessID="%d" ReferencePlaneID="%d">'
                           '%s</%s>' % (kind, quoteattr(label), pid, prm["side"] + 1,
                                        inner, kind))
            out.append('        </Processings>')
        out.append('      </Part>')
    out += ['    </Parts>', '  </Project>', '</BTLx>', '']
    return "\n".join(out)
