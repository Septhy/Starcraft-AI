"""No Esc ever cancels a building: random inputs against the guard.

The rule (step 7b.5): no job may press Esc while a building of ours that
is being built, or a building with units in its queue, is selected. Esc
is the game's Cancel. The guard is norway.NoCancel, the wrapper round the
io that every job's keys, clicks and boxes go through.

Here a Barracks stands half built (for good: its SCV is gone) and the
Starport makes Dropships, and what the jobs do is given in random order
with random pauses: our units' keys, boxes and clicks on the building and
on the ground, Ctrl+clicks, modes brought up by a key and their clicks,
looks elsewhere, Esc and Esc, Esc, an order at the Starport (whose queue
may be full, and which no key of ours may be able to leave), the let-go's
turn, and pictures that come back black. The hands take their time over
each input (hands/win.py) and the game shows what it selected 0 to 0.65 s
after that. The simulated game fails the moment an Esc reaches a building
being built or one making units.

The seeds are fixed. With either of the fourth review's two changes to
the guard undone the same sequences do find cancels (the tests at the
end), which is what shows that these sequences can.
"""
import random

from bot import norway
from tests.test_norway import barracks_being_built

LAGS = (0.0, 0.2, 0.3, 0.44, 0.55, 0.65)
PAUSES = (0.05, 0.1, 0.2, 0.4, 0.8)
ACTS = ("army key", "SCV key", "click building", "ctrl+click building",
        "box building", "box building, seen", "click ground", "A", "A, shown",
        "Shift+A", "R", "B", "right-click", "Esc", "Esc, Esc", "look",
        "pause", "pause", "black", "Dropships", "let go", "army lost",
        "army back", "queue drains")
CANCELS = ("Esc is its Cancel", "it cancels one")
SEEDS = 1500


def play(monkeypatch, seed, steps=14):
    """One sequence. None, or what was done up to the Esc that cancelled."""
    rnd = random.Random(seed)
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    w.unfinished["Barracks"] = (w.unfinished["Barracks"][0], 1e9)
    st.sites.append(["Barracks", "build", r.spot, 1e9])
    st.drop_key, army = "3", list(w.groups["1"])
    w.keys_fail, w.build_time = False, 1e6
    w.queue = [w.t + 1e6 * (k + 1) for k in range(rnd.choice((0, 2, 5)))]
    io.key("1")
    w.sleep(1.0)
    view = norway.look(io, *r.spot)
    x, y = norway.on_view(r.spot[0], r.spot[1], view)
    w.sleep(1.0)
    w.lag, w.lag_buildings = rnd.choice(LAGS), True
    box = (x - 100, y - 80, x + 100, y + 80)
    done = [("lag", w.lag, "queue", len(w.queue))]
    do = {
        "army key": lambda: io.key("1"),
        "SCV key": lambda: io.key("9"),
        "click building": lambda: io.click(x, y),
        "ctrl+click building": lambda: io.click_with("ctrl", x, y),
        "box building": lambda: io.drag(*box),
        "box building, seen": lambda: norway.boxed(io, box),
        "click ground": lambda: io.click(x - 500, y + 200),
        "A": lambda: io.key("a"),
        "A, shown": lambda: (io.key("a"), w.sleep(0.7)),
        "Shift+A": lambda: io.combo("shift", "a"),
        "R": lambda: io.key("r"),
        "B": lambda: io.key("b"),
        "right-click": lambda: io.click(x - 400, y + 150, button="right"),
        "Esc": lambda: io.key("esc"),
        "Esc, Esc": lambda: norway.clear_modes(io),
        "look": lambda: norway.look(io, *r.spot),
        "black": lambda: setattr(w, "black_until", w.t + rnd.choice((0.1, 0.5, 2.0))),
        "Dropships": lambda: norway.order_dropships(io, st, rnd.choice((1, 5)), quiet=True),
        "let go": lambda: norway.let_go(io, st) if st.unfinished_selected else None,
        "army lost": lambda: w.groups.update({"1": []}),
        "army back": lambda: w.groups.update({"1": list(army)}),
        "queue drains": lambda: setattr(w, "queue", w.queue[:rnd.choice((0, 2, 4))]),
    }
    try:
        for _ in range(steps):
            act = rnd.choice(ACTS)
            if act == "pause":
                pause = rnd.choice(PAUSES)
                done.append(("pause", pause))
                w.sleep(pause)
                continue
            done.append(act)
            do[act]()
    except AssertionError as e:
        if any(c in str(e) for c in CANCELS):
            return done
        raise
    assert "Barracks" in w.unfinished
    HELD.append(st.esc_held)
    return None


HELD = []


def cancels(monkeypatch, seeds):
    return [(seed, done) for seed in seeds
            for done in [play(monkeypatch, seed)] if done]


def test_no_random_sequence_of_inputs_ends_in_an_esc_that_cancels(monkeypatch):
    del HELD[:]
    bad = cancels(monkeypatch, range(SEEDS))
    assert not bad, f"{len(bad)} of {SEEDS} sequences cancelled; the shortest: " \
        f"{min(bad, key=lambda b: len(b[1]))}"
    # (and the guard was at work: an Esc was held back in many of them)
    assert sum(1 for h in HELD if h) > SEEDS // 4


def test_the_sequences_do_find_cancels_when_the_time_is_kept_before_the_hands(monkeypatch):
    """The fourth review's first finding undone: the time of a box, click
    or number key is kept from before the hands give it."""
    def early(name):
        real = getattr(norway.NoCancel, name)

        def given(self, *a, **kw):
            began, before = self.io.now(), self.st.selected_at
            try:
                return real(self, *a, **kw)
            finally:
                if self.st.selected_at != before:
                    self.st.selected_at = began
        return given
    for name in ("key", "click", "click_with", "drag"):
        monkeypatch.setattr(norway.NoCancel, name, early(name))
    assert cancels(monkeypatch, range(SEEDS))


def test_the_sequences_do_find_cancels_when_a_click_after_a_mode_is_told_at_once(monkeypatch):
    """The fourth review's second finding undone: a click with a mode of
    ours up is told from a selecting one by the card read at once."""
    def click(self, give):
        st = self.st
        if st.mode_ours:
            st.mode_ours = self._watched() and self._only_cancel()
        selects = not st.mode_ours
        try:
            return give()
        finally:
            if selects:
                self._selects()
    monkeypatch.setattr(norway.NoCancel, "_click", click)
    monkeypatch.setattr(norway.NoCancel, "_after_click", lambda self: None)
    assert cancels(monkeypatch, range(SEEDS))
