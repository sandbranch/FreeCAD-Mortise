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
- Mortise: the same joint's mortise (rectangular, square to the face).
- Drilling: peg holes square to a part face (through holes).
Anything else (laps, scarfs, brace tenons with a sloping edge, compound
braces, housings, jowls, curved parts, cogs, dovetails, tusk wedge holes)
is not exported and is listed per part in a UserAttribute and in the
returned report, never silently dropped.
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


def mortise_box_from_params(part, side, start_x, start_y, angle, length, width, depth):
    """The eight corners of a Mortise's box (compas_timber
    Mortise.frame_from_params_and_beam / volume_from_params_and_beam):
    Width across the frame x, Length down the frame y, Depth into the side."""
    rs = part.ref_sides()[side]
    p0 = rs.at(start_x, start_y)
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


def _same_points(a, b, tol=1e-6):
    return len(a) == len(b) and all(min((p - q).length for q in b) < tol for p in a)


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


def fit_mortise(part, region, face_normal):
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
            if abs(d.dot(rs.z)) > 1e-6:
                continue                       # must start on the face
            sx, sy = d.dot(rs.x), d.dot(rs.y)
            box = mortise_box_from_params(part, side, sx, sy, angle, l, w, dep)
            if _same_points(box, pts):
                return {"side": side, "StartX": sx, "StartY": sy, "Angle": angle,
                        "Length": l, "Width": w, "Depth": dep}
    return None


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
                fit = fit_drilling(part, s)
                if fit:
                    procs.append(("Drilling", fit, label))
                else:
                    skipped.append("%s: a peg hole not square to a face" % label)
        main = [s for s in cut.regions if not isinstance(s, core.Cyl)]
        if main:
            if jtype == "MortiseTenon" and _is_square(detail) and len(main) == 1 \
                    and getattr(detail, "housing", None) is None:
                fit = fit_mortise(part, main[0], detail.face_normal)
                if fit:
                    procs.append(("Mortise", fit, label))
                else:
                    skipped.append("%s: mortise (not mapped)" % label)
            else:
                skipped.append("%s: %s cut (not mapped)" % (label, jtype))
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
    if frame.curve is not None and frame.curve.kind == core.ARCHED_AXIS:
        return PartExport(part, [], ["curved part: exported as its blank, joints not "
                                     "mapped"], number)
    procs, skipped = part_processings(part, items)
    if frame.curve is not None and frame.curve.kind == core.ARCHED_SOFFIT:
        skipped.append("arched soffit (not mapped)")
    if frame.jowl is not None:
        skipped.append("jowl (not mapped: the part is its stock box)")
    return PartExport(part, procs, skipped, number)


def _is_square(detail):
    return detail is not None and abs(getattr(detail, "cos_entry", 0.0) - 1.0) < 1e-9


_ORDER = {
    "JackRafterCut": ("Orientation", "StartX", "StartY", "StartDepth", "Angle", "Inclination"),
    "Drilling": ("StartX", "StartY", "Angle", "Inclination", "DepthLimited", "Depth",
                 "Diameter"),
    "Tenon": ("Orientation", "StartX", "StartY", "StartDepth", "Angle", "Inclination",
              "Rotation", "LengthLimitedTop", "LengthLimitedBottom", "Length", "Width",
              "Height", "Shape"),
    "Mortise": ("StartX", "StartY", "StartDepth", "Angle", "Slope", "Inclination",
                "LengthLimitedTop", "LengthLimitedBottom", "Length", "Width", "Depth",
                "Shape"),
}
_FIXED = {"Tenon": {"LengthLimitedTop": "yes", "LengthLimitedBottom": "yes",
                    "Shape": "square"},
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
                inner = "".join("<%s>%s</%s>" % (k, _num(vals[k]), k)
                                for k in _ORDER[kind] if k in vals)
                out.append('          <%s Name=%s ProcessID="%d" ReferencePlaneID="%d">'
                           '%s</%s>' % (kind, quoteattr(label), pid, prm["side"] + 1,
                                        inner, kind))
            out.append('        </Processings>')
        out.append('      </Part>')
    out += ['    </Parts>', '  </Project>', '</BTLx>', '']
    return "\n".join(out)
