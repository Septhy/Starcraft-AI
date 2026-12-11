"""Russia's play pinned input for input (docs/adaptive-plan.md, step 8,
stage 8.1): before its script is moved onto the jobs, small simulated
games are played and every key, click, box and picture taken, and every
line of the log, is written down with its time. The move is meant to
change nothing, and these show that it does not (as
tests/test_norway_pins.py did for Norway).

Whole games, played by `trial.run` in the pretend game of
tests/test_trial.py (GAMES): the game as it is; the first-minute hit;
the dogfight switched off with the screen off the other way; a general
that says hit Romania at once; the allies' orders heard one after
another.

The steering alone (STEERING), on the scripted looks of
tests/test_fleet.py: a dogfight with hops, Holds and a target picked,
and a strike on Battlecruisers that nothing covers. These two are
nothing but the dogfight, and every whole game has orders to the fleet
in it (its keys made, the fleet staged beside the mass, steered over
the army, moved off troops about to be boxed): a change to the steering
or the dogfight moves pins, and writes them again.

What they cannot show: the eyes on a real screen (the pretend game draws
squares; no Scout, no enemy and no money is ever seen in it), the
game answering late, and so any timing against a real screen; the tax
by SCV; the fleet found, counted or fighting in a whole game.

A change meant to change the play writes them again (one file a setup,
so that the setups it moved are seen), and the change in the files is
read before it is committed:

    python3 -m tests.test_russia_pins --write
"""
import json
import os
import re
import sys

import pytest
from _pytest.monkeypatch import MonkeyPatch

from bot import team, trial
from tests import test_fleet as tf
from tests import test_general as tg
from tests.test_norway_pins import first_difference
from tests.test_trial import FakeGame

PINS = os.path.join(os.path.dirname(__file__), "data", "russia_pins")
# lines the jobs may add (the job chosen and why, in the log only); every
# other line must stay as it was
FREE_LINES = ("jobs:",)
INPUTS = ("key", "click", "combo", "click_with", "drag", "type_text")
# what differs from one machine to the next, and is no part of the play
VARIES = [(re.compile(r"^build \S+$"), "build"),
          (re.compile(r"\d+ ms each"), "some ms each")]


def recorder(io):
    """Every input, picture and log line from now on, with its time."""
    events = []
    for name in INPUTS + ("log", "shot"):
        if not hasattr(io, name):
            continue
        real = getattr(io, name)

        def wrap(*a, _real=real, _name=name, **k):
            if _name == "log":
                text = str(a[0])
                for pattern, plain in VARIES:
                    text = pattern.sub(plain, text)
                events.append([round(io.now(), 3), _name, text])
            elif _name == "shot":
                events.append([round(io.now(), 3), _name, str(a[0])])
            else:
                events.append([round(io.now(), 3), _name,
                               repr(tuple(a) + tuple(sorted(k.items())))])
            return _real(*a, **k)
        setattr(io, name, wrap)
    return events


# ------------------------------------------------------------ whole games
class ScriptedEars:
    """The allies' orders as the chat reader would hand them over, each at
    its time on the game clock (no picture is read)."""
    context = places = None

    def __init__(self, script):
        self.script = sorted(script, key=lambda s: s[0])
        self.given = 0

    def watch(self, game_clock):
        return False

    def unwatch(self):
        pass

    def dead(self):
        return False

    def listen(self, picture, now):
        pass

    def lines(self, now):
        return []

    def orders(self, now):
        due = []
        while self.given < len(self.script) and self.script[self.given][0] <= now:
            due.append(team.Order(dict(self.script[self.given][1], colour="teal")))
            self.given += 1
        return due

    def trouble(self):
        return None

    def summary(self):
        return f"chat: scripted, {self.given} of {len(self.script)} orders given"


