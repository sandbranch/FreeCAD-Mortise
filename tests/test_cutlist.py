"""Cut list (pure): stock lengths include tenons, pegs counted per
diameter, curved blanks, CSV."""
import io

from freecad.mortise import core, cutlist, frames, joints

from test_frames import lay_out

TRADA = "TRADA green oak (UK)"


def _plans(F, cuts):
    return {n: core.plan_cuts(F[n], items) for n, items in cuts.items()}


def test_girt_length_includes_both_tenons():
    p1 = core.member_frame((0, 0, 0), (0, 0, 3000), 200, 200)
    p2 = core.member_frame((2000, 0, 0), (2000, 0, 3000), 200, 200)
    girt = core.member_frame((0, 0, 2000), (2000, 0, 2000), 100, 150)
    r1 = joints.layout("MortiseTenon", girt, p1, Through=False, Tradition=TRADA, Pegs=1)
    r2 = joints.layout("MortiseTenon", girt, p2, Through=False, Tradition=TRADA, Pegs=1)
    plan = core.plan_cuts(girt, [("A", r1.cuts[0]), ("B", r2.cuts[0])])
    L, W, H = cutlist.stock_extents(girt, plan)
    assert abs(L - (2000 - 200 + 2 * 89)) < 1e-9          # Fig AIII.1 tenon, 89 long
    assert abs(W - 100) < 1e-9 and abs(H - 150) < 1e-9
    plan_p = core.plan_cuts(p1, [("A", r1.cuts[1])])
    assert abs(cutlist.stock_extents(p1, plan_p)[0] - 3000) < 1e-9
    t = cutlist.rows([("Girt", girt, plan, ["A", "B"], None)], [("A", r1), ("B", r2)])
    pegs = [r for r in t if r["Kind"] == "Peg"]
    assert [(r["Diameter (mm)"], r["Length (mm)"], r["Count"]) for r in pegs] == \
        [(19.0, 200.0, 1), (19.0, 200.0, 1)]
    assert cutlist.peg_counts(t) == {19.0: 2}


def test_frame_cut_list():
    F, cuts, res = lay_out(1, "Straight", True)
    plans = _plans(F, cuts)
    ts = [(n, F[n], plans[n], [j for j, _c in cuts[n]], None) for n in F]
    t = cutlist.rows(ts, list(res.items()))
    timbers = [r for r in t if r["Kind"] == "Timber"]
    assert len(timbers) == 18
    by = {r["Name"]: r for r in timbers}
    d = frames.DEFAULTS
    # a post: its foot tenon below the sill top, the body up to the tie
    # underside and the jowl's tenon on up into the tie
    post = by["PostA0"]
    head = d["PostHeight"] + d["PlateHeight"] - d["TieDrop"]
    foot = res["FootA0"].results["ActualTenonLength"]
    top = res["TyingA0PostTie"].results["ActualTenonLength"]
    assert abs(post["Length (mm)"] - round(head + foot + top, 1)) < 1e-6
    assert "jowl 100 at the head" in post["Notes"]
    # the plate: one length over the bay plus both overhangs (laps and
    # mortises do not lengthen it)
    assert abs(by["PlateA"]["Length (mm)"] - (d["BayLength"] + 2 * d["PlateOverhang"])) < 1e-6
    # 40 pegs of 19 mm: 4 feet, 4 tie tenons, 2 at each end of 8 braces
    assert cutlist.peg_counts(t) == {19.0: 40}
    stock = {r["Name"]: r for r in t if r["Kind"] == "Total stock"}
    assert stock["200 x 200"]["Count"] == 4 + 2 + 2          # posts, plates, sills
    assert stock["100 x 150"]["Count"] == 8                  # braces


def test_curved_blank():
    F, cuts, res = lay_out(1, "Curved", True)
    plans = _plans(F, cuts)
    n = "TieBraceA0"
    L, W, H = cutlist.stock_extents(F[n], plans[n])
    f = F[n]
    # the blank is deeper than the section by the bow (rise) at least
    assert H > f.height + 60 - 1e-6 and abs(W - f.width) < 1e-9
    assert L > f.length - 1e-6
    t = cutlist.rows([(n, f, plans[n], [], None)], [])
    assert "curved stock, rise 60" in t[0]["Notes"]
    assert [r for r in t if r["Kind"] == "Total stock"][-1]["Name"].endswith("curved")


def test_csv_round_trip():
    F, cuts, res = lay_out(1, "None", True)
    plans = _plans(F, cuts)
    ts = [(n, F[n], plans[n], [], 0.1) for n in F]
    t = cutlist.rows(ts, list(res.items()))
    buf = io.StringIO()
    cutlist.to_csv(t, buf)
    import csv
    back = list(csv.DictReader(io.StringIO(buf.getvalue())))
    assert len(back) == len(t) and tuple(back[0].keys()) == cutlist.COLUMNS
    assert back[-1]["Kind"] == "Total volume" and abs(float(back[-1]["Volume (m3)"]) - 1.0) < 1e-9
