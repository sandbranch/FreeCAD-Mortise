"""Two Japanese end joints (tsugite) that splice collinear members of the
same section: the lapped gooseneck (kama tsugi) and the pinned, rabbetted
oblique scarf (okkake daisen tsugi).

Source: Yasuo Nakahara, Japanese Joinery, in Sato and Nakahara, The
Complete Japanese Joinery (Hartley & Marks 1995), pp176-178, figures read
at 300 dpi and measured against their own 120 mm scale. Printed pages.

Kama tsugi (p176). Seen from the top: the male piece ends in a gooseneck,
a neck (30 mm wide in 120 mm timber) and a head that flares 7.5 mm each
side where it meets the neck and narrows back to 30 mm at its tip; the
female piece has the same shape cut from its end. The lap is at mid
depth: the gooseneck is the male's upper half and lies on the female's
lower half, which also runs on 15 mm (the koshikake) under the male's
shoulder. Neck and head are each half the gooseneck's length (120, 150
or 180 mm). Seen from the side the head's back face leans 1/10 of the
cut-out's depth, so dropping the male in draws the joint tight.

Tile: frame (C, d, k, w): C on the shoulder line, d from the male towards
the female, k the drop direction (the member's z for ScarfPlane =
Height), w across. The male keeps its body up to the shoulder plane and
adds the neck and head (two convex hexahedra over the upper half); the
seat box under its shoulder is cut from it and added to the female.

Okkake daisen tsugi (p178). Seen from the top the two pieces meet on two
parallel sloping faces with a step in the middle, each tip ending in a
small square tongue housed past the other piece's shoulder; the male is
slid in from the top and two square pins are driven through the width at
a quarter of the length from each end. Length 3 to 3.5 times the width;
the step leans 1/20 to 1/10 of the depth. As drawn, each sloping face
falls by half the step over half the length, so the split crosses the
centre line at both shoulders and the two pieces are point-symmetric
(the book: identical but opposite).

Tile: frame (C, d, s, k): C the splice centre, d along the axis, s across
the face the splice is seen on, k the slide direction. Each piece adds two
convex hexahedra (one each side of the leaning step) and its tip tongue,
and loses the partner's tongue past its shoulder.
"""

from .. import core, traditions
from .base import JointResult, JointType, auto
from .scarf import _match

TOOL = 1.0


def _ends(a, b, conn, offset):
    if conn.kind != core.COLLINEAR:
        raise ValueError("a Japanese splice joins two collinear members end to end "
                         "(these are %s)" % core.KIND_LABELS[conn.kind])
    _match(a, b)
    d = a.x if conn.a_end else -a.x
    face_a = a.start + a.x * (a.length if conn.a_end else 0.0)
    face_b = b.end if conn.b_end else b.start
    c = (face_a + face_b) / 2 + d * float(offset)
    far_a = a.start + a.x * (0.0 if conn.a_end else a.length)
    far_b = b.start if conn.b_end else b.end
    return d, c, far_a, far_b


def _axes(a, p):
    """(k, h, w, wv): the drop / slide direction and the depth along it,
    the width across and its direction."""
    if p["ScarfPlane"] == "Width":
        return a.y, a.width, a.height, a.z
    return a.z, a.height, a.width, a.y


def _hexa(f, bottom, top):
    """Hexa from two quadrilaterals (each four (x, s, z) points, cyclic)."""
    return core.Hexa(tuple(f.pt(*q) for q in bottom) + tuple(f.pt(*q) for q in top))