def allies_orders():
    """One of each kind, spread over the massing, a hit and after it."""
    return ScriptedEars([
        (12, {"kind": "commands", "said": "@R commands"}),
        (22, {"kind": "status", "said": "@R status"}),
        (40, {"kind": "stop", "wait_seconds": 45, "said": "@R wait 45"}),
        (70, {"kind": "upgrade", "said": "@R upgrade"}),
        (100, {"kind": "go", "front": "balks", "place": "balks", "said": "@R hit balks"}),
        (150, {"kind": "tax", "place": "Warsaw", "said": "@R tax Warsaw"}),
        (170, {"kind": "mass", "place": "Warsaw", "said": "@R mass at Warsaw"}),
        (200, {"kind": "bring_air", "said": "@R bring air"}),
        (230, {"kind": "return_air", "said": "@R return air"}),
        (250, {"kind": "go", "place": "Krakow", "said": "@R hit Krakow"}),
        (290, {"kind": "reset", "said": "@R reset"}),
    ])


# name: (seconds, the screen's error, settings of bot/trial.py, general, ears)
GAMES = {
    "the game as it is, 480 s": (480, (40, 80), {}, None, None),
    "the first-minute hit, 150 s": (150, (0, 0), {"RUSH_ODDS": 1.0}, None, None),
    "the dogfight off, the screen off the other way, 200 s":
        (200, (-60, 10), {"DOGFIGHT": False}, None, None),
    "the general says hit Romania, 300 s":
        (300, (40, 80), {},
         lambda: tg.Scripted(action="hit_now", target="Romania", chat="massing for Romania",
                             group_orders=[{"group": "ground", "order": "move",
                                            "place": "mass", "x": 0, "y": 0}]), None),
    "the allies' orders, 330 s": (330, (40, 80), {}, None, allies_orders),
}


def play_game(mp, seconds, error, settings, general, ears):
    mp.setattr(trial, "TRIAL_SECONDS", seconds)
    mp.setattr(trial, "RUSH_ODDS", 0.0)
    mp.setattr(trial, "MASS", trial.HOME_MASS)      # (an order may move it)
    for name, value in settings.items():
        mp.setattr(trial, name, value)
    m = trial.load_map()
    g = FakeGame(m, error=error)
    events = recorder(g)
    result = trial.run(g, m, general=general() if general else None,
                       ears=ears() if ears else None)
    return {"events": events, "end": round(g.time, 3), "state": result}


# ------------------------------------------------------------ the steering
def dogfight_hops(mp):
    """tests/test_fleet.py's dogfight: the enemy four and a half tiles off
    for 18 looks, then gone."""
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 9 * 72 // 2, fleet[1])
    looks = [(fleet, [enemy])] * 18 + [(fleet, [])] * (trial.QUIET_END + 1)
    st, io = tf.fight_setup(mp, looks)
    return st, io, None


def strike(mp):
    """tests/test_fleet.py's strike: four Battlecruisers read on two looks
    of three, nothing under them, 60 of our pixels of ground."""
    from eyes.foes import Reading
    fleet = trial.live.CENTRE
    ship = (fleet[0] - 420, fleet[1] - 60, 4)
    looks = [Reading([ship], []), Reading(), Reading([ship], [])] * 60 + [Reading()] * 300
    st, io = tf.strike_setup(mp, looks)
    mp.setattr(trial, "ground_cover", lambda w, pic, xy: (0, 60))
    return st, io, tf.CoverWatch(set(), set())


STEERING = {
    "the dogfight: hops, Holds and a target picked": dogfight_hops,
    "the strike on Battlecruisers nothing covers": strike,
}


def play_steering(mp, setup):
    st, io, watch = setup(mp)
    events = recorder(io)
    orders = trial.dogfight(io, watch, trial.load_map(), st, "Warsaw 200")
    return {"events": events, "end": round(io.now(), 3),
            "state": {"orders": orders, "air": st.air.state, "strikes": st.air.strikes}}


NAMES = list(GAMES) + list(STEERING)


def play(name):
    mp = MonkeyPatch()
    try:
        if name in GAMES:
            return play_game(mp, *GAMES[name])
        return play_steering(mp, STEERING[name])
    finally:
        mp.undo()


def kept(events):
    return [e for e in events if not (e[1] == "log" and e[2].startswith(FREE_LINES))]


