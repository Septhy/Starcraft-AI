"""Russia's script as jobs under the chooser (docs/adaptive-plan.md,
step 8, stage 8.2).

A pure move: every job's turn is the step of bot/trial.py's script as
it was, in the script's order, and nothing in the play changes (the
pins of tests/test_russia_pins.py are the same, event for event). No
job has a test of its own yet for done or failed, and there is no table
of answers: those are stage 8.3. The hit, the flights and, inside the
hit, the dogfight still run whole.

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

from bot import jobs as job_rules
from bot import team as team_rules
from bot import trial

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


def _first_hit(c):
    io, st = c.io, c.st
    c.result["hit_at"] = round(io.now() - c.t0)
    target = st.chosen_target or st.opening_target or trial.TARGETS[0]
    if st.opening_target and not st.chosen_target:
        io.log(f"first target {target} (the general's choice)")
    st.hit_wanted = False
    c.result["hits"].append(trial.hit(io, c.watch, c.mapdata, st, target,
                                      sweeps=trial.FIRST_HIT_SWEEPS))
    st.sent_at.append(target)
    io.log(f"  first hit sent by {since(c)}; {st.boxes} boxes, "
           f"{st.empty} empty")
    st.part = FIRST_FLIGHTS


def _first_flights(c):
    trial.flights_after(c.io, c.mapdata, c.st, 1, c.watch)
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
    c.target = st.chosen_target or trial.choose_target(io, c.watch, st,
                                                       c.mapdata, st.battle)
    trial.close_battle(st, c.mapdata)
    st.hit_wanted = False
    c.result["hits"].append(trial.hit(io, c.watch, c.mapdata, st, c.target,
                                      use_keys=False))
    st.sent_at.append(c.target)
    st.part = FLIGHTS


def _flights(c):
    trial.flights_after(c.io, c.mapdata, c.st, len(c.result["hits"]), c.watch)
    trial.flights_after(c.io, c.mapdata, c.st, c.target, c.watch)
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


def russia_jobs(io, st):
    """Russia's jobs in the script's order: the opening's eight steps
    (each once, whole), then, pass after pass, the first massing's steps,
    the first hit, and the massing's steps with the hit that follows
    them. Each is due by the part the game is in."""
    J = job_rules.Job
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
    loop = [J(name, step, applies=first_massing, whole=name in WHOLE_STEPS)
            for name, step in trial.FIRST_MASS_STEPS]
    loop += [
        J("first mass: ends", _first_mass_ends, whole=True,
          applies=lambda c: c.st.part == FIRST_MASS and c.st.first_mass.left is not None),
        J("first hit", _first_hit, applies=in_part(FIRST_HIT), whole=True),
        J("first flights", _first_flights, applies=in_part(FIRST_FLIGHTS), whole=True),
        J("the massing begins", _mass_begins, applies=in_part(MASS_BEGINS), whole=True),
    ]
    loop += [J(name, step, applies=massing, whole=name in WHOLE_STEPS)
             for name, step in trial.MASS_STEPS]
    loop += [
        J("the massing ends", _mass_ends, whole=True,
          applies=lambda c: c.st.part == MASS and c.st.massing.left is not None),
        J("hit", _hit, applies=in_part(HIT), whole=True),
        J("flights", _flights, applies=in_part(FLIGHTS), whole=True),
        J("tax with the hit", _hit_tax, applies=in_part(HIT_TAX), whole=True),
        J("last looks", _last_looks, applies=in_part(LAST_LOOKS), whole=True),
    ]
    return job_rules.Jobs(io, loop, prologue=prologue)


def play(c):
    """The whole script, from the opening's chat to the last looks.
    `c`: trial.script_ctx's, with the game's own io (`raw`), the result
    being filled in and `announce`."""
    st = c.st
    st.part = OPENING
    st.jobs = russia_jobs(c.io, st)
    st.jobs.begin(c)
    while st.part != OVER:
        turns = sum(j.turns for j in st.jobs.all)
        st.jobs.one_pass(c)
        if sum(j.turns for j in st.jobs.all) == turns:
            # (a part with no job due would turn here for ever)
            raise RuntimeError(f"no job of Russia's is due in the part {st.part!r}")
