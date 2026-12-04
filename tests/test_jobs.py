"""The jobs and the chooser (bot/jobs.py, phases 2 and 3 of
docs/adaptive-plan.md): the country's own order kept when nothing is
wrong, a raised job first and cutting into a calm one at a cut point,
and the table of answers as data, refused whole if it does not fit."""
import json
import types

import pytest

from bot import jobs as J


class Clock:
    def __init__(self):
        self.t, self.lines = 0.0, []

    def now(self):
        return self.t

    def log(self, text):
        self.lines.append(text)


def ctx(**facts):
    return types.SimpleNamespace(**facts)


def stepper(io, did, name, takes=0.1):
    def turn(c):
        io.t += takes
        did.append((round(io.t, 2), name))
    return turn


def test_calm_jobs_go_in_the_country_s_order_each_tested_when_the_pass_reaches_it():
    """As the script's loop ran its blocks: one look at each a pass, in
    order, the test read after the turns before it have taken their time;
    one that falls due once the pass has gone by waits for the next."""
    io, did = Clock(), []
    jobs = J.Jobs(io, [
        J.Job("first", stepper(io, did, "first", 1.0)),
        J.Job("second", stepper(io, did, "second"), applies=lambda c: io.t >= 0.5),
        J.Job("third", stepper(io, did, "third"), applies=lambda c: io.t >= 1.15),
    ])
    jobs.one_pass(ctx())
    # (second was due once first had run; third fell due after the pass reached it)
    assert [n for _, n in did] == ["first", "second"]
    jobs.one_pass(ctx())
    assert [n for _, n in did] == ["first", "second", "first", "second", "third"]
    assert jobs.passes == 2


def test_the_prologue_runs_once_in_order_before_the_first_pass():
    io, did = Clock(), []
    jobs = J.Jobs(io, [J.Job("loop", stepper(io, did, "loop"))],
                  prologue=[J.Job("a", stepper(io, did, "a"), once=True, whole=True),
                            J.Job("b", stepper(io, did, "b"), once=True, whole=True)])
    jobs.begin(ctx())
    jobs.one_pass(ctx())
    jobs.one_pass(ctx())
    assert [n for _, n in did] == ["a", "b", "loop", "loop"]
    assert jobs.by_name["a"].state == J.DONE and jobs.by_name["a"].why == "once"


def test_done_and_failed_are_said_with_their_words_and_a_once_job_that_failed_stays_failed():
    io, did = Clock(), []
    state = {"red": 3}
    jobs = J.Jobs(io, [
        J.Job("Finland", stepper(io, did, "attack"),
              done=lambda c: "Finland cleared" if state["red"] == 0 else None,
              failed=lambda c: "red there at 1:23" if state["red"] > 50 else None),
        J.Job("keyed", stepper(io, did, "keyed"), once=True,
              failed=lambda c: "no man on a key" if ("keyed" in [n for _, n in did]) else None),
    ])
    jobs.one_pass(ctx())
    assert "jobs: Finland: waiting -> running (its first turn)" in io.lines
    assert "jobs: keyed: running -> failed (no man on a key)" in io.lines
    assert jobs.by_name["keyed"].state == J.FAILED
    state["red"] = 0
    jobs.one_pass(ctx())
    assert "jobs: Finland: running -> done (Finland cleared)" in io.lines
    n = len(did)
    jobs.one_pass(ctx())
    assert len(did) == n                    # nothing ended gets a turn


def test_long_turns_are_said_at_most_once_a_minute_and_never_for_a_whole_job():
    io, did = Clock(), []
    jobs = J.Jobs(io, [J.Job("loading", stepper(io, did, "load", 2.0)),
                       J.Job("keyed", stepper(io, did, "key", 6.0), whole=True)])
    for _ in range(3):
        jobs.one_pass(ctx())
    said = [l for l in io.lines if "a turn of" in l]
    assert said == ["jobs: loading: a turn of 2.0 s (more than 1.5 s)"]
    assert jobs.by_name["keyed"].long_turns == 3 and jobs.by_name["keyed"].longest == 6.0
    assert "keyed 3 (longest 6.0 s)" in jobs.summary()


