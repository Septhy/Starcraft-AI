"""Russia's script as jobs under the chooser (docs/adaptive-plan.md,
step 8, stage 8.2).

A pure move: every job's turn is the step of bot/trial.py's script as
it was, in the script's order, and nothing in the play changes (the
pins of tests/test_russia_pins.py are the same, event for event). The
hit, the flights and, inside the hit, the dogfight still run whole.

Stage 8.3: the jobs that can tell have a test of their own for done or
failed, and the table of answers (data/answers_russia.json) is read
with the signs below. Every row of it is written down only: when its
sign comes the log says so, and nothing in the play changes. The tests
and the signs read the script's state and the board, never the screen.

The script has parts, one after another, where Norway's opening was one
loop: the opening's eight steps once (the prologue), the first massing,
the first hit, then massing and hit by turns until the time is up. The
part the game is in (`st.part`) says which jobs are due; a job that ends
a part names the next. A pass of the chooser is a pass of the massing
loop that is going on; the jobs between two massings (the hit, the
flights) come in the pass in which the gate said go, as they came
straight after the loop.

The steps stay in bot/trial.py (the massings' in MASS_STEPS and
FIRST_MASS_STEPS, their own state in Massing and FirstMass); here are
only their names as jobs, their order and the parts.
"""
import random

from bot import board as situation
from bot import jobs as job_rules
from bot import schedule
from bot import team as team_rules
from bot import trial
from eyes import live

# the parts of the script, in the order they come
(OPENING, FIRST_MASS, FIRST_HIT, FIRST_FLIGHTS, MASS_BEGINS, MASS, HIT,
 FLIGHTS, HIT_TAX, LAST_LOOKS, OVER) = (
    "opening", "first mass", "first hit", "first flights", "mass begins",
    "mass", "hit", "flights", "tax with the hit", "last looks", "over")


def since(c):
    return f"{c.io.now() - c.t0:.0f} s"


# ------------------------------------------------------------ the opening
def _chat(c):
    trial.opening(c.raw, c.st)          # name, and allied chat, first


def _upgrades(c):
    # infantry weapons and armor in the first seconds, as the best
    # players do in every replay (the next level follows by itself)
    c.st.upgrade_wanted = {name for name, _ in trial.UPGRADES}
    trial.upgrade_step(c.io, c.mapdata, c.st)


def _gun(c):
    trial.key_moscow_ha(c.io, c.st)     # then at once the gun on 9, 0, 8


def _general(c):
    trial.consult(c.io, c.watch, c.mapdata, c.st)   # the general's say on the opening


def _fleet(c):
    trial.build_fleet(c.io, c.mapdata, c.st)        # before anything moves


def _scout(c):
    trial.send_scout(c.io, c.mapdata, c.st)


def _marines(c):
    c.result["trained"] = trial.train_everywhere(c.io, c.mapdata, c.st,
                                                 check_supply=False)
    c.io.log(f"  ({since(c)} since start)")


def _first_orders(c):
    io, st = c.io, c.st
    rush = random.random() < trial.RUSH_ODDS
    target = None
    if rush:
        # the first-minute variant of the first hit (the owner: about
        # 2 games in 15): no massing first, the starting army goes
        # straight in and the allies are told at once
        target = st.opening_target or trial.TARGETS[0]
        io.log(f"first hit: the first-minute variant, at {target} "
               f"(about 2 games in 15)")
        c.announce(f"gone {team_rules.front_of(target)}")
    c.result["gathered"] = trial.first_orders(io, c.watch, c.mapdata, st, c.t0,
                                              rush=target if rush else None)
    io.log(f"  ({since(c)} since start)")
    if rush:
        st.part = FIRST_HIT
    else:
        trial.first_mass_begin(c, trial.WAVE_EARLIEST, trial.WAVE_LATEST)
        st.part = FIRST_MASS


