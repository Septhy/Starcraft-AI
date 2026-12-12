"""The fleet keys: only Scouts on them, found by their gold."""
import pytest
import os

from PIL import Image

from bot import trial
from eyes import live
from tests.test_trial import StubIO, blob
import math
import types

DATA = os.path.join(os.path.dirname(__file__), "data")


def panel(name):
    s = Image.new("RGB", (1920, 1080))
    s.paste(Image.open(os.path.join(DATA, name)).convert("RGB"), (600, 880))
    return s


def test_the_pictures_of_a_few_units_are_found_where_the_game_puts_them():
    # two stand one above the other; three are two and one; seven are
    # four and three
    assert live.frame_box(1, 2)[:2] == (live.SLOT_ORIGIN[0],
                                        live.SLOT_ORIGIN[1] + live.SLOT_STEP[1])
    assert live.frame_box(2, 3)[:2] == (live.SLOT_ORIGIN[0],
                                        live.SLOT_ORIGIN[1] + live.SLOT_STEP[1])
    assert live.frame_box(4, 7)[:2] == (live.SLOT_ORIGIN[0],
                                        live.SLOT_ORIGIN[1] + live.SLOT_STEP[1])
    assert live.frame_box(6, 12)[:2] == (live.SLOT_ORIGIN[0],
                                         live.SLOT_ORIGIN[1] + live.SLOT_STEP[1])


def test_new_scouts_are_taken_and_anything_else_refused():
    """Trials 24 and 25: real Scouts were refused (the check looked at
    the wrong places, and compared colours, which change with health)."""
    st, io = trial.State(), StubIO()
    learnt = panel("panel_scouts2.png")
    st.scout_frame = trial._crop(learnt, trial._frame_box(0, 2))
    for name, n, ok in [("panel_scouts2.png", 2, True),
                        ("panel_scouts3.png", 3, True),
                        ("panel_mixed4.png", 4, False),     # with a tank
                        ("panel_marines7.png", 7, False)]:
        io.shot = lambda label, keep=True, name=name: panel(name)
        assert trial.picked_are_scouts(io, st, n) == ok, name


def test_one_unit_nearer_the_battlecruiser_is_refused():
    st, io = trial.State(), StubIO()
    import numpy as np
    scout = np.zeros((170, 540, 3), dtype=int)
    scout[20:120, 20:120] = (40, 220, 40)
    ship = np.zeros((170, 540, 3), dtype=int)
    ship[20:150, 20:200] = (40, 220, 40)
    st.scout_one, st.ship_one = scout, ship

    def shows(a):
        s = Image.new("RGB", (1920, 1080))
        s.paste(Image.fromarray(a.astype("uint8")), trial.PANEL_ONE[:2])
        return s
    damaged = scout.copy()
    damaged[20:120, 20:120] = (220, 200, 30)        # yellow: hurt, same shape
    io.shot = lambda label, keep=True: shows(damaged)
    assert trial.picked_are_scouts(io, st, 1)
    io.shot = lambda label, keep=True: shows(ship)
    assert not trial.picked_are_scouts(io, st, 1)


def test_the_scout_learnt_is_far_from_every_battlecruiser():
    m = trial.load_map()
    air = m["slots"][trial.SLOT]["air"]
    scouts = [a for a in air if a["type"] == "Scout"]
    ships = [a for a in air if a["type"] == "Battlecruiser"]
    far, scout = max(trial._apart(scouts, ships), key=lambda d: d[0])
    assert far > 20 * 32                # no Battlecruiser on that screen


def test_new_scouts_are_found_by_their_gold():
    s = Image.new("RGB", (1920, 1080), (40, 50, 30))
    s.paste(Image.open(os.path.join(DATA, "scouts_gold.png")), (940, 80))
    found = trial.gold_on_screen(s, 1070, 180, 300)
    assert len(found) >= 3
    assert all(940 <= x <= 1200 and 80 <= y <= 280 for x, y in found)
    # the grass, the kills list and the buttons over the minimap are not
    assert trial.gold_on_screen(Image.new("RGB", (1920, 1080), (40, 50, 30)),
                                960, 400, 2000) == []


def test_a_scout_is_clicked_on_its_gold_and_checked(monkeypatch):
    s = Image.new("RGB", (1920, 1080), (40, 50, 30))
    s.paste(Image.open(os.path.join(DATA, "scouts_gold.png")), (940, 80))
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: s
    io.card = lambda: None
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (0, 0))
    monkeypatch.setattr(trial.live, "on_screen", lambda x, y, cam: (1070, 180))
    monkeypatch.setattr(trial.live, "units_selected", lambda card: True)
    answers = iter([False, True])       # the first gold is a tank's stripe
    monkeypatch.setattr(trial, "picked_are_scouts",
                        lambda io_, st_, n: next(answers))
    p = trial.click_scout(io, st, 0, 0)
    first, second = io.clicks[0][:2], io.clicks[1][:2]
    assert p == second
    gold = trial.gold_on_screen(s, 1070, 180, trial.SCOUT_LOOK * 32 * live.ZOOM)
    assert [first, second] == [tuple(int(v) for v in g) for g in gold[:2]]


def test_the_fleet_waits_north_east_of_smolensk():
    c, r = trial.fleet_spot()
    assert (round(c / 32), round(r / 32)) == (181, 65)


def test_blood_on_the_ground_is_not_counted_as_enemy():
    """Trials 24, 25: trails of blood counted as dozens of enemy."""
    for name, most in [("blood_trial24.jpg", 4), ("blood_trial25.jpg", 8)]:
        s = Image.new("RGB", (1920, 1080))
        s.paste(Image.open(os.path.join(DATA, name)).convert("RGB"), (0, 40))
        assert trial.enemy_on_screen(s, 960, 400, 2000) <= most, name
    # a real red unit with grey metal round it still counts
    s = Image.new("RGB", (1920, 1080), (40, 60, 30))
    s.paste((150, 150, 150), (900, 380, 960, 440))
    s.paste((230, 20, 20), (915, 395, 945, 425))
    assert trial.enemy_on_screen(s, 930, 410, 200) >= 1


def test_a_building_in_the_air_shows_move_and_one_on_the_ground_lift_off():
    for name, flying in [("card_lifted.png", True), ("card_grounded.png", False)]:
        s = Image.new("RGB", (1920, 1080))
        s.paste(Image.open(os.path.join(DATA, name)), (1560, 760))
        assert live.units_selected(s) == flying, name


def test_a_building_that_does_not_lift_is_not_sent_and_is_tried_again(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    grounded = Image.new("RGB", (1920, 1080))
    grounded.paste(Image.open(os.path.join(DATA, "card_grounded.png")), (1560, 760))
    io.card = lambda: grounded
    io.shot = lambda label, keep=True: grounded
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (4000, 1600))
    monkeypatch.setattr(trial.live, "on_screen", lambda x, y, cam: (900, 400))
    assert not trial.fly_building(io, m, st, "Factory", (165, 49), "Warsaw 200")
    assert (*trial.LIFT_BUTTON, "left") in io.clicks
    assert not any(c[2] == "right" for c in io.clicks)   # not sent anywhere
    assert st.lift_fails[(165, 49)] == 1
    # in the air: sent to the city
    lifted = Image.new("RGB", (1920, 1080))
    lifted.paste(Image.open(os.path.join(DATA, "card_lifted.png")), (1560, 760))
    io.clicks.clear()
    io.card = lambda: lifted if (*trial.LIFT_BUTTON, "left") in io.clicks \
        else grounded
    assert trial.fly_building(io, m, st, "Factory", (165, 49), "Konigsberg 200")
    assert sum(1 for c in io.clicks if c[2] == "right") == 2


def test_with_no_troops_forward_the_fleet_goes_back_to_its_spot():
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    st.battle = trial.Battle("Berlin 1000", 0)
    st.battle.front = None
    trial.fight(io, None, m, st, None)
    park = live.minimap_point(*trial.fleet_spot())
    assert io.keys == ["9"] and (*park, "right") in io.clicks
    assert st.air_home


def test_troops_on_another_front_do_not_count_for_the_next_hit():
    st, io = trial.State(), StubIO()
    st.battle = trial.Battle("Berlin 1000", 0)
    st.planned_target = "Romania 300"
    assert not trial.same_front(st, st.battle, io, 0)
    st.planned_target = "Berlin 1000"
    assert trial.same_front(st, st.battle, io, 0)


def test_scouts_are_taken_out_of_a_box_before_it_is_ordered(monkeypatch):
    """Trial 26: boxes at the mass took the fleet into the hits."""
    st, io = trial.State(), StubIO()
    st.scout_frame = trial._crop(panel("panel_scouts2.png"),
                                 trial._frame_box(0, 2))
    shots = iter([panel("panel_mixed4.png"), panel("panel_marines7.png")])
    counts = iter([4, 2])
    io.shot = lambda label, keep=True: next(shots)
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: next(counts))
    # new units at a factory: the Scouts are taken out (they are keyed)
    assert trial.drop_scouts(io, st, strict=True) == 2
    x0, y0, x1, y1 = trial._frame_box(1, 4)          # the second Scout of four
    assert io.clicks[0] == ((x0 + x1) // 2, (y0 + y1) // 2, "shift")
    # all Scouts: nothing left for the ground
    io2 = StubIO()
    io2.shot = lambda label, keep=True: panel("panel_scouts3.png")
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: 3)
    assert trial.drop_scouts(io2, st) == 0
    # anywhere else they go along with the men (the owner, trials 40 and
    # 44: 98 Shift-clicks in one game to take them out one by one)
    io3 = StubIO()
    io3.shot = lambda label, keep=True: panel("panel_mixed4.png")
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: 4)
    assert trial.drop_scouts(io3, st) == 4 and not io3.clicks


def test_the_scouts_for_the_middle_east_are_kept_in_their_box(monkeypatch):
    """Trial 27: the box round the two scouting Scouts was emptied of
    Scouts as if it were for the ground; no scout went."""
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.scout_frame = trial._crop(panel("panel_scouts2.png"),
                                 trial._frame_box(0, 2))
    io.shot = lambda label, keep=True: panel("panel_scouts2.png")
    io.drag = lambda *box: None
    io.card = lambda: None
    monkeypatch.setattr(trial.live, "units_selected", lambda card: True)
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: 2)
    assert trial.send_scout(io, m, st)
    me = live.minimap_point(*trial.MIDDLE_EAST)
    assert (*me, "right") in io.clicks
    assert not any(c[2] == "shift" for c in io.clicks)   # none taken out
    # a ground box over the same Scouts is emptied
    assert not trial.box_and_check(io, (100, 100, 300, 300), st)


def test_a_balkans_hit_clears_romania_then_goes_on_toward_serbia():
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    trial.send_at(io, m, st, "Romania 300")
    beyond = live.minimap_point(*trial.BALKS_POINT)
    assert io.keys == ["a", "a"]
    assert io.clicks[-1] == (*beyond, "shift")      # queued after Romania
    io2 = StubIO()
    trial.send_at(io2, m, st, "Berlin 1000")
    assert io2.keys == ["a"]


def test_east_is_always_berlin_and_the_balkans_always_romania():
    st = trial.State()
    for name in ("Warsaw 200", "Krakow 200", "Konigsberg 200", "Berlin 1000"):
        assert trial.road_start(st, name) == "Berlin 1000"
    for name in ("Factory 7", "Hungary 200", "Romania 300"):
        assert trial.road_start(st, name) == "Romania 300"


def test_the_keys_version_keys_the_mass_left_to_right_and_moves_it_aside(monkeypatch):
    """The repository owner's way: a dozen at a time from the left of
    the mass onto the next key, each moved aside into a line."""
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    seeds = []
    monkeypatch.setattr(trial, "select_full",
                        lambda io_, st_, seed, pool, cam: seeds.append(seed)
                        or ([seed], 12))
    watch = StubWatch(blob(trial.MASS, 9), set())
    for _ in range(9):
        io.t += trial.KEY_EVERY
        trial.key_step(io, watch, m, st, "Berlin 1000")
    assert [k for k, _ in st.keyed] == list("1234567")   # then full
    assert [c for h, c in io.combos] == list("1234567")
    # from the left: each seed is the leftmost of what was left
    assert seeds[0][0] == min(c for c, r in blob(trial.MASS, 9))
    # moved aside, each to its own place in a line
    spots = {c[:2] for c in io.clicks if c[2] == "right"}
    assert len(spots) == 7


def test_the_keys_version_hit_boxes_the_back_then_the_keys_then_the_rest(monkeypatch):
    m = trial.load_map()
    monkeypatch.setattr(trial, "HIT_STYLE", "keys")
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    st.keyed = [(k, (trial.MASS[0] + 200 * i, trial.MASS[1]))
                for i, k in enumerate("1234567")]
    st.mass_keyed = (io.t - 20, list("1234567"), "Berlin 1000")
    calls = []

    def sweep(*a, **k):
        calls.append(("sweep", k.get("max_boxes")))
        return (3, 60)

    def attack(io_, mapdata, st_, target, keys):
        calls.append(("keys", tuple(keys)))
        return len(keys)
    monkeypatch.setattr(trial, "sweep_mass", sweep)
    monkeypatch.setattr(trial, "keyed_attack", attack)
    monkeypatch.setattr(trial, "push_front", lambda *a, **k: 1 / 0)
    from tests.test_trial import StubWatch
    trial.hit(io, StubWatch(set(), set()), m, st, "Berlin 1000", use_keys=False)
    assert calls[0] == ("sweep", trial.BACK_BOXES)   # the back first
    assert calls[1] == ("keys", tuple("1234567"))    # then every key
    assert calls[2][0] == "sweep" and calls[2][1] is None   # then the rest
    assert st.keyed == [] and st.mass_keyed is None


def test_after_a_hit_new_troops_go_straight_to_it_in_the_keys_version(monkeypatch):
    st, io = trial.State(), StubIO()
    st.battle = trial.Battle("Berlin 1000", io.t - 10)
    assert trial.reinforce_target(io, st) is None    # the usual version
    monkeypatch.setattr(trial, "HIT_STYLE", "keys")
    assert trial.reinforce_target(io, st) == "Berlin 1000"
    io.t += trial.REINFORCE_FOR
    assert trial.reinforce_target(io, st) is None    # a minute on: to the mass


def test_the_mass_is_spread_out_between_rounds_of_marines(monkeypatch):
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    monkeypatch.setattr(trial, "HIT_STYLE", "keys")
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    monkeypatch.setattr(trial, "select_full",
                        lambda io_, st_, seed, pool, cam: ([seed], 12))
    watch = StubWatch(blob(trial.MASS, 16), set())
    # the keys version spreads as it keys, not here
    assert trial.spread_at_mass(io, watch, m, st) == 0
    # the usual version spreads it: 8 tiles apart, 24 tiles across
    monkeypatch.setattr(trial, "HIT_STYLE", "boxes")
    io2 = StubIO()
    io2.shot = lambda label, keep=True: None
    st2 = trial.State()
    assert trial.spread_at_mass(io2, watch, m, st2) == trial.SPREAD_BOXES
    xs = sorted({dx for dx, dy in trial.SPREAD_WIDE})
    assert xs == [-12, -4, 4, 12] and max(xs) - min(xs) == 24
    # all of it still counts as at the mass
    for dx, dy in trial.SPREAD_WIDE:
        p = live.to_drawn(trial.MASS[0] + dx * 32, trial.MASS[1] + dy * 32)
        assert trial.at_mass({(int(p[0]), int(p[1]))})
    # not while a hit is announced
    from bot import team
    st2.team = team.Team(lambda t: None, lambda t: None)
    st2.team.announced = ("east", 999)
    assert trial.spread_at_mass(io2, watch, m, st2) == 0


