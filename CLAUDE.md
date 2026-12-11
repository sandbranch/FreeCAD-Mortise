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

## Source for step 3: TRADA, *Green oak in construction* (read 2026-11-28)

David decided (2026-11-28) to use the TRADA standard for now: Peter Ross,
Christopher Mettem, Andrew Holloway, *Green oak in construction*, TRADA
Technology 2007, ISBN 978-1900510-45-5 (his copy: `~/store/Nextcloud/
Library/Books/Architecture/Timber Frame/Green Oak in Construction.pdf`,
186 PDF pages, text-extractable). Copyrighted: only dimensional rules and
facts are taken, with page numbers, paraphrased; no text passages, figures
or page images go into the repo. **Page numbers below are the book's
printed numbers; PDF page = printed page + 1.**

What kind of source it is: the book says itself (p9) that it is not a
manual of framing techniques. It is a design guide (procurement, grading,
movement, enclosure, case studies). Joint geometry is in one section,
5.3.1.6 *Framing joints* (pp48-52), mostly as drawings without
dimensions, plus one fully dimensioned test joint (Fig AIII.1, p163).
Figures were looked at as rendered images (pdftoppm), not only as text.
So most TRADA "rules" below are typical values or a worked example, and
many joints are described without any proportion.

Kinds: **rule** = a design rule the book states; **typical** = a usual
value it gives; **example** = read off one dimensioned joint or figure;
**description** = the joint is shown or named, no numbers; **fact** =
material data.

| Topic | What the book gives | Page | Kind |
|---|---|---|---|
| Joints in general | all timber, load carried by interlock, pegs tighten and lock | p48 | description |
| Mortise and tenon | compression through the shoulders, shear by the tenon's side bearing; pegs (seasoned oak) draw the frame together | p48, Fig 5.22a-b | description |
| Pegs in M&T | dowel 19 mm, edge distance 19 mm, draw boring offset typically 3 mm | p48 Fig 5.22b | typical |
| Test joint (pull-out) | post 200 x 200, beam 150 deep x 100 wide; tenon 38 thick, set 38 from the face, 89 long, full beam depth (no top/bottom shoulders), 10-15 mm clearance at the tenon end; one 19 mm peg at mid depth (75/75), 3 mm draw, hole one peg diameter from the shoulder | p163 Fig AIII.1 | example |
| Test joint strength | 15 joints failed at 6-8 kN; characteristic about 5 kN short term, 1.5-2 kN permissible long term; slip under 1 mm at working load; tapered pegs weaker than die-driven or turned | p163 | fact |
| Through M&T | only moderate loads (limited bearing on the lower mortice wall, shear) | p48 | description |
| Housed (shouldered) tenon | late medieval improvement, still preferred: tenoned end let into the post for bearing; with unequal members or two beams entering at right angles the beam ends are reduced in breadth. No housing depth given | p48 Fig 5.22c | description |
| Brace | another M&T variant. Figure: tenon end cut parallel to the post face, the edge on the acute side cut square to the face (not running on at the brace angle), two pegs | p48 Fig 5.23 | description (figure) |
| Brace tenon draw boring | photo of a raking brace being drawbored | p52 Fig 5.34 | description |
| Braces generally | in opposing pairs, because a pegged joint has little tension capacity; the compression brace does the work | p39 | rule |
| Peg making | cleft from a green butt, shaved, then dried before use; a large peg 300 mm (12 in.) long, 25 mm (1 in.) tapering to 20-22 mm near the point; 19 mm (3/4 in.) usual; die-driven pegs follow the grain without taper | pp51-52 | typical |
| Draw boring | tenon hole about 1/8 in. (3 mm) nearer the shoulder; driving the peg pulls the shoulders tight. Laps: a square peg driven in a round hole instead | p52 | rule |
| Edge distance | timber between peg hole and face usually one peg diameter; engineers find it small, but an oak peg is not steel, and keeping it small stops shrinkage loosening the peg | p52 | rule |
| Peg functions | draw and hold the joint tight, frame robustness, occasionally tension (arch-braced collar) | p51 | description |
| Automated framing | turned (often kiln-dried white oak) dowels; draw boring sometimes left out (disputed); semicircular mortice ends | p58 | description |
| Notched lap | small tensile strength through the notch, usually not calculated | p49 Fig 5.24 | description |
| Wedged dovetail tenon, wedged through tenon | end laps with more tension; the wedge tightens strongly, gives bending and tension resistance; both wedges can be re-driven to take up shrinkage | p49 Figs 5.25, 5.26 | description |
| Tie beam to wall plate | lapped dovetail or a simple cog | p49 Fig 5.27 | description |
| Collar brace | several pegs, but the thin tenon can split along the peg line; modern framers add a bolt | p49 Fig 5.28, p46 | description |
| Scarf placement | at low bending stress, e.g. near a brace support; mainly shear there | p50 | rule |
| Shear scarfs | bridle scarf, simple side-halved scarf | p50 Fig 5.29 | description |
| Bending scarfs | need a longer overlap: edge-halved scarf with bridled abutments, face-halved and bladed scarf (stiffer, keeps full depth throughout); both depend on peg shear, about 15-25 % of an unjointed section. No lengths given | p50 Fig 5.30 | description, fact |
| Top plate splice | near the post head tying joint but not inside it | p115 Fig 9.4.6 | rule |
| Counter-bladed scarf | long, in bridge carriage beams, kept away from midspan | p139 | description |
| Feather scarf 1:7 | gridshell laths, not frame timber | p131 | example (not framing) |
| Tie beam lap dovetail assembly | post widened at the head (jowl) to take tie and plate; the dovetail shrinks and may start a split in the post head; modern framers use a cog instead | p50 Fig 5.31 | description |
| English tying joint | tie beam, plate and jowl post joined by M&Ts, half dovetail lap between tie and plate; draw-bored riven pegs | p116 | description |
| Jowl post | thickened head from the root flare of the butt, grain following the jowl; cut by hand even in automated shops | pp57-58, p116 | description |
| Polygon (Globe) | tie over the post head, wall plates tenoned into the tie from both sides | p105 Fig 9.1.3 | description |
| Jetty assembly | the tying detail used twice (under the jetty beam and inverted as a post base); anchor the joist ends against uplift | p50 Fig 5.32, p45 | description |
| Tension joints | half dovetail wedged through-tenons where there is tension (interrupted tie to post) | p116 | description |
| Truss joints | king post to tie: long double-pegged or through tenon; gib and cotter takes up shrinkage | p52 Figs 5.35-5.37 | description |
| Wall plate joints | plates scarfed (bridle scarf in Fig 5.33) away from the frame posts | p51 Fig 5.33, p105 | description |
| Shrinkage | green to about 10-12 %: radial about 4.5 %, tangential about 7 %; along the grain about 0.15 %, ignore | pp24-25 | fact |
| Net shrinkage | across the grain about 4 % of the face size on average (fissures absorb some) | p54 | rule |
| Drying time | 100-200 mm members dry in a heated building in 5-8 years; old rule a year per inch | p54, p28 | fact |
| Settlement | cumulative upwards; some 1.25 m of cross grain timber gives about 50 mm | p54 Fig 5.41 | fact |
| Joint shrinkage | a drawbored peg's grip takes up the small shrinkage of a square-cut joint; splayed brace and rafter ends open a tapering gap; dovetails loosen | p55 Fig 5.42 | rule |
| Exposed joints | inverted brace-to-post joints trap water; outside, use open-bottomed or vented mortices | p55 Fig 5.43, p92, p139 | rule |
| Bridge joints | 0.1 % longitudinal shrinkage assumed outside; oversized holes for bolts; housed (not mortised) handrail posts | p137 | example |
| Fissures | grading limit: end splits no longer than the larger section size and clear of joints; drying fissures rarely reach past half the section | p157, p28 | rule, fact |
| Sections | bending members square or nearly square to limit drying distortion | p40 | rule |
| Defects near joints | knots, short and wild grain kept out of joint regions | p60, p69 | rule |
| Fire | pegged joints do not shorten fire resistance | p42 | fact |

Not in the book: splayed scarf, tusk (keyed) tenon proportions, half lap
proportions, tenon thickness as a rule, housing depths, scarf lengths,
blade sizes, peg spacing. Where TRADA is silent the TRADA profile falls
back to the step 2 placeholder value and the code says so
(`traditions.TRADA.status(key)` returns "inherited").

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

### Step 3 started (2026-11-28): traditions, TRADA green oak, brace, halved scarfs

Source: TRADA *Green oak in construction* (2007), David's decision; what it
gives per joint is in "Source for step 3" above.

**Tradition layer** (`freecad/mortise/traditions.py`, pure Python). A
`Tradition` answers every auto proportion and detail convention through
one call, `get(key, **context)`; each `Rule` carries a status (sourced,
example, chosen) and its source, and a tradition falls back to its base
for keys it does not define (`status(key)` then says "inherited"). Joint
types no longer read `core.PLACEHOLDER_PROPORTIONS`; `core.joint_layout`
takes the tradition. Profiles: **Placeholder (step 2)** (exactly the step
2 values) and **TRADA green oak (UK)** (19 mm pegs, hole centre 1.5 D from
the face, 3 mm drawbore, 4 % cross-grain shrinkage, Fig AIII.1 tenon:
38 mm thick at most half the width, full depth, 89 mm blind at most 2/3 of
the room, 12.5 mm clearance; tenon face distance 38 mm; book-silent keys
inherited).

**Where the setting lives, and why.** A `Tradition` enum on every Joint,
defaulting at creation from a document-level setting (`doc.Meta
["MortiseTradition"]`, saved in the file; Mortise > Joint tradition) or,
without one, TRADA. Chosen over a live document-wide property that joints
follow, because: a tradition is a design decision recorded with the joint,
so changing a default never silently re-proportions joints already drawn
(switching all of them is one explicit action, `set_default_tradition(...,
joints_too=True)`, one undo step); a frame can mix traditions (a repair in
another style, a UK frame with one Japanese joint); copy/paste between
documents keeps a joint's look; and there is no extra link in the DAG. A
per-frame setting needs a Frame object, which does not exist yet; the
Meta default is where a future Frame object's setting would slot in.
Verified: the Meta change itself is not recorded by FreeCAD's undo (log:
`UndoNames` empty after setting only the default); joint switches are.

**Old files.** On restore, a Joint without the Tradition property gets
"Placeholder (step 2)". Two auto semantics changed, both migrated:
`DrawboreOffset` 0 meant "no drawbore" and now means auto (a stored 0
becomes `PlainPinned` = True), `MortiseClearance` 0 is now auto (the
placeholder's auto is 0). Fixture `tests/fixtures/step2_joints.FCStd`
(made by `make_step2_fixture.py` at cf3b0e6) opens with all eight timber
volumes equal to the step 2 values to 1e-6 mm^3, also after a forced full
recompute and save/reopen. Step 1 and 2 suites pin new joints to the
placeholder (`fc_common.pin_legacy()`) and pass unchanged.

**New properties:** `Tradition`, `TenonFace` (Centred / +y face / -y face:
the tradition's face distance; the member frame's y is not a consistent
"outside of the wall" across members, so it is not applied by default),
`PlainPinned`, `TenonDepth` (brace), `ScarfEnds`, `BladeLength`,
`BladeThickness`; result `Drying`.

**Peg and drying checks** (item 4), warnings, TRADA only (the placeholder
returns None for these rules, so step 2 warnings are unchanged): less than
one peg diameter of timber from a hole to the mortise face, the tenon's
edges, between holes (centres 2 D, chosen) or the tenon end (relish 1.5 D);
drawbore less than 4 % of the face-to-peg distance (the draw would be lost
to drying; derived from p54 and p55, e.g. a peg 90 mm into a 300 post
warns, 70 mm does not); halved scarf hole to tip. `Drying` notes: member
depth shrinkage, face-to-peg shrinkage vs draw, the brace shoulder gap
(4 % of brace depth / cos of the entry angle), wedge re-drive (tusk).

**New joint types** (registry order keeps the step 2 types first):
- `BraceTenon` (Fig 5.23): brace in the frame plane; tenon tile
  (nu, mu) = (0, mu_lo), (0, mu_hi), (L, hi(L)), (L, lo(L)), the edge on
  the side the brace leans to cut square, the other along the slope, end
  parallel to the face, full brace depth; one convex hexahedron.
  Errors: brace out of the plane or rolled, tenon too deep for the angle
  (the two edges meet), peg holes breaking into an edge. The Joint command
  offers it first for ends more than 10 deg off square.
- `HalvedScarf` (Figs 5.29b, 5.30): face- or edge-halved; ends bladed
  (thin full-depth blade on each tip into a slot in the other abutment),
  bridled (tongue on each abutment, tip forked over it) or plain; Auto =
  the book's pairings. TRADA prefers it for collinear pairs
  (`preferred_scarf`). Length 4 x depth (Sobon), blade a quarter of the
  depth long and half the stock it is cut from thick: chosen.

**Verification (2026-11-28):**
- `python3 -m pytest tests`: 56 passed (38 step 1/2, 11
  `test_traditions.py`: the Fig AIII.1 joint rebuilt from the TRADA profile
  to the book's numbers (38 / 150 / 89, clearance in 10-15, 19 mm peg, 19 mm
  of timber to the face, 16 mm to the shoulder in the tenon, 75/75, no
  warnings), Fig 5.22b, face convention, overrides, peg and drying checks;
  7 `test_step3_joints.py`).
- Flatpak FreeCAD 1.1.4, `tests/run_freecad_tests.sh`: headless 399,
  joints 435, step 3 284 checks (new `fc_step3_test.py`), GUI 100 checks,
  all 0 failed, no traceback. Step 3 suite: M (fixture migration), D
  (document default, save/reopen, undo/redo of a switch, switch all), A
  (Fig AIII.1 measured on the OCCT shapes: tenon 38 x 150 x 89, mortise
  101.5 deep, hole radius 9.5, 19 mm to the face, tenon hole 16 mm from the
  shoulder), B (brace: 45, 30, 60 deg, falling mirror, sections, frame
  turned 90 deg, explicit depth/clearance/offset, square entry, two
  negative cases; per step clean recompute, zero interference, post void ==
  tile + peg holes, brace == body + tile - holes, void - inside ==
  clearance + holes, a square mortise end and a sloping one found on the
  final shape), H (face-halved bladed, edge-halved bridled, edge bladed,
  plain, face bridled, flips, offsets, 3D diagonal, sizes, negative; union
  == section x span - holes, each piece == body + half without pegs, the
  blade reaching exactly its volume past the abutment), R (save, reopen,
  undo/redo).
- Same headless and GUI suites on the official FreeCAD 1.1.4 AppImage
  (extracted, as in the workflow): 399 / 435 / 284 / 100 checks, all
  passed. `.github/workflows/test.yml` mirrors those commands (checkout@v7,
  setup-python@v7, cache@v6, upload-artifact@v7); not run on GitHub yet.
- Screenshots (`docs/images/joint_brace_tenon.png`, `_iso`,
  `joint_face_halved_scarf.png`, `joint_edge_halved_scarf.png`,
  `joint_trada_aiii1.png`), looked at and compared with the book: the brace
  section shows the tenon end parallel to the face, the acute-side edge
  square (the brace rises here, so it is the upper edge; Fig 5.23 has a
  falling brace and the lower edge square: the same rule mirrored), two
  pegs in a line along the post, clearance at the mortise end. The AIII.1
  section shows the full-depth tenon in the 200 post with one peg at mid
  depth near the face and the end clearance, as in Fig AIII.1's side view.
  The face-halved scarf shows the halving on the top face with a slot
  near each abutment holding the other piece's blade (cf. Fig 5.33 "face
  edged scarf", where the slot shows on the top face); the edge-halved one
  shows the stacked halves with a tongue on each abutment and forked tips
  (cf. Fig 5.30a). Blade proportions differ from the drawings, which give
  none.

**Open questions / left:**
- Tie beam to wall plate (lapped dovetail, cog: Fig 5.27, p50), the jowl
  post (needs a member with a widened head) and the English tying joint
  (three members: post teazle tenon into the plate, tie lapped over the
  plate, post tenon into the tie) are not built. The cog is the next
  candidate: the book says modern framers prefer it to the dovetail.
- Bridle scarf (Fig 5.29a), notched lap (Fig 5.24), wedged dovetail tenon
  (Fig 5.25), collar brace with several pegs (Fig 5.28) not built.
- Housing depth, scarf lengths, blade sizes, tusk sizes: the book gives
  none; still placeholder or chosen.
