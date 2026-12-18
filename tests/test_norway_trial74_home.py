"""Trial 74 (11 December 2026): the depot by the Heavy Industry, and
Norway's word in the chat (docs/norway-notes.md). In the simulated game
of tests/test_norway.py, whose screen answers late."""
import types

from bot import norway, trial
from eyes import live
from tests import test_norway as tn

T = norway.T


class Minimap:
    """What the minimap shows, for the Heavy Industry's look: Germany's
    red and our own colour as sets of drawn pixels."""

    def __init__(self):
        self.red, self.ours = set(), set()

    def others(self, picture, slots):
        return set(self.red)

    def units(self, picture):
        return set(self.ours)


def block(xy, reach):
    c, r = live.to_drawn(*xy)
    return {(c + i, r + j) for i in range(-reach, reach + 1)
            for j in range(-reach, reach + 1)}


def retake_world(monkeypatch, lag=0.25):
    """Two SCVs by Arkhangelsk on their key, a retake of Finland gone,
    and the minimap with Germany's red on the Heavy Industry."""
    tn.eyes_on(monkeypatch)
    w, st = tn.depot_world()
    w.lag = lag
    m = trial.load_map()
    mm = Minimap()
    spot = norway.heavy_industry_spot(m)
    mm.red = block(spot, norway.HI_REACH)
    st.finland_again_at = 0.0
    c = types.SimpleNamespace(io=w, st=st, mapdata=m, watch=mm, picture=object())
    return w, st, m, mm, spot, c


def turns(w, c, seconds):
    end = w.t + seconds
    while w.t < end:
        if norway._hi_depot_due(c):
            norway._hi_depot(c)
        w.sleep(1.0)


def test_the_heavy_industry_is_the_map_s_wreck_at_factory_10():
    m = trial.load_map()
    x, y = norway.heavy_industry_spot(m)
    assert (x, y) == (4464, 1120)
    place = trial.place(m, "Factory 10")
    for tx, ty in norway.HI_DEPOT_SPOTS:    # every spot inside the place's box
        for px, py in ((tx * T, ty * T), ((tx + 3) * T, (ty + 2) * T)):
            assert abs(px - place["x"]) <= place["w"] / 2
            assert abs(py - place["y"]) <= place["h"] / 2
    # (ground that takes a building: Germany's depot and Barracks stand there)
    german = {(k, bx, by) for k, bx, by in norway.german_buildings(m)}
    assert ("Supply Depot", 4464, 1024) in german and ("Barracks", 4576, 1008) in german


def test_who_holds_the_heavy_industry_is_read_off_the_minimap():
    m = trial.load_map()
    mm = Minimap()
    spot = norway.heavy_industry_spot(m)
    assert norway.heavy_industry_holder(mm, None, m) is None        # nothing shows
    mm.red = block(spot, norway.HI_REACH)
    assert norway.heavy_industry_holder(mm, None, m) == "Germany"
    mm.red, mm.ours = set(), block(spot, norway.HI_REACH)
    assert norway.heavy_industry_holder(mm, None, m) == "ours"
    # our men over Germany's: not told at this look
    mm.red = set(list(block(spot, 1))[:4])
    assert norway.heavy_industry_holder(mm, None, m) is None
    # Germany's men elsewhere in Finland say nothing of it
    mm.red, mm.ours = block((spot[0] + 8 * T, spot[1]), 2), set()
    assert norway.heavy_industry_holder(mm, None, m) is None
    assert not norway.heavy_industry_quiet(mm, None, m)
    mm.red = block(spot, norway.HI_REACH)
    assert norway.heavy_industry_quiet(mm, None, m)                 # its own red only


