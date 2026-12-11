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

import os

import FreeCAD as App

from . import core, joints, legacy, shapes, traditions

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


def _set_format(obj, fmt):
    """Hidden format number (legacy.FORMAT_PROP): which version's rules
    the object was last saved under."""
    if legacy.FORMAT_PROP not in obj.PropertiesList:
        obj.addProperty("App::PropertyInteger", legacy.FORMAT_PROP, "Base",
                        "Mortise document format (old-file migration, legacy.py)")
        obj.setEditorMode(legacy.FORMAT_PROP, 2)
    if getattr(obj, legacy.FORMAT_PROP) != fmt:
        setattr(obj, legacy.FORMAT_PROP, fmt)


class _Proxy:
    TYPE = None

    def __init__(self, obj):
        obj.Proxy = self
        self.setup(obj)
        _set_format(obj, legacy.FORMAT)

    def setup(self, obj, restored=False):
        pass

    def onDocumentRestored(self, obj):
        obj.Proxy = self
        had = set(obj.PropertiesList)
        fmt = getattr(obj, legacy.FORMAT_PROP, 0)
        self.setup(obj, restored=True)
        absent = set(obj.PropertiesList) - had

        def get(name):
            v = getattr(obj, name)
            return getattr(v, "Value", v)
        for k, v in legacy.updates(self.TYPE.split("::")[1], absent, fmt, get).items():
            setattr(obj, k, v)
        _set_format(obj, legacy.FORMAT)

    def dumps(self):
        return None

    def loads(self, state):
        return None


# ------------------------------------------------------------------ Member
class Member(_Proxy):
    TYPE = "Mortise::Member"

    def setup(self, obj, restored=False):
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
        # jowl post (TRADA p50 Fig 5.31, p116): widened head, from parameters
        _add(obj, "App::PropertyLength", "JowlSize", "Jowl",
             "Jowl: extra section depth at the head on JowlFace; 0 = no jowl", 0)
        _add(obj, "App::PropertyLength", "JowlLength", "Jowl",
             "Length of the full-size jowl, back from the head end (chosen "
             "default: the book gives no size)", 300)
        _add(obj, "App::PropertyLength", "JowlTaper", "Jowl",
             "Length of the straight taper from the full jowl back to the plain "
             "section (chosen default)", 600)
        if "JowlFace" not in obj.PropertiesList:
            obj.addProperty("App::PropertyEnumeration", "JowlFace", "Jowl",
                            "Face of the section that the jowl widens (+z is up for "
                            "a level member, global X for a vertical one before Roll)")
            obj.JowlFace = list(core.JOWL_FACES)
        if "JowlEnd" not in obj.PropertiesList:
            obj.addProperty("App::PropertyEnumeration", "JowlEnd", "Jowl",
                            "Member end that carries the jowl (End: the head of a "
                            "post drawn upwards)")
            obj.JowlEnd = ["End", "Start"]
        # curved braces (pathway step 4; TRADA p57, p116, Figs 5.19, 5.28)
        if "Curve" not in obj.PropertiesList:
            obj.addProperty("App::PropertyEnumeration", "Curve", "Curve",
                            "Straight; Arched axis (curved stock, the whole section "
                            "follows a circular arc from Start to End, straight at the "
                            "ends); Arched soffit (straight timber with one face cut to "
                            "an arc, as the collar brace of TRADA Fig 5.28)")
            obj.Curve = list(core.CURVE_KINDS)
        _add(obj, "App::PropertyLength", "Rise", "Curve",
             "Arched axis: how far the axis bows from the chord at mid length. "
             "Arched soffit: how deep the arc is cut into CurveFace at mid length", 0)
        if "CurveFace" not in obj.PropertiesList:
            obj.addProperty("App::PropertyEnumeration", "CurveFace", "Curve",
                            "Section face the arch bows towards (arched axis), or the "
                            "face cut to the arc (arched soffit)")
            obj.CurveFace = list(core.JOWL_FACES)
            obj.CurveFace = "-z"
        _add(obj, "App::PropertyLength", "StraightEnds", "Curve",
             "Straight length at each end, where the joints are laid out along the "
             "end's tangent; 0 = auto (the section size in the plane of the curve)", 0)
        # cruck blade (piece 18; docs/cruck-sources.md)
        enum = list(obj.getEnumerationsOfProperty("Curve") or [])
        if enum != list(core.CURVE_KINDS):      # files from before the cruck blade
            cur = obj.Curve
            obj.Curve = list(core.CURVE_KINDS)
            obj.Curve = cur
        _add(obj, "App::PropertyVector", "Elbow", "Curve",
             "Cruck blade: the elbow, where the straight foot leg (from Start) and "
             "the straight head leg (to End) meet; it must lie in the plane of the "
             "blade's depth (the member's z for Roll 0)")
        _add(obj, "App::PropertyLength", "BendRadius", "Curve",
             "Cruck blade: radius of the bend between the legs, at the axis; 0 = auto "
             "(%g x the blade's depth, chosen)" % core.CRUCK_RADIUS_OF_DEPTH, 0)
        _add(obj, "App::PropertyLength", "HeadDepth", "Curve",
             "Cruck blade: depth of the head leg; 0 = the blade's own depth (no "
             "taper). Smaller tapers the blade towards its head, the narrowing in "
             "the bend (Sobon, Hand Hewn p70: tapered blades)", 0)
        _add(obj, "App::PropertyString", "Tree", "Curve",
             "Cruck blades sawn from one curved tree (mirror halves) share a mark "
             "here; the cut list gives the log they come from")
        _add(obj, "App::PropertyLength", "AxisLength", "Member",
             "Length along the (possibly curved) axis (result)", mode=1)
        _add(obj, "App::PropertyString", "Role", "Member",
             "What the timber is in the frame (post, plate, sill, tie, brace, "
             "windbrace, rafter, principal, collar, purlin, ridge); set by the "
             "frame generator, read by the IFC export. Empty: judged from the "
             "axis direction. No effect on the geometry")

    def execute(self, obj):
        f = frame_of(obj)
        if abs(obj.Length.Value - f.length) > 1e-9:
            obj.Length = f.length
        ax = core.bend_of(f).axis_length() if core.is_bent(f) else f.length
        if abs(obj.AxisLength.Value - ax) > 1e-9:
            obj.AxisLength = ax


