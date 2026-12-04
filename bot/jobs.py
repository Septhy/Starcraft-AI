"""Jobs and the chooser (phases 2 and 3 of docs/adaptive-plan.md):
changing the plan.

The owner, 29 November 2026: both countries follow a script and a
cycle, and when a step fails the bot does nothing useful from then on.
A job is one step of a country's work restated so that it knows when it
applies, when it is done, when it has failed and what follows. The
chooser gives the jobs their turns:

- by default in the country's own order of work, one pass after
  another, each job looked at once a pass at the moment the pass reaches
  it, exactly as the script's loop ran its blocks (a job's urgency is
  CALM unless an answer raises it, so the order is the country's own);
- a job an answer has raised to ALARM (a situation of the country's
  table stands) gets a turn before any calm job, and may cut into a calm
  job's turn at one of that job's cut points (between a box and the
  next, never inside one).

A turn is one call of the country's existing step. Where a step is
longer, it calls `cut(st)` at its natural breaks; that is True only when
a raised job is waiting, so a game where nothing is wrong plays exactly
as before.

The answers are data (the country's table, phase 0 of the plan): for
each situation, the sign that names it and what follows. A table that
does not fit the country's jobs, signs and settings is refused whole,
and the script then plays as it was.

This module knows no country, as bot/reflexes.py: each country lists
its own jobs, names its signs and settings, and gives its table.
"""
import copy
import json

WAITING, RUNNING, DONE, FAILED = "waiting", "running", "done", "failed"
CALM = 0                        # every job's urgency unless an answer raises it
ALARM = 10                      # raised this high, a job cuts into a calm one's turn
TURN = 1.5                      # seconds a turn is meant to take at most (the plan)
LONG_SAID_EVERY = 60.0          # seconds between two lines about one job's long turns
ACTIONS = ("stop", "hold", "raise", "start", "say", "set")
FILLED = ("why", "job")         # the words a "say" may have filled in


class Job:
    """One job of a country.

    `turn(ctx)`: one turn (the country's existing step, unchanged).
    `applies(ctx)`: True when a turn is due now (the script's own test);
    None: every pass.
    `done(ctx)`, `failed(ctx)`: words when it is done / has failed, else
    None; looked at after each of its turns and once a pass. A failure
    ends the job only when an answer that is given covers it (or for a
    once-job that has had its turn); else it is written in the log and
    the job goes on as the script had it.
    `once`: done after its first turn, unless it failed. `whole`: its
    turn is never cut (a step that must run whole, or comes before
    anything can disturb it); such a turn may be longer than TURN and is
    said only in the summary. `on`: False for a job that only an answer
    starts (regroup, go again, defend)."""

    def __init__(self, name, turn, applies=None, done=None, failed=None,
                 once=False, whole=False, on=True):
        self.name, self.turn_fn = name, turn
        self.applies_fn, self.done_fn, self.failed_fn = applies, done, failed
        self.once, self.whole, self.on = once, whole, on
        self.state, self.why, self.since = WAITING, "", None
        self.rank = 0                   # its place in the country's order of work
        self.attempt = 1                # its go (an answer may give it another)
        self.turns, self.longest, self.long_turns = 0, 0.0, 0
        self.long_said = -1e9
        self.noted = None               # the go whose failure was only written down

    def applies(self, ctx):
        return True if self.applies_fn is None else bool(self.applies_fn(ctx))

    def ended(self):
        return self.state in (DONE, FAILED)


