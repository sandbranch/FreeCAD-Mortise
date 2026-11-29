"""Dimension label placement for shop drawings (pure Python).

The page coordinates here are millimetres on the drawing sheet along one
direction (the timber axis for length dimensions, across it for section
dimensions), already multiplied by the view scale.

Two styles:

``baseline`` (running dimensions from a datum, the default): every feature
is dimensioned from one datum end of the timber, the way the machine data
is written (BTLx gives each processing's StartX from the part's reference
point at its start end, manual 2.3.0 pp5-6) and the way a framer measures
along a timber with a tape hooked on one end, so errors do not add up
along a chain. All the dimension lines share the datum; each value sits
just inside the arrow at its feature (or just beyond it when that keeps
it on a nearer row, or the span is too short), and a value that would
touch another one moves to the next row out.

``chain``: a dimension between each pair of neighbouring features. Values
that fit between their extension lines sit centred there; a value wider
than its gap is moved outward (towards the nearer timber end) beside its
arrow, and only when that still collides does it go to another row.

Both return rows numbered from 0 (nearest the view); the caller turns a row
into an offset from the view. Label boxes are estimated from the text
length and the font size (about 0.7 of the font size per character as
TechDraw renders them; its default dimension font is 5 mm), with a gap between
neighbours, and no two labels in the same row overlap.
"""

CHAR_W = 0.72        # character width / font size, measured on TechDraw's exported pages
PAD = 1.2            # mm clear between neighbouring labels and around arrows


def fmt(value):
    """TechDraw's '%.1w' format (what the drawings use): one decimal,
    trailing zeros dropped."""
    s = "%.1f" % value
    return s.rstrip("0").rstrip(".") if "." in s else s


def text_width(value, font=5.0):
    return len(fmt(value)) * CHAR_W * font


