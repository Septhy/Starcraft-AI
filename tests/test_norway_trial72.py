"""Trial 72 (docs/norway-notes.md): a building is let go by eye.

What happened: an order for marines left the Barracks selected, since no
key of ours held units any more. The keys were then read one after
another, at every order for marines and at every turn of the job "let
go" (eleven and six seconds a turn), to the end of the game, and every
Esc was held back meanwhile, with tanks, fighters and marines of ours
standing beside the Barracks on the screen.

Now, when no key takes the selection off a building, units of ours are
selected by eye: one look, a box round units seen (the largest body
first; never over the panel's corners; any unit will do), confirmed by
Move on the card once the game has answered. With none of ours on the
screen the job "let go" looks where ours stand. The hold on every Esc
ends as soon as something that is not a building is selected by us, by
whatever means. A key is read once the game has answered, not a fixed
0.08 s after it, and a key that showed no units is not pressed first
again for a while.

One real picture (the trial's own frame, cut so that it shows no chat,
no names and no kills list) and the simulated game whose screen answers
late (tests/test_norway.py).

The second part: the mines' job in short turns (it took one turn of
19.8 s, and no pass looked at the screen meanwhile).
"""
import pytest
from PIL import Image

from bot import jobs as job_rules
from bot import norway
from eyes import live
from tests.test_norway import (card_of, hud, none_to_box, on_screen, rebuild_world,
                               run_jobs)


# ------------------------------------------------------- the real picture
def trial72():
    """The frame of trial 72 at 343.9 s: the Barracks selected, marines in
    its queue, tanks and fighters of ours beside it, a marine at its
    foot, two bunkers on the screen. The game view from 400, 60 and the
    bottom panel from 560, 780; the rest is black (the minimap too)."""
    import os
    pic = on_screen("leave_view_trial72.jpg", (400, 60))
    pic.paste(Image.open(os.path.join(os.path.dirname(__file__), "data",
                                      "hud_barracks_queue_trial72.jpg")), (560, 780))
    return pic


class Shown:
    """The game showing one real picture: its boxes are kept, and the card
    shows Move after `takes` of them (never, if None)."""

    def __init__(self, pic, takes=1):
        self.pic, self.takes = pic, takes
        self.move = card_of(hud("hud_marine.jpg"))
        self.t, self.drags, self.keys, self.lines = 0.0, [], [], []

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def log(self, text):
        self.lines.append(text)

    def shot(self, label, keep=True):
        return self.pic

    def card(self):
        if self.takes and len(self.drags) >= self.takes:
            return self.move
        return card_of(self.pic)

    def drag(self, *box):
        self.drags.append(box)
        self.t += 0.19                  # (the hands' time over a box)

    def key(self, name):
        self.keys.append(name)


def inside(box, points):
    return [p for p in points if box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]]


def off_the_corners(box):
    l, t, r, b = live.GAME_AREA
    return l < box[0] < box[2] < r and t < box[1] < box[3] < b and \
        not any(norway.overlap(box, corner) for corner in live.HUD_CORNERS)


def test_units_beside_the_barracks_are_seen_and_boxed_on_the_trial_s_own_picture():
    """The eyes on trial 72's frame: the Barracks' card (a building's, no
    Move), and eight points in our orange: four on the tanks and
    fighters, one on the marine, one on the Barracks' own panel and one
    on each bunker's lamp. One look, one box: round the largest body (the
    tanks and fighters), off the panel's corners, and with Move on the
    card after it the building is let go: no key, no Esc, in under a
    second. The bunkers' lamps, alone in their boxes, come last."""
    pic = trial72()
    assert live.building_card(card_of(pic)) and not live.move_shown(card_of(pic))
    seen = live.men_seen(pic)
    assert len(seen) == 8
    io, st = Shown(pic), norway.State()
    assert norway.units_by_eye(io, st, "leave", sure=True) is True
    assert len(io.drags) == 1 and not io.keys and io.t < 1.0
    box = io.drags[0]
    assert len(inside(box, seen)) == 4 and off_the_corners(box)
    assert 950 < box[0] and box[2] < 1200 and 120 < box[1] and box[3] < 400   # (the tanks
    assert any("4 of ours seen" in l for l in io.lines)                       # and fighters)


def test_a_box_that_takes_no_unit_is_followed_by_the_next_and_no_more_than_two():
    """On the same picture with the game never showing Move (as if every
    box held a building's lamp alone): the next largest body is boxed
    (the marine, with the Barracks' panel beside him), then no more in
    this look: two boxes, each waited for ANSWERED, none over the
    corners, and no key pressed (never Esc)."""
    pic = trial72()
    seen = live.men_seen(pic)
    io, st = Shown(pic, takes=None), norway.State()
    assert norway.units_by_eye(io, st, "leave", sure=True) is False
    assert len(io.drags) == norway.EYE_BOXES == 2 and not io.keys
    assert [len(inside(box, seen)) for box in io.drags] == [4, 2]
    assert all(off_the_corners(box) for box in io.drags)
    assert 2 * norway.ANSWERED <= io.t < 2 * (norway.ANSWERED + 0.3)
    # and it took the second one: Move after two boxes
    io = Shown(pic, takes=2)
    assert norway.units_by_eye(io, st, "leave", sure=True) is True and len(io.drags) == 2


