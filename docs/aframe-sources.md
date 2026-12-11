# Sources: the A-frame cabin

Built by the A-frame family of the frame system
(`freecad/mortise/framing/aframe.py`; Mortise > New frame, examples
"A-frame cabin" and "A-frame with a ridge beam"). Facts and dimensions
only, paraphrased, with page numbers. What no source gives is marked
chosen here and in the parameter sheet. The photographs in David's
"A-frame cabin" folder were used only as inspiration: they give the form,
no dimensions.

- K. Nicole Lantz, *Everyone's Cabin in the Woods: Historic Context for
  Public Recreation Cabins in the Alaska Region, 1960-1971*, USDA Forest
  Service, Regional Office, Juneau, January 2010.
- Dale Mulfinger, *Back to the Cabin*.
- Rahn, *The Modern A-Frame* (2018), "A-Frame Reframe". Cited only for the
  couple spacing.

## What the sources give

| Topic | What | Where | Kind |
|---|---|---|---|
| Form | rafters joined at the peak run down outward to the main floor; the roof surface ties the rafters together; only the two end walls are vertical | Lantz p43 | sourced |
| Plan 29L (Outlying Cabin, 1963) | the front an equilateral triangle, 16 ft on all sides | Lantz p49 | sourced |
| Plan 29L floor | four 4 x 6 x 20 ft floor joists on footings front, centre and rear (or 6 x 6 posts sunk 3 ft); a loft | Lantz p49 | sourced |
| Kit building | standard milled lumber, often kits; non-bearing end walls that can be fully glazed; rafter lengths in 4 ft steps | Mulfinger p89 | sourced |
| Loft | the midspan ties serve as the loft's floor joists | Mulfinger p89 | sourced |
| Rafters | their continuity from ridge to floor is critical | Mulfinger p87 | sourced |
| Spacing | Reemelin's 1953 A-frame in Mill Valley has its frame beams every seven feet | Rahn, "A-Frame Reframe" | example |

## What the generator builds, and what is chosen

| Part | Built | Kind |
|---|---|---|
| Triangle | `Span` 16 ft between the rafters' outer faces at the floor tie's top, `Pitch` 60 deg: the outer faces meet at the apex, an equilateral triangle (FreeCAD test: apex Span tan(60) / 2 over the tie top) | sourced (Lantz p49) |
| Couple spacing | `BayLength` 7 ft | example (Rahn) |
| Floor tie | a tie across each couple under the rafter feet, cogged 25 mm over a sill under each row of feet; rafter feet blind tenoned and pegged into it | chosen (the tie in place of plan 29L's joists on footings) |
| Collar | at half the rafter axes' rise (`CollarLevel` 0.5), half lapped and pegged to both rafters, the loft floor | chosen fraction (Mulfinger p89 "midspan") |
| Apex | bridle (tongue and fork, one peg), or rafters halved past each other with a ridge seated 30 mm in the crossing | chosen |
| Purlins | `purlins` per side (default 2) trenched 50 mm into the rafters' backs, spread over the stretches below and above the collar's half lap, never in it; refused when they do not fit | chosen |
| Long runs | sills, purlins and ridge in pieces of at most 6 m, bridle scarfed just past a couple | chosen |
| Joint tradition | US square rule (Beemer) | chosen |
| Sizes | rafters 150 x 250, ties 150 x 250, collars 100 x 250, purlins 150 x 175, sills and ridge 200 x 200 / 150 x 175 | chosen |

Not built: the end walls (non-bearing and glazed in the sources),
dormers, loft joists between the collars, the roof sheathing that Lantz
p43 counts on to brace the couples lengthwise (so no wind braces are
drawn).