# ------------------------------------------------------------ the first hit
def _first_mass_ends(c):
    trial.first_mass_end(c)
    c.st.part = FIRST_HIT


def _turn(c, held, begin, by=None):
    """One turn of work that runs in turns (trial.in_turns): its steps
    are held on the state under `held` between two turns, with the name
    of the job that holds them (`by`, else the job whose turn it is);
    `begin()` gives the steps of a new one. Steps resumed after another
    job has had a turn are told so, and look again (trial.one_turn).
    Returns (True, what the work returns) at its end, else (False,
    None)."""
    st = c.st
    cut = False
    if getattr(st, held) is None:
        setattr(st, held, begin())
        st.held_by[held] = by or st.last_turn
    else:
        cut = st.turn_before is not None and st.turn_before != st.last_turn
    done, out = trial.one_turn(getattr(st, held), cut=cut)
    if done:
        setattr(st, held, None)
        st.held_by.pop(held, None)
    return done, out


HELD = ("hitting", "flying", "stepping")    # where the state holds steps


def let_go(st, held=None):
    """Steps given up half way are closed (all that are held, or those
    under `held`): a step stops where it stands, and what it holds open
    it lets go (the dogfight its listening). Nothing is held after."""
    for name in ((held,) if held else HELD):
        steps = getattr(st, name, None)
        if steps is not None:
            steps.close()
            setattr(st, name, None)
        st.held_by.pop(name, None)


def close_ended(c):
    """A job that has ended (an answer stopped it) with its steps half
    way gives them up: looked at once a pass, and before a massing's
    step waits for another's."""
    st, jobs = c.st, c.st.jobs
    for held, name in sorted(st.held_by.items()):
        job = jobs.by_name.get(name) if jobs is not None else None
        if job is not None and job.ended():
            jobs.say(f"{name}: ended with its steps half way: they are given up")
            let_go(st, held)


def _hit_turn(c, begin):
    """One turn of the hit being sent (trial.hit's steps: a view or a box
    of it, a look of its dogfight). Returns (True, its orders) at the
    hit's end."""
    return _turn(c, "hitting", begin)


def _first_hit(c):
    io, st = c.io, c.st

    def begin():
        c.result["hit_at"] = round(io.now() - c.t0)
        c.target = st.chosen_target or st.opening_target or trial.TARGETS[0]
        if st.opening_target and not st.chosen_target:
            io.log(f"first target {c.target} (the general's choice)")
        st.hit_wanted = False
        return trial.in_turns(trial.hit, io, c.watch, c.mapdata, st, c.target,
                              sweeps=trial.FIRST_HIT_SWEEPS)
    done, orders = _hit_turn(c, begin)
    if not done:
        return
    target = c.target
    c.result["hits"].append(orders)
    st.sent_at.append(target)
    io.log(f"  first hit sent by {since(c)}; {st.boxes} boxes, "
           f"{st.empty} empty")
    st.part = FIRST_FLIGHTS


def _first_flights(c):
    done, _ = _turn(c, "flying", lambda: trial.in_turns(
        trial.flights_after, c.io, c.mapdata, c.st, 1, c.watch))
    if done:
        c.st.part = MASS_BEGINS


# ------------------------------------------------------------ mass and hit
def _mass_begins(c):
    if c.io.now() - c.t0 < trial.TRIAL_SECONDS:
        trial.massing_begin(c, c.st.battle)
        c.st.part = MASS
    else:
        c.st.part = LAST_LOOKS


def _mass_ends(c):
    io, st = c.io, c.st
    massed, went = trial.massing_end(c)
    if st.over or not went:
        if not went and not st.over:
            io.log(f"about {massed} men, not sent: time is up")
        st.part = LAST_LOOKS
    else:
        st.part = HIT


