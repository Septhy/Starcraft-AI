"""Trial 75 (docs/norway-notes.md): the depots finished, more supply when
it is needed, and Dropships up to twelve.

What happened: twelve supply depots were ordered by Arkhangelsk and
eight finished, so the supply's limit stayed at 122; seven Dropships
came of twelve, the bot taking five for "in the making" to the end; and
with the supply at its limit and 7,000 minerals unspent nothing more
could be made.

Real pictures of the trial (the depots' field and one command card, cut
from its frames: no chat, no names, no kills list) and the simulated
game of tests/test_norway.py, with the depots built in it as the game
builds them: an SCV walks to the place, the building goes up while it
works, and an Esc with that SCV alone selected, any other order to it,
or a new building's order halts it.
"""
import types

from bot import norway
from eyes import live
from tests import test_norway as tn

FIELD_AT = (630, 60)            # where the field's pictures lie on the screen


def spot_box(tile, view):
    x, y = norway.on_view(tile[0], tile[1], view)
    return (x, y, x + 3 * live.TILE_PX, y + 2 * live.TILE_PX)


# ------------------------------------------------------- the real pictures
def test_the_depots_of_trial_75_are_told_finished_unfinished_and_not_begun():
    """The upper field at 135 s and the lower one at 160 s: four of ours
    finished, (197, 14) left half built with no SCV at it, (205, 14)
    never begun, three being built or just reached by their SCVs; below,
    one finished, (198, 22) at its first stage with its SCV standing by,
    (202, 25) being built, and Russia's depot, half in the place of
    (206, 22), not taken for one of ours."""
    upper = tn.on_screen("depots_trial75_upper.jpg", FIELD_AT)
    lower = tn.on_screen("depots_trial75_lower.jpg", FIELD_AT)
    seen = {t: live.depot_seen(upper, spot_box(t, (188, 10)))
            for t in norway.DEPOT_FIELD[0][1]}
    assert [t for t, s in seen.items() if s == "finished"] == \
        [(201, 14), (201, 11), (197, 11), (205, 11)]
    assert seen[(197, 14)] == "unfinished" and seen[(205, 14)] == "empty"
    assert {seen[t] for t in ((201, 17), (205, 17), (197, 17))} == {"unfinished"}
    seen = {t: live.depot_seen(lower, spot_box(t, (188, 20)))
            for t in norway.DEPOT_FIELD[1][1]}
    assert seen[(202, 22)] == "finished"
    assert seen[(198, 22)] == seen[(202, 25)] == "unfinished"
    assert seen[(206, 22)] == "unfinished"          # (Russia's: not ours)
    assert [t for t, s in seen.items() if s == "empty"] == \
        [(198, 25), (206, 25), (198, 28), (202, 28)]
    # a place under the panel's corner, or off the view, is not read
    assert live.depot_seen(upper, (100, 650, 316, 794)) is None
    assert live.depot_seen(upper, (1800, 300, 2016, 444)) is None


def test_an_scv_that_is_building_shows_one_button_which_esc_presses():
    """Trial 75 at 124.6 s: the SCV picked for the next depot was building
    (197, 14). Its card: every button empty but the one bottom right.
    The bot pressed Esc twice, and the building stood half built from
    then on. That card is told, and no Esc is given on it."""
    card = tn.on_screen("card_scv_building_trial75.jpg", (1590, 780))
    assert live.placing_shown(card) and live.cancel_shown(card)
    assert not live.move_shown(card) and not live.build_menu_shown(card)
    keys = []
    io = types.SimpleNamespace(shot=lambda label, keep=True: card, card=lambda: card,
                               key=keys.append)
    assert norway.scv_building(io, card)