class KamaTsugi(JointType):
    NAME = "KamaTsugi"
    LABEL = "Kama tsugi (lapped gooseneck)"
    KINDS = (core.COLLINEAR,)
    ROLES = ("male (gooseneck)", "female")
    USES = ("Tradition", "ScarfLength", "NeckWidth", "HeadFlare", "SeatLength", "HeadTaper",
            "ScarfOffset", "ScarfPlane", "ScarfFlip")

    def layout(self, a, b, p, conn):
        d, c, far_a, far_b = _ends(a, b, conn, p["ScarfOffset"])
        trad = traditions.of(p)
        k, h, w, wv = _axes(a, p)
        if p["ScarfFlip"]:
            k = -k
        G = auto(p["ScarfLength"], trad.get("kama_length", width=w, depth=h))
        nw = auto(p["NeckWidth"], trad.get("kama_neck", width=w))
        fl = auto(p["HeadFlare"], trad.get("kama_flare", width=w))
        seat = auto(p["SeatLength"], trad.get("kama_seat", width=w))
        tp = auto(p["HeadTaper"], trad.get("kama_taper", depth=h / 2))
        hb = nw + 2 * fl
        Ln = G / 2
        if hb >= w - core.TOL:
            raise ValueError("a gooseneck head %.1f mm wide does not fit a %.1f mm wide "
                             "member" % (hb, w))
        if G <= core.TOL or nw <= core.TOL:
            raise ValueError("gooseneck length and neck width must be positive")
        if tp >= Ln - core.TOL or tp >= G - Ln - core.TOL:
            raise ValueError("a head lean of %.1f mm leaves no neck or head in a %.1f mm "
                             "gooseneck" % (tp, G))
        if (c - far_a).dot(d) - seat < core.TOL:
            raise ValueError("the seat (%.1f mm) swallows the whole male member" % seat)
        if (far_b - c).dot(d) - G < core.TOL:
            raise ValueError("the gooseneck (%.1f mm) swallows the whole female member" % G)
        f = core.Frame(c, d, wv, k)    # (x along d, s across, z up)
        H = h / 2

        def back(z):   # x of the head's back face at height z (0 lap, H top)
            return Ln + tp * (1 - z / H)

        def side(x):   # half width of the head at x
            return hb / 2 + (nw / 2 - hb / 2) * (x - Ln) / (G - Ln)

        def neck(z0, z1, x0=0.0):
            return _hexa(f, [(x0, -nw / 2, z0), (back(z0), -nw / 2, z0),
                             (back(z0), nw / 2, z0), (x0, nw / 2, z0)],
                         [(x0, -nw / 2, z1), (back(z1), -nw / 2, z1),
                          (back(z1), nw / 2, z1), (x0, nw / 2, z1)])

        def head(z0, z1):
            def q(z):
                xb = back(z)
                return [(xb, -side(xb), z), (G, -nw / 2, z), (G, nw / 2, z),
                        (xb, side(xb), z)]
            return _hexa(f, q(z0), q(z1))

        tongue = [neck(0.0, H), head(0.0, H)]
        tools = [neck(0.0, H + TOOL, -TOOL), head(0.0, H + TOOL)]
        seat_box = f.box(-seat, 0.0, -w / 2, w / 2, -H, 0.0)
        seat_tool = f.box(-seat, TOOL, -w / 2 - TOOL, w / 2 + TOOL, -H - TOOL, 0.0)
        plane = core.Plane(c, d)
        ca = core.MemberCut(end=conn.a_end, end_plane=plane, adds=list(tongue),
                            subs=[seat_tool], regions=[seat_box], intrusions=[seat_box],
                            add_noun="gooseneck", cut_noun="seat")
        cb = core.MemberCut(end=conn.b_end, end_plane=plane, adds=[seat_box],
                            subs=tools, regions=list(tongue), intrusions=list(tongue),
                            add_noun="seat", cut_noun="gooseneck mortise")
        vol_tongue = sum(s.volume() for s in tongue)
        summary = ("Kama tsugi: gooseneck %.1f mm long (neck %.1f wide, head %.1f to "
                   "%.1f), lapped at mid depth on a %.1f mm seat, head leaning %.1f mm; "
                   "the male drops in from %s" % (G, nw, hb, nw, seat, tp,
                                                  "below" if p["ScarfFlip"] else "above"))
        return JointResult(self.NAME, conn.kind, (ca, cb), display=tongue + [seat_box],
                           summary=summary,
                           expected={"tongue": vol_tongue, "seat": seat * w * H,
                                     "length": G, "neck": nw, "head": hb, "lean": tp},
                           detail={"frame": f, "centre": c, "length": G})