def jowl_of(member):
    """core.Jowl of a Member, or None."""
    size = member.JowlSize.Value if hasattr(member, "JowlSize") else 0.0
    if size <= 0:
        return None
    return core.Jowl(member.JowlEnd == "End", member.JowlFace, size,
                     member.JowlLength.Value, member.JowlTaper.Value)


def curve_of(member, straight=None):
    """core.Curve of a Member, or None for a straight one. A cruck blade's
    curve is found from its Elbow point in the straight chord frame
    ``straight`` (raises ValueError when the elbow is out of the blade's
    plane)."""
    kind = getattr(member, "Curve", core.STRAIGHT)
    if kind == core.CRUCK:
        head = member.HeadDepth.Value if hasattr(member, "HeadDepth") else 0.0
        return core.cruck_curve(straight, member.Elbow, member.BendRadius.Value,
                                member.Label, head)
    if kind == core.STRAIGHT or member.Rise.Value <= 0:
        return None
    return core.Curve(kind, member.CurveFace, member.Rise.Value, member.StraightEnds.Value)


def frame_of(member):
    jowl = jowl_of(member)
    straight = None
    if getattr(member, "Curve", core.STRAIGHT) == core.CRUCK:
        straight = core.member_frame(member.Start, member.End, member.Width.Value,
                                     member.Height.Value, member.Roll.Value)
    return core.member_frame(member.Start, member.End, member.Width.Value,
                             member.Height.Value, member.Roll.Value, jowl,
                             curve_of(member, straight))


# -------------------------------------------------------------- traditions
# Tradition of new joints when the document names none. Step 1 and 2 test
# suites pin this to traditions.LEGACY to keep checking step 2 behaviour.
FALLBACK_TRADITION = traditions.DEFAULT
META_KEY = "MortiseTradition"


def default_tradition(doc):
    """Tradition a new joint in this document starts with: the document's
    own setting (Meta, saved in the file), else FALLBACK_TRADITION."""
    try:
        name = doc.Meta.get(META_KEY)
    except Exception:
        name = None
    return name if name in traditions.NAMES else FALLBACK_TRADITION


def set_default_tradition(doc, name, joints_too=False):
    """Set the document's tradition for new joints. joints_too: also switch
    every existing joint (one explicit action, never implicit). Returns the
    joints changed."""
    traditions.get(name)
    meta = dict(doc.Meta)
    meta[META_KEY] = name
    doc.Meta = meta
    changed = []
    if joints_too:
        for o in doc.Objects:
            if is_type(o, Joint) and o.Tradition != name:
                o.Tradition = name
                changed.append(o)
    return changed


# ------------------------------------------------------------------- Joint
FC_KIND = {"bool": "App::PropertyBool", "length": "App::PropertyLength",
           "distance": "App::PropertyDistance", "int": "App::PropertyInteger",
           "enum": "App::PropertyEnumeration"}

# step 1 table, kept for scripts: (property, JointParams field, kind, doc)
JOINT_PARAMS = tuple((n, f, FC_KIND[joints.PROP[n].kind], joints.PROP[n].doc)
                     for n, f in (("Through", "through"), ("Thickness", "thickness"),
                                  ("TenonWidth", "tenon_width"),
                                  ("TenonLength", "tenon_length"),
                                  ("ThicknessOffset", "thickness_offset"),
                                  ("WidthOffset", "width_offset"),
                                  ("ShoulderDepth", "shoulder_depth"),
                                  ("MortiseClearance", "mortise_clearance")))

RESULTS = (
    ("ActualThickness", "App::PropertyLength", "Tenon thickness used"),
    ("ActualTenonWidth", "App::PropertyLength", "Tenon width used"),
    ("ActualTenonLength", "App::PropertyLength", "Tenon length used"),
    ("EntryAngle", "App::PropertyAngle", "Angle off square entry"),
    ("TenonEnd", "App::PropertyString", "Tenon member end (Start/End)"),
    ("Face", "App::PropertyString", "Mortise member face (+y/-y/+z/-z)"),
    ("Topology", "App::PropertyString",
     "How the two members meet (end to side, crossing, corner, collinear)"),
    ("Variant", "App::PropertyString", "Variant of the joint type (e.g. cross lap)"),
    ("Summary", "App::PropertyString", "What was built, in words"),
    ("LooseParts", "App::PropertyInteger", "Number of pegs and wedges"),
    ("Drying", "App::PropertyString",
     "Green oak drying notes from the tradition (shrinkage across the grain)"),
    ("BirdsmouthCut", "App::PropertyLength",
     "Birdsmouth: depth of the notch in the rafter, square to it"),
    ("HousingDepth", "App::PropertyLength",
     "Trenched housing: depth of the housing, square to the housed face"),
)
TENON_RESULTS = ("ActualThickness", "ActualTenonWidth", "ActualTenonLength",
                 "EntryAngle", "TenonEnd", "Face")