# ------------------------------------------------------ the simulated game
class Field(tn.World):
    """The World with its depots built as the game builds them."""
    WALK = 3.6                      # tiles a second (the owner's recording)
    BUILD = 12.5                    # seconds of work for a depot
    BASE = 58                       # the supply's limit with no depot

    def __init__(self, units, blocked=()):
        super().__init__(units, blocked)
        self.plans = {}             # SCV -> (tile, when it gets there, "build"/"finish")
        self.sites = {}             # tile -> seconds of work left
        self.at_work = {}           # SCV -> the tile it is building
        self.halts = []             # (when, tile, why) a building was left
        self.dropped = []           # (when, tile) an order given up before begun
        self.used = 24              # the supply used
        self.ticked = 0.0

    # -- the game's time
    def _tick(self):
        dt, self.ticked = self.t - self.ticked, self.t
        for j, tile in list(self.at_work.items()):
            self.sites[tile] -= dt
            if self.sites[tile] <= 0:
                self.sites[tile] = 0
                del self.at_work[j]
        for j, (tile, when, what) in list(self.plans.items()):
            if when > self.t:
                continue
            del self.plans[j]
            self.units[j]["x"], self.units[j]["y"] = tile[0] - 0.5, tile[1] + 1.0
            if what == "build":
                if self._in_the_way(tile[0], tile[1], (3, 2)):
                    continue            # (something came to stand there)
                self.depots.append(tile)
                self.sites[tile] = self.BUILD
            if self.sites.get(tile, 0) > 0 and tile not in self.at_work.values():
                self.at_work[j] = tile
        for u in self.units:
            u["busy"] = 0.0
        for j in self.at_work:
            self.units[j]["busy"] = 1e9     # (no build menu while it builds)

    def _leave(self, j, why):
        """An SCV given something else: what it was at is left."""
        if j in self.at_work:
            self.halts.append((round(self.t, 1), self.at_work.pop(j), why))
        if j in self.plans:
            tile, when, what = self.plans.pop(j)
            if what == "build":
                self.dropped.append((round(self.t, 1), tile))

    def _walk(self, j, tile):
        u = self.units[j]
        return self.t + (abs(u["x"] - tile[0]) + abs(u["y"] - tile[1])) / self.WALK

    def finished(self):
        return sorted(t for t, left in self.sites.items() if left <= 0)

    def limit(self):
        return min(200, self.BASE + 8 * len(self.finished()))

    def depot_state(self, box, view):
        tile = (view[0] + round(box[0] / self.TILE), view[1] + round(box[1] / self.TILE))
        if tile not in self.sites:
            men = any(tile[0] <= u["x"] < tile[0] + 3 and tile[1] <= u["y"] < tile[1] + 2
                      for u in self.units if not u["inside"])
            return "unfinished" if men else "empty"
        return "finished" if self.sites[tile] <= 0 else "unfinished"

    # -- eyes
    def _snap(self):
        self._tick()
        s = tn.Snap(self)
        if len(s.sel) == 1 and s.sel[0] in self.at_work and self.mode is None:
            s.card, s.cancel = "blank", True    # (only Halt, bottom right)
        return s

    def shot(self, label, keep=True):
        return self._snap()

    def card(self):
        return self._snap()

    # -- hands
    def sleep(self, s):
        super().sleep(s)
        self._tick()

    def key(self, name):
        self._tick()
        if name == "esc" and self.mode is None and len(self.sel) == 1 \
                and self.sel[0] in self.at_work:
            self._leave(self.sel[0], "Esc")
        super().key(name)
        self._tick()

    def click(self, x, y, button="left"):
        self._tick()
        scvs = [j for j in self.sel if self.units[j]["kind"] == "scv"]
        placing, before = self.mode == "placing", len(self.depots)
        ordered = button == "right" or self.mode in ("repair", "attack")
        if ordered and (y <= 760 or self._on_minimap(x, y)):
            for j in scvs:
                self._leave(j, "another order")
        super().click(x, y, button)
        if placing and len(self.depots) > before:
            tile = self.depots.pop()            # (not there until it is begun)
            j = scvs[0]
            self._leave(j, "another building's order")
            self.plans[j] = (tile, self._walk(j, tile), "build")
        elif button == "right" and y <= 760 and not self._on_minimap(x, y) and scvs:
            tx, ty = (int(v) for v in self._tile(x, y))
            for tile, left in self.sites.items():
                if left > 0 and tile[0] <= tx < tile[0] + 3 and tile[1] <= ty < tile[1] + 2:
                    self.plans[scvs[0]] = (tile, self._walk(scvs[0], tile), "finish")
        self._tick()


def field(late=0, lag=0.0):
    """Four SCVs on their key beside the depots' ground; `late` of them
    still a long walk away."""
    units = [("scv", 196.0 + 0.5 * i, 20.0) for i in range(4 - late)] + \
            [("scv", 80.0, 20.0 + i) for i in range(late)] + \
            [("marine", 150.0 + 0.5 * i, 34.0) for i in range(6)]
    w = Field(units, blocked={(x, y) for x in (198, 199, 200) for y in (19, 20)})
    w.groups["9"] = [0, 1, 2, 3]
    w.groups["1"] = list(range(4, 10))
    w.lag = lag
    st = norway.State()
    st.scv_count, st.scvs_sent, st.finland_clear = 4, -100.0, True
    st.army_keys = ["1"]
    return w, st


