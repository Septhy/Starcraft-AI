"""Tax cities, and fetching every idle body for the next hit."""
from bot import team, trial
from eyes import live
from tests.test_trial import StubIO, StubWatch, blob


def setup(monkeypatch, clock_seconds=0.0, ours=(), axis=()):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.hits_sent = trial.TAX_AFTER_HITS             # tax efforts have begun
    st.clock = team.GameClock(io.now)
    st.clock.value = clock_seconds
    flown = []

    def fly(io_, mapdata, st_, kind, tile, city):
        flown.append((kind, tile, city))
        return True
    monkeypatch.setattr(trial, "fly_building", fly)
    guards = []

    def guard(io_, watch, mapdata, st_, name, picture):
        guards.append(name)
        st_.guards[name] = io_.now()
        return True
    monkeypatch.setattr(trial, "send_guard", guard)
    monkeypatch.setattr(trial, "select_building", lambda io_, b: False)
    return m, st, io, StubWatch(ours, axis), flown, guards


def at(m, name, n=5):
    c = trial.place(m, name)
    return blob((c["x"], c["y"]), n)


def countdown_at(c):
    """The game clock at which the round countdown shows c seconds."""
    return (300 - c) / trial.COUNTDOWN_RATE


def test_floats_buildings_to_krakow_and_romania_when_clear(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    assert trial.tax_rounds(io, watch, m, st, None) == 2
    cities = [c for _, _, c in flown]
    assert cities == ["Krakow 200", "Romania 300"]      # not Factory 7 at 2:30
    assert all(kind != "Command Center" for kind, _, _ in flown)
    assert all(kind != "Barracks" for kind, _, _ in flown)   # spare ones first
    assert guards == []
    # on its way: not sent again
    io.t += trial.TAX_EVERY
    assert trial.tax_rounds(io, watch, m, st, None) == 0


def test_a_lost_building_is_replaced(monkeypatch):
    m, st, io, watch, flown, _ = setup(monkeypatch, countdown_at(150))
    monkeypatch.setattr(trial, "check_landed", lambda *a: False)
    trial.tax_rounds(io, watch, m, st, None)
    io.t += 400                         # long after it should have arrived
    st.clock.value += 400
    # (Romania gets another starport; Krakow's other factory is too far:
    # an SCV would build a depot there instead)
    assert trial.tax_rounds(io, watch, m, st, None) >= 1
    tiles = [t for _, t, _ in flown]
    assert len(set(tiles)) == len(tiles)                    # other buildings


def test_our_troops_at_a_city_do_not_stop_its_building(monkeypatch):
    m = trial.load_map()
    m, st, io, watch, flown, _ = setup(
        monkeypatch, countdown_at(150), ours=at(m, "Krakow 200", 3))
    trial.tax_rounds(io, watch, m, st, None)
    assert [c for _, _, c in flown] == ["Krakow 200", "Romania 300"]


def test_krakow_gets_the_factory_and_romania_the_starport(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    # a building went to Warsaw after the first hit: not those two
    trial.flights_after(io, m, st, 1)
    trial.tax_rounds(io, watch, m, st, None)
    got = {c: (kind, tile) for kind, tile, c in flown}
    assert got["Krakow 200"] == ("Factory", (165, 49))
    assert got["Romania 300"] == ("Starport", (190, 110))
    assert got["Warsaw 200"][1] not in ((165, 49), (190, 110))
    # Factory 7: not before Belgrade is cleared
    st.clock.value = countdown_at(40)
    trial.tax_rounds(io, watch, m, st, None)
    assert "Factory 7" not in [c for _, _, c in flown]


def test_no_building_floats_into_the_enemy(monkeypatch):
    m = trial.load_map()
    many = at(m, "Krakow 200", 9)                   # the hit has not won yet
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150),
                                            axis=many)
    assert trial.tax_with_hit(io, watch, m, st, "Berlin 1000", object()) == 0
    assert flown == []
    # just taken: our troops there far outnumber the enemy left
    k = trial.place(m, "Krakow 200")
    watch.axis = blob((k["x"], k["y"]), 2)
    watch.ours = at(m, "Krakow 200", 9)
    trial.tax_with_hit(io, watch, m, st, "Berlin 1000", object())
    assert [c for _, _, c in flown] == ["Krakow 200"]


