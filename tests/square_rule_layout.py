"""Pure layout of a generated square rule frame (shared by the pure and the
FreeCAD tests): every joint laid out and planned per member."""
from freecad.mortise import frames, joints, square_rule
from cruck_layout import _num, problems  # noqa: F401  (re-exported)


def lay_out(bays=2, values=None, tradition=None):
    """Returns (frames, {member: [(joint, MemberCut)]}, results, vals)."""
    vals = dict(square_rule.DEFAULTS)
    vals.update(values or {})
    ms, js, _ = square_rule.core_frame(bays, values)
    F = square_rule.member_frames(ms, vals)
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
