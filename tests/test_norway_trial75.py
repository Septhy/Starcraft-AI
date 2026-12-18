"""Trial 75 (docs/norway-notes.md): the drop goes in ahead of Russia, and
to no city.

What happened: on "gone east" the bot said it flew to a city and aimed
the drop two tiles in front of Russia's foremost men; Russia's men went
on a tile a second, and by the time the last of ours was out they were
14 tiles ahead of our men. On "gone balks" Russia's army stood all round
the city's place while the fight was south of it: the ten of its pixels
nearest the city's place were its rear, and the men came down 7 to 12
tiles behind its foremost men. Both times the men were then sent on to
the city's place.

The owner, 12 December 2026: "When Russia hits, Norway should always drop
ahead of Russia's forces (into the enemy)", and on Russia's word "it
shouldn't drop on any specificed city. It must drop where the main battle
(action) is naturally occurring when Russia hits."

Two real pictures (the minimap alone, cut from the trial's frames: no
chat, no names, no kills list) and the simulated game whose screen
answers late (tests/test_norway.py).
"""
from bot import norway, trial
from eyes import live
from tests.test_norway import (HIS_BY_WARSAW, Allies, flying_drop, gone, his_men, on_screen,
                               russia_gone, steps)
from tests.test_norway_trial74 import FRONT, Minimap, far, moved_front
from tests.test_norway_trial74_home import chat_world, say_heard, tell

