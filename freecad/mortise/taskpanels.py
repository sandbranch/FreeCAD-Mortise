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

from . import features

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
JOINT_FIELDS = (
    # property, label, kind: 'len', 'auto', 'dist'
    ("Thickness", "Tenon thickness", "auto"),
    ("TenonWidth", "Tenon width", "auto"),
    ("TenonLength", "Tenon length (blind)", "auto"),
    ("ThicknessOffset", "Thickness offset", "dist"),
    ("WidthOffset", "Width offset", "dist"),
    ("ShoulderDepth", "Shoulder (housing) depth", "len"),
    ("MortiseClearance", "Mortise clearance (blind)", "len"),
)


class JointPanel(_Panel):
    TRANSACTION = "Mortise and tenon"

    def __init__(self, joint=None, tenon=None, mortise=None):
        doc = joint.Document if joint else features.member_of(tenon).Document
        if joint is not None:
            self.TRANSACTION = "Edit joint"
        super().__init__(doc, editing=joint is not None)
        if joint is None:
            joint = features.make_joint(tenon, mortise, doc=doc)
        self.joint = joint

        self.form = QtGui.QWidget()
        self.form.setWindowTitle("Mortise and tenon")
        form = QtGui.QFormLayout(self.form)
        self.roles = QtGui.QLabel()
        self.swap = QtGui.QPushButton("Swap tenon and mortise")
        self.through = QtGui.QCheckBox("Through tenon")
        self.through.setChecked(joint.Through)
        form.addRow(self.roles)
        form.addRow(self.swap)
        form.addRow(self.through)
        self.fields = {}
        for prop, label, kind in JOINT_FIELDS:
            v = getattr(joint, prop).Value
            if kind == "dist":
                s = _spin(v, -LEN_MAX, LEN_MAX)
            else:
                s = _spin(v, 0.0, LEN_MAX, auto=(kind == "auto"))
            self.fields[prop] = s
            form.addRow(label, s)
            s.valueChanged.connect(self.changed)
        note = QtGui.QLabel("<i>auto</i> sizes are placeholder ratios of the "
                            "section until joint traditions arrive.")
        note.setWordWrap(True)
        form.addRow(note)
        self.status = QtGui.QLabel()
        self.status.setWordWrap(True)
        form.addRow(self.status)
        self.through.toggled.connect(self.changed)
        self.swap.clicked.connect(self.do_swap)
        doc.recompute()

    def apply(self):
        j = self.joint
        j.Through = self.through.isChecked()
        for prop, s in self.fields.items():
            setattr(j, prop, s.value())
        self.doc.recompute()

    def do_swap(self):
        j = self.joint
        j.TenonMember, j.MortiseMember = j.MortiseMember, j.TenonMember
        self.doc.recompute()
        self.refresh()

    def timbers(self):
        j = self.joint
        return [features.timber_of(m) for m in (j.TenonMember, j.MortiseMember)]

    def refresh(self):
        j = self.joint
        tt, mt = self.timbers()
        self.roles.setText("Tenon: <b>%s</b> &rarr; mortise: <b>%s</b>"
                           % (tt.Label if tt else "?", mt.Label if mt else "?"))
        blind = not self.through.isChecked()
        self.fields["TenonLength"].setEnabled(blind)
        self.fields["MortiseClearance"].setEnabled(blind)
        if "Invalid" in j.State:
            try:
                features.layout_of(j)
                msg = "<b>Cannot make this joint</b> (see Report view)"
            except ValueError as e:
                msg = "<b>Cannot make this joint:</b> %s" % e
        else:
            msg = ("Tenon %.1f x %.1f x %.1f mm, %s end, face %s, %.1f deg off square"
                   % (j.ActualThickness.Value, j.ActualTenonWidth.Value,
                      j.ActualTenonLength.Value, j.TenonEnd, j.Face, j.EntryAngle.Value))
        warns = []
        for t in (tt, mt):
            if t is not None:
                warns += ["%s: %s" % (t.Label, w) for w in t.Warnings]
        if warns:
            msg += "<br><span style='color:#b00'>" + "<br>".join(warns) + "</span>"
        self.status.setText(msg)


def show_joint_panel(joint=None, tenon=None, mortise=None):
    p = JointPanel(joint=joint, tenon=tenon, mortise=mortise)
    p.show()
    return p
