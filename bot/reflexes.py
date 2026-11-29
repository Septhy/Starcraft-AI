"""Reflexes (phase 3c of docs/adaptive-plan.md): the answers in a fight to
what the screen shows, within a fraction of a second.

The owner, 29 November 2026: reflexes are how the bot answers in an
engagement, on the game screen, quickly; changing the plan (a job that
has failed, the chooser) is another thing, and slower.

A reflex is a sign read off a look (the picture just taken and what was
read from it) and an answer given at once. At every look of a fight the
reflexes are tried in their order, most important first; the first whose
sign shows, and whose answer could be given, fires, and the log says what
it saw, what it did and how long after the look its order went out. A
reflex that has fired rests a moment before it may fire again, so that
one sign seen on two looks running is not answered twice.

This module knows no country: each country lists its own reflexes (a
sign and an answer each) and keeps one Reflexes for each fight.
"""
import collections


class Reflex:
    """One reflex. `sign(look)` gives words when the sign shows in the
    look, else None; `answer(look)` gives the orders and returns words
    for the log, or None if it could not (then nothing fired). `rest`:
    seconds after firing before it may fire again."""

    def __init__(self, name, sign, answer, rest=2.0):
        self.name, self.sign, self.answer, self.rest = name, sign, answer, rest


class Reflexes:
    """The reflexes of one kind of fight, tried at every look."""

    def __init__(self, io, reflexes, prefix="reflex"):
        self.io = io
        self.reflexes = list(reflexes)
        self.prefix = prefix
        self.fired_at = {}
        self.fired = collections.Counter()
        self.took = []                  # seconds from each look to its order

    def check(self, look, names=None):
        """Try every reflex on a look, most important first; the first
        that fires answers it. `look.at` is when its picture was taken.
        `names`: only these, in the list's order (for a fight whose own
        branch, such as the strike, stands between two of them in
        importance: those above it are tried before it, the rest after).
        Returns the name of the reflex that fired, or None."""
        for r in self.reflexes:
            if names is not None and r.name not in names:
                continue
            if self.io.now() - self.fired_at.get(r.name, -1e9) < r.rest:
                continue
            seen = r.sign(look)
            if not seen:
                continue
            done = r.answer(look)
            if not done:
                continue
            now = self.io.now()
            self.fired_at[r.name] = now
            self.fired[r.name] += 1
            took = max(0.0, now - getattr(look, "at", now))
            self.took.append(took)
            self.io.log(f"{self.prefix}: {r.name}: {seen}; {done} "
                        f"({took:.2f} s after the look)")
            return r.name
        return None

    def note(self, name, seen, done, look):
        """A reflex answered by its own code in the fight (the strike on a
        Battlecruiser keeps its own branch): counted and said the same way."""
        now = self.io.now()
        self.fired_at[name] = now
        self.fired[name] += 1
        took = max(0.0, now - getattr(look, "at", now))
        self.took.append(took)
        self.io.log(f"{self.prefix}: {name}: {seen}; {done} ({took:.2f} s after the look)")

    def summary(self):
        """The reflexes that fired and how quick they were, in words."""
        if not self.fired:
            return "no reflex fired"
        took = sorted(self.took)
        return (", ".join(f"{name} {n}" for name, n in self.fired.most_common())
                + f"; from the look to the order {took[len(took) // 2]:.2f} s in the middle, "
                  f"{took[-1]:.2f} s at the most")
