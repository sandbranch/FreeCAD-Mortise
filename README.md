# Mortise: timber framing joinery for FreeCAD

A FreeCAD workbench for timber frames joined with mortise and tenon, built
so the joints stay parametric: move, rotate or resize a timber and every
joint on it follows, with no broken dependency graph.

![A small frame: two posts, a girt tenoned into both, a blind-tenoned tie](docs/images/mortise_frame_iso.png)

**Status: step 2 of 4** (see `CLAUDE.md` for the pathway): straight
rectangular timbers and a small joint library: mortise and tenon (through,
blind, housed, with drawbored pegs), tusk tenon (wedged through tenon),
half laps (cross, end and tee lap) and the splayed scarf with square butts.
Tested on FreeCAD 1.1.4 (Flatpak) only.

| Tusk tenon | Drawbored pegs |
|---|---|
| ![Tusk tenon, assembled and exploded](docs/images/joint_tusk_tenon.png) | ![Mortise and tenon with two drawbored pegs](docs/images/joint_drawbore_pegs.png) |
| **Cross lap** | **End lap** |
| ![Cross lap](docs/images/joint_cross_lap.png) | ![End lap](docs/images/joint_end_lap.png) |
| **Splayed scarf, four pegs** | |
| ![Splayed scarf](docs/images/joint_scarf.png) | |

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
  | end of one against the side of the other | mortise and tenon, tusk tenon, tee lap |
  | crossing, both run on past each other | cross lap |
  | corner, both ends meet at an angle | end lap |
  | collinear, end to end | splayed scarf |
  | parallel, side by side | none |

  The task panel shows the topology, a type list, the type's parameters
  and a live preview; *Swap* exchanges the two timbers. Double-click a
  joint in the tree to edit it again (the type can be changed there too).
- **Mortise and tenon**: shortcut for a mortise and tenon with the
  selection order deciding the roles: **the tenon timber first**, then the
  one that receives the mortise.
- **Repair joint links**: normally never needed (see below).

Joint parameters (0 = auto):

| Parameter | Meaning | Auto value |
|---|---|---|
| Through | through tenon, else blind | through |
| Thickness | tenon size across the tenon timber's width | width / 3 |
| TenonWidth | tenon size across the tenon timber's height | height x 2/3 |
| TenonLength | blind tenon length along its axis | 2/3 of the depth behind the shoulder |
| ThicknessOffset, WidthOffset | shift of the tenon from the timber's centre line | 0 |
| ShoulderDepth | housing: the whole section is let in this deep | 0 |
| MortiseClearance | blind mortise this much deeper than the tenon | 0 |

Pegs on a mortise and tenon: `Pegs` (count, 0 = none), `PegDiameter`
(auto: half the tenon thickness), `PegDistance` from the mortise face
(auto: 2.5 x diameter) and `DrawboreOffset` (default 1/8 in., 3.175 mm:
the hole in the tenon is bored that much nearer the shoulder so the peg
pulls the joint tight; 0 = plain pinned). The peg is drawn straight, so it
overlaps the tenon by the drawbore: that is the bend a real peg takes.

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

The auto values are **placeholders**, kept in one table
(`core.PLACEHOLDER_PROPORTIONS`) until step 3 adds swappable joint layout
traditions, which will own these proportions. Where a source gave a figure
(Timber Framers Guild research reports, Sobon, TFEC bulletins) the table
cites it; `CLAUDE.md` lists what was verified and what was chosen.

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
- `freecad/mortise/joints/`: one small pure Python module per joint type
  (parameters, geometry in a connection frame, validity checks) and the
  registry; adding a type means adding a module there.
- `freecad/mortise/shapes.py`: OCCT solids from the core descriptions.
- `freecad/mortise/features.py`: Member, Joint, Timber and view providers.
- `freecad/mortise/taskpanels.py`, `commands.py`, `init_gui.py`: GUI.
- `spikes/`: the step 1 architecture spikes (kept as evidence).

## Tests

```sh
python3 -m pytest tests              # pure core and joint types, no FreeCAD needed
tests/run_freecad_tests.sh           # headless, joint library and GUI tests in Flatpak FreeCAD
```

The FreeCAD runner caps memory at 2 GB, runs the GUI test under `xvfb-run`
and greps success markers (FreeCAD exits 0 even on exceptions). Logs and
screenshots go to `tests/out/`.

## Licence

LGPL-2.1-or-later, matching FreeCAD. See `LICENSE`.