def test_factory_7_sets_off_at_one_minute_and_must_arrive_by_three(monkeypatch):
    # (at 0:20 only Romania's own starport could still make it in time,
    # and it has gone to Romania)
    for c, goes in [(150, False), (100, False), (60, True), (40, True),
                    (250, False), (170, False)]:   # 250: too late to arrive
        m, st, io, watch, flown, _ = setup(monkeypatch, countdown_at(c))
        st.reached.add("Factory 7")                 # Belgrade cleared
        for city in ("Krakow 200", "Romania 300"):  # those seen to already
            st.tax_tries[city] = trial.TAX_TRIES
        trial.tax_rounds(io, watch, m, st, None)
        sent = [f for f in flown if f[2] == "Factory 7"]
        assert bool(sent) == goes, c
        if sent:
            kind, tile, _ = sent[0]
            b = next(b for b in m["slots"]["5"]["buildings"]
                     if (b["x"] // 32, b["y"] // 32) == tile)
            f7 = trial.place(m, "Factory 7")
            left = trial.until_countdown(st.clock.time(), trial.F7_ARRIVE)
            assert trial.float_time(b, f7) <= left, (c, kind, tile)
            assert kind == "Starport"                # a starport goes


def test_enemies_get_a_detachment_first_and_many_are_left_to_hits(monkeypatch):
    m = trial.load_map()
    few = at(m, "Krakow 200", 3)                    # 9 enemy pixels
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150),
                                            axis=few)
    trial.tax_rounds(io, watch, m, st, None)
    assert guards == ["Krakow 200"]
    assert "Krakow 200" not in [c for _, _, c in flown]
    io.t += trial.TAX_EVERY                         # not again so soon
    trial.tax_rounds(io, watch, m, st, None)
    assert guards == ["Krakow 200"]
    many = at(m, "Romania 300", 9)                  # 81 enemy pixels
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150),
                                            axis=many)
    trial.tax_rounds(io, watch, m, st, None)
    assert "Romania 300" not in guards
    assert "Romania 300" not in [c for _, _, c in flown]


