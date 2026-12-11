"""Task panels for creating and editing timbers and joints.

Both panels follow one pattern: a document transaction is opened when the
panel opens, the object is created (or edited) at once and every field
change is applied and recomputed, so the 3D view is a live preview of the
real result. OK commits the transaction (one undo step), Cancel aborts it
(the document is exactly as before).
"""

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtGui

from . import core, features, joints

# The panel currently shown, for tests and macros that drive it.
ACTIVE = None

LEN_MAX = 1e6


def _spin(value=0.0, lo=0.0, hi=LEN_MAX, suffix=" mm", auto=False, decimals=1):
    s = QtGui.QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(decimals)
    s.setSuffix(suffix)
    s.setKeyboardTracking(False)
    if auto:
        s.setSpecialValueText("auto")
    s.setValue(value)
    return s


def _vec_row(v):
    w = QtGui.QWidget()
    lay = QtGui.QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    spins = []
    for c in (v.x, v.y, v.z):
        s = _spin(c, -LEN_MAX, LEN_MAX, "")
        lay.addWidget(s)
        spins.append(s)
    return w, spins


class _Panel:
    TRANSACTION = "Mortise"

    def __init__(self, doc, editing):
        global ACTIVE
        self.doc = doc
        self.editing = editing
        self._loading = True
        doc.openTransaction(self.TRANSACTION)
        ACTIVE = self

    def show(self):
        if Gui.Control.activeDialog():
            Gui.Control.closeDialog()
        Gui.Control.showDialog(self)
        self._loading = False
        self.refresh()

    def getStandardButtons(self):
        return QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel

    def _finish(self):
        global ACTIVE
        ACTIVE = None
        Gui.Control.closeDialog()
        if self.editing and Gui.ActiveDocument is not None:
            Gui.ActiveDocument.resetEdit()

    def accept(self):
        self.apply()
        self.doc.commitTransaction()
        self.doc.recompute()
        self._finish()
        return True

    def reject(self):
        self.doc.abortTransaction()
        self.doc.recompute()
        self._finish()
        return True

    def changed(self, *args):
        if self._loading:
            return
        self.apply()
        self.refresh()


# ------------------------------------------------------------------ timber
class TimberPanel(_Panel):
    TRANSACTION = "New timber"

    def __init__(self, timber=None, start=None, end=None, width=150, height=150,
                 roll=0.0, label="Timber", doc=None):
        doc = doc or (timber.Document if timber else App.ActiveDocument) or App.newDocument()
        if timber is not None:
            self.TRANSACTION = "Edit timber"
        super().__init__(doc, editing=timber is not None)
        if timber is None:
            timber = features.make_timber(start or (0, 0, 0), end or (0, 0, 3000),
                                          width, height, roll, label=label, doc=doc)
        self.timber = timber
        self.member = timber.Member
        self._pick_cb = None
        self._pick_target = None
        m = self.member

        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Timber")
        form = QtGui.QFormLayout(self.form)
        self.name = QtGui.QLineEdit(timber.Label)
        form.addRow("Name", self.name)
        self.name.editingFinished.connect(self.changed)
        wstart, self.start = _vec_row(m.Start)
        wend, self.end = _vec_row(m.End)
        self.width = _spin(m.Width.Value, 1)
        self.height = _spin(m.Height.Value, 1)
        self.roll = _spin(m.Roll.Value, -360, 360, " deg")
        self.pick_start = QtGui.QPushButton("Pick start in 3D view")
        self.pick_end = QtGui.QPushButton("Pick end in 3D view")
        self.status = QtGui.QLabel()
        self.status.setWordWrap(True)
        form.addRow("Start (x, y, z)", wstart)
        form.addRow("", self.pick_start)
        form.addRow("End (x, y, z)", wend)
        form.addRow("", self.pick_end)
        form.addRow("Width", self.width)
        form.addRow("Height", self.height)
        form.addRow("Roll", self.roll)
        form.addRow(self.status)
        for s in self.start + self.end + [self.width, self.height, self.roll]:
            s.valueChanged.connect(self.changed)
        self.pick_start.clicked.connect(lambda: self.begin_pick("start"))
        self.pick_end.clicked.connect(lambda: self.begin_pick("end"))
        doc.recompute()

    def apply(self):
        name = self.name.text().strip()
        if name and name != self.timber.Label:
            self.timber.Label = name
        m = self.member
        m.Start = App.Vector(*[s.value() for s in self.start])
        m.End = App.Vector(*[s.value() for s in self.end])
        m.Width, m.Height, m.Roll = self.width.value(), self.height.value(), self.roll.value()
        self.doc.recompute()

    def refresh(self):
        t = self.timber
        msg = "Length %.1f mm" % self.member.Length.Value
        if "Invalid" in t.State or "Invalid" in self.member.State:
            msg = "<b>Cannot build this timber</b> (see Report view)"
        if t.Warnings:
            msg += "<br>" + "<br>".join(t.Warnings)
        self.status.setText(msg)

    # 3D picking: one left click sets the point. Snaps to a vertex, or to
    # the nearer end of an edge when the click is close to it.
    def begin_pick(self, which):
        view = Gui.ActiveDocument.ActiveView if Gui.ActiveDocument else None
        if view is None:
            return
        self.end_pick()
        self._pick_target = which
        self._pick_view = view
        self._pick_cb = view.addEventCallback("SoMouseButtonEvent", self._on_click)
        self.status.setText("Click the %s point in the 3D view" % which)

    def end_pick(self):
        if self._pick_cb is not None:
            try:
                self._pick_view.removeEventCallback("SoMouseButtonEvent", self._pick_cb)
            except Exception:
                pass
        self._pick_cb = None

    def _on_click(self, info):
        if info.get("State") != "DOWN" or info.get("Button") != "BUTTON1":
            return
        pos = info["Position"]
        p = picked_point(self._pick_view, pos)
        self.end_pick()
        self.set_point(self._pick_target, p)

    def set_point(self, which, p):
        spins = self.start if which == "start" else self.end
        self._loading = True
        for s, c in zip(spins, (p.x, p.y, p.z)):
            s.setValue(c)
        self._loading = False
        self.changed()

    def accept(self):
        self.end_pick()
        return super().accept()

    def reject(self):
        self.end_pick()
        return super().reject()


def picked_point(view, pos):
    info = view.getObjectInfo(pos)
    if info:
        p = App.Vector(info["x"], info["y"], info["z"])
        comp = info.get("Component", "")
        obj = App.ActiveDocument.getObject(info.get("Object", ""))
        shape = getattr(obj, "Shape", None)
        try:
            if comp.startswith("Vertex") and shape is not None:
                return shape.getElement(comp).Point
            if comp.startswith("Edge") and shape is not None:
                e = shape.getElement(comp)
                ends = [v.Point for v in e.Vertexes]
                near = min(ends, key=lambda q: q.distanceToPoint(p))
                if near.distanceToPoint(p) < max(20.0, 0.05 * e.Length):
                    return near
        except Exception:
            pass
        return p
    return view.getPoint(pos)


