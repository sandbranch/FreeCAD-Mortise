# Japanese joinery and frames: sources, joints and dimensions

Research for the Japanese tradition, the kama tsugi and okkake daisen
tsugi splices (`joints/japanese.py`) and the wagoya frame generator
(2026-12-10), written from the books before the code. As for TRADA in
CLAUDE.md, only facts, rules and dimensions are taken, paraphrased with
page numbers; no text passages or figures are copied into the repository.

Kinds, as in the other source tables: **rule** = a rule a source states;
**typical** = a usual value it gives; **example** = read off one worked
example or figure; **description** = shown or named, no numbers;
**chosen** = no source gives it, decided here.

## Sources read

| Short | Source | What was read |
|---|---|---|
| Nakahara | Hideo Sato and Yasua Nakahara, *The Complete Japanese Joinery*, Hartley & Marks, translated by Koichi Paul Nii; the joinery part is Nakahara's *Japanese Joinery* (David's copy; PDF page = printed page + 16) | p174 (where splices go), p176 (kama tsugi, figure measured), pp178-180 (okkake daisen tsugi and its pins, figures measured), p199 (figure scale: drawn for 120 mm timber, the carpenter's square width 15 mm as the unit), p201 (watari ago), p202 (pin offset, shingaeri), p231 (splices of the keta), p247 (kogaeri rafter housings), pp281-285 (kyoro gumi and ori oki gumi roof framing, ridge joints), p298 (hip rafter example drawn at slope 4.5/10) |
| Engel | Heino Engel, *Measure and Construction of the Japanese House* (Tuttle; David's epub has no printed page numbers, so figures are cited) | Fig 24 (section: purlins and struts at half ken spacing), Fig 31 (framing systems per span), Fig 33 (member sizes as fractions of the column), the text on nuki, spans and hanging posts |

Figures were rendered at 300 dpi and measured against their own 120 mm
scale; the books' figures carry few numbers, so most proportions below
are read off the drawing (kind example) unless the text gives them.

## Facts used

| Topic | What the source gives | Where | Kind |
|---|---|---|---|
| Figure scale | joint figures drawn for 120 mm timber; a quarter of the width stands for 30 mm, an eighth for 15 mm (the width of the carpenter's square, sashigane) | Nakahara p199 | rule |
| Kama tsugi | gooseneck splice: neck 30 wide, the head flaring 7.5 each side to 45 then narrowing back to 30 at the tip; neck and head each half the gooseneck length, 150 in all | Nakahara p176 | example |
| Kama tsugi seat | the lap at mid depth with a 15 mm seat (koshikake) under the female | Nakahara p176 | example |
| Kama tsugi lean | the head's back face leans one tenth of the cut-out depth, so the joint draws tight as it is driven down | Nakahara p176 | rule |
| Okkake daisen tsugi | length 3 to 3.5 times the width; two parallel sloping faces with a step in the middle; a 15 mm tongue at each tip; the male slid in from the top | Nakahara p178 | rule, example |
| Okkake step | measured about 19 mm on the 120 figure; width / 8 chosen to match the eighth unit | Nakahara p178 | example |
| Okkake step lean | the step leans 1/20 to 1/10 of the depth | Nakahara p178 | rule |
| Splice pins | two square pins (sen) through the width at a quarter of the length from each end, one eighth of the width square | Nakahara pp179-180 | example |
| Pin offset | the pin hole in the inner piece offset about 3 mm so driving the pin draws the joint (as a drawbore) | Nakahara p202 | rule |
| Splice place | splices cantilevered just past a post (uchidashi tsugi), only as far out as clears the post's mortise and tenon | Nakahara p174 | rule |
| Sill splices | mudsill (dodai) end joints by grade: kanawa tsugi for the best work, koshikake kama tsugi for medium, koshikake ari tsugi for low | Nakahara p231 | rule |
| Splice direction | butt and tip of the tree: the divorce joint (wakare tsugi, two tips meeting) is avoided, above all in ridges | Nakahara p174 | rule |
| Watari ago | a cross beam laid over the keta, both notched (cogged) so they lock | Nakahara p201 | description |
| Rafter housing | rafters (taruki) housed into the beam (kogaeri) | Nakahara p247 | description |
| Kyoro gumi | the koya beam laid across the eaves beam, joined by a dovetailed watari ago; struts (koya tsuka) on it carry purlins (moya) and ridge (munagi); the eaves beam grooved to fit the rafters (taruki bori) | Nakahara p281 (figure) | description |
| Ori oki gumi | the koya beam on the column head (stacked tenon), the eaves (noki) beam on the koya beam's end, joined by watari ago | Nakahara p283 (figure) | description |
| Ridge | ogami awase (the common way): the rafter pair meeting over the ridge, its top bevelled to the slope; taruki bori and mento kaki for exposed work | Nakahara p285 (figure) | description |
| Rafter slope | worked example at 4.5 sun rise per shaku of run (about 24 deg) | Nakahara p298 | example |
| Column | 4 sun, 121 mm square | Engel Fig 33 | typical |
| Koya-zuka strut | 0.8 of the column, 97 mm | Engel Fig 33 | typical |
| Grid | 1 ken = 1818 mm (inaka-ma) | Engel | rule |
| Nuki | wall ties through the posts about 600 mm (2 ft) apart | Engel | typical |
| Spans | free spans up to 2.5 to 3 ken; a hanging post when posts stand more than 1.5 ken apart | Engel | typical |
| Floor | raised about 750 mm | Engel | typical |
| Roof section | purlins and struts at half ken spacing | Engel Fig 24 | example |

## Chosen here

For the wagoya generator (`wagoya.py`; every value in its parameter sheet
says whether it is sourced or chosen):

- ori oki gumi rather than kyoro gumi: the keta on the hari ends keeps the
  rafters clear of the hari without cutting the hari ends down;
- sizes of sills, hari, keta, purlins, ridge and rafters, the column
  height, the eaves and gable overhangs, the rafter spacing (a quarter
  ken) and housing depth, the watari ago depth, the longest piece of
  stock: none is given in the sources read;
- kama tsugi in keta and purlins (it fits between two rafter housings;
  p231 names it for sills), okkake daisen tsugi in the ridge;
- column tenons 30 x 90, unpegged; the stacked tenon through the hari
  into the keta (p283) is not modelled; the ridge's bevelled top (p285)
  is not cut, the rafters rest on its top edges.

For the joints:

- The Japanese tradition's tenon: min(30 mm, a third of the width),
  read off the 120 mm figures (p199); pins drawn round as 15 mm pegs for
  the mortise and tenon (the books' pins are square; the splices use real
  square pins, `core.SquarePin`).
- Okkake step width / 8 (measured about 19 on the figure).
- Every frame size the books do not give (see the generator's sheet).
