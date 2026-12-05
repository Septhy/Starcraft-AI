# The eyes: what the bots read off the screen

Kept up to date as readings are added. The plan this serves is
`docs/adaptive-plan.md` (the first of its four layers). Times are the
recorder's (minutes:seconds into the game).

## What is read, and how well

| Thing | Told by | Measured | Used by |
|---|---|---|---|
| Our own units on the minimap | our colour, less the buildings of the start (`live.Watch`) | in use since the first trials | everything |
| Other players on the minimap | each player's colour (`Watch.others`) | exact colours; see "Three things that are not the enemy" | targets, tax, the board |
| Our men on the screen | orange shoulder pads (`live.men_seen`) | trial 68: 56 of about 60 | Norway's boxes |
| Our allies' men on the screen | Russia's brown and the UK's teal pads (`live.allies_seen`; the colours are data, `live.TEAM_COLOURS`) | see "Our allies on the screen" below | Norway's drop zone |
| What a selection holds | the small pictures on the panel (`live.frame_kinds`) | eight kinds | Norway's loading, Russia's fleet |
| Germany's Battlecruisers | solid blocks of red paint, a row of pods, and the violet-grey hull round them (`foes.ships`, `foes.hull`); never on the map's wrecks | trials 43 to 45: read in 26 pictures, every reading true; read live in trial 46; the hull over all 22,771 pictures held, see "The ship's hull, and the map's wrecks" | the fleet's strike; the board; Norway's drop zone |
| Germany's men | bright red pads that are not blood (`foes.men`) | on the same pictures | the fleet's strike; Norway's drop zone |
| Germany's fighters (gold Scouts) | red paint with gold on its rim (`foes.craft`) | fitted: 68 of 78 bodies read, none of 145 other red things. Held out: 61 read, 60 of them Scouts, one a Dragoon | the fleet's strike; the board; Norway's drop zone |
| Germany's tanks | a patch of paint on a pale hull, the yellow grille beside it | fitted: 12 of 23, none of 200 other red things. Held out: 9 read, all tanks | the board; Norway's drop zone |
| Italy's tanks | the same in blue | fitted: 33 of 45, none of 36 other blue things. Held out: 30 read, 28 tanks and two a building with blue panels | the board; Norway's drop zone (as his tanks) |
| Minerals, supply, the game clock | the digits (`eyes/numbers.py`, `eyes/clock.py`) | in use since the first trials | everything |

"Fitted" is every fourth picture of five games' recordings (1,921
pictures; trials 43 to 46 of Russia and trial 70 of Norway), with every
body of paint near either rule sorted by eye, 304 in all. "Held out" is
the pictures in between (1,920), which the numbers were not fitted to:
there every reading was looked at, but what was missed was not counted.

How many Scouts a body holds is judged by its gold (170 pixels a
Scout); on eight pictures counted by eye it was right five times and
one or two too many three times.

What the enemy's units are, by the map file (each side swaps what it
builds for the map's own kinds): Germany's fighters are always the hero
Scout "German Messerschmitt" (stronger than our Scouts), its
Battlecruisers always the hero "Battleship"; its "German Medium Tank"
is a Dragoon and shoots at aircraft (50 a shot), and its flame troops
are swapped for "Heavy MG Infantry", which shoots at aircraft too;
neither is read on the screen yet. The gold "Photon Cannon" noted below
cannot be one (none is in any game); it may be the gold "Transport
Vessel" Germany is given at 656 game seconds.

Our own Scouts are counted on the panel, never by their gold on the
screen (trial 47: three Scouts showed 3 to 17 gold patches, and the
count fell by two or more between pictures half a second apart 27 times
in 125). On the panel:

- `live.frames_shown` counts the framed pictures whether the units move
  or not. `live.selected_count` wants a yellow Move button, and units
  carrying out a move show it white: in trial 47's dogfight it read 0
  on one picture in five.
- The Scout's picture (`frames_like(..., "scout")`) cannot vouch for a
  selection: on trial 47 it missed the first picture of most small
  groups and took some of a hit's marines for Scouts.
- The mouse resting on a picture brings up a tooltip over the panel
  that hides some pictures (a key of twelve read as six, trial 45).
  After a find the mouse is moved off the panel.
- The count is only the selected group's, so the bot keeps track of
  which key it selected last.

What this does not show:

- **Nothing here has been played live.** The pictures are the
  recorder's (JPEG, quality 70). The bot's own screenshots are lossless,
  so colours are cleaner there, and the thresholds may sit differently.
  The Battlecruiser reading, built the same way, did work live.
- About one Scout body in eight is not read, half of Germany's tanks
  and a quarter of Italy's: tanks under text, on fire, at the edge of
  the screen or standing in a row.
