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


# ------------------------------------------------- Oslo after the enemy
class OsloBoard(tn.HomeBoard):
    """The home board (the enemy at our buildings by Oslo from `came` to
    `left`) with what the minimap shows of our own colour at Oslo: a
    building's worth at every map pixel point in `stand`, and at none
    other."""

    def __init__(self, came, left, m):
        super().__init__(came, left)
        (_, _), (l, t, r, b) = norway.oslo_area(m)
        self.stand = {(x, y) for x, y in m["slots"][norway.SLOT]["structures"]
                      if l * T <= x <= r * T and t * T <= y <= b * T}
        self.looks, self.masks, self.hidden = 0, {"own": True}, set()

    def look(self, picture, now, clock=None):
        self.looks += 1
        return super().look(picture, now, clock)

    def under_view(self, xy, reach):
        return tuple(xy) in self.hidden

    def count_near(self, side, xy, reach):
        return 20 if any(abs(xy[0] - x) <= 16 and abs(xy[1] - y) <= 16
                         for x, y in self.stand) else 0


def after_world(monkeypatch, came=2.0, left=40.0, lost_at=None):
    """The home world, the enemy at our buildings by Oslo from `came` to
    `left` (none of his Battleships: the men walk and the loaded Dropships
    drop there), two SCVs by Arkhangelsk on their key, five Vultures at
    their mines by the beacon; our buildings at Oslo all destroyed at
    `lost_at` if given."""
    w, st, io, ctx = tn.oslo_world(monkeypatch, came=came, left=left)
    ctx.watch = st.watch = tn.Minimap(w)
    b = st.board = OsloBoard(came, left, ctx.mapdata)
    bx, by = norway.OSLO_BEACON
    for i in range(5):
        w.units.append(dict(kind="vulture", x=bx - 1 + 0.5 * i, y=by + 1.2, busy=0.0,
                            inside=False))
    w.units += [dict(kind="scv", x=196.0, y=20.0, busy=0.0, inside=False),
                dict(kind="scv", x=196.5, y=20.5, busy=0.0, inside=False)]
    w.groups["9"] = [len(w.units) - 2, len(w.units) - 1]
    look, lost = b.look, []

    def timed_look(picture, now, clock=None):
        if lost_at is not None and now >= lost_at and not lost:
            lost.append(now)
            b.stand.clear()
        return look(picture, now, clock)
    b.look = timed_look
    return w, st, io, ctx


def at_oslo(w, kinds=("marine",)):
    (_, _), (l, t, r, b) = norway.oslo_area(trial.load_map())
    return [i for i, u in enumerate(w.units) if u["kind"] in kinds and not u["inside"]
            and not u.get("side") and l <= u["x"] <= r and t <= u["y"] <= b]


