"""Document objects: Member -> Joint -> Timber (architecture A3).

Member  App::FeaturePython, no Shape. The timber's definition: axis Start /
        End, section Width x Height, Roll. Nothing else reads its result.
Joint   Part::FeaturePython. Links a tenon Member and a mortise Member and
        reads only their *parameters* (never a Shape, never a face), so it
        sits strictly between Members and Timbers in the DAG. Its own Shape
        is the tenon, for display and selection (hidden by default).
Timber  Part::FeaturePython. Links its Member and the Joints on that
        Member; its Shape is the final machined timber.

Joint bookkeeping: a Timber's ``Joints`` is a real PropertyLinkList, so the
DAG knows the Timber depends on its Joints. It is kept in sync
automatically (Joint.onChanged when a joint is relinked; FreeCAD itself
drops a deleted object from every link list, verified in
spikes/probe_links.py). The Timber still derives the joints it machines
from its Member's InList when it recomputes, so a joint that somehow is
not listed is used anyway and reported in ``Warnings``.
"""

import math
import os

import FreeCAD as App

from . import core, shapes

ICONS = os.path.join(os.path.dirname(__file__), "resources", "icons")
WOOD = (0.82, 0.66, 0.44)


def icon(name):
    return os.path.join(ICONS, name + ".svg")


def _add(obj, kind, name, group, doc, value=None, mode=None):
    if name not in obj.PropertiesList:
        obj.addProperty(kind, name, group, doc)
        if value is not None:
            setattr(obj, name, value)
    if mode is not None:
        obj.setEditorMode(name, mode)


def is_type(obj, cls):
    return getattr(getattr(obj, "Proxy", None), "TYPE", None) == cls.TYPE


def _busy(doc):
    """True while FreeCAD is restoring, undoing or redoing: the document is
    being put back to a known state and must not be edited from hooks."""
    return doc is None or doc.Restoring or doc.Transacting


class _Proxy:
    TYPE = None

    def __init__(self, obj):
        obj.Proxy = self
        self.setup(obj)

    def setup(self, obj):
        pass

    def onDocumentRestored(self, obj):
        obj.Proxy = self
        self.setup(obj)

    def dumps(self):
        return None

    def loads(self, state):
        return None


# ------------------------------------------------------------------ Member
class Member(_Proxy):
    TYPE = "Mortise::Member"

    def setup(self, obj):
        _add(obj, "App::PropertyVector", "Start", "Member", "Axis start (global)")
        _add(obj, "App::PropertyVector", "End", "Member", "Axis end (global)",
             App.Vector(0, 0, 3000))
        _add(obj, "App::PropertyLength", "Width", "Member",
             "Section size along the member's y (horizontal for a sloping or "
             "level member, global Y for a vertical one before Roll)", 150)
        _add(obj, "App::PropertyLength", "Height", "Member",
             "Section size along the member's z (up for a level member)", 150)
        _add(obj, "App::PropertyAngle", "Roll", "Member",
             "Section rotation about the axis", 0)
        _add(obj, "App::PropertyLength", "Length", "Member",
             "Axis length (result)", mode=1)

    def execute(self, obj):
        f = frame_of(obj)
        if abs(obj.Length.Value - f.length) > 1e-9:
            obj.Length = f.length


def frame_of(member):
    return core.member_frame(member.Start, member.End, member.Width.Value,
                             member.Height.Value, member.Roll.Value)


# ------------------------------------------------------------------- Joint
JOINT_PARAMS = (
    # property, JointParams field, kind, doc
    ("Through", "through", "App::PropertyBool",
     "Through tenon (else blind)"),
    ("Thickness", "thickness", "App::PropertyLength",
     "Tenon thickness across the tenon member's width; 0 = auto "
     "(placeholder: width / 3)"),
    ("TenonWidth", "tenon_width", "App::PropertyLength",
     "Tenon width across the tenon member's height; 0 = auto "
     "(placeholder: height * 2/3)"),
    ("TenonLength", "tenon_length", "App::PropertyLength",
     "Blind tenon length along the tenon axis; 0 = auto (placeholder: 2/3 "
     "of the depth behind the shoulder). Ignored for a through tenon"),
    ("ThicknessOffset", "thickness_offset", "App::PropertyDistance",
     "Shift of the tenon centre along the tenon member's width"),
    ("WidthOffset", "width_offset", "App::PropertyDistance",
     "Shift of the tenon centre along the tenon member's height"),
    ("ShoulderDepth", "shoulder_depth", "App::PropertyLength",
     "Housing: the whole tenon member section is let into the mortise "
     "member this deep (normal to its face); 0 = plain shoulder"),
    ("MortiseClearance", "mortise_clearance", "App::PropertyLength",
     "Blind mortise cut this much deeper than the tenon"),
)


