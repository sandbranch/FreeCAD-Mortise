# cadwork parity for Mortise (2026-12-09)

## 0. The earlier review and what changed since

The only earlier review is the landscape review of 2026-07-15 (Claude memory
`~/.claude/projects/-home-david-store-code-katalystnord-FreeCAD-Mortise/memory/landscape_review_findings.md`,
summarised in `FreeCAD-Mortise/CLAUDE.md` "Benchmarks"). It worked from a
two-page marketing brochure (`../FreeCAD-Mortise-ref/cadwork/cadwork_Framing_brochure_EN.pdf`)
and said cadwork is "dialog-driven ... none are scriptable/open". Corrections and changes:

- **cadwork is scriptable.** A full Python API (`cwapi3d` on PyPI, version 33.x = cadwork v2026,
  last release 33.419.1 on 2026-12-04) with 20 controllers, plus an MCP server for it
  (https://docs.cadwork.com/projects/cwapi3dpython/en/latest/release_notes/).
- **cadwork has public manuals** at https://kb.cadwork.ch/en (List module, Element module,
  Nesting, Release news 2025 and 2026). `CLAUDE.md` piece 10 says "cadwork: no public page
  found"; that is no longer true (no general 3D manual is listed there).
- **cadwork v2026** (https://kb.cadwork.ch/en/news/manual/1835/introduction): Qt6, Hundegger
  CAMBIUM export, BTLx 2.3 added to the SCM and panel prefab exports, Weinmann WUP 3.6, a new
  Butt joint cut, Cut tolerance using the whole beam, piece-by-piece drawings as external
  references.
- **Mortise went from nothing to a production chain** in the meantime: joints, traditions,
  frame generator, cut list, TechDraw shop drawings, BTLx 2.3.1, IFC4, HTML report.

## 1. Mortise today (from the code)

Sources: `/home/david/store/code/sandbranch/FreeCAD-Mortise/README.md`, `CLAUDE.md`, `freecad/mortise/`.
Pure-Python pytest: 187 passed (run read-only today).

- **Elements:** one kind only: a rectangular timber (Member -> Joint -> Timber, strict DAG,
  `features.py`, `core.py`), straight or curved (arched axis, arched soffit), with an optional
  jowl. Pegs and wedges are the joint's loose parts. No panels, auxiliary elements, axes,
  free drillings, steel, fasteners or round sections.
- **Joints** (`freecad/mortise/joints/`, 13 modules): mortise and tenon (through, blind,
  housed, drawbored pegs, NotchAround, TenonAlign), tusk tenon with wedge, cross/end/tee
  lap, splayed scarf, halved scarf (bladed, bridled, plain), bridle scarf, brace tenon,
  compound brace (skewed, housed), notched lap, cog and lapped dovetail (tie over plate),
  birdsmouth, trench (purlin housing). Automatic topology classification offers only fitting
  types; conflict checks (colliding tenons, breakout) as warnings.
- **Traditions** (`traditions.py`): TRADA green oak with every value tagged sourced/chosen;
  the distinctive feature nobody else has.
- **Generators** (`frames.py`): box frame of n bays from a parameter spreadsheet, scarfed
  plates/sills, coupled rafter, principal, king post and queen post trusses, purlins, ridge,
  wind braces. Gable roofs only.
- **Outputs:** cut list one row per timber plus pegs/wedges and totals, CSV and sheet
  (`cutlist.py`); a TechDraw page per timber with BTLx reference sides RS1 to RS6, running
  dimensions, title block, DXF/SVG (`drawings.py`, `dimlayout.py`, `sheet.py`); joint detail
  pages are in `git stash`, not committed; HTML frame report (`report.py`); IFC4 via
  IfcOpenShell with IfcBeam/Column/Member, fasteners, IfcRelConnectsWithRealizingElements,
  IfcElementAssembly (`ifc.py`).
- **BTLx 2.3.1** (`btlx.py`): writes **JackRafterCut, Tenon, Mortise, Lap, Drilling,
  BirdsMouth, SimpleScarf** (7 processings), each checked by rebuilding it from its
  parameters against the joint solid, validated against the XSD. Everything else goes into a
  `NotExported` UserAttribute: brace and oblique tenons, compound braces, lapped dovetails,
  notched laps, bladed/bridled/bridle scarfs, tusk wedge holes, jowls, curved parts (blank
  only). `Material="Oak"` is hard-coded (`btlx.py:953`); SingleMemberNumber is a running
  index; no Marking, Text, Count, assembly or grade fields.
- **Never read by a machine or a BTLx viewer** (`CLAUDE.md` piece 5, "Open questions").

## 2. cadwork, by area (from cadwork's own pages)

Product pages are on cadwork.swiss (German); module list at https://cadwork.swiss/module/.

- **Elements.** API element types include rectangular and circular beam, panel, auxiliary,
  drilling axis, connector axis, steel shape, container, export solid, framed/log/solid-wood
  wall, floor and roof, opening, roof surface, MEP, nesting parent, point cloud
  (https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_type/).
  Process types: rafter, jack rafter, hip/valley, purlin, stud, truss, log, panel 1-5
  (`process_type` page). "Volume based, without the limits of dialog-driven systems":
  any element can cut any other (https://cadwork.swiss/module/cadwork-3d-holzbau/).
- **Joints and cuts.** API `element_controller` has `cut_half_lap`, `cut_cross_lap`,
  `cut_corner_lap`, `cut_t_lap`, `cut_double_tenon`, `cut_shoulder`, `cut_heel_shoulder`,
  `cut_double_shoulder`, `cut_simple_scarf`, `cut_scarf_straight`, `cut_scarf_diagonal`,
  `cut_scarf_with_wedge`, `cut_log_corner_joint`, `cut_beam_end_profile`,
  `cut_elements_with_miter`, `cut_element_with_plane`, `subtract_elements`
  (https://docs.cadwork.com/projects/cwapi3dpython/en/latest/documentation/element_controller/).
  End types (associative end joints) cover tenon, dovetail, dovetail dado, Japanese tenon and
  lengthening (`endtype_controller`: `get_existing_tenon_ids`, `..._dovetail_ids`,
  `..._dovetail_dado_ids`, `..._japanese_tenon_ids`, `..._lengthening_ids`). The full end-type
  catalogue and its dialogs are not in any public manual I found: **not verified** beyond these names.
  v2026 adds a Butt joint cut and a Cut tolerance that uses the whole beam
  (https://kb.cadwork.ch/en/news/manual/1852/cut-and-solder).
- **Roof** (https://cadwork.swiss/module/dachabbund/): roof layout from free roof surfaces or
  profile input, edge types detected (hip, valley, ridge) and changeable per edge, all roof
  layers, battens from tile sizes, hip and valley rafters, rafters at a chosen spacing, sills,
  purlins, rafter tail and ridge lap settings; all results stay freely editable.
- **Element module** (https://cadwork.swiss/module/elementbau/, manual
  https://kb.cadwork.ch/en/element/manual): automatic framing of walls, floors, roofs from the
  company's own detail library; members carry rules (fixed or max spacing, direction,
  adapt to the envelope, cut others); openings; wall end, edge and T situations; timber frame,
  half-timbered (Fachwerk), log, solid wood.
- **CLT and panels:** panel CNC (BVX, BTL) for CLT and glulam with saw, drill, opening,
  pocket and 5-axis contours (https://cadwork.swiss/module/maschine-plattenbearbeitung/);
  Weinmann MFB/WUP, panel prefab data in the API (`machine_controller`).
- **Lists and numbering** (https://cadwork.swiss/module/listen/, https://kb.cadwork.ch/en/list/manual):
  identical-part detection on exact geometry including cuts and drillings, left and right
  hand parts get different numbers; production, item, assembly, optimisation,
  wall/roof/floor, container, end-type, node and roof lists; counts of tenons and dovetails;
  stock length optimisation and panel optimisation; Excel/CSV. "Assignment of production list
  numbers is a mandatory requirement to be able to export production lists, shop drawings
  and machine files" (https://kb.cadwork.ch/en/list/manual/1747/production-list).
  Assembly numbers by layer and position (log walls).
- **Shop drawings** (https://cadwork.swiss/module/planausgaben/): one click gives dimensioned
  piece drawings, nested element plans, wall/floor/roof element plans with lists; layouts,
  sheet sizes, title blocks, shortened views, dimension type saved as standards; the
  "export solid" gives reproducible views, sections, explosions and materialised views;
  position numbers from lists on the plans; output goes into cadwork 2D. v2026: external
  references so drawings update selectively (https://kb.cadwork.ch/en/news/manual/1860/piece-by-piece).
- **Machines** (https://cadwork.swiss/module/maschine-balkenbearbeitung/): BTL, BTLx, Hundegger
  BVN/BVX, named targets Hundegger, Weinmann, Krüsi, Biesse Uniteam, Lignamatik, Creneau
  Industriel, CMS, Essetre, Burmek, Randek, Morbidelli, Technowood. Processings are computed
  by **analysing the geometry**, so imported IFC/SAT/STEP models can be machined too.
  Machine calculation sets per machine; an "individual control" viewer of a part's
  processings (https://kb.cadwork.ch/en/news/manual/1868/individual-control); options such as
  replacing mortises with laps or slots with saw dados
  (https://kb.cadwork.ch/en/news/manual/1869/machine-data-calculation); markings exported as
  birdsmouth, lap or saw cut for the Speedcut
  (https://kb.cadwork.ch/en/news/manual/1871/export-of-machine-data). "Usually 100 % of the
  processings" reach the CAM (CNC module page).
- **Python API** (https://python.cadwork.dev/, 20 controllers): element, attribute (names,
  groups, user attributes, production/part/assembly numbers), geometry, machine
  (`export_btl`, `calculate_btl_machine_data`, `get_element_btl_processings`,
  `export_hundegger`, `export_weinmann_mfb`), list (`generate_new_production_list_numbers`,
  `export_production_list`), shop drawing (`export_piece_by_piece_with_clipboard`,
  `add_export_solid_cut`, wall sections), BIM, roof, connector axis, end type, file
  (STEP, SAT, DXF, DSTV, glTF, Rhino, BTL import), dimension, scene, visualisation.
  Runs inside cadwork as a plugin.
- **BIM** (https://cadwork.swiss/module/ifc-und-bim-manager/): certified IFC2x3 import and
  export, IFC4 read and write, attribute mapping, multi-IFC, BCF; buildings and storeys
  (`bim_controller`: `get_all_buildings`, `set_building_and_storey`, `export_bcf`).
- **Containers and variants:** containers group elements for lists and drawings; the Variante
  module gives parametric 2D/3D assemblies (carports, halls, connector groups) without
  programming (https://cadwork.swiss/module/variante/); Rhino.Inside for Grasshopper.
- **Fasteners:** "connectors of well known manufacturers or your own libraries"
  (holzbau page); connector axes with bolts, screws, counterbores, plugs, automatic screw
  length (https://kb.cadwork.ch/en/news/manual/1838/connector-axis); Hilti HCW and P2P as
  catalogue elements (cadworkipedia). Rothoblaas, SFS and Simpson by name: **not verified**.
- **Nesting:** beams and panels into raw parts, OptiPanel optimiser, nesting manager
  (https://kb.cadwork.ch/en/nesting/manual, https://cadwork.swiss/module/optipanel/).
- **Machine simulation:** the individual control shows processings per part; a full
  machine simulation in cadwork is **not verified**.

## 3. Parity table

Have / partial / missing; priority must / should / later.

| Area | cadwork | Mortise today | Pri | Effort |
|---|---|---|---|---|
| Rectangular beam, associative joints | yes | have (`features.py`, `core.py`) | | |
| Curved beam | yes, free form | partial: arc only (`core.py` Curve) | later | medium |
| Round, polygon, steel, panel, auxiliary | yes | missing | later | large |
| Free cut / subtract / plane cut | yes | missing (joint types only) | should | small: a "UserCut" joint with a plane or solid |
| Free drilling, connector axis, bolts, screws | yes | missing (pegs only) | should | medium |
| Tenon / mortise, housed, pegs | yes | have, exported | | |
| Brace (angled) tenon | yes (end type) | have, **not exported** | must | medium |
| Dovetail tenon/mortise | yes | lapped dovetail only, not exported | should | medium |
| Laps (cross, T, corner, half) | yes | have, exported as Lap | | |
| Birdsmouth | yes | have, exported | | |
| Heel shoulder / step joint (rafter to tie) | yes (`cut_heel_shoulder`) | missing | should | medium: joint + StepJoint/StepJointNotch |
| Scarfs (straight, diagonal, wedge) | yes | have more types; SimpleScarf exported, others not | must | FreeContour or Slot+Lap |
| Japanese joints | yes (end type) | missing | later | tradition + JapaneseTenon/Mortise |
| Log corners | yes | missing | later | new member kind |
| Hip/valley, jack rafters, roof layout | yes (Dachabbund) | missing (gable only) | should | large |
| Wall/floor framing by rules | yes (Element module) | missing | later | large, other product |
| CLT / panel CNC | yes | missing | later | out of scope |
| Identical parts, position numbers, hands | yes, mandatory before drawings and CNC | missing (one row per timber) | must | small to medium |
| Stock length optimisation, order list | yes | partial: totals per section (`cutlist.py`) | should | small |
| Assembly list, containers | yes | partial: IfcElementAssembly only | should | small |
| Piece drawings | yes | have (`drawings.py`) | | |
| Joint details | yes (export solid) | stashed, not committed | must | small: finish the stash |
| Assembly / bent / raising drawings | yes (export solid, explosions) | missing | must | medium |
| BTLx: JackRafterCut, Tenon, Mortise, Lap, Drilling, BirdsMouth, SimpleScarf | yes | have | | |
| BTLx: House, HouseMortise, DovetailTenon, DovetailMortise, Slot, FreeContour | yes | missing | must | medium each; FreeContour reader first |
| BTLx: RidgeValleyCut, DoubleCut, HipValleyRafterNotch, StepJoint, LongitudinalCut | yes | missing | should | with the roof work |
| BTLx: Marking, Text, Part Count/Material/Grade | yes | missing; Material hard-coded "Oak" | must | small |
| Machine check (viewer, CAM import) | yes, calc sets, individual control | missing: never read back | must | small effort, needs a viewer |
| Hundegger BVN/BVX, Weinmann | yes | missing | later | medium; whether CAMBIUM reads BTLx not verified |
| Geometry-to-processing recognition | yes | missing (per joint type mapping) | later | large |
| IFC export | IFC2x3 certified, IFC4 | have IFC4 export (`ifc.py`) | | |
| IFC import, storeys, BCF | yes | missing | later | medium |
| Scripting | Python API, MCP | have: FreeCAD Python, pure `core`/`frames` | | |
| Parametric assemblies | Variante | have: spreadsheet-driven box frame (`frames.py`) | | |
| Traditions, sourced proportions | no | have (`traditions.py`) | | Mortise ahead |
| Joint FEA hand-off | no | missing | later | the white space from July |

## 4. Top 10 gaps, in order

1. **Export the brace joints to BTLx.** Every Mortise frame has braces and today none of
   their tenons or mortises reach the machine, so a shop with a joinery machine would cut
   every brace by hand. First step: check whether BTLx `Tenon`/`Mortise` with Angle,
   Inclination and Shape describe the TRADA brace tenon (acute edge square) exactly with the
   existing reader-equality test; if not, write the FreeContour reader (task 5 in `CLAUDE.md`)
   and use it for the brace and its mortise.
2. **Production numbers and identical-part detection.** cadwork will not make drawings or
   machine files without them; framers order, label, stack and raise by mark. First step: a
   pure function in `cutlist.py` that keys each timber on section, stock length and the
   sorted list of BTLx processings (already computed), separating left and right hands; write
   the mark into the cut list, the drawing title block, BTLx `SingleMemberNumber` and `Count`.
3. **Read the BTLx files with something that is not ours.** All 7 processings rest on the
   manual plus compas_timber. First step: open `tests/out/btlx_frame.btlx` in the
   design2machine BTLx viewer (Windows program; try Wine or a VM) or ask a shop with
   Hundegger CAMBIUM; keep a screenshot per processing in `docs/`.
4. **Finish the joint detail pages** (stash "piece 4 joint detail pages (WIP)"). Framers lay
   out from the shoulder; the piece page alone is hard to cut from on dense posts. First
   step: `git stash pop` in that repo (by the session that owns it), fit the detail grid
   inside the frame per `CLAUDE.md` piece 17.
5. **Marking, Text and Part attributes in BTLx.** Part marks and joint marks inkjetted or
   scribed on the timber are how parts are found on site; material must follow the
   tradition (not "Oak" always). First step: add `Text` (the mark on RS1 near the start end)
   and `Material`/`Grade` from the tradition and member, reader-checked like the rest.
6. **Assembly drawings: bents, walls, roof, raising sequence.** cadwork's export solid gives
   views, sections and explosions with position numbers; a framer needs the bent elevation
   to assemble on the deck. First step: one TechDraw page per cross frame (posts, tie,
   braces, truss) with marks from gap 2 as balloons.
7. **The remaining BTLx joints: scarfs, dovetail, notched lap, tusk wedge hole, jowl.** First
   step: after the FreeContour reader, map the bridle scarf tongue/fork (Slot plus Lap or
   FreeContour), lapped dovetail (`DovetailMortise`/`Dovetail` or FreeContour), wedge hole
   (`Mortise` through), jowl (`LongitudinalCut` or FreeContour). Goal: an empty
   `NotExported` on the standard box frame.
8. **Free cuts and free drillings.** cadwork lets any solid cut any timber; real frames need
   one-off notches, bolt holes and trims the joint library does not name. First step: a
   `UserCut` joint type that takes a plane or a FreeCAD solid on one Member (DAG still
   Member -> Joint -> Timber), exported as JackRafterCut or Drilling when it is one, else
   listed.
9. **Hip and valley roofs.** Gable only today; hips and valleys are where CAD saves the most
   hand layout. First step: a hip rafter generator over the box frame plates with jack
   rafters, exporting `JackRafterCut`, `HipValleyRafterNotch` and `RidgeValleyCut`.
10. **Order list and stock optimisation.** Green oak is ordered by section and length; the cut
    list has totals only. First step: first-fit-decreasing per section against a list of
    available lengths with a trim allowance, as a second sheet and CSV.

Later, by choice not oversight: wall/floor element framing, CLT and panel CNC, Hundegger
BVX direct, log corners, Japanese joints (a second tradition would be the natural home),
IFC import, storeys, BCF, nesting, geometry-based recognition.

Not verified: cadwork's full end-type joint catalogue and its dialogs (no 3D manual is
listed at https://kb.cadwork.ch/en/3d), named fastener catalogues (Rothoblaas, SFS, Simpson), machine simulation inside
cadwork, and whether a Mortise BTLx file opens in any CAM.
