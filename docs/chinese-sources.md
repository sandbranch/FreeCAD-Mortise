# Sources: the Chinese hall frame (Song, Yingzao fashi)

Facts and dimensions only, paraphrased, with pages. Nothing is built from
these notes yet unless the code says so.

## Fu Xinian, *Traditional Chinese Architecture* (Princeton 2017)

Edited by Nancy S. Steinhardt, translated by Alexandra Harrer. David's
copy: `Library/Books/Architecture/Asian Architecture/Traditional Chinese
Architecture.pdf` (text layer; printed page numbers are in the running
heads).

| What | Book | Page |
|---|---|---|
| module | the cai (bracket-arm section) is 15 fen high and 10 fen wide; the full unit (zucai) with the zhi is 21 fen | Essay 5 (pp140-166), Essay 7 |
| cai grades | eight grades, one fen = 0.6, 0.55, 0.5, 0.48, 0.44, 0.4, 0.35, 0.3 cun (a cun a tenth of a chi); grades 1-3 large buildings, 4-6 middle, 7-8 small pavilions | p220 |
| bay widths | 250 fen for diantang with one intercolumnar bracket set; tingtang up to 300 fen (Table 7.3: 18 to 12 chi for grades 1 to 6) | pp212, 221 |
| bay depths | without intercolumnar bracketing 150 to 200 fen | p212 |
| chi | one Northern Song chi taken as 30.5 cm in Fu's comparison | p215 |
| member sizes in fen | Table 7.1: eaves column diameter 42-45 (36 for tingtang), height 250; architrave 30 x 20; top beam (pingliang) 30 x 20; chashou 21 x 7; tuojiao 15 x 5; cap block 32 x 32 x 20 (ear 8, waist 4, base 8) | pp212-213 |
| building types | diantang (palatial, three layers: column network, bracket layer, roof frame), tingtang (residential hall, lower rank), yuwu (ordinary building, usually no bracket sets), doujian tingxie (pointed pavilion) | pp253-254 |
| tingtang frameworks | eighteen frameworks named by the depth in rafters (10, 8, 6, 4) and the number of columns; the beams named by the rafter spans they cover; frameworks with the same rafter count interchange along one building | pp259-262, Fig 9.4 |
| column patterns | none, one (central or beside a two-rafter beam), two, three or four interior columns; deep halls (8, 10 rafters) take three or more | pp260-261 |

## Jiren Feng, *Chinese Architecture and Metaphor* (Hong Kong UP / Hawai'i 2012)

David's copy: `Library/Books/Architecture/Asian Architecture/Chinese
Architecture and Metaphor.pdf`. Background on the Yingzao fashi (YZFS)
and the Kaogongji roof rule (thatch a third of the width high, tiles a
quarter; pp36-37); the YZFS juzhe method sets the ridge first, then breaks
the line for the other purlins (p37, p64).

## Li Jie, *Yingzao fashi* (1103), juan 5

Public domain. Read on Chinese Wikisource, 營造法式/第五卷
(https://zh.wikisource.org/wiki/營造法式/第五卷, oldid 2633376), sections
舉折 (juzhe) and 用椽之製 (rafters). Translated here; the original wording
is on that page.

| What | Rule |
|---|---|
| raise (舉屋) | measured from the back of the eaves purlin to the back of the ridge purlin, from the distance between the centres of the front and rear eaves purlins (buildings without projecting brackets: the eaves columns' centres) |
| palace halls (殿閣樓臺) | the rise is a third of that distance |
| tiled halls (廳堂, cylinder tiles) | a quarter, and then 8 fen added per chi of that quarter (so x 1.08) |
| tiled halls with flat tiles, corridor buildings with cylinder tiles | 5 fen per chi added (x 1.05) |
| corridor buildings with flat tiles | 3 fen per chi added (x 1.03) |
| two-rafter buildings | nothing added |
| lean-to aisles (副階, 纏腰) | half |
| break (折屋) | the purlin under the ridge is set one tenth of the rise below the straight line from the ridge purlin's back to the eaves purlin's back; each further purlin below the straight line from the purlin just set to the eaves purlin, by half the previous drop (example: rise 2 zhang: 2 chi, 1 chi, 5 cun, 2.5 cun) |
| rafters (用椽之製) | the horizontal distance per bay between purlins not more than 6 chi |
| beams (造樑之製) | in cai (15 fen) and zhi (6 fen); a hall's beams of four or five rafters not more than 2 cai 1 zhi (36 fen), three rafters 2 cai (30 fen); a one-rafter beam (劄牽) not bracketed out not more than 1 cai 1 zhi (21 fen); thickness two thirds of the height; moon beams (月樑) of a hall open to the roof: two and three rafters 42 fen, four 50, five 55, six or more 60, the top beam (平樑) 35 or 42, the one-rafter beam 35 |
| purlins (槫) | palace halls 1 cai 1 zhi or double the cai; halls the cai plus 3 fen up to 1 zhi (18 to 21 fen); other buildings the cai plus 1 to 2 fen; their length follows the bay |
| short posts (蜀柱) | palace halls 1.5 cai across, other buildings by the beam; height by the roof |
| chashou (叉手) | palace halls 1 cai 1 zhi wide, others the cai or 2 to 3 fen more, a third as thick; set slanting along the top beam on both sides of the short post |
| tuojiao (托腳) | from each beam end slanting inwards to the purlin above, as wide as the cai |
| columns (柱) | palace halls 2 cai 2 zhi to 3 cai across, halls 2 cai 1 zhi (36 fen), other buildings 1 cai 1 zhi to 2 cai; interior columns of a hall get their length from the roof; corner rise (生起) 2 cun for three bays up to 1.2 chi for thirteen; inward lean (側腳) 1 fen per chi on the front, 0.8 on the sides |
| rafters (椽) | palace halls 9 to 10 fen across, halls 7 to 8, others 6 to 7; eaves projection from the eaves purlin: a 3 cun rafter 3.5 chi, a 5 cun one 4 to 4.5 chi; flying rafters 6 cun per chi of eaves beyond |

The cai is 15 fen high and the zhi 6 fen (Fu: the cai 15 x 10 fen, the
full unit with the zhi 21 fen).

## What the generator takes from these, and what is chosen

`freecad/mortise/chinese_hall.py` (Song hall, piece 34):

- From the sources: the eighteen frameworks (Fu Fig 9.4, column positions
  read off the figure and its captions), the grade (fifth, 0.44 cun),
  bay 300 fen, column height 250 and size 36, beams 21 / 30 / 36 by span
  and two thirds thick, purlins 21, rafters 8, architraves 30 x 20, the
  juzhe rise and breaks, rafters not more than 6 chi apart, the eaves
  projection (interpolated for an 8 fen rafter: 82 fen).
- Chosen: the rafter step (125 fen = 1678 mm), the beam overhang past the
  purlin (20 fen), the purlin seat (4 fen), the short post size (20 fen),
  every tenon length, the rafter spacing (30 fen) and housing (1.5 fen),
  rafters of neighbouring steps beside each other, the gable overhang
  (60 fen); the eaves beams of all frameworks keep the eaves purlins level
  (the eaves column under a shallower beam is longer).
- Not built: bracket sets, chashou and tuojiao, corner rise and lean,
  round sections, flying rafters, hipped roofs, moon beams.