class Joint(_Proxy):
    """Square-cut through or blind mortise and tenon."""
    TYPE = "Mortise::Joint"

    def setup(self, obj):
        _add(obj, "App::PropertyLink", "TenonMember", "Joint",
             "Member whose end carries the tenon")
        _add(obj, "App::PropertyLink", "MortiseMember", "Joint",
             "Member whose side receives the mortise")
        for prop, _field, kind, doc in JOINT_PARAMS:
            _add(obj, kind, prop, "Joint", doc,
                 True if kind == "App::PropertyBool" else None)
        for prop, kind, doc in (
                ("ActualThickness", "App::PropertyLength", "Tenon thickness used"),
                ("ActualTenonWidth", "App::PropertyLength", "Tenon width used"),
                ("ActualTenonLength", "App::PropertyLength", "Tenon length used"),
                ("EntryAngle", "App::PropertyAngle", "Angle off square entry"),
                ("TenonEnd", "App::PropertyString", "Tenon member end (Start/End)"),
                ("Face", "App::PropertyString", "Mortise member face (+y/-y/+z/-z)")):
            _add(obj, kind, prop, "Result", doc, mode=1)
        obj.setEditorMode("Placement", 2)

    def execute(self, obj):
        lay = layout_of(obj)
        vals = {"ActualThickness": lay.thickness,
                "ActualTenonWidth": lay.tenon_width,
                "ActualTenonLength": lay.tenon_length,
                "EntryAngle": math.degrees(math.acos(min(1.0, lay.cos_entry)))}
        for k, v in vals.items():
            if abs(getattr(obj, k).Value - v) > 1e-9:
                setattr(obj, k, v)
        end = "End" if lay.tenon_at_end else "Start"
        if obj.TenonEnd != end:
            obj.TenonEnd = end
        if obj.Face != lay.face_name:
            obj.Face = lay.face_name
        obj.Shape = shapes.baked(shapes.hexa_solid(lay.tenon))

    def onChanged(self, obj, prop):
        if prop in ("TenonMember", "MortiseMember"):
            if _busy(obj.Document) or getattr(obj, "Removing", False):
                return
            sync_links(obj.Document)


def params_of(joint):
    kw = {}
    for prop, field, kind, _ in JOINT_PARAMS:
        v = getattr(joint, prop)
        kw[field] = v if kind == "App::PropertyBool" else v.Value
    return core.JointParams(**kw)


def layout_of(joint):
    t, m = joint.TenonMember, joint.MortiseMember
    if t is None or m is None:
        raise ValueError("%s: tenon and mortise members must both be set" % joint.Label)
    if not (is_type(t, Member) and is_type(m, Member)):
        raise ValueError("%s: links must point at Mortise Members" % joint.Label)
    if t == m:
        raise ValueError("%s: a member cannot be jointed to itself" % joint.Label)
    return core.joint_layout(frame_of(t), frame_of(m), params_of(joint))


# ------------------------------------------------------------------ Timber
class Timber(_Proxy):
    TYPE = "Mortise::Timber"

    def setup(self, obj):
        _add(obj, "App::PropertyLink", "Member", "Timber", "Definition (axis, section)")
        _add(obj, "App::PropertyLinkList", "Joints", "Timber",
             "Joints machining this timber (kept in sync automatically)", mode=1)
        _add(obj, "App::PropertyStringList", "Warnings", "Timber",
             "Joint conflicts and other problems found at the last recompute", mode=1)
        obj.setEditorMode("Placement", 2)

    def execute(self, obj):
        member = obj.Member
        if member is None or not is_type(member, Member):
            raise ValueError("%s: no Member linked" % obj.Label)
        listed = [j for j in obj.Joints if is_type(j, Joint)]
        used = [j for j in listed if member in (j.TenonMember, j.MortiseMember)]
        notes = []
        for j in joints_on(member):
            if j not in used:
                used.append(j)
                notes.append("%s acts on this timber but is not in Joints "
                             "(run Mortise > Repair joint links)" % j.Label)
        as_t, as_m = [], []
        for j in used:
            try:
                lay = layout_of(j)
            except ValueError as e:
                raise ValueError("%s: joint %s: %s" % (obj.Label, j.Label, e)) from None
            (as_t if j.TenonMember == member else as_m).append((j.Label, lay))
        plan = core.plan_member(frame_of(member), as_t, as_m)
        if plan.errors:
            raise ValueError("%s: %s" % (obj.Label, "; ".join(plan.errors)))
        notes += plan.warnings
        if list(obj.Warnings) != notes:
            obj.Warnings = notes
            for n in notes:
                App.Console.PrintWarning("Mortise: %s: %s\n" % (obj.Label, n))
        obj.Shape = shapes.member_shape(plan)

    def onChanged(self, obj, prop):
        if prop not in ("Member", "Label"):
            return
        if _busy(obj.Document) or getattr(obj, "Removing", False):
            return
        if prop == "Member":
            sync_links(obj.Document)
        elif getattr(obj, "Member", None) is not None:
            want = obj.Label + " member"
            if obj.Member.Label != want:
                obj.Member.Label = want


# ----------------------------------------------------------------- helpers
def joints_on(member):
    return [o for o in member.InList
            if is_type(o, Joint) and member in (o.TenonMember, o.MortiseMember)]


def timbers_of(member):
    return [o for o in member.InList if is_type(o, Timber) and o.Member == member]


