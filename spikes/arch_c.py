# Architecture C helpers: Arch/BIM Structure as the member definition.
# Members are "beam mode" Structures (Length > Height, extruded along
# local X, Width on local Y, Height on local Z, as probe_arch.py showed
# for FreeCAD 1.1.4), oriented by Placement. Posts are beam-mode
# Structures rotated upright.

import Arch
import FreeCAD as App

import arch_a
import mortise_core as mc

V = App.Vector


def geom_of_structure(s):
    pl = s.Placement
    r = pl.Rotation
    return mc.MemberGeom(V(pl.Base), r.multVec(V(1, 0, 0)), r.multVec(V(0, 1, 0)),
                         r.multVec(V(0, 0, 1)), s.Length.Value, s.Width.Value,
                         s.Height.Value)


def set_structure(s, start, end, width, height, roll=0.0):
    g = mc.member_from_points(start, end, width, height, roll)
    s.Length, s.Width, s.Height = g.length, g.width, g.height
    s.Placement = App.Placement(g.start, g.rotation())
    if "MortiseRoll" not in s.PropertiesList:
        s.addProperty("App::PropertyAngle", "MortiseRoll", "Mortise", "roll used")
    s.MortiseRoll = roll


def structure_params(s):
    g = geom_of_structure(s)
    return dict(start=V(g.start), end=V(g.end), width=g.width, height=g.height,
                roll=s.MortiseRoll.Value if "MortiseRoll" in s.PropertiesList else 0.0)


def make_structure_member(doc, name, start, end, w, h, roll=0.0):
    s = Arch.makeStructure(length=1000, width=w, height=h, name=name)
    set_structure(s, start, end, w, h, roll)
    return s


class _Proxy(arch_a._Proxy):
    pass


class Joint(_Proxy):
    def __init__(self, obj):
        arch_a.add_joint_props(obj)
        super().__init__(obj)

    def execute(self, obj):
        obj.Shape = mc.baked(joint_geom(obj).tenon)


def joint_geom(j):
    return mc.joint_geometry(geom_of_structure(j.TenonMember),
                             geom_of_structure(j.MortiseMember),
                             arch_a.joint_params(j))


class Timber(_Proxy):
    def __init__(self, obj):
        obj.addProperty("App::PropertyLink", "Member", "Timber", "Arch Structure")
        obj.addProperty("App::PropertyLinkList", "Joints", "Timber", "Joints")
        super().__init__(obj)

    def execute(self, obj):
        as_t, as_m = [], []
        for j in obj.Joints:
            g = joint_geom(j)
            (as_t if j.TenonMember == obj.Member else as_m).append(g)
        obj.Shape = mc.member_shape(geom_of_structure(obj.Member), as_t, as_m)


def make_timber(doc, name, structure):
    o = doc.addObject("Part::FeaturePython", name)
    Timber(o)
    o.Member = structure
    return o


def connect(doc, name, tenon_timber, mortise_timber, through=True):
    j = doc.addObject("Part::FeaturePython", name)
    Joint(j)
    j.TenonMember, j.MortiseMember, j.Through = tenon_timber.Member, mortise_timber.Member, through
    tenon_timber.Joints = tenon_timber.Joints + [j]
    mortise_timber.Joints = mortise_timber.Joints + [j]
    return j


class FaceMachining(_Proxy):
    """C1: FreeCAD-Timber style machining. Like TimberMachiningTenon it
    reads a face of another object's final Shape through a LinkSub and is
    meant to sit in that object's Subtractions."""

    def __init__(self, obj):
        obj.addProperty("App::PropertyLinkSub", "Face", "Timber", "Face of the mortised member")
        obj.addProperty("App::PropertyLink", "Structure", "Timber", "Tenon member")
        super().__init__(obj)

    def execute(self, obj):
        target, subs = obj.Face
        shape = target.Shape
        face = shape.getElement(subs[0])
        n = face.normalAt(0, 0)
        beam = obj.Structure
        w, h = beam.Width.Value / 3, beam.Height.Value * 2 / 3
        c = face.CenterOfMass
        # mortise prism into the face, 100 deep, sized from the beam
        import Part
        box = Part.makeBox(100, w, h, V(-100, -w / 2, -h / 2))
        box.Placement = App.Placement(V(c.x, beam.Placement.Base.y, beam.Placement.Base.z),
                                      App.Rotation(V(1, 0, 0), n))
        obj.Shape = box