def test_rel_version_lines_up_by_where_the_mass_is_from_the_target():
    """The repository owner: the mass top right of the target, a line on
    its left; bottom right, on its right; level with it, both sides."""
    mass = trial.MASS
    t = 32
    top_right = (mass[0] - 60 * t, mass[1] + 13 * t)     # like Berlin
    bottom_right = (mass[0] - 40 * t, mass[1] - 30 * t)
    level = (mass[0] - 42 * t, mass[1] + 4 * t)          # like Konigsberg
    assert trial.rel_side(mass, top_right) == "left"
    assert trial.rel_side(mass, bottom_right) == "right"
    assert trial.rel_side(mass, level) == "both"
    left = [trial.rel_spot(k, 7, mass, top_right) for k in range(7)]
    assert all(x == mass[0] - trial.REL_SIDE * t for x, y in left)
    assert len({y for x, y in left}) == 7                 # one up-and-down line
    right = [trial.rel_spot(k, 7, mass, bottom_right) for k in range(7)]
    assert all(x == mass[0] + trial.REL_SIDE * t for x, y in right)
    both = [trial.rel_spot(k, 7, mass, level) for k in range(7)]
    lefts = [p for p in both if p[0] < mass[0]]
    rights = [p for p in both if p[0] > mass[0]]
    assert len(lefts) == 4 and len(rights) == 3          # as equal as seven goes
    assert len({p for p in both}) == 7


def test_rel_version_keys_the_mass_into_its_side_line(monkeypatch):
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    monkeypatch.setattr(trial, "HIT_STYLE", "rel")
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    monkeypatch.setattr(trial, "select_full",
                        lambda io_, st_, seed, pool, cam: ([seed], 12))
    watch = StubWatch(blob(trial.MASS, 9), set())
    for _ in range(3):
        io.t += trial.KEY_EVERY
        trial.key_step(io, watch, m, st, "Berlin 1000")
    # Berlin: the mass is to its top right, so the line is on the left
    assert all(spot[0] < trial.MASS[0] for _, spot in st.keyed)
    assert trial.keys_style()


def test_each_barracks_rallies_to_its_own_spot_by_the_mass():
    """The repository owner: each barracks its own rally point, within
    an area 16 tiles across round the massing place."""
    m = trial.load_map()
    spots = [trial.rally_spot(m, b) for b in trial.barracks_of(m)]
    assert len(set(spots)) == len(spots)            # all different
    for x, y in spots:
        assert abs(x - trial.MASS[0]) <= 8 * 32 and abs(y - trial.MASS[1]) <= 8 * 32
        p = live.to_drawn(x, y)
        assert trial.at_mass({(int(p[0]), int(p[1]))})   # still the mass
    # and training clicks each barracks' own spot
    io = StubIO()
    io.shot = lambda label, keep=True: None
    st = trial.State()
    trial_select = trial.select_barracks
    try:
        trial.select_barracks = lambda io_, b: True
        trial.train_everywhere(io, m, st, check_supply=False)
    finally:
        trial.select_barracks = trial_select
    rallies = {c[:2] for c in io.clicks if c[2] == "right"}
    assert len(rallies) == len(trial.barracks_of(m))


def _apart_tiles(spots):
    return min(max(abs(a[0] - b[0]), abs(a[1] - b[1])) / 32
               for i, a in enumerate(spots) for b in spots[i + 1:])


def test_rally_spots_and_spawn_spots_are_at_least_8_tiles_apart():
    """The repository owner: each barracks' rally spot, and each group
    brought in, its own spot at least 8 tiles from the others."""
    m = trial.load_map()
    rallies = [trial.rally_spot(m, b) for b in trial.barracks_of(m)]
    assert _apart_tiles(rallies) >= 8
    st = trial.State()
    spawns = [trial.spawn_spot(st) for _ in range(len(trial.SPREAD_WIDE))]
    assert len(set(spawns)) == len(spawns) and _apart_tiles(spawns) >= 8
    for x, y in spawns:                              # all still the mass
        p = live.to_drawn(x, y)
        assert trial.at_mass({(int(p[0]), int(p[1]))})


def test_groups_brought_in_go_each_to_its_own_spot():
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    far = (240 * 32, 50 * 32)                        # Siberia
    trial.to_mass(io, m, far, st)
    trial.to_mass(io, m, far, st)
    clicks = [c[:2] for c in io.clicks]
    assert len(set(clicks)) == 2                     # two different spots


def test_the_fleet_is_not_ordered_again_while_the_army_stands_still(monkeypatch):
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    looks = []
    monkeypatch.setattr(trial, "enemy_near_fleet",
                        lambda io_, spot: looks.append(spot) or (0, None))
    w = trial.place(m, "Warsaw 200")
    front = (w["x"], w["y"])
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 6, "ha": None}]
    st.air_keys = ["9"]
    st.battle = trial.Battle("Berlin 1000", io.t - 100)
    st.battle.front = front
    watch = StubWatch(blob(front), set())
    trial.steer_fleet(io, watch, m, st, None)
    assert io.keys.count("9") == 1 and len(looks) == 1
    io.t += trial.AIR_FOLLOW_EVERY                   # nothing has moved
    trial.steer_fleet(io, watch, m, st, None)
    assert io.keys.count("9") == 1 and len(looks) == 1   # no clicks at all
    moved = (front[0] - 6 * 32, front[1])            # the army moves on
    trial.steer_fleet(io, StubWatch(blob(moved), set()), m, st, None)
    assert io.keys.count("9") == 2


def test_the_fleet_goes_once_most_of_the_hit_is_sent(monkeypatch):
    """With the waiting place off (as before trial 45): the fleet is sent
    when the boxes have gone, and is not steered meanwhile."""
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    io.shot = lambda label, keep=True: None
    calls = []
    monkeypatch.setattr(trial, "AIR_STAGED", False)
    monkeypatch.setattr(trial, "sweep_mass",
                        lambda *a, **k: calls.append(("sweep", k.get("steer"))) or (0, 0))
    monkeypatch.setattr(trial, "send_fleet_with_hit",
                        lambda *a, **k: calls.append(("fleet",)) or 1)
    monkeypatch.setattr(trial, "push_front", lambda *a, **k: 1 / 0)
    trial.hit(io, None, m, st, "Berlin 1000", use_keys=False)
    assert calls[-1] == ("fleet",)                   # after the boxes
    assert all(c[1] is False for c in calls if c[0] == "sweep")   # no steering


def test_the_fleet_waits_beside_the_mass_and_fights_after_the_first_pass(monkeypatch):
    """The owner, after trial 45: the air was not there during the battle
    (it set off from its far parking spot when the last box had gone and
    arrived with the supply at 1). Now one order at the start of a hit
    brings it beside the massing place, on the side toward the target
    and clear of the men being boxed; it is not steered while the boxes
    go; once most of the hit is out (the first pass) the air has its
    turn; the men the first pass left go after it. (Trial 46: sent to
    wait 20 tiles ahead instead, six Scouts stood there alone for 50 s
    and five were lost.)"""
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    io.shot = lambda label, keep=True: None
    calls = []
    passes = iter([(40, 300), (5, 60), (0, 0)])
    monkeypatch.setattr(trial, "sweep_mass",
                        lambda *a, **k: calls.append(("sweep", k.get("steer"))) or next(passes))
    monkeypatch.setattr(trial, "send_fleet_with_hit",
                        lambda *a, **k: calls.append(("old way",)) or 1)
    monkeypatch.setattr(trial, "dogfight",
                        lambda *a, **k: calls.append(("air", len(io.clicks))) or 0)
    monkeypatch.setattr(trial, "push_front", lambda *a, **k: 1 / 0)
    trial.hit(io, None, m, st, "Berlin 1000", use_keys=False)
    assert [c[0] for c in calls] == ["sweep", "air", "sweep"]
    assert all(c[1] is False for c in calls if c[0] == "sweep")   # no steering
    # the one order, given before any box: a plain move to a point beside
    # the massing place, a little toward the target, never far ahead
    assert io.clicks[0][2] == "right" and io.keys[0] == "9"
    assert calls[1] == ("air", 1)                    # no other click before the air's turn
    bx, by = io.clicks[0][:2]
    mx, my = live.minimap_point(*trial.MASS)
    w = trial.place(m, "Berlin 1000")
    tx, ty = live.minimap_point(w["x"], w["y"])
    far = ((bx - mx) ** 2 + (by - my) ** 2) ** 0.5
    assert 12 <= far <= 20                           # 15 tiles off, on the minimap
    assert abs(by - my) >= 10                        # beside it, not over it
    assert (bx - mx) * (tx - mx) > 0                 # on the side toward Berlin
    assert st.air.state == "with the hit"
    assert any("beside the massing place" in line for line in io.lines)


def test_the_fleet_does_not_wait_where_the_enemy_is(monkeypatch):
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    io.shot = lambda label, keep=True: "pic"
    w = trial.place(m, "Berlin 1000")
    dx, dy = w["x"] - trial.MASS[0], w["y"] - trial.MASS[1]
    d = (dx * dx + dy * dy) ** 0.5
    # the enemy stands on both sides of the massing place, toward the target
    spots = [(trial.MASS[0] + (s * -dy / d * 14 + dx / d * 6) * 32,
              trial.MASS[1] + (s * dx / d * 14 + dy / d * 6) * 32) for s in (1, -1)]
    axis = blob(spots[0], 6) | blob(spots[1], 6)
    assert trial.stage_fleet(io, StubWatch(set(), axis), m, st, "Berlin 1000") == 0
    assert not io.clicks and any("the enemy is by the massing place" in l for l in io.lines)
    assert trial.stage_fleet(io, StubWatch(set(), set()), m, st, "Berlin 1000") == 1


def test_the_scouts_out_with_the_army_are_counted_and_fall_back(monkeypatch):
    """Trial 46: 22 Scouts were lost between the fights, over Serbia and
    over Germany, following the troops; nothing counted them there. Now
    they are counted every ten seconds while they are out: two lost
    since the last count, they fall back toward the massing place and
    stay a while; half of the most they had out lost, they go home."""
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    w = trial.place(m, "Factory 7")
    front = (w["x"], w["y"])
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 12, "ha": None}]
    st.air_keys = ["9"]
    st.battle = trial.Battle("Factory 7", io.t - 100)
    st.battle.front = front
    st.air_home = False
    watch = StubWatch(blob(front, 8), set())
    monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, spot: (0, None))
    counts = iter([12, 12, 9, 9, 5])
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: next(counts))
    d = lambda p, q: ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5
    assert trial.steer_fleet(io, watch, m, st, None) is not None      # with the army
    assert st.air.state == "with the army"
    assert not any(k == "a" for k in io.keys)       # a plain move, no attack-move
    for _ in range(2):                              # two counts: all twelve there
        io.t += trial.AIR_COUNT_EVERY
        trial.steer_fleet(io, watch, m, st, None)
    assert not any("lost" in l for l in io.lines)
    io.t += trial.AIR_COUNT_EVERY                   # three gone since the last count
    spot = trial.steer_fleet(io, watch, m, st, None)
    assert any("3 Scouts lost with the army" in l for l in io.lines)
    assert d(spot, trial.MASS) < d(front, trial.MASS) - 5 * 32
    clicks = len(io.clicks)
    io.t += 5
    assert trial.steer_fleet(io, watch, m, st, None) == spot and len(io.clicks) == clicks   # left there
    io.t += trial.AIR_HOLD                          # (9 again), then 5 of the 12
    trial.steer_fleet(io, watch, m, st, None)
    io.t += trial.AIR_COUNT_EVERY
    assert trial.steer_fleet(io, watch, m, st, None) == "parked"
    assert any("half the Scouts lost with the army (5 of 12 left)" in l for l in io.lines)
    assert st.air.state == "parked" and st.air_guard_most is None


def test_a_hit_given_up_leaves_no_old_counts_for_the_next_hits_scouts(monkeypatch):
    """Trial 48: a hit given up sent the fleet home by clicks of its own
    and the guard kept that hit's counts. The six Scouts of the next hit
    were then held against the eleven of the one before: "5 Scouts lost
    with the army since the last count (6 left)", and the fleet stepped
    back ten tiles for no loss. The counts start afresh on every way
    home and every setting out."""
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    w = trial.place(m, "Factory 7")
    front = (w["x"], w["y"])
    monkeypatch.setattr(trial, "select_group", lambda *a, **k: True)
    monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, spot: (0, None))
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 8, "ha": None}, {"key": "0", "scouts": 3, "ha": None}]
    st.air_keys = ["9", "0"]
    st.battle = trial.Battle("Factory 7", 0)
    st.battle.front = front
    st.battle.samples = [(10, 100, 8, 20), (40, 90, 8, 14), (70, 20, 30, 14)]   # being lost
    st.air_guard_at, st.air_guard_most, st.air_guard_last = io.t - 3, 13, 11
    st.air_hold_until = io.t + 20
    watch = StubWatch(blob(front, 8), set())
    assert trial.fight(io, watch, m, st, None) >= 1
    assert st.battle.retreated and st.air_home
    assert (st.air_guard_at, st.air_guard_most, st.air_guard_last) == (None, None, None)
    assert st.air_hold_until < io.t

    # the next hit: every Scout of before is gone, six new ones go out
    st.fleet = [{"key": "9", "scouts": 6, "ha": None}]
    st.air_keys = ["9"]
    io = StubIO()
    io.t = 900.0
    st.battle = trial.Battle("Factory 7", io.t - 100)
    st.battle.front = front
    st.air_home = False
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: 6)
    for _ in range(3):
        assert trial.steer_fleet(io, watch, m, st, None) not in (None, "parked")
        io.t += trial.AIR_COUNT_EVERY
    assert not any("lost" in l or "falls back" in l for l in io.lines), io.lines
    assert st.air_guard_last == 6 and st.air_guard_most == 6

    # every other way home, and both ways out, start the counts afresh too
    def stale():
        st.air_guard_at, st.air_guard_most, st.air_guard_last = io.t, 12, 9
        st.air_hold_until = io.t + 20
    def fresh():
        return (st.air_guard_at, st.air_guard_most, st.air_guard_last) == (None, None, None) \
            and st.air_hold_until < io.t
    stale(); trial.recall(io, st, "the enemy is at the massing place"); assert fresh()
    stale(); trial.park_fleet(io, st, "no troops of ours are forward any more"); assert fresh()
    stale(); assert trial.stage_fleet(io, None, m, st, "Berlin 1000") == 1 and fresh()
    stale(); assert trial.send_fleet_with_hit(io, m, st, "Berlin 1000") == 1 and fresh()
    st.fleet_task = {"colour": "orange"}
    monkeypatch.setattr(trial, "say", lambda *a, **k: None)
    stale(); assert trial.return_air(io, m, st) and fresh()


def test_the_first_count_of_a_sortie_is_held_against_what_the_keys_held(monkeypatch):
    """Trial 48: the keys held 13 Scouts at 2:46 and the guard's first
    count, 14 s later, found 7. It had no count before it, so nothing
    was said and the fleet stayed out for another minute. The first
    count is now held against what the keys were last known to hold."""
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    w = trial.place(m, "Warsaw 200")
    front = (w["x"], w["y"])
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 9, "ha": None}, {"key": "0", "scouts": 2, "ha": None},
                {"key": "8", "scouts": 2, "ha": None}]
    st.air_keys = ["9", "0", "8"]
    st.battle = trial.Battle("Berlin 1000", io.t - 100)
    st.battle.front = front
    st.air_home = False
    watch = StubWatch(blob(front, 8), set())
    monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, spot: (0, None))
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: 7)
    d = lambda p, q: ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5
    first = trial.steer_fleet(io, watch, m, st, None)       # out, over the army
    assert first not in (None, "parked") and not any("lost" in l for l in io.lines)
    io.t += trial.AIR_COUNT_EVERY
    spot = trial.steer_fleet(io, watch, m, st, None)        # the first count: 7 of 13
    assert any("6 Scouts lost with the army since the keys were last counted (7 left)" in l
               for l in io.lines), io.lines
    assert d(spot, trial.MASS) < d(first, trial.MASS) - 5 * 32
    assert st.air_hold_until > io.t and st.air_guard_most == 13 and st.air_guard_last == 7
    # (half of the 13 gone sends it home at the next count)
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: 6)
    io.t += trial.AIR_HOLD
    assert trial.steer_fleet(io, watch, m, st, None) == "parked"
    assert any("half the Scouts lost with the army (6 of 13 left)" in l for l in io.lines)