def test_a_retake_brings_an_scv_and_builds_a_depot_by_the_heavy_industry(monkeypatch):
    """Germany holds the Heavy Industry when a retake goes: one SCV walks
    to Kiruna; while Germany's men show by the Heavy Industry it waits;
    then it builds a supply depot on the first free spot inside Factory
    10, the depot is written down as under construction (Esc is its
    Cancel), and when the minimap shows the Heavy Industry in our colour
    the job is done."""
    w, st, m, mm, spot, c = retake_world(monkeypatch)
    mm.red |= block((spot[0] + 3 * T, spot[1] + 3 * T), 1)          # his men by it
    assert len(mm.red) - 25 > norway.HI_QUIET
    turns(w, c, 20)
    moves = [o for o in w.orders if o[0] == "move"]
    assert len(moves) == 1 and len(moves[0][1]) == 1                # one SCV, once
    assert abs(moves[0][2][0] - norway.KIRUNA[0]) <= 2 and \
        abs(moves[0][2][1] - norway.KIRUNA[1]) <= 2
    scv = moves[0][1][0]
    assert st.hi_stage == "walk" and not w.depots
    assert st.scv_busy[scv] >= norway.HI_WALK                       # the depots' job leaves it
    assert any("waits" in l for l in w.lines)
    turns(w, c, norway.HI_WALK + 20)                                # a long fight
    assert st.scv_busy[scv] > w.t and not w.depots                  # it is kept for this
    mm.red = block(spot, norway.HI_REACH)                           # the fight is over
    turns(w, c, 10)
    assert w.depots == [norway.HI_DEPOT_SPOTS[0]]
    assert [o[1] for o in w.orders if o[0] == "depot"] == [(scv,)]  # the one that walked
    assert st.hi_stage == "built" and norway.guarded(st, w.t)
    assert norway.scvs_held(w, st)                                  # no repair order meanwhile
    assert any(s[0] == "Heavy Industry depot" for s in st.sites)
    turns(w, c, 60)
    assert len(w.depots) == 1                                       # not placed twice
    mm.red, mm.ours = set(), block(spot, norway.HI_REACH)           # the map gave it
    turns(w, c, 10)
    assert st.hi_stage == "ours" and not norway._hi_depot_due(c)
    assert sum("the Heavy Industry is ours" in l for l in w.lines) == 1
    assert w.refused == 0


def test_no_depot_while_the_heavy_industry_is_ours_or_no_retake_has_gone(monkeypatch):
    w, st, m, mm, spot, c = retake_world(monkeypatch)
    mm.red, mm.ours = set(), block(spot, norway.HI_REACH)           # ours (trial 74)
    turns(w, c, 30)
    assert not w.orders and st.hi_stage is None
    w, st, m, mm, spot, c = retake_world(monkeypatch)
    st.finland_again_at = None                                      # the first attack
    turns(w, c, 30)
    assert not w.orders and st.hi_stage is None


def test_the_depot_goes_on_the_next_spot_and_is_given_up_after_its_tries(monkeypatch):
    w, st, m, mm, spot, c = retake_world(monkeypatch)
    x, y = norway.HI_DEPOT_SPOTS[0]
    w.blocked |= {(x + i, y + j) for i in range(3) for j in range(2)}
    turns(w, c, 20)
    assert w.depots == [norway.HI_DEPOT_SPOTS[1]] and w.refused == 0
    # Germany's still after the wait (the SCV was killed): tried again, and
    # with both spots taken given up, said once
    w, st, m, mm, spot, c = retake_world(monkeypatch)
    for x, y in norway.HI_DEPOT_SPOTS:
        w.blocked |= {(x + i, y + j) for i in range(3) for j in range(2)}
    turns(w, c, 120)
    assert not w.depots and st.hi_stage == "given up" and w.refused == 0
    assert sum("given up" in l for l in w.lines) == 1
    assert not norway._hi_depot_due(c)


# ------------------------------------------------- Norway's word in the chat
def chat_world():
    m = trial.load_map()
    w = tn.World([])
    w.type_text = lambda text: w.lines.append("typed " + text)
    st = norway.State()
    st.ears = tn.Ears()
    st.allied_chat = True
    c = types.SimpleNamespace(io=w, st=st, mapdata=m, watch=None, picture=None)
    return m, w, st, c


