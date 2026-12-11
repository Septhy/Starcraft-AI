"""Norway's air (11 December 2026): the fighters' own control.

In the simulated game of tests/test_norway.py (its screen may answer
late), with fighters that fly where they are sent, and on a recorded
picture of a selection of fighters. Nothing here has been played live.
"""
import types

import pytest

from bot import air as fleets
from bot import norway, places, trade, trial
from bot import jobs as job_rules
from bot import schedule as timetable
from bot import norway_air as na
from eyes import live
from tests.test_norway import World, eyes_on, on_screen

T = norway.T


class Sky(World):
    """The World, with fighters that are where they are sent at once (as
    its Dropships are)."""

    def click(self, x, y, button="left"):
        sel = list(self.sel)
        super().click(x, y, button)
        if button == "right" and sel and self._on_minimap(x, y):
            tx, ty = self._minimap_tile(x, y)
            for j in sel:
                if self.units[j]["kind"] == "fighter":
                    self.units[j].update(x=tx + 1.0, y=ty + 1.0)


    def click_with(self, held, x, y, button="left"):
        if held == "shift" and y < 760 and self.mode is None and \
                not self._on_minimap(x, y):
            self.clicks.append((x, y, held))    # (a unit added to the selection,
            self.t += 0.1                       # or one of it taken out)
            i = self._unit_at(x, y)
            if i is not None:
                self.sel = [j for j in self.sel if j != i] if i in self.sel \
                    else self.sel + [i]
            return
        super().click_with(held, x, y, button)


class Watch:
    """Stands in for the minimap's watcher: our units, and the UK's."""
    SIDES = {na.UK_SLOT: "teal"}

    def __init__(self, w):
        self.w = w

    def units(self, picture):
        return {live.to_drawn(u["x"] * T, u["y"] * T) for u in self.w.units
                if not u.get("side") and not u["inside"]}

    def others(self, picture, slots):
        sides = {self.SIDES.get(s) for s in slots}
        return {live.to_drawn(u["x"] * T, u["y"] * T) for u in self.w.units
                if u.get("side") in sides and u.get("side")}


@pytest.fixture(scope="module")
def m():
    return trial.load_map()


def camp(fighters=4, extra=(), lag=0.0):
    """The camp after the "New Army": the fighters among others of ours."""
    cx, cy = norway.CAMP
    units = [("fighter", cx - 1.0 + 0.7 * i, cy - 0.5) for i in range(fighters)]
    w = Sky(units + list(extra))
    w.lag = lag
    w.t = na.AIR_FROM + 60.0
    st = norway.State()
    st.extras, st.mine_stage, st.ship_stage = True, "done", "done"
    return w, st


longest = [0.0]


def run(w, st, m, seconds, watch=None):
    """The job's turns as the chooser gives them: when its own test says
    it is due."""
    c = types.SimpleNamespace(io=w, st=st, watch=watch, mapdata=m, picture="pic", t0=0.0)
    end = w.t + seconds
    while w.t < end:
        if na.due(c):
            since = w.t
            na.turn(c)
            longest[0] = max(longest[0], w.t - since)
            assert w.t - since <= job_rules.TURN    # (a short turn, every time)
        w.sleep(0.5)
    return na.air_of(st)


def keyed(monkeypatch, m, fighters=4, extra=()):
    eyes_on(monkeypatch)
    w, st = camp(fighters, extra)
    a = run(w, st, m, 8)
    assert a.count == fighters
    return w, st, a


