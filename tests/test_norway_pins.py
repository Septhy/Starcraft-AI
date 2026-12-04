"""Norway's play pinned input for input (docs/adaptive-plan.md, step 7):
before its loop is moved onto the jobs, the small simulated games of
tests/test_norway.py are played and every key, click, box and picture
taken, and every line of the log, is written down with its time. The
move is meant to change nothing, and these show that it does not.

The opening is played in four setups (as it is; Russia's Starport never
destroyed; Finland cleared late; Finland never cleared, the opening cut
off at 120 s) and the loading in the World twice (the Dropships made
from the first tax and loaded as they come, 690 s; twelve loaded with
the screen answering a quarter of a second late).

A change meant to change the play writes them again, and the change in
the file is read before it is committed:

    python3 -m tests.test_norway_pins --write
"""
import json
import os
import sys

import pytest
from _pytest.monkeypatch import MonkeyPatch

from bot import norway, trial
from tests import test_norway as tn

PINS = os.path.join(os.path.dirname(__file__), "data", "norway_pins.json")
# lines the jobs may add (docs/adaptive-plan.md, step 7: the job chosen and
# why, in the log only); every other line must stay as it was
FREE_LINES = ("jobs:",)
INPUTS = ("key", "click", "combo", "click_with", "drag", "type_text")


def recorder(io, also=()):
    """Every input, picture and log line from now on, with its time."""
    events = []
    for name in INPUTS + ("log", "shot") + tuple(also):
        if not hasattr(io, name):
            continue
        real = getattr(io, name)

        def wrap(*a, _real=real, _name=name, **k):
            if _name in ("log", "shot"):
                events.append([round(io.t, 3), _name, str(a[0])])
            else:
                events.append([round(io.t, 3), _name,
                               repr(tuple(a) + tuple(sorted(k.items())))])
            return _real(*a, **k)
        setattr(io, name, wrap)
    return events


# -------------------------------------------------------------- the opening
OPENINGS = {
    "as it is": ({}, None, None),
    "Russia's Starport stays": ({}, 240, "port stays"),
    "Finland cleared late": ({"red_looks": 5}, None, None),
    "Finland never cleared, 120 s": ({"red_looks": 10 ** 6}, 120, None),
}


def play_opening(mp, kw, opening_time, twist):
    game, m, watch, st = tn.setup(mp, **kw)
    if opening_time:
        mp.setattr(norway, "OPENING_TIME", opening_time)
    if twist == "port stays":
        game.port_attacked = -10 ** 9       # never destroyed
    events = recorder(game)
    norway.opening(game, watch, m, st, "first")
    return {"events": events, "end": round(game.t, 3),
            "state": {"finland_clear": st.finland_clear, "landed": sorted(st.landed),
                      "lifted": sorted(st.lifted), "depots": st.depots_placed,
                      "ship_stage": st.ship_stage, "port_tries": st.port_tries,
                      "stage": st.stage}}


