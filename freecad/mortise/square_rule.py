"""American square rule frame generator (pure Python, no FreeCAD import):
Will Beemer's 12 x 16 ft core frame (Learn to Timber Frame, Storey 2016,
ch. 6; printed pages, PDF page = printed + 1), itself Jack Sobon's garden
shed from Timber Frame Construction with other sizes (p81). Sources and
what is chosen: docs/american-sources.md.

``core_frame(bays, values)`` returns members and joints like
``wagoya.wagoya_frame``: every coordinate and size an expression in the
parameters (``PARAMS``), bound to the FrameParams sheet by
``features.make_square_rule_frame``, so the frame stays parametric.

Layout (plan p84, sections pp85-87): x runs along the building from the
north end (Bent 1) to the south end, y across it from the west wall, z up
from the sill top (the floor). Outside faces flush: the long sills, posts,
plates, girts and braces of each long wall share its outside face; the
ties, braces, girts and door posts of each bent share the bent's outside
face (Bent 2 its north face, the book's reference face, p84). The end
bents stand at the frame's ends, the inner ones on the bay lines (Bent 2
nominally centred, p89).

Joints (every one recording the American tradition, ``TRADITION``):
- short sills tenoned into the long sills at the corners: 5 in. tenon
  (4 7/8 actual) 1 1/2 in. thick laid flat, centred in depth under the
  post's 2 in. stub tenon (chosen: p94 lowers it 1 in. only for 4 in. post
  feet), 2 in. of relish at the sill end, housed 1/2 in., one 1 in. pin
  (pp89-90, p94, p80);
- posts: 2 in. stub tenons (1 7/8 actual) into the sills, unpinned, 1 1/2
  in. off the outside face, 2 in. of relish at the corners; 4 in. tenons
  (3 7/8) up into the plates, one 3/4 in. pin 1 1/2 in. off the shoulder,
  drawbored (p94);
- tie beams: wedged half dovetails through the posts (pp97-104, p115), 10
  1/2 in. under the plates (p116);
- braces: 30 in. legs (p108), housed 1/2 in., 3 in. tenons (2 7/8)
  barefaced on the brace's inside face, one pin each end (pp95-96, 109);
- girts: 4 x 5, barefaced 3 in. tenons into the posts, housed 1/2 in.,
  reduced to 4 1/2 in. high at the tenon; into the door posts 1 1/2 in.
  off the outside face (pp105-107); long wall girts higher than the bent
  girts so their tenons do not meet in a corner post (p104);
- door posts (south bent): stub tenon into the short sill, barefaced
  tenon into the tie, housed (p114);
- joists at 32 in.: drop-in pockets, the one on a bent line a housed
  soffit tenon (tenon flush with the reduced end's underside, 1 in. pin)
  that ties the sills (pp89-92);
- rafters at 2 ft 8 in.: step lap seat on the plate, the top flush with
  the plate's outside edge (pp118-122), tongue and fork at the peak with a
  pin (pp123-124); 1 ft 6 in. tail (p124); collars between the gable pairs
  laid out like braces, 5 ft down the rafter (pp112-113, p125).

Not built: the floor boards, the reductions to the perfect timber within
(members here are exact), the curve of the joists' and rafters' return to
full depth (drawn straight), the variations of ch. 7.
"""

import math

from . import core, frames, traditions
from .frames import JointDef, MemberDef, _mul, _sum, p
from .joints.half_lap import _depth_axis

TRADITION = traditions.AMERICAN.name
IN = core.INCH

