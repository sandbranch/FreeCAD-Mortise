# Minimal working proof of the recommended architecture (A3: Member ->
# Joint -> Timber) on a small frame instead of a single pair:
#   two posts, a girt tenoned into both posts (tenons on both ends of one
#   timber), and a tie beam entering post 1 from a second face at another
#   height (one post, two mortises). Then the whole frame is edited
#   (posts moved apart, sections changed, girt raised) and re-checked.
# Headless:  spikes/run.sh spikes/proof_frame.py
# GUI:       QT_QPA_PLATFORM=offscreen flatpak run org.freecad.FreeCAD \
#              spikes/proof_frame.py   (writes out/proof_frame.png + .log)
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import FreeCAD as App

import arch_a
import checks
from checks import check

GUI = App.GuiUp
LOG = open(os.path.join(HERE, "out", "proof_frame.log"), "w")


def print(*a):
    s = " ".join(str(x) for x in a)
    LOG.write(s + "\n")
    LOG.flush()
    sys.stdout.write(s + "\n")


checks.print = print
V = App.Vector


class ViewProviderTimber:
    """Tree: Timber claims its Member, so the definition sits under the
    machined timber and is hidden by default."""

    def __init__(self, vobj):
        vobj.Proxy = self

    def attach(self, vobj):
        self.Object = vobj.Object

    def claimChildren(self):
        return [self.Object.Member]

    def dumps(self):
        return None

    def loads(self, state):
        return None


doc = App.newDocument("proof_frame")


def timber(name, a, b, w, h):
    m = arch_a.make_member(doc, name + "Member", a, b, w, h)
    t = arch_a.make_timber(doc, name, m)
    if GUI:
        ViewProviderTimber(t.ViewObject)
        m.ViewObject.Visibility = False
    return t


post1 = timber("Post1", V(0, 0, 0), V(0, 0, 3000), 200, 200)
post2 = timber("Post2", V(3000, 0, 0), V(3000, 0, 3000), 200, 200)
girt = timber("Girt", V(0, 0, 2400), V(3000, 0, 2400), 150, 220)
tie = timber("Tie", V(0, -2500, 2000), V(0, 0, 2000), 150, 200)
j1 = arch_a.connect(doc, "GirtPost1", girt, post1)
j2 = arch_a.connect(doc, "GirtPost2", girt, post2)
j3 = arch_a.connect(doc, "TiePost1", tie, post1, through=False)
if GUI:
    for j in (j1, j2, j3):
        j.ViewObject.Visibility = False

timbers = [post1, post2, girt, tie]
joints = [j1, j2, j3]


def frame_checks(label):
    print("\n-- %s" % label)
    check(checks.recompute(doc, label), "recompute clean")
    shapes = {t.Name: t.Shape for t in timbers}
    for n, s in shapes.items():
        check(s.isValid() and len(s.Solids) == 1, "%s valid single solid" % n)
    names = list(shapes)
    for i in range(len(names)):
        for k in range(i + 1, len(names)):
            v = shapes[names[i]].common(shapes[names[k]]).Volume
            check(v < 1e-3, "no interference %s/%s (%.6f)" % (names[i], names[k], v))
    for post in (post1, post2):
        base = arch_a.mc.member_box(arch_a.geom_of(post.Member))
        void = base.Volume - shapes[post.Name].Volume
        exp = sum(arch_a.joint_geom(j).expected_volume for j in joints
                  if j.MortiseMember == post.Member)
        # tenon material inside this post's uncut box; with no interference
        # (checked above) void - tenons is the unfilled mortise volume.
        # (A chain of cuts ending empty raised "Null shape" here on 1.1.4;
        # not reproduced in isolation, see probe_emptybool.py. Leftover is
        # computed from volumes instead.)
        tenons = sum(shapes[t.Name].common(base).Volume for t in (girt, tie)
                     if shapes[t.Name].BoundBox.intersect(base.BoundBox))
        left_vol = void - tenons
        check(abs(void - exp) < 1e-3, "%s mortise voids %.1f == sum of tenons %.1f"
              % (post.Name, void, exp))
        check(left_vol < 1e-3, "%s mortises fully filled (leftover %.6f)"
              % (post.Name, left_vol))


frame_checks("frame as built")
post2.Member.Start, post2.Member.End = V(3600, 0, 0), V(3600, 0, 3000)
frame_checks("post 2 moved 600 out along the girt (girt end NOT edited)")

print("\n-- negative: post 2 moved 300 sideways, girt axis now misses it")
post2.Member.Start, post2.Member.End = V(3600, 300, 0), V(3600, 300, 3000)
doc.recompute()
bad = {o.Name: o.State for o in doc.Objects
       if "Invalid" in o.State or "Touched" in o.State}
print("   invalid/touched objects:", bad)
check("Invalid" in bad.get("GirtPost2", []),
      "joint reports the error (Invalid)")
# Observed on 1.1.4: Post2 (whose Member changed) stays Touched; Girt is
# NOT marked at all, because nothing it depends on recomputed
# successfully. It keeps its last good shape. Standard FreeCAD behaviour
# downstream of a failed feature, recorded rather than worked around.
check("Touched" in bad.get("Post2", []),
      "post 2 left un-recomputed (Touched) rather than silently wrong")
print("   Girt state:", girt.State, "(keeps last good shape)")
post2.Member.Start, post2.Member.End = V(3600, 300, 0), V(3600, 300, 3000)
girt.Member.End = V(3600, 300, 2400)
frame_checks("girt end moved onto post 2 again: errors clear, girt skewed in plan")
post1.Member.Width = post1.Member.Height = 260
girt.Member.Start, girt.Member.End = V(0, 0, 2600), V(3600, 300, 2600)
girt.Member.Height = 250
frame_checks("post 1 to 260x260, girt raised to 2600 and deepened to 250")
tie.Member.Start = V(-1500, -2500, 2000)
frame_checks("tie swung 31 deg in plan (oblique entry into post 1)")

fails = checks.failures()
print("\n== proof_frame: %d failed checks" % len(fails))
print("DAG (dependents first):", [o.Name for o in doc.TopologicalSortedObjects])
if GUI:
    print("gui: importing FreeCADGui")
    import FreeCADGui as Gui
    try:
        print("gui: getDocument")
        Gui.ActiveDocument = Gui.getDocument(doc.Name)
        print("gui: view")
        doc.recompute()
        for t in timbers:
            t.ViewObject.Visibility = True
            t.ViewObject.DisplayMode = "Flat Lines"
        Gui.updateGui()
        print("gui: timber display modes",
              [t.ViewObject.listDisplayModes() for t in timbers[:1]])
        Gui.ActiveDocument.ActiveView.setCameraType("Orthographic")
        Gui.ActiveDocument.ActiveView.viewIsometric()
        Gui.ActiveDocument.ActiveView.fitAll()
        Gui.updateGui()
        Gui.ActiveDocument.ActiveView.saveImage(
            os.path.join(HERE, "out", "proof_frame.png"), 1200, 900, "White")
        print("screenshot written")
        print("tree children of Post1:",
              [o.Name for o in post1.ViewObject.claimChildren()])
    except Exception as e:
        print("GUI step failed:", type(e).__name__, e)
if not fails:
    print("SPIKE-OK")
LOG.close()
if GUI:
    os._exit(0)

