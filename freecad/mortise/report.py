"""Frame summary report (pure Python): one self-contained HTML page.

What a framer or an engineer wants on one sheet before cutting: an
overview of the frame, the cut list, the pegs, every joint with the
tradition that proportioned it and, per rule the tradition was asked for,
whether the value is sourced (TRADA page), an example read off a figure,
chosen by us, or inherited from the placeholder; and every warning. The
FreeCAD layer (``features.frame_report``) collects the data; this module
only formats it, so it is tested without FreeCAD.

The overview is drawn here as an isometric SVG from 3D polylines (the
timbers' edges, discretised by the FreeCAD layer), so the report needs no
GUI and no screenshot. HTML only: a browser prints it to PDF; no PDF
library is bundled.
"""

import datetime
import math
from html import escape

STATUS_CLASS = {"sourced": "src", "example": "ex", "chosen": "ch"}
STATUS_WORDS = {
    "sourced": "a rule or typical value the source states",
    "example": "read off one dimensioned joint or figure in the source",
    "chosen": "chosen here: the source gives no value",
    "inherited": "not in this tradition: the placeholder value is used",
}


def iso_svg(polylines, width=900, height=520, margin=20):
    """SVG text of 3D polylines [(points [(x, y, z)], weight)] in an
    isometric view from (+1, -1, +1) towards the origin (the frame's
    length along x runs to the right and back), scaled to fit."""
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))

    def proj(p):
        x, y, z = p
        return ((x - y) * c30, -((x + y) * s30) - z)

    lines = [([proj(p) for p in pts], w) for pts, w in polylines if len(pts) > 1]
    if not lines:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"></svg>' % (
            width, height)
    xs = [u for pts, _w in lines for u, _v in pts]
    ys = [v for pts, _w in lines for _u, v in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    sc = min((width - 2 * margin) / max(x1 - x0, 1e-9), (height - 2 * margin) / max(y1 - y0, 1e-9))
    ox = margin + ((width - 2 * margin) - (x1 - x0) * sc) / 2
    oy = margin + ((height - 2 * margin) - (y1 - y0) * sc) / 2
    out = []
    for pts, w in lines:
        d = " ".join("%s%.1f,%.1f" % ("M" if k == 0 else "L", ox + (u - x0) * sc,
                                      oy + (v - y0) * sc) for k, (u, v) in enumerate(pts))
        out.append('<path d="%s" fill="none" stroke="#3b2a1a" stroke-width="%.2f" '
                   'stroke-linejoin="round"/>' % (d, w))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="100%%" '
            'role="img" aria-label="Frame overview">%s</svg>' % (width, height, "".join(out)))


def _table(cols, rows, cls=""):
    head = "".join("<th>%s</th>" % escape(str(c)) for c in cols)
    body = []
    for r in rows:
        cells = []
        for c in cols:
            v = r.get(c, "")
            if isinstance(v, float):
                v = ("%.3f" % v if abs(v) < 10 else "%.1f" % v).rstrip("0").rstrip(".")
            cells.append("<td>%s</td>" % escape(str(v)))
        body.append("<tr>%s</tr>" % "".join(cells))
    return '<table class="%s"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (
        cls, head, "".join(body))


def _status_cell(st):
    base = st.split(" ")[0]
    return '<span class="st %s" title="%s">%s</span>' % (
        STATUS_CLASS.get(base, "in"), escape(STATUS_WORDS.get(base, "")), escape(st))