PARAMS = (
    ("BayLength", 96 * IN, "bent spacing along the building (p84: 16 ft in two bays; the "
                           "inner bents on the bay lines)"),
    ("Width", 144 * IN, "outside to outside across the building (p84: 12 ft)"),
    ("SillWidth", 8 * IN, "sill section, square (p88: 8 x 8)"),
    ("PostSize", 7 * IN, "post section (p88: 7 x 7)"),
    ("PlateHeight", 112 * IN, "sill top (floor) to plate top (p85: 9 ft 4 in.)"),
    ("PlateWidth", 7 * IN, "plate width (p88: 7 x 8)"),
    ("PlateDepth", 8 * IN, "plate depth"),
    ("PlateOverhang", 12 * IN, "plate past the end bents' outside faces (p117: 1 ft)"),
    ("TieHeight", 94 * IN, "sill top to tie beam top (p86: 7 ft 10 in.; 10 1/2 in. under "
                           "the plate, p116)"),
    ("TieWidth", 7 * IN, "tie beam width (p88: 7 x 8)"),
    ("TieDepth", 8 * IN, "tie beam depth"),
    ("BraceWidth", 3 * IN, "brace thickness (p88: 3 x 5)"),
    ("BraceDepth", 5 * IN, "brace depth"),
    ("BraceLeg", 30 * IN, "brace leg along each timber to the brace's outer edge (p108: "
                          "30 in. braces)"),
    ("BraceTenon", 2.875 * IN, "brace, girt, collar and door post head tenon length "
                               "(p80: 3 in., cut 1/8 under)"),
    ("Housing", 0.5 * IN, "housing of braces, girts, door posts and sill tenons (p95, "
                          "p106: 1/2 in.)"),
    ("GirtWidth", 4 * IN, "girt thickness (p88: 4 x 5)"),
    ("GirtDepth", 5 * IN, "girt depth"),
    ("GirtTenonWidth", 4.5 * IN, "girt height at the tenon (p106: reduced to 4 1/2 in.)"),
    ("WallGirtTop", 40.5 * IN, "sill top to the long wall girts' top (p85: 3 ft 4 1/2 in.)"),
    ("BentGirtTop", 36 * IN, "sill top to the bent girts' top (p86: 3 ft)"),
    ("DoorPostWidth", 5 * IN, "door post width along the bent (p88: 4 x 5, p114)"),
    ("DoorPostThickness", 4 * IN, "door post thickness"),
    ("DoorSide", 51 * IN, "outside of the frame to the inside of the door opening (p84, "
                          "p105: 4 ft 3 in.)"),
    ("JoistWidth", 5 * IN, "joist width (p88: 5 x 7)"),
    ("JoistDepth", 7 * IN, "joist depth"),
    ("JoistSpacing", 32 * IN, "joist spacing (p89: 32 in. on centre); rounded so the joists "
                              "share the length evenly"),
    ("RafterWidth", 5 * IN, "rafter section, square (p88: 5 x 5)"),
    ("RafterSpacing", 32 * IN, "rafter spacing between the end bents (p118: 16 ft in six "
                               "spaces, 2 ft 8 in.)"),
    ("Pitch", 12.0, "roof pitch, rise per 12 run (p86: 12 in 12)"),
    ("RafterTail", 18 * IN, "rafter tail past the plate's outside edge, along the top "
                            "(p124: 1 ft 6 in.)"),
    ("CollarDrop", 60 * IN, "collar's upper edge: this far down the rafter top from the "
                            "peak, squared down to the rafter's underside (p112: 5 ft)"),
    ("CollarWidth", 3 * IN, "collar thickness (p88: 3 x 5)"),
    ("CollarDepth", 5 * IN, "collar depth"),
    ("StubTenon", 1.875 * IN, "post foot stub tenon length (p80: 2 in. nominal, 1 7/8 "
                              "actual)"),
    ("PostTenon", 3.875 * IN, "post top tenon length (p80: 4 in. nominal)"),
    ("SillTenon", 4.875 * IN, "sill and centre joist tenon length (p90: 5 in. nominal)"),
    ("SillTenonDrop", 0.0, "sill tenon centre below the sill's mid depth (centred: chosen; "
                           "p94 lowers it 1 in. when the post feet get 4 in. pinned tenons "
                           "for an open frame)"),
    ("Relish", 2 * IN, "relish at sill ends (p78, p89: 2 in.)"),
    ("Pin", 0.75 * IN, "pin diameter (p80: 3/4 in. in 1 1/2 in. tenons)"),
    ("BigPin", 1 * IN, "pin in the sill and centre joist tenons (p80: 1 in.)"),
)
DEFAULTS = {k: v for k, v, _ in PARAMS}


