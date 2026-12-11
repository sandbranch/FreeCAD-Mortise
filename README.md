# Mortise: timber framing joinery for FreeCAD

A FreeCAD workbench for timber frames joined with mortise and tenon, built
so the joints stay parametric: move, rotate or resize a timber and every
joint on it follows, with no broken dependency graph.

![A small frame: two posts, a girt tenoned into both, a blind-tenoned tie](docs/images/mortise_frame_iso.png)

**Status: step 4 of 4 under way** (see `CLAUDE.md` for the pathway):
straight rectangular timbers and a joint library: mortise and tenon
(through, blind, housed, with drawbored pegs), tusk tenon (wedged through
tenon), half laps (cross, end and tee lap), the splayed scarf, and from
step 3 the angled brace tenon, halved scarfs (face-halved and bladed,
edge-halved with bridled abutments, plain), the bridle scarf, the notched
lap, the tie beam to wall plate cog and lapped dovetail, the jowl post
and the English tying joint (jowl post, plate and tie beam), and from
step 4 braces at compound angles (housed and tenoned, e.g. a corner brace
skewed in plan or a wind brace into an upright purlin) and curved braces
(an arched axis, or an arched soffit as in TRADA Fig 5.28). Joint
proportions come from a
swappable **tradition**; the first real one is UK green oak practice after
TRADA's *Green oak in construction* (2007). Tested on FreeCAD 1.1.4
(Flatpak); a GitHub Actions workflow runs the same suites on the official
1.1.4 AppImage.