def test_new_scouts_joining_the_fleet_do_not_hide_a_loss(monkeypatch):
    """Trial 48: eight Scouts were on the keys, six new ones joined them
    while the fleet was out, and the next count was eleven: three lost,
    and the guard, comparing eleven with eight, said nothing."""
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    w = trial.place(m, "Warsaw 200")
    front = (w["x"], w["y"])
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 6, "ha": (0, 0)}, {"key": "0", "scouts": 2, "ha": (0, 0)}]
    st.air_keys = ["9", "0"]
    st.battle = trial.Battle("Berlin 1000", io.t - 100)
    st.battle.front = front
    st.air_home = False
    watch = StubWatch(blob(front, 8), set())
    monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, spot: (0, None))
    left = [8]
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: left[0])
    trial.steer_fleet(io, watch, m, st, None)
    io.t += trial.AIR_COUNT_EVERY
    trial.steer_fleet(io, watch, m, st, None)               # counted: 8
    assert st.air_guard_last == 8 and not any("lost" in l for l in io.lines)
    # six join the keys, by the way new Scouts always do
    monkeypatch.setattr(trial, "picked_are_scouts", lambda io_, st_, n: True)
    monkeypatch.setattr(trial, "attack_move", lambda *a: None)
    monkeypatch.setattr(trial, "add_to_key", lambda io_, st_, entry: None)
    monkeypatch.setattr(trial, "recount_fleet", lambda *a, **k: False)
    for _ in range(3):
        assert trial.add_selected_scouts(io, st, lambda: 2) == 2
    assert sum(e["scouts"] for e in st.fleet) == 14
    assert st.air_guard_last == 14 and st.air_guard_most == 14
    left[0] = 11
    io.t += trial.AIR_COUNT_EVERY
    trial.steer_fleet(io, watch, m, st, None)
    assert any("3 Scouts lost with the army since the last count (11 left)" in l
               for l in io.lines), io.lines
    # parked, the newcomers are simply the fleet's: nothing to keep count of
    trial.park_fleet(io, st, "the test")
    trial.guard_grew(st, 2)
    assert st.air_guard_last is None and st.air_guard_most is None


def munich_look(name):
    """A picture of trial 48: the look the steering took at the middle
    of our troops by Munich before it sent the fleet there, with
    Germany's fighters over them (a: at 10:10, b: at 16:28; the kills
    list and the panels blacked out). And the spot looked at."""
    pic = Image.open(os.path.join(DATA, f"steer_fighters_munich_trial48_{name}.jpg")).convert("RGB")
    click = {"a": (130, 937), "b": (132, 939)}[name]     # (the look's click on the minimap)
    cam = live.camera_after_click(*click)
    l, t, r, b = live.GAME_AREA
    spot = (cam[0] + ((l + r) / 2 - live.CENTRE[0]) / live.ZOOM,
            cam[1] + ((t + b) / 2 - live.CENTRE[1]) / live.ZOOM)
    assert live.minimap_point(*trial.centred(*spot)) == click
    return pic, spot


def test_the_trade_is_asked_where_the_fleet_would_be_sent_with_the_army():
    """Trial 48: twice the fleet was sent by a plain move to the middle
    of our troops at Munich, with Germany's fighters over them on the
    very picture taken of the spot. Only the patches of his colour near
    it were counted, three to a Scout (8 and 9 against limits of 33 and
    36), and 23 Scouts were lost there. The trade says no both times."""
    m = trial.load_map()
    for name, scouts in (("a", 11), ("b", 12)):         # (the Scouts it had)
        pic, spot = munich_look(name)
        st = trial.State()
        st.fleet = [{"key": "9", "scouts": scouts, "ha": None}]
        q, said = trial.steer_trade(st, m, spot, pic)
        assert q is not None and q < trial.TRADE_TAKE, (name, q, said)
        assert "messerschmitt" in said
        cam = live.camera_after_click(*live.minimap_point(*trial.centred(*spot)))
        old = trial.enemy_on_screen(pic, *live.on_screen(spot[0], spot[1], cam),
                                    trial.AIR_DANGER_TILES * 32 * live.ZOOM, ())
        assert old <= trial.AIR_ODDS * scouts            # the old count let it go
        # a fleet far stronger than what is seen may still go
        st.fleet = [{"key": k, "scouts": 12, "ha": None} for k in "908"]
        q, said = trial.steer_trade(st, m, spot, pic)
        assert q is not None and q >= trial.TRADE_TAKE, (name, q, said)
    # nothing of his on the picture, or no whole picture: nothing to say
    st = trial.State()
    st.fleet = [{"key": "9", "scouts": 6, "ha": None}]
    assert trial.steer_trade(st, m, spot, Image.new("RGB", live.SCREEN)) == (None, "")
    assert trial.steer_trade(st, m, spot, None) == (None, "")
    assert trial.steer_trade(st, m, spot, "pic") == (None, "")


def test_his_men_alone_are_left_to_the_old_count(monkeypatch):
    """The fleet is sent over our own troops, who are fighting his men
    there: without aircraft of his on the picture the trade is not
    asked (it sets the fleet alone against them, and would hold twelve
    Scouts back from twelve marines; from six no longer, since the hurt
    to a hull is no loss: the owner, 5 December 2026), and three to a
    Scout stays the limit. With a fighter of his there, his men count
    too."""
    m = trial.load_map()
    pic, spot = munich_look("a")
    st = trial.State()
    st.fleet = [{"key": "9", "scouts": 12, "ha": None}]
    assert trial.air_trade(12, {"marine": 12})[0] < trial.TRADE_TAKE
    men = [(960, 420, 6)]               # (six of his men by the spot)
    monkeypatch.setattr(trial, "enemy_at", lambda *a, **k: {"marine": 6})
    monkeypatch.setattr(trial.foes, "read",
                        lambda *a, **k: trial.foes.Reading(soldiers=men))
    assert trial.steer_trade(st, m, spot, pic) == (None, "")
    monkeypatch.setattr(trial.foes, "read", lambda *a, **k: trial.foes.Reading(
        soldiers=men, flyers=[(900, 300, 1)]))
    q, said = trial.steer_trade(st, m, spot, pic)
    assert q is not None and "marine" in said and "messerschmitt" in said
    assert (q, said) == trial.air_trade(12, {"marine": 6, "messerschmitt": 1})


def test_the_fleet_is_not_steered_under_his_fighters(monkeypatch):
    """Trial 48, 10:10 and 16:28: the fleet holds further back, toward
    the massing place, while the picture of the spot shows a fight the
    trade says is not ours; with nothing of his there it goes over the
    troops as before."""
    from tests.test_trial import StubWatch
    m = trial.load_map()
    d = lambda p, q: ((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2) ** 0.5
    for name, scouts in (("a", 11), ("b", 12)):
        pic, front = munich_look(name)
        clear = Image.new("RGB", live.SCREEN)
        looks = []

        def look(io_, spot, pic=pic, front=front, clear=clear):
            looks.append(spot)
            # (his fighters are on the picture of the troops' middle and of
            # the spot four tiles back; eight tiles back the sky is clear)
            return (4, pic) if d(spot, front) < 6 * 32 else (0, clear)
        monkeypatch.setattr(trial, "enemy_near_fleet", look)
        monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: scouts)
        st, io = trial.State(), StubIO()
        st.fleet = [{"key": "9", "scouts": scouts, "ha": None}]
        st.air_keys = ["9"]
        st.battle = trial.Battle("Factory 7", io.t - 100)
        st.battle.front = front
        st.air_home = False
        c, r = (int(v) for v in live.to_drawn(*front))   # our troops, round the spot
        watch = StubWatch({(c + i, r + j) for i in range(-3, 4)
                           for j in range(-3, 4)}, set())
        army = trial.middle(trial.near(trial.forward_units(watch.units(None), m), front, 14))
        assert d(army, front) < 2 * 32
        spot = trial.steer_fleet(io, watch, m, st, None)
        said = [l for l in io.lines if "is not ours" in l and "holding further back" in l]
        assert len(said) == 2 and "messerschmitt" in said[0], io.lines
        assert len(looks) == 3
        back = d(army, trial.MASS) - d(spot, trial.MASS)
        assert 2 * trial.AIR_STEP * 32 - 1 <= back <= 2 * trial.AIR_STEP * 32 + 1
        # the order: a plain move to that spot, eight tiles short of the troops
        cx, cy = live.minimap_point(*spot)
        assert io.keys == ["9"] and io.clicks == [(cx, cy, "right")]
        # nothing of his in the sky: over the troops, as before
        monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, s: (4, clear))
        st.fleet_looked = -1e9
        io2 = StubIO()
        io2.t = io.t + trial.AIR_LOOK_EVERY + 1
        assert d(trial.steer_fleet(io2, watch, m, st, None), army) < 32
        assert not any("holding further back" in l for l in io2.lines)


def test_the_fleet_does_not_wait_beside_a_bunker_or_turret():
    """Trial 46: "the fleet is near Bunker 3" over Serbia, and seven
    Scouts gone. The spot it is sent to is pushed out of reach of every
    turret and bunker the enemy and the white player started with."""
    m = trial.load_map()
    guns = trial.axis_guns(m)
    assert len(guns) > 50
    assert any(b["type"] == "Bunker" for b in m["slots"]["6"]["buildings"])
    gx, gy = guns[0]
    x, y = trial.off_guns((gx + 40, gy + 30), m)
    assert all((x - a) ** 2 + (y - b) ** 2 >= (trial.AA_KEEP * 32) ** 2 for a, b in guns
               if abs(a - gx) < 400 and abs(b - gy) < 400) or \
        ((x - gx) ** 2 + (y - gy) ** 2) ** 0.5 >= trial.AA_KEEP * 32
    assert trial.off_guns(trial.MASS, m) == trial.MASS      # nothing near the mass
    # only those still standing count where the minimap can be seen: a
    # bunker long destroyed does not keep the fleet off our own army
    from tests.test_trial import blob
    assert trial.standing_guns(m, blob((gx, gy), 3)) and \
        (gx, gy) in trial.standing_guns(m, blob((gx, gy), 3))
    assert trial.standing_guns(m, set()) == []
    assert trial.off_guns((gx + 40, gy + 30), m, guns=[]) == (gx + 40, gy + 30)


def test_back_first_version_sends_seven_groups_from_the_back_before_the_keys(monkeypatch):
    m = trial.load_map()
    monkeypatch.setattr(trial, "HIT_STYLE", "back7")
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    st.keyed = [(k, (trial.MASS[0] + 200 * i, trial.MASS[1]))
                for i, k in enumerate("1234567")]
    st.mass_keyed = (io.t - 20, list("1234567"), "Berlin 1000")
    calls = []
    monkeypatch.setattr(trial, "sweep_mass", lambda *a, **k: calls.append(
        ("sweep", k.get("max_boxes"), bool(k.get("front_first")))) or (7, 60))
    monkeypatch.setattr(trial, "keyed_attack", lambda io_, m_, st_, t, keys:
                        calls.append(("keys",)) or len(keys))
    from tests.test_trial import StubWatch
    trial.hit(io, StubWatch(set(), set()), m, st, "Berlin 1000", use_keys=False)
    assert calls[0] == ("sweep", trial.BACK_FORMATIONS, False)   # the back first
    assert calls[1] == ("keys",)
    assert trial.keys_style()


def test_full_fleet_keys_are_counted_again_and_lost_scouts_make_room(monkeypatch):
    """Trial 33: "every fleet key is full" for half the game, its Scouts
    long dead, and the factories' new Scouts never went on a key."""
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": k, "scouts": trial.FLEET_SIZE, "ha": (0, 0)}
                for k in "9087"]
    counts = {"9": 12, "0": 3, "8": 12, "7": 12}    # key 0: 2 Scouts left
    io.shot = lambda label, keep=True: label
    pressed = []
    io.key = lambda k: pressed.append(k)
    monkeypatch.setattr(trial.live, "selected_count",
                        lambda pic: counts[pressed[-1]] if pic == "fleet-count" else 2)
    monkeypatch.setattr(trial, "picked_are_scouts", lambda io_, st_, n: True)
    monkeypatch.setattr(trial, "attack_move", lambda *a: None)
    n = trial.add_selected_scouts(io, st, lambda: 2)
    assert n == 2
    assert st.fleet[1]["scouts"] == 2 + 2 and st.last_added_key == "0"


def test_orders_to_the_fleet_are_counted_for_the_air_report():
    """Plan step 1: every order given through a fleet key is counted:
    a move (right-click, or M then a click), an attack (A then a click,
    and each queued stop), a Hold (H)."""
    st, raw = trial.State(), StubIO()
    st.air_keys = ["9", "0"]
    io = trial.AirCounting(raw, st)
    io.key("9"); io.click(5, 5, button="right")         # a move
    io.key("a"); io.click(6, 6)                         # an attack
    io.key("a"); io.click_with("shift", 7, 7)           # a queued stop
    io.key("h")                                         # Hold
    io.key("1"); io.click(8, 8, button="right")         # a ground key: not air
    io.key("0"); io.click(9, 9)                         # a plain click: a pick
    io.click(9, 9, button="right")                      # not counted
    a = st.air
    assert a.orders == {"move": 1, "attack": 2, "hold": 1}
    trial.air_report(raw, st)
    text = [l for l in raw.lines if l.startswith("AIR REPORT")][0]
    assert "4 in" in text and "1 hold" in text


def test_the_air_brain_keeps_one_state_and_adds_up_its_time():
    st, io = trial.State(), StubIO()
    trial.air_stats(io, st).count(20, io.t)
    trial.set_air_state(io, st, "with the hit", "Berlin")
    io.t += 30
    trial.air_stats(io, st).count(15, io.t)
    trial.set_air_state(io, st, "parked", "back")
    a = st.air
    assert a.state == "parked" and a.spent["with the hit"] == 30
    assert a.fights == [[io.t - 30, 20, io.t, 15]]
    trial.air_report(io, st)
    text = [l for l in io.lines if l.startswith("AIR REPORT")][0]
    assert "Scouts 20 -> 15" in text and "lost about 5" in text


def test_leftover_scouts_go_on_the_next_key_or_to_the_fleet_never_the_mass(monkeypatch):
    """Plan step 2: three new Scouts, one space on key 9 and one on key 0,
    no key left to start: one goes on 9, the rest are picked again, one
    goes on 0, and the last flies to the fleet without a key."""
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": trial.FLEET_SIZE - 1, "ha": (0, 0)},
                {"key": "0", "scouts": trial.FLEET_SIZE - 1, "ha": (0, 0)}]
    st.air_keys = ["9", "0"]
    monkeypatch.setattr(trial, "picked_are_scouts", lambda io_, st_, n: True)
    monkeypatch.setattr(trial, "trim_selection", lambda io_, keep, st_=None: keep)
    monkeypatch.setattr(trial, "attack_move", lambda *a: None)
    monkeypatch.setattr(trial, "recount_fleet", lambda *a, **k: False)
    monkeypatch.setattr(trial, "open_fleet_key", lambda io_, st_: False)
    sent = []
    monkeypatch.setattr(trial, "attack_move", lambda io_, x, y: sent.append((x, y)))
    picks = iter([3, 2, 1])
    assert trial.add_selected_scouts(io, st, lambda: next(picks)) == 3
    assert st.fleet[0]["scouts"] == st.fleet[1]["scouts"] == trial.FLEET_SIZE
    assert sent == [trial.fleet_spot()] * 3          # all three to the fleet
    assert any("without a key" in line for line in io.lines)


def test_a_key_without_the_moscow_gun_gets_it_at_the_upkeep(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 5, "ha": trial.MOSCOW_HA, "ha_dead": True}]
    st.air_keys = ["9"]
    trial.air_stats(io, st)
    io.t += trial.AIR_UPKEEP + 1
    io.shot = lambda label, keep=True: label
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: 5)
    monkeypatch.setattr(trial, "locate_fleet", lambda io_, st_: None)
    picked = []
    monkeypatch.setattr(trial, "pick_ha",
                        lambda io_, st_, x, y: picked.append((x, y)) or True)
    assert trial.air_upkeep(io, None, m, st)
    assert picked == [trial.MOSCOW_HA] and not st.fleet[0]["ha_dead"]
    assert ("shift", "9") in io.combos and "9" in st.ha_keys


