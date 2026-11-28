"""Shared helpers for the FreeCAD-side tests (headless and GUI).

Each test script opens its own log file under tests/out/ and ends with a
success marker line, because FreeCAD exits 0 even on uncaught exceptions.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tests", "out")
os.makedirs(OUT, exist_ok=True)


def use_package():
    """Make ``freecad.mortise`` importable inside FreeCAD. FreeCAD imports
    the ``freecad`` namespace before running a script, so sys.path alone is
    not enough; extend the namespace's search path directly."""
    import freecad
    p = os.path.join(ROOT, "freecad")
    if p not in list(freecad.__path__):
        freecad.__path__.append(p)
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)


def pin_legacy():
    """Step 1 and 2 suites check step 2 behaviour: new joints get the
    "Placeholder (step 2)" tradition instead of the step 3 default."""
    from freecad.mortise import features, traditions
    features.FALLBACK_TRADITION = traditions.LEGACY


class Log:
    def __init__(self, name):
        self.f = open(os.path.join(OUT, name), "w")
        self.failures = []

    def __call__(self, *a):
        s = " ".join(str(x) for x in a)
        self.f.write(s + "\n")
        self.f.flush()
        try:
            sys.stdout.write(s + "\n")
        except Exception:
            pass

    def check(self, cond, msg):
        self("   [%s] %s" % ("ok  " if cond else "FAIL", msg))
        if not cond:
            self.failures.append(msg)
        return cond

    def close(self):
        self.f.close()


TOL = 1e-3  # mm^3 volumes, mm lengths


def bad_objects(doc):
    return [(o.Name, o.State) for o in doc.Objects
            if "Invalid" in o.State or "Touched" in o.State or "Error" in o.State]


def recompute(log, doc, label):
    """Recompute and report DAG trouble: touched/invalid objects, cycles."""
    n = doc.recompute()
    bad = bad_objects(doc)
    cyclic = None
    try:
        for o in doc.Objects:
            o.OutListRecursive
    except Exception as e:
        cyclic = str(e).strip()
    log("  recompute[%s] -> %s objects, bad=%s, cyclic=%s" % (label, n, bad, cyclic))
    return not bad and cyclic is None


def joint_fit(log, label, joint, tenon_timber, mortise_timber):
    """Independent geometric checks of one joint against the final shapes.
    The expected values come from the pure core (from parameters), the
    measured ones from the OCCT shapes the Timbers produced."""
    from freecad.mortise import core, features, shapes

    lay = features.layout_of(joint)
    ts, ms = tenon_timber.Shape, mortise_timber.Shape
    base = shapes.member_box(features.frame_of(mortise_timber.Member))
    log("  fit[%s]" % label)
    ok = log.check(ts.isValid() and ms.isValid(), "both final shapes valid")
    ok &= log.check(len(ts.Solids) == 1 and len(ms.Solids) == 1,
                    "one solid each (tenon %d, mortise %d)" % (len(ts.Solids), len(ms.Solids)))
    inter = ts.common(ms).Volume
    ok &= log.check(inter < TOL, "no interference between final shapes (%.6f)" % inter)
    others = sum(features.layout_of(j).expected_void
                 for j in mortise_timber.Joints
                 if j != joint and j.MortiseMember == mortise_timber.Member)
    void = base.Volume - ms.Volume - others
    inside = ts.common(base).Volume
    ok &= log.check(abs(void - lay.clearance_volume - inside) < TOL,
                    "mortise void %.3f - clearance %.3f == tenon timber volume inside "
                    "the mortise member box %.3f" % (void, lay.clearance_volume, inside))
    if core.HOUSING_BREAKOUT in lay.warnings:
        log("   (housing breaks out of the mortise member: expected-volume "
            "formula does not apply, skipped)")
        return ok
    ok &= log.check(abs(void - lay.expected_void) < TOL,
                    "void == expected %.3f (T %.2f x W %.2f x L %.2f%s)"
                    % (lay.expected_void, lay.thickness, lay.tenon_width,
                       lay.tenon_length,
                       " + housing" if lay.housing is not None else ""))
    if lay.housing is None and inside > TOL:
        c = ts.common(base)
        cen = c.Solids[0].CenterOfMass if c.Solids else c.CenterOfMass
        import FreeCAD as App
        d = cen.distanceToLine(App.Vector(*lay.tenon_axis_point),
                               App.Vector(*lay.tenon_dir))
        ok &= log.check(d < 1e-6, "tenon centroid on the tenon centre line (%.2e)" % d)
    return ok
