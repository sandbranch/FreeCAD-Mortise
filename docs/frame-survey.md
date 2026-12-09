# Frame survey of the timber framing shelf (2026-12-09)

First pass by a research subagent over the books in David's Library/Books/Architecture/Timber Frame. **Not yet checked by hand:** every page reference must be verified in the book before it is used in code or docs (the CLAUDE.md "verify first" rule).

# Survey: whole frame designs on the Timber Frame shelf (2026-12-09)

Shelf: `~/store/Nextcloud/Library/Books/Architecture/Timber Frame/`. Research
only, nothing in the repository was changed. Facts, dimensions and short
paraphrases only.

## How page numbers were established

Text came from `pdftotext -layout`, one form feed per PDF page, so PDF page
numbers are exact. The printed number was read off that page's running header
or footer, page by page. **p.N** = printed page, **PDF M** = page M of the file.

| Book | Mapping |
|---|---|
| Pech/Hollinsky, *Dachstühle* (Springer 2005) | drifts: PDF 62 = p.53, PDF 95 = p.90, PDF 120 = p.115; each page checked |
| Holzer, *Statische Beurteilung historischer Tragwerke 2: Holzkonstruktionen* (2015) | drifts 4 to 7: PDF 75 = p.69, PDF 128 = p.124, PDF 166 = p.162, PDF 224 = p.220 |
| Opderbecke, *Der Holzbau* ("Das Holzbau-Buch.pdf", 1909 reprint) | scan, no text layer; OCRed with tesseract (English model, umlauts lost). PDF 3 = p.33, PDF 33 = p.65 (footer "Opderbecke, Holzbau, 9"); the plates (Tafeln) at the end are unnumbered |
| Sato/Nakahara, *The Complete Japanese Joinery* | PDF = printed + 16 |
| Beemer, *Learn to Timber Frame* (2016) | PDF = printed + 1 |
| Elliott/Wallas, *The Timber Framing Book* (1977) | poor OCR text layer; PDF 99 = p.88, PDF 149 = p.138 (offset 11 there) |
| Sobon, *Historic American Timber Joinery* | PDF = printed + 3 |
| Sobon, *Hand Hewn* | PDF = printed + 1 |
| Sobon/Schroeder, *Timber Frame Construction* (EPUB) | the EPUB carries the print page markers (204); those are cited |
| Hodgson, *Light and Heavy Timber Framing Made Easy* (1909) | PDF = printed + 6 |
| Larsen, *Reciprocal Frame Architecture* (2008) | PDF = printed + 11 |
| Ruggieri et al., *Historical Earthquake-Resistant Timber Frames in the Mediterranean Area* (2015) | header numbers read per page (PDF 126 = p.122) |
| Benson, *Building the Timber Frame House* (EPUB) | no page markers; chapters cited |

## Books not usable for frame designs

- **Fachwerk und Rahmenwerk** (Walter Fries, 1953): plane truss and frame
  statics ("Fachwerk" as engineering truss). No half-timbering. Skip.
- **Heavy Timber Construction** (AWC): fire code minimums for mill
  construction (e.g. columns at least 8 in. nominal, beams 6 x 10; PDF 7).
  Steel connectors, no carpentry frame.