def table(*rows, catch_all=None):
    t = {"format": 1, "country": "Test", "situations": list(rows)}
    if catch_all is not None:
        t["situations"].append(catch_all)
    return t


ATTACKED = {"name": "home attacked", "kind": "standing", "sign": "attacked", "proposed": True,
            "answer": [{"do": "start", "job": "defend"},
                       {"do": "raise", "job": "defend", "to": 10},
                       {"do": "hold", "job": "loading"},
                       {"do": "say", "text": "Norway: the enemy at {why}."}]}


def defended(world):
    """A loading turn of three Dropships with a cut point between each,
    and a defence an answer starts and raises."""
    io, did, said = Clock(), [], []
    holder = types.SimpleNamespace(jobs=None)

    def loading(c):
        for i in range(3):
            io.t += 0.5
            did.append((round(io.t, 2), f"ship {i}"))
            if J.cut(holder):
                return

    last = [-1e9]

    def defend(c):
        io.t += 0.3
        last[0] = io.t
        did.append((round(io.t, 2), "defend"))
    signs = {"attacked": lambda c: "Oslo" if world["enemy"] and io.t >= world.get("at", 0) else None}
    answers = J.Answers(table(ATTACKED), signs, {"loading", "defend", "marines"},
                        say=said.append)
    assert answers.problems == []
    jobs = J.Jobs(io, [J.Job("loading", loading),
                       J.Job("defend", defend, on=False,     # (its own timer, as the real one)
                             applies=lambda c: world["enemy"] and io.t - last[0] >= 1.0),
                       J.Job("marines", stepper(io, did, "marines"))], answers=answers)
    holder.jobs = jobs
    return io, did, said, jobs


def test_nothing_wrong_nothing_changes():
    world = {"enemy": False}
    io, did, said, jobs = defended(world)
    for _ in range(2):
        jobs.one_pass(ctx())
    assert [n for _, n in did] == ["ship 0", "ship 1", "ship 2", "marines"] * 2
    assert jobs.cuts == 0 and said == [] and not any("situation" in l for l in io.lines)


def test_a_raised_job_cuts_in_at_the_next_cut_point_and_goes_first_while_it_stands():
    world = {"enemy": True, "at": 0.9}      # seen during the loading's turn
    io, did, said, jobs = defended(world)
    jobs.one_pass(ctx())
    names = [n for _, n in did]
    # the loading's turn ended between two Dropships; the defence went next
    assert names[:3] == ["ship 0", "ship 1", "defend"]
    assert "jobs: loading: its turn cut for defend" in io.lines
    assert "jobs: situation 'home attacked' (a proposed answer): Oslo" in io.lines
    assert said == ["Norway: the enemy at Oslo."]
    assert names == ["ship 0", "ship 1", "defend", "marines"]
    # while it stands the loading is held, the defence comes first, and
    # the other calm jobs carry on
    io.t += 1.0
    jobs.one_pass(ctx())
    names = [n for _, n in did]
    assert "ship 2" not in names and names[-2:] == ["defend", "marines"]
    # over: the hold and the raise are undone, the loading carries on
    world["enemy"] = False
    io.t += 1.0
    jobs.one_pass(ctx())
    assert "jobs: situation 'home attacked' over" in io.lines
    assert "jobs: loading: no longer held" in io.lines
    assert [n for _, n in did][-4:] == ["ship 0", "ship 1", "ship 2", "marines"]
    assert jobs.urgency(jobs.by_name["defend"], ctx()) == J.CALM