- The top left of the game view (400 by 240 pixels, where the kills
  list is) is not read at all.

## Our allies on the screen (4 December 2026)

The owner: "don't count men from mini map dots". Norway counts our
allies' men at a drop zone off the game screen, with the pad reading
that finds its own men: each side's colour is data (`live.TEAM_COLOURS`:
the colour's pixels, the least pixels of a pad, the band of its median
hue, the least blue, whether a pad by white-hot pixels is a spark).
Never a box is drawn round an ally's men; the count is rough (a tank's
trim or a ship's pods count as one or two men).

- Russia's brown, read strictly (shoulder pads about (86-93, 39-46,
  18-23), hue 17.5 to 19.8; blood on grass is 12 to 14, Norway's dark
  orange 23.6 to 28.9 with no blue). Trial 70's second drop zone: 16
  read (about 11 men, two tanks, a little blood; the minimap had 55
  allied pixels within 8 tiles there, and the model counting the
  picture said none). Trial 67, Russia's men by Norway's field: 6. At
  Oslo with no Russian there, 294 pictures: 0 in 240, never more than
  4. Norway's own men at trial 69's drop zone: none.
- The UK's teal (men's pads about (33, 100, 84), hue 164; tanks,
  bunkers and ships 166 to 168). Its base: 37; seven Goliaths by a
  bunker: 17. A Missile Turret's lights are teal on every turret, and
  the beacon has specks of the hue: a pad of fewer than 24 pixels is
  left out (they are 8 to 22), so at Oslo 0 in 268 of 294 pictures,
  never more than 2. In Russia's heaviest fights cyan hit sparks have
  the same hue: those with a white-hot core are left out, and 1 to 7 a
  picture still read as teal among 30 to 50 of Russia's men. A second
  picture does not sort them out (walking men and planes move too far
  between two: the UK's six Spitfires went from 6 to 0).
- France's purple is not read (it is too near the ground's colours, as
  for its planes).

All were measured on the recorder's JPEG pictures; the bot reads its
own lossless shots, so the first drops played will be checked against
the pictures they keep.

## A look's picture, and the buildings left out (4 December 2026)

Norway's drop zone is counted only where the camera sees it (the owner:
"don't count men from mini map dots"), on looks the bot makes there.

- **Where the view is, as a look gives it** (`live.view_shown`): the
  minimap's view box read off a picture, as the top-left tile the look
  at a place returns (`live.view_after_click`). The box's middle lies
  13.0 tiles across and 5.2 down from that tile (`live.VIEW_MIDDLE`;
  trial 70, two views after a click: 12.9 to 13.1 across, 5.1 to 5.2
  down). A look at the drop zone is read only once the box shows the
  view there, within a tile (the game answers a click a little late);
  otherwise the picture is taken again, three times at most.
- **Buildings are no men.** Lamps and red panels on buildings read as
  men: in trial 70's looks at Berlin, 3 to 5 of his men a picture on
  Germany's buildings, none of them 80 pixels or more from a building's
  place. So a circle of 100 pixels round every building and structure
  the map places, every slot's, is left out of the count
  (`trial.BUILDING_CLEAR`, `trial.buildings_on_view`), and out of
  Norway's board's counts on the screen (Russia's board leaves out its
  own buildings, as before). A man standing by a building is not
  counted either: the circles cover about a fifth of that view.
  Battlecruisers are left out only on the map's wrecks (next section).
- **What a look reads**, within 8 tiles of the drop point: his men,
  tanks, Battlecruisers and fighters (`foes.read`) and our allies' men
  (`live.allies_seen`), about 0.12 s a picture.

## The ship's hull, and the map's wrecks (5 December 2026)

Norway's drop zone, and the look at Oslo to come (step 7b.4b), turn
on Germany's Battlecruisers (the map's Battleships), so the ship eye
was made surer.

- **A hull under the paint.** In trial 61 (Finland) some 25 of his men
  read as one Battlecruiser in four pictures of five: as much red paint
  in as many blocks, and three of the blocks in a row, as a ship's
  pods. A ship's paint sits on its hull, steel plates of a cool, violet
  grey (`foes._plates`: blue 90 or more, at least 20 above red and no
  more than 3/10 of the blue, green nearer red than blue). His men's
  armour, the ground, buildings and the wrecks are not blue enough; a
  beacon's glow, a Scout's flare and Italy's paint are too blue. The
  plates are counted in a window of 160 by 120 pixels round the
  body's middle (`foes.HULL_WINDOW`), and a body with fewer than 160
  is no ship (`foes.HULL_LEAST`).
