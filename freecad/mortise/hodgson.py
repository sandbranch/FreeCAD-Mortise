"""Roof form and truss sizes by span, after Fred T. Hodgson, Light and
Heavy Timber Framing Made Easy (1909; PDF = printed + 6), "general rules
governing timber roof framing", pp251-256 (pure Python, no FreeCAD import).

Rule 8 (p252): forms by span: couple up to 11 ft, couple close to 14 ft,
collar to 17 ft, king post to 30 ft, queen post to 46 ft, queen and
princess posts to 75 ft. Rule 13 (pp252-253): a king post truss is
span / 5 inches thick (span in feet); tie beam 9 in. and principal rafter
5 in. deep at 20 ft span, 1 in. more each for every further 5 ft; king
post and struts square. Rule 14 (p253): a queen post truss is span / 8
inches thick, odd parts rounded up for tiles and down for slates; tie beam
11 in. and principal 6 in. deep at 32 ft, 1 in. more each per 5 ft; queens
and struts square. Rule 27 (p255): queen posts generally a third of the
span from the wall when there are no rooms in the roof. Rules 29-30 (p256):
no compression part longer than twenty times its smallest dimension;
supports on the principal at most 8 ft apart, on the tie at most 15 ft.

``roof_for_span(span, covering, values)`` turns these into the box frame
generator's roof choice (``frames.ROOFS``) and parameter values. Chosen
readings: "span" is the box frame's Span (post centres); "1 in. per 5 ft"
is applied in proportion (2 ft more span, 0.4 in. more depth); the king
post's size across the span is the principal's width, so "square" makes
both the thickness; the couple, couple close and collar forms all map to
the generator's coupled rafter roof, which always has collars. Hodgson's
trusses are of white or red pine with iron straps and bolts (rule 9); the
box frame's joints stay as they are (TRADA, pegged). Not built: queen and
princess posts, the tie beam's camber (1/2 in. in 10 ft, rule 9).
"""

import math

FT = 304.8
IN = 25.4
AUTO = "By span (Hodgson)"

# rule 8: (largest span in ft, Hodgson's form, the generator's roof)
FORMS = (
    (11.0, "couple", "Coupled rafters"),
    (14.0, "couple close", "Coupled rafters"),
    (17.0, "collar", "Coupled rafters"),
    (30.0, "king post", "King post trusses"),
    (46.0, "queen post", "Queen post trusses"),
    (75.0, "queen and princess posts", None),
)
COVERINGS = ("tiles", "slates")


def form_for_span(span):
    """(Hodgson's form, the box frame roof) for a span in mm (rule 8)."""
    ft = span / FT
    for top, name, roof in FORMS:
        if ft <= top + 1e-9:
            if roof is None:
                raise ValueError("a %.1f ft span takes queen and princess posts "
                                 "(Hodgson p252, rule 8), which are not built" % ft)
            return name, roof
    raise ValueError("a %.1f ft span is past Hodgson's forms (75 ft); compound roofs "
                     "are needed (p256, rule 32)" % ft)


def king_sizes(span):
    """Rule 13: king post truss members in mm for a span in mm."""
    ft = span / FT
    t = ft / 5.0 * IN
    more = (ft - 20.0) / 5.0 * IN
    return {"TieWidth": t, "TieHeight": 9 * IN + more,
            "PrincipalWidth": t, "PrincipalDepth": 5 * IN + more,
            "KingPostWidth": t, "StrutWidth": t, "StrutDepth": t}


def queen_sizes(span, covering="tiles"):
    """Rule 14: queen post truss members in mm for a span in mm."""
    if covering not in COVERINGS:
        raise ValueError("covering must be one of %s" % ", ".join(COVERINGS))
    ft = span / FT
    q = ft / 8.0
    if abs(q - round(q)) > 1e-9:
        q = math.ceil(q) if covering == "tiles" else math.floor(q)
    t = q * IN
    more = (ft - 32.0) / 5.0 * IN
    return {"TieWidth": t, "TieHeight": 11 * IN + more,
            "PrincipalWidth": t, "PrincipalDepth": 6 * IN + more,
            "KingPostWidth": t, "StrutWidth": t, "StrutDepth": t}


def queen_purlin_level(values):
    """PurlinLevel that puts the queen posts a third of the span from the
    post lines (rule 27): the generator stands each queen post under the
    principal's purlin point, so this is found by bisection on the pure
    layout."""
    from . import frames
    target = values["Span"] / 3.0

    def queen_x(level):
        v = dict(values)
        v["PurlinLevel"] = level
        ms, _js, _ts = frames.box_frame(1, "None", False, "Queen post trusses", v)
        f = frames.member_frames(ms, v)
        q = [m for m in ms if m.role == "queenpost"]
        return min(abs(f[m.name].start.y) for m in q)

    lo, hi = 0.2, 0.95
    f_lo = queen_x(lo) - target
    if not f_lo * (queen_x(hi) - target) < 0:
        raise ValueError("no purlin level puts the queen posts a third of the span in")
    while hi - lo > 1e-9:
        mid = (lo + hi) / 2
        f_mid = queen_x(mid) - target
        if f_lo * f_mid <= 0:
            hi = mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def roof_for_span(span, covering="tiles", values=None):
    """(roof, sizes, notes): the box frame roof and the parameter values
    Hodgson gives for this span (mm). ``values`` the frame's other values,
    for the queen post position."""
    from . import frames
    name, roof = form_for_span(span)
    notes = ["Hodgson p252 rule 8: a %.1f ft span takes a %s roof" % (span / FT, name)]
    sizes = {}
    if roof == "King post trusses":
        sizes = king_sizes(span)
        notes.append("rule 13: truss %.2f in. thick, tie %.2f in., principal %.2f in. "
                     "deep, king post and struts square"
                     % (sizes["TieWidth"] / IN, sizes["TieHeight"] / IN,
                        sizes["PrincipalDepth"] / IN))
    elif roof == "Queen post trusses":
        sizes = queen_sizes(span, covering)
        v = dict(frames.DEFAULTS)
        v.update(values or {})
        v.update(sizes)
        v["Span"] = span
        sizes["PurlinLevel"] = queen_purlin_level(v)
        notes.append("rule 14: truss %d in. thick (%s), tie %.2f in., principal %.2f "
                     "in. deep, queens and struts square; rule 27: queens a third of "
                     "the span in" % (round(sizes["TieWidth"] / IN), covering,
                                      sizes["TieHeight"] / IN,
                                      sizes["PrincipalDepth"] / IN))
    return roof, sizes, notes


__all__ = ["AUTO", "FORMS", "COVERINGS", "form_for_span", "king_sizes", "queen_sizes",
           "queen_purlin_level", "roof_for_span"]
