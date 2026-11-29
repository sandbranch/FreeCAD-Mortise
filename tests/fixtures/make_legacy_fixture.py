"""Makes an "old file" fixture with whatever the checked-out commit can build.

Run inside a git worktree of an older commit (tests/fixtures/make_legacy.sh
does that for every commit in its list): the script is copied into the
worktree, imports that worktree's ``freecad.mortise`` and writes

    <out>/<tag>_joints.FCStd   one joint of every type the commit knows
    <out>/<tag>_frame*.FCStd   box frames (plain, coupled roof, principal
                               trusses) and a shop drawing page, when the
                               commit has the generator
    <out>/<tag>.json           every timber's volume, bounding box and
                               centre of mass as built by that commit

``tests/fc_legacy_test.py`` opens each file with the current code, forces a
full recompute and compares every timber with the stored numbers.

Out dir and tag come from the environment (MORTISE_FIXTURE_OUT,
MORTISE_FIXTURE_TAG); pass them with ``flatpak run --env=...``. Each scene
is guarded by what the commit has (joint type names, function signatures),
so one script serves every commit since step 2.
"""
import inspect
import json
import math
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUTDIR = os.environ.get("MORTISE_FIXTURE_OUT", os.path.join(HERE, "legacy"))
TAG = os.environ.get("MORTISE_FIXTURE_TAG", "head")
os.makedirs(OUTDIR, exist_ok=True)
log = open(os.path.join(OUTDIR, TAG + ".log"), "w")


def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n")
    log.flush()


def timbers(doc):
    out = {}
    for o in doc.Objects:
        if getattr(getattr(o, "Proxy", None), "TYPE", None) != "Mortise::Timber":
            continue
        s = o.Shape
        if s.isNull():
            out[o.Name] = None
            continue
        b = s.BoundBox
        com = s.CenterOfMass if hasattr(s, "CenterOfMass") else s.Solids[0].CenterOfMass
        out[o.Name] = {"label": o.Label, "volume": s.Volume,
                       "bbox": [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax],
                       "com": [com.x, com.y, com.z], "solids": len(s.Solids)}
    return out