class Joint(_Proxy):
    """A joint of any registered type between two Members. The links keep
    their step 1 names: TenonMember is the first member (tenon, first lap
    member, first scarf half), MortiseMember the second."""
    TYPE = "Mortise::Joint"

    def setup(self, obj, restored=False):
        new_tradition = "Tradition" not in obj.PropertiesList
        _add(obj, "App::PropertyLink", "TenonMember", "Joint",
             "First member: carries the tenon (mortise and tenon, tusk tenon), "
             "or the first lap / scarf member")
        _add(obj, "App::PropertyLink", "MortiseMember", "Joint",
             "Second member: receives the mortise, or the second lap / scarf member")
        if "JointType" not in obj.PropertiesList:
            obj.addProperty("App::PropertyEnumeration", "JointType", "Joint",
                            "Joint type (only types that fit how the members "
                            "meet can be built)")
            obj.JointType = joints.names()
            obj.JointType = joints.DEFAULT
        elif list(obj.getEnumerationsOfProperty("JointType")) != joints.names():
            cur = obj.JointType
            obj.JointType = joints.names()
            obj.JointType = cur if cur in joints.names() else joints.DEFAULT
        for p in joints.PROPS:
            if p.name in obj.PropertiesList:
                if p.kind == "enum" and \
                        list(obj.getEnumerationsOfProperty(p.name)) != list(p.enum):
                    cur = getattr(obj, p.name)
                    setattr(obj, p.name, list(p.enum))
                    setattr(obj, p.name, cur if cur in p.enum else (p.default or p.enum[0]))
                continue
            obj.addProperty(FC_KIND[p.kind], p.name, p.group, p.doc)
            if p.kind == "enum":
                setattr(obj, p.name, list(p.enum))
            if p.default is not None:
                setattr(obj, p.name, p.default)
        for prop, kind, doc in RESULTS:
            _add(obj, kind, prop, "Result", doc, mode=1)
        if new_tradition and not restored:
            # a restored file from before step 3 gets the placeholder
            # tradition from legacy.updates instead
            obj.Tradition = default_tradition(obj.Document)
        obj.setEditorMode("Placement", 2)
        update_editor_modes(obj)

    def execute(self, obj):
        update_editor_modes(obj)
        res = result_of(obj)
        vals = dict(res.results)
        vals.update(Topology=core.KIND_LABELS.get(res.kind, res.kind),
                    Summary=res.summary, LooseParts=len(res.loose))
        vals.setdefault("Variant", "")
        vals.setdefault("Drying", "")
        vals.setdefault("BirdsmouthCut", 0.0)
        vals.setdefault("HousingDepth", 0.0)
        for prop in TENON_RESULTS:
            vals.setdefault(prop, "" if prop in ("TenonEnd", "Face") else 0.0)
        for k, v in vals.items():
            cur = getattr(obj, k)
            cur = getattr(cur, "Value", cur)
            if isinstance(v, float):
                if abs(cur - v) > 1e-9:
                    setattr(obj, k, v)
            elif cur != v:
                setattr(obj, k, v)
        solids = res.loose or res.display
        obj.Shape = shapes.compound_of(solids)

    def onChanged(self, obj, prop):
        if prop in ("TenonMember", "MortiseMember"):
            if _busy(obj.Document) or getattr(obj, "Removing", False):
                return
            sync_links(obj.Document)
        elif prop == "JointType" and getattr(obj, "Proxy", None) is not None:
            update_editor_modes(obj)


def update_editor_modes(obj):
    """Show only the parameters the joint's type uses."""
    try:
        used = set(joints.get(obj.JointType).USES)
    except (ValueError, AttributeError):
        return
    for p in joints.PROPS:
        if p.name in obj.PropertiesList:
            want = 0 if p.name in used else 2
            if obj.getEditorMode(p.name) != ([] if want == 0 else ["Hidden"]):
                obj.setEditorMode(p.name, want)


def params_of(joint):
    """Every joint parameter as a plain dict (lengths as floats)."""
    out = {}
    for p in joints.PROPS:
        v = getattr(joint, p.name)
        out[p.name] = getattr(v, "Value", v)
    return out


def frames_of(joint):
    t, m = joint.TenonMember, joint.MortiseMember
    if t is None or m is None:
        raise ValueError("%s: both members must be set" % joint.Label)
    if not (is_type(t, Member) and is_type(m, Member)):
        raise ValueError("%s: links must point at Mortise Members" % joint.Label)
    if t == m:
        raise ValueError("%s: a member cannot be jointed to itself" % joint.Label)
    return joint_frames(frame_of(t), frame_of(m), joint.Label)


def joint_frames(a, b, label="joint"):
    """The straight frames a joint between two member frames is laid out in
    (core.joint_frames without the legs): an arched brace's end tangent
    frame, a cruck blade's leg frame."""
    fa, fb, _la, _lb = core.joint_frames(a, b, label)
    return fa, fb


def connection_of(joint):
    return core.connect(*frames_of(joint))


def result_of(joint):
    """joints.JointResult of a Joint, from Member parameters only. Each
    cut records the cruck blade leg it was laid out on (core.plan_cuts
    checks it stays off the bend)."""
    t, m = joint.TenonMember, joint.MortiseMember
    frames_of(joint)          # the link checks
    return joints.layout_frames(joint.JointType, frame_of(t), frame_of(m),
                                params_of(joint), joint.Label)


def layout_of(joint):
    """Type-specific layout (core.JointLayout for mortise and tenon and
    tusk tenon; step 1 tests and scripts use this)."""
    return result_of(joint).detail


# ------------------------------------------------------------------ Timber
class Timber(_Proxy):
    TYPE = "Mortise::Timber"

    def setup(self, obj, restored=False):
        _add(obj, "App::PropertyLink", "Member", "Timber", "Definition (axis, section)")
        _add(obj, "App::PropertyLinkList", "Joints", "Timber",
             "Joints machining this timber (kept in sync automatically)", mode=1)
        _add(obj, "App::PropertyStringList", "Warnings", "Timber",
             "Joint conflicts and other problems found at the last recompute", mode=1)
        obj.setEditorMode("Placement", 2)

    def execute(self, obj):
        plan, notes, _used = timber_plan(obj)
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


def timber_plan(obj):
    """(core.MemberPlan, notes, [(joint, JointResult)]) of a Timber, from
    its Member and the joints on it (parameters only)."""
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
    items, results = [], []
    for j in used:
        try:
            res = result_of(j)
        except ValueError as e:
            raise ValueError("%s: joint %s: %s" % (obj.Label, j.Label, e)) from None
        items.append((j.Label, res.cuts[0 if j.TenonMember == member else 1]))
        results.append((j, res))
    return core.plan_cuts(frame_of(member), items), notes, results