def preset_from_selection():
    """(start, end) from the selection: a straight edge (or an object with a
    single edge, such as a line or a one-line sketch), or two vertices.
    None if the selection gives neither."""
    pts = []
    for s in Gui.Selection.getSelectionEx():
        subs = list(s.SubObjects)
        if not subs and hasattr(s.Object, "Shape") and len(s.Object.Shape.Edges) == 1:
            subs = [s.Object.Shape.Edges[0]]
        for sub in subs:
            if sub.ShapeType == "Edge":
                v = sub.Vertexes
                if len(v) >= 2:
                    return v[0].Point, v[-1].Point
            elif sub.ShapeType == "Vertex":
                pts.append(sub.Point)
        if not subs:
            pts.extend(s.PickedPoints)
    if len(pts) >= 2 and pts[0].distanceToPoint(pts[1]) > 1e-6:
        return pts[0], pts[1]
    return None


def show_timber_panel(timber=None, **kw):
    p = TimberPanel(timber=timber, **kw)
    p.show()
    return p


# ------------------------------------------------------------------- joint
LABELS = {
    "HousingLength": "Housing length", "HousingShoulder": "Housing shoulder (each side)",
    "HousingHeight": "Housing depth (from the top)", "DovetailLength": "Dovetail length",
    "DovetailNeck": "Dovetail neck (each side)",
    "DovetailHeight": "Dovetail depth (from the top)", "SplineSize": "Spline size",
    "Thickness": "Tenon thickness", "TenonWidth": "Tenon width",
    "TenonLength": "Tenon length (blind)", "ThicknessOffset": "Thickness offset",
    "WidthOffset": "Width offset", "ShoulderDepth": "Shoulder (housing) depth",
    "MortiseClearance": "Mortise clearance (blind)", "Pegs": "Pegs",
    "PegDiameter": "Peg diameter", "PegDistance": "Peg distance from face",
    "DrawboreOffset": "Drawbore offset", "TuskProjection": "Projection past far face",
    "WedgeThrough": "Wedge passes through", "WedgeHoleWidth": "Wedge hole width",
    "WedgeHoleLength": "Wedge hole length", "WedgeSlope": "Wedge slope (1 in n)",
    "WedgeDraw": "Wedge draw", "LapDepth": "Lap depth (first member) / plate housing depth",
    "LapFlip": "Cut the first member from the top", "ScarfLength": "Scarf length",
    "ButtDepth": "Butt depth", "ScarfOffset": "Scarf offset",
    "ScarfPlane": "Splay / halving seen on", "ScarfFlip": "First member takes the upper half",
    "Through": "Through tenon", "Tradition": "Tradition", "TenonFace": "Tenon set from",
    "PlainPinned": "Plain pinned (no drawbore)", "ScarfEnds": "Scarf ends",
    "BladeLength": "Blade / tongue length", "BladeThickness": "Blade / tongue thickness",
    "TenonDepth": "Tenon depth (normal to face)",
    "TenonAlign": "Tenon runs along", "NotchAround": "Notch around the mortise member",
    "CogWidth": "Cog width", "CogOffset": "Cog offset",
    "DovetailWidth": "Dovetail width (wide end)", "DovetailSlope": "Dovetail splay (1 in n)",
    "DovetailSides": "Dovetail sides splayed",
    "AbutmentSlope": "Abutment splay (1 in n)", "SquareAbutments": "Square abutments",
    "NotchReach": "Lap reaches across the post", "NotchDepth": "Notch below the upper edge",
}