def baseline(datum, features, scale=1.0, font=5.0):
    """Running dimensions from ``datum`` to each feature position (model mm
    in view coordinates; ``scale`` maps them to the page). Returns a list
    of dicts ``feature``, ``value`` (model mm), ``row``, ``at`` (label
    centre on the page, same frame as ``datum * scale``), ``inside``
    (the value sits between the datum and the feature's arrow).

    Rows stack away from the view, so a feature's extension line crosses
    every row up to its own. Rules for a label in row r: it does not meet
    another label in that row; it does not span the position of a feature
    whose extension line reaches row r (one in row r or beyond); and the
    feature's own extension line does not run through a label in a lower
    row. Each label prefers the spot just before its arrow (inside the
    span) and otherwise takes the one just beyond it. Features are placed
    in an order where a feature comes after those its preferred label
    spans, so those get the lower rows, and each takes the lowest row
    where one of its spots obeys the rules; a cluster of close features
    becomes a staircase. Where no row up to the number of features obeys
    every rule (labels much wider than the gaps), the spot and row with the
    fewest crossings is taken. Per cluster of features close enough for
    their labels to meet, four orders are tried (by the preferred
    spots, by the spots beyond the arrows, nearest first, farthest first)
    and the layout with the fewest crossings, then rows, is kept, then
    improved by moving single labels while that lowers (crossings, rows). A row 0 label must not span a feature still
    to be placed (that feature would have no lower row to go to)."""
    d0 = datum * scale
    feats = sorted({f for f in features if abs(f - datum) > 1e-9},
                   key=lambda f: abs(f - datum))
    n = len(feats)
    us = [f * scale for f in feats]
    ws = [text_width(abs(f - datum), font) for f in feats]

    def spots(i):
        u, w = us[i], ws[i]
        sgn = 1.0 if u > d0 else -1.0
        out = []
        if abs(u - d0) >= w + 2 * PAD:
            out.append((u - sgn * (w / 2 + PAD), True))
        out.append((u + sgn * (w / 2 + PAD), False))
        return out

    def box(i, c):
        return c - ws[i] / 2 - PAD / 2, c + ws[i] / 2 + PAD / 2

    def dep_order(which):
        """A feature after the features its label (at the chosen spot)
        spans."""
        deps = []
        for i in range(n):
            sp = spots(i)
            c = sp[0][0] if which == "pref" else sp[-1][0]
            lo, hi = box(i, c)
            deps.append({j for j in range(n) if j != i and lo < us[j] < hi})
        order, done = [], set()
        while len(order) < n:
            ready = [i for i in range(n) if i not in done and deps[i] <= done]
            if not ready:            # a cycle: take the nearest remaining
                ready = [min(i for i in range(n) if i not in done)]
            for i in ready:
                order.append(i)
                done.add(i)
        return order

    def place(order):
        rows, placed, total = [], {}, 0
        for i in order:
            best = None
            for r in range(n + 1):
                for c, ins in spots(i):
                    lo, hi = box(i, c)
                    clash = 0
                    if r < len(rows) and not all(hi <= a or lo >= b for a, b in rows[r]):
                        continue
                    if lo < d0 < hi:
                        clash += 2
                    clash += sum(1 for j, (rj, _c, _s) in placed.items()
                                 if rj >= r and lo < us[j] < hi)
                    clash += sum(1 for rr in range(min(r, len(rows)))
                                 for a, b in rows[rr] if a < us[i] < b)
                    # a feature not placed yet under a row 0 label could
                    # only go below it, and there is no row below 0
                    if r == 0:
                        clash += sum(1 for j in range(n)
                                     if j not in placed and j != i and lo < us[j] < hi)
                    key = (clash, r, not ins)
                    if best is None or key < best[0]:
                        best = (key, r, c, ins)
                if best is not None and best[0][0] == 0:
                    break
            (clash, _r, _s), r, c, ins = best
            total += clash
            while r >= len(rows):
                rows.append([])
            rows[r].append(box(i, c))
            placed[i] = (r, c, ins)
        return (total, len(rows)), placed

    def cost(pl):
        """crossings (a label over the line of a feature in its row or
        beyond), then the number of rows, then the sum of rows; label
        overlaps within a row are not allowed at all."""
        cross = 0
        for i, (ri, ci, _s) in pl.items():
            lo, hi = box(i, ci)
            if lo < d0 < hi:
                cross += 2
            for j, (rj, cj, _t) in pl.items():
                if j == i:
                    continue
                if rj >= ri and lo < us[j] < hi:
                    cross += 1
                if rj == ri:
                    a, b = box(j, cj)
                    if hi > a and b > lo:
                        cross += 1000
        rws = [r for r, _c, _s in pl.values()]
        return (cross, max(rws) + 1, sum(rws))

    def part(pl, i, ri, ci):
        """The crossing terms of cost() that involve label i at (ri, ci):
        its own label over other lines and others' labels over its line,
        overlaps counted once."""
        lo, hi = box(i, ci)
        cross = 2 if lo < d0 < hi else 0
        for j, (rj, cj, _t) in pl.items():
            if j == i:
                continue
            if rj >= ri and lo < us[j] < hi:
                cross += 1
            a, b = box(j, cj)
            if ri >= rj and a < us[i] < b:
                cross += 1
            if rj == ri and hi > a and b > lo:
                cross += 1000
        return cross

    def improve(cl, pl):
        """Hill climbing on the greedy layout: move one label to any row
        and spot while that lowers (crossings, rows, sum of rows). Only the
        terms involving the moved label are recomputed."""
        pl = dict(pl)
        cross, nrows, srows = cost(pl)
        for _sweep in range(12):
            better = False
            for i in cl:
                ri0, ci0, ins0 = pl[i]
                others = [r for j, (r, _c, _s) in pl.items() if j != i]
                top = max(others) if others else -1
                p0 = part(pl, i, ri0, ci0)
                best = None
                for r in range(len(cl) + 1):
                    for c, ins in spots(i):
                        if (r, c) == (ri0, ci0):
                            continue
                        k = (cross - p0 + part(pl, i, r, c), max(top, r) + 1,
                             srows - ri0 + r)
                        if k < (cross, nrows, srows) and (best is None or k < best[0]):
                            best = (k, r, c, ins)
                if best is not None:
                    (cross, nrows, srows), r, c, ins = best
                    pl[i] = (r, c, ins)
                    better = True
            if not better:
                break
        return pl, cross

    def stair(cl, beyond):
        """A staircase that never puts a label over a line: labels beyond
        their arrows with the farthest feature on the lowest row (a label
        then spans only farther features, whose lines stop lower), or
        labels inside with the nearest feature lowest (spanning only
        nearer ones). Inside spots that do not exist fall back to beyond."""
        order = sorted(cl, key=lambda i: abs(us[i] - d0), reverse=beyond)
        pl = {}
        for r, i in enumerate(order):
            sp = spots(i)
            c, ins = sp[-1] if beyond else sp[0]
            pl[i] = (r, c, ins)
        return cost(pl), pl

    # clusters: runs of features close enough for their labels to meet;
    # each is laid out on its own with the order that suits it (a cluster
    # near the datum wants its labels beyond the arrows, farthest first; one
    # far from it wants them inside, nearest first)
    reach = 2 * max(ws or [0]) + 4 * PAD
    by_pos = sorted(range(n), key=lambda i: us[i])
    clusters, cur = [], []
    for i in by_pos:
        if cur and us[i] - us[cur[-1]] > reach:
            clusters.append(cur)
            cur = []
        cur.append(i)
    if cur:
        clusters.append(cur)
    placed = {}
    crossings = 0
    for cl in clusters:
        near = sorted(cl, key=lambda i: abs(us[i] - d0))
        orders = [[i for i in dep_order(w) if i in cl] for w in ("pref", "beyond")]
        tries = [place(o) for o in orders + [near, near[::-1]]]
        tries += [stair(cl, beyond) for beyond in (True, False)]
        best = min(tries, key=lambda t: t[0])[1]
        best, cx = improve(cl, best)
        placed.update(best)
    # then once over all features together: a label placed for its own
    # cluster can still lie over a neighbouring cluster's line
    if n:
        placed, crossings = improve(list(range(n)), placed)
    return [dict(feature=feats[i], value=abs(feats[i] - datum), row=placed[i][0],
                 at=placed[i][1], inside=placed[i][2], crossings=crossings)
            for i in range(n)]