def eyes(monkeypatch):
    tn.eyes_on(monkeypatch)
    monkeypatch.setattr(live, "depot_seen", lambda s, box: s.world.depot_state(box, s.view))


def play(w, st, until, turn=None, stop=None):
    """The depots' two jobs by turns, as the chooser gives them, and
    after every turn another job's first act: Esc twice."""
    c = types.SimpleNamespace(io=w, st=st, t0=0.0)
    while w.t < until and not (stop and stop()):
        if norway._depots_due(c):
            norway._depots(c)
        elif norway._finish_depots_due(c):
            norway._finish_depots(c)
        if turn:
            turn(c)
        norway.clear_modes(w)
        w.sleep(0.5)


def test_every_depot_ordered_is_finished_and_no_esc_halts_one(monkeypatch):
    """Trial 75: an Esc with the SCV that was building alone selected
    halted two depots. Twelve are ordered and twelve stand finished, with
    another job's Esc after every turn; no building is ever left."""
    eyes(monkeypatch)
    w, st = field()
    play(w, st, 400, stop=lambda: st.depots_ordered and not norway.depots_open(st))
    assert st.depots_placed == 12 and st.depots_ordered
    assert w.halts == []
    assert len(w.finished()) == 12 and w.limit() == 58 + 96
    assert not norway.depots_open(st)
    assert any("every depot ordered is seen finished" in line for line in w.lines)
    assert sum("let go by a key of ours" in line for line in w.lines) == 1


def test_the_same_with_the_screen_answering_late(monkeypatch):
    eyes(monkeypatch)
    w, st = field(lag=0.25)
    play(w, st, 500, stop=lambda: st.depots_ordered and not norway.depots_open(st))
    assert w.halts == [] and len(w.finished()) == 12


def test_a_depot_never_begun_is_ordered_again_and_one_left_is_taken_up(monkeypatch):
    """Trial 75: (205, 14) was ordered and never begun (its SCV, late on
    its way, was given the next depot), and (197, 14) stood half built
    with no SCV at it. Two SCVs are a long walk off here: what they were
    told first is not begun when their next order comes. And one depot
    is halted by hand. Each is seen on the screen and finished."""
    eyes(monkeypatch)
    w, st = field(late=2)
    halted = []

    def turn(c):
        if not halted and w.at_work and len(w.finished()) >= 3:
            j, tile = next(iter(w.at_work.items()))
            w._leave(j, "by hand")
            halted.append(tile)

    play(w, st, 600, turn, stop=lambda: st.depots_ordered and not norway.depots_open(st))
    assert halted and w.dropped                 # (both happened)
    assert len(w.finished()) == 12
    assert any("not begun" in line and "ordered again" in line for line in w.lines)
    assert any("seen unfinished" in line and "sent to finish it" in line
               for line in w.lines)
    assert w.halts[0][2] == "by hand" and "Esc" not in [h[2] for h in w.halts]


def test_the_scvs_are_not_called_away_before_every_depot_is_finished(monkeypatch):
    """Trial 75 at 164 s: the whole SCVs' key was sent to the repair spot
    13 s after the last depot's order, and that depot stood unfinished.
    The walk waits until every depot ordered is seen finished, and the
    Barracks' repair takes no SCV that has a depot of its own."""
    eyes(monkeypatch)
    w, st = field()
    st.cycle, st.drop_count = "home", 2
    seen = []

    def turn(c):
        if not st.scvs_home:
            norway.repair_dropships(w, st)
            if st.scvs_home:
                seen.append((len(w.finished()), list(norway.depots_open(st))))

    play(w, st, 400, turn, stop=lambda: st.scvs_home)
    assert seen == [(12, [])]
    assert w.halts == [] and w.dropped == []
    # an SCV with a depot's order of its own is given no other work
    st.depot_sites[0] = [0, w.t, 0, "ordered"]
    assert norway.scv_at_depot(st, 0, w.t + 10)
    assert not norway.scv_at_depot(st, 0, w.t + norway.DEPOT_LATE)
    assert not norway.scv_at_depot(st, 1, w.t + 10)


# ------------------------------------------- Dropships up to twelve
class Board:
    """The board's two readings, off a Field (or as given)."""

    def __init__(self, w=None, minerals=None, supply=None):
        self.w, self._minerals, self._supply = w, minerals, supply

    @property
    def minerals(self):
        return self._minerals if self.w is None else self.w.money

    @property
    def supply(self):
        return self._supply if self.w is None else (self.w.used, self.w.limit())


