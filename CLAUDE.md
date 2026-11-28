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
- Licence: LGPL-2.1-or-later (David, 2026-11-28), `LICENSE` added.

### Step 2 built (2026-11-28): joint library on a joint type system

**Architecture.** `freecad/mortise/joints/` holds one small pure-Python
module per joint type plus a registry (`joints/__init__.py`: `TYPES`,
`get`, `for_kind`, `layout`). A type declares:
- `USES`: its parameters, names from one shared schema `joints.PROPS`
  (kind, group, doc, default). Every Joint carries every property; the
  ones the current type does not use are hidden (editor mode), so type
  switching, undo/redo and old files need no dynamic property juggling.
  Step 1 names and groups are unchanged; a step 1 file opens as a
  `MortiseTenon` joint.
- `KINDS`: the connection kinds it can join, member a first.
  `core.connect(a, b)` classifies a pair from parameters only:
  `end-side` / `side-end` (a member counts as "side" when the partner's
  section lies inside its length, clear of both ends), `side-side`
  (crossing), `end-end` (corner), `collinear`, `parallel`. `accepts()`
  answers ok / swap / no, and the GUI offers only fitting types.
- `layout(a, b, p, conn)`: returns a `JointResult` with one
  `core.MemberCut` per member (end trim plane, exact added solids, cutting
  tools that overshoot faces by 1 mm, exact removed regions, the partner's
  solids sitting in this member's voids) plus loose parts (pegs, wedges),
  a summary, result values and named expected volumes for tests. It raises
  `ValueError` with a readable message when the joint cannot be made and
  puts softer problems in `warnings`.
The Timber only sees MemberCuts (`core.plan_cuts`), so it knows nothing
about joint types; `core.cut_conflicts` checks interference between all
joints on a member generically. Geometry is written once per type in a
connection frame, `core.Frame` (affine: origin and three axes that need
not be orthogonal), and mapped in: the compas_wood Tile idea. Example: the
lap zone is a plain box in the frame (a.x, b.x, n), which shears it onto
any crossing angle. Solids are convex hexahedra (`Hexa`, unions of them
where needed), general convex polyhedra (`Poly`) and cylinders (`Cyl`,
exact in OCCT, a circumscribed 16-sided prism for the pure-Python SAT
test, conservative by about 2 % of the radius). No OCCT fallback was
needed for conflicts.

Commands: `Mortise_Joint` (new: any two timbers in any order, picks the
first fitting type and orders the members for it; parallel pairs get a
Report view message and no panel) and `Mortise_MortiseTenon` (step 1
shortcut, selection order decides the roles). The joint panel shows the
topology, a type combo with only the fitting types (a non-fitting current
type is listed as such), rows rebuilt from `USES`, Swap, live preview.

**Joint types and sources.** Research by a subagent; quotes were read in
the sources, figures marked chosen were not found anywhere.
Main open source: Jack Sobon, *Historic American Timber Joinery: A
Graphic Guide* (NCPTT 2004, originally TFG journal articles),
web.archive.org/web/2008id_/http://www.ncptt.nps.gov/pdf/2004-08.pdf.
- *Mortise and tenon* (`MortiseTenon`): step 1 geometry unchanged. Housed
  (shouldered) M&T was already covered by `ShoulderDepth` (Sobon p.2:
  housing "commonly 1 in."; girders "half-inch or less"); no separate type.
- *Drawbored pegs* (on `MortiseTenon`): holes square to the tenon cheeks
  (Wikipedia "Mortise and tenon": peg "through ... the mortise side wall
  and tenon"), through the whole mortised member; tenon hole moved toward
  the shoulder by `DrawboreOffset`, default 1/8 in. (Beemer, Fine
  Homebuilding 2012, "offset the peg hole on the tenon about 1/8 inch";
  TFG tests used 1/8 in.; Timber Frame HQ: 1/16 hardwood, 1/8 softwood).
  Diameter auto T/2 (TFG tests: 1 in. pegs, 1.5 to 2 in. tenons). Edge
  distance auto 2.5 D (TFEC research report 92 table 2-3: 2 D oak/SYP,
  2.5 D Douglas fir; chosen 2.5). Relish under 2 D and spacing under 2.5 D
  (same table) are warned, not refused. Pegs are spread evenly across the
  tenon width (chosen; Sobon notes pegs are often staggered, not modelled).
  The loose peg is straight, so it overlaps the tenon by the drawbore.
- *Tusk tenon* (`TuskTenon`): the keyed through tenon meaning (TFEC
  Bulletin 2018-08A "Keyed Through Tenon Joints"; Woodsmith; Woodcraft;
  Kirby). Key through the tenon thickness (TFEC notation) or its width
  (`WedgeThrough`). Taper 1 in 12 (TFEC "1:12 or shallower"). Hole length
  along the tenon 1.1 T (TFEC key depth >= 1.1 T). Hole width a third of
  the tenon width, projection 2.5 T (Rettie: "4 or 5 inches to spare" on
  2 in. tenons) and the hole's inner side 1/16 in. inside the far face are
  chosen (every source says "slightly inside", none gives a figure). Less
  than 1/2 in. beyond the hole is warned (Woodsmith). The British floor
  framing tusk tenon (tenon 1/6 of the joist depth with a bearing tusk
  below and a horn above; Fidler, *Notes on Building Construction*;
  Newlands 1880) is a different joint and not modelled.
- *Half lap* (`HalfLap`): cross lap, end (corner) lap and tee lap by
  topology. Wikipedia "Lap joint": half of each removed when the members
  are equal, the joint "the thickness of the thickest member". With
  unequal or offset depths the lap plane defaults to the middle of the
  shared depth (chosen; no source gives a split rule) and the deeper member
  keeps a bridge below or above (a dado). Angles other than 90 deg work
  (no source found on angled laps). Members must have a face square to
  the plane of both axes, else a clear error.
- *Splayed scarf* (`Scarf`): splayed scarf with square butts (Sobon
  pp.46-50: square abutments "typically 1 1/2 in. or 2 in.", pins for
  tension; his Fig. 7 has four pins). Length auto 4 x depth (Sobon's
  halved and bladed scarf, the only length ratio found; okkake daisen
  tsugi test specimens were 2 to 2.67 x depth); butt auto 1 1/2 in. capped
  at a quarter of the depth. Pins run through the depth so they cross the
  splay. Stop-splayed, undersquinted, tabled, wedged and bladed variants
  are not modelled.
All figures sit in `core.PLACEHOLDER_PROPORTIONS` with their source.

**Verification (2026-11-28, Flatpak FreeCAD 1.1.4):**
- `python3 -m pytest tests`: 38 passed (21 step 1 core unchanged, 17 in
  `tests/test_joints.py`: topology kinds and offers, cylinders and the
  affine frame, pegs incl. oblique, tusk geometry and errors, laps at 60
  deg and unequal depths, end/tee trims, scarf halves and errors).
- `tests/run_freecad_tests.sh`: step 1 headless 399 checks unchanged, 0
  failed. New `tests/fc_joints_test.py` 435 checks, 0 failed
  (`MORTISE_JOINTS_OK`): per type a scenario of moves, rotations (90 deg
  into another face, 30 deg oblique, 60 and 70 deg laps, a 3D diagonal
  scarf), section changes and option changes, each step with a clean
  recompute, valid single solids, zero interference between the timbers
  and the type's volume bookkeeping: pegged M&T (drawbore measured on the
  final shapes' cylinder axes: 3.1750 mm toward the shoulder; post void =
  mortise + peg holes; beam = body + tenon - holes), tusk (post void =
  tenon inside + the wedge hole sliver inside the far face; beam = body +
  tenon + projection - wedge hole; wedge touches neither timber and its
  inner face lies on the far face), laps (both timbers together == union
  of the trimmed bodies, so the zone is filled exactly once; removed ==
  zone area x cut depth; one connected solid), scarf (both together ==
  section x end-to-end length - peg holes; each half w L h / 2). Negative
  cases: peg into the shoulder, peg leaving through the entry face,
  projection too short, rolled lap member, unequal scarf sections, scarf
  between post and beam. Type switching with only the type's parameters
  visible; one document with every type saved, closed, reopened, edited
  (GirtR grew by exactly the 300 mm post 2 moved), undo/redo of an edit
  and of a type switch (tusk to M&T and back).
  GUI 80 checks (54 step 1 unchanged + 26), no traceback: `Mortise_Joint`
  orders a side-first selection itself, offers M&T / tusk / half lap for
  end to side, only half lap for crossing and corner, only scarf for
  collinear, nothing (no panel, no object) for parallel; type switch
  rebuilds the rows; wedge shown; combo and checkbox rows drive the joint;
  one undo step "New joint"; edit by setEdit and Cancel restores.
  Screenshots `docs/images/joint_{tusk_tenon,drawbore_pegs,cross_lap,
  end_lap,scarf}.png` (assembled plus an exploded copy, cropped to the
  joint), looked at: wedge through the projecting tenon and the tapered
  hole; two peg holes in post and tenon; lap notches; splay, butts and
  four pin holes.

**Found while building:**
- A peg square to the cheeks on an oblique entry can leave the post
  through the entry face, under the beam's shoulder (the first test run
  caught it as a 60 mm^3 overlap of a plain pin with the beam). Now an
  error with advice (deeper `PegDistance`). And a flat cylinder end meeting
  a face obliquely pokes out by r tan(angle): hole tools now overshoot by
  that plus 1 mm, and the loose peg stops that much short.
