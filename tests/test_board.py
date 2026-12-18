"""The situation board (bot/board.py): what the bot believes of the game,
read off its pictures and written to the log. Nothing in play reads it
yet (docs/adaptive-plan.md, phase 1)."""
import os

import numpy as np
from PIL import Image

from bot import board, norway, schedule, trial
from eyes import foes, live
from eyes.minimap import SLOT_COLOURS

DATA = os.path.join(os.path.dirname(__file__), "data")
GREEN = (41, 235, 51)           # how the game draws our own side on the minimap
T = 32


def place(m, name):
    return next(p for p in m["places"] if p["name"] == name)


def screen(ours=(), buildings=(), others=None, view=None, beacons=()):
    """A whole screen, black but for a minimap drawn the way the game
    draws it: our things green, every other player in their colour, the
    view's rectangle white. Points are map pixels; each is a block of
    three by three minimap pixels."""
    a = np.zeros((1080, 1920, 3), dtype=np.uint8)
    mm, d = live.MINIMAP, live.DRAWN
    a[mm["top"] - 1, mm["left"]:mm["left"] + mm["width"]] = (200, 200, 200)   # its top border

    def block(xy, colour, half=1):
        c, r = live.to_drawn(*xy)
        a[d["top"] + r - half:d["top"] + r + half + 1,
          d["left"] + c - half:d["left"] + c + half + 1] = colour
    for xy in list(buildings) + list(ours):
        block(xy, GREEN)
    for slot, points in (others or {}).items():
        for xy in points:
            block(xy, SLOT_COLOURS[slot][1])
    for xy in beacons:
        block(xy, SLOT_COLOURS[6][1])
    if view is not None:
        c, r = live.to_drawn(*view)
        l, t, rr, b = d["left"] + c - 15, d["top"] + r - 8, d["left"] + c + 15, d["top"] + r + 8
        a[t, l:rr + 1] = a[b, l:rr + 1] = 255
        a[t:b + 1, l] = a[t:b + 1, rr] = 255
    return Image.fromarray(a)


def setup(m=None, home="Smolensk 200", watched=(), **kw):
    """A board for a side with a few buildings in one city."""
    m = m or trial.load_map()
    h = place(m, home)
    buildings = [(h["x"] + dx * T, h["y"] + dy * T) for dx, dy in ((-3, -2), (0, 0), (3, 2))]
    first = screen(buildings=buildings)
    watch = live.Watch(first, buildings, [])
    assert watch.ok
    b = board.Board(m, watch, first, 5, [0, 1, 7, 6], [2, 3, 4], watched=watched, **kw)
    return m, b, buildings


def looks(b, picture, t0, n=2, clock=None):
    """Show the board the same picture n times, EVERY apart. All the lines."""
    out = []
    for i in range(n):
        out += b.look(picture, t0 + i * board.EVERY, clock)
    return out


def test_a_fact_changes_only_when_two_looks_in_a_row_agree():
    """One bad picture must change nothing (the plan's rule for every
    fact on the board)."""
    f = board.Fact("ours")
    assert not f.offer("Germany", 1.0) and f.value == "ours"     # one look
    assert not f.offer("ours", 2.0)                              # it was a blip
    assert not f.offer("Germany", 3.0) and f.value == "ours"     # one look again
    assert f.offer("Germany", 4.5) and f.value == "Germany" and f.since == 4.5
    assert not f.offer("Germany", 6.0)
    g = board.Fact(False)
    assert not g.offer(None, 1.0) and g.offer(None, 2.0) and g.value is None


def test_a_city_changes_hands_on_the_board_after_two_looks():
    m = trial.load_map()
    w = place(m, "Warsaw 200")
    reds = [(w["x"] + dx * T, w["y"]) for dx in (-2, 0, 2)]
    m, b, home = setup(m, watched=["Warsaw 200"])
    held = screen(buildings=home, others={0: reds})
    looks(b, held, 0.0)
    assert b.holders["Warsaw 200"].value == "Germany"
    # our men walk in: fought over, but only at the second look that shows it
    men = [(w["x"] + dx * T, w["y"] + 2 * T) for dx in (-3, -1, 1, 3)]
    both = screen(ours=men, buildings=home, others={0: reds})
    assert all("Warsaw" not in x for x in b.look(both, 10.0))    # one look: nothing yet
    lines = b.look(both, 11.5)
    assert "board: Warsaw: Germany -> fought over" in lines
    # Germany is gone from it: ours
    lines = looks(b, screen(ours=men, buildings=home), 20.0)
    assert "board: Warsaw: fought over -> ours" in lines
    # one picture with a red blob (a bad look) changes nothing
    assert all("Warsaw" not in x for x in b.look(both, 30.0))
    assert all("Warsaw" not in x for x in b.look(screen(ours=men, buildings=home), 31.5))
    assert b.holders["Warsaw 200"].value == "ours"


