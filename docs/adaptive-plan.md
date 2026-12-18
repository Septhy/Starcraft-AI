# Making the bots adaptable: the plan

The owner, 29 November 2026: both countries follow a script and a
cycle. When a step fails (Norway does not take Finland) the bot does
nothing useful from then on. It has to adapt to how the game goes.

This is the plan for that. One phase a round, as with the air plan:
after each, a test game from the owner with the recording, and the next
phase starts from what that game shows.

Built so far (29 November 2026): phase 1, the board, in the log only
(`bot/board.py`; see "Phase 1" below for what it showed on recordings).
It has not been played live.

## Where the bots stand

- Norway (`bot/norway.py`, `opening`): one loop of about fifteen
  blocks, each started by a flag the block before it sets. About ten
  places wait on `st.finland_clear`. If the army dies in Finland the
  flag never comes: the attack is ordered again and again for men who
  are gone, and the Barracks, the Starport, the Dropships and Shetland
  never start. Nothing asks whether a step can still succeed.
- Russia (`bot/trial.py`, `run`): the opening, the first hit, then
  mass, choose a target, hit, tax, round and round. It reacts in four
  places: enemies at home (`defend_home`), a hit judged lost (the
  survivors come back), the allies' orders in the chat, and the adviser
  model's word on the target.
- What they can see already: the minimap by owner's colour
  (`live.Watch`), the area of every named place (`data/af40.json`),
  minerals and supply, the round clock, the chat, their own men on the
  screen, what is on a key, and the enemy's Battlecruisers and men
  (`eyes/foes.py`).

## What "adaptable" is made of

1. **A situation board.** One record, brought up to date every second
   or two: what we have, what we hold, where the enemy is, what is
   under attack, what was last asked of us. Read from the screen only.
2. **Jobs.** Every step of today's scripts restated as a job that says
   when it applies, when it is done, when it has failed, and what
   follows a failure.
3. **A chooser.** Every second it picks the most important job that
   applies and gives it a short turn. A more urgent job can cut in.
4. **A commander** (later). A strong model reads the board as plain
   facts every few seconds and sets which jobs matter most, for the
   situations no rule was written for.

Beside these, and quicker than any of them: **reflexes** (phase 3c), the
answers in a fight to what the screen shows, within a fraction of a
second. Jobs and the chooser change the plan in seconds; reflexes act
inside a fight between two looks.

The same three first pieces are what Russia's air needs (short turns
for the air between the ground's work), so they are built once for
both.

## Phase 0: the situations and the answers (the owner; no code)

The bot can only react to what it has been given an answer for. The
first list, to be changed or added to by the owner. The second column
is how the board would know; the third is a proposal only.

| Situation | Known by | Proposed answer |
|---|---|---|
| Norway: Finland not taken | A German building still stands in Helsinki's area at 1:07 on the clock (3:20 on the first round's countdown): the map then gives Germany 24 elite marines there (phase 1b). Or red still stands there and few of ours are left near it. | Stop ordering the attack. Bring whoever is left to Kiruna. Carry on with what does not need Finland (depots, marines, mines at Oslo). Go again with the next season's reinforcements. |
| Norway: the Dropships do not come back | Few or none on their key after a drop | Build up to the number again before the next drop; do not launch with fewer than a stated least. |
| Norway: home attacked (Oslo, the camp, Kiruna) | Axis colour by our buildings, seen twice | Men at home defend; loading waits; a drop already out carries on. |
| Norway: the Starport or the Barracks is lost | Its key selects nothing | Another building takes its part where one can; else said to the allies in chat. |
| Russia: two hits in a row die at the same front | Each judged lost within a minute of arriving | The next goes to the other front, or waits for a larger mass (the owner's choice). |
| Russia: the massing place attacked | Axis colour at the mass (exists) | Defend (exists); the hit being sent is not held up for it unless the mass is being lost. |
| Russia: no money for two rounds | Minerals at 0 and the tax no more than the home cities' | Tax first: buildings to every clear city, depots; no upgrades meanwhile. |
| Russia: the fleet is down to a few Scouts | Count on the keys | It stays back until the factories have refilled it to a stated least. |
| Either: nothing listed fits | - | Hold what we have, keep making men, tell the allies. |

## Phase 1: the situation board, in the log only

- A new module both countries use (`bot/board.py`). Fields, each with
  the time it was last read:
  - ours: men by region (minimap pixels in each place's area), what is
    on each key, buildings standing, minerals, supply, the round clock;
  - theirs: Axis colour by region, and what the screen shows where we
    look (Battlecruisers, men);
  - who holds each place that matters (ours, theirs, nobody), from the
    colours inside its area;
  - under attack: Axis colour beside our buildings; our numbers in a
    region falling fast;
  - asked of us: the allies' last orders.
- A fact changes only when two looks in a row agree, so one bad
  picture (black, a window open, the view elsewhere) changes nothing.
  (Since step 7.7 the enemy at our buildings, and his going, need
  every look for 1.5 s to agree: on Norway's board, which looks for
  him every 0.5 s, that is four looks or more.)
- One line in the log every 15 seconds and at every change. No change
  to play.
- Tests: the fake games, and the board read off the recordings of
  trials 45 and 69 against what those games are known to have been.
- Done when: in a test game every line of the board agrees with the
  recording, and it would have named the failure (if one happens)
  within 10 seconds.
- From the owner: one game each of Norway and Russia; if possible one
  in which something goes wrong on purpose.

### As built (29 November 2026)

- `bot/board.py`. Both countries make a board from the first picture
  and show it every picture they take anyway (Russia in
  `Listening.shot`, Norway through `board.Fed`); a look is made every
  1.5 seconds at most and costs 5 ms, and 75 ms more every 3 seconds
  when the minimap shows an enemy in the view and the game screen is
  read (`eyes/foes.py`).
- Read off the minimap, for every city of the map (its own area and 12
  pixels round it): our men, each enemy's colour, the allies'. From
  those: who holds each city we watch (ours, an enemy by name, allies,
  fought over, nobody), the enemy beside our buildings where he was not
  at the start, and our men in a place falling fast with the supply
  falling too (men who walk on or go aboard leave the supply as it
  was). Minerals and supply are the middle of three readings.
- Handed in by each country without looking: Russia its massing place,
  its hits, the men for the next one, the fleet and its state, and what
  the allies asked; Norway whether Finland is clear, what has landed,
  the depots, the Dropships and the allies' word.
- Named situations (of phase 0's list, those that can be told from
  what is seen): Russia "the enemy at the massing place", "no money"
  (50 minerals at most for a whole round), "the fleet is down to a
  few", "two hits lost in a row at one front" (both judged lost, the
  later the last sent); Norway "Finland not taken by 2:30", "the
  Dropships did not come back" (home after a drop with half or fewer of
  those that flew on the key), "the Starport is gone" and "the Barracks
  is gone" (where it came down shows none of our colour, and the view's
  rectangle is not over it). Named only.
- In the log: one line every 15 seconds, and a line when something
  changes that an enemy is part of. A place passing between ours, the
  allies' and nobody's (men walking through) is not written.
- Whatever goes wrong inside the board, it is switched off, the log
  says so, and the game goes on.

Read off recordings (not live):

- Norway's trial 70: 20 change lines in ten minutes. Helsinki from
  fought over to ours at 1:07 (the bot's own log: Finland cleared at
  1:11); Shetland from the computer's to ours at 2:29; from 9:15 "our
  men by Berlin are falling fast" (56 pixels to 9, the supply down 6
  and then 10) as the second drop, between Berlin and Königsberg, was
  shot.
- Russia's trial 46: 136 change lines in fourteen minutes. The first
  hit dying: "our men by Krakow are falling fast" at 1:50 (the supply
  down 20 in fifteen seconds) and by Königsberg at 2:16 (down 16);
  Romania from Germany's to ours at 6:01; Serbia from Italy's to ours
  at 7:51; then Hungary and Prague, and "our men by Munich are falling
  fast: 149 pixels to 54, the supply down 52" at 9:15.
- Still rough: a loss is sometimes put down to the wrong place (the
  supply is one number for the whole map: Norway's "our men by Oslo are
  falling fast" at 8:04 was men boarding while others died elsewhere);
  and the supply is read off the recorder's pictures less surely than
  off the bot's own. (Leningrad and Cairo going between "ours" and
  "fought over" was the capital beacons, fixed after trial 47; Munich
  and the others that change often are where the fighting was.)

Three things turned up that pass for an enemy's colour on the minimap
and are not one: the view's own white rectangle, the computer player's
beacon in the middle of most cities, and the bars the game draws for a
ping and for "under attack". They are in `docs/eyes-notes.md`. The
first was a fault in Russia's older rules too (it counted as enemy
round the fleet in a dogfight) and is fixed for all of them.

## Phase 1b: the map's schedule, on the board

The map's triggers say when every side gets its reinforcements, heroes
and taxes, and a strong player knows much of it by experience (the
owner's rule that Finland must be clear by 3:25 on the countdown is one
such trigger). The map file holds all of it.

What the map file shows (read 29 November 2026 with
`replay_tools/trig.py`):

- 304 triggers; 137 of them create units. 93 of those fire at a set
  game time, some only if the side then holds a place; 16 fire every
  round on the countdown (with the tax), most of them only while a
  certain building of the side stands at a place; the rest when a side
  brings units somewhere or controls something.
  No trigger uses a random switch: nothing on the map is left to
  chance.
- Game time runs 1.488 seconds to a second of the clock at the bottom
  of the screen (measured on the round countdown before; checked again
  on two of the map's messages in the recordings: "Reinforcements from
  East Russia" at 167 game seconds was on screen at 1:55, the report
  from Moscow at 128 game seconds at 1:30).
- For example, for Germany: 24 elite marines at Helsinki at 1:07 if a
  German building still stands there; 6 fighters, 6 siege tanks and 12
  elite marines at the border by Warsaw at 4:29; 2 Battlecruisers and
  12 elite marines south of Berlin at 6:43; 4 more fighters north of
  Berlin at every round's tax while a building of Germany's stands
  there; 12 more
  fighters, 2 Battlecruisers and 24 elite marines at 16:49; 4 tank
  heroes and 4 Dragoons at 24:38.

To build:

- A tool reads every unit-creating trigger into `data/schedule.json`:
  who gets what, where, at what game time or countdown, and on what
  condition (a place held, units brought, a switch other triggers set).
