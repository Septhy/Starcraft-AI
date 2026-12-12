"""Russia's script as jobs (docs/adaptive-plan.md, step 8.2): a pure
move, shown by tests/test_russia_pins.py (every input the same). Here:
that the script does run under the chooser, in its parts and its order."""
import types

import pytest

from bot import jobs as job_rules
from bot import russia_jobs, trial
from tests.test_trial import FakeGame


def game(monkeypatch, seconds, **settings):
    """A pretend game played by trial.run; its lines and its chooser."""
    monkeypatch.setattr(trial, "TRIAL_SECONDS", seconds)
    for name, value in settings.items():
        monkeypatch.setattr(trial, name, value)
    m = trial.load_map()
    g = FakeGame(m)
    lines, got = [], {}
    g.log = lambda text, quiet=False: lines.append(text)
    real = russia_jobs.russia_jobs

    def made(io, st):
        got["st"] = st
        return real(io, st)
    monkeypatch.setattr(russia_jobs, "russia_jobs", made)
    result = trial.run(g, m)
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
    assert [by[n].turns for n in ("first mass: ends", "first hit", "first flights")] == [1, 1, 1]
    # the massing's passes: every step once a pass, in the script's order,
    # and the pass that ends it stops there
    names = [name for name, _ in trial.MASS_STEPS]
    order = [j.name for j in jobs.jobs]
    assert order[order.index(names[0]):order.index(names[-1]) + 1] == names
    passes = by["the game's time"].turns
    assert passes >= 3 and by["the massing begins"].turns >= 1
    ended = by["the massing ends"].turns
    assert ended >= 1 and all(passes - ended <= by[n].turns <= passes for n in names)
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
    assert by["first mass: ends"].turns == 0 and by["first hit"].turns == 1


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