- **Architects Guide to San Juan Timberframes**: brochure; minimum 9 in 12 for
  its truss styles (p.15, thumbnails only); dimensioned CNC shop details
  (typical brace 2'-6" each way, 1/2" housing, 1" pegs, p.19). No whole frame.
- **Timber Framing for the Rest of Us** (Rob Roy): metal-fastened post and
  beam; a radial rafter roundhouse (16 radial 5 x 10 rafters). No joinery.
- **Zwerger, Wood and Wood Joints** (2011): history; kiwari principle named
  (column size governs spacing and height) but no numbers; Chinese chuandou
  and tailiang descriptive only (pp.268-273).
- **Rosberg, Vikingatidens byggande i Mälardalen** (2009): archaeology of
  skiftesverk (grooved posts with plank infill) and round-notched log houses:
  sills about 15 cm, posts about 20 cm diameter with grooves about 8 cm deep,
  houses about 4.5 x 7 m. Too fragmentary for a generator.
- Not read this round: Hayman *Timber-Framed Buildings* and Benson *The Timber
  Frame Home* (converted, not searched), Bartiromo, Sarkkinen, Rahn *Modern
  A-Frame*, *Creating a Timber Frame House*, Fox Maple, *Timber Frame Tips*.
  *Roundwood Timber Framing* (Law) was already used for crucks.

---

## Candidate frame types

Score: **A** = the book pins the geometry (dimensioned frame or explicit rules
for every member and joint); **B** = most sizes and rules given, some chosen;
**C** = typical values and drawings, many choices left; **D** = description.

### 1. German Sparrendach / Kehlbalkendach (rafter-couple roof with collar), with stehender and liegender Stuhl

**Sources.** Holzer pp.115-192 and the worked examples pp.162-166, 220;
Pech/Hollinsky pp.90-116; Opderbecke pp.60-65 (walls) and the Dachverbände
chapter (OCR, PDF 91 ff.).

**Frame and members.** Every rafter pair (Gespärre) stands on its own tie
(Zerrbalken / Bundtram) over the wall plate (Mauerlatte); collar
(Kehlbalken) between the rafters. Every few couples a Bindergespärre carries
a Stuhl underneath the collars:
- *stehender Stuhl*: vertical Stuhlsäulen on a sill (Schwelle) on the ties,
  a Rähm (purlin plate) along the building under the collars, Kopfbänder
  (braces) in both directions.
- *liegender Stuhl*: Stuhlsäulen leaning parallel to the rafters, standing on
  a pentagonal sill, carrying a pentagonal Rähm under the collar, a
  Spannriegel (straining beam) between the two Stuhlsäulen heads, Kopfbänder
  in the corners (Holzer p.186 ff.).
- Opderbecke (OCR, PDF 91): every third to fifth Gebinde, i.e. supports
  3.5 to 5 m apart, is a Binder; the others are Leergebinde.

**Dimensions and rules stated.**
- Holzer Bild 5.45 (p.163), *dimensioned drawing*: simple Kehlbalkendach,
  span 10.0 m (2.50 + 5.00 + 2.50), ridge 7.50 m (3.75 + 3.75, collar at
  half height), rafters and collar 16/16 cm, tie 24/36 cm. Text p.162: 10 m
  span, 7.50 m ridge, about 56 deg, typical of German medieval roofs from the
  13th century.
- Holzer Bild 5.51 (p.166), *dimensioned drawing*: Dachwerk mit stehendem
  Stuhl, same envelope; Stuhlsäulen 3.75 m high, collar at 3.75 m; post feet
  at 1.00 + 1.80 m from each end of the tie (4.40 m between posts);
  Kopfbänder 0.70 m along the collar and 1.05 m down the post; all members
  16/16 except the 24/36 tie.
- Holzer Bild 6.40 (p.220), *dimensioned drawing*: liegender Stuhl, same
  10 m / 7.50 m envelope; tie 24/36, Stuhlsäulen 20/30 (text p.220: Stuhl
  posts were usually strong timbers), others 16/16; Stuhl feet 0.50 m in
  from the rafter feet, Kopfbänder reach 2.00 m along the Spannriegel;
  Spannriegel 3.50 m above the tie, collar 0.25 m above it, apex 3.75 m above
  the collar.
- Gespärre spacing typically 2 to 3 Fuß, 60 to 100 cm, often 90 cm; Binder
  every third couple = 2.70 m (Holzer p.165, p.69). Pech: Sparrendach spacing
  about 80 cm (80 to 100 cm, p.90).
- Laps let in only 1 to 2 Zoll (2.4 to 5 cm) on the continuing timber;
  rafters halved to half thickness each at the ridge; laps always secured by
  one or more oak Holznägel, split, octagonal, 1 to 1.5 Zoll (2.4 to 3.6 cm)
  (Holzer pp.123-124); the historic mean closer to 2.4 cm (p.145).
- Zapfen about a third of the timber thickness, about 2 Zoll, almost always
  pegged (Holzer p.131); test tenons 2d thick with 2.4 cm pegs (p.150).
- liegender Stuhl: Spannriegel tenon slot leaves two cheeks each about a third
  of the Stuhlsäule thickness (p.189); Rähm has a vertical inner face about
  1 Zoll (2.4 cm) high for the cogged (verkämmt) collar (p.190); Stuhlsäulen
  often thickened at the head (p.188); Spannriegel housed with a Versatz
  (p.188).
- Pech: Sparrendach span 4 to 8 m, pitch from 35 deg, rafters 4 to 5 m
  (p.91); Kehlbalkendach for rafters over 4.5 m, house depth 8 to 12 m, pitch
  over 35 deg, collar between 1/2 and 2/3 of the attic height with at least
  2.20 m clear (pp.96-99); einfach stehender Stuhl for depth 8 to 10 m, pitch
  up to 35 deg, free rafter at most 4.5 m (p.106); liegender Stuhl for wider
  houses (p.103, pp.115-116); Bockpfettenstuhl up to 12.00 m (p.116);
  Hängewerk when the span exceeds 6 m (p.118).
- Pech Versatz (birdsmouth-like step) rule after ÖNORM B 4100-2 (pp.56-57):
  depth at most h/4 for angles up to 50 deg, h/6 from 60 deg, interpolated
  between; double Versatz steps at least 1.5 cm apart. Kopfband usually at
  45 deg, at least 45 deg (pp.87-88).

**Figures.** Holzer: dimensioned system drawings (above) plus exploded
undimensioned joint drawings (Bilder 6.2, 6.5). Pech: labelled undimensioned
sections and axonometrics. Opderbecke: proportional joint isometrics.

**Joints the library lacks.** Versatz (Stirnversatz, Fersenversatz) for
struts and Stuhl feet; Verkämmung (cogging) of a collar onto the Rähm (Cog
exists but for a tie over a plate; geometrically close); Blatt / Weißschwanz
(dovetail half lap) for Kopfband and collar to rafter; pentagonal sill and
Rähm sections (non-rectangular members: new to the Member model); rafter
foot on the tie (Anblattung or Zapfen with Versatz).

**Score: A.** Three fully dimensioned frames in one source with member sizes,
plus sourced spacing, peg and tenon rules. The only new member shape is the
pentagonal Rähm/Schwelle (could start rectangular).

### 2. German Fachwerk wall frame (half-timbered wall)

**Sources.** Opderbecke pp.60-65 (OCR, verified against rendered PDF 28-33
by headers); Opderbecke pp.34-38 (joints, rendered pages read).

**Frame.** Schwelle (sill; Grundschwelle on masonry, Saumschwelle on a joist
layer, cogged to it), Rahmholz/Rähm (head plate), Riegel (rails: Zwischen-,
Fenster-, Tür-, Brustriegel), Pfosten (Eck-, Zwischen-, Fenster-, Tür-,
Bundpfosten), Streben and Bänder, Andreaskreuze (crossed braces), Fuß- and
Kopfbänder (p.62-64). Posts tenoned into sill and Rähm (p.63). Corner posts
usually stronger and notched on the inside to stay flush (p.63). Sill
corners by an oblique lap or the hooked lap (Hakenblatt, "Schloß") (p.62,
Figs 38, 39). A strut between a rail and a post needs the rail let into the
posts with a Versatz (p.65).

**Dimensions.** Tenons (p.38, rendered page read): thickness usually a third
of the timber, width = its width, length a third to at most half of the
receiving timber, on average 6 to 8 cm, pegged about 2 cm behind the root.
Post spacing for the "English" close-studded style: Hauptpfosten 25 to 30 cm
wide every 2.0 to 2.5 m (OCR PDF 38, p.70). Lattenwand frames 6 to 8 by 10 to
14 cm with posts 1.80 to 2.0 m apart (p.61, a light partition). No general
storey height, Gefach size or Strebe angle rule found in the OCRed pages
(pages after PDF 103 were still being OCRed when this was written).

**Figures.** Undimensioned elevations (Figs 135-142) and plates; the joint
isometrics are dimensioned in fractions of h.

**Lacks.** Andreaskreuz half laps (cross lap exists; the angled lap needs the
crossing at any angle: HalfLap supports it), Hakenblatt sill corner,
Schwalbenschwanzblatt (dovetail lap) for Kopfband, Versatz.

**Score: C.** Clear member vocabulary and tenon rules, but no dimensioned
wall; layouts would be chosen. Good as a wall infill option on top of
frame 1.

### 3. American square-rule frames: Beemer's 12 x 16 ft core frame, the Sobon garden toolshed, the English barn and the cape

**Sources.** Beemer pp.78-140; Sobon/Schroeder *Timber Frame Construction*
pp.22-34, 99-127; Sobon *Hand Hewn* pp.220-222; Sobon *Historic American
Timber Joinery* pp.2-11; Elliott/Wallas pp.88, 138-143; Hodgson pp.187-190.

**Beemer core frame (pp.81-88), dimensioned drawings plus timber list.**
Three bents, 12 x 16 ft, eastern white pine, 12:12 pitch; 8 x 8 sills,
7 x 7 posts, 7 x 8 plates and tie beams, 5 x 7 joists at 32 in., 5 x 5
rafters, 4 x 5 girts, 3 x 5 collars and braces; section heights 9'-4",
7'-10" (tie top from the post's bottom shoulder, p.97), collar 1'-6";
timber list with 12 one-inch and 75 three-quarter-inch pins. Rules
(pp.78-80): mortise width about 1/4 of the timber, never over 1/3 (1.5 in.
for 5 to 8 in. timbers, 2 in. only from 8 in.); 2 in. relish at sill and
plate ends; tenons cut 1/8 in. short; post foot stub tenons 2 in. unpinned,
post tops 4 in., braces, girts and door posts 3 in.; pins 1.5 in. from the
shoulder, diameter half the tenon thickness, 1 in. for tenons over 5 in.;
brace housings 1/2 in. (p.97). Joints: drop-in joist pockets, wedged half
dovetail tie to post (pp.97-104, the "most complicated joint"), barefaced
tenons, step-lap rafter seat (2 in. lap, 1.5 in. step square to the pitch,
pp.118-122), tongue and fork rafter peak (p.123).