def chain(features, scale=1.0, font=5.0, keep_low=False):
    """Chain dimensions between neighbouring features (sorted). Returns a
    list of dicts ``a``, ``b`` (model mm), ``value``, ``row``, ``at``,
    ``inside``. Values that fit go first so the outward ones fill around
    them. ``keep_low``: no label reaches below the first feature (the
    corner where the other direction's labels go)."""
    fs = sorted(features)
    if len(fs) < 2:
        return []
    lo_end, hi_end = fs[0] * scale, fs[-1] * scale
    mid = (lo_end + hi_end) / 2
    items = []
    for a, b in zip(fs, fs[1:]):
        ua, ub = a * scale, b * scale
        w = text_width(b - a, font)
        items.append(dict(a=a, b=b, value=b - a, w=w, ua=ua, ub=ub,
                          inside=(ub - ua) >= w + 2 * PAD))
    rows = []
    for it in sorted(items, key=lambda it: not it["inside"]):
        w = it["w"]
        if it["inside"]:
            cands = [(it["ua"] + it["ub"]) / 2]
        else:
            outward = -1.0 if (it["ua"] + it["ub"]) / 2 < mid else 1.0
            near = it["ua"] if outward < 0 else it["ub"]
            far = it["ub"] if outward < 0 else it["ua"]
            cands = [near + outward * (w / 2 + PAD), far - outward * (w / 2 + PAD)]
            if keep_low:
                cands = [c for c in cands if c - w / 2 >= lo_end] or \
                    [it["ub"] + w / 2 + PAD]
        best = None
        for c in cands:
            r = _probe(rows, c - w / 2 - PAD / 2, c + w / 2 + PAD / 2)
            if best is None or r < best[0]:
                best = (r, c)
        r, c = best
        _place_at(rows, r, c - w / 2 - PAD / 2, c + w / 2 + PAD / 2)
        it.update(row=r, at=c)
    for it in items:
        del it["w"], it["ua"], it["ub"]
    return items


