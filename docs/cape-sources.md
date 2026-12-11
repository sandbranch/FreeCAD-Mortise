# Sources: the New England cape (Elliott and Wallas)

Used by `freecad/mortise/cape.py`, the tradition "New England (Elliott and
Wallas)" in `traditions.py` and the joint type `EndHousing`. Facts and
dimensions only, paraphrased, with printed page numbers.

Stewart Elliott and Eugenie Wallas, *The Timber Framing Book*, Housesmiths
Press, York, Maine 1977. David's copy is a scan with a text layer
(`Library/Books/Architecture/Timber Frame/The Timber Framing Book.pdf`).
PDF page = printed page + 12 for about pp26 to 75, printed + 11 from p84
on (checked on the page headers: p31 is PDF 43, p140 is PDF 151, p143 is
PDF 154). The cape pages were read in the text layer and the plan
drawings looked at on the page.

## The worked example: a 26 x 32 ft cape (pp136-143)

| What | Book | Page | Model |
|---|---|---|---|
| house | 26 x 32 ft cape | p140 | `Length`, `Width` |
| chimney girts | two, front to back, 8 ft apart, 12 ft from each end, the space centred | p140 | `ChimneyBay` |
| masonry space | 4 to 8 ft a fireplace; plan 10 / 6 / 10 ft across | pp139-140 | `ChimneyOpening` 6 ft: middle bay joists inside it left out |
| first floor order | sills 8 x 8 (4/13, 4/12, 2/10), girts 8 x 10 (2/26 or 4/14), joists 4 x 8 (24/12, 9/8) on 2 ft centres | p141 | long sills in three pieces (11 ft 8 in., 10 ft, 11 ft 8 in. with their splice halves), end sills in two of 13 ft 4 in.; girts in one piece; 24 + 10 joists (the opening rule leaves 10 in the middle bay, the book orders 9) |
| posts | eight, one at each major intersection | p141 | corner and chimney posts |
| second floor order | girts 7 x 9 (4/26), plates (4/12, 2/8; the OCR reads "7 x 6", the page then orders the plates, posts and girts together as 7 x 9), posts 7 x 9 (8/8), summers 8 x 12 (2/12), joists 6 x 6 (20/13 on 2 ft centres; 30 in. or 3 ft centres also listed) | p142 | all as listed; plates and girts in one piece |
| joists | the second floor joists run the other way from the first floor's | p142 | across the house, plate to summer |
| roof | rafters on 8 ft centres, purlins on 4 ft centres: five pairs, purlins, four sections of ridge pole | p142 | `RafterSpacing`, `PurlinSpacing` |
| rafters | 18 ft 5 in., 6 x 8 (10/19 or 10/20) | p143 | top line from the plate's outer face to the peak: 18 ft 4 5/8 in. at 12 / 12 (test) |
| rise | 13 ft | p143 | `Pitch` 12 |
| collar ties | 7 ft off the deck, 6 ft of space above, 12 ft long, 4 x 8 (5/12) | p143 | `CollarHeight`, one per pair |
| purlins and ridge | 4 x 4 (36/8) | p143 | 32 purlins + 4 ridge pieces |
| braces | two of 4 ft for every outside post, 4 x 4 (16/8) | p143 | 16 braces |

## Joinery used (chapters 4 to 9)