def timber_of(member):
    ts = timbers_of(member)
    return ts[0] if ts else None


def member_of(obj):
    """Member of a Timber, or the Member itself."""
    if is_type(obj, Timber):
        return obj.Member
    if is_type(obj, Member):
        return obj
    return None


def sync_links(doc):
    """Make every Timber's Joints list match the joints that reference its
    Member (keeps existing order, appends new ones). Returns the number of
    Timbers changed."""
    changed = 0
    for t in [o for o in doc.Objects if is_type(o, Timber)]:
        if t.Member is None:
            want = []
        else:
            on = joints_on(t.Member)
            want = [j for j in t.Joints if j in on] + [j for j in on if j not in t.Joints]
        if list(t.Joints) != want:
            t.Joints = want
            changed += 1
    return changed


def _setup_view(obj, vp_cls, visible=True):
    if App.GuiUp and obj.ViewObject is not None:
        vp_cls(obj.ViewObject)
        if hasattr(obj.ViewObject, "ShapeColor"):
            obj.ViewObject.ShapeColor = WOOD
        obj.ViewObject.Visibility = visible


def make_member(doc, start, end, width=150, height=150, roll=0.0, name="Member"):
    obj = doc.addObject("App::FeaturePython", name)
    Member(obj)
    obj.Start, obj.End = App.Vector(*start), App.Vector(*end)
    obj.Width, obj.Height, obj.Roll = width, height, roll
    _setup_view(obj, ViewProviderMember)
    return obj


def make_timber(start, end, width=150, height=150, roll=0.0, label="Timber", doc=None):
    """Member + Timber pair. Returns the Timber (its Member is .Member)."""
    doc = doc or App.ActiveDocument or App.newDocument()
    m = make_member(doc, start, end, width, height, roll, name=label + "Member")
    m.Label = label + " member"
    obj = doc.addObject("Part::FeaturePython", label)
    Timber(obj)
    obj.Label = label
    obj.Member = m
    _setup_view(obj, ViewProviderTimber)
    return obj


def make_joint(tenon, mortise, label="MortiseTenon", doc=None, **params):
    """Mortise and tenon between two Timbers (or Members), tenon first.
    params: JointParams field names or Joint property names."""
    tm, mm = member_of(tenon), member_of(mortise)
    if tm is None or mm is None:
        raise ValueError("select two Mortise timbers")
    doc = doc or tm.Document
    obj = doc.addObject("Part::FeaturePython", label)
    Joint(obj)
    obj.Label = label
    by_field = {f: p for p, f, _, _ in JOINT_PARAMS}
    for k, v in params.items():
        setattr(obj, by_field.get(k, k), v)
    obj.TenonMember = tm
    obj.MortiseMember = mm
    sync_links(doc)  # onChanged already did; harmless if nothing changed
    _setup_view(obj, ViewProviderJoint, visible=False)
    return obj


def delete_timber(timber):
    """Remove a Timber, its Member and every Joint on that Member."""
    doc = timber.Document
    m = timber.Member
    names = [timber.Name]
    if m is not None:
        names = [j.Name for j in joints_on(m)] + names
        if all(t == timber for t in timbers_of(m)):
            names.append(m.Name)
    for n in names:
        if doc.getObject(n) is not None:
            doc.removeObject(n)


# ------------------------------------------------------------ view providers
class _ViewProvider:
    ICON = None

    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        return icon(self.ICON)

    def dumps(self):
        return None

    def loads(self, state):
        return None


class ViewProviderMember(_ViewProvider):
    ICON = "member"


class ViewProviderJoint(_ViewProvider):
    ICON = "joint"

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        from . import taskpanels
        taskpanels.show_joint_panel(joint=vobj.Object)
        return True

    def unsetEdit(self, vobj, mode=0):
        return mode == 0 or None

    def doubleClicked(self, vobj):
        import FreeCADGui as Gui
        Gui.ActiveDocument.setEdit(vobj.Object.Name)
        return True


class ViewProviderTimber(_ViewProvider):
    """Tree: a Timber claims its Member and the joints whose tenon it
    carries, so a user sees one object per timber."""
    ICON = "timber"

    def claimChildren(self):
        o = self.Object
        kids = [o.Member] if o.Member is not None else []
        kids += [j for j in o.Joints if is_type(j, Joint) and j.TenonMember == o.Member]
        return kids

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        from . import taskpanels
        taskpanels.show_timber_panel(timber=vobj.Object)
        return True

    def unsetEdit(self, vobj, mode=0):
        return mode == 0 or None

    def doubleClicked(self, vobj):
        import FreeCADGui as Gui
        Gui.ActiveDocument.setEdit(vobj.Object.Name)
        return True

    def onDelete(self, vobj, subelements):
        """Deleting a timber also deletes its Member and the joints on it
        (they cannot exist without it)."""
        o = vobj.Object
        m = o.Member
        if m is not None:
            doc = o.Document
            for j in joints_on(m):
                doc.removeObject(j.Name)
            if all(t == o for t in timbers_of(m)):
                doc.removeObject(m.Name)
        return True
