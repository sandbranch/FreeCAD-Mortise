# Mortise: timber framing joinery for FreeCAD

A FreeCAD workbench for timber frames joined with mortise and tenon, built
so the joints stay parametric: move, rotate or resize a timber and every
joint on it follows, with no broken dependency graph.

![A small frame: two posts, a girt tenoned into both, a blind-tenoned tie](docs/images/mortise_frame_iso.png)

**Status: step 1 of 4** (see `CLAUDE.md` for the pathway): straight
rectangular timbers and the square-cut through and blind mortise and tenon.
Tested on FreeCAD 1.1.4 (Flatpak) only.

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
- **Mortise and tenon**: select two timbers, **the tenon timber first**,
  then the one that receives the mortise. The task panel edits the joint
  with a live preview of both timbers; *Swap* flips the roles. Double-click
  a joint in the tree to edit it again.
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

The auto values are **placeholders**: simple ratios kept in one table
(`core.PLACEHOLDER_PROPORTIONS`) until step 3 adds swappable joint layout
traditions, which will own these proportions.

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
  parameters, never a shape or a face. Its own shape is the tenon (hidden).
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
joint = features.make_joint(beam, post, Through=False, TenonLength=120)
App.ActiveDocument.recompute()
```

## Code layout

- `freecad/mortise/core.py`: pure Python geometry (no FreeCAD import):
  member frames, joint layout, member plans, conflict detection.
- `freecad/mortise/shapes.py`: OCCT solids from the core descriptions.
- `freecad/mortise/features.py`: Member, Joint, Timber and view providers.
- `freecad/mortise/taskpanels.py`, `commands.py`, `init_gui.py`: GUI.
- `spikes/`: the step 1 architecture spikes (kept as evidence).

## Tests

```sh
python3 -m pytest tests              # pure core, no FreeCAD needed
tests/run_freecad_tests.sh           # headless + GUI tests in Flatpak FreeCAD
```

The FreeCAD runner caps memory at 2 GB, runs the GUI test under `xvfb-run`
and greps success markers (FreeCAD exits 0 even on exceptions). Logs and
screenshots go to `tests/out/`.

## Licence

TODO: not chosen yet.
