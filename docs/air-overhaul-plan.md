# Air control overhaul: the plan after the review

This replaces "The plan" in `docs/air-control-plan.md` (steps 1 to 3 of
that plan are built; its description of the bot and of the replays still
holds). It was written after the bot's last Russia game (18 minutes) was
set beside the four long replays of the best Russia player.

## Where we stand

| | Best player (4 games) | Bot (last game) |
|---|---|---|
| Air orders a minute, whole game | 23 to 40 | 5 |
| Share of the game the air is worked | 50 to 62% | about 7% |
| First air action | 0.7 to 1.1 min | 1.5 min |
| Order mix | 88 to 95% moves, 4 to 7% Hold, 1 to 6% attack-move | half attack-moves |
| Time between orders in a burst | 0.2 to 0.4 s | 0.35 s, then a 1 s look |
| Clicks on a unit | 8 to 15% | almost none |
| Turns on the air key | 8 to 16 a minute, 1 or 2 orders each | one block of up to 60 s per hit |
| Longest idle stretch | 1 to 2 min | 4 to 6 min |

What failed in the bot's game:

- Three of four dogfights ended after 1 or 2 orders: "the fleet is out
  of sight".
- The one real fight: 21 Scouts flown toward a capital, 13 lost in about
  20 seconds.
- No opening strike, no raids; the fleet moved only when a hit was sent.

More from the replays:

- Opening: 42 to 59 orders in minute 1 round Konigsberg and Warsaw, 7 to
  15 of them clicks on single units, in every game.
- One key of up to 12 fighters, refilled as planes arrive (55 planes
  through that key in 36 minutes). Battlecruisers on a key of their own.
- About 60% of hops are under 3 tiles; 35 to 45% of quick moves turn
  back on the one before.
- Most bursts are within a few tiles of the ground's own fight. In three
  of the four games, 8 to 10 bursts are raids with no ground near.

## Targets (checked in every test game by the air report)

| Measure | Now | After phases 1 and 2 | After phases 3 to 6 |
|---|---|---|---|
| Dogfights ended by "out of sight" | 3 of 4 | 0 | 0 |
| Scouts lost in the worst 20 s | 13 of 21 | at most a quarter | at most a quarter |
| Orders a minute while fighting | about 10 | 60 or more | 60 or more |
| Orders a minute, whole game | 5 | 8 to 10 | 20 or more |
| Share of the game the air is worked | 7% | 10 to 15% | 40% or more |
| Share of orders that are plain moves | 40% | 80% or more | 80% or more |
| First air action | 1.5 min | 1.5 min | by 1.0 min |

## The phases

One phase a round. After each, a test game from the repository owner
with the recording; the next phase starts from what that game shows.

### Phase 0: a test build (no change to play)

Purpose: learn how the game answers before anything is built on it.

- Early in the game, for each fleet key: double-tap it, save a picture,
  read the white box on the minimap, log where the screen landed and
  whether gold Scouts are on it.
- The same with one Scout picked from the key (a click on its small
  picture) and the "centre on selection" shortcut (believed to be
  Ctrl+C; not confirmed for this game).
- Done when: the log says which of the two puts the Scouts on screen,
  with the Heavy Artillery on the key.

