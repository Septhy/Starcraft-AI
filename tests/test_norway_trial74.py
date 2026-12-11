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
    mm.red = block(spot, norway.HI_REACH)                           # the fight is over
    turns(w, c, 10)
    assert w.depots == [norway.HI_DEPOT_SPOTS[0]]
    assert [o[1] for o in w.orders if o[0] == "depot"] == [(scv,)]  # the one that walked
    assert st.hi_stage == "built" and norway.guarded(st, w.t)
    assert norway.scvs_held(w, st)                                  # no repair order meanwhile
    assert any(s[0] == "depot by the Heavy Industry" for s in st.sites)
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
