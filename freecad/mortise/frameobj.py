"""The Frame document object: a recipe (``framing``) made into timbers
and kept, so the frame can be changed after it is made.

A Frame is a group holding its parameter sheet and its timbers. It
stores the recipe (grid, the bent on each line, the other blocks, the
options) as JSON and, for each member and joint the recipe made, which
document object it became (``Keys``). ``rebuild_frame`` builds the
changed recipe and changes the document as little as it must:

- a member still in the recipe keeps its Member and Timber; only what
  changed is set again (so joints a user added to it by hand stay);
- a joint whose definition did not change is left alone (so a user's
  edits to it stay); a changed one is made again;
- what the recipe no longer has is deleted (a timber with every joint on
  it, ``features.delete_timber``);
- parameters new to the recipe are added to the sheet, existing cells
  keep their values.

Positions stay sheet expressions, as in every generated frame, and the
frame's placement is four more cells (``framing.PLACEMENT``). The DAG is
unchanged: members read the sheet, joints read members, timbers read
both; the Frame only groups them and is never read by them.
"""

import hashlib
import json

import FreeCAD as App

from . import features, framing, frames
from .features import _add, make_joint, make_timber, make_tying_joint

PREFIX = frames.SHEET + "."


class Frame(features._Proxy):
    TYPE = "Mortise::Frame"

    def setup(self, obj, restored=False):
        _add(obj, "App::PropertyString", "Recipe", "Frame",
             "The frame as a recipe (JSON): grid, the bent on each line, the other "
             "blocks and the options. Change it with Mortise > Edit frame", mode=1)
        _add(obj, "App::PropertyString", "Family", "Frame",
             "The frame system family the recipe is written against", mode=1)
        _add(obj, "App::PropertyInteger", "Bays", "Frame", "Bays of the grid", mode=1)
        _add(obj, "App::PropertyLink", "Sheet", "Frame", "The frame's parameter sheet",
             mode=1)
        _add(obj, "App::PropertyMap", "Keys", "Frame",
             "Recipe member and joint names and the objects they became", mode=2)

    def execute(self, obj):
        pass


class ViewProviderFrame:
    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def getIcon(self):
        return features.icon("timber")

    def setEdit(self, vobj, mode=0):
        if mode != 0:
            return None
        from . import taskpanels
        taskpanels.show_edit_frame_panel(vobj.Object)
        return True

    def unsetEdit(self, vobj, mode=0):
        return mode == 0 or None

    def doubleClicked(self, vobj):
        import FreeCADGui as Gui
        Gui.ActiveDocument.setEdit(vobj.Object.Name)
        return True

    def dumps(self):
        return None

    def loads(self, state):
        return None


def is_frame(obj):
    return features.is_type(obj, Frame)


def frames_in(doc):
    return [o for o in doc.Objects if is_frame(o)]


def recipe_of(frame):
    return framing.Recipe.from_json(frame.Recipe)


def values_of(frame, recipe=None):
    """Parameter values from the frame's sheet (the recipe's defaults for
    cells it does not have yet)."""
    recipe = recipe or recipe_of(frame)
    vals = {k: v for k, v, _ in framing.sheet_table(recipe)}
    sheet = frame.Sheet
    for name in list(vals):
        try:
            vals[name] = float(sheet.get(name))
        except (ValueError, TypeError):
            pass
    return vals


def _digest(*parts):
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=repr).encode()
                        ).hexdigest()[:16]


def _member_digest(m):
    return _digest(m.start, m.end, m.width, m.height, m.roll, m.jowl, m.curve, m.role)


def _fill_sheet(sheet, recipe, values):
    """Rows for every parameter of the recipe the sheet lacks; existing
    cells keep their values."""
    rows = 1
    for row in range(2, 5000):
        if not sheet.getContents("A%d" % row):
            break
        rows = row
    if rows == 1:
        sheet.set("A1", "Parameter")
        sheet.set("B1", "Value (mm)")
        sheet.set("C1", "Meaning")
    for name, default, meaning in framing.sheet_table(recipe):
        if sheet.getCellFromAlias(name):
            continue
        rows += 1
        sheet.set("A%d" % rows, name)
        sheet.set("B%d" % rows, repr(float(values.get(name, default))))
        sheet.setAlias("B%d" % rows, name)
        sheet.set("C%d" % rows, meaning)


class _Binder:
    def __init__(self, sheet, vals):
        self.sheet, self.vals = sheet, vals

    def ev(self, e):
        return frames.evaluate(e, self.vals)

    def bind(self, obj, path, expr):
        if isinstance(expr, str) and PREFIX in expr:
            obj.setExpression(path, expr.replace(PREFIX, self.sheet.Name + "."))
        elif path in dict(obj.ExpressionEngine):
            obj.setExpression(path, None)