Result (the owner's recording, 115 s, made by hand):

- A fleet key pressed twice moves the view to the average place of
  everything on the key. The Heavy Artillery at Moscow pulls it off the
  Scouts: about 11 tiles with six Scouts on the key (they show at the
  screen's left edge, 5 tries of 5), about 15 with four (at the edge or
  off the screen, 7 tries). The view landed one seventh of the way from
  the Scouts to Moscow, to a tile or two, in each jump measured.
- One Scout's small picture clicked, then Ctrl+C: the view jumps to
  that Scout and puts it in the middle (to about half a tile).
- The Scout's and the artillery's small pictures are told apart
  without a mistake (564 pictures; also on the bot's own older game
  pictures, where the old picture check had failed).
- So the artillery stays on the keys (decision 2 is settled).

### Phase 1: always know where the fleet is

Built (not yet tried in a game): `where_is_fleet` in `bot/trial.py`: a
fleet key, the first small picture that is a Scout clicked, Ctrl+C, the
white box on the minimap read, a gold Scout checked for in the middle.
About half a second. The dogfight asks it at its start and whenever it
does not see the fleet where it thought; the guesses at where the fleet
"should be by now" are gone; three looks in a row without a Scout end
the dogfight. The upkeep's look uses it too. The air report counts the
finds, their time, and the times no Scout was seen where the view
landed (a picture "fleet-not-centred" is kept once). With a single
fleet key, the view is put back before each hop (a key pressed twice
running may move the view).


- A single `where_is_fleet`: jump the screen to the fleet (the way
  phase 0 proved), read the white box with the exact reader made for
  Norway (`live.camera_from_minimap`, `live.view_after_click`), confirm
  by the gold Scouts on screen. Returns the fleet's tile and its age.
- Used at every look of a dogfight, and every several seconds while the
  fleet travels or waits. The guessing (`on_way`, `dest`, `origin` in
  `dogfight`) goes.
- With several keys: the first key with Scouts is "the fleet"; the
  others are checked less often and brought to it when they stray.
- If neither way of phase 0 works with the artillery on the key: the
  artillery comes off the keys (the owner's decision 2), and an empty
  key is handled by `recount_fleet` instead.
- Tests: the fake game gets a fleet that is not where it was sent; real
  pictures of the white box.
- Done when: no dogfight ends by "out of sight" in a test game.

### Phase 2: fight without throwing the fleet away

- Approach: the fleet travels by plain move to a point over our own
  army's front, never by attack-move to a city.
- In a fight, only short moves: 1 to 3 tiles toward the edge of the
  enemy, then back out; about four moves in ten turn back. Hold now and
  then. Attack-move rare.
- Known anti-air from the map file: the starting Missile Turrets and
  Bunkers of the Axis slots are in `data/af40.json`. The fleet keeps a
  stated distance from them (no samples needed; they may have been
  destroyed, which costs only caution).
- Retreat sooner: the Scouts are counted every 2 s in a fight; a
  quarter lost in any 6 s is a pull back to the army, half lost is
  home.
- A fight is not begun with fewer Scouts than a stated least (data).
- Cheaper looks: one picture a look, the 1 s pause between bursts cut,
  so the orders in a fight reach one a second or more.
- Done when: the worst 20 s of a test game costs at most a quarter of
  the fleet, and four orders in five are plain moves.

### Phase 3: short turns for the air, all game

- A scheduler in the main loop: every few seconds, between ground jobs,
  the air gets a turn of 1 to 3 orders (key, look, order, back).
- Stage 1: no air turns while a hit is being sent (the owner's rule
  kept for that moment); turns at all other times.
- Stage 2, after a test game: turns during the sending too (the owner's
  decision 1).
- The 60 s block after a hit stays as the heavy part of a fight, but is
  cut short when the ground has work waiting.
- Done when: the air is worked in at least 40% of the game and no
  ground job is later than before by more than a stated margin.

### Phase 4: knowing what shoots air

- Picture samples from the owner of marines, Goliaths, Missile Turrets,
  Bunkers and enemy fighters, in each Axis colour (a short recording
  with each on screen is enough).
- A reader that marks, on each look, the patches that shoot air and
  those that cannot (tanks, artillery, transports, workers).
- The hops go round the first and onto the second; the fleet leaves
  when what shoots air outweighs it (the measure is data).
- The model stays for doubtful cases only, between fights.
- Done when: Scouts lost per enemy unit killed falls in test games
  (counted by the model from before and after pictures, or by the
  owner's eye).

### Phase 5: the opening strike

- In the first minute the starting Scouts go to Konigsberg and Warsaw
  and pick single targets, as in every replay; back to the army before
  the first hit.
- Needs phases 1, 2 and 6 at least in part.
- Done when: first air action by 1.0 min and no more than 2 Scouts lost
  in it.

### Phase 6: choosing targets on the screen

- About one order in ten is a click on an enemy unit, chosen from the
  picture of that look (nearest of the kinds that cannot shoot back,
  else the nearest), not from the 6 s model scan.
- The owner's focus-fire order (Battlecruisers, SCVs by bunkers,
  bunkers) is kept as the order of preference.

### Phase 7: Battlecruisers and raids

- Battlecruisers on their own key, with the ground, Yamato on Bunkers
  and Missile Turrets.
- When the front is quiet and the fleet is large enough: a raid on a
  weak place (enemy seen on the minimap without anti-air near), then
  back.
- Last, because it needs every phase before it.

## The owner's decisions

1. Air turns while a hit is being sent (phase 3, stage 2). Proposal:
   allow them after stage 1 has worked in a test game.
2. The Heavy Artillery on the fleet keys. Proposal: keep it if phase 0
   shows the screen can still be put on the Scouts; else take it off.
3. Several fleet keys. Proposal: keep them.

## Standing rules kept

- The fleet is ordered only by its keys, never boxed with the ground.
- One fleet, no splitting (a raid in phase 7 takes the whole fleet).
- "@R bring air", "@R return air" and "@R reset" as they are.
- No more than 3 marines to a Scout.

## Risks and limits

- The bot does one thing at a time and reads the screen. About half the
  best player's effect is a fair ceiling.
- Phase 3 takes time from the ground. It is measured, and the turns are
  cut if the ground suffers.
- Phase 4 depends on samples and on colours that differ by slot; it may
  take more than one round.
- Each look costs a camera jump. Phase 1 must not make the ground's
  clicks land on the wrong view: every ground job sets its own view
  first, as now.

# Beyond the air: the ground, the economy, and the order of work

Added after the same review. This replaces `docs/improvement-plan.md`
(kept for its history). The best player's figures are measured from the
four long replays; the bot's are from the log of its last game (18
minutes); the percentages are estimates.

## Where the bot stands overall

| Area | Bot against the best player | Why |
|---|---|---|
| Overall plan (when and where) | about 70 to 80% | Timings and routes come from the replays and the owner's rules; it reacts poorly to surprises. |
| Hand speed (keys and clicks a minute) | about equal | About 247 a minute against 244 to 254. |
| Massing and sending attacks | about 50% | Most of the army goes (47 to 68 groups), but one attack takes 40 to 60 s to send, then it waits for 120 men again. |
| Winning the attacks | about 30% | Four attacks in 18 minutes: one arrived, one stalled, two lost. |
| Economy (marines, upgrades, tax) | about 40% | Tax mostly fails; barracks training fell from 8 to as few as 1. |
| Air control | about 10 to 15% | See the table at the top. |
| Several things at once | about 20% | One job at a time. |
| Reading the fight | about 25% | Only colours on the minimap; no idea what shoots air. |

Fair ceiling if all of this works: about 60% of the best player overall.

## The ground items

### G1: keep the army fighting, not in waves

- Replays: 75 to 83 ground orders a minute; the ground left alone for
  more than 20 s once in four games. Three or four keys hold the
  fighting groups and are steered all the time; new men are boxed and
  sent forward in a steady stream.
- Bot: masses 120, sends all, masses again; the men at the front get
  almost no orders between attacks.
- Build: the big attack stays. After it, every 20 to 30 s whatever has
  gathered is sent to join the front, and the groups at the front are
  re-aimed. The front's groups go on keys of their own.
- Done when: the longest stretch without a ground order at the front is
  under 30 s, and men reach the front every minute.

### G2: fight with moves and Hold, not only attack-move

- Replays: 15 to 32% of ground orders are attack-moves; the rest are
  moves and Hold Position (up to 145 Holds a game).
- Bot: everything by attack-move, then left.
- Build: "step and hold" for the leading groups; a step back when the
  enemy's colour in front of them grows faster than ours.
- Done when: at most half the ground orders at the front are
  attack-moves, and more of each attack is alive after a minute of
  fighting.

### G3: judge the fight and act on it

- Bot: an attack is "being lost" only when one group of survivors is
  left.
- Build: our colour and the enemy's at the front compared every few
  seconds. Losing: back to the reinforcements early. Winning: on to the
  next city without going home to mass.
- Needs the owner: the rule for when an attack is pulled back, and to
  where.
- Done when: no attack is lost to the last group, and a won city is
  followed by the next within a minute.

### G4: never stop making marines

- Replays: back at the barracks every 13 to 35 s all game; up to 8
  more barracks built.
- Bot: 8 barracks training at the start, 3 by 5 minutes, later 1 to 4.
  The cause is not yet known (lost, floated for tax, or not found on
  the screen).
- Build: first the cause, from the recording. Then training at every
  barracks every 20 to 30 s, and lost ones rebuilt.
- Done when: every standing barracks trains in every round of training
  and their number does not fall unless the enemy destroys them.

### G5: tax that works

- Replays: buildings lifted 9 to 18 times in a long game and landed in
  taken cities; depots too, less often.
- Bot: failed again (a city not taken; the SCV for a depot never
  found).
- Build: reuse the Norway work (exact views `live.view_after_click`,
  the proved SCV selection, the green outline before a landing or a
  depot); every step of a tax followed and retried; a tax report in
  the log.
- Needs the owner: one short recording of a city taxed by hand.
- Done when: every city an ally asks for is taxed within one round
  unless the enemy holds it.

## The scheduler (under all of it)

The bot does one job at a time, so every item competes with the others.
Phase 3 of the air plan (short turns) is built as a scheduler for all
jobs: air turns, feeding the front (G1), training (G4), tax steps (G5),
judging the fight (G3). Each job is short, sets its own view first, and
says when it next wants a turn.

## The order of work

1. Air phases 0 to 2 (know where the fleet is; stop the losses).
2. The scheduler, with G1 and G4 as its first ground jobs, and air
   phase 3, stage 1.
3. G5 (tax).
4. G2 and G3 (step and hold; judging the fight).
5. Air phases 4 to 7, and phase 3, stage 2 if the owner agrees.

A scorecard run after every test game (from the log): air report as
now, plus ground orders a minute at the front, longest ground pause,
barracks training each round, men sent a minute, each attack's outcome,
cities taxed.

## What is needed from the owner, by step

| Step | Needed |
|---|---|
| Air phase 0 | A 2-minute recording made by hand: a sieged Heavy Artillery and some Scouts on one key, the Scouts flown away, the key double-tapped (2 to 3 s still); then the key, one Scout's small picture clicked, Ctrl+C (2 to 3 s still); if time, a key of Scouts alone double-tapped. |
| Air phases 1, 2 | One test game each with the recording; for phase 2, 15 minutes or more, with real anti-air at the front if possible. |
| Scheduler, G1, G4 | One test game with the recording, and a word on whether the ground felt slower. |
| G5 | A short recording of a city taxed by hand; then a test game. |
| G2, G3 | The pull-back rule; a test game. |
| Air phase 4 | A recording with marines, Goliaths, Missile Turrets, Bunkers and enemy fighters, and things that cannot shoot up, clearly on screen in each Axis colour. |
| Air phase 5 | Optional: a recording of an opening air strike by hand. |
| Air phases 6, 7 | A test game each (20 minutes or more for phase 7). |
| Any time | More replays of strong Russia play; a recording of good air play from the player's own screen. |

# Trial 40 (build f514f2c, 13.6 minutes): phase 1 in a game, and the hits

Phase 1: the fleet was found by Ctrl+C on a Scout 11 times, 0.81 s
each, never missed; no dogfight ended "out of sight". The small
pictures told 11 Scouts and the artillery on key 9 rightly. But the
fights were still lost (4 Scouts to 2 in 20 s; 7 to 2), and in the
third (61 s, 42 orders) the fleet stood over our own ground with no
enemy near, ordered to one spot on the minimap again and again: inside
a fight the fleet is still looked for by its gold colour, and the game
is only asked when none is seen. Phase 2 asks at every look.

The three hits (measured in the log):

| | Hit 1 | Hit 2 | Hit 3 |
|---|---|---|---|
| Mass ready | 62 s | 272 s | 655 s |
| Main boxes sent | 27 s, 25 boxes | 43 s, 56 boxes | 42 s, 49 boxes |
| Leftovers after the fleet is sent | 18 s, 11 boxes | 24 s, 14 boxes | 21 s, 9 boxes |
| Scouts taken out of boxes (clicks) | 5 | 21 | 24 (about 6 s) |
| Dogfight (no ground orders) | 22 s | 17 s | 61 s |
| From ready to done | 67 s | 83 s | 123 s |
| Units a box | 6.6 | 6.0 | 6.5 |
| Outcome | lost | lost | lost (supply 194 to 25 in a minute) |

Germany's kills rose by about 230 during the third hit; three of its
Battlecruisers were seen at the front in the second.

The best player's replays, measured the same way: there are no separate
hits. Every minute 50 to 200 units get an order forward (the bot: none
between hits); a unit gets 4 to 5 forward orders in its life (the bot:
one); 130 to 190 units go forward in the first minute (the bot's first
hit leaves at 62 to 129 s); orders go to a dozen units at a time (the
bot's boxes hold six); plain moves go to a line 34 to 47 tiles from the
mass, attack-moves 49 to 63 tiles: up to a line first, then in.

To do (with the owner's answers): Scouts caught in a ground box are
sent with it, not taken out; no long tail of leftover boxes; boxes of a
dozen; the army moved to a line near the front and sent in from there
together; orders forward every minute and to the units at the front
again; ground orders during the dogfight.

After trial 40 (the owner: the air did not come back although the hit
had gone): in a dogfight, at every count, the ground troops of ours
forward of the massing place are counted on the minimap (the Scouts'
own pixels left out); fewer than 10 two counts in a row, from 8 s into
the dogfight, and the fleet goes home, also when it has met no enemy
(before, the ground under it was only judged once it had). The same is
looked at when a dogfight ends.

## The owner's answers after trial 40

Russia:
1. The first hit may vary: the present one stays, and a first-minute
   variant (as in the replays) is added that happens now and then.
2. The massing place as the line to form up on is fine as it is (a
   player can ask Russia to mass elsewhere).
3. Russia is meant to grind the enemy down with mass marine hits; the
   third hit of trial 40 is what is expected. What matters is how fast
   the units are boxed and sent: wanted is more speed there.
4. No ground orders while the air is fighting (the rule stands).

Norway:
- No recording of a full Dropship cycle; one with Firebats and
  Battlecruisers will be tried.
- Kerrigans are among the reinforcements at the camp; Siege Tanks too,
  and tanks also come out at Factory 4.

Where a box's time goes now (trial 40, hit 2): the drag 0.16 s, a look
at what it took (a screenshot: for Scouts and empty boxes) about 0.15 s,
A and the click 0.2 s, a pause 0.25 s: about 0.55 s a box, six men a
box; 0.6 s a screen before its first box; 12 screens.

## The owner's answers for the first hit and for phase 2 of the air

- The first-minute variant of the first hit: about 2 games in 15.
- The air's block after a hit: 60 s is generally fine; shorter when the
  hit is gone early.
- Targets: Battlecruisers, then SCVs standing by bunkers, then bunkers.
  The enemy's air (Wraiths, Scouts) is attacked when our Scouts are
  clearly more than theirs, or when their air has come too far forward
  attacking our marines.
- Retreat: with half the Scouts dead they go home.
- Nothing to shoot, the hit still alive: the fleet loiters slightly
  behind the front.
- An early air attack is allowed when there is no large body of marines
  near the target (three marines to one of our Scouts is large) and no
  large air (two Wraiths or Scouts to one of ours), as long as the bot
  first finishes sending most of the hit.

## The faster send, and the first-minute variant (built after trial 40)

- A hit's boxes: only the first box of a view and every fourth are
  counted from a screenshot (the count sizes the next boxes); the
  others get the small look at the buttons, enough to tell that nobody
  was taken. Scouts caught in a box go with it (no clicks to take them
  out); the fleet's own order calls them back.
- The later passes of a hit leave a view with fewer than eight men for
  the next hit, and a pass that sent fewer than a fifth of the first
  pass's boxes is the last. (Trial 40: 18 to 24 s on such leftovers.)
- The log says how long the ground and the fleet took to send ("hit:
  the ground and the fleet sent in N s").
- Checked on the way: in the hits themselves the boxes were planned for
  about eleven men each; the six a box in the log's average counts
  every box of the game (gathering, spreading the mass). So "boxes of
  twelve" was not the gain it looked. And filling the number keys
  beforehand saves only about 3 s (seven boxes), so it was left out.
- An honest estimate for a hit like trial 40's second (330 men): about
  40 s instead of 67 (not measured in a game yet).
- The first-minute variant: about 2 games in 15 (drawn at the start,
  said in the log), the starting army is sent straight at the first
  target instead of to the massing place, "gone east" is said at once,
  and the hit (keys, what stands at the mass, the fleet, the dogfight)
  follows without the wait for the mass.

## Trial 41 (build 3bfe3d8, 16 minutes) and what was built after it

Measured: a hit of 394 men sent in 49 s (per man about 40% faster than
trial 40; a box still about half a second); the fleet found 94 times,
0.67 s each; three of four fights ended with the fleet going home by
itself. But the Scouts still died (7 of 7 in 27 s; 18 to 6): they flew
into the middle of Germany's army, twice after a Battlecruiser deep
inside it. In the last hit the remembered Scout picture had become the
artillery's and the bot "found" the fleet at Moscow. On the Balkan hit
the minute of dogfight came before the army was sent on into Serbia,
and at 9 minutes Berlin was chosen with the army on the Balkan road.

Built (the owner's points and answers):

- A Balkan hit: no dogfight until the army has been sent on into Serbia;
  then the air.
- No hit east while 40 or more of our minimap pixels are on the Balkan
  road.
- A find is refused when the unit centred is the gun (told by its
  buttons); the gold check round the middle is tighter.
- Three or more enemy patches near to one Scout: the fleet keeps back
  behind our front and picks no target.
- Phase 2, last part: the model's look for targets also points out
  enemy fighters (Wraiths, Scouts). They are attacked first when our
  Scouts are at least two to one of them, or when they have come over
  our own army; left alone otherwise; with two or more of them to one
  of our Scouts the fleet keeps back.
- Not built: the early air attack on a lightly held target (it needs
  the marines there counted, which the bot cannot do yet).

## Trial 42 (build ee36f3f, 15.5 minutes)

Hits: sent in 38 s (47 groups), 58 s (85) and 60 s (71): 0.7 to 0.85 s
a group. Three hits in all: after the second (5.4 min) the next came at
13.7 min; the supply stood at 104 to 129 for minutes and the minerals
at 0 (the tax at Krakow never got its SCV and depot).

Air: the fleet found 47 times, 0.64 s each. Fight 1: four Scouts, the
fleet "kept back" but all four were lost. Fight 2: ended at once, "no
Scout found on its keys", with seven alive: the remembered picture was
the gun's (the number on the key had changed), and the fresh look came
0.05 s after the key, when the panel still showed the unit of before.
Fight 3: fifteen Scouts sent at two fighters over Germany's army; nine
lost in 13 s.

Changed: the key's pictures are read at every find, 0.1 s after the
key; targets and enemies farther than 7 tiles from our army's front are
left alone, and the fleet waits 5 tiles behind that front; infantry
weapons and armor are started by the bot itself in the game's first
seconds, the second level when the first is done (about 118 s), as in
every replay of the best players (0:01 to 0:06, then 1:37 to 2:18); a
third level only on "@R upgrade".

## Trial 43 (build 7d99e7c, 18.8 min)

Three hits (sent in 46, 47 and 65 s). What was found and changed:

- Armor never started: the bay that holds armor has its only button in
  the second place, the bot took it for not selected and clicked it
  seven times at every look, all game. A landed building is now also
  told by its Lift Off button; the upgrade button is clicked if the key
  did nothing; after three failures the bay is left alone.
- The fleet went after the first pass of a hit and flew over the men
  still being boxed. It now goes when the ground has been sent.
- Into Serbia: thirty groups were sent, the air was worked for a minute,
  and only then the men left behind. Now up to three more looks send on
  everyone still standing (and the choke) before the air.
- Air control over Serbia with nothing to shoot: the dogfight now ends
  after 12 s over the army with no enemy near.
- Serbia to Amsterdam: Scouts were in every box. The fleet now flies off
  the troops (toward home) before four or more groups forward are boxed.
- Hit 2: the air keys held only the gun (the three Scouts left from the
  first fight were not on them), logged as "out of sight". Open.
- The tax at Serbia (Factory 7): "supply is full", then "no room for a
  depot by the beacon". Open.

## Trial 44 (build 3f7f501, 9.6 min)

- Armor and weapons both started at 5 s and again at 163 s.
- First hit: the first-minute variant (20 groups sent 45 to 75 s).
- Second hit: 120 men massed at 308 s, announced, sent 352 to 429 s.
- Serbia: the new passes for men left behind boxed the army that had
  already arrived (84 groups in 75 s) and it stood still meanwhile.
  Fixed: men within 16 minimap pixels of Serbia have arrived, and once
  a body is there the passes stop.

## Trial 45 (build 6f6648c, 15.5 min): the air, the tax, and the replays again

The owner: the air control needs significant improvement. Brown should
commit its Scouts at times (red's Battlecruisers over the battle with
no marines under them and no Scouts to protect them); the bot has no
sense of what the enemy has where it brings its Scouts, and seems set
on bringing them to one place. Look at the two strong Russia players'
air control. And work on the tax.

### What the game showed

- Three hits (110 s, 334 s, 718 s), all at Berlin, all dead at Warsaw.
  The fleet was parked for 12.9 of 15.5 minutes; its three fights cost
  it more than half its Scouts each time (? to 8, 7 to 3, 16 to 6) and
  it never shot at a Battlecruiser. Red Battlecruisers were on its
  screen in all three: 20, 19 and 29 of the pictures of those fights
  show them with at most three men near.
- Why it did not go: Battlecruisers were known only from the model's
  look every six seconds (fight 1: one named, "beyond our army's front",
  left alone; fight 3: three SCVs named instead); "enemy near" counted
  blood as men ("16 enemy near to 3 Scouts": the fleet keeps back);
  every hop was held within six tiles of a point over our own army; and
  the fleet went home whenever our ground under it was thin.
- When it came: the fleet set off when the last box of a hit had been
  sent. Hit 3: boxes from 673 to 715 s; the supply fell from 179 to 64
  while they were being sent and stood at 1 when the fleet arrived at
  735 s. The first pass (most of the hit) was out by 699 s.
- "One place": in fight 3 the fleet was ordered to the same point of
  the minimap four times in eight seconds while it flew there, and
  every hop after that was held within six tiles of one point.
- One picture in ten of the recording is black (one in fifty in
  trials 43 and 44; the capture code did not change in between). Since
  build a45677e the two capturing threads share a lock and a black
  look at the buttons is taken again.

### The replays, read with unit numbers (replay_tools/units.py)

A replay's commands name units by number only. The numbers of the units
placed on the map can be worked out (the game numbers them from the top
of its list down, in the map file's order; a tank or Goliath takes
two; checked on 61 buildings players lifted): so the starting Scouts,
and what they are clicked onto, are known. For the strongest Russia in
the replays (four games of 10 to 36 minutes; `replay_tools/scoutkey.py`):

- The Scouts are on one key with one sieged Heavy Artillery, as the
  owner has it. The key gets 23 to 40 orders a minute all game: 88
  sorties in 36 minutes, one every 25 s.
- A sortie is where the ground is being ordered at that moment: its
  middle lies 1 to 6 tiles from the ground's own targets, on whichever
  front the army is (Konigsberg, Warsaw, Romania, Serbia, Cologne).
- 8 to 15% of the orders are clicks on units. A third of those are on
  his own units, Battlecruisers and men (a right-click on one's own
  unit: the Scouts follow it, and so stay over the army by themselves).
  Of the enemy's, SCVs are clicked most (3, 8, 6 and 8 in the four
  games), then Battlecruisers (0, 5, 2, 0), bunkers and turrets, late
  in the game buildings. This is the owner's order of targets.
- After a sortie the fleet goes back a short way; to the massing place
  only now and then. It is never left parked for minutes.
- The first sortie is at 1:00, with the first wave, at Konigsberg.

The second strong Russia (two games, 5 and 8.5 minutes): 19 to 22
orders a minute on the Scouts' key, and more than a quarter of them
clicks on units. Red's Battlecruisers are what he clicks most, 9 and 10
times, then SCVs (8), then his own Battlecruisers (to follow). So he
does what the owner asks for: the Scouts are sent at red's
Battlecruisers. His buildings for the tax land a row lower than the
spot the bot used, at tiles (130 to 134, 95): the middle then lies
half a tile inside Krakow's area.

### Built

- `eyes/foes.py`: what the enemy has on the screen, read off one
  picture in 70 ms: Battlecruisers (solid blocks of the owner's paint,
  three pods in a row) and men (bright patches that are not blood).
  Checked on every third picture of trials 43 to 45: Battlecruisers
  read in 3, 0 and 23 pictures, all rightly; a pack of enemy fighters
  and a striped turret, which carry as much paint, are not read as
  ships. Enemy fighters are not read here (the model's look still names
  them): told from Russia's own gold Scouts by their paint, ours over
  blood were taken for theirs.
- The dogfight reads every picture with it. Battlecruisers in view are
  attacked (A and a click on them, again every 1.5 s) when there are
  Scouts enough (4, and 1.5 to a ship), at most one enemy man to a
  Scout within five tiles of the ships, and, if the model has counted
  them in the last 12 s, at most one enemy fighter to two Scouts (all
  data: `STRIKE_*`). While it strikes, the fleet is not called home for
  want of ground under it, nor because the ships are not read at one
  look; with half the Scouts lost it goes home as before. The log says
  what was seen and why it went or held off. Trial 45's own pictures,
  put through this: "goes for them" from 128 s, 351 s and 731 s.
- Men near the fleet are counted without the blood.
- The fleet waits short of the front from the start of a hit: one
  order, round the massing place (not over the men being boxed), to a
  point 20 tiles ahead of it, short of the nearest enemy on the way.
  It is not steered while the boxes go. Once the first pass is out
  (most of the hit), the air has its turn; the men the first pass left
  go after it.
- The waiting spot is not ordered again within six seconds.

### The tax

- 3,150 minerals came in at all four taxes: Russia's own thirteen
  cities and nothing else. The minerals stood at 0 from 446 s on.
- The Factory stood at the chosen spot by Krakow, tiles (134, 94), from
  395 s to the end, with no enemy building left in either city, and
  neither Warsaw nor Krakow paid at the two taxes after it. Its middle,
  (136, 95.5), lies on the seam of the two cities' areas (Warsaw: tiles
  125 to 135 by 87 to 96; Krakow: 131 to 141 by 96 to 104), inside
  neither. In one replay the strongest Russia lands at (134, 93) and a
  second later at (133, 94), which puts the middle on Warsaw's edge,
  and builds a depot at (134, 95) for Krakow.
- The Starport sent to Warsaw at 144 s, as the first hit died there,
  was not seen again.
- The plan's turn south (3:30) never came: the general said Warsaw at
  every look and its word went before the plan. So Romania (300) and
  Belgrade's factory were never tried.
- What the strongest Russia does (`replay_tools/lifts.py`): a building
  landed between Warsaw and Krakow a little before each tax and lifted
  again after it; a Starport from Sevastopol in over Romania before
  each tax and out again; depots by SCV at both; later Konigsberg and
  Berlin.

Built: a landing spot for each city with the building's middle inside
its area (Krakow (135, 96), Warsaw (131, 92)), and the spots tried when
one is taken keep it inside; Warsaw's building lands, and waits while
the enemy holds the city (it goes from the tax rounds once it is
clear); the log says what each tax brought in and whether more than
Russia's own cities paid; the plan's turn south stands against the
general's east (the general may still send a hit south).

### Open: what air control like the strongest player's still needs

1. Air turns between the ground's boxes. He gives the Scouts an order
   every two or three seconds all game, while the ground keeps moving;
   the bot works the air in one block after a hit and parks it. The
   owner's rule is no air steering while a hit is sent and no ground
   orders while the air fights. Without a change here the air is at
   best present for one minute in five.
2. A faster look. Each look at the fleet costs 1.5 to 2.6 s (key, a
   click on a Scout's picture, Ctrl+C, a picture); he orders every 0.2
   to 0.4 s in a burst. The selected Scouts' life bars can be found on
   the screen as Norway's Dropships are, and the view re-centred only
   when they leave it.
3. Reading every enemy that shoots up: fighters, Goliaths, turrets and
   bunkers that still stand, in each Axis colour. Now: Battlecruisers
   and "men" (anything small and bright). Needs pictures; a short
   recording with each on screen.
4. Following the army instead of a point: a right-click on one of our
   own units makes the Scouts follow it; the fleet then needs no
   steering to stay over the hit.
5. The ground arriving together. The hit goes box by box for 45 s and
   dies as it arrives; the air cannot save a hit that is already dead.
6. Scouts lost from the keys (hit 2 flew with 7 of 15), and the fleet's
   first sortie with the first wave.

## Trial 46 (build 44e5a25, 14.3 min): the tax pays; the Scouts die between the fights

Tax and plan (the first game with the new spots):

- Warsaw's building landed at 281 s and "Warsaw 200" stands in the tax
  list at 326, 528 and 731 s. Krakow's line was read once, and a depot
  stood there from 648 s. At the last tax the minerals rose by 3,950:
  800 more than Russia's own cities pay (Warsaw, Krakow, Romania,
  Serbia). Belgrade's factory was taken ("Factory 7 --> Soldiers +
  Artillery" in the list at 731 s).
- The turn south came at 282 s (the plan against the general's
  "Berlin"): Romania cleared, on into Serbia, Factory 7 reached and
  held, then on toward Amsterdam, where it was lost at 646 s.
- The tax ledger wrote nothing: it wanted two readings alike within
  twelve seconds and the readings came further apart. Rewritten: a
  rise from one reading to the next, written down when it stops.
- The minerals never ran out; the supply limit (200) was what held the
  army.

Air: 27 of 28 Scouts lost, none of them in a strike.

- First hit: the fleet waited ahead of the mass for 20 s and fought for
  45 s; no Battlecruiser came into its view; six Scouts in, six out.
- Over Serbia, "with the army" beside the white bunkers ("the fleet is
  near Bunker 3"): 7 of 19 lost by 458 s. No dogfight was running, and
  nothing counted the Scouts outside one.
- Over Germany, following the troops sent on toward Amsterdam (Munich,
  Prague): all 15 lost between 549 and 664 s, the same way.
- Third hit: six new Scouts on the key at 756 s (seen in the panel),
  sent to wait 20 tiles ahead of the massing place while the boxes went
  (50 s); one left at 808 s.
- In that last fight the new reading saw Battlecruisers in 30 pictures
  (two or three, with 0 to 11 men round them) and said each time "too
  few Scouts to go for them": one was left.

Built:

- The fleet waits beside the massing place (14 tiles across, 6 along
  the way to the target), by our own men, not far ahead; not at all if
  the enemy stands there.
- Out with the army, the Scouts are counted every ten seconds
  (`fleet_guard`): two lost since the last count, the fleet falls back
  ten tiles toward the massing place and stays 30 s; half of the most
  it had out lost, it goes home (the owner's rule, now also between
  the fights).
- It follows the army by a plain move, not an attack-move, and its spot
  is pushed out of reach (eight tiles) of every turret and bunker the
  Axis and the white player started with whose place still shows his
  colour on the minimap.

Still open from this game: the strike on Battlecruisers has not yet
had a fleet to strike with.

## 29 November 2026: fighters read off the picture; the camera's rectangle

Built without a new game, from the recordings held (the owner: go on
with the eyes and the board before the next trials).

- Germany's Scouts are read off the dogfight's own picture
  (`eyes/foes.py`: red paint with gold on its rim), in the same 75 ms
  as the Battlecruisers and the men. The strike rule counts those
  beside the ships at once (`strike_choice`); until now it had only the
  model's count, some seconds old. The model is still asked, and the
  larger count stands. Numbers and limits: `docs/eyes-notes.md`.
- In a dogfight the camera follows the fleet, and the view's white
  rectangle on the minimap passes for the white player's colour. Pieces
  of it fell inside the fleet's reach and were counted as enemy by
  `ground_cover` (the rule that sends the fleet home for want of
  cover). It is found and left out now, for every rule that counts the
  white player. How large the fault was in play is not known: 3 to 23
  pixels on the recorder's pictures, fewer and not at every look on
  lossless ones.

Not played yet: both of these, and the three changes of the section
above.

## Trial 47 (build b606d57, 19.8 min): the first strikes, beside the guns

What the game showed:

- The fleet went for Battlecruisers twice, the first strikes played.
  At 2:00, "1 Battlecruiser seen, 2 men round them, 6 Scouts of ours:
  nothing covers them, the fleet goes for them". Two Scouts were lost
  in five seconds, at 2:05 "8 men round them: too many men", and at
  2:07 the fleet was lost from sight. The ship lived. At 11:37, "2
  Battlecruisers seen, 3 men round them, 4 Scouts of ours: nothing
  covers them" (four to two passed the odds of 1.5); by 11:52 three
  Scouts were left of seven.
- Both times the ships hung over the German line by Konigsberg: one
  to five tiles from a bunker, with a Missile Turret within seven. The
  rule looked at men and fighters round the ships, not at the guns.
- The guard between the fights worked: a step back at 7:21, home at
  half the Scouts at 9:00. About sixteen Scouts were lost in the game.

The map's own numbers (its unit settings, read from the map file; the
weapons placed by the game's weapon list, which four weapons that kept
their usual numbers confirm): a Battlecruiser ("Battle ship") takes
700 at armour 5, and its guns do 70 to the ground and 50 to aircraft;
our Scout ("Light Fighter") takes 220 and 40 shields at armour 3, and
does two missiles of 20; Germany's gold Scouts ("German Messerschmitt")
take 200 and 80 at armour 4; a Missile Turret's missile does 40, twice
for every shot of a Battlecruiser; a bunker holds infantry that do 14 a
shot. Counted shot by shot, each side on one target at a time:

| Scouts on ships | Scouts left | ships left |
|---|---|---|
| 3 on 1 | 2 | 0 |
| 4 on 1 | 4 | 0 |
| 3 on 2 | 0 | 2 |
| 4 on 2 | 1 | 0 |
| 6 on 2 | 5 | 0 |
| 6 on 4 | 0 | 3 |
| 8 on 4 | 3 | 0 |
| 12 on 4 | 10 | 0 |

A turret alone kills a Scout in about four and a half seconds, a bunker
of four infantry in about four.

Built:

- A standing turret or bunker of the enemy's within eight tiles of the
  ships keeps the fleet off them: "a turret or bunker beside them, the
  fleet holds off" (`strike_choice`, `strike_guns`). Standing means the
  map file lists it and its place still shows his colour on the
  minimap, or lies under the view's rectangle. On the recorder's
  pictures of both strikes the fleet now holds off.
- At least two Scouts to a ship (it was one and a half): below that
  every Scout is lost. Eight still go for the four ships of trial 45,
  as the owner asked.
- Whether a gun stands is told by looking round its place, not by
  walking through every enemy pixel (0.1 ms, was 9; the same answer on
  300 minimaps).

Open: in this game every ship the fleet saw stood by a gun, so with
these rules there would have been no strike at all. Whether Germany's
ships ever stand clear of its guns where our army fights is for the
next game to show.

## 29 November 2026: hands in the dogfight (step 5 of docs/adaptive-plan.md)

Read off the logs of trials 45 to 47 with `bench.py hands`: in every
dogfight an order came only every 1.7 to 2.4 s, because before each the
fleet was found by Ctrl+C (0.76 s) and the turn then waited; nearly all
of a fight went in gaps of a second or more. Now the fleet is followed
on one picture between finds (at most every 3 s), the hops keep their
pace (1.2 s at least; each new move stops the Scouts firing) with looks
in between, the first find is not made twice, and a key found empty
twice is left out of the orders with a line in the log. The details and
what is still open are under phase 3b of the adaptive plan.

## 29 November to 4 December 2026: fights by the trade (step 6 of docs/adaptive-plan.md)

The owner: a fight is taken when the bot thinks it wins the trade, and
left when it does not, to wait for another opening; one of his fighters
is worth more than one of ours, one of his Battlecruisers more than four
of ours, and numbers count. So the dogfight plays each fight out in a
small simulation (`bot/trade.py`) from what is seen: the strike on
Battlecruisers, the fighters attacked first, every hop toward him and
every target are taken only where the trade is ours, and one reflex
backs the fleet off, away from him, when the trade by the fleet goes
against us. The fixed rules they replace (odds of two Scouts to a ship,
a man to a Scout under the ships, a fighter to two Scouts, guns within
eight tiles, three men to a Scout, two fighters to a Scout, three
Scouts lost in 4 s) are gone; losses are evidence of what is not seen.

The trial 47 section above used the wrong ships and no upgrades:
Germany's Battlecruisers are the map's "Battleship" (850, 70 at
aircraft; trial 47's replay shows the strikes went at that unit), our
Scouts have armour 5 and missiles of 22, his Messerschmitts armour 5
and missiles of 27, his Infantry 16 a shot. Counted shot by shot with
those, four Scouts on two ships kill one and are all lost, and eight on
four kill three and are all lost (the table above said one and three
would live). The details are under phase 3c of the adaptive plan.


## Trial 48 (5 December 2026; build 7ece6df, 18.6 min): every Scout lost, most of them following the army

The first Russia game on a build with the hands in the dogfight
(step 5), the trade and its reflex (step 6), the board with the map's
schedule, and the hardened ship eye. Read off the log, and off the
recorder's frames where the log is not enough (the frames lie about
0.15 s behind the log, measured from the mouse's places in both). No
error and no loop is in the log. Times are the log's.

### The game

- **Opening.** Upgrades at 0:05, the gun and six Scouts on key 9 by
  0:15, marines at 8 of 8 barracks at 0:23, the starting army ordered
  to the massing place at 0:46 (26 groups), 12 Scouts keyed afresh on
  9, 0 and 8 at 1:10.
- **Hit 1, at Berlin (1:15 to 3:54).** The fleet was put beside the
  mass at 1:15, the boxes went from 1:17, "most of the ground sent in
  29 s (34 groups): now the air" at 1:33; all of it sent in 85 s (82
  boxes, 6 empty, 6.9 units a box). The board named our losses by
  Krakow at 1:38, Warsaw at 1:51 and Konigsberg at 2:19; the hit was
  given up at 3:54.
- **The air in hit 1.** At 1:33 the dogfight found "the fleet" at
  119, 72: over Konigsberg's line, 41 tiles ahead of the mass, 18 s
  after it had been told to wait beside the mass. The frames show one
  or two Scouts there for the whole fight. It gave 13 orders in 42 s
  and ended at 2:16, "no enemy left near the fleet". The fleet then
  got no order until 2:50. Counts: 12 at the start, 7 more from the
  factories at 2:38 to 2:44, 13 on the keys at 2:46, 7 at 3:00, 7 at
  4:27: the 12 it began with were gone in three minutes.
- **Hit 2, at Romania and on through Serbia (5:26 to 10:44).** 120
  men; sent in 71 s (75 groups, 7.7 a box). The fleet (7 and 6 new)
  followed at 6:48. Four Scouts were lost by 8:01 (the fleet was
  "near Bunker 3" at 8:02), four more by 10:01. At 10:11 the fleet
  was ordered after the army to 104, 106, Munich; the board had named
  Germany's 12 Messerschmitts from the map at 9:55, 28 s before they
  came. At 10:44 the hit was given up and the fleet sent home; at
  11:37 the keys held none of the eleven.
- **Hit 3, at Romania again (13:55 to 18:01).** 153 men, 7.3 minutes
  after hit 2 was sent (the minerals were at 0 from 10:50 to 13:02);
  sent in 76 s (82 groups, 7.5 a box). Six new
  Scouts went along and six more joined at 16:08. At 15:42 the fleet
  "fell back 10 tiles" for five Scouts it had not lost (below). At
  16:28 it was ordered to 106, 107, Munich, again; at 16:39 the board
  wrote "in view by Munich: 0 Battlecruisers, 9 men, 25 fighters"; at
  16:43 four were gone, at 16:58 "half the Scouts lost (0 of 12
  left)", at 18:14 the keys held none.
- **The tax.** Buildings were floated to Warsaw, Krakow and Romania
  at 3:01 to 3:15 and to Romania again at 8:57. The tax paid 3,350 at
  8:22 (200 more than Russia's own cities), 2,150 at 13:24 and 3,650
  at 16:59 (500 more). All three tries to make an SCV for a depot (at
  7:53 for Krakow, at 9:46 and 17:04 for Factory 7) ended "the command
  centre did not start an SCV": no depot was built (below).
- **Heard.** No ally's line and no order to Russia is in the log: 82
  chat lines, 60 of them the map's, the rest the bot's own
  announcements read back. The model's general was asked 48 times;
  twice it ordered the fleet's keys to the mass and "0 of 3 group
  orders given" followed (the fleet takes orders from its own code
  only).

### Where the 43 Scouts went

Forty-three Scouts went onto the keys (12 at the start, 31 from the
factories in five lots) and by the keys' counts none was left at 18:14.
Not one was lost in a strike on Battlecruisers (none was tried), and
the two fights the dogfight ran account for few. By sortie:

| sortie | Scouts | lost | where the counts place it |
|---|---|---|---|
| 1 (hit 1) | 12, then 7 more | 12 | 6 by 2:46, 6 by 4:27: over Konigsberg's and Warsaw's line, with the army |
| 2 (hit 2) | 13, then 6 more | 19 | 4 by 8:01 (Romania to Serbia), 4 by 10:01, 11 after the order to Munich at 10:11 |
| 3 (hit 3) | 6, then 6 more | 12 | 4 within 15 s of the order to Munich at 16:28, 8 in the next 15 s |

What the evidence shows of the causes:

1. **Scouts are boxed with the ground and go where it goes.** The
   fleet waits beside the mass, inside the hit's views, and since 28
   November a box that catches Scouts keeps them ("the fleet's own
   order calls them back"). Frames with the order's cursor up show a
   Scout among marines at 1:19, two with a marine at 1:26, three with
   a tank at 5:58, and at 14:32 six Scouts and a tank: the whole
   fleet, sent by attack-move at the hit's target. The Scouts are
   faster than the men and arrive first and alone.
2. **The dogfight takes one Scout's place for the fleet's.** It finds
   the fleet by the first Scout picture of a key. In hit 1 that Scout
   was one flown ahead with the ground; all three keys were then
   ordered to it, and the trade was reckoned with "12 scout" while one
   or two were on the screen (both times the reflex fired, at 1:49 and
   2:05, a burning bunker and our own tanks were beside a single
   Scout). Backing off was right for one Scout; the reckoning was not
   the fleet's.
3. **After a dogfight ends the fleet is left where it is.** "No enemy
   left near the fleet" at 2:16 put it "with the army" with no order;
   the next came at 2:50. It hung over Konigsberg's line meanwhile.
4. **The guard between the fights kept old counts** (fixed, below).
   Its counts start afresh only when the fleet is parked by the guard
   itself. When a hit is given up the fleet is sent home by another
   path and the counts stay. So in hit 3, the first count (6, the
   whole new fleet) was compared with the 11 of hit 2: "5 Scouts lost
   with the army since the last count (6 left): it falls back 10
   tiles", for no loss. And the first count of a sortie had nothing to
   be compared with: 13 on the keys at 2:46 and 7 at 3:00 said nothing,
   and the fleet stayed out until 3:54.
5. **With the army, the fleet is steered by a plain move to the
   army's middle** (the trade is asked first now, below), wherever
   that is, every 10 to 60 s. Before the order only the patches of his
   colour near the spot were counted (`enemy_near_fleet`), three to a
   Scout, and the trade was not asked. Twice the army's
   middle was Munich, where Germany's fighters gather; 23 of the 43
   Scouts were lost there. The board knew both times (the schedule at
   9:55; "25 fighters" in view at 16:39), and Russia's play does not
   read the board.

### Against the plans' targets

| measure | target | trial 47 | trial 48 |
|---|---|---|---|
| dogfights ended "out of sight" | 0 | 3 of 4 | 0 of 2 |
| plain moves among the fleet's orders | 80% and more | 98 of 129 (76%) | 88 of 98 (90%) |
| fleet's orders a minute, whole game | 8 to 10 | 6.5 | 5.3 |
| orders a minute while fighting | 60 and more | | about 19 (13 in 42 s) |
| Scouts lost in the worst 20 s | a quarter at most | | 6 of 13 (2:46 to 3:00); 8 of 8 (16:43 to 16:58) |
| first air action | 1.5 min | | waiting beside the mass at 1:15, with the hit at 1:33 |
| the fleet found by Ctrl+C | | 69 times, 0.76 s each | 22 times, 0.78 s each; 22 looks followed on one picture; 1.6 s the longest without a look |
| ground to air, hands | under 0.5 s | 1.97 to 2.20 s | 1.45 s |
| dogfight orders apart, in the middle | | 2.40 s | 3.26 s (the trade refused the hops) |
| inputs a minute; share of the game in gaps of a second or more | | 264; 18% | 266; 19% |
| reflex, from the look to the order | 0.3 s | | 0.59 and 0.66 s (two firings) |
| the board: a look | under 0.1 s, every 1 to 2 s | | 29 ms, one every 2.1 s (541 looks) |

- The first sortie went with the first wave (an open item of the
  adaptive plan): met, and it is where the first twelve were lost.
- "Scouts dropping off the fleet keys": not seen. Every recount whose
  pictures were kept (2:46 and 4:27) matches its pictures; the counts
  fell because Scouts died.
- The reflex "the trade against us" fired twice, neither time falsely
  for what stood there (a bunker, in flames, beside a single Scout),
  both times on the wrong number of Scouts (cause 2). No strike was tried; the
  "Battlecruiser uncovered" reflex did not fire. The share of his men
  taken as shooting at aircraft (0.7) cannot be judged: one man was
  near the fleet each time.
- The board named hit 1's losses at 1:38, 21 s after the first box
  was sent; the play, which does not read the board, gave the hit up
  at 3:54. Places flickered: Konigsberg between Germany and
  "fought over" many times (4:03 to 5:22, 11:21 to 11:32), Munich the
  same (10:15 to 11:20, 16:54 to 18:29), Antioch between an owner and
  nobody four times.

### Faults found outside the air

- **The SCV for a tax depot: three tries of three failed, and each
  failure had made units** (fixed, below). `start_scv` read the minerals 0.15 s after
  the key and again 0.15 s after a click on the button. The game
  answers later than that (0.3 to 0.6 s here) and the number then
  rolls down over about half a second. So both readings showed no
  drop: the key had queued one SCV, the click a second, and the try
  was written off ("did not start an SCV") with two SCVs in the queue
  (the kept pictures of 9:46 and 17:04 show the centre selected and
  both). The same line is in trials 40, 41 and 47.
- **At 7:53 the order went to the wrong building** (fixed, below). A building that
  had just landed at Warsaw was still selected; `pick_building` takes
  any building selected for the one it clicked. The command centre at
  157, 51 is never hit by its clicks: they are aimed with the older
  view formula, which is two to three tiles high there (the building
  stands at about 936, 684 on the screen, the seven clicks went to
  y 487 to 557). With nothing selected before, it fails and the other
  centre is used; with a building selected before, it "succeeds". The
  button meant for the SCV was that building's first one: an aircraft
  for 400 minerals and 400 gas was made at Warsaw.
- **"A body has not moved after 3 orders" (12:16, 13:16, 16:18): none
  was stuck.** At 12:16 three marines stood on a corner spot of the
  mass's own grid (12, -12 tiles from its middle) and were sent to
  that same spot: the grid is 24 tiles across, and what counts as "at
  the mass" is 15 minimap pixels, about 13 tiles, round the middle. At
  13:16 four marines stood by another corner spot. At 16:18 two tanks
  near Factory 2 show the order taken. A spot where new men keep
  coming counts as one body that never moves.
- **The hit's boxes are not sized from what they take.** The lines
  that did it have been unreachable since 28 November (after a
  `continue`); `screen_per_box` stays at 12. It made no difference
  that can be shown: by the end of a game a box had held 6.5 units on
  average in trial 40, when the lines ran, and 6.6 to 8.0 in the eight
  trials since. The lines are taken out (below).
- **Boxes at the screen's right edge** (mended on main since, by the
  edge guard): 43 boxes ended at x 1916 or 1917. After 29 of them the
  view was a tile or more from where it had been, a dozen times
  straight to the right by three to twelve tiles within half a second
  in the middle of a hit's view, whose other boxes had been planned on
  the picture before. Three times the mouse rested there for 1.8 to
  3.5 s after the mass's spreading box, and the view ran 40 to 72
  tiles to the map's end; the next thing done was a click on the
  minimap, so nothing was lost by those.
- **The chat's reader** (mended on main since): the bot's own line was
  read back in an ally's colour three times (0:39, 1:08, 5:28) and in
  its own nine times. Nothing was done on them, and no order was there
  to miss, as far as the log and the new eye's reading of the frames
  show.

### Built (11 December 2026)

Three faults whose cause the log and the frames settle, each with its
tests; and lines that never ran, taken out.

1. **The guard's counts start afresh on every way home and out**
   (cause 4). `guard_afresh` is called wherever the fleet is sent home
   or out (parked by the guard, a hit given up, the army recalled,
   every Scout lost, `return_air`, sent with a hit, staged beside the
   mass), not only where the guard itself parks it. The first count of
   a sortie is held against what the keys held when they were last
   counted, so 13 on the keys and 7 at the first count now says "six
   lost"; and new Scouts that join while the fleet is out are added to
   the last count (`guard_grew`), so Scouts joining do not hide a
   loss. Tests: three in `tests/test_fleet.py`.
2. **The SCV for a depot.** `start_scv` waits for the game's answer:
   the minerals are read until they stand still (`steady_money`), the
   key is pressed, and a fall of the SCV's price is looked for during
   `SCV_ANSWER` = 1.2 s, a look every 0.1 s (`money_fell`); only when
   none comes is the button clicked, and waited on the same way. (1.2 s
   rests on this game: the answer came 0.3 to 0.6 s after the key and
   the number rolled for about half a second more.) And only a command
   centre is asked: `select_building` clicks it where it stands by the
   exact view (`view_after_click`, Norway's work) and takes the
   selection only when the first command button is the SCV's
   (`live.centre_selected`, `data/centre_card.png`). That button's
   cell was the same in five frames, with the centre idle and with it
   training; the nearest other first button (a build menu) differs by
   18, the building that was taken for the centre at 7:53 by 20; the
   limit is 12. Tests: five in `tests/test_tax.py`, one of them the old
   test rewritten on a game that answers late and whose minerals roll.
3. **The trade is asked before the fleet is steered to the army's
   middle** (cause 5). The picture the steering already takes of the
   spot is read by the eye that names his units, and the fight
   simulation is asked as in the dogfight (`steer_trade`): where the
   trade is under `TRADE_TAKE` the fleet holds further back, toward
   the massing place, four tiles at a time (as it did for too many
   men), and the log says "the trade by ... is not ours". It is asked
   only when that picture shows aircraft of his. His fighters and
   Battlecruisers count wherever the picture shows them (they fly, and
   the fleet is sent there to stay until the next look); with them,
   his men within their reach of the spot count too. His men alone
   stay with the count of three to a Scout: the fleet is sent over our
   own troops, who are fighting those men, and the simulation sets the
   fleet alone against them (it would hold twelve Scouts back from six
   marines, at 0.9). His turrets and bunkers are left to `off_guns` as
   before. On the frames of the two looks at Munich the eye reads ten
   fighters (10:10) and fourteen (16:28); the old count was 8 and 9
   patches against limits of 33 and 36; the trade for the 11 and 12
   Scouts the fleet had is 0.8 and 0.5 (a fight is taken from 1.2).
   Run over all steering orders of trials 47 and 48 that have a frame
   of their look (16), the rule speaks at these two and refuses both;
   at the other fourteen it says nothing. It costs about 90 ms a look.
   Tests: three in `tests/test_fleet.py`, two of them on the pictures
   of those two looks.
4. **The unreachable box-sizing lines in the hit's view are taken
   out.** Nothing the bot does changes.

What the steering trade does not do: when the trade there is ours the
fleet still flies in by a plain move and shoots only what its Scouts
pick themselves; and a fleet held back is still out, four to sixteen
tiles behind the army's middle, until the hit ends.

The whole suite passes (822 tests, ten of them new). The test bench
over the 34 recordings held, against the base (eebb92e): 0 changed.
The bench replays the eyes and the board; the steering's trade is not
among what it replays, and was checked by the run over the steering
orders above.

A caution for test pictures, found while making these: the eye's count
of his fighters rests on colour at the scale of a few pixels. Saved
again as JPEG with the usual colour subsampling, the two frames read 6
and 10 fighters, not 10 and 14 (with which the first trade would have
passed as ours). The test pictures are saved without subsampling
(they read 10 and 13).

### Open after trial 48, with what each rests on

1. **The dogfight takes a stray Scout's place for the fleet's, and
   reckons with the keys' count** (causes 1 and 2; the 12 Scouts of
   the first sortie). Established: in hit 1 the fleet was told to wait
   at 151, 64. That is 9 tiles west and 12 north of the mass's
   middle, on the mass's own grid (its outer spots are 12 tiles out),
   so the hit's boxes were drawn over it; 18 s later the dogfight's
   first find put "the fleet" 33 tiles from there, where the frames
   show one or two Scouts, and all three keys were ordered to it. In
   hit 3 the parked fleet (by Smolensk's beacon, 20 tiles east of the
   mass's middle) was inside a hit's view at 14:32 and the first box
   planned in that view was drawn round its six Scouts; they flew
   toward Romania until the fleet's own order at 15:07, and none was
   lost by it. So the owner's rule of trials 40 and 44 (Scouts in a
   box go along; the fleet's next order calls them back) holds when
   that next order is a plain move to a place, and fails when it is a
   dogfight that begins where one Scout is. Proposed: at a dogfight's
   start, a find far from where the fleet was told to wait, or with
   far fewer Scouts on its picture than the keys hold, is a stray: the
   keys are first gathered by a plain move at the waiting place, and
   the trade is reckoned with the Scouts seen there. And the waiting
   place beside the mass is put outside the mass's grid. Not built:
   the first needs an eye that counts our own Scouts on the game
   screen (Germany's fighters are gold Scouts too).
2. **After a dogfight ends the fleet gets no order** (cause 3): 34 s
   in hit 1, while the rest of the hit was boxed. Proposed: the
   dogfight's last act is the plain move to its waiting spot behind
   the army's front, which it already works out. Built (below).
3. **With the army the fleet never gets a dogfight** after the hit's
   first one, and in a Balkan hit not before the army is sent on into
   Serbia: his aircraft over our army are met by plain moves. Now that
   the trade is asked there, the proposal is that a trade that is ours
   with his aircraft in the picture starts the dogfight instead of the
   plain move. For the owner to say: it takes the hands from the
   ground for as long as it lasts. **The owner, 11 December 2026:**
   "yes the bot should control the fighters to fight them." Built
   (below).
   And asked whether, when the trade is not ours, the fleet should
   wait behind the army (as built: 4 to 16 tiles back) or fly home
   until it is larger: "they should wait behind the army." Confirmed
   as built.
4. **The place where his fighters gather is known before the fleet
   goes** (the schedule said Germany's twelve Messerschmitts 28 s
   before they came; the board saw 25 fighters by Munich). Russia's
   play does not read the board (the adaptive plan, phase 3); the
   steering trade sees only what one picture of the spot shows.
5. **"A body has not moved after 3 orders"** is said of the mass's own
   outer spots and of a place where new men keep coming. Proposed:
   what counts as "at the mass" covers the grid the mass is spread on,
   and a body is the same body only while its number does not grow.
6. **Whether the count of 0 Scouts at 16:58 was all dead or some out
   of the count** is not settled by the kept pictures; at 18:14 the
   keys held none.
7. **Players' names stand in a few strings of the code** written
   before the rule (the head and two comments of `bot/trial.py`, one
   log line there, one line of `bot/general.py`). Not changed here;
   for the owner to say.

### Built on the owner's answer (11 December 2026): the fight over the army

**Where it begins.** The steering looks at the middle of our troops
before it sends the fleet there (`steer_fleet`). Where that picture
shows aircraft of his and the trade (`steer_trade`) is ours, 1.2 or
more, the dogfight is begun there in place of the plain move
(`fight_over_army`); the log says "his aircraft are over our troops by
... and the trade is ours (...): the fleet fights them there, 20 s at
most". Where the trade is not ours the fleet holds further back as
before, and no fight is begun from a spot it has just been held back
to: there it waits, as the owner said.

**What the fight is.** The dogfight that was there, with three things
of its own (`dogfight(..., over=, limit=)`):

- The spot the steering looked at is the army's place for the whole
  fight. Every hop is kept within six tiles of it (`ANCHOR_REACH`),
  only what is within seven tiles of it is attacked (`STRIKE_REACH`),
  and the waiting place is five tiles behind it. So the fleet stays by
  the troops whose sky was judged, whichever Scout the game shows when
  it is asked where the fleet is. (A strike on Battlecruisers the
  trade allows keeps its own rule, as in every dogfight.)
- His fighters count as the eye reads them off each picture: as enemy
  near, so the fight is not taken for quiet, and as targets, the
  nearest one from each fresh picture (an attack order on it from
  every fleet key, 2.5 s of shooting, a hop back, the next). Until now
  a dogfight attacked his fighters only when the model had named them,
  and looked for them only while his men were near the fleet; begun
  for his aircraft, it would have waited twelve seconds and ended.
- It ends as soon as the trade turns against us (the reflex's step
  back, or his fighters near outweighing the fleet): it was begun for
  a trade that was ours, and the fleet then waits behind the army.

**How long, and what ends it.** `ARMY_FIGHT_TIME` = 20 s at most, a
proposal. The reason for 20: it is the span the trade is reckoned over
(the simulation plays a fight out for 20 s, `SECONDS` in
`bot/trade.py`), so the trade that began the fight says nothing of
what comes after; the steering then looks at the spot afresh. It is a
third of what a dogfight after a hit may take (60 s). Sooner ends, all
the dogfight's own: no enemy near on six looks once it has fought
(about nine seconds); nothing to shoot for twelve seconds once it is
over the army; the trade turned; the fleet lost from sight on three
finds; half the Scouts gone, too little of our ground under them, or
the hit gone (these three send it home). After a fight the ground has
the hands for `ARMY_FIGHT_REST` = 20 s before another may begin (a
proposal: as long as a fight may take, so the air has the hands half
the time at most while his aircraft stay); in that time the steering
does what it did before. The guard's counts start afresh after a
fight, which counts its own Scouts.

**The dogfight's last act** (point 2 above), in every dogfight: when
it ends because the fight is over, the trade turned or the fleet is
out of sight, the fleet's keys get a plain move to the waiting place
five tiles behind our army's front, clear of his guns (the place the
dogfight already sends it to when nothing is near), and the log says
"the fleet waits behind our army's front, at ...". When the time is up
with the enemy still there no order is given: the Scouts are left
shooting. Where no army of ours is seen there is no such place and no
order, as before.

**Point 1 (the stray taken for the fleet) was not needed for this.**
With the army's place fixed at the spot looked at, a stray Scout
shown by the game cannot draw the fleet away: orders are tied to the
spot, and the one order that is not (the step back when the trade
turns) ends the fight and is followed at once by the move to the
waiting place. What a stray can still do is make the reckoning inside
the fight wrong, since the trade there is read round the Scout found
with the keys' count. That is as it was.

**Not changed.** The dogfight after a hit, and on the way into Serbia,
still leaves his fighters to the model's naming. Whether the eye's
reading should be used there too is for the owner to say after a game
has shown the fight over the army.

**Tests** (`tests/test_fleet.py`): on the first Munich picture of
trial 48, 36 Scouts against the ten fighters start the fight, with its
spot and limit, and no second one before the ground has had its turn;
with 11 and 12 Scouts against the 10 and 14 the fleet still holds
back; no fight from a spot held back to; in the simulated fight the
eye's fighters are attacked from every key and every hop stays by the
spot; the ends by time, by the trade turning and by no enemy left; the
last act with and without an army in sight; and the whole from the
steering's call to the wait behind the front. The whole suite passes
(928 tests, seven of them new); the test bench over the 35 recordings
held, against the base (9b8a391): 0 changed. The bench replays the
eyes, the board and the reflex over recorded fights; it does not play
a fight, so what the hands do in this one is shown by the simulated
fight only. Untried live.


## Norway's air (11 December 2026): the plan

The owner, 11 December 2026, asked whether Norway's fighters should go
with a retake of Finland: "No - it needs to control its air similar to
Russia. Its air has its own priorities and tasks." And: "Norway air
should generally support, teals air fleet but only if its air is in
proximity around Norway's terriority. Players should be also to call
air support for it similar to russia. Norway air priorities are to
escort dropships (when drop locations are far away: like france, or
spain areas)".

### What Norway's air is, on this map

- The map's "Standard Fighter": a Wraith. 180 hit points, armour 2, no
  shields; at aircraft one missile of 40 (explosive) every 22 frames,
  at the ground 10 every 30, both at 5 tiles (the map's unit settings
  with Norway's upgrades at the start; the UK's plain ones are the
  same, its "English Spitfire" is a hero Wraith of 46).
- Four come with the "New Army" at the camp ("Norwegian Military",
  tiles 126.5, 19.5) at 225 game seconds, 2:31 on the clock. Two more
  come every round at the tax by Sweden's Heavy Industry ("Factory 4",
  tiles 109.5, 40) while Norway holds it. Norway cannot build any (its
  Starport makes Dropships).
- In the recordings (trials 72 to 74) they never moved: the gathering
  for Finland boxed them, named them and left them, "4 fighter" at
  125 to 128, 18 again and again, and "4 fighter" then "6 fighter" at
  112, 40 to 42 once the Heavy Industry was Norway's. They hang over
  the camp's buildings in one clump, among the men and the tanks.
- The eyes name a fighter's small picture in a selection
  (`live.frame_kinds`: "fighter"). Nothing reads Norway's own fighters
  off the game screen: `live.men_seen` sees the orange of whatever is
  Norway's, a fighter's too.
- Every number key was in use in those games (the army 1 to 4, the
  Dropships 5, the Vultures 6, the Starport 7, the flight 8, the SCVs
  9, the Shetland Dropship 0).

### What of Russia's air is general, and what is Russia's own

General, and moved to `bot/air.py` (both countries use it):

- The place on the map of a screen point, and the view Ctrl+C gives
  with one unit picked (`screen_to_map`, `CENTRED_AT`,
  `view_centred_on`): how a fleet's place is asked of the game.
- The trade by a fleet: who of his would be in the fight at a point
  (`enemy_at`), where he stands (`enemy_middle`), the fight played out
  (`air_trade`, with the kind of our aircraft given), shot at with
  nothing to shoot (`shot_at_for_nothing`), the step back away from him
  and toward home (`away_from`), and the numbers a fight is taken and
  left by (`TRADE_TAKE`, `TRADE_KEEP`, `TRADE_LOOKS`, `TRADE_HOLD`,
  `TRADE_MARGIN`, `MEN_SHOOT_AIR`).
- An ally's ping on the minimap (`yellow_on_minimap`, `find_ping`).
- An ally's colour on the minimap that may be its air: over the sea,
  or moved between two looks (`flying_groups`, the reckoning inside
  `air_places`), with the land's picture (`_land`).

Already modules of their own, used as they are: the fight's simulation
(`bot/trade.py`, which gets the Wraith's numbers), the reflexes
(`bot/reflexes.py`), the eye that names his units (`eyes/foes.py`),
the chat reader (`bot/team.py`, `eyes/chat.py`).

Russia's own, left in `bot/trial.py`: the Scouts' keys with the Heavy
Artillery on them and their count, the gold of a Scout on the screen,
the massing place and the fleet's park beside it, the hits, the guard,
the steering with the army, the dogfight's loop with its hops, strikes
and targets, "@R bring air" with the model's count of an ally's
planes. The map's turrets and bunkers (`guns_standing`, `gun_kind`,
`off_guns`) stay there too for now: Norway's drops already use them by
trial's names, the tests patch them there, and moving them is a step
of its own.

### The steps

1. `bot/air.py`: the move above, Russia's play and tests as they are.
2. The fighters on a key of their own (`bot/norway_air.py`): a look at
   the camp, and at the Heavy Industry once it is Norway's; a box
   round units of ours seen there; every small picture named; a
   Ctrl+click on a fighter's picture keeps the fighters; they go on
   the key. A box that held no fighter is remembered. The key: the
   Shetland Dropship's (0) once Shetland is over, else a spare one.
   The fleet's place: the key, one fighter's picture clicked, Ctrl+C,
   the view read off the minimap.
3. The job "air" under Norway's chooser, short turns, in this order:
   the escort of a far drop; a player's call; the UK's air near
   Norway; else home at the camp. At every look at the fleet the trade
   is asked: a fight taken at `TRADE_TAKE`, left under `TRADE_KEEP` on
   `TRADE_LOOKS` looks, a step back from guns with nothing to shoot.
4. The chat: "@N bring air" (a ping is asked for), "@N air <city>",
   "@N air back"; each confirmed in one line.
5. The numbers as named constants, the notes, the tests
   (`tests/test_norway_air.py`).

Untried live, all of it.

## Norway's air (11 December 2026): as built

All five steps are built and tested in simulation and on two recorded
pictures. **None of it has been played live.** Every number below is a
named constant in `bot/norway_air.py` and a proposal until the owner
confirms it.

### The shared module (`bot/air.py`)

A pure move out of `bot/trial.py`; the test bench over the 35
recordings held shows no line of Russia's or Norway's changed by it.
`bot/trial.py` keeps thin functions under its old names (`enemy_at`,
`air_trade`, `shot_at_for_nothing`, `away_from`) that hand Russia's own
data to the shared ones (its guns, its focus order, its massing place),
so Russia's code and tests read as before.

### The fighters' key and place

- The key (`pick_key`): the Shetland Dropship's (0) once Shetland's
  stages are over, since nothing presses it for the Dropship after
  that; before, a spare key that is not one of the army's five and is
  not wanted by the Dropships, the Vultures or the flight (6 or 8 once
  the Barracks or the Command Center is down). With none free the
  fighters stay where they are, said once. `norway.spare_key` does not
  give the fighters' key to anyone else.
- Taking them (`take`): a look at a place where the map gives
  fighters (`sources`, from `data/schedule.json`: the camp from 2:31;
  Sweden's Heavy Industry six seconds after each tax, when Norway's
  colour shows there on the minimap); the units of ours seen within
  `SOURCE_REACH` 9 tiles; one box a turn round the nearest body of at
  most `BOX_FIGHTERS` 6 seen (`TAKE_BOXES` 1; the rest two seconds
  later); the panel read once it shows what the box took; every small
  picture named; a Ctrl+click on a fighter's picture keeps the
  fighters; onto the key; and off to `HOME`, nine tiles north of the
  camp, out of the views where the gatherings look for men.
- A box that held no fighter is left alone for `LEFT_FOR` 90 seconds.
- One unit alone in a box shows no small picture. It is named beside
  the key's fighters (`joined`): the key, a Shift+click on it where it
  was seen, and it counts only if the panel then shows exactly one
  picture more, every one a fighter. With no fighter on the key yet,
  one alone is left.
- The fleet's place (`find_fleet`): the key, the first fighter's small
  picture clicked, Ctrl+C, the view read off the minimap once a
  picture shows a unit of ours in the screen's middle; the key again.
- The count is read at every turn (`fleet_selected`); fewer than
  before are counted lost; `EMPTY_LOOKS` 3 readings without a fighter
  and the key holds none.

### The job "air"

Registered in `norway_jobs` after "marines" and before "tell the
allies". It is due only with the extras running, from `AIR_FROM` 5:00
on the clock, with the mines' men picked (`CAMP_FREE`), never while a
launch is ready (`norway.go_ready`), and when its next turn's time has
come or its task has changed. No pinned opening reaches it (they end
by 4:01), so no pin moved. Its own test reads the pass's picture for
the UK's air and for a ping, without hands.

The tasks, by `TASKS`' order:

1. **The escort of a far drop.** Far: the drop point `ESCORT_FAR` 95
   tiles or more from the Dropships' field. By the map: Frankfurt 97,
   Serbia 103, Cologne 106, Venice 109, Belgium and London 115,
   Luxembourg 117, Strasbourg 124, Cherbourg 131, Paris and
   Marseilles 134, Barcelona 160 and Madrid 173 are far; Oslo 69,
   Berlin 78, Kiel 79, Prague 80, Munich 87, Hungary 89, Romania 90
   and Amsterdam 91 are not. Learned from the Dropships' state after
   `launch` (`st.cycle`, `st.drop_at`); `launch` is not edited. The
   fighters are attack-moved along the Dropships' way, to
   `ESCORT_LEAD` 6 tiles ahead of where the Dropships will be at the
   next turn; where the Dropships wait, they wait. If the Dropships'
   own look at the drop zone gives the fighters no trade, they stop
   `SHORT` 12 tiles short of it. When the Dropships turn home, the
   fighters fly home.
2. **A player's call.** "@N air <city>" calls them to that city; "@N
   bring air" (or "@N air" alone) asks for a ping, looked for on the
   minimap for 10 seconds, as Russia's; "@N air back" (or "@N return
   air") ends it. A call lasts until it is called back. The place is
   looked at every `CALL_LOOK_EVERY` 10 seconds while the fleet is on
   its way or waits short of it. Each word is confirmed in one line
   by the job "tell the allies": "Norway: 4 fighters to Prague.",
   "Norway: ping the map for my fighters.", "Norway: my fighters fly
   home.", "Norway: air where? I do not know that city.", "Norway: I
   cannot find your ping.", "Norway: my fighters wait short of Kiel:
   too many there.", "Norway: Prague heard. My fighters escort a drop
   first.", "Norway: I have no fighters now.".
3. **The UK's air near Norway.** The UK's colour on the minimap at two
   looks two to ten seconds apart; what is over the sea or has moved,
   in groups; the biggest of at least `UK_AIR_PX` 4 pixels whose
   middle lies in `NORWAY_AIR`, tiles 60 to 165 across and 0 to 62
   down (Norway, Sweden, Finland, Murmansk and the sea round them;
   Denmark, Kiel and London are out). The fighters fly `UK_BESIDE` 5
   tiles on the home side of it, and the UK's aircraft seen beside
   them count on our side in the trade, as Wraiths. Not seen for
   `UK_FRESH` 30 seconds: home.
4. **Else home**, at `HOME`.

The owner gave the escort as the priority and the UK's air as what the
fighters generally do. A player's call is put between them here: this
is a guess, and one constant (`TASKS`).

### The fight

At every look at the fleet (every 6 seconds under way, every 1.5
seconds with his units by it, every 3 while the Dropships are out)
the trade is reckoned by `bot/air.py` and `bot/trade.py` with the
Wraith's numbers and the owner's rulings for Russia's air: taken at
1.2 (an attack-move at where he stands), left under 1.0 on two looks
running or when shot at with nothing to shoot (a plain move 6 tiles
away from him and toward home, off his guns, then 4 seconds' hold).
A Wraith is valued as a Scout (1.0, the same price).

### What is known to be weak, before any live game

- The eyes see the orange of three of four fighters on the recorded
  picture; the box is drawn round what is seen and reaches the fourth.
- Men, Vultures and fighters in one clump: a box takes twelve units
  at most, and may take twelve men and no fighter. The box is then
  left for 90 seconds.
- His fighters over a city's buildings are not counted by a look at a
  place (`norway.read_zone` skips the buildings' circles), and only
  Germany's units are read at all (eyes/foes.py): Italy's and Spain's
  aircraft are not seen. The escort to France or Spain flies into
  what the eyes cannot read.
- The UK's men walking on land move too, and read as its air.
- A fighter's place is where Ctrl+C puts the first one on the key; the
  fleet is taken to be together.
- The fighters do not defend home, do not go with a retake of Finland,
  and do nothing before 5:00.
- The table of answers (`data/answers_norway.json`) has no row for the
  air: nothing on the board changes its plan yet.

### Tests

`tests/test_norway_air.py`: in the simulated game (the screen answering
late too): the keying among Vultures and men, a box without fighters
left alone, one alone named beside the key's, the round's fighters
added, the key nobody else's, lost fighters counted; the job's test;
the escort of a far drop and none of a near one, the wait short of a
drop point; the UK's air near Norway and far from it; a fight taken
and left; the chat's words and their answers, the ping, the order of
the tasks; no turn longer than the chooser's 1.5 seconds. On recorded
pictures: a selection of fighters named, and four fighters by
Sweden's Heavy Industry seen by their colour
(`tests/data/fighters_factory_trial73.jpg`, cut from a recording:
ground and aircraft only).
