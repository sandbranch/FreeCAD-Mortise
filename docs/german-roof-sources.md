# German collar beam roofs: sources, joints and dimensions

Research for the `german_roofs.py` generator (2026-12-10), written from
the books before the code. As for TRADA in CLAUDE.md, only facts, rules
and dimensions are taken, paraphrased with page numbers; no text passages
or figures are copied into the repository.

Kinds, as in the TRADA and cruck tables: **rule** = a rule a source
states; **typical** = a usual value it gives; **example** = read off one
worked example or figure; **description** = shown or named, no numbers;
**chosen** = no source gives it, decided here.

## Sources read

| Short | Source | What was read |
|---|---|---|
| Holzer | Stefan M. Holzer, *Statische Beurteilung historischer Tragwerke*, Band 2: *Holzkonstruktionen*, Ernst & Sohn 2015, ISBN 978-3-433-03058-5 (David's copy; printed page = PDF page - 4) | pp123-124 (laps, pegs), p131 (tenons, rafter foot), p134 and p140 (head braces), p145 (peg diameters), pp162-166 (worked example, Bild 5.45 and 5.51, rendered and looked at), pp186-189 and p200 (liegender Stuhl: canonical form, foot, head, economy forms), pp190-191 and p196 (liegender Stuhl details), p220 (Bild 6.40, rendered at 500 dpi) |
| Opderbecke | Opderbecke, *Der Holzbau* (scan "Das Holzbau-Buch.pdf"; the signature marks read "Opderbecke, Holzbau"; the scan has no title page, so edition and year are not confirmed) | p45 (cogs, Figs 66-69, rendered and OCRed with the German model) |

## Facts used

| Topic | What the source gives | Where | Kind |
|---|---|---|---|
| Rafter roof | rafter couples, each pair on its own tie beam (Zerrbalken), joined by a collar (Kehlbalken); no ridge or purlins | Holzer pp162-166 | description |
| Worked example | 10 m span, 7.50 m high (about 56 deg), couples 0.90 m apart, every timber 16/16 except the ties 24/36 | Holzer p162 | example |
| Collar | at half the height; 5.00 m between the rafter axes | Holzer p163, Bild 5.45 | example |
| Binder | every third couple a Binder, 2.70 m | Holzer p165 | example |
| Couples between Binders | two to four empty couples between Binders, three very common; couples about 3 Fuss (90 cm) apart | Holzer p191 | typical |
| Standing Stuhl | two upright posts 2.80 m in from each end, on a sill (Schwelle) on the ties, carrying a plate (Rähm) under the collars, tenoned into both | Holzer p166, Bild 5.51 | example |
| Steigstreben | parallel to the rafters, from the tie 1.00 m in from the end to the collar 0.70 m inside the post, lapped over the post (crossing it 1.05 m under the collar), lapped at both ends | Holzer p166, Bild 5.51 | example |
| Head braces | long head braces between plate and post brace the roof lengthwise | Holzer p140 | description |
| Collar on the plate | cogged (verkämmt); the plate's inner face about an inch high | Holzer p190 | description |
| Cog depth | housings 2 to 3 cm deep, the comb fitting them exactly; cross, end and corner joints | Opderbecke p45 | typical |
| Laps | the oldest roofs lap rafter feet to the tie and the rafters together at the apex (Bild 5.10, 5.12); the housing in a continuing timber only one or two inches deep | Holzer pp123-124 | description |
| Pegs | octagonal oak, 1 to 1.5 in. (2.4 to 3.6 cm, p124); 1 to 1.25 in. (2.4 to about 3 cm), most nearer 2.4 cm, thinner ones hardly found, in every lap (p145) | Holzer p124, p145 | typical |
| No draw | the peg is driven into a round hole a little smaller than itself and stays tight by that pressure, also as the oak dries | Holzer p124 | description |
| Tenon | about a third of the member's thickness, so about two inches (5 cm); almost always pegged | Holzer p131 | rule |
| Rafter foot | until the 19th century a plain tenon without Versatz in the tie, its end square to the tie's grain; the mortise close to the tie end, often with little timber beyond it; the peg often near the tie's top edge, often but not always there | Holzer p131 | description |
| Head brace joints | tenoned with a Versatz at both ends, often two pegs at the more acute end | Holzer pp190-191 | description |
| Lying Stuhl, worked example | the same 10 m by 7.50 m roof filled with a lying Stuhl: ties 24/36, Stuhl posts 20/30 (strong timbers were usual), the rest 16/16; a Spannriegel between the post heads, the collar 0.25 m above it so the two do not touch; the collar fixed on the Stuhl by its cog on the plate | Holzer p220, Bild 6.40 | example |
| Lying Stuhl, canonical form | posts on a pentagonal sill, the plate pentagonal too, so the post bears square against both; their backs follow the roof slope for the wind bracing lapped on from outside | Holzer p186 | description |
| Lying Stuhl foot | almost always two parallel wall plates per side, the tie between them and the sill, cogged to both; the post's straight tenon deep into the sill's sloping top, not pegged; the Binder rafter often lies directly on the post's back, sometimes with an air gap, with no planned connection | Holzer p187 | description |
| Lying Stuhl head | the Spannriegel's tenon lies in a vertical slot through the post head, leaving two pieces each about a third of the post thick, with a Versatz below; usually pegged | Holzer p189 | description |
| Economy forms | later lying Stuhls without the Spannriegel or without the pentagonal sill | Holzer p200 | description |
| Lying Stuhl, figure | post from the tie 0.50 m in from the end; its system line to 2.50 m in at 3.50 m; head braces from about 2.6 m up the post to the Spannriegel about 4.0 m from the end (read off the figure rendered at 500 dpi against its own dimension chain, about +-0.05 m) | Holzer p220, Bild 6.40 | example |

## The Holzer tradition

`traditions.HOLZER`, "Historic German roofs (Holzer)": tenon thickness a
third of the member (p131, sourced), pegs 24 mm (p145, sourced) also in
laps, no drawbore (p124, sourced), cog preferred for a tie lap (p190).
Every other value is inherited from TRADA and reported as inherited
(`traditions.HOLZER.status(key)`). Every joint of a collar roof records
this tradition.

## What is built (`german_roofs.collar_roof`)

Per couple: tie beam (24/36), two rafters tenoned into its top (blind,
one 24 mm peg, no draw), halved together at the apex and pegged, a
collar lapped (Anblattung) and pegged to both. With `wallplates` each tie
is cogged onto a wall plate (Mauerlatte) under each rafter foot. With a
standing Stuhl, every `couples`-th couple is a Binder: two posts tenoned
into a sill and a plate (both cogged to every tie and collar they cross),
Steigstreben lapped onto the tie, over the post and onto the collar, and
head braces (BraceTenon, one peg each end) from each post to the plate,
inwards only at the gables.

The Binder's timbers share one face, the Bundseite (+x): the tie, wider
than the rest, is set back so its +x face is flush with the rafters', and
each Steigstrebe keeps its +x half where it laps, so tie, post and collar
are housed from that face. The lap's normal follows the strut's
direction, so the mirrored side needs the opposite `LapFlip`; the tests
check every housing opens onto the Bundseite.

With a lying Stuhl (`stuhl="Lying"`, Bild 6.40) each Binder has two posts
(20/30) lying parallel to the rafters, `LyingGap` (20 mm) of air under the
Binder rafter (p187), tenoned into the tie top without a peg (p187) and
with a short turned tenon up into the plate, which lies on their heads;
the collars of every couple are cogged onto the plates. A level
Spannriegel runs between the posts under the plate, its tenon a third of
its thickness through a slot in each post and pegged (p189), the collar
clear above it (p220), and head braces (BraceTenon) run from each post to
the Spannriegel. No sill: the economy form without the pentagonal sill
(p200), the posts standing on the tie.

Refused up front, with a message: a Stuhl plate that would not lie under
the collar clear of the rafters, a Steigstrebe that does not cross its
post, or one that would reach the collar past the middle; a lying post that would
run into the rafter above it, a lying Stuhl plate that would run into the
rafters, a Spannriegel whose tenon would reach above the post's head, and
lying Stuhl head braces that would meet past the middle.

## Chosen (no source)

| Value | Why |
|---|---|
| TieOverhang 400 | the tie past the rafter axis's foot point; Holzer says the mortise is often close to the tie end but gives no length |
| Wall plates 160 x 160 under the rafter foot | Bild 5.10 shows tie and wall plate, no size |
| CogDepth 25 | the middle of Opderbecke's 2 to 3 cm |
| Head brace drop and reach 500 | long enough to brace, short enough that the foot stays clear of the Steigstrebe's housing in the post (checked by the conflict checks) |
| Head brace tenon into the post 0.45 x the post, 5 mm clearance | two braces enter an inner post from opposite faces; the TRADA default met in the middle and a shorter tenon left too little relish for a 24 mm peg |
| Rafter foot peg 36 / sin(pitch) along the tenon | keeps one 24 mm diameter of timber to the oblique mortise face |
| One peg per lap | Holzer: laps always pegged, no count |
| LyingGap 20 | Holzer: the rafter often lies directly on the post, sometimes with an air gap (p187). Bild 6.40's system line (0.50 m in at the tie, steeper than the rafters) would put a 30 deep post into the rafter (at 3.50 m the line is 139 mm square to the rafter axis against 230 mm for the two half-depths), so the figure is read as a structural model and the post lies parallel to the rafter at this gap |
| Lying post into the plate: tenon 60 thick, 60 long, no peg, turned along the plate | the 300 deep post meets the plate's underside over about 360 mm, more than the 160 plate is wide; a turned tenon fits, and across the plate the sloping tenon drifts 34 mm over its length, so the tradition's third (67) would break out. Too short for a 24 mm peg's relish; the collars cogged on top hold the plate down |
| Plate centred on the post axis 30 above its underside | so that tenon lies inside the plate |
| SpannriegelDrop 100 (top below the plate's underside) | Holzer keeps the Spannriegel clear of the collar; the post's end is square to its axis, so at the inner face the post stops (depth / 2) cos(pitch) = 83 mm under the plate, and the Spannriegel must enter below that (88 at least, refused otherwise) |
| KneeBraceFoot 2400, KneeBraceHead 4000 | read off Bild 6.40 (about 2.6 and 4.0 m), the foot a little lower with the lower Spannriegel |
| Spannriegel and head braces 16/16 | Bild 6.40: the rest 16/16 |
| Longitudinal overhang 300 | wall plates, sill and plate past the end couples |

## Known limits

- Lying Stuhl: plate and sill are rectangular, not pentagonal (p186), so
  the plate sits on the post's level head over a short tenon and the posts
  stand on the tie (the economy form, p200); one wall plate per side, not
  two (p187); no Versatz under the Spannriegel (p189); no lengthwise
  bracing of the lying Stuhl (wind bracing, head braces along the
  building).
- No Versatz on the head braces (p190-191), no second peg at the acute
  end.
- No eaves pieces (Aufschiebling), no wind bracing under the rafters
  (Holzer p135: a standing Stuhl braces the roof lengthwise, so these
  become unnecessary).
- Longitudinal timbers are single pieces; no scarf yet.
- Equal thicknesses are assumed for rafters, collars, posts and struts
  (Holzer's 16/16); a strut thicker than the post would grip the post
  from both sides.
- Opderbecke's cog width (half the timber's width, p45) is not applied:
  which timber's width the figure means was not settled; the Cog joint
  keeps the inherited auto width.