def evaluate(expr, values=None):
    vals = dict(DEFAULTS)
    vals.update(values or {})
    return frames.evaluate(expr, vals)


def counts(values=None, bays=2):
    """(joist spacings, rafter spacings between the end bents): the
    topology, fixed when the frame is generated."""
    v = dict(DEFAULTS)
    v.update(values or {})
    L = int(bays) * v["BayLength"]
    return (max(2, int(round(L / v["JoistSpacing"]))),
            max(1, int(round(L / v["RafterSpacing"]))))


def _tf(frame, mx):
    """The frame a mortise and tenon with TenonAlign "Mortise member axis"
    lays its tenon out in (core.joint_layout): turned when the member's y
    runs more along the mortise member's axis mx than its z. mx None: the
    member's own frame (TenonAlign "Member")."""
    if mx is not None and abs(frame.y.dot(mx)) > abs(frame.z.dot(mx)) + 1e-9:
        return frame.turned()
    return frame


def _face(frame, outward, mx=None):
    """"+y face" or "-y face": the tenon member's face (in the frame the
    mortise and tenon lays the tenon out in) that looks along ``outward``."""
    return "+y face" if _tf(frame, mx).y.dot(outward) > 0 else "-y face"


def _along(frame, v, mx=None):
    """Sign of the tenon frame's y along v."""
    return 1.0 if _tf(frame, mx).y.dot(v) > 0 else -1.0


def _thick_axis(frame, normal):
    """The member's section axis across the plane with this normal (the
    axis a brace's ThicknessOffset runs along)."""
    return frame.y if abs(frame.y.dot(normal)) >= abs(frame.z.dot(normal)) else frame.z