def test_no_more_dropships_are_ordered_than_the_money_and_the_supply_allow():
    """Trial 75: four Dropships were ordered at 233 s and one at 270 s
    with 250 minerals (a Dropship is 300), five at 716 s with the supply
    at 126 of 122. The game took none, and the bot believed each. By the
    board's readings the order is cut to what the game can take, and the
    log says why; with no reading, it is as it was."""
    lines = []
    io = types.SimpleNamespace(log=lines.append, now=lambda: 0.0)
    st = norway.State()
    assert norway.dropships_payable(io, st, 5) == 5 and not lines
    st.board = Board(minerals=250, supply=(110, 122))
    assert norway.dropships_payable(io, st, 4) == 0
    assert lines == ["norway: 0 of the 4 Dropships wanted can be ordered now "
                     "(minerals 250, a Dropship costs 300)"]
    assert norway.dropships_payable(io, st, 4) == 0 and len(lines) == 1    # (said once)
    st.board = Board(minerals=700, supply=(110, 122))
    assert norway.dropships_payable(io, st, 5) == 2
    st.board = Board(minerals=4300, supply=(126, 122))
    assert norway.dropships_payable(io, st, 5) == 0
    assert lines[-1] == ("norway: 0 of the 5 Dropships wanted can be ordered now (supply "
                         "126/122, a Dropship takes 2: more supply depots are wanted)")
    st.board = Board(minerals=4300, supply=(117, 122))
    assert norway.dropships_payable(io, st, 5) == 2
    st.board = Board(minerals=4300, supply=(100, 154))
    assert norway.dropships_payable(io, st, 5) == 5


def test_an_order_the_game_did_not_take_is_not_believed_for_ever(monkeypatch):
    """Trial 75: five Dropships the game had refused were reckoned "in
    the making" from 270 s to the end, because that reckoning ended only
    after 75 s of regular looks, and every drop began the wait afresh.
    Now each one ordered has its time (DROP_LONGEST, in its turn in the
    queue): once the last one's is past, what is not out was never taken,
    and is ordered again, whatever the looks were."""
    tn.eyes_on(monkeypatch)
    w = tn.World([("dropship", 156.0 + 0.5 * i, 34.0) for i in range(7)] +
                 [("marine", 150.0, 34.0)])
    w.groups["5"], w.groups["1"] = list(range(7)), [7]
    w.building_keys[norway.KEYS["Starport"]] = "Starport"
    st = norway.State()
    st.drop_key, st.drop_count, st.drop_stage, st.army_keys = "5", 7, "making", ["1"]
    st.landed.add("Starport")
    w.refuse_d = 5                              # (no money: the game takes none)
    assert norway.order_dropships(w, st, 5, quiet=True) == 5
    assert st.drop_queued == 5 and not w.queue
    # looks with gaps between them (the Dropships out on a drop), as in the trial
    # looks with gaps between them (the Dropships out on a drop, as in the
    # trial): the quiet wait of regular looks never ends
    for gap in (30, 90, 30):
        w.sleep(gap)
        assert norway.dropships_due(w, st, 7, 7) == 0 and st.drop_queued == 5
    assert not any("have not come out" in line for line in w.lines)
    w.sleep(40)                                 # 190 s after the order: 5 x 36 is past
    assert norway.dropships_due(w, st, 7, 7) == 5
    assert st.drop_queued == 0
    assert any("5 Dropships ordered have not come out in their time (36 s each in "
               "the queue): the game did not take them" in line for line in w.lines)
    # and those the game did take are counted out one by one, as before
    assert norway.order_dropships(w, st, 5, quiet=True) == 5 and len(w.queue) == 5
    w.sleep(31.5)
    assert norway.dropships_due(w, st, 8, 7) == 0 and st.drop_queued == 4
    w.sleep(31)
    assert norway.dropships_due(w, st, 9, 8) == 0 and st.drop_queued == 3


# ------------------------------------------------ more supply when needed
def more_play(w, st, until, stop=None):
    """As `play`, with the job the row "supply at its limit" starts."""
    c = types.SimpleNamespace(io=w, st=st, t0=0.0)

    def turn(c):
        if not norway._depots_due(c) and not norway._finish_depots_due(c) \
                and norway._more_supply_due(c):
            norway._more_supply(c)

    play(w, st, until, turn, stop)


