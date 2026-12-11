"""Trial 74 (11 December 2026), Oslo: the mines that were not laid, the
city retaken with a supply depot, and the men put back into the
Dropships (docs/norway-notes.md). Real pictures cut from the trial's
recording, and the simulated game of tests/test_norway.py."""
import os

from PIL import Image

from bot import norway, trial
from eyes import live
from tests import test_norway as tn

T = norway.T
DATA = os.path.join(os.path.dirname(__file__), "data")


def screen_with(name, at):
    img = Image.new("RGB", tuple(live.SCREEN))
    img.paste(Image.open(os.path.join(DATA, name)).convert("RGB"), at)
    return img


# ---------------------------------------------------------------- the mines
def test_the_number_of_mines_left_is_read_off_a_light_tank_s_panel():
    """Trial 74: nothing checked that a mine was laid. The number on the
    mines' picture in the panel of the one Light Tank selected says how
    many it still carries: 3 before its first order, 2 once one is laid
    (the trial's own panels), 1 as that number is written under the two
    pictures beside it."""
    three = screen_with("vulture_panel_3.png", (600, 860))
    two = screen_with("vulture_panel_2.png", (600, 860))
    assert live.mines_left(three) == 3 and live.mines_left(two) == 2
    one = three.copy()                      # (the armour's "1", 88 pixels to the left
    l, t, r, b = live.MINES_BOX             # twice over: the same writing)
    one.paste(three.crop((l - 88, t, r - 88, b)), (l, t))
    assert live.mines_left(one) == 1
    # no number there: nothing selected, a picture of something else, none
    assert live.mines_left(Image.new("RGB", tuple(live.SCREEN))) is None
    assert live.mines_left(screen_with("oslo_beacon_dropship.jpg", (700, 150))) is None
    assert live.mines_left(None) is None
    assert live.mines_left(Image.new("RGB", (640, 480))) is None