def _probe(rows, lo, hi):
    r = 0
    while r < len(rows) and not all(hi <= a or lo >= b for a, b in rows[r]):
        r += 1
    return r


def _place_at(rows, r, lo, hi):
    while r >= len(rows):
        rows.append([])
    rows[r].append((lo, hi))


def label_boxes(items, font=5.0):
    """(row, lo, hi) of each label, for overlap checks."""
    return [(it["row"], it["at"] - text_width(it["value"], font) / 2,
             it["at"] + text_width(it["value"], font) / 2) for it in items]


def overlaps(items, font=5.0):
    """Pairs of labels in the same row whose boxes meet (should be none)."""
    bx = label_boxes(items, font)
    bad = []
    for i in range(len(bx)):
        for j in range(i + 1, len(bx)):
            if bx[i][0] == bx[j][0] and bx[i][2] > bx[j][1] and bx[j][2] > bx[i][1]:
                bad.append((i, j))
    return bad


def crossings(items, scale=1.0, font=5.0):
    """Labels lying over an extension line, for any mix of items with
    ``ref`` (where the dimension starts; the datum for ``baseline``),
    ``feature``, ``row`` and ``at``: an extension line runs from the view
    out to its own row, so a label in row r crossing the position of a
    feature (or of a reference) whose line reaches row r or beyond counts
    once. A reference's line reaches as far as the outermost row of the
    dimensions starting there."""
    reach = {}
    for it in items:
        for pos in (it["feature"], it.get("ref")):
            if pos is None:
                continue
            k = round(pos * scale, 6)
            reach[k] = max(reach.get(k, -1), it["row"])
    out = []
    for it in items:
        w = text_width(it["value"], font)
        lo, hi = it["at"] - w / 2, it["at"] + w / 2
        own = {round(it["feature"] * scale, 6), round(it.get("ref", it["feature"]) * scale, 6)}
        for u, r in reach.items():
            if u not in own and r >= it["row"] and lo < u < hi:
                out.append((it["feature"], u / scale))
    return out


def grouped(datum, features, scale=1.0, font=5.0, gap=None):
    """Per-joint (grouped) dimensions: the features are split into groups
    that lie close together on the sheet (a joint's shoulder, mortise ends
    and peg holes); each group gets running dimensions from its own
    reference, the feature nearest the datum, on the rows next to the
    view, and the references (and lone features) get running dimensions
    from the datum on the rows outside those. A framer reads a joint's
    layout from its own shoulder and the joint's place from the start end,
    and the short local values fit between close features where four
    digit running values from the datum do not. Items as ``baseline``
    plus ``ref`` (where each dimension starts) and ``local``."""
    d0 = datum * scale
    feats = sorted({f for f in features if abs(f - datum) > 1e-9},
                   key=lambda f: abs(f - datum))
    if not feats:
        return []
    gap = gap if gap is not None else 2 * text_width(9999.9, font)
    by_pos = sorted(feats, key=lambda f: abs(f * scale - d0))
    groups, cur = [], []
    for f in by_pos:
        if cur and abs(f - cur[-1]) * scale > gap:
            groups.append(cur)
            cur = []
        cur.append(f)
    if cur:
        groups.append(cur)
    local, refs = [], []
    for g in groups:
        refs.append(g[0])
        if len(g) > 1:
            for it in baseline(g[0], g, scale, font):
                it.update(ref=g[0], local=True)
                local.append(it)
    base = 1 + max([it["row"] for it in local] or [-1])
    glob = baseline(datum, refs, scale, font)
    for it in glob:
        it.update(ref=datum, local=False, row=it["row"] + base)
    out = local + glob
    c = len(crossings(out, scale, font))
    for it in out:
        it["crossings"] = c
    return out