def test_the_view_rectangle_and_the_beacons_are_not_the_white_player():
    """Read off Norway's trial 70 before this was seen: "the enemy is at
    our buildings" came and went with the camera, and every city with a
    beacon in it stood as "fought over". The rectangle that marks the
    view on the minimap is as pale as the computer player's colour, and
    the beacon in the middle of most cities is that player's building."""
    m = trial.load_map()
    assert len(m["beacons"]) == 77 + 14          # placed, and made by the triggers
    # (the "capitals": trial 47, the one at Leningrad, made at the start
    # for the computer player, kept Leningrad flipping between ours and
    # "fought over" for the whole game)
    assert [5136, 1632] in m["beacons"][77:]
    s = place(m, "Smolensk 200")
    beacon = min(m["beacons"], key=lambda p: (p[0] - s["x"]) ** 2 + (p[1] - s["y"]) ** 2)
    assert abs(beacon[0] - s["x"]) < 5 * T and abs(beacon[1] - s["y"]) < 5 * T
    m, b, home = setup(m)
    pic = screen(buildings=home, beacons=[beacon], view=(s["x"], s["y"]))
    assert all("enemy" not in x and "->" not in x for x in looks(b, pic, 0.0, n=4))
    assert b.holders["Smolensk 200"].value == "ours"
    assert not any(f.value for f in b.attacked.values())
    assert int(b.masks[6].sum()) == 0 and int(b.masks["hostile"].sum()) == 0
    # the white player's own troops beside them are still seen
    raid = screen(buildings=home, beacons=[beacon], view=(s["x"], s["y"]),
                  others={6: [(s["x"] + 5 * T, s["y"] - 2 * T), (s["x"] + 5 * T, s["y"] + 1 * T)]})
    lines = looks(b, raid, 20.0)
    assert any("the enemy is at our buildings by Smolensk" in x for x in lines)
    assert "board: Smolensk: ours -> fought over" in lines


def whole(name):
    """A whole screen, black but for a drawn minimap cut from a
    recorder's picture (tests/data), and the minimap's top border."""
    a = Image.new("RGB", tuple(live.SCREEN))
    a.paste(Image.open(os.path.join(DATA, name)).convert("RGB"),
            (live.DRAWN["left"], live.DRAWN["top"]))
    mm = live.MINIMAP
    border = Image.new("RGB", (mm["width"], 1), (200, 200, 200))
    a.paste(border, (mm["left"], mm["top"] - 1))
    return a


def red_of(a):
    return np.abs(a - np.array(SLOT_COLOURS[0][1])).max(axis=2) < board.COLOUR_REACH


def test_the_view_rectangle_over_our_own_men_is_found_and_left_out():
    """Trial 47, 1:17: the view's rectangle lay over our own men at
    Leningrad and Smolensk. Drawn over their green it is a pale green
    (180 to 200, 255, 180 to 200), too green to be found as white; in
    one picture in twenty it was not found, and its pieces were counted
    as the white player beside our buildings ("the enemy is at our
    buildings by Leningrad (58 pixels)", with no enemy near)."""
    pic = whole("minimap_rect_over_ours_trial47.png")
    a = live._drawn(pic)
    assert live._rect_in(a.min(axis=2) >= live.PALE[0]) is None      # not as white
    rect = live.view_rect(a)
    assert rect is not None
    assert [abs(v - w) <= 1 for v, w in zip(rect, (169, 72, 202, 88))] == [True] * 4
    around = (slice(66, 95), slice(163, 209))       # the rectangle and a few pixels round it
    watch = live.Watch.__new__(live.Watch)
    assert not any(163 <= c < 209 and 66 <= r < 95
                   for c, r in watch.others(pic, [live.WHITE_SLOT]))
    m, b, home = setup()
    assert int(b._sides(a, rect)[1][6][around].sum()) == 0
    # the right side is masked to its last column (view_rect's right is
    # one past it): no sliver of it is left
    outline = live.view_outline(a)
    assert outline[75:86, rect[2] - 3].all()


def test_germany_s_mass_at_berlin_is_not_taken_for_the_game_s_markers():
    """Trial 47, 11:30: Germany's men and buildings packed at Berlin.
    The first rule for the game's markers took any straight run of eight
    pixels for one, hid nearly all of Germany's red there, and the board
    had Berlin going from Germany to the white player and back. A marker
    is a thin line, 28 long or more; a mass is thick both ways."""
    a = live._drawn(whole("minimap_berlin_trial47.png"))
    red = red_of(a)
    m, b, home = setup()
    berlin = b.regions.around == b.regions.index[
        next(n for n in b.regions.names if n.startswith("Berlin"))]
    total = int((red & berlin).sum())
    assert total >= 200
    any_run = ((board._runs(red) >= 8) | (board._runs(red.T).T >= 8)) & red
    assert int((any_run & berlin).sum()) > 0.9 * total            # the first rule
    assert int((board._bars(red) & berlin).sum()) < 0.05 * total


def test_the_game_s_under_attack_marker_is_not_the_enemy():
    """Trial 46, 5:37: the game drew "under attack" in red, Germany's
    colour: bars closing in from the minimap's edges into a hollow
    square. Read as Germany, it was an attack on our buildings by
    Leningrad and Smolensk for a few seconds. Its lines and the two
    pixels round them (its corners and frayed ends) are left out; of
    Germany's own red beside it, almost nothing is."""
    before = red_of(live._drawn(whole("minimap_alert_before_trial46.png")))
    now = red_of(live._drawn(whole("minimap_alert_trial46.png")))
    marker = now & ~board._spread(before, 1)          # red now that was not before
    assert int(marker.sum()) > 500
    bars = board._bars(now)
    assert int((marker & ~bars).sum()) <= 0.03 * int(marker.sum())
    assert int((before & bars).sum()) <= 0.03 * int(before.sum())