def test_nothing_is_boxed_from_a_black_picture_or_through_a_window(monkeypatch):
    """A picture that came back black shows nothing to box, and nothing
    is boxed through a window of the game's (the pass closes it)."""
    st = norway.State()
    io = Shown(Image.new("RGB", tuple(live.SCREEN)))
    io.card = lambda: card_of(trial72())
    assert norway.units_by_eye(io, st, "leave", sure=True) is False and not io.drags
    io = Shown(trial72())
    monkeypatch.setattr(live, "window_open", lambda pic: True)
    assert norway.units_by_eye(io, st, "leave", sure=True) is False and not io.drags
    assert not io.keys                  # (and no Esc of its own for the window)


# ------------------------------------------------------ the simulated game
def lamps(monkeypatch, tiles):
    """The eyes as they are: men_seen also finds a "man" on a bunker's
    lamp or a building's orange panel (three of the eight points on trial
    72's frame). Here at these tile points, where no unit stands."""
    plain = live.men_seen

    def seen(s, away=(), clear=(66, 56)):
        out = list(plain(s, away, clear))
        for tx, ty in tiles:
            x, y = int((tx - s.view[0]) * 72), int((ty - s.view[1]) * 72)
            if 0 < x < 1920 and 40 < y < 760:
                out.append((x, y))
        return out
    monkeypatch.setattr(live, "men_seen", seen)