- `core.connect` treats a member running past the partner's far face as
  a crossing, so a beam end that overshoots a post is offered only a cross
  lap; the M&T layout itself stays as permissive as in step 1.

**Open questions:**
- Stop-splayed, undersquinted, tabled, wedged and bladed scarfs; the
  British tusk tenon with a bearing tusk; staggered pegs (Sobon); folding
  wedge pairs; dovetail laps and wedged laps from the pathway list.
- The tusk tenon's wedge hole draw (1/16 in.), hole width and projection
  are chosen, not sourced; a TFG member's practice would settle them.
- Unequal lap depths: the lap plane at the middle of the shared depth is a
  choice; trade practice may prefer cutting the shallower member less.
- Scarf length 4 x depth is long for a splayed scarf (Sobon's figure is
  for the halved and bladed scarf); the Japanese okkake tests used 2 to
  2.67 x depth. Step 3's tradition layer should own this.
- The scarf and lap need the members' faces aligned (equal sections,
  faces square to the lap plane); rolled or tapered members are refused.
- Link names stay `TenonMember` / `MortiseMember` for every type (file
  compatibility); the panel shows type-specific role names. A rename with
  migration could come with step 3.
- The tusk wedge and the pegs are drawn as the Joint's shape, not as
  separate objects (no BOM entry per peg yet).