def test_the_enemy_beside_our_buildings_is_named_and_named_gone():
    m, b, home = setup()
    s = place(m, "Smolensk 200")
    quiet = screen(buildings=home)
    raid = screen(buildings=home, others={0: [(s["x"] + 4 * T, s["y"]), (s["x"] + 4 * T, s["y"] + 3 * T)]})
    looks(b, quiet, 0.0)
    assert all("enemy" not in x for x in b.look(raid, 10.0))            # one look
    lines = b.look(raid, 11.5)
    assert any(x.startswith("board: the enemy is at our buildings by Smolensk") for x in lines)
    assert b.attacked["Smolensk 200"].value is True
    assert "enemy at our buildings: Smolensk" in b.line(12.0)
    # where he stands (for the defence, step 7.7): the middle of his
    # pixels by our buildings, within a minimap pixel
    x, y = b.enemy_by_ours("Smolensk 200")
    step = live.from_drawn(1.0, 0.0)[0] - live.from_drawn(0.0, 0.0)[0]
    assert abs(x - (s["x"] + 4 * T)) <= step and abs(y - (s["y"] + 1.5 * T)) <= step
    assert b.enemy_by_ours("Warsaw 200") is None and b.enemy_by_ours("Nowhere") is None
    lines = looks(b, quiet, 20.0)
    assert "board: no enemy at our buildings by Smolensk any more" in lines
    assert b.enemy_by_ours("Smolensk 200") is None
    # an enemy who stood there from the start (his own base next to ours) is no raid
    m2 = trial.load_map()
    first = screen(buildings=home, others={0: [(s["x"] + 4 * T, s["y"])]})
    watch = live.Watch(first, home, [])
    b2 = board.Board(m2, watch, first, 5, [0, 1, 7, 6], [2, 3, 4])
    assert all("enemy is at" not in x for x in looks(b2, first, 0.0, n=3))
    assert b2.enemy_by_ours("Smolensk 200") is None


def test_men_lost_are_told_from_men_who_walk_on_by_the_supply(monkeypatch):
    """Men who walk away, bunch up or board a Dropship leave the count
    of minimap pixels too (Norway's trial 70: "falling fast" at Narvik in
    the first half minute, when the men there had only set off for
    Kiruna). The supply falls only when they die."""
    m, b, home = setup()
    w = place(m, "Warsaw 200")
    men = [(w["x"] + dx * T * 2, w["y"] + dy * T * 2) for dx in range(-2, 3) for dy in (-1, 1)]
    reds = [(w["x"], w["y"]), (w["x"] + 3 * T, w["y"])]
    supply = [(120, 200)]
    monkeypatch.setattr(board.numbers, "read_supply", lambda pic: supply[0])
    monkeypatch.setattr(board.numbers, "read_minerals", lambda pic: 300)
    full = screen(ours=men, buildings=home, others={0: reds})
    few = screen(ours=men[:2], buildings=home, others={0: reds})
    assert all("falling" not in x for x in looks(b, full, 0.0, n=3))
    # they walked on: fewer pixels, the same supply
    assert all("falling" not in x for x in looks(b, few, 5.0, n=3))
    # the same again with the supply down by eight: they died
    m, b, home = setup()
    looks(b, full, 0.0, n=3)
    supply[0] = (112, 200)
    lines = looks(b, few, 5.0, n=4)     # (the supply is the middle of three readings)
    assert any(x.startswith("board: our men by Warsaw are falling fast") and
               "the supply down 8" in x for x in lines)


def test_the_enemy_in_view_is_read_only_where_the_minimap_shows_him(monkeypatch):
    m, b, home = setup()
    w = place(m, "Warsaw 200")
    calls = []

    def read(pic, skip=(), ship_skip=None):
        calls.append(1)
        return foes.Reading([(600, 300, 2)], [(700, 400, 3)], [(500, 200, 2)],
                            [(900, 500, 1, "Italy")])
    monkeypatch.setattr(board.foes, "read", read)
    away = screen(buildings=home, others={0: [(w["x"], w["y"])]},
                  view=(place(m, "Moscow 1000")["x"], place(m, "Moscow 1000")["y"]))
    looks(b, away, 0.0, n=4)
    assert calls == []                                                   # nothing of his in view
    here = screen(buildings=home, others={0: [(w["x"], w["y"])]}, view=(w["x"], w["y"]))
    lines = looks(b, here, 20.0, n=6)
    assert 1 <= len(calls) <= 3                                          # every SEE_EVERY, not every look
    said = [x for x in lines if x.startswith("board: in view by Warsaw")]
    assert said == ["board: in view by Warsaw: 2 Battlecruisers, 3 men, 2 fighters, "
                    "1 tank of Italy's"]
    assert "in view by Warsaw: 2 Battlecruisers" in b.line(28.0)


def test_the_line_says_what_we_have_where_the_enemy_is_and_what_the_bot_knows(monkeypatch):
    m = trial.load_map()
    w, s = place(m, "Warsaw 200"), place(m, "Smolensk 200")
    said = {"fleet": "9 Scouts on 90, parked", "asked of us": "go east at 5:00", "nothing": ""}
    m, b, home = setup(m, watched=["Warsaw 200"], facts=lambda: said,
                       round_of=trial.round_timer,
                       situations=[("no money", lambda b: "0 minerals at the most in the last round"
                                    if b.minerals == 0 else None)])
    monkeypatch.setattr(board.numbers, "read_minerals", lambda pic: 0)
    monkeypatch.setattr(board.numbers, "read_supply", lambda pic: (87, 200))
    men = [(s["x"] - 6 * T + i * 4 * T, s["y"] + 4 * T) for i in range(5)]
    pic = screen(ours=men, buildings=home, others={0: [(w["x"], w["y"]), (w["x"] + 4 * T, w["y"])],
                                                    7: [(place(m, "Madrid 1000")["x"], place(m, "Madrid 1000")["y"])]})
    lines = looks(b, pic, 0.0, n=2, clock=312.0)
    assert "board: no money: 0 minerals at the most in the last round" in lines
    line = b.line(3.0)
    assert line.startswith("board: 5:12 (round ")
    assert "minerals 0, supply 87/200" in line
    assert "our men: Smolensk 45" in line
    assert "the enemy at the places we watch: Warsaw Germany 18" in line
    assert "Madrid" not in line                 # far from anything of ours: not on the line
    assert "Germany: Warsaw" in line
    assert "no money: 0 minerals" in line
    assert "fleet: 9 Scouts on 90, parked; asked of us: go east at 5:00" in line
    assert "nothing" not in line
    # the line is written every LINE_EVERY seconds, not at every look
    written = [x for t in range(0, 40) for x in b.look(pic, 10.0 + t * board.EVERY, 320.0)
               if "our men:" in x]
    assert 3 <= len(written) <= 5