def test_the_moscow_gun_is_tried_three_times_then_left(monkeypatch):
    st, io = trial.State(), StubIO()
    e = {"key": "0", "scouts": 3, "ha": trial.MOSCOW_HA, "ha_dead": True}
    st.fleet = [e]
    monkeypatch.setattr(trial, "pick_ha", lambda *a, **k: False)
    for _ in range(5):
        assert not trial.replace_ha(io, st, e)
    assert st.ha_tries["0"] == 3
    assert any("Scouts alone" in l for l in io.lines)


def test_a_keys_pictures_tell_its_scouts_from_its_artillery(monkeypatch):
    st = trial.State()
    st.scout_frame = "scout"
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: 4)
    monkeypatch.setattr(trial, "_crop", lambda pic, box: box)
    looks = {trial._frame_box(i, 4): ("scout" if i else "tank") for i in range(4)}
    monkeypatch.setattr(trial, "alike",
                        lambda a, b, trim=None: 1.0 if looks[a] == b else 0.1)
    assert trial.read_key(st, "pic") == (4, 3, True)
    looks[trial._frame_box(0, 4)] = "scout"
    assert trial.read_key(st, "pic") == (4, 4, False)


class FightIO(StubIO):
    """The game screen as the dogfight sees it, scripted look by look."""
    def __init__(self, looks):
        super().__init__()
        self.looks = list(looks)
        self.shot = lambda label, keep=True: "pic"

    def sleep(self, s):
        self.t += s


def fight_setup(monkeypatch, looks, counts=None):
    st = trial.State()
    st.air_keys = ["9", "0"]
    st.fleet = [{"key": "9", "scouts": 10, "ha": (0, 0)},
                {"key": "0", "scouts": 10, "ha": (0, 0)}]
    io = FightIO(looks)
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    seq = iter(looks)
    monkeypatch.setattr(trial, "sense_fight", lambda pic, guess, skip=(): next(seq))
    monkeypatch.setattr(trial, "army_anchor", lambda w, pic, goal: None)
    c = iter(counts or [])
    monkeypatch.setattr(trial, "fleet_left",
                        lambda io_, st_: next(c, 20))
    monkeypatch.setattr(trial, "attack_move", lambda *a: None)
    # (asked of the game: by default it answers where the fleet was sent)
    monkeypatch.setattr(trial, "where_is_fleet",
                        lambda io_, st_, quiet=False: trial.fleet_spot())
    # (and the hit is still out there, unless a test says otherwise)
    monkeypatch.setattr(trial, "hit_gone", lambda w, pic, m, xy: False)
    # (a hop for every scripted look, as when every look was a find by
    # Ctrl+C; the pace of the hops is a test of its own)
    monkeypatch.setattr(trial, "HOP_EVERY", 0)
    return st, io


def test_the_dogfight_hops_round_the_enemy_with_holds_and_picked_targets(monkeypatch):
    """Plan step 3: once most of the hit is sent, only the air: short
    hops toward the edge of the enemy near the fleet, a Hold every third
    hop, a click on the enemy every ninth order; done when no enemy has
    been near for a while."""
    m = trial.load_map()
    cam = trial.centred(*trial.toward(trial.MASS, (4160, 2928), trial.AIR_LEAD))
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 9 * 72 // 2, fleet[1])          # about 4.5 tiles off
    looks = [(fleet, [enemy])] * 18 + [(fleet, [])] * (trial.QUIET_END + 1)
    st, io = fight_setup(monkeypatch, looks)
    n = trial.dogfight(io, None, m, st, "Warsaw 200")
    assert n >= 15
    rights = [c for c in io.clicks if c[2] == "right"]
    assert io.keys.count("h") >= 2 * 4                  # Holds, on both keys
    on_enemy = [c for c in rights if abs(c[0] - enemy[0]) < 3 and abs(c[1] - enemy[1]) < 3]
    assert on_enemy                                     # a target picked
    hops = [c for c in rights if c not in on_enemy]
    assert all(fleet[0] < c[0] < enemy[0] for c in hops)   # toward, not into
    assert st.air.state == "with the army"
    assert any("dogfight:" in l and "no enemy left" in l for l in io.lines)


def test_scouts_lost_to_what_is_not_seen_are_reckoned_with_and_half_goes_home(monkeypatch):
    """The owner: Scouts lost are no reason to back off by themselves; the
    trade is. Lost faster than what is seen explains, they are put down to
    an enemy the eyes cannot read, the trade is reckoned with it and goes
    against us: back. Half of them lost: home, as before."""
    m = trial.load_map()
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 200, fleet[1])
    looks = [(fleet, [enemy])] * 200
    st, io = fight_setup(monkeypatch, looks, counts=[20, 16, 9])
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert any("more than what is seen explains: an unseen enemy is reckoned with" in l
               for l in io.lines)
    assert any(l.startswith("reflex: the trade against us: the trade is against us (")
               for l in io.lines)
    assert any("half the Scouts lost" in l for l in io.lines)
    assert st.air.state == "parked"


def test_the_dogfight_ends_when_the_fleet_is_out_of_sight(monkeypatch):
    m = trial.load_map()
    st, io = fight_setup(monkeypatch, [(None, [])] * 200)
    asked = []
    monkeypatch.setattr(trial, "where_is_fleet",
                        lambda io_, st_, quiet=False: asked.append(1))
    assert trial.dogfight(io, None, m, st, "Warsaw 200") == 0
    assert len(asked) == 1 + trial.FIND_TRIES   # at the start, then three looks
    assert io.t - 100 < 5                       # and over at once, not after 15 s
    assert any("out of sight" in l for l in io.lines)


def test_a_lone_gold_light_or_one_on_our_buildings_is_not_the_fleet(monkeypatch):
    """Trial 33 pictures: a walker's lights and our factories' lamps are
    gold too. A fleet is three or more gold patches together, off our
    buildings."""
    monkeypatch.setattr(trial, "enemy_mask", lambda pic: None)
    monkeypatch.setattr(trial, "patches", lambda m: [])
    one = [(500, 300)]
    many = [(500, 300), (540, 320), (520, 360)]
    monkeypatch.setattr(trial, "gold_on_screen", lambda pic, x, y, r: list(one))
    assert trial.sense_fight("pic", (500, 300))[0] is None
    monkeypatch.setattr(trial, "gold_on_screen", lambda pic, x, y, r: list(many))
    assert trial.sense_fight("pic", (500, 300))[0] is not None
    assert trial.sense_fight("pic", (500, 300), skip=[(520, 330, 150)])[0] is None


class TargetEars:
    def __init__(self, found):
        self.found, self.asked = found, 0

    def find_targets(self, picture):
        self.asked += 1
        return [dict(f) for f in self.found]


def test_scouts_shoot_battlecruisers_then_scvs_by_bunkers_then_bunkers():
    """The repository owner: the screen scanned; Battlecruisers first,
    then SCVs by bunkers, then bunkers, the nearest first; each attacked
    alone (A, click), never queued."""
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    cam = (4000, 2000)
    fleet = (900, 400)
    st.ears = TargetEars([{"kind": "bunker", "x": 1000, "y": 400},
                          {"kind": "scv", "x": 1050, "y": 420},
                          {"kind": "battlecruiser", "x": 1600, "y": 300},
                          {"kind": "battlecruiser", "x": 1300, "y": 300}])
    found = trial.scan_targets(io, st, "pic", fleet, cam)
    assert [f["kind"] for f in found] == ["battlecruiser", "battlecruiser",
                                          "scv", "bunker"]
    assert abs(trial.live.on_screen(*found[0]["xy"], cam)[0] - 1300) <= 1  # nearer first
    assert trial.attack_target(io, st, found[0], cam)
    assert io.keys == ["9", "a"] and len(io.clicks) == 1
    assert abs(io.clicks[0][0] - 1300) <= 1 and io.clicks[0][2] == "left"
    st.ears = TargetEars([])
    assert trial.scan_targets(io, st, "pic", fleet, cam) == []
    st.ears = None
    assert trial.scan_targets(io, st, "pic", fleet, cam) is None


def test_only_targets_in_an_axis_colour_are_shot():
    """Trial 37: the Scouts attacked one of Russia's own bunkers. A target
    is shot only if red, blue or yellow shows on it, more than brown."""
    from PIL import Image, ImageDraw
    pic = Image.new("RGB", (1920, 1080), (30, 50, 20))
    d = ImageDraw.Draw(pic)
    d.rectangle((990, 390, 1010, 410), fill=(240, 20, 20))    # a red bunker
    d.rectangle((1290, 290, 1310, 310), fill=(112, 48, 20))   # our brown one
    d.rectangle((590, 490, 610, 510), fill=(250, 245, 60))    # a yellow one
    st, io = trial.State(), StubIO()
    st.ears = TargetEars([{"kind": "bunker", "x": 1000, "y": 400},
                          {"kind": "bunker", "x": 1300, "y": 300},
                          {"kind": "bunker", "x": 600, "y": 500}])
    found = trial.scan_targets(io, st, pic, (900, 400), (4000, 2000))
    xs = sorted(round(trial.live.on_screen(*f["xy"], (4000, 2000))[0])
                for f in found)
    assert len(found) == 2 and abs(xs[0] - 600) <= 1 and abs(xs[1] - 1000) <= 1
    assert any("not in an Axis colour" in l for l in io.lines)


def test_in_the_dogfight_one_target_then_a_hop_back_then_the_next(monkeypatch):
    """A Battlecruiser and an SCV seen: the Battlecruiser is attacked,
    shot at for a while with no hops, then a hop back, then the SCV; a
    bunker the model names is left alone, the trade there not ours (in
    this map a Fortification shoots back hard and takes the Scouts' guns
    badly). None seen: only hops and Holds."""
    m = trial.load_map()
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 300, fleet[1])
    looks = [(fleet, [enemy])] * 40 + [(fleet, [])] * (trial.QUIET_END + 1)
    st, io = fight_setup(monkeypatch, looks)
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (4000, 2000))
    st.ears = TargetEars([{"kind": "battlecruiser", "x": 1200, "y": 300},
                          {"kind": "bunker", "x": 1150, "y": 450},
                          {"kind": "scv", "x": 1250, "y": 500}])
    trial.dogfight(io, None, m, st, "Warsaw 200")
    focus = [l for l in io.lines if "focus fire" in l]
    assert focus[:2] == ["dogfight: focus fire on a battlecruiser",
                         "dogfight: focus fire on a scv"]
    st2, io2 = fight_setup(monkeypatch, looks)
    st2.ears = TargetEars([{"kind": "battlecruiser", "x": 1200, "y": 300},
                           {"kind": "bunker", "x": 1150, "y": 450}])
    trial.dogfight(io2, None, m, st2, "Warsaw 200")
    assert any(l.startswith("dogfight: a bunker left alone: the trade there is not ours (")
               for l in io2.lines)
    assert not any("focus fire on a bunker" in l for l in io2.lines)
    assert not any(c[2] == "shift" for c in io.clicks)      # never queued
    # between the two attacks (A, click on each key), a hop back: a
    # right-click on each key
    attacks = [i for i, c in enumerate(io.clicks) if c[2] == "left"]
    rights = [i for i, c in enumerate(io.clicks) if c[2] == "right"]
    first_end, second_start = attacks[1], attacks[2]
    assert any(first_end < i < second_start for i in rights)
    # none found: hops and Holds only
    st, io = fight_setup(monkeypatch, looks)
    st.ears = TargetEars([])
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert not any("focus fire" in l for l in io.lines)
    assert io.keys.count("h") >= 2 and "a" not in io.keys[:20]


class CoverWatch:
    """The minimap round the fleet: our pixels and the enemy's."""
    def __init__(self, ours, theirs):
        self.ours, self.theirs = ours, theirs

    def units(self, picture):
        return set(self.ours)

    def others(self, picture, slots):
        return set(self.theirs)


