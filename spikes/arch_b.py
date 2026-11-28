# Architecture B: joint data stored on the timbers themselves, no links
# between timbers at all (partners referenced by object Name in a JSON
# string), plus a document-level "solver": a document observer that
# touches every partner of a timber whose geometry changed, so the next
# recompute rebuilds both sides. FreeCAD's DAG never sees the joint.
#
# Joints property (JSON list), on the tenon timber:
#   {"id": "J1", "role": "tenon", "partner": "Post", "through": true,
#    "thickness": 0, "tenon_width": 0, "depth": 0}
# and on the mortise timber:
#   {"id": "J1", "role": "mortise", "partner": "Beam"}
# (the mortise side reads the parameters from the tenon side's entry).

import json

import FreeCAD as App

import arch_a
import mortise_core as mc

GEOM_PROPS = ("Start", "End", "Width", "Height", "Roll", "Joints")


def entries(obj):
    return json.loads(obj.Joints or "[]")


def is_b_timber(obj):
    return getattr(getattr(obj, "Proxy", None), "Type", None) == "BTimber"


def _params(e):
    return mc.JointParams(e.get("through", True), e.get("thickness", 0),
                          e.get("tenon_width", 0), e.get("depth", 0))


def joint_geoms(obj):
    doc = obj.Document
    as_t, as_m = [], []
    for e in entries(obj):
        partner = doc.getObject(e["partner"])
        if partner is None:
            raise ValueError("%s: joint %s partner %s missing"
                             % (obj.Name, e["id"], e["partner"]))
        if e["role"] == "tenon":
            as_t.append(mc.joint_geometry(arch_a.geom_of(obj),
                                          arch_a.geom_of(partner), _params(e)))
        else:
            te = [x for x in entries(partner) if x["id"] == e["id"]][0]
            as_m.append(mc.joint_geometry(arch_a.geom_of(partner),
                                          arch_a.geom_of(obj), _params(te)))
    return as_t, as_m


class BTimber:
    Type = "BTimber"

    def __init__(self, obj):
        arch_a.add_member_props(obj)
        obj.addProperty("App::PropertyString", "Joints", "Timber", "JSON joint data")
        obj.Proxy = self

    def dumps(self):
        return None

    def loads(self, state):
        self.Type = "BTimber"

    def execute(self, obj):
        as_t, as_m = joint_geoms(obj)
        obj.Shape = mc.member_shape(arch_a.geom_of(obj), as_t, as_m)


class Solver:
    """Document observer: propagate a timber's geometry change to every
    timber that references it in a joint."""

    def __init__(self):
        self.log = []

    def slotChangedObject(self, obj, prop):
        if prop not in GEOM_PROPS or not is_b_timber(obj):
            return
        doc = obj.Document
        for other in doc.Objects:
            if other is obj or not is_b_timber(other):
                continue
            if any(e["partner"] == obj.Name for e in entries(other)):
                if "Touched" not in other.State:
                    self.log.append((obj.Name, prop, other.Name))
                    other.touch()


_solver = None


def install_solver():
    global _solver
    if _solver is None:
        _solver = Solver()
        App.addDocumentObserver(_solver)
    return _solver


def remove_solver():
    global _solver
    if _solver is not None:
        App.removeDocumentObserver(_solver)
        _solver = None
