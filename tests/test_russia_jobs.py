"""Russia's script as jobs (docs/adaptive-plan.md, step 8.2): a pure
move, shown by tests/test_russia_pins.py (every input the same). Here:
that the script does run under the chooser, in its parts and its order;
and (step 8.3) the jobs' own tests for done and failed, the signs of the
table of answers, and that the table, written down only, changes nothing
in the play."""
import json
import types

import pytest

from bot import board, schedule
from bot import jobs as job_rules
from bot import russia_jobs, trial
from eyes import foes, live
from eyes.minimap import SLOT_COLOURS
from tests import test_board as tb
from tests import test_russia_pins as pins
from tests.test_trial import FakeGame


def add_job(jobs, job):
    """One more job for a chooser already made (a test's own), last in
    its order."""
    job.rank = len(jobs.all)
    jobs.jobs.append(job)
    jobs.all.append(job)
    jobs.by_name[job.name] = job


def game(monkeypatch, seconds, also=None, **settings):
    """A pretend game played by trial.run; its lines and its chooser.
    `also(jobs, g, st)`: the test's own doing once the chooser is made."""
    monkeypatch.setattr(trial, "TRIAL_SECONDS", seconds)
    for name, value in settings.items():
        monkeypatch.setattr(trial, name, value)
    m = trial.load_map()
    g = FakeGame(m)
    lines, got = [], {"game": g}
    g.log = lambda text, quiet=False: lines.append(text)
    real = russia_jobs.russia_jobs

    def made(io, st):
        got["st"] = st
        jobs = real(io, st)
        if also is not None:
            also(jobs, g, st)
        return jobs
    monkeypatch.setattr(russia_jobs, "russia_jobs", made)
    result = trial.run(g, m)
    got["st"].pretend = g
    return result, lines, got["st"]


def test_the_script_runs_as_jobs_in_its_parts(monkeypatch):
    result, lines, st = game(monkeypatch, 240)
    jobs = st.jobs
    assert st.part == russia_jobs.OVER and result["hits"]
    by = jobs.by_name
    # the opening's eight steps, once each, before anything else
    assert [j.name for j in jobs.prologue] == [
        "opening chat", "first upgrades", "the gun's keys", "the general's opening",
        "fleet keys", "scout", "first marines", "first orders"]
    assert all(j.state == job_rules.DONE and j.turns == 1 for j in jobs.prologue)
    # the first massing's passes, then its end, the first hit and its flights once
    watched = by["first mass: watched"].turns
    assert watched >= 5 and by["first mass: the gate"].turns == watched
    assert by["first mass: idle groups"].turns == watched - 1     # (the gate said go)
    assert by["first mass: ends"].turns == 1 and by["first flights"].turns >= 1
    # the hits are sent in turns (step 8.4): a view or a box of it a turn
    assert by["first hit"].turns > 5 and by["hit"].turns > 5 and st.hitting is None
    assert not by["first hit"].whole and not by["hit"].whole
    # the massing's passes: every step once a pass, in the script's order,
    # and the pass that ends it stops there
    names = [name for name, _ in trial.MASS_STEPS]
    order = [j.name for j in jobs.jobs]
    assert order[order.index(names[0]):order.index(names[-1]) + 1] == names
    passes = by["the game's time"].turns
    assert passes >= 3 and by["the massing begins"].turns >= 1
    ended = by["the massing ends"].turns
    # (a step written as steps takes a turn for each body, group or
    # building of it: more turns than passes; the others one a pass)
    cut = {n for n, step in trial.MASS_STEPS if hasattr(step, "steps")}
    assert {"idle groups", "front", "Balkans", "tax", "mass moved"} <= cut
    assert ended >= 1 and all(
        passes - ended <= by[n].turns and (n in cut or by[n].turns <= passes)
        for n in names)
    assert any(by[n].turns > passes for n in cut)
    assert st.stepping is None and not st.held_by
    # (a massing begins only while there is time; the last look at the
    # clock is the same job's)
    assert by["the massing begins"].turns in (ended, ended + 1)
    assert by["last looks"].turns == 1
    # the chooser says so in the log, under "jobs:"
    said = [l for l in lines if l.startswith("jobs: ")]
    assert "jobs: first hit: waiting -> running (its first turn)" in said
    assert said[-1].startswith(f"jobs: {jobs.passes} passes, 0 turns cut; ")
    assert "ended: opening chat done" in said[-1]
    # nothing is raised and nothing cut: the table of answers is written
    # down only
    a = jobs.answers
    assert jobs.cuts == 0 and not a.holds and not a.raises and not a.started