def his(w, kind, at, n):
    for i in range(n):
        w.units.append(dict(kind=kind, x=at[0] + 0.4 * (i % 4), y=at[1] + 0.4 * (i // 4),
                            busy=0.0, inside=False, side="his"))


def city(m, name):
    c = trial.place(m, places.resolve(m, name))
    return c["x"] / T, c["y"] / T


# ------------------------------------------------------------ the data
def test_far_and_near_norway_are_read_off_the_map(m):
    """The owner: the escort is for drops far away, "like france, or
    spain areas"; the UK's air is supported "only if its air is in
    proximity around Norway's terriority". A drop at Russia's front by
    Berlin, or at Oslo, is not far."""
    for name in ("paris", "madrid", "marseilles", "belgium", "cologne"):
        assert na.far(city(m, name)), name
    for name in ("berlin", "oslo", "prague", "romania"):
        assert not na.far(city(m, name)), name
    for point in (city(m, "oslo"), norway.CAMP, norway.HOME_FIELD, norway.DROP_RALLY):
        assert na.in_area(point)
    for name in ("london", "berlin", "paris", "kiel"):
        assert not na.in_area(city(m, name)), name


def test_the_fighters_numbers_are_the_maps():
    """The "Standard Fighter" is a Wraith with the map's numbers: no
    shields, one hit of 40 at what flies, and it shoots the ground too."""
    u = trade.unit(na.KIND)
    assert (u["hp"], u["shields"], u["armour"]) == (180, 0, 2)
    assert u["air"][:3] == (40, 1, 22) and u["ground"][0] == 10
    assert trade.VALUES[("ours", na.KIND)] == trade.VALUES[("ours", "scout")]
    assert [s[:2] for s in na.sources()] == [((126.5, 19.5), "Norwegian Military"),
                                             ((109.5, 40.0), "Factory 4")]


# ------------------------------------------------------------ the key
@pytest.mark.parametrize("lag", [0.0, 0.15])
def test_the_fighters_are_found_by_eye_and_put_on_a_key_of_their_own(monkeypatch, m, lag):
    """Only fighters come onto the key, though Vultures and men stand
    among them; every box is drawn round units seen; and the screen is
    read once it shows what the box took (it answers late)."""
    eyes_on(monkeypatch)
    cx, cy = norway.CAMP
    others = [("vulture", cx - 0.6, cy + 0.2), ("vulture", cx + 0.6, cy + 0.3),
              ("marine", cx + 0.2, cy - 0.9), ("marine", cx + 3.5, cy + 2.0)]
    w, st = camp(4, others, lag)
    a = run(w, st, m, 8)
    assert a.key == norway.SHIP_KEY                 # (Shetland is over: its key)
    assert w.kinds(a.key) == ["fighter"] * 4 and a.count == 4
    assert w.boxes and all(n >= 1 for _, n in w.boxes)
    # they wait on their own spot, off the camp
    assert all(abs(u["x"] - na.HOME[0]) <= 2 and abs(u["y"] - na.HOME[1]) <= 2
               for u in w.units if u["kind"] == "fighter")
    assert any("(4 on it now)" in l for l in w.lines)
    run(w, st, m, 10)                               # (the others are boxed, and left)
    assert w.kinds(a.key) == ["fighter"] * 4 and a.left


def test_one_unit_alone_is_named_beside_the_keys_fighters(monkeypatch, m):
    """One unit alone in a box shows no small picture. A seventh fighter,
    boxed alone, is selected beside the six on the key and named with
    them; a man alone is not taken for one."""
    eyes_on(monkeypatch)
    cx, cy = norway.CAMP
    w, st = camp(6, [("fighter", cx - 6.0, cy + 3.0), ("marine", cx + 6.0, cy + 3.0)])
    a = run(w, st, m, 16)
    assert a.count == 7 and w.kinds(a.key) == ["fighter"] * 7
    assert any("one alone, a fighter beside the key's" in l for l in w.lines)
    assert sum(h == "shift" for _, _, h in w.clicks) == 2   # (each was shown beside them)
    assert (w.units[7]["x"], w.units[7]["y"]) == (cx + 6.0, cy + 3.0)   # (the man stays)
    assert any(abs(x - (cx + 6.0)) < 1 for x, y, until in a.left)       # (and is left alone)
    # and the Dropships' orders select their own key afresh after
    assert st.drop_key_at < 0


def test_a_box_that_held_no_fighter_is_left_alone(monkeypatch, m):
    """Men at the camp and no fighter: nothing comes onto the key, and
    the same men are not boxed again at the next turn."""
    eyes_on(monkeypatch)
    cx, cy = norway.CAMP
    w, st = camp(0, [("marine", cx + 0.4 * i, cy) for i in range(5)])
    a = run(w, st, m, 4)
    boxes = len(w.boxes)
    assert boxes >= 1 and not a.count and not w.groups.get(a.key)
    assert a.left
    run(w, st, m, na.TAKE_AGAIN + 20)
    assert len(w.boxes) <= boxes + 1                # (one more look, and no box of them)
    w2, st2 = camp(0)                               # nobody there: no box at all
    run(w2, st2, m, 6)
    assert not w2.boxes


def test_the_fighters_key_is_nobody_elses(monkeypatch, m):
    """Shetland's key once Shetland is over; before, a spare one that is
    not the army's, and nobody is given it afterwards."""
    st = norway.State()
    st.ship_stage = "done"
    assert na.pick_key(st) == norway.SHIP_KEY
    st = norway.State()
    st.army_keys = ["1", "2", "3"]
    st.drop_key, st.vulture_key = "5", "4"
    assert na.pick_key(st) is None                  # (6 and 8 are buildings' yet)
    st.landed |= {"Barracks", "Command Center"}
    key = na.pick_key(st)
    assert key is not None and key not in norway.ARMY_KEYS and key != st.drop_key
    na.air_of(st).key = key
    assert norway.spare_key(st, [st.drop_key]) != key
    st = norway.State()
    st.army_keys = list(norway.ARMY_KEYS)           # (no spare key but an army's)
    assert na.pick_key(st) is None


def test_fighters_of_a_round_are_added_to_the_key(monkeypatch, m):
    """Two more come by Sweden's Heavy Industry at every tax: seen there
    on the minimap, they are looked at, boxed and added."""
    w, st, a = keyed(monkeypatch, m)
    fx, fy = na.sources()[1][0]
    boxes = len(w.boxes)
    w.units += [dict(kind="fighter", x=fx + 0.6 * i, y=fy, busy=0.0, inside=False)
                for i in range(2)]
    w.t = timetable.clock_of(timetable.ROUND_MARK + 2 * timetable.ROUND) + 1.0
    run(w, st, m, 5, Watch(w))
    assert a.count == 4 and len(w.boxes) == boxes   # (not before they are out)
    run(w, st, m, 40, Watch(w))
    assert a.count == 6 and w.kinds(a.key) == ["fighter"] * 6
    boxes = len(w.boxes)
    run(w, st, m, 30, Watch(w))                     # (the same round: not again)
    assert len(w.boxes) == boxes


def test_the_selection_of_fighters_is_named_on_a_real_picture():
    """A recorded selection of fighters: every small picture is named a
    fighter, which is what puts a selection on the fighters' key."""
    card = on_screen("panel_fighters.jpg", (600, 880))
    n = live.frames_shown(card)
    kinds = live.frame_kinds(card, n)
    assert n == 3 and kinds == [na.PICTURE] * 3
    mixed = on_screen("panel_mixed12.jpg", (600, 880))
    named = live.frame_kinds(mixed, live.frames_shown(mixed))
    assert na.PICTURE in named and not all(k == na.PICTURE for k in named)


def test_fighters_are_seen_by_their_colour_on_a_real_picture():
    """Four fighters by Sweden's Heavy Industry, as recorded (selected,
    so their rings show where they are): the eyes see the orange of
    three of them, one body of units to box, and the box drawn round
    what is seen reaches every one of the fighters. Shown where Ctrl+C
    puts the picked one, a fighter is seen in the screen's middle; an
    empty screen shows none."""
    pic = on_screen("fighters_factory_trial73.jpg", (650, 340))
    seen = live.men_seen(pic)
    assert len(seen) == 3
    bodies = norway.bodies_for(seen, per=na.BOX_FIGHTERS)
    assert len(bodies) == 1
    l, t, r, b = norway.box_round(bodies[0])
    rings = live.selected_rings(pic, wide=(55, 90))
    assert len(rings) == 3                          # (a fighter's bar is wider than a man's)
    reach = 40                                      # (a fighter's body, in pixels)
    for x, y in rings + seen:
        assert l - reach <= x <= r + reach and t - reach <= y <= b + reach
    middle = on_screen("fighters_factory_trial73.jpg", (780, 334))
    assert na.centred(middle)
    assert not na.centred(on_screen("fighters_factory_trial73.jpg", (100, 60)))
    from PIL import Image
    assert not na.centred(Image.new("RGB", tuple(live.SCREEN)))


# ------------------------------------------------------------ the job
def test_the_job_waits_for_the_opening_and_for_a_launch(monkeypatch, m):
    """Not before AIR_FROM, not while the camp's men are picked for the
    mines, never before a launch that is ready, and not before its own
    next turn."""
    eyes_on(monkeypatch)
    w, st = camp()
    c = types.SimpleNamespace(io=w, st=st, watch=None, mapdata=m, picture="pic", t0=0.0)
    assert na.due(c)
    w.t = na.AIR_FROM - 1.0
    assert not na.due(c)
    w.t = na.AIR_FROM + 60.0
    st.mine_stage = "wait"
    assert not na.due(c)
    st.mine_stage = "done"
    monkeypatch.setattr(norway, "go_ready", lambda io, s: True)
    assert not na.due(c)
    monkeypatch.setattr(norway, "go_ready", lambda io, s: False)
    na.turn(c)
    assert not na.due(c)                            # (its next turn is later)
    jobs = norway.norway_jobs(None, norway.State())
    names = [j.name for j in jobs.jobs]
    assert names.index("marines") < names.index("air") < names.index("tell the allies")


# ------------------------------------------------------------ the escort
def test_a_far_drop_is_escorted_ahead_of_the_dropships(monkeypatch, m):
    """The owner: "Norway air priorities are to escort dropships (when
    drop locations are far away: like france, or spain areas)"."""
    w, st, a = keyed(monkeypatch, m)
    st.cycle, st.drops, st.drop_at = "out", 1, city(m, "paris")
    st.drop_from, st.drop_sent_at = norway.DROP_RALLY, w.t
    seen = len(w.orders)
    run(w, st, m, 3)
    assert a.task == ("escort", 1)
    what, who, tile = w.orders[-1]
    assert what == "attack" and sorted(who) == sorted(w.groups[a.key])
    # ahead of the Dropships on their way, as they were when it was given
    way = na.apart(norway.DROP_RALLY, st.drop_at)
    lead = na.apart(tile, norway.DROP_RALLY)
    assert na.ESCORT_LEAD <= lead <= na.ESCORT_LEAD + norway.DROP_SPEED * 6
    assert abs(lead + na.apart(tile, st.drop_at) - way) <= 3    # (on the way)
    first = tile
    run(w, st, m, 12)                               # the Dropships fly on: so do they
    assert len(w.orders) > seen + 1
    assert na.apart(w.orders[-1][2], st.drop_at) < na.apart(first, st.drop_at)
    # the drop over, the Dropships on their way home: the fighters go home
    st.cycle = "back"
    run(w, st, m, 3)
    assert a.task == ("home",) and w.orders[-1][0] == "move"
    assert na.apart(w.orders[-1][2], na.HOME) <= 3


def test_a_drop_that_is_not_far_is_not_escorted(monkeypatch, m):
    w, st, a = keyed(monkeypatch, m)
    seen = len(w.orders)
    st.cycle, st.drops, st.drop_at = "out", 1, city(m, "berlin")
    st.drop_from, st.drop_sent_at = norway.DROP_RALLY, w.t
    run(w, st, m, 10)
    assert a.task == ("home",) and len(w.orders) == seen and not a.escorts


def test_the_escort_waits_short_of_a_drop_point_it_cannot_take(monkeypatch, m):
    """The Dropships' own look at the drop zone shows more of his
    fighters than ours can take: the escort does not fly in ahead."""
    w, st, a = keyed(monkeypatch, m)
    st.cycle, st.drops, st.drop_at = "out", 1, city(m, "paris")
    st.drop_from = norway.DROP_RALLY
    st.drop_sent_at = w.t - 500.0                   # (the Dropships are there)
    st.zone_look = types.SimpleNamespace(men=0, tanks=0, ships=[], fighters=9,
                                         at=w.t, pic=None, view=None)
    run(w, st, m, 3)
    assert a.short and w.orders[-1][0] == "attack"
    gap = na.apart(w.orders[-1][2], st.drop_at)
    assert na.SHORT - 3 <= gap <= na.SHORT + 3
    assert any("short of the drop point" in l for l in w.lines)


# ------------------------------------------------------------ the UK's air
def uk_fleet(w, at, n=8):
    for i in range(n):
        w.units.append(dict(kind="fighter", x=at[0] + 1.5 * (i % 4), y=at[1] + 1.5 * (i // 4),
                            busy=0.0, inside=False, side="teal"))


def uk_flies(w, dx):
    for u in w.units:
        if u.get("side") == "teal":
            u["x"] += dx


def test_the_uks_air_near_norway_is_supported(monkeypatch, m):
    """The owner: "Norway air should generally support, teals air fleet
    but only if its air is in proximity around Norway's terriority"."""
    w, st, a = keyed(monkeypatch, m)
    watch = Watch(w)
    uk_fleet(w, (96.0, 30.0))
    run(w, st, m, 3, watch)
    uk_flies(w, 3.0)
    run(w, st, m, 8, watch)
    assert a.task == ("support",) and a.uk is not None and na.in_area(a.uk[0])
    what, who, tile = w.orders[-1]
    assert what == "attack" and sorted(who) == sorted(w.groups[a.key])
    assert na.apart(tile, a.uk[0]) <= na.UK_BESIDE + 3
    # it is seen no more: home again
    w.units = [u for u in w.units if u.get("side") != "teal"]
    run(w, st, m, na.UK_FRESH + 2 * na.UK_APART, watch)
    assert a.task == ("home",)


def test_the_uks_air_far_from_norway_is_not_followed(monkeypatch, m):
    w, st, a = keyed(monkeypatch, m)
    watch = Watch(w)
    seen = len(w.orders)
    uk_fleet(w, city(m, "paris"))
    run(w, st, m, 3, watch)
    uk_flies(w, 3.0)
    run(w, st, m, 8, watch)
    assert a.task == ("home",) and a.uk is None and len(w.orders) == seen


# ------------------------------------------------------------ the fight
def test_a_fight_is_left_when_the_trade_is_not_ours(monkeypatch, m):
    """Eight of his fighters by our four: after fleets.TRADE_LOOKS looks
    the fleet steps back, by a plain move, away from him."""
    w, st, a = keyed(monkeypatch, m)
    here = (na.HOME[0] + 1.0, na.HOME[1] + 1.0)
    his(w, "fighter", (here[0] + 2.0, here[1] + 1.0), 8)
    seen = len(w.orders)
    run(w, st, m, 25)
    assert a.backs >= 1
    backs = [o for o in w.orders[seen:] if o[0] == "move"]
    assert backs and not [o for o in w.orders[seen:] if o[0] == "attack"]
    assert any("the trade is against us" in l for l in w.lines)


def test_a_fight_is_taken_when_the_trade_is_ours(monkeypatch, m):
    """One of his fighters by our four: they attack where he is."""
    w, st, a = keyed(monkeypatch, m)
    here = (na.HOME[0] + 1.0, na.HOME[1] + 1.0)
    his(w, "fighter", (here[0] + 3.0, here[1] + 1.0), 1)
    seen = len(w.orders)
    run(w, st, m, 20)
    attacks = [o for o in w.orders[seen:] if o[0] == "attack"]
    assert attacks and a.fights == 1 and not a.backs
    assert na.apart(attacks[0][2], (here[0] + 3.0, here[1] + 1.0)) <= 3
    assert any("the trade is ours" in l for l in w.lines)


def test_the_trade_counts_the_fighters_as_what_they_are():
    q, said = fleets.air_trade(4, {"messerschmitt": 2}, na.FOCUS, 0.0, na.KIND, "fighters")
    assert q >= fleets.TRADE_TAKE
    q, said = fleets.air_trade(4, {"messerschmitt": 8}, na.FOCUS, 0.0, na.KIND, "fighters")
    assert q < fleets.TRADE_KEEP
    # his men are counted from a look, and only those who shoot upward
    zone = types.SimpleNamespace(men=10, tanks=1, ships=[1], fighters=2)
    assert na.zone_theirs(zone, [], None, (0, 0)) == {
        "messerschmitt": 2, "battlecruiser": 1, "dragoon": 1,
        "marine": int(round(10 * fleets.MEN_SHOOT_AIR))}


def test_lost_fighters_are_counted_and_an_empty_key_is_known(monkeypatch, m):
    w, st, a = keyed(monkeypatch, m)
    w.units[0]["inside"] = True                     # (one is shot down)
    run(w, st, m, 20)
    assert a.count == 3 and a.lost == 1
    for i in w.groups[a.key]:
        w.units[i]["inside"] = True
    run(w, st, m, 60)
    assert a.count == 0 and a.lost == 4


# ------------------------------------------------------------ the chat
class Ears:
    def __init__(self):
        self.said = []

    def lines(self, clock):
        out, self.said = self.said, []
        return out

    def orders(self, clock):
        return []

    def trouble(self):
        return None


def told(w, st):
    out = []
    while st.answers:
        out.append(norway.answer_line(st, st.answers.pop(0)))
    assert all(len(l) <= norway.CHAT_LONGEST for l in out)
    return out


def test_an_ally_calls_the_fighters_to_a_city_and_back(monkeypatch, m):
    """"Players should be also to call air support for it similar to
    russia": "@N air <city>" brings them, "@N air back" ends it, and
    each word is confirmed in one line."""
    w, st, a = keyed(monkeypatch, m)
    st.ears = Ears()
    st.ears.said = [(w.t, "teal", "ally: @N air prague")]
    norway.heard(w, m, st)
    assert a.call is not None and a.call["name"] == "Prague"
    assert told(w, st) == ["Norway: 4 fighters to Prague."]
    run(w, st, m, 8)
    assert a.task == ("call", "Prague")
    assert w.orders[-1][0] == "attack" and na.apart(w.orders[-1][2], city(m, "prague")) <= 4
    w.sleep(norway.SAME_LINE + 1)
    st.ears.said = [(w.t, "teal", "ally: @N air back")]
    norway.heard(w, m, st)
    assert a.call is None and told(w, st) == ["Norway: my fighters fly home."]
    run(w, st, m, 3)
    assert a.task == ("home",) and w.orders[-1][0] == "move"


def test_a_call_waits_short_of_a_place_it_cannot_take(monkeypatch, m):
    """The place called to is looked at while the fleet is on its way:
    ten of his fighters there, and ours wait short of it; the ally is
    told so, once."""
    w, st, a = keyed(monkeypatch, m)
    place = (100.0, 30.0)                           # (open sea: no building's circle)
    his(w, "fighter", place, 10)
    a.call = {"at": place, "name": "your ping", "since": w.t}
    run(w, st, m, 6)
    assert a.short and na.SHORT - 3 <= na.apart(w.orders[-1][2], place) <= na.SHORT + 3
    assert told(w, st) == ["Norway: my fighters wait short of your ping: too many there."]
    run(w, st, m, 40)                               # (looked at again and again)
    assert not st.answers and a.short and not a.backs
    w.units = [u for u in w.units if u.get("side") != "his"]
    run(w, st, m, 25)                               # he is gone: on to the place
    assert not a.short and na.apart(w.orders[-1][2], place) <= 3
    st.ears = Ears()
    st.ears.said = [(w.t, "brown", "ally: @N bring air to kiel")]
    norway.heard(w, m, st)
    assert a.call["name"] == "Kiel" and told(w, st) == ["Norway: 4 fighters to Kiel."]


def test_other_words_stay_what_they_were(monkeypatch, m):
    """A word for the Dropships is not a word for the fighters, an enemy's
    line is no order, and an unknown city is asked back."""
    w, st, a = keyed(monkeypatch, m)
    st.ears = Ears()
    st.ears.said = [(w.t, "teal", "ally: @N drop paris")]
    norway.heard(w, m, st)
    assert st.go is not None and a.call is None and a.ping is None
    st.answers = []
    st.ears.said = [(w.t, "red", "foe: @N air paris")]
    norway.heard(w, m, st)
    assert a.call is None and not st.answers
    st.ears.said = [(w.t, "teal", "ally: @N air atlantis")]
    norway.heard(w, m, st)
    assert a.call is None
    assert told(w, st) == ["Norway: air where? I do not know that city."]


def test_an_ally_calls_the_fighters_by_a_ping(monkeypatch, m):
    """"@N bring air", as "@R bring air": the map is pinged, and the
    ping is where the fighters go; no ping seen, the ally is told."""
    w, st, a = keyed(monkeypatch, m)
    spot = [None]
    monkeypatch.setattr(fleets, "yellow_on_minimap", lambda pic: set())
    monkeypatch.setattr(fleets, "find_ping", lambda pic, base, with_kind=False:
                        (spot[0], "square") if spot[0] else None)
    st.ears = Ears()
    st.ears.said = [(w.t, "teal", "ally: @N bring air")]
    norway.heard(w, m, st)
    assert a.ping is not None and told(w, st) == ["Norway: ping the map for my fighters."]
    run(w, st, m, 2)
    assert a.task == ("home",)
    spot[0] = (100.0 * T, 30.0 * T)
    run(w, st, m, 6)
    assert a.ping is None and a.task[0] == "call" and a.call["at"] == (100.0, 30.0)
    lines = told(w, st)
    assert len(lines) == 1 and lines[0].startswith("Norway: 4 fighters to ")
    assert na.apart(w.orders[-1][2], (100.0, 30.0)) <= 3
    # and one that never comes
    w.sleep(norway.SAME_LINE + 1)
    spot[0] = None
    st.ears.said = [(w.t, "teal", "ally: @N air back")]
    norway.heard(w, m, st)
    told(w, st)
    w.sleep(norway.SAME_LINE + 1)
    st.ears.said = [(w.t, "teal", "ally: @N bring air")]
    norway.heard(w, m, st)
    told(w, st)
    run(w, st, m, na.PING_WAIT + 4)
    assert a.ping is None and a.call is None
    assert told(w, st) == ["Norway: I cannot find your ping."]


def test_the_escort_comes_before_a_call_and_a_call_before_the_uk(monkeypatch, m):
    """The tasks in TASKS' order (a proposal)."""
    w, st, a = keyed(monkeypatch, m)
    a.uk = ((100.0, 30.0), w.t, 6)
    assert na.choose(w, st, a, w.t) == ("support",)
    a.call = {"at": city(m, "prague"), "name": "Prague", "since": w.t}
    assert na.choose(w, st, a, w.t) == ("call", "Prague")
    st.cycle, st.drops, st.drop_at = "out", 2, city(m, "madrid")
    assert na.choose(w, st, a, w.t) == ("escort", 2)
    st.answers.append(("air", "to", "Prague"))
    assert told(w, st) == ["Norway: Prague heard. My fighters escort a drop first."]
    st.cycle = "home"
    a.call = None
    assert na.choose(w, st, a, w.t + na.UK_FRESH + 1) == ("home",)


def test_no_turn_of_the_job_was_long():
    """Every turn the tests above gave the job took less than the
    chooser's turn (the hands go back to the Dropships)."""
    assert 0.0 < longest[0] <= job_rules.TURN