def test_a_picture_without_the_minimap_changes_nothing():
    m, b, home = setup(watched=["Warsaw 200"])
    looks(b, screen(buildings=home), 0.0)
    before = (b.looks, {k: f.value for k, f in b.holders.items()})
    for bad in (None, "a stand-in", Image.new("RGB", (300, 200)), Image.new("RGB", (1920, 1080))):
        assert b.look(bad, 5.0) == []
    assert (b.looks, {k: f.value for k, f in b.holders.items()}) == before and b.skipped == 4
    assert "4 pictures passed over" in b.summary()


class Io:
    def __init__(self):
        self.t, self.lines = 0.0, []

    def now(self):
        return self.t

    def log(self, text, quiet=False):
        self.lines.append((text, quiet))

    def shot(self, label, keep=True):
        return self.picture


class St:
    clock = None


def test_the_board_is_fed_from_the_pictures_the_bot_takes_and_never_stops_the_game():
    m, b, home = setup()
    io, st = Io(), St()
    st.board = b
    io.picture = screen(buildings=home)
    fed = board.Fed(io, st)
    assert fed.now() == 0.0                       # everything else is the game's own io
    for i in range(40):                           # a picture every 0.1 s for 4 s
        io.t = i * 0.1
        assert fed.shot("watch") is io.picture
    assert b.looks == 3                           # a look every EVERY seconds, not more
    assert all(quiet for _, quiet in io.lines)    # the log only, not the status line
    assert any(text.startswith("board: ") and "our men:" in text for text, _ in io.lines)
    # whatever goes wrong inside it, the game goes on and the log says so
    io.t = 100.0
    b.look = lambda *a: 1 / 0
    assert fed.shot("watch") is io.picture
    assert st.board is None
    assert io.lines[-1][0].startswith("board: switched off (ZeroDivisionError")
    io.t = 200.0
    assert fed.shot("watch") is io.picture        # and stays off


def test_a_raid_is_seen_between_the_full_looks_and_believed_when_it_stays():
    """Step 7.7: Norway's board (quick=True) looks at the enemy beside our
    buildings every QUICK seconds between its full looks, and believes he
    is there, or gone, once every look for ATTACK_HOLD seconds has said
    so. A sweep past our buildings for a second (the game's "under
    attack" bars) is not believed. The full looks stay EVERY apart, and
    the rest of the board is read only at them. Without quick looks a
    raid is believed on two looks, as before."""
    m, b, home = setup(quick=True)
    s = place(m, "Smolensk 200")
    io, st = Io(), St()
    st.board = b
    fed = board.Fed(io, st)
    quiet = screen(buildings=home)
    raid = screen(buildings=home, others={0: [(s["x"] + 4 * T, s["y"]),
                                              (s["x"] + 4 * T, s["y"] + 3 * T)]})
    fact = lambda: b.attacked.get("Smolensk 200", board.Held(False)).value

    def pictures(picture, start, seconds):
        io.picture = picture
        for i in range(int(seconds / 0.25)):        # a picture every 0.25 s
            io.t = start + i * 0.25
            fed.shot("watch")
    pictures(quiet, 0.0, 4.0)
    assert (b.looks, b.quick_looks) == (3, 5)       # full at 0, 1.5, 3; quick between
    pictures(raid, 4.0, 1.0)                        # a sweep of a second
    pictures(quiet, 5.0, 3.0)
    assert not fact() and not any("enemy is at" in t for t, _ in io.lines)
    held = {k: (f.value, f.since, f.offered) for k, f in b.holders.items()}
    looks, quick = b.looks, b.quick_looks
    pictures(raid, 8.0, 0.75)                       # he stays: quick looks at 8, 8.5
    assert (b.looks, b.quick_looks) == (looks, quick + 2) and not fact()
    assert {k: (f.value, f.since, f.offered) for k, f in b.holders.items()} == held
    pictures(raid, 8.75, 0.75)                      # a full look at 9: 1 s, not yet
    assert b.looks == looks + 1 and not fact()
    pictures(raid, 9.5, 0.25)                       # every look from 8 to 9.5 saw him
    assert fact() is True
    assert io.lines[-1][0].startswith("board: the enemy is at our buildings by Smolensk")
    assert b.enemy_by_ours("Smolensk 200") is not None
    pictures(raid, 9.75, 2.0)
    pictures(quiet, 11.75, 1.5)                     # gone from 12: not yet believed
    assert fact() is True
    pictures(quiet, 13.25, 0.5)                     # every look from 12 to 13.5
    assert fact() is False
    # the full looks were EVERY apart throughout, the quick ones between
    assert b.looks == 10 and b.quick_looks > 2 * b.looks - 4
    # a board without quick looks: two full looks, as before
    m2, b2, home2 = setup()
    st.board, io.lines = b2, []
    io.picture = raid
    for i in range(8):
        io.t = 20.0 + i * 0.25
        fed.shot("watch")
    assert (b2.looks, b2.quick_looks) == (2, 0)
    assert b2.attacked["Smolensk 200"].value is True