def _hit(c):
    io, st = c.io, c.st

    def begin():
        c.target = st.chosen_target or trial.choose_target(io, c.watch, st,
                                                           c.mapdata, st.battle)
        trial.close_battle(st, c.mapdata)
        st.hit_wanted = False
        return trial.in_turns(trial.hit, io, c.watch, c.mapdata, st, c.target,
                              use_keys=False)
    done, orders = _hit_turn(c, begin)
    if not done:
        return
    c.result["hits"].append(orders)
    st.sent_at.append(c.target)
    st.part = FLIGHTS


def _flights_steps(c):
    """The buildings whose turn comes with this hit's number, then those
    for its target."""
    yield from trial.in_turns(trial.flights_after, c.io, c.mapdata, c.st,
                              len(c.result["hits"]), c.watch)
    yield from trial.in_turns(trial.flights_after, c.io, c.mapdata, c.st,
                              c.target, c.watch)


def _flights(c):
    done, _ = _turn(c, "flying", lambda: _flights_steps(c))
    if done:
        c.st.part = HIT_TAX


def _hit_tax(c):
    io, st = c.io, c.st
    trial.tax_with_hit(io, c.watch, c.mapdata, st, c.target,
                       io.shot("watch", keep=False))
    game = st.clock.time() if st.clock else io.now() - c.t0
    io.log(f"  ({since(c)} since start; round countdown about "
           f"{trial.round_timer(game)}, tax in about "
           f"{trial.until_tax(game):.0f} s)")
    st.part = MASS_BEGINS


def _last_looks(c):
    for name in ("Berlin 1000", "Warsaw 200", "Romania 300", "Factory 7"):
        w = trial.place(c.mapdata, name)
        trial.look_at(c.io, w["x"], w["y"], wait=0.5)
        c.io.shot("at-" + name.split()[0])
    c.st.part = OVER


# ------------------------------------------------------------ done and failed
# What a job's own test says, from the script's state: words when it is
# done or has failed, else None. A done test stops its job, so only the
# upgrades have one (their step does nothing more once both are at 3);
# a failed test is written in the log and the job goes on as the script
# has it (the table is written down only).
def _result(c):
    return getattr(c, "result", None) or {}


def _chat_failed(c):
    if not c.st.allied_chat:
        return "the Messaging window was not set to allies"


def _gun_failed(c):
    if not c.st.ha_keys:
        return "the Heavy Artillery at Moscow is on no key"


def _fleet_failed(c):
    if not sum(e["scouts"] for e in c.st.fleet):
        return "no Scout is on a fleet key"


def _first_marines_failed(c):
    n, of = _result(c).get("trained"), len(trial.barracks_of(c.mapdata))
    if n is not None and 2 * n < of:
        return f"marines started at {n} of {of} barracks"


def _first_orders_failed(c):
    if _result(c).get("gathered") == 0:
        return "no group of the starting army was ordered"


def _upgrades_done(c):
    if c.st.upgrades_done:
        return "all upgrades completed"


def _upgrades_failed(c):
    out = [name for name, _ in trial.UPGRADES
           if c.st.upgrade_fails.get(name, 0) >= trial.UPGRADE_FAILS]
    if out:
        return (f"infantry {' and '.join(out)} given up after "
                f"{trial.UPGRADE_FAILS} tries")


def _idle_failed(c):
    now = c.io.now()
    stuck = [k for k, at in c.st.idle_stuck.items() if now - at <= trial.STUCK_FORGET]
    if stuck:
        return (f"{len(stuck)} bodies of men have not moved after "
                f"{trial.STUCK_AFTER} orders")


def _air_failed(c):
    a = c.st.air
    if a is not None and a.counts and a.counts[-1][1] == 0:
        most = max(n for _, n in a.counts)
        if most:
            return f"no Scout left on the fleet keys (there were {most})"


def _fight_failed(c):
    st = c.st
    if st.lost_hits and st.lost_hits[-1][0] == len(st.sent_at):
        n, target = st.lost_hits[-1]
        return f"hit {n} at {target} judged lost"


