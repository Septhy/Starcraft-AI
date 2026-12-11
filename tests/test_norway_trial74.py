"""Trial 74 (docs/norway-notes.md): the drop at Russia's front.

What happened: on "gone east" the seven loaded Dropships left 25 s after
the word and unloaded by a bunker of Russia's (the ten of Russia's
pixels nearest Berlin, on a minimap where its buildings are brown as its
men are), while its army was still 60 tiles east; the fight began 30 s
later, 20 tiles south-west of the men. Two more drops came down where
Russia's men had been when the Dropships left. The men of all three
stood where they were put until the game ended.

The owner, 11 December 2026: the drop comes down "in front of Russia's
men", where its army is attacking; under his Battlecruisers only where
there are "a lot" of them "with no supporting ground units"; and once
the Dropships are sent home, the men attack-move toward the enemy.

Three real pictures (the minimap alone, cut from the trial's frames: no
chat, no names, no kills list) and the simulated game whose screen
answers late (tests/test_norway.py).
"""
from bot import norway, trial
from eyes import live
from tests.test_norway import (HIS_BY_WARSAW, Allies, cycle_world, flying_drop, on_screen,
                               put, steps)

BERLIN = "Berlin 1000"
FRONT = [(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)]


def px(tiles):
    return {live.to_drawn(x * 32, y * 32) for x, y in tiles}