class JointPanel(_Panel):
    """Create or edit a joint of any type. The type list holds only the
    types that fit how the two members meet (core.connect); the parameter
    rows are rebuilt from the chosen type's USES."""
    TRANSACTION = "Mortise and tenon"

    def __init__(self, joint=None, tenon=None, mortise=None, joint_type=None):
        doc = joint.Document if joint else features.member_of(tenon).Document
        if joint is not None:
            self.TRANSACTION = "Edit joint"
        elif joint_type:
            self.TRANSACTION = "New joint"
        super().__init__(doc, editing=joint is not None)
        if joint is None:
            kw = {"JointType": joint_type} if joint_type else {}
            label = joints.get(joint_type).NAME if joint_type else "MortiseTenon"
            joint = features.make_joint(tenon, mortise, doc=doc, label=label, **kw)
        self.joint = joint

        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Joint")
        form = QtGui.QFormLayout(self.form)
        self.kind = QtGui.QLabel()
        self.roles = QtGui.QLabel()
        self.swap = QtGui.QPushButton("Swap the two members")
        self.type_box = QtGui.QComboBox()
        form.addRow(self.kind)
        form.addRow("Joint type", self.type_box)
        form.addRow(self.roles)
        form.addRow(self.swap)
        self.param_host = QtGui.QWidget()
        form.addRow(self.param_host)
        note = QtGui.QLabel("<i>auto</i> sizes and conventions come from the "
                            "joint's tradition; a value you enter wins.")
        note.setWordWrap(True)
        form.addRow(note)
        self.status = QtGui.QLabel()
        self.status.setWordWrap(True)
        form.addRow(self.status)
        self.fields, self.checks, self.combos = {}, {}, {}
        self.through = None
        self.fill_types()
        self.build_params()
        self.type_box.currentIndexChanged.connect(self.type_changed)
        self.swap.clicked.connect(self.do_swap)
        doc.recompute()

    # -- type list
    def connection(self):
        try:
            return features.connection_of(self.joint)
        except ValueError:
            return None

    def fill_types(self):
        conn = self.connection()
        kind = conn.kind if conn else None
        offered = [t for t, _how in joints.for_kind(kind)] if kind else []
        cur = joints.get(self.joint.JointType)
        if cur not in offered:
            offered.append(cur)
        self._types = offered
        self.type_box.blockSignals(True)
        self.type_box.clear()
        for t in offered:
            how = t.accepts(kind) if kind else None
            text = t.LABEL
            if how == "swap":
                text += " (swap the members)"
            elif how is None:
                text += " (does not fit these members)"
            self.type_box.addItem(text, t.NAME)
        self.type_box.setCurrentIndex(offered.index(cur))
        self.type_box.blockSignals(False)

    def type_names(self):
        return [self.type_box.itemData(i) for i in range(self.type_box.count())]

    def set_type(self, name):
        """Choose a joint type as the combo box does (tests and macros)."""
        self.type_box.setCurrentIndex(self.type_names().index(name))

    def type_changed(self, _index=None):
        if self._loading:
            return
        name = self.type_box.currentData()
        self.joint.JointType = name
        conn = self.connection()
        if conn is not None and joints.get(name).accepts(conn.kind) == "swap":
            # the type wants the members the other way round: swap them now
            # instead of building a joint that cannot be made
            j = self.joint
            j.TenonMember, j.MortiseMember = j.MortiseMember, j.TenonMember
            self._loading = True
            self.fill_types()
            self._loading = False
        self.build_params()
        self.doc.recompute()
        self.refresh()

    # -- parameter rows
    def build_params(self):
        old = self.param_host.layout()
        if old is not None:
            QtGui.QWidget().setLayout(old)  # reparent the old rows away
        lay = QtGui.QFormLayout(self.param_host)
        lay.setContentsMargins(0, 0, 0, 0)
        self.fields, self.checks, self.combos = {}, {}, {}
        j = self.joint
        for name in joints.get(j.JointType).USES:
            prop = joints.PROP[name]
            v = getattr(j, name)
            v = getattr(v, "Value", v)
            label = LABELS.get(name, name)
            if prop.kind == "bool":
                w = QtGui.QCheckBox(label)
                w.setChecked(bool(v))
                w.toggled.connect(self.changed)
                self.checks[name] = w
                lay.addRow(w)
                continue
            if prop.kind == "enum":
                w = QtGui.QComboBox()
                w.addItems(list(prop.enum))
                w.setCurrentIndex(list(prop.enum).index(v))
                w.currentIndexChanged.connect(self.changed)
                self.combos[name] = w
            elif prop.kind == "int":
                w = QtGui.QSpinBox()
                w.setRange(0, 50)
                w.setValue(int(v))
                w.setSpecialValueText("none")
                w.setKeyboardTracking(False)
                w.valueChanged.connect(self.changed)
                self.fields[name] = w
            elif prop.kind == "distance":
                w = _spin(v, -LEN_MAX, LEN_MAX)
                w.valueChanged.connect(self.changed)
                self.fields[name] = w
            else:
                is_auto = "0 = auto" in prop.doc
                suffix = "" if name in ("WedgeSlope", "DovetailSlope", "AbutmentSlope") else " mm"
                w = _spin(v, 0.0, LEN_MAX, suffix=suffix, auto=is_auto,
                          decimals=2 if name == "DrawboreOffset" else 1)
                w.valueChanged.connect(self.changed)
                self.fields[name] = w
            w.setToolTip(prop.doc)
            lay.addRow(label, w)
        self.through = self.checks.get("Through")

    def apply(self):
        j = self.joint
        name = self.type_box.currentData()
        if name and j.JointType != name:
            j.JointType = name
        for prop, w in self.checks.items():
            setattr(j, prop, w.isChecked())
        for prop, w in self.combos.items():
            setattr(j, prop, w.currentText())
        for prop, w in self.fields.items():
            setattr(j, prop, w.value())
        self.doc.recompute()

    def do_swap(self):
        j = self.joint
        j.TenonMember, j.MortiseMember = j.MortiseMember, j.TenonMember
        self.doc.recompute()
        self._loading = True
        self.fill_types()
        self._loading = False
        self.refresh()

    def timbers(self):
        j = self.joint
        return [features.timber_of(m) for m in (j.TenonMember, j.MortiseMember)]

    def refresh(self):
        j = self.joint
        jt = joints.get(j.JointType)
        tt, mt = self.timbers()
        conn = self.connection()
        self.kind.setText("Members meet: <b>%s</b>"
                          % (core.KIND_LABELS[conn.kind] if conn else "?"))
        self.roles.setText("%s: <b>%s</b> &rarr; %s: <b>%s</b>"
                           % (jt.ROLES[0].capitalize(), tt.Label if tt else "?",
                              jt.ROLES[1], mt.Label if mt else "?"))
        if self.through is not None:
            blind = not self.through.isChecked()
            for name in ("TenonLength", "MortiseClearance"):
                if name in self.fields:
                    self.fields[name].setEnabled(blind)
        if "Invalid" in j.State:
            try:
                features.result_of(j)
                msg = "<b>Cannot make this joint</b> (see Report view)"
            except ValueError as e:
                msg = "<b>Cannot make this joint:</b> %s" % e
            if conn is not None and jt.accepts(conn.kind) == "swap":
                msg += "<br>The members are the wrong way round: press Swap."
        else:
            msg = j.Summary
            if getattr(j, "Drying", ""):
                msg += "<br><i>Drying:</i> " + j.Drying
        warns = []
        for t in (tt, mt):
            if t is not None:
                warns += ["%s: %s" % (t.Label, w) for w in t.Warnings]
        if warns:
            msg += "<br><span style='color:#b00'>" + "<br>".join(warns) + "</span>"
        self.status.setText(msg)


def show_joint_panel(joint=None, tenon=None, mortise=None, joint_type=None):
    p = JointPanel(joint=joint, tenon=tenon, mortise=mortise, joint_type=joint_type)
    p.show()
    return p