def html(data):
    """The report page. data keys:
    title, document, date (optional), summary [(label, value)],
    polylines (for iso_svg), cut_rows (cutlist.COLUMNS dicts),
    joints [{label, type, members, tradition, summary, warnings}],
    rules {(type, tradition): [(key, status, source)]},
    traditions {name: citation}, warnings [(where, text)]."""
    date = data.get("date") or datetime.date.today().isoformat()
    title = data.get("title") or "Frame report"
    timbers = [r for r in data["cut_rows"] if r.get("Kind") == "Timber"]
    pegs = [r for r in data["cut_rows"] if r.get("Kind") in ("Peg", "Pin", "Spline", "Wedge")]
    totals = [r for r in data["cut_rows"] if str(r.get("Kind", "")).startswith("Total")]
    parts = []
    parts.append("<header><h1>%s</h1><p class=\"sub\">%s &middot; %s</p></header>"
                 % (escape(title), escape(data.get("document", "")), escape(date)))
    if data.get("summary"):
        parts.append('<section class="tiles">%s</section>' % "".join(
            '<div class="tile"><div class="v">%s</div><div class="l">%s</div></div>'
            % (escape(str(v)), escape(lab)) for lab, v in data["summary"]))
    warns = data.get("warnings", [])
    parts.append('<section><h2>Warnings</h2>%s</section>' % (
        '<p class="ok">None: every timber and joint built without a warning.</p>'
        if not warns else "<ul class=\"warn\">%s</ul>" % "".join(
            "<li><b>%s</b>: %s</li>" % (escape(w), escape(t)) for w, t in warns)))
    parts.append('<section><h2>Overview</h2><figure>%s<figcaption>Isometric view of '
                 'every timber as built (joints cut).</figcaption></figure></section>'
                 % iso_svg(data.get("polylines", [])))
    cols = ("Name", "Section (mm)", "Length (mm)", "Joints", "Notes", "Volume (m3)")
    parts.append("<section><h2>Cut list</h2><p>Finished sizes: add trimming and green "
                 "oak allowances.</p>%s</section>" % _table(cols, timbers, "cut"))
    pcols = ("Kind", "Name", "Diameter (mm)", "Length (mm)", "Count", "Notes")
    parts.append("<section><h2>Pegs and wedges</h2>%s</section>" % _table(pcols, pegs))
    tcols = ("Kind", "Name", "Section (mm)", "Length (mm)", "Count", "Diameter (mm)",
             "Volume (m3)")
    parts.append("<section><h2>Totals</h2>%s</section>" % _table(tcols, totals))
    jcols = ("Joint", "Type", "Members", "Tradition", "Built")
    jrows = [{"Joint": j["label"], "Type": j["type"], "Members": j["members"],
              "Tradition": j["tradition"], "Built": j["summary"]} for j in data["joints"]]
    parts.append("<section><h2>Joints</h2>%s</section>" % _table(jcols, jrows, "joints"))
    if data.get("assembly"):
        parts.append("<section><h2>Assembly order</h2><p>Worked out from the built "
                     "geometry: every piece goes in by one straight move, pegs, "
                     "wedges and splines driven after; pieces listed together are "
                     "put together first and go in as one.</p><ol class=\"asm\">%s"
                     "</ol></section>" % "".join(
                         "<li>%s</li>" % escape(line.split(". ", 1)[-1])
                         if line[:1].isdigit() else
                         "<li class=\"note\">%s</li>" % escape(line)
                         for line in data["assembly"]))
    rule_html = []
    for (jtype, trad), rules in sorted(data.get("rules", {}).items()):
        n = sum(1 for j in data["joints"] if j["type"] == jtype and j["tradition"] == trad)
        rows = "".join("<tr><td><code>%s</code></td><td>%s</td><td>%s</td></tr>"
                       % (escape(k), _status_cell(st), escape(src)) for k, st, src in rules)
        counts = {}
        for _k, st, _s in rules:
            b = st.split(" ")[0]
            counts[b] = counts.get(b, 0) + 1
        tally = ", ".join("%d %s" % (v, k) for k, v in sorted(counts.items())) or \
            "no rules asked: built from where the members are drawn"
        rule_html.append('<details><summary><b>%s</b>, %s (%d joint%s): %s</summary>'
                         '<table class="rules"><thead><tr><th>Rule</th><th>Status</th>'
                         '<th>Source</th></tr></thead><tbody>%s</tbody></table></details>'
                         % (escape(jtype), escape(trad), n, "" if n == 1 else "s",
                            escape(tally), rows))
    legend = "".join("<li>%s <span>%s</span></li>" % (_status_cell(k), escape(v))
                     for k, v in STATUS_WORDS.items())
    cites = "".join("<li><b>%s</b>: %s</li>" % (escape(n), escape(c))
                    for n, c in sorted(data.get("traditions", {}).items()))
    parts.append('<section><h2>Where the proportions come from</h2><p>The rules each '
                 'joint type asked its tradition for, and how each value is known.</p>'
                 '<ul class="legend">%s</ul>%s<h3>Traditions</h3><ul>%s</ul></section>'
                 % (legend, "".join(rule_html), cites))
    return PAGE % {"title": escape(title), "body": "\n".join(parts)}


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<style>
:root { --ink:#1f1a14; --muted:#6b6258; --line:#d9d2c7; --bg:#fbfaf7; --card:#ffffff;
        --src:#2f6b3a; --ex:#2d5b88; --ch:#8a5a12; --in:#7a7a7a; --warn:#9b2c1f; }
body { margin:0; padding:24px 16px 48px; background:var(--bg); color:var(--ink);
       font:15px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width:1100px; margin:0 auto; }
h1 { font-size:26px; margin:0; } h2 { font-size:19px; margin:28px 0 8px; }
h3 { font-size:16px; } .sub { color:var(--muted); margin:4px 0 0; }
.tiles { display:flex; flex-wrap:wrap; gap:10px; margin-top:16px; }
.tile { background:var(--card); border:1px solid var(--line); border-radius:8px;
        padding:10px 14px; min-width:110px; }
.tile .v { font-size:22px; font-weight:600; } .tile .l { color:var(--muted); font-size:13px; }
figure { margin:0; background:var(--card); border:1px solid var(--line); border-radius:8px;
         padding:8px; } figcaption { color:var(--muted); font-size:13px; padding:4px; }
table { border-collapse:collapse; width:100%%; background:var(--card); font-size:13.5px; }
th, td { border-bottom:1px solid var(--line); padding:5px 8px; text-align:left;
         vertical-align:top; } th { background:#f2eee7; position:sticky; top:0; }
section { overflow-x:auto; }
.st { display:inline-block; padding:1px 7px; border-radius:10px; font-size:12px;
      color:#fff; background:var(--in); white-space:nowrap; }
.st.src { background:var(--src); } .st.ex { background:var(--ex); }
.st.ch { background:var(--ch); }
details { background:var(--card); border:1px solid var(--line); border-radius:8px;
          margin:8px 0; padding:6px 10px; } summary { cursor:pointer; }
.legend { list-style:none; padding:0; } .legend li { margin:3px 0; }
.legend span { color:var(--muted); margin-left:6px; }
.warn li { color:var(--warn); } .ok { color:var(--src); }
@media print { body { background:#fff; } details { break-inside:avoid; }
               details > table { display:table; } th { position:static; } }
</style></head>
<body><main>
%(body)s
</main></body></html>
"""