def blob_at(xy, n):
    c, r = trial.live.to_drawn(*xy)
    return {(int(c) + i % 5, int(r) + i // 5) for i in range(n)}


def test_cover_is_our_ground_under_the_scouts_against_the_enemy_there():
    xy = (4000, 2400)
    ours, theirs = blob_at(xy, 20), blob_at(xy, 10)
    assert trial.ground_cover(CoverWatch(ours, theirs), "pic", xy) == (16, 10)
    assert trial.covered((16, 10))
    assert not trial.covered((4, 2))           # too few of ours
    assert not trial.covered((8, 30))          # far fewer than theirs
    assert trial.covered(None)                 # cannot tell: carry on


def test_the_scouts_go_home_when_the_ground_under_them_is_too_thin(monkeypatch):
    """The repository owner: the Scouts need enough of our ground army
    under them; without it two counts in a row, they go home."""
    m = trial.load_map()
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 300, fleet[1])
    looks = [(fleet, [enemy])] * 200
    st, io = fight_setup(monkeypatch, looks)
    watch = CoverWatch(set(), blob_at((4000, 2400), 25))
    monkeypatch.setattr(trial, "ground_cover", lambda w, pic, xy: (2, 25))
    trial.dogfight(io, watch, m, st, "Warsaw 200")
    assert any("too little of our ground army under the Scouts" in l
               for l in io.lines)
    assert st.air.state == "parked"
    # with cover, it fights on
    st, io = fight_setup(monkeypatch, looks[:60] + [(fleet, [])] * 10)
    monkeypatch.setattr(trial, "ground_cover", lambda w, pic, xy: (30, 10))
    trial.dogfight(io, watch, m, st, "Warsaw 200")
    assert not any("too little" in l for l in io.lines)


def test_the_spread_never_boxes_the_same_marines_twice_in_a_row(monkeypatch):
    """Trial 34: six boxes in a row on the same spot. The ground round a
    box is left alone for the rest of the round."""
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    seeds = []
    monkeypatch.setattr(trial, "select_full",
                        lambda io_, st_, seed, pool, cam: seeds.append(seed) or ([seed], 12))
    trial.spread_at_mass(io, StubWatch(blob(trial.MASS, 16), set()), m, st)
    assert all(max(abs(a[0] - b[0]), abs(a[1] - b[1])) > trial.SPREAD_SKIP
               for i, a in enumerate(seeds) for b in seeds[:i])


def test_the_fleet_is_found_on_its_way_out_not_only_where_it_goes(monkeypatch):
    """Trial 34: the dogfight looked only where the fleet was going; it
    was still on its way, so every dogfight ended at once."""
    m = trial.load_map()
    looked = []
    there = (150 * 32, 90 * 32)             # where it really is
    enemy = (trial.live.CENTRE[0] + 200, trial.live.CENTRE[1])
    st, io = fight_setup(monkeypatch, [(None, [])] * 2 +
                         [(trial.live.CENTRE, [enemy])] * 6 +
                         [(trial.live.CENTRE, [])] * 200)
    monkeypatch.setattr(trial, "look_at",
                        lambda io_, x, y, wait=0: looked.append((x, y)) or (x, y))
    monkeypatch.setattr(trial, "where_is_fleet", lambda io_, st_, quiet=False: there)
    n = trial.dogfight(io, None, m, st, "Warsaw 200")
    assert n > 0 and not any("out of sight" in l for l in io.lines)
    # (after trial 39: no guessing; the game is asked, and the view goes
    # to where the fleet is)
    want = trial.centred(*there)
    assert all(abs(x - want[0]) < 1 and abs(y - want[1]) < 1 for x, y in looked[:3])


def test_no_marines_while_the_air_is_out_with_a_hit(monkeypatch):
    """The repository owner: after a hit, the barracks wait until the air
    is back or gone (at most AIR_OUT_MAX seconds after the hit)."""
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    st.hit_sent = io.t
    trial.set_air_state(io, st, "with the hit", "Berlin")
    monkeypatch.setattr(trial, "select_barracks", lambda *a: pytest.fail("trained"))
    assert trial.train_everywhere(io, m, st, check_supply=False) == 0
    assert any("the air is still out with the hit" in l for l in io.lines)
    trial.set_air_state(io, st, "parked", "back")
    trained = []
    monkeypatch.setattr(trial, "select_barracks", lambda *a: trained.append(1) or False)
    trial.train_everywhere(io, m, st, check_supply=False)
    assert trained                                   # back: the barracks go on
    trial.set_air_state(io, st, "with the army", "over the army after the fight")
    trained.clear()
    trial.train_everywhere(io, m, st, check_supply=False)
    assert trained                                   # the fight is over: on
    trial.set_air_state(io, st, "fighting", "out again")
    io.t += trial.AIR_OUT_MAX + 1
    trained.clear()
    trial.train_everywhere(io, m, st, check_supply=False)
    assert trained                                   # a stalled hit: not forever


def test_a_missed_click_never_keys_the_scouts_as_the_artillery(monkeypatch):
    """Trial 35: the click by the Heavy Artillery missed, the Scouts
    selected before stayed selected, and Ctrl + 9 keyed them. Only a
    gun's buttons (no Move) count as picked; not picked, the keys start
    without it, and a new key's first Scouts make it with Ctrl (trial 36:
    Shift + 0 on a key not yet made did nothing)."""
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: label
    boxes = []
    io.drag = lambda *b: boxes.append(b)
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    gun = [False]                                   # still the Scouts
    monkeypatch.setattr(trial.live, "gun_selected", lambda pic: gun[0])
    assert not trial.pick_ha(io, st, 5684, 2489)
    assert boxes                                    # small boxes dragged round it
    gun[0] = True                                   # no Move, Stop second
    assert trial.pick_ha(io, st, 5684, 2489)
    gun[0] = False
    assert not trial.key_moscow_ha(io, st)
    assert not any(c[0] == "ctrl" for c in io.combos)
    assert trial.open_fleet_key(io, st)
    e = st.fleet[0]
    assert e["ha_dead"] and e["new"] and st.air_keys == []   # nothing on it yet
    trial.add_to_key(io, st, e)
    assert io.combos[-1] == ("ctrl", "9") and st.air_keys == ["9"]
    trial.add_to_key(io, st, e)
    assert io.combos[-1] == ("shift", "9")

def test_a_hop_off_the_screen_goes_by_the_minimap_not_to_the_corner():
    """Trial 35: hop points off the screen were squeezed onto its edge,
    and the Scouts were sent to the corner (30, 730)."""
    st, io = trial.State(), StubIO()
    st.air_keys = ["9"]
    st.dogfight_cam = (4000, 2000)
    far = trial.live.on_screen(4000 - 40 * 32, 2000 + 20 * 32, st.dogfight_cam)
    trial.order_fleet(io, st, far)
    x, y, button = io.clicks[-1]
    assert button == "right" and (x, y) != (30, 730)
    m = trial.live.MINIMAP
    assert m["left"] <= x < m["left"] + m["width"] and y >= m["top"]


def test_before_a_hit_every_parked_scout_is_keyed_afresh(monkeypatch):
    """Trial 36: an unkeyed squadron sat at the parking spot, and the
    dogfight's camera jumped between it and the keyed one. Before a hit
    the parked Scouts are boxed a dozen at a time onto 9, 0, 8 (Ctrl),
    each keyed box stepping aside. Trial 37: a key holding the Moscow
    gun is pressed first and the box added to it (Shift + drag), so the
    gun stays on it and is never picked again."""
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 6, "ha": trial.MOSCOW_HA}]
    st.air_keys = ["9"]
    st.ha_keys = {"9", "0", "8"}
    trial.air_stats(io, st)                       # parked
    io.shot = lambda label, keep=True: label
    io.drag = lambda *box: pytest.fail("a plain box would drop the gun")
    shift_boxes = []
    io.drag_with = lambda held, *box: shift_boxes.append((held, io.keys[-1]))
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    bunches = iter([[(900, 400), (950, 420)], [(1200, 400)], []])
    monkeypatch.setattr(trial, "gold_on_screen", lambda pic, x, y, r: next(bunches))
    counts = iter([12, 5])                        # each with its gun
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: next(counts))
    monkeypatch.setattr(trial, "scouts_picked",
                        lambda io_, st_, n, guns=0: (n, guns))
    monkeypatch.setattr(trial, "trim_selection", lambda io_, keep, st_=None: keep)
    monkeypatch.setattr(trial, "pick_ha", lambda *a: pytest.fail("picked again"))
    assert trial.regroup_fleet(io, st) == 15
    assert shift_boxes == [("shift", "9"), ("shift", "0")]
    assert [e["key"] for e in st.fleet] == ["9", "0"]
    assert [e["scouts"] for e in st.fleet] == [trial.FLEET_SIZE, 4]
    assert not any(e["ha_dead"] for e in st.fleet)
    assert ("ctrl", "9") in io.combos and ("ctrl", "0") in io.combos
    assert st.ha_keys == {"9", "0", "8"}         # 8 still has it: opened later
    assert st.air_keys == ["9", "0"]
    assert trial.open_fleet_key(io, st) and st.fleet[-1]["key"] == "8"
    assert not st.fleet[-1]["new"] and not st.fleet[-1]["ha_dead"]
    # not while the fleet is out
    trial.set_air_state(io, st, "with the army", "out")
    assert trial.regroup_fleet(io, st) == 0


def fake_panel(monkeypatch, kinds):
    """A bottom panel whose pictures are `kinds` ("scout", "gun",
    "other"); a Shift + click on a picture takes that unit out."""
    sel = list(kinds)
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: len(sel))
    monkeypatch.setattr(trial, "frame_kinds",
                        lambda st_, pic, n: list(sel) if len(sel) >= 2 else None)
    monkeypatch.setattr(trial, "picked_are_scouts",
                        lambda io_, st_, n: all(k == "scout" for k in sel))

    def click_with(held, x, y):
        for i in range(len(sel)):
            x0, y0, x1, y1 = trial._frame_box(i, len(sel))
            if x0 <= x <= x1 and y0 <= y <= y1:
                del sel[i]
                return
    return sel, click_with


def test_trimming_never_takes_the_gun_out(monkeypatch):
    """Trial 37: the bot clicked the Heavy Artillery's picture to drop it."""
    st, io = trial.State(), StubIO()
    st.scout_frame = "learnt"
    sel, io.click_with = fake_panel(monkeypatch, ["scout"] * 5 + ["gun"])
    io.shot = lambda label, keep=True: label
    assert trial.trim_selection(io, 3, st) == 3
    assert sel == ["scout", "scout", "gun"]


def test_ground_units_picked_with_scouts_go_but_never_the_gun(monkeypatch):
    st, io = trial.State(), StubIO()
    st.scout_frame, st.ha_frame = "learnt", "learnt"
    sel, io.click_with = fake_panel(monkeypatch, ["gun", "scout", "other", "scout",
                                             "other"])
    io.shot = lambda label, keep=True: label
    assert trial.scouts_picked(io, st, 5) == (3, 1)
    assert sel == ["gun", "scout", "scout"]
    # before the gun's picture is learnt: nothing is taken out
    st.ha_frame = None
    sel, io.click_with = fake_panel(monkeypatch, ["scout", "other", "scout"])
    assert trial.scouts_picked(io, st, 3) is None and len(sel) == 3
    assert trial.scouts_picked(io, st, 3, guns=1) == (3, 1)   # a key's own gun


def test_the_gun_s_picture_is_learnt_from_a_pressed_key(monkeypatch):
    st, io = trial.State(), StubIO()
    st.scout_frame = "learnt"
    st.ha_keys = {"9"}
    e = {"key": "9", "scouts": 2, "ha_dead": False}
    monkeypatch.setattr(trial, "frame_kinds",
                        lambda st_, pic, n: ["other", "scout", "scout"])
    monkeypatch.setattr(trial, "_crop", lambda pic, box: ("crop", box))
    trial.learn_ha_frame(io, st, e, "pic", 3)
    assert st.ha_frame == ("crop", trial._frame_box(0, 3))


def test_a_key_that_holds_the_gun_is_never_given_it_again(monkeypatch):
    st, io = trial.State(), StubIO()
    st.ha_keys = {"9"}
    e = {"key": "9", "scouts": 4, "ha_dead": True}
    monkeypatch.setattr(trial, "pick_ha", lambda *a: pytest.fail("picked again"))
    assert not trial.replace_ha(io, st, e) and not e["ha_dead"]


def test_a_factory_s_new_tanks_are_seen_on_the_screen_and_sent(monkeypatch):
    """Trial 37: Factory 3 stands among Moscow's buildings, which the
    minimap reading leaves out: its tanks never left."""
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    cam = (6500, 1400)
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: cam)
    f = trial.place(m, "Factory 3")
    fx, fy = trial.live.on_screen(f["x"], f["y"], cam)
    monkeypatch.setattr(trial, "own_on_screen",
                        lambda pic: [(fx - 60, fy + 20), (fx + 40, fy + 50),
                                     (fx + 900, fy)])      # the last: too far
    io.shot = lambda label, keep=True: label
    boxes = []
    io.drag = lambda *box: boxes.append(box)
    io.card = lambda: "card"
    monkeypatch.setattr(trial.live, "units_selected", lambda card: True)
    monkeypatch.setattr(trial, "drop_scouts", lambda io_, st_, **k: 4)
    sent = []
    monkeypatch.setattr(trial, "to_mass", lambda io_, mapdata, xy, st_: sent.append(xy))
    assert trial.fetch_factory_ground(io, m, st, "Factory 3") == 4
    x0, y0, x1, y1 = boxes[0]
    assert x0 <= fx - 60 and x1 >= fx + 40 and x1 < fx + 900
    assert sent == [(f["x"], f["y"])]


class ParkWatch:
    def __init__(self, ours=(), allies=(), axis=()):
        self.ours, self.allies, self.axis = set(ours), set(allies), set(axis)

    def units(self, picture):
        return set(self.ours)

    def others(self, picture, slots):
        return set(self.axis) if slots == trial.AXIS else set(self.allies)


def test_the_fleet_waits_by_a_beacon_with_friends_not_in_the_mass(monkeypatch):
    """Trial 37: the air sat in the way at the massing place; it waits by
    a nearby city beacon with brown or allied troops by it."""
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    default = trial.fleet_spot()
    beacons = [p for p in m["places"] if trial.is_beacon(p["name"])]
    berlin = trial.place(m, trial.TARGETS[0])

    def ok(p):
        d = math.hypot(p["x"] - trial.MASS[0], p["y"] - trial.MASS[1]) / 32
        mass_front = math.hypot(trial.MASS[0] - berlin["x"],
                                trial.MASS[1] - berlin["y"]) / 32
        front = math.hypot(p["x"] - berlin["x"], p["y"] - berlin["y"]) / 32
        return trial.PARK_MIN <= d <= trial.PARK_MAX and \
            front >= mass_front - trial.PARK_FORWARD
    good = [p for p in beacons if ok(p)]
    assert good, "no beacon near the mass to test with"
    b = good[0]
    # no friends there: the fixed spot
    assert not trial.choose_park(io, ParkWatch(), m, st, "pic")
    assert trial.fleet_spot() == default
    # allied troops by a beacon: the fleet waits beside it
    io.t += trial.PARK_EVERY
    watch = ParkWatch(allies=blob((b["x"], b["y"]), 2))
    assert trial.choose_park(io, watch, m, st, "pic")
    assert trial.fleet_spot() == (b["x"] + trial.PARK_SIDE * 32, b["y"])
    # the Axis there: not that one
    io.t += trial.PARK_EVERY
    watch = ParkWatch(ours=blob((b["x"], b["y"]), 2),
                      axis=blob((b["x"], b["y"]), 1))
    assert trial.choose_park(io, watch, m, st, "pic")
    assert trial.fleet_spot() == default
    trial.State()                                 # a new game forgets it
    assert trial.fleet_spot() == default


# ------------------------------------------------ plan phase 1: where it is
from PIL import Image as _Image
import os as _os


def _data(name):
    return _Image.open(_os.path.join(_os.path.dirname(__file__), "data", name))


def test_scouts_and_the_artillery_are_told_by_their_small_pictures():
    """The owner's recording for phase 0: a key with six Scouts and the
    Heavy Artillery (second picture), one with four and it (third)."""
    seven, five = _data("fleet_key_7.jpg"), _data("fleet_key_5.jpg")
    assert trial.scout_pictures(seven) == (7, [0, 2, 3, 4, 5, 6])
    assert trial.scout_pictures(five) == (5, [0, 1, 3, 4])
    assert trial.live.frames_like(seven, 7, "artillery") == [1]
    assert trial.live.frames_like(five, 5, "artillery") == [2]


class FindIO(StubIO):
    """A fleet key shows its pictures; a click on a Scout's picture and
    Ctrl+C centre the view on the Scouts, a click on the artillery's on
    Moscow."""
    def __init__(self, keys):
        super().__init__()
        self.groups = keys              # key -> list of "scout"/"artillery"
        self.sel, self.one, self.centred_on = [], None, None
        self.combos = []
        self.shot = lambda label, keep=True: self

    def key(self, name):
        super().key(name)
        if name in self.groups:
            self.sel, self.one = list(self.groups[name]), None

    def sleep(self, s):
        self.t += s

    def click(self, x, y, button="left"):
        super().click(x, y, button)
        for i in range(len(self.sel)):
            x0, y0, x1, y1 = trial.live.frame_box(i, len(self.sel))
            if x0 <= x <= x1 and y0 <= y <= y1:
                self.one = self.sel[i]

    def combo(self, *keys):
        self.combos.append(keys)
        if keys == ("ctrl", "c"):
            self.centred_on = self.one


def find_setup(monkeypatch, keys, fleet_at=(150 * 32, 90 * 32)):
    io = FindIO(keys)
    st = trial.State()
    st.air_keys = list(keys)
    live = trial.live
    monkeypatch.setattr(live, "frames_shown",
                        lambda s: len(s.sel) if len(s.sel) >= 2 else 0)
    monkeypatch.setattr(live, "frames_like",
                        lambda s, n, kind: [i for i, k in enumerate(s.sel) if k == kind])
    monkeypatch.setattr(live, "camera_from_minimap",
                        lambda s: fleet_at if s.centred_on == "scout"
                        else (209 * 32, 50 * 32) if s.centred_on else None)
    # (gold lamps show at Moscow too: the gun centred is told by its buttons)
    monkeypatch.setattr(trial, "gold_on_screen",
                        lambda s, cx, cy, r: [(cx, cy)] if s.centred_on else [])
    monkeypatch.setattr(live, "gun_selected",
                        lambda s: s.centred_on == "artillery")
    return io, st


def test_the_fleet_is_found_by_a_scout_s_picture_and_ctrl_c(monkeypatch):
    """Phase 0 (the owner's recording): the key twice lands eleven to
    fifteen tiles off the Scouts, pulled by the artillery at Moscow; one
    Scout's picture clicked, then Ctrl+C, centres on it."""
    io, st = find_setup(monkeypatch, {"9": ["artillery"] + ["scout"] * 6})
    assert trial.where_is_fleet(io, st) == (150 * 32, 90 * 32)
    assert io.one == "scout" and ("ctrl", "c") in io.combos    # never the gun
    assert st.air.seen[0] == (150 * 32, 90 * 32) and st.air.finds == 1
    assert io.t - 100 < 1.0                                    # about half a second
    assert any("the fleet is at 150, 90" in l for l in io.lines)
    # the first key holds only its artillery: the next key's Scout
    io, st = find_setup(monkeypatch, {"9": ["artillery"],
                                      "0": ["scout", "artillery", "scout"]})
    assert trial.where_is_fleet(io, st) == (150 * 32, 90 * 32) and io.one == "scout"
    # no Scout on any key: nothing clicked, no Ctrl+C
    io, st = find_setup(monkeypatch, {"9": ["artillery"], "0": []})
    assert trial.where_is_fleet(io, st) is None and not io.combos


def test_after_a_find_the_mouse_is_off_the_panel(monkeypatch):
    """A picture's tooltip, with the mouse left on it, hides some of the
    pictures from the counts that follow (a key of twelve read as six):
    the mouse is moved off the panel once the Scout is centred."""
    io, st = find_setup(monkeypatch, {"9": ["artillery"] + ["scout"] * 6})
    moves = []
    io.hover = lambda x, y: moves.append(("hover", x, y))
    real = io.combo
    io.combo = lambda *keys: (moves.append(keys), real(*keys))
    assert trial.where_is_fleet(io, st) is not None
    after = moves[moves.index(("ctrl", "c")) + 1:]
    assert after and after[-1][0] == "hover"
    l, t, r, b = trial.live.GAME_AREA
    assert l < after[-1][1] < r and t < after[-1][2] < b