def test_the_look_that_decides_a_raid_comes_when_its_hold_is_up():
    """Step 7.7: when the screen is read at uneven times (the bot busy
    between two pictures), the quick looks fall out of step with the
    hold; the look that decides is then taken as soon as the hold is up,
    not at the next turn of QUICK."""
    m, b, home = setup(quick=True)
    s = place(m, "Smolensk 200")
    io, st = Io(), St()
    st.board = b
    fed = board.Fed(io, st)
    quiet = screen(buildings=home)
    raid = screen(buildings=home, others={0: [(s["x"] + 4 * T, s["y"]),
                                              (s["x"] + 4 * T, s["y"] + 3 * T)]})

    def pictures(picture, start, seconds):
        io.picture = picture
        for i in range(int(seconds / 0.125)):       # a picture every 0.125 s
            io.t = start + i * 0.125
            fed.shot("watch")
    pictures(quiet, 0.0, 4.0)
    pictures(raid, 4.0, 0.125)                      # seen first at 4
    assert b.attacked["Smolensk 200"].first == 4.0
    pictures(raid, 4.75, 0.75)                      # (no picture from 4 to 4.75)
    assert b.quick_at == 5.25 and not b.attacked["Smolensk 200"].value
    assert b.due(5.375) is None and b.due(5.5) == "quick"
    pictures(raid, 5.5, 0.125)                      # the hold is up: believed at 5.5
    assert b.attacked["Smolensk 200"].value is True and b.quick_at == 5.5
    # without quick looks the hold is two full looks, as before
    m2, b2, home2 = setup()
    b2.attacked["Smolensk 200"] = board.Held(False)
    b2.attacked["Smolensk 200"].offer(True, 4.0)
    b2.looked = 4.0
    assert b2.due(5.5) == "full" and b2.due(5.375) is None


def test_every_city_has_its_own_ground_on_the_board():
    m = trial.load_map()
    r = board.Regions(m, (220, 291))
    for name in ("Warsaw 200", "Krakow 200", "Smolensk 200", "Helsinki 400", "Oslo 1000"):
        p = place(m, name)
        assert r.at(*live.to_drawn(p["x"], p["y"])) == name
    w = place(m, "Warsaw 200")
    # just outside its area still counts as round it; far from every city as nowhere
    assert r.at(*live.to_drawn(w["x"] - w["w"] / 2 - 3 * T, w["y"])) == "Warsaw 200"
    nowhere = np.argwhere(r.around < 0)
    assert 2000 < len(nowhere) < 40000
    assert r.at(nowhere[0][1], nowhere[0][0]) is None
    mask = np.zeros((220, 291), dtype=bool)
    c, row = live.to_drawn(w["x"], w["y"])
    mask[row, c] = True
    assert r.count(mask)[r.index["Warsaw 200"]] == 1 and r.count(mask).sum() == 1


def test_russia_and_norway_name_their_own_situations():
    """The situations of the plan's phase 0 that can be told from what is
    seen. Named in the log only."""
    st = trial.State()
    names = dict(trial.board_situations(st))
    m, b, home = setup()
    looks(b, screen(buildings=home, others={0: [(trial.MASS[0] + dx * T, trial.MASS[1])
                                               for dx in (-4, 0, 4)]}), 0.0)
    assert names["the enemy at the massing place"](b) == "27 enemy pixels there"
    looks(b, screen(buildings=home), 10.0)
    assert names["the enemy at the massing place"](b) is None
    b.clock, b.money = 400.0, [(t, 0) for t in range(100, 400, 2)]
    assert names["no money"](b) == "0 minerals at the most in the last 120 s"
    # (the owner, 12 December 2026: after about two minutes, not a whole round)
    b.money = [(t, 0) for t in range(400 - trial.BROKE_SECONDS, 400, 2)]
    assert names["no money"](b) == "0 minerals at the most in the last 120 s"
    b.money = [(t, 0) for t in range(300, 400, 2)]          # not watched that long yet
    assert names["no money"](b) is None
    b.money = [(t, 0 if t < 380 else 900) for t in range(100, 400, 2)]
    assert names["no money"](b) is None
    b.money = [(t, 0) for t in range(100, 250, 2)]          # not read for two minutes and
    assert names["no money"](b) is None                     # more: not known, and no fault
    assert names["the fleet is down to a few"](b) is None
    st.air = trial.AirStats(0.0)
    st.air.counts = [(1.0, 12), (60.0, 3)]
    assert names["the fleet is down to a few"](b) == "3 Scouts left of 12"
    facts = trial.board_facts(Io(), st)
    assert facts["massing at"] == f"({trial.MASS[0] // 32}, {trial.MASS[1] // 32})"
    # Norway: Finland not clear by 2:30
    ns = norway.State()
    finland = dict(norway.board_situations(ns))["Finland"]
    h = place(m, "Helsinki 400")
    looks(b, screen(buildings=home, others={0: [(h["x"], h["y"]), (h["x"] + 4 * T, h["y"])]}), 20.0)
    b.clock = 100.0
    assert finland(b) is None                               # there is time yet
    b.clock = 151.0
    assert finland(b) == "not taken by 2:30: 18 of Germany's pixels there, 0 of our men's"
    ns.finland_clear = True
    assert finland(b) is None
    ns.go = (norway.BATTLE, 5.0, "gone east")
    io = Io()
    io.t = 17.0
    said = norway.board_facts(io, ns)
    assert said["Finland"] == "clear"
    assert said["asked of us"] == "drop at Russia's battle (gone east), 12 s ago"


def test_norway_makes_a_board_and_shows_it_every_picture_it_takes(monkeypatch):
    """Norway's game with the opening itself stood in for: the board is
    made from the first picture, every later picture goes to it, and
    the log ends with how the board did. A log that takes no "quiet"
    word (the simulated game's) is written to all the same."""
    m = trial.load_map()
    side = m["slots"][norway.SLOT]
    buildings = [tuple(p) for p in side["structures"]]
    first = screen(buildings=buildings)

    class Game:
        def __init__(self):
            self.t, self.lines, self.keys = 0.0, [], []

        def now(self):
            return self.t

        def sleep(self, s):
            self.t += s

        def log(self, text):
            self.lines.append(text)

        def shot(self, label, keep=True):
            self.t += 0.2
            return first

        def key(self, name):
            self.keys.append(name)

    game, seen = Game(), {}

    def opening(io, watch, mapdata, st, first_picture):
        seen["io"], seen["st"] = io, st
        for _ in range(30):                     # six seconds of looks
            assert io.shot("watch", keep=False) is first
    monkeypatch.setattr(norway, "opening", opening)
    result = norway.run(game, m)
    assert result["norway"] == "opening"
    assert isinstance(seen["io"], board.Fed) and seen["st"].board is not None
    b = seen["st"].board
    assert 3 <= b.looks <= 5                    # every EVERY seconds
    lines = [l for l in game.lines if l.startswith("board: ")]
    assert any("our men:" in l and "Finland: not clear" in l for l in lines)
    assert lines[-1].startswith(f"board: {b.looks} looks, ")
    assert "lines from the map's schedule" in lines[-1]
    assert b.plan is not None and len(b.plan.entries) == len(schedule.load())
    assert not any("switched off" in l for l in game.lines)
    assert {"Oslo 1000", "Helsinki 400", "Kiruna 200"} <= b.watched


