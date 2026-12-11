# The frame system: grids, building blocks, recipes

David's point (2026-12-11): the workbench should not become a catalogue of
premade buildings. A user should be able to work between the parts and
the styles. So the generators are being taken apart into the parts a
framer thinks in, and the buildings become **recipes** of those parts, a
starting point to change.

## The layers

1. **Joints and traditions** (unchanged): about 25 joint types; each
   joint records its tradition, so a frame can mix them.
2. **Building blocks** (`freecad/mortise/framing/`), placed on a **grid**:
   - *bents* stand on a grid line across the building: a box frame bent
     (jowl posts and a tie beam with English tying joints), a cruck truss,
     a Dutch barn H-bent. **Each line names its own bent and options**, so
     one frame can have closed trusses at the gables and open
     arch-braced ones in the hall;
   - *runs* go along the building over the lines: sills, plates,
     purlins, the ridge, split into scarfed pieces where the stock is too
     short;
   - *bay infill* lies between lines: wall braces, studs, wind braces;
   - *roofs*: common rafters, trusses on the ties with purlins.
3. **Recipes**: plain data (JSON) naming the grid, the frame-wide options,
   the bent on each line and the other blocks. `framing.build(recipe,
   values)` lays it out; `framing/presets.py` holds the buildings the
   workbench knew as recipes.
4. **The Frame object** (`frameobj.py`): a recipe made into timbers in a
   FreeCAD document and kept, so it can be changed: **Mortise > Edit
   frame** (or a double click on the frame) changes the bays, the bent on
   each line and its options, which parts the frame has, the roof, and
   one joint tradition for the whole frame, and rebuilds in place.

## How blocks talk to each other

Blocks never reach into each other's members. They meet through:

- **runs' pieces**: `ctx.run_piece("PlateA", x)` is the plate piece over a
  point; a bent asks for it to make its joint with the plate;
- **slots**: a bent publishes what other blocks need
  (`ctx.publish(("posts", i), ...)`, `("cruck", i)` with its blades), and
  infill reads them (`ctx.slot(...)`); a line with another bent, or none,
  simply publishes something else or nothing;
- **the family**: the parameter table, value preparation, checks and the
  derived geometry its blocks share (a cruck frame's head-leg line, the
  rafter plane that puts its plates and purlins, a Dutch barn's flush
  gables).

A **bent makes the joints where its own members take a run**: it knows
its members, the run does not. That is what lets a line carry another
kind of bent without the runs changing.

## Rebuilding in place

`frameobj.rebuild_frame(frame, recipe)` builds the changed recipe and
changes the document as little as it must. The Frame keeps, for every
member and joint the recipe made, which object it became (`Keys`) with a
digest of its definition:

- a member still in the recipe keeps its Member and Timber, set again
  only if its definition changed, so joints a user added by hand stay;
- a joint whose definition did not change is left alone, with any edits
  made to it; a changed one is made again;
- what the recipe no longer has is deleted;
- new parameters are added to the sheet, existing cells keep their values.

The A3 DAG is unchanged: Members read the sheet, Joints read Members,
Timbers read both. The Frame only groups them.

## Placement

The layout is drawn about the origin; four sheet cells (`FrameX`,
`FrameY`, `FrameZ`, `FrameAngle`) move it and turn it about the vertical,
so several frames share a document (a hall with a cross wing) and a frame
moves like any other parameter edit. A vertical member's roll gains the
angle (its reference axis is global X, which turns with the frame); other
members keep theirs. Tested rigid to 1e-9 mm.

## What is done, what is next

Done (2026-12-11): the box frame, the cruck frame and the Dutch barn as
blocks and recipes. Their old entry points (`frames.box_frame`,
`crucks.cruck_frame`, `dutch_barn.dutch_barn`, the `make_*` functions and
commands) now build recipes, and give exactly what they gave before: all
2316 variants of the three (1008 of them refusals) are equal to the old
generators' output down to the expression text
(`tests/fixtures/framing_golden.json`, `tests/test_framing.py`). The cruck
truss's `plates` and `arch` are per line.

Next:

- move the other eight generators (German roof, wagoya, Song hall, Lanna,
  square rule, English barn, reciprocal, cape, modular) onto blocks;
- split the box frame's truss roof into a truss per line (so king post and
  collar trusses can alternate) with purlins and rafters as their own
  blocks;
- **bents of another family on a line**: a bent written against the
  frame's datums (the plate line, the rafter plane, the sill level)
  instead of its own family's parameters, so for example a box-framed
  gable (posts, tie, principals) can close a cruck hall;
- a "New frame" command that starts from any preset or from an empty grid.
