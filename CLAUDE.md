# Standing rules from the repository owner

Read this before building or changing any country's bot. The notes for
each country are in `docs/` (`norway-notes.md`, `air-overhaul-plan.md`,
`improvement-plan.md`); the plan for making the bots adapt to how a
game goes is `docs/adaptive-plan.md`; what the bots can read off the
screen, how well, and what they cannot yet, is `docs/eyes-notes.md`.
Tests: `python3 -m pytest -q tests`. A change to the eyes, the board or a
decision made from what is seen is also run over the recordings held,
before a live game: `python3 replay_tools/bench.py compare RECORDINGS
--base REV` lists what it changes (the test bench); `bench.py hands
RECORDINGS` reads from the bot's logs how quick its hands were.

Both countries keep a situation board (`bot/board.py`): what the bot
believes of the game, written to the log every 15 seconds and at every
change, with the map's schedule of reinforcements on it
(`data/schedule.json`, made from the map file by
`replay_tools/schedule.py`; said by `bot/schedule.py`). Norway's work
runs as jobs under a chooser (`bot/jobs.py`). Its table of answers
(`data/answers_norway.json`, every row a proposal until the owner
confirms it) reads the board and changes the plan when a situation
comes. Russia's script runs as jobs under the same chooser
(`bot/russia_jobs.py`); its table of answers
(`data/answers_russia.json`, every row a proposal) is written down
only: the log says when a situation comes, and Russia's play is
unchanged and does not act on the board yet. A new faction is built on
the board, the jobs and the chooser (`docs/adaptive-plan.md`, phase 3).

Notes, tests and commit messages carry no player names, and recordings
of games are not committed (the owner's earlier rule).

## Every new faction is built on Norway's seeing

The owner, 28 November 2026, after Norway's trial 69: every faction
built from now on is built upon the code written for Norway, with that
code as the reference, and must be able to do all of the following.

1. **It sees its men.** It finds them on the game screen by their
   colour (Norway: the orange shoulder pads) and draws a box only round
   men it has seen. Never a box where it sees none, never a grid of
   boxes over a place where men are expected to be.
2. **It knows what it selected.** Every small picture in a selection is
   named (for Norway: marine, Rifle Soldier, Elite Soldier, Heavy Tank,
   fighter, Dropship, SCV, Vulture). Only those who can do the job are
   sent, and anything not recognised is never treated as a man.
3. **Loading takes about a second for each transport.** One look shows
   the transports and the men. For each transport: a click on its body,
   a reading of how many are aboard, and it is either sent off full or
   given the nearest body of men (a box round them, a right-click onto
   it). The bot remembers which transports are loaded and keeps the
   loaded apart from the unloaded.

What these rest on, and so also belongs to every faction:

- The screen is read only once it shows the new selection (the game
  answers a click a little late), never after a fixed short wait.
- A click or box that misses is noticed and corrected from what is
  seen; places are aimed at by eye, not by remembered coordinates.
- The corners of the panel that reach into the game view are never
  boxed or clicked, and a window of the game's found open is closed
  before anything else is done.
- A screen picture that comes back black is taken again.

### The reference code

- `eyes/live.py`: `men_seen`, `frame_kinds`, `frames_shown`,
  `selected_rings`, `cargo_count`, `window_open`, `on_hud`.
- `bot/norway.py`: `settled`, `boxed`, `window_closed`, `our_men`,
  `box_round`, `boxes_for`, `group_for`, `take_boarders`, `load_step`,
  `call_men`, `clear_camp`, `board_by_sight`, `launch`.
- `tests/test_norway.py`: the tests of all of it, on real pictures and
  in a simulated game whose screen answers late.

### How a new faction is started

- The parts above that are not about Norway are moved into a module
  both factions use. They are not copied.
- What differs is data: the faction's colour on the screen and on the
  minimap, its units' pictures, its transports and their seats, its
  places.
- Before it is played, its tests show the three things above on real
  pictures of that faction and in the simulated game.

### Where this stood when the rule was given

- `men_seen` knows Norway's orange only, the unit pictures cover the
  eight kinds above, and the loading step is inside `bot/norway.py`.
- Russia was built before this rule and is an existing faction, not a
  new one. Its hits already plan their boxes round men seen on the
  screen (`own_on_screen`, `plan_screen_boxes` in `bot/trial.py`), in
  its own code; it does not name every picture in a selection, and some
  of its boxes at the start are drawn at set places.
- Norway's own version had passed its tests on recordings and in
  simulation, and had not yet been played live.