class Stop(Exception):
    """Ends a country's game once its board is made."""


def norway_board(monkeypatch, m, later):
    """The board Norway's game makes (norway.run), shown `later` as every
    picture after the first; the opening stood in for."""
    first = screen(buildings=[tuple(p) for p in m["slots"][norway.SLOT]["structures"]])
    shots, got = [first], {}

    class Game:
        t = 0.0

        def now(self):
            return self.t

        def sleep(self, s):
            self.t += s

        def log(self, text):
            pass

        def shot(self, label, keep=True):
            self.t += 0.2
            return shots.pop(0) if shots else later

        def key(self, name):
            pass

    def opening(io, watch, mapdata, st, first_picture):
        got["board"] = st.board
        for _ in range(30):                     # six seconds of looks
            io.shot("watch", keep=False)
    monkeypatch.setattr(norway, "opening", opening)
    norway.run(Game(), m)
    return got["board"]


def russia_board(monkeypatch, m):
    """The board Russia's game makes (trial.run), the game stopped there."""
    from tests.test_trial import FakeGame
    got = {}

    def opening(io, st, line=None, picture=None):
        got["board"] = st.board
        raise Stop
    monkeypatch.setattr(trial, "opening", opening)
    try:
        trial.run(FakeGame(m), m)
    except Stop:
        pass
    return got["board"]


def parts(reading):
    return reading.bodies, reading.soldiers, reading.flyers, reading.machines


def test_norway_s_board_reads_his_ships_over_his_city_and_russia_s_as_before(monkeypatch):
    """Norway's board leaves out every building the map places when it
    reads men, tanks and fighters, and only the map's wrecks when it reads
    Battlecruisers, as its drop zone does (norway.read_zone): his ships
    fly over his cities. On a picture of Russia's trial 47 three of them
    over Berlin lie inside a building's circle, and they are recorded
    where the camera looks. Russia's board leaves out our own buildings
    (their lamps) for everything, and the wrecks besides for ships, as
    it did."""
    m = trial.load_map()
    pic = Image.open(os.path.join(DATA, "foes_ships_over_berlin_trial47.jpg")).convert("RGB")
    view, cam = live.view_shown(pic), live.camera_from_minimap(pic)
    built = trial.buildings_on_view(m, view)
    zone = foes.read(pic, built, ship_skip=trial.wrecks_on_view(m, view))
    assert zone.ships == 3
    assert all(any((x - cx) ** 2 + (y - cy) ** 2 <= r * r for cx, cy, r in built)
               for x, y, _ in zone.bodies)
    b = norway_board(monkeypatch, m, pic)
    when, seen = b.seen[b.regions.at(*live.to_drawn(*cam))]
    assert seen.ships == 3 and parts(seen) == parts(zone)
    lamps, wrecks = trial.own_buildings_on_screen(cam), trial.wrecks_on_camera(m, cam)
    r = russia_board(monkeypatch, m)
    assert r.circles(cam) == (lamps, lamps + wrecks)
    at_wreck = tuple(m["wrecks"][0])
    assert trial.wrecks_on_camera(m, at_wreck)
    assert r.circles(at_wreck) == (trial.own_buildings_on_screen(at_wreck),
                                   trial.own_buildings_on_screen(at_wreck)
                                   + trial.wrecks_on_camera(m, at_wreck))
    looks(r, pic, 100.0, n=4)
    when, read = r.seen[r.regions.at(*live.to_drawn(*cam))]
    assert parts(read) == parts(foes.read(pic, lamps, ship_skip=lamps + wrecks))
    assert read.ships == 3


def test_neither_board_reads_a_battlecruiser_on_the_map_s_wrecks(monkeypatch):
    """Norway's trial 62: the wreck by Finland's factory, in Germany's
    red, has a ship's red panels and row of lights. Both boards leave the
    map's wrecks out of their reading of ships: even with no floor for a
    ship's hull, no ship is read there."""
    m = trial.load_map()
    pic = Image.open(os.path.join(DATA, "foes_wreck_trial62.jpg")).convert("RGB")
    cam = live.camera_from_minimap(pic)
    monkeypatch.setattr(foes, "HULL_LEAST", 0)          # (its grey taken for a hull)
    assert foes.read(pic).ships == 1                    # (without the wrecks' circles)
    n = norway_board(monkeypatch, m, pic)
    r = russia_board(monkeypatch, m)
    looks(r, pic, 100.0, n=4)
    for b in (n, r):
        when, seen = b.seen[b.regions.at(*live.to_drawn(*cam))]
        assert seen.ships == 0


# ------------------------------------------------------------ the map's schedule
def entry(trigger):
    return next(e for e in schedule.load() if e["trigger"] == trigger)


def middle(box):
    return ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)


INVASION = ("Germany: 6 German Messerschmitt, 6 Combat Tank, 12 Veteran Infantry "
            "by Warsaw")