def test_a_turn_once_cut_stays_cut_to_its_end():
    """Step 7.7: a turn of two steps (Norway's: the Dropships, then their
    repair) cut in the first ends at the second's cut point too, the cut
    said once; the job's next turn starts uncut."""
    world = {"enemy": True, "at": 0.9}
    io, did, said, jobs = defended(world)
    holder = types.SimpleNamespace(jobs=jobs)

    def two_steps(c):
        for i in range(3):
            io.t += 0.5
            did.append((round(io.t, 2), f"ship {i}"))
            if J.cut(holder):
                break
        if J.cut(holder):               # (the second step's own cut point)
            return
        did.append((round(io.t, 2), "repair"))
    jobs.by_name["loading"].turn_fn = two_steps
    jobs.one_pass(ctx())
    assert [n for _, n in did] == ["ship 0", "ship 1", "defend", "marines"]
    assert jobs.cuts == 1 and io.lines.count("jobs: loading: its turn cut for defend") == 1
    world["enemy"] = False
    io.t += 1.0
    jobs.one_pass(ctx())
    assert [n for _, n in did][-5:] == ["ship 0", "ship 1", "ship 2", "repair", "marines"]
    assert jobs.cuts == 1


def test_cut_is_never_true_inside_a_whole_job_or_without_a_chooser():
    assert J.cut(types.SimpleNamespace(jobs=None)) is False
    assert J.cut(types.SimpleNamespace()) is False
    world = {"enemy": True, "at": 0.9}
    io, did, said, jobs = defended(world)
    jobs.by_name["loading"].whole = True
    jobs.one_pass(ctx())
    assert [n for _, n in did] == ["ship 0", "ship 1", "ship 2", "defend", "marines"]
    assert jobs.cuts == 0


def test_a_raised_job_that_cannot_run_cuts_nothing():
    world = {"enemy": True, "at": 0.9}
    io, did, said, jobs = defended(world)
    jobs.by_name["defend"].applies_fn = lambda c: False    # (no man at home)
    jobs.one_pass(ctx())
    assert jobs.cuts == 0 and "defend" not in [n for _, n in did]


def test_a_table_that_does_not_fit_is_refused_whole(tmp_path):
    names = {"loading", "defend"}
    signs = {"attacked": lambda c: None}
    good = J.Answers(table(ATTACKED), signs, names)
    assert good.problems == [] and good.situations
    bad_rows = [
        dict(ATTACKED, sign="no such sign"),
        dict(ATTACKED, kind="sometimes"),
        dict(ATTACKED, answer=[{"do": "dance"}]),
        dict(ATTACKED, answer=[{"do": "start", "job": "no such job"}]),
        dict(ATTACKED, answer=[{"do": "set", "what": "no such setting", "to": 1}]),
        dict(ATTACKED, answer=[{"do": "raise", "job": "defend", "to": "high"}]),
        dict(ATTACKED, answer=[{"do": "say", "text": "the {enemy} at home"}]),
        dict(ATTACKED, answer=[{"do": "say", "text": "x", "times": 0}]),
        dict(ATTACKED, kind="once", answer=[{"do": "hold", "job": "loading"}]),
        dict(ATTACKED, failure_of="no such job"),
    ]
    for row in bad_rows:
        a = J.Answers(table(row), signs, names)
        assert a.problems and a.situations == [], row
    assert J.Answers({"format": 2, "situations": []}, signs, names).problems
    assert J.Answers(table(ATTACKED, ATTACKED), signs, names).problems      # named twice
    rest = {"name": "nothing fits", "kind": "once", "sign": None, "for": ["no such job"],
            "answer": [{"do": "say", "text": "x"}]}
    assert J.Answers(table(ATTACKED, catch_all=rest), signs, names).problems
    # load(): None, and the log says why; the script then plays as it was
    lines = []
    path = tmp_path / "answers.json"
    path.write_text(json.dumps(table(bad_rows[0])), encoding="utf-8")
    assert J.Answers.load(str(path), signs, names, log=lines.append) is None
    assert lines and "is not used: home attacked: no sign 'no such sign'" in lines[0]
    path.write_text("{not json", encoding="utf-8")
    assert J.Answers.load(str(path), signs, names, log=lines.append) is None
    assert "cannot be read" in lines[-1]
    path.write_text(json.dumps(table(ATTACKED)), encoding="utf-8")
    assert J.Answers.load(str(path), signs, names, log=lines.append) is not None
    assert lines[-1] == ("jobs: 1 situations in the table of answers, 1 of them "
                         "proposed answers not yet confirmed by the owner")


