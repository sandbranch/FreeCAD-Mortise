"""Pure layout of a generated reciprocal frame roof (shared by the pure and the
FreeCAD tests): every joint laid out and planned per member."""
from freecad.mortise import reciprocal, frames, joints
from cruck_layout import _num, problems  # noqa: F401  (re-exported)


def lay_out(values=None, tradition=None, **kw):
    """Returns (frames, {member: [(joint, MemberCut)]}, results, vals)."""
    vals = dict(reciprocal.DEFAULTS)
    vals.update(values or {})
    ms, js, _ = reciprocal.reciprocal_roof(values=values, **kw)
    F = reciprocal.member_frames(ms, vals)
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