def _tax_failed(c):
    st = c.st
    words = scv_not_started(c)
    if words:
        return words
    stuck = sorted(name for name, tries in st.land_tried.items()
                   if tries >= trial.LAND_TRIES and not st.landed.get(name))
    if stuck:
        return (f"the building for {' and '.join(stuck)} has not landed after "
                f"{trial.LAND_TRIES} tries")


def _general_failed(c):
    if c.general is not None and c.general.dead():
        return "the general cannot answer any more"


def _first_hit_failed(c):
    hits = _result(c).get("hits")
    if hits and not hits[0]:
        return "hit 1: no group was sent"


def _hit_failed(c):
    hits = _result(c).get("hits")
    if hits and len(hits) > 1 and not hits[-1]:
        return f"hit {len(hits)}: no group was sent"


# the jobs' own tests, by name: (done, failed)
TESTS = {
    "opening chat": (None, _chat_failed),
    "the gun's keys": (None, _gun_failed),
    "fleet keys": (None, _fleet_failed),
    "first marines": (None, _first_marines_failed),
    "first orders": (None, _first_orders_failed),
    "first hit": (None, _first_hit_failed),
    "air upkeep": (None, _air_failed),
    "idle groups": (None, _idle_failed),
    "fight": (None, _fight_failed),
    "tax": (None, _tax_failed),
    "upgrades": (_upgrades_done, _upgrades_failed),
    "the general": (None, _general_failed),
    "hit": (None, _hit_failed),
}


# ------------------------------------------------------------ the signs
# The signs of the table of answers (data/answers_russia.json): words
# when the situation stands, else None. Every number here is a proposal
# until the owner confirms it.
FIGHTERS_MANY = 8              # his fighters at one place: they gather there
FIGHTERS_FRESH = 30.0          # seconds a sighting of them counts
FIGHTERS_STAY = 60.0           # seconds after the map gave them that it counts
FIGHTER_NAMES = ("Fighter", "Messerschmitt", "Spitfire")    # in the map's schedule
SCV_TRIES = 3                  # tries at the tax's SCV that started none


def alarm(name):
    """A situation the board names already (trial.board_situations): it
    stands while the board believes it (two looks in a row)."""
    def sign(c):
        b = c.st.board
        fact = b.alarms.get(name) if b is not None else None
        return (fact.value or None) if fact is not None else None
    return sign


def forward(c, x, y):
    """Whether a point of the map is forward of the massing place, as the
    script itself tells forward from home (trial.forward_units: not at
    home, not at the mass, not the Middle East)."""
    known = c.__dict__.setdefault("_forward", {})
    key = (x, y, trial.MASS)
    if key not in known:
        known[key] = bool(trial.forward_units({live.to_drawn(x, y)}, c.mapdata))
    return known[key]


def forward_place(c, name):
    p = next((p for p in c.mapdata["places"] if p["name"] == name), None)
    return p is not None and forward(c, p["x"], p["y"])


def hit_lost_early(c):
    """The board has our men falling fast at a place forward of the mass
    while a hit is out, and the hit's own verdict does not say "losing"
    yet (trial 48: the board named hit 1's losses 82 s before the play
    gave it up)."""
    st, b = c.st, c.st.board
    battle = st.battle
    if b is None or battle is None or battle.retreated or battle.arrived:
        return None
    where = [name for name, fact in sorted(b.losing.items())
             if fact.value and forward_place(c, name)]
    if not where:
        return None
    kind = battle.verdict()[0]
    if kind == "losing":
        return None                     # (the play has it: the fight breaks it off)
    return (f"our men by {' and '.join(situation._plain(n) for n in where)} are "
            f"falling fast, {c.io.now() - battle.sent_at:.0f} s after the hit at "
            f"{battle.target} began; the hit's own verdict is still \"{kind}\"")


def _fighters_seen(c, b):
    now = c.io.now()
    for name, (when, reading) in sorted(b.seen.items()):
        if now - when <= FIGHTERS_FRESH and reading.fighters >= FIGHTERS_MANY \
                and forward_place(c, name):
            return f"{reading.fighters} of his fighters in view by {situation._plain(name)}"
    return None