- **Measured** on every body the ship rule took in all the recordings
  held (22,771 pictures, 427 bodies): crowds of men 0 to 134 (299 with
  a pale machine among them, without the row of pods), packs of his
  fighters 1 to 327 (those above the floor without the row), buildings
  and turrets at most 137, the wrecks 4 to 40; Battlecruisers 555 and
  more, 286 for one half off the screen's edge in an explosion, 206 for
  a body whose middle falls on a turret beside them. Every floor from
  100 to 200 gives the same readings. At 160 it drops nine wrong
  readings (the crowds of trial 61 in four pictures, two crowds in
  Russia's trials 41 and 47, the wreck in trials 62, 65 and 66) and
  keeps every one of the 253 pictures with a ship in it, with all its
  ships.
- **The map's wrecks.** Thirteen wrecks of Battlecruisers ("Crashed
  Norad II", which the map names "Heavy Industry"), twelve of them by a
  city's factory, are given to the sides and wear their paint. The one
  by Finland's factory is Germany's, and in his red it read as a ship:
  red panels on a grey hull, and a row of lights. The hull's
  floor keeps it out, and no ship is read within 120 pixels of a
  wreck's place either (`trial.WRECK_CLEAR`, `trial.wrecks_on_view`,
  `trial.wrecks_on_camera`; the places are the map data's "wrecks",
  written by `replay_tools/mapdata.py`). Its panels read 49 pixels from
  its place in the middle of 461 pictures of Norway's games, 62 at
  most; no ship of his came within 2,000 pixels of a wreck.
- **Where ships are left out.** Norway's drop zone leaves out the map's
  buildings for men, tanks and fighters, as before, and only the
  wrecks for ships (`foes.read(..., ship_skip=...)`): his ships fly
  over his cities, and on a picture of Russia's trial 47 three of them
  over Berlin were inside a building's circle. The fleet's looks and
  both boards leave out the wrecks for ships besides what they left
  out before.
- **The bench** over the 23 recordings held, against the code before:
  four games change, and every changed count of ships is a false ship
  gone (the crowd of trial 61; a turret, twice, in Russia's trial 42; a
  factory in trial 46; men in a fight and in an explosion in trial 47,
  so a reflex "a Battlecruiser uncovered" there no longer fires). Where
  such a body stood, the paint under it is now read as men: real men
  in trials 46 and 47, but also, in trial 46, a factory's red panels and
  a turret's ring (8 men read, about 3 of them men), which turns one
  strike from "the trade is ours" to "not ours". Russia's fleet leaves
  out our own buildings only, not Germany's. No decision of Norway's
  changes.
- **Speed**: the hull is 0.06 ms a body. `foes.read` over 47 pictures,
  the code before and after taken in turns three times: 60 to 67 ms a
  picture in the middle before, 60 to 69 after (the runs differ by as
  much).
- The tests (`tests/test_foes.py`, `tests/test_norway.py`) hold three
  of these pictures, the kills list blanked: the crowd of trial 61, the
  wreck of trial 62 and the ships over Berlin of trial 47.

## Seen in the recordings, not yet read

Each of these needs more pictures before a rule can be trusted. A short
recording with them on screen would do it.

| Thing | Where it was seen | Why it is not read |
|---|---|---|
| Italy's marines (blue pads) | trial 43, 9:04 (six of them); trial 46, 13:23 and 14:00 | Tried by their pads and dropped: of 65 readings most were plasma shots, the blue pips of our own Scouts' shield bars, and a wreck with blue lamps. In Norway's drop zone they count as none; their colour near the drop point is noticed on the minimap and said in the log (`norway.unread_near`), as are Spain's and the computer's |
| Italy's Goliath | trial 43, 18:17: one | one picture |
| Italy's Wraith (grey, blue stripes) | trial 45, 2:14: one | one picture; it has no gold, so the Scout rule does not fit it |
| Germany's Dragoon (a gold walker, red body; it shoots at aircraft) | trial 45, 2:08 to 2:14 and 4:28; trial 46, 12:04 | about nine bodies; mostly read as nothing, once as a fighter |
| Germany's Photon Cannon | trial 46, 13:23: one; trial 47, 11:47: one, read once as a fighter (gold, with red) | two pictures; read as a fighter it only makes a strike less likely |
| Bunkers, turrets, other buildings | many | They are in the map file by place; what still stands is judged on the minimap (`standing_guns`) |

## Not on our minimap at all

The enemy's men show on our minimap only where our side sees them
(his buildings show as last seen). In trial 47 none of the
reinforcements the map gave Germany, Italy and Spain out of our sight
showed where and when they came; those of Russia and its allies all
did. The map's schedule (`data/schedule.json`, said on the board) is
how the bot knows of them.

## Never seen in any recording