# ---------------------------------------------------------------- cut list
def cut_list(doc):
    """Cut list rows (cutlist.COLUMNS) for every Timber and Joint in a
    document, in document order."""
    from . import cutlist
    ts, seen, jres = [], set(), []
    for o in doc.Objects:
        if not is_type(o, Timber):
            continue
        plan, _notes, results = timber_plan(o)
        vol = o.Shape.Volume / 1e9 if not o.Shape.isNull() else None
        ts.append((o.Label, frame_of(o.Member), plan,
                   ["%s (%s)" % (j.Label, j.JointType) for j, _r in results], vol))
        for j, r in results:
            if j.Name not in seen:
                seen.add(j.Name)
                jres.append((j.Label, r))
    trees = {o.Label: o.Member.Tree for o in doc.Objects
             if is_type(o, Timber) and o.Member is not None
             and getattr(o.Member, "Tree", "")}
    return cutlist.rows(ts, jres, trees, marks=grid_marks(doc))


def grid_marks(doc):
    """{timber label: grid mark} (gridmarks.py, Mitchell pp86-88) for the
    posts and level beams of a document."""
    from . import gridmarks
    frames = {o.Label: frame_of(o.Member) for o in doc.Objects
              if is_type(o, Timber) and o.Member is not None}
    return gridmarks.marks(frames)


def write_cut_list_csv(doc, path):
    from . import cutlist
    table = cut_list(doc)
    with open(path, "w", newline="") as fh:
        cutlist.to_csv(table, fh)
    return table


def frame_report(doc, title=None, deflection=2.0):
    """Data for report.html: the cut list, every joint with its tradition
    and the tradition rules its type asked for (with their status and
    source), warnings, and the timbers' edges as 3D polylines for the
    overview."""
    from . import cutlist, traditions
    rows = cut_list(doc)
    ts = [o for o in doc.Objects if is_type(o, Timber)]
    js = [o for o in doc.Objects if is_type(o, Joint)]
    warnings = []
    for t in ts:
        for w in t.Warnings:
            warnings.append((t.Label, w))
        if "Invalid" in t.State:
            warnings.append((t.Label, "invalid: the timber did not build"))
    jrows, rules, used_trads = [], {}, {}
    for j in js:
        params = params_of(j)
        trad = params.get("Tradition") or traditions.DEFAULT
        try:
            with traditions.recording(trad) as rec:
                r = result_of(j)
            summary, jw = r.summary, list(r.warnings)
        except ValueError as e:
            summary, jw = "not built", [str(e)]
            rec = None
        for w in jw:
            warnings.append((j.Label, w))
        names = [m.Label.replace("Member", "") for m in (j.TenonMember, j.MortiseMember)
                 if m is not None]
        jrows.append({"label": j.Label, "type": j.JointType, "members": " / ".join(names),
                      "tradition": trad, "summary": summary, "warnings": jw})
        tobj = traditions.get(trad)
        used_trads[trad] = tobj.citation
        key = (j.JointType, trad)
        rules.setdefault(key, [])
        have = {k for k, _s, _c in rules[key]}
        for k in (rec.used if rec else []):
            if k in have:
                continue
            rule, owner = tobj.rule(k)
            rules.setdefault(key, []).append((k, tobj.status(k), rule.source))
            have.add(k)
    polylines = []
    for t in ts:
        if t.Shape.isNull():
            continue
        for e in t.Shape.Edges:
            try:
                pts = e.discretize(Deflection=deflection)
            except Exception:
                continue
            polylines.append(([(q.x, q.y, q.z) for q in pts], 0.6))
    pegs = sum(r["Count"] for r in rows if r["Kind"] == "Total pegs")
    vol = sum(r["Volume (m3)"] or 0 for r in rows if r["Kind"] == "Total volume")
    summary = [("timbers", len(ts)), ("joints", len(js)), ("pegs", pegs),
               ("oak, m3", "%.2f" % vol), ("warnings", len(warnings))]
    asm = []
    try:
        _an, plan = assembly_plan(doc)
        if plan is not None:
            from . import assembly
            asm = assembly.lines(plan)
    except Exception as e:       # the report must not fail on the check
        asm = ["assembly order not worked out: %s" % e]
    return {"assembly": asm,
            "title": title or "Frame report: %s" % doc.Label, "document": doc.Label,
            "summary": summary, "polylines": polylines, "cut_rows": rows, "joints": jrows,
            "rules": rules, "traditions": used_trads, "warnings": warnings}


def assembly_plan(doc, keep=None):
    """Assembly order of the document's timbers from their final geometry
    (assembly.py): (Analysis, Plan), timbers named by Label. keep: the label
    of the timber placed first (default the lowest one)."""
    from . import assembly
    members, by_member = {}, {}
    for o in doc.Objects:
        if not is_type(o, Timber) or "Invalid" in o.State:
            continue
        plan, _notes, _res = timber_plan(o)
        members[o.Label] = (frame_of(o.Member), plan)
        by_member[o.Member.Name] = o.Label
    links = []
    for j in doc.Objects:
        if not is_type(j, Joint) or j.TenonMember is None or j.MortiseMember is None:
            continue
        a = by_member.get(j.TenonMember.Name)
        b = by_member.get(j.MortiseMember.Name)
        if a and b:
            links.append((j.Label, a, b))
    if not members:
        return None, None
    if keep is None:
        keep = min(members, key=lambda n: min(
            p.z for p in core.member_body(members[n][0]).vertices))
    return assembly.analyse(members, links, keep=keep)


def write_report(doc, path, title=None):
    """The frame summary report (report.html) written to path."""
    from . import report
    data = frame_report(doc, title)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(report.html(data))
    return data