def at_home(monkeypatch, lag=0.3, beside=True):
    """Norway at home as in trial 72: no key of ours holds units any more
    (the army and the SCVs dead, as far as the keys go), the Barracks at
    149, 39 making marines (three seconds each), and, with `beside`,
    three tanks, two fighters and a marine of ours standing beside it,
    on no key. The screen answers `lag` late, buildings too."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    none_to_box(w)                      # (the men of key 1: gone)
    w.groups["1"], w.groups["9"] = [], []
    if beside:
        for kind, x, y in (("tank", 151.5, 37.0), ("tank", 152.4, 37.0),
                           ("tank", 152.4, 36.2), ("fighter", 153.2, 38.2),
                           ("fighter", 153.8, 39.2), ("marine", 150.8, 40.6)):
            w.units.append(dict(kind=kind, x=x, y=y, busy=0.0, inside=False))
    w.marine_time, w.build_time = 3.0, 1e6
    w.lag, w.lag_buildings = lag, True
    st.barracks_rally = True            # (set long before: no R at this order)
    return m, w, st, jobs, ctx


def since(w, key):
    """Seconds since `key` was last pressed."""
    return w.t - [t for name, t in w.key_times if name == key][-1]


@pytest.mark.parametrize("lag", [0.0, 0.3, 0.55])
def test_a_building_is_let_go_by_a_box_round_units_seen_when_no_key_holds_units(
        monkeypatch, lag):
    """Trial 72 in the simulated game: marines ordered, and the army's
    key holds nothing. The key is read until ANSWERED (not 0.08 s), then
    one look, and a box round the tanks and fighters seen beside the
    Barracks: units are selected, no Esc was pressed (the World fails on
    one that cancels a marine), nothing is held back, and the job "let
    go" has nothing to do. At the next order the army's key, seen empty,
    is not pressed again; the SCVs' key is (two SCVs are counted on it,
    and it holds none), once. At the third order no key at all: the box
    at once, half a second or so after the last M."""
    m, w, st, jobs, ctx = at_home(monkeypatch, lag)
    io = ctx.io
    st.trained_at, keys = -1e9, len(w.keys)
    assert norway.train_marines(io, m, st, "pic", 0.0) == norway.TRAIN_BATCH
    assert w.keys[keys + 2:] == ["m"] * 5 + ["1"]          # (Esc, Esc before: no other)
    assert w.building is None and set(w.kinds()) <= {"tank", "fighter", "marine"}
    assert len(w.kinds()) >= 3 and [n for _, n in w.boxes] == [len(w.kinds())]
    assert not w.boxed_buildings and len(w.marine_queue) + sum(
        u["kind"] == "marine" for u in w.units) >= 6        # (none cancelled)
    assert not st.unfinished_selected and st.left_until < w.t
    assert not jobs.can_run(jobs.by_name["let go"], ctx)
    assert since(w, "m") < norway.ANSWERED + 0.6 + lag < 1.9
    assert any("of ours seen on the screen and boxed" in l for l in w.lines)

    def order():
        w.sleep(norway.TRAIN_EVERY)
        norway.clear_modes(io)                              # (another job's: not held)
        assert st.esc_held == 0
        st.trained_at = -1e9
        keys, boxes = len(w.keys), len(w.boxes)
        assert norway.train_marines(io, m, st, "pic", 0.0) > 0
        assert len(w.boxes) == boxes + 1 and w.boxes[-1][1] >= 3 and w.building is None
        assert not st.unfinished_selected and not w.boxed_buildings
        return [k for k in w.keys[keys:] if k.isdigit()], since(w, "m")
    pressed, took = order()             # (twenty seconds on: the SCVs' key, once)
    assert pressed == ["9"] and took < norway.ANSWERED + 0.6 + lag
    pressed, took = order()             # (and then no key: the box at once)
    assert pressed == [] and took < 0.6 + lag < 1.2


def test_a_lamp_boxed_first_takes_nothing_and_is_left_out_the_next_time(monkeypatch):
    """Two bunkers' lamps close together are the largest "body" seen, and
    one marine of ours stands alone by the Barracks. The first box, round
    the lamps, takes nothing (the Barracks stays selected): no Move by
    ANSWERED. With the key read before it that is LEAVE_MOST gone: the
    order's turn ends there, every Esc held back, and the job "let go"
    goes on at its next turn: the lamps' place is remembered
    (EYE_MISS_FOR), so the marine is boxed, and Move shows. At the next
    order the marine is boxed first."""
    m, w, st, jobs, ctx = at_home(monkeypatch, 0.3, beside=False)
    w.units.append(dict(kind="marine", x=150.8, y=40.6, busy=0.0, inside=False))
    lamps(monkeypatch, [(143.0, 37.0), (143.6, 37.0), (143.3, 37.5)])
    io, job = ctx.io, jobs.by_name["let go"]
    w.marine_time = 1e6                 # (no new marine comes out to be seen)
    st.trained_at = -1e9
    assert norway.train_marines(io, m, st, "pic", 0.0) == norway.TRAIN_BATCH
    assert [n for _, n in w.boxes] == [0] and w.building == "Barracks"
    assert st.unfinished_selected and st.left_until > w.t and len(st.eye_missed) == 3
    assert since(w, "m") < norway.LEAVE_MOST + 0.19 + norway.ANSWERED
    assert jobs.can_run(job, ctx)       # (at once)
    began = w.t
    jobs.give_turn(job, ctx)
    assert [n for _, n in w.boxes] == [0, 1] and w.kinds() == ["marine"]
    assert not w.boxed_buildings and not st.unfinished_selected and st.left_until < w.t
    assert w.t - began < 1.5 and not jobs.can_run(job, ctx)
    w.sleep(norway.TRAIN_EVERY)
    w.marine_queue = []                 # (out, and gone to the field)
    st.trained_at, keys = -1e9, len(w.keys)
    assert norway.train_marines(io, m, st, "pic", 0.0) > 0
    assert [n for _, n in w.boxes] == [0, 1, 1] and w.building is None
    assert not [k for k in w.keys[keys:] if k.isdigit()] and since(w, "m") < 1.0
    w.sleep(norway.EYE_MISS_FOR)        # (after that the lamps are looked at again)
    assert not [p for p in st.eye_missed if p[2] > w.t]


def test_a_rebuilt_building_s_panels_are_never_boxed_to_let_another_go(monkeypatch):
    """A Barracks being rebuilt shows two "men" on its panels; a box round
    them alone would select it (and Esc is its Cancel). They are left out
    by its place (our_men): with nothing else of ours to see, nothing is
    boxed, and the building that could not be let go is held."""
    from tests.test_norway import barracks_being_built, panels_seen_as_men
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    panels_seen_as_men(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    none_to_box(w)
    w.groups["1"], w.groups["9"] = [], []
    w.build_time, st.drop_key = 1e6, "3"
    norway.look(io, *r.spot)
    w.sleep(1.0)
    assert len(live.men_seen(w.shot("x"))) == 2             # (the eyes do see them)
    assert norway.order_dropships(io, st, 2, quiet=True) == 2
    assert not w.boxes and not w.boxed_buildings
    assert w.building == "Starport" and st.unfinished_selected and st.left_until > w.t


def test_with_none_of_ours_on_the_screen_the_job_looks_where_ours_stand(monkeypatch):
    """Dropships ordered with the view far from our men, and no key of
    ours holding units: nothing of ours is on the screen, so the order's
    own turn ends quickly (no look elsewhere inside it), every Esc is
    held back, and the job "let go" is due at once. Its turn looks at the
    field, boxes the men seen there, and is over: the Starport let go,
    the hold ended, nothing cancelled, and the job no longer due."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.groups["1"], w.groups["9"] = [], []                   # (no key holds units)
    w.build_time, st.drop_key = 1e6, "3"
    w.lag, w.lag_buildings = 0.3, True
    norway.look(io, 100.0, 60.0)
    w.sleep(1.0)
    began = w.t
    assert norway.order_dropships(io, st, 3, quiet=True) == 3
    assert w.t - began < 4.0 and not w.boxes                # (three keys at most, no box)
    assert w.building == "Starport" and st.unfinished_selected and st.left_until > w.t
    job = jobs.by_name["let go"]
    assert jobs.can_run(job, ctx)                           # (at once, not 2 s later)
    w.sleep(0.5)
    norway.clear_modes(io)                                  # (another job's Esc, Esc: held)
    assert st.esc_held == 2 and len(w.queue) == 3
    began, keys = w.t, len(w.keys)
    jobs.give_turn(job, ctx)
    assert w.building is None and w.kinds() == ["marine"] * 8
    assert w.t - began < 2.5 and "esc" not in w.keys[keys:]
    assert not st.unfinished_selected and st.left_until < w.t
    assert not jobs.can_run(job, ctx) and len(w.queue) == 3
    keys = len(w.keys)
    norway.clear_modes(io)                                  # (and Esc is ours again)
    assert w.keys[keys:] == ["esc", "esc"] and st.esc_held == 2