def _fighters_due(c, b):
    plan, clock = b.plan, b.clock
    if plan is None or clock is None:
        return None
    for e in plan.entries:
        if e["rounds"] or e["at"] is None or e["side"] not in trial.HOSTILE:
            continue
        n = sum(k for k, kind in e["units"] if any(f in kind for f in FIGHTER_NAMES))
        if n < FIGHTERS_MANY:
            continue
        due = schedule.clock_of(e["at"])
        if not -FIGHTERS_STAY <= due - clock <= schedule.AHEAD or \
                not forward(c, *e["xy"]) or plan.judge(b, e)[0] is False:
            continue
        return f"the map gives {plan.words(b, e)} at {schedule.mmss(due)}"
    return None


def fighters_gather(c):
    """With a hit out: the board has seen many of his fighters at a place
    forward of the mass, or the map's schedule gives him many there now
    (trial 48: 11 seen by Munich, and most of the fleet lost there)."""
    st, b = c.st, c.st.board
    battle = st.battle
    if b is None or battle is None or battle.retreated:
        return None
    return _fighters_seen(c, b) or _fighters_due(c, b)


def scv_not_started(c):
    """The tries at an SCV for the tax that started none, one after
    another (the command centre not found, or no SCV begun)."""
    fails = c.st.scv_fails
    if len(fails) >= SCV_TRIES:
        return (f"{len(fails)} tries at an SCV for the tax have started none "
                f"(the last for {fails[-1][1]})")
    return None


SIGNS = {
    "two_hits_lost": alarm("two hits lost in a row at one front"),
    "enemy_at_mass": alarm("the enemy at the massing place"),
    "no_money": alarm("no money"),
    "fleet_few": alarm("the fleet is down to a few"),
    "hit_lost_early": hit_lost_early,
    "fighters_gather": fighters_gather,
    "scv_not_started": scv_not_started,
}
ANSWERS = "answers_russia.json"       # the table of answers, in data/


def in_part(part):
    return lambda c: c.st.part == part


def first_massing(c):
    """The first massing is going on, and no step has ended it."""
    return c.st.part == FIRST_MASS and c.st.first_mass.left is None


def massing(c):
    """A massing is going on, and no step of this pass has ended it."""
    return c.st.part == MASS and c.st.massing.left is None


# the steps of a massing's pass that run whole (a round of the barracks;
# the pass's pause): a turn of theirs over the plan's 1.5 s is no news
WHOLE_STEPS = ("marines", "pause", "first mass: marines")


def step_turn(name, step):
    """The turn of a massing's step. A step that only runs whole is its
    own turn. One written as steps (trial.stepped: a body fetched, a
    group sent on, a building of the tax a turn) has them held on the
    state under the job's name from its first turn to its last."""
    if getattr(step, "steps", None) is None:
        return step

    def turn(c):
        _turn(c, "stepping", lambda: step.steps(c), by=name)
    return turn


def in_order(name, due):
    """A massing's step is due as `due` says, but while another step of
    the pass has its steps held it waits: the pass goes on from where it
    stood, in the script's order, however many turns a step takes."""
    def applies(c):
        if c.st.held_by.get("stepping") not in (None, name):
            close_ended(c)              # (not for a step whose job has ended)
        return due(c) and c.st.held_by.get("stepping") in (None, name)
    return applies


# ------------------------------------------------------------ the air's turns, said only
# The air is to be a job of its own that says itself when it is next due
# and takes its turn at the next cut point (docs/adaptive-plan.md, "How
# the air gets its turns"). Until the owner has said how much the ground
# may be slowed for it, nothing of that is done: here it is only reckoned
# when the air would have taken a turn, and said in the log. A turn's end
# is where another job could be given the hands: a cut point of steps
# held, or a job's end. Both rates are proposals.
AIR_NEAR_EVERY = 2.5           # seconds between the air's turns with his units
                               # near the fleet (proposed: 2 to 3); with nothing
                               # near, trial.AIR_FOLLOW_EVERY