def test_every_idle_body_is_fetched_small_or_forward(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    moscow = blob((210 * 32, 52 * 32), 2)           # 4 pixels: a dozen men
    forward = blob((140 * 32, 85 * 32), 2)          # left by an earlier hit
    fighting = blob((128 * 32, 70 * 32), 3)
    enemy = blob((128 * 32 + 64, 70 * 32), 3)
    mass = blob(trial.MASS, 6)
    watch = StubWatch(moscow | forward | fighting | mass, enemy)
    picked = []

    def select(io_, pixels, st_, watch_=None, margin=None):
        picked.append(set(pixels))
        return True
    monkeypatch.setattr(trial, "select_group", select)
    monkeypatch.setattr(trial.live, "clusters", live.clusters)
    io.shot = lambda label, keep=True: None
    orders, _, _ = trial.gather_idle(io, watch, m, st, {})
    assert orders == 2
    assert any(p & moscow for p in picked) and any(p & forward for p in picked)
    assert not any(p & fighting for p in picked)
    assert not any(p & mass for p in picked)
    # the farthest from the mass goes first
    assert picked[0] & moscow


def test_never_a_barracks_or_command_centre(monkeypatch):
    m = trial.load_map()
    st = trial.State()
    kinds = {b["type"] for b in trial.spare_buildings(m, st)}
    assert kinds and not kinds & {"Barracks", "Command Center"}
    io = StubIO()
    assert not trial.fly_building(io, m, st, "Barracks", (173, 80), "Warsaw 200")
    assert io.clicks == [] and "l" not in io.keys


def test_with_nothing_left_to_float_an_scv_builds_a_depot(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    for b in trial.spare_buildings(m, st):          # everything already flown
        st.flights_done.add((b["x"] // 32, b["y"] // 32))
    monkeypatch.setattr(trial, "select_building", lambda io_, b: True)
    trial.tax_rounds(io, watch, m, st, None)
    assert flown == []
    assert "s" in io.keys                           # an SCV is made
    assert any(c[2] == "right" for c in io.clicks)  # it waits by the centre
    assert st.depots["Krakow 200"]["stage"] == "training"
    # once it is out, it is picked by the centre and told at once to build
    # a depot by Krakow's landing spot (trial 31: not walked there first)
    io.keys.clear()
    io.t = st.depots["Krakow 200"]["due"] + 1
    st.last_tax = -1e9
    looked = []
    monkeypatch.setattr(trial, "look_at",
                        lambda io_, x, y, wait=0: looked.append((x, y)) or (x, y))
    # an Engineer: B opens its build menu (the Move button goes)
    monkeypatch.setattr(trial.live, "units_selected", lambda pic: pic != "build-menu")
    monkeypatch.setattr(trial.live, "selected_count", lambda pic: 1)
    io.shot = lambda label, keep=True: label
    monkeypatch.setattr(trial.numbers, "read_supply", lambda pic: None)
    trial.tax_rounds(io, watch, m, st, None)
    land = trial.TAX_LAND["Krakow 200"]
    assert trial.centred(land[0] * 32 + 32, land[1] * 32 + 32) in looked
    assert io.keys[:2] == ["b", "s"] and "esc" not in io.keys
    assert st.depots["Krakow 200"]["stage"] == "building"


def rally_by_cc(st, name):
    return live.minimap_point(*st.depots[name]["wait"])


def test_no_tax_effort_before_the_first_hit(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    st.hits_sent = 0
    assert trial.tax_rounds(io, watch, m, st, None) == 0 and flown == []
    assert trial.tax_with_hit(io, watch, m, st, "Berlin 1000", None) == 0


def test_a_building_follows_a_hit_to_krakow_or_romania(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    trial.tax_with_hit(io, watch, m, st, "Berlin 1000", None)
    trial.tax_with_hit(io, watch, m, st, "Romania 300", None)
    assert [c for _, _, c in flown] == ["Krakow 200", "Romania 300"]
    trial.tax_with_hit(io, watch, m, st, "Berlin 1000", None)   # on its way
    assert len(flown) == 2


def test_a_balkans_hit_always_goes_in_through_romania():
    st = trial.State()
    st.reached |= {"Romania 300", "Factory 7", "Hungary 200"}
    st.sent_at += ["Romania 300", "Factory 7", "Munich 200"]
    assert trial.south_next(st) == "Romania 300"
    st.advised = ("Factory 7", 0.0)
    io = StubIO()
    io.t = 1.0
    assert trial.choose_target(io, None, st) == "Romania 300"


def test_detachments_go_home_once_their_time_is_up():
    m = trial.load_map()
    st = trial.State()
    krakow = at(m, "Krakow 200", 3)
    st.guards["Krakow 200"] = 0.0
    assert trial.guarding(st, m, krakow, 30.0) == krakow
    assert trial.guarding(st, m, krakow, trial.GUARD_KEEP + 1) == set()


def test_survivors_of_a_lost_hit_are_fetched_back():
    m = trial.load_map()
    st = trial.State()
    st.battle = trial.Battle("Berlin 1000", 0)
    w = trial.place(m, "Berlin 1000")
    near_front = blob((w["x"] + 10 * 32, w["y"]), 2)
    st.battle.front = (w["x"] + 10 * 32, w["y"])
    st.battle.samples = [(10, 100, 5, 30), (60, 90, 5, 18)]   # advancing
    assert trial.in_battle(st, m, near_front)          # still being fought
    st.battle.samples.append((90, 10, 5, 18))          # lost
    assert trial.in_battle(st, m, near_front) == set()


def test_a_big_crowd_that_leaves_a_dozen_at_a_time_is_not_stuck(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    c, r = (int(v) for v in live.to_drawn(210 * 32, 52 * 32))
    rows = [list(range(r, r + 5)), list(range(r + 1, r + 4))] + \
        [[r + 2, r + 3]] * 4
    picked = []
    monkeypatch.setattr(trial, "select_group",
                        lambda io_, pixels, st_, watch_=None, margin=None:
                        picked.append(len(pixels)) or True)
    monkeypatch.setattr(trial.live, "clusters", live.clusters)
    io.shot = lambda label, keep=True: None
    for k, ys in enumerate(rows):
        body = {(c + i, y) for i in range(2) for y in ys}
        watch = StubWatch(body | blob(trial.MASS, 6), set())
        io.t += trial.WALKING + 1
        trial.gather_idle(io, watch, m, st, {})
    # it shrank twice, so it was ordered more than three times; once it
    # stopped shrinking, three more orders and it is left alone
    assert picked == [10, 6, 4, 4, 4]


def choke_setup(monkeypatch, ours, axis=()):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    watch = StubWatch(ours, axis)
    sent = []
    monkeypatch.setattr(trial, "select_group",
                        lambda io_, pixels, st_, watch_=None, margin=None:
                        sent.append(set(pixels)) or True)
    monkeypatch.setattr(trial, "attack_move",
                        lambda io_, x, y: sent.append((x, y)))
    monkeypatch.setattr(trial.live, "clusters", live.clusters)
    io.shot = lambda label, keep=True: None
    return m, st, io, watch, sent


def between(m, f):
    a, b = (trial.place(m, n) for n in trial.CHOKE)
    return (a["x"] + f * (b["x"] - a["x"]), a["y"] + f * (b["y"] - a["y"]))


def test_troops_in_the_balkans_choke_go_on_not_back(monkeypatch):
    m = trial.load_map()
    stuck = blob(between(m, 0.5), 4)
    romania = at(m, "Romania 300", 4)
    m, st, io, watch, sent, = choke_setup(monkeypatch, stuck | romania)
    # gathering leaves them alone: they would walk back through the choke
    picked = []
    monkeypatch.setattr(trial, "select_group",
                        lambda io_, pixels, st_, watch_=None, margin=None:
                        picked.append(set(pixels)) or True)
    trial.gather_idle(io, watch, m, st, {})
    assert not any(p & (stuck | romania) for p in picked)
    # Romania is ours and clear: they go on down the road, to Factory 7
    monkeypatch.setattr(trial, "select_group",
                        lambda io_, pixels, st_, watch_=None, margin=None:
                        sent.append(set(pixels)) or True)
    assert trial.clear_choke(io, watch, m, st, stuck | romania, None) >= 2
    f7 = trial.place(m, "Factory 7")
    points = [p for p in sent if isinstance(p, tuple)]
    assert points and all(abs(x - f7["x"]) < 12 * 32 and abs(y - f7["y"]) < 12 * 32
                          for x, y in points)
    # not again at once; again after a while
    io.t += 1
    assert trial.clear_choke(io, watch, m, st, stuck | romania, None) == 0


def test_with_romania_still_held_by_the_enemy_they_attack_it(monkeypatch):
    m = trial.load_map()
    stuck = blob(between(m, 0.3), 4)
    enemy = at(m, "Romania 300", 5)
    m, st, io, watch, sent = choke_setup(monkeypatch, stuck, enemy)
    trial.clear_choke(io, watch, m, st, stuck, None)
    r = trial.place(m, "Romania 300")
    points = [p for p in sent if isinstance(p, tuple)]
    assert points and all(abs(x - r["x"]) < 12 * 32 and abs(y - r["y"]) < 12 * 32
                          for x, y in points)
    assert "Romania 300" not in st.reached


def test_a_new_balkans_hit_clears_the_choke_first(monkeypatch):
    m = trial.load_map()
    stuck = blob(between(m, 0.5), 4)
    m, st, io, watch, sent = choke_setup(monkeypatch, stuck)
    calls = []
    monkeypatch.setattr(trial, "clear_choke",
                        lambda *a, **k: calls.append(k.get("force")) or 0)
    monkeypatch.setattr(trial, "sweep_mass", lambda *a, **k: (0, 0))
    monkeypatch.setattr(trial, "push_front", lambda *a, **k: 0)
    trial.hit(io, watch, m, st, "Romania 300", use_keys=False)
    assert calls == [True]
    calls.clear()
    trial.hit(io, watch, m, st, "Berlin 1000", use_keys=False)
    assert calls == []


def test_in_the_choke_the_head_of_the_column_moves_first(monkeypatch):
    m = trial.load_map()
    back = blob(between(m, 0.2), 3)
    head = blob(between(m, 0.8), 3)
    m, st, io, watch, sent = choke_setup(monkeypatch, back | head)
    trial.clear_choke(io, watch, m, st, back | head, None)
    boxes = [p for p in sent if isinstance(p, set)]
    assert boxes[0] & head and boxes[-1] & back


def test_a_body_walking_to_the_mass_is_not_ordered_again(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    picked = []
    monkeypatch.setattr(trial, "select_group",
                        lambda io_, pixels, st_, watch_=None, margin=None:
                        picked.append(set(pixels)) or True)
    monkeypatch.setattr(trial.live, "clusters", live.clusters)
    io.shot = lambda label, keep=True: None
    c, r = (int(v) for v in live.to_drawn(210 * 32, 52 * 32))
    mc, mr = (int(v) for v in live.to_drawn(*trial.MASS))
    body = {(c + i, r + j) for i in range(2) for j in range(3)}
    trial.gather_idle(io, StubWatch(body, set()), m, st, {})
    assert len(picked) == 1
    # ten seconds on it has walked a third of the way, in a crowd that
    # looks still: left to walk
    f = 1 / 3
    moved = {(int(c + f * (mc - c)) + i, int(r + f * (mr - r)) + j)
             for i in range(2) for j in range(3)}
    io.t += 10
    trial.gather_idle(io, StubWatch(moved, set()), m, st, {})
    assert len(picked) == 1
    # a minute later, still there: ordered again
    io.t += trial.WALKING
    trial.gather_idle(io, StubWatch(moved, set()), m, st, {})
    assert len(picked) == 2


def test_a_crowd_is_boxed_all_over_in_one_go(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    swept = []
    monkeypatch.setattr(trial, "sweep_mass",
                        lambda *a, **k: swept.append(k) or (6, 70))
    monkeypatch.setattr(trial, "select_group", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(trial.live, "clusters", live.clusters)
    io.shot = lambda label, keep=True: None
    crowd = blob((215 * 32, 40 * 32), 6)            # seventy Siberians
    orders, _, _ = trial.gather_idle(io, StubWatch(crowd, set()), m, st, {})
    assert len(swept) == 1 and orders == 6
    dx, dy = trial.SPREAD_WIDE[0]                   # its own spot by the mass
    assert swept[0]["dest"] == (trial.MASS[0] + dx * 32, trial.MASS[1] + dy * 32)


def test_no_box_is_drawn_where_the_troops_have_gone(monkeypatch):
    st, io = trial.State(), StubIO()
    io.shot = lambda label, keep=True: None
    group = blob((150 * 32, 60 * 32), 3)
    gone = StubWatch(blob((170 * 32, 80 * 32), 3), set())   # walked on
    assert not trial.select_group(io, group, st, gone)
    assert st.empty_skipped == 1 and not hasattr(io, "dragged")
    # still there, a little moved: the box goes round where they are now
    drags = []
    io.drag = lambda *box: drags.append(box)
    io.card = lambda: None
    monkeypatch.setattr(trial.live, "units_selected", lambda card: True)
    moved = {(c + 1, r) for c, r in group}
    assert trial.select_group(io, group, st, StubWatch(moved, set()))
    assert len(drags) == 1


def test_factory_7_without_a_starport_in_reach_gets_a_depot(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(40))
    st.reached.add("Factory 7")
    for b in trial.spare_buildings(m, st):          # no starport left
        if b["type"] == "Starport":
            st.flights_done.add((b["x"] // 32, b["y"] // 32))
    monkeypatch.setattr(trial, "select_building", lambda io_, b: True)
    trial.tax_rounds(io, watch, m, st, None)
    assert "Factory 7" not in [c for _, _, c in flown]
    assert st.depots["Factory 7"]["stage"] == "training"
    assert any(c[2] == "right" for c in io.clicks)


def test_krakow_s_factory_lands_at_its_spot_by_the_city(monkeypatch):
    from PIL import Image
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    lifted = Image.new("RGB", (1920, 1080))
    lifted.paste(Image.open("tests/data/card_lifted.png"), (1560, 760))
    io.card = lambda: lifted
    io.shot = lambda label, keep=True: lifted
    monkeypatch.setattr(trial, "pick_building", lambda io_, b: True)
    monkeypatch.setattr(trial.live, "building_selected", lambda card: True)
    assert trial.fly_building(io, m, st, "Factory", (165, 49), "Krakow 200")
    # Land, then a click on the ground at its spot: no right-click away
    assert sum(1 for c in io.clicks if c[:2] == trial.LIFT_BUTTON) >= 2
    assert not any(c[2] == "right" for c in io.clicks)
    assert trial.tax_spot(m, "Krakow 200") == (135 * 32 + 64, 96 * 32 + 48)


def test_a_tax_building_s_middle_lies_inside_its_city_s_area():
    """Trial 45: the Factory stood at the spot taken from a replay,
    tiles (134, 94), from 6:35 to the end of the game, and neither
    Warsaw nor Krakow paid: its middle (136, 95.5) is on the seam of
    the two areas, inside neither. Every landing spot, and every spot
    tried when the first is taken, now keeps the middle inside the
    city's own area on the map, with half a tile to spare."""
    m = trial.load_map()
    for name, (tx, ty) in trial.TAX_LAND.items():
        c = trial.place(m, name)
        for ox, oy in trial.LAND_SPOTS[name]:
            x, y = (tx + ox) * 32 + 64, (ty + oy) * 32 + 48
            assert abs(x - c["x"]) <= c["w"] / 2 - 16, (name, ox, oy)
            assert abs(y - c["y"]) <= c["h"] / 2 - 16, (name, ox, oy)
    assert trial.tax_spot(m, "Warsaw 200") == (131 * 32 + 64, 92 * 32 + 48)
    # the old spot, for the record: inside neither
    x, y = 134 * 32 + 64, 94 * 32 + 48
    for name in ("Warsaw 200", "Krakow 200"):
        c = trial.place(m, name)
        assert abs(x - c["x"]) > c["w"] / 2 or abs(y - c["y"]) > c["h"] / 2


def test_with_no_factory_near_krakow_an_scv_builds_a_depot_there(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    for b in trial.spare_buildings(m, st):
        if b["type"] == "Factory":
            st.flights_done.add((b["x"] // 32, b["y"] // 32))
    monkeypatch.setattr(trial, "select_building", lambda io_, b: True)
    trial.tax_rounds(io, watch, m, st, None)
    assert "Krakow 200" not in [c for _, _, c in flown]
    assert st.depots["Krakow 200"]["stage"] == "training"


def test_no_tax_while_a_hit_is_about_to_go(monkeypatch):
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    chat = []
    st.team = team.Team(chat.append, chat.append)
    st.team.announced = ("east", 999)
    assert trial.tax_rounds(io, watch, m, st, None) == 0 and flown == []


def test_troops_gone_on_past_romania_are_not_fetched_home(monkeypatch):
    m = trial.load_map()
    st = trial.State()
    st.battle = trial.Battle("Factory 7", 0)
    past = blob(trial.BALKS_POINT, 3)
    assert trial.in_battle(st, m, past) == past


def _screen_with_card(name):
    from PIL import Image
    s = Image.new("RGB", (1920, 1080))
    s.paste(Image.open("tests/data/%s.png" % name), (1560, 760))
    return s


def test_the_krakow_building_is_landed_again_if_still_in_the_air(monkeypatch):
    m = trial.load_map()
    st, io = trial.State(), StubIO()
    st.tax_sent["Krakow 200"] = (io.t, (165, 49), io.t)
    io.t += 10
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    io.shot = lambda label, keep=True: _screen_with_card("card_lifted")
    assert trial.check_landed(io, m, st)
    assert (*trial.LIFT_BUTTON, "left") in io.clicks        # Land again
    assert st.land_tries == 1 and not st.krakow_landed
    # twenty seconds later it is on the ground: done, no more looks
    io.t += trial.LAND_CHECK_EVERY
    io.shot = lambda label, keep=True: _screen_with_card("card_grounded")
    assert trial.check_landed(io, m, st) and st.krakow_landed
    io.t += trial.LAND_CHECK_EVERY
    assert not trial.check_landed(io, m, st)


def test_the_corner_button_tells_buildings_from_units():
    assert trial.corner_button(_screen_with_card("card_lifted"))
    assert trial.corner_button(_screen_with_card("card_grounded"))
    assert not trial.corner_button(_screen_with_card("card_units"))


def sent_points(sent):
    return [p for p in sent if isinstance(p, tuple)]


def near_place(m, name, points, tiles=12):
    c = trial.place(m, name)
    return points and all(abs(x - c["x"]) < tiles * 32 and
                          abs(y - c["y"]) < tiles * 32 for x, y in points)


def test_romania_clear_and_men_past_it_the_whole_hit_goes_into_serbia(monkeypatch):
    """Trial 38 (the repository owner): Romania has no enemy left and our
    men have reached (150, 146), Serbia not yet taken: every man of the
    hit goes into Serbia at once, moving or not."""
    m = trial.load_map()
    past = blob(trial.BALKS_POINT, 3)
    romania = at(m, "Romania 300", 3)
    m, st, io, watch, sent = choke_setup(monkeypatch, past | romania)
    st.battle = trial.Battle("Romania 300", io.now())
    # none of them standing still: they are sent all the same
    assert trial.advance_front(io, watch, m, st, set(), "pic") == 1
    assert st.battle.target == "Factory 7" and "Romania 300" in st.reached
    assert near_place(m, "Factory 7", sent_points(sent))
    assert any(p & past for p in sent if isinstance(p, set))
    # with Serbia taken already: not again
    st2 = trial.State()
    st2.battle = trial.Battle("Romania 300", io.now())
    st2.reached.add("Factory 7")
    assert not trial.into_serbia(io, watch, m, st2, "pic")
    # enemy still in Romania: not yet
    st3 = trial.State()
    st3.battle = trial.Battle("Romania 300", io.now())
    w = StubWatch(past, at(m, "Romania 300", 4))
    assert not trial.into_serbia(io, w, m, st3, "pic")


def test_men_left_in_the_balkans_go_on_before_the_mass_cycle(monkeypatch):
    """Trial 38: men of an earlier hit idle round (150, 146) while the
    next hit massed; they go on to the road's next stop, however few,
    and are never called home."""
    m = trial.load_map()
    left = blob(trial.BALKS_POINT, 2)
    m, st, io, watch, sent = choke_setup(monkeypatch, left)
    st.reached |= {"Romania 300"}
    st.battle = trial.Battle("Berlin 1000", io.now())     # a hit elsewhere
    assert trial.balkan_objective(st) == "Factory 7"
    assert trial.sweep_balkans(io, watch, m, st, left, "pic", force=True) >= 1
    assert near_place(m, "Factory 7", sent_points(sent))
    # not again at once, unless forced (the start of a cycle, a new hit)
    sent.clear()
    assert trial.sweep_balkans(io, watch, m, st, left, "pic") == 0
    st.reached.add("Factory 7")
    assert trial.balkan_objective(st) == "Amsterdam 100"
    # never gathered home to the mass
    picked = []
    monkeypatch.setattr(trial, "select_group",
                        lambda io_, pixels, st_, watch_=None, margin=None:
                        picked.append(set(pixels)) or True)
    trial.gather_idle(io, watch, m, st, {})
    assert not any(p & left for p in picked)


class LateGame(StubIO):
    """A game that takes an order late, as the real one does: the key S
    or a click on the SCV's button counts `late` seconds after it was
    given, and the minerals then roll down, they do not jump (trial 48,
    the recorder's frames of three tries: 0.3 to 0.7 s late, about 530
    minerals a second). Its clock runs: a wait takes its time, and so
    does a reading of the minerals, which needs a picture."""
    ROLL = 530.0

    def __init__(self, minerals=500, late=0.6, s_works=True, button_works=True):
        super().__init__()
        self.have, self.late = minerals, late
        self.s_works, self.button_works = s_works, button_works
        self.bought = []                    # (when it counts, its price)

    def sleep(self, s):
        self.t += s

    def key(self, name):
        super().key(name)
        if name == "s" and self.s_works:
            self.bought.append((self.t + self.late, trial.SCV_PRICE))

    def click(self, x, y, button="left"):
        super().click(x, y, button)
        if (x, y) == trial.SCV_BUTTON and self.button_works:
            self.bought.append((self.t + self.late, trial.SCV_PRICE))

    def minerals(self):
        self.t += 0.12
        shown = self.have
        for when, price in self.bought:
            shown -= min(price, max(0.0, (self.t - when) * self.ROLL))
        return int(shown)


def test_an_scv_is_checked_to_have_started(monkeypatch):
    """Trial 38: the command centre was clicked again and again and no
    SCV came. S is checked by the minerals dropping; if not, the button
    itself; if still not, no SCV is waited for.

    Trial 48: the check came 0.15 s after the key, before the game had
    taken the order, so the button was clicked as well and then the try
    written off, with two SCVs in the queue, three times of three. The
    game is now given its time to answer."""
    monkeypatch.setattr(trial, "read_money", lambda io_: io_.minerals())
    for late in (0.0, 0.3, 0.6, 0.7):
        io = LateGame(late=late)
        assert trial.start_scv(io), late
        assert io.keys == ["s"] and not io.clicks, late      # one SCV, by the key alone
        assert len(io.bought) == 1
    io = LateGame(late=0.3, s_works=False)                   # S did nothing; the button did
    assert trial.start_scv(io)
    assert io.keys == ["s"] and [c[:2] for c in io.clicks] == [trial.SCV_BUTTON]
    io = LateGame(s_works=False, button_works=False)         # neither: no SCV is waited for
    t0 = io.t
    assert not trial.start_scv(io)
    assert io.keys == ["s"] and [c[:2] for c in io.clicks] == [trial.SCV_BUTTON]
    assert 2 * trial.SCV_ANSWER <= io.t - t0 < 2 * trial.SCV_ANSWER + 2.5
    io = StubIO()
    monkeypatch.setattr(trial, "read_money", lambda io_: None)   # cannot tell
    assert trial.start_scv(io) and not io.clicks


def test_minerals_still_rolling_from_before_are_not_taken_for_the_scv_s_price(monkeypatch):
    """The minerals roll down for a moment after anything is bought. An
    order that does nothing, given while they still roll from what was
    bought before, must not read as an SCV started."""
    monkeypatch.setattr(trial, "read_money", lambda io_: io_.minerals())
    io = LateGame(minerals=2000, s_works=False, button_works=False)
    io.bought.append((io.t - 0.05, 300))                     # marines, a moment ago
    assert not trial.start_scv(io)
    io = LateGame(minerals=2000, late=0.5)
    io.bought.append((io.t - 0.05, 300))
    assert trial.start_scv(io) and not io.clicks and len(io.bought) == 2


def card_picture(name):
    from PIL import Image
    return Image.open(f"tests/data/{name}").convert("RGB")


def test_a_command_centre_is_told_by_its_first_button():
    """The first command button of a centre (the SCV's), cut from
    pictures of trial 48, against the same button of other things."""
    from PIL import Image
    centre, airport = card_picture("card_centre_training.png"), card_picture("card_airport.png")
    assert live.centre_selected(centre)
    assert not live.centre_selected(airport)
    for other in ("barracks_card.png", "blank_card.png", "units_card.png",
                  "units_moving_card.png", "build_menu_card.png"):
        assert not live.centre_selected(Image.open(live.data_path(other)).convert("RGB")), other
    whole = Image.new("RGB", live.SCREEN)
    assert not live.centre_selected(whole)
    whole.paste(centre, live.CARD_CELL[:2])
    assert live.centre_selected(whole)                       # on the whole screen too
    assert live.building_selected(centre) and live.building_selected(airport)


def centre_game(io, b, selected, there=True):
    """A screen for picking a command centre: a click on the minimap
    moves the view; a click on the building, where the exact view puts
    it (four tiles by three), selects it, if it is `there`; a click
    anywhere else on the ground selects nothing, so what was selected
    before stays."""
    view = live.view_after_click(*live.minimap_point(b["x"], b["y"]))
    mx, my = live.tile_xy(b["x"] / 32, b["y"] / 32, view)
    m = live.MINIMAP
    game = []

    def click(x, y, button="left"):
        io.clicks.append((x, y, button))
        if m["left"] <= x < m["left"] + m["width"] and y >= m["top"]:
            return
        game.append((x, y))
        if there and abs(x - mx) <= 2 * live.TILE_PX and abs(y - my) <= 1.5 * live.TILE_PX:
            selected[0] = "centre"
    io.click = click
    cards = {"centre": card_picture("card_centre_training.png"),
             "airport": card_picture("card_airport.png"),
             None: card_picture("../../data/blank_card.png")}
    io.card = lambda: cards[selected[0]]
    return game, (mx, my)


def test_the_command_centre_by_moscow_is_clicked_where_it_stands(monkeypatch):
    """Trial 48: the command centre at tile 157, 51 stood at about
    936, 684 on the screen after the look at it. The seven clicks for it,
    aimed with the older view formula, went to y 487 to 557, above the
    building, in every try of the game. It is clicked first where the
    exact view puts it."""
    m = trial.load_map()
    first = next(b for b in m["slots"][trial.SLOT]["buildings"]
                 if b["type"] == "Command Center" and (b["x"] // 32, b["y"] // 32) == (157, 51))
    io, selected = StubIO(), [None]
    game, (mx, my) = centre_game(io, first, selected)
    assert abs(mx - 936) <= 2 and abs(my - 684) <= 2
    # the older aim alone: every click above the building, nothing selected
    assert not trial.pick_building(io, first)
    assert len(game) == len(trial.BUILDING_SPOTS) and all(y < my - 1.5 * live.TILE_PX for x, y in game)
    assert selected[0] is None
    # as the tax's SCV now picks it: the first click on the ground takes it
    del game[:]
    assert trial.select_building(io, first)
    assert selected[0] == "centre" and len(game) == 1
    # the other centre was hit before and still is, by the first click
    second = next(b for b in m["slots"][trial.SLOT]["buildings"]
                  if b["type"] == "Command Center" and (b["x"] // 32, b["y"] // 32) == (209, 49))
    io, selected = StubIO(), [None]
    game, _ = centre_game(io, second, selected)
    assert trial.select_building(io, second) and len(game) == 1


def test_another_building_still_selected_is_not_taken_for_the_command_centre(monkeypatch):
    """Trial 48, 7:53: the building just landed at Warsaw was still
    selected when the command centre was clicked for. The clicks missed,
    "a building is selected" held all the same, and the SCV's key and
    button went to that building, which made an aircraft for 400
    minerals and 400 gas. A centre now counts as selected only when the
    card shows a centre's first button."""
    m = trial.load_map()
    first = next(b for b in m["slots"][trial.SLOT]["buildings"]
                 if b["type"] == "Command Center" and (b["x"] // 32, b["y"] // 32) == (157, 51))
    # the centre is gone (lost, say): no click takes it
    io, selected = StubIO(), ["airport"]
    game, _ = centre_game(io, first, selected, there=False)
    assert not trial.select_building(io, first)              # (it was "selected" before)
    assert selected[0] == "airport" and len(game) >= len(trial.BUILDING_SPOTS)
    # where it stands, it is picked although the other building was selected
    io, selected = StubIO(), ["airport"]
    game, _ = centre_game(io, first, selected)
    assert trial.select_building(io, first) and selected[0] == "centre"
    # any other building is picked as before: any building's buttons pass
    bay = {"type": "Engineering Bay", "x": first["x"], "y": first["y"]}
    io, selected = StubIO(), ["airport"]
    centre_game(io, bay, selected)
    assert trial.select_building(io, bay)


def test_warsaw_s_building_waits_until_the_city_is_clear(monkeypatch):
    """Trial 45: a Starport was sent to Warsaw at 2:24, as the first hit
    died there, and was never seen again. Now a building for a city the
    enemy holds waits, and goes from the tax rounds once it is clear; it
    is then landed where its middle is inside Warsaw's area."""
    m, st, io, watch, flown, guards = setup(monkeypatch, countdown_at(150))
    w = trial.place(m, "Warsaw 200")
    watch = StubWatch((), blob((w["x"], w["y"]), 5))     # Axis at Warsaw
    io.shot = lambda label, keep=True: "pic"
    trial.flights_after(io, m, st, 1, watch)
    assert "Warsaw 200" not in [c for _, _, c in flown]
    assert "Warsaw 200" in st.flights_waiting
    assert sum("Warsaw 200 is not clear yet" in l for l in io.lines) == 1
    trial.flights_after(io, m, st, 1, watch)             # said once
    assert sum("Warsaw 200 is not clear yet" in l for l in io.lines) == 1
    # still held: it keeps waiting through the tax rounds
    trial.tax_rounds(io, watch, m, st, "pic")
    assert "Warsaw 200" not in [c for _, _, c in flown]
    # the hit has cleared it: now it goes, once
    clear = StubWatch(blob((w["x"], w["y"]), 5), ())
    trial.tax_rounds(io, clear, m, st, "pic")
    assert [c for _, _, c in flown].count("Warsaw 200") == 1
    assert not st.flights_waiting and "Warsaw 200" in st.flights_cities
    assert "Warsaw 200" in st.tax_sent and st.landed["Warsaw 200"] is False
    io.t += trial.TAX_EVERY
    trial.tax_rounds(io, clear, m, st, "pic")
    assert [c for _, _, c in flown].count("Warsaw 200") == 1
    # with no watch (as before): sent at once
    m2, st2, io2, _, flown2, _ = setup(monkeypatch, countdown_at(150))
    trial.flights_after(io2, m2, st2, 1)
    assert "Warsaw 200" in [c for _, _, c in flown2]


class Money:
    """A whole screen whose minerals read as a given number."""
    size = tuple(live.SCREEN)

    def __init__(self, minerals):
        self.minerals = minerals


def test_the_log_says_what_each_tax_brought_in(monkeypatch):
    """Trial 45: 3,150 minerals came in at all four taxes, Russia's own
    cities and no other, with a Factory standing by Krakow for two of
    them. Nothing in the log said so. (Trial 46: the first version
    wanted two readings alike within twelve seconds; the readings came
    further apart than that and it wrote nothing.)"""
    monkeypatch.setattr(trial.numbers, "read_minerals", lambda pic: pic.minerals)
    st, io = trial.State(), StubIO()
    # readings a few seconds apart, the number still counting up at one
    for t, m in ((0, 40), (9, 40), (17, 2800), (24, 3190), (33, 3190)):
        io.t = t
        trial.tax_ledger(io, st, Money(m))
    assert [l for l in io.lines if l.startswith("tax:")] == [
        "tax: 3150 minerals came in at the tax, what Russia's own cities "
        "pay: no taken city paid"]
    assert st.tax_income == [(33, 3150)]
    # the next round, with Warsaw and Krakow paying, and marines bought
    # straight after: the most it reached is what came in
    for t, m in ((200, 0), (215, 3550), (226, 2900)):
        io.t = t
        trial.tax_ledger(io, st, Money(m))
    assert io.lines[-1] == ("tax: 3550 minerals came in at the tax, 400 more "
                            "than Russia's own cities pay")
    # marines bought do not read as a tax; nor does a picture that is not one
    st2, io2 = trial.State(), StubIO()
    for t, m in ((0, 3000), (2, 2500), (4, 2000), (6, 2600)):
        io2.t = t
        trial.tax_ledger(io2, st2, Money(m))
    trial.tax_ledger(io2, st2, None)
    trial.tax_ledger(io2, st2, "pic")
    assert not io2.lines


def test_the_plan_s_turn_south_stands_against_the_general_s_east():
    """Trial 45: the general said Warsaw at every look, so the turn south
    that both strong players make after the first tax never came: three
    hits died at Warsaw, and Romania and Belgrade's factory were never
    tried. The general may still send a hit south when the plan says
    north."""
    st, io = trial.State(), StubIO()
    st.t0 = 0.0
    io.t = 260.0                                    # 4:20: the plan says south
    assert trial.planned_front(260) == "south"
    st.advised = ("Warsaw", 250.0)
    assert trial.choose_target(io, None, st) == "Romania 300"
    assert any("the general said Warsaw" in l for l in io.lines)
    io.t, st.advised = 500.0, ("Warsaw", 490.0)     # 8:20: north, and so it is
    assert trial.planned_front(500) == "north"
    assert trial.choose_target(io, None, st) == "Berlin 1000"
    st.advised = ("Romania 300", 495.0)             # the general may go south
    assert trial.choose_target(io, None, st) == "Romania 300"