- The board names the next reinforcements of every side, with the time
  on the bot's clock and the place, and a line in the log as each comes
  due ("Germany: 6 fighters, 6 siege tanks, 12 elite marines by Warsaw
  in 30 s"). A condition on a place is judged from the board's own
  "who holds it".
- Log only, as the board. Later the jobs and the commander use it:
  Norway's Finland deadline, Russia's fleet kept away from the border
  at 4:29 unless it outnumbers six fighters, men at home when Germany's
  invasion lands.
- Done when: in a test game every Axis reinforcement the map gave was
  named on the board before it came, at the right place.

What it cannot know: what the players decide (whether a place is held
at the moment is seen on the board, not foretold), and units the
players build or bring themselves.

### As built (29 November 2026)

- `replay_tools/schedule.py` reads the map file's triggers into
  `data/schedule.json` (packed into the app; its self test checks it):
  105 entries, 85 at a game time, 16 every round at the tax, 4 on an
  event. Each says who gets what, by the map's own names ("German
  Messerschmitt", "Veteran Infantry"), where, when, and on what
  condition. Left out: the 23 triggers that swap a unit a player built
  for the map's named one, 2 that swap a building, 7 that make nothing
  and the capital beacons. A trigger held by several players is run by
  each, so its units come once for every holder (the French landing in
  Africa: 16 Veteran Infantry, not 8).
- `bot/schedule.py` says it on the board, for every side: a line half a
  minute before each one ("the map in 28 s (4:29): Germany: 6 German
  Messerschmitt, 6 Combat Tank, 12 Veteran Infantry by Warsaw"), a line
  when it is due, the round's gifts at each tax (the factories to
  whoever holds them), a gift on an event when the minimap shows it
  happen, and the next three on the board's own line. What came before
  the board began is not said.
- A condition on a place is judged from the minimap: the side's colour
  in the place's box. Men and buildings look alike there, so a side's
  colour counts as its buildings only where it started the game with
  some (trial 47: Italy's men walked into Athens at 0:04 and the board
  said Italy had been given the Greek cargo ships). A condition the
  minimap cannot show (a kind of unit, a building anywhere, a counter
  of the map's) is named and left open.

Read off the recordings:

- The times are right. On the recording of trial 47 these came at
  their places within seconds of the time named: Russia's at 1:52,
  2:00, 3:46, 6:57, 13:26 and 16:21; Norway's at 1:32, 2:31 and 7:17;
  France's at 3:35, 10:05 and 16:35; Britain's at 3:22, 6:43, 16:49
  and 19:02; Germany's at 10:05 by Berlin, where our men were. Two
  that the map sends off at once (Britain's Spitfires at 7:21, France's
  fleet at 16:14) were not in their places 3 to 10 seconds later; the
  rest of those not seen were made on a condition that did not hold,
  or where the place was already full of that side's colour.
- Most of the Axis's cannot be seen to come: they are made out of our
  side's sight, and the minimap shows the enemy's men only where our
  side sees them. The invasion by Warsaw at 4:29 showed nothing there.
  Knowing them anyway is what the schedule is for.
- Norway's trial 71: at 0:40 "the map in 28 s (1:07): Germany: 24
  Veteran Infantry by Helsinki, if Germany has buildings at Helsinki
  (yes)"; at 1:09 "would give ... but not as things stand (none
  seen)". The last German building there fell at 0:58 to 1:06.
- Russia's trial 47: "the map gives Russia: 32 Infantry and 4000
  minerals by Kars, as Russia has men at Russians in Middle East" at
  0:25; the minerals read 4000 at 0:32.

Open: the turrets and bunkers of the Atlantic Wall (made for Germany
at 3:35 if France has lost all its buildings in France) are not yet in
the fleet's list of guns to keep away from.

## Phase 1c: a test bench from recordings

Added 29 November 2026, when the owner asked whether any fundamental
was missing.

- A tool that runs the bot's eyes, its board and the decisions it makes
  from what it sees (whether the fleet strikes, whether a job has
  failed) over the pictures of recorded games, with the map's schedule
  and, where there is one, the replay of the same game. It prints what
  the bot would have believed and decided, second by second.
- Why: a live game is the only full proof, but the owner can play only
  a few. Most changes can be checked on recordings first. The board was
  read off trials 46 and 70 this way, and the eyes were fitted and
  checked on five recordings, with scripts that were thrown away after.
- The recordings stay out of the repository (the owner's rule); the
  tool reads them where they are kept.
- Done when: a change to the eyes, the board or a decision can be run
  over every recording held in minutes, and what it changes is listed.

### As built (29 November 2026)

`replay_tools/bench.py`. A recording is a folder with the recorder's
`info.json` and pictures, and where there is one the bot's own log
(`log.txt`) and the game's replay (`*.rep`).

- `bench.py run RECORDINGS`: every recording through the eyes, the board
  (with the map's schedule) and the fleet's strike decision, a look
  every 1.5 seconds as in a game, four recordings at a time. A trace
  each, by the game clock read off the pictures, with lines of six
  kinds: board (what the bot came to believe), map (the schedule), line
  (the board's own line), eyes (the game screen where the board read
  it), strike (what the fleet would do about Battlecruisers in view,
  with the Scouts the log counted at the time) and did (what the log
  says the bot did then; never a chat line). Its head says whose game
  it was (from the log, else from our green at the start buildings) and,
  from the replay, how long it ran and which slots were human or a
  computer (never a name).
- `bench.py compare RECORDINGS --base REV`: the same with the code at a
  git revision (in a worktree of its own) and with the code as it is
  now, then what changed, recording by recording and kind by kind.
- `bench.py diff OLD NEW`: the same for two runs already made.
- The traces are written beside the recordings, never into the
  repository. The same code over the same recordings gives the same
  traces, line for line.

Measured: the 31 recordings held (24,248 pictures: Russia's trials 40
to 47, Norway's last twelve and some short ones), 7,878 looks, in 53
seconds (five minutes the first time, while the pictures were read
from the disk). Compared with the code before trial 47's fixes, trial
47 lists the three strikes that now hold off ("a turret or bunker
beside them"), the false attacks at Leningrad and Smolensk gone, and the
schedule's lines new.

Not yet: the replay gives only who played and for how long; what the
enemy was ordered to do (his commands, with places) is for foresight
(phase 4c). The bot's jobs and chooser join the bench as they are built
(phases 2 to 4): each is a decision made from what is seen.

## Phase 2: jobs that know when they have failed (Norway first)

- Each block of Norway's loop becomes a job with four parts: applies
  when, done when, failed when, then what. The flags (`finland_clear`
  and the rest) become each job's state: waiting, running, done,
  failed.
- The answers of phase 0 are written in as what follows a failure.
- The loop stays as it is for now; only what starts and stops a block
  changes.
- Tests: the simulated game with a failure forced (the army killed in
  Finland, the Dropships shot down, enemies put at Oslo): the bot must
  carry on as the answers say. And the opening as it is played now
  must keep its times (Finland cleared, depots, Dropships out), pinned
  from the trial logs.
- Done when: in a test game where Finland is not taken, Norway is
  still doing useful things five minutes later.
- From the owner: the answers of phase 0; a test game.

### As built so far (4 December 2026)

- `bot/jobs.py`: a job is a name, a turn, when it applies, when it is
  done and when it has failed, and whether it runs once or whole (not
  cut into). The chooser gives the turns in the script's order for now.
  A job's own failure ends it only when an answer that acts covers it;
  otherwise it is written in the log and the job goes on as the script
  had it.
- Norway's loop is on the jobs, moved without a change: every key,
  click, picture and line of the log was pinned beforehand in six small
  simulated games (`tests/test_norway_pins.py`) and is the same after.
  A job is done only when its turns would do nothing more.
- The answers of phase 0 are a table, `data/answers_norway.json`, every
  row a proposal not yet confirmed by the owner and written down only
  ("act": false): when a situation comes, the log says so and what the
  answer would be, and the play goes on as the script has it. A test
  plays Finland never cleared with the table and without it: key for
  key the same; only the jobs' lines say more.
- Its signs: Finland not taken (past the map's 1:07 for Helsinki and
  10 s, Germany's red in Finland on two looks, and a quarter or less of
  the army left there, or past 2:30); taken late (by a second attack);
  the Starport or the Barracks lost (three reads running that show not
  the building where it is looked at anyway: a key that holds nothing
  leaves the old selection shown; or the board's alarm); the Dropships
  not back (half or fewer of those that flew, until there are enough
  again).
- The two Finland rows act (step 7.5, still proposals): phase 2's test
  passes. In the small simulated game the army is lost in Finland at
  1:00 and Germany's red stays; at 1:17 the Finland job fails, the
  attack stops, the regroup orders only keys that still show men (a key
  whose men are all dead leaves the old selection shown, and an SCV at
  its depot must not be sent into Finland), the Barracks lands at home
  by the camp and makes marines that gather at Kiruna, the allies are
  told, and at 3:01 the next reinforcements are keyed (men only: the
  Vultures stay for the mines) and go again. Five minutes after the
  failure Norway is still making marines and holding Kiruna. If the
  second attack takes Finland, the other row puts back what the first
  changed and the script goes on (Russia's Starport, Murmansk,
  Shetland). Up to the moment Finland is known lost, the play is the
  script's key for key (tested).
- The Dropships not back, the Starport lost and the Barracks lost act
  too (step 7.6, still proposals), each tested with its failure forced
  in the simulated game. The reads that tell a building is lost now
  wait for the game to answer (up to 0.45 s, no longer a fixed 0.2 s
  or 0.12 s), and the key's count is Dropships only, because a wrong
  read is acted on now. The Starport lost: no more Dropships are
  ordered and no money is kept back for them. The Barracks lost: the
  marines, its landing and its repair stop. The Dropships not back: an
  ally's order goes with four or more on the key; any other word waits
  for nine (unless none can be made); meanwhile the work at home goes
  on. The catch-all is still written down only (a question for the
  owner). (Since step 7b.2: Russia's word no longer waits, the
  situation lasts until twelve, and the catch-all acts.)
- The defence of home and the points where a long job can be cut
  into: phase 3, below (step 7.7).
- Since trial 72 (5 December 2026; `docs/norway-notes.md`, "Trial 72"):
  the retake is no longer for once. A new row, "Finland not taken
  again" (a proposal, acting), starts the job "Finland again" after
  every failed retake; the job counts the men at the gathering places
  by eye every 20 s and goes with 24 or more, taking every man (those
  beyond the army keys ordered by their box along the whole way). A
  retake's stages are attack-moves, its fight is counted south of the
  gathering places only, and with nobody left on its keys it ends at
  once. An alarm by Kiruna while the first attack still has stages to
  give is left to those stages (the defence does not take the keys).
  None of this has been played live.

## Phase 3: the chooser

- Jobs get an urgency (a number from the board) and a short turn
  (about a second and a half at most). The loop becomes: bring the
  board up to date, give the most urgent job a turn, repeat. A job can
  be cut into by a more urgent one between turns, never in the middle
  of a box and its order.
- Every job sets its own view first, as now, so one job's clicks never
  land on another's screen.
- Norway first. Its present order of work is the default urgencies, so
  an undisturbed game plays as it does now.
- Done when: an undisturbed opening is no slower than before, and a
  disturbed one (enemies at home while loading) is answered within
  five seconds.

### As built (4 December 2026)

- Norway's jobs run in the script's order (urgency 0) unless an
  answer raises one (to 10, while its situation stands). In each pass
  the raised jobs get their turns first, then the rest in order. The
  board is brought up to date by the pictures the jobs take
  (`board.Fed`), as before.
- Cut points: at home, between two Dropships at the field, before a
  Dropship's box is drawn, between two boxes of men called to the
  field, between two Dropships of the muster, between the count of
  the Dropships and the order for more, and between the Dropships'
  turn and their repair. At each one the chooser reads the standing
  situations off the board as it is then. If a raised job is waiting,
  the turn ends there, and at each later cut point of the same turn.
  Never inside a box and its order, and never in a job that runs whole
  (the launch of a drop, its reflexes, Finland, the landings).
- "Home attacked" acts (a proposal; `docs/norway-notes.md`, 4
  December 2026). Home is Oslo and Kiruna, with the camp in Kiruna's
  area. The enemy by our buildings is believed, or gone, once every
  look for 1.5 s has said so. Norway's board looks for him every 0.5 s
  (a quick look at that alone, between its full looks, which stay 1.5
  s apart) and takes the look that decides as soon as the 1.5 s are
  up; Russia's board is as it was (two full looks). The answer: the loading and the rest of the work at
  home wait, a drop already out carries on, and the allies are told.
  Every 6 s, in two short turns, the men at the field and then the
  army keys that show men attack-move to where he stands. When he has
  gone the loading goes on.
- Done when, in the simulated game:
  - Undisturbed: no slower than before. With no raised job waiting
    nothing is cut, and the six pinned games are the same key for key.
  - Disturbed: with the enemy at Oslo at 200 moments spread over the
    loading's turns, the first order to defend came 2.9 to 4.6 s after
    he appeared (3.6 s on average).
  - The bench: only Norway's board changed (four of the 31
    recordings). Germany's landing by Oslo is believed 0.9 to 5 s
    sooner, and no more short raids are believed than before.
- Not yet: Russia on the chooser (phase 4); played live.

## Phase 3b: hands

Added 29 November 2026, when the owner asked whether any fundamental
was missing.

- The bot's control of the game, faster and surer: reading only the
  part of the screen a step needs, waiting for the screen to answer
  rather than for a fixed time (Norway does this already), switching
  between jobs with as few keys and clicks as possible, and noticing a
  misclick or a lost selection at once.
- Why: the bot can only be as quick as its hands, and AlphaStar's
  greatest strength was its control. The strongest player's orders in
  a burst are 0.2 to 0.4 s apart; the bot's are 0.35 s, then a whole
  second goes on looking. Every turn between jobs (phases 3 and 4)
  costs a switch.
- Done when: a switch from one job to another costs under half a
  second, a fight gets bursts of orders as quick as the strongest
  player's with no whole-second looks between them, and no order is
  lost without the log saying so.

### As built (29 November 2026)

Measured first, from the bot's own logs (`replay_tools/bench.py hands
RECORDINGS`: every key and click is in the log with its time):

- Russia, trials 45 to 47: about 250 inputs a minute, a sixth to a
  quarter of the game in gaps of a second or more. In every dogfight
  the orders came 1.7 to 2.4 s apart and almost every gap between them
  was a second or more (trial 47: 33 s of a 36 s fight). Before each
  order the fleet was found by Ctrl+C (0.76 s each, 69 times in trial
  47), and the dogfight's first find was made twice. The switch from
  sending a hit to the first order of the air: 2.0 s every time.
- The orders themselves were quick: a click for each fleet key 0.27 s
  apart, and a box of the hit with its order about 0.45 s, nearly all
  of it the input (a box must be held long enough for the game to see
  it; tuned after trial 40). Norway: 160 to 190 inputs a minute, a third
  of the time in gaps of a second or more, nearly all of it waiting for
  money or Dropships.

Built (Russia's dogfight):

- Between finds by Ctrl+C (at most every 3 s), each look is one
  picture: the view has not moved (the minimap says so), and the
  fleet's gold is followed from where it was a moment ago, within 260
  pixels, and within 380 of where Ctrl+C put it; never gold beside an
  enemy fighter (Germany's are gold Scouts too). Otherwise, or when in
  doubt, the find by Ctrl+C as before.
- The hops still come no closer than 1.2 s (each new move stops the
  Scouts firing; they came every 1.5 s before), with a look every
  0.15 s or so between them; strikes, steps back and targets go at
  once.
- The find made before the dogfight is its first look (0.7 s off every
  switch from the ground to the air).
- A fleet key found empty at two counts in a row is left out of the
  fight's orders, and the log says so once (an order to it was a key
  and a click for nothing, and lost without a word).
- The air report says how often the fleet was followed on one picture
  and the longest the dogfight went without a look while fighting.

In the simulated fight: no find by Ctrl+C closer than 3 s, never a
second without a look, hops at least 1.2 s apart. Not yet played live;
the next game's log, read with `bench.py hands`, is the measure.

Still open: the switch to the air is still one find by Ctrl+C (about
0.7 s) before its first order; the hit's boxes stay at about 0.45 s;
reading only the part of the screen a step needs is not done (a picture
costs about 0.08 s with its reading); Norway's hands are left for the
reflexes of its drops (phase 3c).

## Phase 3c: reflexes (in fights, on the screen)

Added 29 November 2026. The owner: reflexes are how the bot answers in
an engagement, on the game screen, within a fraction of a second. What
this plan had called reflexes (jobs that know when they have failed,
and the chooser: Finland not taken by 1:07, so the plan changes) is
changing the plan; it keeps its own phases (2 to 4) and its own name.

- A reflex is a sign read off the screen at a look (the eyes) and an
  answer given at once (the hands). It is checked at every look of a
  fight, inside whatever job runs the fight, and waits neither for the
  chooser nor for the job's next turn.
- How fast it can be: since the hands (phase 3b) the air fight looks
  every 0.2 to 0.3 s. From a sign to the order: the look and its
  reading about 0.15 s, a key and a click about 0.1 s; so about 0.25 to
  0.3 s, a quick human's time (AlphaStar was held to about 0.35 s).
- Russia's air first (the dogfight now looks fast enough):
  - Scouts falling: two or more fewer of our Scouts on the screen (their
    gold) between looks: a step back at once. (Now they are counted on
    the keys every 4 s.)
  - A turret or bunker in reach: the fleet within reach of one that
    still stands: a hop out of it at once. (Now checked only before a
    strike and for the waiting spot.)
  - A Battlecruiser with nothing covering it comes into view: the
    strike at once.
  - Enemy fighters in view outnumbering ours: back at once.
- Norway's drops next: the drop zone read as the Dropships come near;
  a turret, a bunker or many men there: unloaded short of it, or turned
  back. Dropships lost on the way: the rest turn back.
- Later, with new eyes: health bars (a hurt unit pulled back, fire on
  the weakest enemy), tanks in siege mode (kept out of their reach),
  Dragoons and Goliaths (they shoot up).
- Each reflex is written in the log with the time from the look to its
  order. The test bench reads each sign off the recordings and says
  when the reflex would have fired, so one that fires on a sign that
  is not there is found before a game.
- Done when: in a live fight every sign is answered within 0.3 s of the
  look that shows it, and on the recordings no reflex fires on a sign
  that is not there more than once in twenty.
- From the owner: little. What comes first when two signs disagree (a
  Battlecruiser uncovered while Scouts are falling), if the order given
  here is not right.

### As built (29 November 2026)

One runner for every country (`bot/reflexes.py`): a reflex is a sign
read off a look and an answer. At every look of a fight they are tried
in their order; the first whose sign shows, and whose answer could be
given, fires, then rests a moment. Each is written in the log with what
it saw, what it did and the time from the look to its order, and the
air report sums them up.

**The owner's rule for fights (29 November 2026).** A fight is not left
because Scouts die in it, nor taken because the numbers look even: it
is taken when the bot thinks it wins the trade, and left when it does
not, to wait for another opening. One of his fighters is worth more
than one of ours, one of his Battlecruisers more than four of ours, and
numbers count ("10 of his Scouts against my 5: a 1:1 kill ratio is not
achievable"). For the drops: turrets and bunkers are only a minor
factor, his marines and Firebats the main one; when the zone is not
safe, wait for another opening.

**The trade** (`bot/trade.py`, shared): the fight is played out in a
small simulation, a tenth of a second a step, both sides firing at one
target at a time, every shot after armour and the damage type's share,
until ours have nothing left to shoot (20 s at most) and then two
seconds more under his fire as they pull out. What he loses is what of
his dies; what we lose is what of ours dies and the hurt to the rest.
Numbers count as in a real fight by themselves: the larger side kills
faster while it is hit by fewer. One fight takes about 4 ms.

The units are this map's, read from its file with each side's upgrades
at the start, and checked against a reader's shot-by-shot count of the
same fights (the simulation gives the same survivors). Ours: a Scout
("Light Fighter") 220 and 40 shields, armour 5, two missiles of 22.
Germany's: the fighter is a hero Scout ("German Messerschmitt"), 200
and 80, armour 5, two of 27, so one for one ours lose and break even at
about 1.15 to one; the Battlecruiser is a hero ("Battleship"), 850,
armour 5, 70 a shot at aircraft (not the ordinary 700 and 50 the notes
had used); his Infantry 50, armour 3, 16 a shot, reach 5; a turret 500,
40 a missile four times a second; a bunker ("Fortification") 500,
armour 5, four Infantry inside two tiles further; his "Medium Tank" is
a Dragoon, 50 a shot at aircraft, and his flame troops are swapped for
a "Heavy MG Infantry" that shoots aircraft (neither is read on the
screen yet). The Yamato every player has researched is not counted
(the owner, 4 December 2026). Values: our Scout 1, his Messerschmitt
1.5 and Battleship 5 (the owner's "more than"), the rest by price
against a Scout's 800 (proposals). Both sides' fire finds its target
alike (0.8, a proposal until games measure it).

What it says, with them: 5 Scouts against his 10 fighters 0.3 (back
off), against 5 0.6 (his are the stronger), against 4 1.6 (go); 8 on a
lone Battleship 8.6, on four 1.25 (go: trial 45, as the owner asked),
12 on four 4.4; trial 47's strike beside a turret and a bunker 0.8 with
six Scouts, 1.3 with eight; trial 42's fifteen at two fighters over
twenty marines 0.3; trial 41's seven after two ships into an army 0.

A reader of the recordings found 17 real air fights in trials 40 to
47: every one in which the Scouts closed with Germany's mass was lost
within seconds (five or six Scouts lost three to six in 2 to 3 s), and
both strikes' ships lived; one picture shows fewer of his shooters than
fire. So his units on the minimap near a fight (his colour, his
buildings and the beacons left out) counted as men where the screen
showed fewer, a man a pixel (a proposal). Since step 7b.3 they do not:
the owner, 4 December 2026, "don't count men from mini map dots"; men
are counted only where the camera sees them (in trial 47 the floor had
added 646 men where the screen read 96, his tanks and the buildings in
view among them).

Russia's air, at every look of the dogfight:

1. **A Battlecruiser worth the trade**: the strike, decided by playing
   it out against what stands round the ships (his men under them, his
   fighters beside them, his guns within their reach), in place of the
   fixed odds, men, fighters and guns it had; it goes at 1.2 and stays
   while the trade is at least 1.0. Said as a reflex when it begins.
2. **The trade against us** (the reflex): the fight by the fleet,
   played out from what is seen near it, below 1.0 on two looks
   running: back a set six tiles, away from his middle and toward the
   massing place, out of the guns' reach, and a wait of 4 s with no hop
   toward him, no target and no strike (the step back used to stop at
   our front, and the next hop undid it). While the trade stays bad it
   fires again after its rest.
3. **No advance into a bad trade**: a hop toward him, a target the
   model named, or the plain attack without the model, only where the
   trade at that spot is at least 1.2; else the fleet waits for another
   opening (said in the log). His fighters are attacked first when the
   trade against them is ours (`air_first`; before, a fixed two to one
   each way). A bunker the model names is mostly left alone: in this
   map it shoots back hard and takes the Scouts' guns badly.
4. **Losses as evidence**: Scouts lost on the keys (counted every 4 s)
   faster than what is seen explains are put down to an enemy the eyes
   cannot read (his Dragoons, "German Medium Tank", 45 a shot at
   aircraft; Goliaths; Italy's men) and reckoned in the trade for 8 s.
   They are no longer a step back by themselves (the owner).

What is counted near the fleet: his fighters, Battlecruisers and men
read off the picture (of his men 0.7 taken as shooting at aircraft:
marines, not Firebats; a proposal), each within its own reach and two
tiles, and his turrets and bunkers whose place shows his colour on the
minimap, the computer player's beacons left out (on the recordings they
made most of the map's guns read as standing). Patches of his colour
the eyes named nothing at count as men only on stand-in pictures: on a
whole screen they include blood (trial 45's "16 enemy near").

**The test bench** reads the reflexes off the recordings: every picture
of each logged dogfight (Russia) and of each drop's flight out (Norway)
by the reflexes' own signs, in their order, with their rests, the
panel's key emulated from the bot's logged keys, the log put on the
recorder's clock (the log runs 0.25 s ahead), our Scouts as the board
counted them (before the board, as counted on the screen: trial 46's
own count was wrong). Over the eight Russian recordings held (trials 40
to 47: 15 dogfights, 996 pictures):
- the strike holds off every time beside Germany's guns in the first
  minutes (trials 40, 41, 42, 45 and 47 at about 2:00; trial 47 lost
  its Scouts there);
- it goes for a ship standing alone, or nearly, six times (trial 45 at
  12:11 and 12:19, trial 46 at 13:53, trial 47 at 1:58, 7:02 and
  11:35);
- "the trade against us" fires 23 times in four games: under his
  fighters, over his men, under bunkers (some perhaps destroyed: no eye
  reads turrets and bunkers on the screen yet). Damage that does not
  kill counted against us, shields too, so 3 Scouts did not stay to
  kill a lone marine (0.8). Since the owner's answer of 4 December
  ("Shield should never count") only the hurt to the hull counted, and
  they do (12); since the answer of 5 December ("No hull damage should
  not count") only what dies counts.
Norway's drop signs fired on none of the three drops held.

Norway's drops, by the owner's rule above (docs/norway-notes.md, 4
December 2026): the landing is a trade, our men aboard and our allies'
near the drop point against his there as the minimap shows them, a
bunker as two men, a turret nothing. On the way, the trade under 1.0
on two looks: the Dropships wait 12 tiles from his men, out of the
guns' reach (looked for back along the whole way home, away from all
his men on the minimap); while they wait, 1.2 or more on two looks with
the zone in sight: they land; no opening in 90 s from the drop's first
wait: home with the men aboard. A third of those that flew lost, on two
counts: the rest turn back; none shown on their key on two counts: the
drop is over. Those that fly are on a key of their own, and only a
panel that shows Dropships alone is given their orders (an emptied key
leaves the old selection on it). On the three recorded drops nothing
fires (his men there: 0, 0, 3 to 5; ours with Russia's: 96 to 157).

The owner answered the open numbers on 4 December ("The owner's
answers after step 7", below): the values, the fire's 0.8, the 1.2 and
1.0, the bunker as manned, and for the drops the seat as a marine, the
men landing at once, the 12 tiles and the 90 s, all kept; shields no
longer counted as lost; and no man counted from a minimap dot (a man to
a pixel goes, step 7b). Whether the hull's hurt counts was answered on
5 December: it does not ("The owner's answers after step 7b", below).
Still open: an eye for turrets and bunkers on the screen, and for his
Dragoons and Heavy MG Infantry; while the fleet rests (nothing near),
looks are 1.5 s apart.

## The owner's answers after step 7 (4 December 2026)

Asked when step 7 was built; the owner's words are quoted. What follows
from them is step 7b (the order of the work, below). The owner answered
every check; whether hull damage counts (17) waited for a word, which
came on 5 December 2026: it does not.

Norway, home attacked:
1. "If Norway notices that Red Battlecruisers are in Oslo, fully load
   the drops (however it must make sure teal or brown participate -
   otherwise don't get involved in defending Oslo). Otherwise it can
   walk and drop." With Germany's Battleships at Oslo nobody walks into
   them: the Dropships are filled and drop at Oslo, and only if the
   UK's (teal) or Russia's (brown) troops fight there; if neither does,
   Norway keeps out of the Oslo fight and carries on with its plan (the
   owner: "Norway would continue normal plan"). Without Battleships the
   men walk there, and full Dropships drop there too. The Battleships and
   the allies' troops are looked for with the camera at Oslo (the owner:
   "that is ok").
2. "It should stop until enemy is gone": the loading waits while he is
   there (as built), except to fill the Dropships for Oslo.
3. A round every 6 s, four boxes a round: "it should be enough".
4. 1.5 s of sightings before a raid is believed: "should be ok".

Norway's drops:
5. Go at 1.2, hold back under 1.0, wait 12 tiles off, home after 90 s:
   "ok for now (just make sure that if Russia's hit happens to dissipate
   that it should also leave)". Before the landing, a drop turns home
   at once when Russia's attack at the drop point has gone, not after
   the 90 s. Men already landed are not fetched again (the owner: "No,
   Dropships should not come back and pick up").
6. A bunker as two men, a turret as none, a seat as a marine, the men
   landing at once: ok.

Norway, when things go wrong:
7. The Barracks landing at home when Finland is not taken: ok.
8. The second attack on Finland "should start after the map's 48
   marines arrive at 2:31": as built, about half a minute after they
   come, once the Vultures are taken off and the men are at Kiruna (the
   owner: "it should be fine").
9. "Norway should be able to build up to 12 Dropships. It should go
   with what it has whenever Russia decides to hit east." Dropships are
   ordered until twelve are out (it was nine); Russia's word goes with
   whatever is loaded, never waiting for more Dropships (still 25 s
   after the word, so that Russia's men are there first). An ally's
   other orders, while the Dropships have not come back: four or more,
   as built (the owner: "have it check first").
10. The catch-all acts ("Sure"; "have Norway tell the allies in chat"):
    the allies read "Norway: {job} failed; holding what we have." (the
    line as it was put to the owner; the why stays in the log, as the
    chat takes 60 characters).
11. The table: "Everything seems good", but a lost Barracks, Command
    Center or Starport is rebuilt (the bot tries to), not given up.

The trade (`bot/trade.py`: Russia's air and Norway's drops):
12. The values stay as they are. (Raising his units' values makes the
    bot commit more readily; raising our Scout's, less.)
13. The fire 80 % effective on both sides: ok.
14. Men are not counted from minimap dots. The minimap still serves to
    notice things (who holds a city, the enemy by our buildings,
    Finland), but men are counted only where the camera sees them:
    Russia's air drops its "a man a pixel" floor, and Norway's drop zone
    is looked at with the camera before the landing.
15. 1.2 to go in, 1.0 to stay in: ok.
16. A bunker reckoned as manned, four men's fire: ok.
17. "Shield should never count (also I don't think hull damage should
    count either if that makes it easier for the AI to calculate and
    respond quicker)." Shields are no longer counted as lost. Counting
    hull damage costs no time (the fight's estimate takes about 4 ms
    either way), so it stayed counted until the owner said otherwise,
    on 5 December 2026: "No hull damage should not count."

### Step 7b: the order of the work

Each part with its tests, the bench, and a build:
1. The trade: shields not counted (both countries). Done: what one of
   ours lost is all of it if it died, else the hurt past its shields as
   a share of its hull (`trade.lost_share`; `HULL_LOST` turns the hull
   off). On the bench only Russia's trade lines change, by a tenth or
   so, and one "the trade against us" goes: 3 Scouts on a lone marine
   (trial 47, 11:56), now worth staying for. Norway's drops do not
   change (marines and Dropships have no shields). Since 5 December
   2026 the hull's hurt is no loss either (the owner's answer 1 after
   step 7b, below): only what dies counts, `lost_share` and `HULL_LOST`
   are gone.
2. Norway: twelve Dropships; Russia's word goes with what is loaded;
   the catch-all acts; the confirmed rows marked so in the table. Done
   (docs/norway-notes.md, 4 December 2026): twelve and never more, the
   Starport's queue reckoned at its fullest (it cannot be read) and
   taken for empty when the count has stood still for 75 s of regular
   looks; the catch-all
   stops the failed job and tells the allies "Norway: {job} failed;
   holding what we have."; the Starport lost and the Barracks lost stay
   proposals until 7b.5.
3. Men counted only where the camera sees them (14): Russia's air,
   and Norway's drop zone looked at with the camera; the drop leaves
   when Russia's attack there has gone (5).
   Russia's air: done. Its trades (the strike, the trade against us,
   a target's, a hop's) count his men read on the screen only
   (`minimap_men` is gone). The bench never had the floor in its
   replay, so it shows no change; a reader of trial 47's two dogfights
   found that without it the back-off rule changes on 19 looks and the
   go rule on 18, bolder, as the floor had counted his tanks and the
   buildings in view as men. What shoots at aircraft and is not read
   (Germany's Dragoon and Heavy MG Infantry, Italy's marines) is left
   to the hidden-loss reckoning.
   The allies' men on the screen: done (`live.allies_seen`, Russia's
   brown read strictly and the UK's teal; docs/eyes-notes.md).
   Norway's drop zone: done (docs/norway-notes.md, "the drop zone
   looked at with the camera"). The Dropships leave at once; the zone
   is looked at with the camera as they go and every 1.5 s while they
   fly out or wait, and the landing's trade is what those looks see
   within 8 tiles: his men, tanks, Battlecruisers and fighters against
   ours aboard and our allies' men, a circle round every building of
   the map left out. The model's count of the zone is gone. The minimap
   still notices where Russia's front is, where to wait, whether his
   bunkers stand.
   The drop leaves when Russia's attack has gone: done. A drop for
   Russia's word, where three or more of its men were seen at this
   drop, turns home with the men aboard before landing when fewer than
   three are seen there and 7 tiles on toward the city, on two looks
   running. Landed men are not picked up. The numbers are proposals.
   Since 5 December 2026 a drop an ally orders ("@N drop") turns home
   the same way (the owner's answer 2 after step 7b, below).
4. Oslo with Germany's Battleships (1): the camera at Oslo, his
   Battleships and the allies' troops read on the screen, and the
   drop at Oslo.
   The camera at Oslo and the owner's rule: done (docs/norway-notes.md,
   "Oslo with Germany's Battleships"). While the enemy is at our
   buildings by Oslo the camera looks at Oslo every 4 s, before any man
   is sent there, and reads his Battlecruisers and our allies' units in
   the place's box. Battlecruisers and the allies there: nobody walks;
   the Dropships are filled and drop at Oslo; the drop turns home if
   the allies leave before it lands. Battlecruisers alone: Norway keeps
   out of Oslo and its plan goes on. None: the men walk and the loaded
   Dropships drop at Oslo too. Two rows of the table; the numbers are
   proposals.
   Since 5 December 2026 an ally's word to go heard meanwhile goes
   first, also while the Dropships are filled, and Oslo is taken up
   again when they are home (the owner's answer 6 after step 7b,
   below).
5. A lost Barracks, Command Center or Starport rebuilt (11): what the
   map needs for each is checked first (money, a place, an SCV, and
   for the Starport whether a Factory must stand).
   Built, not played live (docs/norway-notes.md, 5 December 2026,
   "lost buildings rebuilt"). "The Barracks lost" and "the Starport
   lost" now rebuild, and a row "the Command Center lost" does the
   same: one at a time, the Barracks, the Starport, then the Command
   Center (first when the Barracks needs it or fewer than two SCVs are
   left); the money at once if it is there, else from the next tax,
   before marines and Dropships, nothing kept between taxes; where it
   stood unless the board sees the enemy there; one SCV alone; never
   clicked or keyed while it is built, and never an Esc while one may
   be selected; the new Starport landed on Murmansk's tower, or with
   none there landed back to build one; the Factory lost, the Starport
   given up; three tries, then given up; each said in chat. The
   numbers are proposals. Reviewed a second time the same day (the
   notes, "The second review of step 7b.5"): no Esc of any job on a
   building being built, a late read of the SCVs' key, the minerals
   read off the screen, a standing building not given up, the new SCVs
   found by sight. Reviewed a third time (the notes, "The third review
   of step 7b.5"): each building placed is guarded until it is seen
   standing; an Esc only once the screen shows what was selected; an
   empty selection is not a building's Cancel; the marines' and
   Dropships' keys wait for the game's answer. The bench now runs the
   "is gone" signs over the recordings (none named, none should have
   been); the game's bars on the minimap could make two uneven looks
   name a standing building gone, so a building is now named gone only
   when every look over 12 s shows none of ours, three at the least.
   Reviewed a fourth time (the notes, "The fourth review of step
   7b.5"): a Barracks or Starport with five in its queue is no longer
   read as lost (this fault is in the build before the step as well);
   the hands' time is not taken from the game's answer; a click after
   a mode's click may have selected the building; a building left half
   built is guarded for as long as it is there; a held Esc is always
   followed by a let-go; a black picture lets no Esc through. A test
   of random inputs is kept.

### The owner's answers after step 7b (5 December 2026)

Eleven questions were put after step 7b; the owner answered them all.
Each with what was done is in docs/norway-notes.md, "The owner's
answers, 5 December 2026" (brought up to date as each is built). In
short:
1. Hull damage does not count in the trade: built (only what dies is a
   loss, both countries).
2. An "@N drop" also turns home when the attack there has gone: yes.
   Built: an ordered drop is watched as one for Russia's word is
   (Russia's men at the drop point, seen there at this drop and then
   gone).
3. At Oslo the UK's planes count as allies: confirmed as built.
4. Men already walking to Oslo are called back when Battlecruisers are
   first seen there: yes. Built: the job "Oslo recall", started by the
   two rows of his Battleships at Oslo: the army keys by a move, the
   men of the field (on no key) where they are seen, at the field, at
   Oslo and on the way.
5. With no Battlecruisers at Oslo the loaded Dropships drop there:
   confirmed as built.
6. Russia's word goes first while the Dropships are filled for Oslo.
   Built: an ally's word (Russia's, or an "@N drop") is not set aside;
   the Dropships go where it says with what is loaded, and Oslo is
   taken up again when they are home. A drop made again still waits
   for Oslo. Found on the way and corrected: Dropships filled at home,
   or left there full when the others flew, were taken for a drop that
   had not unloaded, and flew back to the last city.
7. With the enemy at Murmansk the new Starport is built at home with
   its own tower: yes. Built: by the camp, west of the Barracks'
   places there; not lifted; its own Control Tower (C, 500) by the
   steps the rebuild had for a Starport that finds no tower.
8. A lost Factory is rebuilt, and a new Barracks repaired: yes. The
   Factory: built. Its loss is known only by the game refusing the
   Starport's button when a Starport is to be rebuilt (it floats over
   Shetland on no key); the Starport then waits, a new row "the
   Factory lost" has an SCV build one beside the SCVs, and the
   Starport follows. The Barracks repaired: built without seeing
   damage (nothing reads a building's): a rebuilt Barracks gets one
   repair order when it stands, and one more each time the board has
   seen the enemy by it and he is gone.
9. At a tax the rebuild takes the money before marines and Dropships,
   also while the enemy is at home: confirmed as built.
10. A building left half-built is finished by another SCV: yes.
    Built for the rebuild's buildings: only Cancel on its card at two
    looks past its build time is the sign; an SCV selected alone is
    right-clicked onto its place (the building is never selected for
    it); two SCVs at most, then given up and said as before.
11. The 12 s and three looks before a building is named gone:
    acceptable; confirmed as built.

The table: the three rebuild rows are confirmed, and the new row for
a lost Factory. A twelfth question, about the numbers of the drop
zone, Oslo and the rebuild, is not answered: they stay proposals.

### The owner's answers of 11 December 2026

Six more, about the retake of Finland and the chat (docs/norway-notes.md,
"The owner's answers, 11 December 2026").

- Confirmed as built: 24 men and a count every 20 s for going again
  (the row "Finland not taken again" is no longer a proposal; no row
  is); the 25 s after "gone east" counted from when the line was
  written; an ally's order cutting short the work at home.
- Nothing to build: with Finland not taken, Norway does nothing with
  its Starport and Dropships.
- Built: the men made while a retake runs follow in groups (the job
  "Finland followed"). A dozen or more seen at the gathering places
  north of the forming point, counted every 20 s, are boxed and each
  box ordered along the retake's way; a group is given its 40 s in the
  failure test and none is sent in a retake's last 40 s
  (`FOLLOW_GROUP`, `FOLLOW_LOOK_EVERY`, `FOLLOW_LAST`, proposals).
  Untried live (docs/norway-notes.md, "The owner's answers, 11 December
  2026", C).
- **A later step: Norway's air.** Asked whether the fighters should go
  with a retake, the owner said no: Norway "needs to control its air
  similar to Russia. Its air has its own priorities and tasks." So the
  fighters stay out of the ground's gatherings, and Norway's air is to
  be controlled as Russia's is (docs/air-overhaul-plan.md: knowing
  where the fleet is, fighting without throwing it away, short turns
  of its own, knowing what shoots air), as jobs of its own under the
  chooser. What its priorities and tasks are for Norway is still to be
  asked of the owner; nothing of it is built or begun.
  *Since built (11 December 2026), untried live: the owner gave the
  tasks (the UK's air near Norway, a player's call, the escort of far
  drops), and the job "air" (`bot/norway_air.py`) does them;
  docs/air-overhaul-plan.md, "Norway's air: as built".*

### Oslo after trial 74

Three of the owner's points after trial 74 (docs/norway-notes.md,
"Trial 74 (11 December 2026): Oslo: the mines, the depot that retakes
the city, the men aboard again").

- Built: a new sign, `oslo_cleared` (the enemy has been at our
  buildings by Oslo and the board sees him there no more), and a row
  of the table, "Oslo cleared of the enemy", confirmed since it only
  carries out the owner's words. It starts two jobs. "Oslo reload":
  Oslo looked at every 6 s, and once it is seen clear of his units the
  men of ours seen there are boxed and sent back to the field in
  Finland, where the loading puts them aboard. "Oslo depot": with
  none of our buildings at Oslo believed standing (none of our colour
  at any of their places for four looks of the board running), one
  SCV builds a supply depot inside "Oslo 1000", which retakes the city
  by the map's rule.
- Built: the mines at Oslo are ordered on ground seen free in the
  trial's pictures, and each is checked by the number of mines on its
  Light Tank's panel; one seen not laid is ordered again elsewhere.
- Not done: the Dropships flying to Oslo to load the men there (they
  walk back); the map's line "Oslo 1000" used as the sign that the
  city is held or lost; a building of ours hidden under units of ours
  standing on its ruin is still believed standing. Every number is a
  proposal. Untried live.

## Phase 4: Russia on the same pieces

- Massing, the hit, the air, tax, defending home and the upgrades as
  jobs under the same chooser. The hit's boxes stay one job with many
  short turns.
- The air gets its turns between the ground's (the air plan's biggest
  open point). This needs the owner's rule changed: no air steering
  while a hit is sent, no ground orders while the air fights.
- Done when: the longest stretch without an order to the fleet in a
  fight is under five seconds, and a hit is sent no slower than now.

### Step 8: the order of the work

Written 11 December 2026, on the code as it stood at 9b8a391. Of the
owner's rule on air and ground taking turns, one half is changed: his
aircraft over our army are fought by the fleet when the trade is ours,
though the ground gets no order meanwhile ("yes the bot should control
the fighters to fight them"); when the trade is not ours the fleet
waits behind the army ("they should wait behind the army", as built).
The other half, no air steering while a hit is sent, still stands;
stage 8.7 needs the owner's word on it (the questions, below).

**Russia's script as it is** (`run` in `bot/trial.py`): eight steps
once; the first massing (`wait_for_mass`, a loop); the first hit; then
for the rest of the game the massing (`build_big_mass`, a loop of some
twenty steps a pass), a hit, the buildings flown after it. The chat and the board are read inside every picture
taken (`Listening`), so an ally's order is carried out in the middle of
whatever step took the picture. The fleet is worked in four places:
its upkeep and the steering once a pass of the massing, a move off
troops about to be boxed, and the dogfight, a block of up to 60 s
inside the hit, during which nothing else is done.

**The jobs**, named from what the code does, in the script's order.
"Sign" is how the bot can tell; a sign the log has already is named.

| Job (the step now) | Done | Failed, and the sign |
|---|---|---|
| opening chat (`opening`) | "set to allies" | the Messaging window still open on the next picture |
| upgrades (`upgrade_step`), all game | "all upgrades completed" | "given up after" (exists); no money for a round |
| the gun's keys, fleet keys (`key_moscow_ha`, `build_fleet`) | "N Scouts and 1 Heavy Artillery on key 9" | a key that holds no Scout at its first count |
| scout (`send_scout`) | the board's "the map gives" for the Middle East, or the money's jump | no such line by 1:00 |
| marines (`train_everywhere`, `spread_at_mass`), all game | never | "marines started at" fewer than half the barracks, twice running; supply full is not a failure |
| first orders (`first_orders`) | "starting army: N groups ordered" | fewer than half the starting army's pixels at the mass 30 s later |
| first mass (`wait_for_mass`) | the gate says go | none (it goes at its time) |
| new Scouts, air upkeep (`collect_new_scouts`, `air_upkeep`) | never | "no Scouts to be seen near" three upkeeps running; a key's count at 0 |
| ally's air (`follow_ally_air`; "@R bring air") | "@R return air", or the pinged place clear | "can't find ping"; the ally's air not found for a stated time |
| idle groups, front, choke, Balkans (`gather_idle`, `advance_front`, `clear_choke`, `sweep_balkans`) | never | "a body has not moved after 3 orders" |
| the mass counted, the gate (`build_big_mass`'s own lines, `team_gate`) | the gate says go | "no money", or the count not growing for two rounds with supply not full |
| recall, defend home (`recall`, `defend_home`) | the enemy gone from the mass or from Russia on two looks | his pixels there growing while ours fall |
| the battle judged, fight (`Battle`, `fight`) | "reached" | "is being lost": the hit's own verdict; the board's "our losses by" sooner |
| tax (`tax_rounds`, `tax_with_hit`, `flights_after`) | the ledger's "more than Russia's own cities" | a building not landed (`check_landed`); "did not start an SCV"; "the command centre ... was not found" |
| the allies' tax and upgrade orders (`tax_order_step`, `upgrade_order`) | said in chat already | said in chat already ("couldn't tax") |
| the general (`consult`) | never | "refused", the spending cap (exist) |
| hit (`hit`: the keys, the fleet staged, the boxes view by view) | "the ground and the fleet sent" | fewer than `MIN_HIT` men sent; the views found empty |
| air (`steer_fleet`, `fleet_guard`, `fleet_aside`, `park_fleet`) | never | "half the Scouts lost"; "the trade by ... is not ours" on every look of a hit |
| dogfight, strike (`dogfight`) | "no enemy left near the fleet" | "out of sight"; "dogfight lost"; "without cover" |
| the allies' orders (`hear`, the `Team`'s callbacks) | each said in chat | "I can't find that place" and the like (exist) |

**The first situations** for `data/answers_russia.json`, each a
proposal until the owner confirms it, written down only at first. The
first four are phase 0's and are named in the log since phase 1; the
others are what the trials showed (docs/air-overhaul-plan.md).

| Situation | Known by | Proposed answer |
|---|---|---|
| two hits lost in a row at one front | `lost_hits` (exists) | the next hit to the other front; if that too is lost, wait for `BIG_HIT` |
| the enemy at the massing place | the board (exists); `recall` acts on it already | as built; a hit being sent is finished first unless the mass is being lost |
| no money for a round (for two minutes since the owner's answer of 12 December 2026, below) | the board (exists) | tax first: a building to every clear city; no upgrades, no Scouts meanwhile |
| the fleet down to a few | the keys' count (exists) | it stays parked until the factories have refilled it to a stated least (proposed: 8) |
| the hit is lost early (taken out on the owner's answer of 12 December 2026, below) (trial 48: the board named hit 1's losses 21 s after the first box; the play gave it up two minutes later) | the board's "our losses by" at the hit's front, with the battle's verdict not yet "losing" | the rest of the mass is not sent after it; the fleet waits behind |
| his fighters gather where the army is going (trial 48: 23 of 43 Scouts lost at Munich; the schedule said so 28 s before, the board saw 25) | the schedule's line for the place, or the board's fighters in view there (the board's only since the owner's answer of 12 December 2026, below) | the fleet is not steered there: it waits behind the army until the trade there is ours |
| his aircraft over our army, the trade ours (the owner, 11 December 2026) | the steering's picture and trade (`steer_trade`) | the dogfight starts; the ground gets no order meanwhile |
| a dogfight has ended (trial 48: 34 s with no order) | the job's end | the plain move to its waiting spot behind the front |
| the tax's SCV not started on three tries | the log's sign | no more tries this game; buildings only; the allies told |
| nothing listed fits | a job failed and no row covers it | hold, keep making men, tell the allies |

**How the air gets its turns.** The air becomes one job, "air", whose
turn is one look at the fleet and one to three orders (a plain move
over the army or behind it, a Hold, a target), about a second, and
which says itself when it is next due: every `AIR_FOLLOW_EVERY` while
the fleet is out and nothing is near, every 2 to 3 s while his units
are near it. When it is due it is raised, and cuts into the ground's
job at that job's next cut point: between two bodies fetched, between
two groups sent on at the front, between two buildings of the tax, and
(stage 8.7) between two boxes of a hit. After a cut the ground's job
takes its view again and plans its boxes on a new picture, as it does
for every view now. A dogfight is the same job with the hands kept
(the owner's ruling): it is started by the situation above, lasts
while the trade is ours and his aircraft are there, and ends by its
own tests.

**`bot/jobs.py`: what is used as it is.** The job (applies, done,
failed, once, whole), the passes in the script's order, the prologue,
a raised job cutting in at `cut(st)`, the table of answers with its
actions (stop, hold, raise, start, say, set), written down only or
acting, a table that does not fit refused whole, the log's "jobs:"
lines and the summary.

**What Russia needs that Norway did not.**
- A script in parts (opening, first mass, hit, mass, hit, ...), not
  one loop: the jobs of a part apply by the part the game is in, and
  the hit is a job the gate starts. `applies` carries it; nothing new.
- Steps that keep their place between turns. Norway's long steps
  could be left at a cut point and entered again; `hit` and `dogfight`
  hold theirs in local variables (the views left, the sweep, the hops
  and counts). They are turned into steps that are resumed, each
  resume one turn. A small addition to `bot/jobs.py` or Russia's own.
- A job that raises itself. In `bot/jobs.py` only an answer raises a
  job; the air is due by the clock and by what is near the fleet. An
  urgency a job gives itself is added (the plan's phase 3 had it; it
  was not needed for Norway).
- The massing's own state (`need`, the readings, what was tried) is
  local to `build_big_mass` and moves into `State`.
- The allies' orders are carried out inside whichever step took the
  picture. Moving them to a job's turn changes the play, so it is a
  stage of its own, not part of the move.
- Russia's jobs go in a module of their own (as `bot/norway_air.py`),
  not into `bot/trial.py`'s 8,000 lines; `bot/trial.py` keeps the steps.

**The stages.** Each with its tests, the pins and the bench; Russia's
play is the same until the stage that says otherwise.
1. **8.1 The play pinned.** Done: `tests/test_russia_pins.py`, below.
2. **8.2 The script on the jobs, a pure move.** `run`'s steps and the
   two massing loops become jobs under `jobs.Jobs`, every turn the
   step as it is; the hit, the flights and the dogfight run whole.
   Checked: the pins the same event for event, "jobs:" lines apart;
   the bench 0 changed. *Built 12 December 2026 (below).*
3. **8.3 Done, failed and the signs, in the log only.** The tests of
   the table above and `data/answers_russia.json` with every row
   written down only. Checked: the pins the same; each sign forced in
   a simulated game says its line; the signs run over the recordings
   of the trials held, where each should speak (hit 1 of trial 48 lost
   early; Munich) and nowhere else. *Built 12 December 2026 (below);
   the signs spoke where they should and, two of them, elsewhere too.*
4. **8.4 The hit and the dogfight in turns, nobody cutting in.** The
   resumed steps, a cut point between views and between boxes. Still
   a pure move: the pins the same. *Built 12 December 2026 (below).*
5. **8.5 Air turns outside the sending of a hit** (the air plan's
   phase 3, stage 1; the rule as the owner has it now). The job "air"
   with its own urgency; the dogfight started by his aircraft over the
   army with the trade ours; the move to the waiting spot when a
   dogfight ends. The first change of play: the pins written again,
   and read: the ground's inputs are the same in the same order, only
   later by the air's turns. Done when, in the simulated game and in
   the air report of a live game: the fleet gets an order at least
   every 5 s while his units are near it outside a hit's sending, and
   a pass of the massing is no more than a stated margin longer
   (proposed: a fifth). *What of it needs no word from the owner
   (8.5a: the massing's steps in turns, the look-again after a cut,
   the air's urgency said only) built 12 December 2026 (below); the
   air does not cut in yet.*
6. **8.6 The faster look and following our own units.** The fleet
   found by the selected Scouts' life bars on the screen (as Norway
   finds its Dropships; `bot/air.py`), Ctrl+C only when they have
   left the view; with nothing near, the Scouts follow one of our own
   units by a right-click on it. Makes a turn cheap (a find is 0.78 s
   now) before turns are taken from a hit's boxes. Needs real pictures
   of selected Scouts from the recordings.
7. **8.7 Air turns while a hit is sent** (phase 3, stage 2). Needs the
   owner's word. Done when: phase 4's (under 5 s without an order to
   the fleet in a fight; a hit sent no slower than now, within a
   stated margin).
8. **8.8 The answers act**, a row at a time, each with its failure
   forced in the simulated game and the play the script's key for key
   until the situation is known (as Norway's 7.5 and 7.6). The allies'
   orders moved to a job's turn belongs here.

**Stage 8.1 as built.** `tests/test_russia_pins.py` plays seven setups
and holds every key, click, box, picture taken and log line with its
time (`tests/data/russia_pins/`, one file a setup; `python3 -m
tests.test_russia_pins --write` writes them again).
- Five whole games by `run` in the pretend game of
  `tests/test_trial.py`: the game as it is (480 s: the opening, the
  fleet's keys, two hits with the fleet staged and the dogfight
  looked for, the army sent on to Paris and Madrid, the buildings
  flown, the massing's passes); the first-minute hit (150 s); the
  dogfight switched off and the screen off the other way (200 s); a
  scripted general saying hit Romania (300 s: the Balkan road, its
  group orders and chat); and one of each of the allies' orders
  handed over at set times (330 s: commands, status, wait, upgrade,
  hit balks, tax, mass at a city, bring air, return air, hit a city,
  reset).
- Two dogfights on the scripted looks of `tests/test_fleet.py`: hops
  with Holds and a target picked; the strike on Battlecruisers.
- **Pins that look at the steering.** The two dogfights are nothing
  else. Every whole game has the fleet's orders in it (staged beside
  the mass, steered over the army, moved off troops, parked, and the
  dogfight's search for a fleet the pretend game never shows). A
  change to the steering or the dogfight moves these and they are
  written again; the files moved say which.
- **What the pins cannot show.** The pretend game draws squares: no
  Scout, enemy, money or supply is ever seen in it, so the fleet is
  never found, counted or fought with in a whole game, the tax's SCV
  never starts, no hit is judged lost and no enemy comes to the mass.
  The screen answers at once, so nothing of the timing against a real
  screen is held. A pin says the bot gives the same inputs to the same
  pretend game, no more; the bench and a live game say the rest.
- The first hit's times are held too, with 1.5 s of slack, for pins
  written again after a meant change.

**Stage 8.2 as built (12 December 2026).** Russia's script runs under
`jobs.Jobs`, moved without a change of play, on the code as it stood at
829caea (with the fight over the army in it).
- **The two massing loops are steps** (`bot/trial.py`). A pass of
  `build_big_mass` is `MASS_STEPS`, 24 steps from "the game's time" to
  "pause", each the lines it was; what were the loop's local variables
  are a `Massing` on the state (`st.massing`), and what one step works
  out for the next (the pass's picture, the supply, the count, whether
  the hit is ready and where) is kept there too. A pass of
  `wait_for_mass` is `FIRST_MASS_STEPS`, ten steps, with a `FirstMass`
  (`st.first_mass`). A step that ends a massing (the gate's go, the
  minimap gone, the time up) says so in `left`, and the steps after it
  are not run. Both functions are kept as a massing alone, pass after
  pass of the same steps, as their own tests call them.
- **The jobs** (`bot/russia_jobs.py`, new): the opening's eight steps
  are the prologue, once each. Then, in the order of a pass: the first
  massing's steps, its end, "first hit", "first flights", "the massing
  begins", the massing's steps, "the massing ends", "hit", "flights",
  "tax with the hit", "last looks": 51 jobs. A job is due by the part
  the game is in (`st.part`), and the job that ends a part names the
  next, so a pass of the chooser is one pass of the massing going on,
  and the hit and the flights come in the pass in which the gate said
  go, as they came straight after the loop. `run` keeps the setup and
  the end (the lessons, the reports) and hands the script to
  `russia_jobs.play`. A part in which no job is due is an error, not a
  loop for ever.
- **Whole, as before:** the hit with the dogfight inside it, the
  flights, the tax with the hit, the opening's steps, a round of the
  barracks, the pass's pause.
- **`bot/jobs.py` is not changed.** There is no table and no job has a
  test for done or failed, so nothing is raised, stopped or cut: 8.3.
  Russia's play still does not read the board.
- **What the log gains**, all under "jobs:": each job's first turn,
  the summary at the end, and for a step not marked whole a line (once
  a minute a job at the most) when a turn took more than 1.5 s. In the
  simulated game with the allies' orders these were: front 22 s,
  Balkans 19 s, mass moved 18 s, tax 18 s, idle groups 12 s, new
  Scouts 4 s. They are where stages 8.4 and 8.5 need cut points.
- **Checked.** The seven pins are the same event for event, after
  each of the three steps of the move, "jobs:" lines left out. The
  suite passes (941, four of them new: `tests/test_russia_jobs.py`).
  The bench over the 35 recordings against 829caea: 0 changed.
- **Two tests changed with it.** Both read source text for the order
  of two calls (`build_big_mass`'s and `run`'s); they now read the
  massings' steps and the order of the opening's jobs.
- **Found on the way** (each as it was before the move): `SCOUT_WAIT`
  and `SPREAD_GAP` were each set twice in `bot/trial.py`, and the later
  value held for the whole file. So the Middle East's spawn point was
  left alone for 3 s, not the 150 s its line said; and the mass's
  spreading left 4 minimap pixels round a box, not 2. The owner, 12
  December 2026, asked which to keep: the play as it is. Each of the
  four settings now has its own name (`SCOUT_SPOT_WAIT` 3 s,
  `SCOUT_WAIT` 3 s; `SPREAD_SKIP` 4 pixels, `SPREAD_GAP` 4 tiles), with
  the values that were in force; nothing in the play changed.

**Stage 8.3 as built (12 December 2026).** Russia's jobs know done and
failed where the script's state can tell, and Russia has a table of
answers, `data/answers_russia.json`, read with the signs in
`bot/russia_jobs.py`. Every row is a proposal and is written down
only: when its sign comes the log says so under "jobs:", and nothing
in the play changes. Not played live.

- **The jobs' own tests** read the script's state only (no key, click
  or picture). *Done:* only the upgrades ("all upgrades completed":
  their step does nothing more then). A done test stops its job, and
  for no other job is it sure that the step would do nothing more, so
  no other has one. *Failed* (thirteen jobs): opening chat (the
  Messaging window not set to allies), the gun's keys (the gun on no
  key), fleet keys (no Scout on a key), first marines (started at
  fewer than half the barracks), first orders (no group ordered),
  first hit and hit (no group sent), upgrades (given up after three
  tries), idle groups (a body not moved after three orders), air
  upkeep (no Scout left on the keys), fight (the last hit sent judged
  lost), tax (the SCV's tries, below; a building not landed after
  four tries), the general (it cannot answer any more).
- **No test, and why.** Scout: what would show it (the map's gift in
  the Middle East) comes later than its turn. Marines: none started is
  right at full supply and while the air is out. The mass counted and
  the gate: "not growing" cannot be told from a mass just sent. The
  rest (new Scouts, ally's air, mass moved, front, choke, Balkans,
  recall, defend home, the battle judged, tax orders, the next hit,
  keys line, Middle East, the first massing's steps, flights, last
  looks) leave nothing in the state that says failed; the allies'
  orders say theirs in chat already.
- **A failure is said once.** With nothing acting, the chooser writes a
  job's failure in the log once a game and the job goes on; a step of
  the opening that failed ends "failed" where it ended "done" (it
  would not run again either way). The table's situations are said
  each time they come, and "over" when they go.
- **The signs** (words while the situation stands): the board's four
  alarms as the board believes them (two hits lost in a row at one
  front; the enemy at the massing place; no money; the fleet down to a
  few); *the hit is lost early*: a hit is out, the board has our men
  falling fast at a place forward of the massing place (forward as
  the script itself tells it), and the hit's own verdict does not say
  "losing" yet; *his fighters gather where the army is going*: a hit
  is out, and the board has seen 8 or more of his fighters within 30 s
  at a forward place, or the map's schedule gives a side we fight 8 or
  more there (from 30 s before to 60 s after); *the tax's SCV not
  started on three tries*: three tries one after another that started
  none. Every number is a proposal.
- **The table** has eight rows: those seven and the catch-all
  ("nothing listed fits", for the thirteen jobs with a failed test).
  Each says in words what its answer is to be ("would"); "answer"
  holds only what the jobs can be told today (no upgrades while there
  is no money; a line to the allies for the SCV and for the
  catch-all), and none of it is given. Two rows of the list above are
  not in it, because the script does them itself since 11 December
  2026: his aircraft over our army with the trade ours (the fleet
  fights them there), and the fleet's move to its waiting spot when a
  dogfight has ended.
- **What changed outside `bot/russia_jobs.py`:** `bot/trial.py` counts
  the SCV's tries that started none (`scv_fails`), nothing else.
  `bot/jobs.py` and the pin test are as they were (the answers' lines
  are "jobs:" lines, which the pins leave free already). The board's
  line is left alone: the jobs' facts are not on it yet.
- **When the signs are read:** between two turns of the jobs, so not
  while a hit is being sent (20 to 85 s, whole until 8.4).
- **The signs over the trials held (40 to 48: 28 hits, 17 given up by
  the play, none that reached its target).** The two that read the
  board's losses and sightings were run over the bench's traces of
  the recordings; the two alarms that read the minimap and the money
  were replayed with the bench's own code; the rest were read from
  the trials' logs.
  - *The hit is lost early* would have spoken in 26 of the 28 hits,
    mostly within seconds of the hit being sent (98 times in all: it
    comes and goes). Every one of the 17 hits the play gave up had it
    first, 38 to 228 s sooner (half of them 100 s or more; hit 1 of
    trial 48 by 82 s). But it spoke as well in 9 hits the play never
    gave up. Each time men were dying (the supply fell); it does not
    tell a hit that is lost from one that is not, since in these
    trials men fell fast in nearly every hit. Asking for a body of 60
    minimap pixels or more changes little (23 hits). 46 more fallings
    forward could not have been read: no hit out, a hit being sent, or
    given up already.
  - *His fighters gather* would have spoken 17 times. Seen by the
    board: twice, both in trial 48 by Munich (11 and 14 fighters), and
    both times Scouts were lost within two minutes. From the map: 15
    times, at the same clock times in every trial with a hit out (8 by
    the German fleet at 6:51, 12 by Berlin at 9:36 and 12:58); Scouts
    were lost within two minutes after 9 of them, which is no more
    than chance (lines of Scouts lost are frequent). With 6 fighters
    for "many" the board's half speaks 5 times in three trials, 4 of
    them before losses.
  - *Two hits lost in a row at one front:* 4 times (trials 40, 42, 45,
    48), each true by the play's own verdicts; three came in the last
    two minutes of the trial. In trial 40 a third hit followed, to the
    same front.
  - *The fleet down to a few:* 7 times in five trials by the keys'
    counts in the logs (trial 47's and 48's own boards said it 4 and 2
    times), each a true count.
  - *The tax's SCV:* once (trial 48, its third try at 17:04); true.
  - *The enemy at the massing place:* never, and the play's own recall
    for it never ran either.
  - *No money:* never. In five trials the minerals stood at 0 to 25
    for two minutes and more between two taxes (145 s at the longest),
    but the board's rule asks for a whole round (205 s), and a tax
    that is paid always breaks that.
  - *The jobs' failures:* the opening chat's would have been said in 8
    of the 9 trials (the log's own "could not be set to allies"), a
    body not moved in five, an upgrade given up in none.
- **Checked.** The seven pins are the same event for event. Each sign
  is forced and says its line (`tests/test_russia_jobs.py`): the raid
  on the massing place and the SCV in a whole pretend game; the
  others at a desk, with a real board shown pictures and the
  chooser's own look, because the pretend game draws no money, no
  clock, no supply and no enemy on the game screen, and drawing them
  would need a hook in `bot/trial.py`. With the table and with none
  the play is the same, input for input. The suite passes (951, ten
  of them new). The bench over the 35 recordings against d1fa655: 0
  changed.
- **For the owner.** As it stands, "the hit is lost early" cannot
  carry an answer: it would hold back the mass in nearly every hit.
  It needs a sharper rule (a share of the hit's own men, sooner than
  the play's 30 %) or to be left out. The map's half of "his fighters
  gather" names a time of the game, not a place the army is at.
- **What stage 8.4 needs.** `trial.hit` (its boxes view by view) and
  `trial.dogfight` cut into resumed steps as the massings were, their
  locals in objects on the state, so that the job "hit" takes a turn
  for a view or a box and the signs are read between them (the 46
  fallings above); a cut point between views and between boxes, with
  nobody cutting in; `flights_after` and `tax_with_hit` as steps. The
  pins cover the plain hit, the keys version, the Balkan hit, the
  first-minute hit and the dogfight inside the hit. Two tests read
  the source text of `trial.hit` and `trial.dogfight`
  (`tests/test_fleet.py`) and will read the steps instead.

**Stage 8.4 as built (12 December 2026).** The hit, the dogfight
inside it and the flights after it are given to their jobs a turn at a
time. Nobody cuts in yet, so the play is the same: the pins say so.

- **How a step is resumed.** Not by objects of locals on the state, as
  the plan had it, but by Python's own means: the function is written
  as its steps (`hit_steps`, `sweep_mass_steps`, `sweep_screen_steps`,
  `dogfight_steps`, `flights_after_steps` in `bot/trial.py`), the body
  as it was with a `yield` at each cut point, and the old name runs
  those steps without a stop (`whole`) and carries them as `.steps`.
  The locals stay where they were, in the function; what the job holds
  on the state between two turns is the steps begun (`st.hitting`,
  `st.flying`). Chosen because a `yield` gives no key, click or
  picture and moves no line of the body: the 470 lines of the dogfight
  and their `continue`s and `break`s are untouched, where cutting them
  by hand into an object's fields would have been the change most
  likely to alter the play unseen. What it costs: the locals are not
  named on the state and cannot be read from outside or written on the
  board; and steps left unfinished stop where they stand (see "Before
  anybody cuts in").
- **The three helpers** (`bot/trial.py`): `whole(steps)` runs steps to
  their end; `one_turn(steps)` runs to the next cut point and says
  whether that was the end; `in_turns(fn, ...)` is how steps call
  other work: by its steps if it has them, whole and in one turn if it
  has none. So a function a test has put in another's place (the tests
  put their own `dogfight`, `sweep_mass` and `hit`) still works, and
  no test of those had to change.
- **The cut points**, named by what has just been done:
  - in the hit: "the fleet on its keys", "the men forward sent on"
    (the Balkans' sweep and the choke at its start), "the keys sent",
    "the fleet staged", "sweep" (between two passes over the mass),
    "the ground sent" (before a dogfight inside the passes, and before
    the fleet goes with the hit), "the fleet sent" (before the last
    dogfight);
  - in the boxing: "view" between two views, "box" between two boxes
    of a view (and between two boxes of the older path by the
    minimap);
  - in the dogfight: "look", between two looks of the fight;
  - in the flights: "flight", after each building flown.
- **The jobs** (`bot/russia_jobs.py`): "first hit", "hit", "first
  flights" and "flights" are no longer whole. A turn (`_turn`) begins
  the steps if none are held, runs to the next cut point, and at the
  end clears them and moves the script on. The chooser reads the signs
  after every turn, so they are now read between two boxes of a hit
  and between two looks of a dogfight, not only after the hit.
- **Left whole.** `tax_with_hit` (one building at most, and already
  one job's one turn). The dogfight begun by the steering
  (`fight_over_army`) and `into_serbia` call `dogfight` whole, inside
  a step of the massing: they run the same steps, but the massing's
  steps are not yet cut, so there is nothing to hand the turns to. The
  opening, the marines and the pause, as before.
- **The tests.** Two read source text and now read the steps
  (`tests/test_fleet.py`: the Balkan hit, the trial-42 dogfight). No
  other test of `tests/test_fleet.py` or `tests/test_trial.py` is
  changed; the dogfight's scripted looks, the fight over the army and
  the strike call `dogfight` whole and so run the steps. New in
  `tests/test_russia_jobs.py`: the work in turns is the same work
  whole, a function without steps is one turn, a job's steps are held
  on the state between turns; and the turn counts of the hit's and the
  flights' jobs.
- **Checked.** The seven pins are the same event for event; none was
  written again. The suite passes (952, one of
  them new). The bench over the 35 recordings against 7a95902: 0
  changed.
- **The turns, measured** in the pinned pretend games (the chooser's
  summary; 0 turns cut in both). A box of a hit is a turn of 0.9 to
  1.0 s (longest 1.7 s); a view's two looks and its first box 1.0 to
  1.3 s (longest 2.2 s); a look of the dogfight 0.5 to 0.7 s; a flight
  4.4 to 4.9 s. Still long inside a hit: the Balkans' sweep and the
  choke at its start (3.7 s, and 9 to 10.5 s when an ally's order is
  carried out in it) and the keys (2.5 to 3.9 s). Long outside it, and
  not touched by this stage: the front (17 to 28 s), the Balkans
  (19 s), the mass moved (18 s), the tax (14 to 18 s), the idle groups
  (12 s), the massing begun (8.5 s), new Scouts (4 s), and at the
  start the first orders (26 s) and the first marines (8 s).
- **Before anybody cuts in** (stage 8.5 or 8.7, whichever first lets
  another job's turn fall between two of these):
  - a hit resumed after another job's turn finds the camera and the
    selection as that job left them. The boxes of a view are planned
    on one picture, so a view cut into must be gone to, looked at and
    planned again, and its next box counted (what is selected then is
    the fleet, not the men); the dogfight must find the fleet again
    (Ctrl+C) and not follow the gold from its last look;
  - steps given up half way (a hit stopped by an answer) must be
    closed, so that the dogfight lets go of its listening
    (`Scanner`): a `finally` in `dogfight_steps`, and the job closing
    what it holds;
  - the massing's long steps need cut points of their own (between two
    bodies fetched, two groups sent on, two buildings of the tax); the
    same means serves, and it is again a pure move.
- **What stage 8.5 needs.** Much of what the plan gave it is built
  already: his aircraft over the army with the trade ours start a
  dogfight (`fight_over_army`), and a dogfight's last act is the move
  to the waiting spot. What is left is the job "air" taking its own
  turns between the ground's.
  - Can be built with no word from the owner, the play unchanged: the
    cut points in the massing's steps (above); the job's own urgency,
    said in the log only ("air: due, N s since its last order", at
    each cut point where it would have cut in), which measures on the
    pins and on a live game's log how long the fleet waits now and
    what the turns would cost; the look-again after a cut and the
    closing of steps given up, each tested with a cut forced in the
    pretend game; the dogfight from the steering given in turns.
  - Waits on the owner: how much longer a pass of the massing may
    become for the air's turns (proposed: a fifth); and, for the
    dogfight over the army, how long it may keep the hands (60 s at
    most now), whether the ground gets a few seconds in between or
    nothing until it ends, and whether a hit already announced to the
    allies goes at its time or waits for it. Also to be agreed before
    it is played: that the pins are written again there, and the two
    rates proposed for the air (a look every `AIR_FOLLOW_EVERY` with
    nothing near, every 2 to 3 s with his units near).
  - Not needed for it: the word on air turns while a hit is sent
    (8.7); the answers to the situations (8.8); whether the allies'
    orders may wait for the end of a turn (8.8). Until that last is
    answered an ally's order is carried out inside whichever turn
    takes the picture, the air's turns too.

**Stage 8.5a as built (12 December 2026).** The part of stage 8.5
that needs no word from the owner. Nobody cuts in yet and nothing is
done about the air's turns: the play is the same, and the pins say so.

- **The massing's long steps in turns** (`bot/trial.py`, by the same
  means as the hit; `stepped` above a function makes it its steps and
  leaves its name what it was). A cut point after each body fetched
  ("body": the idle groups), each group sent on ("group": the front,
  the choke, the Balkans, the Middle East, the men sent on into
  Serbia and at a hit's start), each city of the tax seen to
  ("building") and each pass over the old massing place ("sweep": the
  mass moved); the crowd swept by the idle pickup and the flights
  after a city is reached hand their own turns on. A step's turns are
  held on the state (`st.stepping`), and while they are no other step
  of the pass is due (`in_order` in `bot/russia_jobs.py`), so a pass
  keeps the script's order however many turns a step takes.
- **Not cut.** The first orders at the start (26 s): the chooser gives
  a job of the prologue one turn and no more, so it would have to
  become a job of the loop, or `bot/jobs.py` be changed, and the fleet
  is at home then. The marines (13 s) and the massing's first round of
  the barracks (8.5 s) stay whole, as before. One city of the tax is
  one turn, up to 8.5 s when its building is flown.
- **The dogfights from the steering and into Serbia in turns.** The
  fight, the steering, its tick between a hit's views, the fight over
  the army and the move into Serbia hand their dogfight on, a look a
  turn. `tests/test_fleet.py` is unchanged.
- **Before anybody cuts in.** Steps resumed after another job has had
  a turn are told so (the chooser's jobs write down who has the hands;
  `trial.one_turn(steps, cut=True)` makes the cut point's `yield` give
  True), and look again:
  - a view of a hit cut into between two boxes is gone to again,
    looked at twice and planned again, and its first box counted (the
    men already sent are walking and the two looks leave them out;
    what is selected is no longer the hit's);
  - a dogfight finds the fleet again by Ctrl+C at once, and does not
    follow it from its last look;
  - the other cut points need nothing: what follows them goes to its
    place by the minimap and selects afresh.
  A dogfight given up between two looks closes its listening, says so
  and no longer has the fleet written down as fighting (no order is
  given: whoever gave it up says where the fleet goes). A job that has
  ended with its steps half way gives them up (`close_ended`, once a
  pass and before a step waits for another's), and nothing is left
  held when the script ends (`let_go`).
- **The air's own urgency, said only** (`air_due` in
  `bot/russia_jobs.py`; the chooser's note, on no board). At the end
  of every turn, which is where another job could be given the hands,
  it is reckoned whether the air would have taken a turn: the fleet
  out (with the army, with the hit, fighting, travelling; not with an
  ally) and without an order for `AIR_FOLLOW_EVERY` (8 s) with nothing
  near, or for `AIR_NEAR_EVERY` (2.5 s, a proposal) with his units
  near it: it is fighting, or the board has seen him within 15 s at
  the place where the fleet is. Then one line, "jobs: air: due, N s
  since its last order (nothing near; at a cut point of front)", at
  most every 10 s unless the fleet has had an order since (the turns
  due meanwhile are counted in the next line), and at the game's end
  how often it was due, at whose cut points, and how long the fleet
  had waited. The lines are the chooser's ("jobs:"), which the pins
  leave free already: no pin was written again and the pin test is
  unchanged.
- **The tests.** `tests/test_russia_jobs.py`, five new and one
  widened (the massing's steps take more turns than passes and hold
  nothing at the end): a hit cut into after every box by a job of the test's own (it looks
  at Berlin and selects the fleet) sends the same men with no more
  empty boxes and no order of the ground's to the fleet (without the
  look-again: 91 boxes for 65, 28 empty for 5, and two of the ground's
  orders given to the fleet); a dogfight cut into finds the fleet
  again, and given up lets go; a step whose job has ended gives up
  its steps; the air's lines by both rates. One test that reads source
  text reads the gathering as it is handed on now
  (`tests/test_bring_air.py`).
- **Checked.** The seven pins are the same event for event; none was
  written again. The suite passes (957, five of
  them new). The bench over the 35 recordings against 37c8a0a: 0
  changed.
- **The turns now**, in the pinned pretend games: the idle groups 3.3
  to 4.0 s at the longest (12 s before), the front 2.6 to 5.1 s (17 to
  28 s), the Balkans 3.0 s (19 s), the mass moved 3.3 s (18 s), the
  tax 8.5 s (14 to 18 s). Still long: the first orders 26 s, the
  marines 12 to 14 s, the massing's first round 8.5 s, a city of the
  tax 8.5 s, the fleet's keys at the start 6.5 s, a flight 4.4 to
  4.9 s, new Scouts 4.2 s.
- **How long the fleet waits for an order now** (the logs of trials
  46 to 48, every input timed; 53 minutes of play):
  - with the army, outside a dogfight (19 minutes): 19 s in the
    middle, 9 waits in 10 under 48 s, the longest 73 s; 96 % of that
    time lies in waits of more than 8 s, 87 % in waits of more than
    15 s;
  - while a hit is sent (5 minutes): one order as the sending begins,
    then none until it ends, 38 to 51 s; the ground takes 29 to 76 s
    to send, 47 s in the middle, with 64 boxes;
  - in a dogfight (4 minutes): 1.6 s in the middle, 9 in 10 under
    4.3 s, the longest 8 s.
- **What the air's turns would cost.** A turn as the fleet is found
  now is about a second: 0.75 s to find it by Ctrl+C (nine finds in
  the logs) and 0.22 s for an order to its keys (111 orders), 1.4 s
  with three orders.
  - With nothing near, a turn every 8 s: an eighth of the hands. A
    pass of the massing a seventh longer at the most (in the pinned
    games the air was due at a cut point 18 to 26 times in 213 to
    343 s of massing: 8 to 9 % of it), within the fifth proposed. A
    hit of 47 s six seconds longer (13 %): just over the tenth
    proposed.
  - With his units near, a turn every 2.5 s: two fifths of the
    hands. A pass or a hit two thirds longer. Outside both margins.
  - With the faster look of stage 8.6 (no Ctrl+C: 0.4 s a turn,
    reckoned, not measured): 5 % with nothing near, and a fifth longer
    with his units near: inside the massing's margin, twice the
    hit's.
  - Where the wait would still be long: the air takes its turn only at
    a cut point, and waits out the turns still long (the marines' 13 s,
    a city of the tax 8.5 s).
  In the trials' logs the steering never once named the enemy by the
  fleet outside a dogfight, so how much of a game is at the near rate
  is not known from them; the dogfights were 8 % of the time played.
  The line "air: due" will say it in the next live game.
- **What is left of stage 8.5, and waits on the owner.** The job "air"
  taking its turns in fact (the pins written again): it waits on how
  much longer a pass of the massing may become (proposed: a fifth),
  and on the two rates. For the dogfight over the army: how long it
  may keep the hands (60 s at most now), whether the ground gets a few
  seconds in between, and whether a hit announced to the allies goes
  at its time or waits. The numbers above say that the near rate needs
  stage 8.6's faster look first, or a slower rate (every 5 s costs a
  quarter longer at a second a turn).

**The owner's answers on the signs, 12 December 2026.** Four of the
signs' questions were put to the owner after stage 8.3's run over the
trials. The answers, as given: "1. B   2. A   3. A  4. How is that even
possible? it should be in all games." Each is its own commit, after
stage 8.5a.

1. *"The hit is lost early" (it rang in 26 of 28 hits). B: take this
   bell out.* The sign `hit_lost_early`, its row in
   `data/answers_russia.json` and its tests are gone (the table has
   seven rows). For the record: it was built in stage 8.3 (a hit out,
   our men falling fast at its front, the battle's verdict not yet
   "losing"); over trials 40 to 48 it would have spoken in 26 of the
   28 hits, before every one of the 17 the play gave up and in 9 it
   never gave up; the owner had it taken out.
2. *"His fighters gather". A: keep only the half that rings when
   fighters are actually seen.* The half that spoke by the map's clock
   (`_fighters_due`, with the schedule's names and times) is gone:
   `fighters_gather` says only what the board has in view where the
   army is going. The number for "many" stays a proposal (8).
3. *"No money". A: it rings after about two minutes with no money.*
   `trial.BROKE_SECONDS` is 120 (the exact number a proposal); it was a
   whole round (205 s), which a tax paid in it always broke, so it
   never once spoke. The rule is Russia's own (`trial.board_situations`,
   read by Russia's board and by the table's row, now "no money for two
   minutes"). Norway's board is given `norway.board_situations`, which
   has no such situation, and nothing of Norway's reads this span:
   nothing of Norway's changes.
   - Over the nine trials it now speaks 9 times, in six of them (40;
     42 twice; 43; 45 twice; 47 twice; 48; never in 41, 44 and 46),
     between 8:45 and 18:22 of the game, each time with 0 or 25
     minerals at the most for the two minutes, and it is over 3 to 35 s
     later when money comes (once it lasts to the trial's end). Stage
     8.3 counted five trials from the board's lines every 15 seconds;
     by every reading it is six.
   - This is read with the bench's replay and Russia's board given the
     situation, as in stage 8.3. The bench itself gives Russia's board
     no situations, so its comparison cannot show it.
   - That run found a fault the shorter span brought out: with no
     reading of the money inside the span (a gap of more than two
     minutes) the rule had nothing to take the most of and the board's
     look raised. It now says nothing then (its own commit, tested).
4. *The opening chat (the Messaging window "could not be set to allies"
   in eight of the nine trials). "How is that even possible? it should
   be in all games."* It is in all games that have another player in
   them. In those eight the game showed no Messaging button at all: the
   plate over the minimap, right of the first button, is blank and
   hatched, and the first button shows the terrain sign. In trial 48
   and in five of Norway's six trials the button was there, and the
   setting worked every time. Ctrl+Enter was used in the eight, so
   nothing went to the enemy.
   - `trial.messaging_button` reads the plate: the Messaging sign is
     345 to 392 bright yellow pixels in its box, the blank plate 0 to 3
     (every recording held; the bar is 100); the first plate's sign
     (688 to 1012) says that the picture shows the plates at all.
   - `trial.opening` reads it before it clicks. No button: one line
     ("chat: this game has no Messaging button (no other player in
     it): Ctrl+Enter is used for the allies"), no click, no Esc, and the
     job "opening chat" has not failed. The button there and the window
     still not set: the old line and the failure stand. A picture that
     does not show the plates decides nothing: the old way.
   - Russia reads it on the game's first picture, which it has already
     (no new look). Norway calls the same function and takes one look
     of its own after the name line: one picture more at its start.
   - Tested on the two plates cut from two trials' pictures
     (`tests/data/messaging_plate_none.png`, `..._there.png`: the game's
     own buttons, no chat and no name on them).
   - No pin moved. The pretend game is a game with the button (its
     window opens at a click), so it still sets allied chat by the two
     clicks; it draws the button's sign now, under its men (pasted over
     them it hid a man from two hits' counts, the pretend game having
     no panel). Norway's tests put their own opening in the place of
     this one, so its pins do not run it. The clicks and Esc presses
     saved are saved in games with no button, of which no pin holds
     one.

Checked after the four: the seven pins are the same event for event
(none written again), and the suite passes (957). The bench over the
36 recordings then held, against 37c8a0a: 0 changed. That is as the
answers intend: the bench runs the eyes and the board over the
pictures, and gives Russia's board no situations and the table's signs
no part, so a bell taken out, a half dropped and a span shortened
change nothing it writes; what they change is said above, from the
replay with the situation given. The opening is not run by the bench
either.

## Phase 4b: teamwork

What exists: Russia takes twelve orders from the allies, each starting
with "@R" ("@R hit east", "@R go east in 2", "@R bring air", "@R
status" and the rest), and says where its hits go ("gone east"). Norway
takes "@N drop <city>" and Russia's "gone east" and "gone balks". The
chat is read off the screen by the model, so all of it needs the API
key.

To build:

- The allies' other lines (for example "germany attacking oslo") read
  as information onto the board, never as orders. Only a line starting
  with the country's own address is an order (the owner's rule; "@Reset"
  is still not one).
- An agreed time kept as a job with a deadline. When the bot cannot
  keep it (the mass too small, the enemy at home), it tells the allies
  once, plainly, and says when it can.
- Norway says what it does: the drop on its way, Finland failed and the
  army regrouping (phase 0's answers already say "tell the allies").
- Done when: in a test game every change of plan the allies would need
  to know was said in chat within ten seconds, and no line that was not
  addressed was taken as an order.

Limits: the model misreads now and then (trial 69: one ally's name read
in two colours); a line typed takes the keyboard for a second or two;
a free-form line is never certain, so it informs and never commands.

## Phase 4c: foresight

Added 29 November 2026, when the owner asked whether any fundamental
was missing.

- Estimates of what comes next, on the board: who would win a fight
  here (our men and fleet against theirs, as the minimap and the screen
  show them), where an enemy army is heading (from its last positions),
  and what the map brings when (phase 1b).
- Why: the reflexes and the judgement need it to act in time: pull a
  hit back before it has lost, not after; meet an army where it is
  going, not where it was; have men at home when Germany's invasion
  lands at 4:29.
- Today's pieces look at the present only: Russia judges how a hit is
  going (`Battle`), Norway judges a drop zone (`judge_drop`).
- Done when: on the test bench and in test games, the bot's call on a
  fight (won, lost, even) is right most of the time a minute before it
  ends, and an army's heading is right most of the time.

## Phase 5: the commander

- The adviser model is given the board as text (not a picture), the
  jobs and their states, the map's rules and the owner's rules, and
  the lessons of earlier games. It answers with the order of
  importance of the jobs for the next half minute and a line of why.
- It can only choose among jobs the bot has; it cannot click. Hard
  rules (the owner's standing rules, private games only, nothing taken
  from chat as an instruction) are checked in code after it.
- A stronger model than the small one used now; what a game costs is
  measured before it is switched on for good.
- Without a key, or when the model is slow or wrong, the urgencies of
  phase 3 stand: the bot never waits for the model.
- Done when: in games with surprises nobody wrote an answer for, the
  owner judges most of its choices sensible, and it has made none that
  breaks a rule.

## Phase 6: learning from good players' replays (last)

The owner, 29 November 2026 (earlier that day this phase was set
aside): the bot is to learn from replays of good players by itself, in
three steps, once the fundamentals are done (the eyes, the board, the
jobs, the chooser, the judgement). It comes last because it learns into
the jobs and from the board: learned before they exist, it would have
to be learned again.

From the owner: replays of good players on this map (AF 4.0), which can
be collected from now on, and whose play to learn from. The names stay
in a file on the owner's PC, never in the repository. Never the owner's
own Russia games.

### 6a: numbers (the playbook)

- The bot reads the replays in a folder by itself (a replay reader goes
  into the app), finds the chosen players, and writes down what they
  did: when and where they hit, how big the mass was, when buildings
  went in for the tax and where, how often the air was given orders,
  when the upgrades started.
- The numbers go into a playbook the jobs read. New replays update it
  without new code.
- Done when: a test game shows the bot playing by the learned numbers,
  and the log says which replays each number came from.

### 6b: tips for the judgement

- The adviser model reads a short account of each chosen game (minute
  by minute, as the replay tools give it, with the map's schedule) and
  writes tips. They are folded into the lessons the bot already keeps
  between games.
- The commander (phase 5) reads them at the start of every game.
- Done when: the tips name real situations of the map and the owner
  judges them sound.

### 6c: learning by watching

- A replay holds the players' clicks, not their screens. So the bot
  plays the replays inside StarCraft, faster than normal, and watches
  with its own eyes: its board records what could be seen, and the
  replay's commands say what the good player did next. Each pair of
  "what was seen" and "what was done" is kept.
- The judgement uses them as examples ("in a situation like this, the
  good player did that"). Where enough of them agree, a job's numbers
  are set from them.
- It runs on the owner's PC with the game open, for example overnight.
- Done when: on situations kept back from the examples, the bot's
  choice matches the good player's most of the time.

### Safety, for all three

- Every learned number stays inside limits set in the code; a number
  outside them is not used, and the log says so.
- Every change is written to the log, with the replay it came from.
- The playbook before each change is kept, so a bad replay can be
  undone.
- The owner's standing rules always win over anything learned.

### What it cannot learn

- New skills. It gets better at what it has jobs for; a new manoeuvre
  needs new code.
- Learning by playing itself, as AlphaStar did: there is no way to play
  this map thousands of times faster than real time, and about sixty
  replays are far too few to train a network.
- Who plays well. Replays of this map do not reliably say who won, so
  the owner chooses.

## Rules kept

- Every standing rule of the owner's stays; the jobs carry them. The
  chooser changes when a job gets its turn, never what the job may do.
- Phase 1 changes nothing in play. Phases 2 to 4 touch code that works
  in games: the times the present scripts reach are pinned by tests
  first, and each phase is tried in the simulated games before a real
  one.
- New factions are built on the board, the jobs and the chooser once
  phase 3 exists; `CLAUDE.md` is to say so then.

## Risks

- Learning from a bad game. A replay of a weak player, or of an odd
  game, could teach wrong numbers. Hence the owner chooses the players,
  every learned number has limits, and every change can be undone.
- False alarms. A wrong reading that sets off a reaction is worse than
  no reaction. Hence two looks for every fact, phase 1 before anything
  acts on the board, and a calm default.
- Time. The chooser adds a look at the board to every turn; it must
  stay well under a tenth of a second (the readings used are cheap:
  the minimap, the numbers, the keys).
- Size. Russia's script is about 7,000 lines. Phase 4 is the largest
  step and may take several rounds.
- The model. It is slow (seconds) and has been wrong (trial 45: one
  answer at every look). It advises on importance only, and the bot
  plays on without it.

## Order and size

| Phase | Rounds (a guess) | Changes play? |
|---|---|---|
| 0: the situations and answers | none (the owner) | no |
| 1: the board, in the log | 1 | no |
| 1b: the map's schedule, in the log | 1 | no |
| 1c: a test bench from recordings | 1 | no |
| 2: jobs that can fail (Norway) | 1 to 2 | only when something fails |
| 3: the chooser (Norway) | 1 to 2 | timing |
| 3b: hands | 1 to 2 | speed |
| 3c: reflexes in fights | 1 to 2 | yes: how the fleet and the drops answer in a fight |
| 4: Russia, with air turns | 3 to 5 | yes |
| 4b: teamwork | 1 to 2 | in what is said and when |
| 4c: foresight | 1 to 2 | in when the reflexes act |
| 5: the commander | 2 to 4 | in unlisted situations |
| 6a: numbers from replays | 1 to 2 | yes: the numbers the jobs use |
| 6b: tips for the judgement | 1 | in the judgement |
| 6c: learning by watching | 3 or more | yes |

## Adaptable and responsive: what the whole is to reach

The owner's aim, 29 November 2026: an AI that adapts and answers
quickly, and, once that is done, learns from good players' replays
(phase 6). Seven layers, each with its own measure:

| Layer | What it gives | Measure to reach |
|---|---|---|
| Eyes | What the bot can know: its own troops, the enemy's ships, men, fighters and tanks, and next his Goliaths, turrets and bunkers | Every fact on the board read in under a tenth of a second, two looks agreeing |
| Hands | Fast, sure control of the game | A switch between jobs under half a second; bursts of orders as quick as the strongest player's |
| Reflexes | Answers in a fight, on the screen, within a fraction of a second | From a sign on the screen to the order in under 0.3 s |
| Board | One up-to-date picture of the game | Brought up to date every one to two seconds; a failure named within 10 s |
| Foresight | What comes next: the map's schedule, who wins a fight, where an army is heading | Every scripted arrival named before it comes; a fight called right a minute before its end most of the time |
| Jobs and chooser | Changing the plan: the right job gets the next turn | A turn of 1.5 s at most; an urgent job answered within 5 s; the fleet ordered every 2 to 3 s in a fight |
| Commander | Judgement where no rule was written | A ranking of the jobs every 5 to 10 s; the bot never waits for it |

How adaptable the bot is at any time is the number of facts it reads
times the number of jobs it has. Both grow a piece at a time.

## The parts it needs, and what cannot be built

The owner asked, 29 November 2026, whether everything the bot needs
besides its eyes fits this plan. Seven parts were listed; two of them
(the map's schedule and teamwork) were then added. Asked again whether
any fundamental was missing, three more were found and added: hands,
foresight and a test bench.

| Part | Where in this plan | What can be built | What cannot |
|---|---|---|---|
| Doing two things at once | Phases 3 and 4 | Short turns between jobs; the fleet ordered every 2 to 3 s in a fight while a hit is sent | True simultaneity: one cursor, one view; every switch costs a key, perhaps a view move and a look. Needs the owner's rule on air and ground changed |
| Acting on what it knows | Phases 2 to 5 read the board | Every decision from the board's facts, two looks agreeing | Acting on a fact before it has held in live games: the board's rough spots (places flickering, a loss put down to the wrong place) are fixed first |
| Changing the plan | Phase 2 | Every step a job that knows done, failed and what follows | Answers nobody has given: the owner's phase 0 answers, Finland first |
| Reflexes | Phase 3c | Answers in a fight within about 0.3 s of a sign on the screen: Scouts falling, a turret in reach, a Battlecruiser uncovered, fighters outnumbering, a defended drop zone | Quicker than a look and an order (about 0.25 s); anything the eyes cannot read yet: health bars, shots in the air, tanks in siege mode |
| Judgement | Phase 5 | A strong model ranks the jobs from the board as text | Instant answers (it takes seconds, and the bot never waits for it); playing without the API key (the fixed urgencies stand then); a cost known before it is measured |
| Knowing the map's schedule | Phase 1b | Every scripted reinforcement, hero and tax, before it comes | What the players decide; what they build themselves |
| Teamwork | Phase 4b | Information from the allies' lines; agreed times kept or the allies told | Certainty about a free-form line; any of it without the API key |
| Games | Every step ends with one | Logs that say what the bot believed and why, so each game teaches more | Playing the real game here (no StarCraft in the cloud machine; the simulated games test the logic only) |
| Hands | Phase 3b | Faster looks, quick switches between jobs, misclicks noticed at once | Control as quick as AlphaStar's: every order still goes through a screen picture, the mouse and the keyboard |
| Foresight | Phase 4c | Who wins a fight, where an army is heading, the map's schedule | Knowing what the players will decide |
| A test bench | Phase 1c | Every change checked on the recordings held before a live game | Replacing the live games: recordings show only what was on screen then |

Also out of reach, whatever the plan: learning by playing itself, as
AlphaStar did (there is no way to play this map thousands of times
faster than real time; the narrower learning from good players'
replays is phase 6), and any way into the game but the screen, mouse
and keyboard (Remastered has no interface for programs in online
games, and the owner's rules keep the bot to private games, without
tricks).

## The order of all the work (with the Norway and Russia plans)

One list for everything open, in the order recommended to the owner.
Each step ends with a test game.

1. **Prove what is built.** A game of Norway and a game of Russia on
   the latest build (b606d57 on 29 November 2026), and what they show
   is fixed first: Norway's loading and orders, Russia's strike on
   Battlecruisers, the tax spots, the board and the new eyes have not
   been played live. Nothing is built on parts that have not held in a
   game.
2. **The board, in the log only** (phase 1), for both countries. *Built
   29 November 2026; the next game of either country is its first live
   trial.*
3. **The map's schedule on the board** (phase 1b), log only. Cheap,
   changes nothing in play, and the jobs after it use it (Finland's
   deadline at 1:07 is the first).
4. **A test bench from recordings** (phase 1c), so that every step
   after it is checked on the recordings held before a live game.
5. **Hands** (phase 3b): faster, surer control. The turns of the next
   two steps cost a switch each, so the switches are made cheap first;
   kept up with every later step.
6. **Reflexes in fights** (phase 3c): answers on the screen within
   about 0.3 s. Russia's air first (since the hands, the dogfight looks
   every 0.2 to 0.3 s), then Norway's drops. Needs little from the
   owner; checked on the test bench, then in a Russia game. *Built 29
   November 2026 (phase 3c, "As built"); not yet played live.*
7. **Norway's plan changes: jobs that can fail, then the chooser**
   (phases 2 and 3). Norway first: it is the smaller script, it is the
   reference for new factions, and the owner's own example (Finland) is
   there. The jobs and the chooser are built as one module every
   country uses (as the eyes are); each country adds only its own jobs
   and its own table of answers. Needs the answers of phase 0 for
   Norway. *Built 4 December 2026 (phases 2 and 3, "As built"); every
   answer still a proposal; not yet played live.*
   - 7b. **The owner's answers after step 7** (above): the trade without
     shields, twelve Dropships, men counted only where the camera sees
     them, Oslo with Germany's Battleships, lost buildings rebuilt.
     *The first four built 4 December 2026, the fifth 5 December 2026;
     not yet played live.*
8. **Russia's plan changes: the chooser, with air turns** (phase 4). This is
   at once the largest open point of the air plan (orders to the fleet
   between the ground's boxes, all game) and Russia's adaptability.
   With it: the faster look at the fleet (the selected Scouts' life
   bars, as Norway finds its Dropships) and the Scouts following our
   own units. Needs the owner's rule on air and ground taking turns
   changed. *The owner changed half of it on 11 December 2026; the
   stages are in phase 4, "Step 8: the order of the work"; the first
   four (Russia's play pinned; its script on the jobs, a pure move;
   done, failed and a table of answers written down only; the hit and
   the dogfight in turns with nobody cutting in) and the part of the
   fifth that needs no word from the owner (the massing in turns; the
   air's urgency said only) are built, none played live and none a
   change of play.*
9. **Reading everything that shoots up**: enemy fighters, Goliaths,
   turrets and bunkers that still stand. Independent of the rest: it
   starts whenever the owner sends a short recording with each on
   screen, and can run beside steps 6 to 8. *Germany's fighters and
   Germany's and Italy's tanks are read since 29 November 2026, from
   the recordings held (`docs/eyes-notes.md`). Still wanted on a
   recording: Goliaths, Dragoons, Italy's marines and Wraiths, anything
   of Spain's.*
10. **Russia's ground and money as jobs** (more plan changes): the hit
   arriving together (formed up short of the front, sent in as one), the
   tax shuttle (a building in before each tax and out after), depots by
   SCV.
11. **Foresight** (phase 4c): who wins a fight, where an army is
    heading. The jobs and the reflexes then act before it is too late.
12. **Teamwork** (phase 4b): the allies' lines as information, agreed
    times kept or the allies told, Norway saying what it does.
13. **The commander** (phase 5): it is only as good as the facts and
    jobs under it.
14. **Learning from good players' replays** (phase 6): numbers, then
    tips, then learning by watching. Last of all, once everything above
    it has held in games. Replays of good players can be collected from
    now on.

Along the way, as every round so far: what each test game shows is
fixed before the next step (Norway: Finland cleared sooner, the drop
zone taking our own men for Firebats; Russia: Scouts dropping off the
keys, the first sortie with the first wave).