# ------------------------------------------------------------- box frame
class FramePanel:
    """Box frame generator: a few numbers, OK builds the frame (one undo
    step). Everything else lives in the frame's parameter Spreadsheet,
    where it stays live."""

    def __init__(self, doc):
        global ACTIVE
        from . import frames
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Box frame")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(1)
        lay.addRow("Bays", self.bays)
        self.fields = {}
        for name in ("BayLength", "Span", "PostHeight", "PostSize"):
            s = _spin(frames.DEFAULTS[name], 1.0)
            lay.addRow(name, s)
            self.fields[name] = s
        self.braces = QtGui.QComboBox()
        self.braces.addItems(list(frames.BRACES))
        lay.addRow("Braces", self.braces)
        self.sills = QtGui.QCheckBox("Posts tenoned into sills")
        self.sills.setChecked(True)
        lay.addRow(self.sills)
        from . import hodgson
        self.roof = QtGui.QComboBox()
        self.roof.addItems(list(frames.ROOFS) + [hodgson.AUTO])
        lay.addRow("Roof", self.roof)
        self.covering = QtGui.QComboBox()
        self.covering.addItems(list(hodgson.COVERINGS))
        lay.addRow("Covering (Hodgson)", self.covering)
        self.pitch = _spin(frames.DEFAULTS["RoofPitch"], 1.0)
        lay.addRow("RoofPitch", self.pitch)
        self.fields["RoofPitch"] = self.pitch
        note = QtGui.QLabel("Jowl posts, wall plates, tie beams with English tying "
                            "joints, brace tenons (TRADA green oak); plates and sills "
                            "over 6 m are bridle scarfed near a post; the roof: common "
                            "rafters birdsmouthed over the plates with collars, or "
                            "principal trusses with trenched purlins, a ridge and "
                            "wind braces; By span (Hodgson) picks the roof form and "
                            "the truss sizes from the span. All "
                            "sizes stay editable in the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def getStandardButtons(self):
        return QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel

    def build(self):
        vals = {k: s.value() for k, s in self.fields.items()}
        self.doc.openTransaction("Box frame")
        try:
            self.result = features.make_box_frame(
                self.doc, self.bays.value(), self.braces.currentText(),
                self.sills.isChecked(), vals, roof=self.roof.currentText(),
                covering=self.covering.currentText())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True

    def accept(self):
        global ACTIVE
        ok = self.build()
        if ok:
            ACTIVE = None
            Gui.Control.closeDialog()
        return ok

    def reject(self):
        global ACTIVE
        ACTIVE = None
        Gui.Control.closeDialog()
        return True


def show_frame_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = FramePanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


# ------------------------------------------------------------- cruck frame
class EditFramePanel:
    """Change a Frame after it is made: the bays, the frame-wide options,
    the bent on each grid line with its own options, which other parts
    (runs, infill, roof) the frame has, and one joint tradition for the
    whole frame. Apply rebuilds the frame in place (one undo step, "Edit
    frame"): timbers still wanted stay, joints whose definition did not
    change are kept with any edits made to them, new parts are added and
    parts no longer wanted removed (frameobj.rebuild_frame)."""

    TRADITION_OWN = "Each part's own"

    def __init__(self, frame):
        global ACTIVE
        from . import framing, frameobj, traditions
        self.frame = frame
        self.doc = frame.Document
        self.recipe = frameobj.recipe_of(frame)
        self.family = framing.FAMILIES[self.recipe.family]
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Edit frame")
        outer = QtGui.QVBoxLayout(self.form)
        head = QtGui.QLabel("%s: %s" % (frame.Label, self.family.LABEL))
        head.setWordWrap(True)
        outer.addWidget(head)
        # frame-wide
        box = QtGui.QGroupBox("Frame")
        lay = QtGui.QFormLayout(box)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 30)
        self.bays.setValue(self.recipe.bays)
        self.bays.valueChanged.connect(self._bays_changed)
        lay.addRow("Bays", self.bays)
        self.options = {}
        for name, allowed in self.family.OPTIONS.items():
            w = _option_widget(allowed, self.recipe.options.get(name, allowed[0]))
            lay.addRow(name.capitalize(), w)
            self.options[name] = w
        self.tradition = QtGui.QComboBox()
        self.tradition.addItems([self.TRADITION_OWN] + [t.name for t in traditions.TRADITIONS])
        cur = self.recipe.options.get("tradition")
        if cur:
            self.tradition.setCurrentText(cur)
        lay.addRow("Joint tradition", self.tradition)
        outer.addWidget(box)
        # lines
        self.lines_box = QtGui.QGroupBox("Grid lines (what stands on each)")
        self.lines_lay = QtGui.QGridLayout(self.lines_box)
        outer.addWidget(self.lines_box)
        self.line_specs = [dict(x) if x else None for x in self.recipe.lines]
        self.line_rows = []
        self._fill_lines()
        # other parts
        parts = QtGui.QGroupBox("Parts along and between the lines")
        play = QtGui.QFormLayout(parts)
        have = {b["block"]: b for b in self.recipe.blocks}
        self.parts = {}
        for cls in framing.parts(self.recipe):
            if cls.KIND in ("bent", "roof"):
                continue
            chk = QtGui.QCheckBox(_part_label(cls, self.recipe))
            chk.setChecked(cls.NAME in have)
            play.addRow(chk)
            opts = {}
            for name, allowed in cls.OPTIONS.items():
                w = _option_widget(allowed, have.get(cls.NAME, {}).get(name, allowed[0]),
                                   label=name.capitalize())
                play.addRow("    " + name.capitalize(), w)
                opts[name] = w
            self.parts[cls.NAME] = (chk, opts)
        self.roof = QtGui.QComboBox()
        self.roof_items = [("None", None, {})]
        for cls in framing.parts(self.recipe, "roof"):
            if cls.OPTIONS:
                (name, allowed), = cls.OPTIONS.items()
                for v in allowed:
                    self.roof_items.append(("%s (%s)" % (cls.LABEL, v), cls.NAME, {name: v}))
            else:
                self.roof_items.append((cls.LABEL, cls.NAME, {}))
        self.roof.addItems([t for t, _n, _o in self.roof_items])
        for k, (_t, n, o) in enumerate(self.roof_items):
            b = have.get(n)
            if b is not None and all(b.get(kk) == vv for kk, vv in o.items()):
                self.roof.setCurrentIndex(k)
        if len(self.roof_items) > 1:
            play.addRow("Roof", self.roof)
        outer.addWidget(parts)
        self.apply_btn = QtGui.QPushButton("Apply")
        self.apply_btn.clicked.connect(self.apply)
        outer.addWidget(self.apply_btn)
        self.message = QtGui.QLabel("")
        self.message.setWordWrap(True)
        outer.addWidget(self.message)
        ACTIVE = self

    # ------------------------------------------------------------ lines
    def _bents(self):
        from . import framing
        return framing.parts(self.recipe, "bent")

    def _fill_lines(self):
        while self.lines_lay.count():
            w = self.lines_lay.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
        self.line_rows = []
        bents = self._bents()
        for i, spec in enumerate(self.line_specs):
            self.lines_lay.addWidget(QtGui.QLabel("Line %d" % i), i, 0)
            combo = QtGui.QComboBox()
            combo.addItems([_part_label(c, self.recipe) for c in bents] + ["(nothing)"])
            name = (spec or {}).get("bent")
            idx = [c.NAME for c in bents].index(name) if name in [c.NAME for c in bents] \
                else len(bents)
            combo.setCurrentIndex(idx)
            self.lines_lay.addWidget(combo, i, 1)
            opts = {}
            col = 2
            cls = bents[idx] if idx < len(bents) else None
            for oname, allowed in (cls.OPTIONS.items() if cls else ()):
                w = _option_widget(allowed, (spec or {}).get(oname, allowed[0]),
                                   label=oname.capitalize())
                w.setToolTip(oname)
                self.lines_lay.addWidget(w, i, col)
                col += 1
                opts[oname] = w
            combo.currentIndexChanged.connect(lambda _k, i=i: self._bent_changed(i))
            self.line_rows.append((combo, opts))

    def _read_lines(self):
        bents = self._bents()
        out = []
        for combo, opts in self.line_rows:
            k = combo.currentIndex()
            if k >= len(bents):
                out.append(None)
                continue
            spec = {"bent": bents[k].NAME}
            spec.update({n: _option_value(w) for n, w in opts.items()})
            out.append(spec)
        return out

    def _bent_changed(self, i):
        self.line_specs = self._read_lines()
        self._fill_lines()

    def _bays_changed(self, n):
        old = self._read_lines()
        inner = old[1:-1] or [old[0]]
        if n + 1 > len(old):
            old = old[:-1] + [dict(inner[-1]) if inner[-1] else None] * (n + 1 - len(old)) \
                + [old[-1]]
        else:
            old = old[:n] + [old[-1]]
        self.line_specs = old
        self._fill_lines()

    # ------------------------------------------------------------ recipe
    def recipe_now(self):
        from . import framing
        r = self.recipe.copy()
        r.bays = self.bays.value()
        r.lines = self._read_lines()
        for name, w in self.options.items():
            r.options[name] = _option_value(w)
        t = self.tradition.currentText()
        if t == self.TRADITION_OWN:
            r.options.pop("tradition", None)
        else:
            r.options["tradition"] = t
        blocks = []
        for b in self.recipe.blocks:        # keep the recipe's order
            cls = framing.BLOCKS[b["block"]]
            if cls.KIND == "roof":
                continue
            if b["block"] in self.parts:
                chk, opts = self.parts[b["block"]]
                if chk.isChecked():
                    blocks.append(dict(b, **{n: _option_value(w) for n, w in opts.items()}))
            else:
                blocks.append(dict(b))
        have = {b["block"] for b in blocks}
        for name, (chk, opts) in self.parts.items():
            if chk.isChecked() and name not in have:
                blocks.append(dict({"block": name},
                                   **{n: _option_value(w) for n, w in opts.items()}))
        _t, roof, ropts = self.roof_items[self.roof.currentIndex()]
        if roof:
            blocks.append(dict({"block": roof}, **ropts))
        r.blocks = blocks
        self.family.normalise(r)
        return r

    def apply(self):
        from . import frameobj
        r = self.recipe_now()
        self.doc.openTransaction("Edit frame")
        try:
            frameobj.rebuild_frame(self.frame, r)
        except ValueError as e:
            self.doc.abortTransaction()
            self.message.setText("Not changed: %s" % e)
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        self.recipe = r
        self.message.setText("Frame rebuilt: %d timbers." % sum(
            1 for k in self.frame.Keys if k.startswith("m:")))
        return True

    def getStandardButtons(self):
        return QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel

    def accept(self):
        global ACTIVE
        if self.recipe_now() != self.recipe and not self.apply():
            return False
        ACTIVE = None
        Gui.Control.closeDialog()
        if Gui.ActiveDocument is not None:
            Gui.ActiveDocument.resetEdit()
        return True

    def reject(self):
        global ACTIVE
        ACTIVE = None
        Gui.Control.closeDialog()
        if Gui.ActiveDocument is not None:
            Gui.ActiveDocument.resetEdit()
        return True