**Sobon toolshed (Timber Frame Construction pp.99-127), dimensioned text.**
12 x 16 ft, bents 8 ft apart (can go to 12 x 24 with one 12 ft bay; over
24 ft add a bent, p.99); width to about 14 ft without changing the joinery,
rafters to about 16 ft (p.100); crossbeam top to plate top at most 4 ft
(p.101). 8 x 8 sills and posts shouldered to 7 in.; sill corners blind M&T
2 x 5 x 5 in. one peg (p.118); joists 4 x 6 at 2 ft, reduced to 4 x 4 in
the sill pockets (p.119); post foot stub tenons 2 in.; crossbeam tenons
2 x 7 x 7 in. two pegs plus a 1 x 8 in. housing (p.120); ten 4 x 6 braces,
3 ft each way (hypotenuse 50.91 in.), tenons 2 in. thick 3 in. long, one
peg, 1 in. bearing housing (p.121); 4 x 6 rafters with a step-lapped seat
(reduced 2 x 4 tail through the plate; usable 7/12 to 15/12, best 12/12,
p.122), peak open M&T 1.5 x 6 x 6 in. (p.122); collars 1.5 in. tenons;
4 x 4 girts with 2 x 4 x 3 in. tenons (p.123); tenons 2 x 7 for 8 x 8
timbers, 2 x 5 into timber ends for relish (p.126); usual tenon 2 in. thick
2 in. from the face, or 1.5 / 1.5 (p.116); drawbore offset 1/8 in. or less
hardwood, 3/16 in. softwood for short tenons, 3/16 and 1/4 to 5/16 for
tenons with 6 in. or more past the peg, 3/8 in. for tenons over 18 in.
(p.129); 1 in. pegs most common (p.107).