def path_of(name):
    return os.path.join(PINS, re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") + ".json")


def pinned(name):
    with open(path_of(name), encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("name", NAMES)
def test_russia_plays_as_pinned(name):
    want = pinned(name)
    got = json.loads(json.dumps(play(name)))        # (tuples as the file has them)
    diff = first_difference(kept(want["events"]), kept(got["events"]))
    assert diff is None, f"{name}: {diff}"
    assert got["end"] == want["end"] and got["state"] == want["state"], name


def lines_of(r, words):
    return [e for e in r["events"] if e[1] == "log" and words in e[2]]


def test_the_pins_are_not_empty():
    """Each setup does what it is there for."""
    pins = {name: pinned(name) for name in NAMES}
    assert sorted(os.listdir(PINS)) == sorted(os.path.basename(path_of(n)) for n in NAMES)
    for name, r in pins.items():
        assert sum(e[1] in INPUTS for e in r["events"]) > 20, name
    game = pins["the game as it is, 480 s"]
    assert len(game["state"]["hits"]) >= 2 and game["state"]["targets"][0] == "Berlin 1000"
    assert lines_of(game, "marines started at 8 of 8 barracks")
    assert lines_of(game, "Scouts and 1 Heavy Artillery on key 9")
    assert lines_of(game, "lifted and sent to land by Warsaw 200")
    assert lines_of(game, "air: with the hit -> fighting")
    assert lines_of(game, "idle groups forward sent at Paris 500")
    rush = pins["the first-minute hit, 150 s"]
    assert lines_of(rush, "the first-minute variant") and rush["state"]["hit_at"] <= 70
    off = pins["the dogfight off, the screen off the other way, 200 s"]
    assert not lines_of(off, "dogfight") and off["state"]["hits"]
    general = pins["the general says hit Romania, 300 s"]
    assert general["state"]["targets"][0] == "Romania 300"
    assert lines_of(general, "group orders given")
    allies = pins["the allies' orders, 330 s"]
    assert lines_of(allies, "chat: scripted, 11 of 11 orders given")
    for said in ("@R wait 45", "@R hit balks", "@R mass at Warsaw", "@R hit Krakow", "@R reset"):
        assert lines_of(allies, repr(said)), said
    assert lines_of(allies, "bring air: teal asked")
    hops = pins["the dogfight: hops, Holds and a target picked"]
    assert hops["state"]["orders"] >= 15 and lines_of(hops, "no enemy left")
    assert pins["the strike on Battlecruisers nothing covers"]["state"]["strikes"] >= 3


# The first hit's times in the game as it is, with one turn's slack (the
# plan's 1.5 s): pins written again after a change meant to change the
# play must still keep the opening this quick.
MILESTONES = [
    ("Scouts and 1 Heavy Artillery on key 9", 10.26),
    ("scout sent to the Middle East", 10.98),
    ("marines started at 8 of 8 barracks", 19.35),
    ("starting army: 29 groups ordered to the massing place", 45.51),
    ("announced: gone east", 31.2),
    ("hit: most of the ground sent", 86.2),
    ("first hit sent by", 90.8),
    ("lifted and sent to land by Warsaw 200", 95.2),
]
SLACK = 1.5


def test_the_first_hit_keeps_its_times():
    game = pinned("the game as it is, 480 s")
    for words, today in MILESTONES:
        at = next((e[0] for e in lines_of(game, words)), None)
        assert at is not None and at <= today + SLACK, (words, at, today)


def write():
    os.makedirs(PINS, exist_ok=True)
    for old in os.listdir(PINS):
        os.remove(os.path.join(PINS, old))
    for name in NAMES:
        r = play(name)
        # one event a line, so that a change shows as a readable difference
        lines = ["{", f"  \"name\": {json.dumps(name)},",
                 f"  \"end\": {json.dumps(r['end'])},",
                 f"  \"state\": {json.dumps(r['state'], ensure_ascii=False)},",
                 "  \"events\": ["]
        lines.extend(f"    {json.dumps(e, ensure_ascii=False)}," for e in r["events"])
        lines[-1] = lines[-1].rstrip(",")
        lines += ["  ]", "}"]
        with open(path_of(name), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        n_in = sum(e[1] in INPUTS for e in r["events"])
        n_log = sum(e[1] == "log" for e in r["events"])
        print(f"{name:56s} end {r['end']:8.2f}  inputs {n_in:4d}  log lines {n_log:4d}")
        print(f"    {r['state']}")


if __name__ == "__main__":
    if "--write" in sys.argv[1:]:
        write()
    else:
        print(__doc__)
