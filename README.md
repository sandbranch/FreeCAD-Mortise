# Mortise: timber framing joinery for FreeCAD

A FreeCAD workbench for timber frames joined with mortise and tenon, built
so the joints stay parametric: move, rotate or resize a timber and every
joint on it follows, with no broken dependency graph.

![A small frame: two posts, a girt tenoned into both, a blind-tenoned tie](docs/images/mortise_frame_iso.png)

**Status: step 3 of 4 started** (see `CLAUDE.md` for the pathway):
straight rectangular timbers and a joint library: mortise and tenon
(through, blind, housed, with drawbored pegs), tusk tenon (wedged through
tenon), half laps (cross, end and tee lap), the splayed scarf, and from
step 3 the angled brace tenon and halved scarfs (face-halved and bladed,
edge-halved with bridled abutments, plain). Joint proportions come from a
swappable **tradition**; the first real one is UK green oak practice after
TRADA's *Green oak in construction* (2007). Tested on FreeCAD 1.1.4
(Flatpak); a GitHub Actions workflow runs the same suites on the official
1.1.4 AppImage.

| Tusk tenon | Drawbored pegs |
|---|---|
| ![Tusk tenon, assembled and exploded](docs/images/joint_tusk_tenon.png) | ![Mortise and tenon with two drawbored pegs](docs/images/joint_drawbore_pegs.png) |
| **Cross lap** | **End lap** |
| ![Cross lap](docs/images/joint_cross_lap.png) | ![End lap](docs/images/joint_end_lap.png) |
| **Splayed scarf, four pegs** | **Brace tenon, section (TRADA Fig 5.23)** |
| ![Splayed scarf](docs/images/joint_scarf.png) | ![Brace tenon cut through the tenon: end parallel to the post face, acute-side edge square, two pegs](docs/images/joint_brace_tenon.png) |
| **Face-halved and bladed scarf** | **Edge-halved scarf, bridled abutments** |
| ![Face-halved and bladed scarf with four pegs](docs/images/joint_face_halved_scarf.png) | ![Edge-halved scarf with bridled abutments and three pegs](docs/images/joint_edge_halved_scarf.png) |
| **TRADA test joint (Fig AIII.1), section** | |
| ![200 post, 150 x 100 beam, 38 mm full-depth tenon 89 long, one 19 mm peg](docs/images/joint_trada_aiii1.png) | |

## Install

Clone (or symlink) this repository into your FreeCAD user `Mod` directory
(in FreeCAD's Python console, `App.getUserAppDataDir()` shows where that
lives) and restart FreeCAD. The workbench is called **Mortise**.

## Use

- **New timber**: select a line or edge (a Part line, a sketch with one
  line, an edge of anything), or two vertices, then run the command. With
  nothing selected, use *Pick start* / *Pick end* in the task panel and
  click in the 3D view (snaps to vertices and edge ends). Set name, width,
  height and roll; the timber previews live. OK makes one undo step.
- **Joint**: select two timbers (any order). The workbench works out how
  they meet and offers only the joint types that fit:

  | The timbers meet | Joint types offered |
  |---|---|
  | end of one against the side of the other | mortise and tenon, tusk tenon, tee lap, brace tenon (picked first when the end comes in more than 10 deg off square) |
  | crossing, both run on past each other | cross lap |
  | corner, both ends meet at an angle | end lap |
  | collinear, end to end | splayed scarf, halved scarf (the tradition picks the default: TRADA the halved scarf) |
  | parallel, side by side | none |

  The task panel shows the topology, a type list, the type's parameters
  and a live preview; *Swap* exchanges the two timbers. Double-click a
  joint in the tree to edit it again (the type can be changed there too).
- **Mortise and tenon**: shortcut for a mortise and tenon with the
  selection order deciding the roles: **the tenon timber first**, then the
  one that receives the mortise.
- **Joint tradition...**: the tradition new joints in this document
  start with (saved in the file); optionally switch every existing joint.
- **Repair joint links**: normally never needed (see below).

Joint parameters (0 = auto):

| Parameter | Meaning | Auto: TRADA green oak | Auto: Placeholder (step 2) |
|---|---|---|---|
| Tradition | where every auto value comes from | | |
| Through | through tenon, else blind | (explicit, default through) | |
| Thickness | tenon size across the tenon timber's width | 38 mm, at most half the width | width / 3 |
| TenonWidth | tenon size across the tenon timber's height | full depth | height x 2/3 |
| TenonLength | blind tenon length along its axis | 89 mm, at most 2/3 of the room | 2/3 of the depth behind the shoulder |
| TenonFace | centred, or set from the +y / -y face | 38 mm from that face | centred |
| ThicknessOffset, WidthOffset | shift of the tenon from the timber's centre line | 0 | 0 |
| ShoulderDepth | housing: the whole section is let in this deep | 0 (explicit) | 0 |
| MortiseClearance | blind mortise this much deeper than the tenon | 12.5 mm | 0 |