AIR_NEAR_FRESH = 15.0          # seconds a sighting of him by the fleet counts
AIR_OUT = ("with the army", "with the hit", "fighting", "travelling")
AIR_DUE_SAID = 10.0            # seconds between two "air: due" lines at least
HIT_JOBS = ("first hit", "hit")     # while a hit is sent: no air turns yet (8.7)


class AirDue:
    """When the air would have taken a turn, had it had its own (the
    chooser's note; nothing is done with it)."""

    def __init__(self):
        self.last = -1e9               # the turn it would last have had
        self.said, self.unsaid = -1e9, 0
        self.order_said = None         # the fleet's last order when that was said
        self.turns = {}                # job -> [turns with nothing near, with him near]
        self.waits = []                # seconds since the fleet's last order, at each

    def summary(self):
        far = sum(n for n, _ in self.turns.values())
        near = sum(n for _, n in self.turns.values())
        if not far + near:
            return "air: never due at a cut point (the fleet was not out)"
        waits = sorted(self.waits)
        by = ", ".join(f"{name} {n + k}" for name, (n, k) in
                       sorted(self.turns.items(), key=lambda kv: -sum(kv[1])))
        return (f"air: due {far + near} times at a cut point ({far} with nothing "
                f"near, {near} with his units near); the fleet had then waited "
                f"{waits[len(waits) // 2]:.0f} s for an order in the middle, "
                f"{waits[-1]:.0f} s at the longest; at a cut point of: {by}")


def air_near(c):
    """Words if his units are near the fleet, by what the script and the
    board know already (no look is taken): the fleet is fighting, or the
    board has lately seen him at the place where the fleet is."""
    st, now = c.st, c.io.now()
    a, b = st.air, st.board
    if a.state == "fighting":
        return "the fleet is fighting"
    spot = a.seen[0] if a.seen and now - a.seen[1] <= AIR_NEAR_FRESH else a.target
    if b is None or not spot or isinstance(spot, str):
        return None
    place = b.regions.at(*live.to_drawn(*spot)) or "open country"
    when, reading = b.seen.get(place, (None, None))
    if when is not None and now - when <= AIR_NEAR_FRESH and (
            reading.ships or reading.fighters or reading.tanks or reading.men):
        return f"his units seen by {situation._plain(place)}"
    return None


def air_due(c, name):
    """At the end of a turn of the job `name`: whether the air would
    have taken a turn here, by the two rates. Said in the log, not more
    often than every AIR_DUE_SAID seconds unless the fleet has had an
    order since. Returns the line's words when it is due, else None."""
    st = c.st
    jobs, a = st.jobs, getattr(st, "air", None)
    due = getattr(jobs, "air_due", None)
    if due is None or a is None or not st.air_keys or st.fleet_task is not None \
            or a.state not in AIR_OUT:
        return None
    now = c.io.now()
    order = max(a.times[-1] if a.times else -1e9, a.since)
    near = air_near(c)
    every = AIR_NEAR_EVERY if near else trial.AIR_FOLLOW_EVERY
    if now - max(order, due.last) < every:
        return None
    due.last = now
    count = due.turns.setdefault(name, [0, 0])
    count[1 if near else 0] += 1
    due.waits.append(now - order)
    words = (f"air: due, {now - order:.0f} s since its last order "
             f"({near or 'nothing near'}; at a cut point of {name}"
             + ("; a hit is being sent" if name in HIT_JOBS else "") + ")")
    if now - due.said >= AIR_DUE_SAID or order != due.order_said:
        if due.unsaid:
            words += f"; due {due.unsaid} more times since this was last said"
        due.said, due.unsaid, due.order_said = now, 0, order
        jobs.say(words)
    else:
        due.unsaid += 1
    return words


