"""Pure layout of a generated German collar roof (shared by the pure and
the FreeCAD tests): every joint laid out as the FreeCAD layer does and
planned per member."""
from freecad.mortise import frames, german_roofs, joints
from cruck_layout import _num, problems  # noqa: F401  (re-exported)


def lay_out(bays=2, stuhl="Standing", couples=3, wallplates=True, headbraces=True,
            values=None, tradition=None):
    """Returns (frames, {member: [(joint, MemberCut)]}, results, vals)."""
    vals = dict(german_roofs.DEFAULTS)
    vals.update(values or {})
    ms, js, _ = german_roofs.collar_roof(bays, stuhl, couples, wallplates, headbraces,
                                         values)
    F = german_roofs.member_frames(ms, vals)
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