def held_at_the_starport(monkeypatch):
    """The Starport left selected with Dropships in its queue: no key of
    ours holds units and none of ours is on the screen."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.groups["1"], w.groups["9"] = [], []
    w.build_time, st.drop_key = 1e6, "3"
    w.lag, w.lag_buildings = 0.3, True
    norway.look(io, 100.0, 60.0)
    w.sleep(1.0)
    assert norway.order_dropships(io, st, 3, quiet=True) == 3
    assert w.building == "Starport" and st.unfinished_selected and st.left_until > w.t
    return m, w, st, jobs, ctx


def view_shown_late(monkeypatch, w, late):
    """The game moves the view `late` seconds after the click on the
    minimap: until then a picture's minimap shows the old view box."""
    true_view, plain, looked = live.view_shown, norway.look, []

    def look(io, *a, **k):
        looked.append(w.t)
        return plain(io, *a, **k)

    def shown(s):
        v = true_view(s)
        if looked and w.t - looked[-1] < late:
            refused.append(w.t)
            return (v[0] - norway.VIEW_SLACK - 1, v[1])
        return v
    refused = []
    monkeypatch.setattr(norway, "look", look)
    monkeypatch.setattr(live, "view_shown", shown)
    return refused


def test_the_place_looked_at_is_read_only_once_the_screen_shows_it(monkeypatch):
    """The game moves the view a little late after the click on the
    minimap. The picture of the place where ours stand is read once its
    minimap's view box shows that view (zone_look's rule): pictures of
    the old view are not read, another is taken 0.1 s later, and the men
    at the field are boxed. If the view never comes, nothing is boxed in
    that turn, and the turn is short."""
    m, w, st, jobs, ctx = held_at_the_starport(monkeypatch)
    io, job = ctx.io, jobs.by_name["let go"]
    refused = view_shown_late(monkeypatch, w, 0.4)
    w.sleep(0.5)
    jobs.give_turn(job, ctx)
    assert refused                      # (the old view's picture: not read)
    assert w.building is None and w.kinds() == ["marine"] * 8
    assert not st.unfinished_selected and st.left_until < w.t
    m, w, st, jobs, ctx = held_at_the_starport(monkeypatch)
    io, job = ctx.io, jobs.by_name["let go"]
    refused = view_shown_late(monkeypatch, w, 60.0)
    w.sleep(0.5)
    began = w.t
    jobs.give_turn(job, ctx)
    assert len(refused) >= norway.DROP_LOOK_TRIES
    assert not w.boxes and w.building == "Starport" and w.t - began < 2.5
    assert st.unfinished_selected and st.left_until > w.t and st.let_go_next > w.t


def box_the_men(io, w):
    """Another job's box round the men at the field (the loading's, say)."""
    view = norway.look(io, *norway.HOME_FIELD)
    w.sleep(0.5)
    men = [norway.on_view(u["x"], u["y"], view) for u in w.units if u["kind"] == "marine"]
    norway.boxed(io, norway.box_round(men))
    assert w.kinds() == ["marine"] * 8 and w.building is None


