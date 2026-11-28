# Shared checks for the step 1 spikes. Every check reads shapes once into
# locals (see FreeCAD-PushPull notes on chained obj.Shape access).

import functools

import FreeCAD as App

import mortise_core as mc

print = functools.partial(print, flush=True)

TOL = 1e-3  # mm^3 for volumes, mm for lengths

_failures = []


def check(cond, msg):
    tag = "ok  " if cond else "FAIL"
    print("   [%s] %s" % (tag, msg))
    if not cond:
        _failures.append(msg)
    return cond


def failures():
    return list(_failures)


def recompute(doc, label):
    """Recompute and report DAG trouble: objects still touched or invalid."""
    n = doc.recompute()
    bad = [(o.Name, o.State) for o in doc.Objects
           if "Invalid" in o.State or "Touched" in o.State or "Error" in o.State]
    try:
        cyclic = None
        for o in doc.Objects:
            o.OutListRecursive
    except Exception as e:  # cyclic dependency detected
        cyclic = str(e).strip()
    print("  recompute[%s] -> %s objects, bad=%s, cyclic=%s"
          % (label, n, bad, cyclic))
    return not bad and cyclic is None


def joint_fit(label, tenon_shape, mortise_shape, mortise_geom, jg,
              expect_formula=True):
    """tenon_shape / mortise_shape: final shapes of the two members.
    mortise_geom: MemberGeom of the mortise member (for its uncut box).
    jg: JointGeom computed independently from current parameters."""
    print("  fit[%s]" % label)
    base_m = mc.member_box(mortise_geom)
    ok = check(tenon_shape.isValid() and mortise_shape.isValid(),
               "both final shapes valid")
    ok &= check(len(tenon_shape.Solids) == 1 and len(mortise_shape.Solids) == 1,
                "one solid each (tenon %d, mortise %d)"
                % (len(tenon_shape.Solids), len(mortise_shape.Solids)))
    inter = tenon_shape.common(mortise_shape).Volume
    ok &= check(inter < TOL, "no interference between final shapes (%.6f)" % inter)
    void = base_m.Volume - mortise_shape.Volume
    inside = tenon_shape.common(base_m).Volume
    gap = base_m.cut(mortise_shape).cut(tenon_shape).Volume
    ok &= check(abs(void - inside) < TOL,
                "mortise void %.3f == tenon volume inside post box %.3f"
                % (void, inside))
    ok &= check(gap < TOL, "void fully filled by tenon (leftover %.6f)" % gap)
    if expect_formula:
        ok &= check(abs(void - jg.expected_volume) < TOL,
                    "void == T*W*L = %.3f*%.3f*%.3f = %.3f"
                    % (jg.thickness, jg.tenon_width, jg.tenon_length,
                       jg.expected_volume))
    # joint follows the axes: tenon centroid on the tenon member axis line
    c = tenon_shape.common(base_m)
    if c.Volume > TOL:
        cen = c.Solids[0].CenterOfMass if c.Solids else c.CenterOfMass
        ok &= check(cen.distanceToLine(jg.shoulder_point, jg.tenon_dir) < 1e-6,
                    "tenon centroid lies on tenon member axis")
    return ok