| Tusk tenon | Drawbored pegs |
|---|---|
| ![Tusk tenon, assembled and exploded](docs/images/joint_tusk_tenon.png) | ![Mortise and tenon with two drawbored pegs](docs/images/joint_drawbore_pegs.png) |
| **Cross lap** | **End lap** |
| ![Cross lap](docs/images/joint_cross_lap.png) | ![End lap](docs/images/joint_end_lap.png) |
| **Splayed scarf, four pegs** | **Brace tenon, section (TRADA Fig 5.23)** |
| ![Splayed scarf](docs/images/joint_scarf.png) | ![Brace tenon cut through the tenon: end parallel to the post face, acute-side edge square, two pegs](docs/images/joint_brace_tenon.png) |
| **Face-halved and bladed scarf** | **Edge-halved scarf, bridled abutments** |
| ![Face-halved and bladed scarf with four pegs](docs/images/joint_face_halved_scarf.png) | ![Edge-halved scarf with bridled abutments and three pegs](docs/images/joint_edge_halved_scarf.png) |
| **TRADA test joint (Fig AIII.1), section** | **Bridle scarf (TRADA Fig 5.29a)** |
| ![200 post, 150 x 100 beam, 38 mm full-depth tenon 89 long, one 19 mm peg](docs/images/joint_trada_aiii1.png) | ![Bridle scarf: tongue and fork, splayed abutments, two staggered pegs; assembled above, apart below](docs/images/joint_bridle_scarf.png) |
| **Kama tsugi (Nakahara p176)** | **Okkake daisen tsugi (Nakahara p178)** |
| ![Gooseneck splice: assembled, and the male lifted out of the female's housing and seat](docs/images/joint_kama_tsugi.png) | ![Okkake splice: assembled, then the two halves apart showing the sloping faces, the step and the tip tongues, and the two square pins](docs/images/joint_okkake_daisen.png) |
| **Drop-in joist pocket (Beemer pp89-93)** | **Step lap rafter seat, side (Beemer pp118-122)** |
| ![Joist lifted out of the sill: the pocket open at the top, the joist end reduced and returning to full depth](docs/images/joint_drop_in_pocket_apart.png) | ![Rafter on the plate seen along the plate: the top through the plate's outer edge, the seat reduced, the tail thinned](docs/images/joint_step_lap.png) |
| **Cog: tie beam over a wall plate (Fig 5.27b)** | **Lapped dovetail (Fig 5.27a)** |
| ![Cog: assembled, the plate housed around the cog, the tie turned over to show the slot](docs/images/joint_cog.png) | ![Lapped dovetail: assembled, the plate's dovetail housing widening outwards, the tie turned over](docs/images/joint_lapped_dovetail.png) |
| **English tying joint (p116, Fig 5.31)** | **Exploded: jowl post, plate, tie** |
| ![Jowl post under a wall plate and a tie beam cogged over it](docs/images/joint_english_tying.png) | ![Jowl post with a tenon into the plate and a taller one from the jowl into the tie; plate with the cog housing; tie above](docs/images/joint_english_tying_exploded.png) |
| **From below: tie and plate undersides** | **Notched lap, brace on a post face (Fig 5.24)** |
| ![Tie underside with the cog slot and the mortise, plate underside with the post tenon mortise](docs/images/joint_english_tying_below.png) | ![Brace let into the post face, end cut parallel to the post, shoulder square to it, one peg](docs/images/joint_notched_lap.png) |
| **Compound brace, skewed in plan, housed** | **Wind brace into an upright purlin** |
| ![Brace skewed in plan, housed 15 mm, its tenon cheeks square to the post face, two pegs; apart below](docs/images/joint_compound_brace.png) | ![Wind brace in a 40 deg roof plane tenoned into the vertical face of a purlin, one peg](docs/images/joint_compound_wind_brace.png) |
| **Box frame generator, one bay** | **Two bays, curved braces** |
| ![One bay box frame: four jowl posts on sills, wall plates, two tie beams, opposing wall braces and tie braces](docs/images/frame_box_1bay.png) | ![Two bay box frame with curved braces](docs/images/frame_box_2bay_curved.png) |
| **Principal trusses, trenched purlins, ridge, common rafters** | **The same without the common rafters: wind braces between principals and purlins** |
| ![Two bay frame with a principal truss on each tie beam, purlins on the principals' backs, a ridge, common rafters between the trusses](docs/images/frame_principal_trusses.png) | ![Trusses with collars, purlins scarfed near the middle truss, ridge, thin wind braces in the slope from each principal to the purlin](docs/images/frame_trusses_purlins.png) |
| **King post trusses, curved wind braces** | **Queen post trusses** |
| ![Two bay frame with king post trusses: king posts from tie to ridge, struts to the principals, purlins, curved wind braces](docs/images/frame_king_trusses.png) | ![Two bay frame with queen post trusses: two queen posts per tie, straining beams, struts, purlins over the queen posts](docs/images/frame_queen_trusses.png) |
| **One truss seen along the building** | **Purlin trenched into a principal, wind braces** |
| ![Section: principals tenoned into the tie top, collar, purlins sitting in the principals' backs, ridge on the apex, wind braces edge on](docs/images/roof_truss_section.png) | ![Close up from below: the principal's back housed for the purlin, wind braces from the principal's side to the purlin's lower face](docs/images/roof_trench_windbrace.png) |
| **Two bays, coupled rafter roof, scarfed plates and sills** | **Plate scarf beside the tying joint, rafters on the plate** |
| ![Two bay frame with common rafter pairs and collars between the tie beams; bridle scarfs in the plates and sills near the middle posts](docs/images/frame_2bay_roof.png) | ![Close up from inside: tie over the post head, the plate's bridle scarf with its pegs just past the tie, a wall brace, rafters birdsmouthed over the plate](docs/images/frame_scarf_birdsmouth.png) |
| **Shop drawing (TechDraw page) of a girt** | **Shop drawing of a jowl post** |
| ![TechDraw page: the four reference sides and both ends of a girt, start end at left in each, overall 1978, running dimensions from the start end to the tenon shoulders and peg holes, title block at the bottom right](docs/images/shop_girt_techdraw.png) | ![Jowl post page at 1:20: two faces with running dimensions to the foot and head tenons, plate notch and brace mortises, in staircase rows](docs/images/shop_post_techdraw.png) |
| **Shop drawing of a curved brace** | **Shop drawing of a tie beam** |
| ![Curved brace page: tenons at both ends, peg holes, running dimensions](docs/images/shop_curved_brace_techdraw.png) | ![Tie beam page: cog slots, jowl tenon mortises, brace mortises, running dimensions](docs/images/shop_tie_techdraw.png) |
| **Cruck frame, two bays, crossed apex, curved wind braces** | **One cruck truss seen along the building** |
| ![Two bay cruck frame: three pairs of elbowed blades, tie beams with the wall plates on their ends, collars, purlins, ridge, common rafters, curved wind braces](docs/images/frame_cruck_2bay.png) | ![Cruck truss: two elbowed blades crossing at the apex with the ridge in the fork, a collar and a tie beam half lapped and pegged across them, wall plates on the tie's ends, purlins in the blades' backs](docs/images/cruck_truss_crossed.png) |
| **Crossed apex: blades halved, ridge seated in the fork** | **Tie beam half lapped across a blade, two staggered pegs, plate cogged on the tie end** |
| ![Close up of the crossed apex from above: the blades halved over each other and pegged, the ridge housed in the fork, the collar laps below](docs/images/cruck_apex_crossed.png) | ![Tie beam lapped across the blade foot with two pegs off one line, the wall plate notched over the tie's end](docs/images/cruck_tie_lap.png) |
| **Saddle apex** | **Yoke apex, plates on spurs (open truss)** |
| ![Cruck truss with the blades tenoned up into a level saddle and the ridge housed on it](docs/images/cruck_truss_saddle.png) | ![Cruck truss with a yoke lapped across both blades below their tips, the ridge between the tips on the yoke, wall plates on spurs tenoned into the blades](docs/images/cruck_truss_yoke.png) |
| **Butted apex with an apex tie and a diagonal ridge** | **Base cruck: blades into a high tie, principals above** |
| ![Cruck truss with the blades butting on the centre plane, an apex tie lapped across both, a diagonal ridge in the tips](docs/images/cruck_truss_butted.png) | ![Base cruck: the blades end tenoned under a high tie beam, principal rafters above on their line, crossed at the apex, plates on spurs](docs/images/cruck_truss_base.png) |
| **Purlin over three cruck blades, curved wind braces** | **Blade foot tenoned and pegged into its sill** |
| ![Purlin across three blades seen from inside, let into their backs, curved wind braces from each blade to the purlin, a bridle scarf past the middle truss](docs/images/cruck_purlin_windbraces.png) | ![A leaning cruck blade foot standing on a sill beam, one peg through the sill's side](docs/images/cruck_sill_foot.png) |
| **The same foot lifted: the mortise along the sill, the tenon's peg hole** | **Open truss with curved arch braces** |
| ![The blade foot lifted off the sill: a thin tenon along the sill with its peg hole, the slot in the sill top and the peg hole in its side](docs/images/cruck_sill_foot_apart.png) | ![Cruck truss on spurs with two curved arch braces from the blades' foot legs to the collar's centre, making a pointed arch](docs/images/cruck_truss_arch.png) |
| **Two bay arch-braced cruck frame (rafters hidden)** | |
| ![Two bay cruck frame with arch braces in every truss, plates on spurs, sills, purlins, ridge, curved wind braces](docs/images/frame_cruck_arch.png) | |
| **Arched brace (Fig 5.19)** | **Arched soffit, three pegs at the tie (Fig 5.28)** |
| ![Curved brace between a post and a tie beam, brace tenons at both ends](docs/images/brace_arched.png) | ![Straight brace with its soffit cut to an arc, two pegs at the post, three at the tie](docs/images/brace_arched_soffit.png) |

## Install

Clone (or symlink) this repository into your FreeCAD user `Mod` directory
(in FreeCAD's Python console, `App.getUserAppDataDir()` shows where that
lives) and restart FreeCAD. The workbench is called **Mortise**.

## Use

- **New timber**: select a line or edge (a Part line, a sketch with one
  line, an edge of anything), or two vertices, then run the command. With
  nothing selected, use *Pick start* / *Pick end* in the task panel and
  click in the 3D view (snaps to vertices and edge ends). Set name, width,
  height and roll; the timber previews live. OK makes one undo step.
- **Joint**: select two timbers (any order). The workbench works out how
  they meet and offers only the joint types that fit:

  | The timbers meet | Joint types offered |
  |---|---|
  | end of one against the side of the other | mortise and tenon, tusk tenon, tee lap, brace tenon (picked first when the end comes in more than 10 deg off square), cog and lapped dovetail (a tie end lying over a plate), notched lap, wedged half dovetail, step lap rafter seat, drop-in joist pocket |
  | crossing, both run on past each other | cross lap, cog, lapped dovetail (a crossing at different heights gets the cog on TRADA), step lap rafter seat |
  | corner, both ends meet at an angle | end lap, tongue and fork |
  | collinear, end to end | splayed scarf, halved scarf, bridle scarf, kama tsugi, okkake daisen tsugi (the tradition picks the default: TRADA the halved scarf, Japanese the kama tsugi) |
  | parallel, side by side | none |

  The command's pick always builds for the selection (else it takes the
  next fitting type). The task panel shows the topology, a type list, the
  type's parameters and a live preview; *Swap* exchanges the two timbers,
  and choosing a type that needs them the other way round swaps them. Double-click a
  joint in the tree to edit it again (the type can be changed there too).
- **Mortise and tenon**: shortcut for a mortise and tenon with the
  selection order deciding the roles: **the tenon timber first**, then the
  one that receives the mortise.
- **English tying joint**: select a jowl post, a wall plate and a tie beam
  (any order; the post is the one whose end meets the other two, the tie
  the higher of those). Makes three ordinary joints in one undo step: a
  blind tenon from the post up into the plate, turned to run along it,
  with the post notched around the plate so only its jowl stands beside
  it; a blind tenon from the jowl up into the tie with one drawbored peg;
  and the cog of the tie over the plate (switch that joint to the lapped
  dovetail, half dovetail as on p116, if wanted).
- **Joint tradition...**: the tradition new joints in this document
  start with (saved in the file); optionally switch every existing joint.
- **Repair joint links**: normally never needed (see below).

Joint parameters (0 = auto):

| Parameter | Meaning | Auto: TRADA green oak | Auto: Placeholder (step 2) |
|---|---|---|---|
| Tradition | where every auto value comes from | | |
| Through | through tenon, else blind | (explicit, default through) | |
| Thickness | tenon size across the tenon timber's width | 38 mm, at most half the width | width / 3 |
| TenonWidth | tenon size across the tenon timber's height | full depth | height x 2/3 |
| TenonLength | blind tenon length along its axis | 89 mm, at most 2/3 of the room | 2/3 of the depth behind the shoulder |
| TenonFace | centred, or set from the +y / -y face | 38 mm from that face | centred |
| ThicknessOffset, WidthOffset | shift of the tenon from the timber's centre line | 0 | 0 |
| ShoulderDepth | housing: the whole section is let in this deep | 0 (explicit) | 0 |
| MortiseClearance | blind mortise this much deeper than the tenon | 12.5 mm | 0 |

Pegs on a mortise and tenon: `Pegs` (count, 0 = none), `PegDiameter`
(TRADA 19 mm; placeholder half the tenon thickness), `PegDistance` from
the mortise face (TRADA 1.5 x diameter, so one diameter of timber between
hole and face; placeholder 2.5 x diameter), `DrawboreOffset` (TRADA 3 mm,
placeholder 1/8 in.: the hole in the tenon is bored that much nearer the
shoulder so the peg pulls the joint tight) and `PlainPinned` (no
drawbore). The peg is drawn straight, so it overlaps the tenon by the
drawbore: that is the bend a real peg takes.

Tusk tenon: the tenon goes through and stands out by `TuskProjection`
(auto 2.5 x thickness); a wedge hole through the projecting part
(`WedgeThrough` thickness or width, `WedgeHoleWidth`, `WedgeHoleLength`,
`WedgeSlope` 1 in 12, `WedgeDraw` 1/16 in. inside the far face) holds a
tapered wedge, which is drawn as the joint's own shape. `Pegs` adds pins
through the mortise member as in a mortise and tenon (the Dutch barn
anchorbeam: two pins and a wedge, HATJ Fig 14).

Half lap: `LapDepth` (auto: half the depth the two timbers share) and
`LapFlip`. Each timber must have a face square to the plane of both axes;
different depths and any crossing angle work.

Splayed scarf: `ScarfLength` (auto 4 x depth), `ButtDepth` (auto 1 1/2 in.,
at most a quarter of the depth), `ScarfOffset`, `ScarfPlane` (splay seen
on the side or the top), `ScarfFlip`, and `Pegs` / `PegDiameter` through
the splay. Both timbers need the same section.

Brace tenon: the brace must lie in the plane of the frame (its axis and
the post's), with one face in that plane. The tenon keeps the brace's full
depth, its end is cut parallel to the post face and its edge on the acute
side square to the face (TRADA Fig 5.23); `TenonDepth` (normal to the
face, auto as a blind tenon), `Thickness`, `ThicknessOffset`,
`MortiseClearance` and pegs as above, set `PegDistance` from the face and
spread along it.

Compound brace (`CompoundBrace`): any brace end against a face, also out
of the plane square to that face (a corner brace skewed in plan, a wind
brace in a roof plane into an upright purlin). The tenon's cheeks are cut
square to the face, `Thickness` apart, its edges follow the brace or are
cut square to the face, whichever keeps them inside the shoulder (TRADA
Fig 5.23's acute-side rule applied to each edge); `ShoulderDepth` houses
the whole brace section that deep by the same rule. So every section of
the joint lies inside the one above it and the brace goes in square to the
face. In the plane of the frame it builds exactly the brace tenon. Pegs
run square into the receiving timber's side, drawbored. The Joint command
offers it when the brace tenon cannot be made.

Curved braces: a Member's `Curve` is Straight, Arched axis (grown curved
stock: the section follows a circular arc from Start to End bowing
`Rise` towards `CurveFace`) or Arched soffit (a straight timber whose
`CurveFace` is cut to an arc `Rise` deep at mid length, as the collar brace
of TRADA Fig 5.28). `StraightEnds` (auto the section size) stays straight
at each end; joints on an arched brace are laid out along that end's
tangent, so every end joint type works on it. Draw the brace from face to
face; a shoulder landing on the curve itself is refused with advice. A
curved member takes joints at its ends only.

**Frames are built from parts, not picked from a catalogue.** A generated
frame is a Frame object: a grid of bent lines across the building, a
bent on each line (a box frame bent, a cruck truss, a Dutch barn
H-bent), runs along the building (sills, plates, purlins, ridge), infill
between the lines (wall braces, studs, wind braces) and a roof, kept as
a recipe. **Mortise > Edit frame** (or a double click on the frame)
changes it after it is made: the number of bays, the bent on each line
and its own options (closed trusses at the gables, open arch-braced ones
in the hall), which parts the frame has, the roof, and one joint
tradition for the whole frame. Apply rebuilds the frame in place in one
undo step: timbers that stay keep their objects (and any joints you added
to them), unchanged joints keep your edits. Each frame stands where four
cells of its sheet put it (`FrameX`, `FrameY`, `FrameZ`, `FrameAngle`), so
several frames share a document.

Parts work across families: they are written against the frame's
**datums** (wall plates, sills, purlins, ridge, the roof plane, the
ground), not against one building. The box frame bent stands on a line of
a cruck frame as well as a box frame: under the cruck frame's plates,
and with principal rafters whose backs lie on the cruck roof plane, so the
purlins sit in its trenches as in the blades. That is the timber-framed
gable of a cruck house (Alcock p97, end wall code T) or, the other way
round, tie-beam trusses between cruck gables (Alcock p73). Edit frame
offers every part that fits the frame (the **parts library**).
**Mortise > New frame** starts from the **example library** (box frames,
cruck houses and halls, the two mixed cruck houses, a Dutch barn); an
example is only a recipe, changed like any frame once made. So far the box
frame, the cruck frame, the Dutch barn and the A-frame are built from
parts; the other generators follow.

The **A-frame** (examples "A-frame cabin" and "A-frame with a ridge
beam") is the first style written as parts from the start: couples of
rafters that are wall and roof at once, an equilateral triangle 16 ft on
every side (Lantz, *Everyone's Cabin in the Woods*, USDA Forest Service
2010, p49, plan 29L), 7 ft apart. The rafter feet are tenoned and pegged
into a floor tie, which is cogged over a sill under each row of feet. A
collar at loft height is half lapped to both rafters (Mulfinger, *Back to
the Cabin* p89: the midspan ties carry the loft). The apex is a bridle,
or the rafters are halved past each other with a seated ridge. Purlins
are trenched into the rafters' backs, clear of the collar laps. Edit
frame sets the apex, the purlin count and, per line, whether a couple has
a collar. Sizes are chosen; see `docs/aframe-sources.md`.

| **A-frame cabin, three bays** | **A couple: floor tie, collar, bridle apex** |
|---|---|
| ![Four A-frame couples on floor ties over two sills, collars at loft height, two purlins a side](docs/images/frame_aframe.png) | ![Section through a couple: rafters meeting in a bridle, a collar half lapped at mid height, purlins in the rafters' backs, the floor tie on two sills](docs/images/frame_aframe_couple.png) |
| **With a halved apex and a ridge** | **The foot taken apart** |
| ![The A-frame with rafters crossing at the apex and a ridge seated in the crossing, three purlins a side](docs/images/frame_aframe_ridge_couple.png) | ![A rafter foot lifted off its floor tie, showing the tenon and peg hole; the tie lifted off the sill, showing the cog](docs/images/aframe_foot_apart.png) | Design and what comes next: `docs/frame-system.md`.

| **A cruck hall and a box frame cross wing, two Frames in one document** | **Open inner truss (spurs, arch braces) and closed gable truss of the same hall** |
|---|---|
| ![A three bay cruck hall with curved wind braces and common rafters, and a two bay box frame wing turned at right angles beside its east end](docs/images/frame_system_hall_wing.png) | ![Section through an inner truss of the hall: blades on spurs carrying the plates, curved arch braces from the blades to the collar](docs/images/frame_system_open_truss.png) ![Section through the gable truss: a tie beam lapped across the blades with the plates on its ends](docs/images/frame_system_closed_truss.png) |
| **A cruck house with timber-framed gables (box frame bents in a cruck frame)** | **The gable: jowl posts, tie beam, principal rafters carrying the cruck roof's purlins and ridge** |
| ![A two bay cruck house whose end lines are box frame bents with principal rafters, cruck trusses between](docs/images/frame_system_box_gables.png) | ![Section through the gable: jowl posts under the plates, tie beam with curved tie braces, principal rafters crossing at the ridge, purlins trenched into their backs](docs/images/frame_system_box_gable_truss.png) |

Box frame (**Mortise > Box frame...**, or `features.make_box_frame(doc,
bays, braces, sills, values, roof=...)`): a UK green oak box frame in one undo step:
jowl posts (jowl facing in), wall plates, a tie beam over each pair of
posts joined by the English tying joint (post tenoned into the plate, tie
cogged over it, jowl tenoned into the tie), opposing wall braces in each
bay and a tie brace from each post, straight, curved or none, and posts
tenoned into sills. Every Member coordinate and size and the brace tenon
depth are expressions in a parameter spreadsheet (`FrameParams`: bay
length, span, post height, sections, tie drop and overhang, jowl, brace
drops, reaches, rise and straight ends, sills), so editing a cell moves
the frame and every joint follows. Plates and sills longer than
`MaxPieceLength` (6 m: TRADA says 6-7 m oak is easily obtained) are made
of pieces joined by bridle scarfs, each just past a post: clear of the
tying joint and short of the wall brace's head tenon when there is room
(low bending near a brace support), else just past that tenon. With
`roof="Coupled rafters"` (Roof in the panel) the frame gets common rafter
pairs between the tie beams, at most `RafterSpacing` apart, birdsmouthed
over the plates (new joint type **Birdsmouth**: the notch is exactly where
the rafter passes through the plate, warned past a third of the rafter
depth), halved together at the apex and coupled by a collar lapped to
both; pitch, rafter and collar sections, collar level, birdsmouth depth
and eaves overhang are sheet cells. With `roof="Principal trusses"` each
tie beam carries a principal truss instead (TRADA p46: principal trusses
with purlins spanning between them; p78: the purlin on the principal's
back, common rafters over it; p116: trenched purlins and wind braces): two
principal rafters tenoned and pegged into the tie's top, halved at the
apex, a pegged collar; along each slope a purlin, faces square to the
slope, let into the principals' backs (new joint type **Trench**, trenched
housing: the housed member loses exactly the crossing member's volume,
depth reported, warned past half the member); a ridge seated `RidgeSeat`
into the principals' halved apex; common rafters between the trusses lying
on the purlins, birdsmouthed over plate and ridge and halved at the apex;
wind braces in the slope between each principal and purlin, as thick as the
trench (compound brace tenons at both ends), curved stock bowing into the
corner when the frame has curved braces (p116). `roof="King post
trusses"` (TRADA Fig 5.35, joints Fig 5.37a) puts a king post on each tie,
from the tie to the ridge top, with a long double-pegged tenon into the
tie, the principals tenoned into its sides, the ridge in a slot in its
head and struts from its foot to the principals under the purlins;
`roof="Queen post trusses"` (Fig 5.36) two queen posts under the purlins,
tenoned into the tie and the principals, a straining beam between them and
struts out to the principals. Purlins and ridge are scarfed
like the plates. Principal, purlin and ridge sizes, purlin level and
trench, wind brace reach and drop are sheet cells; every value is chosen
(the book gives none). Where scarfs go and how many rafters a bay gets are
decided when the frame is made.

Cruck frame (**Mortise > Cruck frame...**, or `features.make_cruck_frame(doc,
bays, cruck, apex, plates, braces, roof, values, sills=True, arch="None")`), sources and every
dimension's basis in `docs/cruck-sources.md` (Alcock, *Cruck Construction*,
CBA 1981, with F. W. B. Charles on the carpentry; Law, Sobon, Ryan, TRADA):
pairs of cruck blades, each a new **cruck blade** member (Member `Curve` =
"Cruck blade": a straight foot leg, a circular bend of `BendRadius` at the
`Elbow` point, a straight head leg), the two blades of a truss mirror
halves carrying one `Tree` mark. `cruck`: Full (blades from the ground),
Raised (feet on a wall) or Base (blades tenoned up into a high tie beam,
principal rafters above on the line of the blades' head legs). `apex`:
Crossed (blades half lapped and pegged where they cross, the ridge seated
in the fork), Saddle (blades tenoned up into a level saddle, the ridge
housed on it), Yoke (a yoke lapped across both blades, the ridge between
the tips on the yoke) or Butted (blades cut on the centre plane, new joint
type **Butt**, an apex tie lapped across both, a diagonal ridge in the
tips). The tie beam and collar are half lapped across the blades and
pegged (the half lap now takes `Pegs`, spread along the diagonal of the
crossing); `plates`: on the tie beam's ends (cogged) or on spurs tenoned
into the blades (an open truss, no tie). Purlins are trenched into the
blades' backs, wind braces (straight, curved or none) run between blades
and purlins, common rafters lie on the purlins, birdsmouthed over plates
and ridge. With `sills` (the default) each row of blade feet stands on a
sill beam and is tenoned and pegged into it (Charles in Alcock p26:
trusses reared onto sill-beams, the feet level and tenoned against
spreading). Blades taper from `BladeDepth` at the foot to
`BladeHeadDepth` along the head leg, narrowing through the bend (Sobon,
*Hand Hewn* p70: tapered blades). `arch` (Curved or Straight) adds arch braces to an open truss
(plates on spurs): from each blade's foot leg to the collar near its
centre, two pegged brace tenons each end (Charles p26: "the perfect open
arched-truss"). Plates, purlins, ridge and sills are bridle scarfed just past a truss
when longer than `MaxPieceLength`. Joints sit on a blade's straight legs:
one reaching onto the bend is refused with advice. Every position and size
is a cell of the frame's parameter spreadsheet. The frame's joints record
the TRADA tradition its sizes were checked with. Known limit: a saddle or
yoke apex still needs a fairly deep ridge (about 440 and 740 mm).

German collar beam roof (**Mortise > Collar roof (Kehlbalkendach)...**, or
`features.make_german_roof(doc, bays, stuhl, couples, wallplates,
headbraces, values)`), sources and every dimension's basis in
`docs/german-roof-sources.md` (Holzer 2015, the worked example of pp162-166;
Opderbecke, *Der Holzbau*): rafter couples 0.90 m apart, each pair tenoned
into its own tie beam (24/36), halved and pegged at the apex, with a collar
lapped and pegged at half the height; the ties cogged onto wall plates.
With `stuhl="Standing"` (the default) every `couples`-th couple is a Binder
with a standing Stuhl (Bild 5.51): two posts tenoned into a sill and a
plate, both cogged to every tie and collar they cross, Steigstreben
parallel to the rafters lapped onto the tie, over the post and onto the
collar, from the Binder's common face (Bundseite), and head braces from
the posts to the plate. With `stuhl="Lying"` (Holzer Bild 6.40, pp186-189)
the Binder has instead two 20/30 posts lying just under its rafters
(`LyingGap`), tenoned into the tie and carrying the plate on their heads, a
Spannriegel between them under the plate (its tenon through a slot in
each post, pegged) and head braces from the posts to the Spannriegel; the
floor stays free of posts. Every joint records the Holzer tradition. Not
yet: pentagonal sill and plate of the canonical lying Stuhl, its wind
bracing, scarfs in the longitudinal timbers, the Versatz on the head
braces.

| **Collar roof with a standing Stuhl, two bays** | **The Binder seen along the building (cf. Holzer Bild 5.51)** |
|---|---|
| ![Two bay German collar roof: seven rafter couples on their tie beams with collars, two Stuhl walls of posts, sill and plate under the collars, Steigstreben and head braces in the Binders](docs/images/roof_german_stuhl.png) | ![Binder: rafters on the tie, collar at half height, two posts on a sill carrying the plate under the collar, Steigstreben parallel to the rafters lapped over the posts, wall plates under the tie](docs/images/roof_german_binder.png) |
| **The Stuhl lengthwise** | **Steigstrebe pulled off its post along the building** |
| ![Stuhl wall: three posts on a sill, the plate on top, head braces from the posts to the plate, collars cogged onto the plate, ties cogged under the sill](docs/images/roof_german_stuhl_long.png) | ![The Steigstrebe moved off the Binder: halved where it crosses the post, the housings in post, tie and collar open on the common face](docs/images/roof_german_strut_lap_apart.png) |
| **Lying Stuhl, two bays** | **A lying Stuhl Binder (cf. Holzer Bild 6.40)** |
| ![Two bay collar roof with a lying Stuhl: in every third couple two posts lie under the rafters, plates on their heads under the collars, Spannriegel and head braces between them](docs/images/roof_german_lying.png) | ![Lying Stuhl Binder: posts parallel to and just under the rafters from the tie to the plate, a level Spannriegel between them under the plate, head braces from the posts to it, the collar above](docs/images/roof_german_lying_binder.png) |

Japanese wagoya (**Mortise > Wagoya (Japanese frame)...**, or
`features.make_wagoya(doc, bays, values)`): a small gabled house frame on
the ken grid (`BayLength` 1818 mm, 1 ken; `Span` 2 ken), sources in
`docs/japanese-sources.md` (Nakahara's joinery, Engel's *Measure and
Construction of the Japanese House*), framed by ori oki gumi (Nakahara
p283): 121 mm columns (4 sun, Engel) tenoned into the groundsills (end
lapped at the corners) carry the cross beams (hari) directly; the eaves
beams (keta) lie on the hari ends, cogged on (watari ago); koya-zuka
struts (0.8 of the column) on the hari carry purlins at half ken spacing
and the ridge; rafters lie on keta and purlins in housings cut into them
(taruki bori, p281) and meet in pairs over the ridge (ogami awase, p285;
the ridge's top is not bevelled). The slope is in sun per shaku
(`RoofSlope` 4.5, p298's example). Sills, keta and purlins longer than
`MaxPieceLength` are spliced with kama tsugi just past a column line, the
ridge with okkake daisen tsugi (uchidashi tsugi, p174). Every joint
records the Japanese tradition. Not yet: nuki, roof bracing, the stacked
tenon through the hari into the keta, hipped roofs, floors and verandas.

| **Wagoya, three bays** | **A column line seen along the building** |
|---|---|
| ![Three bay wagoya: groundsills, columns, hari across with the keta on their ends, koya-zuka carrying purlins and ridge, rafters over them](docs/images/frame_wagoya.png) | ![Section: sill, two columns, the hari on them, the keta on its ends, koya-zuka standing on the hari under the purlins and the ridge, a rafter pair over them](docs/images/wagoya_section.png) |
| **Keta on a hari end, kama tsugi past it** | **The same apart: watari ago cog and the gooseneck** |
| ![Keta cogged onto the hari end above the column, rafters housed into the keta, the keta's kama tsugi just past the hari](docs/images/wagoya_keta_hari.png) | ![The keta piece lifted: the cog standing up on the hari, the slot across the keta underside, the gooseneck splice](docs/images/wagoya_keta_hari_apart.png) |

Song hall (**Mortise > Song hall (Chinese frame)...**, or
`features.make_chinese_hall(doc, bays, framework, end_framework, values)`):
a Chinese tingtang hall after the Song building manual *Yingzao fashi*
(Li Jie, 1103, juan 5, read on Chinese Wikisource) and Fu Xinian,
*Traditional Chinese Architecture* (Princeton 2017), sources and what is
chosen in `docs/chinese-sources.md`. Every size is in fen, multiplied by
`Fen` (mm per fen: the grade of cai, fifth grade 13.42 mm), so one cell
scales the hall. The transverse frames follow one of the manual's
eighteen frameworks (Fu Fig 9.4: 4, 6, 8 or 10 rafters deep, two to six
columns); the gable frames may use another of the same depth (default:
#13 inside, #12 at the gables, as the Kaishan Monastery hall Fu describes).
Between two columns the beams stack in tiers under the purlins, each
resting on a column top or on a short post on the tier below, tenoned into
a column that rises higher; beams 21, 30 or 36 fen high by span, two
thirds as thick. The roof is the juzhe profile: the ridge raised a quarter
of the depth plus 8 fen per chi (a tiled hall), each purlin under the
ridge broken a tenth of the rise below its line and half as much for each
lower one (`RaiseFraction`, `RaiseAdd`, `BreakFraction`). Purlins are a
bay long and lie in seats across whatever carries them (two pieces meet
over each support), rafters are a step long and housed into the purlins,
architraves tie the column tops. Rafters more than 6 chi apart are
refused, as the manual says. Every joint records the Song tradition (the
sources give no tenon sizes, so joints keep the placeholder's rules). Not
yet: bracket sets, chashou and tuojiao braces, the corner rise and lean of
the columns, round sections, flying rafters, hipped roofs.

| **Song hall, three bays (#13 inside, #12 at the gables)** | **The eighteen frameworks (cf. Fu Fig 9.4)** |
|---|---|
| ![Three bay Song hall: columns, stacked beams and short posts in each transverse frame, bay-long purlins, rafters one step long](docs/images/frame_song_hall.png) | ![The eighteen frameworks of the Yingzao fashi, 10, 8, 6 and 4 rafters deep, each under its concave juzhe roof](docs/images/song_frameworks.png) |
| **Framework 13: a two-rafter beam abutting a four-rafter beam** | **Two purlin pieces lifted off a short post's seat** |
| ![Section: front eaves column with a two-rafter and a one-rafter beam tenoned into the tall inner column, the four-rafter beam behind, short posts, the top beam and the ridge post](docs/images/song_section_13.png) | ![A short post on the top beam with a seat across its head between two cheeks, the two bay-long purlin pieces lifted, each lying in its half](docs/images/song_ridge_seat_apart.png) |

Lanna house (**Mortise > Lanna house (northern Thai)...**, or
`features.make_lanna(doc, bays, values, ridge_post, floor)`): a northern
Thai house on stilts on the tang yo system, after Suchon Mallikamarl's
dissertation on Lanna timber architecture (TU Wien 2018, in English, open
access), sources and what is chosen in `docs/lanna-sources.md`. Each
transverse frame is a pair of pillars carrying a flat crosswise beam (6 x
25 cm laid face up, as in the Tai Lue house of Chiang Kham). On the beam
stand two tang yo (inclined members about 5 x 20 cm), tenoned into it and
crossed like scissors at the top, where they hold the ridge purlin; a
collar braces the pair. The beam ties the feet together, so it works in
tension, unlike a beam under modern rafters. The purlins make the concave
roof that a thin bent board follows: an upper purlin notched onto each
tang yo's back (both recessed a third), the main purlin on the beam end 4
cm above it, and the eaves purlin on an eaves arm that runs through the
pillar and is keyed by a vertical wedge inside. Options: a floor on the
stilts (2.3 m), and the rice granary's ridge post standing beside the
crossed tang yo on a key-wedged through tenon. Every joint records the
Lanna tradition with chosen sizes (the source gives none). Not yet: round
pillars, the pillar's tenon running on into the main purlin, the gon
boards, walls, hanging posts, the standing pillar (tang mai) system of the
temple halls.

| **Lanna house, three bays, floor on the stilts** | **Section: tang yo standing on the flat crosswise beam** |
|---|---|
| ![Three bay Lanna house: pillars, flat crosswise beams, scissor-crossed tang yo with collars, ridge, upper, main and eaves purlins, a floor of joists on floor beams](docs/images/frame_lanna_house.png) | ![Section through an inner frame: the tang yo pair crossing under the ridge purlin, the collar, upper purlins on their backs, the main purlins on the beam ends, eaves arms through the pillars, the floor beam](docs/images/lanna_section.png) |
| **The tang yo pair and its ridge purlin lifted off the beam** | **Eaves arm drawn out of the pillar, wedge lifted** |
| ![The crosswise beam with the two foot mortises and the main purlin housings, the scissor pair with its halvings and collar above it, the ridge purlin above that](docs/images/lanna_tangyo_apart.png) | ![A pillar with the through mortise for the eaves arm, the arm with its through tenon and wedge hole, the vertical wedge lifted](docs/images/lanna_eaves_arm_apart.png) |

American square rule frame (**Mortise > Square rule frame
(American)...**, or `features.make_square_rule_frame(doc, bays, values)`):
Will Beemer's 12 x 16 ft core frame from *Learn to Timber Frame* (Storey
2016, ch. 6), sources and what is chosen in `docs/american-sources.md`.
Sizes are the book's inches in mm in the parameter sheet: 8 x 8 sills
tenoned together at the corners, 7 x 7 posts with 2 in. stub feet and
pinned 4 in. tenons into the 7 x 8 plates, tie beams joined to the posts
by wedged half dovetails 10 1/2 in. under the plates, 30 in. braces housed
and barefaced, 4 x 5 girts, door posts in the south bent, joists at 32 in.
in drop-in pockets (the one on the bent line a housed tenon tying the
sills), rafters at 2 ft 8 in. seated on the plates with step laps and
joined at the peak with tongue and fork, collars on the gable pairs. Every
joint records the US square rule tradition. The lengths come out as in
the book (short sills 10 ft 9 in. shoulder to shoulder, bent girts 10 ft
11 in., wall girts 7 ft 2 1/2 in., door girts 3 ft 4 in., rafters 9 ft
11 13/16 in., braces 42 7/16 in. and collars 6 ft 6 1/2 in. long point to
long point), and so do the 12 one inch pins and 6 wedges of its timber
list. Members are exact (no reductions to the perfect timber within).

| **Square rule core frame, two bays** | **Bent 1** |
|---|---|
| ![Beemer's core frame: sills, posts, plates, three bents with tie beams and braces, girts, door posts, joists, nine rafter pairs, collars on the gable pairs](docs/images/frame_square_rule.png) | ![Bent 1: short sill between the long sills, posts, girt, tie beam with two braces 10 1/2 in. under the plates, rafter pair with tails and a collar](docs/images/square_rule_bent.png) |
| **Wedged half dovetail** | **Its tie drawn back, with wedge and pin** |
| ![Tie beam entering the post: the through dovetail tenon and the wedge over it seen in the post's outside face](docs/images/joint_wedged_half_dovetail.png) | ![The tie pulled out: diminished housing, dovetail tenon with its pin hole, the post's sloped mortise, the wedge and the pin](docs/images/joint_wedged_half_dovetail_apart.png) |
| **Step lap rafter seat** | **Peak: tongue and fork** |
| ![Rafter lifted off the plate: the lap and the step cut into the plate's top edge](docs/images/joint_step_lap_apart.png) | ![Peak opened: the fork on one rafter, the tongue with its pin hole on the other, the pin](docs/images/joint_tongue_fork_apart.png) |

English barn (**Mortise > English barn (American)...**, or
`features.make_english_barn(doc, values, roof, peak, sills)`): Jack
Sobon's three bay, side entrance barn of New England and New York, 30 x
40 ft in bays of 16, 14 and 10 ft with the threshing floor and wagon
doors in the middle (*Timber Frame Construction* pp22, 33). The peak
sits where Sobon found it in about 90 % of the barns he measured: on the
equilateral triangle from the outside corners of the sills (*Hand Hewn*
p222), so the pitch follows from the wall height (about 8 3/4 in 12 at
the defaults), or from a set pitch. Dropped tie beams join the posts
with the wedged dovetail through tenon of the Adams, Massachusetts barn
(*Historic American Timber Joinery* Fig 10: 9 x 9 posts and ties, 3 in.
tenon, 2 in. dovetail, 1 in. housing), door headers at the tie's height,
girts, braces, and either purlin plates on posts standing on the ties
(HATJ Fig 2, after about 1800) or a collar on every rafter pair. Pins
follow Sobon's rule by member depth. Sources and what is chosen:
`docs/barn-sources.md`.

| **English barn, purlin plates** | **Bent 2 in section** |
|---|---|
| ![Three bay English barn: sills, posts, dropped tie beams, purlin posts and plates, rafters, girts and braces, the door bay in the middle](docs/images/frame_english_barn.png) | ![A bent: tie beam a foot under the plates with braces to the posts, two purlin posts on the tie under the purlin plates, the rafter pair meeting on the equilateral triangle's peak](docs/images/barn_bent.png) |
| **Long wall** | **Adams tying joint, the tie drawn aside** |
| ![Long wall from outside: girts at 3 and 7 ft in the outer bays, the door header at the tie's height over the threshing floor, braces](docs/images/barn_wall.png) | ![Post with its through mortise, the wedge room over it and the wedge; the tie's dovetailed tenon with its pin hole; the door header](docs/images/joint_barn_tying_apart.png) |

Dutch barn (**Mortise > Dutch barn (American)...**, or
`features.make_dutch_barn(doc, bays, values, sills)`): Jack Sobon's New
World Dutch barn, the aisled barn of New York and New Jersey (*Historic
American Timber Joinery* pp6-7, *Timber Frame Construction* pp33-34).
H-bents of 11 x 12 aisle posts and 11 x 24 anchorbeams joined by the
extended, wedged and pinned through tenon of the 47 x 45 ft barn in Root,
New York (HATJ Fig 14: the tenon 3 in. thick, 24 in. from the shoulder,
one wedge, two 1 1/4 in. pins); heavy braces under the anchorbeams;
full length purlin plates on the post heads with wind braces; low side
walls of studs at about 4 ft; aisle ties; rafters birdsmouthed over the
wall plates and the purlin plates. Sources and what is chosen:
`docs/dutch-barn-sources.md`.

| **Dutch barn, four bays** | **H-bent in section** |
|---|---|
| ![Four bay Dutch barn: H-bents of aisle posts and anchorbeams, purlin plates with wind braces, low stud walls, rafters from the wall plates over the purlin plates](docs/images/frame_dutch_barn.png) | ![A bent: the anchorbeam through both aisle posts with its tenons standing out into the aisles, braces under it, aisle ties out to the wall posts, rafters over the wall and purlin plates](docs/images/dutch_bent.png) |
| **Anchorbeam joint (HATJ Fig 14)** | **Drawn apart** |
| ![The anchorbeam's tenon standing past the post's outside face with its wedge](docs/images/joint_anchorbeam.png) | ![The post's through mortise with the 1 in. housing; the anchorbeam's 3 in. tenon with two pin holes and the wedge hole; the wedge and pins](docs/images/joint_anchorbeam_apart.png) |

Roof by span (box frame roof choice **By span (Hodgson)**, or
`make_box_frame(..., roof=hodgson.AUTO, covering="tiles")`): Fred T.
Hodgson's rules (*Light and Heavy Timber Framing Made Easy*, 1909,
pp252-256) pick the roof form from the span (couple, couple close and
collar roofs to 17 ft as coupled rafters, king post trusses to 30 ft,
queen post trusses to 46 ft) and size the trusses: a king post truss
span / 5 inches thick with a 9 in. tie and 5 in. principal at 20 ft and an
inch more each per 5 ft, a queen post truss span / 8 inches thick (rounded
up for tiles, down for slates) with 11 and 6 in. at 32 ft, the queens a
third of the span in. Truss joints are unpegged stub tenons, as Hodgson's
were (his iron straps are not modelled). Sources and what is chosen:
`docs/hodgson-sources.md`.

| **25 ft: king post truss** | **40 ft: queen post truss** |
|---|---|
| ![King post truss at Hodgson's sizes: 5 in. thick, tie 10 in., principals 6 in., king post and struts square](docs/images/roof_hodgson_king.png) | ![Queen post truss at Hodgson's sizes: queens a third of the span in, straining beam, struts](docs/images/roof_hodgson_queen.png) |

Reciprocal frame roof (**Mortise > Reciprocal frame roof...**, or
`features.make_reciprocal_roof(doc, n, values, posts)`): after Olga
Popovic Larsen, *Reciprocal Frame Architecture* (pp37-41). n beams, each
resting its inner end in a notch on the next round a central opening,
laid out by Larsen's equations 4.1-4.7 (after Chilton and Choo) from the
outer radius, the inner radius and the rise; the notch is a trenched
housing in the upper beam's underside, the lower beam uncut; a post under
each outer end. Defaults: Fig 4.3's 9 m roof with a 4 m opening and five
600 x 120 beams. Sources and what is chosen: `docs/reciprocal-sources.md`.

| **Reciprocal frame roof, five beams** | **Plan** |
|---|---|
| ![Five beams rising from posts, each resting on the next round a pentagonal opening](docs/images/frame_reciprocal.png) | ![Plan: the beams cross on a pentagon round the opening](docs/images/reciprocal_plan.png) |
| **Notch** | **Drawn apart** |
| ![The inner end of one beam resting on the next](docs/images/joint_reciprocal_notch.png) | ![The upper beam lifted: the notch in its underside; the lower beam uncut](docs/images/joint_reciprocal_notch_apart.png) |

Cape (**Mortise > Cape...**, or `features.make_cape(doc, values, ridge,
splices=True, roof_braces=False)`):
the worked example of Stewart Elliott and Eugenie Wallas, *The Timber
Framing Book* (Housesmiths Press 1977, pp136-143), a 26 x 32 ft New
England cape with a central chimney bay. Sills half lapped at the corners
and spliced end to end with half laps into the order's 12, 10 and 13 ft
pieces (p40);
two 8 x 10 chimney girts dovetailed through the long sills; 4 x 8 joists
on 2 ft centres in L-shaped half laps, left out of the chimney opening;
eight 7 x 9 posts with 4 in. tenons by the book's 2 in. rule, pegged a
third of the tenon; plates and girts half lapped over the posts; two 8 x
12 summers dovetailed through the girts; 6 x 6 joists plate to summer;
sixteen 4 ft braces flush outside; five pairs of 6 x 8 principal rafters
birdsmouthed over the plates and tenoned at the peak, collar ties 7 ft
over the deck with a half dovetail at each end (p22; new half lap option
`LapDovetail`), 4 x 4 purlins on 4 ft centres and a 4 x 4 ridge pole
corner up, all housed 2 in. into the rafters (new joint type Housed end).
The book's orders match: 20 second floor joists of 13 ft, 16 braces, 36
purlin and ridge pieces, rafters 18 ft 5 in. on the top line. Every joint
records the tradition "New England (Elliott and Wallas)". The ridge pole
fits 12 / 12 only (the book cuts its top to other pitches, p103, not
built), so other pitches are generated without it. Optional braces
between the rafters and purlins (p55), in opposing pairs in the end bays.
The plate splices and the small tenons over a corner post (pp40, 44) are
not built: their drawings leave the arrangement open. Sources and what is
chosen: `docs/cape-sources.md`.

| **Cape, 26 x 32 ft** | **West gable** |
|---|---|
| ![The cape frame: sills, girts, posts, braces, summers, joists, rafters, collars and purlins](docs/images/frame_cape.png) | ![The west gable bent: end girt, corner posts and braces, rafter pair and collar](docs/images/cape_gable.png) |
| **Peak: ridge pole and purlins** | **Their pockets** |
| ![The ridge pole corner up and the top purlins between two rafter pairs](docs/images/cape_peak.png) | ![The rafter pair alone: the pockets for the ridge pole and the purlins](docs/images/cape_peak_pockets.png) |
| **Summer dovetail, lifted** | **Corner post and braces** |
| ![The summer lifted out of the end girt: the haunch and the through dovetail](docs/images/joint_cape_summer_apart.png) | ![The front corner post with its two braces under the plate and end girt](docs/images/cape_corner.png) |

Modular post and beam frame (**Mortise > Modular post and beam
frame...**, or `features.make_modular_frame(doc, nx, ny, values)`): James
Mitchell's grid plan from *The Craft of Modular Post & Beam* (Hartley &
Marks 1997), sources and what is chosen in `docs/modular-sources.md`. A
grid of 10 ft modules (30 x 40 ft at the defaults), posts on the
perimeter crossings named by the grid (A1 at the south west corner, B3
under the tie), 8 ft walls, 8 x 8 posts with full 4 in. tenons and two
5/8 in. pegs into plates and sills, peg tenons where two beams meet over
a post, plates and sills half lapped at the corners and joined by bladed
splined scarfs just past a post, the tie beam on the middle line dropped
into the plates with housed dovetails, and knee braces let into the
inside faces with half lap dovetails, which go in after the frame is up.
Every joint records the Mitchell tradition. The book builds every member
ahead, stores it and raises the frame from the pieces, so two tools come
with it. **Mortise > Assembly order** (also a section of the frame
report) works out from the built geometry in which order the timbers go
together by straight moves, which only go in as a subassembly, and which
can be let in last; on this frame it puts the knee braces last, as the
book says (pp112-113). Grid marks (A1, 2A1, A1-A5) appear in the cut list
and on the shop drawings, and the cut list counts the stickers a stored
pile needs (every 5 ft, p44).

| **Modular frame, 4 x 3 modules** | **Corner: half lap over a peg tenon** |
|---|---|
| ![Modular post and beam frame: sills, posts on a 10 ft grid, plates scarfed past a post, a tie beam across the middle on two inner posts, knee braces](docs/images/frame_modular.png) | ![Corner A1 taken apart: the post's peg tenon with its peg hole, the long wall plate's lower half lap with the mortise, the end wall plate's upper half](docs/images/joint_modular_corner_apart.png) |
| **Housed dovetail, the tie lifted out** | **Half lap dovetail knee brace, drawn off** |
| ![Tie beam lifted out of the plate over post A3: the dovetail with its housing shoulders, the dovetail mortise in the plate top](docs/images/joint_housed_dovetail_apart.png) | ![Knee brace drawn off the inside faces of post and plate: its dovetailed ends and the housings they sit in](docs/images/joint_dovetail_brace_lap_apart.png) |
| **Bladed splined scarf, opened** | |
| ![The splice lifted apart: 45 deg ends, the lap faces with two spline grooves, the two hardwood splines](docs/images/joint_splined_scarf_apart.png) | |

Cut list (**Mortise > Cut list**, or `features.cut_list(doc)`,
`make_cut_list_sheet(doc)`, `write_cut_list_csv(doc, path)`): one line per
timber with its section, the stock length including its tenons, laps and
scarf blades, its jowl or curve (a curved brace's blank: chord length and
depth including the bow) and the joints on it; a line per joint with pegs
(diameter, finished length through the timbers, count) and per wedge;
totals of pegs per diameter, stock per section, timber volume. The command
fills a `CutList` spreadsheet and, for a saved document, writes
`<document>_cutlist.csv` beside it. Cruck blades also get a "Tree" line
per pair: the log both are sawn from (two blade thicknesses and a 5 mm
kerf wide, as long and deep as the blank), noting whether the two are
mirror halves. Lengths are finished sizes: add your
own allowance for trimming and green oak over-length.

Shop drawings (**Mortise > Shop drawings**, or
`drawings.make_shop_drawing(timber)` / `make_shop_drawings(doc)`): a
TechDraw page per timber (all, or the selected ones) on the workbench's A3
template, with a title block (timber mark, section, stock length, scale,
drawing number, date, project, dimension convention; TechDraw editable
fields, filled in) and the joints listed beside it. The four long faces are
drawn as the BTLx reference sides RS2 (+y), RS3 (+z), RS4 (-y) and RS1
(-z): the timber rolled about its axis from view to view, as a framer rolls
it on the trestles, so the start end S is at the left in every view and no
view is the back of another. Both ends (RS5, RS6) are drawn too, with
hidden edges throughout. Dimensions: the overall length and running
dimensions from the start end (the datum BTLx measures from) to every
feature a face shows in visible lines (shoulders, mortise ends, peg holes,
laps); a feature seen only as hidden lines is dimensioned once, in the
first view that has it. Across each face, running dimensions from the lower
edge to the section levels (cheeks, faces, peg centres). No two labels
overlap and no label lies over an extension line: close features step out
onto further rows as a staircase, a value too wide for its span sits beyond
its arrow, the views are stacked with room for their rows, and the scale
steps down (or the page keeps only RS2 and RS3, the two standard sides, as
Dietrich's does by default) until everything fits. Other styles:
`style="joints"` dimensions each joint's features from the joint's first
feature and places each joint from the start end; `style="chain"` chains
neighbouring features. Values are in whole mm with one decimal where there
is one, 3.5 mm text.

The dimensions, captions and notes of a page are one SVG overlay (a
TechDraw symbol) rather than one TechDraw dimension object per value: a
document with the 18 pages of a one bay frame opens in about 2 s instead
of 18 s, and a page is made in half the time. Each value is still measured
between the views' projected vertices (`drawings.page_dims(page)` reads
them back, `drawings.remeasure(page)` measures them again);
`dims="objects"` gives TechDraw dimension objects as before.
Pages are made frozen (TechDraw's KeepUpdated off), so editing the model
does not re-project every page: run the command again on a timber after
editing it (its old page is replaced). TechDraw stores no projection in
the file, so after opening a document a page is projected the first time
it (or one of its views) is selected, and before it is exported.
Pages compute headless; `export_dxf` works headless (the views from
TechDraw, plus the overlay, frame and title block as DXF entities),
`export_svg` needs the GUI (TechDrawGui); `views_svg` writes a plain SVG
from the views' edges headless. The command writes `<document>_<page>.dxf`
beside a saved document.

Frame report (**Mortise > Frame report**, or `features.write_report(doc,
path)`): one self-contained HTML page beside the saved document
(`<document>_report.html`): summary tiles (timbers, joints, pegs, oak
volume, warnings), every warning, an isometric overview drawn from the
built timbers' edges (no GUI needed), the cut list, pegs and wedges,
totals, every joint with its members, tradition and what was built, and
per joint type and tradition the rules it asked the tradition for, each
marked sourced, example, chosen or inherited with its source. Print it
from a browser for a PDF.

![Frame report: summary tiles, no warnings, isometric overview, cut list](docs/images/frame_report.png)

BTLx export (**Mortise > Export BTLx**, or `features.export_btlx(doc,
path)`): BTLx 2.3.1, the design2machine timber CNC exchange format
(schema and manual at design2machine.com/btlx). Each timber becomes a part
(its stock box, placed in the project) with JackRafterCuts for plain end
trims, Tenons and Mortises for square-entry mortise and tenons (housed
too), Laps for half laps at any crossing angle, housings, the cog's
housings and slot, the halves of a plain halved scarf and trenched purlin
housings, BirdsMouths for rafters notched over a plate or a ridge,
SimpleScarfs for the halves of a splayed scarf with square butts, and
Drillings for peg holes, square to a face or at an angle. Everything else
(oblique and brace tenons, compound braces, lapped dovetails, notched
laps, bladed, bridled and bridle scarfs, jowls, curved parts) is not
exported yet and is listed in each part's `NotExported` attribute. Every exported processing is checked by rebuilding it from its
parameters (a reader ported from compas_timber, MIT) against the joint's
own solid, and the files validate against the published schema.

IFC export (**Mortise > Export IFC**, or `ifc.export(doc, path)`): an IFC4
file through IfcOpenShell, which ships with FreeCAD's BIM workbench. Each
timber is an IfcColumn (posts), IfcBeam (plates, sills, ties, ridge) or
IfcMember (braces, rafters, principals, collars, purlins; cruck blades
USERDEFINED "cruck") with its final
machined shape as an exact B-rep (tenons, mortises, laps, peg holes,
curved braces; with IfcOpenShell 0.9, as in the FreeCAD 26.3 Flatpak,
which has no B-rep serialiser, a triangulated body to 0.05 mm instead,
as FreeCAD's own exporter does), placed in its member frame, with an Axis line, a wood
material and its rectangular section (IfcMaterialProfileSetUsage), the
stock length and net volume. Pegs and wedges are IfcMechanicalFasteners,
each joint an IfcRelConnectsWithRealizingElements between its two timbers
with its pegs, and a generated box frame an IfcElementAssembly. The class
comes from the Member's `Role` (set by the frame generator) or, without
one, from the axis direction. The tests read the file back with
IfcOpenShell and compare every element's volume and position with the
FreeCAD timbers.

Halved scarf: `ScarfPlane` Width = face-halved (each piece keeps its full
depth), Height = edge-halved; `ScarfEnds` Bladed (a thin blade on each tip
goes into a slot in the other piece's abutment), Bridled (each tip is
forked over a tongue on the abutment), Plain, or Auto (face-halved and
bladed, edge-halved and bridled: the two the book names); `ScarfLength`
(auto 4 x depth), `BladeLength`, `BladeThickness`, `ScarfOffset`,
`ScarfFlip`, `Pegs`, `PegDiameter` (square to the halving).

Bridle scarf: a full-depth tongue on one end in a fork on the other;
`ScarfPlane` Height = the splay seen on the side and the slot open top and
bottom (Fig 5.29a), Width = turned 90 deg; `ScarfLength` (auto 2.5 x
depth), `BladeThickness` = the tongue (auto a third of the width),
`AbutmentSlope` (abutments lean 1 in n, auto 2) or `SquareAbutments`,
`ScarfOffset`, `ScarfFlip` (tongue on the second member), `Pegs`
(staggered across the depth) and `PegDiameter`.

Kama tsugi (`KamaTsugi`, gooseneck splice, Nakahara p176): the male's
neck and flared head sit on the upper half, dropped into a matching
housing in the female, which keeps a seat (koshikake) under them; the
head's back face leans so the joint draws tight going down. `ScarfLength`
(auto 150), `NeckWidth` (auto 30), `HeadFlare` (7.5 each side),
`SeatLength` (15), `HeadTaper` (lean, a tenth of the depth),
`ScarfOffset`, `ScarfPlane`, `ScarfFlip`.

Okkake daisen tsugi (`OkkakeDaisen`, Nakahara pp178-180): two halves
lapped on parallel sloping faces with a step in the middle and a tongue at
each tip, slid together from above and locked by two square pins
(`core.SquarePin`, listed as pins in the cut list and as DOWEL fasteners
in IFC). `ScarfLength` (auto 3 x width), `SpliceStep` (width / 8),
`TipTongue` (width / 8), `HeadTaper` (lean of the step), `Pins` (Two or
None), `PinSize` (width / 8), `ScarfOffset`, `ScarfPlane`, `ScarfFlip`.

Cog and lapped dovetail (tie beam over a wall plate): the tie is the
higher timber and must sit down over the plate (its underside below the
plate top); that overlap, over the footprint where the two cross, is
shared out exactly once. `LapDepth` = how deep the plate is housed (auto
all of the overlap; less leaves a seat across the tie's underside). Cog:
`CogWidth` (auto a third of the plate) and `CogOffset`: a band of the
plate stands up into a slot across the tie. Lapped dovetail:
`DovetailWidth` at the tie's end (auto three quarters of the tie),
`DovetailSlope` (1 in n per side, auto 6), `DovetailSides` Both or One
(the half dovetail of the English tying joint); it widens towards the
tie's nearer end, so the tie cannot pull inwards off the plate.

Jowl post: on the timber's Member, `JowlSize` (extra section depth at the
head, 0 = none), `JowlLength` (full size part, default 300), `JowlTaper`
(straight taper below it, default 600), `JowlFace` and `JowlEnd` (End =
the head of a post drawn upwards; Start for an inverted post as in the
jetty assembly, Fig 5.32). The jowl follows any end cut or extension of
the timber. Mortise and tenon options used by the tying joint:
`TenonFace` Jowl (the tenon centred in the jowl, as wide as it),
`TenonAlign` Mortise member axis (the tenon turned so its long side runs
along the timber it enters), `NotchAround` (the tenon timber keeps its own
end and is notched around the mortise timber).

Notched lap: the brace lies on a post face, sunk into it (its overlap with
the post is the housing depth, or `LapDepth`); inside the post the lap
ends in a cut parallel to the post `NotchReach` across it (auto half the
post) and a shoulder square to the post `NotchDepth` below the brace's
upper edge (auto a third of what the brace covers on the post edge);
above the shoulder the brace stops at the post's edge. One peg through
the lap.

## Traditions

Every auto value is asked of the joint's `Tradition`
(`freecad/mortise/traditions.py`), never read from a table by the joint
type, and every value there says whether it is a rule the source states,
read off a worked example, our choice, or inherited because the source is
silent. Explicit parameters always win.

- **TRADA green oak (UK)**, the default for new joints: Ross, Mettem,
  Holloway, *Green oak in construction* (TRADA Technology 2007). The book
  is a design guide, not a framing manual, so it gives few numbers: 19 mm
  pegs with one peg diameter of timber to the face, 3 mm drawbore, about
  4 % shrinkage across the grain, and one fully dimensioned test joint
  (Fig AIII.1: 38 mm full-depth tenon, 89 mm long, 10-15 mm end
  clearance), used as the tenon defaults. It is checked against those
  numbers in the tests. Where the book is silent (tusk tenon, splayed
  scarf, laps, scarf lengths, housing depths, blade, cog, dovetail and
  jowl sizes) the placeholder value is used, marked chosen.
- **Placeholder (step 2)**: the step 2 values. Files made before step 3
  open on it and rebuild to exactly the same shapes.
- **Historic German roofs (Holzer)**: Stefan M. Holzer, *Statische
  Beurteilung historischer Tragwerke* 2, *Holzkonstruktionen* (Ernst &
  Sohn 2015). Tenons a third of the member's thickness (p131), 24 mm oak
  pegs (p145), in tenons and laps alike, driven into a slightly smaller
  hole instead of drawbored (p124), cogs. Everything else is inherited
  from TRADA and reported as inherited. The collar roof generator's
  joints use it.
- **Japanese (Nakahara)**: Sato and Nakahara, *The Complete Japanese
  Joinery* (Hartley & Marks). Joints drawn for 120 mm timber with the
  carpenter's square (15 mm) as the unit (p199): tenons 30 mm, square pins,
  a 3 mm pin offset that draws the joint (p202), the watari ago cog
  (p201), the kama tsugi as the default splice (p231). The rest inherited
  from TRADA. Sources in `docs/japanese-sources.md`.
- **US square rule (Beemer)**: Will Beemer, *Learn to Timber Frame*
  (Storey 2016). Tenons 1 1/2 in. (2 in. in timbers over 8 in.), the full
  width of the timber, 1 1/2 in. off the reference face (pp78-80); 3 in.
  blind tenons cut 1/8 in. under; pins half the tenon thickness, 1 in. in
  tenons over 5 in. (p80), 1 1/2 in. off the shoulder, drawbored 1/8 in.
  (pp75-77); 1/2 in. housings; no green oak shrinkage checks (the frame is
  pine). Its own joints: wedged half dovetail, step lap rafter seat, tongue
  and fork, drop-in joist pocket. Sources in `docs/american-sources.md`.
- **New England (Elliott and Wallas)**: Stewart Elliott and Eugenie
  Wallas, *The Timber Framing Book* (Housesmiths Press 1977). Tenons 4 in.
  narrower than timbers 6 in. and wider, a third of smaller ones (pp32,
  34), full width (p31), blind tenons half the receiving timber (p31);
  pegs a third of the tenon, no drawbore (pp60-61); summer dovetails a
  haunched half lap flaring a sixth of the width (pp29, 46-49); joists in
  L-shaped half laps (p39). No drying checks (green pine). Sources in
  `docs/cape-sources.md`.

Each joint has its own `Tradition` property, so a frame can mix them; new
joints start with the document's choice (Mortise > Joint tradition, saved
in the file) or TRADA. Switching a joint's tradition changes only its
auto values, in one undo step.

Green oak checks (TRADA): a warning when a peg has less than one diameter
of timber to a face, an edge or the tenon end, and when the shrinkage of
the timber between the face and the peg (4 %) would use up the drawbore.
Each joint's `Drying` result notes the expected shrinkage, e.g. the
tapering gap a brace shoulder opens as it dries.

What the book gives for each joint, with page numbers, is tabulated in
`CLAUDE.md` ("Source for step 3"). Short version:

| Joint | In the book | Used here |
|---|---|---|
| Mortise and tenon, pegs, drawbore | 19 mm pegs, edge distance = peg diameter, 3 mm draw (p48, p52); test joint Fig AIII.1 (p163) | TRADA defaults and checks |
| Housed tenon | preferred, no depth (p48) | `ShoulderDepth`, explicit |
| Brace | tenon variant, Fig 5.23 (p48); shoulder opens on drying (p55) | brace tenon type |
| Scarfs | bridle, side-halved, edge-halved bridled, face-halved bladed; no lengths; near brace supports (p50) | halved scarf and bridle scarf types; lengths not sourced |
| Wedged through tenon | wedge re-driven for shrinkage (p49) | tusk tenon (book has no sizes) |
| Notched lap | small tensile strength through the notch, Fig 5.24 (p49); square peg in a round hole (p52) | notched lap type, shape read off the figure |
| Collar brace | several pegs, thin tenon can split along the peg line, bolt (p49 Fig 5.28) | brace tenon at a shallow angle; the TRADA summary repeats the warning for 3+ pegs |
| Tie beam to plate | lapped dovetail or cog, Fig 5.27 (p49); modern framers prefer the cog, the dovetail loosens as it dries (p50); cogged joint defined in the glossary (p174) | cog and lapped dovetail types; the Joint command picks the cog |
| Jowl post, English tying joint | post widened at the head to take tie and plate (p50 Fig 5.31); M&Ts plus a half dovetail lap between tie and plate, drawbored pegs (p116) | jowl on the Member; tying joint = three pairwise joints; no sizes in the book |
| Shrinkage | 4 % across the grain, negligible along it (p54, p24) | peg and drying checks |

What it checks for you: a tenon that would break out of the mortise
timber (axis misses it, too close to an end, too big) makes the joint
invalid with a readable message; two joints putting a tenon on the same
end of a timber is an error; tenons colliding inside a post, intersecting
mortises, a mortise cutting into a timber's own tenon and a housing wider
than the face it enters are reported in the timber's `Warnings` property,
in the Report view and in the joint task panel.

## How it works

Three object types per the step 1 architecture spike (details and evidence
in `CLAUDE.md`):

- **Member** (`App::FeaturePython`, no shape): the timber's definition,
  axis `Start`/`End`, `Width`, `Height`, `Roll`. Edit these to move or
  resize a timber.
- **Joint** (`Part::FeaturePython`): links two Members and reads only their
  parameters, never a shape or a face. `JointType` picks the joint type.
  Its own shape is its loose parts (pegs, wedge) when it has any, else the
  tenon or lap zone (hidden).
- **Timber** (`Part::FeaturePython`): links its Member and its Joints; its
  shape is the final machined timber. In the tree it holds its Member and
  the joints whose tenon it carries.

Member -> Joint -> Timber is a strict DAG, which is what FreeCAD-Timber
could not achieve. A Timber's `Joints` list is kept in sync automatically
when joints are created, relinked or deleted, and the Timber also derives
its joints from its Member, so a stale list is still machined correctly
and flagged.

Scripting:

```python
from freecad.mortise import features
post = features.make_timber((0, 0, 0), (0, 0, 3000), 200, 200, label="Post")
beam = features.make_timber((2000, 0, 2500), (0, 0, 2500), 150, 200, label="Beam")
joint = features.make_joint(beam, post, Through=False, TenonLength=120, Pegs=1)
plate = features.make_timber((-500, 0, 3100), (2500, 0, 3100), 150, 200, label="Plate")
other = features.make_timber((2500, 0, 3100), (5000, 0, 3100), 150, 200, label="Plate2")
features.make_joint(plate, other, JointType="Scarf", Pegs=4)
App.ActiveDocument.recompute()
```

## Code layout

- `freecad/mortise/core.py`: pure Python geometry (no FreeCAD import):
  member frames, convex solids and the tile frame, connection
  classification, the mortise and tenon layout, member plans, conflicts.
- `freecad/mortise/traditions.py`: the joint layout traditions (pure
  Python), one interface for every auto value.
- `freecad/mortise/joints/`: one small pure Python module per joint type
  (parameters, geometry in a connection frame, validity checks) and the
  registry; adding a type means adding a module there.
- `freecad/mortise/framing/`: the frame system (pure Python): grid,
  blocks (bents per line, runs, infill, roofs), families, recipes and
  `build`; `box.py`, `cruck.py`, `dutch.py` hold the blocks,
  `presets.py` the buildings as recipes.
- `freecad/mortise/frameobj.py`: the Frame document object, `make_frame`
  and `rebuild_frame` (a recipe made into timbers and changed in place).
- `freecad/mortise/frames.py`: the box frame's parameters and geometry
  helpers as expressions in the frame parameters (pure Python).
- `freecad/mortise/crucks.py`: the cruck frame layout as expressions in
  its parameters (pure Python).
- `freecad/mortise/german_roofs.py`, `freecad/mortise/wagoya.py`,
  `freecad/mortise/square_rule.py`: the German collar roof, the Japanese
  wagoya and the American square rule core frame layouts, likewise.
- `freecad/mortise/chinese_hall.py`: the Song hall layout after the
  Yingzao fashi, likewise.
- `freecad/mortise/lanna.py`: the Lanna tang yo house layout, likewise.
- `freecad/mortise/english_barn.py`: Sobon's English barn layout, likewise.
- `freecad/mortise/dutch_barn.py`: Sobon's New World Dutch barn layout,
  likewise.
- `freecad/mortise/reciprocal.py`: the reciprocal frame roof after Larsen,
  likewise.
- `freecad/mortise/hodgson.py`: roof form and truss sizes by span after
  Hodgson, for the box frame.
- `freecad/mortise/modular_frame.py`: Mitchell's modular post and beam
  frame layout, likewise.
- `freecad/mortise/cape.py`: Elliott and Wallas's New England cape,
  likewise.
- `freecad/mortise/assembly.py`: assembly order from the built geometry
  (contacts, blocking per direction, subassemblies; pure Python).
- `freecad/mortise/gridmarks.py`: grid marks of posts and beams (pure).
- `freecad/mortise/cutlist.py`: cut list rows, stock extents, CSV (pure
  Python).
- `freecad/mortise/drawings.py`: TechDraw shop drawing pages, DXF/SVG export.
- `freecad/mortise/dimlayout.py`: dimension label placement (pure; running, per joint and chain).
- `freecad/mortise/report.py`: the frame report page and its isometric overview (pure).
- `freecad/mortise/sheet.py`: sheet primitives, dimension drawing, title block template, SVG and DXF output (pure).
- `freecad/mortise/ifc.py`: IFC4 export through IfcOpenShell.
- `freecad/mortise/btlx.py`: BTLx parts, reference sides, processing
  readers and fitting, XML (pure Python).
- `freecad/mortise/shapes.py`: OCCT solids from the core descriptions.
- `freecad/mortise/features.py`: Member, Joint, Timber and view providers.
- `freecad/mortise/taskpanels.py`, `commands.py`, `init_gui.py`: GUI.
- `spikes/`: the step 1 architecture spikes (kept as evidence).

## Tests

```sh
python3 -m pytest tests              # pure core, joint types, traditions, BTLx; no FreeCAD needed
                                     # (BTLx schema validation fetches the schema and needs lxml)
tests/run_freecad_tests.sh           # headless, joint library, step 3, tying joints, step 4, frame, frame system, cruck frame, German roof, Japanese, modular, wagoya, Song hall, Lanna house, square rule, English barn, Dutch barn, reciprocal frame, cape, cut list, drawings, BTLx, IFC and GUI tests in Flatpak FreeCAD
```

The FreeCAD runner caps memory at 2 GB, runs the GUI test under `xvfb-run`
and greps success markers (FreeCAD exits 0 even on exceptions). Logs and
screenshots go to `tests/out/`; `tests/shots_tying.py` redraws the tie
lap, jowl and tying joint pictures from the GUI test's saved document,
`tests/shots_step4.py` the step 4 brace pictures, `tests/shots_crucks.py`
the cruck frame pictures, `tests/shots_square_rule.py` the square rule
frame and its joints, `tests/shots_modular.py` the modular frame and its
joints, `tests/shots_english_barn.py` the English barn,
`tests/shots_dutch_barn.py` the Dutch barn,
`tests/shots_reciprocal.py` the reciprocal frame roof,
`tests/shots_cape.py` the cape,
`tests/shots_hodgson.py` the roofs by span. `.github/workflows/test.yml` runs pytest
and the same FreeCAD suites against the official FreeCAD 1.1.4 AppImage
(extracted, cached), grepping the same markers.

## Credits

- compas_timber (Gramazio Kohler Research, ETH Zurich, MIT): its reading
  of the BTLx reference sides and of the JackRafterCut, Drilling, Tenon,
  Mortise, Lap, BirdsMouth and SimpleScarf parameters is ported in
  `freecad/mortise/btlx.py`; notice in
  `THIRD-PARTY-NOTICES`.
- compas_wood (Petras Vestartas, EPFL IBOIS, MIT): the idea of writing each
  joint once as a tile in a connection frame.
- IfcOpenShell (LGPL-3.0-or-later): writes and reads the IFC files; used
  from FreeCAD's own installation, not bundled.
- BTLx format, schema and manual: design2machine (not redistributed here;
  the tests download the schema).
- Joint rules and figures referred to by page: Ross, Mettem, Holloway,
  *Green oak in construction*, TRADA Technology 2007.
- Square rule rules and the core frame referred to by page: Will Beemer,
  *Learn to Timber Frame*, Storey Publishing 2016.
- English and Dutch barn plans, proportions and tying joints referred to by page:
  Jack Sobon and Roger Schroeder, *Timber Frame Construction*, Storey
  1984; Jack Sobon, *Hand Hewn*, Storey 2019; Jack Sobon, *Historic
  American Timber Joinery: A Graphic Guide*, Timber Framers Guild 2004;
  Fred T. Hodgson, *Light and Heavy Timber Framing Made Easy*, 1909 (also
  the roof form and truss sizes by span, pp252-256).
- Reciprocal frame geometry (equations 4.1-4.7, after Chilton and Choo),
  worked example and proportions referred to by page: Olga Popovic Larsen,
  *Reciprocal Frame Architecture*, Architectural Press 2008.
- Modular post and beam joints, grid plan and storage referred to by
  page: James Mitchell, *The Craft of Modular Post & Beam*, Hartley &
  Marks 1997.
- The A-frame triangle and its parts referred to by page: K. Nicole Lantz,
  *Everyone's Cabin in the Woods*, USDA Forest Service, Alaska Region
  2010; Dale Mulfinger, *Back to the Cabin*.
- The cape, its timber orders and the New England joinery rules referred
  to by page: Stewart Elliott and Eugenie Wallas, *The Timber Framing
  Book*, Housesmiths Press 1977.

## Licence

LGPL-2.1-or-later, matching FreeCAD. See `LICENSE`.