class Jobs:
    """A country's jobs and the chooser that gives them their turns.

    `prologue`: jobs run once each, in order, before the first pass (the
    steps before the script's loop). `answers`: an Answers, or None (the
    script as it was). `act`: False to write the situations and the
    jobs' ends in the log without acting on them (the plan's step before
    the answers are trusted)."""

    def __init__(self, io, jobs, prologue=(), answers=None, prefix="jobs", act=True):
        self.io, self.prefix, self.act = io, prefix, act
        self.prologue = list(prologue)
        self.jobs = list(jobs)
        self.all = self.prologue + self.jobs
        for i, j in enumerate(self.all):
            j.rank = i
        self.by_name = {j.name: j for j in self.all}
        if len(self.by_name) != len(self.all):
            raise ValueError("two jobs with one name")
        self.answers = answers
        self.running = None             # the job whose turn it is now
        self.ctx = None                 # the pass's look (picture, watch, ...)
        self.cut_for = None             # the raised job the last cut was for
        self.cut_in = None              # the job whose turn is cut: each later cut
                                        # point of that turn ends it too
        self.cuts = 0
        self.passes = 0

    # ------------------------------------------------------------ the log
    def say(self, text):
        self.io.log(f"{self.prefix}: {text}")

    def _change(self, job, state, why=""):
        if job.state == state:
            return
        self.say(f"{job.name}: {job.state} -> {state}" + (f" ({why})" if why else ""))
        job.state, job.why, job.since = state, why, self.io.now()

    # ------------------------------------------------------------ states
    def stop(self, job, state, why, ctx=None, own=True):
        """A job ends, done or failed. `own`: by its own test (a failure
        no situation names then goes to the table's catch-all); an
        answer that stops a job gives own=False."""
        if job.ended():
            return
        self._change(job, state, why)
        if state == FAILED and own and self.answers is not None:
            self.answers.failed(self, job, why, ctx)

    def start(self, job, why):
        """A job only an answer starts is switched on (it then waits for
        its own test, as any other); one that has ended is given another
        go."""
        if job.ended():
            job.on = True
            job.attempt += 1
            self._change(job, WAITING, f"again: {why}")
        elif not job.on:
            job.on = True
            self.say(f"{job.name}: started ({why})")

    def look_at(self, job, ctx):
        """Done or failed, by the job's own tests. A failure ends the job
        only when an answer that is given covers it (its own situation,
        or the catch-all for it), or for a once-job that has had its turn
        (it would not run again); else it is written in the log once a
        go, and the job goes on as the script had it: a table only
        written down, or none, changes nothing in the play."""
        if job.ended() or not job.on:
            return
        if job.failed_fn is not None:
            words = job.failed_fn(ctx)
            if words:
                if (job.once and job.turns) or (
                        self.answers is not None and self.act and
                        self.answers.covers(self, job, ctx)):
                    self.stop(job, FAILED, words, ctx)
                    return
                if job.noted != job.attempt:
                    job.noted = job.attempt
                    self.say(f"{job.name}: failed by its own test ({words}); "
                             f"it goes on as the script has it")
                    if self.answers is not None:
                        self.answers.failed(self, job, words, ctx)   # (written down)
        if job.done_fn is not None:
            words = job.done_fn(ctx)
            if words:
                self.stop(job, DONE, words, ctx)

    def check(self, ctx):
        """Every job's done and failed, and the situations of the table:
        once a pass and after every turn. Reads state and the board only
        (no key, click or picture)."""
        for job in self.all:
            self.look_at(job, ctx)
        if self.answers is not None:
            self.answers.check(self, ctx)

    # ------------------------------------------------------------ the chooser
    def urgency(self, job, ctx):
        if self.answers is None or not self.act:
            return CALM
        return self.answers.urgency(job, ctx)

    def can_run(self, job, ctx):
        """Not ended, switched on, not held by a standing situation, and
        due by its own test."""
        if job.ended() or not job.on:
            return False
        if self.answers is not None and self.act and self.answers.held(job):
            return False
        return job.applies(ctx)

    def give_turn(self, job, ctx):
        self.running, began = job, self.io.now()
        if job.state == WAITING:
            self._change(job, RUNNING, "its first turn")
        try:
            job.turn_fn(ctx)
        finally:
            self.running = self.cut_in = None
        took = self.io.now() - began
        job.turns += 1
        job.longest = max(job.longest, took)
        if took > TURN:
            job.long_turns += 1
            if not job.whole and self.io.now() - job.long_said >= LONG_SAID_EVERY:
                job.long_said = self.io.now()
                self.say(f"{job.name}: a turn of {took:.1f} s (more than {TURN} s)")
        self.look_at(job, ctx)          # (its own tests first: a once-job may have failed)
        if job.once and not job.ended():
            self.stop(job, DONE, "once", ctx)

    def raised(self, ctx, above=CALM):
        """The raised jobs that can run now, most urgent first."""
        if self.answers is None or not self.act:
            return []
        out = []
        for job in self.jobs:
            u = self.urgency(job, ctx)
            if u >= ALARM and u > above and job is not self.running and self.can_run(job, ctx):
                out.append((-u, job.rank, job))
        return [j for _, _, j in sorted(out, key=lambda t: t[:2])]

    def wants_cut(self):
        """At a cut point of the running job's turn: True if a raised job
        is waiting (the turn then ends there). Never for a whole job. Once
        cut, a turn stays cut: a step after the one cut short (a turn of
        several steps) meets its own cut point and ends there too."""
        job, ctx = self.running, self.ctx
        if job is None or job.whole or ctx is None or self.answers is None or not self.act:
            return False
        if self.cut_in is job:
            return True
        self.answers.check(self, ctx, standing_only=True)   # (the board as it is now)
        waiting = self.raised(ctx, above=self.urgency(job, ctx))
        if not waiting:
            return False
        self.cut_for, self.cut_in = waiting[0], job
        self.cuts += 1
        self.say(f"{job.name}: its turn cut for {waiting[0].name}")
        return True

    def run_raised(self, ctx):
        """Every raised job that can run, most urgent first, a turn each."""
        for job in self.raised(ctx):
            if self.can_run(job, ctx):
                self.give_turn(job, ctx)
                self.check(ctx)
        self.cut_for = None

    def begin(self, ctx):
        """The prologue: the steps before the loop, in order, once each."""
        self.ctx = ctx
        for job in self.prologue:
            if self.can_run(job, ctx):
                self.give_turn(job, ctx)

    def one_pass(self, ctx):
        """One pass: the raised jobs first; then every calm job, in the
        country's order, looked at once when the pass reaches it (the
        raised ones again before each: they may have come up meanwhile)."""
        self.ctx, self.passes = ctx, self.passes + 1
        self.check(ctx)
        acting = self.answers is not None and self.act
        order = sorted(self.jobs, key=lambda j: (-self.urgency(j, ctx), j.rank)) \
            if acting else self.jobs
        for job in order:
            if acting:
                self.run_raised(ctx)
                if self.urgency(job, ctx) >= ALARM:
                    continue            # (given its turns above)
            if self.can_run(job, ctx):
                self.give_turn(job, ctx)
                if self.answers is not None:
                    self.check(ctx)
        if acting:
            self.run_raised(ctx)

    # ------------------------------------------------------------ in words
    def facts(self):
        """What is not as the script has it, for the board's line: jobs
        that failed or that an answer started, and situations standing."""
        out = []
        started = self.answers.started if self.answers is not None else {}
        for job in self.all:
            if job.state == FAILED or job.name in started:
                out.append(f"{job.name} {job.state}")
            elif job.noted == job.attempt and not job.ended():
                out.append(f"{job.name} failed, going on")
        if self.answers is not None:
            out += [f"'{name}' (for {self.io.now() - at:.0f} s)"
                    for name, at in self.answers.standing.items()]
        return "; ".join(out)

    def summary(self):
        longs = [f"{j.name} {j.long_turns} (longest {j.longest:.1f} s)"
                 for j in self.all if j.long_turns]
        ended = [f"{j.name} {j.state}" for j in self.all if j.ended()]
        return (f"{self.prefix}: {self.passes} passes, {self.cuts} turns cut; "
                f"turns over {TURN} s: {', '.join(longs) or 'none'}; "
                f"ended: {', '.join(ended) or 'none'}")