def make_cut_list_sheet(doc, name="CutList"):
    """Write the cut list into a Spreadsheet (made, or cleared and
    refilled). Returns (sheet, rows)."""
    from . import cutlist
    table = cut_list(doc)
    sheet = doc.getObject(name)
    if sheet is None or sheet.TypeId != "Spreadsheet::Sheet":
        sheet = doc.addObject("Spreadsheet::Sheet", name)
        sheet.Label = "Cut list"
    else:
        sheet.clearAll()
    cols = [chr(ord("A") + i) for i in range(len(cutlist.COLUMNS))]
    for c, h in zip(cols, cutlist.COLUMNS):
        sheet.set("%s1" % c, h)
    for r, row in enumerate(table, start=2):
        for c, h in zip(cols, cutlist.COLUMNS):
            v = row[h]
            if v == "" or v is None:
                continue
            # a leading quote keeps text text (a section "200 x 200" is not
            # a formula); numbers stay numbers
            sheet.set("%s%d" % (c, r), repr(v) if isinstance(v, (int, float)) else "'" + str(v))
    doc.recompute()
    return sheet, table


# -------------------------------------------------------------------- BTLx
def btlx_parts(doc):
    """[btlx.PartExport] for every Timber in a document."""
    from . import btlx
    out = []
    n = 0
    for o in doc.Objects:
        if not is_type(o, Timber):
            continue
        n += 1
        plan, _notes, results = timber_plan(o)
        items = [(j.Label, r.type_name, r.cuts[0 if j.TenonMember == o.Member else 1],
                  r.detail) for j, r in results]
        out.append(btlx.export_part(o.Label, n, frame_of(o.Member), plan, items))
    return out


def export_btlx(doc, path, project=None):
    """Write a BTLx 2.3.1 file for every Timber in the document. Returns
    the parts (each with its processings and what was not exported)."""
    from . import btlx
    parts = btlx_parts(doc)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(btlx.to_xml(project or doc.Label, parts))
    return parts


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


def make_member(doc, start, end, width=150, height=150, roll=0.0, name="Member",
                jowl=None, curve=None):
    obj = doc.addObject("App::FeaturePython", name)
    Member(obj)
    obj.Start, obj.End = App.Vector(*start), App.Vector(*end)
    obj.Width, obj.Height, obj.Roll = width, height, roll
    if jowl:
        for k, v in jowl.items():
            setattr(obj, "Jowl" + k, v)
    if curve:
        for k, v in curve.items():
            setattr(obj, k, v)
    _setup_view(obj, ViewProviderMember)
    return obj


def make_timber(start, end, width=150, height=150, roll=0.0, label="Timber", doc=None,
                jowl=None, curve=None):
    """Member + Timber pair. Returns the Timber (its Member is .Member).
    jowl: optional dict of Member jowl settings without the prefix, e.g.
    {"Size": 100, "Face": "+z"} for a jowl post. curve: optional dict of
    Member curve properties, e.g. {"Curve": "Arched axis", "Rise": 120,
    "CurveFace": "-z"} for a curved brace."""
    doc = doc or App.ActiveDocument or App.newDocument()
    m = make_member(doc, start, end, width, height, roll, name=label + "Member", jowl=jowl,
                    curve=curve)
    m.Label = label + " member"
    obj = doc.addObject("Part::FeaturePython", label)
    Timber(obj)
    obj.Label = label
    obj.Member = m
    _setup_view(obj, ViewProviderTimber)
    return obj


def make_joint(tenon, mortise, label="MortiseTenon", doc=None, **params):
    """Joint between two Timbers (or Members), first member first (the
    tenon member for a mortise and tenon). params: Joint property names
    (JointType="HalfLap" etc.) or step 1 JointParams field names."""
    tm, mm = member_of(tenon), member_of(mortise)
    if tm is None or mm is None:
        raise ValueError("select two Mortise timbers")
    doc = doc or tm.Document
    obj = doc.addObject("Part::FeaturePython", label)
    Joint(obj)
    obj.Label = label
    by_field = {f: p for p, f, _, _ in JOINT_PARAMS}
    jtype = params.pop("JointType", None) or params.pop("joint_type", None)
    if jtype is not None:
        obj.JointType = jtype
    for k, v in params.items():
        setattr(obj, by_field.get(k, k), v)
    obj.TenonMember = tm
    obj.MortiseMember = mm
    sync_links(doc)  # onChanged already did; harmless if nothing changed
    _setup_view(obj, ViewProviderJoint, visible=False)
    return obj


# --------------------------------------------------- English tying joint
def tying_roles(t1, t2, t3):
    """(post, plate, tie) from three Timbers or Members in any order: the
    post's end meets both others, which cross; the higher of the two is the
    tie beam. Raises ValueError when the three do not meet that way."""
    ms = [member_of(t) for t in (t1, t2, t3)]
    if any(m is None for m in ms) or len(set(ms)) != 3:
        raise ValueError("select three different Mortise timbers")
    fs = [frame_of(m) for m in ms]
    for i in range(3):
        j, k = [n for n in range(3) if n != i]
        ends = all(core.connect(fs[i], fs[n]).kind == core.END_SIDE for n in (j, k))
        if ends and core.connect(fs[j], fs[k]).kind in (core.CROSSING, core.END_SIDE,
                                                        core.SIDE_END):
            up = core.Vec(0, 0, 1)
            hj, hk = fs[j].start.dot(up), fs[k].start.dot(up)
            plate, tie = (j, k) if hj < hk else (k, j)
            return ms[i], ms[plate], ms[tie]
    raise ValueError("no English tying joint here: one timber (the post) must end "
                     "against the other two, which cross (the tie beam over the plate)")