MEMBER_PATHS = [".%s.%s" % (k, a) for k in ("Start", "End", "Elbow") for a in "xyz"] + \
    ["Width", "Height", "Roll", "JowlSize", "JowlLength", "JowlTaper", "Rise",
     "StraightEnds", "BendRadius", "HeadDepth"]


def _set_member(mm, m, b, fresh):
    """Values and expressions of a Member from a MemberDef."""
    from . import core
    ev = b.ev
    if not fresh:
        for path, _e in list(mm.ExpressionEngine):
            if path in MEMBER_PATHS:
                mm.setExpression(path, None)
        mm.Start = App.Vector(*(ev(c) for c in m.start))
        mm.End = App.Vector(*(ev(c) for c in m.end))
        mm.Width, mm.Height, mm.Roll = ev(m.width), ev(m.height), ev(m.roll)
        jw = m.jowl or {}
        mm.JowlSize = ev(jw["Size"]) if jw else 0.0
        if jw:
            mm.JowlLength, mm.JowlTaper = ev(jw["Length"]), ev(jw["Taper"])
            mm.JowlFace, mm.JowlEnd = jw["Face"], jw["End"]
        cv = m.curve or {}
        mm.Curve = cv.get("Curve", core.STRAIGHT)
        if cv.get("Curve") == core.CRUCK:
            mm.Elbow = App.Vector(*(ev(c) for c in cv["Elbow"]))
            mm.BendRadius, mm.HeadDepth = ev(cv["BendRadius"]), ev(cv.get("HeadDepth", 0.0))
            mm.Tree = cv.get("Tree", "")
        elif cv:
            mm.Rise, mm.StraightEnds = ev(cv["Rise"]), ev(cv.get("StraightEnds", 0.0))
            mm.CurveFace = cv["CurveFace"]
    for prop, coords in (("Start", m.start), ("End", m.end)):
        for axis, c in zip("xyz", coords):
            b.bind(mm, ".%s.%s" % (prop, axis), c)
    mm.Role = m.role or ""
    b.bind(mm, "Width", m.width)
    b.bind(mm, "Height", m.height)
    b.bind(mm, "Roll", m.roll)
    if m.jowl:
        for k in ("Size", "Length", "Taper"):
            b.bind(mm, "Jowl" + k, m.jowl[k])
    if m.curve and m.curve["Curve"] == core.CRUCK:
        for axis, c in zip("xyz", m.curve["Elbow"]):
            b.bind(mm, ".Elbow.%s" % axis, c)
        b.bind(mm, "BendRadius", m.curve["BendRadius"])
        if "HeadDepth" in m.curve:
            b.bind(mm, "HeadDepth", m.curve["HeadDepth"])
    elif m.curve:
        b.bind(mm, "Rise", m.curve["Rise"])
        b.bind(mm, "StraightEnds", m.curve.get("StraightEnds", 0.0))