def core_frame(bays=2, values=None):
    """Members and joints of Beemer's core frame (see module doc), ``bays``
    bays along the building. Returns (members, joints, [])."""
    bays = int(bays)
    if bays < 1:
        raise ValueError("a frame needs at least one bay")
    vals = dict(DEFAULTS)
    vals.update(values or {})
    _check(vals, bays)
    n_joist, n_raft = counts(vals, bays)
    members, joints = [], []
    B, W = p("BayLength"), p("Width")
    L = _mul(bays, B)
    r = "(%s / 12)" % p("Pitch")
    k = "sqrt(1 + %s * %s)" % (r, r)
    S, P = p("SillWidth"), p("PostSize")
    X, Y, Z = core.Vec(1, 0, 0), core.Vec(0, 1, 0), core.Vec(0, 0, 1)

    def half(e):
        return "(%s) / 2" % e

    def sides():
        # (name, y of the outside face line, y of a point d in from it,
        # outward unit vector)
        return (("W", lambda d: d, -Y), ("E", lambda d: _sum(W, "-(%s)" % d), Y))

    # bents: x of the post centre lines; the outside of each bent looks
    # north (-x) except the south end bent
    bent_x = [half(P)] + [_mul(i, B) for i in range(1, bays)] + [_sum(L, "-" + half(P))]
    bent_out = [-X] * bays + [X]

    def bent_face(i, d):
        """x of a member whose outside face is flush with bent i's outside,
        centre d in from it."""
        x0 = _sum(bent_x[i], "-" + half(P)) if i < bays else _sum(bent_x[i], half(P))
        return _sum(x0, d) if i < bays else _sum(x0, "-(%s)" % d)

    # ---- sills
    z_sill = "-" + half(S)
    for sn, yy, out in sides():
        members.append(MemberDef("LongSill" + sn, ("0", yy(half(S)), z_sill),
                                 (L, yy(half(S)), z_sill), S, S, role="sill"))
    for e, x in (("N", half(S)), ("S", _sum(L, "-" + half(S)))):
        members.append(MemberDef("ShortSill" + e, (x, half(S), z_sill),
                                 (x, _sum(W, "-" + half(S)), z_sill), S, S, role="sill"))

    # ---- posts, plates, ties
    z_pb = _sum(p("PlateHeight"), "-" + p("PlateDepth"))           # plate underside
    for sn, yy, out in sides():
        z_pl = _sum(p("PlateHeight"), "-" + half(p("PlateDepth")))
        members.append(MemberDef("Plate" + sn, ("-" + p("PlateOverhang"),
                                                yy(half(p("PlateWidth"))), z_pl),
                                 (_sum(L, p("PlateOverhang")), yy(half(p("PlateWidth"))),
                                  z_pl), p("PlateWidth"), p("PlateDepth"), role="plate"))
        for i in range(bays + 1):
            members.append(MemberDef("Post%d%s" % (i + 1, sn), (bent_x[i], yy(half(P)), "0"),
                                     (bent_x[i], yy(half(P)), z_pb), P, P, role="post"))
    z_tie = _sum(p("TieHeight"), "-" + half(p("TieDepth")))
    for i in range(bays + 1):
        x = bent_face(i, half(p("TieWidth")))
        members.append(MemberDef("Tie%d" % (i + 1), (x, half(P), z_tie),
                                 (x, _sum(W, "-" + half(P)), z_tie), p("TieWidth"),
                                 p("TieDepth"), role="tie"))
    # ---- girts
    gz_wall = _sum(p("WallGirtTop"), "-" + half(p("GirtDepth")))
    gz_bent = _sum(p("BentGirtTop"), "-" + half(p("GirtDepth")))
    for sn, yy, out in sides():
        for i in range(bays):
            members.append(MemberDef("Girt%s%d" % (sn, i + 1),
                                     (bent_x[i], yy(half(p("GirtWidth"))), gz_wall),
                                     (bent_x[i + 1], yy(half(p("GirtWidth"))), gz_wall),
                                     p("GirtWidth"), p("GirtDepth"), role="girt"))
    xg = bent_face(0, half(p("GirtWidth")))
    members.append(MemberDef("Girt1", (xg, half(P), gz_bent), (xg, _sum(W, "-" + half(P)),
                                                                 gz_bent),
                             p("GirtWidth"), p("GirtDepth"), role="girt"))
    # door posts and their girts in the south end bent
    nb = bays
    xd = bent_face(nb, half(p("DoorPostThickness")))
    xdg = bent_face(nb, half(p("GirtWidth")))
    z_tb = _sum(p("TieHeight"), "-" + p("TieDepth"))                   # tie underside
    door = []
    for sn, yy, out in sides():
        yd = yy(_sum(p("DoorSide"), "-" + half(p("DoorPostWidth"))))
        nm = "DoorPost" + sn
        door.append(nm)
        members.append(MemberDef(nm, (xd, yd, "0"), (xd, yd, z_tb), p("DoorPostWidth"),
                                 p("DoorPostThickness"), role="doorpost"))
        members.append(MemberDef("DoorGirt" + sn, (xdg, yy(half(P)), gz_bent),
                                 (xdg, yd, gz_bent), p("GirtWidth"), p("GirtDepth"),
                                 role="girt"))
    # ---- joists
    z_j = "-" + half(p("JoistDepth"))
    joist_x = []
    for kk in range(1, n_joist):
        x = "(%d * %s / %d)" % (kk, L, n_joist)
        xv = kk * bays * vals["BayLength"] / n_joist
        tie = any(abs(xv - i * vals["BayLength"]) < 1.0 for i in range(1, bays))
        joist_x.append((x, tie))
        members.append(MemberDef("Joist%d" % kk, (x, half(S), z_j),
                                 (x, _sum(W, "-" + half(S)), z_j), p("JoistWidth"),
                                 p("JoistDepth"), role="joist"))
    # ---- rafters: top through the plate's outside top edge
    rafter_x = [_sum("-" + p("PlateOverhang"), half(p("RafterWidth"))),
                half(p("RafterWidth"))]
    rafter_x += ["(%d * %s / %d)" % (kk, L, n_raft) for kk in range(1, n_raft)]
    rafter_x += [_sum(L, "-" + half(p("RafterWidth"))),
                 _sum(L, p("PlateOverhang"), "-" + half(p("RafterWidth")))]
    D = p("RafterWidth")
    # side W: top line z = PlateHeight + r y, unit up-slope (0, 1, r) / k,
    # normal into the rafter (0, r, -1) / k
    y_tail = "-(%s / %s)" % (p("RafterTail"), k)

    def top(y):
        return _sum(p("PlateHeight"), "%s * (%s)" % (r, y))

    def axis_pt(y, side):
        yy_ = _sum(y, "%s * %s / (2 * %s)" % (r, D, k))
        z_ = _sum(top(y), "-(%s) / (2 * %s)" % (D, k))
        return yy_, z_

    peak_y = half(W)
    # the two axes meet on the centre line
    z_axis_peak = _sum(top(peak_y), "-(%s) * %s / 2" % (D, k))
    gable = (1, len(rafter_x) - 2)
    for kk, x in enumerate(rafter_x):
        names = []
        for sn, yy, out in sides():
            nm = "Rafter%d%s" % (kk + 1, sn)
            names.append(nm)
            ty, tz = axis_pt(y_tail, sn)
            members.append(MemberDef(nm, (x, yy(ty), tz), (x, peak_y, z_axis_peak), D, D,
                                     role="rafter"))
        if kk in gable:
            # collar: its upper edge passes through the control point
            # CollarDrop down the top from the peak, squared in to the
            # housing bottom (D - Housing: 4 1/2 in., p112), so its long
            # points are 6 ft 6 1/2 in. apart at the defaults
            z_ce = _sum(top(peak_y), "-(%s) * %s / %s" % (p("CollarDrop"), r, k),
                        "-(%s - %s) / %s" % (D, p("Housing"), k))
            z_c = _sum(z_ce, "-" + half(p("CollarDepth")))
            # where the collar axis meets the rafter underside
            y_c = "((%s) - (%s) + (%s) * %s) / %s" % (z_c, p("PlateHeight"), D, k, r)
            xc = _sum(x, ("-" if kk == gable[0] else "") + "(%s - %s) / 2"
                      % (p("RafterWidth"), p("CollarWidth")))
            members.append(MemberDef("Collar%d" % (kk + 1), (xc, y_c, z_c),
                                     (xc, _sum(W, "-(%s)" % y_c), z_c), p("CollarWidth"),
                                     p("CollarDepth"), role="collar"))
    # ---- braces: 30 in. legs (p95, p108): the brace's outer edge (its
    # long points) runs from BraceLeg below the corner to BraceLeg out
    # along the other timber, the corner taken on the housing bottoms
    # (the perfect timber within); the axis lies half the brace depth
    # nearer the corner, so it meets the housing planes leg in from it
    H = p("Housing")
    leg = "(%s - %s / 2 * sqrt(2))" % (p("BraceLeg"), p("BraceDepth"))
    for sn, yy, out in sides():
        yb = yy(half(p("BraceWidth")))
        for i in range(bays + 1):
            for dirn in (1, -1):
                if (i == 0 and dirn < 0) or (i == bays and dirn > 0):
                    continue
                face = (_sum(bent_x[i], half(P), "-" + H) if dirn > 0
                        else _sum(bent_x[i], "-" + half(P), H))
                x2 = _sum(face, leg) if dirn > 0 else _sum(face, "-" + leg)
                zc = _sum(z_pb, H)
                members.append(MemberDef("WallBrace%d%s%s" % (i + 1, sn, "S" if dirn > 0
                                                              else "N"),
                                         (face, yb, _sum(zc, "-" + leg)), (x2, yb, zc),
                                         p("BraceWidth"), p("BraceDepth"), role="brace"))
    for i in range(bays + 1):
        xb = bent_face(i, half(p("BraceWidth")))
        zc = _sum(z_tb, H)
        for sn, yy, out in sides():
            face = yy(_sum(P, "-" + H))
            members.append(MemberDef("TieBrace%d%s" % (i + 1, sn),
                                     (xb, face, _sum(zc, "-" + leg)),
                                     (xb, yy(_sum(P, "-" + H, leg)), zc),
                                     p("BraceWidth"), p("BraceDepth"), role="brace"))

    # ------------------------------------------------------------ joints
    fr = member_frames(members, vals)
    T = "%s" % (1.5 * IN)

    def mt(**kw):
        d = {"JointType": "MortiseTenon", "Through": False,
             "MortiseClearance": INCH8, "Pegs": 0}
        d.update(kw)
        return d

    def inward_x(i):
        return -bent_out[i]

    # sills
    for e, sill, end in (("N", "ShortSillN", 0), ("S", "ShortSillS", 1)):
        for sn, yy, out in sides():
            long_ = "LongSill" + sn
            f = fr[sill]
            inx = X if end == 0 else -X
            joints.append(JointDef("Corner%s%s" % (sn, e), sill, long_, mt(
                TenonAlign="Mortise member axis", Thickness=T,
                ThicknessOffset="-%s * %s" % (_along(f, Z, X), p("SillTenonDrop")),
                TenonWidth=_sum(S, "-" + p("Relish")),
                WidthOffset="%s * %s / 2" % (_along_z(f, inx, X), p("Relish")),
                TenonLength=p("SillTenon"), ShoulderDepth=p("Housing"), Pegs=1,
                PegDiameter=p("BigPin"), PegDistance=_sum(p("Housing"), 1.5 * IN))))
    # posts
    for sn, yy, out in sides():
        for i in range(bays + 1):
            post = "Post%d%s" % (i + 1, sn)
            f = fr[post]
            foot = mt(TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                      TenonLength=p("StubTenon"))
            if i in (0, bays):
                inx = inward_x(i)
                foot.update(TenonWidth=_sum(P, "-" + p("Relish")),
                            WidthOffset="%s * %s / 2" % (_along_z(f, inx, X),
                                                         p("Relish")))
            joints.append(JointDef(post + "Foot", post, "LongSill" + sn, foot))
            joints.append(JointDef(post + "Head", post, "Plate" + sn, mt(
                TenonAlign="Mortise member axis", TenonFace=_face(f, out, X),
                TenonLength=p("PostTenon"), Pegs=1, PegDiameter=p("Pin"))))
    for i in range(bays + 1):
        tie = "Tie%d" % (i + 1)
        face = _face(fr[tie], bent_out[i])
        for sn, yy, out in sides():
            joints.append(JointDef("%s%s" % (tie, sn), tie, "Post%d%s" % (i + 1, sn),
                                   {"JointType": "WedgedHalfDovetail", "Pegs": 1,
                                    "TenonFace": face}))
    # braces: barefaced on the brace's inside face, housed both ends
    def brace(nm, a, b, inside, normal, **kw):
        ax = _thick_axis(fr[a], normal)
        off = "%s * (%s - %s) / 2" % (1.0 if ax.dot(inside) > 0 else -1.0,
                                       p("BraceWidth"), T)
        d = {"JointType": "CompoundBrace", "Thickness": T, "ThicknessOffset": off,
             "TenonDepth": p("BraceTenon"), "ShoulderDepth": p("Housing"),
             "MortiseClearance": INCH8, "Pegs": 1, "PegDiameter": p("Pin")}
        d.update(kw)
        joints.append(JointDef(nm, a, b, d))

    for sn, yy, out in sides():
        for i in range(bays + 1):
            for tag in ("S", "N"):
                nm = "WallBrace%d%s%s" % (i + 1, sn, tag)
                if nm not in fr:
                    continue
                brace(nm + "Foot", nm, "Post%d%s" % (i + 1, sn), -out, Y)
                brace(nm + "Head", nm, "Plate" + sn, -out, Y)
    for i in range(bays + 1):
        for sn, yy, out in sides():
            nm = "TieBrace%d%s" % (i + 1, sn)
            brace(nm + "Foot", nm, "Post%d%s" % (i + 1, sn), inward_x(i), X)
            brace(nm + "Head", nm, "Tie%d" % (i + 1), inward_x(i), X)
    # girts: barefaced on the inside face, housed, reduced to 4 1/2 in.
    girt_kw = dict(TenonWidth=p("GirtTenonWidth"),
                   WidthOffset="(%s - %s) / 2" % (p("GirtDepth"), p("GirtTenonWidth")),
                   TenonLength=p("BraceTenon"), ShoulderDepth=p("Housing"), Pegs=1,
                   PegDiameter=p("Pin"), PegDistance=_sum(p("Housing"), 1.5 * IN))

    def girt(nm, a, b, inside, barefaced=True, **kw):
        f = fr[a]
        s = _along(f, inside)
        if barefaced:
            off = "%s * (%s - %s) / 2" % (s, p("GirtWidth"), T)
        else:   # 1 1/2 in. off the outside face
            off = "%s * (%s + %s / 2 - %s / 2)" % (s, 1.5 * IN, T, p("GirtWidth"))
        d = mt(ThicknessOffset=off, **girt_kw)
        d["WidthOffset"] = "%s * %s" % (_along_z(f, Z), girt_kw["WidthOffset"])
        d.update(kw)
        joints.append(JointDef(nm, a, b, d))

    for sn, yy, out in sides():
        for i in range(bays):
            g = "Girt%s%d" % (sn, i + 1)
            girt(g + "N", g, "Post%d%s" % (i + 1, sn), -out)
            girt(g + "S", g, "Post%d%s" % (i + 2, sn), -out)
    for sn, yy, out in sides():
        girt("Girt1" + sn, "Girt1", "Post1" + sn, inward_x(0))
        g = "DoorGirt" + sn
        girt(g + "Post", g, "Post%d%s" % (nb + 1, sn), inward_x(nb))
        girt(g + "Door", g, "DoorPost" + sn, inward_x(nb), barefaced=False)
        dp = "DoorPost" + sn
        f = fr[dp]
        joints.append(JointDef(dp + "Foot", dp, "ShortSillS", mt(
            TenonAlign="Mortise member axis", TenonFace=_face(f, bent_out[nb], Y),
            TenonLength=p("StubTenon"))))
        s = _along(f, inward_x(nb), Y)
        joints.append(JointDef(dp + "Head", dp, "Tie%d" % (nb + 1), mt(
            TenonAlign="Mortise member axis",
            ThicknessOffset="%s * (%s - %s) / 2" % (s, p("DoorPostThickness"), T),
            TenonLength=p("BraceTenon"), ShoulderDepth=p("Housing"), Pegs=1,
            PegDiameter=p("Pin"), PegDistance=_sum(p("Housing"), 1.5 * IN))))
    # joists
    for kk, (x, tie) in enumerate(joist_x, start=1):
        j = "Joist%d" % kk
        for sn, yy, out in sides():
            if tie:
                f = fr[j]
                joints.append(JointDef("%s%s" % (j, sn), j, "LongSill" + sn, mt(
                    TenonAlign="Mortise member axis", Thickness=T,
                    # flush with the underside of the end reduced to the
                    # pocket depth (p90-92): centre 3 3/4 in. under the top
                    ThicknessOffset="%s * (%s / 2 - %s * 4.5 / 7 + %s / 2)" % (
                        _along(f, Z, X), p("JoistDepth"), p("JoistDepth"), T),
                    TenonLength=p("SillTenon"), ShoulderDepth=p("Housing"), Pegs=1,
                    PegDiameter=p("BigPin"), PegDistance=_sum(p("Housing"), 1.5 * IN))))
            else:
                joints.append(JointDef("%s%s" % (j, sn), j, "LongSill" + sn,
                                       {"JointType": "DropInPocket"}))
    # rafters
    for kk in range(len(rafter_x)):
        a, b = "Rafter%dW" % (kk + 1), "Rafter%dE" % (kk + 1)
        for nm, sn in ((a, "W"), (b, "E")):
            joints.append(JointDef(nm + "Seat", nm, "Plate" + sn, {"JointType": "StepLap"}))
        # tongue on the west rafter, 1 1/2 in. off the reference face: the
        # outside face of the end pairs, north for the rest (p123)
        n = fr[a].x.cross(fr[b].x).normalized()
        a_ax = _depth_axis(fr[a], n, "rafter")[0]
        if n.dot(a_ax) < 0:
            n = -n
        ref = X if kk >= len(rafter_x) - 2 else -X
        s = 1.0 if n.dot(ref) > 0 else -1.0
        joints.append(JointDef("Peak%d" % (kk + 1), a, b, {
            "JointType": "TongueFork", "Thickness": T, "Pegs": 1, "PegDiameter": p("Pin"),
            "ThicknessOffset": "%s * (%s / 2 - %s - %s / 2)" % (s, D, 1.5 * IN, T)}))
        if kk in gable:
            c = "Collar%d" % (kk + 1)
            inside = X if kk == gable[0] else -X
            brace(c + "W", c, a, inside, X)
            brace(c + "E", c, b, inside, X)
    for j in joints:
        j.params.setdefault("Tradition", TRADITION)
    return members, joints, []


