# Sources: roof form and truss sizes by span (Hodgson)

Used by `freecad/mortise/hodgson.py` and the box frame's roof choice
"By span (Hodgson)". Facts and dimensions only, paraphrased, with printed
page numbers.

Fred T. Hodgson, *Light and Heavy Timber
Framing Made Easy*, Frederick J. Drake & Co., Chicago 1909. PDF page =
printed page + 6. Pages 251-256 were read in the text layer (the
numbers used here came through the OCR intact; the 1/2 in. camber reads
"I/2 iii." there and was not checked on the page image).

## What the source gives (the "general rules" of timber roof framing)

| Rule | What | Page | Used |
|---|---|---|---|
| 4 | pitches: tiles and slates 33 to 45 deg | p251 | no (the frame's pitch is a parameter) |
| 8 | forms by span: couple to 11 ft, couple close to 14, collar to 17, king post to 30, queen post to 46, queen and princess posts to 75 ft | p252 | yes |
| 9 | trusses of sound dry white or red pine; joints stub-tenoned and square to the shoulders; tie beam cambered 1/2 in. in 10 ft; wrought-iron straps and bolts; no spikes except for cleats | p252 | stub tenons yes; camber, straps and bolts no |
| 10 | tie beams supported every 15 ft | p252 | no |
| 11 | struts as nearly as possible under the purlins | p252 | the generator already does |
| 13 | king post truss thickness = span / 5 in. (span in ft); tie 9 in., principal 5 in. deep at 20 ft, 1 in. more each per further 5 ft; king post and struts square | pp252-253 | yes |
| 14 | queen post truss thickness = span / 8 in., odd parts up for tiles, down for slates; tie 11 in., principal 6 in. at 32 ft, 1 in. more each per 5 ft; queens and struts square | p253 | yes |
| 15 | tie beams cogged to the wall plates | p253 | the generator already does |
| 16 | purlins cogged or notched onto the principals, not framed between them | p253 | the purlins are trenched into the principals (a notch) |
| 18 | scarfs in tie beams between supports | pp253-254 | no scarfed ties |
| 20, 25 | wind braces of timber between the purlins, or iron rods | pp254-255 | timber wind braces, unpegged in this mode |
| 27 | queen posts generally a third of the span from the wall when the roof has no rooms | p255 | yes |
| 29-32 | compression parts no longer than twenty times their least dimension; supports on the principal at most 8 ft apart, on the tie at most 15 ft; so a king post suits 30 ft, a queen post about 45 ft | p256 | no (stated, not checked) |

## Chosen readings

- "Span" is the box frame's `Span` (post centres).
- "1 in. per additional 5 ft" is applied in proportion; spans under 20 ft
  (king) take the same rate downwards.
- The king and queen posts' size across the span is the principal's
  width, so "square" makes both the truss thickness.
- Couple, couple close and collar roofs all become the generator's coupled
  rafter roof, which always has collars.
- Stub tenons a third of the timber they enter deep (no depth given);
  clearance and everything else from the joint's tradition (TRADA).
- The queen posts' place is found by bisection on the pure layout: the
  generator stands each queen post under the principal's purlin point, so
  `PurlinLevel` is set to put the posts a third of the span in.
- Hodgson's sizes are written into the sheet when the frame is made: a
  later `Span` edit moves the frame but does not re-size the trusses.

## Not built

Queen and princess posts (46 to 75 ft), compound roofs, the tie beam's
camber, iron straps, bolts and king bolts, rule 29's slenderness check.
