"""Pure layout of a generated cruck frame (shared by the pure and the
FreeCAD tests): every joint laid out as the FreeCAD layer does (bent
members straightened by core.joint_frames) and planned per member."""
from freecad.mortise import core, crucks, frames, joints, traditions

TRADA = traditions.TRADA.name


def lay_out(bays=1, cruck="Full", apex="Crossed", plates="Tie ends", braces="Straight",
            roof="Common rafters", values=None, sills=True, tradition=None, arch="None"):
    """Returns (frames, {member: [(joint, MemberCut)]}, results, vals)."""
    vals = crucks.values_for(cruck, values)
    ms, js, _ = crucks.cruck_frame(bays, cruck, apex, plates, braces, roof, values, sills,
                                   arch)
    F = crucks.member_frames(ms, vals)
    cuts = {n: [] for n in F}
    results = {}
    for j in js:
        pr = {k: frames.evaluate(v, vals) if isinstance(v, str) and frames.SHEET in v
              else (float(v) if isinstance(v, str) and _num(v) else v)
              for k, v in j.params.items()}
        jt = pr.pop("JointType")
        trad = tradition or pr.pop("Tradition")
        pr.pop("Tradition", None)
        try:
            r = joints.layout_members(jt, F[j.a], F[j.b], Tradition=trad, **pr)
        except ValueError as e:
            raise ValueError("%s (%s, %s -> %s): %s" % (j.name, jt, j.a, j.b, e)) from None
        cuts[j.a].append((j.name, r.cuts[0]))
        cuts[j.b].append((j.name, r.cuts[1]))
        results[j.name] = r
    return F, cuts, results, vals


def _num(v):
    try:
        float(v)
        return True
    except ValueError:
        return False


def problems(F, cuts, results):
    """[(where, message)] for every plan error, conflict and joint warning."""
    out = []
    for n, items in cuts.items():
        errs, warns = _plan(F[n], items)
        out += [(n, e) for e in errs] + [(n, w) for w in warns]
    for name, r in results.items():
        out += [(name, w) for w in r.warnings]
    return out


def _plan(f, items):
    res = core.plan_cuts(f, items)
    return res.errors, res.warnings