def test_the_first_minute_hit_skips_the_first_massing(monkeypatch):
    result, lines, st = game(monkeypatch, 60, RUSH_ODDS=1.0, DOGFIGHT=False)
    by = st.jobs.by_name
    assert st.first_mass is None
    assert all(by[name].turns == 0 for name, _ in trial.FIRST_MASS_STEPS)
    assert by["first mass: ends"].turns == 0 and by["first hit"].turns > 1
    assert by["first flights"].turns >= 1           # (the hit was sent to its end)
    assert st.hitting is None and st.flying is None


def test_the_loops_alone_run_the_same_steps(monkeypatch):
    """trial.build_big_mass and trial.wait_for_mass (a massing alone, as
    their own tests call them) are passes of the same steps the jobs are
    given."""
    seen = []
    steps = [(name, lambda c, name=name: seen.append(name)) for name, _ in trial.MASS_STEPS]

    def gate(c):
        seen.append("the gate")
        c.st.massing.went, c.st.massing.left = True, "go"
    steps[[n for n, _ in steps].index("the gate")] = ("the gate", gate)
    monkeypatch.setattr(trial, "MASS_STEPS", steps)
    monkeypatch.setattr(trial, "train_everywhere", lambda *a, **k: 0)
    io = types.SimpleNamespace(now=lambda: 0.0, shot=lambda *a, **k: None,
                               log=lambda *a, **k: None)
    st = trial.State()
    assert trial.build_big_mass(io, None, {}, st, 0.0) == (0, True)
    names = [name for name, _ in trial.MASS_STEPS]
    assert seen == names[:names.index("the gate") + 1]


def test_a_part_with_no_job_due_is_an_error_not_a_loop_for_ever(monkeypatch):
    monkeypatch.setattr(russia_jobs, "_first_orders",
                        lambda c: setattr(c.st, "part", "no such part"))
    monkeypatch.setattr(trial, "TRIAL_SECONDS", 30)
    m = trial.load_map()
    with pytest.raises(RuntimeError, match="no job of Russia's is due"):
        trial.run(FakeGame(m), m)


# ------------------------------------------------------------ step 8.4
def test_work_in_turns_is_the_same_work_whole():
    """trial.hit, sweep_mass, sweep_screen, dogfight and flights_after are
    their steps run without a stop; a job gives the steps a turn at a
    time; a function without steps (one that only runs whole, or one a
    test has put in another's place) is one turn."""
    for name in ("hit", "sweep_mass", "sweep_screen", "dogfight", "flights_after"):
        fn = getattr(trial, name)
        assert fn.steps is getattr(trial, name + "_steps")
    done = []

    def steps(n):
        for k in range(n):
            done.append(k)
            yield "between"
        return n * 10

    def work(n):
        return trial.whole(steps(n))
    work.steps = steps
    assert work(3) == 30 and done == [0, 1, 2]
    del done[:]
    turns = trial.in_turns(work, 2)
    assert trial.one_turn(turns) == (False, None) and done == [0]
    assert trial.one_turn(turns) == (False, None) and done == [0, 1]
    assert trial.one_turn(turns) == (True, 20)
    # no steps: whole, in one turn
    del done[:]
    assert trial.one_turn(trial.in_turns(lambda n: work(n) + 1, 3)) == (True, 31)
    assert done == [0, 1, 2]
    # a job's turn: the steps held on the state between two turns
    c = types.SimpleNamespace(st=trial.State())
    assert russia_jobs._turn(c, "hitting", lambda: trial.in_turns(work, 1)) == (False, None)
    assert c.st.hitting is not None
    assert russia_jobs._turn(c, "hitting", None) == (True, 10) and c.st.hitting is None


# ------------------------------------------------------------ step 8.5a
def hit_played(monkeypatch, meddle):
    """The pretend game to the end of its first hit; with `meddle`,
    another job has a turn after every turn of the hit: it looks at
    Berlin and selects the fleet. What the hit did: its orders, boxes
    that took nobody, plans, men sent, and orders that reached Scouts."""
    sent, fleet = [], set()

    def also(jobs, g, st):
        far = trial.place(trial.load_map(), "Berlin 1000")
        plain = g.send

        def send(units, mx, my):
            if st.hitting is not None:
                sent.append([id(u) for u in units])
            plain(units, mx, my)
        g.send = send

        def turn(c):
            fleet.update(id(u) for k in st.air_keys for u in g.groups.get(k, []))
            g.click(*live.minimap_point(far["x"], far["y"]))
            if st.air_keys and st.air_keys[0] in g.groups:
                g.key(st.air_keys[0])
        if meddle:
            add_job(jobs, russia_jobs.job("meddler", turn,
                                          applies=lambda c: c.st.hitting is not None))
    mp = pytest.MonkeyPatch()
    try:
        result, lines, st = game(mp, 100, also=also)
    finally:
        mp.undo()
    fleet.update(id(u) for k in st.air_keys for u in st.pretend.groups.get(k, []))
    men = {u for ids in sent for u in ids} - fleet
    return types.SimpleNamespace(
        orders=result["hits"][0], empty=st.empty, men=len(men),
        plans=sum("boxes planned" in l for l in lines),
        to_fleet=sum(1 for ids in sent if set(ids) & fleet), jobs=st.jobs)


