# Architecture A objects. Importable module so FCStd files reopen with
# their proxies (FreeCAD stores module + class name).
#
# A1 (naive, FreeCAD-Timber pattern): NaiveBeam holds its own parameters
#     AND links its joints; NaiveJoint links both beams. beam -> joint ->
#     beam is a cycle.
# A3 (split): Member (definition: axis + section, shape = plain box) ->
#     Joint (links two Members, reads only their parameters) -> Timber
#     (links one Member + its Joints, shape = final machined timber).
#     Strict DAG.

import FreeCAD as App

import mortise_core as mc


def _add(obj, typ, name, group, doc, value=None):
    if name not in obj.PropertiesList:
        obj.addProperty(typ, name, group, doc)
        if value is not None:
            setattr(obj, name, value)


def add_member_props(obj):
    _add(obj, "App::PropertyVector", "Start", "Member", "Axis start (global)")
    _add(obj, "App::PropertyVector", "End", "Member", "Axis end (global)")
    _add(obj, "App::PropertyLength", "Width", "Member", "Section width", 150)
    _add(obj, "App::PropertyLength", "Height", "Member", "Section height", 150)
    _add(obj, "App::PropertyAngle", "Roll", "Member", "Section roll about axis", 0)


def geom_of(obj):
    return mc.member_from_points(obj.Start, obj.End, obj.Width.Value,
                                 obj.Height.Value, obj.Roll.Value)


def add_joint_props(obj, link_type="App::PropertyLink"):
    _add(obj, link_type, "TenonMember", "Joint", "Member carrying the tenon")
    _add(obj, link_type, "MortiseMember", "Joint", "Member receiving the mortise")
    _add(obj, "App::PropertyBool", "Through", "Joint", "Through tenon", True)
    _add(obj, "App::PropertyLength", "Thickness", "Joint", "0 = width/3", 0)
    _add(obj, "App::PropertyLength", "TenonWidth", "Joint", "0 = height*2/3", 0)
    _add(obj, "App::PropertyLength", "Depth", "Joint", "Blind depth, 0 = auto", 0)


def joint_params(obj):
    return mc.JointParams(obj.Through, obj.Thickness.Value,
                          obj.TenonWidth.Value, obj.Depth.Value)


def joint_geom(joint):
    return mc.joint_geometry(geom_of(joint.TenonMember),
                             geom_of(joint.MortiseMember), joint_params(joint))


def shape_for(member, joints):
    as_t, as_m = [], []
    for j in joints:
        g = joint_geom(j)
        if j.TenonMember == member:
            as_t.append(g)
        elif j.MortiseMember == member:
            as_m.append(g)
    return mc.member_shape(geom_of(member), as_t, as_m)


class _Proxy:
    def __init__(self, obj):
        obj.Proxy = self

    def dumps(self):
        return None

    def loads(self, state):
        return None

    def onDocumentRestored(self, obj):
        obj.Proxy = self


# ---------------------------------------------------------------- A1 naive
class NaiveBeam(_Proxy):
    def __init__(self, obj):
        add_member_props(obj)
        _add(obj, "App::PropertyLinkList", "Joints", "Member", "Joints on this beam")
        super().__init__(obj)

    def execute(self, obj):
        App.Console.PrintLog("execute %s\n" % obj.Name)
        obj.Shape = shape_for(obj, obj.Joints)


class NaiveJoint(_Proxy):
    def __init__(self, obj):
        add_joint_props(obj)
        super().__init__(obj)

    def execute(self, obj):
        obj.Shape = mc.baked(joint_geom(obj).tenon)


# ---------------------------------------------------------------- A3 split
class Member(_Proxy):
    def __init__(self, obj):
        add_member_props(obj)
        super().__init__(obj)

    def execute(self, obj):
        obj.Shape = mc.baked(mc.member_box(geom_of(obj)))


class Joint(_Proxy):
    def __init__(self, obj):
        add_joint_props(obj)
        super().__init__(obj)

    def execute(self, obj):
        # display shape: the tenon. Reads member parameters only.
        obj.Shape = mc.baked(joint_geom(obj).tenon)


class Timber(_Proxy):
    def __init__(self, obj):
        _add(obj, "App::PropertyLink", "Member", "Timber", "Definition")
        _add(obj, "App::PropertyLinkList", "Joints", "Timber", "Joints machining it")
        super().__init__(obj)

    def execute(self, obj):
        obj.Shape = shape_for(obj.Member, obj.Joints)


def make_member(doc, name, start, end, w, h, roll=0):
    o = doc.addObject("Part::FeaturePython", name)
    Member(o)
    o.Start, o.End, o.Width, o.Height, o.Roll = App.Vector(start), App.Vector(end), w, h, roll
    return o


def make_joint(doc, name, tenon_member, mortise_member, through=True):
    o = doc.addObject("Part::FeaturePython", name)
    Joint(o)
    o.TenonMember, o.MortiseMember, o.Through = tenon_member, mortise_member, through
    return o


def make_timber(doc, name, member):
    o = doc.addObject("Part::FeaturePython", name)
    Timber(o)
    o.Member = member
    return o


def connect(doc, name, tenon_timber, mortise_timber, through=True):
    """Create a Joint between two Timbers' Members and register it on both."""
    j = make_joint(doc, name, tenon_timber.Member, mortise_timber.Member, through)
    tenon_timber.Joints = tenon_timber.Joints + [j]
    mortise_timber.Joints = mortise_timber.Joints + [j]
    return j