def far(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


# ------------------------------------------------------- the real pictures
class Minimap(live.Watch):
    """The eyes on a picture of the minimap alone (no first picture of
    the game: Russia and his are read by their colours)."""

    def __init__(self):
        pass


def minimap(name):
    return on_screen(f"minimap_trial74_{name}.png",
                     (live.DRAWN["left"] - 4, live.DRAWN["top"] - 4))


def test_russia_s_bunker_is_not_its_army_and_no_front_is_no_drop_point():
    """Trial 74 at 10:39, when the Dropships left for "gone east": Russia's
    bunker at tile (134, 69) shows brown on the minimap, the bot unloaded
    beside it, and Russia's army was a brown mass 60 tiles east of Berlin
    with none of his near. The buildings the map gives Russia are not
    its army, and its army is not meeting his: no front."""
    m, watch, pic = trial.load_map(), Minimap(), minimap("word")
    bunker = next(b for b in m["slots"]["5"]["buildings"]
                  if b["type"] == "Bunker" and abs(b["x"] / 32 - 134) < 1.5
                  and abs(b["y"] / 32 - 69) < 1.5)
    at = (bunker["x"] / 32, bunker["y"] / 32)
    brown = [tuple(v / 32 for v in live.from_drawn(*p)) for p in watch.russia(pic)]
    assert sum(far(p, at) <= 2 for p in brown) >= 4          # brown on the minimap,
    army = norway.russia_army(watch, pic, m)
    assert not any(far(p, at) <= 1.0 for p in army)          # and no army
    assert sum(1 for p in army if p[0] > 150) > 300          # its army: far to the east
    assert norway.front_at(watch, pic, m, BERLIN) == (None, None, 0)
    berlin = trial.place(m, BERLIN)
    assert norway.drop_point(watch, pic, m, BERLIN) == ((berlin["x"] / 32, berlin["y"] / 32), 0)


def test_the_drop_point_is_in_front_of_russia_s_men_where_they_meet_his():
    """Trial 74 at 11:08: Russia's army met his by Konigsberg, 20 tiles
    east of Berlin (the bot's men stood 20 tiles north-east of there, by
    the bunker). And at 12:43, the ally's order for Berlin: a small party
    of Russia's stood five tiles from his at Berlin's eastern edge; the
    bot unloaded two tiles behind it. The drop point is on land, between
    Russia's foremost men and his."""
    m, watch = trial.load_map(), Minimap()
    for name, (x0, x1, y0, y1) in (("front", (115, 122, 84, 90)), ("order", (101, 106, 83, 88))):
        pic = minimap(name)
        front, met, seen = norway.front_at(watch, pic, m, BERLIN)
        point, n = norway.drop_point(watch, pic, m, BERLIN)
        assert n == seen >= norway.FRONT_MEN
        assert x0 <= point[0] <= x1 and y0 <= point[1] <= y1, (name, point)
        assert norway.on_land(*point)
        # in front of Russia's men: nearer his than they are, and not
        # past the middle between the two
        assert far(point, met) < far(front, met)
        assert far(point, front) <= min(norway.FRONT_AHEAD, far(front, met) / 2) + 0.01


def test_the_men_put_down_are_seen_and_boxed_where_they_stand():
    """Trial 74 at 13:18, the fourth drop's landing: the Dropship putting
    its men down (three out so far) and, ten tiles east, the eight men of
    the drop before, who had stood there for a minute. The game view
    from 760, 150 (no chat, no names, no kills list). Our men are seen in
    both places, and a box is drawn round each body and nowhere else."""
    pic = on_screen("ashore_trial74.jpg", (760, 150))
    men = live.men_seen(pic)
    west = [p for p in men if p[0] < 1100]
    east = [p for p in men if p[0] > 1400]
    assert len(east) >= 6 and len(west) >= 3 and len(west) + len(east) == len(men)
    boxes = norway.boxes_for(men)
    assert len(boxes) == 2
    for body, box in ((west, min(boxes)), (east, max(boxes))):
        assert all(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in body)
    assert min(boxes)[2] < 1100 < 1400 < max(boxes)[0]       # no box over the empty ground


# ---------------------------------------------------- where the drop goes
def test_buildings_thin_lines_and_what_stands_alone_are_not_russia_s_front():
    """Russia's army is its brown on the minimap less the buildings the
    map gives it, in blocks only, and its front only where that stands by
    his: a mass far from his, a start bunker beside his, and a line a
    pixel thin along his patch (a blurred picture's edge) are none."""
    m = trial.load_map()
    bunker = next(b for b in m["slots"]["5"]["buildings"] if b["type"] == "Bunker"
                  and abs(b["x"] / 32 - 134) < 1.5 and abs(b["y"] / 32 - 69) < 1.5)
    c, r = live.to_drawn(bunker["x"], bunker["y"])
    watch = Allies([], [(130 + 0.7 * (i % 3), 69 + 0.7 * (i // 3)) for i in range(9)])
    watch.px = {(c + i, r + j) for i in (-1, 0, 1) for j in (-1, 0, 1)}   # the bunker, his by it
    assert norway.russia_army(watch, "pic", m) == []
    assert norway.front_at(watch, "pic", m, BERLIN)[2] == 0
    line = {(live.to_drawn(126 * 32, 90 * 32)[0], live.to_drawn(126 * 32, 90 * 32)[1] + k)
            for k in range(14)}
    watch = Allies([], HIS_BY_WARSAW)
    watch.px = set(line)
    assert norway.russia_army(watch, "pic", m) == []
    # its army in a block, but none of his within FRONT_MEET tiles of it
    watch = Allies(FRONT, [(118 + 0.7 * (i % 3), 90 + 0.7 * (i // 3)) for i in range(9)])
    assert len(norway.russia_army(watch, "pic", m)) >= norway.FRONT_MEN
    assert norway.front_at(watch, "pic", m, BERLIN)[2] == 0
    # his come within reach: the front, Russia's foremost men and his
    watch = Allies(FRONT, HIS_BY_WARSAW)
    front, met, seen = norway.front_at(watch, "pic", m, BERLIN)
    assert seen >= norway.FRONT_MEN and 129.5 <= front[0] <= 132 and 125 <= met[0] <= 127
    (x, y), n = norway.drop_point(watch, "pic", m, BERLIN)
    assert n == seen and abs(front[0] - x - norway.FRONT_AHEAD) < 0.3 and abs(y - front[1]) < 1
    # the two lines three tiles apart: halfway between them, not among his
    # (just west of Warsaw's beacon, which is no unit of his)
    close = Allies(FRONT, [(126.9 + 0.7 * (i % 2), 90 + 0.7 * (i // 2)) for i in range(8)])
    front, met, _ = norway.front_at(close, "pic", m, BERLIN)
    (x, y), _ = norway.drop_point(close, "pic", m, BERLIN)
    assert far((x, y), front) <= far(front, met) / 2 + 0.01 < norway.FRONT_AHEAD


def test_an_order_with_no_front_near_goes_on_the_city_and_russia_s_word_lapses(monkeypatch):
    """An ally's order names its city: with Russia's army not meeting his
    near it the drop goes on the city, at once. Russia's word is for its
    front: it waits for one, the work at home going on, and lapses with
    a line in the log if none comes in GO_STALE seconds."""
    m = trial.load_map()
    berlin = trial.place(m, BERLIN)
    w, st = cycle_world(monkeypatch)
    st.go = (BERLIN, w.t, "order")
    norway.cycle_step(w, Allies(FRONT), m, st, "pic")
    what, who, (x, y) = [o for o in w.orders if o[0] == "unload"][-1]
    assert abs(x - berlin["x"] / 32) <= 2.5 and abs(y - berlin["y"] / 32) <= 2.5
    assert any("Russia's army not seen meeting his near: on the city" in l for l in w.lines)
    assert not st.drop_front and not st.at_front
    w, st = cycle_world(monkeypatch)
    st.go = (BERLIN, w.t - norway.GO_DELAY, "gone east")
    tried = 0
    while st.go is not None:
        before = st.go_tried
        norway.cycle_step(w, Allies(FRONT), m, st, "pic")
        tried += st.go_tried != before
        assert not norway.go_ready(w, st) or st.go is None     # (the work at home goes on)
        w.sleep(1.0)
    assert not w.orders and st.cycle == "home"
    assert tried >= (norway.GO_STALE - norway.GO_DELAY) / norway.FRONT_RETRY - 2   # looked for every few seconds
    assert sum("waits: Russia's army is not seen meeting his" in l for l in w.lines) == 1
    assert sum("lapses: Russia's army was not seen meeting his" in l for l in w.lines) == 1


def test_a_drop_at_russia_s_front_is_not_moved_back_for_his_ground_troops(monkeypatch):
    """The zone's rule moved a drop with twenty of his men and tanks under
    it six tiles back, away from the city: from Russia's front that is
    behind Russia's men (the owner, 11 December 2026: "in front of
    Russia's men"). At the front the drop stays; whether the landing is
    taken is still the trade's to say. A drop on a city is moved back as
    before."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    allies = Allies(FRONT, HIS_BY_WARSAW)
    point, _ = norway.drop_point(allies, "pic", m, BERLIN)
    put(w, m, "his", point, norway.DROP_GROUND)
    put(w, m, "brown", point, 30)
    st.go = (BERLIN, w.t - norway.GO_DELAY, "gone east")
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.drop_at == point and st.at_front and st.drop_front
    line = next(l for l in w.lines if "fly to unload" in l)
    assert f"{norway.DROP_GROUND} of his men" in line and "tiles back" not in line
    # (the rule itself, on the same look: a drop not at the front moves)
    st.at_front = False
    moved, said = norway.judge_drop(w, m, st, point, BERLIN)
    assert far(moved, point) > norway.DROP_SHIFT - 1 and "too many under it" in said


def test_under_his_battlecruisers_only_when_many_and_no_ground_units_with_them(monkeypatch):
    """The owner, 11 December 2026: "if norway sees that there a lot of
    Red Battlecruisers but with no supporting ground units then it should
    drop just underneath red's Battlecruiser fleet (only if the
    opportunity provides itself)". DROP_FLEET of them with no more than
    DROP_FLEET_GROUND of his men and tanks: under the middle of the
    ships seen. Fewer ships, or ground units with them: not moved. At
    Oslo any one of his Battleships, as before."""
    m = trial.load_map()
    point = (133.0, 91.0)

    def judged(ships, men, word="order"):
        w, st = cycle_world(monkeypatch)
        st.go = (BERLIN, 0.0, word)
        for i in range(ships):
            w.units.append(dict(kind="battlecruiser", x=point[0] + 2 + i, y=point[1] - 2,
                                busy=0.0, inside=False, side="his"))
        put(w, m, "his", point, men)
        return norway.judge_drop(w, m, st, point, BERLIN)
    n = norway.DROP_FLEET
    p, said = judged(n, 0)
    assert abs(p[0] - (point[0] + 2 + (n - 1) / 2)) <= 0.2 and abs(p[1] - (point[1] - 2)) <= 0.2
    assert said.endswith(f"under his {n} Battlecruisers, no ground units with them")
    assert judged(n, norway.DROP_FLEET_GROUND)[0] != point       # (one or two misread)
    assert judged(n - 1, 0)[0] == point                           # not "a lot"
    assert judged(n, norway.DROP_FLEET_GROUND + 1)[0] == point    # ground units with them
    p, said = judged(1, 6, word="oslo")
    assert p != point and said.endswith(": under a Battlecruiser")


def test_what_of_russia_s_stands_by_his_for_long_is_not_its_attack(monkeypatch):
    """At the start of a game Russia's men by its border bunkers stand
    within sight of his, and nobody attacks (the first picture of trial
    69: 18 such pixels by the bunker at 134, 69, the very place trial
    74's drop went to). What is brown in most of the looks kept of the
    last ARMY_STILL seconds stands: no army, no front. An army that has
    just come is one, beside those who stand."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    guard = [(136 + 0.7 * (i % 4), 74 + 0.7 * (i // 4)) for i in range(16)]
    his = [(130 + 0.7 * (i % 3), 76 + 0.7 * (i // 3)) for i in range(9)]
    allies = Allies(guard, his)
    assert norway.drop_point(allies, "pic", m, BERLIN)[1] > 0    # (one look cannot tell)
    st.go = (BERLIN, w.t + 1000, "gone east")           # (a word not yet to be obeyed)
    for _ in range(norway.ARMY_STILL_LOOKS):
        norway.cycle_step(w, allies, m, st, "pic")      # the looks kept, a turn at a time
        w.sleep(norway.ARMY_LOOK_EVERY + 0.1)
    still = norway.russia_still(st, w.t)
    assert still == allies.px
    assert norway.drop_point(allies, "pic", m, BERLIN, still)[1] == 0
    st.go = (BERLIN, w.t - norway.GO_DELAY, "gone east")
    norway.cycle_step(w, allies, m, st, "pic")
    assert not w.orders and st.cycle == "home"          # the word waits
    allies.px |= px(FRONT)                              # its army arrives by Warsaw,
    allies.foe |= px(HIS_BY_WARSAW)                     # and meets his there
    w.sleep(norway.GO_RETRY)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and 127 <= st.drop_at[0] <= 130 and 89 <= st.drop_at[1] <= 93
    # a look that shows none of Russia's (a black picture) is not kept
    n = len(st.russia_seen)
    w.sleep(norway.ARMY_LOOK_EVERY + 0.1)
    norway.russia_noted(st, Allies([]), "pic", w.t)
    assert len(st.russia_seen) <= n


# ------------------------------------------------------ how it is flown
def moved_front(allies, by):
    """Russia's men and his on the minimap, moved `by` tiles (west is
    toward Berlin)."""
    allies.px = px([(x + by[0], y + by[1]) for x, y in FRONT])
    allies.foe = px([(x + by[0], y + by[1]) for x, y in HIS_BY_WARSAW])


def test_a_drop_follows_russia_s_front_while_it_flies(monkeypatch):
    """Trial 74: the fight moved 14 tiles toward Berlin in the 20 s the
    third drop's flight took, and the men came down behind Russia's.
    While the Dropships fly, the front is looked for on the minimap every
    FRONT_LOOK_EVERY seconds; moved FRONT_MOVED tiles or more, they are
    aimed again, and the flight is reckoned from where they are. A front
    that shifts less changes nothing, nor does a look that finds none."""
    m, w, st, allies = flying_drop(monkeypatch)
    first, sent = st.drop_at, len([o for o in w.orders if o[0] == "unload"])
    unloads = lambda: [o for o in w.orders if o[0] == "unload"]

    def look():
        w.sleep(norway.FRONT_LOOK_EVERY + 0.1)
        return norway.follow_front(w, allies, m, st, "pic")
    moved_front(allies, (-9.0, 1.0))
    assert not norway.follow_front(w, allies, m, st, "pic")     # (looked for a moment ago)
    moved_front(allies, (-2.0, 0.0))                    # shifted a little
    assert not look() and st.drop_at == first and len(unloads()) == sent
    allies.px, held = set(), allies.px                  # a look that finds no front
    assert not look() and st.drop_at == first and len(unloads()) == sent
    moved_front(allies, (-9.0, 1.0))                    # the fight has gone on west
    arrive, here = st.drop_arrive, norway.where_flying(st, w.t + norway.FRONT_LOOK_EVERY + 0.1)
    assert look()
    what, who, (x, y) = unloads()[-1]
    assert len(unloads()) == sent + 1 and set(who) == {0, 1, 2}  # the flight, on its key
    assert abs(st.drop_at[0] - (first[0] - 9.0)) <= 1.0 and abs(st.drop_at[1] - first[1] - 1) <= 1.0
    assert abs(x - st.drop_at[0]) <= 2.0 and abs(y - st.drop_at[1]) <= 2.0   # (the minimap's cell)
    # the flight reckoned from where they were when aimed again
    assert st.cycle == "out" and far(st.drop_from, here) < 3.0
    assert abs(st.drop_arrive - st.drop_sent_at - far(st.drop_at, st.drop_from)
               / norway.DROP_SPEED) < 0.01 and st.drop_arrive != arrive
    assert st.cycle_at == st.drop_arrive + norway.UNLOAD_TIME
    line = next(l for l in w.lines if "Russia's front has moved" in l)
    assert "the Dropships are aimed there" in line and "9 tiles" in line
    # the drop's turn of the main loop looks for it (one call a turn)
    m, w, st, allies = flying_drop(monkeypatch)
    moved_front(allies, (-9.0, 1.0))
    w.sleep(norway.FRONT_LOOK_EVERY + 0.1)
    st.zone_looked = w.t                                # (no look at the zone this turn)
    norway.drop_reflex_step(w, allies, m, st, "pic")
    assert any("Russia's front has moved" in l for l in w.lines)
    # while they wait for an opening the drop point moves, with no order
    m, w, st, allies = flying_drop(monkeypatch)
    sent = len([o for o in w.orders if o[0] == "unload"])
    st.cycle, st.hold_at, st.hold_from, st.hold_since = "hold", (140.0, 80.0), st.drop_from, w.t
    moved_front(allies, (-9.0, 1.0))
    w.sleep(norway.FRONT_LOOK_EVERY + 0.1)
    assert not norway.follow_front(w, allies, m, st, "pic")
    assert abs(st.drop_at[0] - (first[0] - 9.0)) <= 1.0 and st.cycle == "hold"
    assert len([o for o in w.orders if o[0] == "unload"]) == sent


def test_a_drop_about_to_land_and_one_aimed_under_his_fleet_do_not_follow(monkeypatch):
    """No new aim in the last FRONT_AIM_LAST seconds before they are over
    the drop point (an order given there cuts the unload short), and none
    for a drop the zone's rule aimed elsewhere."""
    m, w, st, allies = flying_drop(monkeypatch)
    first, sent = st.drop_at, len([o for o in w.orders if o[0] == "unload"])
    moved_front(allies, (-9.0, 0.0))
    w.sleep(st.drop_arrive - w.t - norway.FRONT_AIM_LAST + 0.1)
    st.zone_looked = w.t                                # (no look at the zone this turn)
    norway.drop_reflex_step(w, allies, m, st, "pic")
    assert st.drop_at == first and len([o for o in w.orders if o[0] == "unload"]) == sent
    m, w, st, allies = flying_drop(monkeypatch)
    st.drop_front = False                               # (as launch leaves it when ruled)
    first = st.drop_at
    moved_front(allies, (-9.0, 0.0))
    steps(w, allies, m, st, 3)
    assert st.drop_at == first and not any("front has moved" in l for l in w.lines)


# ------------------------------------------ whether it unloaded; the men after
def test_dropships_left_at_home_found_full_are_not_a_drop_that_did_not_unload(monkeypatch):
    """Trial 74: seven Dropships flew and put their men down; the three
    left at the field had had 14 men sent aboard just before. Two of
    those were found full once the others were home, that was taken for
    a drop that had not unloaded, and one more Dropship was sent "again".
    Now more must be found full than stayed at home."""
    m = trial.load_map()
    for stayed, again in ((3, False), (0, True)):
        w, st = cycle_world(monkeypatch)
        st.last_go = (BERLIN, w.t - 60, "gone east")
        st.home_at, st.came_full, st.drop_stayed = w.t - 10, norway.CAME_FULL, stayed
        norway.cycle_step(w, Allies(FRONT, HIS_BY_WARSAW), m, st, "pic")
        assert any("came home still loaded" in l for l in w.lines) == again
        assert (st.cycle == "out") == again


def test_the_men_put_down_attack_on_toward_the_enemy_when_the_dropships_go_home(monkeypatch):
    """The owner, 11 December 2026: "When norway drops its units and the
    order for dropships to return home has been sent, it needs to order
    attack move its dropped army in the general direction towards the
    enemy." The men are on no key: the landing is looked at, our men are
    boxed where they are seen, and those who fight on foot attack-move
    toward the city the drop was for; the Dropships are not among them."""
    m = trial.load_map()
    berlin = trial.place(m, BERLIN)
    w, st = cycle_world(monkeypatch)
    allies = Allies(FRONT, HIS_BY_WARSAW)
    st.go = (BERLIN, w.t - norway.GO_DELAY, "gone east")
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and not any(u["inside"] for u in w.units)
    assert not [o for o in w.orders if o[0] == "attack"]
    w.sleep(st.cycle_at - w.t + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "back"
    home = next(i for i, o in enumerate(w.orders) if o[0] == "move")
    attacks = [(i, o) for i, o in enumerate(w.orders) if o[0] == "attack"]
    assert attacks and all(i > home for i, _ in attacks)        # after the order home
    sent = set()
    for _, (_, who, (x, y)) in attacks:
        assert all(w.units[i]["kind"] == "marine" for i in who)
        assert abs(x - berlin["x"] / 32) <= 1.5 and abs(y - berlin["y"] / 32) <= 1.5
        sent |= set(who)
    assert sent == set(range(3, 19))                             # every man put down
    assert any("sent on, attacking, toward 100, 89" in l for l in w.lines)
    # (a box came back full: a crowd hides men, so one more look a little
    # later; nobody of ours is seen there then, and that is the end of it)
    assert st.ashore is not None
    n = len(w.orders)
    w.sleep(norway.ASHORE_AGAIN + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.ashore is None and len(w.orders) == n
    assert any("0 of ours seen there, 0 sent on" in l for l in w.lines)


def test_men_put_down_on_the_city_go_for_the_nearest_of_his_or_stay(monkeypatch):
    """A drop on the city itself has nowhere to walk to: its men go for
    the nearest of his units or buildings the minimap shows within
    ASHORE_REACH tiles; with none there they stay, and the log says so.
    Men not seen at the landing yet are looked for once more."""
    m = trial.load_map()
    berlin = trial.place(m, BERLIN)
    city = (berlin["x"] / 32, berlin["y"] / 32)
    his = [(city[0] - 9 + 0.7 * (i % 3), city[1] + 0.7 * (i // 3)) for i in range(9)]
    for foes, goes in ((his, True), ([], False)):
        w, st = cycle_world(monkeypatch)
        allies = Allies([], foes)
        st.go = (BERLIN, w.t, "order")
        norway.cycle_step(w, allies, m, st, "pic")
        assert st.cycle == "out" and far(st.drop_at, city) < 1
        w.sleep(st.cycle_at - w.t + 0.1)
        norway.cycle_step(w, allies, m, st, "pic")
        attacks = [o for o in w.orders if o[0] == "attack"]
        assert bool(attacks) == goes
        if goes:
            assert all(abs(x - (city[0] - 8.5)) <= 2 and abs(y - city[1]) <= 2
                       for _, _, (x, y) in attacks)
        else:
            assert any("stay there" in l for l in w.lines) and st.ashore is None
    # none of ours seen at the landing yet: one more look, a little later
    w, st = cycle_world(monkeypatch)
    allies = Allies(FRONT, HIS_BY_WARSAW)
    st.go = (BERLIN, w.t - norway.GO_DELAY, "gone east")
    norway.cycle_step(w, allies, m, st, "pic")
    for u in w.units[3:19]:
        u["inside"] = True                              # (still coming down)
    w.sleep(st.cycle_at - w.t + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert not [o for o in w.orders if o[0] == "attack"] and st.ashore is not None
    for u in w.units[3:19]:
        u["inside"] = False
    w.sleep(norway.ASHORE_AGAIN + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert {i for o in w.orders if o[0] == "attack" for i in o[1]} == set(range(3, 19))
    assert st.ashore is None