def make_tying_joint(t1, t2, t3, lap="Cog", label="Tying", doc=None, pegs=1):
    """English tying joint (TRADA p116, Fig 9.4.7; the lap dovetail assembly,
    p50 Fig 5.31) as three pairwise joints on a jowl post, a wall plate and a
    tie beam, given in any order:

    - post to plate: a blind tenon up into the plate's underside, turned to run
      along the plate; the post is notched around the plate (NotchAround), so
      only its jowl stands beside the plate up to the tie;
    - post to tie: a blind tenon from the jowl up into the tie (TenonFace
      Jowl), drawbored with ``pegs`` pegs (TRADA p116: draw-bored riven pegs);
    - tie over plate: a cog (``lap="Cog"``, TRADA p50: modern framers' choice)
      or the half lapped dovetail (``lap="LappedDovetail"``, p116).

    Returns the three Joint objects. Each joint links two members only, so
    the document stays a DAG; consistency between them is checked by the
    timbers' joint conflict checks (a tenon running into the plate notch, a
    housing reaching a mortise)."""
    post, plate, tie = tying_roles(t1, t2, t3)
    if jowl_of(post) is None:
        raise ValueError("%s needs a jowl (Member JowlSize) for the English tying "
                         "joint: the jowl carries the tenon into the tie" % post.Label)
    doc = doc or post.Document
    j1 = make_joint(post, plate, label=label + "PostPlate", doc=doc,
                    JointType="MortiseTenon", Through=False, NotchAround=True,
                    TenonAlign="Mortise member axis")
    j2 = make_joint(post, tie, label=label + "PostTie", doc=doc,
                    JointType="MortiseTenon", Through=False, TenonFace="Jowl",
                    TenonAlign="Mortise member axis", Pegs=pegs)
    kw = {"DovetailSides": "One"} if lap == "LappedDovetail" else {}
    j3 = make_joint(tie, plate, label=label + "TiePlate", doc=doc, JointType=lap, **kw)
    return j1, j2, j3