def test_the_hold_ends_when_another_job_selects_units_and_nothing_is_pressed(monkeypatch):
    """The hold on every Esc is for a building that is selected. Another
    job's box selects men: the building is selected no longer. The job
    "let go" finds units selected (the box answered) and ends without a
    key, a box or a click of its own; the hold is over."""
    m, w, st, jobs, ctx = held_at_the_starport(monkeypatch)
    io, job = ctx.io, jobs.by_name["let go"]
    box_the_men(io, w)
    assert st.unfinished_selected and jobs.can_run(job, ctx)    # (not yet noticed)
    keys, boxes, clicks = len(w.keys), len(w.boxes), len(w.clicks)
    jobs.give_turn(job, ctx)
    assert (len(w.keys), len(w.boxes), len(w.clicks)) == (keys, boxes, clicks)
    assert not st.unfinished_selected and st.left_until < w.t
    assert not jobs.can_run(job, ctx) and len(w.queue) == 3


def test_the_hold_ends_at_an_esc_that_finds_units_selected(monkeypatch):
    """The same, noticed by the guard itself: while the Starport is
    selected every Esc is held back; after another job's box round men,
    the next Esc finds neither a building's buttons nor only Cancel once
    the box has answered: it goes through, and the hold of 160 s is over
    (trial 72: it was begun again at every order, and never ended)."""
    m, w, st, jobs, ctx = held_at_the_starport(monkeypatch)
    io = ctx.io
    w.sleep(0.5)
    norway.clear_modes(io)
    assert st.esc_held == 2 and st.left_until > w.t and len(w.queue) == 3
    box_the_men(io, w)
    keys = len(w.keys)
    norway.clear_modes(io)
    assert w.keys[keys:] == ["esc", "esc"] and st.esc_held == 2
    assert not st.unfinished_selected and st.left_until < w.t
    assert not jobs.can_run(jobs.by_name["let go"], ctx)
    # the guard itself is as it was: the Starport selected again by its
    # key (another order whose leave finds nothing) is held again
    norway.look(io, 100.0, 60.0)
    none_to_box(w)
    w.sleep(1.0)
    w.queue = w.queue[:2]
    assert norway.order_dropships(io, st, 1, quiet=True) == 1
    w.sleep(0.5)
    norway.clear_modes(io)
    assert st.esc_held == 4 and len(w.queue) == 3 and w.building == "Starport"


@pytest.mark.parametrize("lag", [0.3, 0.55])
def test_a_key_of_ours_is_read_once_the_game_has_answered_not_after_a_fixed_wait(
        monkeypatch, lag):
    """The army's key holds men, and the screen answers a third or half a
    second late. Read a fixed 0.08 s after the key, the card still showed
    the Starport: the SCVs' key and the Dropships' were pressed after it,
    whatever the first had done. Now the card is looked at until it shows
    Move: one key, and its men are selected."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.build_time, st.drop_key = 1e6, "3"
    w.lag, w.lag_buildings = lag, True
    keys = len(w.keys)
    assert norway.order_dropships(io, st, 2, quiet=True) == 2
    assert w.keys[keys + 2:] == ["7", "r", "d", "d", "1"]
    assert w.kinds() == ["marine"] * 8 and w.building is None and not w.boxes
    assert lag <= since(w, "1") < lag + 0.15
    assert not st.unfinished_selected and not st.key_empty


def test_a_key_seen_empty_is_not_pressed_first_again_until_units_are_put_on_it(monkeypatch):
    """The army's key holds nothing (its men aboard), and none of ours is
    on the screen: the key is read for ANSWERED, then the SCVs' key takes
    the selection. For KEY_EMPTY_FOR the army's key is not pressed for
    this again; it is at once when men are put on it (Ctrl and the key),
    and again after that time."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.build_time, st.drop_key = 1e6, "3"
    w.lag, w.lag_buildings = 0.3, True
    men, w.groups["1"] = list(w.groups["1"]), []
    hidden = none_to_box(w)
    norway.look(io, 100.0, 60.0)

    def leave():
        w.sleep(3.0)
        w.queue = []
        keys = len(w.keys)
        assert norway.order_dropships(io, st, 1, quiet=True) == 1
        assert w.building is None and w.sel and not st.unfinished_selected
        return w.keys[keys + 5:]        # (after Esc, Esc, 7, R and D)
    assert leave() == ["1", "9"]
    assert since(w, "1") >= norway.ANSWERED and "1" in st.key_empty
    assert leave() == ["9"]
    for u in hidden:                    # (the men out again, and put on the key)
        u["inside"] = False
    view = norway.look(io, *norway.HOME_FIELD)
    w.sleep(0.5)
    norway.boxed(io, norway.box_round([norway.on_view(w.units[i]["x"], w.units[i]["y"], view)
                                       for i in men]))
    io.combo("ctrl", "1")
    assert "1" not in st.key_empty
    norway.look(io, 100.0, 60.0)
    assert leave() == ["1"]
    w.groups["1"] = []                  # (dead: seen empty again, and after a while
    none_to_box(w)                      # pressed again all the same)
    assert leave() == ["1", "9"]
    assert leave() == ["9"]
    w.sleep(norway.KEY_EMPTY_FOR)
    assert leave() == ["1", "9"]