def test_a_single_fleet_key_is_not_pressed_twice_running(monkeypatch):
    """The key of what is selected already makes the game jump the view
    to it. One fleet key alone: pressed for the first order after the
    fleet was looked for, not again for the next."""
    st = trial.State()
    st.air_keys = ["9"]
    st.dogfight_cam = (4000, 2000)
    io = StubIO()
    trial.order_fleet(io, st, (900, 400))
    trial.order_fleet(io, st, (950, 420))
    assert io.keys.count("9") == 1 and len(io.clicks) == 2
    st.air_selected = False                 # (the fleet was looked for again)
    trial.order_fleet(io, st, (900, 400))
    assert io.keys.count("9") == 2
    st.air_keys = ["9", "0"]                # two keys take turns: always pressed
    io = StubIO()
    trial.order_fleet(io, st, (900, 400))
    trial.order_fleet(io, st, (900, 400))
    assert io.keys.count("9") == 2 and io.keys.count("0") == 2


def test_the_keys_pictures_are_read_at_every_find(monkeypatch):
    """Trial 42: the remembered picture was the gun's once the number on
    the key had changed, and a look 0.05 s after the key still showed the
    unit of before: a dogfight ended "out of sight" with seven Scouts
    alive. Now the pictures are read every time, a moment after the key."""
    io, st = find_setup(monkeypatch, {"9": ["artillery"] + ["scout"] * 3})
    assert trial.where_is_fleet(io, st) is not None
    shots = []
    io.shot = lambda label, keep=True: shots.append(label) or io
    io.groups["9"] = ["scout", "artillery", "scout", "scout", "scout"]   # the key has changed
    assert trial.where_is_fleet(io, st) is not None and io.one == "scout"
    assert shots[0] == "fleet-find"


def test_only_what_has_come_to_our_army_is_attacked(monkeypatch):
    """Trial 42: fifteen Scouts sent at two fighters over Germany's army
    lost nine in 13 s. Targets and enemies beyond our army's front are
    left alone."""
    import inspect
    src = inspect.getsource(trial.dogfight.steps)   # (the fight, as its steps)
    assert "STRIKE_REACH" in src and "beyond our army's front left alone" in src
    assert trial.LOITER_BACK >= 4 and trial.STRIKE_REACH <= 8
    m = trial.load_map()
    fleet = trial.CENTRED_AT
    far = (fleet[0] + 14 * 72, fleet[1])            # fourteen tiles off: past the front
    st, io = fight_setup(monkeypatch, [(fleet, [far])] * 400)
    front = trial.fleet_spot()
    monkeypatch.setattr(trial, "army_anchor", lambda w, pic, goal: front)
    monkeypatch.setattr(trial, "DOGFIGHT_TIME", 10)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    rights = [c for c in io.clicks if c[2] == "right"]
    assert all(c[0] < fleet[0] + 5 * 72 for c in rights)   # never out to it


def test_infantry_upgrades_start_by_themselves_in_the_first_seconds():
    """The best players' replays: infantry weapons and armor at 0:01 to
    0:06 in every game, and the next level at 1:37 to 2:18."""
    import inspect
    # (the script's steps are jobs since step 8.2 of docs/adaptive-plan.md:
    # the opening's order is the order of its jobs)
    from bot import russia_jobs
    opening = [j.name for j in russia_jobs.russia_jobs(None, trial.State()).prologue]
    assert opening.index("first upgrades") < opening.index("the gun's keys")
    assert "upgrade_step(" in inspect.getsource(russia_jobs._upgrades)
    assert "key_moscow_ha(" in inspect.getsource(russia_jobs._gun)
    assert trial.AUTO_UPGRADES == 2 and 100 <= trial.UPGRADE_TIME <= 130
    assert "st.upgrade_asked" in inspect.getsource(trial.upgrade_step)


def test_hops_keep_out_of_the_axis_turrets_reach():
    m = trial.load_map()
    turrets = trial.axis_turrets(m)
    assert len(turrets) >= 20
    tx, ty = turrets[0]
    spot = trial.off_turrets((tx + 2 * 32, ty + 1 * 32), m)
    assert all((spot[0] - x) ** 2 + (spot[1] - y) ** 2 >= (trial.AA_KEEP * 32 - 1) ** 2
               for x, y in turrets) or \
        (spot[0] - tx) ** 2 + (spot[1] - ty) ** 2 >= (trial.AA_KEEP * 32 - 1) ** 2
    far = (trial.MASS[0], trial.MASS[1])
    assert trial.off_turrets(far, m) == far


def test_with_nothing_near_the_fleet_waits_behind_the_front_by_a_move(monkeypatch):
    """The owner: nothing to shoot and the hit alive: the fleet loiters
    slightly behind the front. A plain move, no attack-move ahead."""
    m = trial.load_map()
    fleet = trial.CENTRED_AT
    st, io = fight_setup(monkeypatch, [(fleet, [])] * 400)
    front = (trial.MASS[0] - 30 * 32, trial.MASS[1])
    monkeypatch.setattr(trial, "army_anchor", lambda w, pic, goal: front)
    amoves = []
    monkeypatch.setattr(trial, "attack_move", lambda *a: amoves.append(a))
    monkeypatch.setattr(trial, "DOGFIGHT_TIME", 12)
    n = trial.dogfight(io, None, m, st, "Warsaw 200")
    assert n >= 1 and not amoves and "a" not in io.keys
    rights = [c for c in io.clicks if c[2] == "right"]
    assert rights and len(rights) <= 2 * 9          # one order a look, both keys


def test_the_artillery_centred_is_never_taken_for_the_fleet(monkeypatch):
    """Trial 41: the remembered picture had become the gun's, the view
    went to Moscow, gold lamps there passed for Scouts, and the bot
    stared at the Heavy Artillery for a minute."""
    io, st = find_setup(monkeypatch, {"9": ["artillery", "scout", "scout"]})
    trial.air_stats(io, st).scout_at["9"] = (0, 3)   # wrongly remembered: the gun
    assert trial.where_is_fleet(io, st) == (150 * 32, 90 * 32)
    assert io.one == "scout" and st.air.scout_at["9"] == (1, 3)


def test_far_outnumbered_the_fleet_keeps_back_and_picks_no_target(monkeypatch):
    """Trial 41: seven Scouts flew into the middle of Germany's army after
    a Battlecruiser and all were lost in 27 s. A crowd of his men by the
    fleet: the trade is against us, the fleet backs off away from them,
    and no target is attacked."""
    m = trial.load_map()
    fleet = trial.CENTRED_AT
    crowd = [(fleet[0] + 150 + 12 * i, fleet[1] + 8 * (i % 5)) for i in range(24)]
    st, io = fight_setup(monkeypatch, [(fleet, crowd)] * 400, counts=[7] * 50)
    monkeypatch.setattr(trial, "DOGFIGHT_TIME", 10)
    shot = []
    monkeypatch.setattr(trial, "attack_target",
                        lambda *a, **k: shot.append(1) or True)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert any(l.startswith("reflex: the trade against us: the trade is against us (")
               and "7 scout against " in l for l in io.lines)
    assert not shot and "a" not in io.keys
    rights = [c for c in io.clicks if c[2] == "right"]
    assert rights and all(c[0] < fleet[0] + 150 or c[1] > 800 for c in rights)   # never into them


def test_on_a_balkan_hit_the_air_waits_for_the_army_to_go_on_into_serbia(monkeypatch):
    """The owner (trial 41): on a Balkan hit the air takes a pause until
    most of the army has reached Romania and been sent on into Serbia."""
    import inspect
    src = inspect.getsource(trial.hit.steps)        # (the hit, as its steps)
    assert 'front_of(target) == "balks"' in src and "air_waits_serbia = True" in src
    src = inspect.getsource(trial.into_serbia)
    assert "air_waits_serbia" in src and "dogfight(" in src


def test_no_hit_east_while_our_troops_are_in_the_balkans(monkeypatch):
    from tests.test_trial import StubWatch, blob
    m = trial.load_map()
    st = trial.State()
    st.t0, st.balkan_start = 0.0, 0
    io = StubIO()
    io.shot = lambda label, keep=True: "pic"
    io.t = 500.0                                # the plan says north now
    assert trial.planned_front(500.0) == "north"
    ours = blob(trial.BALKS_POINT, 8) | blob(trial.MASS, 6)
    target = trial.choose_target(io, StubWatch(ours, set()), st, m)
    assert trial.team_rules.front_of(target) == "balks"
    assert any("still in the Balkans" in l for l in io.lines)
    io2 = StubIO()
    io2.shot = io.shot
    io2.t = 500.0
    target = trial.choose_target(io2, StubWatch(blob(trial.MASS, 6), set()), st, m)
    assert trial.team_rules.front_of(target) == "east"


def test_enemy_fighters_are_attacked_only_when_it_pays(monkeypatch):
    """The owner, 29 November 2026: by the trade. One of his fighters (a
    Messerschmitt, stronger than our Scout in this map) is worth more than
    one of ours, and numbers count. A trade ours: fighters first; about
    even: they are left alone; against us: nothing, the fleet keeps back."""
    io = StubIO()
    bc = {"kind": "battlecruiser", "xy": (1, 1)}
    f = [{"kind": "fighter", "xy": (i, 0)} for i in range(6)]
    out = trial.air_first(io, [bc] + f[:3], 8, False)          # 8 against 3
    assert [t["kind"] for t in out] == ["fighter"] * 3 + ["battlecruiser"]
    assert any("the trade is ours" in l and "they are attacked first" in l for l in io.lines)
    f = [{"kind": "fighter", "xy": (i, 0)} for i in range(7)]
    out = trial.air_first(io, [bc] + f, 8, False)              # 8 against 7: about even
    assert [t["kind"] for t in out] == ["battlecruiser"]
    assert trial.air_first(io, [bc] + f[:6], 3, True) is None   # 3 against 6
    assert any("the trade is not ours" in l and "the fleet keeps back" in l for l in io.lines)
    assert trial.air_first(io, [bc], 3, False) == [bc]          # no fighters: as before
    from bot import team
    assert "fighter" in team.TARGET_SCHEMA["properties"]["targets"]["items"][
        "properties"]["kind"]["enum"]


def test_the_fleet_flies_off_troops_about_to_be_boxed():
    """The owner, trial 43: over the army in Serbia the Scouts went into
    every box and were taken out one by one. Before the troops forward
    are boxed the fleet moves off them, toward home; not when it is
    parked, and not when it is somewhere else."""
    from bot import trial
    from eyes import live

    class IO:
        def __init__(self):
            self.keys, self.clicks, self.lines, self.t = [], [], [], 100.0
        def key(self, k): self.keys.append(k)
        def click(self, x, y, button="left"): self.clicks.append((x, y, button))
        def sleep(self, s): self.t += s
        def now(self): return self.t
        def log(self, text, quiet=False): self.lines.append(text)
    m = trial.load_map()
    st = trial.State()
    st.air_keys = ["9"]
    st.air_home = False
    troops = (150 * 32, 144 * 32)
    io = IO()
    trial.air_stats(io, st).seen = ((152 * 32, 140 * 32), io.now())
    assert trial.fleet_aside(io, m, st, troops) == 1
    assert io.keys == ["9"] and io.clicks[0][2] == "right"
    assert any("moved off the troops" in l for l in io.lines)
    # toward home from the troops, not toward the enemy
    hx, hy = st.fleet_spot
    d0 = (troops[0] - trial.MASS[0]) ** 2 + (troops[1] - trial.MASS[1]) ** 2
    assert (hx - trial.MASS[0]) ** 2 + (hy - trial.MASS[1]) ** 2 < d0
    assert trial.fleet_aside(io, m, st, troops) == 0        # not again at once
    io = IO()
    st.aside_at = -1e9
    trial.air_stats(io, st).seen = ((60 * 32, 60 * 32), io.now())
    st.fleet_spot = None
    assert trial.fleet_aside(io, m, st, troops) == 0 and not io.keys   # elsewhere
    st.air_home = True
    trial.air_stats(io, st).seen = ((152 * 32, 140 * 32), io.now())
    assert trial.fleet_aside(io, m, st, troops) == 0 and not io.keys   # parked


class ScreenPic:
    """A stand-in for a whole screen: the dogfight reads the enemy off it."""
    size = tuple(trial.live.SCREEN)


def strike_setup(monkeypatch, readings, counts=None):
    fleet = trial.live.CENTRE
    st, io = fight_setup(monkeypatch, [(fleet, [])] * 400, counts)
    io.shot = lambda label, keep=True: ScreenPic()
    seq = iter(readings)
    monkeypatch.setattr(trial.foes, "read",
                        lambda pic, skip=(), ship_skip=None: next(seq, trial.foes.Reading()))
    return st, io


def test_the_fleet_goes_for_battlecruisers_that_nothing_covers(monkeypatch):
    """The owner, after trial 45: red's Battlecruisers hung over the
    battle with no marines under them and no fighters beside them, and
    brown's Scouts kept back or went home. Now they are attacked when the
    trade is ours (each ship worth more than four Scouts): an attack order
    on the ships, again every second or two; the fleet is not called home
    for want of ground under it meanwhile, nor because the ships are not
    read at every look."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    ship = (fleet[0] - 420, fleet[1] - 60, 4)
    looks = [Reading([ship], []), Reading(), Reading([ship], [])] * 60 + [Reading()] * 300
    st, io = strike_setup(monkeypatch, looks)
    monkeypatch.setattr(trial, "ground_cover", lambda w, pic, xy: (0, 60))
    watch = CoverWatch(set(), set())
    trial.dogfight(io, watch, m, st, "Warsaw 200")
    said = [l for l in io.lines if "4 Battlecruisers seen, 0 men round them, 20 Scouts of ours: "
            "the trade is ours (" in l]
    assert said and said[0].endswith("the fleet goes for them")
    attacks = [c for c in io.clicks if c[2] == "left"
               and abs(c[0] - ship[0]) < 3 and abs(c[1] - ship[1]) < 3]
    assert len(attacks) >= 6 and io.keys.count("a") >= 6        # on both keys, again and again
    first = io.clicks.index(attacks[0])
    assert not any(c[2] == "right" for c in io.clicks[first:first + 12])   # no hops in between
    assert st.air.strikes >= 3
    assert not any("too little of our ground army" in l for l in io.lines[:3])


def test_the_fleet_reads_no_battlecruiser_on_the_map_s_wrecks(monkeypatch):
    """Norway's trial 62: the wreck by Finland's factory, in Germany's
    red, has a ship's red panels and row of lights. Over it the fleet
    leaves the map's wrecks out of its reading of ships (round the place
    the find read off the minimap), and our own buildings out of all of
    it: even with no floor for a ship's hull, no ship is read there."""
    m = trial.load_map()
    pic = Image.open(os.path.join(DATA, "foes_wreck_trial62.jpg")).convert("RGB")
    at = live.camera_from_minimap(pic)
    st, io = fight_setup(monkeypatch, [])
    monkeypatch.setattr(trial, "sense_fight", lambda p, guess, skip=(): (live.CENTRE, []))
    io.shot = lambda label, keep=True: pic
    monkeypatch.setattr(trial, "where_is_fleet", lambda io_, st_, quiet=False: at)
    monkeypatch.setattr(trial.foes, "HULL_LEAST", 0)     # (its grey taken for a hull)
    monkeypatch.setattr(trial, "DOGFIGHT_TIME", 3)      # (a few looks are enough)
    real, asked = trial.foes.read, []

    def read(p, skip=(), ship_skip=None):
        seen = real(p, skip, ship_skip=ship_skip)
        asked.append((skip, ship_skip, seen.ships))
        return seen
    monkeypatch.setattr(trial.foes, "read", read)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert asked
    lamps = trial.own_buildings_on_screen(trial.view_centred_on(at))
    for skip, ship_skip, ships in asked:
        assert ships == 0
        assert skip == lamps and ship_skip == lamps + trial.wrecks_on_camera(m, at)
    assert real(pic, lamps).ships == 1                  # (without the wrecks' circles)