Pegs on a mortise and tenon: `Pegs` (count, 0 = none), `PegDiameter`
(TRADA 19 mm; placeholder half the tenon thickness), `PegDistance` from
the mortise face (TRADA 1.5 x diameter, so one diameter of timber between
hole and face; placeholder 2.5 x diameter), `DrawboreOffset` (TRADA 3 mm,
placeholder 1/8 in.: the hole in the tenon is bored that much nearer the
shoulder so the peg pulls the joint tight) and `PlainPinned` (no
drawbore). The peg is drawn straight, so it overlaps the tenon by the
drawbore: that is the bend a real peg takes.

Tusk tenon: the tenon goes through and stands out by `TuskProjection`
(auto 2.5 x thickness); a wedge hole through the projecting part
(`WedgeThrough` thickness or width, `WedgeHoleWidth`, `WedgeHoleLength`,
`WedgeSlope` 1 in 12, `WedgeDraw` 1/16 in. inside the far face) holds a
tapered wedge, which is drawn as the joint's own shape.

Half lap: `LapDepth` (auto: half the depth the two timbers share) and
`LapFlip`. Each timber must have a face square to the plane of both axes;
different depths and any crossing angle work.

Splayed scarf: `ScarfLength` (auto 4 x depth), `ButtDepth` (auto 1 1/2 in.,
at most a quarter of the depth), `ScarfOffset`, `ScarfPlane` (splay seen
on the side or the top), `ScarfFlip`, and `Pegs` / `PegDiameter` through
the splay. Both timbers need the same section.

Brace tenon: the brace must lie in the plane of the frame (its axis and
the post's), with one face in that plane. The tenon keeps the brace's full
depth, its end is cut parallel to the post face and its edge on the acute
side square to the face (TRADA Fig 5.23); `TenonDepth` (normal to the
face, auto as a blind tenon), `Thickness`, `ThicknessOffset`,
`MortiseClearance` and pegs as above, set `PegDistance` from the face and
spread along it.

Halved scarf: `ScarfPlane` Width = face-halved (each piece keeps its full
depth), Height = edge-halved; `ScarfEnds` Bladed (a thin blade on each tip
goes into a slot in the other piece's abutment), Bridled (each tip is
forked over a tongue on the abutment), Plain, or Auto (face-halved and
bladed, edge-halved and bridled: the two the book names); `ScarfLength`
(auto 4 x depth), `BladeLength`, `BladeThickness`, `ScarfOffset`,
`ScarfFlip`, `Pegs`, `PegDiameter` (square to the halving).

## Traditions

Every auto value is asked of the joint's `Tradition`
(`freecad/mortise/traditions.py`), never read from a table by the joint
type, and every value there says whether it is a rule the source states,
read off a worked example, our choice, or inherited because the source is
silent. Explicit parameters always win.

- **TRADA green oak (UK)**, the default for new joints: Ross, Mettem,
  Holloway, *Green oak in construction* (TRADA Technology 2007). The book
  is a design guide, not a framing manual, so it gives few numbers: 19 mm
  pegs with one peg diameter of timber to the face, 3 mm drawbore, about
  4 % shrinkage across the grain, and one fully dimensioned test joint
  (Fig AIII.1: 38 mm full-depth tenon, 89 mm long, 10-15 mm end
  clearance), used as the tenon defaults. It is checked against those
  numbers in the tests. Where the book is silent (tusk tenon, splayed
  scarf, laps, scarf lengths) the placeholder value is used.
- **Placeholder (step 2)**: the step 2 values. Files made before step 3
  open on it and rebuild to exactly the same shapes.

Each joint has its own `Tradition` property, so a frame can mix them; new
joints start with the document's choice (Mortise > Joint tradition, saved
in the file) or TRADA. Switching a joint's tradition changes only its
auto values, in one undo step.

Green oak checks (TRADA): a warning when a peg has less than one diameter
of timber to a face, an edge or the tenon end, and when the shrinkage of
the timber between the face and the peg (4 %) would use up the drawbore.
Each joint's `Drying` result notes the expected shrinkage, e.g. the
tapering gap a brace shoulder opens as it dries.

