# Mortise Workbench: FreeCAD Workbench

## Scope
A workbench with helper functions to build mortise-and-tenon joinery timber frames, with joint layout styles from different global traditions, including brace geometry.

## Benchmarks
- **cadwork**: commercial, dialog-driven joint library applied to solid timber elements, associative to beam axis, CNC/BTL export. `../FreeCAD-Mortise-ref/cadwork/`
- **TimberCAD**: 1998-era AutoCAD add-on (Freeman & Levin). Layer-per-timber-size convention, BPW (Bent/Plan/Wall) construction-plane model. `../FreeCAD-Mortise-ref/TimberCAD/`
- **compas_wood** (Vestartas, EPFL/IBOIS, MIT): open-source, topology-based joint solver. Strongest technical prior art found for the actual joint-generation algorithm. `../FreeCAD-Mortise-ref/compas_wood-EPFL/`
- Dietrich's, SEMA, HSBcad: commercial competitors to cadwork, no local docs (dealer-gated).
- FreeCAD-Timber / Wood-Frame: abandoned; FreeCAD-Timber's author documented failure to keep tenon/mortise pairs parametric without breaking FreeCAD's dependency graph. Cautionary example, not a benchmark.

## Development Pathway
1. **Beam/member primitive + basic square-cut mortise-and-tenon.** Get one joint type fully parametric and associative to the beam axis first: cadwork's core discipline, and the exact thing FreeCAD-Timber failed to solve. Validate the architecture survives repositioning both timbers before adding anything else.
2. **Joint library expansion**: scarf joints, tusk tenon, wedged lap joints, dovetails. Look to compas_wood's topology-based approach to generalize joint geometry rather than hand-coding each type separately.
3. **Joint layout styles from different global traditions**: a swappable "tradition/style" parameter driving proportioning and detail conventions on top of the same underlying joint geometry. None of the commercial benchmarks do this (they're single-tradition); this is the genuinely novel piece.
4. **Brace geometry**: angled, housed/tenoned braces at compound angles. The hardest geometry in the whole scope; compas_wood's polyline-tiling-at-connection-zones approach is the closest prior art.

## Spike: step 1 architecture (done 2026-11-28, FreeCAD 1.1.4 flatpak)

Question: can a mortise and tenon between two beam objects stay fully
parametric and associative to both beam axes without breaking FreeCAD's
dependency graph? **Answer: yes.** Architecture A3 below (Member ->
Joint -> Timber) passed every check, headless and in the GUI. The thing
that broke FreeCAD-Timber is now reproduced and understood.

### What FreeCAD-Timber's failure actually was

Source: the project README (github.com/wood-galaxy/FreeCAD-Timber, GPL-2.0,
cloned to `../FreeCAD-Mortise-ref/upstream-src/FreeCAD-Timber/`): "I've
never been able to make sure that I can make parametric assembly torques
without breaking the DAG." ("Assembly torques" reads as a literal translation of
the French *couples d'assemblage*, meaning tenon/mortise pairs.) The
forum thread (forum.freecadweb.org t=12559) blocks automated fetching,
so it was not read. The code shows the mechanism (`TimberMachinings.py`):

- Machinings are Arch-style children: the cut is put in the beam's
  `Subtractions` (`ArchComponent.addToComponent(beam, m, "Subtractions")`),
  so the beam depends on the machining.
- The machining depends back on the timbers it machines: `Face` is an
  `App::PropertyLinkSub` to a face of the *other beam's final Shape*, picked
  by index (`int(face[1][0][4:]) - 1`), and `Structure` links the beam.
  Beam -> machining -> beam is a cycle, and the face index is also a
  topological-naming hazard because cutting the mortise renumbers faces.
- The author was half-way to the fix: `makeTimberMachiningCut` sets
  `obj.Structure = beam.Base` (the definition, not the result), but the
  face link still points at a final shape, and the tenon command never
  got wired in (`removeFromComponent`, an undefined `beam` in `execute`).

### How FreeCAD 1.1.4 treats a cycle (spikes/probe_cycle.py)

It does not refuse it. A script can assign the cyclic link; `recompute()`
returns normally, executes each object twice, and leaves one object
permanently touched:

```
<App> Document.cpp(2504): The graph must be a DAG.
<App> Document.cpp(2760): probe#B still touched after recompute
A.OutListRecursive raised: DocumentObject::getOutListRecursive(): cyclic dependency detected!
```

`App::PropertyLinkHidden` is **not** a dependency edge at all (`OutList`
empty; changing the target does not recompute the holder).

### Results per architecture

All use the same pure geometry (`spikes/mortise_core.py`) and the same
12-step scenario (`spikes/scenario.py`): through tenon; move post along
and across the beam axis (beam end overlapping, then short of the post);
mortise off centre; beam rotated 90 deg to another face; both sections
changed; both timbers rotated 30 deg together; post rolled back so the
beam enters 30 deg oblique; blind tenon; tenon moved to the other beam
end; whole frame translated; save/close/reopen then edit; undo/redo.
Each step checks: recompute clean (nothing touched or invalid, no cycle),
shapes valid single solids, no interference between final timbers,
mortise void == tenon volume inside the post == T*W*L, void fully
filled, tenon centroid on the beam axis.

| Arch | Model | Result |
|---|---|---|
| A1 | one object per timber holds parameters and links its joints; joint links both timbers (FreeCAD-Timber's shape) | DAG error every recompute: `The graph must be a DAG.` / `a1#Joint still touched after recompute` / `cyclic dependency detected!`. Geometry happened to come out right because the joint reads parameters, but the document is permanently "touched" and every recompute runs twice. Rejected. |
| A2 | as A1 but the back-link is `PropertyLinkListHidden` | No cycle, but stale: after moving only the post, `touched before recompute: ['Post']`, beam never recomputes, `no interference ... (2333333.333333)` FAIL. Rejected. |
| **A3** | **Member** (definition: Start/End/Width/Height/Roll, shape = plain box) -> **Joint** (links two Members, reads only their *parameters*) -> **Timber** (links its Member + its Joints, shape = final machined timber) | **0 failed checks** over all 12 steps, save/reopen, undo/redo (`spike_a3_split.py`). Also 0 failures with the post driven by a Spreadsheet through expressions (`spike_expr.py`). |
| B0 | joint data as JSON on the timbers, partners by object Name, no links | Stale whenever only one timber changes: 16 failed checks (e.g. step 2a interference 2333333 mm^3). |
| B1 | B0 + a document observer "solver" that touches every partner when a timber's geometry properties change | 0 failed checks, including save/reopen, undo/redo and spreadsheet-driven expressions in either object creation order (`spike_b_observer.py`, `spike_expr.py`). Works, but FreeCAD's DAG knows nothing: correctness depends on the observer being installed (a file opened without it behaves like B0), the tree shows no dependency, partners are name strings (copy/paste between documents and deletes dangle). Why expression changes made during recompute still propagated in one pass was not traced. |
| C1 | FreeCAD-Timber reproduced with Arch Structures: machining in the post's `Subtractions`, linking a post face by index | Same DAG error as A1: `The graph must be a DAG.` / `c1#MortiseMachining still touched after recompute`. |
| C2 | Arch Structure as the Member (definition), then Joint -> Timber as in A3 | 0 failed checks (`spike_c_arch.py`). The Structure's own shape coincides with the geometry read from its Placement/Length/Width/Height. |

Frame proof (`spikes/proof_frame.py`, A3): two posts, a girt with tenons on
both ends, a blind-tenoned tie entering post 1 from a second face at
another height. Edited: post 2 moved, post 1 resized, girt raised and
deepened, girt skewed in plan, tie swung 31 deg oblique. 0 failed checks
headless and in the GUI. Screenshot `spikes/out/proof_frame.png`.
Negative case: moving post 2 so the girt axis misses it makes the Joint
`Invalid` with `tenon breaks out of the mortise member (0 of 1466667 mm^3
inside)`, Post 2 stays `Touched`, and moving the girt back clears it.

### Recommendation for step 1: A3, Member -> Joint -> Timber

- Split definition from result. Joints read Member parameters only, never
  any final Shape and never faces, so there is no cycle and no
  topological naming involved (the PushPull TNP crash stays irrelevant).
- The joint, not the member's nominal end point, decides where the
  shoulder is: the tenon member is extended past its end and trimmed at
  the mortise face (cadwork behaviour). Moving a post therefore lengthens
  or shortens the beam automatically.
- One joint updates both timbers from one parameter set; the tenon and
  the mortise cut are the same prism clipped to face-parallel planes, so
  they fit by construction, also for oblique entries.
- Tree: the Timber's ViewProvider claims its Member (hidden), so a user
  sees one object per timber. Proven in the GUI run
  (`tree children of Post1: ['Post1Member']`).
- C2 is the same architecture with an Arch Structure as Member, worth
  keeping as an option for BIM/IFC. Caveat: Arch switches between beam
  and column extrusion by comparing Length and Height, so the Member
  reader must handle both modes (spike only used beam mode).

### Real FreeCAD gotchas found (all verified)

- **Shape placement is dropped inside `execute()`** (`probe_placement.py`):
  assigning a located shape to `obj.Shape` during recompute gives
  `obj.Placement` priority, so a shape that still carries a Placement
  jumps to the origin. Boolean results are baked and hide this; a no-op
  boolean (a member with no joints, a disjoint cut) does not. This bit
  the frame proof (post 2 drawn at the origin). Fix:
  `mortise_core.baked()` (copy, `transformShape(matrix, True)`) on every
  shape assigned in `execute()`.
- A chain of cuts ending empty raised `ValueError: Null shape` in the
  frame proof check code; an isolated repro (`probe_emptybool.py`) did
  not raise. Cause not isolated; avoid relying on empty cut results.
- Downstream of a failed joint, a timber whose only changed input is that
  joint is not marked at all and keeps its last good shape (Girt in the
  negative case). Standard FreeCAD behaviour; the error marker is on the
  Joint.
- GUI screenshots: `QT_QPA_PLATFORM=offscreen` with the flatpak gives
  `No valid GL context found!` and hangs. Works under Xvfb:
  `xvfb-run -a -s "-screen 0 1600x1200x24" flatpak run --socket=x11
  --env=QT_QPA_PLATFORM=xcb org.freecad.FreeCAD script.py`. Use
  `setCameraType("Orthographic")` + `viewIsometric()` + `fitAll()`;
  `SendMsgToActiveView("ViewFit")` is "Unknown view command" here and the
  perspective view rendered clipped.

### compas_wood, briefly (paper in `../FreeCAD-Mortise-ref/compas_wood-EPFL/`)

MIT licence (github.com/petrasvestartas/compas_wood, checked via GitHub
API), so ideas and code are reusable with attribution. Data model from
Vestartas and Weinand, "Joinery Solver for Whole Timber Structures":
Beam (axis, radii, orientation), BeamJoint (joint name, indices of the
two beams, position on each axis), Tile (a joint as unit-space polylines,
categorised end, end-end, side-end, side-side, custom-cut, then sheared,
scaled and plane-to-plane mapped onto the connection zone), Cut
(per-beam negative volume plus tool path), Solver (applies BeamJoints to
Beams). It maps cleanly onto A3: BeamJoint = Joint object, Solver =
Timber.execute, Cut = `JointGeom.tenon`/`mortise_cut`. The reusable idea
for step 2 is the Tile: define each joint type once in a normalised
connection frame (the spike already computes that frame: shoulder point,
face normal, tenon direction, member axes) and map it in, instead of
hand-coding each joint's placement. FreeCAD-Timber is GPL-2.0 and has
nothing worth copying.

### Open questions

- UX: two document objects per timber (Member hidden under Timber). An
  `App::FeaturePython` Member with no Shape would reduce clutter; untested.
- Joint registration writes to both Timbers' `Joints` lists; delete and
  re-link need cleanup code (a Joint `onDelete`, or Timber auto-listing
  from `Member.InList` while keeping a real link for the DAG).
- Several joints on the same member end (e.g. a girt end meeting a post
  and a brace) and two tenons crossing inside one post are not handled.
- Tenon proportions are absolute or simple ratios; the "tradition" layer
  (step 3) should own these.
- B1 propagation of in-recompute expression changes was observed, not
  explained. Not needed if A3 is chosen.
- GUI interaction (task panels, picking two timbers) not attempted; the
  GUI run only proved rendering, tree claiming and recompute.

### Running the spikes

`spikes/run.sh spikes/<script>.py` (headless, memory-capped, prints
`SPIKE-OK` on success; FreeCADCmd exits 0 even on exceptions). Logs of
the runs above are in `spikes/out/*.log`. One FreeCAD at a time.

## Status

### Step 1 built (2026-11-28): workbench package on architecture A3

**Layout** (`freecad/mortise/`, namespace addon like FreeCAD-Knut):
- `core.py`: pure Python, no FreeCAD import. Own `Vec`, `member_frame()`
  (same frame convention as the spike), `JointParams`, `joint_layout()`,
  `member_body()`, `plan_member()`, `conflicts()`. Every solid is a convex
  hexahedron (`Hexa`: four parallel prism edges clipped by two planes), so
  body, tenon, mortise and housing are exact eight-point solids, oblique
  entries included, and the "tenon breaks out" test is a vertex-in-box
  test. Conflicts use a separating-axis test on those hexahedra.
- `shapes.py`: OCCT. `hexa_solid()` (eight points to a solid, no half-space
  booleans any more), `member_shape()` (one fuse of tenons, one cut of
  mortises, `removeSplitter`), `baked()` on everything assigned in
  `execute()`.
- `features.py`: `Member` (App::FeaturePython), `Joint`, `Timber`
  (Part::FeaturePython), view providers, `make_timber()`, `make_joint()`,
  `sync_links()`, `delete_timber()`. Placement hidden on Joint and Timber.
- `taskpanels.py`, `commands.py`, `init_gui.py`: `Mortise_NewTimber`,
  `Mortise_MortiseTenon`, `Mortise_RepairLinks`; icons in
  `resources/icons/`.

**Joint parameters** (Joint properties, 0 = auto): `Through`, `Thickness`,
`TenonWidth`, `TenonLength` (blind), `ThicknessOffset`, `WidthOffset`
(in the tenon member's own y/z, so they mean the same side at either end),
`ShoulderDepth` (housing: the whole section let in, normal depth),
`MortiseClearance` (blind). Read-only results: `ActualThickness`,
`ActualTenonWidth`, `ActualTenonLength`, `EntryAngle`, `TenonEnd`, `Face`.
Auto sizes come from `core.PLACEHOLDER_PROPORTIONS` (width/3, height*2/3,
blind 2/3 of the depth behind the shoulder), one table for step 3 to
replace with the tradition layer.

**Spike open questions, resolved:**
- *Member without a Shape*: done, Member is `App::FeaturePython`. Edits
  propagate through Joint and Timber exactly as before (headless scenario,
  frame, spreadsheet expressions all pass); the tree shows one Timber with
  its Member and its tenon joints underneath.
- *Joint delete/relink cleanup*: tested both options. Deletion needs no
  code at all: `doc.removeObject()` drops the joint from every
  `PropertyLinkList` and undo puts it back (verified in
  `spikes/probe_links.py`, log in `spikes/out/probe_links.log`, and again
  in the headless suite incl. redo). `unsetupObject` and `onChanged(link)`
  fire on removal; there is no App-side `onDelete`. Relink: `Joint.onChanged`
  on `TenonMember`/`MortiseMember` (and `Timber.onChanged` on `Member`)
  calls `sync_links()`, skipped while `doc.Restoring`, `doc.Transacting`
  (undo/redo restores the lists itself) or `obj.Removing`. As a backstop
  the Timber derives the joints it machines from `Member.InList` at every
  recompute, so a joint missing from `Joints` is still machined and
  reported in `Warnings` ("run Mortise > Repair joint links"). Chosen:
  both together; the real `Joints` link is what keeps the DAG honest.
- *Several joints on one member*: a post with mortises from two faces and
  a girt with tenons at both ends work (frame tests). Two joints putting a
  tenon on the same member end raise a clear error on that Timber.
  Interference is reported in `Timber.Warnings`, the Report view and the
  joint task panel, never silently built: tenons colliding inside the
  mortise member, intersecting mortises/housings, a mortise cutting into
  the member's own tenon, and a housing wider than the face it enters
  (oblique entries). Each reported collision was confirmed real with an
  OCCT `common()` in the tests; two 100 mm blind tenons from opposite
  faces of a 260 post do not warn and do not overlap, 170 mm ones do both.
- *GUI interaction*: done (below).

**Verification (2026-11-28, Flatpak FreeCAD 1.1.4):**
- `python3 -m pytest tests`: 21 passed (core only).
- `tests/run_freecad_tests.sh`: headless 399 checks, 0 failed
  (`MORTISE_HEADLESS_OK`): the spike's 12 steps plus explicit sizes,
  offsets, clearance and housing, save/close/reopen, undo/redo, Member type,
  joint delete + undo/redo, relink + undo/redo, missing-link backstop and
  repair, frame with edits and the negative case, conflicts, two tenons on
  one end, `delete_timber`, no Placement jump, spreadsheet-driven member.
  GUI 54 checks, 0 failed (`MORTISE_GUI_OK`), and no Python traceback in
  FreeCAD's output: New timber from an edge, from two vertices and from
  picked points (the click handler is driven, not a real mouse click),
  cancel leaves nothing; Mortise and tenon with live preview, cancel,
  wrong order fixed by Swap, blind; one undo step per command; edit by
  `setEdit`; undo/redo; tree claiming; conflict text in the panel; Cancel
  of an edit reverts everything done meanwhile; `Std_Delete` on a timber
  removes its member and joints via `onDelete`. Screenshot
  `docs/images/mortise_frame_iso.png` (checked by eye: through tenon end
  visible on post 2's outer face) and `tests/out/mortise_post1_detail.png`
  (post 1 alone, through and blind mortises open).

**Gotchas found while building:**
- `getStandardButtons()` must return the flag itself; `int(Ok | Cancel)`
  raises under FreeCAD 1.1's PySide6 (FreeCAD then silently falls back,
  so only the stdout traceback shows it). The runner now fails the GUI
  test on any traceback in FreeCAD's output.
- pytest collects `fc_*_test.py` by its default pattern and would
  overwrite their logs; `tests/conftest.py` ignores `fc_*.py`.
- Housing on an oblique entry: the shoulder sits where the axis meets the
  face, so the let-in section can overhang the face edge. That is reported,
  and the test volume formula is skipped for it.

**Open questions:**
- Discovery as an installed addon (FreeCAD scanning `Mod/*/freecad/*/init_gui.py`)
  is assumed from the Knut layout; the tests import `init_gui` directly.
  Not yet checked by installing into the Flatpak's Mod directory.
- Editing a timber means editing its Member (child in the tree) or
  double-clicking the Timber (section/axis panel). A Timber that mirrors
  its Member's properties would be friendlier; not done.
- Real 3D clicking in the New timber panel is untested by automation (only
  the handler). Snapping is basic (vertex, near edge end, else the point
  under the cursor or on the view plane).
- A member end carrying a tenon and also receiving a mortise near that end
  (girt end with a brace) should work (conflict check covers a mortise
  hitting the tenon) but has no dedicated test yet. A member end meeting
  two members (post foot into a sill corner) is refused, not modelled.
- Pegs/drawbore, haunches, relish, reduced shoulders and wedges: step 2/3.
- C2 (Arch Structure as Member, for IFC) not implemented; still an option.
- Licence: TODO in `package.xml` and README (David decides).