FINLAND = {"name": "Finland not taken", "kind": "once", "sign": "not_taken",
           "failure_of": "Finland",
           "answer": [{"do": "stop", "job": "Finland"},
                      {"do": "start", "job": "regroup"},
                      {"do": "set", "what": "camp_home", "to": "Kiruna", "times": 1},
                      {"do": "say", "text": "Norway: Finland not taken ({why})."},
                      {"do": "say", "text": "Norway: we go again later.", "times": 1}]}
REST = {"name": "nothing listed fits", "kind": "once", "sign": None,
        "for": ["Murmansk"], "answer": [{"do": "say", "text": "Norway: {job} failed ({why})."}]}


def finland(act=True):
    io, did, said = Clock(), [], []
    world = {"red": False, "settings": {}}
    signs = {"not_taken": lambda c: "red at 1:23" if world["red"] else None}
    settings = {"camp_home": lambda v: world["settings"].__setitem__("camp_home", v)}
    answers = J.Answers(table(FINLAND, catch_all=REST), signs,
                        {"Finland", "regroup", "Murmansk", "marines"}, settings, say=said.append)
    assert answers.problems == []
    jobs = J.Jobs(io, [J.Job("Finland", stepper(io, did, "attack")),
                       J.Job("regroup", stepper(io, did, "regroup"), on=False, once=True),
                       J.Job("Murmansk", stepper(io, did, "port"),
                             failed=lambda c: "the Starport would not land" if world.get("port") else None),
                       J.Job("marines", stepper(io, did, "marines"))],
                  answers=answers, act=act)
    return io, did, said, world, jobs


def test_a_once_situation_is_answered_once_an_attempt_and_times_are_kept():
    io, did, said, world, jobs = finland()
    jobs.one_pass(ctx())
    world["red"] = True
    jobs.one_pass(ctx())
    f, r = jobs.by_name["Finland"], jobs.by_name["regroup"]
    assert f.state == J.FAILED and f.why == "stopped: Finland not taken"
    assert r.state == J.DONE                # started, given its turn, once
    assert world["settings"] == {"camp_home": "Kiruna"}
    assert said == ["Norway: Finland not taken (red at 1:23).", "Norway: we go again later."]
    jobs.one_pass(ctx())
    assert len(said) == 2                   # once an attempt
    # another go at Finland (an answer may give one): the situation may
    # answer again, and the answers given "times": 1 are not given again
    jobs.start(f, "the next reinforcements")
    assert f.attempt == 2 and f.state == J.WAITING
    assert "jobs: Finland: failed -> waiting (again: the next reinforcements)" in io.lines
    jobs.one_pass(ctx())
    assert said[2:] == ["Norway: Finland not taken (red at 1:23)."]
    assert r.attempt == 2 and r.state == J.DONE     # regroup started again
    # the catch-all never answers a job with a situation of its own, nor
    # one an answer stopped
    assert not any("failed (" in s for s in said)


def test_the_catch_all_answers_only_the_jobs_it_lists():
    io, did, said, world, jobs = finland()
    world["port"] = True
    jobs.one_pass(ctx())
    assert said == ["Norway: Murmansk failed (the Starport would not land)."]
    assert "jobs: situation 'nothing listed fits': Murmansk: the Starport would not land" in io.lines
    # a failure no answer covers ends nothing: written in the log, and the
    # job goes on as the script has it
    jobs.by_name["marines"].failed_fn = lambda c: "no Barracks"
    n = [x for _, x in did].count("marines")
    jobs.one_pass(ctx())
    jobs.one_pass(ctx())
    assert jobs.by_name["marines"].state == J.RUNNING and len(said) == 1
    assert [x for _, x in did].count("marines") == n + 2
    assert sum("jobs: marines: failed by its own test (no Barracks); it goes on as the "
               "script has it" in l for l in io.lines) == 1
    assert "marines failed, going on" in jobs.facts()