- Anything of Spain's on the game screen. On the minimap its yellow is
  exact. On the screen its yellow paint would lie close to the gold of
  our own Scouts and to the yellow grilles and stripes on machines and
  buildings; no rule is guessed without a picture.
- Germany's Goliaths, and tanks in siege mode of any side.
- Italy's Battlecruisers or Carriers, if it gets any.

## Three things that are not the enemy

Found while the board was first read off recordings. All three pass for
an enemy's colour on the minimap.

1. **The view's own rectangle.** It is white, as pale as the computer
   player's colour, and it sits wherever the bot is looking. In a
   dogfight the camera follows the fleet, so pieces of the rectangle
   fell inside the fleet's reach and were counted as enemy by the rule
   that sends the fleet home for want of cover. On the recorder's
   pictures of trial 46, 11:40 to 12:40: 3 to 23 such pixels, with no
   Axis near. On the lossless first pictures of four games 12 to 33 of
   the rectangle's 98 pixels pass for white, so in the bot's own
   screenshots the count is smaller and comes and goes with where the
   lines fall. Fixed in `Watch.others` (the rectangle is found and left
   out), so it holds for every rule that counts the white player. What
   lies right under the rectangle cannot be seen at all, so a turret or
   bunker there is taken to be standing (`standing_guns`): the fleet
   keeps off it as before.
   Over our own men the rectangle is drawn a pale green (180 to 200,
   255, 180 to 200), too green to pass for white, and in one picture
   in twenty (trial 47) it was not found; its pieces were counted as
   the white player beside our buildings ("the enemy is at our
   buildings by Leningrad (58 pixels)"). It is looked for again with
   that pale green taken as well (`live.PALE`), which found it in 182
   of the 186 pictures of trials 46 and 47 where it had been missed:
   all of its usual size, and the six looked at by eye each on the
   rectangle. Its right side is masked from its last column: a sliver
   of it had been left showing.
2. **The beacons.** The computer player owns 77 beacons, one in the
   middle of most cities. They show in its colour (about nine pixels
   each) but are scenery. The map data lists them now
   (`data/af40.json`, "beacons") and the board leaves them out. Its
   triggers make fourteen more at the start, one in each capital
   ("Capital City 1" to "14"); the one at Leningrad kept Leningrad
   going between ours and "fought over" all through trial 47. The map
   data lists those after the others.
   Russia's older rules still count them where they count the white
   player (`HOSTILE`); they were tuned that way and have worked, and
   are left alone until a game shows otherwise.
3. **The game's own markers.** A ping (yellow, Spain's colour) and
   "under attack" (red, Germany's) are drawn as bars closing into a
   hollow square. (Trial 46, 5:37: 53 and 59 "enemy" pixels at
   Leningrad and Smolensk for a few seconds.) The board leaves out
   what lies in a thin straight line (at most five thick) of 28 pixels
   or more, and the two pixels round it (its corners and frayed ends):
   of the marker in that picture 11 pixels of 643 are left, of
   Germany's own red beside it 9 of 728 are taken. The first rule took
   any unbroken run of eight for a marker, and in trial 47 it hid
   nearly all of Germany's red at Berlin (Berlin went from Germany to
   the white player and back); this one takes 1 in 100 there on
   average, and none at the start of a game.

Replayed over the recordings of trials 46 and 47 with all three: one
attack on our buildings in each game, the real one in the Caucasus at
1:32 (our supply fell 23); a third fewer changes written (61 and 90),
the rest at the front where the fighting was.

Also: a wreck with blue lamps stands at Russia's massing place in every
game. It is why no blue Battlecruisers are read.

## Speed

The plan's measure: every fact read in under a tenth of a second.

| Reading | Before | Now |
|---|---|---|
| The drawn minimap as numbers (`live._drawn`; every count on the minimap starts here) | 12 ms | 0.1 ms |
| Minerals, supply | 13 ms each | under 1 ms each |
| Where the view is (`camera_from_minimap`) | 21 ms | 2.5 ms |
| The enemy on the game screen (`foes.read`), with fighters and tanks added | 70 ms | 75 ms |
| Our allies' men on the screen (`live.allies_seen`, both colours; Norway's own men read the same way) | 150 ms | 52 ms |
| A whole look of the board without the game screen | - | 5 ms |

The first three turned the whole screen into numbers before cutting
their part out; they cut first now. So do the pads of each side's men
(`live.team_pads`), in 16-bit numbers: on 300 recorded pictures every
colour's pixels came out the same. The same numbers come out (checked
on 718 pictures for the camera, 123 for the colours, 38 for the digits).
About thirty other readings in `eyes/` and `bot/` still convert the
whole screen first (12 to 20 ms each); they are left for when one of
them is in the way.