**English barn.** 30 x 40 ft, three bays 10 / 14 / 16 ft (central threshing
floor 14 ft) (Timber Frame Construction p.22, p.33); plan ratio 3:4, 9/12
pitch (scribe rule "5/8"), and in about 90 % of the barns examined an
equilateral triangle from the outer sill corners reaches the peak (Hand Hewn
pp.220-222); 30 x 40 three-bay English barn with wedged dovetail through
tenons (Historic American Timber Joinery pp.4-5, p.11, undimensioned
isometrics). Pins: members up to 6 in. deep one pin, 7 to 10 in. two, over
10 in. three, 1.5 or 2 in. from the shoulder (HATJ p.3); scribe-rule housing
commonly 1 in. Braces usually 2 to 4 ft each way from the junction (TFC
p.24). Hodgson's 30 x 40 ft barn (pp.187-190): sills 12 x 12, posts 10 x 10,
plates 8 x 10, purlin plates 6 x 6, purlin posts 6 x 8, braces 4 x 4 on a 3 ft
run, rafters 2 x 6, third pitch, mortises 3 in., pins 1 to 1.5 in., two when
the tenon is 8 in. or wider.

**Cape.** 24 x 32 to 30 x 40 ft, 1.5 storeys, pitch under 12/12, bays e.g.
14-8-14 ft for a 24 x 36 (TFC p.22, p.31); Elliott/Wallas example 26 x 32
cape (pp.140-143): sills 8 x 8, posts, plates and girts 7 x 9, joists 4 x 8
at 2 ft, rafters 6 x 8 at 8 ft with 4 x 4 purlins at 4 ft, collar ties
4 x 8, braces 4 x 4 x 4 ft. Elliott/Wallas rules: tenon a third of the
timber, peg diameter a third of the tenon length, pitch under 6/12 not
traditional (p.88).