def test_more_depots_are_built_when_the_supply_has_no_room(monkeypatch):
    """The owner, after trial 75: "If Norway needs more supply, let it
    build additional supply depots." The first twelve stand (the limit
    154 here); the supply used comes to 150 with five Dropships still to
    be ordered: two more depots, on the field's places not yet used and
    not where men of ours stand, each finished. Then, used up to 196:
    more, until the game's ceiling of 200 ends it."""
    eyes(monkeypatch)
    w, st = field()
    w.money = 5000
    play(w, st, 400, stop=lambda: st.depots_ordered and not norway.depots_open(st))
    assert w.limit() == 154 and len(w.finished()) == 12
    st.board = Board(w)
    c = types.SimpleNamespace(io=w, st=st, t0=0.0)
    w.used = 130                                # room for all that is wanted
    st.drop_stage, st.drop_count = "making", 7
    assert norway.supply_wanted(st) == 0 and norway.supply_short(c) is None
    w.used = 150                                # 150 + 5 x 2 + 8 = 168: two more
    assert norway.supply_wanted(st) == 2
    assert norway.supply_short(c) == ("supply 150/154, 5 Dropships still to be ordered: "
                                      "2 more supply depots wanted")
    for i, (x, y) in enumerate([(198.5, 25.5), (199.0, 26.0)]):     # men on (198, 25)
        w.units[4 + i]["x"], w.units[4 + i]["y"] = x, y
    more_play(w, st, w.t + 200,
              stop=lambda: not norway.supply_wanted(st) and not norway.depots_open(st))
    assert w.limit() == 170 and len(w.finished()) == 14
    assert (198, 25) not in w.sites             # (men stood there)
    assert w.halts == []
    assert sum("one more supply depot ordered by Arkhangelsk" in l for l in w.lines) == 2
    assert norway.supply_short(c) is None
    # to the game's ceiling, and no further
    w.used = 196
    for i in range(2):
        w.units[4 + i]["x"], w.units[4 + i]["y"] = 150.0, 34.0
    more_play(w, st, w.t + 400,
              stop=lambda: not norway.supply_wanted(st) and not norway.depots_open(st))
    assert w.limit() == 200 and len(w.finished()) == 18
    placed = len(w.finished())
    more_play(w, st, w.t + 60)
    assert len(w.finished()) == placed and not norway.depots_open(st)
    assert set(w.sites) <= {tile for view, tile in norway.all_spots()}
    assert w.halts == [] and w.refused == 0     # (red was read, never clicked on)


def test_the_row_supply_at_its_limit_starts_the_job_and_says_who_asked():
    w = tn.World([])
    st = norway.State()
    jobs = norway.norway_jobs(w, st)
    row = next(s for s in jobs.answers.situations if s["name"] == "supply at its limit")
    assert row["proposed"] is False and row["act"] is True and row["kind"] == "standing"
    assert "If Norway needs more supply, let it build additional supply depots." \
        in row["known_by"]
    assert [(a["do"], a["job"]) for a in row["answer"]] == [("start", "more supply")]
    job = jobs.by_name["more supply"]
    assert not job.on                           # (only the row starts it)
    jobs.answers._act(jobs, row, {"why": "supply 126/122", "job": ""}, None)
    assert job.on
    assert jobs.by_name["depots finished"].on
    assert all(len(j.name) <= 22 for j in jobs.all)


def test_a_depot_s_price_comes_before_marines_and_none_with_no_room(monkeypatch):
    """Trial 75: with the supply over its limit marines were ordered all
    the same (they filled the Barracks' queue, 7,000 minerals unspent).
    None is ordered that the supply has no room for, and when a depot is
    wanted its price is kept back first."""
    from bot import trial
    from eyes import numbers
    m = trial.load_map()
    w, st = tn.cycle_world(monkeypatch)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: w.money)
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: 999)
    st.landed.add("Barracks")
    st.at["Barracks"] = (149.0, 39.0)
    w.buildings["Barracks"] = (149.0, 39.0)
    st.drop_count = norway.DROPSHIPS
    st.board = Board(minerals=7000, supply=(126, 122))
    w.money = 7000
    assert norway.train_marines(w, m, st, "pic", 0.0) == 0
    assert "m" not in w.keys
    w.sleep(norway.TRAIN_EVERY + 1)
    st.board = Board(minerals=7000, supply=(120, 122))      # room for two
    assert norway.train_marines(w, m, st, "pic", 0.0) == 2
    w.sleep(norway.TRAIN_EVERY + 1)
    st.board = Board(minerals=150, supply=(100, 104))       # a depot wanted: 100 kept
    w.money = 150
    assert norway.supply_wanted(st) == 1
    assert norway.train_marines(w, m, st, "pic", 0.0) == 1