def say_heard(w, m, st, *lines):
    st.ears.queue = list(lines)
    norway.heard(w, m, st)


def tell(w, c, seconds=10):
    """The job "tell the allies" at its turns; the lines it typed."""
    before = len(w.lines)
    end = w.t + seconds
    while w.t < end:
        if norway._tell_due(c):
            norway._tell(c)
        w.sleep(0.5)
    return [l[len("typed "):] for l in w.lines[before:] if l.startswith("typed ")]


def test_an_ally_s_word_to_go_is_confirmed_in_one_line():
    """"gone east", "gone balks" and "@N drop <city>" from an ally: one
    line to the allies saying where the Dropships go, when, and how many
    of them are full. An enemy's line is not answered. Since trial 75
    Russia's word is answered with no city (the owner, 12 December 2026:
    "it shouldn't drop on any specificed city"): the Dropships fly to
    Russia's battle, wherever that is."""
    m, w, st, c = chat_world()
    st.drop_count, st.drop_full = 5, {0, 1, 2}
    say_heard(w, m, st, ("red", "Foe: gone east"))
    assert not st.answers and tell(w, c) == []
    say_heard(w, m, st, ("brown", "Ally: gone east"))
    assert st.go[0] == norway.BATTLE
    assert tell(w, c) == ["Norway: flying to Russia's battle, 3/5 full."]
    say_heard(w, m, st, ("brown", "Ally: gone balks"))
    assert tell(w, c) == ["Norway: flying to Russia's battle, 3/5 full."]
    say_heard(w, m, st, ("brown", "Ally: @N drop Warsaw"))
    assert tell(w, c) == ["Norway: Dropships to Warsaw now, 3 of 5 full."]
    assert all(len(l) - len("typed ") <= norway.CHAT_LONGEST
               for l in w.lines if l.startswith("typed "))
    # and typed to the allies, never to everyone: Enter with the chat set
    # to allies, or Ctrl+Enter
    assert all(l.startswith("chat to allies: Norway:") for l in w.lines
               if l.startswith("chat to"))


def test_the_confirmation_says_when_nothing_can_go():
    m, w, st, c = chat_world()
    say_heard(w, m, st, ("brown", "Ally: gone east"))
    assert tell(w, c) == ["Norway: gone east heard. No Dropships yet."]
    st.drop_count = 4
    say_heard(w, m, st, ("brown", "Ally: gone balks"))
    assert tell(w, c) == ["Norway: gone balks heard. 0 of 4 Dropships full, loading."]
    st.drop_full, st.cycle = {0, 1}, "out"
    say_heard(w, m, st, ("brown", "Ally: @N drop Berlin"))
    assert tell(w, c) == ["Norway: Berlin heard. The Dropships are away now."]
    st.cycle = "home"
    say_heard(w, m, st, ("brown", "Ally: @N drop nowhereland"))
    assert st.go[0] == "Berlin 1000"                 # (the last word stands)
    assert tell(w, c) == ["Norway: drop where? I do not know that city."]


def test_the_same_heard_line_is_answered_once():
    """The reader may give a line again while it stands on the screen:
    it is one line. The same words written again later are a new one."""
    m, w, st, c = chat_world()
    st.drop_count, st.drop_full = 2, {0, 1}
    for _ in range(4):
        say_heard(w, m, st, ("brown", "Ally: gone east"), ("brown", "Ally: @N status"))
        w.sleep(2)
    typed = tell(w, c, 20)
    assert len(typed) == 2 and len(set(typed)) == 2
    w.sleep(norway.SAME_LINE)
    say_heard(w, m, st, ("brown", "Ally: @N status"))
    assert len(tell(w, c)) == 1
    # two words to go before the first is answered: only the last is confirmed
    w.sleep(norway.SAME_LINE)
    say_heard(w, m, st, ("brown", "Ally: gone east"), ("brown", "Ally: gone balks"))
    assert [l.split(",")[0] for l in tell(w, c)] == \
        ["Norway: flying to Russia's battle"]