class OkkakeDaisen(JointType):
    NAME = "OkkakeDaisen"
    LABEL = "Okkake daisen tsugi (pinned oblique scarf)"
    KINDS = (core.COLLINEAR,)
    ROLES = ("female (slid onto)", "male (slid in from the top)")
    USES = ("Tradition", "ScarfLength", "SpliceStep", "TipTongue", "HeadTaper", "Pins",
            "PinSize", "ScarfOffset", "ScarfPlane", "ScarfFlip")

    def layout(self, a, b, p, conn):
        d, c, far_a, far_b = _ends(a, b, conn, p["ScarfOffset"])
        trad = traditions.of(p)
        k, h, w, wv = _axes(a, p)
        if p["ScarfFlip"]:
            wv = -wv
        L = auto(p["ScarfLength"], trad.get("okkake_length", width=w, depth=h))
        e = auto(p["SpliceStep"], trad.get("okkake_step", width=w))
        t = auto(p["TipTongue"], trad.get("okkake_tongue", width=w))
        tp = auto(p["HeadTaper"], trad.get("okkake_taper", depth=h))
        pin = auto(p["PinSize"], trad.get("splice_pin", width=w))
        pins = p["Pins"] != "None"
        if e >= w - core.TOL or t >= w / 2 - core.TOL:
            raise ValueError("a step of %.1f mm or tongues of %.1f mm do not fit a %.1f "
                             "mm wide member" % (e, t, w))
        if L <= 2 * t + tp or L <= core.TOL:
            raise ValueError("a splice of %.1f mm is too short for its tongues and step"
                             % L)
        if (c - far_a).dot(d) - L / 2 - t < core.TOL or (far_b - c).dot(d) - L / 2 - t \
                < core.TOL:
            raise ValueError("the splice (%.1f mm long) swallows a whole member" % L)
        if pins and (L / 4 - pin / 2 <= tp / 2 + core.TOL or pin >= h - core.TOL):
            raise ValueError("%.1f mm pins do not fit beside the step of a %.1f mm splice"
                             % (pin, L))
        f = core.Frame(c, d, wv, k)    # (x along d, s across, z slide)
        H, W, half = h / 2, w / 2, L / 2

        def s1(x):    # first sloping face, x in [-L/2, 0]: 0 at -L/2, -e/2 at 0
            return -(e / 2) * (x + half) / half

        def s2(x):    # second sloping face, x in [0, L/2]: e/2 at 0, 0 at L/2
            return (e / 2) * (1 - x / half)

        def step(z):  # the leaning step: the male's part is narrower at the bottom
            return tp * z / h

        def piece(x0, x1, lo, hi):
            """Hexa between x0 and x1 (numbers or functions of z) from s = lo(x)
            to hi(x) (functions), over the depth."""
            def q(z):
                xa = x0(z) if callable(x0) else x0
                xb = x1(z) if callable(x1) else x1
                return [(xa, lo(xa), z), (xb, lo(xb), z), (xb, hi(xb), z), (xa, hi(xa), z)]
            return _hexa(f, q(-H), q(H))

        def wall(v):
            return lambda x: v
        # first member (a): below the split; second (b): above it
        a1 = piece(-half, step, wall(-W), s1)
        a2 = piece(step, half, wall(-W), s2)
        b1 = piece(-half, step, s1, wall(W))
        b2 = piece(step, half, s2, wall(W))
        ta = f.box(half, half + t, -t, 0.0, -H, H)
        tb = f.box(-half - t, -half, 0.0, t, -H, H)
        tool_ta = f.box(half - TOOL, half + t, -t, 0.0, -H - TOOL, H + TOOL)
        tool_tb = f.box(-half - t, -half + TOOL, 0.0, t, -H - TOOL, H + TOOL)
        ca = core.MemberCut(end=conn.a_end, end_plane=core.Plane(c - d * half, d),
                            adds=[a1, a2, ta], subs=[tool_tb], regions=[tb],
                            intrusions=[tb], add_noun="scarf", cut_noun="tongue housing")
        cb = core.MemberCut(end=conn.b_end, end_plane=core.Plane(c + d * half, d),
                            adds=[b1, b2, tb], subs=[tool_ta], regions=[ta],
                            intrusions=[ta], add_noun="scarf", cut_noun="tongue housing")
        loose = []
        if pins:
            for x in (-L / 4, L / 4):
                tool = f.box(x - pin / 2, x + pin / 2, -W - TOOL, W + TOOL, -pin / 2,
                             pin / 2)
                box = f.box(x - pin / 2, x + pin / 2, -W, W, -pin / 2, pin / 2)
                loose.append(core.SquarePin(box.vertices, size=pin, length=w))
                ca.subs.append(tool)
                cb.subs.append(tool)
        summary = ("Okkake daisen tsugi %.1f mm long, step %.1f mm leaning %.1f, tongues "
                   "%.1f mm%s; the second member slides in along the member's %s"
                   % (L, e, tp, t, ", two %.0f mm square pins" % pin if pins else "",
                      "width" if p["ScarfPlane"] == "Width" else "height"))
        return JointResult(self.NAME, conn.kind, (ca, cb), loose=loose,
                           display=[a1, a2, ta, b1, b2, tb], summary=summary,
                           expected={"half": w * L * h / 2, "tongue": t * t * h,
                                     "length": L, "pin": pin * pin * w if pins else 0.0,
                                     "pins": 2 if pins else 0},
                           detail={"frame": f, "centre": c, "length": L})