def test_the_map_s_reinforcements_are_named_before_they_come_and_when_they_do():
    """Phase 1b: the map's triggers say what every side gets and when;
    Germany's invasion by Warsaw comes at 400 game seconds, 4:29 on the
    clock. The board names it half a minute before, again when it is
    due, and on its own line while it is near."""
    m, b, home = setup(schedule=schedule.load())
    quiet = screen(buildings=home)
    first = b.look(quiet, 0.0, 230.0)
    assert not any(l.startswith("board: the map") and "Germany: 6 German" in l for l in first)
    assert any(f"next from the map: 4:29 {INVASION}" in l for l in first)    # on its line
    lines = b.look(quiet, 10.0, 240.0)
    assert f"board: the map in 28 s (4:29): {INVASION}" in lines
    assert f"next from the map: 4:29 {INVASION}" in b.line(11.0)
    lines = b.look(quiet, 40.0, 270.0)
    assert f"board: the map gives {INVASION} now" in lines
    assert "4:29" not in b.line(41.0)
    assert "lines from the map's schedule" in b.summary()


def test_what_came_before_the_board_began_is_not_said():
    m, b, home = setup(schedule=schedule.load())
    quiet = screen(buildings=home)
    lines = b.look(quiet, 0.0, 300.0) + b.look(quiet, 10.0, 310.0)
    assert not any("Germany: 6 German" in l for l in lines)


def test_a_condition_on_a_place_is_judged_from_the_minimap():
    """The Finnish army (24 Veteran Infantry for Germany at 1:07) comes
    only if a German building still stands at Helsinki: Germany starts
    with buildings there, so its colour there is taken for them."""
    box = entry(74)["if"][0]["box"]
    m, b, home = setup(schedule=schedule.load())
    held = screen(buildings=home, others={0: [middle(box)]})
    b.look(held, 0.0, 50.0)
    lines = b.look(held, 20.0, 68.0)
    assert ("board: the map gives Germany: 24 Veteran Infantry by Helsinki now, "
            "as Germany has buildings at Helsinki 400 (yes)") in lines
    m, b, home = setup(schedule=schedule.load())
    clear = screen(buildings=home)
    b.look(clear, 0.0, 50.0)
    lines = b.look(clear, 20.0, 68.0)
    assert ("board: the map would give Germany: 24 Veteran Infantry by Helsinki now, "
            "but not as things stand: Germany has buildings at Helsinki 400 "
            "(none seen)") in lines


def test_a_side_s_colour_where_it_had_no_buildings_is_not_taken_for_them():
    """Trial 47, 0:04: Italy's men walked into the area of Athens, where
    Britain has the buildings, and the board said Italy had been given
    the Greek cargo ships (they come once Italy has buildings there). On
    the minimap men and buildings look alike."""
    box = entry(174)["if"][0]["box"]
    m, b, home = setup(schedule=schedule.load())
    b.look(screen(buildings=home), 0.0, 1.0)
    walked_in = screen(buildings=home, others={1: [middle(box)]})
    lines = b.look(walked_in, 10.0, 5.0) + b.look(walked_in, 20.0, 10.0)
    assert not any("Troop Transport" in l for l in lines)
    verdict, parts, who = b.plan.judge(b, entry(174))
    assert verdict is None
    assert parts == ["Italy has buildings at Athens 400 (its colour shows there, buildings or men)"]


def test_a_gift_on_an_event_is_said_when_the_minimap_shows_it():
    """Russia gets 32 men and 4000 minerals once its men reach the Middle
    East (trial 47: said at 0:25, and the minerals read 4000 at 0:32)."""
    box = entry(22)["box"]
    m, b, home = setup(schedule=schedule.load())
    b.look(screen(buildings=home), 0.0, 20.0)
    there = screen(buildings=home, ours=[middle(box)])
    lines = b.look(there, 10.0, 25.0)
    assert ("board: the map gives Russia: 32 Infantry and 4000 minerals by Kars, "
            "as Russia has men at Russians in Middle East (yes)") in lines
    assert not any("32 Infantry" in l for l in b.look(there, 20.0, 30.0))   # once


def test_the_round_s_gifts_go_to_whoever_holds_the_factory():
    """Every round at the tax (the countdown at 2:00) each factory gives
    its units to whoever holds it, Germany's fueling bay four fighters,
    France's fighter support four more."""
    box = entry(222)["box"]                         # Factory 1, by Leningrad
    m, b, home = setup(schedule=schedule.load())
    held = screen(buildings=home, ours=[middle(box)])
    b.look(held, 0.0, 100.0)
    lines = b.look(held, 30.0, 122.0)
    assert ("board: the round's gifts from the map at the tax: Russia: 2 Heavy Tank, "
            "2 Veteran Infantry, 2 Light Fighter by Leningrad") in lines
    assert not any("round's gifts" in l for l in b.look(held, 40.0, 130.0))   # once a round