def test_a_hit_cut_into_goes_to_its_view_again_and_plans_again(monkeypatch):
    """Before anybody cuts in: a hit resumed after another job has had
    the hands (the camera elsewhere, the fleet selected) goes to its
    view again, looks, plans its boxes again and counts the first, so
    it sends the same men, draws no more empty boxes, and no order of
    the ground's reaches the fleet. Cut after every box here."""
    whole = hit_played(monkeypatch, False)
    cut = hit_played(monkeypatch, True)
    by = cut.jobs.by_name
    assert by["meddler"].turns >= 20 and by["first hit"].turns >= 20
    assert cut.plans > whole.plans                   # planned again after a cut
    assert cut.orders >= whole.orders - 1 and cut.men >= 0.95 * whole.men
    assert cut.empty <= whole.empty + 1
    assert cut.to_fleet == whole.to_fleet            # (the fleet's own, with the hit)
    assert whole.men > 100


def test_a_dogfight_cut_into_finds_the_fleet_again_and_one_given_up_lets_go(monkeypatch):
    """Between two finds by Ctrl+C the dogfight follows the fleet on one
    picture; after another job's turn it asks the game again at once.
    Given up half way, it closes its listening and the fleet is no
    longer written down as fighting."""
    from PIL import Image
    from tests import test_fleet as tf
    m = trial.load_map()
    fleet = live.CENTRE
    enemy = (fleet[0] + 9 * 72 // 2, fleet[1])
    st, io = tf.fight_setup(monkeypatch, [(fleet, [enemy])] * 400)
    screen = Image.new("RGB", (100, 100))
    io.shot = lambda label, keep=True: screen
    monkeypatch.setattr(trial, "same_view", lambda pic, view: True)
    finds, closed = [], []
    monkeypatch.setattr(trial, "where_is_fleet", lambda io_, st_, quiet=False:
                        finds.append(io_.now()) or trial.fleet_spot())

    plain = trial.Scanner

    class Listening(plain):
        def close(self):
            closed.append(io.now())
            plain.close(self)
    monkeypatch.setattr(trial, "Scanner", Listening)
    c = types.SimpleNamespace(st=st, io=io)

    def turn(before):
        st.turn_before, st.last_turn = before, "hit"
        return russia_jobs._turn(c, "hitting", lambda: trial.in_turns(
            trial.dogfight, io, None, m, st, "Warsaw 200"))
    for _ in range(4):
        assert turn("hit") == (False, None)
    assert len(finds) == 1 and st.held_by == {"hitting": "hit"}
    assert turn("air") == (False, None)              # another job had the hands
    assert len(finds) == 2 and finds[1] - finds[0] < trial.REFIND_EVERY
    assert turn("hit") == (False, None) and len(finds) == 2
    assert st.air.state == "fighting" and not closed
    russia_jobs.let_go(st)
    assert len(closed) == 1 and st.hitting is None and not st.held_by
    assert st.air.state == "with the army"
    assert any(l.startswith("dogfight: given up after") for l in io.lines)


def test_a_step_whose_job_has_ended_gives_up_its_steps(monkeypatch):
    """A massing's step in turns keeps the other steps of the pass
    waiting; when its job is ended with the steps half way (an answer
    stopping it), they are closed and the pass goes on."""
    st = trial.State()
    io = types.SimpleNamespace(now=lambda: 0.0, lines=[])
    io.log = io.lines.append
    jobs = st.jobs = russia_jobs.russia_jobs(None, st)
    jobs.io = io
    st.part, st.massing = russia_jobs.MASS, trial.Massing(0.0)
    c = types.SimpleNamespace(st=st, io=io)
    let = []

    def steps():
        try:
            yield "group"
            yield "group"
        finally:
            let.append("closed")
    by = jobs.by_name
    russia_jobs._turn(c, "stepping", steps, by="front")
    assert st.held_by == {"stepping": "front"}
    assert by["front"].applies(c) and not by["tax"].applies(c) and not let
    jobs.stop(by["front"], job_rules.FAILED, "stopped by a test", c, own=False)
    assert by["tax"].applies(c) and let == ["closed"]
    assert st.stepping is None and not st.held_by
    assert any("front: ended with its steps half way" in l for l in io.lines)


def test_the_air_says_when_it_would_have_been_due(monkeypatch):
    """The air's own urgency, said only: at the end of a turn the log
    says when the fleet, out, has had no order for AIR_FOLLOW_EVERY
    seconds with nothing near, or for AIR_NEAR_EVERY with his units
    near it (the fleet fighting, or the board's fresh sighting at the
    place where it is); not while it is parked or with an ally; and not
    more often than every AIR_DUE_SAID seconds unless the fleet has had
    an order since."""
    st = trial.State()
    io = types.SimpleNamespace(t=100.0, lines=[])
    io.now, io.log = (lambda: io.t), io.lines.append
    jobs = st.jobs = russia_jobs.russia_jobs(None, st)
    jobs.io = io
    c = types.SimpleNamespace(st=st, io=io)
    st.air_keys = ["9"]
    a = trial.air_stats(io, st)
    due = lambda name="front": russia_jobs.air_due(c, name)
    io.t = 200.0
    assert due() is None                                 # parked
    trial.set_air_state(io, st, "with the army", target=(100 * 32, 60 * 32))
    io.t = 200.0 + trial.AIR_FOLLOW_EVERY - 1
    assert due() is None
    io.t = 201.0 + trial.AIR_FOLLOW_EVERY
    words = due()
    assert words.startswith("air: due, 9 s since its last order (nothing near; "
                            "at a cut point of front)")
    assert io.lines[-1] == "jobs: " + words
    assert due() is None                                 # (it would have had its turn)
    io.t += trial.AIR_FOLLOW_EVERY
    said = len(io.lines)
    assert "17 s since its last order" in due("tax") and len(io.lines) == said   # too soon to say
    io.t += trial.AIR_FOLLOW_EVERY
    assert "a cut point of hit; a hit is being sent" in due("hit")
    assert io.lines[-1].endswith("due 1 more times since this was last said")
    # an order to the fleet: the clock starts afresh, and the next is said
    a.order("move", io.t)
    assert due() is None
    io.t += trial.AIR_FOLLOW_EVERY
    assert "8 s since its last order" in due() and "8 s since" in io.lines[-1]
    # his units near: the fleet fighting, or the board's sighting where it is
    trial.set_air_state(io, st, "fighting")
    io.t += russia_jobs.AIR_NEAR_EVERY
    assert "(the fleet is fighting; " in due()
    trial.set_air_state(io, st, "with the army")
    a.order("move", io.t)
    place = "Warsaw 200"
    st.board = types.SimpleNamespace(
        regions=types.SimpleNamespace(at=lambda col, row: place),
        seen={place: (io.t, types.SimpleNamespace(ships=0, fighters=3, tanks=0, men=0))})
    io.t += russia_jobs.AIR_NEAR_EVERY
    assert "(his units seen by Warsaw; " in due()
    io.t += russia_jobs.AIR_NEAR_EVERY - 1
    assert due() is None
    io.t += russia_jobs.AIR_NEAR_FRESH               # the sighting is old: nothing near
    a.order("move", io.t)
    io.t += russia_jobs.AIR_NEAR_EVERY
    assert due() is None
    # with an ally ("@R bring air") the air has its own work
    io.t += 60
    st.fleet_task = object()
    assert due() is None
    st.fleet_task = None
    assert "nothing near" in due()
    text = jobs.air_due.summary()
    assert text.startswith("air: due 7 times at a cut point (5 with nothing near, "
                           "2 with his units near)") and "front 5" in text


def test_the_air_due_lines_are_the_choosers_and_change_no_input(monkeypatch):
    """In a pretend game the lines are there, under the chooser's "jobs:"
    (which the pins leave free), with the summary at the end."""
    result, lines, st = game(monkeypatch, 240)
    said = [l for l in lines if l.startswith("jobs: air: due, ")]
    assert said and all(" s since its last order (" in l for l in said)
    assert sum(l.startswith("jobs: air: due ") for l in lines) == 1      # the summary
    assert not [l for l in lines if l.startswith("air: due")]
    assert pins.FREE_LINES == ("jobs:",)


# ------------------------------------------------------------ step 8.3
NOT_ACTED = " (written down, not acted on)"


class Io:
    def __init__(self):
        self.t, self.lines = 0.0, []

    def now(self):
        return self.t

    def log(self, text, quiet=False):
        self.lines.append(text)


def desk(**kw):
    """Russia's jobs and their table at a desk: a real State, a real
    board shown pictures by hand (tests/test_board.py's), and the
    chooser's own look at the tests and the signs (Jobs.check). No game
    is played: where a sign's cause cannot be drawn by the pretend game
    without a hook in bot/trial.py, it is forced here."""
    st, io = trial.State(), Io()
    m, b, home = tb.setup(situations=trial.board_situations(st), **kw)
    st.board = b
    jobs = russia_jobs.russia_jobs(io, st)
    c = trial.script_ctx(io, None, m, st, 0.0)
    c.result = {"hits": []}
    return types.SimpleNamespace(st=st, io=io, m=m, b=b, home=home, jobs=jobs, c=c)


def said(d, name):
    """The chooser looks; what the log then holds of a situation."""
    d.jobs.check(d.c)
    return [x[len("jobs: "):] for x in d.io.lines
            if x.startswith(f"jobs: situation '{name}'")]


def rows():
    with open(live.data_path(russia_jobs.ANSWERS), encoding="utf-8") as f:
        return {s["name"]: s for s in json.load(f)["situations"]}


def test_every_row_of_the_table_is_a_proposal_written_down_only():
    table = rows()
    assert list(table) == [
        "two hits lost in a row at one front", "the enemy at the massing place",
        "no money for a round", "the fleet down to a few", "the hit is lost early",
        "his fighters gather where the army is going",
        "the tax's SCV not started on three tries", "nothing listed fits"]
    assert all(s["proposed"] is True and s["act"] is False for s in table.values())
    assert {s["sign"] for s in table.values()} - {None} == set(russia_jobs.SIGNS)
    d = desk()
    assert d.io.lines == ["jobs: 8 situations in the table of answers, 8 of them "
                          "proposed answers not yet confirmed by the owner"]
    # the catch-all is for the jobs that have a failed test of their own
    assert sorted(table["nothing listed fits"]["for"]) == \
        sorted(j.name for j in d.jobs.all if j.failed_fn is not None)
    assert [j.name for j in d.jobs.all if j.done_fn is not None] == ["upgrades"]
    # without the game's io (a look at the jobs only) no table is read
    assert russia_jobs.russia_jobs(None, trial.State()).answers is None


def test_the_board_s_four_situations_are_said_by_the_table_and_nothing_is_done():
    d = desk()
    name = "the enemy at the massing place"
    raid = {0: [(trial.MASS[0] + dx * tb.T, trial.MASS[1]) for dx in (-4, 0, 4)]}
    d.b.look(tb.screen(buildings=d.home, others=raid), 0.0, None)
    assert said(d, name) == []                      # one look is not believed
    d.b.look(tb.screen(buildings=d.home, others=raid), 2.0, None)
    assert said(d, name) == [f"situation '{name}' (a proposed answer): "
                             f"27 enemy pixels there{NOT_ACTED}"]
    assert len(said(d, name)) == 1                  # said once while it stands
    tb.looks(d.b, tb.screen(buildings=d.home), 10.0)
    d.jobs.check(d.c)
    assert d.io.lines[-1] == f"jobs: situation '{name}' over"
    # no money through a whole round
    d.b.money = [(t, 0) for t in range(100, 400, 2)]
    tb.looks(d.b, tb.screen(buildings=d.home), 20.0, clock=400.0)
    assert said(d, "no money for a round") == [
        "situation 'no money for a round' (a proposed answer): 0 minerals at the "
        f"most in the last round{NOT_ACTED}"]
    # (its answer would hold the upgrades: written down only, it holds nothing)
    assert not d.jobs.answers.holds and not d.jobs.answers.held(d.jobs.by_name["upgrades"])
    # the fleet down to a few
    d.st.air = trial.AirStats(0.0)
    d.st.air.counts = [(1.0, 12), (60.0, 3)]
    tb.looks(d.b, tb.screen(buildings=d.home), 30.0, clock=400.0)
    assert said(d, "the fleet down to a few") == [
        f"situation 'the fleet down to a few' (a proposed answer): 3 Scouts left of 12{NOT_ACTED}"]
    # two hits lost in a row at one front; the fight's own test says the last
    d.st.sent_at = ["Berlin 1000", "Konigsberg 200"]
    d.st.lost_hits = [(1, "Berlin 1000"), (2, "Konigsberg 200")]
    tb.looks(d.b, tb.screen(buildings=d.home), 40.0, clock=400.0)
    assert said(d, "two hits lost in a row at one front") == [
        "situation 'two hits lost in a row at one front' (a proposed answer): hits 1 and 2 "
        f"(Berlin and Konigsberg) both lost in the east{NOT_ACTED}"]
    assert ("jobs: fight: failed by its own test (hit 2 at Konigsberg 200 judged lost); "
            "it goes on as the script has it") in d.io.lines
    assert said(d, "nothing listed fits")[-1].startswith(
        "situation 'nothing listed fits' (a proposed answer): fight: hit 2 at")
    fight = d.jobs.by_name["fight"]
    assert not fight.ended() and not d.jobs.answers.started and d.jobs.cuts == 0


def falling_at(d, monkeypatch, city, t0=0.0):
    """The board is shown our men by a city dying (fewer on the minimap,
    the supply down, the enemy there)."""
    w = tb.place(d.m, city)
    men = [(w["x"] + dx * tb.T * 2, w["y"] + dy * tb.T * 2)
           for dx in range(-2, 3) for dy in (-1, 1)]
    reds = {0: [(w["x"], w["y"]), (w["x"] + 3 * tb.T, w["y"])]}
    supply = [(120, 200)]
    monkeypatch.setattr(board.numbers, "read_supply", lambda pic: supply[0])
    monkeypatch.setattr(board.numbers, "read_minerals", lambda pic: 300)
    tb.looks(d.b, tb.screen(ours=men, buildings=d.home, others=reds), t0, n=3)
    supply[0] = (112, 200)
    tb.looks(d.b, tb.screen(ours=men[:2], buildings=d.home, others=reds), t0 + 5.0, n=4)
    assert d.b.losing[city].value


def test_a_hit_s_losses_are_said_before_its_own_verdict(monkeypatch):
    name = "the hit is lost early"
    d = desk()
    falling_at(d, monkeypatch, "Warsaw 200")
    assert said(d, name) == []                      # no hit is out: not a hit's men
    d.st.battle = trial.Battle("Berlin 1000", -20.0)
    d.io.t = 10.0
    assert said(d, name) == [
        f"situation '{name}' (a proposed answer): our men by Warsaw are falling fast, "
        "30 s after the hit at Berlin 1000 began; the hit's own verdict is still "
        f"\"unclear\"{NOT_ACTED}"]
    # once the hit's own verdict says losing, the play has it
    d.st.battle.samples = [(10, 40, 5, 20.0), (20, 5, 5, 20.0)]
    assert d.st.battle.verdict()[0] == "losing"
    d.jobs.check(d.c)
    assert d.io.lines[-1] == f"jobs: situation '{name}' over"
    # not a hit broken off, nor one that has reached its target
    d.st.battle.samples = []
    for flag in ("retreated", "arrived"):
        setattr(d.st.battle, flag, True)
        assert russia_jobs.hit_lost_early(d.c) is None
        setattr(d.st.battle, flag, False)
    assert russia_jobs.hit_lost_early(d.c)
    # men falling at home or in the Caucasus are not the hit's
    c = d.c
    assert all(russia_jobs.forward_place(c, n) for n in
               ("Warsaw 200", "Konigsberg 200", "Krakow 200", "Berlin 1000", "Romania 300"))
    assert not any(russia_jobs.forward_place(c, n) for n in
                   ("Moscow 1000", "Smolensk 200", "Kars 400", "open country"))
    e = desk()
    falling_at(e, monkeypatch, "Moscow 1000")
    e.st.battle = trial.Battle("Berlin 1000", -20.0)
    assert said(e, name) == []


def test_his_fighters_seen_where_the_army_is_are_said(monkeypatch):
    name = "his fighters gather where the army is going"
    d = desk()
    w = tb.place(d.m, "Warsaw 200")
    n = [9]
    monkeypatch.setattr(board.foes, "read",
                        lambda pic, skip=(), ship_skip=None: foes.Reading(flyers=[(500, 200, n[0])]))
    here = tb.screen(buildings=d.home, others={0: [(w["x"], w["y"])]}, view=(w["x"], w["y"]))
    tb.looks(d.b, here, 20.0, n=6)
    assert d.b.seen["Warsaw 200"][1].fighters == 9
    d.io.t = 30.0
    assert said(d, name) == []                      # no hit is out
    d.st.battle = trial.Battle("Berlin 1000", 0.0)
    assert said(d, name) == [f"situation '{name}' (a proposed answer): 9 of his fighters "
                             f"in view by Warsaw{NOT_ACTED}"]
    d.io.t = d.b.seen["Warsaw 200"][0] + russia_jobs.FIGHTERS_FRESH + 1     # an old sighting
    d.jobs.check(d.c)
    assert d.io.lines[-1] == f"jobs: situation '{name}' over"
    # a few fighters are not a gathering; nor are many at home
    n[0] = russia_jobs.FIGHTERS_MANY - 1
    tb.looks(d.b, here, 100.0, n=6)
    d.io.t = 110.0
    assert russia_jobs.fighters_gather(d.c) is None
    n[0] = 12
    mo = tb.place(d.m, "Moscow 1000")
    tb.looks(d.b, tb.screen(buildings=d.home, others={0: [(mo["x"], mo["y"])]},
                            view=(mo["x"], mo["y"])), 200.0, n=6)
    d.io.t = 210.0
    assert d.b.seen["Moscow 1000"][1].fighters == 12
    assert russia_jobs.fighters_gather(d.c) is None


def test_his_fighters_given_by_the_map_where_the_army_is_are_said():
    name = "his fighters gather where the army is going"
    d = desk(schedule=schedule.load())
    berlin = [e for e in d.b.plan.entries
              if e["side"] == 0 and e["at"] is not None and not e["rounds"]
              and [12, "German Messerschmitt"] in [list(u) for u in e["units"]]]
    due = schedule.clock_of(berlin[0]["at"])
    d.st.battle = trial.Battle("Berlin 1000", 0.0)
    pic = tb.screen(buildings=d.home)
    tb.looks(d.b, pic, 0.0, clock=due - schedule.AHEAD - 5)
    assert said(d, name) == []                      # not yet
    tb.looks(d.b, pic, 10.0, clock=due - 20)
    got = said(d, name)
    assert len(got) == 1 and got[0].startswith(
        f"situation '{name}' (a proposed answer): the map gives Germany: 12 German "
        "Messerschmitt, 12 Veteran Infantry by Berlin at ") and got[0].endswith(NOT_ACTED)
    tb.looks(d.b, pic, 20.0, clock=due + russia_jobs.FIGHTERS_STAY + 5)
    d.jobs.check(d.c)
    assert d.io.lines[-1] == f"jobs: situation '{name}' over"
    # the round's four fighters at Berlin are not a gathering
    assert all(sum(k for k, kind in e["units"] if "Messerschmitt" in kind) < russia_jobs.FIGHTERS_MANY
               for e in d.b.plan.entries if e["rounds"] and e["side"] == 0)


def test_three_tries_at_the_tax_s_scv_that_start_none_are_counted_and_said(monkeypatch):
    from tests.test_orders import StubIO
    name = "the tax's SCV not started on three tries"
    d = desk()
    io = StubIO()
    io.shot = lambda label, keep=True: None
    started = [False]
    monkeypatch.setattr(trial, "read_money", lambda io_: 5000)
    monkeypatch.setattr(trial, "supply_full", lambda io_: False)
    monkeypatch.setattr(trial, "select_building", lambda io_, b: True)
    monkeypatch.setattr(trial, "look_at", lambda io_, x, y, wait=0: (x, y))
    monkeypatch.setattr(trial, "start_scv", lambda io_: started[0])
    for k, city in enumerate(("Warsaw 200", "Krakow 200")):
        assert trial.depot_at(io, None, d.m, d.st, city, set(), cc_tile=trial.MOSCOW_CC) == 0
        assert len(d.st.scv_fails) == k + 1
    assert said(d, name) == []                      # two are not three
    # a command centre that is not found is a try that started none as well
    monkeypatch.setattr(trial, "select_building", lambda io_, b: False)
    assert trial.depot_at(io, None, d.m, d.st, "Romania 300", set(), cc_tile=trial.MOSCOW_CC) == 0
    words = "3 tries at an SCV for the tax have started none (the last for Romania 300)"
    assert said(d, name) == [f"situation '{name}' (a proposed answer): {words}{NOT_ACTED}"]
    # the tax's own failure: the row that names it answers it, not the catch-all
    assert (f"jobs: tax: failed by its own test ({words}); it goes on as the script has it"
            in d.io.lines)
    assert not any("nothing listed fits" in x and "tax" in x for x in d.io.lines)
    assert not getattr(io, "typed", None) and not d.jobs.by_name["tax"].ended()
    # an SCV that does start: the tries before it are forgotten
    monkeypatch.setattr(trial, "select_building", lambda io_, b: True)
    started[0] = True
    assert trial.depot_at(io, None, d.m, d.st, "Hungary 200", set(), cc_tile=trial.MOSCOW_CC) == 1
    assert d.st.scv_fails == [] and russia_jobs.scv_not_started(d.c) is None


def test_the_jobs_own_tests_say_done_and_failed_from_the_script_s_state():
    d = desk()
    c, st, by = d.c, d.st, d.jobs.by_name
    failed = {name: by[name].failed_fn for name in by if by[name].failed_fn}
    # a new game, nothing done yet: what the opening's steps would have failed at
    assert failed["opening chat"](c) == "the Messaging window was not set to allies"
    assert failed["the gun's keys"](c) == "the Heavy Artillery at Moscow is on no key"
    assert failed["fleet keys"](c) == "no Scout is on a fleet key"
    st.allied_chat, st.ha_keys = True, {"9"}
    st.fleet = [{"key": "9", "scouts": 11, "ha": None}]
    assert not any(failed[n](c) for n in ("opening chat", "the gun's keys", "fleet keys"))
    barracks = len(trial.barracks_of(d.m))
    c.result = {"trained": barracks // 2 - 1, "gathered": 0, "hits": [0]}
    assert failed["first marines"](c) == f"marines started at {barracks // 2 - 1} of {barracks} barracks"
    assert failed["first orders"](c) == "no group of the starting army was ordered"
    assert failed["first hit"](c) == "hit 1: no group was sent"
    assert failed["hit"](c) is None
    c.result = {"trained": barracks, "gathered": 9, "hits": [45, 0]}
    assert not any(failed[n](c) for n in ("first marines", "first orders", "first hit"))
    assert failed["hit"](c) == "hit 2: no group was sent"
    # the rest of the game
    others = ("upgrades", "idle groups", "air upkeep", "fight", "tax", "the general")
    assert not any(failed[n](c) for n in others)
    st.upgrade_fails["armor"] = trial.UPGRADE_FAILS
    assert failed["upgrades"](c) == f"infantry armor given up after {trial.UPGRADE_FAILS} tries"
    st.idle_stuck[(10, 10)] = 0.0
    assert failed["idle groups"](c) == \
        f"1 bodies of men have not moved after {trial.STUCK_AFTER} orders"
    d.io.t = trial.STUCK_FORGET + 1.0               # (it is tried afresh by then)
    assert failed["idle groups"](c) is None
    st.air = trial.AirStats(0.0)
    st.air.counts = [(1.0, 12), (60.0, 0)]
    assert failed["air upkeep"](c) == "no Scout left on the fleet keys (there were 12)"
    st.sent_at, st.lost_hits = ["Berlin 1000"], [(1, "Berlin 1000")]
    assert failed["fight"](c) == "hit 1 at Berlin 1000 judged lost"
    st.sent_at.append("Romania 300")                # the next hit has gone
    assert failed["fight"](c) is None
    st.land_tried["Krakow 200"], st.landed["Krakow 200"] = trial.LAND_TRIES, False
    assert failed["tax"](c) == \
        f"the building for Krakow 200 has not landed after {trial.LAND_TRIES} tries"
    c.general = types.SimpleNamespace(dead=lambda: True)
    assert failed["the general"](c) == "the general cannot answer any more"
    # done: only the upgrades, whose step does nothing more once both are at 3
    up = by["upgrades"]
    d.jobs.look_at(up, c)
    assert not up.ended()                           # (failed is written down; it goes on)
    st.upgrades_done = True
    assert trial.upgrade_step(None, d.m, st) is False       # (nothing is touched)
    d.jobs.look_at(up, c)
    assert up.state == job_rules.DONE and up.why == "all upgrades completed"


class Raided(FakeGame):
    """The pretend game with Germany's men at the massing place from
    `RAID_FROM` seconds on (drawn on the minimap, as the game draws
    them)."""
    RAID_FROM = 70.0

    def shot(self, label, keep=True):
        pic = super().shot(label, keep)
        if self.time < self.RAID_FROM or not self.showing:
            return pic
        d = live.DRAWN
        for dx in (-4, 0, 4):
            col, row = live.to_drawn(trial.MASS[0] + dx * 32, trial.MASS[1] + 6 * 32)
            pic.paste(SLOT_COLOURS[0][1], (d["left"] + col - 1, d["top"] + row - 1,
                                           d["left"] + col + 2, d["top"] + row + 2))
        return pic


def log_of(r):
    return [text for _, kind, text in r["events"] if kind == "log"]


def test_a_raid_on_the_massing_place_is_said_in_a_played_game(monkeypatch):
    """A whole pretend game, the enemy drawn at the massing place: the
    board believes it on two looks and the table's row is written down."""
    monkeypatch.setattr(pins, "FakeGame", Raided)
    r = pins.play_game(monkeypatch, 150, (40, 80), {}, None, None)
    lines = log_of(r)
    name = "the enemy at the massing place"
    got = [x for x in lines if x.startswith(f"jobs: situation '{name}'")]
    assert len(got) >= 1 and got[0].startswith(
        f"jobs: situation '{name}' (a proposed answer): ") and \
        got[0].endswith(f" enemy pixels there{NOT_ACTED}")
    assert lines.index(got[0]) > lines.index(next(
        x for x in lines if x.startswith(f"board: {name}: ")))
    assert r["state"]["hits"]                       # (the game went on to its end)


def test_the_tax_s_scv_is_said_in_a_played_game_and_no_ally_is_told():
    """A whole pretend game (a pinned one): the tries at the tax's SCV
    start none, the row is written down, and its line to the allies is
    not typed."""
    r = pins.play("the general says hit Romania, 300 s")
    lines = log_of(r)
    name = "the tax's SCV not started on three tries"
    got = [x for x in lines if x.startswith(f"jobs: situation '{name}'")]
    assert len(got) == 1 and got[0].endswith(NOT_ACTED)
    assert any(x.startswith("jobs: tax: failed by its own test (3 tries at an SCV")
               for x in lines)
    assert not any(kind == "type_text" and "SCV" in text for _, kind, text in r["events"])


def test_the_table_written_down_only_changes_nothing_in_the_play(monkeypatch):
    """With the table and with none (its file not there): every key,
    click, picture and line of the script the same, at the same times.
    (The seven pins, made before there was a table, say the same of every
    setup.)"""
    game_ = ("the first-minute hit, 150 s",)
    with_table = pins.play(*game_)
    monkeypatch.setattr(russia_jobs, "ANSWERS", "no_such_table.json")
    without = pins.play(*game_)
    assert any("jobs: the table of answers" in x and "cannot be read" in x
               for x in log_of(without))
    assert any(x.startswith("jobs: 8 situations in the table of answers")
               for x in log_of(with_table))
    assert pins.kept(with_table["events"]) == pins.kept(without["events"])
    assert with_table["end"] == without["end"] and with_table["state"] == without["state"]