def _part_label(cls, recipe):
    """A part's label, with its family when it comes from another one."""
    from . import framing
    if cls.FAMILY == recipe.family:
        return cls.LABEL
    return "%s (%s)" % (cls.LABEL, framing.FAMILIES[cls.FAMILY].LABEL.split(" (")[0].lower())


class NewFramePanel:
    """Start a frame from the example library: pick an example, the number
    of bays, OK makes it as a Frame (one undo step "New frame"). Every part
    stays changeable afterwards in Edit frame."""

    def __init__(self, doc):
        global ACTIVE
        from .framing import library
        self.doc = doc
        self.examples = library.EXAMPLES
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("New frame")
        lay = QtGui.QVBoxLayout(self.form)
        lay.addWidget(QtGui.QLabel("Start from an example; change any part of it later "
                                   "with Edit frame."))
        self.list = QtGui.QListWidget()
        self.list.addItems([e.title for e in self.examples])
        lay.addWidget(self.list)
        self.about = QtGui.QLabel("")
        self.about.setWordWrap(True)
        lay.addWidget(self.about)
        row = QtGui.QFormLayout()
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 30)
        row.addRow("Bays", self.bays)
        lay.addLayout(row)
        self.list.currentRowChanged.connect(self._picked)
        self.list.setCurrentRow(0)
        self.result = None
        ACTIVE = self

    def _picked(self, k):
        e = self.examples[k]
        self.about.setText("%s\nSource: %s" % (e.about, e.source))
        self.bays.setValue(e.bays)

    def example(self):
        return self.examples[self.list.currentRow()]

    def getStandardButtons(self):
        return QtGui.QDialogButtonBox.Ok | QtGui.QDialogButtonBox.Cancel

    def build(self):
        from . import frameobj
        e = self.example()
        self.doc.openTransaction("New frame")
        try:
            self.result = frameobj.make_frame(self.doc, e.recipe(self.bays.value()),
                                              e.values or None, e.title)
        except ValueError as err:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % err)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True

    def accept(self):
        global ACTIVE
        ok = self.build()
        if ok:
            ACTIVE = None
            Gui.Control.closeDialog()
        return ok

    def reject(self):
        global ACTIVE
        ACTIVE = None
        Gui.Control.closeDialog()
        return True


def show_new_frame_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = NewFramePanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def _option_widget(allowed, value, label=""):
    """A checkbox for a yes/no option, else a combo of the allowed values."""
    if tuple(allowed) in ((True, False), (False, True)):
        w = QtGui.QCheckBox(label)
        w.setChecked(bool(value))
        return w
    w = QtGui.QComboBox()
    w.addItems([str(a) for a in allowed])
    w._values = list(allowed)
    if value in allowed:
        w.setCurrentIndex(list(allowed).index(value))
    return w


def _option_value(w):
    if isinstance(w, QtGui.QCheckBox):
        return w.isChecked()
    return w._values[w.currentIndex()]


def show_edit_frame_panel(frame=None):
    """The Edit frame panel for a Frame (or the selected one)."""
    from . import frameobj
    if frame is None:
        sel = [o for o in Gui.Selection.getSelection() if frameobj.is_frame(o)]
        if not sel:
            for o in Gui.Selection.getSelection():
                sel = [g for g in o.InList if frameobj.is_frame(g)]
                if sel:
                    break
        frame = sel[0] if sel else None
    if frame is None:
        App.Console.PrintWarning("Mortise: select a frame (or a timber in it)\n")
        return None
    p = EditFramePanel(frame)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


