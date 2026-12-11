"""Pure layout of any frame system recipe (shared by the pure and the
FreeCAD tests): every joint, tying joints included, laid out as the
FreeCAD layer does and planned per member."""
from freecad.mortise import framing, frames, joints, traditions
from cruck_layout import _num, problems  # noqa: F401  (re-exported)

TRADA = traditions.TRADA.name
TYING = (("PostPlate", "post", "plate", {"JointType": "MortiseTenon", "Through": False,
                                          "NotchAround": True,
                                          "TenonAlign": "Mortise member axis"}),
         ("PostTie", "post", "tie", {"JointType": "MortiseTenon", "Through": False,
                                      "TenonFace": "Jowl",
                                      "TenonAlign": "Mortise member axis", "Pegs": 1}),
         ("TiePlate", "tie", "plate", {"JointType": "Cog"}))


def lay_out(recipe, values=None, default=TRADA):
    """Returns (frames, {member: [(joint, MemberCut)]}, results, vals).
    Joints without a tradition (the box frame's) take ``default``, as a
    document whose default tradition is TRADA."""
    vals = framing.defaults(recipe)
    framing._load()
    vals.update(framing.FAMILIES[recipe.family].prepare(recipe, values))
    ms, js, ts = framing.build(recipe, values)
    F = framing.member_frames(ms, vals)
    cuts = {n: [] for n in F}
    results = {}

    def one(name, a, b, params):
        pr = {k: frames.evaluate(v, vals) if isinstance(v, str) and frames.SHEET in v
              else (float(v) if isinstance(v, str) and _num(v) else v)
              for k, v in params.items()}
        jt = pr.pop("JointType")
        trad = pr.pop("Tradition", None) or default
        try:
            r = joints.layout_members(jt, F[a], F[b], Tradition=trad, **pr)
        except ValueError as e:
            raise ValueError("%s (%s, %s -> %s): %s" % (name, jt, a, b, e)) from None
        cuts[a].append((name, r.cuts[0]))
        cuts[b].append((name, r.cuts[1]))
        results[name] = r

    for j in js:
        one(j.name, j.a, j.b, j.params)
    for t in ts:
        role = {"post": t.post, "plate": t.plate, "tie": t.tie}
        for suffix, a, b, params in TYING:
            one(t.name + suffix, role[a], role[b],
                dict(params, Tradition=t.tradition) if t.tradition else params)
    return F, cuts, results, vals