def test_the_fleet_holds_off_battlecruisers_with_men_under_them(monkeypatch):
    """Two ships over a crowd of his men, and eight Scouts: the trade is
    not ours, the fleet holds off (with twenty it would be)."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    ship = (fleet[0] - 420, fleet[1] - 60, 2)
    men = [(ship[0] + 12 * i - 150, ship[1] + 90, 1) for i in range(30)]
    st, io = strike_setup(monkeypatch, [Reading([ship], men)] * 30 + [Reading()] * 300,
                          counts=[8] * 40)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert any("the trade is not ours" in l and l.endswith("the fleet holds off")
               for l in io.lines)
    assert not any(c[2] == "left" and abs(c[0] - ship[0]) < 3 for c in io.clicks)
    assert st.air.strikes == 0


def test_the_fleet_holds_off_battlecruisers_beside_a_standing_gun(monkeypatch):
    """Trial 47: both strikes went for ships beside a German bunker or
    turret. Five Scouts on two ships: with a turret of his beside them,
    that the minimap still shows, the trade is not ours and the fleet
    holds off; once its place shows none of his colours, it goes."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    ship = (fleet[0] - 420, fleet[1] - 60, 2)
    cam = trial.view_centred_on(trial.fleet_spot())
    gun = trial.screen_to_map(ship[0] - 3 * 72, ship[1] + 72, cam)
    monkeypatch.setattr(trial, "axis_guns", lambda mapdata: [gun])
    monkeypatch.setattr(trial, "axis_turrets", lambda mapdata: [gun])
    looks = [Reading([ship], [])] * 30 + [Reading()] * 300
    st, io = strike_setup(monkeypatch, looks, counts=[6] * 40)
    trial.dogfight(io, CoverWatch(set(), blob_at(gun, 9)), m, st, "Warsaw 200")
    assert any("1 turret" in l and "the trade is not ours" in l for l in io.lines)
    assert not any(c[2] == "left" and abs(c[0] - ship[0]) < 3 for c in io.clicks)
    assert st.air.strikes == 0
    # the same, with the gun gone from the minimap
    st, io = strike_setup(monkeypatch, looks, counts=[6] * 40)
    monkeypatch.setattr(trial, "ground_cover", lambda w, pic, xy: (0, 60))
    trial.dogfight(io, CoverWatch(set(), set()), m, st, "Warsaw 200")
    assert any("the trade is ours" in l and l.endswith("the fleet goes for them") for l in io.lines)
    assert st.air.strikes >= 1


def test_a_strike_ends_when_half_the_scouts_are_lost(monkeypatch):
    """The owner's rule stands while striking: with half the Scouts dead
    they go home."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    ship = (fleet[0] - 420, fleet[1] - 60, 3)
    st, io = strike_setup(monkeypatch, [Reading([ship], [])] * 400, counts=[20, 18, 9])
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert any("half the Scouts lost" in l for l in io.lines)
    assert st.air.state == "parked"


def test_between_finds_the_fleet_is_followed_on_one_picture():
    """Hands (step 5): on trial 47's picture of a dogfight, the fleet's
    gold is found near where Ctrl+C put it; the view is told unmoved by
    the minimap; gold far from where the fleet was is not taken for it
    (Germany's fighters are gold Scouts too)."""
    import os
    from PIL import Image
    pic = Image.open(os.path.join(os.path.dirname(__file__), "data",
                                  "foes_strike_bunker_trial47.jpg")).convert("RGB")
    view = trial.live.camera_from_minimap(pic)
    assert trial.same_view(pic, view)
    assert not trial.same_view(pic, (view[0] + 3 * 32, view[1]))     # moved three tiles
    assert not trial.same_view(pic, None)
    lamps = trial.own_buildings_on_screen(view)
    fleet, _ = trial.sense_fight(pic, trial.CENTRED_AT, lamps)
    assert trial.near_point(fleet, trial.CENTRED_AT, trial.TRACK_REACH)
    assert trial.near_point(fleet, trial.CENTRED_AT, trial.TRACK_KEEP)
    # from where the fleet was a hop away, it is followed to the same place
    nearby, _ = trial.sense_fight(pic, (fleet[0] + 140, fleet[1]), lamps)
    assert trial.near_point(nearby, fleet, 5)
    # looked for far from where it was, other gold is found, too far to be taken
    far = (300, 300)
    other, _ = trial.sense_fight(pic, far, lamps)
    assert other is not None and not trial.near_point(other, far, trial.TRACK_REACH)


def test_quick_looks_between_finds_and_hops_kept_apart(monkeypatch):
    """With one picture a look between finds by Ctrl+C (REFIND_EVERY),
    the dogfight is never blind for long; the hops still come no closer
    than HOP_EVERY (each new move stops the Scouts firing)."""
    from PIL import Image
    m = trial.load_map()
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 9 * 72 // 2, fleet[1])          # about 4.5 tiles off
    looks = [(fleet, [enemy])] * 400 + [(fleet, [])] * 200
    st, io = fight_setup(monkeypatch, looks)
    monkeypatch.setattr(trial, "HOP_EVERY", 1.2)
    # (a picture, but not a whole screen: the enemy comes from the
    # scripted looks, not from reading it)
    screen = Image.new("RGB", (100, 100))
    io.shot = lambda label, keep=True: screen
    monkeypatch.setattr(trial, "same_view", lambda pic, view: True)
    finds = []
    monkeypatch.setattr(trial, "where_is_fleet",
                        lambda io_, st_, quiet=False: finds.append(io_.now()) or trial.fleet_spot())
    timed = []
    plain = io.click
    io.click = lambda x, y, button="left": (timed.append((io.t, button)), plain(x, y, button))
    trial.dogfight(io, None, m, st, "Warsaw 200")
    a = st.air
    assert a.quick_looks >= 20
    gaps = [b - a_ for a_, b in zip(finds, finds[1:])]
    assert gaps and min(gaps) >= trial.REFIND_EVERY - 0.2      # Ctrl+C no more often
    assert a.blind < 1.0                                       # never a whole second blind
    # (an order is a click for each fleet key, a moment apart)
    hops = []
    for t in sorted(t for t, button in timed if button == "right"):
        if not hops or t - hops[-1] > 0.3:
            hops.append(t)
    assert len(hops) >= 5
    assert min(b - a_ for a_, b in zip(hops, hops[1:])) >= trial.HOP_EVERY - 1e-6


def test_a_fleet_key_found_empty_twice_is_left_out_of_the_orders_and_said():
    """Hands (step 5): no order lost without the log saying so. A key
    whose Scouts are all gone took a key press and a click for nothing at
    every order; found empty at two counts in a row it is left out, once
    said, and taken back as soon as a count finds Scouts on it again."""
    st = trial.State()
    st.air_keys = ["9", "0"]
    st.dogfight_cam = (4000, 2000)
    io = StubIO()
    st.key_empty = {"0": 1}                  # one count only: still ordered
    trial.order_fleet(io, st, (900, 400))
    assert io.keys == ["9", "0"] and len(io.clicks) == 2
    st.key_empty = {"0": 2}
    io = StubIO()
    trial.order_fleet(io, st, (900, 400))
    trial.order_fleet(io, st, (950, 400))
    assert io.keys == ["9"] and len(io.clicks) == 2        # the one key, pressed once
    assert sum("key 0 has held no Scout" in l for l in io.lines) == 1
    io = StubIO()
    assert trial.attack_target(io, st, {"kind": "battlecruiser", "xy": (4000, 2000)}, (4000, 2000))
    assert io.keys == ["9", "a"]
    st.key_empty = {"0": 0}                  # Scouts on it again
    io = StubIO()
    trial.order_fleet(io, st, (900, 400))
    assert io.keys == ["9", "0"]
    st.key_empty = {"9": 3, "0": 3}          # none left anywhere: every key, as before
    io = StubIO()
    trial.order_fleet(io, st, (900, 400))
    assert io.keys == ["9", "0"]


# ------------------------------------------------------------ reflexes (phase 3c)
def reflex_fight(monkeypatch, panel=(), counts=None, reading=None, looks=None):
    """A simulated fight with quick looks on whole-screen pictures: the
    panel's count of the selected key's Scouts and the enemy read off
    the picture are scripted."""
    from PIL import Image
    from eyes.foes import Reading
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 9 * 72 // 2, fleet[1])
    # (a minute of quick looks: the fight runs to its time with the enemy near)
    st, io = fight_setup(monkeypatch, looks or [(fleet, [enemy])] * 3000, counts)
    monkeypatch.setattr(trial, "HOP_EVERY", 1.2)
    screen = Image.new("RGB", tuple(trial.live.SCREEN))
    io.shot = lambda label, keep=True: screen
    monkeypatch.setattr(trial, "same_view", lambda pic, view: True)
    monkeypatch.setattr(trial.live, "camera_from_minimap", lambda pic: (4000, 2000))
    seq = iter(panel)
    monkeypatch.setattr(trial.live, "frames_shown", lambda pic: next(seq, 5))
    monkeypatch.setattr(trial.live, "move_shown", lambda pic: True)
    # (the enemy near the fleet is read off the picture: a man 4.5 tiles off)
    near = Reading([], [(enemy[0], enemy[1], 1)])
    monkeypatch.setattr(trial.foes, "read", lambda pic, skip=(), ship_skip=None: reading or near)
    return st, io


def test_the_trade_against_us_backs_the_fleet_off_and_it_waits(monkeypatch):
    """The owner: 5 Scouts against his 10 fighters cannot trade one for
    one. On the second look that shows it, the reflex backs the fleet off,
    away from them, and for TRADE_HOLD seconds it does not hop toward him:
    it waits for another opening. The log says the trade in words."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    many = Reading([], [], [(fleet[0] + 150, fleet[1], 10)])
    st, io = reflex_fight(monkeypatch, counts=[5] * 40, reading=many)
    clicks, said = [], []
    real_click, real_log = io.click, io.log

    def click(x, y, button="left"):
        clicks.append((io.t, x, y, button))
        real_click(x, y, button=button)

    def log(text):
        said.append((io.t, text))
        real_log(text)
    io.click, io.log = click, log
    trial.dogfight(io, None, m, st, "Warsaw 200")
    fired = [(t, l) for t, l in said if l.startswith("reflex: the trade against us: ")]
    assert fired and fired[0][1].startswith(
        "reflex: the trade against us: the trade is against us (0.3): 5 scout against "
        "10 messerschmitt: we would lose 5 scout (5.0), they 1 messerschmitt (")
    assert ", waiting for another opening (" in fired[0][1]
    t0 = fired[0][0]
    after = [c for c in clicks if c[0] >= t0 and c[3] == "right"]
    assert after and after[0][1] < fleet[0]                   # away from them
    hold = [c for c in clicks if t0 < c[0] < t0 + trial.TRADE_HOLD - 0.01 and c[3] == "right"]
    assert not any(c[1] > fleet[0] for c in hold)              # no hop toward him meanwhile


def test_a_fight_the_trade_wins_is_taken(monkeypatch):
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    few = Reading([], [], [(fleet[0] + 150, fleet[1], 3)])
    st, io = reflex_fight(monkeypatch, counts=[8] * 40, reading=few)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert not any(l.startswith("reflex: the trade against us") for l in io.lines)


def test_one_look_against_us_is_no_reason(monkeypatch):
    """Two looks running must agree: a picture that shows many fighters
    between pictures that show few (a misread) is no reason to back off."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    many = Reading([], [], [(fleet[0] + 150, fleet[1], 10)])
    few = Reading([], [], [(fleet[0] + 150, fleet[1], 1)])
    st, io = reflex_fight(monkeypatch, counts=[5] * 40, reading=few)
    looks = iter([many, few] * 2000)
    monkeypatch.setattr(trial.foes, "read", lambda pic, skip=(), ship_skip=None: next(looks))
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert not any(l.startswith("reflex: the trade against us") for l in io.lines)


def test_turrets_by_the_fleet_that_would_cost_a_scout_are_a_trade_against_us(monkeypatch):
    """Three turrets of his seen standing by the fleet, and only a man of
    his there to shoot: a Scout lost for a marine; the fleet goes back out
    of their reach."""
    m = trial.load_map()
    st, io = reflex_fight(monkeypatch)
    fleet_xy = trial.fleet_spot()
    guns = [(fleet_xy[0] + 4 * 32, fleet_xy[1] + dy * 32) for dy in (-1, 0, 1)]
    monkeypatch.setattr(trial, "guns_standing", lambda w, pic, mapdata: (guns, guns))
    monkeypatch.setattr(trial, "axis_turrets", lambda mapdata: guns)
    sent = []
    real = trial.order_fleet
    monkeypatch.setattr(trial, "order_fleet", lambda io_, st_, point, hold=False:
                        (sent.append(point), real(io_, st_, point, hold)))
    trial.dogfight(io, None, m, st, "Warsaw 200")
    fired = [l for l in io.lines if l.startswith("reflex: the trade against us")]
    assert fired and "3 turret" in fired[0] and "the trade is against us (" in fired[0]
    assert "we would lose 1 scout (1.0), they 1 marine (0.1)" in fired[0]
    cam = trial.view_centred_on(fleet_xy)
    first = trial.screen_to_map(sent[0][0], sent[0][1], cam)
    assert all(((first[0] - gx) ** 2 + (first[1] - gy) ** 2) ** 0.5 >= trial.AA_KEEP * 32
               for gx, gy in guns)


def test_a_turret_by_the_fleet_that_costs_no_scout_is_no_trade_against_us(monkeypatch):
    """The owner, 5 December 2026: "No hull damage should not count". One
    turret of his by the fleet and a man of his there to shoot: the man
    dies and no Scout does, so the trade is ours and the fleet is not
    backed off. While the hull's hurt counted this was a trade against us
    (0.5: a quarter of a Scout's hull for a marine), and the fleet went
    back out of the turret's reach."""
    m = trial.load_map()
    st, io = reflex_fight(monkeypatch)
    fleet_xy = trial.fleet_spot()
    gun = (fleet_xy[0] + 4 * 32, fleet_xy[1])
    monkeypatch.setattr(trial, "guns_standing", lambda w, pic, mapdata: ([gun], [gun]))
    monkeypatch.setattr(trial, "axis_turrets", lambda mapdata: [gun])
    q, said = trial.air_trade(5, {"marine": 1, "turret": 1})
    assert q == 99.0 and "we would lose none (0.0), they 1 marine (0.1)" in said
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert not any(l.startswith("reflex: the trade against us") for l in io.lines)
    assert not trial.shot_at_for_nothing(5, {"marine": 1, "turret": 1})


def test_a_gun_by_the_fleet_with_nothing_to_shoot_is_stepped_back_from(monkeypatch):
    """One turret of his by the fleet and nothing of his there to shoot:
    no Scout dies in the seconds of pulling out, so the trade is even
    (1.0) now that the hull's hurt is no loss; but nothing is to be
    gained there and the hulls only wear down, so the fleet still goes
    back out of the turret's reach, as it did before 5 December 2026
    (the bench: thirteen such looks in four of Russia's games)."""
    from eyes.foes import Reading
    m = trial.load_map()
    st, io = reflex_fight(monkeypatch, reading=Reading([], []))
    fleet_xy = trial.fleet_spot()
    gun = (fleet_xy[0] + 4 * 32, fleet_xy[1])
    monkeypatch.setattr(trial, "guns_standing", lambda w, pic, mapdata: ([gun], [gun]))
    monkeypatch.setattr(trial, "axis_turrets", lambda mapdata: [gun])
    assert trial.air_trade(5, {"turret": 1})[0] == 1.0 == trial.TRADE_KEEP
    assert trial.shot_at_for_nothing(5, {"turret": 1})
    assert not trial.shot_at_for_nothing(5, {"tank": 1})    # (it cannot shoot up)
    assert not trial.shot_at_for_nothing(0, {"turret": 1})
    sent = []
    real = trial.order_fleet
    monkeypatch.setattr(trial, "order_fleet", lambda io_, st_, point, hold=False:
                        (sent.append(point), real(io_, st_, point, hold)))
    trial.dogfight(io, None, m, st, "Warsaw 200")
    fired = [l for l in io.lines if l.startswith("reflex: the trade against us")]
    assert fired and "shot at with nothing to gain" in fired[0] and "1 turret" in fired[0]
    cam = trial.view_centred_on(fleet_xy)
    first = trial.screen_to_map(sent[0][0], sent[0][1], cam)
    assert ((first[0] - gun[0]) ** 2 + (first[1] - gun[1]) ** 2) ** 0.5 >= trial.AA_KEEP * 32


def test_a_gun_only_hidden_under_the_view_s_rectangle_is_no_sign(monkeypatch):
    """A gun whose place lies under the view's rectangle cannot be told
    standing or not: the moves keep off it, but the trade does not count it."""
    m = trial.load_map()
    st, io = reflex_fight(monkeypatch)
    fleet_xy = trial.fleet_spot()
    gun = (fleet_xy[0] + 4 * 32, fleet_xy[1])
    monkeypatch.setattr(trial, "guns_standing", lambda w, pic, mapdata: ([gun], []))
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert not any(l.startswith("reflex: the trade against us") for l in io.lines)


def test_no_hop_toward_him_where_the_trade_is_not_ours(monkeypatch):
    """His fighters stand beyond a man of his near the fleet: the fight by
    the fleet is ours, but the hop toward that man would take the fleet
    among the fighters, where it is not: no hop, a wait for another opening."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    beyond = Reading([], [(fleet[0] + 324, fleet[1], 1)], [(fleet[0] + 520, fleet[1], 10)])
    st, io = reflex_fight(monkeypatch, counts=[5] * 40, reading=beyond)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert any(l.startswith("dogfight: no hop toward him: the trade there is not ours (")
               and l.endswith("waiting for another opening") for l in io.lines)
    assert not any(c[2] == "right" and c[0] > fleet[0] + 20 for c in io.clicks)


def test_a_strike_worth_the_trade_comes_before_the_trade_against_us(monkeypatch):
    """The plan's order: a strike on a Battlecruiser that the trade says
    is worth it goes first; the trade against us is weighed after it
    (here his fighters are by the fleet, too far from the ship to cover it)."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    both = Reading([(fleet[0] - 600, fleet[1], 1)], [], [(fleet[0] + 300, fleet[1], 9)])
    st, io = reflex_fight(monkeypatch, counts=[8] * 40, reading=both)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert st.air_reflexes.fired["a Battlecruiser uncovered"] >= 1
    assert not st.air_reflexes.fired["the trade against us"]
    # with no ship in view the trade against us is answered
    alone = Reading([], [], [(fleet[0] + 300, fleet[1], 9)])
    st, io = reflex_fight(monkeypatch, counts=[8] * 40, reading=alone)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert st.air_reflexes.fired["the trade against us"] >= 1


def test_a_strike_on_a_battlecruiser_is_said_as_a_reflex(monkeypatch):
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    ship = (fleet[0] - 420, fleet[1] - 60, 4)
    looks = [Reading([ship], []), Reading(), Reading([ship], [])] * 30 + [Reading()] * 300
    st, io = strike_setup(monkeypatch, looks)
    monkeypatch.setattr(trial, "ground_cover", lambda w, pic, xy: (0, 60))
    trial.dogfight(io, CoverWatch(set(), set()), m, st, "Warsaw 200")
    noted = [l for l in io.lines if l.startswith("reflex: a Battlecruiser uncovered")]
    assert noted and "the fleet goes for it" in noted[0]
    assert st.air_reflexes.fired["a Battlecruiser uncovered"] >= 1


# --------------------------------- his aircraft over our army: the fight
def army_fight_setup(monkeypatch, readings, counts=None):
    """A fleet of twenty by its parking spot, our troops' middle two
    tiles east of it, and what the eye reads at each look."""
    st, io = strike_setup(monkeypatch, readings, counts)
    fleet = trial.live.CENTRE
    cam = trial.view_centred_on(trial.fleet_spot())
    fleet_xy = trial.screen_to_map(fleet[0], fleet[1], cam)
    over = (fleet_xy[0] + 2 * 32, fleet_xy[1])
    st.battle = trial.Battle("Warsaw 200", io.t)
    return st, io, fleet, over


def waiting_place(m, over):
    return trial.off_guns(trial.off_turrets(
        trial.toward(over, trial.MASS, trial.LOITER_BACK), m), m, guns=())


def test_his_aircraft_over_our_troops_with_a_trade_that_is_ours_start_the_fight(monkeypatch):
    """The owner, 11 December 2026: "yes the bot should control the
    fighters to fight them." Where the steering's look at the middle of
    our troops shows his aircraft and the trade is ours, the dogfight is
    begun there in place of the plain move: over that spot, for
    ARMY_FIGHT_TIME seconds at most. Not again before the ground has had
    the hands for ARMY_FIGHT_REST seconds; and with fewer Scouts, the
    trade not ours, the fleet holds back as before (the test above)."""
    from tests.test_trial import StubWatch
    m = trial.load_map()
    pic, front = munich_look("a")           # (ten of his fighters on it)
    fights = []

    def fight(io_, watch_, m_, st_, target, over=None, limit=None):
        fights.append((target, over, limit))
        io_.t += 12                         # (it lasted twelve seconds)
        return 5
    monkeypatch.setattr(trial, "dogfight", fight)
    monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, spot: (4, pic))
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: 36)
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": k, "scouts": 12, "ha": None} for k in "908"]
    st.air_keys = list("908")
    st.battle = trial.Battle("Factory 7", io.t - 100)
    st.battle.front = front
    st.air_home = False
    st.air_guard_last = st.air_guard_most = 36
    st.air_guard_at = io.t                  # (counted just now: 36)
    c, r = (int(v) for v in live.to_drawn(*front))
    watch = StubWatch({(c + i, r + j) for i in range(-3, 4)
                       for j in range(-3, 4)}, set())
    army = trial.middle(trial.near(trial.forward_units(watch.units(None), m), front, 14))
    spot = trial.steer_fleet(io, watch, m, st, None)
    assert fights == [("Factory 7", army, trial.ARMY_FIGHT_TIME)] and spot == army
    assert st.air_guard_last is None        # (the guard counts afresh after it)
    assert not io.keys and not io.clicks    # no plain move of the steering's own
    said = [l for l in io.lines if "his aircraft are over our troops" in l]
    assert len(said) == 1 and "the trade is ours" in said[0] and "messerschmitt" in said[0]
    assert st.army_fights == 1
    # the next look, while the ground has its turn: no second fight yet
    io.t += trial.AIR_LOOK_EVERY + 1
    assert io.t - st.army_fight_at < trial.ARMY_FIGHT_REST
    st.fleet_spot = army                    # (the fleet is still over them)
    trial.steer_fleet(io, watch, m, st, None)
    assert len(fights) == 1 and not io.keys
    # and once it has had it, his aircraft still there: again
    io.t += trial.ARMY_FIGHT_REST
    trial.steer_fleet(io, watch, m, st, None)
    assert len(fights) == 2