def test_a_rebuild_s_turn_waits_for_the_let_go_s_time(monkeypatch):
    """With nothing of ours to select, the let-go is tried again later
    and later (2, 4, 8 s and so on). The rebuild's own turn used to try
    it too, at every turn, whatever that time: now it waits for it, and
    presses nothing meanwhile."""
    from tests.test_norway import barracks_being_built
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    view = norway.look(io, *r.spot)
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.unfinished_selected and w.building == "Barracks"
    w.groups = {}
    none_to_box(w)
    c = type(ctx)(**vars(ctx))
    assert not norway.let_go(io, st) and st.let_go_next > w.t
    r.next = w.t                        # (its own turn is due)
    keys, clicks = len(w.keys), len(w.clicks)
    norway.rebuild_turn(c, "Barracks")
    assert (len(w.keys), len(w.clicks)) == (keys, clicks) and st.unfinished_selected
    w.t = st.let_go_next
    norway.rebuild_turn(c, "Barracks")
    assert len(w.keys) > keys and st.unfinished_selected    # (tried again; still nothing)


def test_an_answer_a_little_later_than_waited_for_is_found_at_the_next_key(monkeypatch):
    """The reads rest on the game answering within ANSWERED. Here it
    answers a second late: the army's key holds men, but no Move shows in
    time, and the key is taken for empty. Move shows while the next key
    is read (whichever of our keys it answers, units are selected, not a
    building): the Starport is let go, and nothing is held."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.build_time, st.drop_key = 1e6, "3"
    w.groups["9"] = []
    norway.look(io, 100.0, 60.0)
    w.sleep(1.0)
    w.lag, w.lag_buildings = 0.6, True
    w.key(norway.KEYS["Starport"])      # (selected, and shown, before the lag grows)
    w.sleep(1.0)
    w.lag, keys = 1.0, len(w.keys)
    assert norway.leave_building(io, st)
    assert w.keys[keys:] == ["1", "9"] and w.kinds() == ["marine"] * 8
    assert not st.unfinished_selected and st.left_until < w.t and not w.boxes


def test_after_a_hitch_the_job_finds_units_selected_and_presses_nothing(monkeypatch):
    """The game stands still for three seconds (a hitch): the army's key
    does hold men, but nothing shows in time, on this key or the next
    ones, and the turn's time is up: the keys are taken for empty and the
    Starport for still selected (every Esc held back). The men are
    selected all the same once the game moves again: the job's next turn
    finds units selected, presses nothing, ends the hold, and forgets
    what it thought of the keys."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.build_time, st.drop_key = 1e6, "3"
    w.groups["9"] = []
    norway.look(io, 100.0, 60.0)
    w.sleep(1.0)
    w.lag, w.lag_buildings = 0.6, True
    w.key(norway.KEYS["Starport"])
    w.sleep(1.0)
    w.lag, began = 3.0, w.t
    assert not norway.leave_building(io, st)
    assert st.unfinished_selected and st.left_until > w.t and "1" in st.key_empty
    assert w.t - began < norway.LEAVE_MOST + norway.ANSWERED + 0.2
    assert w.kinds() == ["marine"] * 8  # (the key did take: the screen was late)
    w.sleep(3.0)
    w.lag = 0.3
    job = jobs.by_name["let go"]
    assert jobs.can_run(job, ctx)
    keys, boxes, clicks = len(w.keys), len(w.boxes), len(w.clicks)
    jobs.give_turn(job, ctx)
    assert (len(w.keys), len(w.boxes), len(w.clicks)) == (keys, boxes, clicks)
    assert not st.unfinished_selected and st.left_until < w.t and not st.key_empty


# ------------------------------------------------- the mines, in short turns
# Trial 72: the mines' job took one turn of 19.8 s (the Vultures taken onto
# their key in 6.5 s, the camp cleared in 13 s) and 6.4 to 7.5 s for each
# round of mines; trial 73 the same, and with a round of mines after a turn
# of the Dropships' no pass looked at the screen for twelve seconds: a line
# of an ally's in the chat came and went unread. Now the work is done a
# step or two a turn (a box, a Vulture), and no further step is begun once
# a turn has lasted STEP_UNTIL.
SHOT, CARD = 0.075, 0.03       # seconds a picture of the whole screen and a look
                               # at the card take live (hands/win.py; the
                               # World's own pictures take none)