def test_a_failure_its_own_situation_names_is_not_the_catch_all_s():
    """Finland failing by its own test while its situation stands is
    answered by that row alone; failing for another reason (the sign not
    showing), by the catch-all if it lists the job."""
    io, did, said, world, jobs = finland()
    jobs.answers.situations[-1]["for"].append("Finland")
    world["red"] = True
    jobs.by_name["Finland"].failed_fn = lambda c: "red at 1:23" if world["red"] else None
    jobs.one_pass(ctx())
    assert said[0] == "Norway: Finland not taken (red at 1:23)." and \
        not any("Finland failed" in s for s in said)
    io2, did2, said2, world2, jobs2 = finland()
    jobs2.answers.situations[-1]["for"].append("Finland")
    jobs2.by_name["Finland"].failed_fn = lambda c: "the army is gone"
    jobs2.one_pass(ctx())
    assert said2 == ["Norway: Finland failed (the army is gone)."]


def test_written_down_only_the_situations_are_said_and_nothing_is_done():
    """Not acting: the situations and the jobs' own failures are written
    in the log, and every job goes on as the script has it (a failure,
    too, ends nothing: the Finland attack and the Murmansk landing go
    on)."""
    io, did, said, world, jobs = finland(act=False)
    jobs.by_name["Finland"].failed_fn = lambda c: "red at 1:23" if world["red"] else None
    world["red"] = True
    world["port"] = True
    for _ in range(2):
        jobs.one_pass(ctx())
    assert "jobs: situation 'Finland not taken': red at 1:23 (written down, not acted on)" in io.lines
    assert sum("situation 'Finland not taken'" in l for l in io.lines) == 1
    assert jobs.by_name["Finland"].state == J.RUNNING       # still attacking
    assert jobs.by_name["Murmansk"].state == J.RUNNING
    assert "jobs: situation 'nothing listed fits': Murmansk: the Starport would not land " \
        "(written down, not acted on)" in io.lines
    assert jobs.by_name["regroup"].on is False and said == [] and world["settings"] == {}
    assert [n for _, n in did].count("attack") == 2 and [n for _, n in did].count("port") == 2


def test_a_situation_not_yet_trusted_is_only_written_down():
    """A row with "act": false (its answer not yet trusted in play) is
    said when it comes and nothing follows; the others act."""
    world = {"enemy": True, "at": 0.9}
    io, did, said, jobs = defended(world)
    jobs.answers.situations[0]["act"] = False
    jobs.one_pass(ctx())
    assert [n for _, n in did] == ["ship 0", "ship 1", "ship 2", "marines"]
    assert jobs.cuts == 0 and said == []
    assert "jobs: situation 'home attacked' (a proposed answer): Oslo (written down, not acted on)" \
        in io.lines
    assert J.Answers(table(dict(ATTACKED, act="maybe")), {"attacked": lambda c: None},
                     {"loading", "defend"}).problems


def test_written_down_only_nothing_is_raised_held_or_cut():
    world = {"enemy": True}
    io, did, said, jobs = defended(world)
    jobs.act = False
    jobs.one_pass(ctx())
    assert [n for _, n in did] == ["ship 0", "ship 1", "ship 2", "marines"]
    assert jobs.cuts == 0 and said == []
    assert "jobs: situation 'home attacked' (a proposed answer): Oslo (written down, not acted on)" \
        in io.lines


def test_the_facts_for_the_board_name_what_is_not_as_the_script_has_it():
    io, did, said, world, jobs = finland()
    assert jobs.facts() == ""
    world["red"] = True
    jobs.one_pass(ctx())
    assert jobs.facts() == "Finland failed; regroup done"
    world2 = {"enemy": True}
    io2, did2, said2, jobs2 = defended(world2)
    io2.t = 3.0
    jobs2.one_pass(ctx())
    io2.t = 13.0
    assert jobs2.facts() == "defend running; 'home attacked' (for 10 s)"


def test_two_jobs_of_one_name_are_refused():
    with pytest.raises(ValueError):
        J.Jobs(Clock(), [J.Job("a", lambda c: None), J.Job("a", lambda c: None)])
