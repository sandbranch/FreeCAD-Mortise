# American square rule framing: sources, joints and dimensions

Research for the US square rule tradition, its joints (`joints/american.py`:
wedged half dovetail, step lap rafter seat, tongue and fork, drop-in joist
pocket) and the core frame generator (`square_rule.py`), 2026-12-10,
written from the book before the code. As for TRADA in CLAUDE.md, only
facts, rules and dimensions are taken, paraphrased with page numbers; no
text passages or figures are copied into the repository.

Kinds, as in the other source tables: **rule** = a rule the source states;
**typical** = a usual value it gives; **example** = read off the worked
example or a figure; **description** = shown or named, no numbers;
**chosen** = no source gives it, decided here.

## Source read

| Short | Source | What was read |
|---|---|---|
| Beemer | Will Beemer, *Learn to Timber Frame: Craftsmanship, Simplicity, Timeless Beauty*, Storey Publishing 2016 (David's copy; **PDF page = printed page + 1**; page numbers below are printed) | ch. 5 drawboring (pp75-77) and rules of thumb (pp78-80), ch. 6 the core frame: plans and sections (pp81-88), timber list (p88), sills and joists (pp89-93), posts (pp94-96), tie beams and the wedged half dovetail (pp97-104, pp115-116), girts (pp105-107), braces (p95, p108), door posts (p114), collars (pp112-113), plates and rafters (pp117-125) |

Figures were rendered and looked at, not only the text layer. Beemer's
frame is Jack Sobon's garden shed (*Timber Frame Construction*) with
other sizes (p81).

## Facts used

| Topic | What the book gives | Page | Kind |
|---|---|---|---|
| Tenon thickness | mortises about a quarter of the timber, never over a third: 1 1/2 in. for 5 to 8 in. timbers, 2 in. above (the 8 x 8 sills take 1 1/2 in.) | p79, p107 | rule |
| Tenon width | full width of the tenoned timber, less relish at ends | p78 | rule |
| Tenon face | 1 1/2 in. off the reference face | p80 | rule |
| Tenon lengths | post feet 2 in. stubs, unpinned; post tops 4 in., pinned and drawbored; braces, 4 x 5 girts and door post tops 3 in.; sills and the centre joist 5 in.; all cut 1/8 in. under nominal | p80, p94 | rule |
| Pins | centred on the tenon, 1 1/2 in. off the shoulder; diameter half the tenon thickness (3/4 in. for 1 1/2 in. tenons), 1 in. for larger tenons (longer or wider than 5 in.): the sill tenons and the wedged half dovetail | p80 | rule |
| Drawbore | the tenon hole offset about 1/8 in. towards the shoulder (a heavy 1/8 for 3/4 in. pins in softwood); on sloped members it may be offset in two directions | pp75-77 | rule |
| Relish | 2 in. at sill ends and the corner posts' stub tenons; centre post tenons full width | p89 | rule |
| Open frame option | for a frame left open (only the roof covered) the post feet get 4 in. pinned tenons and the sill tenons are lowered 1 in. to clear them | p94 | rule |
| Housings | 1/2 in.: tenoned members entering a non-reference face are reduced to the perfect timber within, so the mortised member is housed; braces and girts going into a reference face are housed a true 1/2 in. as well, for symmetry | p95, p106 | rule |
| Barefaced tenons | a smaller timber entering a larger one on a non-reference face: one shoulder, the tenon 2 1/2 in. off the reference face (flush with the inside); where the timbers are equal (girt into a 4 x 5 door post) a 1 1/2 in. mortise 1 1/2 in. in, with a housing table each side | pp106-107 | rule |
| Girt height | reduced to 4 1/2 in. where it enters | p106 | rule |
| Core frame | 12 x 16 ft, three bents, eastern white pine, 12 in 12 pitch | pp81-86 | example |
| Sizes | sills 8 x 8, posts 7 x 7, plates and ties 7 x 8, joists 5 x 7, rafters 5 x 5, girts and door posts 4 x 5, collars and braces 3 x 5 | p88 | example |
| Heights | floor (sill top) to plate top 9 ft 4 in.; tie top 7 ft 10 in.; 10 1/2 in. between tie and plate; girts at 3 ft (bents) and 3 ft 4 1/2 in. (long walls) | pp85-86, p116 | example |
| Lengths | long sills 16 ft; short sills 10 ft 9 in. shoulder to shoulder; posts 8 ft 8 1/2 in.; plates 18 ft with 1 ft overhangs; bent girts 10 ft 11 in.; wall girts 7 ft 2 1/2 in.; door girts 3 ft 4 in. | p89, p90, p94, p105, p117 | example |
| Door | door posts in the south bent, 4 ft 3 in. from the outside to the door opening | p84, p105 | example |
| Joists | 32 in. on centre, first and last space from the outside of the frame; drop-in pockets 4 1/2 in. deep, their backs 5 in. from the sill's outside face; joist ends reduced to 4 1/2 in., straight 4 in. past the sill, then back to full depth over 10 to 12 in., cut 1/8 in. short | pp89-93 | example, rule |
| Centre joist | a housed mortise and tenon tying the sills: housing back 7 1/2 in. in, 5 in. tenon, 1 in. vertical pin | pp89-91 | example |
| Braces | "30-inch": legs of 30 in. to the long point, measured on the perfect timber within; long point to long point 42 7/16 in.; one pin each end | p95, p108 | rule |
| Wedged half dovetail | tie reduced to 7 1/2 in.; diminished housing from nothing at the top to 1 in. at the bottom; dovetail bottom from 6 in. under the top at the housing to 7 1/2 at the far face; tenon 1 1/2 in. thick, 1 1/2 off the reference face, through, cut 1/4 in. short; mortise top 2 1/2 in. over the tie top at the far face falling 3/4 in. in 8 inward; 1 in. pin 2 in. off the housing and 4 in. down, drawbored up and into the shoulder | pp97-104, pp115-116 | example |
| Wedge | six 12 in. hardwood wedges; 2 3/4 in. at the wide end in the timber list, 2 1/2 in. in the drawing; driven from outside, it stands a few inches out of the outside face and is cut off before siding; it exits on the inside, where the mortise top is bevelled 1/4 in. | p88, p103, p104 | example, rule |
| Collars | on the gable pairs only; laid out like braces: the control point 5 ft down the rafter top from the peak, squared in 4 1/2 in.; long point to long point 6 ft 6 1/2 in. | pp112-113 | example |
| Step lap seat | lap 2 in. and step 1 1/2 in. square to the roof; the rafter's top runs through the plate's outer arris; tail 2 in. thick, 1 ft 6 in. long; reduced over the plate, returning like the joists; no pin | pp118-122, pp124-125 | example |
| Peak | tongue and fork, tongue 1 1/2 in. thick, 1 1/2 off the reference face; pin 1 1/2 in. off each shoulder, drawbored | p123 | example |
| Rafter | 8 ft 5 13/16 in. from the peak to the plate's outer arris plus the tail: 9 ft 11 13/16 in. | p124 | example |
| Timber list | 12 pins of 1 in., 75 of 3/4 in.; 6 wedges | p88 | example |

## Chosen here

- **Sill tenon depth**: centred in the 8 in. sill (`SillTenonDrop` 0). The
  text says the sill tenons are lowered 1 in. only when the posts get
  4 in. pinned feet (p94), so with the standard 2 in. stubs they need not
  be; the book does not say where they sit otherwise. With 4 in. stubs
  (`StubTenon` 3.875 in., `SillTenonDrop` 1 in.) the centre post's foot
  tenon meets the centre joist's tenon in the long sill, and the conflict
  check reports it: that option needs its own layout.
- **Members are exact**: no reductions to the perfect timber within. Posts
  are therefore 104 in. shoulder to shoulder, not 104 1/2 (the book's
  includes the plate's reduction to 7 1/2 in.); every other length in the
  table above comes out as in the book (tested).
- **Returns drawn straight**: the joists' and rafters' return to full
  depth is a straight slope over 11 in. (the book curves it, pp92-93).
- **Wedge**: the timber list's 2 3/4 in. wide end, seated where its top
  meets the mortise top's line, trimmed flush with the outside face (the
  book cuts it off, p104); its narrow end lies on the tie's top 2.3 in.
  inside the post. The 1/4 in. bevel is not cut.
- **Drawbore direction** of the dovetail's pin: "up and into the shoulder"
  (p116) read as a diagonal offset of 1/8 in. along both, as the book
  allows for sloped members (p76).
- **Pin count**: the joints the text pins give 63 pins of 3/4 in. (post
  tops 6, braces 28, girts 14, door post tops 2, peaks 9, collars 4); the
  timber list says 75. The text does not account for the other 12 (spares
  or pins not described); not modelled.
- **Peak tongue**: on the west rafter of each pair, off the outside face
  for the gable pairs, the north face otherwise.

## Not built

Floor boards, the reductions and their shaving, the joists' and rafters'
curved returns, the open frame option's layout, the bevel at the wedge's
exit, the variations of ch. 7 (different spans, lofts, a shed roof).