# ----------------------------------------------------------- frame generator
def make_box_frame(doc=None, bays=1, braces="Straight", sills=True, values=None,
                   label="Frame", roof="None", covering="tiles"):
    """Build a UK green oak box frame (frames.box_frame: jowl posts, wall
    plates, tie beams, English tying joints, brace tenons, optional sills)
    driven by a Spreadsheet: every Member coordinate and size, and the brace
    tenon depth, is an expression in the sheet's aliases, so editing the
    sheet moves the whole frame and every joint follows. values: parameter
    overrides ({alias: mm}). roof: "None", "Coupled rafters" (common
    rafters birdsmouthed over the plates, halved at the apex, collars) or
    "Principal trusses", "King post trusses" or "Queen post trusses"
    (frames._principal_roof), or hodgson.AUTO ("By span (Hodgson)"): the
    form and the truss sizes from the Span by Hodgson's rules (hodgson.py;
    ``covering`` "tiles" or "slates" rounds a queen truss's thickness),
    truss joints stub tenons. Sizes given in ``values`` win over Hodgson's.
    Plates and sills longer than MaxPieceLength are scarfed. Where the
    scarfs go and how many rafters a bay gets are fixed when the frame is
    made (from these values); every position stays live in the sheet.
    Returns (group, sheet, timbers by name, joints).
    """
    from . import frames, hodgson
    doc = doc or App.ActiveDocument or App.newDocument()
    vals = dict(frames.DEFAULTS)
    vals.update(values or {})
    unknown = set(values or {}) - set(frames.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    stub = False
    if roof == hodgson.AUTO:
        roof, sizes, notes = hodgson.roof_for_span(vals["Span"], covering, values)
        for k, v in sizes.items():
            if k not in (values or {}):
                vals[k] = v
        stub = True
        App.Console.PrintMessage("Mortise: %s\n" % "; ".join(notes))
    members, jdefs, tdefs = frames.box_frame(bays, braces, sills, roof, vals, stub=stub)
    frames.member_frames(members, vals)          # raises before anything is made
    return _build_frame(doc, label, frames.PARAMS, vals, members, jdefs, tdefs)


def make_cruck_frame(doc=None, bays=1, cruck="Full", apex="Crossed", plates="Tie ends",
                     braces="Straight", roof="Common rafters", values=None,
                     label="Cruck frame", sills=True, arch="None"):
    """Build a cruck frame (crucks.cruck_frame: blade pairs on the cruck
    blade member, tie and collar half lapped and pegged, the apex, plates on
    the tie ends or on spurs, purlins trenched into the blades' backs, wind
    braces, ridge, common rafters, sills under the feet) driven by a
    Spreadsheet as the box frame.
    Each truss's two blades carry the same Tree mark (mirror halves of one
    tree). Returns (group, sheet, timbers by name, joints)."""
    from . import crucks
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(crucks.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = crucks.values_for(cruck, values)
    members, jdefs, tdefs = crucks.cruck_frame(bays, cruck, apex, plates, braces, roof,
                                               values, sills, arch)
    crucks.member_frames(members, vals)          # raises before anything is made
    return _build_frame(doc, label, crucks.PARAMS, vals, members, jdefs, tdefs)


def make_german_roof(doc=None, bays=2, stuhl="Standing", couples=3, wallplates=True,
                     headbraces=True, values=None, label="Collar roof"):
    """Build a German collar beam roof (german_roofs.collar_roof: rafter
    couples on their own tie beams with lapped collars, every ``couples``-th
    couple a Binder with a standing Stuhl: posts on a sill, a plate under
    the collars, lapped Steigstreben, head braces) driven by a Spreadsheet
    as the box frame. Returns (group, sheet, timbers by name, joints)."""
    from . import german_roofs
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(german_roofs.DEFAULTS)
    if unknown:
        raise ValueError("unknown roof parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(german_roofs.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = german_roofs.collar_roof(bays, stuhl, couples, wallplates,
                                                     headbraces, values)
    german_roofs.member_frames(members, vals)    # raises before anything is made
    return _build_frame(doc, label, german_roofs.PARAMS, vals, members, jdefs, tdefs)


def make_wagoya(doc=None, bays=3, values=None, label="Wagoya"):
    """Build a Japanese wagoya frame (wagoya.wagoya_frame: groundsills,
    columns, hari, keta cogged on the hari ends, koya-zuka, purlins, ridge,
    rafters housed into keta and purlins, splices past the columns) driven
    by a Spreadsheet as the box frame. Returns (group, sheet, timbers by
    name, joints)."""
    from . import wagoya
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(wagoya.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(wagoya.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = wagoya.wagoya_frame(bays, values)
    wagoya.member_frames(members, vals)          # raises before anything is made
    return _build_frame(doc, label, wagoya.PARAMS, vals, members, jdefs, tdefs)


def make_chinese_hall(doc=None, bays=3, framework=13, end_framework=12, values=None,
                      label="Song hall"):
    """Build a Song hall frame (chinese_hall.hall_frame: transverse frames
    after one of the Yingzao fashi's eighteen frameworks, Fu Fig 9.4, the
    gable frames optionally another of the same depth; stacked beams and
    short posts under a juzhe roof, bay-long purlins, rafters, architraves),
    every size in fen of the sheet's Fen. Returns (group, sheet, timbers by
    name, joints)."""
    from . import chinese_hall
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(chinese_hall.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(chinese_hall.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = chinese_hall.hall_frame(bays, framework, end_framework,
                                                    values)
    chinese_hall.member_frames(members, vals)    # raises before anything is made
    return _build_frame(doc, label, chinese_hall.PARAMS, vals, members, jdefs, tdefs)

def make_lanna(doc=None, bays=3, values=None, ridge_post=False, floor=True,
               label="Lanna house"):
    """Build a Lanna (northern Thai) tang yo house frame (lanna.lanna_frame:
    pillars, flat crosswise beams, scissor-crossed tang yo with a collar,
    ridge, upper, main and eaves purlins, eaves arms keyed through the
    pillars; optionally the granary's ridge post and a floor) driven by a
    Spreadsheet as the box frame. Returns (group, sheet, timbers by name,
    joints)."""
    from . import lanna
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(lanna.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(lanna.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = lanna.lanna_frame(bays, values, ridge_post, floor)
    lanna.member_frames(members, vals)           # raises before anything is made
    return _build_frame(doc, label, lanna.PARAMS, vals, members, jdefs, tdefs)


def make_square_rule_frame(doc=None, bays=2, values=None, label="Square rule frame"):
    """Build Will Beemer's 12 x 16 ft core frame (square_rule.core_frame:
    sills, posts, plates, tie beams with wedged half dovetails, braces,
    girts, door posts, joists in drop-in pockets, rafters with step laps
    and tongue and fork peaks, gable collars) driven by a Spreadsheet as the
    box frame. Returns (group, sheet, timbers by name, joints)."""
    from . import square_rule
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(square_rule.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(square_rule.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = square_rule.core_frame(bays, values)
    square_rule.member_frames(members, vals)     # raises before anything is made
    return _build_frame(doc, label, square_rule.PARAMS, vals, members, jdefs, tdefs)


def make_english_barn(doc=None, values=None, roof="Purlin plates",
                      peak="Equilateral triangle", sills=True, label="English barn"):
    """Build Sobon's three bay, side entrance 30 x 40 ft English barn
    (english_barn.english_barn: sills, posts, plates, dropped tie beams with
    wedged dovetail through tenons, door headers, girts, braces, rafters
    with step laps and tongue and fork peaks, purlin plates on purlin posts
    or collars) driven by a Spreadsheet as the box frame. Returns (group,
    sheet, timbers by name, joints)."""
    from . import english_barn
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(english_barn.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(english_barn.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = english_barn.english_barn(values, roof=roof, peak=peak,
                                                      sills=sills)
    english_barn.member_frames(members, vals)     # raises before anything is made
    return _build_frame(doc, label, english_barn.PARAMS, vals, members, jdefs, tdefs)


def make_dutch_barn(doc=None, bays=4, values=None, sills=True, label="Dutch barn"):
    """Build Sobon's New World Dutch barn (dutch_barn.dutch_barn: H-bents
    of aisle posts and anchorbeams with wedged extended through tenons,
    heavy braces, purlin plates with long wind braces, low side walls of
    studs, aisle ties, rafters birdsmouthed over both plates) driven by a
    Spreadsheet as the box frame. Returns (group, sheet, timbers by name,
    joints)."""
    from . import dutch_barn
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(dutch_barn.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(dutch_barn.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = dutch_barn.dutch_barn(bays, values, sills=sills)
    dutch_barn.member_frames(members, vals)       # raises before anything is made
    return _build_frame(doc, label, dutch_barn.PARAMS, vals, members, jdefs, tdefs)


def make_reciprocal_roof(doc=None, n=5, values=None, posts=True,
                         label="Reciprocal frame roof"):
    """Build a reciprocal frame roof after Larsen (reciprocal.reciprocal_roof:
    n beams each resting its inner end in a notch on the next, round a
    central opening, a post under each outer end) driven by a Spreadsheet
    as the box frame. Returns (group, sheet, timbers by name, joints)."""
    from . import reciprocal
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(reciprocal.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(reciprocal.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = reciprocal.reciprocal_roof(n, values, posts=posts)
    reciprocal.member_frames(members, vals)       # raises before anything is made
    return _build_frame(doc, label, reciprocal.PARAMS, vals, members, jdefs, tdefs)


def make_cape(doc=None, values=None, ridge=True, label="Cape", splices=True,
              roof_braces=False):
    """Build the New England cape of Elliott and Wallas (cape.cape_frame:
    sills, chimney girts and joists, eight posts, plates, girts and summers,
    second floor joists, braces, principal rafters with collars, purlins
    and a ridge pole; sills spliced, roof braces optional) driven by a
    Spreadsheet as the box frame. Returns (group, sheet, timbers by name,
    joints)."""
    from . import cape
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(cape.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(cape.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = cape.cape_frame(values, ridge=ridge, splices=splices,
                                            roof_braces=roof_braces)
    cape.member_frames(members, vals)             # raises before anything is made
    return _build_frame(doc, label, cape.PARAMS, vals, members, jdefs, tdefs)


def make_modular_frame(doc=None, nx=4, ny=3, values=None, sills=True, braces=True,
                       ties=None, label="Modular frame"):
    """Build a modular post and beam frame after Mitchell's grid plan
    (modular_frame.modular_frame: posts on an nx by ny grid, plates and
    sills half lapped at the corners and scarfed with splined scarfs, tie
    beams dovetailed into the plates, half lap dovetail knee braces) driven
    by a Spreadsheet as the box frame. Returns (group, sheet, timbers by
    name, joints)."""
    from . import modular_frame
    doc = doc or App.ActiveDocument or App.newDocument()
    unknown = set(values or {}) - set(modular_frame.DEFAULTS)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    vals = dict(modular_frame.DEFAULTS)
    vals.update(values or {})
    members, jdefs, tdefs = modular_frame.modular_frame(nx, ny, values, sills=sills,
                                                        braces=braces, ties=ties)
    modular_frame.member_frames(members, vals)
    return _build_frame(doc, label, modular_frame.PARAMS, vals, members, jdefs, tdefs)


def _build_frame(doc, label, table, vals, members, jdefs, tdefs):
    """Sheet of parameters, Members bound to it, joints; shared by the frame
    generators."""
    from . import frames
    sheet = doc.addObject("Spreadsheet::Sheet", frames.SHEET)
    sheet.Label = label + " parameters"
    sheet.set("A1", "Parameter")
    sheet.set("B1", "Value (mm)")
    sheet.set("C1", "Meaning")
    for row, (name, _d, doc_) in enumerate(table, start=2):
        sheet.set("A%d" % row, name)
        sheet.set("B%d" % row, repr(float(vals[name])))
        sheet.setAlias("B%d" % row, name)
        sheet.set("C%d" % row, doc_)
    doc.recompute()
    prefix = frames.SHEET + "."

    def bind(obj, path, expr):
        """Set the value now and keep it tied to the sheet."""
        if isinstance(expr, str) and prefix in expr:
            obj.setExpression(path, expr.replace(prefix, sheet.Name + "."))

    group = doc.addObject("App::DocumentObjectGroup", label)
    timbers = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        jowl = None
        if m.jowl:
            jowl = {k: (ev(v) if k in ("Size", "Length", "Taper") else v)
                    for k, v in m.jowl.items()}
        curve = None
        if m.curve and m.curve["Curve"] == core.CRUCK:
            curve = {"Curve": core.CRUCK,
                     "Elbow": App.Vector(*(ev(c) for c in m.curve["Elbow"])),
                     "BendRadius": ev(m.curve["BendRadius"]),
                     "HeadDepth": ev(m.curve.get("HeadDepth", 0.0)),
                     "Tree": m.curve.get("Tree", "")}
        elif m.curve:
            curve = {"Curve": m.curve["Curve"], "Rise": ev(m.curve["Rise"]),
                     "CurveFace": m.curve["CurveFace"],
                     "StraightEnds": ev(m.curve.get("StraightEnds", 0.0))}
        t = make_timber(tuple(ev(c) for c in m.start), tuple(ev(c) for c in m.end),
                        ev(m.width), ev(m.height), ev(m.roll), label=m.name, doc=doc,
                        jowl=jowl, curve=curve)
        mm = t.Member
        for prop, coords in (("Start", m.start), ("End", m.end)):
            for axis, c in zip("xyz", coords):
                bind(mm, ".%s.%s" % (prop, axis), c)
        mm.Role = m.role or ""
        bind(mm, "Width", m.width)
        bind(mm, "Height", m.height)
        bind(mm, "Roll", m.roll)
        if m.jowl:
            for k in ("Size", "Length", "Taper"):
                bind(mm, "Jowl" + k, m.jowl[k])
        if m.curve and m.curve["Curve"] == core.CRUCK:
            for axis, c in zip("xyz", m.curve["Elbow"]):
                bind(mm, ".Elbow.%s" % axis, c)
            bind(mm, "BendRadius", m.curve["BendRadius"])
            if "HeadDepth" in m.curve:
                bind(mm, "HeadDepth", m.curve["HeadDepth"])
        elif m.curve:
            bind(mm, "Rise", m.curve["Rise"])
            bind(mm, "StraightEnds", m.curve.get("StraightEnds", 0.0))
        group.addObject(t)
        timbers[m.name] = t
    made = []
    for jd in jdefs:
        params = {k: (frames.evaluate(v, vals) if isinstance(v, str) and prefix in v else v)
                  for k, v in jd.params.items()}
        j = make_joint(timbers[jd.a], timbers[jd.b], label=jd.name, doc=doc, **params)
        for k, v in jd.params.items():
            bind(j, k, v)
        made.append(j)
    for td in tdefs:
        made.extend(make_tying_joint(timbers[td.post], timbers[td.plate], timbers[td.tie],
                                     label=td.name, doc=doc))
    group.addObject(sheet)
    return group, sheet, timbers, made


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
    """A joint's shape is its loose parts (pegs, wedges) when it has any,
    shown in a darker wood; otherwise the tenon or lap zone, hidden. The
    view switches only when the count of loose parts goes from zero to
    some or back, so a user's own show/hide choice stays."""
    ICON = "joint"
    PEG = (0.55, 0.38, 0.2)

    def attach(self, vobj):
        self.Object = vobj.Object
        self._loose = None

    def updateData(self, obj, prop):
        if prop != "LooseParts":
            return
        has = obj.LooseParts > 0
        last = getattr(self, "_loose", None)
        self._loose = has
        if last is None or last == has:
            return
        vobj = obj.ViewObject
        vobj.Visibility = has
        if has and hasattr(vobj, "ShapeColor"):
            vobj.ShapeColor = self.PEG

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


if App.GuiUp:
    # project a frozen shop drawing page when it is first selected
    # (pagewatch.py); harmless when there are no pages
    try:
        from . import pagewatch
        pagewatch.install()
    except Exception as e:      # never block loading the objects
        App.Console.PrintWarning("Mortise: page refresh observer not installed: %s\n" % e)