def cut(holder):
    """At a cut point inside a turn (between a box and the next, never
    inside one): True if a raised job is waiting and the turn should end
    here. `holder` is the country's state; its `jobs` is the chooser
    (None when a step is called alone, as in its own tests: never cut)."""
    runner = getattr(holder, "jobs", None)
    return runner is not None and runner.wants_cut()


def fill(text, words):
    """A line of the table with its words filled in ({why}, {job})."""
    for name in FILLED:
        text = text.replace("{" + name + "}", str(words.get(name, "")))
    return text


class Answers:
    """A country's table of answers (data, docs/adaptive-plan.md phase
    0): for each situation, the sign that names it (a test the country
    gives by name) and what follows: stop, hold or raise a job while it
    stands, start a job, say a line to the allies, set one of the
    country's settings.

    `signs`: name -> sign(ctx), words when the situation stands, else
    None. `settings`: name -> a function given the value to set.
    `say`: gives a line to the allies (the country's chat). A situation
    with "act": false is only written down when it comes (an answer not
    yet trusted in play), as every one is when the chooser's own `act`
    is False."""

    def __init__(self, table, signs, job_names, settings=None, say=None):
        self.table = table
        self.signs = signs
        self.settings = settings or {}
        self.say_fn = say
        self.situations = []
        self.standing = {}              # situation name -> since when it stands
        self.answered = set()           # (situation, attempt) already answered
        self.given = {}                 # (situation, answer's place) -> times given
        self.started = {}               # job name -> the situation that started it
        self.holds, self.raises = {}, {}    # job name -> [situation names]
        self.problems = self._validate(set(job_names))
        if not self.problems:           # (a copy: the table given is left as it was)
            self.situations = copy.deepcopy(table["situations"])

    @classmethod
    def load(cls, path, signs, job_names, settings=None, say=None, log=None):
        """The table at `path`, or None (and a line in the log saying
        why) if it cannot be read or does not fit."""
        try:
            with open(path, encoding="utf-8") as f:
                table = json.load(f)
        except (OSError, ValueError) as e:
            if log:
                log(f"jobs: the table of answers ({path}) cannot be read "
                    f"({type(e).__name__}): the script plays as it was")
            return None
        a = cls(table, signs, job_names, settings, say)
        if a.problems:
            if log:
                log(f"jobs: the table of answers ({path}) is not used: "
                    + "; ".join(a.problems[:3]))
            return None
        if log:
            n = len(a.situations)
            p = sum(1 for s in a.situations if s.get("proposed"))
            log(f"jobs: {n} situations in the table of answers, {p} of them "
                f"proposed answers not yet confirmed by the owner")
        return a

    def _validate(self, names):
        if not isinstance(self.table, dict) or self.table.get("format") != 1:
            return ["not format 1"]
        rows = self.table.get("situations")
        if not isinstance(rows, list):
            return ["no list of situations"]
        out, seen, rest = [], set(), 0
        for s in rows:
            if not isinstance(s, dict) or not isinstance(s.get("name"), str):
                out.append("a situation without a name")
                continue
            name = s["name"]
            if name in seen:
                out.append(f"{name}: named twice")
            seen.add(name)
            if s.get("sign") is None:
                rest += 1
                if not all(n in names for n in s.get("for", [])):
                    out.append(f"{name}: no job {[n for n in s.get('for', []) if n not in names]}")
            elif s["sign"] not in self.signs:
                out.append(f"{name}: no sign {s['sign']!r}")
            if s.get("kind") not in ("once", "standing"):
                out.append(f"{name}: kind must be once or standing")
            if s.get("act", True) not in (True, False):
                out.append(f"{name}: act must be true or false")
            if s.get("failure_of") is not None and s["failure_of"] not in names:
                out.append(f"{name}: no job {s['failure_of']!r}")
            answer = s.get("answer", [])
            if not isinstance(answer, list):
                out.append(f"{name}: the answer is not a list")
                continue
            for a in answer:
                do = a.get("do") if isinstance(a, dict) else None
                if do not in ACTIONS:
                    out.append(f"{name}: no action {do!r}")
                    continue
                if do in ("stop", "hold", "raise", "start") and a.get("job") not in names:
                    out.append(f"{name}: no job {a.get('job')!r}")
                if do in ("hold", "raise") and s.get("kind") != "standing":
                    out.append(f"{name}: {do} lasts while a situation stands (kind standing)")
                if do == "set" and a.get("what") not in self.settings:
                    out.append(f"{name}: no setting {a.get('what')!r}")
                if do == "raise" and (not isinstance(a.get("to"), (int, float))
                                      or isinstance(a.get("to"), bool)):
                    out.append(f"{name}: raise needs a number")
                if do == "say" and (not isinstance(a.get("text"), str) or
                                    "{" in fill(a["text"], {}) or "}" in fill(a["text"], {})):
                    out.append(f"{name}: a line to say with words that cannot be filled")
                if "times" in a and (not isinstance(a["times"], int) or a["times"] < 1):
                    out.append(f"{name}: times must be 1 or more")
        if rest > 1:
            out.append("more than one catch-all (a situation without a sign)")
        return out

    # ------------------------------------------------------------ while playing
    def held(self, job):
        return bool(self.holds.get(job.name))

    def urgency(self, job, ctx):
        """CALM, or the highest a standing situation raises it to. The
        sign is read again at once (a cut point between two looks of the
        pass must see the board as it is now)."""
        best = CALM
        for name in self.raises.get(job.name, ()):
            s = next(x for x in self.situations if x["name"] == name)
            if self.signs[s["sign"]](ctx):
                for a in s["answer"]:
                    if a["do"] == "raise" and a["job"] == job.name:
                        best = max(best, a["to"])
        return best

    def covers(self, jobs, job, ctx):
        """Whether an answer that is given covers a job's failure now: the
        situation that names it, if its sign holds; else the catch-all,
        if it lists the job."""
        for s in self.situations:
            if s.get("failure_of") == job.name and s.get("sign") is not None and \
                    ctx is not None and self.signs[s["sign"]](ctx):
                return self.acts(jobs, s)
        rest = next((s for s in self.situations if s.get("sign") is None), None)
        return rest is not None and job.name in rest.get("for", []) and self.acts(jobs, rest)

    def failed(self, jobs, job, why, ctx=None):
        """A job has failed by its own test: unless a situation that names
        its failure ("failure_of") stands now (its own row answers it, by
        its sign), the catch-all answers it (only for the jobs listed in
        its "for")."""
        for s in self.situations:
            if s.get("failure_of") == job.name and s.get("sign") is not None and \
                    ctx is not None and self.signs[s["sign"]](ctx):
                return
        rest = next((s for s in self.situations if s.get("sign") is None), None)
        if rest is None or job.name not in rest.get("for", []):
            return
        key = (rest["name"], job.name, job.attempt)
        if key in self.answered:
            return
        self.answered.add(key)
        self._said(jobs, rest, f"{job.name}: {why}")
        if self.acts(jobs, rest):
            self._act(jobs, rest, {"job": job.name, "why": why})

    def check(self, jobs, ctx, standing_only=False):
        for s in self.situations:
            if s.get("sign") is None or (standing_only and s["kind"] != "standing"):
                continue
            name = s["name"]
            if s["kind"] == "once":
                job = jobs.by_name.get(s.get("failure_of"))
                key = (name, job.attempt if job is not None else 0)
                if key in self.answered:
                    continue
                words = self.signs[s["sign"]](ctx)
                if words:
                    self.answered.add(key)
                    self._said(jobs, s, words)
                    if self.acts(jobs, s):
                        self._act(jobs, s, {"why": words, "job": s.get("failure_of") or ""}, ctx)
                continue
            words = self.signs[s["sign"]](ctx)
            if words and name not in self.standing:
                self.standing[name] = jobs.io.now()
                self._said(jobs, s, words)
                if self.acts(jobs, s):
                    self._act(jobs, s, {"why": words, "job": ""}, ctx)
            elif not words and name in self.standing:
                del self.standing[name]
                jobs.say(f"situation '{name}' over")
                if self.acts(jobs, s):
                    self._undo(jobs, s)

    @staticmethod
    def acts(jobs, s):
        """Whether a situation's answer is given, or only written down."""
        return jobs.act and s.get("act", True) is not False

    def _said(self, jobs, s, words):
        jobs.say(f"situation '{s['name']}'"
                 + (" (a proposed answer)" if s.get("proposed") else "")
                 + f": {words}" + ("" if self.acts(jobs, s) else " (written down, not acted on)"))

    def _act(self, jobs, s, words, ctx=None):
        for k, a in enumerate(s.get("answer", [])):
            n = self.given.get((s["name"], k), 0)
            if "times" in a and n >= a["times"]:
                continue
            self.given[(s["name"], k)] = n + 1
            do, job = a["do"], jobs.by_name.get(a.get("job"))
            if do == "stop":
                jobs.stop(job, FAILED, f"stopped: {s['name']}", ctx, own=False)
            elif do == "hold":
                self.holds.setdefault(job.name, []).append(s["name"])
                jobs.say(f"{job.name}: held while '{s['name']}' stands")
            elif do == "raise":
                self.raises.setdefault(job.name, []).append(s["name"])
                jobs.say(f"{job.name}: raised to {a['to']} while '{s['name']}' stands")
            elif do == "start":
                self.started[job.name] = s["name"]
                jobs.start(job, s["name"])
            elif do == "say" and self.say_fn is not None:
                self.say_fn(fill(a["text"], words))
            elif do == "set":
                self.settings[a["what"]](a.get("to"))

    def _undo(self, jobs, s):
        for a in s.get("answer", []):
            if a["do"] == "hold" and s["name"] in self.holds.get(a["job"], []):
                self.holds[a["job"]].remove(s["name"])
                if not self.holds[a["job"]]:
                    jobs.say(f"{a['job']}: no longer held")
            elif a["do"] == "raise" and s["name"] in self.raises.get(a["job"], []):
                self.raises[a["job"]].remove(s["name"])
            elif a["do"] == "set" and "undo" in a:
                self.settings[a["what"]](a["undo"])
