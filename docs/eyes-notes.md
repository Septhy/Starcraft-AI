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
| Germany's Battlecruisers | solid blocks of red paint, a row of pods, and the violet-grey hull round them (`foes.ships`, `foes.hull`); not a pack of his tanks (their domes' crescents); never on the map's wrecks | trials 43 to 45: read in 26 pictures, every reading true; read live in trial 46; the hull over all 29,630 pictures held, and his tanks and Scouts at Berlin, see "The ship's hull, and the map's wrecks" | the fleet's strike; the board; Norway's drop zone |
| Germany's men | bright red pads that are not blood (`foes.men`) | on the same pictures | the fleet's strike; Norway's drop zone |
| Germany's fighters (gold Scouts) | red paint with gold on its rim (`foes.craft`) | fitted: 68 of 78 bodies read, none of 145 other red things. Held out: 61 read, 60 of them Scouts, one a Dragoon | the fleet's strike; the board; Norway's drop zone |
| Germany's tanks | a patch of paint on a pale hull, the yellow grille beside it | fitted: 12 of 23, none of 200 other red things. Held out: 9 read, all tanks | the board; Norway's drop zone |
| Italy's tanks | the same in blue | fitted: 33 of 45, none of 36 other blue things. Held out: 30 read, 28 tanks and two a building with blue panels | the board; Norway's drop zone (as his tanks) |
| Minerals, supply, the game clock | the digits (`eyes/numbers.py`, `eyes/clock.py`) | in use since the first trials | everything |
| The chat: which row holds a line, and the colour of its speaker's name | the letters' black shadow, the row's place, the name's colour in the middles of its strokes (`eyes/chat.py`) | 14 recordings, 20,533 pictures: see "The chat's rows and the names' colours" below | whose order a chat line is (both countries' readers) |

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
- **Measured** (corrected on 5 December after a check found the first
  figures wrong) on all 753 bodies the ship rule takes in the 29,630
  pictures held (in 531 of them): crowds of men 0 to 139 (the most on a
  beacon's blue glow; 101 and 104 for two crowds with a row of pods),
  turrets at most 137, the map's buildings at most 148, the wrecks 0 to
  40, an explosion 102; Battlecruisers 189 and more with the row (189
  and 206 for bodies whose middle falls on a building beside the
  ships), 691 and more without it. Every floor from 105 to 189 gives
  the same readings; the test pins it between a crowd of trial 51 with
  a row (104) and the faintest ship of the reference recording (189).
- **The plates are no test for his other machines**, which carry the
  same violet grey. At Berlin in the reference recording (a game
  watched, with Germany's army at home) packs of his tanks show 1,154
  to 3,518 plates, and three of their red domes stand in a row as a
  ship's pods; packs of his Scouts show 1 to 937, and a factory up to
  1,096. Two rules keep most of them out:
  - *A body without the row needs a full hull* (`foes.NO_ROW_HULL`,
    600): ships without the row show 691 and more; packs of his Scouts
    over a building 296 to 509, a factory 533.
  - *A pack of tanks shows crescents* (`foes.CRESCENT`,
    `foes.TANK_PACK`): each dome seen from the side ends in a flat
    crescent of paint (64 to 120 pixels, 18 or more wide, 8 or less
    tall). Two or more of them make a body a pack of his tanks, no ship,
    and no proof of ships in the picture: 28 of the 38 tank bodies
    sorted by eye show two or more, and three packs of his Scouts. Of
    the 381 bodies read as ships in pictures with a row none shows more
    than one; one Battlecruiser seen from behind, in a picture without a
    row, shows two (it was not read before either).

  Over every picture held, against the eye before them, 20 pictures of
  the reference recording change. In 19 every change is a false ship
  gone: 27 bodies of tanks, 8 packs of Scouts and a factory. In the
  20th (frame 128) a pack of tanks' false ship goes, and with it a real
  Battlecruiser under a pack of his Scouts: that body has no row of its
  own, and it was read before only through the tank pack's row (in the
  pictures before and after it neither eye reads a ship). The Scouts
  are now read as fighters (the false ship's box hid them). To watch on
  the bot's own pictures: 40 of the 386 bodies read as ships show one
  crescent and none two, but two ships overlapping could show two and
  be taken for tanks; the one lossless picture held with ships shows a
  ship with one.
  Still read as ships: a pack of tanks with one crescent and a row in
  two pictures, and three factories (635 to 1,096 plates) beside real
  ships in three. A tank pack's domes are bright red, and where no ship
  is read they count as his men (as they did before in every picture
  without a row); for Norway's drop zone they count as ground troops
  all the same.
- **A ship left out still shows that ships are there.** A body inside a
  circle (our buildings' lamps, a wreck) is not read, but with its hull
  and its row it still makes the picture one with ships, so the others
  are read (trial 45, test). Over every picture held, with Russia's
  circles (our lamps at the camera read off the minimap, and the
  wrecks), Norway's board's and Norway's drop zone's, no reading
  changes: no picture held has its only row inside a circle.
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
- **Where ships are left out.** Norway's drop zone and Norway's board
  leave out the map's buildings for men, tanks and fighters, as before,
  and only the wrecks for ships (`foes.read(..., ship_skip=...)`;
  `norway.board_circles`, the board's `ship_skip_of`): his ships fly
  over his cities, and on a picture of Russia's trial 47 three of them
  over Berlin were inside a building's circle. Russia's fleet and its
  board leave out our own buildings (their lamps) for everything and
  the wrecks besides for ships (`trial.board_circles`).
- **The bench**, over the 31 recordings held, against the code before
  the hull (607a40e: Oslo and the review fixes of 7b.3): four games
  change, each by the hull's floor, and every changed count of ships is
  a false ship gone.
  - Trial 61 (Helsinki, 1:16): the crowd of his men, now read as 19
    men; the board takes "no ships, his men" at 1:19 rather than 1:22
    (two looks in a row agree sooner).
  - Russia's trial 42 (Konigsberg, 15:03 and 15:18): a turret, twice.
    The strike holds off as before (0.6 now 1.1, and 0.0; it goes at
    1.2). The turret's red ring and a building's lights are now read as
    two men, and at 15:03 they keep the trade under 1.2: without them it
    would be 1.3, but a second ship at the screen's bottom edge goes
    unread in that picture, and with it the trade is 0.6, so holding off
    is right.
  - Russia's trial 46 (Konigsberg, 13:49): a building with his men in
    front of it, nearest the fleet, was read as a ship and hid the men,
    so the strike was played out round it: "ours" (1.2). Now it is
    played out round the real ship: the men in front of the building (8
    read, some of them the buildings' red panels), a fighter, and two
    bunkers within reach, which alone make the trade 0.0. At 13:58 a
    pack of his Scouts read as a ship is now read as three fighters; the
    reflex "the trade against us" fires as before (at 13:51 half a
    second sooner).
  - Russia's trial 47 (Konigsberg, 1:53, and a reflex at 7:02): his men
    in a fight by a beacon, and four of his men in an explosion. The
    strike holds off as before, and "a Battlecruiser uncovered" no longer
    fires on the explosion.

  The rules for his tanks and Scouts, a ship left out that still shows
  ships, and Norway's board's circles change nothing on the bench, as
  measured against the commit before them: no bot's game held shows his
  tanks or Scouts at Berlin (the reference recording has no bot's log
  to replay), and the bench's board reads without circles. No decision
  of Norway's changes.
- **Speed**: the hull is 0.06 ms a body. `foes.read` over 47 pictures,
  the code before and after taken in turns three times: 60 to 67 ms a
  picture in the middle before, 60 to 69 after (the runs differ by as
  much). The crescents and the floor without the row add nothing that
  can be measured: over the 13 ship pictures of the tests, eight rounds
  taken in turns while the bench ran beside, 74.6 ms a picture in the
  middle before them and 73.0 after.
- The tests (`tests/test_foes.py`, `tests/test_norway.py`,
  `tests/test_board.py`, `tests/test_fleet.py`) hold seven of these
  pictures, the kills list blanked (no chat shows on them): the crowd
  of trial 61, the wreck of trial 62, the ships over Berlin of trial
  47, the crowd with a row of trial 51, and from the reference
  recording the packs of his tanks at Berlin, a pack of his Scouts
  beside two of his ships, and the faintest ship. Both boards and the
  fleet are tested on the wreck (no ship read on it), and the boards on
  the ships over Berlin.

## The chat's rows and the names' colours (5 December 2026)

Norway's trial 73: an ally wrote "@N drop Berlin"; the reader (the
model that reads the chat) called his brown name orange, and only
allies' colours may give orders. In earlier games it had called the
same brown name red, green and brown in turn. `eyes/chat.py` reads the
colour off the pixels instead. What it reads, for each of the chat's
eight rows (`chat.read`):

- whether a line stands there;
- the colour of its speaker's name: one of brown, orange, teal, purple,
  red, blue, yellow; "none" when the line surely has no name (the
  scenario's lines, a whisper); or not sure (None);
- where its words' marks are (`words`), by which the same line is
  known again a look later or a row higher (`chat.same`).

What the game draws, measured on the recordings held (1920 x 1080):

- Eight fixed rows low on the left of the game view: the capital
  letters' tops at y = 367 + 36 k (k = 0 to 7), the text from x = 21 to
  26, the letters 16 to 20 pixels high. The newest line is the lowest;
  a line stands about six seconds.
- A player's line is "Name: words", the name and colon in the player's
  colour, the words white (to everyone) or green (to allies). The
  scenario's lines are one colour (white; the season's green, and it
  starts at x = 292; the game's own warnings yellow) and have no name.
  A whisper from outside the game is yellow from end to end.
- Every letter has a black shadow two pixels down and two right. A lit
  pixel with a black one at (+2, +2) is a "mark".
- Colours. On one lossless picture the scenario's white is exactly
  (222, 222, 255) and the shadow (8, 6, 4). On the recorder's pictures
  (JPEG, which washes the colour out of thin strokes): white about
  (215, 210, 225); green about (70, 220, 80); the whisper's yellow
  about (236, 244, 142); Norway's orange name about (215, 165, 82),
  hue 36 to 44 (the game's orange is 248, 140, 20); Russia's brown name
  about (100, 64, 45), hue 8 to 31, never brighter than 111 (the game's
  brown is 112, 48, 20).

How a name is told from the scene. The scene behind the chat is full
of marks too, in every colour: Norway's orange shoulder pads, the brown
ground, the edges of buildings. So:

- a line is only a run of white, green or yellow marks close together
  in the row's band (four cells of four pixels at the least, 25 marks),
  with few of the kind in the empty gaps just above and below the band;
- a name is only what stands between the left edge and those words: in
  the brightest two fifths of its marks (the strokes' middles) seven in
  ten of one player's colour and no more than one in ten of another's;
  starting within 8 pixels of the text's left edge; reaching to within
  30 pixels of the words with no break wider than 20; and again few
  marks in the gaps above and below;
- brown shares its hue with red and with orange, and is told from both
  by brightness (brown never above 150, they never below 160). The dim
  edge of an orange stroke is "brown" by its colour, which is why only
  the strokes' middles are asked.

Where any of this does not hold, the eye is not sure and the reader's
own word for the colour is used, as before.

Measured (the eye run over every recorder picture of 14 games, five of
Norway and nine of Russia, 20,533 pictures; `chat.read` takes about
10 ms a look):

| Read as | Rows | What they were |
|---|---|---|
| brown, Norway's games | 105 | the ally's lines (nine lines in three games), each for its six seconds, in the bottom row or the one above |
| orange, Norway's games | 106 | Norway's own lines |
| brown, Russia's games | 803 | Russia's own lines |
| yellow | 2 | one of the game's own warnings, yellow from end to end, in two pictures (see below) |
| teal, purple, red, blue | 0 | none was written in any game held |

- Trial 73's two orders: brown in 13 of the 13 pictures that show the
  first (bottom row, then a row higher) and in 12 of the 12 that show
  the second. Norway's own line in trial 72 at 0:30: orange in 12 of
  12.
- No row was called an ally's colour where no ally's line stood: none
  of brown, teal or purple outside the ally's nine lines in Norway's
  games, none of teal, purple or orange in Russia's. For trials 72 and
  73 and two of Russia's games a picture of each run of named rows was
  looked at; for the others the rows were checked by where they stand
  (the bottom row, the words starting where that name ends, six
  seconds) and against the lines in the games' logs.
- The one miss: a warning of the game's, all yellow, was called a
  yellow name in two pictures, because marks of the scene to its right
  were taken for its words. Yellow is no ally's colour for either
  country. A scenario line that began in an ally's colour and went on
  in white would be read as that ally's name; no such line is in any
  game held.
- Marks of the scene taken for a line without a name (not for a name):
  in about one picture in ten somewhere in the eight rows. They cost a
  question to the reader and nothing else.

What this does not show:

- **Not played live.** The bot's own grabs are lossless, where the
  colours are the game's own; the boxes hold both those and the
  recorder's, but only the recorder's were measured.
- **Teal, purple, red and blue are proposals** from the game's player
  colours (44, 180, 148; 136, 64, 156; 244, 4, 4; 12, 72, 204): no name
  in them is in any recording. A recording with the UK or France
  writing a line would settle teal and purple, the allies' colours that
  matter.
- A line of one or two letters is not seen as a line (too few marks to
  tell from the scene), and a name under a busy scene is "not sure".
- The scenario's lines are known as white, green and yellow only; one
  in another colour would not be seen as a line by the eye (the reader
  still reads it when it is asked about the chat for another reason).

Tests: `tests/test_chat.py`, on lines the test draws itself (letters
of dots in the measured colours, with the shadow): no recording, no
name and no chat of a game is in them.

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