# -------------------------------------------------------------- the loading
def loading_made(mp):
    """From the first tax, Dropships made and loaded as they come (the test
    of the Dropships made until there are enough)."""
    tn.eyes_on(mp)
    fx, fy = norway.HOME_FIELD
    men = [("marine", fx - 3 + 0.6 * (i % 10), fy - 1.5 + 0.6 * (i // 10)) for i in range(52)]
    w, st = tn.air_world(men + [("scv", fx + 1.0, fy + 2.5)])
    st.landed |= {"Barracks", "Command Center"}
    st.army_keys, st.army_held = ["1", "2"], {"1": 12, "2": 12}
    w.groups["1"], w.groups["2"] = list(range(12)), list(range(12, 24))
    events = recorder(w)
    w.t = norway.TAX_AT / trial.COUNTDOWN_RATE + 1
    st.mine_stage = "done"
    tn.step(w, st, norway.dropships_step, 690)
    return events, w, st


def loading_fast(mp):
    """Twelve Dropships and 96 men beside them (the test of twelve loaded
    fast), the screen showing each new selection a fifth of a second late."""
    tn.eyes_on(mp)
    fx, fy = norway.HOME_FIELD
    rx, ry = norway.DROP_RALLY
    units = [("dropship", rx + 1.3 * (i % 4), ry - 1.5 + 1.2 * (i // 4)) for i in range(12)] + \
        [("marine", fx - 7 + 0.55 * (i % 14), fy - 2.2 + 0.6 * (i // 14)) for i in range(96)]
    w, st = tn.air_world(units)
    w.groups["5"] = list(range(12))
    st.drop_key, st.drop_count = "5", 12
    w.lag = 0.2
    events = recorder(w)
    tn.load_until_done(w, st, seconds=90, full=12)
    return events, w, st


LOADINGS = {
    "Dropships made and loaded, 690 s": loading_made,
    "twelve loaded, the screen late": loading_fast,
}


def play_loading(mp, flow):
    events, w, st = flow(mp)
    return {"events": events, "end": round(w.t, 3),
            "state": {"sent_full": st.sent_full, "drop_count": st.drop_count,
                      "drop_stage": st.drop_stage,
                      "aboard": sum(u.get("cargo", 0) or 0 for u in w.units)}}


def play(name):
    mp = MonkeyPatch()
    try:
        # (as everywhere in these tests: the game's own minutes and the
        # first-minute hit's dice play no part here)
        mp.setattr(trial, "TRIAL_SECONDS", 480)
        mp.setattr(trial, "RUSH_ODDS", 0.0)
        if name in OPENINGS:
            return play_opening(mp, *OPENINGS[name])
        return play_loading(mp, LOADINGS[name])
    finally:
        mp.undo()


def kept(events):
    return [e for e in events if not (e[1] == "log" and e[2].startswith(FREE_LINES))]


def first_difference(want, got):
    for i, (a, b) in enumerate(zip(want, got)):
        if a != b:
            return f"event {i}: pinned {a}, now {b}"
    if len(want) != len(got):
        i = min(len(want), len(got))
        return (f"{len(want)} events pinned, {len(got)} now; from event {i}: "
                f"pinned {want[i:i + 3]}, now {got[i:i + 3]}")
    return None


def pinned():
    with open(PINS, encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("name", list(OPENINGS) + list(LOADINGS))
def test_norway_plays_as_pinned(name):
    want = pinned()[name]
    got = play(name)
    diff = first_difference(kept(want["events"]), kept(got["events"]))
    assert diff is None, f"{name}: {diff}"
    assert got["end"] == want["end"] and got["state"] == want["state"], name


def test_the_pins_are_not_empty():
    """Each setup does what it is there for: the opening gets its
    buildings down (or not, as set), the loading sends Dropships off."""
    pins = pinned()
    assert set(pins) == set(OPENINGS) | set(LOADINGS)
    for name, r in pins.items():
        inputs = [e for e in r["events"] if e[1] in INPUTS]
        assert len(inputs) > 20, name
    assert pins["as it is"]["state"]["landed"] == ["Barracks", "Command Center", "Starport"]
    assert "Starport" not in pins["Russia's Starport stays"]["state"]["landed"]
    assert pins["Finland never cleared, 120 s"]["state"]["finland_clear"] is False
    assert pins["Finland cleared late"]["end"] > pins["as it is"]["end"]
    assert pins["Dropships made and loaded, 690 s"]["state"]["sent_full"] > 0
    assert pins["twelve loaded, the screen late"]["state"]["sent_full"] > 0


# The opening's times in the setup "as it is", with one turn's slack (the
# plan's 1.5 s): pins written again after a change meant to change the
# play must still keep the opening this quick.
MILESTONES = [
    ("the army moves to Kiruna", 6.89),
    ("the army attacks at Helsinki 400 (134, 36)", 27.99),      # the fifth stage
    ("Finland cleared of Germany's buildings", 31.14),
    ("groups of marines attack Russia's Starport", 31.72),
    ("Barracks down by the Heavy Industry", 39.01),
    ("Starport landed at Murmansk", 50.41),
    ("12 of 12 supply depots ordered", 60.9),
    ("Command Center landed by", 63.46),
    ("opening over", 146.66),
]
SLACK = 1.5


def test_the_opening_keeps_its_times():
    lines = [(t, text) for t, kind, text in play("as it is")["events"] if kind == "log"]
    for words, today in MILESTONES:
        at = next((t for t, text in lines if words in text), None)
        assert at is not None and at <= today + SLACK, (words, at, today)


def written_down_only(tmp_path):
    """Norway's table with every row written down only (as it was in step
    7.4, before any row acted)."""
    with open(os.path.join(os.path.dirname(norway.__file__), "..", "data",
                           norway.ANSWERS), encoding="utf-8") as f:
        table = json.load(f)
    for s in table["situations"]:
        s["act"] = False
    path = os.path.join(str(tmp_path), "answers_written_down.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(table, f)
    return path


def never_cleared(table, seconds=170):
    """Finland never cleared, played with a table of answers (a path; or
    a name that is not there: none)."""
    mp = MonkeyPatch()
    try:
        mp.setattr(norway, "ANSWERS", table)
        return play_opening(mp, {"red_looks": 10 ** 6}, seconds, None)
    finally:
        mp.undo()


def test_the_table_written_down_only_changes_nothing_in_the_play(tmp_path):
    """Step 7.4 (docs/adaptive-plan.md): with the owner's table of answers
    written down only, Finland never cleared plays exactly as it does
    with no table at all, key for key, picture for picture, line for
    line; only the jobs' lines say more: past 2:30 the Finland job fails
    by its own test and goes on as the script has it, and the situation
    'Finland not taken' is written down, not acted on."""
    runs = {True: never_cleared(written_down_only(tmp_path)),
            False: never_cleared("no_such_table.json")}
    assert first_difference(kept(runs[False]["events"]), kept(runs[True]["events"])) is None
    assert runs[True]["state"] == runs[False]["state"]
    said = [e[2] for e in runs[True]["events"] if e[1] == "log" and e[2].startswith("jobs:")]
    assert any("cannot be read" in e[2] for e in runs[False]["events"] if e[1] == "log")
    fail = [l for l in said if l.startswith("jobs: Finland: failed by its own test (")]
    situation = [l for l in said if l.startswith("jobs: situation 'Finland not taken' "
                                                 "(a proposed answer): ")]
    assert len(fail) == 1 and fail[0].endswith("; it goes on as the script has it")
    assert len(situation) == 1 and situation[0].endswith("(written down, not acted on)")
    assert "of Germany's pixels in Finland at 2:3" in situation[0]


def test_the_table_acting_changes_nothing_before_finland_is_known_lost():
    """Step 7.5: the two Finland rows act. Up to the moment Finland is
    known not taken (2:30 here: the army stands in Finland, so few of it
    are not left, and the deadline alone says it), the play is the
    script's, key for key; from then on the answer is given."""
    acting = never_cleared(norway.ANSWERS)
    none = never_cleared("no_such_table.json")
    said = next(e for e in acting["events"] if e[1] == "log" and
                e[2].startswith("jobs: situation 'Finland not taken' (a proposed answer): "))
    assert "written down" not in said[2] and said[0] >= norway.FINLAND_LAST
    before = [e for e in kept(acting["events"]) if e[0] < said[0]]
    assert first_difference(kept(none["events"])[:len(before)], before) is None
    assert first_difference(kept(none["events"]), kept(acting["events"])) is not None
    assert any(e[1] == "log" and e[2].startswith("norway: Finland not taken: ")
               for e in acting["events"])


def write():
    result = {name: play(name) for name in list(OPENINGS) + list(LOADINGS)}
    # one event a line, so that a change shows as a readable difference
    lines = ["{"]
    for i, (name, r) in enumerate(result.items()):
        lines.append(f"  {json.dumps(name)}: {{")
        lines.append(f"    \"end\": {json.dumps(r['end'])},")
        lines.append(f"    \"state\": {json.dumps(r['state'], ensure_ascii=False)},")
        lines.append("    \"events\": [")
        lines.extend(f"      {json.dumps(e, ensure_ascii=False)}," for e in r["events"])
        if r["events"]:
            lines[-1] = lines[-1].rstrip(",")
        lines.append("    ]")
        lines.append("  }" + ("," if i < len(result) - 1 else ""))
    lines.append("}")
    with open(PINS, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    for name, r in result.items():
        n_in = sum(e[1] in INPUTS for e in r["events"])
        n_log = sum(e[1] == "log" for e in r["events"])
        print(f"{name:36s} end {r['end']:8.2f}  inputs {n_in:4d}  log lines {n_log:4d}  {r['state']}")


if __name__ == "__main__":
    if "--write" in sys.argv[1:]:
        write()
    else:
        print(__doc__)