def test_oslo_cleared_the_men_there_walk_back_to_the_field_to_be_loaded(monkeypatch):
    """The owner, after trial 74: "When Oslo is cleared of red units,
    Norway needs to reload its infantry into its Dropships." (There the
    men the Dropships had put down stood at Oslo to the end.) Once the
    board sees the enemy at Oslo no more, Oslo is looked at; seen clear,
    the men of ours seen there are boxed and sent to the field in
    Finland, a plain move; the Vultures at their mines stay. Nobody is
    called while he is there."""
    w, st, io, ctx = after_world(monkeypatch)
    tn.passes(io, st, ctx, 38.0)
    assert st.oslo_sent and st.oslo_after is None
    assert len(at_oslo(w)) >= 16                    # (those the Dropships put down,
    fx, fy = norway.HOME_FIELD                      # and those who walked)
    # (the World puts them all on two points; as in trial 74, forty of
    # them stand about Oslo's middle, and the rest never went)
    for k, i in enumerate(at_oslo(w)):
        if k < 40:
            w.units[i].update(x=86.0 + 0.8 * (k % 10), y=52.5 + 0.9 * (k // 10))
        else:
            w.units[i].update(x=fx - 6 + 0.5 * (k % 12), y=fy - 2 + 0.5 * (k % 5))
    men = at_oslo(w)
    assert len(men) == 40
    assert not any("Oslo is seen clear" in l for l in w.lines)
    n = len(w.orders)
    tn.passes_till(io, st, ctx, lambda: any("men seen there sent back" in l
                                            for l in w.lines), 60.0)
    assert "norway: Oslo is seen clear of his units" in w.lines
    moves = [o for o in w.orders[n:] if tn.to_the_field(o)]
    sent = {i for o in moves for i in o[1]}
    assert sent and sent <= set(men)                # only men seen at Oslo,
    assert all(w.units[i]["kind"] == "marine" for i in sent)    # none of the Vultures
    # they walk off (the World does not move them; a box holds twelve, and
    # Oslo is looked at again at once after a call that sent men): every
    # man there is sent within half a minute, and then the looks find
    # nobody and the job's work is over
    end = w.t + 30.0
    while w.t < end and st.oslo_home != "done":
        for o in w.orders[n:]:
            for i in (o[1] if tn.to_the_field(o) else ()):
                w.units[i].update(x=fx - 6 + 0.5 * (i % 12), y=fy - 2 + 0.5 * (i % 5))
        n = len(w.orders)
        tn.passes(io, st, ctx, w.t + 1.0)
    # (a man a box takes alone is not sent: one unit alone shows its large
    # picture, which is not named, and it might be a Light Tank)
    assert len(at_oslo(w)) <= 1 and st.oslo_home_sent >= len(men) - 1
    assert st.oslo_home == "done" and st.jobs.by_name["Oslo reload"].state == "done"
    assert not [o for o in w.orders if o[0] == "move" and
                any(w.units[i]["kind"] in ("vulture", "scv", "fighter") for i in o[1])
                and tn.to_the_field(o)]


def test_nobody_is_called_from_oslo_while_his_units_are_still_seen_there(monkeypatch):
    """The board sees him beside our buildings no more, and a look at
    Oslo still shows men of his: nobody is sent off and no depot is
    ordered until a look sees Oslo clear."""
    w, st, io, ctx = after_world(monkeypatch, lost_at=20.0)
    tn.passes(io, st, ctx, 38.0)
    his = tn.put(w, ctx.mapdata, "his", (92.0, 55.0), 6)
    tn.passes(io, st, ctx, 60.0)
    assert any(l.startswith("norway: Oslo is not clear yet: 6 of his men") for l in w.lines)
    assert st.oslo_clear_at is None and not w.depots
    # (the army's keys are called to the field by the Dropships' return, as
    # before; the men found by eye at Oslo are not)
    assert not st.oslo_home_sent and not any("men seen there sent back" in l
                                             for l in w.lines)
    for i in his:
        w.units[i].update(x=-99.0, y=-99.0)
    tn.passes_till(io, st, ctx, lambda: st.oslo_clear_at is not None, 75.0)
    tn.passes_till(io, st, ctx, lambda: bool(w.depots), 90.0)


def test_oslo_lost_and_cleared_an_scv_builds_a_depot_there(monkeypatch):
    """The owner, after trial 74: "When norway clears Oslo from red units ,
    it needs to retake the city building a supply depot." Trial 74: our
    depot, turrets and bunkers at Oslo were destroyed, and the map's line
    "Oslo 1000" never came again. With none of our colour left at any of
    our buildings' places there (four looks of the board running), and
    Oslo seen clear, one SCV is picked alone and builds a supply depot
    inside "Oslo 1000", on the old depot's place; the board showing it
    110 s later, the city is held again and the work is over."""
    w, st, io, ctx = after_world(monkeypatch, lost_at=20.0)
    tn.passes(io, st, ctx, 38.0)
    assert any(l.endswith("Norway holds Oslo no more") for l in w.lines)
    assert not st.oslo_stood and not w.depots       # (nothing while he is there)
    tn.passes_till(io, st, ctx, lambda: bool(w.depots), 60.0)
    tile = w.depots[0]
    assert tuple(tile) == norway.OSLO_DEPOT_SPOTS[0]
    (_, _), (l, t, r, b) = norway.oslo_area(ctx.mapdata)
    assert l <= tile[0] and tile[0] + 3 <= r and t <= tile[1] and tile[1] + 2 <= b
    assert any("a supply depot ordered at Oslo (84, 51), to retake the city" in l
               for l in w.lines)
    assert [s for s in st.sites if s[0] == "Oslo depot"]    # (under construction: no Esc)
    placed = w.t
    st.board.stand.add(((tile[0] + 1.5) * T, (tile[1] + 1.0) * T))     # it goes up
    tn.passes_till(io, st, ctx, lambda: st.oslo_depot == "ours",
                   placed + norway.OSLO_DEPOT_BUILD + 15.0)
    assert w.t >= placed + norway.OSLO_DEPOT_BUILD and len(w.depots) == 1
    assert any("the city is held again" in l for l in w.lines)
    assert st.jobs.by_name["Oslo depot"].state == "done"


def test_no_depot_while_a_building_of_ours_still_stands_at_oslo(monkeypatch):
    """Our buildings at Oslo outlived the attack: the men go back to the
    field, and no SCV is sent."""
    w, st, io, ctx = after_world(monkeypatch)
    tn.passes(io, st, ctx, 40.0 + norway.OSLO_HELD_WAIT + 20.0)
    assert st.oslo_depot == "held" and not w.depots
    assert any("still believed standing: no depot is built" in l for l in w.lines)
    assert not [o for o in w.orders if o[0] == "depot"]


def test_a_depot_not_seen_standing_is_ordered_again_and_then_given_up(monkeypatch):
    """The SCV killed on its way: no building of ours shows on the depot's
    spot 110 s after its order, and another is ordered, three at most."""
    w, st, io, ctx = after_world(monkeypatch, lost_at=20.0)
    tn.passes_till(io, st, ctx, lambda: st.oslo_depot == "given up",
                   60.0 + 3 * (norway.OSLO_DEPOT_BUILD + 15.0))
    assert st.oslo_depot_tries == norway.OSLO_DEPOT_TRIES
    assert any("the depot at Oslo is given up after 3 orders" in l for l in w.lines)


def test_the_enemy_at_oslo_again_the_work_begins_afresh_when_he_is_gone(monkeypatch):
    w, st, io, ctx = after_world(monkeypatch, lost_at=20.0)
    tn.passes_till(io, st, ctx, lambda: bool(w.depots), 60.0)
    st.board.came, st.board.left = w.t + 1.0, w.t + 15.0       # he lands again
    tn.passes_till(io, st, ctx, lambda: norway.oslo_attacked(st), w.t + 10.0)
    tn.passes(io, st, ctx, w.t + 2.0)
    assert st.oslo_after is None and st.oslo_clear_at is None and st.oslo_depot is None
    tn.passes_till(io, st, ctx, lambda: st.oslo_clear_at is not None, w.t + 40.0)
    assert len([l for l in w.lines if l == "norway: Oslo is seen clear of his units"]) == 2


class Looks:
    """A board for oslo_watch alone: what each look shows at each place."""
    def __init__(self):
        self.looks, self.masks, self.shows, self.hidden = 0, {"own": True}, {}, set()

    def under_view(self, xy, reach):
        return xy in self.hidden

    def count_near(self, side, xy, reach):
        return self.shows.get(xy, 20)


def test_a_building_of_ours_at_oslo_is_gone_after_four_looks_with_none_of_our_colour():
    """Whether Norway holds Oslo is kept from the board's looks. Trial 74:
    standing buildings showed 13 to 25 pixels of our colour within two
    of their middle, destroyed ones none at eight looks running; men of
    ours standing on the ruins later showed 14 to 23. A look with the
    view's rectangle over a place tells nothing of it; a building once
    gone does not come back when units of ours stand there."""
    import types
    st = norway.State()
    lines = []
    b = st.board = Looks()
    c = types.SimpleNamespace(st=st, mapdata=trial.load_map(),
                              io=types.SimpleNamespace(log=lines.append, now=lambda: 0.0))

    def look(**kw):
        b.looks += 1
        norway.oslo_watch(c)
    look()
    spots = list(st.oslo_stood)
    assert len(spots) == 6                          # (the Command Center among them)
    cc, depot = (91 * T, 54.5 * T), (85.5 * T, 52 * T)
    assert cc in spots and depot in spots
    b.shows[cc] = 0                                 # it lifts for Kiruna
    for _ in range(norway.OSLO_GONE_LOOKS - 1):
        look()
    assert cc in st.oslo_stood
    look()
    assert cc not in st.oslo_stood and len(st.oslo_stood) == 5
    assert "it is gone (or has flown); 5 still believed standing there" in lines[-1]
    b.shows[cc] = 20                                # (the Vultures stand there later)
    look()
    assert cc not in st.oslo_stood
    # three looks with none, then our colour again: the minimap's bars
    b.shows[depot] = 0
    for _ in range(norway.OSLO_GONE_LOOKS - 1):
        look()
    b.shows[depot] = 24
    look()
    assert depot in st.oslo_stood and depot not in st.oslo_empty
    # the view's rectangle over it: those looks are left out, not counted
    b.shows[depot] = 0
    look()
    b.hidden.add(depot)
    for _ in range(6):
        look()
    assert depot in st.oslo_stood
    b.hidden.clear()
    for _ in range(norway.OSLO_GONE_LOOKS - 1):
        look()
    assert depot not in st.oslo_stood
    for xy in list(st.oslo_stood):
        b.shows[xy] = 0
    for _ in range(norway.OSLO_GONE_LOOKS):
        look()
    assert st.oslo_stood == [] and lines[-1].endswith("Norway holds Oslo no more")
    n = len(lines)
    norway.oslo_watch(c)                            # (no new look of the board: nothing)
    assert len(lines) == n


def test_the_table_s_row_for_oslo_cleared_quotes_the_owner_and_starts_both_jobs():
    import json
    table = json.load(open(live.data_path(norway.ANSWERS)))
    row = next(s for s in table["situations"] if s["sign"] == "oslo_cleared")
    assert row["proposed"] is False and row["kind"] == "standing"
    assert "it needs to retake the city building a supply depot" in row["known_by"]
    assert "Norway needs to reload its infantry into its Dropships" in row["known_by"]
    assert [a["job"] for a in row["answer"]] == ["Oslo reload", "Oslo depot"]


def test_the_depot_by_the_heavy_industry_is_placed_as_before(monkeypatch):
    """Its placing is now shared with Oslo's depot (depot_on): the same
    inputs for the Heavy Industry's as before."""
    tn.eyes_on(monkeypatch)

    def play(fn):
        w, st = tn.depot_world()
        w.lag = 0.25
        out = fn(w, st)
        return out, w.keys, w.clicks, w.depots
    a = play(lambda w, st: norway.depot_by_heavy_industry(w, st, 0))
    b = play(lambda w, st: norway.depot_on(w, st, 0, norway.HI_DEPOT_SPOTS,
                                           "by the Heavy Industry"))
    assert a == b and a[0] == norway.HI_DEPOT_SPOTS[0]