def test_the_beacon_s_middle_is_its_own_lights_not_a_glow_above_it():
    """Trial 74: a Dropship of ours hovered 200 pixels above Oslo's beacon;
    with its engines' glow in the box the middle was read 62 to 76 pixels
    too high at five mine orders of ten (by where the clicks fell), and
    those fell on the beacon and on the Dropship. The picture is the
    trial's, the Dropship above the beacon; the glow the bot's own
    lossless picture showed is painted in here (the recorder's picture
    lost it)."""
    pic = screen_with("oslo_beacon_dropship.jpg", (700, 150))
    bx, by = live.beacon_seen(pic)
    assert abs(bx - 888) <= 16 and abs(by - 419) <= 12
    glow = pic.copy()
    for k in range(60):                     # (cyan, where the Dropship's engines are)
        glow.putpixel((850 + k % 20, 222 + k // 20), (60, 230, 250))
    gx, gy = live.beacon_seen(glow)
    assert (gx, gy) == (bx, by)
    # (the same picture's lights with the box of everything cyan: 70 too high)
    import numpy as np
    g = np.asarray(glow).astype(int)[40:760]
    m = (g[..., 2] > 170) & (g[..., 1] > 150) & (g[..., 0] < 140) & (g[..., 2] - g[..., 0] > 70)
    ys = np.nonzero(m)[0] + 40
    assert by - (ys.min() + ys.max()) / 2 > 60


class Oslo(tn.World):
    """The World with Oslo's ground as trial 74's pictures show it: a mine
    is laid only where the ground is free, some seconds after its order
    (the Vulture drives there), unless the Vulture is given another order
    first. A click on a rock is refused with the game's error line; one on
    the beacon, on our depot or on a spot that holds a mine is taken and
    lays nothing. The number of mines falls when the mine is laid, not
    when I is pressed."""
    BEACON = norway.OSLO_BEACON
    drive = 3.0                             # seconds from the order to the mine

    def __init__(self, units, rocks=(), dead=()):
        super().__init__(units)
        self.rocks, self.dead = list(rocks), list(dead)     # boxes of tiles
        self.pending, self.laid, self.error_until = {}, [], -1e9

    def ground(self, tx, ty):
        bx, by = self.BEACON
        if any(l <= tx <= r and t <= ty <= b for l, t, r, b in self.rocks):
            return "rock"
        if abs(tx - bx) <= 106 / 72 and abs(ty - by) <= 63 / 72:
            return "beacon"
        if any(l <= tx <= r and t <= ty <= b for l, t, r, b in self.dead):
            return "dead"                   # (taken, and nothing laid: our depot)
        if any(abs(tx - x) < 0.4 and abs(ty - y) < 0.4 for x, y in self.laid):
            return "mine"
        return "free"

    def key(self, name):
        if name == "i":
            self.keys.append(name)
            if self.mode is None and len(self.sel) == 1 and \
                    self.units[self.sel[0]]["kind"] == "vulture" and \
                    self.units[self.sel[0]].get("mines", 3) > 0:
                self.mode = "mine"
            return
        super().key(name)

    def click(self, x, y, button="left"):
        if self.mode == "mine" and button == "left" and not self._on_minimap(x, y):
            tx, ty = self._tile(x, y)
            self.mode = None
            what = self.ground(tx, ty)
            if what == "rock":
                self.error_until = self.t + 5.0     # "Must target passable terrain."
                return
            self.orders.append(("mine", tuple(self.sel), (tx, ty)))
            self.pending[self.sel[0]] = (self.t + self.drive, (tx, ty), what == "free")
            return
        super().click(x, y, button)

    def sleep(self, s):
        super().sleep(s)
        for who, (when, spot, free) in list(self.pending.items()):
            if when <= self.t:
                del self.pending[who]
                if free and self.ground(*spot) == "free":
                    self.laid.append(spot)
                    self.units[who]["mines"] = self.units[who].get("mines", 3) - 1


def mines_world(monkeypatch, **kw):
    tn.eyes_on(monkeypatch)
    monkeypatch.setattr(live, "error_line",
                        lambda s: s.world.error_until > s.world.t)
    monkeypatch.setattr(live, "beacon_seen", lambda s: None)
    w = Oslo([("vulture", 88.0 + 0.5 * i, 53.5) for i in range(5)], **kw)
    w.building_keys["7"] = "Starport"
    st = norway.State()
    st.landed.add("Starport")
    w.groups["6"] = list(range(5))
    st.vulture_key, st.vulture_count = "6", 5
    st.extras, st.mine_stage, st.mine_round, st.mine_next = True, "mines", 0, 0.0
    return w, st


def rel(dx, dy, reach=0.3):
    """A box of tiles round a point given in screen pixels from the beacon."""
    x, y = Oslo.BEACON[0] + dx / 72, Oslo.BEACON[1] + dy / 72
    return (x - reach, y - reach, x + reach, y + reach)


def test_fifteen_mines_are_laid_on_free_ground_and_each_is_seen_laid(monkeypatch):
    """On Oslo's ground as trial 74's pictures show it (the rocks east,
    south-west and north-west of the beacon, our depot to its west) every
    order of the three rounds lays its mine, none is given on the beacon,
    and the Vultures' numbers say so: 15 seen laid."""
    b = Oslo.BEACON
    rocks = [(b[0] + 115 / 72, b[1] - 110 / 72, b[0] + 370 / 72, b[1] + 80 / 72),
             (b[0] - 283 / 72, b[1] + 113 / 72, b[0] - 83 / 72, b[1] + 297 / 72),
             (b[0] - 425 / 72, b[1] - 253 / 72, b[0] - 233 / 72, b[1] - 62 / 72)]
    depot = [(b[0] - 320 / 72, b[1] - 80 / 72, b[0] - 120 / 72, b[1] + 90 / 72)]
    w, st = mines_world(monkeypatch, rocks=rocks, dead=depot)
    tn.step(w, st, norway.vultures_step, 150)
    assert st.mine_stage == "done"
    assert len(w.laid) == 15 and all(u["mines"] == 0 for u in w.units)
    mines = [o for o in w.orders if o[0] == "mine"]
    assert len(mines) == 15 and st.mine_refused == 0
    assert st.mines_laid == 15 and st.mines_failed == 0 and not st.mine_bad
    assert any("15 mines seen laid" in l for l in w.lines)


def test_a_mine_not_laid_is_seen_on_its_vulture_and_ordered_on_another_spot(monkeypatch):
    """Trial 74: six of the first ten orders laid no mine (the click on a
    rock and refused, twice unseen behind the error line of the click
    before; on the beacon; on our depot; on a Dropship), and the bot
    wrote "the mines at Oslo are ordered". Here four of the spots lay
    nothing (two are rock, two take the order and lay none): each Vulture
    whose number has not fallen is given another spot, in further rounds
    after the third, until all fifteen are laid; no spot that failed is
    ordered on twice, and none that holds a mine."""
    S = norway.MINE_SPOTS
    w, st = mines_world(monkeypatch, rocks=[rel(*S[2]), rel(*S[6])],
                        dead=[rel(*S[1]), rel(*S[8])])
    tn.step(w, st, norway.vultures_step, 260)
    assert st.mine_stage == "done"
    assert len(w.laid) == 15 and all(u["mines"] == 0 for u in w.units)
    assert st.mines_laid == 15 and st.mines_failed >= 2 and st.mine_refused >= 1
    assert {1, 2, 6, 8} <= st.mine_bad
    spots = [(round(x, 2), round(y, 2)) for what, who, (x, y) in w.orders if what == "mine"]
    assert len(spots) == len(set(spots))            # no spot ordered on twice
    assert 3 < st.mine_round <= norway.MINE_ROUNDS_MOST
    assert any("was not laid; another spot" in l for l in w.lines)
    assert any("15 mines seen laid" in l for l in w.lines)


def test_with_no_number_read_the_three_rounds_are_ordered_as_before(monkeypatch):
    """The panel's number not read (a picture the reader does not know):
    three rounds, five orders each, and a fourth look that orders nothing."""
    w, st = mines_world(monkeypatch)
    monkeypatch.setattr(live, "mines_left", lambda s: None)
    tn.step(w, st, norway.vultures_step, 150)
    mines = [o for o in w.orders if o[0] == "mine"]
    assert st.mine_stage == "done" and len(mines) == 15 and st.mine_round == 4
    assert st.mines_laid == 0 and st.mines_failed == 0     # (nothing is claimed)


def test_the_mines_turns_stay_short(monkeypatch):
    """A Vulture a turn, as since trial 72: the look at its number adds no
    picture (it is read off the one the beacon is found on)."""
    w, st = mines_world(monkeypatch)
    longest, end = 0.0, w.t + 150
    while w.t < end:
        t = w.t
        norway.vultures_step(w, None, st, 0.0)
        longest = max(longest, w.t - t)
        w.sleep(0.5)
    assert st.mine_stage == "done" and longest <= 3.0