def _new_timber(doc, m, b):
    from . import core
    ev = b.ev
    jowl = None
    if m.jowl:
        jowl = {k: (ev(v) if k in ("Size", "Length", "Taper") else v)
                for k, v in m.jowl.items()}
    curve = None
    if m.curve and m.curve["Curve"] == core.CRUCK:
        curve = {"Curve": core.CRUCK, "Elbow": App.Vector(*(ev(c) for c in m.curve["Elbow"])),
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
    _set_member(t.Member, m, b, fresh=True)
    return t


def _new_joint(doc, timbers, jd, b):
    params = {k: (b.ev(v) if isinstance(v, str) and PREFIX in v else v)
              for k, v in jd.params.items()}
    j = make_joint(timbers[jd.a], timbers[jd.b], label=jd.name, doc=doc, **params)
    for k, v in jd.params.items():
        b.bind(j, k, v)
    return j


def _apply(frame, recipe, vals):
    """Make the document match the recipe at these values (see module
    doc). Returns (timbers by member name, joints made or kept)."""
    doc = frame.Document
    sheet = frame.Sheet
    members, jdefs, tdefs = framing.build(recipe, vals)
    placed = framing.place(members, vals)
    framing.member_frames(placed, vals)          # raises before anything changes
    b = _Binder(sheet, vals)
    keys = dict(frame.Keys)
    new_keys = {}

    def obj(name):
        return doc.getObject(name) if name else None

    want_m = {"m:" + m.name: m for m in placed}
    want_j = {"j:" + jd.name: (jd, _digest(jd.name, jd.a, jd.b, jd.params)) for jd in jdefs}
    want_t = {"t:" + td.name: (td, _digest(td.name, td.post, td.plate, td.tie, td.tradition))
              for td in tdefs}
    m_digest = {k: _member_digest(m) for k, m in want_m.items()}
    # joints that go or change
    for k, v in keys.items():
        if k[:2] not in ("j:", "t:"):
            continue
        names, _sep, dg = v.partition("|")
        want = want_j.get(k) or want_t.get(k)
        if want is not None and want[1] == dg and all(obj(n) for n in names.split(",")):
            new_keys[k] = v
            continue
        for n in names.split(","):
            if obj(n) is not None:
                doc.removeObject(n)
    # members that go
    for k, v in keys.items():
        if k.startswith("m:") and k not in want_m:
            t = obj(v.partition("|")[0])
            if t is not None:
                features.delete_timber(t)
    timbers = {}
    for k, m in want_m.items():
        old = keys.get(k, "")
        name, _sep, dg = old.partition("|")
        t = obj(name)
        if t is not None and t.Member is not None:
            if dg != m_digest[k]:
                _set_member(t.Member, m, b, fresh=False)
        else:
            t = _new_timber(doc, m, b)
        if t not in frame.Group:
            frame.addObject(t)
        timbers[m.name] = t
        new_keys[k] = "%s|%s" % (t.Name, m_digest[k])
    made = []
    for k, (jd, dg) in want_j.items():
        if k in new_keys:
            made.append(obj(new_keys[k].partition("|")[0]))
            continue
        j = _new_joint(doc, timbers, jd, b)
        made.append(j)
        new_keys[k] = "%s|%s" % (j.Name, dg)
    for k, (td, dg) in want_t.items():
        if k in new_keys:
            made.extend(obj(n) for n in new_keys[k].partition("|")[0].split(","))
            continue
        js = make_tying_joint(timbers[td.post], timbers[td.plate], timbers[td.tie],
                              label=td.name, doc=doc)
        if td.tradition:
            for j in js:
                j.Tradition = td.tradition
        made.extend(js)
        new_keys[k] = "%s|%s" % (",".join(j.Name for j in js), dg)
    frame.Keys = new_keys
    frame.Recipe = recipe.to_json()
    frame.Family = recipe.family
    frame.Bays = recipe.bays
    return timbers, made


def make_frame(doc=None, recipe=None, values=None, label=None):
    """A Frame from a recipe (``framing.presets`` gives the buildings the
    workbench knows). ``values``: parameter overrides ({alias: mm}).
    Returns (frame, sheet, timbers by name, joints)."""
    doc = doc or App.ActiveDocument or App.newDocument()
    table = framing.sheet_table(recipe)
    vals = {k: v for k, v, _ in table}
    unknown = set(values or {}) - set(vals)
    if unknown:
        raise ValueError("unknown frame parameters: %s" % ", ".join(sorted(unknown)))
    framing._load()
    vals.update(framing.FAMILIES[recipe.family].prepare(recipe, values))
    vals.update(values or {})
    # build once before anything is made, so a refused recipe leaves nothing
    members, _j, _t = framing.build(recipe, vals)
    framing.member_frames(framing.place(members, vals), vals)
    frame = doc.addObject("App::DocumentObjectGroupPython", "Frame")
    frame.Label = label or recipe.label or "Frame"
    Frame(frame)
    if App.GuiUp:
        ViewProviderFrame(frame.ViewObject)
    sheet = doc.addObject("Spreadsheet::Sheet", frames.SHEET)
    sheet.Label = frame.Label + " parameters"
    _fill_sheet(sheet, recipe, vals)
    doc.recompute()
    frame.Sheet = sheet
    timbers, made = _apply(frame, recipe, vals)
    frame.addObject(sheet)
    return frame, sheet, timbers, made


def rebuild_frame(frame, recipe=None, values=None):
    """Make the frame's timbers match ``recipe`` (default: its stored one)
    at its sheet's values, ``values`` written into the sheet first. Raises
    ValueError, changing nothing, when the recipe cannot be built."""
    recipe = recipe or recipe_of(frame)
    sheet = frame.Sheet
    vals = values_of(frame, recipe)
    vals.update(values or {})
    members, _j, _t = framing.build(recipe, vals)          # raises first
    framing.member_frames(framing.place(members, vals), vals)
    _fill_sheet(sheet, recipe, vals)
    for k, v in (values or {}).items():
        sheet.set(k, repr(float(v)))
    frame.Document.recompute()
    return _apply(frame, recipe, vals)