CITIES = ("Berlin", "Warsaw", "Romania", "Hungary", "Konigsberg")
# Russia's army and his as they stood at trial 75's second drop: its army
# round a city's place (Romania 300 is at 153.5, 123.5), his body south-west
ARMY_SOUTH = [(146 + 0.9 * (i % 8), 122 + 0.9 * (i // 8)) for i in range(64)]
HIS_SOUTH = [(138 + 0.9 * (i % 10), 130 + 0.9 * (i // 10)) for i in range(80)]


def minimap(name):
    return on_screen(f"minimap_trial75_{name}.png",
                     (live.DRAWN["left"] - 4, live.DRAWN["top"] - 4))


def side(m, word):
    return norway.side_point(m, (norway.BATTLE, 0.0, word))


def city(m, name):
    c = trial.place(m, name)
    return c["x"] / 32, c["y"] / 32


# ------------------------------------------------------- the real pictures
def test_trial_75_s_first_drop_is_aimed_ahead_of_russia_s_foremost_men():
    """Trial 75 at 5:10, the last aim of the first drop: Russia's foremost
    men at about (132, 87), his body west of them; the bot aimed at (130,
    88), on Russia's foremost men, who were 14 tiles on when our last man
    was out. Now: FRONT_AHEAD tiles on from them toward his body."""
    m, watch, pic = trial.load_map(), Minimap(), minimap("east")
    point, seen, body, front = norway.battle_point(watch, pic, m, norway.BATTLE, (),
                                                   side(m, "gone east"))
    assert seen >= norway.FRONT_MEN and norway.on_land(*point)
    assert 129 <= front[0] <= 134 and 84 <= front[1] <= 90       # Russia's foremost men
    assert 116 <= body[0] <= 124 and 89 <= body[1] <= 94         # his body, west of them
    assert abs(far(point, front) - norway.FRONT_AHEAD) <= 0.5    # ahead of its men,
    assert far(point, body) < far(front, body)                   # toward his body:
    assert point[0] <= front[0] - 7 and far(point, (130, 88)) >= 7   # not where it was aimed
    assert far(point, city(m, "Berlin 1000")) > 15               # and on no city
    assert norway.drop_point(watch, pic, m, norway.BATTLE, (), side(m, "gone east")) == \
        (point, seen)


def test_trial_75_s_second_drop_is_aimed_at_the_fight_not_behind_russia_s_army():
    """Trial 75 at 9:15, the second drop's men coming down at (146, 117):
    Russia's army stood all round the city's place, its foremost men
    south of it at about (146, 128) against his body at (139, 134); our
    men were 11 tiles north of them, in Russia's rear. The battle is read
    where its army meets his, whatever city the word once stood for, and
    the drop goes on from its foremost men toward his body."""
    m, watch, pic = trial.load_map(), Minimap(), minimap("balks")
    point, seen, body, front = norway.battle_point(watch, pic, m, norway.BATTLE, (),
                                                   side(m, "gone balks"))
    assert seen >= norway.FRONT_MEN and norway.on_land(*point)
    assert 144 <= front[0] <= 149 and 125 <= front[1] <= 131     # Russia's foremost men
    assert 136 <= body[0] <= 142 and 131 <= body[1] <= 137       # his body, south-west
    assert point[1] >= front[1] + 4 and far(point, front) <= norway.FRONT_AHEAD + 0.5
    assert far(point, (146, 117)) >= 15                          # (where the men stood)
    assert far(point, city(m, "Romania 300")) > 10               # no city's place
    # the word says only that Russia hits: the same battle for either word
    assert norway.battle_point(watch, pic, m, norway.BATTLE, (), side(m, "gone east"))[0] == point


# ------------------------------------------------------ Russia's word: no city
def test_russia_s_word_names_no_city_in_the_chat_the_log_or_the_board(monkeypatch):
    """The owner: "When Russia says gone east, Norway says it drop a
    "Berlin" - it shouldn't drop on any specificed city." The word's goal
    is Russia's battle; the confirmation, the drop's line in the log and
    the board name no city. An ally's "@N drop <city>" keeps its city."""
    m = trial.load_map()
    for word in ("gone east", "gone balks"):
        assert norway.heard_go(m, word) == (norway.BATTLE, word)
    assert norway.heard_go(m, "@N drop Berlin") == ("Berlin 1000", "order")
    m, w, st, c = chat_world()
    st.drop_count, st.drop_full = 7, set(range(6))
    say_heard(w, m, st, ("brown", "Ally: gone east"))
    assert tell(w, c) == ["Norway: flying to Russia's battle, 6/7 full."]
    say_heard(w, m, st, ("brown", "Ally: gone balks"))
    typed = tell(w, c)
    assert typed == ["Norway: flying to Russia's battle, 6/7 full."]
    assert len(typed[0]) <= norway.CHAT_LONGEST <= 60
    say_heard(w, m, st, ("brown", "Ally: @N drop Berlin"))
    assert tell(w, c) == ["Norway: Dropships to Berlin now, 6 of 7 full."]
    # the board, while the word stands
    board = norway.State()
    board.go = (norway.BATTLE, w.t, "gone balks")
    said = norway.board_facts(w, board)
    assert said["asked of us"].startswith("drop at Russia's battle (gone balks)")
    assert not any(name in str(said) for name in CITIES)
    # the drop's line in the log, and the plan in a status line
    m, w, st, allies = flying_drop(monkeypatch)
    line = next(l for l in w.lines if "fly to unload" in l)
    assert " for Russia's battle (gone east; in front of Russia's men, " in line
    assert not any(name in line for name in CITIES)
    assert st.last_go[0] == norway.BATTLE
    assert norway.plan_words(st) == "flying to Russia's battle"


# ------------------------------------------------- ahead of Russia, into his
def test_the_drop_comes_down_ahead_of_russia_s_foremost_men_toward_his_body():
    """Russia's army stands round a city's place and meets his south-west
    of it (trial 75's second drop). The foremost men are those of its
    army nearest his body, not those nearest any city; the drop point is
    FRONT_AHEAD tiles on from them toward his body, in among his."""
    m = trial.load_map()
    watch = Allies(ARMY_SOUTH, HIS_SOUTH)
    point, seen, body, front = norway.battle_point(watch, "pic", m, norway.BATTLE)
    assert seen >= norway.FRONT_MEN
    assert front[0] <= 149 and front[1] >= 125.5         # its men nearest his (south-west)
    assert 140 <= body[0] <= 144 and 131 <= body[1] <= 135
    assert abs(far(point, front) - norway.FRONT_AHEAD) <= 1.0
    assert far(point, body) < far(front, body)
    xs, ys = [x for x, _ in HIS_SOUTH], [y for _, y in HIS_SOUTH]
    assert min(xs) - 1 <= point[0] <= max(xs) + 1 and min(ys) - 1 <= point[1] <= max(ys) + 1
    assert far(point, city(m, "Romania 300")) > 12       # not by the city's place
    # a thin party of his: no farther on than its far side
    thin = Allies(FRONT, HIS_BY_WARSAW)
    point, _, _, front = norway.battle_point(thin, "pic", m, norway.BATTLE)
    assert min(x for x, _ in HIS_BY_WARSAW) - 1 <= point[0] < front[0] - 4


def test_of_two_battles_the_bigger_is_russia_s_and_an_order_keeps_its_city():
    """ "It must drop where the main battle (action) is naturally
    occurring": of two places where Russia's army meets his, the one with
    more of its army in it, whichever side of the map its word names; the
    word's side decides only between two of like size. An ally's order
    for a city with no battle near goes on that city."""
    m = trial.load_map()
    both = Allies(FRONT + ARMY_SOUTH, HIS_BY_WARSAW + HIS_SOUTH)
    found = norway.battles(both, "pic", m)
    assert len(found) == 2 and found[0][0] > found[1][0] / norway.BATTLE_CLOSE
    for word in ("gone east", "gone balks"):
        front = norway.battle_point(both, "pic", m, norway.BATTLE, (), side(m, word))[3]
        assert far(front, (148, 127)) <= 5               # the bigger: the southern one
    # two of like size: the one on the side its word names
    north = [(x - 18, y - 36) for x, y in ARMY_SOUTH]    # (128 to 134, 86 to 92: by Warsaw)
    his_north = [(x - 18, y - 36) for x, y in HIS_SOUTH]
    like = Allies(north + ARMY_SOUTH, his_north + HIS_SOUTH)
    found = norway.battles(like, "pic", m)
    assert len(found) == 2 and found[1][0] >= found[0][0] * norway.BATTLE_CLOSE
    east = norway.battle_point(like, "pic", m, norway.BATTLE, (), side(m, "gone east"))[3]
    balks = norway.battle_point(like, "pic", m, norway.BATTLE, (), side(m, "gone balks"))[3]
    assert east[1] < 100 < balks[1]
    # an order names its city: none of Russia's battles near it, on the city
    assert norway.drop_point(both, "pic", m, "London 400") == (city(m, "London 400"), 0)
    # Russia's word with no battle seen: no drop point (they fly with its army)
    assert norway.drop_point(Allies(FRONT), "pic", m, norway.BATTLE) == (None, 0)


def test_a_battle_far_from_the_one_flown_to_is_believed_at_the_second_look(monkeypatch):
    """The drop is aimed again from fresh looks while it flies. A look
    that puts the battle more than FRONT_JUMP tiles from the drop point
    (a picture torn in the taking, as one of trial 75's frames was; or
    another battle grown bigger) is believed only when the next look
    shows it there too."""
    m, w, st, allies = flying_drop(monkeypatch)
    first = st.drop_at
    st.drop_arrive = w.t + 100.0                         # (a long flight)
    unloads = lambda: len([o for o in w.orders if o[0] == "unload"])
    sent = unloads()

    def look():
        w.sleep(norway.FRONT_LOOK_EVERY + 0.1)
        return norway.follow_front(w, allies, m, st, "pic")
    held = allies.px, allies.foe
    moved_front(allies, (16.0, 34.0))                    # one look: far away
    assert not look() and st.drop_at == first and unloads() == sent
    allies.px, allies.foe = held                         # the next: where it was
    assert not look() and st.drop_at == first and st.front_jump is None
    moved_front(allies, (16.0, 34.0))                    # two looks running: believed
    assert not look() and st.drop_at == first
    assert look() and unloads() == sent + 1
    assert far(st.drop_at, first) > norway.FRONT_JUMP
    assert far(st.drop_at, st.front_men) <= norway.FRONT_AHEAD + 0.5
    assert any("Russia's front has moved" in l and "aimed there" in l for l in w.lines)


# ------------------------------------------------------- the men, once down
def test_the_men_go_on_into_the_enemy_and_to_no_city():
    """The men's attack-move after the landing: at Russia's battle to the
    middle of his that shows near them; in among his, ASHORE_ON tiles on
    along Russia's line of advance (never back toward its men); none of
    his left near, to the enemy's body at Russia's nearest battle; and
    with nowhere to go they stay. An order's drop keeps its city."""
    m = trial.load_map()
    st = norway.State()
    st.front_men = (131.0, 91.0)
    st.ashore = [(121.0, 91.0), None, 0.0, 2]
    ahead = [(111 + 0.7 * (i % 3), 90 + 0.7 * (i // 3)) for i in range(9)]
    to = norway.ashore_toward(st, Allies([], ahead), m, "pic")
    assert far(to, (111.7, 90.7)) <= 1.5                 # his, nine tiles on
    among = [(120.5 + 0.7 * (i % 3), 90.3 + 0.7 * (i // 3)) for i in range(9)]
    to = norway.ashore_toward(st, Allies([], among), m, "pic")
    assert abs(to[0] - (121.0 - norway.ASHORE_ON)) <= 0.5 and abs(to[1] - 91.0) <= 0.5
    st.ashore = [(150.0, 100.0), None, 0.0, 2]           # the fight has gone on
    to = norway.ashore_toward(st, Allies(FRONT, HIS_BY_WARSAW), m, "pic")
    assert far(to, (125.7, 90.7)) <= 1.5                 # his body at Russia's battle
    assert norway.ashore_toward(st, Allies(FRONT), m, "pic") is None
    berlin = city(m, "Berlin 1000")
    st.ashore = [(121.0, 91.0), berlin, 0.0, 2]          # an order's drop: its city
    assert norway.ashore_toward(st, Allies([], among), m, "pic") == berlin


# ------------------------------------------------ what stands: the safety
def test_russia_s_attack_has_not_gone_while_the_minimap_shows_its_battle(monkeypatch):
    """The drop point is ahead of Russia's men, so the camera there need
    not see any of them. The drop is not turned home for that while the
    minimap shows its army meeting his by the drop point; once it does
    not, and the camera sees none of its men at the drop point or where
    its foremost men were, the Dropships turn home with the men aboard,
    as before."""
    m, w, st, allies = flying_drop(monkeypatch)
    gone(w, "brown")                                     # none of Russia's in the picture
    assert steps(w, allies, m, st, 2) == [None, None] and st.cycle == "out"
    russia_gone(w, allies)                               # and its battle off the minimap
    assert steps(w, allies, m, st, 2) == [None, "Russia's attack at the drop point gone"]
    assert st.cycle == "back" and st.turned_back


def test_the_landing_s_trade_still_decides_ahead_of_russia(monkeypatch):
    """ "Always ... into the enemy" is not built over the landing's trade:
    with his men at the drop point more than ours can take, the Dropships
    wait short of it for an opening, as before (the question is put to
    the owner in the notes)."""
    m, w, st, allies = flying_drop(monkeypatch)
    his_men(w, m, allies, st.drop_at)
    steps(w, allies, m, st, 2)
    assert st.cycle == "hold"