try:
    import freecad
    freecad.__path__.insert(0, os.path.join(ROOT, "freecad"))
    import FreeCAD as App
    from FreeCAD import Vector as V
    from freecad.mortise import features, joints
    say("features from", features.__file__)
    names = set(joints.names())
    say("joint types", sorted(names))
    result = {"tag": TAG, "documents": {}}

    def scene(doc, name, ox, build):
        def T(s, e, w, h, label, **kw):
            s, e = V(*s) + V(ox, 0, 0), V(*e) + V(ox, 0, 0)
            return features.make_timber(s, e, w, h, label=name + label, doc=doc, **kw)
        try:
            build(T, lambda a, b, label, **kw: features.make_joint(
                a, b, label=name + label, doc=doc, **kw))
            say("scene", name, "built")
        except Exception:
            say("scene", name, "FAILED\n" + traceback.format_exc())

    def save(doc, suffix):
        doc.recompute()
        bad = [(o.Name, o.State) for o in doc.Objects
               if set(o.State) & {"Touched", "Invalid", "Error"}]
        path = os.path.join(OUTDIR, "%s_%s.FCStd" % (TAG, suffix))
        doc.saveAs(path)
        tb = timbers(doc)
        result["documents"][os.path.basename(path)] = {"bad": bad, "timbers": tb}
        say("saved", path, "timbers", len(tb), "bad", bad)

    # ------------------------------------------------------------- joints
    doc = App.newDocument("LegacyJoints")
    ox = iter(range(0, 10 ** 6, 10000))

    def mt(T, J):
        post = T((0, 0, 0), (0, 0, 3000), 200, 200, "Post")
        J(T((2000, 0, 2400), (0, 0, 2400), 150, 220, "Girt"), post, "Pegged",
          Pegs=2, TenonWidth=180)
        J(T((0, 2000, 1500), (0, 0, 1500), 150, 200, "Blind"), post, "Blind",
          Through=False, Pegs=1)
        J(T((0, -2000, 1000), (0, 0, 1000), 150, 200, "Housed"), post, "Housed",
          ShoulderDepth=20)
    scene(doc, "MT", next(ox), mt)

    def tusk_lap_scarf(T, J):
        post = T((0, 0, 0), (0, 0, 3000), 200, 200, "Post")
        J(T((1500, 0, 2400), (0, 0, 2400), 150, 220, "Beam"), post, "Tusk",
          JointType="TuskTenon")
        J(T((-600, 3000, -100), (3600, 3000, -100), 200, 200, "Sill"),
          T((1500, 2000, -100), (1500, 4000, -100), 200, 200, "Joist"), "Cross",
          JointType="HalfLap")
        J(T((0, 6000, 0), (2000, 6000, 0), 150, 200, "SL"),
          T((2000, 6000, 0), (4500, 6000, 0), 150, 200, "SR"), "Scarf",
          JointType="Scarf", Pegs=2)
    scene(doc, "TLS", next(ox), tusk_lap_scarf)

    if "BraceTenon" in names:
        def brace(T, J):
            post = T((0, 0, 0), (0, 0, 3000), 200, 200, "Post")
            J(T((800, 0, 1500), (0, 0, 2300), 100, 150, "Brace"), post, "Brace",
              JointType="BraceTenon", Pegs=2)
            J(T((0, 3000, 0), (2000, 3000, 0), 150, 200, "HL"),
              T((2000, 3000, 0), (4500, 3000, 0), 150, 200, "HR"), "HScarf",
              JointType="HalvedScarf", Pegs=2)
            J(T((0, 6000, 0), (2000, 6000, 0), 150, 200, "EL"),
              T((2000, 6000, 0), (4500, 6000, 0), 150, 200, "ER"), "EScarf",
              JointType="HalvedScarf", ScarfPlane="Width")
        scene(doc, "Step3", next(ox), brace)

    if "Cog" in names:
        def tying(T, J):
            post = T((0, 0, 0), (0, 0, 2950), 200, 200, "Post", jowl={"Size": 120})
            plate = T((0, -1500, 2900), (0, 1500, 2900), 200, 200, "Plate")
            tie = T((-400, 0, 3075), (5000, 0, 3075), 200, 250, "Tie")
            features.make_tying_joint(plate, tie, post, doc=doc, label="EngTying")
            p2 = T((0, 4000, 2900), (0, 7000, 2900), 200, 200, "Plate2")
            t2 = T((-400, 5500, 3075), (5000, 5500, 3075), 200, 250, "Tie2")
            J(t2, p2, "Dovetail", JointType="LappedDovetail")
            J(T((0, 9000, 0), (2000, 9000, 0), 150, 200, "BL"),
              T((2000, 9000, 0), (4500, 9000, 0), 150, 200, "BR"), "Bridle",
              JointType="BridleScarf", Pegs=2)
            npost = T((0, 12000, 0), (0, 12000, 3000), 200, 200, "LapPost")
            yc = 12000 - (100 + 50 - 50)
            run, top = 1200.0, 2000.0
            J(T((run, yc, top + run * math.tan(math.radians(35))), (0, yc, top), 100, 150,
                "LapBrace"), npost, "Notched", JointType="NotchedLap", Pegs=1)
        scene(doc, "Tying", next(ox), tying)

    if "CompoundBrace" in names:
        def step4(T, J):
            post = T((0, 0, 0), (0, 0, 3000), 200, 200, "Post")
            J(T((700, 350, 1600), (100, 0, 2300), 100, 150, "Brace"), post, "CBrace",
              JointType="CompoundBrace", Pegs=2)
            kpost = T((0, 3000, 0), (0, 3000, 2275), 200, 200, "KPost")
            ktie = T((-100, 3000, 2400), (3000, 3000, 2400), 200, 250, "KTie")
            kbr = T((900, 3000, 2275), (100, 3000, 1500), 100, 150, "Arch",
                    curve={"Curve": "Arched axis", "Rise": 80, "CurveFace": "+z"})
            J(kbr, kpost, "ArchPost", JointType="BraceTenon", Pegs=2)
            J(kbr, ktie, "ArchTie", JointType="BraceTenon", Pegs=2)
            spost = T((0, 6000, 0), (0, 6000, 2275), 200, 200, "SPost")
            stie = T((-100, 6000, 2400), (3000, 6000, 2400), 200, 250, "STie")
            sbr = T((1000, 6000, 2275), (100, 6000, 1600), 100, 175, "Soffit",
                    curve={"Curve": "Arched soffit", "Rise": 50, "CurveFace": "-z"})
            J(sbr, spost, "SPostJ", JointType="BraceTenon", Pegs=2)
            J(sbr, stie, "STieJ", JointType="BraceTenon", Pegs=3)
        scene(doc, "Step4", next(ox), step4)

    save(doc, "joints")

    # ------------------------------------------------------------- frames
    if hasattr(features, "make_box_frame"):
        params = inspect.signature(features.make_box_frame).parameters
        variants = [("frame1", dict(bays=1, braces="Curved", sills=True))]
        if "roof" in params:
            variants.append(("frame2c", dict(bays=2, braces="Straight", sills=True,
                                             roof="Coupled rafters")))
            from freecad.mortise import frames
            if "Principal trusses" in inspect.getsource(frames):
                variants.append(("frame2p", dict(bays=2, braces="Curved", sills=False,
                                                 roof="Principal trusses")))
        for suffix, kw in variants:
            try:
                fdoc = App.newDocument("Legacy" + suffix)
                features.make_box_frame(fdoc, **kw)
                fdoc.recompute()
                if suffix == "frame1":
                    try:
                        from freecad.mortise import drawings
                        post = [o for o in fdoc.Objects if o.Label == "PostA0" and
                                features.is_type(o, features.Timber)][0]
                        drawings.make_shop_drawing(post)
                        say("shop drawing for", post.Label)
                    except ImportError:
                        pass
                    except Exception:
                        say("shop drawing FAILED\n" + traceback.format_exc())
                save(fdoc, suffix)
            except Exception:
                say("frame", suffix, "FAILED\n" + traceback.format_exc())

    with open(os.path.join(OUTDIR, TAG + ".json"), "w") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
    say("FIXTURE_OK")
except Exception:
    say(traceback.format_exc())
log.close()