INCH8 = IN / 8


def _along_z(frame, v, mx=None):
    """Sign of the tenon frame's z along v."""
    return 1.0 if _tf(frame, mx).z.dot(v) > 0 else -1.0


def _check(v, bays):
    """Refuse a frame that cannot be built."""
    if v["Pitch"] <= 0:
        raise ValueError("Pitch must be positive")
    gap = v["PlateHeight"] - v["PlateDepth"] - v["TieHeight"]
    if gap < 0:
        raise ValueError("the tie beam must sit under the plate (TieHeight at most %.0f)"
                         % (v["PlateHeight"] - v["PlateDepth"]))
    if v["WallGirtTop"] - v["GirtTenonWidth"] < v["BentGirtTop"] - 1e-6:
        raise ValueError("the long wall girts' tenons must clear the bent girts' in the "
                         "corner posts: WallGirtTop at least %.1f"
                         % (v["BentGirtTop"] + v["GirtTenonWidth"]))
    if v["DoorSide"] - v["DoorPostWidth"] <= v["PostSize"] + v["BraceLeg"]:
        raise ValueError("the door posts must stand past the tie braces: DoorSide over %.0f"
                         % (v["PostSize"] + v["BraceLeg"] + v["DoorPostWidth"]))
    if 2 * v["DoorSide"] >= v["Width"]:
        raise ValueError("DoorSide leaves no door opening (under half the Width)")


def member_frames(members, values=None):
    """{name: core.MemberFrame} at the given parameter values."""
    vals = dict(DEFAULTS)
    vals.update(values or {})
    out = {}
    for m in members:
        ev = lambda e: frames.evaluate(e, vals)  # noqa: E731
        out[m.name] = core.member_frame(tuple(ev(c) for c in m.start),
                                        tuple(ev(c) for c in m.end),
                                        ev(m.width), ev(m.height), ev(m.roll))
    return out


__all__ = ["PARAMS", "DEFAULTS", "TRADITION", "core_frame", "member_frames", "evaluate",
           "counts"]