def taking(name, turn):
    """A job's turn, with who has the hands written down: steps resumed
    after another job's turn are told so (`_turn`). At its end, whether
    the air would have taken a turn there (said only)."""
    def taken(c):
        st = c.st
        st.turn_before, st.last_turn = st.last_turn, name
        out = turn(c)
        air_due(c, name)
        return out
    return taken


def job(name, turn, **kw):
    """One of Russia's jobs: its turn, and its own tests by its name."""
    done, failed = TESTS.get(name, (None, None))
    return job_rules.Job(name, taking(name, turn), done=done, failed=failed, **kw)


def russia_jobs(io, st):
    """Russia's jobs in the script's order: the opening's eight steps
    (each once, whole), then, pass after pass, the first massing's steps,
    the first hit, and the massing's steps with the hit that follows
    them. Each is due by the part the game is in. With the game's io,
    the table of answers is read (every row of it written down only)."""
    J = job
    prologue = [
        J("opening chat", _chat, once=True, whole=True),
        J("first upgrades", _upgrades, once=True, whole=True),
        J("the gun's keys", _gun, once=True, whole=True),
        J("the general's opening", _general, once=True, whole=True),
        J("fleet keys", _fleet, once=True, whole=True),
        J("scout", _scout, once=True, whole=True),
        J("first marines", _marines, once=True, whole=True),
        J("first orders", _first_orders, once=True, whole=True),
    ]
    loop = [J(name, step_turn(name, step), applies=in_order(name, first_massing),
              whole=name in WHOLE_STEPS)
            for name, step in trial.FIRST_MASS_STEPS]
    loop += [
        J("first mass: ends", _first_mass_ends, whole=True,
          applies=lambda c: c.st.part == FIRST_MASS and c.st.first_mass.left is not None),
        J("first hit", _first_hit, applies=in_part(FIRST_HIT)),
        J("first flights", _first_flights, applies=in_part(FIRST_FLIGHTS)),
        J("the massing begins", _mass_begins, applies=in_part(MASS_BEGINS), whole=True),
    ]
    loop += [J(name, step_turn(name, step), applies=in_order(name, massing),
               whole=name in WHOLE_STEPS)
             for name, step in trial.MASS_STEPS]
    loop += [
        J("the massing ends", _mass_ends, whole=True,
          applies=lambda c: c.st.part == MASS and c.st.massing.left is not None),
        J("hit", _hit, applies=in_part(HIT)),
        J("flights", _flights, applies=in_part(FLIGHTS)),
        J("tax with the hit", _hit_tax, applies=in_part(HIT_TAX), whole=True),
        J("last looks", _last_looks, applies=in_part(LAST_LOOKS), whole=True),
    ]
    names = [j.name for j in prologue + loop]
    answers = None
    if io is not None:
        answers = job_rules.Answers.load(
            live.data_path(ANSWERS), SIGNS, names, {},
            lambda text: trial.say(io, st, text, force=True), log=io.log)
    jobs = job_rules.Jobs(io, loop, prologue=prologue, answers=answers)
    jobs.air_due = AirDue()
    return jobs


def play(c):
    """The whole script, from the opening's chat to the last looks.
    `c`: trial.script_ctx's, with the game's own io (`raw`), the result
    being filled in and `announce`."""
    st = c.st
    st.part = OPENING
    st.jobs = russia_jobs(c.io, st)
    try:
        st.jobs.begin(c)
        while st.part != OVER:
            turns = sum(j.turns for j in st.jobs.all)
            close_ended(c)
            st.jobs.one_pass(c)
            if sum(j.turns for j in st.jobs.all) == turns:
                # (a part with no job due would turn here for ever)
                raise RuntimeError(f"no job of Russia's is due in the part {st.part!r}")
        st.jobs.say(st.jobs.air_due.summary())
    finally:
        let_go(st)                      # (nothing is left held, however it ends)