def test_status_is_answered_with_the_full_dropships_and_the_plan():
    """"@N status" from an ally: how many Dropships are full, of how many,
    and what Norway is doing, in one line of sixty letters at most."""
    m, w, st, c = chat_world()

    def status():
        w.sleep(norway.SAME_LINE)
        say_heard(w, m, st, ("brown", "Ally: @N status"))
        (line,) = tell(w, c)
        assert len(line) <= norway.CHAT_LONGEST
        return line
    assert status() == "Norway: 0 of 0 Dropships full. Plan: taking Finland."
    st.finland_again_at = 240.0
    assert status() == "Norway: 0 of 0 Dropships full. Plan: retaking Finland."
    st.finland_clear = True
    assert status() == "Norway: 0 of 0 Dropships full. Plan: making Dropships."
    st.drop_count, st.drop_full = 6, {0, 1, 2}
    assert status() == "Norway: 3 of 6 Dropships full. Plan: loading."
    st.drop_full, st.sent_full = set(range(6)), 6
    assert status() == "Norway: 6 of 6 Dropships full. Plan: waiting for the word."
    st.go = (norway.BATTLE, w.t, "gone east")
    assert status() == "Norway: 6/6 Dropships full. Plan: going to Russia's battle."
    st.go, st.last_go, st.cycle = None, (norway.BATTLE, w.t, "gone balks"), "out"
    assert status() == "Norway: 6/6 Dropships full. Plan: flying to Russia's battle."
    st.cycle = "hold"
    assert status() == "Norway: 6/6 full. waiting by Russia's battle."
    st.cycle = "back"
    assert status() == "Norway: 6 of 6 Dropships full. Plan: flying home."
    st.cycle, st.home_attack = "home", ("Oslo 1000", (97, 50))
    assert status() == "Norway: 6 of 6 Dropships full. Plan: defending Oslo."
    # a long city and twelve Dropships still fit a chat line
    st.home_attack, st.cycle = None, "out"
    st.drop_count, st.drop_full, st.sent_full = 12, set(range(12)), 12
    st.last_go = ("St. Nazaire 200", w.t, "order")
    assert status() == "Norway: 12/12 Dropships full. Plan: flying to St. Nazaire."
    # "@N status" is no word to go, and "@R status" is not Norway's
    st.cycle, st.go = "home", None
    w.sleep(norway.SAME_LINE)
    say_heard(w, m, st, ("brown", "Ally: @R status"))
    assert st.go is None and tell(w, c) == []


def test_an_answer_waits_its_turn_and_comes_before_other_lines():
    """The answer is typed by the job "tell the allies" at its own turn
    (the hands are in no other job's boxes then), ANSWER_GAP after the
    last line of ours and before the lines that wait CHAT_EVERY."""
    m, w, st, c = chat_world()
    st.finland_clear = True
    st.to_say.append("Norway: Finland not taken. Regrouping at Kiruna.")
    assert len(tell(w, c, 2)) == 1                  # (nothing said before: at once)
    st.to_say.append("Norway: we go at Finland again with 40 men.")
    say_heard(w, m, st, ("brown", "Ally: @N status"))
    assert norway.heard(w, m, st) is None and len(st.answers) == 1   # heard: nothing typed
    assert not any(l.startswith("typed") for l in w.lines[-1:])
    typed = tell(w, c, norway.ANSWER_GAP + 2)
    assert typed == ["Norway: 0 of 0 Dropships full. Plan: making Dropships."]
    assert st.to_say                                # the other line still waits
    assert len(tell(w, c, trial.CHAT_EVERY + 2)) == 1 and not st.to_say