**Lacks.** Wedged half dovetail (tie to post), step-lap rafter seat, tongue
and fork (bridle) apex, joist pockets (drop-in, housed dovetail pockets),
barefaced tenon, sill corner blind M&T at the end of both timbers (relish),
summer beam with dovetail housing.

**Score: A** (Beemer frame and the toolshed: every member size, every joint
size, timber lists). **B** for the English barn (proportions and typical
sizes, drawings undimensioned). Imperial units throughout; a "US square
rule" tradition profile is well sourced.

### 4. Japanese wagoya house frame (jiku-gumi)

**Source.** Sato/Nakahara, *The Complete Japanese Joinery*, member chapter
pp.96-120, tsugite pp.174-183, roof framing pp.277-287.

**Frame.** dodai (sill) on the foundation, hashira (posts; toshi bashira
full height at corners and T junctions, kuda bashira one storey), nuki
(through rails wedged in post holes), do sashi, noki geta (eaves beam),
koya bari (log roof beams across), koya tsuka (roof struts) on the beams,
munagi (ridge) and moya (purlins), taruki (rafters), obiki and neda (floor).

**Dimensions (book's own figures).** dodai 4 x 4 in. for one storey, end
joints koshikake ari or kama tsugi (standard), okkake daisen or kanawa
tsugi (select); hiuchi dodai 3.5 in. square or 1/2 to 2/3 of the post
(p.101); toshi bashira naga hozo sashi with komisen pins (pp.102-103);
kuda bashira 4 x 4 in. (p.104); studs half the post (p.105); noki geta
width = dodai width, depth 1.2 to 1.6 x width (p.106); uchinori nuki 1.25 to
1.5 in. x 4 to 4.75 in., others about 1 x 2 to 3.5 in., wedged shitage kama
at the ends, nuki holes 1/4 to 1/2 in. larger plus wedges (pp.112-113);
koya bari logs at least 7 5/16 in. at the small end under clay tile, joined
by daimochi tsugi over a shiki bari, butt to tip (p.114), kabuto ari or
watari ago onto the noki geta (p.115); koya tsuka 4 x 4 in., muna tsuka 1/2
to 3/4 in. larger, tan hozo plus pin (pp.116-117); munagi 3.5 x 4.25 in.,
moya 3.5 x 3.5 in. 35 in. (3 shaku) apart along the slope (the OCR gives
the scarf position past the tsuka as "60 in.", not checked on the image);
taruki about 2 x 1.5 in. (p.119); obiki 3.5 in. square at 35 in. (p.120).
Wagoya versus Western truss (yogoya) above 20 ft span (p.113). Roof slope
as rise per 10 (e.g. 5/10), tsuka heights follow (pp.166-168). Tsugite
dimensioned for 120 mm stock (pp.174-183): kama tsugi lap 15 mm, lengths
120/150/180 mm (p.176); okkake daisen 15 mm (p.178); daimochi 30 mm
(p.182). Kiwari ratios are **not** given numerically anywhere read.

**Figures.** Partly dimensioned joint drawings; member chapter text with
sizes; roof framing sections partly dimensioned (p.281).

**Lacks.** Most: nuki with wedges, koshikake ari tsugi (dovetail scarf on a
seat), kama tsugi, okkake daisen, kanawa, watari ago, kabuto ari, naga hozo
with komisen, log (round) members for koya bari, daimochi tsugi.

**Score: B.** Member sizes and joints sourced; a new joint family of six or
more types needed before a whole frame works. Units are imperial
conversions of shaku/sun in this book.

### 5. Reciprocal frame roof

**Source.** Larsen pp.37-40.

**Frame.** n beams, each resting on the next, forming an inner polygon of
radius ri inside an outer support circle ro; rise H at the outer support,
h2 at the inner ring; equations 4.1-4.7 (pp.37-38, after Chilton and Choo
1992; garbled in the text layer, readable on the rendered page). Worked
example p.39: n = 5, ri/ro = 0.3, ro = 8 m, ri = 2.4 m, H = 2 m gives
h2 = 0.615 m. Beam depth about span/15 in the parametric table Fig 4.3
(p.40); slopes past 50 to 60 deg impractical; the upper beam is notched on
its underside where it rests (p.38).

**Lacks.** The RF notch (a seat cut on the underside, close to the existing
Trench/Birdsmouth tile); posts or a ring wall.

**Score: A for geometry** (fully parametric equations and a worked
example), low for traditional joinery content. Small, distinctive, a good
showcase of the parametric approach.

### 6. Dutch (New World) barn H-bent

**Sources.** Sobon HATJ pp.2, 6-7; Timber Frame Construction pp.33-34,
pp.171-175 (garage project).

**Frame.** Aisled: two rows of tall posts joined by an anchorbeam (the
H-bent), purlin plate along the post heads with long wind braces under it,
low side walls of studs on 4 to 5 ft centres, rafters (30 ft or longer,
often 8 in. square) resting on the purlin plate (TFC p.34). Anchorbeam up to
12 x 24 in., posts up to 12 x 16 (TFC p.33); spans up to about 30 ft;
anchorbeam tenons through the post extended about 1 ft and wedged, 2 ft
extra length (HATJ pp.6-7); Root barn 47 x 45 ft (HATJ p.6). The garage
project: 24 x 26 ft, bays 10 / 10 / 6 ft, 7 x 14 anchorbeams with
through-wedged M&Ts (TFC p.171).

**Lacks.** Extended through tenon with wedges (the tusk tenon is close; the
anchorbeam tenon has two wedges through the projection), rafters lying on
the purlin plate (birdsmouth exists).

**Score: B/C.** Typical sizes and a strong form, drawings undimensioned.

### 7. English hammer beam and truss family by span (Hodgson)

**Source.** Hodgson pp.251-256, 298-302.

**Rules.** Truss forms by span: couple to 11 ft, couple close to 14,
collar to 17, king post to 30, queen post to 46, queen and princess posts to
75 ft (pp.251-254); king truss timber thickness = span/5 in inches, tie
9 in. and principal 5 in. at 20 ft, plus 1 in. per 5 ft; queen truss
thickness span/8, 11 and 6 in. at 32 ft; tie camber 1/2 in. per 10 ft;
tie cogged to the plate; purlins cogged onto principals; scarfs between
supports; pitch 33 to 45 deg for tiles and slates. Hammer beam (pp.298-302):
wall 18 in. for a 33 ft span, trusses 10 to 12 ft apart; Westminster Hall
68 ft span, 12 bays averaging 19 ft 10 in., 52 deg pitch, collar at half the
rafter, hammer beams projecting more than a quarter of the span.

**Lacks.** Hammer beam and hammer post joints, curved arch ribs over
several members (curved braces exist), princess posts.

**Score: B** for the span-to-form and size rules (they could drive a
"choose truss by span" option for the existing roofs); **C/D** for the
hammer beam itself (descriptive, one historic example).

### 8. Mediterranean seismic frames (Pombalino gaiola, Borbone, dhajji)

**Source.** Ruggieri et al. pp.122-126 and chapter 4.

Pombalino gaiola: buildings 8 to 16 m long, about 10 m wide, up to five
storeys, the cage from the first floor up; St Andrew's crosses in every
panel; M&T, half laps and dovetails; sections 12 x 10, 12 x 15, 14 x 10,
15 x 13, 10 x 13, 10 x 10 cm, diagonals smaller; frontal wall 15 to 20 cm
(pp.122-123). Test frame 12 x 8 cm posts and beams, 10 x 7 diagonals, half
laps plus nails (p.126). Borbone test wall: head beam 13 x 14, posts and
base 12 x 12, horizontals 7 x 7 cm, 339 x 295 cm (chapter 4). Himis,
bagdadi, dhajji, Lefkas: descriptive.

**Lacks.** Little (half laps, M&T exist); needs nailed laps and a wall
infill generator. **Score: C.**

---

## Tradition-level proportion rules collected

| Tradition | Rule | Source |
|---|---|---|
| German (medieval to baroque) | Gespärre 60 to 100 cm, often 90 cm; Binder every third = 2.70 m | Holzer p.165, p.69 |
| German | Binder every 3rd to 5th Gebinde, 3.5 to 5 m | Opderbecke OCR PDF 91 |
| German | tenon a third of the timber, about 2 Zoll, almost always pegged | Holzer p.131 |
| German | tenon thickness 1/3, width = timber width, length 1/3 to 1/2 of the receiving timber (6 to 8 cm), peg 2 cm behind the root | Opderbecke p.38 |
| German | laps 1 to 2 Zoll (2.4 to 5 cm) into a continuing timber, halved at the ridge | Holzer p.124 |
| German | oak Holznägel 2.4 to 3.6 cm, octagonal, split; mean nearer 2.4 cm | Holzer p.124, p.145 |
| German/Austrian | Versatz depth at most h/4 (up to 50 deg) to h/6 (from 60 deg) | Pech pp.56-57 (ÖNORM B 4100-2) |
| German/Austrian | Kopfband at 45 deg or steeper | Pech pp.87-88 |
| German/Austrian | collar at 1/2 to 2/3 of attic height, 2.20 m clear | Pech pp.96-99 |
| US square rule | mortise 1/4 of the timber, never over 1/3 | Beemer p.78 |
| US square rule | pin 1.5 in. from the shoulder, diameter half the tenon thickness | Beemer pp.79-80 |
| US square rule | 2 in. relish at sill and plate ends; tenons 1/8 in. short | Beemer pp.78-79 |
| US square rule | tenon 2 in. thick 2 in. in from the face (or 1.5 / 1.5) | Sobon/Schroeder p.116 |
| US (historic) | 1, 2 or 3 pins by member depth (up to 6, 7 to 10, over 10 in.) | Sobon HATJ p.3 |
| US (historic) | drawbore 1/8 in. hardwood, 3/16 softwood; more for long tenons | Sobon/Schroeder p.129 |
| US (historic) | braces 2 to 4 ft each way | Sobon/Schroeder p.24 |
| US (Elliott/Wallas) | tenon 1/3 of timber; peg 1/3 of tenon length; tenon 1/2 the receiving timber | Elliott/Wallas PDF 44, 53, 72 (printed numbers not read on these pages) |
| English barn | 3:4 plan, 9/12 pitch, equilateral triangle sill corners to peak | Sobon *Hand Hewn* pp.220-222 |
| English (Hodgson) | truss form by span; king truss thickness span/5, queen span/8 | Hodgson pp.251-254 |
| Japanese | moya 3 shaku (35 in.) apart; noki geta depth 1.2 to 1.6 x width | Sato/Nakahara pp.118-119, p.106 |
| Japanese | tsugite laps 1/8 of 120 mm stock (15 mm) | Nakahara p.176 |

---

## Ranked shortlist: next generators

1. **German Kehlbalkendach with stehender / liegender Stuhl** (Holzer Bilder
   5.45, 5.51, 6.40, pp.163-220; Pech; Opderbecke). Three fully dimensioned
   10 m frames with sizes, sourced spacing, peg, tenon and lap rules: a
   "German" tradition profile comes almost free. New joints: Versatz,
   collar cogged onto the Rähm, dovetail lap for Kopfbänder.
2. **US square-rule frames: Beemer's 12 x 16 core frame and the Sobon
   toolshed, then the 30 x 40 English barn** (Beemer pp.78-140; Sobon/Schroeder
   pp.99-127; Hand Hewn pp.220-222). Every member and joint dimensioned, with
   timber lists to test the cut list against. New joints: wedged half
   dovetail, step-lap seat, tongue and fork apex, joist pockets.
3. **Reciprocal frame roof** (Larsen pp.37-40). Closed-form geometry with a
   worked example to test exactly; one new notch joint. Small and very
   parametric.
4. **Japanese wagoya house frame** (Sato/Nakahara pp.96-120, 174-183). Sizes
   sourced, but it needs a family of six or more new joints (nuki with wedges,
   koshikake ari, kama, okkake daisen, watari ago, naga hozo komisen) first.
5. **Dutch barn H-bent** (Sobon HATJ pp.2-7, Sobon/Schroeder pp.33-34,
   171-175), as a cheap extension: aisled bents with wedged through
   anchorbeam tenons, close to the tusk tenon. Hodgson's truss-by-span table
   (pp.251-254) could also become an auto-choice for the existing roofs.

Open checks: Opderbecke pages after PDF 103 (Dachverbände chapter) were
still being OCRed and were not read; the Japanese moya scarf "60 in." OCR
reading was not checked against the image.