What the book gives for each joint, with page numbers, is tabulated in
`CLAUDE.md` ("Source for step 3"). Short version:

| Joint | In the book | Used here |
|---|---|---|
| Mortise and tenon, pegs, drawbore | 19 mm pegs, edge distance = peg diameter, 3 mm draw (p48, p52); test joint Fig AIII.1 (p163) | TRADA defaults and checks |
| Housed tenon | preferred, no depth (p48) | `ShoulderDepth`, explicit |
| Brace | tenon variant, Fig 5.23 (p48); shoulder opens on drying (p55) | brace tenon type |
| Scarfs | bridle, side-halved, edge-halved bridled, face-halved bladed; no lengths; near brace supports (p50) | halved scarf type; lengths not sourced |
| Wedged through tenon | wedge re-driven for shrinkage (p49) | tusk tenon (book has no sizes) |
| Tie beam to plate, jowl, English tying joint | dovetail or cog lap, jowl post (pp49-50, p116) | not yet |
| Shrinkage | 4 % across the grain, negligible along it (p54, p24) | peg and drying checks |

What it checks for you: a tenon that would break out of the mortise
timber (axis misses it, too close to an end, too big) makes the joint
invalid with a readable message; two joints putting a tenon on the same
end of a timber is an error; tenons colliding inside a post, intersecting
mortises, a mortise cutting into a timber's own tenon and a housing wider
than the face it enters are reported in the timber's `Warnings` property,
in the Report view and in the joint task panel.

## How it works

Three object types per the step 1 architecture spike (details and evidence
in `CLAUDE.md`):

- **Member** (`App::FeaturePython`, no shape): the timber's definition,
  axis `Start`/`End`, `Width`, `Height`, `Roll`. Edit these to move or
  resize a timber.
- **Joint** (`Part::FeaturePython`): links two Members and reads only their
  parameters, never a shape or a face. `JointType` picks the joint type.
  Its own shape is its loose parts (pegs, wedge) when it has any, else the
  tenon or lap zone (hidden).
- **Timber** (`Part::FeaturePython`): links its Member and its Joints; its
  shape is the final machined timber. In the tree it holds its Member and
  the joints whose tenon it carries.

Member -> Joint -> Timber is a strict DAG, which is what FreeCAD-Timber
could not achieve. A Timber's `Joints` list is kept in sync automatically
when joints are created, relinked or deleted, and the Timber also derives
its joints from its Member, so a stale list is still machined correctly
and flagged.

Scripting:

```python
from freecad.mortise import features
post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post")
beam = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam")
joint = features.make_joint(beam, post, Through=False, TenonLength=120, Pegs=1)
plate = features.make_timber((-500, 0, 3100), (2500, 0, 3100), 150, 200, label="Plate")
other = features.make_timber((2500, 0, 3100), (5000, 0, 3100), 150, 200, label="Plate2")
features.make_joint(plate, other, JointType="Scarf", Pegs=4)
App.ActiveDocument.recompute()
```

## Code layout

- `freecad/mortise/core.py`: pure Python geometry (no FreeCAD import):
  member frames, convex solids and the tile frame, connection
  classification, the mortise and tenon layout, member plans, conflicts.
- `freecad/mortise/traditions.py`: the joint layout traditions (pure
  Python), one interface for every auto value.
- `freecad/mortise/joints/`: one small pure Python module per joint type
  (parameters, geometry in a connection frame, validity checks) and the
  registry; adding a type means adding a module there.
- `freecad/mortise/shapes.py`: OCCT solids from the core descriptions.
- `freecad/mortise/features.py`: Member, Joint, Timber and view providers.
- `freecad/mortise/taskpanels.py`, `commands.py`, `init_gui.py`: GUI.
- `spikes/`: the step 1 architecture spikes (kept as evidence).

## Tests

```sh
python3 -m pytest tests              # pure core, joint types, traditions; no FreeCAD needed
tests/run_freecad_tests.sh           # headless, joint library, step 3 and GUI tests in Flatpak FreeCAD
```

The FreeCAD runner caps memory at 2 GB, runs the GUI test under `xvfb-run`
and greps success markers (FreeCAD exits 0 even on exceptions). Logs and
screenshots go to `tests/out/`. `.github/workflows/test.yml` runs pytest
and the same FreeCAD suites against the official FreeCAD 1.1.4 AppImage
(extracted, cached), grepping the same markers.

## Licence

LGPL-2.1-or-later, matching FreeCAD. See `LICENSE`.