def camp_world(monkeypatch, troops=None):
    """Norway at home when the new troops have come: nine Vultures in a
    ring of marines by the camp (as in trial 62), the mines' job waiting
    for them. Pictures take time here as they do live, besides the
    hands' time over every box and click."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=0, game=300.0)
    cx, cy = norway.SPAWN_VIEW
    if troops is None:
        troops = [("vulture", cx - 1.2 + 0.8 * (i % 3), cy - 0.8 + 0.8 * (i // 3))
                  for i in range(9)] + \
            [("marine", cx - 3.5 + 0.5 * i, cy - 2.6) for i in range(14)] + \
            [("marine", cx - 3.5 + 0.5 * i, cy + 2.6) for i in range(14)]
    for kind, x, y in troops:
        w.units.append(dict(kind=kind, x=x, y=y, busy=0.0, inside=False))
    shot, card = w.shot, w.card

    def slow_shot(label, keep=True):
        w.sleep(SHOT)
        return shot(label, keep)

    def slow_card():
        w.sleep(CARD)
        return card()
    w.shot, w.card = slow_shot, slow_card
    st.extras, st.mine_stage, st.mine_next = True, "wait", -1e9
    st.drop_key = "3"
    jobs.by_name["mines"].state = job_rules.WAITING     # (not over, as the set-up had it)
    return m, w, st, jobs, ctx


def walk_off(w, done):
    """The men sent to the field leave the camp (the World's units stand
    where they are whatever they are told): every move order not yet
    walked takes its marines to its place. `done`: the orders walked."""
    for k in range(done[0], len(w.orders)):
        what, who, where = w.orders[k]
        if what == "move":
            for i in who:
                if w.units[i]["kind"] == "marine":
                    w.units[i]["x"], w.units[i]["y"] = where[0] + 0.01 * i, where[1]
    done[0] = len(w.orders)


def mines_played(w, st, jobs, ctx, most=240.0, between=0.3):
    """The mines' job given its turns until it is over, with a moment for
    the other jobs between them: (when it began, how long it took, the
    stage it left) for every turn that did something."""
    job, turns, end, walked = jobs.by_name["mines"], [], w.t + most, [0]
    while st.mine_stage != "done" and w.t < end:
        began = w.t
        jobs.give_turn(job, ctx)
        if w.t - began > 0.01:
            turns.append((began, w.t - began, st.mine_stage))
        walk_off(w, walked)
        w.sleep(between)
    return turns


def camp_marines(w):
    cy = norway.SPAWN_VIEW[1]
    return [i for i, u in enumerate(w.units) if u["kind"] == "marine" and abs(u["y"] - cy) < 4
            and abs(u["x"] - norway.SPAWN_VIEW[0]) < 6]


def test_no_turn_of_the_mines_job_is_long(monkeypatch):
    """The whole of the mines' work, as in trial 72, in turns of three
    seconds at most (it was one of 19.8 s and rounds of seven): the
    Vultures taken a box at a time, the camp cleared a box or two at a
    time, by a look of each turn's own, the mines given a Vulture or two
    at a time. And all of it is done as before: five Vultures on their
    key, the ring of marines sent to the field first, every one of them,
    fifteen mines at fifteen spots round Oslo's beacon, three a
    Vulture."""
    m, w, st, jobs, ctx = camp_world(monkeypatch)
    ring = camp_marines(w)
    assert len(ring) == 28
    turns = mines_played(w, st, jobs, ctx)
    assert st.mine_stage == "done"
    longest = max(took for _, took, _ in turns)
    assert longest <= norway.STEP_UNTIL + 1.5 == 3.0, longest
    assert len(turns) >= 15             # (and it was three long ones)
    assert w.kinds(st.vulture_key) == ["vulture"] * 5 and st.vulture_count == 5
    moves = [k for k, o in enumerate(w.orders) if o[0] == "move"
             and any(i in ring for i in o[1])]
    first_mine = next(k for k, o in enumerate(w.orders) if o[0] == "mine")
    assert moves and max(moves) < first_mine
    assert {i for k in moves for i in w.orders[k][1]} >= set(ring)
    assert not any(w.units[i]["kind"] == "vulture" for k in moves for i in w.orders[k][1])
    mines = [o for o in w.orders if o[0] == "mine"]
    assert len(mines) == 15 and all(len(who) == 1 for what, who, where in mines)
    assert len({who for what, who, where in mines}) == 5
    assert len({(round(x, 1), round(y, 1)) for what, who, (x, y) in mines}) == 15
    for what, who, (x, y) in mines:
        assert 86 <= x <= 92.1 and 48.7 <= y <= 55     # (trial 74: the spots north
                                                        # and south of the beacon)
    # the camp's boxes over several turns, and a round of mines over several
    assert sum(1 for _, _, stage in turns if stage == "camp") >= 3
    assert sum(1 for _, _, stage in turns if stage == "mines") >= 3 * 3
    assert any("5 Vultures on key" in l and "28 men seen round them" in l for l in w.lines)


def test_the_camp_is_cleared_by_a_look_of_each_turn_s_own(monkeypatch):
    """The camp's boxes over several turns: every turn looks at the camp
    again and boxes men it sees then, those who still stand where the
    pass first saw them and have not been boxed in it. No marine is sent
    twice in a pass, no box is drawn round men who have walked off, and
    the wait before the second look is not slept through in a turn (the
    other jobs have it)."""
    m, w, st, jobs, ctx = camp_world(monkeypatch)
    io = ctx.io
    ring = camp_marines(w)
    st.vulture_key, st.vulture_count = "5", 5
    turns, sent, began_all, walked = [], None, w.t, [0]
    while sent is None and w.t < began_all + 60:
        began, boxes = w.t, len(w.boxes)
        sent = norway.clear_camp(io, st, w.t + norway.STEP_UNTIL)
        turns.append((w.t - began, len(w.boxes) - boxes))
        walk_off(w, walked)
        w.sleep(0.3)
    assert sent == 28 and st.camp_work is None
    assert max(took for took, _ in turns) <= 3.0
    assert sum(1 for took, n in turns if n) >= 3        # (the boxes over several turns)
    assert all(n <= 3 for _, n in turns)
    # every box held men (none over ground the men had left), and no man
    # of the ring was sent twice
    camp = [n for _, n in w.boxes]
    assert all(camp) and len(camp) <= 2 * norway.CAMP_BOX_MOST
    moved = [i for o in w.orders if o[0] == "move" for i in o[1] if i in ring]
    assert sorted(moved) == sorted(ring)
    # the waits are the other jobs': a call before the second look is due does nothing
    assert any(took < 0.01 and not n for took, n in turns)


def test_a_raised_job_waiting_ends_the_mines_turn_after_one_step(monkeypatch):
    """The cut points are between a box and the next, a Vulture and the
    next: with a raised job waiting (home attacked, a rebuild) every turn
    of the mines ends after one step, and the work is still done whole,
    a step a turn."""
    m, w, st, jobs, ctx = camp_world(monkeypatch)
    monkeypatch.setattr(jobs, "wants_cut", lambda: True)
    turns = mines_played(w, st, jobs, ctx, between=0.1)
    assert st.mine_stage == "done"
    # (the longest single step: the count on the key, four Vultures too
    # many dropped from it one by one)
    assert max(took for _, took, _ in turns) <= 2.5
    mines = [o for o in w.orders if o[0] == "mine"]
    assert len(mines) == 15 and len({who for what, who, where in mines}) == 5
    assert w.kinds(st.vulture_key) == ["vulture"] * 5
    # a Vulture a turn: fifteen turns gave the fifteen mines
    assert sum(1 for _, _, stage in turns if stage in ("mines", "done")) >= 15


def test_the_chat_is_heard_between_the_mines_steps(monkeypatch):
    """Trial 73: a line of an ally's stood in the chat for six seconds
    while the mines' job had its turn, and was never read: the chat is
    read from the picture each pass begins with. With the mines in short
    turns a pass comes every three seconds or so all the time they are
    at work (in trial 72 none came for 19.8 s)."""
    m, w, st, jobs, ctx = camp_world(monkeypatch)
    heard = []
    monkeypatch.setattr(norway, "hear", lambda io, mapdata, st_, picture: heard.append(w.t))
    began, walked = w.t, [0]
    while st.mine_stage != "done" and w.t < began + 240:
        run_jobs(w, jobs, ctx, 0.2, names=("chat heard", "mines"), every=0.2)
        walk_off(w, walked)
    assert st.mine_stage == "done"
    gaps = [b - a for a, b in zip(heard, heard[1:])]
    assert max(gaps) <= norway.STEP_UNTIL + 1.5 + 0.25, max(gaps)
    assert len([o for o in w.orders if o[0] == "mine"]) == 15


def test_no_vultures_among_the_troops_is_found_out_in_short_turns_too(monkeypatch):
    """Only marines at the camp: every small box is looked into, a few a
    turn, three times over (SPAWN_TRIES, each SPAWN_RETRY after the one
    before began), and then the mines are given up; no turn is long (the
    twenty boxes of one search were one turn)."""
    cx, cy = norway.SPAWN_VIEW
    m, w, st, jobs, ctx = camp_world(monkeypatch, [("marine", cx + 0.5 * i, cy) for i in range(6)])
    turns = mines_played(w, st, jobs, ctx, most=120.0)
    assert st.mine_stage == "done" and st.spawn_tries == norway.SPAWN_TRIES
    assert any("no Vultures found" in l for l in w.lines)
    assert max(took for _, took, _ in turns) <= 3.0 and len(turns) >= 6
    assert "i" not in w.keys and not [o for o in w.orders if o[0] == "mine"]