def test_no_fight_is_begun_from_a_spot_the_fleet_was_just_held_back_to(monkeypatch):
    """The trade at the middle of our troops is not ours, and four tiles
    back the picture shows fewer of his and a trade that is: the fleet
    waits there (the owner: "they should wait behind the army"), by a
    plain move; no fight is begun."""
    from tests.test_trial import StubWatch
    m = trial.load_map()
    pic, front = munich_look("a")
    monkeypatch.setattr(trial, "dogfight", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(trial, "enemy_near_fleet", lambda io_, spot: (4, pic))
    monkeypatch.setattr(trial, "fleet_left", lambda io_, st_: 12)
    trades_said = iter([(0.5, "twelve of his"), (3.0, "three of his")])
    monkeypatch.setattr(trial, "steer_trade", lambda *a: next(trades_said))
    st, io = trial.State(), StubIO()
    st.fleet = [{"key": "9", "scouts": 12, "ha": None}]
    st.air_keys = ["9"]
    st.battle = trial.Battle("Factory 7", io.t - 100)
    st.battle.front = front
    st.air_home = False
    c, r = (int(v) for v in live.to_drawn(*front))
    watch = StubWatch({(c + i, r + j) for i in range(-3, 4)
                       for j in range(-3, 4)}, set())
    spot = trial.steer_fleet(io, watch, m, st, None)
    assert sum("holding further back" in l for l in io.lines) == 1
    assert io.keys == ["9"] and io.clicks == [(*live.minimap_point(*spot), "right")]
    assert st.army_fights == 0


def test_over_our_army_his_fighters_are_fought_as_the_eye_reads_them(monkeypatch):
    """The fight begun for his aircraft over our troops: his fighters,
    read off each picture, are enemy near and are attacked (A and a click
    on one, every fleet key), without the model naming them. When none
    is left the fight ends, and its last act sends the fleet, by a plain
    move, to wait behind our army's front. In the dogfight after a hit
    his fighters are still left to the model's naming."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    his = (fleet[0] + 220, fleet[1], 3)             # three, three tiles east
    looks = [Reading(flyers=[his])] * 60
    st, io, fleet, over = army_fight_setup(monkeypatch, looks)
    t0 = io.t
    n = trial.dogfight(io, None, m, st, "Warsaw 200", over=over,
                       limit=trial.ARMY_FIGHT_TIME)
    attacks = [c for c in io.clicks if c[2] == "left"
               and abs(c[0] - his[0]) < 3 and abs(c[1] - his[1]) < 3]
    assert len(attacks) >= 2 * 2 and io.keys.count("a") == len(attacks)   # both keys
    assert any("the trade is ours" in l and "attacked first" in l for l in io.lines)
    assert any("focus fire on a fighter" in l for l in io.lines)
    assert any("dogfight:" in l and "(no enemy left near the fleet)" in l for l in io.lines)
    assert io.t - t0 <= trial.ARMY_FIGHT_TIME + 1
    # every hop stayed by our troops' middle
    cam = trial.view_centred_on(trial.fleet_spot())
    for x, y, button in io.clicks:
        if button == "right" and y < trial.live.GAME_AREA[3]:
            px, py = trial.screen_to_map(x, y, cam)
            assert (px - over[0]) ** 2 + (py - over[1]) ** 2 \
                <= ((trial.ANCHOR_REACH + 1) * 32) ** 2
    # the last act: both keys, a right-click on the minimap behind the front
    wait_at = waiting_place(m, over)
    assert io.clicks[-2:] == [(*live.minimap_point(*wait_at), "right")] * 2
    assert io.keys[-2:] == ["9", "0"]
    assert any("the fleet waits behind our army's front" in l for l in io.lines)
    assert st.fleet_spot == wait_at and st.air_moved == io.t
    assert st.air.state == "with the army" and n >= 3
    # after a hit, the same sky: nothing is attacked on the eye's word
    st2, io2, _, _ = army_fight_setup(monkeypatch, looks)
    trial.dogfight(io2, None, m, st2, "Warsaw 200")
    assert "a" not in io2.keys
    assert any("nothing to shoot near the fleet" in l for l in io2.lines)


def test_the_fight_over_our_army_ends_when_its_time_is_up(monkeypatch):
    """The ground gets no orders meanwhile, so the fight is short:
    ARMY_FIGHT_TIME seconds at most, the span the trade is reckoned over
    (20 s). His fighters still there and the trade still ours: the Scouts
    are left shooting, with no order away, and the steering looks again."""
    from eyes.foes import Reading
    from bot import trade
    assert trial.ARMY_FIGHT_TIME == trade.SECONDS <= trial.DOGFIGHT_TIME / 2
    m = trial.load_map()
    fleet = trial.live.CENTRE
    looks = [Reading(flyers=[(fleet[0] + 220, fleet[1], 3)])] * 2000
    st, io, fleet, over = army_fight_setup(monkeypatch, looks)
    t0 = io.t
    trial.dogfight(io, None, m, st, "Warsaw 200", over=over,
                   limit=trial.ARMY_FIGHT_TIME)
    assert any("dogfight:" in l and "(time is up)" in l for l in io.lines)
    assert trial.ARMY_FIGHT_TIME <= io.t - t0 <= trial.ARMY_FIGHT_TIME + 3
    assert not any("the fleet waits behind" in l for l in io.lines)
    assert not any(y >= trial.live.GAME_AREA[3] for x, y, b in io.clicks)
    assert st.fleet_spot == over and st.air.state == "with the army"


def test_the_fight_over_our_army_ends_when_the_trade_turns(monkeypatch):
    """It was begun for a trade that was ours. More of his come and the
    trade is against us: one step away from them, the fight is over, and
    the fleet is sent to wait behind the army (the owner: "they should
    wait behind the army")."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    few = Reading(flyers=[(fleet[0] + 220, fleet[1], 3)])
    many = Reading(flyers=[(fleet[0] + 220, fleet[1], 15), (fleet[0] + 150, fleet[1] - 90, 15)])
    st, io, fleet, over = army_fight_setup(monkeypatch, [few] * 6 + [many] * 400)
    assert trial.air_trade(20, {"messerschmitt": 30})[0] < trial.TRADE_KEEP
    t0 = io.t
    trial.dogfight(io, None, m, st, "Warsaw 200", over=over,
                   limit=trial.ARMY_FIGHT_TIME)
    assert any("dogfight:" in l and f"({trial.TRADE_TURNED})" in l for l in io.lines)
    assert io.t - t0 < trial.ARMY_FIGHT_TIME / 2
    wait_at = waiting_place(m, over)
    assert io.clicks[-2:] == [(*live.minimap_point(*wait_at), "right")] * 2
    assert st.fleet_spot == wait_at and st.air.state == "with the army"


def test_a_dogfight_that_is_over_sends_the_fleet_to_wait_behind_the_front(monkeypatch):
    """Trial 48: "no enemy left near the fleet" at 2:16, and no order
    until 2:50; the fleet hung where the fight had been. The dogfight's
    last act is now the plain move to its waiting place, five tiles
    behind our army's front; where no army of ours is seen, there is no
    such place and no order, as before."""
    m = trial.load_map()
    fleet = trial.live.CENTRE
    enemy = (fleet[0] + 9 * 72 // 2, fleet[1])
    looks = [(fleet, [enemy])] * 18 + [(fleet, [])] * (trial.QUIET_END + 1)
    st, io = fight_setup(monkeypatch, looks)
    cam = trial.view_centred_on(trial.fleet_spot())
    fleet_xy = trial.screen_to_map(fleet[0], fleet[1], cam)
    front = (fleet_xy[0] + 3 * 32, fleet_xy[1])
    monkeypatch.setattr(trial, "army_anchor", lambda w, pic, goal: front)
    was = st.fleet_spot = (1, 2)
    trial.dogfight(io, None, m, st, "Warsaw 200")
    assert any("dogfight:" in l and "no enemy left" in l for l in io.lines)
    wait_at = waiting_place(m, front)
    assert io.clicks[-2:] == [(*live.minimap_point(*wait_at), "right")] * 2
    assert io.keys[-2:] == ["9", "0"] and st.fleet_spot == wait_at
    # no army of ours seen: nothing new
    st2, io2 = fight_setup(monkeypatch, looks)
    st2.fleet_spot = was
    trial.dogfight(io2, None, m, st2, "Warsaw 200")
    assert not any("the fleet waits behind" in l for l in io2.lines)
    assert st2.fleet_spot == was
    assert not any(y >= trial.live.GAME_AREA[3] for x, y, b in io2.clicks)


def test_the_fight_over_our_army_from_its_start_to_the_wait_behind(monkeypatch):
    """The whole of it, as the steering begins it: said in the log with
    its limit, fought on the eye's reading, over within the limit, the
    fleet sent to wait behind the front, and the time noted from which
    the ground has its turn."""
    from eyes.foes import Reading
    m = trial.load_map()
    fleet = trial.live.CENTRE
    looks = [Reading(flyers=[(fleet[0] + 220, fleet[1], 3)])] * 40
    st, io, fleet, over = army_fight_setup(monkeypatch, looks)
    t0 = io.t
    n = trial.fight_over_army(io, None, m, st, over, 3.2, "20 scout against 3 messerschmitt")
    assert n >= 2 and st.army_fights == 1 and st.army_fight_at == io.t
    assert io.t - t0 <= trial.ARMY_FIGHT_TIME + 1
    assert f"the fleet fights them there, {trial.ARMY_FIGHT_TIME} s at most" in io.lines[0]
    assert "a" in io.keys and st.fleet_spot == waiting_place(m, over)
    assert st.air_guard_last is None and st.air.state == "with the army"
