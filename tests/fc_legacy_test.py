"""Old files keep their timber geometry (headless).

Run: tests/run_freecad_tests.sh legacy   (also part of the default run)
Log: tests/out/fc_legacy_test.txt, success marker MORTISE_LEGACY_OK.

Every document in tests/fixtures/legacy/ was saved by an older commit
(tests/fixtures/make_legacy.sh: step 3 traditions, the tying joints, step
4 braces, the box frame, shop drawings with running dimensions, the
coupled roof, principal trusses, and the commit before this audit). Its
JSON holds every timber's volume, bounding box and centre of mass as that
commit built them. Per document, with the current code:

  O  open: no object invalid, every timber present, the stored shapes
     equal the JSON (the file is what the old commit wrote)
  F  touch every object and recompute: nothing touched or invalid, every
     timber equal to the old numbers (volume to 1e-7 relative, bounding box
     and centre of mass to 1e-4 mm)
  S  save, close, reopen and recompute again: still equal, and the
     migrated properties survive the round trip
  P  shop drawing pages saved by old commits open and recompute valid
"""
import glob
import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fc_common as fc  # noqa: E402

log = fc.Log("fc_legacy_test.txt")
FIX = os.path.join(fc.ROOT, "tests", "fixtures", "legacy")


def main():
    fc.use_package()
    import FreeCAD as App
    from freecad.mortise import features, legacy

    chk = log.check

    def measure(doc):
        out = {}
        for o in doc.Objects:
            if not features.is_type(o, features.Timber):
                continue
            s = o.Shape
            b = s.BoundBox
            out[o.Name] = {"volume": s.Volume,
                           "bbox": [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax],
                           "com": list(s.CenterOfMass) if not s.isNull() else None,
                           "solids": len(s.Solids)}
        return out

    def compare(want, got, what, quiet=False):
        worst = (0.0, None)
        missing = sorted(set(want) - set(got))
        bad = []
        for name, w in want.items():
            g = got.get(name)
            if g is None or w is None:
                continue
            dv = abs(g["volume"] - w["volume"]) / max(w["volume"], 1.0)
            db = max(abs(a - b) for a, b in zip(g["bbox"], w["bbox"]))
            dc = max(abs(a - b) for a, b in zip(g["com"], w["com"]))
            score = max(dv * 1e3, db, dc)
            if score > worst[0]:
                worst = (score, name)
            if dv > 1e-7 or db > 1e-4 or dc > 1e-4 or g["solids"] != w["solids"]:
                bad.append("%s %s: volume %.6f -> %.6f, bbox off %.2e, com off %.2e, "
                           "solids %d -> %d" % (name, w["label"], w["volume"], g["volume"],
                                                db, dc, w["solids"], g["solids"]))
        if quiet:
            log("   control: %d timbers differ, e.g. %s" % (len(bad), bad[:1]))
            return not missing and not bad
        for b in bad[:12]:
            log("      ", b)
        return chk(not missing and not bad,
                   "%s: %d timbers equal to the old commit's (worst %s %.2e)%s"
                   % (what, len(want), worst[1], worst[0],
                      "" if not missing else ", missing %s" % missing[:5]))

    def bad_states(doc):
        return [(o.Name, o.State) for o in doc.Objects
                if set(o.State) & {"Invalid", "Error", "Touched"}]

    # the forced recompute must really run the current code on every timber
    runs = []
    orig_execute = features.Timber.execute

    def counting(self, obj):
        runs.append(obj.Name)
        return orig_execute(self, obj)
    features.Timber.execute = counting

    jsons = sorted(j for j in glob.glob(os.path.join(FIX, "*.json"))
                   if "documents" in json.load(open(j)))
    chk(len(jsons) >= 8, "%d fixture commits" % len(jsons))
    pages_seen = 0
    controlled = False
    for jpath in jsons:
        data = json.load(open(jpath))
        for fname, ddata in sorted(data["documents"].items()):
            want = ddata["timbers"]
            path = os.path.join(FIX, fname)
            log("\n== %s (%d timbers)" % (fname, len(want)))
            doc = App.openDocument(path)
            # O: as stored
            invalid = [(o.Name, o.State) for o in doc.Objects
                       if set(o.State) & {"Invalid", "Error"}]
            chk(not invalid, "O opened without invalid objects %s" % invalid[:4])
            compare(want, measure(doc), "O stored shapes")
            # F: forced full recompute with the current code
            del runs[:]
            for o in doc.Objects:
                o.touch()
            doc.recompute()
            chk(set(runs) == set(want), "F the current code rebuilt all %d timbers (%d runs)"
                % (len(want), len(runs)))
            chk(not bad_states(doc), "F full recompute clean %s" % bad_states(doc)[:4])
            compare(want, measure(doc), "F recomputed")
            warn = [(o.Label, list(o.Warnings)) for o in doc.Objects
                    if features.is_type(o, features.Timber) and o.Warnings]
            chk(not warn, "F no timber warnings %s" % warn[:3])
            pages = [o for o in doc.Objects if o.TypeId == "TechDraw::DrawPage"]
            if pages:
                pages_seen += 1
                views = [v for p in pages for v in p.Views]
                chk(views and all("Invalid" not in v.State for v in views),
                    "P old shop drawing page with %d views recomputes valid" % len(views))
            free = [o for o in doc.Objects if features.is_type(o, features.Member)
                    and not o.ExpressionEngine]
            if not controlled and free:
                # negative control: a 1 mm change to one member must be caught
                m = free[0]
                m.Width = m.Width.Value + 1
                doc.recompute()
                caught = not compare(want, measure(doc), "control", quiet=True)
                chk(caught, "control: widening %s by 1 mm is caught" % m.Label)
                m.Width = m.Width.Value - 1
                doc.recompute()
                controlled = True
            # S: save with the current code, reopen, recompute
            out = os.path.join(fc.OUT, "legacy_" + fname)
            doc.saveAs(out)
            App.closeDocument(doc.Name)
            doc = App.openDocument(out)
            for o in doc.Objects:
                o.touch()
            doc.recompute()
            chk(not bad_states(doc), "S reopened and recomputed clean")
            mobj = [o for o in doc.Objects if getattr(getattr(o, "Proxy", None), "TYPE", "")
                    in ("Mortise::Member", "Mortise::Joint", "Mortise::Timber")]
            chk(mobj and all(getattr(o, legacy.FORMAT_PROP, None) == legacy.FORMAT
                             for o in mobj),
                "S all %d Mortise objects saved with format %d" % (len(mobj), legacy.FORMAT))
            compare(want, measure(doc), "S after save and reopen")
            App.closeDocument(doc.Name)
    chk(pages_seen >= 3, "P %d documents with old shop drawing pages" % pages_seen)
    return log.failures


try:
    fails = main()
    log("\n== %d failed checks" % len(fails))
    for f in fails:
        log("   FAILED:", f)
    if not fails:
        log("MORTISE_LEGACY_OK")
except Exception:
    log("EXCEPTION")
    log(traceback.format_exc())
log.close()
