"""The reflex runner (bot/reflexes.py, phase 3c of docs/adaptive-plan.md):
signs read at a look, answers given at once, most important first, a
rest after each, and every one said in the log with the time from the
look to its order."""
import types

from bot import reflexes


class Clock:
    def __init__(self):
        self.t, self.lines = 10.0, []

    def now(self):
        return self.t

    def log(self, text):
        self.lines.append(text)


def look(at, **facts):
    return types.SimpleNamespace(at=at, **facts)


def test_the_most_important_sign_that_shows_is_answered_and_said():
    io = Clock()
    done = []

    def order(name):
        def answer(lk):
            io.t += 0.12                # a key and a click
            done.append(name)
            return f"{name} ordered"
        return answer
    r = reflexes.Reflexes(io, [
        reflexes.Reflex("falling", lambda lk: "8 to 5" if lk.lost >= 2 else None, order("back")),
        reflexes.Reflex("gun", lambda lk: "a turret 4 tiles off" if lk.gun else None, order("out")),
    ])
    assert r.check(look(io.t, lost=0, gun=False)) is None and done == []
    io.t += 0.3
    assert r.check(look(io.t - 0.15, lost=3, gun=True)) == "falling"   # first in the list
    assert done == ["back"]
    assert io.lines == ["reflex: falling: 8 to 5; back ordered (0.27 s after the look)"]
    # it rests; the next sign in the list may fire meanwhile
    io.t += 0.3
    assert r.check(look(io.t, lost=3, gun=True)) == "gun"
    io.t += 0.3
    assert r.check(look(io.t, lost=3, gun=True)) is None            # both resting
    io.t += 2.0
    assert r.check(look(io.t, lost=3, gun=False)) == "falling"      # rested
    assert r.fired == {"falling": 2, "gun": 1}
    assert r.summary().startswith("falling 2, gun 1; from the look to the order 0.12 s")


def test_a_sign_whose_answer_cannot_be_given_has_not_fired():
    io = Clock()
    r = reflexes.Reflexes(io, [
        reflexes.Reflex("strike", lambda lk: "a ship uncovered", lambda lk: None),
        reflexes.Reflex("back", lambda lk: "fighters", lambda lk: "back"),
    ])
    assert r.check(look(io.t)) == "back"
    assert io.lines == ["reflex: back: fighters; back (0.00 s after the look)"]
    assert reflexes.Reflexes(io, []).summary() == "no reflex fired"