def test_the_trouble_signs_of_phase_0_that_were_missing():
    """Russia: two hits in a row lost at one front. Norway: the Dropships
    did not come back; the Starport or the Barracks is gone (where it
    came down shows none of our colour). Named in the log only."""
    m, b, home = setup()
    st = trial.State()
    same = dict(trial.board_situations(st))["two hits lost in a row at one front"]
    st.sent_at = ["Berlin 1000", "Konigsberg 200"]
    st.lost_hits = [(1, "Berlin 1000")]
    assert same(b) is None
    st.lost_hits.append((2, "Konigsberg 200"))
    assert same(b) == "hits 1 and 2 (Berlin and Konigsberg) both lost in the east"
    st.sent_at.append("Warsaw 200")                 # the next hit is on its way
    assert same(b) is None
    st.sent_at = ["Berlin 1000", "Romania 300"]
    st.lost_hits = [(1, "Berlin 1000"), (2, "Romania 300")]
    assert same(b) is None                          # two fronts
    st.sent_at = ["Romania 300", "Berlin 1000", "Hungary 200"]
    st.lost_hits = [(1, "Romania 300"), (3, "Hungary 200")]
    assert same(b) is None                          # not in a row
    # Norway's Dropships
    ns = norway.State()
    signs = dict(norway.board_situations(ns, m))
    back = signs["the Dropships did not come back"]
    assert back(b) is None
    ns.drops, ns.cycle, ns.drop_sent, ns.drop_count = 1, "home", 8, 3
    assert back(b) == "3 of the 8 that flew back on the key after drop 1 (3 on it)"
    ns.drop_count = 6
    assert back(b) is None
    # those that stayed home are on the key as well: 3 flew of 9, none back
    ns.drop_sent, ns.drop_stayed, ns.drop_count = 3, 6, 6
    assert back(b) == "0 of the 3 that flew back on the key after drop 1 (6 on it)"
    ns.drop_count = 8
    assert back(b) is None
    ns.drop_sent, ns.drop_stayed, ns.drop_count = 8, 0, 3
    ns.cycle, ns.drop_count = "out", 3
    assert back(b) is None                          # still away
    # a building gone: none of our colour where it came down
    gone = signs["the Barracks is gone"]
    assert gone(b) is None                          # not landed yet
    ns.landed.add("Barracks")
    ns.at["Barracks"] = (140.0, 33.0)
    xy = (140 * T, 33 * T)
    looks(b, screen(buildings=home, ours=[xy]), 40.0)
    assert gone(b) is None
    looks(b, screen(buildings=home), 50.0)
    assert gone(b) == "none of our colour where it stood (140, 33)"
    # under a line of the view's rectangle nothing can be told
    below = (xy[0], xy[1] + 8 * live.MAP_PX[1] / live.DRAWN["height"])
    looks(b, screen(buildings=home, view=below), 60.0)
    assert b.under_view(xy, 2) and gone(b) is None
    # the Starport comes down on Russia's at Murmansk
    port = norway.russia_starport(m)
    ns.landed.add("Starport")
    starport = signs["the Starport is gone"]
    looks(b, screen(buildings=home, ours=[(port["x"], port["y"])]), 70.0)
    assert starport(b) is None
    looks(b, screen(buildings=home), 80.0)
    assert starport(b).startswith("none of our colour where it stood")


def test_a_held_fact_needs_its_hold_and_its_least_looks():
    h = board.Held(None, hold=0.0, least=3)
    assert not h.offer("x", 0.0) and not h.offer("x", 1.0)     # two looks
    assert h.offer("x", 2.0) and h.value == "x"                # the third
    h = board.Held(None, hold=12.0, least=3)
    assert not h.offer("x", 0.0) and not h.up(12.0)            # a look then: the second
    assert not h.offer("x", 12.0) and h.up(12.5)               # its hold, two looks
    assert h.offer("x", 13.0) and h.value == "x"               # the third decides
    h = board.Held(False)                                      # the attacks' as before
    assert not h.offer(True, 0.0) and h.up(board.ATTACK_HOLD) and h.offer(True, board.ATTACK_HOLD)


def test_a_building_is_named_gone_only_once_every_look_over_its_hold_shows_none():
    """The bench over the recordings held (5 December 2026): the game's
    bars on the minimap (the frame closing in on a place) hide our colour
    at a standing building for a picture or two, a few times 2.6 s apart.
    Two looks that fell on bars named the building gone, and its rebuild
    started by a building that stands. Norway's "is gone" signs are
    believed only once every look over GONE_HOLD seconds, GONE_LOOKS of
    them at least, has shown none of ours there; its other situations on
    two looks in a row, as before."""
    m = trial.load_map()
    ns = norway.State()
    m, b, home = setup(m, situations=norway.board_situations(ns, m))
    name = "the Barracks is gone"
    assert isinstance(b.alarms[name], board.Held)
    assert (b.alarms[name].hold, b.alarms[name].least) == (norway.GONE_HOLD, norway.GONE_LOOKS) == (12.0, 3)
    assert not isinstance(b.alarms["the Dropships did not come back"], board.Held)
    ns.landed.add("Barracks")
    ns.at["Barracks"] = (140.0, 33.0)
    xy = (140 * T, 33 * T)
    there, none = screen(buildings=home, ours=[xy]), screen(buildings=home)

    def named(picture, t):
        return [l for l in b.look(picture, t) if l.startswith(f"board: {name}:")]
    assert not named(there, 100.0)
    # bars over it on two looks in a row, then on three looks 2.6 s apart: nothing
    assert not named(none, 101.5) and not named(none, 103.0)
    assert not named(there, 104.5)
    assert not named(none, 106.0) and not named(none, 108.6) and not named(none, 111.2)
    assert not named(there, 112.7) and b.alarms[name].value is None
    # gone: every look shows none of ours; named once 12 s of them have
    t = 120.0
    for i in range(8):
        assert not named(none, t + i * board.EVERY)                # up to 10.5 s
    assert named(none, t + 12.0) == [f"board: {name}: none of our colour where it stood (140, 33)"]
    assert b.alarms[name].value
    # a look that shows ours between starts it again; and two looks 12 s
    # apart are not enough
    ns.at["Barracks"] = (141.0, 33.0)
    b.alarms[name] = board.Held(None, hold=norway.GONE_HOLD, least=norway.GONE_LOOKS)
    assert not named(none, 200.0) and not named(screen(buildings=home, ours=[(141 * T, 33 * T)]), 210.0)
    assert not named(none, 211.5) and not named(none, 223.4)
    assert named(none, 223.5)
    b.alarms[name] = board.Held(None, hold=norway.GONE_HOLD, least=norway.GONE_LOOKS)
    assert not named(none, 300.0) and not named(none, 312.0)  # two looks only
    assert named(none, 313.0)
