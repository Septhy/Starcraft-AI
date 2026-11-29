# Making the bots adaptable: the plan

The owner, 29 November 2026: both countries follow a script and a
cycle. When a step fails (Norway does not take Finland) the bot does
nothing useful from then on. It has to adapt to how the game goes.

This is the plan for that. One phase a round, as with the air plan:
after each, a test game from the owner with the recording, and the next
phase starts from what that game shows. Nothing here has been built.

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

The same three first pieces are what Russia's air needs (short turns
for the air between the ground's work), so they are built once for
both.

## Phase 0: the situations and the answers (the owner; no code)

The bot can only react to what it has been given an answer for. The
first list, to be changed or added to by the owner. The second column
is how the board would know; the third is a proposal only.

| Situation | Known by | Proposed answer |
|---|---|---|
| Norway: Finland not taken | Red still stands there and few of ours are left near it, or it is past 2:30 | Stop ordering the attack. Bring whoever is left to Kiruna. Carry on with what does not need Finland (depots, marines, mines at Oslo). Go again with the next season's reinforcements. |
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
- One line in the log every 15 seconds and at every change. No change
  to play.
- Tests: the fake games, and the board read off the recordings of
  trials 45 and 69 against what those games are known to have been.
- Done when: in a test game every line of the board agrees with the
  recording, and it would have named the failure (if one happens)
  within 10 seconds.
- From the owner: one game each of Norway and Russia; if possible one
  in which something goes wrong on purpose.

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

## Phase 4: Russia on the same pieces

- Massing, the hit, the air, tax, defending home and the upgrades as
  jobs under the same chooser. The hit's boxes stay one job with many
  short turns.
- The air gets its turns between the ground's (the air plan's biggest
  open point). This needs the owner's rule changed: no air steering
  while a hit is sent, no ground orders while the air fights.
- Done when: the longest stretch without an order to the fleet in a
  fight is under five seconds, and a hit is sent no slower than now.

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

## Phase 6: a playbook that grows

- After every game the board's history and the outcome go into the
  lessons the bot already keeps: which answer was tried in which
  situation and how it ended.
- New situations found this way are added to the table of phase 0
  with the owner's answer.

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
| 2: jobs that can fail (Norway) | 1 to 2 | only when something fails |
| 3: the chooser (Norway) | 1 to 2 | timing |
| 4: Russia, with air turns | 3 to 5 | yes |
| 5: the commander | 2 to 4 | in unlisted situations |
| 6: the playbook | ongoing | no |
