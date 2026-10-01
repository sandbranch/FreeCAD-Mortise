# Mortise Workbench — FreeCAD Workbench

## Scope
A workbench with helper functions to build mortise-and-tenon joinery timber frames, with joint layout styles from different global traditions, including brace geometry.

## Benchmarks
- **cadwork** — commercial, dialog-driven joint library applied to solid timber elements, associative to beam axis, CNC/BTL export. `../FreeCAD-Mortise-ref/cadwork/`
- **TimberCAD** — 1998-era AutoCAD add-on (Freeman & Levin). Layer-per-timber-size convention, BPW (Bent/Plan/Wall) construction-plane model. `../FreeCAD-Mortise-ref/TimberCAD/`
- **compas_wood** (Vestartas, EPFL/IBOIS, MIT) — open-source, topology-based joint solver. Strongest technical prior art found for the actual joint-generation algorithm. `../FreeCAD-Mortise-ref/compas_wood-EPFL/`
- Dietrich's, SEMA, HSBcad — commercial competitors to cadwork, no local docs (dealer-gated).
- FreeCAD-Timber / Wood-Frame — abandoned; FreeCAD-Timber's author documented failure to keep tenon/mortise pairs parametric without breaking FreeCAD's dependency graph. Cautionary example, not a benchmark.

## Development Pathway
1. **Beam/member primitive + basic square-cut mortise-and-tenon.** Get one joint type fully parametric and associative to the beam axis first — cadwork's core discipline, and the exact thing FreeCAD-Timber failed to solve. Validate the architecture survives repositioning both timbers before adding anything else.
2. **Joint library expansion** — scarf joints, tusk tenon, wedged lap joints, dovetails. Look to compas_wood's topology-based approach to generalize joint geometry rather than hand-coding each type separately.
3. **Joint layout styles from different global traditions** — a swappable "tradition/style" parameter driving proportioning and detail conventions on top of the same underlying joint geometry. None of the commercial benchmarks do this (they're single-tradition) — this is the genuinely novel piece.
4. **Brace geometry** — angled, housed/tenoned braces at compound angles. The hardest geometry in the whole scope; compas_wood's polyline-tiling-at-connection-zones approach is the closest prior art.