class CruckFramePanel(FramePanel):
    """Cruck frame generator (crucks.py): type, apex, plates, braces, roof,
    bays and the main sizes; OK builds the frame in one undo step. All
    other sizes stay live in the frame's parameter Spreadsheet."""

    def __init__(self, doc):
        global ACTIVE
        from . import crucks
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Cruck frame")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(1)
        lay.addRow("Bays", self.bays)
        self.combos = {}
        for key, label, items in (("cruck", "Cruck", crucks.CRUCKS),
                                  ("apex", "Apex", crucks.APEXES),
                                  ("plates", "Wall plates on", crucks.PLATES),
                                  ("braces", "Wind braces", crucks.BRACES),
                                  ("roof", "Roof", crucks.ROOFS),
                                  ("arch", "Arch braces (open truss)", crucks.ARCHES)):
            c = QtGui.QComboBox()
            c.addItems(list(items))
            lay.addRow(label, c)
            self.combos[key] = c
        self.combos["cruck"].currentTextChanged.connect(self._cruck_changed)
        self.combos["arch"].currentTextChanged.connect(self._arch_changed)
        self.sills = QtGui.QCheckBox("Blades tenoned into sills")
        self.sills.setChecked(True)
        lay.addRow(self.sills)
        self.fields = {}
        for name in ("BayLength", "Span", "ApexHeight", "ElbowRise", "BendRadius",
                     "BladeWidth", "BladeDepth"):
            sp = _spin(crucks.DEFAULTS[name], 1.0)
            lay.addRow(name, sp)
            self.fields[name] = sp
        note = QtGui.QLabel("Pairs of cruck blades (mirror halves of one tree), the tie "
                            "beam and collar half lapped and pegged (Charles in Alcock "
                            "1981), purlins trenched into the blades' backs, wind "
                            "braces, the ridge in the apex, common rafters, sills "
                            "under the feet. A base "
                            "cruck stops at a high tie beam, with principals above, and "
                            "carries its plates on spurs. All sizes stay editable in "
                            "the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def _cruck_changed(self, text):
        if text == "Base":
            self.combos["plates"].setCurrentText("Spurs")
            self.combos["arch"].setCurrentText("None")

    def _arch_changed(self, text):
        if text != "None":
            # arch braces belong to an open truss: plates on spurs
            self.combos["plates"].setCurrentText("Spurs")
            if self.combos["cruck"].currentText() == "Base":
                self.combos["cruck"].setCurrentText("Full")

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        kw = {k: c.currentText() for k, c in self.combos.items()}
        self.doc.openTransaction("Cruck frame")
        try:
            self.result = features.make_cruck_frame(self.doc, self.bays.value(),
                                                    values=vals,
                                                    sills=self.sills.isChecked(), **kw)
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class GermanRoofPanel(FramePanel):
    """German collar beam roof generator (german_roofs.py): Stuhl, bays,
    couples per bay and the main sizes; OK builds the roof in one undo step.
    All other sizes stay live in the roof's parameter Spreadsheet."""

    def __init__(self, doc):
        global ACTIVE
        from . import german_roofs
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Collar roof")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(2)
        lay.addRow("Bays (Binder to Binder)", self.bays)
        self.couples = QtGui.QSpinBox()
        self.couples.setRange(1, 6)
        self.couples.setValue(3)
        lay.addRow("Couple spacings per bay", self.couples)
        self.stuhl = QtGui.QComboBox()
        self.stuhl.addItems(list(german_roofs.STUHLS))
        lay.addRow("Stuhl", self.stuhl)
        self.wallplates = QtGui.QCheckBox("Ties cogged onto wall plates")
        self.wallplates.setChecked(True)
        lay.addRow(self.wallplates)
        self.headbraces = QtGui.QCheckBox("Head braces (to the plate, or to the Spannriegel)")
        self.headbraces.setChecked(True)
        lay.addRow(self.headbraces)
        self.stuhl.currentTextChanged.connect(
            lambda t: self.headbraces.setEnabled(t != "None"))
        self.fields = {}
        for name in ("Span", "RidgeHeight", "CoupleSpacing", "CollarHeight",
                     "PostInset", "StrutFoot", "LyingGap"):
            sp = _spin(german_roofs.DEFAULTS[name], 1.0)
            lay.addRow(name, sp)
            self.fields[name] = sp
        note = QtGui.QLabel("Rafter couples on their own tie beams, halved at the apex, "
                            "with lapped and pegged collars (Holzer 2015, pp123-166). "
                            "With a standing Stuhl every Binder has two posts on a "
                            "sill, a plate under the collars, Steigstreben lapped over "
                            "the posts and head braces (PostInset, StrutFoot). A lying "
                            "Stuhl has two posts lying just under the rafters (LyingGap), "
                            "a Spannriegel between their heads and head braces. All "
                            "sizes stay editable in "
                            "the roof's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Collar roof")
        try:
            self.result = features.make_german_roof(
                self.doc, self.bays.value(), self.stuhl.currentText(),
                self.couples.value(), self.wallplates.isChecked(),
                self.headbraces.isChecked(), values=vals)
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class WagoyaPanel(FramePanel):
    """Japanese wagoya frame generator (wagoya.py): bays and the main sizes;
    OK builds the frame in one undo step. All other sizes stay live in the
    frame's parameter Spreadsheet."""

    def __init__(self, doc):
        global ACTIVE
        from . import wagoya
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Wagoya")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(3)
        lay.addRow("Bays (ken)", self.bays)
        self.fields = {}
        for name in ("BayLength", "Span", "PostHeight", "PostSize", "RoofSlope",
                     "EavesOverhang"):
            sp = (_spin(wagoya.DEFAULTS[name], 0.5, 10.0, " sun / shaku")
                  if name == "RoofSlope" else _spin(wagoya.DEFAULTS[name], 1.0))
            lay.addRow(name, sp)
            self.fields[name] = sp
        note = QtGui.QLabel("A gabled frame by ori oki gumi (Nakahara p283): columns on "
                            "groundsills carry the hari, the keta lies cogged on their "
                            "ends, koya-zuka on the hari carry purlins and ridge, "
                            "rafters are housed into keta and purlins. RoofSlope is sun "
                            "of rise per shaku. Joints use the Japanese tradition; all "
                            "sizes stay editable in the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Wagoya")
        try:
            self.result = features.make_wagoya(self.doc, self.bays.value(), values=vals)
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class ChineseHallPanel(FramePanel):
    """Song hall generator (chinese_hall.py): bays, the framework of the
    transverse frames and of the gable frames (Fu Fig 9.4), the grade and
    the main sizes in fen; OK builds the frame in one undo step. All other
    sizes stay live in the frame's parameter Spreadsheet."""

    def __init__(self, doc):
        global ACTIVE
        from . import chinese_hall as ch
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Song hall")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(3)
        lay.addRow("Bays", self.bays)

        def combo(default):
            c = QtGui.QComboBox()
            for k, (n, cols, _py, en) in sorted(ch.FRAMEWORKS.items()):
                c.addItem("%d: %s" % (k, en), k)
            c.setCurrentIndex(default - 1)
            return c
        self.framework = combo(13)
        self.end_framework = combo(12)
        lay.addRow("Framework (Fig 9.4)", self.framework)
        lay.addRow("Gable frames", self.end_framework)
        self.fields = {}
        for name in ("Fen", "BayWidth", "RafterStep", "ColumnHeight", "RaiseFraction"):
            if name == "Fen":
                sp = _spin(ch.DEFAULTS[name], 4.0, 25.0, " mm", decimals=2)
            elif name == "RaiseFraction":
                sp = _spin(ch.DEFAULTS[name], 0.1, 0.5, "", decimals=3)
            else:
                sp = _spin(ch.DEFAULTS[name], 10.0, 1000.0, " fen")
            lay.addRow(name, sp)
            self.fields[name] = sp
        note = QtGui.QLabel("A tingtang hall after the Yingzao fashi (1103): the "
                            "transverse frames stack beams and short posts under a "
                            "juzhe roof (raised a quarter of the depth, each purlin "
                            "broken below the line), purlins one bay long, rafters "
                            "one step long. Sizes are in fen; Fen is the grade of "
                            "cai in mm (fifth grade 13.42). The gable frames must "
                            "have as many rafters as the others. All sizes stay "
                            "editable in the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Song hall")
        try:
            self.result = features.make_chinese_hall(
                self.doc, self.bays.value(), self.framework.currentData(),
                self.end_framework.currentData(), values=vals)
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True

class LannaPanel(FramePanel):
    """Lanna tang yo house generator (lanna.py): bays, the main sizes, the
    granary's ridge post and the floor; OK builds the frame in one undo
    step. All other sizes stay live in the frame's parameter Spreadsheet."""

    def __init__(self, doc):
        global ACTIVE
        from . import lanna
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Lanna house")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(3)
        lay.addRow("Bays", self.bays)
        self.fields = {}
        for name in ("BayLength", "Span", "PillarHeight", "FloorHeight"):
            sp = _spin(lanna.DEFAULTS[name], 500.0, 20000.0, " mm")
            lay.addRow(name, sp)
            self.fields[name] = sp
        sp = _spin(lanna.DEFAULTS["RoofPitch"], 20.0, 75.0, " deg")
        lay.addRow("RoofPitch", sp)
        self.fields["RoofPitch"] = sp
        self.ridge_post = QtGui.QCheckBox("Ridge post beside the tang yo (granary)")
        self.floor = QtGui.QCheckBox("Floor on the stilts")
        self.floor.setChecked(True)
        lay.addRow(self.ridge_post)
        lay.addRow(self.floor)
        note = QtGui.QLabel("A northern Thai (Lanna) house on stilts after Mallikamarl "
                            "(TU Wien 2018): flat crosswise beams on the pillars, a pair "
                            "of tang yo standing on each beam and crossed like scissors "
                            "under the ridge purlin, a collar between them, purlins "
                            "making the concave roof, eaves arms keyed through the "
                            "pillars. All sizes stay editable in the frame's parameter "
                            "spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Lanna house")
        try:
            self.result = features.make_lanna(
                self.doc, self.bays.value(), values=vals,
                ridge_post=self.ridge_post.isChecked(), floor=self.floor.isChecked())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True

class SquareRulePanel(FramePanel):
    """American square rule frame generator (square_rule.py, Beemer's core
    frame): bays and the main sizes; OK builds the frame in one undo step.
    All other sizes stay live in the frame's parameter Spreadsheet."""

    def __init__(self, doc):
        global ACTIVE
        from . import square_rule
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Square rule frame")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 20)
        self.bays.setValue(2)
        lay.addRow("Bays", self.bays)
        self.fields = {}
        for name in ("BayLength", "Width", "PlateHeight", "TieHeight", "PostSize",
                     "Pitch"):
            sp = (_spin(square_rule.DEFAULTS[name], 1.0, 24.0, " in 12")
                  if name == "Pitch" else _spin(square_rule.DEFAULTS[name], 1.0))
            lay.addRow(name, sp)
            self.fields[name] = sp
        note = QtGui.QLabel("Will Beemer's core frame (Learn to Timber Frame, ch. 6), "
                            "12 x 16 ft in two bays at the defaults: sills, posts, "
                            "plates, tie beams with wedged half dovetails, 30 in. "
                            "braces, girts, door posts, joists in drop-in pockets, "
                            "rafters with step laps and tongue and fork peaks. Sizes "
                            "in mm (the book's inches converted); joints use the US "
                            "square rule tradition; all sizes stay editable in the "
                            "frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Square rule frame")
        try:
            self.result = features.make_square_rule_frame(self.doc, self.bays.value(),
                                                          values=vals)
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class EnglishBarnPanel(FramePanel):
    """English barn generator (english_barn.py, after Sobon): bay lengths,
    the main sizes, roof and peak rule; OK builds the barn in one undo
    step."""

    def __init__(self, doc):
        global ACTIVE
        from . import english_barn
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("English barn")
        lay = QtGui.QFormLayout(self.form)
        self.fields = {}
        for name in ("Bay1", "Bay2", "Bay3", "Width", "PlateHeight", "PostSize", "Pitch"):
            sp = (_spin(english_barn.DEFAULTS[name], 1.0, 24.0, " in 12")
                  if name == "Pitch" else _spin(english_barn.DEFAULTS[name], 1.0))
            lay.addRow(name, sp)
            self.fields[name] = sp
        self.peak = QtGui.QComboBox()
        self.peak.addItems(list(english_barn.PEAKS))
        lay.addRow("Peak", self.peak)
        self.roof = QtGui.QComboBox()
        self.roof.addItems(list(english_barn.ROOFS))
        lay.addRow("Roof", self.roof)
        self.sills = QtGui.QCheckBox("Sills under the walls and bents")
        self.sills.setChecked(True)
        lay.addRow(self.sills)
        note = QtGui.QLabel("Jack Sobon's three bay, side entrance English barn, 30 x 40 "
                            "ft in bays of 16, 14 and 10 ft at the defaults: dropped "
                            "tie beams with wedged dovetail through tenons (Adams barn), "
                            "door headers at the tie's height, girts, braces, rafters "
                            "with step laps and tongue and fork peaks. Equilateral "
                            "triangle: the peak where Sobon found it in most barns, the "
                            "pitch follows; Pitch is then not used. Sizes in mm; all "
                            "stay editable in the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("English barn")
        try:
            self.result = features.make_english_barn(
                self.doc, values=vals, roof=self.roof.currentText(),
                peak=self.peak.currentText(), sills=self.sills.isChecked())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class DutchBarnPanel(FramePanel):
    """Dutch barn generator (dutch_barn.py, after Sobon): bays, the main
    sizes and sills; OK builds the barn in one undo step."""

    def __init__(self, doc):
        global ACTIVE
        from . import dutch_barn
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Dutch barn")
        lay = QtGui.QFormLayout(self.form)
        self.bays = QtGui.QSpinBox()
        self.bays.setRange(1, 8)
        self.bays.setValue(4)
        lay.addRow("Bays", self.bays)
        self.fields = {}
        for name in ("BayLength", "Width", "NaveSpan", "WallHeight", "AnchorDrop", "Pitch"):
            sp = (_spin(dutch_barn.DEFAULTS[name], 1.0, 24.0, " in 12")
                  if name == "Pitch" else _spin(dutch_barn.DEFAULTS[name], 1.0))
            lay.addRow(name, sp)
            self.fields[name] = sp
        self.sills = QtGui.QCheckBox("Sills under the walls and the aisle posts")
        self.sills.setChecked(True)
        lay.addRow(self.sills)
        note = QtGui.QLabel("Jack Sobon's New World Dutch barn, 47 x 45 ft in four bays "
                            "at the defaults (the Root, New York barn): H-bents of "
                            "aisle posts and 11 x 24 anchorbeams with extended, wedged "
                            "and pinned through tenons, heavy braces, purlin plates "
                            "with wind braces, low side walls of studs, rafters "
                            "birdsmouthed over both plates. Sizes in mm; all stay "
                            "editable in the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Dutch barn")
        try:
            self.result = features.make_dutch_barn(
                self.doc, bays=self.bays.value(), values=vals,
                sills=self.sills.isChecked())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class ReciprocalPanel(FramePanel):
    """Reciprocal frame roof generator (reciprocal.py, after Larsen): the
    number of beams, radii, rise and beam size; OK builds it in one undo
    step."""

    def __init__(self, doc):
        global ACTIVE
        from . import reciprocal
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Reciprocal frame roof")
        lay = QtGui.QFormLayout(self.form)
        self.beams = QtGui.QSpinBox()
        self.beams.setRange(3, 16)
        self.beams.setValue(5)
        lay.addRow("Beams", self.beams)
        self.fields = {}
        for name in ("OuterRadius", "InnerRadius", "Rise", "BeamDepth", "BeamWidth",
                     "PostHeight"):
            sp = _spin(reciprocal.DEFAULTS[name], 1.0)
            lay.addRow(name, sp)
            self.fields[name] = sp
        self.posts = QtGui.QCheckBox("A post under each beam's outer end")
        self.posts.setChecked(True)
        lay.addRow(self.posts)
        note = QtGui.QLabel("Olga Popovic Larsen, Reciprocal Frame Architecture: each "
                            "beam rests its inner end in a notch on the next, round a "
                            "central opening (equations 4.1-4.7). The defaults are a "
                            "9 m roof with a 4 m opening and five 600 x 120 beams "
                            "(span / 15). Sizes in mm; all stay editable in the "
                            "frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Reciprocal frame roof")
        try:
            self.result = features.make_reciprocal_roof(
                self.doc, n=self.beams.value(), values=vals,
                posts=self.posts.isChecked())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class CapePanel(FramePanel):
    """New England cape generator (cape.py, Elliott and Wallas pp136-143):
    the house size, posts, pitch and spacings; OK builds it in one undo
    step."""

    def __init__(self, doc):
        global ACTIVE
        from . import cape
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Cape")
        lay = QtGui.QFormLayout(self.form)
        self.fields = {}
        for name in ("Length", "Width", "ChimneyBay", "PostHeight", "RafterSpacing",
                     "PurlinSpacing", "CollarHeight"):
            sp = _spin(cape.DEFAULTS[name], 1.0)
            lay.addRow(name, sp)
            self.fields[name] = sp
        self.pitch = _spin(cape.DEFAULTS["Pitch"], 2.0, 24.0, suffix="")
        lay.addRow("Pitch (rise in 12)", self.pitch)
        self.ridge = QtGui.QCheckBox("Ridge pole between the rafter pairs")
        self.ridge.setChecked(True)
        lay.addRow(self.ridge)
        self.splices = QtGui.QCheckBox("Sills spliced as the order (p40)")
        self.splices.setChecked(True)
        lay.addRow(self.splices)
        self.roof_braces = QtGui.QCheckBox("Braces between rafters and purlins (p55)")
        self.roof_braces.setChecked(False)
        lay.addRow(self.roof_braces)
        note = QtGui.QLabel("Stewart Elliott and Eugenie Wallas, The Timber Framing "
                            "Book: a 26 x 32 ft cape with a central chimney bay, "
                            "summers, principal rafters on 8 ft centres and purlins "
                            "(pp136-143). Sizes in mm; all stay editable in the "
                            "frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        vals["Pitch"] = self.pitch.value()
        self.doc.openTransaction("Cape")
        try:
            self.result = features.make_cape(
                self.doc, values=vals, ridge=self.ridge.isChecked(),
                splices=self.splices.isChecked(),
                roof_braces=self.roof_braces.isChecked())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


class ModularPanel(FramePanel):
    """Modular post and beam frame generator (modular_frame.py, Mitchell's
    grid plan): grid modules each way and the main sizes; OK builds the
    frame in one undo step."""

    def __init__(self, doc):
        global ACTIVE
        from . import modular_frame
        self.doc = doc
        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Modular post and beam frame")
        lay = QtGui.QFormLayout(self.form)
        self.nx = QtGui.QSpinBox()
        self.nx.setRange(1, 20)
        self.nx.setValue(4)
        lay.addRow("Modules along x (numbered lines)", self.nx)
        self.ny = QtGui.QSpinBox()
        self.ny.setRange(1, 20)
        self.ny.setValue(3)
        lay.addRow("Modules along y (lettered lines)", self.ny)
        self.fields = {}
        for name in ("Module", "WallHeight", "PostSize", "BeamDepth", "BraceLeg",
                     "MaxPieceLength"):
            sp = _spin(modular_frame.DEFAULTS[name], 1.0)
            lay.addRow(name, sp)
            self.fields[name] = sp
        self.sills = QtGui.QCheckBox("Sills under the walls")
        self.sills.setChecked(True)
        lay.addRow(self.sills)
        self.braces = QtGui.QCheckBox("Half lap dovetail knee braces")
        self.braces.setChecked(True)
        lay.addRow(self.braces)
        note = QtGui.QLabel("James Mitchell's modular post and beam (The Craft of "
                            "Modular Post & Beam, 1997): a 30 x 40 ft grid of 10 ft "
                            "modules at the defaults, posts at the grid crossings named "
                            "A1, B3 ..., a tie beam on the middle line. Sizes in mm; "
                            "joints use the Mitchell tradition; all sizes stay editable "
                            "in the frame's parameter spreadsheet.")
        note.setWordWrap(True)
        lay.addRow(note)
        self.result = None
        ACTIVE = self

    def build(self):
        vals = {k: sp.value() for k, sp in self.fields.items()}
        self.doc.openTransaction("Modular frame")
        try:
            self.result = features.make_modular_frame(
                self.doc, self.nx.value(), self.ny.value(), values=vals,
                sills=self.sills.isChecked(), braces=self.braces.isChecked())
        except ValueError as e:
            self.doc.abortTransaction()
            App.Console.PrintWarning("Mortise: %s\n" % e)
            return False
        self.doc.commitTransaction()
        self.doc.recompute()
        return True


def show_modular_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = ModularPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_english_barn_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = EnglishBarnPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_reciprocal_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = ReciprocalPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_cape_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = CapePanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_dutch_barn_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = DutchBarnPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_square_rule_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = SquareRulePanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_wagoya_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = WagoyaPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_chinese_hall_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = ChineseHallPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p

def show_lanna_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = LannaPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p

def show_german_roof_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = GermanRoofPanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p


def show_cruck_panel(doc=None):
    doc = doc or App.ActiveDocument or App.newDocument()
    p = CruckFramePanel(doc)
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)
    return p
