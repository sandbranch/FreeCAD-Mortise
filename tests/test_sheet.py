"""Sheet primitives (pure): dimension drawing, title block template with
TechDraw editable fields, DXF entities injected into a TechDraw DXF."""
import re
import xml.etree.ElementTree as ET

from freecad.mortise import sheet

FC = "{http://www.freecad.org/wiki/index.php?title=Svg_Namespace}editable"


def test_template_has_every_field_inside_the_frame():
    root = ET.fromstring(sheet.template_svg().split("\n", 1)[1])
    fields = {t.get(FC): t for t in root.iter("{http://www.w3.org/2000/svg}text") if t.get(FC)}
    assert set(fields) == set(sheet.TB_FIELDS)
    x0, y0, x1, y1 = sheet.tb_box()
    for f, t in fields.items():
        x, y = float(t.get("x")), sheet.PAGE_H - float(t.get("y"))
        assert x0 < x < x1 and y0 < y < y1, f
    assert x1 <= sheet.PAGE_W - sheet.MARGIN + 1e-9 and y0 >= sheet.MARGIN - 1e-9


def test_committed_template_is_current():
    import os
    p = os.path.join(os.path.dirname(sheet.__file__), "resources", "templates",
                     "Mortise_A3_Landscape.svg")
    assert open(p).read() == sheet.template_svg()


def test_title_block_field_text_fits():
    """Values and the convention line stay inside the block at a generous
    character width (0.6 of the size)."""
    import importlib.util
    import os
    # drawings imports FreeCAD; read the convention text from its source
    src = open(os.path.join(os.path.dirname(sheet.__file__), "drawings.py")).read()
    conv = re.search(r'^CONVENTION = "([^"]+)"', src, re.M).group(1)
    assert importlib.util is not None
    f = sheet.default_fields("TieBraceA0", "100 x 150", "1623 mm", "1:10", "DrawF-12",
                             "Unnamed", convention=conv)
    x0, y0, x1, y1 = sheet.tb_box()
    for p in sheet.title_block(f):
        if p[0] == "text":
            _k, x, y, s, size, ang, anchor = p
            assert x + len(s) * 0.6 * size <= x1 + 1e-6, s


def test_dimension_x_and_y():
    pr = sheet.dim_prims("DistanceX", (10, 50), (110, 50), (60, 40), 100, 3.5)
    lines = [p for p in pr if p[0] == "line"]
    ly = 40 - sheet.LINE_OFF * 3.5
    assert any(abs(p[2] - ly) < 1e-9 and abs(p[4] - ly) < 1e-9 for p in lines)
    assert len([p for p in pr if p[0] == "poly"]) == 2
    assert [p[3] for p in pr if p[0] == "text"] == ["100"]
    # a label beyond the arrow: the line runs on under it
    pr = sheet.dim_prims("DistanceX", (10, 50), (14, 50), (20, 40), 4, 3.5)
    dl = [p for p in pr if p[0] == "line" and p[2] == p[4]][0]
    assert dl[3] >= 20 + 0.72 * 3.5 / 2
    pr = sheet.dim_prims("DistanceY", (10, 50), (10, 90), (0, 70), 40, 3.5)
    t = [p for p in pr if p[0] == "text"][0]
    assert t[5] == 90.0
    lx = 0 + sheet.LINE_OFF * 3.5
    assert any(p[0] == "line" and abs(p[1] - lx) < 1e-9 and abs(p[3] - lx) < 1e-9 for p in pr)


def test_svg_flips_y():
    s = sheet.svg([("line", 0, 0, 10, 10, 0.2)])
    assert 'y1="297.000"' in s and 'y2="287.000"' in s


DXF = "\n".join(["  0", "SECTION", "  2", "ENTITIES", "  0", "LINE", "  5", "A08", "330", "A02",
                 "100", "AcDbEntity", "  8", "V", "100", "AcDbLine", " 10", "0.0", " 20", "0.0",
                 " 30", "0.0", " 11", "1.0", " 21", "1.0", " 31", "0.0", "  0", "ENDSEC",
                 "  0", "EOF", ""])


def test_inject_dxf(tmp_path):
    p = tmp_path / "a.dxf"
    p.write_text(DXF)
    sheet.inject_dxf(str(p), [("line", 0, 0, 5, 5, 0.2),
                              ("text", 1, 2, "1978", 3.5, 90.0, "middle"),
                              ("poly", [(0, 0), (1, 0), (0, 1)])])
    t = p.read_text()
    assert t.index("\n1\n1978\n") < t.index("ENDSEC")
    assert t.count("\nLINE\n") == 2 and t.count("\nTEXT\n") == 1 and t.count("\nSOLID\n") == 1
    hs = re.findall(r"\n5\n([0-9A-F]+)\n", t)
    assert len(hs) == len(set(hs)) and "A09" in hs        # new handles after the old ones
    assert t.count("\n330\nA02\n") == 4                    # TechDraw's line + 3 new, same owner
    lines = t.strip("\n").split("\n")
    assert len(lines) % 2 == 0                             # group code / value pairs
