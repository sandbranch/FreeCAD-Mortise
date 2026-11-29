"""Frame report page (pure): sections, tables, statuses, overview."""
from freecad.mortise import report


def _data():
    return {
        "title": "Frame report: T", "document": "T", "date": "2026-11-29",
        "summary": [("timbers", 2), ("joints", 1)],
        "polylines": [([(0, 0, 0), (1000, 0, 0)], 0.6), ([(0, 0, 0), (0, 0, 500)], 0.6)],
        "cut_rows": [
            {"Kind": "Timber", "Name": "Girt", "Section (mm)": "100 x 150",
             "Length (mm)": 1978.0, "Joints": "J1 (MortiseTenon)", "Notes": "",
             "Volume (m3)": 0.0291},
            {"Kind": "Peg", "Name": "J1 pegs", "Diameter (mm)": 19.0, "Length (mm)": 200.0,
             "Count": 1, "Notes": "finished length through the timbers"},
            {"Kind": "Total pegs", "Name": "19 mm pegs", "Count": 1, "Diameter (mm)": 19.0}],
        "joints": [{"label": "J1", "type": "MortiseTenon", "members": "Girt / Post",
                    "tradition": "TRADA green oak (UK)", "summary": "Blind tenon",
                    "warnings": []}],
        "rules": {("MortiseTenon", "TRADA green oak (UK)"): [
            ("peg_diameter", "sourced", "TRADA p48 Fig 5.22b"),
            ("peg_spacing_min", "chosen", "2 D, chosen"),
            ("tusk_taper", "inherited (Placeholder (step 2))", "TFEC")]},
        "traditions": {"TRADA green oak (UK)": "Ross, Mettem, Holloway 2007"},
        "warnings": [],
    }


def test_page_has_every_section_and_row():
    h = report.html(_data())
    for s in ("<h2>Warnings</h2>", "<h2>Overview</h2>", "<h2>Cut list</h2>",
              "<h2>Pegs and wedges</h2>", "<h2>Joints</h2>",
              "Where the proportions come from", "Girt", "J1 pegs", "Blind tenon",
              "peg_diameter", 'class="st src"', 'class="st ch"', 'class="st in"',
              "1 chosen, 1 inherited, 1 sourced", "None: every timber"):
        assert s in h, s
    assert h.startswith("<!doctype html>") and "<svg" in h and "<path" in h
    assert "\u2014" not in h and "\u2013" not in h


def test_warnings_listed_and_escaped():
    d = _data()
    d["warnings"] = [("Post <1>", "tenon & mortise collide")]
    h = report.html(d)
    assert "Post &lt;1&gt;" in h and "tenon &amp; mortise collide" in h
    assert "None: every timber" not in h


def test_iso_svg_fits_and_handles_empty():
    s = report.iso_svg([([(0, 0, 0), (1000, 500, 300)], 1.0)], width=400, height=300)
    import re
    nums = [float(v) for v in re.findall(r"[ML]([-\d.]+),", s)]
    assert all(0 <= v <= 400 for v in nums)
    assert "<svg" in report.iso_svg([])


def test_type_without_rules_says_so():
    d = _data()
    d["rules"][("Birdsmouth", "TRADA green oak (UK)")] = []
    h = report.html(d)
    assert "no rules asked: built from where the members are drawn" in h