| What | Book | Page | Model |
|---|---|---|---|
| tenon width | full width of the timber, less for intermediate posts | p31 | corner posts full width less 2 in. relish (chosen), chimney posts central |
| tenon length | 4 in., half the receiving timber | p31 | `PostTenon` |
| tenon thickness | the 2 in. rule: a 4 in. narrower tenon on timbers 6 in. and wider (the text says "3 inches (2"+2")" but its own examples, a 3 in. tenon in a 7 in. timber, are 4 in. narrower); a third on small timbers | pp32, 34 | tradition `tenon_thickness` |
| dovetail flare | Z = T / 6 | p29 | tradition `hd_neck` |
| summer and girt dovetail | a half lap with the dovetail on top, a 1 1/2 to 2 in. haunch letting in the whole section, the tenon the receiving timber's width less the haunch | pp28, 46-49 | `HousedDovetail`, through |
| joists | an L-shaped half lap, half the joist's depth, half the receiving timber long; 3 in. into a timber fed from both sides with 6 in. between the mortises | pp39, 41 | `DropInPocket` with the plain square end; 2 in. into the 8 in. chimney girts (chosen: 6 in. between cannot be had) |
| sill corners | half laps | p39 | `HalfLap`, the long sills on top |
| sill splices | two sections of a sill joined end to end: a half lap, both halves the same length, depth and width; no pins drawn | p40 | `HalvedScarf` plain, edge-halved (step seen on the side), `SillSplice` 8 in. long (chosen: the corner lap's length, p39); long sill splices just outside the chimney girts' housings (`SillSpliceGap` 0, so the middle piece is the order's 10 ft), end sill splices midway between two joists |
| plate splices | two sections of a plate joined over a post: the post 2 in. wider than the lap, else the lap shortened | p40 | not built (below) |
| half dovetail | looks like half a dovetail; joins collar ties to the rafters (also sill corners and corner braces) | p22 | `HalfLap` with `LapDovetail`: the collar's upper edge narrowed `CollarDovetail` 1 in. at the shoulder (chosen: no size given), full width at its end |
| roof braces | in a straight run gable roof braces must go between the rafters and purlins; braces placed to oppose each other | p55 | `roof_braces` (off by default: the p143 order has no roof braces): 4 x 4 like the purlins, in the purlins' band under the roof, from both rafters of each end bay to one purlin on each slope, `CompoundBrace` 2 in. deep, one peg a third of the tenon (p60); reach and drop 2 ft (chosen); the purlin nearest mid-slope whose braces clear the collar's lap and the next purlin's pocket (`roof_brace_purlin`) |
| plates and girts | half lapped over the posts, two small tenons tying all three at a corner post | p44 | half lap, girts on top; the two small tenons not built |
| braces | 45 deg, the long points sqrt(8) ft from the inside corner for a 4 ft brace | p58 | `BraceLength` |
| brace tenon | 3 in. long | p57 figure | `BraceTenon` |
| brace mortise | 2 in. wide, 1 in. off the outside face of a 7 in. post, brace flush outside | p59 | `BraceTenonThickness`; the tenon centred in the flush 4 x 4 is the same 1 in. |
| pegs | a third of the tenon's length, no drawbore | pp60-61 | tradition `peg_diameter`, `drawbore_offset` |
| ridge pole | 4 x 4 laid corner up in the peak | p90 | `Ridge*` at 12 / 12 |
| purlins | in pockets in the rafters' tops, square-cut or haunched half laps, laid out down the rafter from the peak | pp97-98 | `EndHousing`, top flush |
| birdsmouth | the rafter seated over the plate | pp98-101 | `Birdsmouth`, a third of the rafter deep (chosen: the full seat would trip the one-third warning) |
| peak | mortise and tenon at the peak, pegged | pp95-97 | `TongueFork` 2 in. thick |
| ridge top at other pitches | cut to the pitch | p103 | not built: a ridge pole is refused off 12 / 12 |
| shed purlins | 4 x 4 x 2 pockets; purlins ordered as the clear span plus 2 in. each end | p154 | `PurlinPocket` 2 in. |
| green timber | framed green pine | p10 | no drying checks in the tradition |

## Chosen (not in the book)

Post height 87 in. (8 ft stock holds the body and both tenons); summers
laid flat 12 wide x 8 deep (p13 gives 12 to 17 1/2 in. widths for
summers, p29 has girts 1 to 2 in. deeper than the summer); rafter tail
12 in.; peg distance 1.5 peg diameters from the face; no pegs at the
chimney post feet (the hole would run along the girt into the sill) or at
the end wall braces' feet (their pegs would cross the long wall braces'
in the corner posts); first floor joist reach into the chimney girts.

## Not built

Plate splices and the two small tenons over a corner post (pp40, 44).
The text says: over a corner post two small tenons on the post's top tie
the three timbers, each lapped timber mortised for one, the tenons as long
as the lap is deep; where two plates and a girt meet over a post, the
plates share a tenon, their laps half the normal length, and the girt
takes the smaller tenon. The two drawings (labelled L' = W, D' = D, W' =
L and W' = L/2 + L/2) were looked at at 250 dpi, but which timber keeps
which half and how a tenon reaches the upper timber through the lower one
is not settled from them; the plate pieces butting under a girt also need
a joint the pairwise model does not have (one tenon shared by two
members). Plates stay one piece. Also not built: decks, chimney and
stairs; the ridge pole's top cut to a pitch other than 12 / 12 (p103).