- The brace is limited to the frame plane and a straight brace; curved
  braces (common in the book's frames) and compound angles are step 4.
- TRADA tenon 38 mm is one test joint applied as the default; a framer's
  usual rule (e.g. 50 mm tenons in heavier members) would refine it.
- `Through` stays explicit (default through); TRADA's blind default
  appears only when Through is off. A tradition-owned default for booleans
  would need an "Auto" enum.
- The Actions workflow has not run on GitHub (David pushes); apt package
  names for the Xvfb step were not tried on a runner.


### Step 3 continued (2026-11-28): tie laps, jowl post, English tying joint, bridle scarf, notched lap

**CI.** The first GitHub Actions run of `.github/workflows/test.yml` (push
of 882320b) passed with no workflow changes: pytest 56 passed; headless
399, joints 435, step 3 284 and GUI 100 checks on the extracted 1.1.4
AppImage under Xvfb, all with their success markers
(https://github.com/sandbranch/FreeCAD-Mortise/actions/runs/46195639133).
The apt list for Xvfb/GL was enough on ubuntu-latest. The workflow now
also runs `fc_tying_test.py` (committed locally, not pushed: it needs the
new code).

Book re-checked for this round (pp48-52, p105, p116, glossary pp173-177,
figures rendered at 400 dpi): Fig 5.27 (tie beams: a dovetail, b cog),
Fig 5.31 (tie beam lap dovetail assembly: jowl post with a low tenon into
the plate and a taller one from the jowl into the tie, the tie's dovetail
over the plate), Fig 5.29a (bridle scarf), Fig 5.24 (notched lap), Fig
5.28 (collar brace). Glossary p174: a cogged joint is one where a member
is supported on another it crosses and part of the width of one is housed
across the grain in the other; p173: bridle joint = a slot in one end
fitting over part of the other member. p116: the English tying joint has
a *half* dovetail lap between tie and plate; Fig 9.4.7 (photo) is not in
the PDF edition. Still no dimensions for any of these joints, and none
for housing depths, scarf lengths or blades (item 5): those stay chosen,
now including cog width (plate / 3), dovetail width (tie x 3/4) and
splay (1 in 6), bridle scarf length (2.5 x depth), tongue (width / 3) and
abutment splay (1 in 2), notched lap reach (post / 2) and notch (a third
of the brace's footprint on the post edge), jowl full length 300 and
taper 600 (Member defaults). Sourced and new in the TRADA profile:
`preferred_tie_lap` = Cog (p50) and `peg_line_note` (p49).

**New joint types and options** (registry order: step 2, step 3 brace and
halved scarf, then Cog, LappedDovetail, BridleScarf, NotchedLap):
- `Cog`, `LappedDovetail` (`joints/tie_lap.py`): topology side-side
  crossing (or the tie's end lying over the plate) at different heights;
  the upper member is the tie whatever the selection order. The overlap
  in height over the crossing footprint is shared out once (affine frame
  as the half lap). `LapDepth` = plate housing depth (auto the whole
  overlap, less leaves a tie seat). Cog: a band of the plate (`CogWidth`,
  `CogOffset`) stands into a slot across the tie. Dovetail: trapezoid
  widening towards the tie's nearer end (so the tie cannot slide inwards
  off the plate), `DovetailWidth`, `DovetailSlope`, `DovetailSides` One =
  half dovetail. Drying note: the dovetail narrows 4 % of its width and
  loosens (p50, p55). The Joint command picks the cog for a raised
  crossing (tradition `preferred_tie_lap`), the half lap for a level one.
- Jowl post: `core.Jowl` on `MemberFrame` (Member properties `JowlSize`,
  `JowlLength`, `JowlTaper`, `JowlFace`, `JowlEnd`; size 0 = none, so old
  files are unchanged). `core.jowl_solid` is a trapezoid prism running on
  past the head and clipped by the body's own end planes
  (`core.clip_convex`, a convex polyhedron clip), so the jowl follows end
  cuts and extensions. `MemberFrame.contains` counts the jowl; OCCT builds
  `core.Poly` solids now (`shapes.poly_solid`); `shapes.member_solid` =
  body + jowl. Geometry from parameters only (A3 intact).
- Mortise and tenon: `TenonFace` Jowl (centred in the jowl, as wide as it
  along the jowl axis), `TenonAlign` "Mortise member axis" (the layout runs
  in `MemberFrame.turned()`, y and z swapped, so the tenon's long side runs
  along the member it enters; default Member keeps step 1 geometry),
  `NotchAround` (the tenon member keeps its own end and loses the mortise
  member's box over its reach: `MemberCut.pre_subs`, cut before the tenons
  are fused, so the tenon itself survives).
- English tying joint: **three pairwise joints, not a three-member
  joint.** `features.make_tying_joint(post, plate, tie)` (any order,
  `tying_roles` finds them; command Mortise_TyingJoint, one undo step):
  post to plate M&T blind, turned, NotchAround; post to tie M&T blind,
  TenonFace Jowl, turned, one drawbored peg; tie over plate Cog (or the
  half lapped dovetail). Why: every joint still links exactly two Members
  and reads only their parameters, so the DAG is unchanged (no new link
  kind, no Timber logic for three-way cuts, no migration); each piece is
  an ordinary joint the user can retype or edit (cog to dovetail is one
  property). The coupling at the post head (two shoulder levels: the plate
  underside for the outer section, the tie underside for the jowl) comes
  out of the composition: NotchAround cuts the plate's volume out of the
  post, the tie tenon's shoulder trims the post end. Inconsistency is
  caught by the existing per-member conflict checks, verified: the tie
  tenon moved back onto the post axis is reported on the post as "notch of
  TyingPostPlate cuts into the tenon of TyingPostTie"; a cog housing moved
  over the plate's teazle mortise is reported on the plate. What a
  three-member joint would add: coordinated auto proportions (e.g. tenon
  offsets from the plate's inner face rather than the jowl); not needed so
  far because the jowl tenon is placed from the post's own jowl.
- `BridleScarf` (`joints/bridle_scarf.py`): tongue (full depth, middle of
  the width) on one end, fork on the other; abutments splayed through a
  sheared affine tile (third axis v + d / n), so the bodies end on leaning
  planes and no cutting tools are needed except peg holes; staggered pegs.
- `NotchedLap` (`joints/notched_lap.py`): brace on a post face, the lap a
  convex polygon (brace strip, end line parallel to the post, shoulder
  square to it) swept over the sunk depth (`core.Poly`); the brace is
  trimmed at the end line and loses the band above the shoulder; one peg.
- Collar brace (Fig 5.28): no new type; it is a brace tenon at a shallow
  angle. With 3 or more pegs the TRADA summary adds the p49 caution
  (thin tenon splits along the peg line, modern framers add a bolt). Three
  19 mm pegs fit a 25 deg brace without warnings; four or five trip the
  one-diameter edge rule with evenly spread pegs. The bolt is not modelled.
- Not built: the wedged dovetail tenon (Fig 5.25): the figure shows a
  dovetail tenon dropped in from above and locked by a wedge beside it,
  but too little to fix the geometry with confidence; left for a later
  round.

**Fixes found on the way:** `through_peg` took the square root of a
negative number when a cosine rounded to 1 + 1e-16 (clamped). The Joint
command could pick a type that cannot build for the selection (a brace
lapped onto a post face is oblique, so it offered the brace tenon first,
which broke out): it now takes the first offered type that builds. The
joint panel built an invalid joint when a "swap the members" type was
chosen; it now swaps them.

**Verification (2026-11-28, Flatpak FreeCAD 1.1.4):**
- `python3 -m pytest tests`: 70 passed (14 new in `tests/test_tying.py`:
  zone filled once either order, cog and seat, dovetail widening towards
  the tie end either way the tie is drawn, half dovetail, skewed
  crossing, errors; jowl solid volume, containment, clipping by lower,
  higher and oblique end planes; convex clip; tying composition with
  turned tenons, the jowl tenon at x 100..220, no conflicts on any of the
  three members; conflicts caught; bridle scarf lean and fill; notched
  lap polygon, square shoulder, notch; collar brace note).
- `tests/run_freecad_tests.sh`: headless 399, joints 435, step 3 284,
  **tying 550** (new `fc_tying_test.py`), GUI 124 checks, all 0 failed,
  no traceback. Tying suite: C cog (moves, housing 30 with seat, cog
  offset, skewed tie, reversed tie, plate section change, both moved,
  lifted clear refused and back; per step clean recompute, valid single
  solids, zero interference, tie and plate losses == expected regions,
  tie + plate == union of the plain timbers, the cog band measured as
  standing plate material); V dovetail (housing width measured 149.58 at
  the outer face and 83.58 at the inner face, as computed; half dovetail;
  sizes; reversed; skewed; closing dovetail refused); J jowl post alone
  (volume == section x length + J x (full + taper / 2) x side, 8 faces,
  other face, foot jowl, leaning post, too long refused, size 0 plain);
  E English tying joint (10 steps: cog, half dovetail, back, whole
  assembly moved, jowl 150, post and tie moved along the plate, tie
  raised 10 so the post extends, plate housed 25 with tie seat, plate
  deeper; checks: zero interference over all three pairs, union of the
  plain timbers == the three timbers + both mortise clearances + the peg
  hole, post inside the plate == the teazle tenon, post inside the tie ==
  tie tenon - its peg hole, post top == tie tenon end, peg clear of plate
  and tie and overlapping the tenon only by the drawbore; negative:
  centred tie tenon reported); S bridle scarf (8 steps incl. 3D diagonal
  and square ends: both == section x span - holes, each == body to its
  leaning abutment + tongue or cheeks); N notched lap (9 steps: angles,
  reach and notch, other face, other side, falling brace, seat, sections,
  pulled off refused: post loss == housing + peg hole beyond it, brace ==
  body - shoulder band - seat - peg hole, brace inside the band == the
  housing); R save, reopen, forced full recompute identical, undo and redo
  of a jowl + lap type edit.
- GUI: Joint command picks the cog for a raised crossing and the half lap
  for a level one, rows for cog, dovetail, bridle scarf and notched lap
  (chosen as a swap type: members swapped), Mortise_TyingJoint makes
  three joints in one undo step, undo/redo, the post claims its two tenon
  joints in the tree.
- Screenshots looked at and compared with the book: `joint_cog.png`
  (plate housed on both sides of a standing cog band, the tie turned over
  showing the slot across its underside: Fig 5.27b's reading per the
  glossary), `joint_lapped_dovetail.png` (housing narrow at the inner
  face, wide outside; the tie's dovetail lap with shoulders: Fig 5.27a),
  `joint_english_tying_exploded.png` (jowl widening at the head, low
  tenon for the plate, taller pegged tenon on the jowl for the tie, the
  plate's cog housing, the tie above: the arrangement of Fig 5.31 with a
  cog instead of the dovetail, as p50 says modern framers do),
  `joint_english_tying_below.png` (tie underside: cog slot and mortise;
  plate underside: the long teazle mortise), `joint_bridle_scarf.png`
  (tongue with leaning shoulders, fork, two staggered pegs: Fig 5.29a),
  `joint_notched_lap.png` (end cut parallel to the post, square shoulder
  at the post edge, pointed lower end, one peg: Fig 5.24).

**Open questions / left:**
- Wedged dovetail tenon (Fig 5.25) not built.
- The teazle tenon has no peg: a through hole across the plate would run
  into the jowl standing beside it. The book says all joints are pegged
  (p116); a blind or short peg from the outside would settle it.
- Cog, dovetail, bridle, notched lap and jowl sizes are all chosen; a
  framer's practice (or another source) should replace them.
- `TenonAlign` defaults to Member for file compatibility; a tradition
  owned default (TRADA: along the mortise member) needs an Auto option.
- The jowl is edited on the Member (property editor); the timber task
  panel does not show it yet.
- Curved braces and the long tenons of Fig 5.28 belong to step 4.


### Step 4 (2026-11-29): braces at compound angles, curved braces

**CI.** The push of f9da647 ran green on GitHub (pytest 70; headless 399,
joints 435, step 3 284, tying 550, GUI 124, all with their markers):
https://github.com/sandbranch/FreeCAD-Mortise/actions/runs/46198692307.
The workflow now also runs `fc_step4_test.py`.

**Book re-checked for curved braces** (text and Figs 5.15-5.20 on p46, Fig
5.28 on p49, rendered): curved timbers essential for wind braces and wall
bracing, green oak cannot be bent or laminated so curves are grown stock
(p57); curved arch braces are cut by hand even in automated shops (p58);
the Shakespeare's Globe wind braces open wedge-shaped gaps at their ends
from shrinkage across the brace width (p106 Fig 9.1.7); the Weald and
Downland frames use curved stock air-dried, shaped parallel to the grain,
and curved wind braces above the principal rafters (p116); curved or
cambered members need shape tolerances agreed with the supplier (p155);
arched braces: curved paired braces forming an arch between post and tie
or collar (glossary p172, Fig 5.19). Fig 5.28 (collar brace) shows a brace
with a straight back and a curved soffit, long tenons into collar and
rafter with a line of pegs. No radii, rises or compound brace geometry
anywhere: the arc shapes and the compound rule below are chosen.

**Compound brace** (`joints/compound_brace.py`, type `CompoundBrace`,
appended to the registry). compas_wood's approach (CLAUDE.md "compas_wood,
briefly") is to write each joint once as a tile in a connection frame and
map it in; here the tile is written in the face frame (nu normal depth,
mu along the receiving member, omega across it) and every side of the
joint is a half-plane in (mu, omega) whose offset changes linearly with
nu. Rule (generalising Fig 5.23, chosen): the brace's two depth faces
each follow the brace or are cut square to the face, whichever keeps the
tenon inside the shoulder footprint (that is Fig 5.23's acute-side rule
applied per edge); the cheeks are cut square to the face, `Thickness`
apart measured in the face (an ordinary slot however the brace is
skewed); `ShoulderDepth` houses the whole brace section by the same
follow-or-square rule. Opposite sides stay parallel, so each section is a
parallelogram and the housing and the tenon are one convex hexahedron
each at any angle (the edges meet at depth = brace depth / |dax . n|, the
"too deep" limit). Consequence, verified on the OCCT shapes: every section
lies inside the one above it, so the brace can be withdrawn square to the
face (pulled 0.2 to L + 20 mm along the face normal: overlap 0.000000 in
all 12 compound steps), while an oblique plain mortise and tenon pulled 10
mm the same way hits the post (20114 mm^3, the control). In the plane of
the frame it is exactly Fig 5.23: post and brace volumes equal those of
`BraceTenon` to 1e-6 mm^3 (pure and OCCT). Pegs run square into the
receiving member's side (along omega), spread along the receiving member
on the tenon's mid-plane, and are checked against both edges over their
whole run between the cheeks (edges may lean in omega). `BraceTenon` is
unchanged; the Joint command tries `CompoundBrace` right after it.

**Curved braces** (A3 kept: geometry from Member parameters only). Member
properties `Curve` (Straight / Arched axis / Arched soffit), `Rise`,
`CurveFace`, `StraightEnds` (auto the section size in the plane of the
curve); result `AxisLength`. Old files: `Curve` defaults to Straight.
- *Arched axis* (`core.Curve`, `core.arc_of`): straight leg from Start,
  circular arc, straight leg into End, tangent-continuous, symmetric; the
  leg angle phi solves rise = e sin(phi) + (c - 2e cos(phi))(1 - cos(phi)) /
  (2 sin(phi)) by bisection. `core.end_frame(f, at_end)` is the straight
  frame along an end's leg; `features.joint_frames` hands it to the joint
  type for whichever end meets the partner (from the chord connection),
  so every end joint type works on curved braces unchanged. The body
  (`core.CurvedBody`) is leg prism + rectangle revolved about the bend axis
  (exact OCCT surface of revolution) + leg prism, clipped by the joints'
  end planes; its volume is exact (hexahedra + Pappus). Why straight legs:
  a straight tenon laid along the chord or the end tangent of a pure arc
  does not meet the curved body cleanly at the shoulder (the arc leaves
  the tangent by d^2 / 2R, about 1 mm for d = 75, R = 3000); framers lay
  the tenon out on the straight end of curved stock. A shoulder plane that
  lands on the curve itself is an error with advice (lengthen
  `StraightEnds`); a joint on the side of a curved member is refused.
- *Arched soffit* (`core.soffit_of`): a straight timber whose `CurveFace`
  is cut by a cylinder (exact OCCT) to an arc that leaves the face
  `StraightEnds` from each nominal end and is `Rise` deep at mid length;
  applied as a pre-cut, so tenons are never cut by it. Removed volume
  analytic (circular segment x width).

**Verification (2026-11-29, Flatpak FreeCAD 1.1.4):**
- `python3 -m pytest tests`: 91 passed (21 new in
  `tests/test_step4_braces.py`: compound == Fig 5.23 in plane for three
  braces x three option sets; nested sections (square withdrawal) for
  three skewed braces with and without housing; cheeks square to the face
  and T apart; pegs square into the post side, drawbore along the face
  normal; errors (too oblique, too deep, tenon wider than the footprint,
  peg into the housing shoulder); wind brace into an upright purlin
  (refused by BraceTenon, made by CompoundBrace); arc rise, tangency, end
  frames, Pappus; soffit arc against a numerical integral to 1e-6; side
  joint on a curved member refused; shoulder on the curve refused).
- `tests/run_freecad_tests.sh step4`: 435 checks, 0 failed
  (`MORTISE_STEP4_OK`). X: in-plane equality and the withdrawal control.
  C: 10 compound steps (skew 20.8 and 35 deg, rolled 25, housed 15 and 10,
  falling, sections, post moved, post rolled 20 with the brace aimed at
  its axis, explicit depth/clearance/offset) plus two refusals; per step
  clean recompute, valid single solids, zero interference, post void ==
  housing + mortise + peg holes outside them (holes measured by OCCT
  common of the pure solids), brace inside the post == housing + tenon -
  its holes, void - inside == clearance + holes, brace == body to the face
  + housing + tenon - holes, square withdrawal. W: wind brace in a 40 deg
  roof into an upright purlin (housing refused there: its footprint at 60
  deg off square is longer than the purlin is deep), explicit sizes, roof
  moved. K: plain arched member == w h x axis length to 1e-6 relative;
  arched brace between post and tie with a BraceTenon at each end through
  7 steps (rise 80, 140 refused with auto legs then built with 220, bowing
  the other way, section 120 x 160, frame moved, frame turned 35 deg (post
  Roll 35), straight ends 10 refused, recovered); OCCT body == legs +
  Pappus to 1e-3 mm^3, the arc midpoint inside and the face h/2 from it;
  side joint refused. S: arched soffit brace (Fig 5.28: three pegs at the
  tie, p49 note in the summary) through 4 steps: body == box - segment,
  depth at mid length == h - rise (measured on a 0.02 mm slice), one
  cylindrical soffit face of the computed radius. KW: curved wind brace
  with a compound tenon into the upright purlin, withdrawn square. R: five
  documents saved, reopened clean, full recompute identical, undo/redo of
  a rise edit and of a housing edit.
- Screenshots looked at (`docs/images/joint_compound_brace.png`,
  `_top`, `joint_compound_wind_brace.png`, `brace_arched.png`,
  `brace_arched_soffit.png`, `joint_brace_arched_post.png`): the skewed
  brace's tenon runs square into the post while the brace body is skewed
  (top view), with the housing step around it; the wind brace's slot is
  square to the purlin face; the arched brace bows into the corner like
  the braces of Figs 5.16 and 5.19; the soffit brace has a straight back
  and an arched soffit between straight ends, as Fig 5.28.

**Open questions:**
- The compound rule (cheeks square to the face, edges follow-or-square)
  is our generalisation; a framer may prefer cheeks parallel to the brace
  faces (then the brace cannot go in square to the face) or a housing
  with walls square to the face. Both would be options on the same tile.
- Arcs only (no splines, no varying section); the rise is the axis
  sagitta. A grown brace is irregular; the book only asks for tolerances
  on the ideal shape (p155).
- Auto `StraightEnds` = section size covers entries up to about 63 deg off
  square; steeper ones need a longer straight end (the error says so).
  Choosing it from the joints would make the Member depend on its joints
  (not A3), so it stays a parameter.
- Long tenons along the collar of Fig 5.28 (the tenon runs along the
  receiving member, pegs in a line) are approximated by the brace tenon's
  pegs spread along the face.

### Step 4, piece 2 (2026-11-29): box frame generator

`freecad/mortise/frames.py` (pure): `box_frame(bays, braces, sills)` returns
the members (start, end, sizes, jowl, curve) and joints of a box frame as
**expressions** in 25 named parameters (`frames.PARAMS`, defaults chosen:
the book gives no frame dimensions); `evaluate` computes them in plain
Python for the tests. `features.make_box_frame(doc, bays, braces, sills,
values)` writes the parameters to a Spreadsheet (`FrameParams`, aliases in
column B, meaning in C), builds every Member with `setExpression` on
`.Start.x` etc., Width, Height, jowl sizes, curve rise and straight ends,
and binds the brace joints' `TenonDepth`; it groups the timbers and the
sheet. Command `Mortise_BoxFrame` (task panel: bays, bay length, span, post
height, post size, braces Straight / Curved / None, sills), one undo step.

Why a spreadsheet and plain objects rather than a "Bent" feature that
regenerates its timbers on recompute: creating or deleting document
objects inside a recompute is what FreeCAD does not allow cleanly, and
A3 already proved expression-driven Members propagate through Joint and
Timber in one recompute (spike_expr.py). So spacing and heights are live
(edit a cell), while the topology (number of bays, brace kind, sills) is
chosen when the frame is generated.

What it builds, with sources (TRADA): jowl posts with the jowl facing into
the building (Roll +-90 so the post's +z points across the span; pp57-58,
p116); at each post head the English tying joint via
`make_tying_joint` (post teazle tenon up into the plate, tie cogged over
the plate as modern framers prefer, p50; jowl tenoned into the tie and
drawbored, p116); wall braces in opposing pairs in each bay (p39) and a
tie brace from each post, brace tenons (Fig 5.23) with 2 pegs and a 70 mm
tenon (a parameter: TRADA's blind default of 89 + 12.5 clearance would
meet the opposite brace's mortise in a 200 mm interior post); curved
braces bow into the corner (as Figs 5.16, 5.19); posts tenoned and pegged
into sills along the walls. Wall braces land 600 below the plate, tie
braces 1000 below the tie, so their mortises in a post (adjacent faces) do
not meet; the tie brace foot stays clear of the jowl taper. Plates and
sills are one length (no scarf yet).

**Verification (2026-11-29, Flatpak FreeCAD 1.1.4):**
- `python3 -m pytest tests`: 102 passed (11 new in `tests/test_frames.py`:
  every joint of 1, 2 and 3 bay frames with straight, curved and no braces
  lays out purely with zero plan errors and zero conflict or peg warnings
  on every member; two other parameter sets; geometry (post head = tie
  underside, jowl facing in on both rows, plate on the post); curved
  braces bow into the corner; expression evaluator).
- `tests/run_freecad_tests.sh frame`: 82 checks, 0 failed
  (`MORTISE_FRAME_OK`). F: one bay, 18 timbers, 32 joints, 40 pegs (4 feet
  + 4 tie tenons + 2 per brace end); after the build and after each of six
  sheet edits (bay length 3000, span 4200, post height 2700, post size 225,
  wall brace drop 550, jowl 120): clean recompute (about 1.1 s), every
  Member where the pure layout puts it (worst 0), every timber a valid
  single solid, zero interference between any two timbers, no warnings,
  all joints valid, and frame-level bookkeeping: union of the plain
  timbers == the timbers + every mortise clearance + the peg holes, to
  1e-6 mm^3. (The first version of that check was off by exactly 2158
  mm^3 per peg: the crescent of the receiving timber's hole that the
  drawbored tenon fills; holes are now counted as receiving holes outside
  the tenon plus the tenon's own holes.) A tie brace drop of 3000 is
  refused and recovering clears it. T: two bays, curved braces, no sills,
  25 timbers, 14 curved braces, same checks; rise 90 with auto straight
  ends refuses only the steeper wall braces (shoulder on the curve), and
  `BraceStraightEnds` 250 builds it. R: save, reopen clean, full recompute
  identical, undo/redo of a span edit (tie beam length follows: 5600).
- GUI (`fc_gui_test.py`, new `run_step4`): the Joint command picks the
  compound brace for a brace skewed in plan (brace as tenon member), the
  panel shows and drives `ShoulderDepth`; the Box frame command builds a
  one bay frame from the panel in one undo step "Box frame", undo removes
  it, redo; no traceback.
- Screenshots looked at: `docs/images/frame_box_1bay.png`,
  `frame_box_2bay_curved.png`.

**Open questions:** plates and sills over several bays want scarfs near a
post (TRADA p115: near the tying joint but not in it; p51 bridle scarf);
no roof (rafters, purlins) yet; no floor; the frame's parameters are the
same for every bay; brace and jowl sizes are chosen.

### Step 4, piece 3 (2026-11-29): cut list / bill of materials

`freecad/mortise/cutlist.py` (pure): `stock_extents(frame, plan)` is the
extent along the member frame of the body, jowl and every added solid
(tenons, laps, blades): exact for the convex solids; a curved body adds 33
samples of its arc, which include the mid-length section where the bow is
largest (by symmetry), so that is exact too. `rows(timbers, joints)`:
Timber lines (section, stock length, jowl, curve and blank, joints on it,
machined volume), Peg lines per joint (diameter, finished length = the
peg's length through the timbers, count), Wedge lines, totals per peg
diameter, per section (count, total length) and the total volume.
`features.timber_plan` (factored out of `Timber.execute`), `cut_list`,
`make_cut_list_sheet` (a `CutList` Spreadsheet, refilled on a second run;
text cells quoted so "200 x 200" stays text), `write_cut_list_csv`;
command `Mortise_CutList` (sheet, plus `<doc>_cutlist.csv` beside a saved
document; no file dialog, so it runs headless and in the GUI test).
Lengths are finished sizes; the book gives no allowances, so none are
added (the README says to add them).

**Verification (2026-11-29):**
- `python3 -m pytest tests`: 106 passed (4 new in `tests/test_cutlist.py`:
  a girt between posts 2000 apart with Fig AIII.1 tenons is 2000 - 200 +
  2 x 89 = 1978 long; frame: a post = foot tenon + body to the tie
  underside + the jowl tenon into the tie (2728), plates bay + overhangs,
  40 pegs of 19 mm, stock counts per section; curved blank deeper than the
  section by the rise; CSV round trip).
- `tests/run_freecad_tests.sh cutlist`: 24 checks, 0 failed
  (`MORTISE_CUTLIST_OK`): every timber's stock length against the final
  OCCT shape's tight bounding box (`optimalBoundingBox`) in the member's
  own frame, worst difference under the 0.1 mm rounding, for a one bay
  frame, after a +400 bay length sheet edit, for curved braces and for a
  tusk tenon (beam 1695 = 1500 - 100 + 200 through + 95 projection); total
  volume equals the shapes; pegs per diameter (19 mm: 40) equal the
  cylinders counted on the joints' shapes; spreadsheet cells equal the row
  values; the CSV holds the same rows; bay +400 makes plates and sills
  exactly 400 longer, posts and ties unchanged; the curved blank (100 x
  226) matches the shape (100.0 x 225.6); a tusk wedge gets its own line.
  GUI: the Cut list command makes the sheet and the CSV beside the saved
  document.

**Open questions:** no grouping of identical timbers into one line with a
quantity (each timber keeps its own label, which a frame needs for
assembly marks); no allowances; peg stock length (pegs are made longer
and tapered, TRADA p51) is not added.

### Step 4, piece 4 (2026-11-29): shop drawings

**What TechDraw allows headless (verified on Flatpak 1.1.4 with probes,
`tests/out/probe_td*.py`):** `DrawPage`, `DrawSVGTemplate`, `DrawViewPart`
(Direction, XDirection, Scale, HardHidden) and `DrawViewDimension` with
`References2D` to view vertices all compute in FreeCADCmd and their
values are readable (`getRawValue`, model mm); `getVisibleEdges` /
`getHiddenEdges` give the 2D geometry; `TechDraw.writeDXFPage` writes a
page headless; `viewPartAsSvg` writes one view. Writing the whole page to
SVG needs `TechDrawGui.exportPageAsSvg` ("Cannot load Gui module in
console application" otherwise). `TechDraw.projectEx` works headless but
its 2D frame is not aligned with a chosen x direction (the first plain
SVG came out rotated), so the fallback draws the views' own edges instead.
A first page had every view at the page centre: a view's X/Y must be set
after `page.addView` (then `LockPosition`).

`freecad/mortise/drawings.py`: `make_shop_drawing(timber)`: A3 blank
template, views of the +y, -y, +z, -z faces (axis left to right) and both
ends, hidden edges on, scale from 1:1 down to 1:50 so the stock length
fits 300 mm; overall dimension; chain dimensions along each face between
every distinct vertex position and across it, labels offset clear of the
view; a note (section, stock length, scale, joints). `make_shop_drawings`,
`export_dxf`, `export_svg` (GUI), `views_svg` (plain SVG fallback).
Command `Mortise_ShopDrawings` (selected timbers or all; DXF per page
beside a saved document).

**Verification (2026-11-29):**
- `tests/run_freecad_tests.sh drawings`: 19 checks, 0 failed
  (`MORTISE_DRAWINGS_OK`). Girt tenoned and pegged into two posts: six
  views computed headless; overall dimension 1978.0 == the cut list's stock
  length; each face's chain adds up to it (side faces 63.5 | 25.5 | 1800 |
  25.5 | 63.5; top faces 54 | 19 | 16 | 1800 | ...: tenon end to peg hole,
  the 19 mm hole seen hidden, 16 mm to the shoulder, i.e. the Fig AIII.1
  tenon); cross chains add up to the section (side 65.5 | 9.5 | 75: the
  peg at mid depth; top 31 | 38 | 31: the 38 mm tenon); every dimension
  valid; DXF written headless (271 LINE, 8 CIRCLE); plain SVG. One bay frame
  with curved braces: a page per timber (18), every overall dimension ==
  the cut list (curved braces as their chord blank, 1623.4).
- GUI: the Shop drawings command makes a six-view page for the selected
  post, TechDrawGui exports it to SVG, the DXF lands beside the saved
  document.
- Looked at (rendered with rsvg-convert): `docs/images/
  shop_girt_techdraw.png` (the TechDraw page), `shop_post_plain.png` (jowl
  post: foot and head tenons, plate notch, brace mortises dashed),
  `shop_curved_brace_plain.png`.

**Open questions:** the chain dimensions crowd where features are close
(labels overlap near the tenons; staggering two rows is all that is done);
no title block fields filled; curved edges come out faceted in the view
edges of a revolved face; rendering all 18 pages of a frame in the GUI
took minutes (not waited for), headless creation is quick.

### Step 4, piece 5 (2026-11-29): BTLx export

**Sources.** design2machine.com/btlx: schema page lists BTLx 1.0 to 2.3.1
(2.3.1 dated 08.07.2025, `BTLx_2_3_1.xsd`); the manual `btlx_2_3_0.pdf`
(114 pages) was read for the part and reference side systems (p5, p6)
and the JackRafterCut (pp10-11), Drilling (p48), Tenon (pp50-51) and
Mortise (pp52-53) pages, figures rendered. The terms of use page shows
only navigation text when fetched, so the schema and manual are not
copied into the repo: the tests download them to `tests/out/` (gitignored).
The schema includes the X3D 3.3 schema from web3d.org (which pulls two
extension schemas and the W3C xmldsig schema); `tests/btlx_schema.py`
fetches all five and rewrites their locations to the local copies, since
lxml does not fetch includes over the network.

For the meaning of each parameter where the figures leave signs or the
origin open, compas_timber (Gramazio Kohler Research, MIT, checked via the
GitHub API) was read: `base.py` ref_frame / ref_sides and
`fabrication/{jack_cut,drilling,mortise,tenon}.py`. Its reading agrees
with the manual where both are explicit (part X along the length, Y
height, Z width, origin at a corner; RS1 y = 0, RS2 z = 0, RS3 y = H, RS4
z = W, RS5/RS6 the ends; a Tenon's Height is its protrusion and its Length
runs across the cut face from the reference point, as the manual's p51
figures show). Installing compas_timber to compare its numbers directly
was refused by the session's permission system, so its geometry-from-
parameters code was **ported** instead (`btlx.*_from_params`).

**Design** (`freecad/mortise/btlx.py`, pure): `Part` (stock box from
`cutlist.stock_bounds`, part X = member x, Y = member z, Z = -member y),
`ref_sides()`, readers (`jack_plane_from_params`,
`tenon_box_from_params`, `mortise_box_from_params`,
`drill_line_from_params`), fitting (`jack_params`, the compas forward
formulas; `fit_tenon` / `fit_mortise` try each reference side and angle
and keep the parameters only if the reader rebuilds the joint's own solid
exactly; `fit_drilling` for holes square to a face, through), and
`to_xml`. Mapped: JackRafterCut (plain end trims with nothing added past
them), Tenon and Mortise (square-entry MortiseTenon, no housing),
Drilling (peg holes square to a face). Not mapped and listed per part in
a `NotExported` UserAttribute and in the returned parts: laps, scarfs,
brace tenons (sloping edge), compound braces, housings, NotchAround
notches and the teazle tenon, cogs, dovetails, tusk wedge holes, jowls
(the part is its stock box), curved parts (exported as their blank).
`features.btlx_parts`, `export_btlx`; command `Mortise_ExportBTLx`
(`<document>.btlx` beside a saved document).

Found while building: `signed_angle` first scaled `atan2` by the
unnormalised axis, which made JackRafterCut inclinations wrong by a degree
or two for skewed planes; the round-trip test caught it (now the compas
definition: unsigned angle, signed by the axis).

**Verification (2026-11-29):**
- `python3 -m pytest tests`: 111 passed (5 new in `tests/test_btlx.py`:
  girt with two pegged tenons (one turned): 3 Drillings and 2 Tenons on
  the girt, a Mortise and the drillings on each post, every one rebuilt by
  the reader equal to the joint's solid (tenon box corners, mortise region
  corners, drill line on the hole axis through the part), Tenon Height ==
  tenon length, girt part 1978 x 150 x 100; JackRafterCut round trip on all
  four sides for four planes; one bay frame, straight and curved braces:
  reader checks, sill mortises and drillings, post foot tenons, brace
  tenons listed as not exported, the XML validates against BTLx 2.3.1;
  negative control: swapped Angle/Inclination order and Rotation 200 are
  rejected by the schema).
- `tests/run_freecad_tests.sh btlx`: `fc_btlx_test.py` 0 failed
  (`MORTISE_BTLX_OK`): every part's stock box holds its final timber; every
  Tenon box rebuilt from the parameters lies in the timber less its drilled
  peg holes; every Mortise box and Drilling cylinder is empty in the
  timber; the JackRafterCut (tee lap end) has the timber on its kept side;
  girt (2 Tenons, 2 Mortises, 1 JackRafterCut, the lap listed) and one bay
  frame (80 Drillings, 12 Mortises, 8 Tenons, 18 parts); the written files
  then validate against the schema on the host (`tests/validate_btlx.py`:
  BTLX_VALID). CI validates them too (setup-python + lxml in the FreeCAD
  job) and pytest installs lxml.

**Open questions:** no machine or BTLx viewer was available to read the
files back (design2machine's viewer is a Windows program); the parameter
semantics rest on the manual plus compas_timber's reading. Laps (`Lap`),
housings (`House`), brace tenons (Tenon with Angle/Inclination), compound
braces and scarfs need their own mappings; jowl posts and curved braces
would need `Shape`/free contours; peg holes not square to a face
(compound braces) need Drilling Angle/Inclination.

### Step 4, piece 6 (2026-11-29): legible shop drawings

**CI.** The push of 1e94d9f ran green on GitHub with every suite and the
new lxml schema validation (pytest 111; headless, joints, step 3, tying,
step 4, frame, cut list, drawings, BTLx suites with their markers;
`BTLX_VALID`; GUI): https://github.com/sandbranch/FreeCAD-Mortise/actions/runs/46215762305.
No workflow change was needed.

**What is conventional, as far as checked.** Searches for a written timber
framing rule (TFG, Fine Homebuilding layout articles, a shop drawing
checklist) found no statement about how dimensions are laid out on a
timber shop drawing; that is unverified. What was found: BTLx (manual
2.3.0 pp5-6, already read for piece 5) gives every processing's position
from the part's reference point at its start end, i.e. machine data is
datum dimensioned from one end; Dietrich's documentation (docs.dietrichs.com,
section drawing dimensioning) offers chain types it calls intermediate,
end and absolute dimensioning; general drafting guidance (e.g. University
of Rochester ASE "How to create effective shop drawings") recommends
dimensioning from a datum to avoid tolerance stack-up; square rule layout
references every joint to chosen reference faces (Timber Frame HQ, "timber
frame layout methods"). So the default is **running (baseline)
dimensions from the start end** along the axis and from the lower edge
across it; chain stays available (`style="chain"`).

**How labels are placed** (`freecad/mortise/dimlayout.py`, pure). TechDraw
1.1.4 has no ordinate dimension type and its dimension text cannot be
rotated, so running dimensions are DistanceX/DistanceY dimensions from the
datum vertex, all sharing the datum, each value set in a row. Measured on
exported pages: a dimension's line runs about 0.9 font sizes below its
text centre, text is about 1.25 font sizes tall and 0.72 font sizes per
character wide (default font 5 mm), so rows are 1.8 font sizes apart.
Rule: no two labels in a row overlap; a label in row r may not span the
position of a feature whose extension line reaches row r (one in row r or
further out), and a feature's own extension line may not run through a
lower row's label. Each label prefers the spot just before its arrow,
else just beyond it. Features are split into clusters whose labels can
meet; per cluster four greedy orders are tried (by the spans of the
preferred spots, of the beyond spots, nearest first, farthest first), the
best kept and then hill-climbed one label at a time on (crossings, rows,
sum of rows). A cluster near the datum becomes a staircase of labels beyond
their arrows, one far from it a staircase of labels inside.

What gets a dimension (`drawings._feature_vertices`, `_assign`): ends of
lines and arcs and centres of whole circles (not arc centres: a curved
brace's arc centre lies 3.5 m off the timber; not circle seam points);
along the axis a view dimensions what it shows in visible lines, and a
position seen only hidden in every view is dimensioned once, in the first
view with it (positions compared as distances from the start end); across,
only levels of visible lines running along the view and hole centres.
Verified on 1.1.4: view edges come scaled to the sheet with y down, view
vertices unscaled with y up. The views are stacked with room for their
rows (and for section labels that sit above the top edge), with the extent
taken from the edges (an arc bulges past every vertex); the scale steps
down from the largest standard one, and at each scale the page tries all
four faces, then only +y and +z (their hidden edges show the opposite
faces), so the scale stays as large as possible. Values use `%.1w`.

**Verification (2026-11-29):**
- `python3 -m pytest tests`: 116 passed (5 new in `tests/test_dimlayout.py`:
  the girt's running dimensions from either end with no overlap and no
  crossing in at most three rows, the 5.4 mm span's label beyond its
  arrow, chain values and keep_low, and every view of the one bay frame
  (positions in `tests/fixtures/drawings_layout.json`, dumped by the
  FreeCAD test) without a label overlap).
- `tests/run_freecad_tests.sh drawings`: 0 failed (`MORTISE_DRAWINGS_OK`).
  On the TechDraw objects themselves, for the girt (running and chain) and
  all 18 pages of a curved brace one bay frame: no two label boxes overlap
  (all dimensions of a page, also between views), no dimension line runs
  through another dimension's label, every label and face view on the
  sheet, the face views apart and no label on a view; running values end
  at the stock length; differences of the top face's values give 54 | 19 |
  16 (Fig AIII.1 tenon); section values on the side face 65.5 / 75 / 150.
  Extension lines through a label are counted, not failed: 110 over 44
  views of the frame, all in dense clusters (posts at 1:20 with brace,
  tie and plate joints within a few mm of sheet).
- Looked at (TechDrawGui SVG export rendered with rsvg-convert):
  `docs/images/shop_girt_techdraw.png` (clean: staircases of three at both
  ends), `shop_post_techdraw.png` (jowl post at 1:20, two faces; legible,
  a few extension lines pass through labels in the brace and tie
  clusters), `shop_curved_brace_techdraw.png`, `shop_tie_techdraw.png`.
- GUI suite unchanged, 0 failed.

**Open questions:** dense clusters (posts) still have extension lines
crossing some labels; a framer would dimension each joint locally (a
detail per joint) rather than every vertex from the datum, which would
need joint-aware dimensioning (the joint knows its shoulder, mortise ends
and peg centres) instead of reading the view's vertices. Dimension text
size is TechDraw's preference (5 mm default); 3.5 mm would halve the rows
but is a ViewProvider property that does not exist headless.

### Step 4, piece 7 (2026-11-29): more BTLx processings

Same rule as piece 5: a processing is written only when a reader rebuilds
the joint's own solid from its parameters exactly.

**Read for this round:** manual 2.3.0 pp31-34 (Lap, figures and
parameters), pp48-49 (Drilling), pp52-55 (Mortise StartDepth, House),
pp58-61 (DovetailTenon/Mortise), pp70-73 (SimpleScarf, ScarfJoint); schema
2.3.1 `LapType` and `MachiningLimitType` (every face limited by default
except the top); compas_timber (MIT, read via the GitHub API)
`fabrication/lap.py` (`_start_frame_from_params_and_beam`,
`_planes_from_params_and_beam`, `volume_from_params_and_beam`,
`from_volume_and_beam`), `fabrication/drilling.py`
(`cylinder_from_params_and_element`, `_calculate_angle`,
`_calculate_inclination`), `fabrication/mortise.py`, `base.py`
(`side_as_surface`, `front_side`, `back_side`, `opp_side`) and
`utils.planar_surface_point_at` (u, v in absolute side coordinates).

**Ported readers** (`btlx.lap_box_from_params`, `drill_axis_from_params`,
`drill_params`): the Lap reader is compas_timber's, with the top plane on
the reference side (compas lifts it 1e-3 for a clean boolean). Found by
deriving it by hand and confirmed numerically: in that reading a limited
front face is the bottom turned by LeadAngle about the start plane's
normal, i.e. square to the start plane, so with Angle not 90 a limited
lap is a rotated rectangle, not the parallelogram LeadAngleParallel = yes
describes in the manual (p31). So angled laps are exported only when they
run through the part's width, with FaceLimitedFront/Back = no (front and
back are then the part's own faces, as in compas), and limited laps only
square (Angle 90). The Drilling reader builds an infinite axis line, so
its direction's sign carries no meaning; the check is that the reader's
axis line is the hole's axis. Mortise `StartDepth` is not used by
compas_timber; the reader here lowers the mortise by it (manual p52
figure); a housed mortise's region runs from the face through the housing,
so it is exported with StartDepth 0 and the housing as a Lap.

**Mapped now:** Lap for half laps (cross, tee, end) at 90 deg and at any
other crossing angle (through laps), the housing of a housed M&T, the
cog's two housings in the plate and its slot across the tie, each half of
a plain halved scarf (the half and the partner's region are boxes over
the same stretch reaching the part end; the stock runs to the tip and the
Lap is the region); Drilling at an angle (`fit_drilling_angled`: the axis
line enters a reference side within its bounds; the nearest entry is
used). **Still not mapped, and why:** an oblique M&T's tenon and mortise
(a parallelepiped: BTLx Tenon/Mortise boxes are rectangular, rotated);
brace tenons (Fig 5.23 tile: one edge square, one along the brace, not a
box) and compound braces; the lapped dovetail (a trapezoid housing: Lap
is a box; BTLx Dovetail processings are dovetail connectors, a different
shape); the notched lap (a general convex polygon); bladed, bridled,
splayed and bridle scarfs (SimpleScarf/ScarfJoint have their own
geometry, no reader written); NotchAround notches, tusk wedge holes,
jowls, curved parts.

**Verification (2026-11-29):**
- `python3 -m pytest tests`: 124 passed (8 new in `tests/test_btlx.py`:
  cross lap at 90, 60 and 120 deg (one Lap per part, depth 100, through
  laps with front/back unlimited), tee lap (JackRafterCut + Lap, Lap),
  housed pegged M&T (Tenon, Drilling; Lap 20 deep, Mortise, Drilling),
  skewed girt (an angled Drilling in the post; tenon and mortise listed),
  cog (Lap slot; two Lap housings) and lapped dovetail (listed), plain
  halved scarf with 0 and 2 pegs (a Lap and the Drillings per half) and
  bladed (listed); every processing rebuilt by its reader equal to the
  joint's region (vertex sets to 1e-5) or hole axis, and every document
  validates against BTLx 2.3.1).
- `tests/run_freecad_tests.sh btlx`: 0 failed (`MORTISE_BTLX_OK`, then
  `BTLX_VALID`): on the OCCT timbers, every Lap box rebuilt from the
  written parameters lies inside the stock and is empty in the final
  timber; the angled Drilling's axis cylinder (run past the stock both
  ways) is empty in the post; mortises with StartDepth empty; girt
  document of 13 parts (7 Laps, 3 Tenons, 3 Mortises, 8 Drillings; only
  the skewed girt's tenon and mortise listed), one bay frame (12 Laps for
  the four cogs, 80 Drillings, 12 Mortises, 8 Tenons).

### Step 4, piece 8 (2026-11-29): multi-bay frames with scarfs, coupled rafter roof

**Book re-read for this round** (rendered p46 and p51): p17 oak pieces up
to 300 x 300 x 6-7 m long are easily obtained (sourced default
`MaxPieceLength` 6000); p50 scarfs at points of low bending stress, e.g.
close to a brace support, mainly in shear there, bridle or side-halved
scarf; p115 the top plate splice near the tying joint but not in it; Fig
5.33 (p51, after Harris) a bridle scarf in the wall plate, rafters halved
over each other at the apex, a lap joint between collar and rafter, the
rafter foot at the tie; p46 roof forms from close-coupled common rafters
(Fig 5.17) to principal trusses with purlins, crown post, arch-braced
collar truss (tension in the brace pegs, modern framers add bolts), post
and beam; longitudinal stability needs attention; p116 common rafters
birdsmouthed (nailed) over the aisle wall plate, trenched purlins, curved
wind braces; p54 the ridge drops with shrinkage. No pitch, rafter spacing,
rafter or collar size, collar height or birdsmouth depth anywhere in the
book: those are chosen. Birdsmouth depth rule from outside the book:
Wikipedia "Birdsmouth joint" (no more than a third of the rafter depth as
the general rule) and the RMIT build right notes citing AS 1684 (a third);
the US IRC allows a quarter (R802.7.1 as quoted by JLC; the code text was
not checked).

**Scarfs** (`frames.scarf_offset`, `_scarf_clear`, `_pieces`): pieces are
cut greedily so each, scarf included, stays within `MaxPieceLength`; each
split sits just past a post. Plates: past the tie and its cog housing,
`TieWidth / 2 + ScarfGap + ScarfLength / 2 + PlateHeight / 4` (the bridle
scarf reaches L / 2 + depth / 4 each way: its abutments lean 1 in 2 over
half the depth, measured on the layout), when that is clear of the teazle
mortise and the wall brace's head tenon; otherwise just past the brace
tenon (still near a brace support). Clear is decided by laying out the
real joints (BridleScarf, the post-plate M&T with NotchAround, BraceTenon)
on stand-in members and running `core.plan_cuts`' conflict checks, not by
an estimate: with the defaults the scarf fits before the brace
(120..720 from the post axis, brace head at 800), with
`WallBraceReach` 600 it moves past the brace. Sills: just past the post.
Joints on plates and sills go to the piece under them.

**Roof** (`frames._coupled_roof`, `roof="Coupled rafters"`): rafter pairs
between the tie beams (k / n of each bay, n = ceil(BayLength /
RafterSpacing)); the rafter underside meets the plate's outer face
`BirdsmouthDepth` below its top, so the birdsmouth comes out of the
geometry; rafters run from the eaves (`RafterOverhang` beyond the plate,
level) to the apex at mid span; apex: HalfLap end lap (corner), collar:
HalfLap tee lap at both ends (Fig 5.33's lap), at `CollarLevel` of the
rise. The tie beams' frames carry no rafters: a principal truss over each
tie (rafters tenoned into the tie, Fig 5.33) is not modelled, and neither
are a ridge, purlins or wind braces. Pitch etc. use FreeCAD expression
trig, which takes plain numbers as degrees (verified: tan(45) = 1);
`frames.evaluate` does the same.

**Birdsmouth** (`joints/birdsmouth.py`, appended to the registry): the
notch is the plate's section prism over the rafter's footprint clipped by
the rafter's four long faces (a convex solid, exact), so seat and plumb
cut are where the rafter passes through the plate, and a rafter landing
where two scarfed pieces meet is notched over both. Refused when the
rafter does not reach into the plate or cuts through its bottom; warned
past a third of the rafter depth. Result `BirdsmouthCut` (a new Joint
result property).

**Verification (2026-11-29):**
- `python3 -m pytest tests`: 133 passed (`tests/test_frames.py` +9: roof
  and scarfs lay out with zero plan errors and warnings for 1, 2, 3 bays,
  curved braces, pitch 50 and 35, spacing 500, collar level 0.5, bay 4200;
  apex laps are corners, collar laps end-to-side; scarf placement: every
  piece's stock length within 6 m for 2, 3, 5 bays, each scarf past the
  tie and short of the brace head; reach 600 moves the scarf past the
  brace and still lays out clean; roof geometry: pitch, underside through
  the plate's outer edge 45 below its top, apex at mid span, notch
  45 cos 45 deep, collar between plate and apex; birdsmouth refusals and
  the third-depth warning; joint offers now include Birdsmouth).
- `tests/run_freecad_tests.sh frame`: 0 failed. T (two bays, curved
  braces, no sills) now has 27 timbers (plates in scarfed pieces), the
  frame bookkeeping holds with scarfs (plain bodies now include what a
  joint adds past its trim, i.e. the scarf halves; scarf peg holes counted
  from their tools since scarf pegs are not drawbored). New M: two bays
  with sills and the roof, 61 timbers, 106 joints: 20 rafters, 10
  collars, 4 bridle scarfs, 20 birdsmouths; clean recompute (about 4 s),
  every timber a valid single solid, zero interference between any two
  timbers, no warnings, union of the plain timbers == timbers +
  clearances + peg holes, every plate and sill piece within 6 m (cut list),
  birdsmouths within a third; then pitch 50, span 5200, collar level 0.5,
  birdsmouth depth 40 through the sheet, the same checks after each.
- GUI suite 0 failed (offers updated; the Box frame panel has Roof and
  RoofPitch).
- Screenshots looked at: `docs/images/frame_2bay_roof.png` (rafter pairs
  and collars between the ties, scarfs visible in the plate and the sill
  near the middle posts), `frame_scarf_birdsmouth.png` (clipped close up
  from inside: the tie over the post head, the plate's bridle scarf and
  its pegs just past the tie, a wall brace, rafters on the plate).

**Open questions:** no principal trusses over the ties, no ridge,
purlins or wind braces (TRADA p46 asks for longitudinal stability; a
coupled rafter roof relies on the gables or sheathing); BTLx does not map
the birdsmouth (BTLx has a BirdsMouth processing, no reader written) nor
the bridle scarf; drawings and cut list cover the new members as any
other timber (not separately checked beyond the frame test's cut list).

### Step 4, piece 9 (2026-11-29): shop drawing performance in the GUI

**Profiled** (Flatpak 1.1.4 GUI under Xvfb, one bay frame with curved
braces, 18 timbers; scripts `tests/out/profile_*.py`, not committed;
timings with a clean user config, `FREECAD_USER_HOME` set to an empty
folder, to keep the user's own addons out):
- A bug first: with the GUI up TechDraw projects views in a worker thread,
  so right after `recompute()` a view has no edges and no vertices. The
  1e94d9f code read the vertices at that point: pages made from the GUI
  command had **no dimensions at all** (the GUI test only counted views).
  Headless the projection is synchronous, so the headless tests never saw
  it. `drawings._wait_for_views` now waits; a view re-projected at a new
  scale keeps its old edges meanwhile, so it waits for the new width
  (without that, one run measured a post's overall length as 5433.3 =
  twice the real 2716.7: the old projection read with the new scale).
- Old behaviour, pages kept updated: every model edit re-projected all
  108 views: a sheet edit took 18.7 s with the 18 pages against 5.8 s
  without them; opening a saved document with them took 14.7 s plus 22.4 s
  of projection before it was usable.
- Costs found: a bare view projects in 0.16 s; moving or rescaling a view
  that already carries 40 dimensions costs 0.83 s against 0.04 s for a
  bare one; restoring ~700 dimension objects is most of the open time
  (the same document opens in 0.6 s without dimensions, 12 s with them);
  the hill-climbing label layout was 0.76 s per page in pure Python.

**Changes:**
- Pages are frozen after they are made (`KeepUpdated` off): the
  dimensions are placed for the geometry and refer to view vertices by
  index anyway, so a live page would go wrong after an edit. The command
  replaces a timber's page when run again (`remove_shop_drawing`).
- Pages are made together (`_run_steps` drives one generator per page:
  one recompute per step for all pages) in three steps: project the
  views; scale, place and drop views (no dimensions yet, so moving them is
  cheap); then add the dimensions.
- `dimlayout.improve` recomputes only the terms of the moved label
  (same layouts and crossing count, 106, on the fixture; 0.19 s for all
  44 views of the frame).
- `pagewatch.py`: a selection observer (installed when Mortise objects
  load with the GUI up) projects a frozen page the first time it or one
  of its views is selected; `export_svg` / `export_dxf` project a page
  that needs it; `refresh_shop_drawings(doc, pages)` does it by hand.

**Result (same frame, GUI):** making all 18 pages 57 s (views 12 s,
placing 12 s, 706 dimensions 27 s; was 1.2 s but with no dimensions, plus
12 s of background projection), every overall dimension equal to the cut
list (worst 0.035); a sheet edit with the 18 pages 5.3 s (the frame alone);
opening the saved document 18 s (12 s of it the dimension objects), a page
projected on selection in about 0.5 s; one timber's page made again 5 s.

**Verification:** `tests/run_freecad_tests.sh drawings` and `gui`, 0
failed. New GUI checks: the page made by the command has its dimensions
and the overall equals the cut list; the page is frozen; running the
command again replaces the page; after save, close and reopen the page is
empty, and selecting it projects it with the same overall dimension.
`tests/shots_drawings.py` now exports pages from the reopened frame
document (they are projected on export).

**Open questions:** making a page still costs about 3 s in the GUI, most
of it TechDraw creating and drawing ~40 dimensions; restoring the
dimension objects dominates opening a document with many pages. Fewer
dimensions (e.g. only the faces that carry features) or plain SVG/DXF
sheets instead of TechDraw pages for bulk output would be the next steps.

### Step 4, piece 10 (2026-11-29): shop drawing polish and fast opening (tasks 1 and 4)

**CI.** The push of 6eb918c ran green (pytest; every headless suite; BTLx
schema; GUI): https://github.com/sandbranch/FreeCAD-Mortise/actions/runs/46223150489.
The FreeCAD job took 2 min 51 s (headless suites about 2 min), far under
the 10 minute limit, so no push/nightly split was made.

**View convention, checked.** Dietrich's single member drawing docs
(docs.dietrichs.com, "Einzelstabzeichnung - Darstellung", read 2026-11-29):
the default shows two long sides, the top view being a projection of the
side view; "all 4 long sides" adds the other two but the dimensioning stays
on the two standard sides; end view A from the left, optionally both ends;
first or third angle projection per DIN 6. No page states which way the
extra sides face. cadwork: no public page found (the local brochure is
images only). BTLx (manual 2.3.0 p5, read for piece 5): every reference
side RS1-RS4 has its x along the part from the start end. Chosen: every
face view is seen from outside with the member's x running left to right,
i.e. the timber rolled about its axis (the -y face used to be seen with x
reversed, so its running values fell left to right). Each view is then
exactly a BTLx reference side with the side's x right and y up (TechDraw's
view up = Direction x XDirection, which is the side's y for each RS;
RS1 -z, RS2 +y, RS3 +z, RS4 -y, RS5 and RS6 the ends, from btlx.Part).
Order on the page RS2, RS3, RS4, RS1 (each the previous one rolled 90
deg); the two-face fallback keeps RS2 and RS3 (Dietrich's two standard
sides). Captions name the side and mark the start end S.

**Labels over extension lines.** `dimlayout.baseline` gained two
deterministic staircase candidates per cluster (labels beyond their arrows
with the farthest feature lowest, or inside with the nearest lowest): each
lays no label over any line, so the (crossings, rows) cost now always
finds a crossing-free layout. On the frame fixture: 106 crossings in 176
rows before, 0 in 208 rows now (font 5); 0 in 190 rows at 3.5 mm.
`dimlayout.crossings` counts them for any mix of datums. Per joint
dimensions (`style="joints"`, `dimlayout.grouped`): features closer than
16 sheet mm form a joint group, dimensioned from the group's first feature
on the rows next to the view, and each group is placed from the start end
on the rows outside; the girt's top face reads 54 | 19, 35 | ... 1889 | 16,
35, 89. Chosen, not sourced (a framer may prefer the shoulder as the
group's reference).

**Overlay instead of dimension objects (task 4), measured** (GUI, Flatpak
1.1.4 under Xvfb, clean user config, one bay frame with curved braces, 18
pages, `tests/out/profile_overlay.py`, not committed):

| | dimension objects | SVG overlay |
|---|---|---|
| make the 18 pages | 54.8 s | 28.9 s |
| open the saved document | 18.2 / 19.1 s | 2.2 / 2.0 s |
| project one page on selection | 2.7 s | 0.25 s |

A first probe replaced the 738 dimension objects of the saved frame with
one DrawViewSymbol per page holding as many SVG lines and texts: 12.5 s
against 0.84 s to open. Lazy creation (dimension objects made on first
view) was not built: it only helps until a page has been looked at and
saved once. So `dims="svg"` is the default: `sheet.py` (pure) draws each
dimension (extension lines with a 1 mm gap and 0.8 mm overshoot, short of
the next row's text; arrows; text 3.5 mm, ISO 3098, vertical values
rotated) and the page keeps one TechDraw::DrawViewSymbol `<page>_Dims`
whose `DimensionData` (JSON) holds every value with its view, vertex
indices and page position. Values are measured between the projected view
vertices as before; `page_dims` reads them back, `remeasure` measures them
again on the current projection (0 on a fresh page and after reopening
and projecting on selection, GUI test). Lost against TechDraw dimensions:
clicking a value to edit or drag it. `dims="objects"` keeps the old path.

**Title block.** `freecad/mortise/resources/templates/Mortise_A3_Landscape.svg`,
generated by `sheet.template_svg()` (a test checks the committed file is
current): frame 10 mm in, title block 85 x 56 mm at the bottom right
(right of the face views' room) with TechDraw editable fields Mark,
Section, StockLength, Scale, DrawingNo (`<document>-<nn>`, the timber's
place in the document), Date, Project, Convention; filled through
`EditableTexts`. The joint list sits in the right column under the end
views (wrapped, at most 16 lines), so nothing runs off the sheet.
`TechDraw.writeDXFPage` leaves symbols and the template out (verified: the
probe's DXF held only the annotation's TEXT), so `export_dxf` appends the
overlay, frame and title block as LINE, SOLID and TEXT entities
(`sheet.inject_dxf`: handles past the highest used, TechDraw's model space
owner). No DXF reader was available to read it back (no ezdxf).

**Verification (2026-11-29, Flatpak 1.1.4):** pytest 141 passed (new
`tests/test_sheet.py`; `test_dimlayout.py`: 0 crossings on every frame
view at both fonts, grouped girt). `tests/run_freecad_tests.sh drawings`:
0 failed: on the girt every face view's running values grow left to right;
no dimension line through a label and no extension line through a label
(checked on the drawn geometry, every page of the frame: 0; chain style
logged, 14); the overlay holds every dimension (no dimension objects);
remeasure 0; title block fields; joints style values; `dims="objects"`
still valid; DXF with every value and the title block. GUI suite 0 failed
(command page has its overlay, frozen, replaced on a second run, after
reopening projected on selection with the stored values measured again
equal). Looked at (`docs/images/shop_girt_techdraw.png`,
`shop_girt_joints.png`, `shop_post_techdraw.png`, `shop_tie_techdraw.png`,
`shop_curved_brace_techdraw.png`): views start at the left, title block
and notes inside the frame, no label crossed.

**Open:** a post at 1:20 still shows only two faces (four need about 320 mm
of height at 3.5 mm text); detail views (TechDraw DrawViewDetail) per
joint at a larger scale would be the next step for dense posts.

### Step 4, piece 11 (2026-11-29): principal trusses, trenched purlins, ridge, wind braces (task 2)

**Book read for this round** (text and rendered figures, PDF pages 47, 50,
51, 52, 53, 79, 110, 111, 116, 117 and the glossary): p46 roof forms run
from close-coupled common rafters to principal trusses with purlins
spanning between them; a crown post roof needs attention to longitudinal
stability; the arch-braced collar truss puts tension in the brace pegs.
p52 king post truss (Fig 5.35) and queen post truss (Fig 5.36: two posts on
the tie, a straining beam between their heads, principals, struts, purlins
at the post heads, a ridge), members in one plane joined by pegged M&Ts
(Fig 5.37a). p78 Example 1 roof detail: the purlin sits on the back of the
principal rafter with its faces square to the slope, oak common rafters
over the purlin, a collar just below it tenoned and pegged into the
principal, the principal's foot on the tie beam. p116 Weald and Downland:
the main roof carried by trenched purlins and curved wind braces above the
principal rafters; the aisle roofs by trenched purlins. p50: purlins are a
common place for scarfs, near a support. Glossary: purlin (horizontal
longitudinal roof timber, p179), queen posts support purlins (p180), truss
usually carries purlins that carry common rafters (p183), collar (p174).
Clasped purlins are not mentioned anywhere, so they are not built.
**Every size and level is chosen** (no dimensions in the book): principal
150 x 200, purlin 150 x 175 let in 50, at half the principal's length,
ridge 100 wide, wind braces 50 x 150 reaching 900 along the purlin and
700 down the principal.

**What `roof="Principal trusses"` builds** (`frames._principal_roof`):
per tie beam two principals, tenoned (blind, one drawbored peg) into the
tie top at the pitch, halved at the apex (HalfLap, Fig 5.33), a collar
tenoned and pegged into both at CollarLevel (Example 1). The queen post
truss is not built. Along each slope a purlin rolled by the pitch so its
faces are square to the slope, its underside PurlinTrench into the
principals' backs: new joint type `Trench` (`joints/trench.py`, trenched
housing: the housed member loses exactly the crossing member's section
prism inside its body, the crossing member is uncut; depth measured from
the face it enters, warned past half, refused when it does not reach or
runs right through; result `HousingDepth`). The principals' backs lie
`(PurlinDepth - PurlinTrench) / cos(pitch)` below the common rafters'
underside line, so the common rafters (between the trusses, as in the
coupled roof but without collars) lie on the purlins' tops with no joint,
birdsmouthed over the plates as before and over a ridge; the ridge sits in
the angle under the common rafters' apex with its depth chosen so its
underside just touches the principals' apex (a line contact; a seated
ridge would cut into the apex half lap, where two removals on one member
would meet). Wind braces: one from each principal towards each
neighbouring bay on each slope, in the slope between the principal's back
plane and the purlin's underside (thickness = PurlinTrench, so they fit
the band the two faces share), CompoundBrace tenons into the principal's
side and the purlin's lower face (tenon depth 0.4 x principal width, so
the two braces into an inner principal do not meet), one peg each.
Straight braces; the curved wind braces of p116 are not built (a curve in
the slope needs the curve face turned with the roll). Purlins and ridge
are scarfed like the plates (bridle scarf just past a principal; the
scarf placement rule `scarf_offset(.., "purlin")`).

**Roll as an expression.** The wind braces need a roll that keeps their
thickness square to the slope however pitch, reach and drop change: with
u_x the brace's direction cosine along the building, member_frame's base
y0 = z0 x u and z0 the vertical projected square to u, n . z0 is
proportional to cos(pitch) and n . y0 to -u_x sin(pitch) on side A (+ on
B), so roll = atan2(cos p, -/+ u_x sin p) = 90 + atan(u_x tan p) (A), 90 -
atan(u_x tan p) (B). Bound to the Member's Roll as a sheet expression.
Found: FreeCAD 1.1.4 refuses `90 + atan(1)` (a number plus an angle; the
property goes Invalid) and accepts `90 deg + atan(1)` (probe
`tests/out/probe_roll.py`); `frames.evaluate` drops the `deg` unit and
gained atan in degrees. The frame test now compares every Member's y axis
with the pure layout too, so a wrong roll fails.

The principal feet and collar ends enter at the pitch, so the TRADA peg
(1.5 D along the tenon) came out 10.7 mm from the oblique mortise face;
PegDistance is now `30 / sin(pitch)` there (45 deg: 42.4) so the hole keeps
one diameter of timber; at 35 deg the 89 mm tenon is then too short for
the relish rule (tested at 40 and 50 deg).

**Verification (2026-11-29, Flatpak 1.1.4):** pytest 152 passed
(`test_frames.py`: 9 principal roof layouts (1-3 bays, curved and no
braces, pitch 40 and 50, span 5600 with purlin level 0.4 and collar 0.7,
bay 4200 with trench 60) with zero plan errors or warnings on every
member; geometry: purlin bottom PurlinTrench under the principal's back,
purlin top == common rafter underside, ridge underside on the principals'
apex and top at the common apex underside, ridge birdsmouth depth, wind
braces' thickness square to the slope and centred half a trench under the
back, principal foot on the tie top; Trench depth, volume, warning,
refusals, entry from the other face). `tests/run_freecad_tests.sh frame`:
0 failed. New P: two bays, 74 timbers, 146 joints, 110 pegs: 6 principals,
3 collars, purlins and ridge in scarfed pieces, 8 wind braces, 20 common
rafters, 6 trenches; clean recompute (about 4 s), every Member where the
pure layout puts it including the expression roll, every timber a valid
single solid, zero interference between any two timbers, no warnings,
union of the plain timbers == timbers + clearances + peg holes (diff 6e-6
mm^3), trenches 50 deep, purlin and ridge pieces within 6 m; then pitch 50,
span 5200, purlin level 0.4, trench 60, wind brace reach 800 through the
sheet, the same checks each time. GUI suite 0 failed (Trench offered for
end-side and crossing). Screenshots looked at:
`docs/images/frame_principal_trusses.png`, `frame_trusses_purlins.png`,
`roof_truss_section.png` (principal feet on the tie, collar, purlins in the
backs as in Example 1, ridge on the apex), `roof_trench_windbrace.png`.

**Open:** queen post / queen strut trusses (Fig 5.36) and king post (Fig
5.35); curved wind braces; a seated ridge; principals in the end frames
only carry half the load a real gable would; common rafters over the
trusses are left out (a rafter at each truss would lie on the purlins
too); no BTLx mapping for the trench yet (piece 12).

### Step 4, piece 12 (2026-11-29): BTLx BirdsMouth, SimpleScarf, trench Laps (task 3)

**Read:** schema 2.3.1 (`BirdsMouthType`, `SimpleScarfType`,
`ScarfJointType`, `StepJointType`, `FreeContourType` and its attribute
groups, `PocketType`); manual 2.3.0 pp24-28 (BirdsMouth figures and
parameter table) and pp70-73 (SimpleScarf, ScarfJoint), downloaded to the
scratchpad, not the repo; compas_timber (MIT, via the GitHub API)
`fabrication/birds_mouth.py` (`planes_from_params_and_element`,
`_get_ridge_line_from_params_and_element`, `from_planes_and_element`),
`simple_scarf.py` (`_planes_from_params_and_beam`,
`volume_from_params_and_beam`), `free_contour.py`; compas_occ
`OCCBrep.trim` (keeps the part behind the plane, `is_point_behind_plane`),
which fixes which side of each BirdsMouth plane is the notch (compas trims
with each plane flipped). BTLx 2.3.1 has no BridleScarf or bladed scarf:
`ScarfJoint` is its own shape (classic, with lap depths and a table) and
`StepJoint` is a rafter-to-tie step, so neither is used.

**Mapped now (reader-equality rule as before):**
- `BirdsMouth`: ported reader `btlx.birdsmouth_region_from_params` (ridge
  from apex to rear point, two planes turned about it by Inclination1/2,
  notch = stock in front of both). `fit_birdsmouth` takes the region's two
  faces inside the stock (seat and plumb cut), the ridge where they meet,
  StartX/StartY/StartDepth at the apex, Depth at the rear, Angle from the
  ridge's run, and tries both orientations and the candidate inclinations
  until the reader rebuilds the joint's notch exactly (vertex sets to
  1e-5); notches across the whole width only (FaceLimitedFront/Back no).
  Every common rafter of both roofs: one over the plate, one over the ridge.
- `SimpleScarf`: compas' volume is the union of two quadrilateral prisms:
  the full section from StartX outwards (which only trims the part at
  StartX) and the stock beyond the splay from DepthRefSide under the
  reference side at StartX to DepthOppSide above the opposite side at
  Length in. A first reading as one convex polygon was wrong (the union has
  a reflex corner at the tip); the reader keeps the second prism, which is
  all of it that lies in the stock. Our `Scarf` (splayed, square butts)
  maps onto it exactly with DepthRefSide = DepthOppSide = the butt, the
  reference side being the face the piece's own half lies against; pins as
  Drillings.
- Trench (purlin housing): a box square to the principal's faces, written
  as a `Lap` (`fit_lap` now accepts any 8-vertex convex region, not only
  `Hexa`).

**Not done, and why:** `FreeContour` (anything else exact, e.g. the
notched lap's convex polygon or brace housings): its geometry depends on
the processing's tool position and counter-sink attributes and on per
segment inclinations; compas_timber's `FreeContour.apply` reads it through
those, and no reader was written and checked here, so nothing is exported
as a FreeContour yet. BridleScarf and bladed or bridled halved scarfs stay
listed as not exported (no BTLx processing has their shape).

**Verification:** pytest 155 passed (`test_btlx.py` +3: birdsmouth over a
plate at 45/35/55 deg and bird's mouth depths 45/40/30, the roof
generator's rafter with its plate and ridge BirdsMouths, a trench as one
Lap, splayed scarf with 0 and 4 pins and a 3D diagonal rolled pair; every
processing rebuilt by its reader equal to the joint's region; every
document validates). `tests/run_freecad_tests.sh btlx` 0 failed (429
checks): new P (one bay with principal trusses: every BirdsMouth region
empty in the final OCCT rafter and inside the stock, 2 per common rafter)
and S (splayed scarf: SimpleScarf region empty in each OCCT half and in
the stock, 8 Drillings, nothing left out); `btlx_roof.btlx` and
`btlx_scarf.btlx` validate against 2.3.1 (`BTLX_VALID`), also in CI.

### Step 4, piece 13 (2026-11-29): frame summary report (task 5)

`freecad/mortise/report.py` (pure): `html(data)` builds one self-contained
HTML page (inline CSS, inline SVG, no scripts): summary tiles, warnings,
an isometric overview (`iso_svg`, drawn from 3D polylines, so no GUI or
screenshot is needed), cut list, pegs and wedges, totals, a joint table
(label, type, members, tradition, built summary) and, per (joint type,
tradition), the rule keys the type asked its tradition for with status
(sourced / example / chosen / inherited) and source, plus the traditions'
citations. HTML rather than PDF: no PDF library ships with FreeCAD's
Python and a browser prints the page; chosen.
`traditions.recording(name)`: a context manager that swaps the tradition
for a recorder while a joint is laid out, so the report lists exactly the
rules each type consulted (an explicit property value still consults the
rule; the report says "asked", not "used"). Types that consult none
(Birdsmouth, Trench, HalfLap, Cog) say so ("built from where the members
are drawn"). `features.frame_report(doc)` collects the data (cut list,
timber warnings and invalid states, joint result warnings, edges of every
timber's final shape discretised at 2 mm), `features.write_report`; command
`Mortise_Report` (menu, after Cut list) writes `<document>_report.html`
beside a saved document.

**Verification:** pytest 159 passed (`tests/test_report.py`: every section
and row, status classes and the tally, escaping of warnings, overview inside
its box, empty overview, a type without rules). `run_freecad_tests.sh
cutlist` 0 failed, new R: one bay frame with principal trusses, the page
names every timber and every joint, no warnings, a rules table for every
joint type used, M&T peg diameter sourced and tenon thickness an example,
the overview drawn from every edge, no em or en dash in the page. Looked
at in headless Chrome (`docs/images/frame_report.png`).

### Step 4, piece 14 (2026-11-29): old-file safety audit

**CI.** The pushes of 87713fc and c602837 ran green (pytest, every
headless suite, BTLx schema, GUI):
https://github.com/sandbranch/FreeCAD-Mortise/actions/runs/46227393230.

**Fixtures from history.** `tests/fixtures/make_legacy.sh` makes a git
worktree of each listed commit beside the repository (the Flatpak's /tmp
is private), copies `make_legacy_fixture.py` in and runs it with that
commit's code. The script builds what the commit can (guarded by joint
type names and function signatures): a joints document (pegged, blind and
housed M&T, tusk, cross lap, splayed scarf; brace tenon and both halved
scarfs; English tying joint with a jowl post, lapped dovetail, bridle
scarf, notched lap; compound brace, arched axis and arched soffit braces),
box frames (one bay with curved braces and sills; two bays with the
coupled roof; two bays with principal trusses) and a shop drawing page,
and stores every timber's volume, bounding box, centre of mass and solid
count. Commits: 882320b (step 3 traditions), f9da647 (tying joints),
20f7b4f (step 4 braces), 0d68d2b (box frame), 8e5971f (running
dimension pages, with the old dimension objects), f919bca (coupled roof,
scarfed plates), 2b54019 (principal trusses), c602837 (before this
audit). 22 documents, 4 MB, in `tests/fixtures/legacy/` (force-added:
`*.FCStd` is ignored). The step 2 fixture (cf3b0e6) stays in the step 3
suite.

**Result: no geometry changed.** `tests/fc_legacy_test.py` opens each
document with the current code, touches every object and recomputes (a
wrapper on `Timber.execute` confirms every timber was rebuilt), then
saves, reopens and recomputes again: every timber equals the old commit's
numbers exactly (worst difference 0.0 on volume, bounding box and centre
of mass, in all 22 documents), no object touched or invalid, no
warnings, old shop drawing pages recompute valid. A negative control
(one member 1 mm wider) is caught. So no migration step was needed: every
property added since step 3 (TenonFace, TenonAlign, NotchAround, jowl,
curve, ScarfEnds, the result properties ...) defaults to the old
behaviour, and no tradition rule or auto meaning changed after 4012e47.

**Migration structure for later changes** (`freecad/mortise/legacy.py`,
pure, the FreeCAD-Paperfold pattern): `STEPS` keyed either by a property
whose absence dates an object or by a format number; `_Proxy.
onDocumentRestored` notes which properties were missing and the stored
hidden `MortiseFormat` (absent = 0), lets `setup` add the missing ones
with their defaults, applies `legacy.updates` and stamps the current
`FORMAT` (1). The step 3 migration (no Tradition: placeholder tradition,
DrawboreOffset 0 = plain pinned) moved there from `Joint.setup`.
`tests/test_legacy.py` keeps a snapshot (`tests/fixtures/legacy/
snapshot.json`) of every joint property's kind, default and enum and of
every tradition rule's value on one context, and fails on any change with
the instruction to decide on a legacy step and fixtures
(`python3 tests/test_legacy.py --update` after deciding).

**Verification (2026-11-29, Flatpak 1.1.4):** pytest 163 passed (4 new);
`tests/run_freecad_tests.sh` all suites 0 failed including the new
`legacy` suite (MORTISE_LEGACY_OK, also in the workflow) and the step 3
fixture migration (M).

### Step 4, piece 15 (2026-11-29): IFC export

**C2 or direct, decided: direct.** Checked first: the Flatpak 1.1.4 and the
official 1.1.4 AppImage the workflow uses both ship IfcOpenShell 0.8.4
(`site-packages/ifcopenshell`, LGPL-3.0-or-later per the Flatpak's
licence folder). FreeCAD's BIM exporter (`Mod/BIM/importers/exportIFC.py`)
serialises a Part shape with `ifcopenshell.geom.serialise(schema,
brep_string)` into an IfcAdvancedBrep; `freecad/mortise/ifc.py` uses the
same call on each final Timber shape. C2 (Arch Structure as the Member)
was not built: it changes what a Member is in every saved document (the
legacy fixtures of piece 14), and the BIM exporter would write the
Structure's plain extrusion unless the Timber were exported anyway.

**What is written** (IFC4, millimetres; class per Member `Role`, a new
string property set by `make_box_frame` from `frames.MemberDef.role`,
empty for hand-made timbers, which are classed by axis: within 5 deg of
vertical IfcColumn, of level IfcBeam, else IfcMember BRACE): posts
IfcColumn COLUMN; plates, sills, ties, ridge IfcBeam BEAM; braces and wind
braces IfcMember BRACE; rafters and principals RAFTER; collars COLLAR;
purlins PURLIN. Placement = the member frame; body = the final shape moved
into it; an Axis polyline on straight members; IfcMaterialProfileSetUsage
(CardinalPoint 5) of a profile set per section with an
IfcRectangleProfileDef and the material "Oak (green, TRADA)" (category
wood) when every joint is TRADA; pset Mortise_Timber (section, stock
length from the cut list, joints, notes, role) and Qto_*BaseQuantities
(Length, CrossSectionArea, NetVolume). Pegs: IfcMechanicalFastener DOWEL
(pset Mortise_Peg diameter and length), wedges USERDEFINED "wedge". Each
Joint: IfcRelConnectsWithRealizingElements (pegs realizing, ConnectionType
= joint type, Description = summary) or IfcRelConnectsElements without
pegs. Each document group holding timbers (the box frame): an
IfcElementAssembly RIGID_FRAME aggregating its timbers and their pegs, in
the storey; other elements directly in the storey. Command
`Mortise_ExportIFC` (menu after Export BTLx, `<document>.ifc`).

**Found on the way (both verified in the IfcOpenShell 0.8.4 source or
output):** `geometry.edit_object_placement(..., is_si=False)` scales the
translation of the numpy matrix it is given in place (lines 115-117), so
the body, moved by the same matrix afterwards, came out displaced by the
translation x 0.999; the read-back bounding box check caught it (bodies
off by up to 5.2 m with exact volumes); it now gets a copy. And
IfcOpenShell's geometry kernel returns an advanced B-rep as loose faces
(no shell or solid) in metres, so the test closes them into a solid
(`Part.Solid(Part.Shell(faces))`, which must be closed) and scales by 1000
before comparing.

**Verification (Flatpak 1.1.4):** pytest +3 (`tests/test_ifc.py`: roles,
axis rule, every role the frame generator uses has a class).
`tests/run_freecad_tests.sh ifc` (new `fc_ifc_test.py`, also in the
workflow), 0 failed, everything read back from the written file with a
fresh `ifcopenshell.open`: F one bay frame with sills, curved braces and
principal trusses: 41 elements for 41 timbers (4 columns, 7 beams, 12
braces, 14 rafters, 2 collars, 2 purlins), every body closed with the
timber's volume (worst 1.8e-14 relative) and bounding box (worst 5e-12
mm), 56 DOWELs == the cut list's pegs with the pegs' volume and place,
profile set usage with the member's section and green oak on every
timber, 7 profile sets for 7 sections, one assembly with every timber and
peg in the storey, 79 connections == 79 joints each with its pegs, stock
length and net volume, placements == member frames, Axis on the 33
straight timbers and advanced B-reps for the 8 curved braces,
`ifcopenshell.validate` no errors. T: a tusk tenon's wedge as a
USERDEFINED fastener of the wedge's volume, loose timbers in the storey,
classed by axis. GUI: the Export IFC command writes the file with an
element per timber. Legacy and frame suites unchanged (the new Role
property has no effect on geometry).

### Step 4, piece 16 (2026-11-29): king and queen post trusses, curved wind braces, seated ridge

**Book (rendered PDF pages 53, 54, 117):** p52 king post truss (Fig 5.35:
king post from the tie to the apex, the principals into its head, struts
from its foot to the principals at the purlins, the post in tension, its
foot tenon into the tie originally long and double-pegged or through) and
queen post truss (Fig 5.36: two posts on the tie, a straining beam between
their heads, struts, purlins over the posts, principals halved at the
apex); Fig 5.37a: members in one plane, pegged M&Ts, the king post head
flared to take the principals and the ridge in a slot in its top. p116:
curved wind braces above the principal rafters, all braces of curved stock
(Fig 9.4.8 shows them arching under the purlins between the trusses). No
dimensions: every size, level and depth below is chosen.

**Built** (`frames._principal_roof(..., braces, truss)`, `ROOFS` gained
"King post trusses" and "Queen post trusses", `TRUSSES` maps them; new
sheet cells `RidgeSeat` 30, `WindBraceRise` 50, `KingPostWidth` 200,
`StrutWidth` 100, `StrutDepth` 150, `StrutFoot` 250, `StrutHead` 0.2,
`StrainingDepth` 200, `StrainingDrop` 300):
- king: king post (Role kingpost) from the tie top to the ridge top, foot
  M&T blind with 2 pegs turned along the tie; principals end at its faces,
  M&T into its sides with the tenon two thirds of the principal's depth
  from the underside (WidthOffset -depth / 6; a full-depth sloping tenon
  rose into the ridge slot at 40 deg pitch, the conflict check caught it)
  and PegDistance 30 / cos(pitch) (they enter at the pitch off square; at
  50 deg 30 / sin left 15.7 mm of edge); the ridge in a slot in the king
  post head (`Trench` gained the end slot: a crossing member through the
  section but short along the axis, depth from the end); struts (BraceTenon
  both ends) from the king post 250 above the tie to the principal's
  underside under the purlin point. The flared head is not modelled.
- queen: queen posts with their axis through the principal's purlin point,
  foot M&T (2 pegs, turned), head M&T up into the principal's underside
  (turned, 30 / cos peg depth), a level straining beam tenoned between the
  inner faces StrainingDrop below the underside there, struts from the
  posts' outer faces out to the principal at StrutHead of its length
  (0.25 put the strut tenon into the wind brace's tenon at 50 deg; a sweep
  of 0.15 to 0.35 over five parameter sets left 0.15, 0.2 and 0.3 clean).
- seated ridge (collar and queen trusses, halved apexes): the ridge's
  depth grows by RidgeSeat so its underside is RidgeSeat below the
  principals' apex, and a `Trench` per principal with the new joint
  property `SeatInLap` houses it. That housing necessarily overlaps the
  apex half lap's removal inside each principal (both cut the top of the
  overlap zone), so `MemberCut.shares` = ("lap",) tells
  `core.cut_conflicts` to leave that pair alone; the frame suite's OCCT
  interference and bookkeeping checks cover the real geometry. RidgeSeat 0
  makes no seat joints (the ridge rests on the apex, as before).
- curved wind braces: with `braces="Curved"` every wind brace is an arched
  axis member bowing WindBraceRise in the slope into the corner between
  principal and purlin; the CurveFace per (side, direction) is
  `WIND_BOW_FACE`, found numerically (the arc's middle nearer the corner
  than the chord's) and checked by the tests.
- IFC roles: king and queen posts IfcMember POST, struts and straining
  beams STRUT.

**Old files and the snapshot reminder:** `SeatInLap` is a new joint
property (default False = the old Trench), so `tests/test_legacy.py`
failed as designed; decided: no legacy step (the default keeps old trenches
as they were, and the end slot only builds joints the old code refused),
snapshot updated. The legacy suite still rebuilds all 22 fixtures equal.

**Verification (Flatpak 1.1.4):** pytest (`test_frames.py`: 18 king and
queen layouts (1-3 bays, straight, curved and no braces, pitch 40 and 50,
span 5600 with purlin level 0.45, bay 4200 with king post 225 and strut
foot 300, RidgeSeat 0) with zero plan errors and warnings on every member;
king post geometry (tie top to ridge top, slot as deep as the ridge,
region == ridge section x post width, principals ending at its faces,
struts on the post face and the principal underside, 2 foot pegs); queen
post geometry (posts under the purlin point, heads on the underside,
straining beam level between the inner faces, struts); collar truss ridge
underside RidgeSeat below the apex, seats seated; curved wind braces bow
WindBraceRise in the slope into the corner for all three trusses).
`tests/run_freecad_tests.sh frame`: 0 failed, new K (one bay king post
trusses, curved wind braces: build and five sheet edits (pitch 50, span
5200, king post 225, ridge seat 40, wind brace rise 70), each with clean
recompute, members where the layout puts them, valid single solids, zero
interference between any two timbers, no warnings, frame bookkeeping; the
slot measured on the OCCT king post: what the ridge's box takes from the
plain post == ridge section x post width) and Q (two bays queen post
trusses: 6 queen posts, 3 straining beams, 6 struts; seats in all six
principals with nothing of the ridge's box left in the OCCT principals;
five edits incl. pitch 40, StrutHead 0.3, RidgeSeat 20).
pytest 187 passed. The full `tests/run_freecad_tests.sh` run with this
code: headless, joints, step 3, tying, step 4, frame, cut list, BTLx,
legacy, IFC and GUI suites all with their markers; drawings 0 failed when
re-run on its own (its one failure in the full run came from the
unfinished piece 17 test, now stashed). Screenshots (`tests/shots_trusses.py`,
looked at): `docs/images/frame_king_trusses.png`, `frame_queen_trusses.png`,
`roof_king_section.png` (king post from the tie to above the apex with
the ridge slot in its head, principals into its sides, struts from its
foot to the principals under the purlins, purlins in the backs, as Fig
5.35), `roof_queen_section.png` (two queen posts under the purlins,
straining beam between them, struts out to the principals, ridge above
the halved apex, as Fig 5.36), `roof_curved_windbraces.png` (pairs of
curved wind braces arching under the purlin between the principals, as
in Fig 9.4.8), `roof_ridge_seat.png`, `roof_king_head.png`.

### Step 4, piece 17 (2026-11-29): joint detail pages (started, stashed, not committed)

Stopped at a clean point when the session was wound down; the work is in
`git stash` ("piece 4 joint detail pages (WIP)": `freecad/mortise/details.py`,
`tests/test_details.py`, `drawings.make_joint_details` appended to
`drawings.py`, section J of `tests/fc_drawings_test.py`). `git stash pop`
restores it.

**Convention, sourced:** Beemer, *Learn to Timber Frame* (Storey 2016,
David's copy in Library/Books/Architecture/Timber Frame), p34: the
shoulder-to-shoulder length of a tenoned piece is the critical dimension
that decides the building's size, the tenon length matters much less; the
same book lays joints out from reference faces (pp36, 55). So a detail
dimensions each joint from its shoulder: on the tenoned member from the
shoulder (axis meets the joint's end plane) to the tenon end and peg
centres; on the mortised member from the shoulder line (near edge of the
partner's shoulder footprint) to the mortise ends, peg centres and the
footprint's far edge; laps and housings from the near end of the region.
(Web search was unavailable this session; the local book was read.)

**State:** `details.marks` / `best_face` (pure) pass 3 pytest cases (Fig
AIII.1 beam: peg centre 25.5 and tenon end 89 from the shoulder; its post:
mortise 150 from the shoulder line, peg at 75; a cross lap from the region
end). `make_joint_details(timber)` makes a page with small base views of
the faces used and one TechDraw DrawViewDetail per joint (up to eight,
grid 4 x 2), finds the detail's x offset by matching the joint's positions
to the detail view's vertices, and writes the dimensions into the same SVG
overlay as the shop drawings (so `page_dims` / `remeasure` work). Measured
in the one full run that included it: on the Fig AIII.1 beam and post
every detail value equals the joint's own distance from the shoulder
(worst 0), remeasure 0, no label overlap, DXF written; on the frame's jowl
post every value matched too but some labels fell outside the drawing
frame (the one failing check). **Left:** fit the detail grid and the label
rows inside the frame for dense posts (scale per detail, fewer rows),
a command and GUI test, docs and screenshots; DrawViewDetail's AnchorPoint
convention was not probed separately (the anchor is computed from the base
view's projected vertices).

**Not started:** BTLx FreeContour reader/export (task 5).

### Step 4, piece 18 (2026-12-09): cruck frames

David's all-time favourite frame. Sources first: `docs/cruck-sources.md`
(Alcock, *Cruck Construction*, CBA RR 42, 1981, with F. W. B. Charles's
carpentry chapter pp24-27; the VAG cruck database codes; Alcock and
Woodward on Bedfordshire; TRADA; Ryan; Sobon, *Hand Hewn*; Law,
*Roundwood Timber Framing*; HER "cruck spur"; Cook). Facts and figures
only, with pages; what no source gives is marked chosen there and in the
sheet. Brunskill, Hewett, Brown and the CBA illustrated glossary were not
available.

**Environment change found on the way:** the Flatpak updated itself to
**FreeCAD 26.3.0** (2026-12-06) with **IfcOpenShell 0.9.0**, which has no
`ifcopenshell.geom.serialise` (commented out in `geom/main.py`). The IFC
export (piece 15) failed there. `ifc.mesh_rep` now writes an
IfcTriangulatedFaceSet from `Shape.tessellate(0.05)` when `serialise` is
missing (FreeCAD 26.3's own BIM exporter falls back the same way, read in
its `exportIFC.py`); `fc_ifc_test.py` checks exact B-reps on 0.8 and the
tessellated bodies on 0.9 (timbers worst 7.7e-6 relative volume, pegs
under 1e-3). Every other suite passed unchanged on 26.3. CI still pins the
1.1.4 AppImage.

**Cruck blade member** (`core.CRUCK`, Member `Curve` "Cruck blade",
`Elbow` point, `BendRadius`, `Tree` mark): straight foot leg, circular bend
tangent to both legs, straight head leg (`core.bend_of`, `Bend`,
`leg_frame`, `cruck_curve`). Unlike an arched brace it takes joints on the
side of either leg: `core.joint_frames` lays the joint out in the leg's
straight frame and records the leg on each `MemberCut`; `plan_cuts`
refuses any region or added solid reaching past the leg's tangent point
("onto the bend ... move it, or make the bend radius smaller"), and an end
joint at a leg's knee end is refused up front. `CurvedBody` and the cut
list's stock extents handle both bent kinds (`arc_points` adds the exact
extremes). A3 intact: the curve comes from Member parameters only.

**Joint changes:** `HalfLap` takes `Pegs` / `PegDiameter` (Charles p25: up
to four pegs per lap, scattered, not on one line): pegs square to the lap
face through both members, spread along the zone's diagonal, holes in each
member's remaining material incl. a dado bridge (the first frame
bookkeeping run was off by exactly that bridge hole, 12272 mm^3 per peg);
tradition rule `lap_peg_diameter` (TRADA 25 mm, p52; placeholder 1 in.,
Law), spacing and edge warnings. Skew and drawbore of Charles's pegs not
modelled. New type `Butt` (corner, or two members drawn past each other):
both ends trimmed on the bisecting plane. Legacy: format 2, a half lap
from an older file with a hidden nonzero `Pegs` (left by a type switch)
gets 0; snapshot updated (only additions: the new rule).

**Generator** (`crucks.py`, pure; `features.make_cruck_frame`, shared
`_build_frame` with the box frame; command Mortise > Cruck frame...):
`cruck` Full / Raised / Base, `apex` Crossed (D) / Saddle (C) / Yoke (H) /
Butted (A/B), `plates` Tie ends / Spurs (spurs: open truss, no tie),
`braces` Straight / Curved / None, `roof` Common rafters / None. 58 sheet
parameters. Plate height comes from the rafter plane (purlin tops), so
eaves follow pitch and purlin sizes. Defaults tuned with the conflict
checks over 60 variants and 24 other parameter sets; notable: SaddleDrop
150 (the two head tenons otherwise meet in the saddle), raised feet keep
the elbow at 2500, base cruck tie at 3500 with purlins 0.6, collar 0.8,
wind braces 900 / 450, straight ends 250, and no collar under a saddle,
yoke or apex tie on a base cruck. Butted needs pitch over 45 deg (refused
otherwise): the diagonal ridge's side corners rest on the rafters, no
birdsmouth. IFC: blades IfcMember USERDEFINED "cruck", spurs and saddles
IfcBeam, yokes COLLAR. Cut list: one "Tree" line per pair (two blade
thicknesses + 5 mm kerf, chosen), mirror-halves check. BTLx: blades as
blanks, joints listed as not exported.

**Verification (2026-12-09, Flatpak FreeCAD 26.3.0):**
- `python3 -m pytest tests`: 281 passed (93 new in `tests/test_crucks.py`:
  bend geometry, refusals, legs, pegged lap incl. bridge holes and the
  spacing warning, butt, 60 layouts (5 type and plate combinations x 4
  apexes x 3 bay and brace sets)
  and 24 parameter sets with zero plan errors, conflicts and warnings,
  geometry (feet, elbow, apex, plate on tie, purlin trench, rafters on the
  purlins, tree marks), variants and errors, tree lines, IFC roles; pure
  helper `tests/cruck_layout.py`).
- `tests/run_freecad_tests.sh`: all 13 suites passed (headless 399, joints
  435, step 3 284, tying 550, step 4 436, frame 250, **cruck 161**, cut list
  33, drawings 157, BTLx 429, legacy 169 (all 22 old fixtures identical),
  IFC 29, GUI 158), BTLx files `BTLX_VALID`. Cruck suite: C one bay full
  crossed through six sheet edits, a refused bend radius and recovery; A
  saddle, yoke, butted; S two bays spurs curved braces (scarfed plates,
  purlins, ridge); B base and raised; E exports; R save, reopen, full
  recompute, undo/redo. Each step: clean recompute (0.6 to 3.4 s), every
  Member and bend where the layout puts it, valid single solids, **zero
  interference between any two timbers**, no warnings, union of the plain
  timbers == timbers + clearances + peg holes; blade bend faces of radius R
  -+ depth/2 found on the OCCT shape, the two blades of a truss equal in
  volume. E: stock lengths == shapes, tree lines, four shop drawing pages
  (overall == cut list, remeasured 0), BTLx schema valid, IFC element per
  timber and `ifcopenshell.validate` clean. GUI: the command builds a yoke
  frame from its panel in one undo step, Base switches plates to spurs.
- Pictures (`tests/shots_crucks.py`), looked at, in `docs/images/`:
  `frame_cruck_2bay`, `cruck_truss_{crossed,saddle,yoke,butted,base}`,
  `cruck_apex_crossed`, `cruck_tie_lap`, `cruck_purlin_windbraces`.

**Open:** (tapered blades: piece 21.) Upper, jointed
and middle crucks, the
wall-head knot, the rearing peg mortise, lap peg skew and draw not built.
End sills and wall posts were deferred on purpose (2026-12-09): the plate
lies outboard of the sill line, and the sources give no fixed wall-head
detail (Charles p26 names three); see docs/cruck-sources.md.
No BTLx mapping for blade joints. The blade shop drawing was looked at in
piece 20 (below): its end views and joint notes overlapped; fixed.

### Step 4, piece 19 (2026-12-09): cruck sills

David asked for sills under the cruck frames. Sources (rows added to
`docs/cruck-sources.md`): Mercer quoted by Alcock p3 (blades may rise from
a timber sill or a low stone base), Addyman in Alcock p38 (with
timber-framed walls the blades rest on sill-beams; northern England
padstones), Charles p26 (trusses reared onto sill-beams so the feet are
level and tenoned against spreading; post and blade both tenoned into the
sill-beam as one wall-head solution; a sill with its plinth could still be
pushed over under wide arches), Sobon *Hand Hewn* p17 (long and end sill)
and p71, TRADA p91 (Figs 8.2, 8.3: sill on a low wall, still best
practice). Printed pages checked in the PDFs.

**Built:** `cruck_frame(..., sills=True)` (also `make_cruck_frame`, panel
checkbox "Blades tenoned into sills", on by default): a sill under each
row of feet (`SillWidth` 350, `SillHeight` 200, chosen: the leaning
blade's foot is 302 across), top at FootLevel, running past the end
trusses like the plates and scarfed like them; each blade foot a blind
MortiseTenon turned along the sill (TRADA tenon 38 x 200 x 89), one
drawbored 19 mm peg `SillPegDistance` 40 above the sill top. End sills and
wall posts into the sills are not built.

**Tradition pinned:** every cruck joint now records TRADA
(`crucks.TRADITION`). Found because the GUI suite runs with the document
default set to Placeholder: under it every cruck variant (sills or not)
already gave relish and lap peg spacing warnings and, in base crucks,
colliding tenons (sweep of all 60 variants); the old GUI frame happened to
avoid them. The sizes were tuned and checked against TRADA only.

**Found:** a peg square to the cheeks of a leaning tenon is tilted to the
receiving member's faces; the stored hole region (`Cyl`, flat ends) then
pokes 114.3 mm^3 out of one side of the sill and falls short by the same
on the other (probe `tests/out/probe_sillfoot.py`); the OCCT cut is right
(the tool overshoots). The cruck suite's bookkeeping now counts a
receiving hole as its tool clipped to the member. The pure conflict check
uses the region, so it is off by under 1 mm at such a hole's ends.

**Verification (2026-12-09, Flatpak 26.3.0):** pytest `test_crucks.py` 94
(new `test_cruck_sills`: two sill pieces per side over two bays within
MaxPieceLength, top at FootLevel under the feet for full, raised and base
crucks, the turned tenon, one peg, the foot's footprint inside the sill
width, no problems, every joint TRADA, `sills=False` makes none); sweep of
all 60 variants with sills clean under TRADA. `run_freecad_tests.sh cruck`
0 failed (sills in every frame of the suite: zero interference, the
bookkeeping closes, each blade below the sill top == its tenon less its
peg hole); GUI 0 failed (sills by default, under a Placeholder document
default). Pictures looked at: `docs/images/cruck_sill_foot.png`,
`cruck_sill_foot_apart.png` (slot along the sill top, peg hole in its
side, the 38 mm tenon), and the frame and truss pictures re-rendered with
sills.

### Step 4, piece 20 (2026-12-09): arch-braced cruck trusses

Sources (pages checked in the PDFs): Charles in Alcock p26 (blades and
braces joined by multi-pegged mortise and tenons, continuous from the
brace foot to the centre of the cross beam, "the perfect open
arched-truss"); Sobon, *Hand Hewn* p70 (caption: arch braces from the
blades to the collar). A first layout from the head leg to the collar
left the brace only 15 deg off the blade; real arch braces belong to open
hall trusses and rise from low on the blade, so they were moved.

**Built:** `cruck_frame(..., arch="Curved"|"Straight")` (panel combo
"Arch braces (open truss)", which switches the plates to spurs; default
None): open trusses only (spurs, full or raised; a tie-end or base cruck
truss is refused with a message), from each blade's foot leg at
`ArchFoot` 0.4 (foot 0, elbow 1) on its inner face to the collar's
underside, `ArchGap` 50 clear of the centre (head y = centre - gap -
depth / 2 / sin of the foot-to-centre angle, so deeper braces move out),
150 x 200, BraceTenon with two pegs at each end. Curved: ARCHED_AXIS bowing
`ArchBraceRise` 120 towards the elbow (CurveFace chosen from the
evaluated geometry, checked by `test_arch_brace_geometry`), straight ends
`ArchStraightEnds` 400. Values found with the conflict checks over every
apex x full/raised x curved/straight and nine parameter sets.

**Verification (Flatpak 26.3.0):** pytest `test_crucks.py` 117 (23 new:
16 layouts, 6 parameter sets x 2, geometry: foot on the foot leg's inner
face at ArchFoot, head on the collar underside, bow nearer the elbow than
the chord, heads clear by 2 x gap + depth, refusals, none by default).
`run_freecad_tests.sh cruck` 0 failed with new section H (full cruck
curved arch braces, then ArchBraceRise 160; raised cruck straight, then
ArchFoot 0.3: zero interference, bookkeeping, no warnings); GUI 0 failed
(arch braces switch the plates to spurs). Pictures looked at:
`docs/images/cruck_truss_arch.png` (pointed arch from the foot legs to
the collar centre), `frame_cruck_arch.png`.

**Shop drawings of bent members (same day).** Looked at the blade, arch
brace and sill pages (`docs/images/shop_cruck_blade_techdraw.png`). A bent
blade's end views are as tall as its bend, and they sat in a fixed slot:
they ran over their captions and the joint notes; and the first view's
far-end running labels reached into the right column over the notes (the
spur page too). Now the end views hang from a line under their captions by
their projected extent, and the notes go into the first gap under them
that holds them all, clear of every label reaching into the column, above
the title block (a "... n more lines" line if nothing fits). New check in
the cruck suite (E): no note line overlaps a dimension label or end view
or the title block on the blade, yoke, spur and collar pages; it fails on
the old code (blade and spur) and passes now. Drawings, cruck and GUI
suites 0 failed.

**Frame survey.** `docs/frame-survey.md`: a first pass over the timber
framing shelf for new frame generators (German Kehlbalkendach with
stehender/liegender Stuhl from Holzer, US square rule frames from Beemer
and Sobon, the reciprocal frame from Larsen, the Japanese wagoya, the Dutch
barn H-bent). Its page references are not yet checked by hand.

### Step 4, piece 21 (2026-12-09): tapered cruck blades

Source: Sobon, *Hand Hewn* p70 (caption: "gently curved and tapered
blades"), p71 (blades squared or halved from a curved trunk or branch).
No figures anywhere: the amount is chosen.

**Model** (`core.Curve.head`, Member `HeadDepth`, 0 = no taper; sheet
`BladeHeadDepth` 220 against `BladeDepth` 300): the foot leg keeps the full
depth, the head leg is a prism of the head depth on the same axis, and the
bend narrows between them: `core.taper_of` gives a `TaperedBend`, a
profile in the bend plane (outer arc radius R + d / 2 tangent to both legs'
outer faces, inner arc R - d / 2 tangent to both inner faces, d the foot
depth; lines between) extruded across the width. Why not a continuous
taper: every joint on a leg is laid out in that leg's straight frame
(`leg_frame(f, 1)` now has the head depth), so a prism keeps every joint
type exact; a taper along the leg would make laps, trenches and tenons
approximate. `straight_limits` moves the "onto the bend" limit to the ends
of the narrowing. Area exact by Green's theorem with the arcs integrated
(checked against a 4000-segment polygon to 1e-6, OCCT volume equal to
1e-9 relative); OCCT builds it from lines and exact arcs (`shapes.
tapered_bend_solid`). Old files: `HeadDepth` 0 = the old body exactly.

**Retuned for the thinner heads (chosen, found with the sweeps):**
`PurlinTrench` 125 -> 100, crossed apex `RidgeDepth` 150 -> 130 (their
housings would take more than half the 220 head). Half lap pegs now run
along the longer diagonal of the lap zone (an oblique collar lap made a
long and a short diagonal; the short one put pegs 39.5 mm apart on one
side). The ridge over a saddle or yoke dropped from about 500 / 800 to 440
/ 740 mm: the rest is the purlins' projection and the saddle or yoke drop.

**Verification (Flatpak 26.3.0):** pytest 317 passed (`test_crucks.py`:
tapered blade at heads 260, 220, 150: legs and depths, arcs tangent to both
legs' faces, exact area, volume bookkeeping, stock points; no-taper
equivalence, refusals (head deeper than the blade; a radius whose plain
bend fits but the narrowing does not; a lap reaching into the narrowing);
layouts with no taper and with BladeDepth 340 / head 230 over every apex;
all 60 variants clean). All 13 FreeCAD suites pass, legacy fixtures
identical; cruck suite: OCCT blade == pure volume, slices across the head
leg (200 x 220) and the foot leg (200 x 300), sheet edits BladeHeadDepth
320 (no taper) and 240 with every frame check. Pictures re-rendered and
looked at (`docs/images/cruck_truss_*.png`, `frame_cruck_*`).

### Step 4, piece 22 (2026-12-10): German collar beam roof with a standing Stuhl

Sources first: `docs/german-roof-sources.md` (Holzer, *Statische
Beurteilung historischer Tragwerke* 2, Ernst & Sohn 2015, ISBN
978-3-433-03058-5: pp123-124, 131, 134-135, 140, 145, 162-166 with Bild
5.45 and 5.51 rendered, 190-191; Opderbecke, *Der Holzbau* p45, the scan
OCRed with tesseract's German model). The survey's other candidates
(Beemer, Sobon, Larsen, wagoya, Dutch barn) are still unchecked.

**Tradition** `traditions.HOLZER`, "Historic German roofs (Holzer)", base
TRADA: tenon a third of the member (p131), 24 mm pegs in tenons and laps
(p145), drawbore 0 (p124: an undersized hole instead), cog for tie laps
(p190). Appended to `TRADITIONS`, so stored enum values keep their
meaning; the legacy snapshot reminder fired on the joint's `Tradition`
enum and was answered with no legacy step (additions only), snapshot
updated.

**Generator** `german_roofs.py` (`collar_roof(bays, stuhl, couples,
wallplates, headbraces, values)`, `features.make_german_roof`, command
Mortise > Collar roof, `GermanRoofPanel`): Holzer's worked example as the
defaults (10 m span, 7.50 m high, couples 0.90, ties 24/36, the rest
16/16, collar at half height, Binder every third couple, posts 2.80 in,
Steigstreben from 1.00 m rafter-parallel). Joints: rafter foot blind M&T
into the tie (one peg 36 / sin(pitch) along the tenon, so one 24 mm
diameter to the oblique face), apex and collar HalfLap pegged, Cog for
tie on wall plate, sill on tie, collar on plate (CogDepth 25: Opderbecke 2
to 3 cm), posts M&T into sill and plate, Steigstreben HalfLap onto tie,
post and collar, head braces BraceTenon (at the post 0.45 x post deep, 5
mm clearance: two meet in an inner post). Bundseite: the tie is set back
so its +x face is flush; the strut laps use `LapFlip` = side A only,
because the lap normal follows the strut's direction (found when the
first check showed side B buried). `_check_stuhl` refuses a plate not
under the collar, a strut missing its post, a strut past the middle.

**Verification (2026-12-10, Flatpak FreeCAD 26.3.0):** pytest
`test_german_roofs.py` 70 (54 variants and 9 parameter sets x 3 bay counts
with zero plan errors, conflicts and warnings; all 18 strut housings open
onto the Bundseite; Bild 5.51 geometry; refusals; Holzer rules and
statuses; IFC roles); whole pytest 387 passed. `run_freecad_tests.sh
german`: G (two bays: Holzer on every joint, tenon 53.33 = 160 / 3, one 24
mm peg on the mortise hole's axis (no draw), six roof states incl. span
9000, ridge 8000, spacing 1000, collar 3500, cog 30: clean recompute,
members where the layout puts them, valid single solids, zero
interference between any two timbers, no warnings, bookkeeping closes,
every strut housing on the OCCT shapes open to the Bundseite with the
strut flush), N (no Stuhl), E (cut list volume and pegs, BTLx valid, IFC
element per timber, 4 posts IfcColumn, validate clean), R (save, reopen,
undo, redo). GUI: the panel builds a roof in one undo step, every joint
Holzer under a Placeholder document default. Found by the FreeCAD checks
and fixed in the parameters, not the code: a steeper or narrower roof
lifts the strut's crossing into the head brace's foot (the conflict check
says so); the sweep sets move the strut foot in. Pictures looked at:
`docs/images/roof_german_{stuhl,binder,couple,stuhl_long,
strut_lap_apart,foot}.png` (the Binder section has Bild 5.51's layout).

**OCR.** David has more old books to scan. `~/.local/bin/ocr-book IN.pdf
[LANGS]` (ocrmypdf, German and Fraktur models in ~/.local/share/tessdata,
plain PDF output because the PDF/A step's Ghostscript fails here).

**Open:** lying Stuhl (Bild 6.40), Versatz, scarfs in the longitudinal
timbers, Opderbecke's cog width (which timber's width is meant was not
settled).

### Step 4, piece 23 (2026-12-10): lying Stuhl (liegender Stuhl)

Book first: Holzer pp186-189 and p200 (text) and p220 (Bild 6.40 rendered
at 500 dpi, measured on its own dimension chain); rows in
`docs/german-roof-sources.md`. The canonical lying Stuhl has pentagonal
sill and plate so the post bears square on both (p186); the post's foot
tenon is not pegged and the Binder rafter often lies directly on the
post, sometimes with an air gap (p187); the Spannriegel's tenon sits in a
vertical slot through the post head, two pieces of a third of the post
left beside it, usually pegged, with a Versatz (p189); later economy
forms leave out the Spannriegel or the pentagonal sill (p200). Bild 6.40:
same roof as Bild 5.51, posts 20/30, Spannriegel with the collar 0.25 m
above it (not touching), head braces from the post to the Spannriegel.

**Built** (`collar_roof(stuhl="Lying")`, `STUHLS` gained "Lying", panel
combo and a `LyingGap` field): per Binder two posts parallel to the
rafters, `LyingGap` 20 under the Binder rafter (the post's foot point
follows pitch and sizes as an expression), foot M&T into the tie
without a peg, a 60 x 60 turned unpegged tenon up into the plate (the 300
post meets the 160 plate over about 360 mm; across the plate the sloping
tenon drifts 34 mm, so the tradition's third, 67, breaks out; the plate
is centred on the post axis 30 above its underside), the plate cogged
under every collar, a level Spannriegel `SpannriegelDrop` 100 under the
plate with a through tenon (a third of its thickness) and one 24 mm peg
into each post, head braces (BraceTenon) from `KneeBraceFoot` 2400 on the
post to `KneeBraceHead` 4000 on the Spannriegel. Economy form: no sill.
Why not Bild 6.40's 0.50 m foot: its system line, taken literally, puts
the 30 deep post into the rafter (139 mm between axes at 3.50 m against
230 needed); with 0.50 m and a parallel post the gap is 186, larger than
Holzer's description. Refusals: LyingGap below 0, the plate running into
the rafters, a Spannriegel whose tenon would reach above the post's head
(the post's end is square to its axis, so the box stops (depth / 2)
cos(pitch) = 83 under the plate at the inner face: 88 at least), head
braces meeting past the middle (an 8 m span needs its own
KneeBraceHead).

**Verification (2026-12-10, Flatpak 26.3.0):** pytest 437 passed
(`test_german_roofs.py` 120: 18 lying variants and 12 lying parameter
sets x 3 bay counts with zero plan errors, conflicts and warnings,
including LyingGap 0 and 150 and SpannriegelDrop 89; Bild 6.40 geometry:
axis distance to the rafter == half depths + gap, plate on the heads,
Spannriegel under the plate, collar clear, head braces, unpegged foot,
Spannriegel tenon a third and pegged; refusals). `run_freecad_tests.sh
german` new L: two bays, 47 timbers, 93 joints; defaults and edits
LyingGap 120, SpannriegelDrop 140, KneeBraceFoot 2200, RidgeHeight 8500,
CollarHeight 4000: clean recompute, members where the layout puts them,
valid single solids, zero interference between any two timbers, no
warnings, bookkeeping (diff under 1e-4 mm^3), each post above the
plate's underside == its head tenon on the OCCT shapes, Spannriegel
clear of the collar; refusal. GUI: Lying from the panel keeps head
braces enabled, LyingGap from the panel. Pictures looked at:
`docs/images/roof_german_lying.png`, `roof_german_lying_binder.png`.

**Open:** pentagonal sill and plate (needs a non-rectangular member
section), two wall plates per side (p187), the Spannriegel's Versatz,
the lying Stuhl's lengthwise bracing.

### Step 4, piece 24 (2026-12-10): Japanese tradition, kama tsugi, okkake daisen tsugi

Sources first: `docs/japanese-sources.md` (Sato and Nakahara, *The
Complete Japanese Joinery*, Hartley & Marks; PDF page = printed + 16;
Engel, *Measure and Construction of the Japanese House*, epub, cited by
figure). Nakahara's joint figures are drawn for 120 mm timber with the
carpenter's square (15 mm) as the unit (p199); they were rendered at 300
dpi and measured. Found while checking: p231 grades the **mudsill**
splices (kanawa best, koshikake kama medium, koshikake ari low), not the
keta's; the tradition cites it that way.

**Tradition** `traditions.JAPANESE`, "Japanese (Nakahara)", base TRADA,
appended to `TRADITIONS`: tenon min(30, width / 3) (example, p199), 15 mm
pins (drawn round in the M&T), 3 mm pin offset (p202), cog as the tie lap
(watari ago, p201), kama tsugi as the preferred scarf (p231). New keys on
the placeholder root (so every tradition answers them): `kama_*`,
`okkake_*`, `splice_pin`.

**Joint types** (`joints/japanese.py`, appended to the registry):
- `KamaTsugi` (p176): gooseneck on the upper half: neck 30 wide, head
  flaring 7.5 each side to 45 and back to 30 at the tip, neck and head each
  half of 150; seat (koshikake) 15 under it in the female; the head's back
  face leans a tenth of the depth. Male: trimmed at the joint plane, neck
  and head added, the seat box cut from its lower half. Female: seat added,
  neck and head cut.
- `OkkakeDaisen` (pp178-180): length 3 x width, two parallel sloping faces
  with a step (width / 8, measured about 19 on the figure) leaning a tenth
  of the depth, a tongue (width / 8) at each tip, two square pins
  (`core.SquarePin`, a `Hexa`) through the width at L / 4 from each end.
  Point symmetric, so either piece can be the lower.
- Both work at any orientation (`ScarfPlane`, `ScarfFlip`, 3D diagonal
  rolled members tested); refusals when head, step, tongue or pins do not
  fit.
- Square pins: cut list "Pin" lines and "Total pins" ("15 mm square
  pins"), report kind, IFC DOWEL with `Square` in the Mortise_Peg pset.

**Old files:** the snapshot reminder fired (new properties `NeckWidth`,
`HeadFlare`, `SeatLength`, `HeadTaper`, `SpliceStep`, `TipTongue`, `Pins`,
`PinSize`, the appended tradition): additions only, no legacy step,
snapshot updated.

**Verification (2026-12-10, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_japanese.py` 10 (proportions against the book, kama volume by
numeric integration, okkake point symmetry, variants incl. a 3D diagonal,
refusals, tradition statuses, offers, cut list pins).
`run_freecad_tests.sh japanese` (new `fc_japanese_test.py`, also in CI):
K kama 6 steps and a refusal, O okkake 8 steps and a refusal, E cut list
and IFC, R save, reopen, full recompute, undo, redo; per step clean
recompute, valid single solids, zero interference, both timbers ==
section x span - pin holes, each timber == body + adds - regions - pin
holes, the pieces fuse into one solid, pins sit in empty holes. Pictures
(`tests/shots_japanese.py`), looked at: `docs/images/joint_kama_tsugi.png`
(assembled, the male lifted out of housing and seat),
`joint_okkake_daisen.png` (halves apart: sloping faces, step, tongues,
pins).

**Open:** kanawa tsugi (the best sill splice, p231), koshikake ari tsugi,
the wagoya frame generator (next).

### Step 4, piece 25 (2026-12-10): Japanese wagoya frame

Sources: `docs/japanese-sources.md` (Nakahara pp281-285 figures rendered
and looked at: kyoro gumi p281, ori oki gumi p283, ridge forms p285; p298
slope example 4.5 / 10; Engel Figs 24 and 33, ken grid).

**Generator** `wagoya.py` (`wagoya_frame(bays, values)`,
`features.make_wagoya`, command Mortise > Wagoya, `WagoyaPanel`), ori oki
gumi: columns (121, Engel) tenoned (30 x 90, unpegged, foot tenon 40)
into end-lapped groundsills and up into the hari; keta cogged onto the
hari ends (watari ago, KetaSeat 30); koya-zuka (97) on every hari under
the purlins (half ken spacing, count rounded from PurlinSpacing) and the
ridge; rafters (count rounded from RafterSpacing, one on every column
line) housed into keta and purlins with `Trench` (taruki bori, underside
RafterHousing under the tops at the axes), butted in pairs over the ridge,
which touches their undersides along its top edges (line contact; p285's
bevelled ridge top not cut). Long members split with `frames._pieces`
just past a column line: kama tsugi in sills, keta and purlins (the only
splice short enough to fit between two rafter housings at a quarter ken
spacing: zone 105..270 past the hari axis, next housing at 432), okkake
in the ridge. Every joint Japanese. Topology (purlin and rafter counts,
split points) is fixed at generation; positions are sheet expressions.
`_check` refuses a slope whose rafters hit the hari ends, a keta not on
the hari end, a too short eaves tail, a bad KetaSeat. The conflict checks
catch the chosen limits (tests): SpliceGap 250 puts the kama seat into a
rafter housing, StrutTenon 80 meets the housing above, FootTenon 70
reaches the corner lap.

**Verification (2026-12-10, Flatpak 26.3.0):** pytest `test_wagoya.py` 49
(1-5 bays and 18 parameter sets x 2 with zero plan errors, conflicts and
warnings; geometry; splices; counts; refusals; the three controls; sheet
sources; IFC roles). `run_freecad_tests.sh wagoya` 0 failed
(MORTISE_WAGOYA_OK, in CI with the BTLx file validated): W three bays (66
timbers, 124 joints, spliced keta, sills, purlins, ridge) built and through
seven sheet edits (slope 5.5, span 4000, bay 1850, column 3100, eaves 750,
hari 300, housing 15): clean recompute (1 to 2 s), Members where the
layout puts them, valid single solids, zero interference between any two
timbers, no warnings, union of the plain timbers == timbers + clearances +
pin holes, pin holes empty, keta seated KetaSeat into the hari, every
rafter at distance 0 from the ridge; O one bay; E cut list (2 pins), BTLx,
IFC (6 IfcColumn, 9 koya-zuka IfcMember POST, validate clean); R save,
reopen, undo, redo. GUI: the command builds a two bay frame in one undo
step, slope and column height from the panel, every joint Japanese.
Pictures looked at: `docs/images/frame_wagoya.png`, `wagoya_section.png`,
`wagoya_keta_hari.png`, `wagoya_keta_hari_apart.png`.

**Open:** nuki (through ties), koya sujikai, the stacked tenon into the
keta, the bevelled ogami awase ridge, kyoro gumi, hipped (yose-mune) and
hipped gable (iri-moya) roofs, verandas, floor; kanawa tsugi for the best
sills; all member sizes except column and strut are chosen.

### Step 4, piece 26 (2026-12-10): American square rule tradition, joints, Beemer's core frame

David asked for more styles, America first; plan agreed: (A) a US square
rule tradition and the joints its frames need, (B) Beemer's core frame,
(C) Sobon's English barn (next). Sources first: `docs/american-sources.md`
(Will Beemer, *Learn to Timber Frame*, Storey 2016; PDF page = printed +
1; text read and figures rendered). David's later finds for future rounds:
James Mitchell, *The Craft of Modular Post & Beam* (Hartley & Marks 1997,
ISBN 0-88179-131-8, an Internet Archive scan, OCR text only) and
*Timberframe: The Art and Craft of the Post-and-Beam Home*, both on the
Timber Frame shelf; Sobon's *Timber Frame Construction* is there as an
epub.

**Tradition** `traditions.AMERICAN`, "US square rule (Beemer)", base
PLACEHOLDER, appended to `TRADITIONS`: tenon 1 1/2 in. (2 in. over 8 in.
timbers, p79; the 8 x 8 sills take 1 1/2, p107), full width (p78), 1 1/2
off the reference face (p80), blind 3 in. cut 1/8 under, pins T/2 (1 in.
for tenons over 5 in., p80) 1 1/2 off the shoulder, drawbore 1/8 (pp75-77),
no shrinkage checks (pine). New keys on the placeholder root (`whd_*`
incl. `whd_wedge_wide`, `steplap_*`, `seat_*`, `pocket_*`,
`bridle_peg_distance`) with Beemer's values.

**Joint types** (`joints/american.py`, appended to the registry; new
properties in the group "Square rule": DiminishDepth, DovetailFlare,
WedgeRoom, TenonSetBack, SeatLap, SeatStep, SeatRelief, SeatReturn,
PocketDepth, PocketReach, PocketGap; WedgeSlope reused):
- `WedgedHalfDovetail` (pp97-104, pp115-116): through dovetail tenon,
  diminished housing 0 to 1 in., mortise top falling 3/4 in 8 inward, a
  loose wedge seated on that line with the list's 2 3/4 in. wide end
  (p88; the p104 drawing reads 2 1/2, but only 2 3/4 stands out of the
  outside face, p104, and exits on the inside, p103), trimmed flush
  outside; 1 in. pin drawbored diagonally up and into the shoulder (p116,
  two-direction offsets p76). The first version had the wedge's wide end
  flush with the outside face, so it poked 5 in. out of the inside: found
  in the picture, fixed.
- `StepLap` (pp118-122): lap 2 in. and step 1 1/2 square to the roof, the
  rafter top through the plate's outer arris, rafter reduced over the
  plate and returning straight (the book curves it), tail 2 in. thick.
- `TongueFork` (p123): corner, tongue in the middle band of the zone,
  pin 1 1/2 off each shoulder, drawbored along both shoulders.
- `DropInPocket` (pp89-93): pocket open at the top, the joist end reduced
  to the pocket depth, cut 1/8 short.
Found by the FreeCAD bookkeeping: both taper tools (step lap and pocket)
started their slope 1 mm (TOOL) off the region's line, cutting a sliver
the region did not have (8160 mm^3 per joist); now on the line.

**Generator** `square_rule.py` (`core_frame(bays, values)`,
`features.make_square_rule_frame`, command Mortise > Square rule frame,
`SquareRulePanel`), parameters in mm, docs with the inches: sills with the
short sills tenoned flat into the long ones (centred: p94 lowers them
1 in. only for the open frame's 4 in. pinned post feet; with those the
conflict check finds the centre post's foot meeting the centre joist's
tenon), posts (2 in. stubs, relish at the corners; 4 in. pinned tenons
into the plates), tie beams by wedged half dovetail, 30 in. braces
(long points on the housing bottoms, p95, p108: CompoundBrace, housed,
barefaced), girts (barefaced, housed, reduced to 4 1/2; into the door
posts 1 1/2 off the outside, p107), door posts, joists (pockets; the one
on a bent line a housed tenon tying the sills), rafters (step lap, tongue
and fork), gable collars (BraceTenon; control point 5 ft down the top
squared in to the housing bottom, p112). Lengths against the book, tested
pure and on the OCCT shapes: short sills 129 in., bent girts 131, wall
girts 86.5, door girts 40, rafters 119.82 (book 9 ft 11 13/16), brace and
collar long points 42 7/16 and 78.5 in.; posts 104 (book 104 1/2: the
plate reduction, not modelled). Pins: 12 of 1 in. and 6 wedges as the
timber list; 63 of 3/4 in. against the list's 75 (the text pins no more
joints; not resolved). IFC roles joist (IfcBeam JOIST), doorpost
(IfcMember STUD).

**Verification (2026-12-10, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_american.py` 52 (tradition rules; the four joints' volumes:
step lap 20 in.^3 lap + 5 5/8 step at 12:12, pocket 4.5 x 3 x 5 in.,
tongue and cheeks; frame 1-4 bays and 16 parameter sets x 2 with zero plan
errors, conflicts and warnings; three limits the checks must catch
(10 ft width: collar housing into the rafter seat; 24 in. braces: inner
post brace foot into the tie dovetail; 3/4 in. housings: inner post
tenons meet); lengths, counts, refusals, IFC roles); test_joints offers
and the legacy snapshot updated (additions only, no legacy step).
`run_freecad_tests.sh square_rule` (new `fc_square_rule_test.py`, in CI):
F two bays built and through six sheet edits (pitch 10, width 13 ft, bay
100 in., tie 90 in., brace leg 33, post 8 + sill 9): clean recompute (2 to
5 s), Members where the layout puts them, valid single solids, zero
interference between any two timbers, no warnings, every timber == its
plain body less the union of its joints' exact regions (worst 6e-7
mm^3), every seated partner solid in a void, wedges clear; lengths on the
OCCT shapes; O one bay; E cut list (75 pegs, 6 wedges), BTLx (schema
valid), IFC (6 IfcColumn, 5 JOIST, validate clean); R save, reopen, undo,
redo. GUI: the command builds a one bay frame from the panel in one undo
step, every joint American under a Placeholder document default.
Pictures (`tests/shots_square_rule.py`) looked at against the book:
`docs/images/frame_square_rule.png`, `square_rule_bent.png` (section 1-1),
`joint_wedged_half_dovetail{,_apart}.png`, `joint_step_lap{,_apart}.png`,
`joint_tongue_fork_apart.png`, `joint_drop_in_pocket_apart.png`.

**Open:** the open frame option's layout, the reductions and curved
returns, the 1/4 in. bevel at the wedge's exit, Beemer's ch. 7
variations; Sobon's English barn (part C).

### Step 4, piece 27 (2026-12-10): Mitchell's modular post and beam, assembly order, grid marks

David found James Mitchell, *The Craft of Modular Post & Beam* (Hartley &
Marks 1997), important for building and storing every member ahead and
assembling (and knocking down) the frame from the pieces. Text layer
from the Internet Archive scan is usable (no OCR needed); every figure
used was read on the rendered page. **PDF = printed + 12 up to printed
150, six unnumbered plates (PDF 163-168), then PDF = printed + 18.**
Sources and what is chosen: `docs/modular-sources.md`.

**Tradition** `traditions.MITCHELL` (appended): tenon W/3, full depth,
blind 4 in. (p118), 5/8 in. pegs (p110), no drawbore (p98), splined
scarf preferred, peg tenon D/3 x W/3 (Fig 6-4a). The new joints' keys
(`hd_*`, `dhl_*`, `brace_lap_*`, `splined_scarf_length`, `spline_size`)
are on the placeholder root with Mitchell's figures.

**Joints** (`joints/modular.py`): `HousedDovetail`, `DovetailHalfLap`,
`DovetailBraceLap`, `SplinedScarf` (splines are loose `core.Spline`
parts: cut list "Spline" lines, IFC SHEARCONNECTOR, verified by
`ifcopenshell.validate`). Legacy snapshot updated, additions only, no
legacy step.

**Assembly order** (`assembly.py`, pure). Contacts per joined pair by
sampling faces of each member's convex pieces (and its void walls) and
testing material just inside and just outside (the plan's own pieces, in
the order the OCCT shape is built); local freedom d . n <= 0; members that
share no joint block when one swept along d by an escape distance (600
mm) meets the other (SAT on the Minkowski sum with a segment); per
candidate direction (contact normals, member axes, global axes) a set
closed under blocking leaves together. Chosen order: pieces lifted out
upward (placed from above) first, highest first, a downward move last.
Findings on the way: with an infinite sweep (the textbook model) a north
wall brace "hit" the south wall 9 m away and the planner pulled whole
walls first; the escape distance fixed it. A pinwheel of four tenoned
members is not locked (two neighbours slide off together): the test
first assumed it was. Verified against the book: a half lap dovetail
knee brace comes out (goes in) square to the face in the finished frame,
a tenoned one must go in before the plate (pp84, 112-113); a girt between
two posts lifts off the sill only with the posts (a bent as a unit).
Command Mortise > Assembly order, and a report section. About 25-30 s on
a 55 timber frame (pure Python).

**Grid marks** (`gridmarks.py`, pp86-88): grid from the posts (letters
south to north, numbers west to east, floor prefix above the first), level
beams named by the posts they span; cut list notes and the drawing's Mark
field ("Girt (A1-A2)"). **Storage** (p44): "Total storage" cut list line,
stickers every 5 ft under the longest timber.

**Generator** `modular_frame.py` (`modular_frame(nx, ny, values, sills,
braces, ties)`, `features.make_modular_frame`, command and
`ModularPanel`): Fig 6-15 grid, Fig 6-19 joinery, Fig 7-9 assembly. Found
by the pure layout: the sill corner lap order was guessed wrong at first
(the corner post tenon went into the wrong sill; now always the long wall
beam, LapFlip at the sills keeps it on the post's side); a 1 1/2 in. peg
tenon cannot hold a peg with 2 D relish (corner peg tenons 2 1/2 in. with
a peg, under a tie 1 1/2 in. unpegged, both chosen). Knee braces are left
out of a bay holding a plate scarf, out of end walls at corner posts
(their housing would meet the long wall brace's in the corner post), and
reach just short of the middle of a post braced from both sides.

**Verification (2026-12-10, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_modular.py` (tradition, joint volumes and refusals, assembly
order cases, grid marks after Fig 6-15, storage, 12 generator layouts and
10 parameter sets with zero plan errors, conflicts and warnings, Fig 6-15
geometry, braces, refusals, assembly order of a 2 x 1 frame); whole
pytest passed. `run_freecad_tests.sh modular` (new, in CI): D, B, S joint
scenarios (clean recompute, valid single solids, zero interference, each
timber == plain body + adds - regions, voids filled by the partner),
F the 4 x 3 frame (55 timbers, 92 joints) and four sheet edits (module
3300, wall 2700, brace leg 1000, 8 x 10 beams): Members where the layout
puts them, zero interference between any two timbers, no warnings,
bookkeeping, pegs and splines in empty holes; assembly order with every
knee brace free at the end; A the two brace frames from the document; E
cut list and IFC; R save, reopen, undo, redo. Legacy, IFC, cut list,
drawings and GUI suites pass (GUI: the Modular frame command from its
panel in one undo step, Assembly order command). Pictures looked at:
`docs/images/frame_modular.png`, `joint_modular_corner_apart.png` (as Fig
6-4a), `joint_housed_dovetail{,_apart}.png`,
`joint_dovetail_brace_lap{,_apart}.png`, `joint_splined_scarf_apart.png`.

**Open:** corner dovetail, housed laps, wedged splayed scarfs, the
shouldered through tenon of Fig 7-9; floors and roof in the generator;
piece weight (no density sourced); the assembly check's speed.

### Step 4, piece 28 (2026-12-11): Sobon's English barn

Part C of the American plan. Sources read first, rows in
`docs/barn-sources.md`: Sobon and Schroeder, *Timber Frame Construction*
(EPUB print page markers: pp22-24, 33), Sobon, *Hand Hewn* (PDF = printed
+ 1: pp220-223, the p222 Adams barn sections rendered), Sobon, *Historic
American Timber Joinery* (PDF = printed + 3: pp2-11, Figs 2, 4, 5, 9, 10
rendered), Hodgson 1909 (PDF = printed + 6: pp187-192, Figs 240, 241).

**Generator** `english_barn.py` (`english_barn(values, roof, peak,
sills)`, `features.make_english_barn`, command Mortise > English barn,
`EnglishBarnPanel`), after `square_rule.py`: 30 x 40 ft, bays 16 / 14 / 10
ft (TFC), peak on Sobon's equilateral triangle from the sills' outside
bottom corners (Hand Hewn p222; the rise per run is then an expression,
sqrt(3) - 1 at the defaults, about 8 3/4 in 12) or from `Pitch`; dropped
ties joined by the existing `WedgedHalfDovetail` with the Adams barn's
sizes passed per joint (HATJ Fig 10: 3 in. tenon centred, 2 in. dovetail,
1 in. housing, wedge room 3 in. falling 1 in. across the post); door
headers at the tie's height (Fig 10), girts at 3 and 7 ft (Hand Hewn
p221), braces, sills under the walls and every bent, a middle post in the
end bents; roof "Purlin plates" (HATJ Fig 2: upright purlin posts on the
ties, purlin plates under the middle of the rafters (Hodgson p191),
rafters notched over them with `Birdsmouth`, braces along the plates) or
"Collars" (one per pair). Pins by HATJ's depth rule. Joints record the US
square rule tradition (no new tradition: the Adams sizes are passed as
joint parameters). No legacy step (no property or rule changed).

Found with the conflict checks: end wall girts level with the long wall
girts meet in the corner posts (EndGirtDrop 12 in.); a housed door header
reaches the tie's tenon (headers not housed, as Fig 10, and the tenon
held under (post - tie tenon) / 2 by `_check`); the header's pin through
the whole post crosses the tie's housing (left unpinned; Fig 10 pins it
from outside); 1 in. pins in 3 in. tenons warn on relish (Beemer's 3/4 in.
pins in 1 1/2 in. tenons, 1 in. only in ties and sill tenons). A bug the
rafter seat conflict check caught: the building length was an unbracketed
sum in `kk * L / n`.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_english_barn.py` 47 (8 option variants and 12 parameter sets
x 2 roofs with zero plan errors, conflicts and warnings; the equilateral
peak and the 9/12 alternative; plan and bents; tie and header; purlin
plates; collars; pin counts; refusals; the corner girt limit caught; IFC
roles). `run_freecad_tests.sh english_barn` (new, in CI with its BTLx
file validated): F the barn (112 timbers, 227 joints, 211 pins) through
six sheet edits (Bay1 15 ft, Width 28 ft, wall 15 ft, tie drop 18 in.,
brace leg 34 in., purlin seat 1 1/4 in.): clean recompute (5 to 23 s),
Members where the layout puts them, valid single solids, zero
interference between any two timbers, no warnings, bookkeeping (worst
8e-6 mm^3), 8 wedges clear; rafter tops meet exactly W sqrt(3) / 2 above
the sill underside on the OCCT shapes; tie tenon 1/4 in. short of the
outside face; C collars and 9/12; E cut list, BTLx, IFC (10 IfcColumn, 8
purlin posts IfcMember POST, validate clean); R save, reopen, undo, redo.
GUI: the command builds a collar barn without sills from its panel in one
undo step. Pictures looked at (`tests/shots_english_barn.py`):
`docs/images/frame_english_barn.png`, `barn_bent.png` (as the Adams
transverse section), `barn_wall.png`, `joint_barn_tying{,_apart}.png`,
`barn_purlin.png`.

**Open:** the Adams joint's second pin and the header's pin; wagon doors,
floors and the loft; end ties at eave height; scarfed plates; the
earlier tie-at-plate barn (English tying joint, jowl posts: the box frame
generator has the joint).

### Step 4, piece 29 (2026-12-11): Sobon's New World Dutch barn

**CI.** The pushes of 44d01d7 (modular) and 2ff916e (English barn) ran
green: https://github.com/sandbranch/FreeCAD-Mortise/actions/runs/48671253022.

Sources read first, rows in `docs/dutch-barn-sources.md`: HATJ (PDF =
printed + 3) pp6-7 (Figs 14-16 rendered at 400 dpi), p21, p31, p33,
pp35-39, p45, p46; TFC (EPUB print markers) pp33-34 and the saltbox garage
pp171-172; Hand Hewn (PDF = printed + 1) p56, p126. The survey's other
Dutch barn sources (Fitchen) are not on the shelf.

**Tusk tenon pins.** `TuskTenon` now uses `Pegs`, `PegDiameter`,
`PegDistance`, `DrawboreOffset`, `PlainPinned` and reuses
`mortise_tenon.drawbore_pegs` (relish measured to the projection's end);
pins go in the joint's loose parts with the wedge. Legacy format 3: a
tusk tenon saved before it with a hidden nonzero `Pegs` gets 0; the 22
legacy fixtures still rebuild identically; snapshot updated. HATJ Fig 14
laid out with the joint: 24 in. from the shoulder to the tenon end, as
the figure; pins 2 1/2 in. from the post face (`PegDistance` is measured
from the face, so 1 1/2 in. past the housing, as HATJ p3's rule).

**Generator** `dutch_barn.py` (`dutch_barn(bays, values, sills)`,
`features.make_dutch_barn`, command Mortise > Dutch barn,
`DutchBarnPanel`), after the English barn: the Root barn's 47 x 45 ft in
four bays (count chosen), H-bents of 11 x 12 aisle posts and 11 x 24
anchorbeams with the Fig 14 tusk tenon (top shoulder 3 in. chosen; pins
evenly spread, Fig 14 has them uneven), 8 x 10 anchorbeam braces with 2
in. tenons twice as long as thick (HATJ p31), purlin plates on the post
heads with one wind brace each way, side walls of wall posts and studs at
about 4 ft (TFC p34), aisle ties, wall sills with end sills tenoned
between them and the interior sills tenoned into those with two pins
(HATJ p21 Fig 4), 7 x 7 rafters (HATJ p45) birdsmouthed over the wall
plate and the purlin plate (Fig 18), open M&T at the peak. The purlin
plate's height follows from the pitch: the rafter underside passes
PlateSeat under the wall plate's outer top edge and PurlinSeat under the
purlin plate's. Joints record the US square rule tradition. IFC roles
anchorbeam (IfcBeam BEAM) and stud (IfcMember STUD).

Found with the checks: 1 in. pins in the anchor braces' 3 in. tenons
warn on relish (fixed by HATJ p31's tenon twice as long as thick); two
wind braces' head tenons meet in the purlin plate when the clear bay is
under two legs plus two housings (refused by `_check`); a first `_check`
that kept the anchor braces above the aisle ties was too strict (they
enter opposite faces of the post), now only the anchorbeam's projecting
tenon must stay above the aisle tie; an 8 in. anchor brace tenon meets
the aisle tie's tenon inside the post once the tie is raised to 96 in.
(caught by the conflict check, a test).

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_dutch_barn.py` 55 (1-5 bays with and without sills, 15
parameter sets x 2 bay counts, zero plan errors, conflicts and warnings;
plan, bents and studs; the Fig 14 joint measured on the layout; rafters
over both plates; braces; pins and tradition; 7 refusals; the limit
caught; IFC roles). `run_freecad_tests.sh dutch_barn` (new, in CI with its
BTLx file validated): F (113 timbers, 227 joints, 193 pins) through six
sheet edits (bay 140 in., width 50 ft, nave 28 ft, wall 9 ft, anchor drop
7 ft, pitch 10): clean recompute (about 9 s), Members where the layout
puts them, valid single solids, zero interference between any two
timbers, no warnings, bookkeeping (worst 1e-5 mm^3), 10 wedges clear,
20 pins of 1 1/4 in., every pin in its holes; the anchorbeam's tenon 13
in. past the post on the OCCT shapes; N two bays without sills; E cut list
(10 wedges), BTLx, IFC (20 IfcColumn, 16 studs, 5 anchorbeams, validate
clean); R save, reopen, undo, redo. Joints, legacy and GUI suites pass
(GUI: the command builds a two bay barn from its panel in one undo step).
Pictures looked at: `docs/images/frame_dutch_barn.png`, `dutch_bent.png`
(as HATJ Fig 15), `dutch_wall.png`, `joint_anchorbeam{,_apart}.png` (as
Fig 14 with a square tenon end), `dutch_purlin.png`.

**Open:** rafter pins on the purlin plate, round tenon ends, crossing
wind braces, pentice roofs, loft joists, end walls and doors, the lapped
half dovetail sill joint (Fig 6).

### Step 4, piece 30 (2026-12-11): reciprocal frame roof (Larsen)

The frame survey's next candidate. Source read first, rows in
`docs/reciprocal-sources.md`: Olga Popovic Larsen, *Reciprocal Frame
Architecture* (Architectural Press 2008; PDF = printed + 11), pp37-41
rendered (equations 4.1-4.7 after Chilton and Choo 1992, the worked
example on p39, Fig 4.2, Fig 4.3's parametric table), pp51-52 and 58-59
(supports, ring beam, notched connections).

**Generator** `reciprocal.py` (`reciprocal_roof(n, values, posts)`,
`geometry(n, values)` = the equations, `features.make_reciprocal_roof`,
command Mortise > Reciprocal frame roof, `ReciprocalPanel`): n beams on the
equations' polygon (each through two neighbouring intersection points on
ri, its slope starting on ro at height 0, its centreline H above the
support where it rests and h2 above the next beam there), the notch a
`Trench` in the upper beam's underside (the lower beam uncut, Larsen p38),
a post under each outer end with a blind pegged tenon into the beam's
underside (PegDistance 30 / cos(pitch), so one peg diameter to the
sloping face). Defaults Fig 4.3's 9 m span, 4 m opening, 600 x 120
beams (span / 15), five beams, rise 1360 (chosen: 14.2 deg as the
figure's cell). `_check` refuses fewer than three beams, ro <= ri, rise <=
0, beams steeper than 60 deg (p40) and beams that do not touch (h2 at
least a plumb beam depth, p39); a notch past half the beam is the
Trench's own (exact) warning. The rule "centrelines one beam depth apart"
matches Fig 4.3 within about 1.5 deg in most cells, not exactly (how the
study modelled contact is not stated), so only the p39 worked example
(h2 = 0.615 m) is a test.

**Trench fix.** The housing face was the one with the shallowest depth,
even when the housing ran right through that way: a beam crossing
obliquely under a narrow one is shallower across the width (120) than from
the underside, so most reciprocal roofs (and n = 7 at the defaults) were
refused. Now a face whose housing stops inside wins over one that runs
through; only joints refused before change. Legacy, frame, wagoya and
cruck suites unchanged.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_reciprocal.py` 39 (worked example; 20 clean layouts for 3 to
12 beams over four parameter sets; equations 4.1-4.7 on the members: plan
line distance ri cos(theta / 2), H at the rest, h2 to the next beam, the
support on ro at height 0, the pitch; notch on the underside, under half,
partner uncut; posts; refusals; the half-depth warning; IFC roles).
`run_freecad_tests.sh reciprocal` (new, in CI with its BTLx file
validated): 130 checks, 0 failed: F five beams through six sheet edits
(inner radius 1900, rise 1300, beam depth 650, outer radius 4800, post
height 2600, beam width 140; notch 44.6 to 173.1 mm): clean recompute,
Members where the layout puts them, valid single solids, zero
interference, no warnings, bookkeeping (worst 3e-6 mm^3), every beam's
notch touching the next beam (gap under 1e-12), pegs in their holes; a
rise of 2500 leaves the five notches invalid, going back clears them;
N six beams without posts; E cut list, BTLx, IFC (5 IfcColumn, 5 RAFTER,
validate clean); R save, reopen, undo, redo. GUI: the command builds six
beams without posts from its panel in one undo step. Pictures looked at:
`docs/images/frame_reciprocal.png`, `reciprocal_plan.png` (the pentagon
of Fig 4.1's plan), `joint_reciprocal_notch{,_apart}.png`.

**Open:** a ring beam instead of posts, packing pieces for large h2,
multiple and grid frames, the notch's fixing.

### Step 4, piece 31 (2026-12-11): roof form and truss sizes by span (Hodgson)

Survey entry 7. Source: Fred T. Hodgson, *Light and Heavy Timber Framing
Made Easy* (Drake, Chicago 1909; PDF = printed + 6; the README credit said
"William", corrected from the title page), pp251-256 read in the text
layer; rows in `docs/hodgson-sources.md`.

**Built** `hodgson.py` (pure): `form_for_span` (rule 8: couple to 11 ft,
couple close to 14, collar to 17, king post to 30, queen post to 46; queen
and princess posts and compound roofs refused), `king_sizes` (rule 13:
span / 5 in. thick, tie 9 and principal 5 in. at 20 ft, 1 in. each per 5
ft, in proportion), `queen_sizes` (rule 14: span / 8 in., up for tiles,
down for slates, 11 and 6 in. at 32 ft), `queen_purlin_level` (rule 27:
queens a third of the span in, by bisection on the pure layout, since the
generator stands queens under the purlin point), `roof_for_span`. Box frame
roof choice `hodgson.AUTO` "By span (Hodgson)" (`make_box_frame(...,
covering=)`, panel combo and covering), sizes written into the sheet at
generation (user values win). `box_frame(..., stub=True)` (rule 9: truss
joints stub tenoned, iron straps and bolts, not modelled): every truss
joint and the wind braces unpegged, tenons a third of the timber they
enter (chosen). Why stub mode: with TRADA's pegged joints Hodgson's narrow
pine trusses (4 in. thick at 20 ft) tripped peg spacing and relish
warnings and colliding tenons in the king post; the sweep showed 27 of 144
variants failing before, 0 after.

**Found on the way (pre-existing):** a plate scarf placed "past the wall
brace tenon" used a straight brace's footprint; curved braces reach
further, so a box frame with a tie under 200 mm and curved braces (any two
bays) had a brace mortise cutting into the scarf. `_scarf_clear` now lays
the stand-in brace out as the real arched member (head on its end frame)
and the fallback steps the scarf 10 mm at a time until the real conflict
check is clear (20 mm here); defaults and straight braces unchanged.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_hodgson.py` 34 (rule 8 boundaries, refusals past 46 ft, rule
13 at 20/25/30 ft, rule 14 at 32/36/40 ft tiles and slates, queens a third
in, 8 frames clean, stub joints, the curved scarf fix); a sweep of 12
spans x 2 coverings x 6 frame variants, 144 layouts, zero plan errors and
warnings. `run_freecad_tests.sh frame` new section H: 25 ft king post
(two bays, curved braces; 80 timbers, 161 joints) and 40 ft queen post
roofs, Hodgson's sizes in the sheet, 46 and 32 truss joints unpegged,
queens at 4064.0 / 8128.0 of 12192.0, zero interference, no warnings,
bookkeeping (diff under 3e-5 mm^3), again after RoofPitch 40. GUI: the
panel's "By span (Hodgson)" gives king post trusses 5 in. thick at 25 ft.
Pictures looked at: `docs/images/roof_hodgson_king.png`,
`roof_hodgson_queen.png`, `frame_hodgson_king.png`.

**Open:** queen and princess posts, the tie's camber, iron straps,
rule 29's slenderness check, scarfed ties.

**CI after pieces 29-31.** The pushes of 603f558 (Dutch barn) and cfd570d
(reciprocal) failed on the 1.1.4 AppImage (OCCT 7.8.1; the Flatpak 26.3
has OCCT 8.0.2, checked with `Part.OCC_VERSION`) in exactly two checks of
each new suite: volumes after reopen and after undo differed from before
by 4.5e-6 mm^3 on a 1.3e8 mm^3 rafter (1.4e-14 relative), against an
absolute bound of 1e-6. Floating point noise from the rerun booleans, not
a change in geometry; both suites now compare relative to the volume
(1e-12) and print the worst value. Verified with the 1.1.4 AppImage run
locally (extracted into the scratchpad): both suites pass.

### Step 4, piece 32 (2026-12-11): New England cape (Elliott and Wallas)

Source read first, rows in `docs/cape-sources.md`: Stewart Elliott and
Eugenie Wallas, *The Timber Framing Book* (Housesmiths Press 1977; PDF =
printed + 12 for about pp26-75, printed + 11 from p84, checked on the
page headers). The cape pages pp136-143 were read in the text layer and
the plan drawings looked at; the joinery chapters for the rules.
Found: p34's text says a tenon is "3 inches (2"+2")" narrower, while its
own examples (a 3 in. tenon in a 7 in. timber) are 4 in. narrower; the
examples are used. The p142 OCR reads the plates "7 x 6", the same page
orders them with the posts and girts as 7 x 9.

**Tradition** `traditions.NEW_ENGLAND` (appended): tenon width - 4 in.
from 6 in. up, else a third; full width; blind half the room; pegs a
third of the tenon, no drawbore; no drying checks (green pine); its own
`hd_*` (haunched dovetail, Z = T / 6, p29) and `pocket_*` / `seat_*`
(the plain L-shaped joist lap, p39) values. The legacy snapshot reminder
fired on the Tradition enum: additions only, no legacy step, snapshot
updated.

**Joints.** New `EndHousing` (`joints/end_housing.py`): the entering
member's body clipped to the receiver's four long faces is the pocket,
nothing is trimmed (purlins and the ridge pole into the rafters, the
shed's 4x4x2 pockets, p154). Its tool grows only faces flush with or
outside a *parallel* face of the receiver: a first version grew every
face the receiver's nominal body did not reach past, and the FreeCAD
bookkeeping found it cutting 1 mm into the fork cheeks at a rafter peak
(9.76e3 mm^3 per rafter at 10 / 12; the cheeks are an add the joint
cannot see). `SeatInLap` on it skips the overlap with the peak's
tongue and fork. `DropInPocket` with SeatReturn 0 is the plain L-shaped
half lap (no taper; own summary). `HousedDovetail` may come through the
receiving timber (one prism tool; refused only past it). `MortiseTenon`,
`BraceTenon`, `CompoundBrace`, `BridleScarf` accept a tradition that
answers None for the relish and spacing minimums.

**Generator** `cape.py` (`cape_frame(values, ridge)`,
`features.make_cape`, command Mortise > Cape..., `CapePanel`): see the
module docstring. 143 timbers, 281 joints, 45 pegs at the defaults; the
book's orders match (20 second floor joists of 13 ft, 16 braces, 5
collars, 32 purlins + 4 ridge pieces = its 36 of 4 x 4, rafters 18 ft 5
in. on the top line; first floor joists 24 + 10 against the book's 24 +
9). Refused: a ridge pole off 12 / 12 (a square pole corner up fits only
there; p103 cuts its top to the pitch, not built), a collar lap meeting a
purlin pocket (found by the sweep at a 24 ft width and 3 ft purlin
spacing), bays too short for the braces, a collar above the rafters'
meeting, pockets meeting in a rafter.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_cape.py` (tradition rules; housed end volume and refusals;
plain joist lap; through dovetail and its refusal; 24 layouts with zero
plan errors, conflicts and warnings; counts after the order; geometry:
purlin tops on the rafter top line, ridge corner in the peak, braces'
long points sqrt(8) ft from the corner, everything flush outside, collar
7 ft over the deck, rafter top line 18 ft 5 in.; joint sizes; 9 refusals;
IFC roles, `summer` added as IfcBeam BEAM). `run_freecad_tests.sh cape`
(new, in CI with its BTLx file validated): F defaults and five sheet
edits (post height, chimney bay, collar height, length, purlin pocket), N
no ridge and pitch 10 and 14: clean recompute, Members where the layout
puts them, valid single solids, zero interference between any two
timbers, no warnings, bookkeeping (worst 1.6e-6 mm^3), pegs in their
holes; corner post 95 in. with its tenons out of 8 ft stock, collar 7 ft
over the deck, the summer's dovetail through the girt on the OCCT shapes;
E cut list (45 pegs), BTLx, IFC (8 IfcColumn, 54 joists, validate clean);
R save, reopen, undo, redo (relative 1e-12). GUI: the command builds a
pitch 10 cape without the ridge from its panel in one undo step, every
joint New England; the Joint command's offers include Housed end.

**Open:** sill and plate splices (p40), the two small tenons over a
corner post (p44), the collar's half dovetail, rafter to purlin braces
(p55), the ridge top cut to the pitch (p103), decks, chimney, stairs.

### Step 4, piece 33 (2026-12-11): cape sill splices, collar half dovetail, roof braces

David asked for the cape's missing pieces. Book read again
(`docs/cape-sources.md`): p22 (half dovetail: joins collar ties to the
rafters, rendered), p40 (sill and plate splices), p44 (the two small
tenons over a corner post and the three-way plate and girt joint, both
drawings rendered at 250 dpi), p55 (braces between rafters and purlins).

**Built:** `cape_frame(..., splices=True, roof_braces=False,
brace_purlin=None)`; panel checkboxes. Sills in the order's pieces (p141),
spliced with the plain edge-halved `HalvedScarf` (p40: halves alike, no
pins drawn), 8 in. long (`SillSplice`, chosen), long sill splices just
outside the chimney girts' housings (`SillSpliceGap` 0: the middle piece
is exactly the order's 10 ft), end sill splices between two joists. New
half lap option `LapDovetail` (a new Joint property, default 0 = the old
plain lap, so no legacy step; snapshot updated): on a tee lap the first
member's tongue is narrowed at the shoulder on one edge and runs out to
full width at its end, the partner keeping that sliver; the cape's
collars use 1 in. (`CollarDovetail`, chosen) on the upper edge. Roof
braces (off by default; the p143 order has none): 4 x 4 in the purlins'
band, `CompoundBrace` into the rafter side and the purlin's lower face,
from both rafters of each end bay to one purlin per slope;
`roof_brace_purlin` picks the purlin nearest mid-slope whose braces miss
the collar's lap, the next purlin's pocket and the plate (found by the
pure checks at pitch 16, where the foot landed in the collar lap). The
chosen purlin is topology (`brace_purlin`), so sheet edits keep it.

Found by the FreeCAD bookkeeping: the first dovetail tool overshot the
shoulder at the neck (2.58e3 mm^3 too much off each collar); the neck is
now exact.

**Not built, and why:** the plate splices and the corner post's two small
tenons (p44): the text is clear, the drawings do not settle which timber
keeps which half nor how a tenon reaches the upper timber through the
lower; the three-way joint needs one tenon shared by two plate pieces,
which the pairwise Joint model does not have.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest 830 passed
(`test_cape.py`: layouts clean with roof braces and without splices,
sill splice pieces and joints, the collar dovetail's wedge volume and its
refusals, roof brace geometry and the refusal). `run_freecad_tests.sh
cape` 0 failed (MORTISE_CAPE_OK): 149 timbers with the splices, every
sheet edit with zero interference and closed bookkeeping; section N with
roof braces (8) at pitch 10, 12 and 14 and a reach edit. Joints, legacy
(22 fixtures identical) and GUI suites pass (GUI: roof braces from the
panel, 153 timbers).

### Step 4, piece 34 (2026-12-11): Song hall (Chinese, Yingzao fashi)

David asked about other Asian frames (China, Thailand, Vietnam). Sources
first, rows in `docs/chinese-sources.md`: Fu Xinian, *Traditional Chinese
Architecture* (Princeton 2017; PDF = printed + 35 around pp212-262):
Table 7.1 (pp212-213, rendered), the cai grades and bay widths (pp212,
220-221), building types (pp253-254), the eighteen tingtang frameworks
(pp259-265, Fig 9.4 rendered); Jiren Feng, *Chinese Architecture and
Metaphor*, pp36-37 (Kaogongji roof heights); and the Yingzao fashi itself
(Li Jie 1103, public domain), juan 5 on Chinese Wikisource (營造法式/第五卷,
oldid 2633376), read by a subagent: juzhe (raise a third / a quarter plus
8, 5 or 3 fen per chi; break a tenth, halved per purlin, each line from
the purlin just set to the eaves purlin), beams in cai and zhi by span
(hall: four or five rafters at most 2 cai 1 zhi, three 2 cai, a one-rafter
beam not bracketed out at most 1 cai 1 zhi; thickness two thirds), purlins,
short posts, chashou, tuojiao, columns, rafters (6 chi at most apart,
eaves projection). Web pages on juzhe (architecturasinica.org 403, three
others) gave no numbers; the manual's text did.

**Tradition** `traditions.SONG` "Song (Yingzao fashi)", base PLACEHOLDER,
appended; no rules of its own (no tenon sizes in the sources), the member
rules as notes. Legacy snapshot: additions only, no legacy step.

**Trench** now takes a crossing member that ends inside the housed one
(housed only as far as it reaches) and the corner kind (a purlin piece
ending over a post top: half the end slot). Nothing old changes: every
existing Trench had its crossing member run through (legacy fixtures,
frame, wagoya, reciprocal and cruck suites pass unchanged); the Joint
command offers Trench for corners after the half lap.

**Generator** `chinese_hall.py` (`hall_frame(bays, framework,
end_framework, values, rafters)`, `features.make_chinese_hall`, command
Mortise > Song hall, `ChineseHallPanel`): `FRAMEWORKS` 1-18 after Fig 9.4
(column purlin indices read off the figure and captions); `tiers(n, cols)`
stacks the beams between neighbouring columns by purlin height (a beam
spans the purlins at or above its height, carries those at its height on
its ends, rests on a column top or a short post on the tier below, is
tenoned into a column that rises higher; the ridge on a post or a column),
from the topology alone; `raise_coeffs(n)` makes the juzhe heights linear
in the rise and the break fraction, so they stay sheet expressions. Sizes
in fen times `Fen` (fifth grade 13.42 mm). Purlins a bay long (juan 5)
seated across beam ends, column and post tops (Trench, PurlinSeat 4 fen);
rafters a step long, the underside meeting each purlin's downhill top edge
1.5 fen down (a shallow wedge at any pitch: an axis-line seat went past
half the purlin at a palace pitch), neighbouring steps beside each other;
architraves between column tops, hung from the lower one where the gable
frames' framework gives a different height. Short post 24 fen (chosen,
wider than the 21 fen purlin so the seat has cheeks). `_check` refuses
rafters more than 6 chi apart, beams stacked too tight, a break fraction
that inverts the profile, rafters that would hit a beam end or post top
(conservative), a beam end not past its column.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_chinese_hall.py` 85: the juzhe worked example (a 2 zhang rise
breaks 2 chi, 1 chi, 5 cun, 2.5 cun, rebuilt with straight lines), raise
by roof, tiers of #13, #12 and #18, every purlin carried in all 18
frameworks, every framework laid out with zero plan errors, conflicts and
warnings, mixed ends, 14 parameter sets x 3 frameworks, geometry,
refusals, roles; whole pytest 915 passed. `run_freecad_tests.sh chinese`
(new, in CI with its BTLx
file): F two bays #13 / #12 (104 timbers, 178 joints) and seven sheet
edits incl. the third grade and a palace roof: clean recompute (about 2
s), Members where the layout puts them, valid single solids, zero
interference between any two timbers, no warnings, bookkeeping, purlin
tops on the juzhe profile, every seat PurlinSeat deep; A frameworks 4, 7,
14, 16, 18; E cut list, BTLx, IFC (columns IfcColumn, short posts IfcMember
POST, architraves IfcBeam, validate clean); R save, reopen, undo, redo.
GUI: the command builds a #18 hall at the fourth grade from its panel in
one undo step. Legacy, wagoya, reciprocal, frame and cruck suites pass
with the Trench change.

**Next (sources found, not yet read in full):** Lanna (northern Thai):
Suchon Mallikamarl, *Techniken historischer Holzarchitektur in Lan Na*
(dissertation, TU Wien 2018, repositum.tuwien.at, in English): tang mai
(standing pillars) and tang yo (inclined members standing on a crosswise
beam that ties their feet), measured case studies incl. a Tai Lue house
and a rice granary. Vietnam: AIJ papers on J-STAGE (Yamada, Tran, Fujita
2005 on joints and a full-scale frame test; the 2009 survey of northern,
Hue and south-central frames; Tran Thi Que Ha and Yamada on northern
houses).

### Step 4, piece 35 (2026-12-11): Lanna (northern Thai) tang yo house

David asked for Thailand. Source read first, rows in
`docs/lanna-sources.md`: Suchon Mallikamarl, *Techniken historischer
Holzarchitektur in Lan Na* (dissertation, TU Wien 2018, in English, open
access on repositum.tuwien.at; **PDF = printed + 11**), chapter 4: p115
(tang yo about 5 x 20 cm; they stand on the crosswise beam and pull it in
tension, unlike rafters), p116 (angle-stable triangle), p119 (purlin and
tang yo both recessed a third; the curved roof from purlin heights, the
gon board), p126 (Tai Lue house: stilts 2.3 m, crosswise beam 6 x 25 cm
face up on pillar tenons, scissor-crossed tang yo carrying the ridge
purlin, collar, purlin 4 cm above the beam, eaves arm through the pillar
keyed by a vertical wedge), p130 (rice granary: the ridge post beside the
tang yo on a key-wedged through tenon); Figs 4.10-4.19 rendered (no
dimensions on the drawings). The thesis has no tenon or nail sizes.

**Tradition** `traditions.LANNA` "Lanna (Mallikamarl)", base PLACEHOLDER,
appended, notes only. Legacy snapshot: additions only, no legacy step.

**Generator** `lanna.py` (`lanna_frame(bays, values, ridge_post, floor,
joists)`, `features.make_lanna`, command Mortise > Lanna house,
`LannaPanel`): per frame pillars (M&T through the flat beam), the beam,
two tang yo (BraceTenon foot into the beam top, 40 deep), HalfLap scissor
crossing, a HalfLap collar flush with their outer faces, the ridge purlin
in the V (Trench into both tang yo), an upper purlin per side rolled to
the pitch on the tang yo back (HalfLap, LapDepth a third of the tang yo,
the purlin keeping a third), the main purlin just outside the pillar on
the beam end (Trench, its top PurlinRise 40 above the beam), the eaves arm
(TuskTenon through the pillar, WedgeThrough Width = a vertical wedge) with
the eaves purlin on its end (Trench); options: floor beams through the
pillars at the stilt height with joists seated on them, and the granary
ridge post (TuskTenon through the beam, M&T into the ridge) beside the
crossing. Every joint Lanna with explicit sizes. Departures: square
pillars; the doubled-height tenon through beam and purlin is a through
tenon in the beam only, so the purlin lies beside the pillar; nails, gon
boards, walls, hanging posts not built. A test (`test_concave_roof`)
checks that the purlin tops make a concave profile (ridge to upper purlin
55 deg, then 42, then 32 at the defaults).

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_lanna.py` 72 (4 variants x 4 bay counts and 17 parameter
sets x 2 variants with zero plan errors, conflicts and warnings; geometry
after p126 and p119; concave roof for five parameter sets; counts; 11
refusals; sheet sources; tradition and IFC roles); whole pytest 987 passed. `run_freecad_tests.sh
lanna` (new, in CI with its BTLx file validated): 165 checks, 0 failed:
H three bays with the floor (50 timbers, 104 joints) and seven sheet edits
(pitch 58, span 4600, bay 2300, pillar 4900, foot inset 360, collar 0.35,
floor 2100), G two bays with the ridge post and no floor and two edits:
clean recompute, Members where the layout puts them, valid single solids,
zero interference between any two timbers, no warnings, every timber ==
plain body less its joints' regions, seated solids in voids, wedges clear;
on the OCCT shapes the main purlin top 40 above the beam, the tang yo back
recessed exactly a third under the upper purlin, the foot tenons 40 into
the beam, the ridge post's tenon through under the beam; E cut list (9
wedges), BTLx, IFC (pillars IfcColumn, tang yo IfcMember RAFTER, validate
clean); R save, reopen, undo, redo. GUI: the command builds a two bay
granary-style frame at pitch 55 from its panel in one undo step, every
joint Lanna. Pictures looked at (`tests/shots_lanna.py`):
`docs/images/frame_lanna_house.png`, `lanna_section.png`,
`lanna_scissor.png`, `lanna_tangyo_apart.png`, `lanna_eaves_arm{,_apart}.png`,
`lanna_granary_section.png`.

**Open:** chapter 3's tang mai (standing pillar) system of the temple
halls, round pillars, hanging posts, the halved arms at corner pillars,
the granary's pile substructure; Vietnam (AIJ papers on J-STAGE).

### Step 4, piece 36 (2026-12-11): the frame system (grids, blocks, recipes, Frame object)

David (2026-12-11): "do not make the workbench just about individual
house presentations ... otherwise it just turns into a catalog of premade
frames." Agreed plan: three layers (joints and traditions; building
blocks on a grid; buildings as recipes), a Frame object that keeps its
recipe and is edited after it is made; start with the box frame, cruck
and Dutch barn. Design in `docs/frame-system.md`.

**Pure layer** `freecad/mortise/framing/` (`__init__.py`: `Recipe`
(JSON), `Ctx`, `Family`, `Block`, `build`, `table`, `place`,
`PLACEMENT`; `box.py`, `cruck.py`, `dutch.py`: the blocks; `presets.py`:
the three buildings as recipes). Bents are PER_LINE blocks, each grid line
names its own bent and options; runs split into scarfed pieces
(`Ctx.split_run`, `run_piece`); infill and roofs read what bents publish
(`Ctx.publish`/`slot`). A bent makes the joints where its members take a
run. Two passes (`emit`, `emit_joints`: the Dutch barn's joints read every
member's evaluated frame). Each block stamps its family's tradition
(`options["tradition"]` overrides for the whole frame). The box frame's
truss roof is still one block (`frames._principal_roof`).

**Equivalence, proved before switching:** `tests/framing_golden.py`
dumped the old generators' output for 2316 variants (box 180+, cruck
2112 incl. 1008 refusals, Dutch 30) as hashes in
`tests/fixtures/framing_golden.json`; the recipes give exactly the same
members, joints, tying joints and refusal messages, down to the expression
text. Then `frames.box_frame`, `crucks.cruck_frame`, `dutch_barn.dutch_barn`
became wrappers over the recipes (old bodies removed) and
`make_box_frame`, `make_cruck_frame`, `make_dutch_barn` go through
`frameobj.make_frame`.

**Frame object** `frameobj.py`: `App::DocumentObjectGroupPython`
(`Recipe`, `Family`, `Bays`, `Sheet`, hidden `Keys` = recipe name -> object
name | digest of its definition). `rebuild_frame(frame, recipe, values)`:
members that stay keep their Member and Timber (set again only when their
definition changed, so hand-made joints on them survive), unchanged joints
are kept with their edits, changed ones remade, gone ones deleted
(`features.delete_timber`), new sheet rows appended. Placement: four sheet
cells (`FrameX/Y/Z`, `FrameAngle`) wrap every point; a vertical member's
roll gains the angle (its reference is global X), others keep theirs
(checked rigid to 1e-9 on all three families). The DAG is unchanged (the
Frame only groups; members never read it). IFC: any group-derived object
holding timbers is an assembly (was the plain group's TypeId only).

**GUI:** Mortise > Edit frame (toolbar and menu; double click on a Frame):
bays (new inner lines copy the last inner line), the family's frame-wide
options, one joint tradition for the frame, per line the bent and its
options, the parts as checkboxes with their options, the roof as one
combo; Apply rebuilds in one undo step "Edit frame", OK applies changes
and closes.

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_framing.py` 12 (golden equivalence, recipe JSON, placement
rigid for three families, a cruck hall with closed gable trusses and open
arch-braced inner trusses for 2, 3, 4 bays laid out with zero plan errors,
conflicts and warnings, a line's options checked on their own, a box frame
without wall braces, the parameter table union, old entry points);
`tests/framing_layout.py` lays out any recipe purely. FreeCAD suites on
the new path, all 0 failed: frame, cruck, Dutch barn, cut list, drawings,
BTLx (valid), IFC, legacy (22 fixtures identical), GUI (new `run_edit_frame`:
a two bay cruck frame opened by setEdit, three bays with open inner
trusses applied in one undo step, 56 of 58 timbers kept as the same
objects, no warnings, roof off and undo, a box frame wing turned 90 deg
and moved by its sheet). Pictures looked at (`tests/shots_framing.py`):
`docs/images/frame_system_hall_wing.png`, `frame_system_open_truss.png`,
`frame_system_closed_truss.png`.

**Next:** the other eight generators onto blocks; the box truss roof as
a truss per line plus purlin and rafter blocks; bents of another family on
a line (written against frame datums: plate line, rafter plane, sill
level), e.g. a box-framed gable closing a cruck hall; joining two Frames
(the wing is placed beside the hall, not jointed to it); a New frame
command from a preset or an empty grid. Vietnam waits (its papers are
found, not read).

### Step 4, piece 37 (2026-12-11): independent parts (datums), parts and example libraries

David: "the parts of a building design split up into useful library
pieces so you can choose what goes where ... perhaps a library of ready
made example houses ... the parts need to work independently."

**Datums** (`framing.DATUMS`, `Ctx.give` / `Ctx.datum`): ground, plate,
sill, purlin (per side), ridge (with how it sits: crossed, saddle, yoke,
butted) and the roof plane of the purlins' carriers (pitch, back line,
mirror). Runs publish what they make, the primary family the ground and
the roof plane. A block declares what it needs (`Block.needs(spec)`; None =
only its own family); `framing.parts(recipe, kind)` is the parts library
of a frame; `build` refuses a block that does not fit. Wind braces read a
`("carrier", i)` slot instead of the cruck truss, so they work from any
bent that carries purlins. A foreign block's joints (tying joints
included, `TyingDef.tradition`) take the frame family's tradition.

**Box frame bent written against datums**, so it stands on a cruck line:
posts under the plates, the tie over them (English tying joint), feet
tenoned only when the post stands on a sill (`on`), and with `truss`
"Principal rafters" principals tenoned into the tie, backs on the roof
plane, halved at the apex, ridge seated in the crossing, purlins
trenched. Sources: Alcock p97 (end wall code T, tie-beam and principal
rafters, with timber-framed walls), p75 (cruck houses with box-frame
trusses), p73 (Surrey: crucks only at the gable, central trusses of
tie-beam type). The golden became numeric (every expression evaluated
and rounded to 1e-3), so blocks can be rewritten against datums; all 2316
variants still equal.

**Libraries:** `framing/library.py` (7 examples with sources: box frame,
box frame with king post trusses, cruck house, cruck hall with an open
truss, cruck house with timber-framed gables, cruck gables with tie-beam
trusses between, Dutch barn); command Mortise > New frame
(`NewFramePanel`); Edit frame lists `framing.parts` (foreign parts marked
with their family).

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`test_framing.py` 28 (box bents on cruck gables and between cruck
trusses for 1 to 3 bays and every brace kind with zero plan errors,
conflicts and warnings; purlin trench and ridge seat depths equal on
principals and blades; posts under the plates; wall braces from gable
posts; refusals (saddle apex, cruck truss in a box frame, principals
without a roof plane); parts library; every example clean; tradition).
New `fc_framing_test.py` (MORTISE_FRAMING_OK, in CI): G the cruck house
with timber-framed gables, built and after two sheet edits: clean
recompute, Members where the layout puts them, valid single solids, zero
interference, no warnings, bookkeeping (diff under 5e-5 mm^3), the purlin
housed as deep in the principal as in the blade on the OCCT shapes; B
rebuilt to cruck gables with a box bent between and wall braces, runs and
rafters kept (28 of 28), undo, redo; L every example made as a Frame; R
save, reopen, rebuild to an open arch-braced truss. Frame, cruck, cut
list, drawings, BTLx, IFC and GUI suites pass (GUI: New frame from the
library, the parts library in Edit frame, a box bent put on a cruck line).
Found by the GUI suite (document default Placeholder): box parts in a
cruck frame took the document default and collided; fixed by the
tradition rule above. Pictures looked at:
`docs/images/frame_system_box_gables.png`, `frame_system_box_gable_truss.png`.

**Open:** the gable posts stand on the ground beside the cruck sills (the
cruck sills run under the blade feet, the plates 350 outboard); an end
sill or a wall sill line would carry them. The cruck truss still defines
the roof plane, so it stands only in cruck frames; Dutch barn parts give
no datums yet; roofs are still per family.

**No legacy files** (David, 2026-12-11): nobody has saved a Mortise
document, so old-file compatibility is not a concern; the legacy
machinery is removed in the next commit.

### Step 4, piece 38 (2026-12-11): A-frame family

David's inspiration folder (Library/Maker/Tiny Houses/A-frame cabin,
photographs only). Sources in `docs/aframe-sources.md`: Lantz, *Everyone's
Cabin in the Woods* (USDA FS 2010) p43 and p49 (plan 29L, an equilateral
triangle 16 ft on all sides), Mulfinger, *Back to the Cabin* pp87, 89
(midspan ties carry the loft), Rahn, *The Modern A-Frame* (Reemelin, 7 ft
spacing). Every size and joint chosen.

**Built natively as frame system parts** (`framing/aframe.py`, family
"aframe", tradition US square rule): `AFrameCouple` (bent per line, option
collar): floor tie, two rafters with blind pegged tenons into it, apex
`TongueFork` (option apex "Bridle") or `HalfLap` past each other with a
`Trench` SeatInLap into the ridge ("Halved, ridge"), collar half lapped
and pegged at `CollarLevel` of the rise, cogs onto the sills, trenches for
every purlin piece. `AFrameRuns`: sills (option), purlins (option
purlins 0-4 per side, rolled to the slope, PurlinTrench into the backs),
the ridge; all scarfed by `split_run`. Gives ground and roof datums, so
other families' parts can read them. Presets `a_frame`, library examples
"aframe" and "aframe-ridge".

**Found:** the tie heights were unbracketed sums, so `zt - x` flipped a
sign (the collar sat 250 mm high and purlins landed in the collar lap at
some pitches); bracketed. The collar's tee lap takes the rafter's whole
depth over its band, so purlins are spread over the stretches below and
above it (measured at the trench depth, half a purlin clear), each going
to the stretch with the wider spacing; refused when they do not fit. The
B side purlin roll "0 deg - Pitch" was Invalid; now "-(Pitch)".
fc_framing_test's hole bookkeeping now counts a TongueFork's peg holes
(regions of both members).

**Verification (2026-12-11, Flatpak FreeCAD 26.3.0):** pytest
`tests/test_aframe.py` 21 (13 parameter sets x 2 apexes x 0-4 purlins x 1
and 3 bays x sills on/off with zero plan errors, conflicts and warnings;
scarfs on a 5 bay frame; equilateral geometry; 7 ft spacing and collar at
half the rise; purlin trench depth and placement; ridge seat; joint types
and tradition; refusals; parts and examples). `run_freecad_tests.sh
framing` new section A: three bays built, Pitch 55 and Span 5500 sheet
edits, rebuilt with a halved apex, a ridge and one couple without a
collar; each step clean recompute, Members where the layout puts them,
valid single solids, zero interference, no warnings, bookkeeping closes;
the apex at Span tan(60) / 2 over the tie top on the OCCT shapes, purlins
housed exactly 50 deep. Pictures looked at: `docs/images/frame_aframe*.png`,
`aframe_foot_apart.png`.

**Open:** end walls (glazed, non-bearing), dormers, loft joists, guidance
tables per style and joint choice per connection (asked, not answered).
