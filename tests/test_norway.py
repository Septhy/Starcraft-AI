"""Norway v0.01: the opening (bot/norway.py)."""
from bot import jobs as job_rules, norway, trial
from eyes import foes, live
from tests.test_trial import blob
import json
import os
import re
import types

import numpy as np
from PIL import Image
import pytest


class Clock:
    def __init__(self, io):
        self.io = io

    def update(self, picture):
        pass

    def time(self):
        return self.io.t                # game seconds = real seconds here


class Game:
    """Norway's buildings as the opening sees them: picked, lifted (they
    then show Move), put on keys, landed; Russia's Starport at Murmansk
    standing until the marines attack it; red in Finland until the army
    has attacked a few times."""

    def __init__(self, port_blocks=True, red_looks=3):
        self.t = 0.0
        self.keys, self.clicks, self.combos, self.lines = [], [], [], []
        self.selected = None            # a building kind, "units" or None
        self.up, self.down, self.on_key = set(), set(), {}
        self.placing = False
        self.port_blocks = port_blocks
        self.port_attacked = 0
        self.red_looks = red_looks
        self.attacks = 0
        self.attack_at = []             # when each attack-move was given
        self.lost_at = None             # the army lost in Finland from then on
        self.targeting = False          # after U: the game asks for a target

    def army_lost(self):
        return self.lost_at is not None and self.t >= self.lost_at

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s

    def log(self, text):
        self.lines.append(text)

    def shot(self, label, keep=True):
        return label

    def card(self):
        return "blank" if self.targeting else self.selected

    def type_text(self, text):
        self.lines.append(f"typed {text}")

    def combo(self, held, name):
        self.combos.append((held, name))
        if held == "ctrl" and name.isdigit() and self.selected:
            self.on_key[name] = self.selected

    def key(self, name):
        self.keys.append(name)
        self.t += 0.05
        if name in self.on_key and not (self.on_key[name] == "units" and self.army_lost()):
            self.selected = self.on_key[name]   # (the game: a key that holds
                                                # nothing leaves the selection)
        if name == "esc":
            self.placing = False
            self.targeting = False
        if name == "u" and self.selected == "units":
            self.targeting = True

    def click_with(self, held, x, y, button="left"):
        self.clicks.append((x, y, held))

    def drag(self, *box):
        self.selected = "units"

    def click(self, x, y, button="left"):
        self.clicks.append((x, y, button))
        self.t += 0.05
        if self.targeting:
            self.targeting = False      # the target is given
            return
        if (x, y) == trial.LIFT_BUTTON and self.selected in self.up:
            self.placing = True         # Land: a spot is clicked next
            return
        if (x, y) == trial.LIFT_BUTTON and self.selected and \
                self.selected != "units":
            self.up.add(self.selected)
            return
        if self.placing and button == "left":
            self.placing = False
            if self.selected == "Starport" and self.port_blocks:
                return                  # Russia's Starport is still there
            self.up.discard(self.selected)
            self.down.add(self.selected)


def setup(monkeypatch, **kw):
    game = Game(**kw)
    m = trial.load_map()

    def pick(io, b):
        io.selected = b["type"]
        return True
    monkeypatch.setattr(trial, "pick_building", pick)
    monkeypatch.setattr(trial, "click_unit", lambda io, x, y, movable=True: (1, 1))
    monkeypatch.setattr(trial, "look_at", lambda io, x, y, wait=0: (x, y))
    monkeypatch.setattr(trial, "opening", lambda io, st, line=None:
                        io.lines.append(f"chat to everyone: {line}"))

    def select(io, pixels, st, watch=None, margin=None, air=False):
        io.selected = "units"
        return True
    monkeypatch.setattr(trial, "select_group", select)

    def attack_move(io, x, y):
        io.attacks += 1
        io.attack_at.append(io.t)
    monkeypatch.setattr(trial, "attack_move", attack_move)
    monkeypatch.setattr(live, "units_selected",
                        lambda card: card == "units" or card in game.up)
    monkeypatch.setattr(live, "building_selected",
                        lambda card: card in game.down)
    # (the checks added after trial 59, read off this small game's state)
    monkeypatch.setattr(live, "move_shown",
                        lambda card: card == "units" or card in game.up)
    monkeypatch.setattr(live, "building_card", lambda card: card in game.down)
    monkeypatch.setattr(live, "placing_shown", lambda card: card == "blank")
    monkeypatch.setattr(live, "build_menu_shown", lambda card: False)
    # the SCVs, the depots and the repair have their own tests (World,
    # below); in this small game they simply work
    monkeypatch.setattr(norway, "army_selected",
                        lambda io: norway.selected(io) or 1)

    def take(io, st):
        st.scv_count = 2
        io.log("norway: 2 SCVs below the Command Center, on key 9")
        return 2
    monkeypatch.setattr(norway, "take_scvs", take)
    monkeypatch.setattr(norway, "call_scvs", lambda io, st: st.scv_count)

    def depot(io, st):
        st.depots_placed += 1
        io.log(f"norway: supply depot {st.depots_placed} of {norway.DEPOTS} "
               f"ordered by Arkhangelsk")
        return "placed"
    monkeypatch.setattr(norway, "build_depot", depot)

    def repair(io, st):
        io.log("norway: an SCV goes to repair the Barracks")
        return True
    monkeypatch.setattr(norway, "repair_barracks", repair)
    # (so have Shetland's attack, the Dropships and the mines)
    monkeypatch.setattr(norway, "attack_on_shetland", lambda io, m: True)
    monkeypatch.setattr(live, "cargo_count", lambda pic: 8)

    def done(io, m, st, t0):
        st.drop_stage = st.mine_stage = "done"
    monkeypatch.setattr(norway, "dropships_step", done)
    monkeypatch.setattr(norway, "vultures_step", lambda io, m, st, t0: None)
    # (and the cycle: the chat, the flights, the marines, the repairs)
    monkeypatch.setattr(norway, "hear", lambda io, m, st, pic: None)
    monkeypatch.setattr(norway, "cycle_step", lambda io, w, m, st, pic: None)
    monkeypatch.setattr(norway, "train_marines", lambda io, m, st, pic, t0: 0)
    monkeypatch.setattr(norway, "repair_dropships", lambda io, st: None)
    real_key = game.key

    def key(name):
        real_key(name)
        if name == "a" and game.selected == "units":
            game.port_attacked += 1
            if game.port_attacked >= 2:
                game.port_blocks = False    # destroyed
    game.key = key
    in_finland = blob(norway.heavy_industry(m), 3)
    ours = in_finland | blob((120 * 32, 20 * 32), 3)    # troops in the north
    red = blob((143 * 32, 31 * 32), 2)       # Germany's Barracks in Finland

    class Watch:
        def units(self, picture):
            return set(ours) - (in_finland if game.army_lost() else set())

        def others(self, picture, slots):
            if slots == norway.RED and game.attacks < game.red_looks:
                return set(red)
            return set()

        def forget(self, pixels):
            pass
    monkeypatch.setattr(norway, "red_near", lambda pic, sx, sy, reach=0:
                        20 if game.attacks < game.red_looks else 0)

    def men_on_key(io, key, ordered=None, also=()):     # (the World tests the real one)
        io.key(key)
        alive = io.on_key.get(key) == "units" and not io.army_lost()
        return (12 if alive else 0), key
    monkeypatch.setattr(norway, "men_on_key", men_on_key)
    st = norway.State()
    st.clock = Clock(game)
    return game, m, Watch(), st


def test_the_opening_in_the_owner_s_order(monkeypatch):
    game, m, watch, st = setup(monkeypatch)
    norway.opening(game, watch, m, st, "first")
    said = [l for l in game.lines if l.startswith("chat to everyone")]
    assert said == ["chat to everyone: AF Norway AI v0.01"]
    # Shetland drop, SCVs, and every building lifted, keyed where it is landed
    assert any("Dropship goes to unload" in l and "Shetland" in l for l in game.lines)
    assert any("4 SCVs ordered" in l for l in game.lines)
    # the SCVs on their key once the army has left, sent to Arkhangelsk,
    # ten depots there and the Barracks repaired
    order = [l for l in game.lines if l.startswith("norway:")]
    i_scv = next(i for i, l in enumerate(order) if "Command Center, on key 9" in l)
    i_spot = next(i for i, l in enumerate(order) if "attacks at Russian army-Finland" in l)
    i_walk = next(i for i, l in enumerate(order) if "walk to Arkhangelsk" in l)
    assert i_spot < i_scv < i_walk
    assert st.depots_placed == norway.DEPOTS and st.depots_ordered
    assert any("repair the Barracks" in l for l in game.lines)
    assert {"Factory", "Starport", "Barracks",
            "Command Center"} <= set(st.lifted)
    assert game.on_key["6"] == "Barracks" and game.on_key["7"] == "Starport"
    # Finland cleared, then the Barracks down, before Russia's Starport is hit
    assert st.finland_clear and "Barracks" in st.landed
    order = [l for l in game.lines if l.startswith("norway:")]
    i_clear = next(i for i, l in enumerate(order) if "Finland cleared" in l)
    i_port = next(i for i, l in enumerate(order) if "attack Russia's Starport" in l)
    assert i_clear < i_port
    # the marines destroyed it: Norway's Starport lands at Murmansk
    assert "Starport" in st.landed
    assert any("Starport landed at Murmansk" in l for l in game.lines)


def test_with_russia_s_starport_gone_norway_s_simply_lands(monkeypatch):
    """As the owner: the army goes at Russia's Starport first (one attack,
    at an empty spot if it has gone), then Norway's lands there."""
    game, m, watch, st = setup(monkeypatch, port_blocks=False)
    norway.opening(game, watch, m, st, "first")
    assert "Starport" in st.landed
    attacks = [l for l in game.lines if "attack Russia's Starport" in l]
    assert len(attacks) == 1


def test_with_finland_not_cleared_the_barracks_keeps_floating_over_it(monkeypatch):
    """The repository owner's recording (trial 40): the Barracks floats
    over Finland early and lands only once Finland is clear and the army
    has gone on to Murmansk."""
    game, m, watch, st = setup(monkeypatch, red_looks=10 ** 6)
    monkeypatch.setattr(norway, "OPENING_TIME", 120)
    norway.opening(game, watch, m, st, "first")
    assert not st.finland_clear
    assert "Barracks" in st.lifted and "Barracks" not in st.landed
    assert "Starport" not in st.landed  # Russia's is attacked only after Finland


def test_the_army_is_keyed_gathered_then_sent_in_stages(monkeypatch):
    """Trial 40, the repository owner's way: troops on keys, gathered at
    Kiruna, then the Finland spot, Factory 10, Helsinki, one order a key
    about every ten seconds, never a stream of boxes."""
    game, m, watch, st = setup(monkeypatch)
    norway.opening(game, watch, m, st, "first")
    assert st.army_keys and st.army_keys[0] == "1"
    stages = [l for l in game.lines if l.startswith("norway: the army ")]
    names = [s for s in stages if "attacks at " in s or "moves to " in s]
    spots = [s.rsplit("(", 1)[1].rstrip(")") for s in names]
    # trial 47: the flank at (147, 31) just before the bunkers
    # trial 49: then further in (143, 34), the bunkers, then the turrets
    assert spots == ["143, 16", "147, 30", "147, 31", "143, 34", "140, 39",
                     "134, 36"]
    assert all("moves to" in names[i] for i in (0, 2, 3))
    assert all("attacks" in n for n in names[4:])
    landed = next(l for l in game.lines if "Barracks landed by" in l)
    assert landed.endswith("149, 39")      # the owner, trial 52


def test_the_barracks_lands_at_149_39_only():
    """The owner (trial 52): just land it at (149, 39), no clicking on
    one spot after another."""
    m = trial.load_map()
    assert norway.barracks_spots(m) == [norway.BARRACKS_SPOT]
    assert (norway.BARRACKS_SPOT[0] // 32, norway.BARRACKS_SPOT[1] // 32) == (149, 39)
    port = norway.russia_starport(m)
    assert (port["x"] // 32, port["y"] // 32) == (156, 5)   # the owner attacks (156, 4)


def test_the_app_can_play_either_country(tmp_path, monkeypatch):
    from bot import memory
    monkeypatch.setenv("STARCRAFT_BOT_HOME", str(tmp_path))
    assert memory.load_country() == "Russia"
    memory.save_country("Norway")
    assert memory.load_country() == "Norway"
    memory.save_country("Atlantis")
    assert memory.load_country() == "Russia"


def test_every_key_the_bots_press_can_be_pressed():
    """Trial 39: Norway pressed U (unload) and the input layer had no U:
    the game stopped at once. Every key named in the bots must exist."""
    import pathlib
    import re
    root = pathlib.Path(__file__).resolve().parent.parent
    src = (root / "hands" / "win.py").read_text()
    start = src.index("SCAN = {")
    end = src.index("\n", src.index('SCAN.update(dict(zip("zxcvbnm"')) + 1
    ns = {}
    exec(src[start:end], ns)
    scan = ns["SCAN"]
    used = set()
    for name in ("trial.py", "norway.py"):
        code = (root / "bot" / name).read_text()
        used |= set(re.findall(r'\.key\("([^"]+)"\)', code))
        used |= {k for pair in re.findall(r'\.combo\("([^"]+)", "([^"]+)"\)', code)
                 for k in pair}
        used |= set(re.findall(r'click_with\("([^"]+)"', code))
    used |= set(norway.KEYS.values()) | set(trial.AIR_KEYS)
    missing = sorted(k for k in used if k not in scan)
    assert not missing, missing


def test_each_army_key_is_filled_box_after_box_up_to_a_dozen(monkeypatch):
    """Trial 41: one box a key left most of the army unkeyed. Boxes are
    added to a key with Shift until it holds a dozen, then the next key."""
    game, m, watch, st = setup(monkeypatch)
    blobs = [blob((x * 32, y * 32), 3) for x, y in
             [(100, 60), (110, 62), (118, 20), (105, 10), (140, 14), (90, 50)]]

    class W:
        def units(self, picture):
            return set().union(*blobs)

        def others(self, picture, slots):
            return set()

        def forget(self, pixels):
            pass
    sizes = iter([5, 6, 4, 7, 3, 2] + [1] * 200)
    monkeypatch.setattr(norway, "selected", lambda io: next(sizes))
    norway.key_army(game, W(), m, st, "first")
    assert len(st.army_keys) >= 2
    assert all(n <= 12 for n in st.army_held.values())
    assert st.army_held["1"] >= 11            # filled before the next key
    for k in st.army_keys:                    # made once, then added to
        assert game.combos.count(("ctrl", k)) == 1
    assert ("shift", "1") in game.combos


def test_the_army_attacks_one_building_together(monkeypatch):
    """Trial 43: shared out over several red buildings the army was cut
    down piece by piece. Every key attacks the red nearest our men."""
    game, m, watch, st = setup(monkeypatch)
    st.army_keys = ["1", "2", "3"]
    cam = (4000, 1000)
    monkeypatch.setattr(trial, "look_at", lambda io, x, y, wait=0: cam)
    monkeypatch.setattr(trial, "enemy_mask", lambda pic: "mask")
    far, near_ = (1500, 200), (900, 450)
    monkeypatch.setattr(trial, "patches",
                        lambda mask: [(40, *far), (40, *near_), (40, 300, 300)])
    army = trial.screen_to_map(850, 500, cam)
    assert norway.attack_on_screen(game, st, (4100, 1100), army) == 3
    lefts = [(x, y) for x, y, b in game.clicks if b == "left"]
    assert lefts[-3:] == [near_] * 3
    assert game.keys.count("a") >= 3


def test_every_starting_group_is_boxed_from_the_map(monkeypatch):
    """Trial 45: men beside a bunker are hidden on the minimap by the
    building, so Sweden's (105, 66) and Kiruna's (141, 8) were never
    boxed. Every place where the map starts Norway's troops is boxed."""
    game, m, watch, st = setup(monkeypatch)
    groups = norway.start_groups(m)
    tiles = {(x // 32, y // 32) for g in groups for x, y in g}
    assert (105, 66) in tiles and (141, 7) in tiles
    units = m["slots"]["4"]["units"]
    home = [u for u in units if norway.in_denmark(*u)]
    assert home                            # Denmark's marines (trial 51)...
    assert sum(len(g) for g in groups) == len(units) - len(home)
    assert not any(norway.in_denmark(*p) for g in groups for p in g)  # ...left
    boxed = []
    monkeypatch.setattr(norway, "box_start_group",
                        lambda io, pts: boxed.append(pts) or True)
    monkeypatch.setattr(norway, "selected", lambda io: 2)
    norway.key_army(game, watch, m, st, "first")
    for g in groups:                       # every group, while boxes last
        if len(boxed) < norway.ARMY_BOXES:
            assert g in boxed


def test_germany_s_buildings_are_cleared_one_by_one_turrets_too(monkeypatch):
    """The owner (trial 45): the turrets too must go by 3:25. Each of
    Germany's buildings in Finland is attacked by every key until no red
    is left there, then the next."""
    game, m, watch, st = setup(monkeypatch)
    st.army_keys = ["1", "2"]
    kinds = [k for k, x, y in norway.german_buildings(m)]
    assert kinds.count("Missile Turret") == 4 and "Bunker" in kinds
    standing = {"on": True}
    buildings = norway.german_buildings(m)

    class W:
        def units(self, picture):
            return blob(norway.heavy_industry(m), 3)

        def others(self, picture, slots):
            out = set()
            for k, x, y in buildings:
                if standing["on"] or (x, y) != first_xy[0]:
                    out |= blob((x, y), 2)
            return out

        def forget(self, pixels):
            pass
    first_xy = [None]
    w = W()
    # trial 46: gone is told by the minimap, not the screen's red
    monkeypatch.setattr(norway, "red_near", lambda *a, **k: 0)
    st.targets = norway.german_buildings(m)
    hx, hy = norway.heavy_industry(m)
    st.targets.sort(key=lambda b: (b[1] - hx) ** 2 + (b[2] - hy) ** 2)
    first_xy[0] = st.targets[0][1:]
    assert norway.clear_buildings(game, w, m, st, "pic") == 2
    first = st.targets[0]
    assert first[1:] == first_xy[0]       # still there: attacked, not crossed off
    standing["on"] = False                # it falls
    norway.clear_buildings(game, w, m, st, "pic")
    assert first not in st.targets
    assert any("is gone" in l for l in game.lines)


def test_the_barracks_waits_out_of_reach_and_the_army_goes_first(monkeypatch):
    """Trial 44: floated straight over the Heavy Industry, the Barracks
    was shot up; it waits by the Norwegian military camp until Finland is
    clear. And the army is keyed and on its way before the lifts."""
    game, m, watch, st = setup(monkeypatch)
    norway.opening(game, watch, m, st, "first")
    lines = [l for l in game.lines if l.startswith("norway:")]
    lifted = next(l for l in lines if l.startswith("norway: Barracks lifted"))
    wx, wy = norway.BARRACKS_WAIT
    assert trial.place_name(m, wx, wy) in lifted
    hx, hy = norway.heavy_industry(m)
    assert ((wx - hx) ** 2 + (wy - hy) ** 2) ** 0.5 >= 10 * 32
    i_army = next(i for i, l in enumerate(lines) if "moves to Kiruna" in l)
    i_lift = next(i for i, l in enumerate(lines) if "Factory lifted" in l)
    assert i_army < i_lift


def test_the_barracks_flies_in_as_the_army_attacks_the_finland_spot(monkeypatch):
    """The owner (trials 46, 47): the Barracks must reach Helsinki much
    sooner. It flies in over Finland as the army attacks the Finland
    spot, long before Finland is clear."""
    game, m, watch, st = setup(monkeypatch)
    norway.opening(game, watch, m, st, "first")
    lines = [l for l in game.lines if l.startswith("norway:")]
    i_in = next(i for i, l in enumerate(lines) if "Barracks flies in" in l)
    i_move = next(i for i, l in enumerate(lines)
                  if "attacks at Russian army-Finland" in l)
    i_clear = next(i for i, l in enumerate(lines) if "Finland cleared" in l)
    assert i_in <= i_move + 1 and i_in < i_clear


def test_each_box_sets_off_for_kiruna_as_it_is_keyed(monkeypatch):
    """The owner (trial 48): the men move up to Kiruna while the rest are
    being keyed, not after."""
    game, m, watch, st = setup(monkeypatch)
    monkeypatch.setattr(norway, "box_start_group", lambda io, pts: True)
    monkeypatch.setattr(norway, "selected", lambda io: 3)
    norway.key_army(game, watch, m, st, "first")
    kiruna = trial.live.minimap_point(143 * 32, 16 * 32)
    rights = [c for c in game.clicks if c[2] == "right" and c[:2] == kiruna]
    assert len(rights) >= len(st.army_keys) and len(rights) >= 4


def test_germany_s_buildings_are_attacked_in_one_chain(monkeypatch):
    """Trial 48: one order at a time, the army stood 6 to 13 s between
    buildings. Every key gets the whole chain at once (Shift), nearest
    first, and it is not given again while the army is on its way."""
    game, m, watch, st = setup(monkeypatch)
    st.army_keys = ["1", "2"]
    buildings = norway.german_buildings(m)

    class W:
        def units(self, picture):
            return blob(norway.heavy_industry(m), 3)

        def others(self, picture, slots):
            out = set()
            for k, x, y in buildings:
                out |= blob((x, y), 2)
            return out
    assert norway.clear_buildings(game, W(), m, st, "pic") == 2
    queued = [c for c in game.clicks if c[2] == "shift"]
    n = norway.CHAIN_LONGEST
    assert len(queued) == 2 * (n - 1)
    assert game.combos.count(("shift", "a")) == 2 * (n - 1)
    # trial 61: every key gets its first target before any key gets the
    # rest of the chain, so the whole army sets off together
    kinds = [c[2] for c in game.clicks]
    assert kinds[:2] == ["left", "left"] and set(kinds[2:]) == {"shift"}
    # trial 49: the bunkers and the turrets before anything else
    assert all(k in norway.FIRST_KINDS for k, x, y in st.chain)
    game.t += 2
    assert norway.clear_buildings(game, W(), m, st, "pic") == 0   # on its way


def test_a_quick_wrong_read_never_counts_as_landed(monkeypatch):
    """Trial 50: right after the depots, the Starport's key was read too
    soon (the SCV's build menu still showed) and it counted as landed;
    its landing was never tried and the Barracks never came down. A
    building counts as down only after a landing was tried and two reads
    agree."""
    game, m, watch, st = setup(monkeypatch)
    game.up.add("Starport")
    game.on_key["7"] = "Starport"
    reads = iter(["build-menu"] + [None] * 50)
    real_card = game.card
    monkeypatch.setattr(trial.live, "building_card",
                        lambda card: card in game.down or card == "build-menu")
    game.card = lambda: next(reads, None) or real_card()
    norway.land(game, "Starport", [(4992, 176)], st)
    assert "Starport" not in st.landed or "Starport" in game.down


def test_with_the_bunkers_down_the_keys_share_the_turrets_out(monkeypatch):
    """The owner (trial 51): all of Finland by about 63 s or the German
    army comes. Turrets do not shoot men on foot: with the bunkers down,
    the keys split into two groups at the two ends of the turrets."""
    game, m, watch, st = setup(monkeypatch)
    st.army_keys = ["1", "2", "3", "4"]
    turrets = [b for b in norway.german_buildings(m) if b[0] == "Missile Turret"]

    class W:
        def units(self, picture):
            return blob(norway.heavy_industry(m), 3)

        def others(self, picture, slots):
            out = set()
            for k, x, y in turrets:
                out |= blob((x, y), 2)
            return out
    st.targets = list(turrets)
    norway.clear_buildings(game, W(), m, st, "pic")
    firsts = []
    plain = [c for c in game.clicks if c[2] == "left"]
    firsts = plain[-4:]
    # (trial 52: two groups, the keys taking turns, not one turret a key)
    assert len(set(firsts)) == 2 and firsts[0] == firsts[2] \
        and firsts[1] == firsts[3]


def test_the_barracks_waits_out_of_the_bunkers_reach_then_moves_over(monkeypatch):
    """Trial 52: floated straight to (139, 33) at 25 s, the Barracks was
    shot down to 60 of 1000 by the west bunker. It waits out of reach and
    moves over (139, 33) once the bunkers are down."""
    nx, ny = norway.BARRACKS_NEAR
    for k, x, y in norway.german_buildings(trial.load_map()):
        if k == "Bunker":
            assert ((x - nx) ** 2 + (y - ny) ** 2) ** 0.5 >= 9 * 32
    game, m, watch, st = setup(monkeypatch)
    norway.opening(game, watch, m, st, "first")
    lines = [l for l in game.lines if l.startswith("norway:")]
    i_in = next(i for i, l in enumerate(lines) if "Barracks flies in" in l)
    i_over = next(i for i, l in enumerate(lines) if "Barracks moves over" in l)
    assert i_in < i_over
    i_lift = next(i for i, l in enumerate(lines) if "Factory lifted" in l)
    i_clear = next(i for i, l in enumerate(lines) if "Finland cleared" in l)
    assert i_lift > i_clear               # the Shetland lifts after Finland


def test_the_starport_is_landed_once_after_the_attack(monkeypatch):
    """Trial 58: the landing is one step after Russia's Starport is gone,
    one click, then only a wait for it to come down."""
    game, m, watch, st = setup(monkeypatch)
    norway.opening(game, watch, m, st, "first")
    lines = [l for l in game.lines if l.startswith("norway:")]
    i_attack = next(i for i, l in enumerate(lines) if "attack Russia's Starport" in l)
    i_land = next(i for i, l in enumerate(lines) if "Starport landed" in l)
    assert i_attack < i_land


TINT = {"green": (28, 90, 20), "red": (100, 40, 25)}   # trial 54's real tints


def outline(colour):
    img = Image.new("RGB", (1920, 1080), (29, 34, 16))
    if colour:
        img.paste(TINT[colour], (900, 500, 940, 530))
    return img


def paint(img, centre, size, colour):
    """A footprint of `size` tiles drawn with its middle at `centre`."""
    tile = 32 * live.ZOOM
    w, h = size[0] * tile, size[1] * tile
    img.paste(TINT[colour], (int(centre[0] - w / 2), int(centre[1] - h / 2),
                             int(centre[0] + w / 2), int(centre[1] + h / 2)))
    return img


class Hover:
    """A screen whose outline colour depends on where the mouse is."""
    def __init__(self, colour_at):
        self.colour_at, self.at, self.lines = colour_at, None, []

    def hover(self, x, y):
        self.at = (x, y)

    def sleep(self, s):
        pass

    def log(self, text):
        self.lines.append(text)

    def shot(self, label, keep=True):
        return self.colour_at(self.at)


def test_the_real_dim_tints_of_trial_54_are_read():
    """Trial 54: the footprint is a see-through tint, green about
    (28, 90, 20), red about (100, 40, 25), on grass (29, 34, 16)."""
    tile = int(32 * live.ZOOM)
    img = Image.new("RGB", (1920, 1080), (29, 34, 16))
    img.paste((28, 90, 20), (800, 300, 800 + 4 * tile, 300 + 3 * tile))
    cx, cy = 800 + 2 * tile, 300 + 1.5 * tile
    assert norway.outline_colour(img, cx, cy) == "green"
    img.paste((100, 40, 25), (800, 300, 800 + tile, 300 + tile))
    assert norway.outline_colour(img, cx, cy) == "red"
    assert norway.outline_colour(Image.new("RGB", (1920, 1080), (29, 34, 16)),
                                 cx, cy) is None
    fire = Image.new("RGB", (1920, 1080), (29, 34, 16))
    fire.paste((28, 90, 20), (800, 300, 800 + 4 * tile, 300 + 3 * tile))
    fire.paste((250, 160, 40), (800, 300, 800 + tile, 300 + tile))  # flames
    assert norway.outline_colour(fire, cx, cy) == "green"


def test_the_starport_lands_in_the_middle_of_the_light_green_box():
    """The owner's recording: a thin bright green box, a Starport's size,
    shows where it must land to take the Control Tower; the Starport's
    footprint is centred on it."""
    from PIL import ImageDraw
    tile = 32 * live.ZOOM
    box = (826, 196, int(826 + 4 * tile), int(196 + 3 * tile))

    def screen(at):
        img = outline(None)
        d = ImageDraw.Draw(img)
        d.rectangle(box, outline=(40, 200, 40), width=2)
        d.line((300, 630, 1500, 630), fill=(40, 200, 40), width=3)  # chat text
        return img
    io = Hover(screen)
    got = norway.tower_spot(io, 1081, 300, "land-tower")
    assert got == ((box[0] + box[2]) // 2, (box[1] + box[3]) // 2) or \
        max(abs(got[0] - (box[0] + box[2]) / 2), abs(got[1] - (box[1] + box[3]) / 2)) <= 2
    io = Hover(lambda at: outline(None))
    assert norway.tower_spot(io, 900, 500, "land-tower") == (900, 500)


def real(name):
    """A real picture (cut to the game area at 640, 40) put back on a
    full screen."""
    import os
    img = Image.new("RGB", (1920, 1080), (0, 0, 0))
    img.paste(Image.open(os.path.join(os.path.dirname(__file__), "data",
                                      name)), (640, 40))
    return img


def test_real_pictures_box_and_red_footprints():
    box = norway.tower_box(real("starport_box.jpg"), 1081, 300)
    assert box and abs(box[0] - 826) <= 3 and abs(box[2] - 1117) <= 3 and \
        abs(box[1] - 196) <= 3 and abs(box[3] - 415) <= 3
    # trial 54: both landings were over red; read as red, never clicked
    assert norway.outline_colour(real("starport_red.jpg"), 1081, 397) == "red"
    assert norway.outline_colour(real("barracks_red.jpg"), 1080, 470) == "red"
    assert norway.tower_box(real("starport_red.jpg"), 1081, 397) is None


def test_an_scv_is_told_by_its_build_button_not_by_move():
    assert live.scv_selected(real("scv_card.jpg"))
    assert not live.scv_selected(real("marines_card.jpg"))


def test_an_scv_is_spotted_on_the_screen_and_the_view_read_from_the_minimap():
    """The owner (after trial 56): the SCVs are looked for on the game
    screen. The SCV in the owner's recording is spotted; the view is read
    from the minimap's white box, also with its top cut off at the map's
    edge."""
    pic = Image.open("tests/data/scv_on_grass.jpg")
    spots = norway.scv_spots(pic)
    assert spots and abs(spots[0][0] - 1235) < 40 and abs(spots[0][1] - 470) < 40
    cam = live.camera_from_minimap(pic)
    assert cam and abs(cam[0] / 32 - 181) < 2 and abs(cam[1] / 32 - 27) < 2
    cam = live.camera_from_minimap(Image.open("tests/data/minimap_top_edge.jpg"))
    assert cam and abs(cam[0] / 32 - 157) < 2


def test_the_view_box_cut_off_at_the_map_s_left_edge_is_read():
    """Review of step 7b.3: with the view at the map's left edge (Lisbon,
    Casablanca: the view clamped at left 0) the box's left side lies off
    the drawn minimap and its lines are cut short; the view read 1.2
    tiles off, beyond VIEW_SLACK, so every look at such a drop zone was
    refused. The trial-70 picture's minimap moved 117 drawn pixels left
    (its view at 104 tiles across: the box's left side off the minimap)."""
    pic = Image.open("tests/data/allies_russia_drop_zone_trial70.jpg").convert("RGB")
    assert live.view_shown(pic)[0] == pytest.approx(104, abs=0.2)
    d = live.DRAWN
    box = (d["left"], d["top"], d["left"] + d["width"] + 3, d["top"] + d["height"] + 3)
    moved = Image.new("RGB", (box[2] - box[0], box[3] - box[1]))
    moved.paste(pic.crop(box), (-117, 0))
    pic.paste(moved, box[:2])
    shown = live.view_shown(pic)
    assert abs(shown[0] - 0) <= norway.VIEW_SLACK and abs(shown[1] - 86) <= norway.VIEW_SLACK


def test_the_starport_lands_on_the_box_the_owner_s_way():
    """The owner's recording: Land, then the mouse near the light green
    box's top-left corner. The game puts the footprint's top-left tile
    under the mouse (trials 56, 57), so the mouse goes on the box's
    top-left tile and the footprint lands on the box."""
    from PIL import ImageDraw
    tile = 32 * live.ZOOM
    box = (718, 287, int(718 + 4 * tile), int(287 + 3 * tile))

    def screen(at):
        img = outline(None)
        d = ImageDraw.Draw(img)
        d.rectangle(box, outline=(40, 200, 40), width=2)
        # the footprint's top-left corner on the tile under the mouse
        gx = 718 + ((at[0] - 718) // tile) * tile
        gy = 287 + ((at[1] - 287) // tile) * tile
        return paint(img, (gx + 2 * tile, gy + 1.5 * tile), (4, 3), "green")
    io = Hover(screen)
    mouse = norway.port_spot(io, 1008, 397)
    assert mouse and box[0] <= mouse[0] < box[0] + tile and \
        box[1] <= mouse[1] < box[1] + tile
    assert norway.port_spot(Hover(lambda at: outline(None)), 1008, 397) is None


def test_the_darker_scv_at_murmansk_is_spotted():
    """Trial 57: the SCV at Murmansk, darker orange (about (164, 100, 26)),
    was missed by the sweep."""
    spots = norway.scv_spots(Image.open("tests/data/scv_murmansk.jpg"))
    assert any(abs(x - 825) < 40 and abs(y - 110) < 40 for x, y in spots)


def test_the_scvs_in_an_army_key_are_told_by_their_wireframe():
    """Trial 58: the army's key held two SCVs (frames 2 and 7 of ten)
    among the marines."""
    pic = Image.open("tests/data/army_key_with_scvs.jpg")
    assert live.scv_frames(pic, 10) == [1, 6]


def test_russia_s_starport_is_looked_at_by_a_click_not_by_land(monkeypatch):
    """The owner (trial 58): one landing attempt only. Whether Russia's
    Starport still stands is seen by clicking it with ours selected: no
    Land button is pressed for that."""
    game, m, watch, st = setup(monkeypatch)
    game.hover = lambda x, y: None
    port = norway.russia_starport(m)
    game.up.add("Starport")
    game.on_key[norway.KEYS["Starport"]] = "Starport"
    standing = {"yes": True}
    real_click = game.click

    def click(x, y, button="left"):
        real_click(x, y, button)
        if (x, y) != trial.LIFT_BUTTON and standing["yes"]:
            game.selected = "russia"            # Russia's Starport picked
    game.click = click
    assert not norway.russia_port_gone(game, st, port)
    standing["yes"] = False
    game.selected = None
    assert norway.russia_port_gone(game, st, port)
    assert trial.LIFT_BUTTON not in [(c[0], c[1]) for c in game.clicks]


# ---------------------------------------------------------------------------
# After trial 59: the SCVs, the depots, the Dropship.
#
# What the recordings showed (docs/norway-notes.md): the new SCVs and the
# Dropship were swept onto the army's keys; "is this an SCV?" never said
# yes in a live game; units on the move show a white Move button; with two
# SCVs selected there are no Build buttons; the footprint of a building
# hangs from the tile under the mouse; and the Russia bot's camera puts
# things two tiles too high. The tests below use real pictures for what
# the bot reads, and a small model of the game (World) for what it does.

def hud(name):
    """A real picture of the bottom panel (cut at 560, 780) put back on a
    full screen."""
    import os
    img = Image.new("RGB", (1920, 1080), (0, 0, 0))
    img.paste(Image.open(os.path.join(os.path.dirname(__file__), "data",
                                      name)), (560, 780))
    return img


def card_of(img):
    """What the live bot's quick card look returns: the first button only."""
    return img.crop(live.CARD_CELL)


def test_the_scv_check_needs_the_whole_screen_and_says_so():
    """Trials 56 to 59: scv_selected was handed the quick card picture (the
    first button only), cut an empty piece out of it and said no every
    time, with an SCV selected too. With the whole screen it is right; with
    the small picture it must not pretend to know."""
    scv = hud("hud_scv_idle.jpg")
    assert live.scv_selected(scv)
    assert live.scv_selected(hud("hud_scv_moving.jpg"))
    assert not live.scv_selected(card_of(scv))          # cannot tell: no
    assert not live.scv_selected(hud("hud_two_scvs.jpg"))   # two: no Build buttons
    assert not live.scv_selected(hud("hud_build_menu.jpg"))
    assert not live.scv_selected(hud("hud_box_scvs.jpg"))


def test_a_white_move_button_is_still_move():
    """The game draws a unit's current order in white: an SCV on the move
    shows a white Move button. The check fitted on the yellow one says no
    (so a moving SCV, or a building flying somewhere, was not seen as
    selected); move_shown knows both, on the whole screen and on the quick
    card picture alike."""
    idle, moving = hud("hud_scv_idle.jpg"), hud("hud_scv_moving.jpg")
    assert live.units_selected(idle) and not live.units_selected(moving)
    for pic in (idle, moving, hud("hud_two_scvs.jpg"), hud("hud_box_scvs.jpg")):
        assert live.move_shown(pic) and live.move_shown(card_of(pic))
        assert not live.building_card(card_of(pic))
    for pic in (hud("hud_build_menu.jpg"), hud("hud_placing.jpg")):
        assert not live.move_shown(pic) and not live.move_shown(card_of(pic))


def test_the_build_menu_and_placing_are_told_apart():
    menu, placing = hud("hud_build_menu.jpg"), hud("hud_placing.jpg")
    assert live.build_menu_shown(card_of(menu))
    assert not live.build_menu_shown(card_of(placing))
    assert live.placing_shown(card_of(placing))
    assert not live.placing_shown(card_of(menu))
    assert not live.building_card(card_of(menu))        # not a building's card
    for name in ("hud_scv_idle.jpg", "hud_scv_moving.jpg", "hud_two_scvs.jpg"):
        assert not live.build_menu_shown(card_of(hud(name)))
        assert not live.placing_shown(card_of(hud(name)))


def test_scvs_and_the_dropship_are_told_by_their_pictures():
    """The army's box round the Command Center at 10 s (trial 59): eight
    selected, the SCVs third and seventh. The box round the Dropship: four,
    the Dropship second. Two SCVs alone (the owner's recording)."""
    box = hud("hud_box_scvs.jpg")
    assert live.frames_shown(box) == 8
    assert live.frames_like(box, 8, "scv") == [2, 6]
    assert live.frames_like(box, 8, "dropship") == []
    ship = hud("hud_box_dropship.jpg")
    assert live.frames_shown(ship) == 4
    assert live.frames_like(ship, 4, "dropship") == [1]
    assert live.frames_like(ship, 4, "scv") == []
    two = hud("hud_two_scvs.jpg")
    assert live.frames_shown(two) == 2 and live.frames_like(two, 2, "scv") == [0, 1]
    assert live.frames_shown(hud("hud_scv_idle.jpg")) == 0   # one unit: no frames


def test_the_view_after_a_minimap_click_is_known_to_the_tile():
    """45 different clicks on the minimap seen in the screen recordings of
    trials 51 to 59, with where the view's white box then stood (1,564
    frames): the model gives the box's place for every one."""
    import json
    import os
    pairs = json.load(open(os.path.join(os.path.dirname(__file__), "data",
                                        "minimap_clicks.json")))
    assert len(pairs) >= 40
    for px, py, col, row, left, top, frames in pairs:
        assert live.view_after_click(px, py) == (left, top), (px, py)
    # and back: the click that gives a wanted view
    for left in range(0, 228, 2):
        for top in range(0, 170, 2):
            assert live.view_after_click(*live.click_for_view(left, top)) == (left, top)
    # the Command Center at the start (trial 59: the bot clicked the
    # minimap at 115, 878 and the Command Center, tile 91, 54.5, stood at
    # screen 937, 615; the Russia bot's camera put it at 934, 448)
    view = live.view_after_click(115, 878)
    assert view == (78, 46)
    x, y = live.tile_xy(91, 54.5, view)
    assert abs(x - 937) <= 6 and abs(y - 615) <= 6


def test_a_depots_footprint_is_read_on_the_owner_s_pictures():
    """Four moments of the owner placing a depot: the footprint is found,
    green on three and red on the one that overlaps a depot, and the mouse
    is in the footprint's top-left tile each time (not in its middle)."""
    import json
    import os
    here = os.path.join(os.path.dirname(__file__), "data")
    meta = json.load(open(os.path.join(here, "depot_footprints.json")))
    colours = {}
    for name, info in meta.items():
        img = Image.new("RGB", (1920, 1080), (0, 0, 0))
        img.paste(Image.open(os.path.join(here, name)), tuple(info["at"]))
        mx, my = info["mouse"]
        fp = norway.footprint_at(img, mx + 72, my + 36, (3, 2))
        assert fp is not None, name
        assert abs((fp[2] - fp[0]) - 216) <= 2 and abs((fp[3] - fp[1]) - 144) <= 2
        assert -2 <= mx - fp[0] <= 74 and -2 <= my - fp[1] <= 74, (name, mx - fp[0], my - fp[1])
        colours[name] = "red" if fp[4] >= norway.OUTLINE_RED else "green"
    assert colours["depot_footprint_0239.jpg"] == "red"
    assert [c for n, c in colours.items() if "0239" not in n] == ["green"] * 3


class Snap:
    """What the World shows at one moment (stands in for a screenshot)."""
    def __init__(self, w):
        # (what the panel shows: the selection as it was a moment ago if
        # the World is set to show changes late, as the real game does)
        self.sel = w.shown()
        self.kinds = [w.units[i]["kind"] for i in self.sel]
        self.mode, self.mouse, self.view = w.mode, w.mouse, w.view
        self.building = w.building
        self.world = w
        self.cancel = True              # (the bottom-right button drawn: a
                                        # mode's Cancel; not with nothing selected)
        if w.mode in ("placing", "unload", "repair", "attack", "mine", "rally"):
            self.card = "blank"
        elif w.mode == "menu":
            self.card = "menu"
        elif self.sel:
            self.card = "move"
        elif w.building in w.flying:    # (a building in the air shows Move)
            self.card = "move"
        elif w.building:
            self.card = "building"
        else:                           # (nothing selected: every button empty,
            self.card, self.cancel = "blank", False     # the first one too)


class World:
    """A small model of the game for the SCVs, the depots and the
    Dropship: units with a kind and a tile, control groups, the selection
    (its pictures in the bottom panel can be clicked), the command card's
    modes, the view moved by clicks on the minimap exactly as the real one
    is, and buildings placed with the footprint hanging from the tile
    under the mouse. As in the real game: only one SCV alone gets a build
    menu, and an SCV that is building does not."""
    TILE = 72

    lag = 0.0                           # seconds before the panel shows a
                                        # new selection (the real game: about
                                        # a tenth of a second and more)

    @property
    def sel(self):
        return self._sel

    @sel.setter
    def sel(self, value):
        old = getattr(self, "_sel", [])
        if list(value) != list(old):
            self._sel_before, self._sel_at = list(old), getattr(self, "t", 0.0)
        self._sel = value

    def shown(self):
        """The selection as the screen shows it now."""
        if self.lag and self.t - getattr(self, "_sel_at", -1e9) < self.lag:
            return list(self._sel_before)
        return list(self._sel)

    def __init__(self, units, blocked=()):
        self.t = 0.0
        self.units = [dict(kind=k, x=x, y=y, busy=0.0, inside=False)
                      for k, x, y in units]
        self.sel, self.building, self.mode = [], None, None
        self.groups, self.view, self.mouse = {}, (0, 0), (0, 0)
        self.depots, self.blocked = [], set(blocked)
        self.orders = []                # (what, unit indices, tile)
        self.loaded = 0
        self.boxes = []                 # (box dragged, how many units it took)
        self.boardings = []             # (who was right-clicked onto a Dropship, where)
        self.refused = 0                # clicks to place a building on taken ground
        self.lines, self.keys, self.combos, self.clicks = [], [], [], []
        self.cc = None                  # the Command Center's tile, if it makes SCVs
        self.building_keys = {}         # number key -> a building on it
        self.rally = None               # where the Starport's Dropships gather
        self.jumps = True               # a key pressed twice moves the view
        self.empty_keeps = True         # a key that holds nothing leaves the
                                        # selection as it was (the game)
        self.group_unload = True        # several Dropships together take U
        self.queue = []                 # when each Dropship in the making is out
        self.buildings = {}             # name -> tile, picked by a click
        self.flying = set()             # buildings on keys that are in the air
        self.rallies = {}               # building -> its rally tile
        self.money = 1000
        self.build_time = 31.0
        self.refuse_d = 0               # the next presses of D the game refuses (no money)
        self.box_hidden = False         # the minimap's view box not found

    # -- time and the log
    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s
        while self.queue and self.queue[0] <= self.t:
            self.queue.pop(0)
            at = self.rally or (156, 9)
            n = sum(u["kind"] == "dropship" for u in self.units)
            self.units.append(dict(kind="dropship", x=at[0] + 1 + 0.4 * (n % 5),
                                   y=at[1] + 1 + 0.4 * (n // 5), busy=0.0,
                                   inside=False))

    def log(self, text):
        self.lines.append(text)

    # -- eyes
    def shot(self, label, keep=True):
        return Snap(self)

    def card(self):
        return Snap(self)

    # -- helpers
    def kinds(self, key=None):
        idx = self.sel if key is None else self.groups.get(key, [])
        return sorted(self.units[i]["kind"] for i in idx)

    def _on_minimap(self, x, y):
        return 12 <= x <= 302 and 817 <= y <= 1036

    def _minimap_tile(self, x, y):
        return (2 * int((x - live.MM_X0) // live.MM_SX),
                2 * int((y - live.MM_Y0) // live.MM_SY))

    def _tile(self, x, y):
        return self.view[0] + x / self.TILE, self.view[1] + y / self.TILE

    def _frame(self, x, y):
        n = len(self.sel)
        if n < 2:
            return None
        for i in range(n):
            x0, y0, x1, y1 = live.frame_box(i, n)
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i
        return None

    def _unit_at(self, x, y):
        tx, ty = self._tile(x, y)
        near = [(abs(u["x"] - tx) + abs(u["y"] - ty), u["kind"] != "dropship", i)
                for i, u in enumerate(self.units)
                if not u["inside"] and not u.get("side")
                and abs(u["x"] - tx) <= 0.6 and abs(u["y"] - ty) <= 0.6]
        return min(near)[2] if near else None

    def footprint(self, size):
        """(left, top, right, bottom, red pixels) of the footprint on the
        cursor, hanging from the tile under the mouse; None unless placing."""
        if self.mode != "placing":
            return None
        tx, ty = (int(v) for v in self._tile(*self.mouse))
        l, t = (tx - self.view[0]) * self.TILE, (ty - self.view[1]) * self.TILE
        return (l, t, l + size[0] * self.TILE, t + size[1] * self.TILE,
                self.TILE ** 2 * len(self._in_the_way(tx, ty, size)))

    def _in_the_way(self, tx, ty, size):
        tiles = {(tx + i, ty + j) for i in range(size[0]) for j in range(size[1])}
        taken = {(dx + i, dy + j) for dx, dy in self.depots
                 for i in range(3) for j in range(2)}
        return tiles & (self.blocked | taken)

    # -- hands
    def hover(self, x, y):
        self.mouse = (x, y)

    def drag(self, x0, y0, x1, y1):
        a, z = self._tile(x0, y0), self._tile(x1, y1)
        self.sel = [i for i, u in enumerate(self.units) if not u["inside"]
                    and not u.get("side")       # (another's units are not boxed)
                    and a[0] <= u["x"] <= z[0] and a[1] <= u["y"] <= z[1]][:12]
        self.building, self.mode = None, None
        self.boxes.append(((x0, y0, x1, y1), len(self.sel)))
        self.t += 0.1

    def click(self, x, y, button="left"):
        self.clicks.append((x, y, button))
        self.mouse = (x, y)
        self.t += 0.05
        if button == "right":
            if not self.sel:
                return
            if self._on_minimap(x, y):
                self.orders.append(("move", tuple(self.sel), self._minimap_tile(x, y)))
                for j in self.sel:          # (what flies is there at once)
                    if self.units[j]["kind"] == "dropship":
                        self.units[j]["x"], self.units[j]["y"] = \
                            (v + 1.0 for v in self._minimap_tile(x, y))
                return
            i = self._unit_at(x, y)
            if i is not None and self.units[i]["kind"] == "dropship":
                tx, ty = self.units[i]["x"], self.units[i]["y"]
                ship = self.units[i]
                self.boardings.append((tuple(self.sel), (tx, ty)))
                for j in list(self.sel):    # the men beside it walk in, while
                    u = self.units[j]          # there are seats (a tank takes four)
                    size = live.SEATS.get(u["kind"], 1)
                    if u["kind"] in ("marine", "ghost", "kerrigan", "tank") and not u["inside"] and \
                            ship.get("seats", ship.get("cargo", 0)) + size <= 8 and \
                            abs(u["x"] - tx) <= 20 and abs(u["y"] - ty) <= 20:
                        u["inside"] = True
                        ship["seats"] = ship.get("seats", ship.get("cargo", 0)) + size
                        ship["cargo"] = ship.get("cargo", 0) + 1
                        ship.setdefault("aboard", []).append(u["kind"])
                        self.loaded += 1
                return
            self.orders.append(("move", tuple(self.sel), self._tile(x, y)))
            for j in self.sel:              # (what flies is there at once)
                if self.units[j]["kind"] == "dropship":
                    self.units[j]["x"], self.units[j]["y"] = self._tile(x, y)
            return
        if self._on_minimap(x, y):
            assert self.mode != "placing", "a click on the minimap while placing"
            if self.mode == "unload" and len(self.sel) == 1 and \
                    not self.units[self.sel[0]].get("cargo"):
                self.orders.append(("unload", tuple(self.sel), self._minimap_tile(x, y)))
                self.mode = None
            elif self.mode == "rally":
                self.rallies[self.building] = self._minimap_tile(x, y)
                if self.building == "Starport":
                    self.rally = self._minimap_tile(x, y)
                self.mode = None
            elif self.mode == "attack":
                # an attack-move: those selected set off (they are gone
                # from where they stood; the test needs no more of them)
                tx, ty = self._minimap_tile(x, y)
                self.orders.append(("attack", tuple(self.sel), (tx, ty)))
                for j in self.sel:
                    self.units[j].update(x=tx + 1.0, y=ty + 1.0)
                self.mode = None
            elif self.mode == "unload":
                tx, ty = self._minimap_tile(x, y)
                self.orders.append(("unload", tuple(self.sel), (tx, ty)))
                for j in self.sel:              # there at once, everyone out
                    self.units[j].update(x=tx + 1.0, y=ty + 1.0, cargo=0)
                    self.units[j].pop("seats", None)    # (and its seats free again:
                    self.units[j].pop("aboard", None)   # it can be loaded once more)
                for u in self.units:
                    if u["inside"]:
                        u.update(inside=False, x=tx + 1.0, y=ty + 1.0)
                self.mode = None
            else:
                self.view = live.view_after_click(x, y)
            return
        if y > 760:                         # the bottom panel
            i = self._frame(x, y)
            if i is not None:
                self.sel, self.mode = [self.sel[i]], None
            return
        if self.mode == "placing":
            tx, ty = (int(v) for v in self._tile(x, y))
            if self._in_the_way(tx, ty, (3, 2)):
                self.refused += 1
                return                      # refused: still placing
            self.depots.append((tx, ty))
            self.orders.append(("depot", tuple(self.sel), (tx, ty)))
            self.units[self.sel[0]]["busy"] = self.t + 14.0   # walks, then builds
            self.mode = None
            return
        if self.mode == "repair":
            j = self._unit_at(x, y)
            if j is not None and not self.units[j].get("hurt") and \
                    self.units[j]["kind"] == "dropship":
                return                      # whole: refused, still asking
        if self.mode in ("repair", "attack", "mine", "unload"):
            self.orders.append((self.mode, tuple(self.sel), self._tile(x, y)))
            self.mode = None
            return
        i = self._unit_at(x, y)
        if i is not None:
            self.sel, self.building, self.mode = [i], None, None
        elif self.cc and abs(self._tile(x, y)[0] - self.cc[0]) <= 2 \
                and abs(self._tile(x, y)[1] - self.cc[1]) <= 1.5:
            self.sel, self.building, self.mode = [], "Command Center", None
        else:
            for name, (bx, by) in self.buildings.items():
                if abs(self._tile(x, y)[0] - bx) <= 2 and \
                        abs(self._tile(x, y)[1] - by) <= 1.5:
                    self.sel, self.building, self.mode = [], name, None

    def click_with(self, held, x, y, button="left"):
        self.clicks.append((x, y, held))
        self.t += 0.1
        i = self._frame(x, y)
        if i is None:
            if held == "shift" and self.mode == "attack":
                self.orders.append(("attack", tuple(self.sel),
                                    self._minimap_tile(x, y) if self._on_minimap(x, y)
                                    else self._tile(x, y)))
                self.mode = None
            elif held == "ctrl" and y < 760:
                j = self._unit_at(x, y)     # every unit of its kind on the screen
                if j is not None:
                    kind = self.units[j]["kind"]
                    self.sel = [k for k, u in enumerate(self.units)
                                if u["kind"] == kind and not u["inside"]
                                and not u.get("side")
                                and 0 <= u["x"] - self.view[0] <= 26.6
                                and 0 <= u["y"] - self.view[1] <= 10.5][:12]
            return
        if held == "shift":
            self.sel = self.sel[:i] + self.sel[i + 1:]
        elif held == "ctrl":
            kind = self.units[self.sel[i]]["kind"]
            self.sel = [j for j in self.sel if self.units[j]["kind"] == kind]

    def key(self, name):
        self.keys.append(name)
        self.t += 0.05
        if name.isdigit():
            group = [i for i in self.groups.get(name, [])
                     if not self.units[i]["inside"]]
            if not group and name not in self.building_keys and self.empty_keeps:
                return                  # (the game: an empty key leaves the selection)
            if group and group == self.sel and self.jumps:
                # the key of what is selected already: the game jumps there
                u = self.units[group[0]]
                self.view = (int(u["x"]) - 13, int(u["y"]) - 5)
            self.sel = group
            self.building, self.mode = self.building_keys.get(name), None
        elif name == "a":
            if self.sel:
                self.mode = "attack"
        elif name == "d":
            if self.building == "Starport" and self.refuse_d > 0:
                self.refuse_d -= 1
            elif self.building == "Starport" and len(self.queue) < 5:
                self.queue.append(max([self.t] + self.queue) + self.build_time)
        elif name == "i":
            if self.mode is None and len(self.sel) == 1 and \
                    self.units[self.sel[0]]["kind"] == "vulture" and \
                    self.units[self.sel[0]].get("mines", 3) > 0:
                self.units[self.sel[0]]["mines"] = \
                    self.units[self.sel[0]].get("mines", 3) - 1
                self.mode = "mine"
        elif name == "esc":
            assert not (self.building in ("Starport", "Barracks") and self.mode is None
                        and self.building not in self.flying    # (in the air: making nothing)
                        and (self.queue or self.building == "Barracks")), \
                "Esc with a building that is making units selected: it cancels one"
            self.mode = {"placing": "menu"}.get(self.mode)
        elif name == "b":
            if self.mode is None and len(self.sel) == 1 and \
                    self.units[self.sel[0]]["kind"] == "scv" and \
                    self.units[self.sel[0]]["busy"] <= self.t:
                self.mode = "menu"
        elif name == "s":
            if self.mode == "menu":
                self.mode = "placing"
            elif self.building == "Command Center":
                self.units.append(dict(kind="scv", x=norway.CC_EXIT[0] + 0.6 * len(self.units) % 2,
                                       y=norway.CC_EXIT[1], busy=0.0, inside=False))
        elif name == "u":
            if self.mode is None and self.sel and \
                    all(self.units[i]["kind"] == "dropship" for i in self.sel) and \
                    any(self.units[i].get("cargo") for i in self.sel) and \
                    (self.group_unload or len(self.sel) == 1):
                self.mode = "unload"
        elif name == "m":
            if self.building == "Barracks" and self.money >= 50:
                self.money -= 50
                at = self.rallies.get("Barracks") or self.buildings["Barracks"]
                k = sum(u["kind"] == "marine" for u in self.units)
                self.units.append(dict(kind="marine", x=at[0] + 0.5 * (k % 6),
                                       y=at[1] + 0.5 * (k // 6 % 4), busy=0.0,
                                       inside=False))
        elif name == "r":
            if self.building in ("Starport", "Barracks"):
                self.mode = "rally"
            elif self.mode is None and self.sel and \
                    all(self.units[i]["kind"] == "scv" for i in self.sel):
                self.mode = "repair"

    def combo(self, held, name):
        self.combos.append((held, name))
        self.t += 0.1
        if held == "ctrl" and name == "c":
            if len(self.sel) == 1:          # the selected unit to the middle
                u = self.units[self.sel[0]]
                cx, cy = trial.CENTRED_AT
                self.view = (u["x"] - cx / self.TILE, u["y"] - cy / self.TILE)
        elif held == "shift" and name == "a":
            if self.sel:
                self.mode = "attack"
        elif held == "ctrl" and name.isdigit():
            self.groups[name] = list(self.sel)
        elif held == "shift" and name.isdigit():
            self.groups[name] = self.groups.get(name, []) + \
                [i for i in self.sel if i not in self.groups.get(name, [])]


def eyes_on(monkeypatch):
    """The bot's ways of reading the screen, pointed at a World's Snap."""
    monkeypatch.setattr(live, "move_shown", lambda s: s.card == "move")
    monkeypatch.setattr(live, "build_menu_shown", lambda s: s.card == "menu")
    monkeypatch.setattr(live, "placing_shown", lambda s: s.card == "blank")
    monkeypatch.setattr(live, "cancel_shown", lambda s: s.card == "blank" and s.cancel)
    monkeypatch.setattr(live, "building_card", lambda s: s.card == "building")
    # (a building standing with its queue full: the first button empty, the
    # rally point and Cancel; and a picture that came back black)
    monkeypatch.setattr(live, "full_queue_shown", lambda s: s.card == "blank"
                        and s.cancel and getattr(s, "rally", False))
    monkeypatch.setattr(live, "unreadable", lambda s: getattr(s, "black", False))
    monkeypatch.setattr(live, "frames_shown",
                        lambda s: len(s.kinds) if len(s.kinds) >= 2 else 0)
    monkeypatch.setattr(live, "frames_like",
                        lambda s, n, kind: [i for i, k in enumerate(s.kinds) if k == kind])
    monkeypatch.setattr(live, "scv_selected",
                        lambda s: s.kinds == ["scv"] and s.card == "move")
    monkeypatch.setattr(live, "attack_shown",
                        lambda s: bool(s.kinds) and "dropship" not in s.kinds)
    monkeypatch.setattr(live, "cargo_count",
                        lambda s: s.world.units[s.sel[0]].get("cargo", 0)
                        if len(s.sel) == 1 and
                        s.world.units[s.sel[0]]["kind"] == "dropship" else 0)
    monkeypatch.setattr(live, "cargo_kinds",
                        lambda s: list(s.world.units[s.sel[0]].get("aboard", []))
                        if len(s.sel) == 1 and
                        s.world.units[s.sel[0]]["kind"] == "dropship" else [])
    # (the number of mines on a Light Tank's panel; none shown at 0)
    monkeypatch.setattr(live, "mines_left",
                        lambda s: (s.world.units[s.sel[0]].get("mines", 3) or None)
                        if len(s.sel) == 1 and
                        s.world.units[s.sel[0]]["kind"] == "vulture" else None)
    monkeypatch.setattr(live, "selected_rings", lambda s: sorted(
        (int((u["x"] - s.view[0]) * 72), int((u["y"] - s.view[1]) * 72) - 4)
        for i in s.sel for u in [s.world.units[i]]
        if u["kind"] == "dropship" and 0 <= u["x"] - s.view[0] <= 26.6
        and 0 <= u["y"] - s.view[1] <= 10))
    def seen(s, away=(), clear=(66, 56)):
        out = []
        for u in s.world.units:
            x, y = int((u["x"] - s.view[0]) * 72), int((u["y"] - s.view[1]) * 72)
            if u["kind"] in ("marine", "ghost", "kerrigan", "tank", "fighter", "vulture") \
                    and not u["inside"] and not u.get("side") \
                    and 0 < x < 1920 and 40 < y < 760 \
                    and not any(abs(x - ax) <= clear[0] and abs(y - ay) <= clear[1]
                                for ax, ay in away):
                out.append((x, y))
        return out
    monkeypatch.setattr(live, "men_seen", seen)
    monkeypatch.setattr(live, "frame_kinds", lambda s, n: list(s.kinds)[:n])
    monkeypatch.setattr(live, "frames_hurt",
                        lambda s, n: [i for i in range(len(s.sel))
                                      if s.world.units[s.sel[i]].get("hurt")])
    monkeypatch.setattr(norway, "footprint_at",
                        lambda s, sx, sy, size: s.world.footprint(size))
    monkeypatch.setattr(trial, "pick_building", lambda io, b: False)
    # the camera on the World: the minimap's view box shows the view (unless
    # a test hides it), and the eyes read the units of others' sides there:
    # his ("his": men, tanks, Battlecruisers, fighters) as eyes/foes.py
    # reads them, our allies' ("brown", "teal") as live.allies_seen does
    monkeypatch.setattr(live, "view_shown", lambda s: tuple(s.view)
                        if isinstance(s, Snap) and not s.world.box_hidden else None)

    def on_view(s, side):
        for u in s.world.units:
            x, y = int((u["x"] - s.view[0]) * 72), int((u["y"] - s.view[1]) * 72)
            if u.get("side") == side and not u["inside"] and 0 < x < 1920 and 40 < y < 760:
                yield u["kind"], x, y

    def read(s, skip=(), ship_skip=None):
        out = {"battlecruiser": [], "marine": [], "fighter": [], "tank": []}
        for kind, x, y in (on_view(s, "his") if isinstance(s, Snap) else ()):
            left_out = ship_skip if kind == "battlecruiser" and ship_skip is not None else skip
            if not any((x - cx) ** 2 + (y - cy) ** 2 <= r * r for cx, cy, r in left_out):
                out[kind if kind in out else "marine"].append((x, y, 1))
        return foes.Reading(out["battlecruiser"], out["marine"], out["fighter"],
                            [(x, y, k, "Germany") for x, y, k in out["tank"]])
    monkeypatch.setattr(foes, "read", read)
    monkeypatch.setattr(live, "allies_seen", lambda s, colours=("brown", "teal"): {
        c: [(x, y) for _, x, y in on_view(s, c)] if isinstance(s, Snap) else []
        for c in colours})


OSLO = [("marine", 87.0, 56.3), ("marine", 87.8, 56.5), ("marine", 88.5, 56.2),
        ("marine", 98.4, 54.4), ("scv", 89.6, 56.4), ("scv", 91.7, 56.4)]


def test_scvs_and_the_dropship_are_taken_out_of_an_army_box(monkeypatch):
    """Trials 51 to 59: the army's box round the Command Center put the
    new SCVs on army key 2, and the box round the Dropship took it off
    its way to Shetland. They are taken out of the selection before the
    key is pressed; the marines stay."""
    eyes_on(monkeypatch)
    w = World(OSLO + [("dropship", 88.0, 55.0)])
    w.view = (78, 46)
    w.drag(300, 500, 1700, 800)
    assert sorted(w.kinds()) == ["dropship"] + ["marine"] * 4 + ["scv"] * 2
    assert norway.army_selected(w) == 4
    assert w.kinds() == ["marine"] * 4
    assert any("taken out of an army box" in l for l in w.lines)
    # an SCV alone in a box is not for the army at all, nor the Dropship
    w.sel = [4]
    assert norway.army_selected(w) == 0
    w.sel = [6]
    assert norway.army_selected(w) == 0
    w.sel = [0]
    assert norway.army_selected(w) == 1
    # and a box of marines costs no clicks
    w.sel, n = [0, 1, 2], len(w.clicks)
    assert norway.army_selected(w) == 3 and len(w.clicks) == n


def test_the_scvs_are_taken_below_the_command_center_onto_their_key(monkeypatch):
    """The SCVs wait below the Command Center; once the army has left they
    are boxed there, told by their pictures, proved by B on one of them
    (two together show no Build buttons), put on key 9 and sent to
    Arkhangelsk. A marine left standing there is not taken along."""
    eyes_on(monkeypatch)
    w = World([("marine", 89.0, 56.9), ("scv", 89.6, 56.4), ("scv", 91.7, 56.4),
               ("marine", 120.0, 20.0)])
    st = norway.State()
    assert norway.take_scvs(w, st) == 2 and st.scv_count == 2
    assert w.kinds("9") == ["scv", "scv"]
    assert "b" in w.keys and w.mode is None          # proved, and the menu closed
    assert norway.send_scvs(w, st) and st.scvs_sent is not None
    what, who, where = w.orders[-1]
    assert what == "move" and sorted(w.units[i]["kind"] for i in who) == ["scv", "scv"]
    assert abs(where[0] - norway.DEPOTS_AT[0]) <= 2 and abs(where[1] - norway.DEPOTS_AT[1]) <= 2
    # nothing there: nothing taken, the key untouched
    w2, st2 = World([("marine", 89.0, 56.9)]), norway.State()
    assert norway.take_scvs(w2, st2) == 0 and "9" not in w2.groups


def test_scvs_on_an_army_key_are_moved_to_their_own_never_dropped(monkeypatch):
    """Trial 59: found on army key 2, the SCVs were taken out of it without
    having got onto key 9, and were on no key after. Now they go onto
    their key first; if that cannot be proved they stay where they are."""
    eyes_on(monkeypatch)
    w = World(OSLO)
    w.groups = {"1": [0, 1], "2": [2, 4, 3, 5]}
    st = norway.State()
    st.army_keys = ["1", "2"]
    assert norway.scvs_from_army(w, st) == 2
    assert w.kinds("9") == ["scv", "scv"]
    assert w.kinds("2") == ["marine", "marine"] and w.kinds("1") == ["marine"] * 2
    # the proof fails: nothing is taken out of the army key
    w = World(OSLO)
    w.groups = {"2": [2, 4, 3, 5]}
    st = norway.State()
    st.army_keys = ["2"]
    monkeypatch.setattr(norway, "proved_scv", lambda io: False)
    assert norway.scvs_from_army(w, st) == 0 and st.scv_count == 0
    assert w.kinds("2") == ["marine", "marine", "scv", "scv"]


def depot_world():
    w = World([("scv", 196.0, 20.0), ("scv", 196.5, 20.5)],
              blocked={(x, y) for x in (198, 199, 200) for y in (19, 20)} |   # Russia's depot
                      {(201, 14), (202, 15)})                                # something in the way
    w.groups["9"] = [0, 1]
    st = norway.State()
    st.scv_count, st.scvs_sent = 2, 0.0
    return w, st


def test_ten_depots_by_arkhangelsk_one_scv_an_order(monkeypatch):
    """The owner's way: one SCV selected (with two there is no build
    menu), B, S, and a click where the footprint shows green. Ten depots,
    each on its own free ground, the two SCVs by turns, and an SCV is left
    alone until its depot is up."""
    eyes_on(monkeypatch)
    w, st = depot_world()
    results = []
    while st.depots_placed < norway.DEPOTS and w.t < 400:
        results.append(norway.build_depot(w, st))
        w.sleep(norway.DEPOT_EVERY)
    assert norway.DEPOTS == 12              # the owner, after trial 60
    assert st.depots_placed == 12 and len(w.depots) == 12
    assert len(set(w.depots)) == 12
    for dx, dy in w.depots:                 # none on taken ground
        assert not {(dx + i, dy + j) for i in range(3) for j in range(2)} & w.blocked
    spots = [tile for view, tile in norway.depot_spots()]
    assert set(w.depots) <= set(spots) and (201, 14) not in w.depots
    assert w.refused == 0                   # red was read, never clicked on
    orders = [o for o in w.orders if o[0] == "depot"]
    assert all(len(who) == 1 for what, who, where in orders)     # one SCV an order
    assert {who[0] for what, who, where in orders} == {0, 1}     # by turns
    assert "wait" in results                                     # both were busy at times
    # an order to an SCV only once its last depot is up (about 12.5 s)
    times = {0: [], 1: []}
    t = 0.0
    w2, st2 = depot_world()
    while st2.depots_placed < 4:
        before = len(w2.orders)
        norway.build_depot(w2, st2)
        if len(w2.orders) > before:
            times[w2.orders[-1][1][0]].append(w2.t)
        w2.sleep(norway.DEPOT_EVERY)
    for i in times:
        assert all(b - a >= 12.5 for a, b in zip(times[i], times[i][1:]))


def test_a_depot_is_never_clicked_onto_red_or_unseen_ground(monkeypatch):
    eyes_on(monkeypatch)
    w, st = depot_world()
    w.blocked |= {(x, y) for x in range(190, 215) for y in range(8, 30)}   # all of it
    n = len(w.clicks)
    assert norway.build_depot(w, st) == "failed"
    assert not w.depots and st.depots_placed == 0
    assert w.refused == 0                                    # no click on red
    assert w.mode is None                                    # and out of placing
    # no SCV on the key: said so, nothing pressed for a depot
    w, st = depot_world()
    w.groups["9"] = []
    assert norway.build_depot(w, st) == "no-scv" and "b" not in w.keys


def test_one_scv_repairs_the_barracks_where_it_landed(monkeypatch):
    eyes_on(monkeypatch)
    w, st = depot_world()
    st.at["Barracks"] = (147.0, 37.5)
    assert norway.repair_barracks(w, st)
    what, who, where = w.orders[-1]
    assert what == "repair" and len(who) == 1
    assert abs(where[0] - 147.0) <= 0.6 and abs(where[1] - 37.5) <= 0.6
    assert max(st.scv_busy) > w.t                 # it is left alone for a while
    assert norway.free_scv(st, w.t) is not None   # the other builds on


def test_the_dropship_takes_the_men_beside_it_to_shetland(monkeypatch):
    """Trials 51 to 59: the clicks meant for the Dropship fell two tiles
    above it, so nobody boarded, U did nothing, the click on the minimap
    only moved the view, and the army's box then took the Dropship to
    Finland. With the exact view the men board, the Dropship alone is
    selected, U asks for a target and Shetland is given on the minimap."""
    eyes_on(monkeypatch)
    m = trial.load_map()
    d = next(a for a in m["slots"]["4"]["air"] if a["type"] == "Dropship")
    tx, ty = d["x"] / 32, d["y"] / 32
    w = World([("dropship", tx, ty), ("marine", tx - 1.1, ty - 0.6),
               ("marine", tx - 1.1, ty + 0.3), ("marine", tx + 9.0, ty + 1.0)])
    assert norway.drop_on_shetland(w, m)
    assert w.loaded == 2 and not w.units[3]["inside"]
    what, who, where = w.orders[-1]
    assert what == "unload" and [w.units[i]["kind"] for i in who] == ["dropship"]
    sx, sy = norway.SHETLAND[0] / 32, norway.SHETLAND[1] / 32
    assert abs(where[0] - sx) <= 2 and abs(where[1] - sy) <= 2
    # nobody near to board: no order, and it says so
    w = World([("dropship", tx, ty)])
    assert not norway.drop_on_shetland(w, m)
    assert not w.orders and any("was not sent to Shetland" in l for l in w.lines)


def test_two_scvs_are_ordered_with_no_rally_and_made_again_if_lost(monkeypatch):
    eyes_on(monkeypatch)
    m = trial.load_map()
    cc = norway.norway_buildings(m)["Command Center"]
    w = World([])
    w.cc = (cc["x"] / 32, cc["y"] / 32)
    st = norway.State()
    assert norway.make_scvs(w, m, st)
    assert w.keys[-4:] == ["s"] * 4 and "r" not in w.keys        # no rally
    assert sum(u["kind"] == "scv" for u in w.units) == norway.SCVS == 4
    assert st.scvs_made is not None
    # they stand below the Command Center: found there
    w.sleep(8)
    assert norway.get_scvs(w, m, st) == 4 and w.kinds("9") == ["scv"] * 4
    assert any("walk to Arkhangelsk" in l for l in w.lines)
    # lost (none there, none on an army key): the second try makes two more
    w = World([])
    w.cc = (cc["x"] / 32, cc["y"] / 32)
    st = norway.State()
    st.scvs_made = 0.0
    assert norway.get_scvs(w, m, st) == 0 and not st.scvs_remade
    assert norway.get_scvs(w, m, st) == 0 and st.scvs_remade
    w.sleep(8)
    assert norway.get_scvs(w, m, st) == 2


def test_a_footprint_hangs_from_the_tile_under_the_mouse(monkeypatch):
    """Landing the Barracks or the Command Center: the mouse starts on the
    footprint's top-left tile, and the colour is read where the click goes
    (before, the mouse was moved once more after the last look)."""
    tile = 72

    class Land:
        def __init__(self, red_tiles=()):
            self.at, self.lines, self.hovers = (0, 0), [], []
            self.red = set(red_tiles)

        def hover(self, x, y):
            self.at = (x, y)
            self.hovers.append((x, y))

        def sleep(self, s):
            pass

        def log(self, text):
            self.lines.append(text)

        def shot(self, label, keep=True):
            img = Image.new("RGB", (1920, 1080), (29, 34, 16))
            gx, gy = self.at[0] // tile, self.at[1] // tile
            for i in range(4):
                for j in range(3):
                    c = TINT["red" if (gx + i, gy + j) in self.red else "green"]
                    img.paste(c, ((gx + i) * tile, (gy + j) * tile,
                                  (gx + i + 1) * tile, (gy + j + 1) * tile))
            return img
    io = Land()
    cx, cy = 10 * tile + 144, 5 * tile + 108       # a footprint on tiles 10..13, 5..7
    mouse = norway.green_spot(io, cx, cy, "land-barracks")
    assert mouse is not None and mouse[0] // tile == 10 and mouse[1] // tile == 5
    assert len(io.hovers) == 1                     # right the first time
    # red there: the spot is moved a tile at a time until green, and the
    # click goes where green was read
    io = Land(red_tiles={(13, 5), (13, 6), (13, 7)})
    mouse = norway.green_spot(io, cx, cy, "land-barracks")
    assert mouse is not None and mouse == io.hovers[-1]
    gx, gy = mouse[0] // tile, mouse[1] // tile
    assert not {(gx + i, gy + j) for i in range(4) for j in range(3)} & io.red
    # red all round, or no footprint to be seen: never a click
    io = Land(red_tiles={(x, y) for x in range(0, 27) for y in range(0, 15)})
    assert norway.green_spot(io, cx, cy, "land-barracks") is None

    class Blind(Land):
        def shot(self, label, keep=True):
            return Image.new("RGB", (1920, 1080), (29, 34, 16))
    assert norway.green_spot(Blind(), cx, cy, "land-barracks") is None


def test_a_lost_scv_found_by_the_sweep_is_proved_by_b(monkeypatch):
    """Trial 59: the sweep clicked right on an SCV ten times and the check
    said no each time. Now the game itself is asked: B, and a build menu."""
    eyes_on(monkeypatch)
    w = World([("marine", 133.0, 10.0), ("scv", 136.0, 11.0)])
    w.view = (120, 5)
    st = norway.State()
    spots = [tuple(int(v) for v in live.tile_xy(133.0, 10.0, w.view)),
             tuple(int(v) for v in live.tile_xy(136.0, 11.0, w.view))]
    monkeypatch.setattr(norway, "scv_spots", lambda pic: spots)
    assert norway.probe_scvs(w, st) == 1
    assert w.kinds("9") == ["scv"] and st.scv_count == 1


def test_a_dropship_alone_is_told_by_its_missing_attack_button():
    """One unit alone shows no small pictures: an SCV is told by its Build
    button, the Dropship by having no Attack button (marines and SCVs do)."""
    assert not live.attack_shown(hud("hud_dropship.jpg"))
    assert live.move_shown(hud("hud_dropship.jpg"))
    for name in ("hud_marine.jpg", "hud_scv_idle.jpg", "hud_scv_moving.jpg",
                 "hud_box_scvs.jpg", "hud_two_scvs.jpg"):
        assert live.attack_shown(hud(name)), name
    assert not live.attack_shown(card_of(hud("hud_marine.jpg")))   # needs the whole screen


def test_one_scv_first_the_other_added_to_the_key_later(monkeypatch):
    """If only one SCV stands below the Command Center at the first look
    (the other comes out later), it goes on the key and off to
    Arkhangelsk; the other is added to the key at the next look."""
    eyes_on(monkeypatch)
    m = trial.load_map()
    w = World([("scv", 91.7, 56.4)])
    st = norway.State()
    st.scvs_made = 0.0
    assert norway.get_scvs(w, m, st) == 1 and w.kinds("9") == ["scv"]
    w.units[0]["x"], w.units[0]["y"] = 120.0, 30.0       # it walked off
    w.units.append(dict(kind="scv", x=89.6, y=56.4, busy=0.0, inside=False))
    assert norway.get_scvs(w, m, st) == 2 and w.kinds("9") == ["scv", "scv"]
    assert ("shift", "9") in w.combos
    moves = [o for o in w.orders if o[0] == "move"]
    assert len(moves[-1][1]) == 2                        # both sent on
    # with one on the key and nothing more to find: no new SCVs are made
    w = World([("scv", 91.7, 56.4)])
    st = norway.State()
    st.scvs_made = 0.0
    assert norway.get_scvs(w, m, st) == 1
    w.units[0]["x"] = 120.0
    assert norway.get_scvs(w, m, st) == 1 and not st.scvs_remade


def test_the_attack_on_the_finland_spot_goes_out_when_it_is_due(monkeypatch):
    """The opening before it got about two seconds shorter (one exact
    click for a building, the Shetland drop). With a look at Finland only
    every three seconds, the attack on the Finland spot could then go out
    up to three seconds late; it goes out the moment it is due."""
    game, m, watch, st = setup(monkeypatch)
    times = {}
    real_log = game.log

    def log(text):
        real_log(text)
        for word, name in (("moves to Kiruna", "kiruna"),
                           ("Barracks lifted", "lifted"),
                           ("attacks at Russian army-Finland", "spot")):
            if word in text and name not in times:
                times[name] = game.t
    game.log = log
    # the lifts end a moment before the attack is due
    real_sleep = game.sleep
    norway.opening(game, watch, m, st, "first")
    due = max(times["lifted"], st_due(times))
    assert times["spot"] - due <= 1.0


def st_due(times):
    # the gather order is logged just after it is given
    return times["kiruna"] + norway.ARMY_STAGES[1][2]


class Still:
    """A game that shows one real picture whatever is done: for where the
    bot clicks when it reads that picture."""
    def __init__(self, picture):
        self.picture, self.clicks, self.lines, self.t = picture, [], [], 0.0

    def shot(self, label, keep=True):
        return self.picture

    def card(self):
        return self.picture.crop(live.CARD_CELL)

    def hover(self, x, y):
        pass

    def sleep(self, s):
        self.t += s

    def log(self, text):
        self.lines.append(text)

    def click(self, x, y, button="left"):
        self.clicks.append((x, y, button))

    def click_with(self, held, x, y, button="left"):
        self.clicks.append((x, y, held))


def test_on_the_real_box_round_the_command_center_the_scvs_pictures_are_clicked():
    """The army's box round the Command Center in trial 59 (the real
    picture): eight selected, the SCVs third and seventh. Their pictures
    are Shift+clicked, the seventh first and then the third where it then
    stands among seven; six marines are left for the key."""
    io = Still(hud("hud_box_scvs.jpg"))
    assert norway.army_selected(io) == 6
    seventh = live.frame_box(6, 8)
    third = live.frame_box(2, 7)
    mid = lambda b: ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)
    assert io.clicks == [(*mid(seventh), "shift"), (*mid(third), "shift")]
    # the Dropship in the box that was dragged round it
    io = Still(hud("hud_box_dropship.jpg"))
    assert norway.army_selected(io) == 3
    assert io.clicks == [(*mid(live.frame_box(1, 4)), "shift")]
    # one marine, an SCV, the Dropship, each alone
    assert norway.army_selected(Still(hud("hud_marine.jpg"))) == 1
    assert norway.army_selected(Still(hud("hud_scv_idle.jpg"))) == 0
    assert norway.army_selected(Still(hud("hud_dropship.jpg"))) == 0
    # two SCVs alone, read off the real picture: both are SCVs
    assert norway.scvs_selected(Still(hud("hud_two_scvs.jpg"))) == 2
    assert norway.scvs_selected(Still(hud("hud_scv_moving.jpg"))) == 1
    assert norway.scvs_selected(Still(hud("hud_marine.jpg"))) == 0


# ------------------------------------------------- after trial 60 (the owner)
def test_shetland_s_point_is_on_the_island_and_its_buildings_are_attacked(monkeypatch):
    """Trial 60: the Dropship was sent to the middle of the place
    "Shetland 300", open sea six tiles east of the island, hung there and
    nobody got out. The point is now the island's beacon (the owner's own
    unload click), and once Finland is clear the men there attack the
    island's turret, then its depot."""
    import numpy as np
    from PIL import Image
    land = np.asarray(Image.open(live.data_path("land.png")).convert("L")) > 127
    tx, ty = norway.SHETLAND[0] / 32, norway.SHETLAND[1] / 32
    near = land[int((ty - 1) * 1.125):int((ty + 3) * 1.125) + 1,
                int((tx - 3) * 1.125):int((tx + 1) * 1.125) + 1]
    assert near.any()                                   # the island is right there
    assert not land[int(37 * 1.125), int(70 * 1.125)]   # the old point: sea
    eyes_on(monkeypatch)
    m = trial.load_map()
    targets = norway.shetland_buildings(m)
    # (the island's own soldiers first: the owner, trial 65)
    assert [k for k, x, y in targets] == ["the island's soldiers",
                                          "Missile Turret", "Supply Depot"]
    w = World([("marine", tx, ty), ("marine", tx + 0.7, ty + 0.4),
               ("marine", 120.0, 20.0)])
    assert norway.attack_on_shetland(w, m)
    attacks = [o for o in w.orders if o[0] == "attack"]
    assert len(attacks) == 3 and all(who == (0, 1) for what, who, where in attacks)
    for (kind, x, y), (what, who, where) in zip(targets, attacks):
        assert abs(where[0] - x) <= 0.6 and abs(where[1] - y) <= 0.6
    # nobody there: said, and no order
    w = World([("marine", 120.0, 20.0)])
    assert not norway.attack_on_shetland(w, m) and not w.orders
    assert any("nobody of ours seen on Shetland" in l for l in w.lines)


def test_a_building_is_told_to_land_once_and_then_only_watched(monkeypatch):
    """Trial 60: the Command Center, still a minute's flight from Kiruna,
    was given a new landing spot every few seconds (nine clicks) and came
    down a minute late. One accepted click is the landing; another only
    long after it should have got there."""
    class Io:
        t, clicks, lines = 0.0, [], []
        def now(self): return self.t
        def sleep(self, s): self.t += s
        def key(self, k): pass
        def click(self, x, y, button="left"): self.clicks.append((x, y))
        def card(self): return "air"
        def shot(self, *a, **k): return None
        def log(self, text): self.lines.append(text)
    io = Io()
    monkeypatch.setattr(trial, "look_at", lambda io, x, y, wait=0: (x, y))
    monkeypatch.setattr(live, "on_screen", lambda x, y, cam: (900, 400))
    monkeypatch.setattr(live, "move_shown", lambda c: True)
    monkeypatch.setattr(live, "placing_shown", lambda c: False)
    monkeypatch.setattr(norway, "green_spot", lambda *a, **k: (910, 410))
    monkeypatch.setattr(norway, "is_down", lambda io, key: False)
    st = norway.State()
    spots = [(x * 32 + 64, y * 32 + 48) for x, y in norway.KIRUNA_LAND]
    assert not norway.land(io, "Command Center", spots, st)
    assert io.clicks.count((910, 410)) == 1             # one spot, one click
    assert st.land_clicked["Command Center"] == pytest.approx(io.t, abs=1)
    assert any("told to land" in l for l in io.lines)
    # a spot the game refuses (still placing after the click): the next one
    io2, st2, cards = Io(), norway.State(), iter(["blank", "air", "air"])
    io2.clicks = []
    monkeypatch.setattr(live, "placing_shown", lambda c: next(cards) == "blank")
    assert not norway.land(io2, "Command Center", spots, st2)
    assert io2.clicks.count((910, 410)) == 2
    # and it is due about a minute and a half after its lift
    m = trial.load_map()
    st.lifted["Command Center"] = 74.0
    assert 150 <= norway.cc_due(m, st) <= 190


def air_world(extra=()):
    w = World(list(extra))
    w.building_keys["7"] = "Starport"
    st = norway.State()
    st.landed.add("Starport")
    return w, st


def step(w, st, fn, seconds, m=None):
    end = w.t + seconds
    while w.t < end:
        fn(w, m, st, 0.0)
        w.sleep(0.5)


def test_dropships_are_made_until_there_are_enough_and_loaded_as_they_come(monkeypatch):
    """The owner: from the first tax (countdown 2:00) up to twelve
    Dropships (4 December 2026; it was nine to twelve), and the men start
    boarding as they come out. Trial 62: one takes about 31 s. Trial 64:
    only the starting army, by its keys, was ever sent aboard, so two of
    seven stayed empty: now each Dropship comes over the field in Finland
    and takes the men round it, whoever they are, until its card shows it
    full."""
    eyes_on(monkeypatch)
    fx, fy = norway.HOME_FIELD
    men = [("marine", fx - 3 + 0.6 * (i % 10), fy - 1.5 + 0.6 * (i // 10))
           for i in range(52)]                  # the army and the new troops
    w, st = air_world(men + [("scv", fx + 1.0, fy + 2.5)])
    st.landed |= {"Barracks", "Command Center"}
    st.army_keys, st.army_held = ["1", "2"], {"1": 12, "2": 12}
    w.groups["1"], w.groups["2"] = list(range(12)), list(range(12, 24))
    step(w, st, norway.dropships_step, 100)                 # before the tax: nothing
    assert "d" not in w.keys and st.drop_stage == "wait"
    w.t = norway.TAX_AT / trial.COUNTDOWN_RATE + 1
    # (the owner, trial 67: the mines at Oslo are laid before the loading)
    step(w, st, norway.dropships_step, 40)
    assert not any(u.get("cargo") for u in w.units if u["kind"] == "dropship")
    st.mine_stage = "done"
    step(w, st, norway.dropships_step, 50)
    ships = [u for u in w.units if u["kind"] == "dropship"]
    assert len(ships) == 2 and w.kinds(st.drop_key) == ["dropship"] * 2
    assert st.drop_key not in st.army_keys + [norway.SCV_KEY, norway.SHIP_KEY]
    assert any("the army walks to the loading field" in l for l in w.lines)
    assert sum(u.get("cargo", 0) for u in ships) >= 8       # boarding already
    most = 0
    for _ in range(60):                         # ten minutes, never more than twelve
        step(w, st, norway.dropships_step, 10)
        most = max(most, sum(u["kind"] == "dropship" for u in w.units) + len(w.queue))
    ships = [u for u in w.units if u["kind"] == "dropship"]
    assert len(ships) == 12 and not w.queue and most == 12  # twelve, no more
    assert st.drop_stage == "loading" and st.drop_queued == 0
    assert w.kinds(st.drop_key) == ["dropship"] * len(ships)
    # every man is aboard, new troops as well as the keyed army; no SCV
    assert all(u["inside"] for u in w.units if u["kind"] == "marine")
    assert not any(u["inside"] for u in w.units if u["kind"] == "scv")
    assert sorted(u.get("cargo", 0) for u in ships)[-6:] == [8] * 6
    # trial 63: Esc with the Starport selected cancels what it is making
    for k, name in enumerate(w.keys):
        if name == "d":
            nxt = next((x for x in w.keys[k + 1:] if x != "d"), None)
            assert nxt != "esc"


def test_the_queue_is_reckoned_at_its_fullest():
    """Twelve at most (the owner, 4 December 2026), with a queue the eyes
    cannot read: what was ordered, five at most, less those come out
    since; empty once none has come out for DROP_QUIET seconds."""
    class Clock:
        t = 0.0

        def now(self):
            return self.t
    io, st = Clock(), norway.State()
    st.drop_queued, st.drop_ordered_at = 5, 0.0     # five ordered at the tax
    io.t = 35.0
    assert norway.dropships_due(io, st, 1, 0) == 1  # one out: room for one
    assert st.drop_queued == 4
    st.drop_queued, st.drop_ordered_at = 5, 35.0    # (it was ordered)
    io.t = 65.0
    assert norway.dropships_due(io, st, 2, 1) == 1 and st.drop_queued == 4
    st.drop_queued = 5
    # seven out, five in the queue: twelve, no more is ordered
    io.t = 70.0
    assert norway.dropships_due(io, st, 7, 7) == 0
    # one lost while one came out: the count stands still, the reckoning
    # stays high, and fewer are ordered, never more
    io.t = 100.0
    assert norway.dropships_due(io, st, 7, 7) == 0 and st.drop_queued == 5
    # the count still for DROP_QUIET seconds of regular looks: the queue is
    # empty (the game refused them), and what is missing is ordered
    io.t = 65.0 + norway.DROP_QUIET - 1
    assert norway.dropships_due(io, st, 7, 7) == 0
    io.t = 65.0 + norway.DROP_QUIET
    assert norway.dropships_due(io, st, 7, 7) == 5 and st.drop_queued == 0
    assert norway.dropships_due(io, st, 10, 7) == 2     # ten out: two more
    assert norway.dropships_due(io, st, 12, 10) == 0
    assert norway.dropships_due(io, st, 13, 12) == 0    # (never below none)
    # a drop out for 100 s, no look meanwhile: two came out and two were
    # lost, and the count stands as it was. That is no quiet: it starts
    # again, and the reckoned queue stays until the looks have been still
    st.drop_queued, st.drop_ordered_at = 3, io.t    # nine out, three coming
    io.t += 100.0
    assert norway.dropships_due(io, st, 9, 9) == 0 and st.drop_queued == 3
    io.t += 30.0
    assert norway.dropships_due(io, st, 10, 9) == 0 and st.drop_queued == 2
    dues = []
    for _ in range(3):                              # three looks, 30 s apart: still
        io.t += 30.0
        dues.append(norway.dropships_due(io, st, 10, 10))
    assert dues == [0, 0, 2] and st.drop_queued == 0


def test_twelve_dropships_though_orders_are_refused_or_some_are_lost(monkeypatch):
    """The game refuses an order it has no money for, and the queue cannot
    be read: the refused ones are ordered again once none has come out for
    a while, and Dropships lost (here three, shot down) are made again;
    twelve in the end, and never more at any moment."""
    eyes_on(monkeypatch)
    fx, fy = norway.HOME_FIELD
    w, st = air_world([("scv", fx + 1.0, fy + 2.5)])
    w.groups[norway.SCV_KEY] = [0]                  # (the Starport is left for it)
    w.t = norway.TAX_AT / trial.COUNTDOWN_RATE + 1
    st.mine_stage = "done"
    w.refuse_d = 5                                  # no money for the first five
    most = 0

    def run(seconds):
        nonlocal most
        for _ in range(int(seconds // 10)):
            step(w, st, norway.dropships_step, 10)
            most = max(most, sum(u["kind"] == "dropship" for u in w.units) + len(w.queue))
    run(60)
    # nothing has come out, and nothing more is ordered while the queue may
    # still hold the five
    assert w.keys.count("d") == 5 and not w.queue and st.drop_queued == 5
    run(norway.DROP_QUIET)
    assert w.keys.count("d") >= 10 and w.queue      # ordered again, and coming
    run(600)
    ships = [i for i, u in enumerate(w.units) if u["kind"] == "dropship"]
    assert len(ships) == 12 and not w.queue and most == 12
    # three shot down: the key holds nine, and three more are made
    for i in ships[:3]:
        w.units[i].update(kind="wreck", x=0.0, y=0.0)
    w.groups[st.drop_key] = [i for i in w.groups[st.drop_key] if i not in ships[:3]]
    run(300)
    assert sum(u["kind"] == "dropship" for u in w.units) == 12 and not w.queue
    assert most == 12 and st.drop_count == 12


def test_men_board_the_dropship_wherever_it_really_is(monkeypatch):
    """Trial 62: the Dropship stopped a tile from where it had been sent
    and the right-click, aimed at that spot, missed it three times. Now
    it is centred with Ctrl+C and clicked in the middle of the view."""
    eyes_on(monkeypatch)
    w = World([("dropship", 152.3, 17.1)] +
              [("marine", 148.0 + 0.4 * i, 16.0) for i in range(10)])
    w.groups["0"], w.groups["1"] = [0], list(range(1, 11))

    def ship():
        w.key("0")
        return True
    assert norway.men_into(w, "1", ship)
    assert w.units[0]["cargo"] == 8 and ("ctrl", "c") in w.combos
    w.key("0")
    assert norway.someone_aboard(w) and w.mode is None


def test_five_vultures_lay_mines_at_oslo_when_the_new_troops_come(monkeypatch):
    """The owner, after trial 60: when Norway gets its new troops, five
    Vultures go and lay mines at Oslo. Their way (their recording): the
    Vultures picked out of the troops by the camp, I and a click for each
    mine."""
    eyes_on(monkeypatch)
    cx, cy = norway.SPAWN_VIEW
    # (as in trial 62: the Vultures in the middle, a ring of marines round)
    troops = [("vulture", cx - 1.2 + 0.8 * (i % 3), cy - 0.8 + 0.8 * (i // 3))
              for i in range(9)] + \
        [("marine", cx - 3.5 + 0.5 * i, cy - 2.6) for i in range(14)] + \
        [("marine", cx - 3.5 + 0.5 * i, cy + 2.6) for i in range(14)]
    w, st = air_world(troops)
    st.landed |= {"Barracks", "Command Center"}
    st.army_keys = ["1", "2", "3"]
    step(w, st, norway.vultures_step, 100)
    assert "i" not in w.keys and st.mine_stage == "wait"    # not before they come
    w.t = norway.SPAWN_AT / trial.COUNTDOWN_RATE + 1
    # (since trial 72 the mines' work is done a step or two a turn, and this
    # loop waits half a second after every turn: 75 s here, where the three
    # long turns took 64 s)
    # (since trial 74 a fourth round looks at each Vulture's number of
    # mines once more, and orders nothing when none are left: 20 s more)
    step(w, st, norway.vultures_step, 115)
    assert w.kinds(st.vulture_key) == ["vulture"] * 5
    # the ring of marines round them was sent off to Finland first
    moves = [k for k, o in enumerate(w.orders) if o[0] == "move"
             and any(w.units[i]["kind"] == "marine" for i in o[1])]
    first_mine = next(k for k, o in enumerate(w.orders) if o[0] == "mine")
    assert moves and max(moves) < first_mine
    gone = {i for k in moves for i in w.orders[k][1] if w.units[i]["kind"] == "marine"}
    assert len(gone) >= 24
    mines = [o for o in w.orders if o[0] == "mine"]
    assert len(mines) == 15 and all(len(who) == 1 for what, who, where in mines)
    assert len({who for what, who, where in mines}) == 5            # each lays three
    assert len({(round(x, 1), round(y, 1)) for what, who, (x, y) in mines}) == 15
    for what, who, (x, y) in mines:                                 # by Oslo's beacon:
        assert 86 <= x <= 92.1 and 48.7 <= y <= 55                  # north and south of it
    assert st.mine_stage == "done"                                  # (trial 74: the spots)
    assert st.mines_laid == 15 and not st.mine_bad                  # each seen laid
    # none among the troops: looked for three times, then given up
    w, st = air_world([("marine", cx, cy), ("marine", cx + 1, cy)])
    st.landed |= {"Barracks", "Command Center"}
    w.t = norway.SPAWN_AT / trial.COUNTDOWN_RATE + 1
    step(w, st, norway.vultures_step, 60)
    assert st.mine_stage == "done" and "i" not in w.keys
    assert any("no Vultures found" in l for l in w.lines)


def test_a_vulture_is_told_by_its_picture():
    assert "vulture" in live.FRAME_KINDS
    t = Image.open(live.data_path(live.FRAME_KINDS["vulture"]))
    assert t.size == Image.open(live.data_path(live.FRAME_KINDS["scv"])).size


# ------------------------------------------------- after trial 61 (the owner)
def test_sweden_s_four_men_at_104_66_are_boxed(monkeypatch):
    """Trials 60 and 61: drawn with the Russia bot's camera the boxes lay
    two tiles too high; the one for the four men at 104, 66 held nobody
    (twice), and one man at 103, 15 was missed too. With the exact view
    every starting group's box holds its men."""
    eyes_on(monkeypatch)
    monkeypatch.setattr(live, "units_selected", lambda s: s.card == "move")
    m = trial.load_map()
    ship = next(a for a in m["slots"]["4"]["air"] if a["type"] == "Dropship")
    men = [(x / 32, y / 32) for x, y in m["slots"]["4"]["units"]
           if (x, y) != (ship["x"], ship["y"])]
    w = World([("marine", x, y) for x, y in men])
    boxed = set()
    for group in norway.start_groups(m):
        assert norway.box_start_group(w, group)
        boxed |= set(w.sel)
    left = [men[i] for i in range(len(men)) if i not in boxed]
    assert all(norway.in_denmark(x * 32, y * 32) for x, y in left)   # only Denmark's
    sweden = [i for i, (x, y) in enumerate(men) if 103 <= x <= 106 and 66 <= y <= 67]
    assert len(sweden) == 4 and set(sweden) <= boxed


def test_shetland_is_taken_after_finland_not_at_the_start(monkeypatch):
    """The owner, after trial 61: every marine to Finland first. Once it
    is clear the Dropship is fetched from where it starts; when Russia's
    Starport is down the smallest army key boards it, it unloads on
    Shetland's beacon, and the men attack the island's buildings."""
    import inspect
    steps = norway.norway_jobs(None, norway.State()).all
    src = inspect.getsource(norway.opening) + \
        "".join(inspect.getsource(j.turn_fn) for j in steps)
    assert "drop_on_shetland(" not in src
    eyes_on(monkeypatch)
    m = trial.load_map()
    d = next(a for a in m["slots"]["4"]["air"] if a["type"] == "Dropship")
    px, py = norway.SHIP_PICKUP
    men = [("marine", px - 3 + 0.5 * i, py + 2.0) for i in range(5)]
    w = World([("dropship", d["x"] / 32, d["y"] / 32)] + men +
              [("marine", 148.0 + 0.4 * i, 16.0) for i in range(12)])
    st = norway.State()
    st.army_keys, st.army_held = ["1", "2"], {"1": 12, "2": 5}
    w.groups["2"], w.groups["1"] = [1, 2, 3, 4, 5], list(range(6, 18))

    def run(seconds):
        end = w.t + seconds
        while w.t < end:
            norway.shetland_step(w, m, st)
            w.sleep(0.5)
    run(20)
    assert not w.orders and st.ship_stage == "wait"         # not before Finland
    st.finland_clear = True
    run(30)
    assert w.kinds(norway.SHIP_KEY) == ["dropship"]
    assert abs(w.units[0]["x"] - px) <= 2 and abs(w.units[0]["y"] - py) <= 2
    assert w.loaded == 0 and st.ship_stage == "flying"      # waits for the Starport
    st.port_gone = True
    run(12)
    assert w.loaded == 8                                    # the big key: eight get in
    assert sum(w.units[i]["inside"] for i in range(6, 18)) == 8
    what, who, where = [o for o in w.orders if o[0] == "unload"][-1]
    assert who == (0,)
    # on the island, by a click on the game screen (to half a tile)
    assert abs(where[0] - norway.SHETLAND[0] / 32) <= 0.6 and \
        abs(where[1] - norway.SHETLAND[1] / 32) <= 0.6
    assert not any(c[2] == "left" and w._on_minimap(c[0], c[1]) and k
                   for k, c in enumerate(w.clicks[-1:]))    # not on the minimap
    # there: out, and at the island's turret and depot
    out = [i for i in range(6, 18) if w.units[i]["inside"]]
    for k, i in enumerate(out):
        w.units[i].update(inside=False, x=63.0 + 0.3 * k, y=31.8)
    w.units[0]["cargo"] = 0                                 # all out
    run(norway.SHETLAND_TRIP + 2)
    attacks = [o for o in w.orders if o[0] == "attack"]
    assert len(attacks) == 3 and set(attacks[0][1]) == set(out)
    run(norway.SHETLAND_EVERY + 6)
    assert st.ship_stage == "done"
    # the Dropship is saved: it flies home to the other Dropships
    assert any("flies home" in l for l in w.lines)
    rx, ry = norway.DROP_RALLY
    assert abs(w.units[0]["x"] - rx) <= 3 and abs(w.units[0]["y"] - ry) <= 3
    # nobody gets aboard: tried three times, then given up
    w = World([("dropship", d["x"] / 32, d["y"] / 32)])
    st = norway.State()
    st.army_keys, st.army_held, st.finland_clear, st.port_gone = ["1"], {"1": 3}, True, True
    w.groups["1"] = []
    end = w.t + 120
    while w.t < end:
        norway.shetland_step(w, m, st)
        w.sleep(0.5)
    assert st.ship_stage == "done" and st.ship_tries == norway.SHIP_TRIES
    assert any("nobody got aboard" in l for l in w.lines)


def test_a_transports_passengers_are_counted_on_its_card():
    """Trial 64: twelve men were told to board the Shetland Dropship, one
    was in after 6 s, and it left with him alone. The pictures on its
    card say how many are aboard (an empty one shows only its armour)."""
    import os
    for n in (0, 1, 3, 4):
        pic = Image.open(os.path.join(os.path.dirname(__file__), "data",
                                      f"cargo_{n}.jpg"))
        assert live.cargo_count(pic) == n
    assert live.cargo_count(None) == 0


def test_who_is_aboard_is_named_and_a_tank_takes_four_seats():
    """Trial 71: a Dropship with seven marines aboard was given three
    tanks six times over; a tank takes four seats, and none went in. The
    passengers on a Dropship's card are the same small pictures as a
    selection's, so they are named the same way (here on three of the
    game's own cards, five aboard laid out three and two), and the seats
    are counted by kind."""
    import os
    data = os.path.join(os.path.dirname(__file__), "data")
    card = lambda name: Image.open(os.path.join(data, name)).convert("RGB")
    eight = card("cargo_8_elite_trial71.png")
    assert live.cargo_kinds(eight) == ["marine", "kerrigan"] + ["marine"] * 6
    assert live.cargo_seats(eight) == 8
    five = card("cargo_5_trial71.png")
    assert live.cargo_kinds(five) == ["marine"] * 5 and live.cargo_seats(five) == 5
    seven = card("cargo_7_trial71.png")
    assert live.cargo_count(seven) == 7 and live.cargo_seats(seven) == 7
    # no Dropship card with a tank aboard has been seen yet: one is made
    # from a real one, a tank's small picture (from the same game's
    # selection) put in the first place of the five-man card
    tank = card("tank_picture_trial71.png")
    made = five.copy()
    made.paste(tank, live._cargo_places(np.asarray(five).astype(int))[0][:2])
    assert live.cargo_kinds(made) == ["tank"] + ["marine"] * 4
    assert live.cargo_seats(made) == 8                  # full, with five aboard
    assert live.cargo_kinds(None) == [] and live.cargo_seats(None) == 0


def test_a_dropship_with_no_room_for_a_tank_is_not_given_one(monkeypatch):
    """Trial 71: the tanks by a Dropship with seven aboard were boxed and
    sent at it again and again. Now a tank is only sent where four seats
    are free; the body that was tanks alone is left for a Dropship with
    room for a while, and the loading is not taken for missed clicks."""
    eyes_on(monkeypatch)
    fx, fy = norway.HOME_FIELD
    w, st = field_world(ships=2, men=0,
                        extra=[("tank", fx - 1.5 + 0.7 * i, fy - 0.5) for i in range(3)])
    ships = [i for i, u in enumerate(w.units) if u["kind"] == "dropship"]
    w.units[ships[0]].update(cargo=7, aboard=["marine"] * 7)
    load_until_done(w, st, seconds=20)
    first, second = (w.units[i] for i in ships)
    assert first.get("aboard") == ["marine"] * 7                    # no tank tried in
    assert not any(who and w.units[who[0]]["kind"] == "tank" and
                   abs(where[0] - first["x"]) < 0.5 and abs(where[1] - first["y"]) < 0.5
                   for who, where in w.boardings)
    assert second.get("aboard") == ["tank", "tank"] and second["seats"] == 8
    assert st.load_aim == 0 and not any("filled no Dropship" in l for l in w.lines)
    assert st.tanks_skipped >= 1


def test_a_dropship_full_of_tanks_is_sent_to_the_full_ones(monkeypatch):
    """Two tanks aboard fill a Dropship though its card shows only two
    pictures."""
    eyes_on(monkeypatch)
    w, st = field_world(ships=1, men=6)
    ship = next(u for u in w.units if u["kind"] == "dropship")
    ship.update(cargo=2, aboard=["tank", "tank"], seats=8)
    load_until_done(w, st, seconds=10, full=1)
    assert st.sent_full == 1 and ship["cargo"] == 2              # nobody more was put in


def test_the_shetland_dropship_waits_until_it_is_full(monkeypatch):
    eyes_on(monkeypatch)
    m = trial.load_map()
    st = norway.State()
    st.finland_clear = st.port_gone = True
    st.army_keys, st.army_held = ["1"], {"1": 12}
    st.ship_stage, st.ship_next, st.ship_tries = "boarding", 0.0, 1
    w = World([("dropship", 151.0, 18.5)])
    w.groups["0"] = [0]
    aboard = iter([1, 3, 6, 8, 8, 8])
    monkeypatch.setattr(live, "cargo_count", lambda s: next(aboard))
    w.units[0]["cargo"] = 8
    looks = 0
    while st.ship_stage == "boarding" and w.t < 60:
        norway.shetland_step(w, m, st)
        w.sleep(0.5)
        looks += 1
    assert st.ship_stage == "over"                          # gone once full,
    assert w.t >= 3 * norway.SHIP_POLL                      # not with one man
    assert any("unload 8 men" in l for l in w.lines)


def test_the_mines_go_by_the_beacon_as_it_is_seen_on_ground_seen_free():
    """The owner: close round the beacon, not on it (trial 65). Trial 66:
    the beacon stood 70 pixels from where the map has it and every click
    fell on the rocks beside it; the spots are taken from the beacon as it
    is seen on the screen. Trial 74 ("Most of the spider mines failed
    planting in Oslo"): of the ring's first ten clicks four fell on
    rocks, four on the beacon, one on our depot and one on a Dropship of
    ours; the spots are now ground seen bare in its pictures."""
    mid = (900, 420)
    pts = [norway.mine_point(mid, n) for n in range(len(norway.MINE_SPOTS))]
    assert len(set(pts)) == len(pts) >= 15
    for x, y in pts:
        dx, dy = x - mid[0], y - mid[1]
        assert abs(dx) > 106 or abs(dy) > 63                    # not on the beacon
        assert not (-320 <= dx <= -120 and -80 <= dy <= 90)     # nor on our depot
        assert not (dx >= 115 and -110 <= dy <= 80)             # nor the rocks east,
        assert not (-283 <= dx <= -83 and dy >= 113)            # south-west
        assert not (dx <= -233 and dy <= -62)                   # and north-west
        assert (dx + 25) ** 2 + (dy + 195) ** 2 > 60 ** 2       # nor the Dropship
        assert norway.in_free_area(x, y, 5)                     # on the view
    assert pts[0] == (835, 338) and pts[1] == (986, 282)        # (laid there, trial 74)
    for a in range(len(pts)):                                   # a tile apart or nearly
        for b in range(a):
            assert abs(pts[a][0] - pts[b][0]) + abs(pts[a][1] - pts[b][1]) >= 70


def on_screen(name, at):
    import os
    img = Image.new("RGB", tuple(live.SCREEN))
    img.paste(Image.open(os.path.join(os.path.dirname(__file__), "data", name)), at)
    return img


def test_things_are_found_on_the_screen_by_how_they_look():
    """The owner, after trial 66: aim at what is seen. A selected
    Dropship by its green ring (the bot had clicked 40 pixels above it and
    nobody ever boarded), Oslo's beacon by its lights, and the game's
    error line."""
    pic = on_screen("ring_dropship.jpg", (700, 250))
    x, top, w = live.selected_ring(pic, (966, 424))
    assert abs(x - 971) <= 3 and abs(top - 439) <= 6 and 100 <= w <= 120
    assert live.selected_ring(Image.new("RGB", tuple(live.SCREEN)), (966, 424)) is None
    assert not live.error_line(pic) and live.beacon_seen(pic) is None
    pic = on_screen("oslo_beacon_error.jpg", (700, 300))
    bx, by = live.beacon_seen(pic)
    assert abs(bx - 888) <= 16 and abs(by - 417) <= 12
    assert live.error_line(pic)
    assert not live.error_line(on_screen("oslo_beacon.jpg", (700, 300)))


def test_a_refused_mine_is_tried_on_the_next_spot(monkeypatch):
    eyes_on(monkeypatch)
    w, st = air_world([("vulture", 88.0, 50.0)])
    w.groups["6"] = [0]
    st.vulture_key, st.vulture_count = "6", 1
    seen = iter([False, True])              # before: no error; after the click: one
    monkeypatch.setattr(live, "error_line", lambda s: next(seen, False))
    assert norway.lay_mines(w, st, 0) == 1 and st.mine_refused == 1
    mines = [o for o in w.orders if o[0] == "mine"]
    bx = norway.OSLO_BEACON[0]
    assert len(mines) == 2 and mines[1][2][0] - bx > mines[0][2][0] - bx + 0.3
    assert st.mine_bad == {0} and st.mine_last[0][0] == 1   # (the refused spot: never again)


def test_shetland_s_second_attack_spares_our_own_factory(monkeypatch):
    """Trial 66: the turret and depot were down, our Factory had landed
    where the island's soldiers had stood, and the second attack's click
    fell on it: our men shot their own Factory. Only what still shows in
    the island owner's colour is attacked."""
    eyes_on(monkeypatch)
    m = trial.load_map()
    tx, ty = norway.SHETLAND[0] / 32, norway.SHETLAND[1] / 32
    w = World([("marine", tx, ty), ("marine", tx + 0.7, ty + 0.4)])
    monkeypatch.setattr(live, "slot_at", lambda pic, x, y, slot: 0)
    assert not norway.attack_on_shetland(w, m)
    assert not [o for o in w.orders if o[0] == "attack"]
    assert any("nothing of the island's owner is left" in l for l in w.lines)
    turret = [t for t in norway.shetland_buildings(m) if t[0] == "Missile Turret"][0]
    monkeypatch.setattr(live, "slot_at", lambda pic, x, y, slot:
                        12 if (x, y) == turret[1:] else 0)
    assert norway.attack_on_shetland(w, m)
    assert len([o for o in w.orders if o[0] == "attack"]) == 1


def field_world(ships=2, men=16, extra=()):
    fx, fy = norway.HOME_FIELD
    rx, ry = norway.DROP_RALLY
    units = list(extra) + \
        [("dropship", rx + 1.3 * (i % 3), ry + 1.2 * (i // 3)) for i in range(ships)] + \
        [("marine", fx - 2 + 0.5 * (i % 6), fy - 1 + 0.5 * (i // 6)) for i in range(men)]
    w, st = air_world(units)
    w.groups["5"] = [i for i, u in enumerate(w.units) if u["kind"] == "dropship"]
    st.drop_key, st.drop_count = "5", ships
    return w, st


def load_until_done(w, st, seconds=30, full=None):
    """Loading steps as the game loop gives them, until `full` Dropships
    have been sent off (or nothing is left to do at the field). How long
    it took."""
    start, idle = w.t, 0
    while w.t - start < seconds and idle < 3 and (full is None or st.sent_full < full):
        acted = norway.load_step(w, st)
        idle = 0 if acted or st.load_next else idle + 1
        wait = norway.LOAD_PAUSE if acted else norway.LOAD_IDLE
        if not acted and st.load_next is not None:
            wait = max(0.05, min(wait, st.load_next + 0.05 - w.t))
        w.sleep(wait)
    return w.t - start


def test_men_are_boxed_where_they_are_seen_and_sent_into_a_dropship(monkeypatch):
    """The owner's way (their recording; trials 67 and 68). One look
    shows the Dropships at the field and the men; a Dropship is picked by
    a click on its body and its card read; the men nearest it are boxed
    (a box only round men seen) and right-clicked onto it. A full one
    flies off to the full ones' place. Two Dropships in a few seconds."""
    eyes_on(monkeypatch)
    w, st = field_world(ships=2, men=16, extra=[("scv", norway.HOME_FIELD[0], norway.HOME_FIELD[1] + 1.5)])
    assert norway.load_step(w, st)
    ships = [u for u in w.units if u["kind"] == "dropship"]
    assert max(u.get("cargo") or 0 for u in ships) == 8             # one filled at once
    took = load_until_done(w, st, full=2)
    assert sorted(u.get("cargo") or 0 for u in ships) == [8, 8]
    assert st.sent_full == 2 and took < 10, took
    assert all(abs(u["x"] - norway.FULL_SPOT[0]) < 2 for u in ships)
    assert not w.units[0]["inside"]                                  # the SCV stays
    # no picture of a Dropship was clicked to pick it: it is picked on the screen
    assert not any(c[2] == "left" and c[1] > 880 and c[0] > 600 for c in w.clicks)
    # every box held men: none was dragged over empty ground
    assert w.boxes and all(n for box, n in w.boxes)
    assert sum("Dropships full" in l for l in w.lines) >= 1


def test_the_panel_is_read_only_once_it_shows_the_new_selection(monkeypatch):
    """Trial 69: the panel was read a tenth of a second after each click,
    when it still showed the old selection. Dropships that had been
    picked, and were full, counted as misses ("7 Dropships seen; 7 clicks
    missed", step after step), and none was ever sent off. With the
    screen showing each new selection a fifth of a second late, as the
    game may, every Dropship is still read rightly, filled and sent off."""
    eyes_on(monkeypatch)
    w, st = field_world(ships=3, men=30)
    w.lag = 0.2
    took = load_until_done(w, st, seconds=60, full=3)
    ships = [u for u in w.units if u["kind"] == "dropship"]
    assert st.sent_full == 3 and [u["cargo"] for u in ships] == [8, 8, 8], took
    assert st.load_misses == 0
    assert not any("missed" in l for l in w.lines)
    assert all(n for box, n in w.boxes)


def test_twelve_dropships_are_loaded_fast(monkeypatch):
    """The owner: Orange needs to load its units really fast. Ninety-six
    men at the field and twelve Dropships beside them: all aboard and the
    twelve sent off in well under a minute of the bot's own time."""
    eyes_on(monkeypatch)
    fx, fy = norway.HOME_FIELD
    rx, ry = norway.DROP_RALLY
    units = [("dropship", rx + 1.3 * (i % 4), ry - 1.5 + 1.2 * (i // 4)) for i in range(12)] + \
        [("marine", fx - 7 + 0.55 * (i % 14), fy - 2.2 + 0.6 * (i // 14)) for i in range(96)]
    w, st = air_world(units)
    w.groups["5"] = list(range(12))
    st.drop_key, st.drop_count = "5", 12
    took = load_until_done(w, st, seconds=90, full=12)
    assert st.sent_full == 12 and took < 40, (st.sent_full, took)
    assert all(u["inside"] for u in w.units if u["kind"] == "marine")
    assert all(n for box, n in w.boxes)


def test_fighters_in_the_box_are_not_what_is_sent(monkeypatch):
    """Trial 68: fighters hover over the field and come first in the
    panel. The box was cut down to "the first picture that is not an
    SCV, a Dropship or a Vulture" and its kind: three fighters were sent
    at a Dropship eleven times and nobody boarded. Now every picture is
    named and only those who can board stay selected."""
    eyes_on(monkeypatch)
    fx, fy = norway.HOME_FIELD
    w, st = field_world(ships=1, men=9, extra=[("fighter", fx - 1.5 + 0.6 * i, fy - 0.5)
                                              for i in range(3)])
    load_until_done(w, st)
    ship = next(u for u in w.units if u["kind"] == "dropship")
    assert ship["cargo"] == 8 and st.sent_full == 1
    assert w.boardings and all(w.units[i]["kind"] == "marine"
                               for who, where in w.boardings for i in who)


def test_no_box_is_dragged_where_no_men_are_seen(monkeypatch):
    """The owner, after trial 68: the bot looks at the game screen and
    boxes its troops only where it sees them."""
    eyes_on(monkeypatch)
    w, st = field_world(ships=2, men=0)
    assert not norway.load_step(w, st)
    assert w.boxes == []
    # far-off places too: nothing seen, no box
    w, st = air_world([("fighter", 109.0, 40.0), ("fighter", 110.0, 40.5)])
    assert not norway.call_men(w, st, Minimap(w, ("fighter",)), "pic")
    assert w.boxes == [] or all(n for box, n in w.boxes)
    assert not [o for o in w.orders if o[0] == "move"]              # fighters are left
    assert any("none who can board" in l for l in w.lines)
    w.sleep(5)
    before = len(w.clicks)
    assert not norway.call_men(w, st, Minimap(w, ("fighter",)), "pic")
    assert len(w.clicks) == before                  # and not looked at again so soon


class Minimap:
    """Stands in for the minimap watcher: our units still on the ground."""
    def __init__(self, w, kinds=("marine",)):
        self.w, self.kinds = w, kinds

    def units(self, picture):
        return {live.to_drawn(u["x"] * 32, u["y"] * 32) for u in self.w.units
                if u["kind"] in self.kinds and not u["inside"]}


def test_men_elsewhere_in_the_north_are_called_to_the_field(monkeypatch):
    """The owner, trial 67, and their recording: the bot looks for its
    units all over the north and brings them to where the Dropships are;
    the men on Shetland are left alone. Trial 68: only men it sees are
    boxed, and only those who can board are sent."""
    eyes_on(monkeypatch)
    oslo = [("marine", 96.0 + 0.5 * (i % 4), 44.0 + 0.5 * (i // 4)) for i in range(8)]
    shetland = [("marine", 66.0 + 0.5 * i, 34.0) for i in range(4)]
    field = [("marine", norway.HOME_FIELD[0] + 0.5 * i, norway.HOME_FIELD[1]) for i in range(4)]
    w, st = air_world(oslo + shetland + field + [("fighter", 97.0, 45.5)])
    places = norway.men_places(Minimap(w), "pic", st)
    assert all(x >= 80 for x, y, n in places)                        # not Shetland
    assert norway.call_men(w, st, Minimap(w), "pic")
    moved = {i for o in w.orders if o[0] == "move" for i in o[1]}
    assert moved == set(range(8))       # Oslo's men; not Shetland's, the field's or the fighter
    assert all(abs(o[2][0] - norway.HOME_FIELD[0]) <= 2 for o in w.orders if o[0] == "move")
    assert all(n for box, n in w.boxes)                              # no empty box
    assert any("men seen at" in l and "sent to the field" in l for l in w.lines)


def test_vultures_are_taken_by_their_pictures_though_aircraft_hover_over_them(monkeypatch):
    """Trial 67: the Ctrl+click on the game screen fell on aircraft
    hovering over the camp and no Vultures were found. Now the Vultures
    are kept by a Ctrl+click on a Vulture's picture in the selection."""
    eyes_on(monkeypatch)
    cx, cy = norway.SPAWN_VIEW
    troops = [("vulture", cx - 1.2 + 0.8 * (i % 3), cy - 0.8 + 0.8 * (i // 3))
              for i in range(6)] + \
        [("marine", cx - 1.0 + 0.5 * i, cy - 0.5) for i in range(6)]
    w, st = air_world(troops)
    st.vulture_key = "6"
    n = norway.take_vultures(w, st)
    assert n == 5 and w.kinds("6") == ["vulture"] * 5
    assert not any(c[2] == "ctrl" and c[1] < 700 for c in w.clicks)     # none on the game screen


# ----------------------------------------------------- the massing cycle
class Ears:
    """Stands in for the chat reader: lines queued by the test."""
    def __init__(self):
        self.queue, self.places = [], None

    def dead(self):
        return False

    def listen(self, picture, clock):
        return True

    def lines(self, clock):
        out, self.queue = self.queue, []
        return [(clock, c, t) for c, t in out]

    def orders(self, clock):
        return []

    def trouble(self):
        return None


class Allies:
    """Russia's troops on the minimap, and his (`foe`) if any are put there."""
    def __init__(self, tiles, foes=()):
        self.px = {live.to_drawn(x * 32, y * 32) for x, y in tiles}
        self.foe = {live.to_drawn(x * 32, y * 32) for x, y in foes}

    def others(self, picture, slots):
        out = set(self.px) if norway.RUSSIA[0] in slots else set()
        if set(slots) & set(trial.AXIS):
            out |= self.foe
        return out


def test_the_word_to_go_is_an_order_or_russia_s_gone_east(monkeypatch):
    """The owner: Norway goes on "@N drop <city>", or when Russia says
    "gone east" or "gone balks" (not at the 30 seconds' warning)."""
    m = trial.load_map()
    assert norway.heard_go(m, "@N drop Berlin") == ("Berlin 1000", "order")
    assert norway.heard_go(m, "@n drop warsaw!")[0] == "Warsaw 200"
    # (trial 75: Russia's word names no city; the drop goes to its battle)
    assert norway.heard_go(m, "gone east") == (norway.BATTLE, "gone east")
    assert norway.heard_go(m, "gone balks") == (norway.BATTLE, "gone balks")
    assert norway.heard_go(m, "gone east in 30 seconds") is None
    assert norway.heard_go(m, "@R hit east") is None
    assert norway.heard_go(m, "@N drop nowhereland") is None
    # heard from an ally, not from an enemy
    w = World([])
    st = norway.State()
    st.ears = Ears()
    st.ears.queue = [("red", "Someone: gone east")]
    norway.hear(w, m, st, "pic")
    assert st.go is None
    w.sleep(1)
    st.ears.queue = [("brown", "Someone: gone east")]
    norway.hear(w, m, st, "pic")
    assert st.go[0] == norway.BATTLE and st.go[2] == "gone east"


def test_an_ally_is_known_by_name_once_seen_in_an_ally_s_colour():
    """Trial 69: the reader gave the same ally's name as brown in one line
    and red in the next, and the orders read as red were not obeyed. The
    name is surer than its colour."""
    m = trial.load_map()
    w, st = World([]), norway.State()
    st.ears = Ears()
    st.ears.queue = [("red", "Stranger: @N drop Berlin")]
    norway.hear(w, m, st, "pic")
    assert st.go is None                                # never seen as an ally
    w.sleep(1)
    st.ears.queue = [("brown", "Comrade: gone east in 30 seconds")]
    norway.hear(w, m, st, "pic")
    assert st.go is None and "comrade" in st.ally_names
    w.sleep(1)
    st.ears.queue = [("red", "Comrade: @N drop Warsaw")]   # the colour misread
    norway.hear(w, m, st, "pic")
    assert st.go[0] == "Warsaw 200" and st.go[2] == "order"
    w.sleep(1)
    st.ears.queue = [("red", "Stranger: @N drop Berlin")]
    norway.hear(w, m, st, "pic")
    assert st.go[0] == "Warsaw 200"                     # still not an ally


def test_an_order_is_obeyed_by_the_colour_on_the_screen_not_the_reader_s_word():
    """Trial 73: the owner wrote "gone east" and "@N drop Berlin". The
    reader called his brown name orange, and both were dropped. Whose
    line it is is read off the screen: the name's own pixels."""
    from tests.test_chat import BROWN, RED, Reader, chat_rows
    m = trial.load_map()
    w, st = World([]), norway.State()
    row = norway.team_rules.ROW_LETTERS
    reader = Reader(
        {"orders": [], "lines": [
            {"row": row[7], "colour": "orange", "text": "Pattaka: gone east"}]},
        {"orders": [], "lines": [
            {"row": row[6], "colour": "orange", "text": "Pattaka: gone east"},
            {"row": row[7], "colour": "brown", "text": "Hekta: @N drop Warsaw"}]},
        {"orders": [], "lines": [
            {"row": row[7], "colour": "orange", "text": "Pattaka: @N drop Warsaw"}]})
    st.ears = norway.team_rules.ChatEars(reader, clock=w.now, background=False)
    norway.hear(w, m, st, chat_rows({7: BROWN}, whole=True))
    assert st.go[0] == norway.BATTLE and st.go[2] == "gone east"
    assert "chat [brown; read as orange] Pattaka: gone east" in w.lines
    # an enemy's line stays the enemy's, though the reader calls it brown
    st.go = None
    w.sleep(1)
    norway.hear(w, m, st, chat_rows({6: BROWN, 7: RED}, whole=True))
    assert st.go is None and len(reader.sent) == 2
    assert "chat [red; read as brown] Hekta: @N drop Warsaw" in w.lines
    assert st.ally_names == {"pattaka"}
    # the ally's next order, written when those lines have gone
    w.sleep(1)
    norway.hear(w, m, st, chat_rows({}, whole=True))
    w.sleep(1)
    norway.hear(w, m, st, chat_rows({7: BROWN}, whole=True))
    assert st.go[0] == "Warsaw 200" and st.go[2] == "order"
    assert len(reader.sent) == 3


def test_what_the_reader_read_is_collected_without_a_picture():
    """While a game is played the chat is looked at by the reader's own
    watcher; the bot only collects, wherever it has a moment."""
    from tests.test_chat import BROWN, Reader, chat_rows
    m = trial.load_map()
    w, st = World([]), norway.State()
    reader = Reader({"orders": [], "lines": [
        {"row": norway.team_rules.ROW_LETTERS[7], "colour": "red",
         "text": "Pattaka: @N drop Berlin"}]}, RuntimeError("no answer"))
    st.ears = ears = norway.team_rules.ChatEars(reader, clock=w.now, background=False)
    watch = norway.team_rules.ChatWatch(ears, None, w.now)
    norway.heard(w, m, st)
    assert st.go is None and w.lines == []
    assert watch.look(lambda: chat_rows({7: BROWN}))    # (the watcher's own look)
    norway.heard(w, m, st)
    assert st.go[0] == "Berlin 1000" and st.go[2] == "order"
    norway.heard(w, m, st)
    assert len([line for line in w.lines if line.startswith("chat [")]) == 1
    # a call that failed is told in the log, once
    w.sleep(3)
    assert watch.look(lambda: chat_rows({}))
    assert watch.look(lambda: chat_rows({7: BROWN}))
    norway.heard(w, m, st)
    norway.heard(w, m, st)
    assert [line for line in w.lines if "failed" in line] == \
        ["chat reader: 1 call has failed, the last with RuntimeError"]
    st.ears = None
    norway.heard(w, m, st)                              # no reader: nothing to do


def test_a_word_counts_from_when_it_was_written():
    """The chat is read by its own watcher while the bot is busy: the
    wait after "gone east", and a word's lapsing, are counted from the
    look that showed the line, not from when the bot got round to it."""
    from tests.test_chat import BROWN, Reader, chat_rows
    m = trial.load_map()
    w, st = World([]), norway.State()
    row = norway.team_rules.ROW_LETTERS[7]
    reader = Reader(
        {"orders": [], "lines": [
            {"row": row, "colour": "brown", "text": "Pattaka: gone east"}]},
        {"orders": [], "lines": [
            {"row": row, "colour": "brown", "text": "Pattaka: gone balks"}]})
    st.ears = ears = norway.team_rules.ChatEars(reader, clock=w.now, background=False)
    watch = norway.team_rules.ChatWatch(ears, None, w.now)
    written = w.now()
    assert watch.look(lambda: chat_rows({7: BROWN}))
    w.sleep(6)                                          # (the bot is busy)
    norway.heard(w, m, st)
    assert st.go == (norway.BATTLE, written, "gone east")
    assert any("(written 6 s ago)" in line for line in w.lines)
    # a line the bot only gets to when it is too old is not obeyed
    st.go = None
    assert watch.look(lambda: chat_rows({}))
    assert watch.look(lambda: chat_rows({7: BROWN}))
    w.sleep(norway.GO_STALE + 5)
    norway.heard(w, m, st)
    assert st.go is None
    assert any("too old to obey" in line for line in w.lines)


def test_a_word_is_taken_in_at_the_cut_points_of_the_work_at_home():
    """Trial 73: a word was known only when the loop came round to the
    chat's own job. It is taken in at the cut points of the Dropships'
    work at home too, and one that can be obeyed at once ends that work
    there (it comes before any other work on the Dropships)."""
    m = trial.load_map()

    def state(lines, wants_cut=False):
        w, st = World([]), norway.State()
        st.ears = Ears()
        st.ears.queue = list(lines)
        st.jobs = types.SimpleNamespace(ctx=types.SimpleNamespace(mapdata=m),
                                        wants_cut=lambda: wants_cut)
        st.men_aboard, st.drop_count = True, 3          # (a drop could leave)
        return w, st
    order, gone = ("brown", "Someone: @N drop Berlin"), ("brown", "Someone: gone east")
    # an ally's order: known at the cut point, and the turn ends there
    w, st = state([order])
    assert norway.go_ready(w, st) is False
    assert norway.cut_here(w, st) is True
    assert st.go[0] == "Berlin 1000" and norway.go_ready(w, st)
    assert any("came during the work at home" in line for line in w.lines)
    assert norway.cut_here(w, st) is False              # (heard before: not again)
    # Russia's word waits for its hit: known, and the work goes on
    w, st = state([gone])
    assert norway.cut_here(w, st) is False and st.go[2] == "gone east"
    # an enemy's line: nothing
    w, st = state([("red", "Someone: @N drop Berlin")])
    assert norway.cut_here(w, st) is False and st.go is None
    # nobody aboard yet: the order is known, the loading goes on
    w, st = state([order])
    st.men_aboard = False
    assert norway.cut_here(w, st) is False and st.go[0] == "Berlin 1000"
    # the chooser's own cut is as it was
    w, st = state([], wants_cut=True)
    assert norway.cut_here(w, st) is True and st.go is None
    # a step called alone (no chooser) is never cut and hears nothing
    w, st = state([order])
    st.jobs = None
    assert norway.cut_here(w, st) is False
    assert st.go is None and st.ears.queue == [order]
    # no reader at all
    w, st = state([])
    st.ears = None
    assert norway.cut_here(w, st) is False


def cycle_world(monkeypatch):
    eyes_on(monkeypatch)
    rx, ry = norway.DROP_RALLY
    w = World([("dropship", rx + 0.5 * i, ry) for i in range(3)] +
              [("marine", 100.0, 100.0) for _ in range(16)] +
              [("scv", rx + 1.0, ry + 2.0), ("scv", rx + 1.6, ry + 2.0)])
    for i in (0, 1):
        w.units[i]["cargo"] = 8
    for u in w.units[3:19]:
        u["inside"] = True
    w.groups["5"], w.groups["9"] = [0, 1, 2], [19, 20]
    w.groups["1"] = []
    st = norway.State()
    st.drop_key, st.drop_count, st.drop_full = "5", 3, {0, 1}
    st.drop_stage, st.army_keys = "loading", ["1"]
    st.scv_count, st.depots_ordered = 2, True
    return w, st


def test_on_the_word_the_dropships_unload_in_front_of_russia_s_men_and_come_home(monkeypatch):
    """The owner: drop right at the front where Russia attacks, next to
    the enemy; then back to Finland to be filled again. Trial 74 (the
    owner, 11 December 2026): "in front of Russia's men", where its army
    is attacking; until it meets his, the Dropships "leave with the army
    and hold over it" (the whole of that: tests/test_norway_trial74.py);
    while no army of Russia's is seen, the word waits."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    berlin = trial.place(m, "Berlin 1000")
    bx, by = berlin["x"] / 32, berlin["y"] / 32
    # Russia's army: its mass at Smolensk, its foremost men by Warsaw
    front = [(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)]
    mass = [(160 + (i % 6), 76 + (i // 6)) for i in range(30)]
    allies = Allies([])
    st.go = (norway.BATTLE, w.t - norway.GO_DELAY, "gone east")
    for _ in range(3):                                  # no army of Russia's seen:
        norway.cycle_step(w, allies, m, st, "pic")      # the word waits, no input spent
        w.sleep(norway.GO_RETRY)
    assert not w.orders and st.go is not None
    assert sum("waits: Russia's army is not seen on the minimap" in l for l in w.lines) == 1
    allies.px = Allies(front + [(150 + i // 8, 74 + i % 8) for i in range(200)]).px
    norway.cycle_step(w, allies, m, st, "pic")          # its army, not yet by his: they
    assert st.cycle == "with" and st.go is None         # leave with it, the men aboard
    assert [o[0] for o in w.orders] == ["move"] and all(u["inside"] for u in w.units[3:19])
    allies.foe = {live.to_drawn(x * 32, y * 32) for x, y in HIS_BY_WARSAW}
    w.sleep(norway.WITH_LOOK_EVERY)
    norway.drop_reflex_step(w, allies, m, st, "pic")    # its army meets his: they unload
    what, who, (x, y) = [o for o in w.orders if o[0] == "unload"][-1]
    assert set(who) == {0, 1, 2}
    assert 123.5 <= x <= 126.5 and abs(y - 91) <= 1.5   # ahead of Russia's men (130 to 133),
    assert ((x - bx) ** 2 + (y - by) ** 2) ** 0.5 > 15  # in among his (125 to 126.4); not on Berlin
    assert st.cycle == "out" and st.go is None
    assert any("in front of Russia's men" in l for l in w.lines)
    assert not any(u["inside"] for u in w.units)        # the men are out
    # then home, and loading again
    w.sleep(60)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "back" and [o for o in w.orders if o[0] == "move"]
    w.sleep(60)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "home" and st.drop_full == set() and st.drop_stage == "making"
    assert any("fly home" in l for l in w.lines)
    # an order names the city: at once; with none of Russia's near, on the city
    w, st = cycle_world(monkeypatch)
    st.go = ("London 400", w.t, "order")
    norway.cycle_step(w, Allies(mass), m, st, "pic")
    london = trial.place(m, "London 400")
    what, who, (x, y) = w.orders[-1]
    assert what == "unload" and abs(x - london["x"] / 32) <= 2.5 and \
        abs(y - london["y"] / 32) <= 2.5
    # nothing loaded: nobody goes
    w, st = cycle_world(monkeypatch)
    st.drop_full = set()
    st.go = ("London 400", w.t, "order")
    norway.cycle_step(w, Allies(mass), m, st, "pic")
    assert not w.orders


def test_only_the_loaded_dropships_fly_and_an_order_is_obeyed_at_once(monkeypatch):
    """Trial 69: three orders in a row were not carried out, because the
    bot's own count of full Dropships stood at none; and the one drop
    took every Dropship, empty ones too. Now the loaded ones go, from
    their own place; an ally's order is obeyed at once with whoever is
    aboard; and a word that cannot be acted on yet stands."""
    m = trial.load_map()
    eyes_on(monkeypatch)
    fx, fy = norway.FULL_SPOT
    rx, ry = norway.DROP_RALLY
    front = Allies([(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)])

    def world(full, part):
        w = World([("dropship", fx + 0.8 * i, fy) for i in range(full)] +
                  [("dropship", rx + 0.8 * i, ry) for i in range(2)] +
                  [("marine", 100.0, 100.0) for _ in range(8 * full + part)])
        for i in range(full):
            w.units[i]["cargo"] = 8
        w.units[full]["cargo"] = part
        for u in w.units[full + 2:]:
            u["inside"] = True
        w.groups["5"] = list(range(full + 2))
        st = norway.State()
        st.drop_key, st.drop_count, st.sent_full = "5", full + 2, full
        return w, st
    # two full ones at their place, two with room at the field
    w, st = world(full=2, part=0)
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, front, m, st, "pic")
    what, who, where = w.orders[-1]
    assert what == "unload" and set(who) == {0, 1}      # the empty ones stay
    assert st.cycle == "out" and any("2 loaded Dropships fly" in l for l in w.lines)
    # none counted full, but men are aboard: the order is still obeyed
    w, st = world(full=0, part=5)
    st.men_aboard = True
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, front, m, st, "pic")
    assert w.orders and w.orders[-1][0] == "unload" and st.cycle == "out"
    # nobody aboard at all: the word stands until someone is
    w, st = world(full=0, part=0)
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, front, m, st, "pic")
    assert not w.orders and st.go is not None and st.cycle == "home"


def test_russia_s_troops_are_told_from_the_land_on_the_minimap():
    """Trial 69: taken loosely, Russia's brown also fits the grey-brown of
    the land drawn on the minimap; the ten such pixels nearest Berlin lay
    in Denmark, and the Dropships were sent there. On the game's own
    first picture: by Russia's own colour, none lies west of Russia."""
    m = trial.load_map()
    pic = on_screen("minimap_trial69.png", (live.DRAWN["left"] - 4, live.DRAWN["top"] - 4))
    side = m["slots"][norway.SLOT]
    watch = live.Watch(pic, side["structures"], side["units"])
    west = lambda px: [p for p in px if live.from_drawn(*p)[0] / 32 < 125]
    assert len(west(watch.others(pic, norway.RUSSIA))) > 100     # the land
    russia = watch.russia(pic)
    assert len(russia) > 2000 and not west(russia)
    (x, y), seen = norway.drop_point(watch, pic, m, "Berlin 1000")
    assert seen and x > 125                             # by Russia's troops, not in Denmark


def test_the_panel_corners_are_not_the_game(monkeypatch):
    """Trial 69: the yellow of the Alliances button over the minimap was
    taken for a man and a box dragged over it eight times; each time the
    Alliances window opened over the game. Nothing is seen there, and no
    box reaches there."""
    assert live.men_seen(on_screen("hud_corner.jpg", (0, 680))) == []
    assert live.on_hud(55, 741) and live.on_hud(222, 750) and not live.on_hud(700, 400)
    for pts in ([(55, 741)], [(60, 690), (200, 650)], [(300, 720), (500, 700)],
                [(1700, 740), (1500, 600)]):
        x0, y0, x1, y1 = norway.box_round(pts)
        assert not any(x0 < r and l < x1 and y0 < b and t < y1
                       for l, t, r, b in live.HUD_CORNERS)


class EdgeWorld(World):
    """A World whose view scrolls as the real game's does while the cursor
    lies at an edge of the screen (trial 72: about 80 tiles a second, for
    as long as it stays, with the button up or down). The zone as the
    recordings show it: 4 pixels on the left, at most 8 on the right; the
    top and the bottom are taken to be alike. The cursor rests where a
    click was given or a box ended."""
    SCROLL = 80.0                       # tiles a second
    ZONE = (4, 8)                       # pixels: left and top; right and bottom
    MAP = (256, 192)                    # tiles

    def __init__(self, units, blocked=()):
        super().__init__(units, blocked)
        self.rested = 0.0               # the time up to which the view has followed
        self.scrolled = []              # (when, the view it ran to)

    def _rest(self):
        """The view moved for the time the cursor has lain where it is."""
        dt, self.rested = self.t - self.rested, self.t
        x, y = self.mouse
        dx = -1 if x < self.ZONE[0] else 1 if x > 1919 - self.ZONE[1] else 0
        dy = -1 if y < self.ZONE[0] else 1 if y > 1079 - self.ZONE[1] else 0
        if dt <= 0 or not (dx or dy):
            return
        view = (min(max(self.view[0] + dx * self.SCROLL * dt, 0), self.MAP[0] - 26.6),
                min(max(self.view[1] + dy * self.SCROLL * dt, 0), self.MAP[1] - 10.5))
        if view != tuple(self.view):
            self.view = view
            self.scrolled.append((round(self.t, 2), view))

    def sleep(self, s):
        super().sleep(s)
        self._rest()

    def key(self, name):
        super().key(name)
        self._rest()

    def combo(self, held, name):
        super().combo(held, name)
        self._rest()

    def hover(self, x, y):
        self._rest()
        super().hover(x, y)

    def click(self, x, y, button="left"):
        self._rest()
        super().click(x, y, button)
        self.mouse = (x, y)

    def click_with(self, held, x, y, button="left"):
        self._rest()
        super().click_with(held, x, y, button)
        self.mouse = (x, y)

    def drag(self, x0, y0, x1, y1):
        self._rest()
        self.mouse = (x0, y0)           # the button goes down where the box
        self.t += 0.07                  # begins, and is held a moment
        self._rest()
        super().drag(x0, y0, x1, y1)    # (what the box takes: the view as it is now)
        self.mouse, self.rested = (x1, y1), self.t


def camp_to_the_edge(world=EdgeWorld):
    """The new troops by the camp as trial 72 had them: a crowd in the
    middle of the look at the camp, and two bodies of men, one above the
    other, reaching to the right edge of the screen."""
    cx, cy = norway.SPAWN_VIEW
    left = cx - norway.FREE_MIDDLE[0] / 72      # (the view's left, within a tile)
    w = world([("marine", cx - 2 + 0.6 * (i % 6), cy - 1 + 0.6 * (i // 6))
               for i in range(18)] +
              [("marine", left + 24.4 + 0.45 * (i % 5), cy - 4 + 0.7 * (i // 5))
               for i in range(8)] +
              [("marine", left + 24.4 + 0.45 * (i % 5), cy + 0.5 + 0.7 * (i // 5))
               for i in range(7)])
    st = norway.State()
    st.camp_home = norway.KIRUNA
    return w, st


def test_the_cursor_is_never_left_in_the_screen_s_edge_zone():
    """Trial 72: three boxes of the second gathering for Finland ended at
    x = 1916. The cursor rested there, and in 3.3 s the view ran from the
    camp to the map's east end; the boxes after it were drawn over other
    ground. No box round men seen has a corner in the screen's edge zone,
    wherever the men stand, and none reaches into a corner of the panel."""
    assert live.in_edge_zone(1916, 441) and live.in_edge_zone(1914, 300)
    assert live.in_edge_zone(3, 400) and live.in_edge_zone(960, 3)
    assert live.in_edge_zone(960, 1077)
    assert not live.in_edge_zone(1894, 441) and not live.in_edge_zone(960, 400)
    assert not live.in_edge_zone(live.EDGE_ZONE, live.EDGE_ZONE)
    assert live.off_edge(1916, 441) == (1919 - live.EDGE_ZONE, 441)
    assert live.off_edge(3, 2) == (live.EDGE_ZONE, live.EDGE_ZONE)
    assert live.off_edge(1919, 1079) == (1919 - live.EDGE_ZONE, 1079 - live.EDGE_ZONE)
    assert live.off_edge(700, 300) == (700, 300)
    # what was seen in the recordings lies in the zone kept free: the view
    # moved with the cursor at x = 1914 and with a box begun at x = 3
    assert live.EDGE_ZONE > 1919 - 1914 and live.EDGE_ZONE > 3
    # men at the screen's right and left edges, as in trial 72's gathering
    for men in ([(1737, 157), (1900, 401)], [(1744, 70), (1915, 188)], [(1909, 387)],
                [(2, 300)], [(10, 60), (40, 200)], [(1919, 44)], [(0, 755)]):
        x0, y0, x1, y1 = norway.box_round(men)
        assert x0 < x1 and y0 < y1
        assert not live.in_edge_zone(x0, y0) and not live.in_edge_zone(x1, y1)
    rng = np.random.default_rng(72)
    l, t, r, b = live.GAME_AREA
    for _ in range(2000):
        n = int(rng.integers(1, 11))
        ax, ay = int(rng.integers(l, r)), int(rng.integers(t, b))
        men = [(int(min(max(ax + dx, l), r - 1)), int(min(max(ay + dy, t), b - 1)))
               for dx, dy in rng.integers(-170, 171, size=(n, 2))]
        for x0, y0, x1, y1 in (norway.box_round(men), *norway.boxes_for(men)):
            assert x0 < x1 and y0 < y1, men
            assert not live.in_edge_zone(x0, y0) and not live.in_edge_zone(x1, y1), men
            assert l <= x0 and x1 <= r and t <= y0 and y1 <= b, men
            assert not any(x0 < hr and hl < x1 and y0 < hb and ht < y1
                           for hl, ht, hr, hb in live.HUD_CORNERS), men
    # a box set by tiles (the Dropships' gathering, the SCVs', a starting
    # group's) is cut the same way; a spot is not free to click in the zone
    assert norway.box_within((-200, 10), (2400, 900)) == \
        (live.EDGE_ZONE, t + 4, 1919 - live.EDGE_ZONE, b - 4)
    assert norway.box_within((500, 300), (700, 420)) == (500, 300, 700, 420)
    assert norway.box_within((2, 50), (1917, 700), 3) == \
        (live.EDGE_ZONE, 50, 1919 - live.EDGE_ZONE, 700)
    assert not norway.in_free_area(8, 400, 5) and not norway.in_free_area(1912, 400, 4)
    assert norway.in_free_area(live.EDGE_ZONE, 400, 5) and norway.in_free_area(960, 400)


def test_boxes_at_the_screen_s_edge_do_not_scroll_the_view_away(monkeypatch):
    """Trial 72 in the simulated game: the camp's new troops reach to the
    right edge of the look at the camp. Every box is drawn with the view
    where the look put it, and every man is sent; with the boxes ending
    where they did in trial 72 (4 pixels from the edge of the screen) the
    view runs off east and the boxes after it take nobody."""
    eyes_on(monkeypatch)
    w, st = camp_to_the_edge()
    view = norway.look(w, *norway.SPAWN_VIEW)
    men = norway.our_men(st, w.shot("camp"), view)
    assert len(men) == 33 and max(x for x, y in men) > 1919 - 34
    monkeypatch.setattr(norway, "CAMP_PASSES", 1)       # (one look, as a gathering has)

    def sent(w):
        return {i for what, who, at in w.orders if what == "move" for i in who}
    norway.clear_camp(w, st)
    assert not w.scrolled and tuple(w.view) == tuple(view)
    assert all(n and not live.in_edge_zone(*box[:2]) and not live.in_edge_zone(*box[2:])
               for box, n in w.boxes)
    assert sent(w) == set(range(33))
    # the same camp with the boxes as they were
    monkeypatch.setattr(live, "off_edge", lambda x, y: (x, y))
    w, st = camp_to_the_edge()
    norway.clear_camp(w, st)
    assert any(box[2] == 1916 for box, n in w.boxes)
    assert w.scrolled and len(sent(w)) < 33 and any(not n for box, n in w.boxes)


class Hands:
    """Hands that only write down what they are given."""
    def __init__(self):
        self.given, self.lines, self.t = [], [], 0.0

    def log(self, text):
        self.lines.append(text)

    def now(self):
        return self.t

    def key(self, name):
        self.given.append(("key", name))

    def click(self, x, y, button="left"):
        self.given.append(("click", x, y, button))

    def click_with(self, held, x, y, button="left"):
        self.given.append(("click_with", held, x, y, button))

    def drag(self, x0, y0, x1, y1):
        self.given.append(("drag", x0, y0, x1, y1))


def test_the_hands_never_leave_the_cursor_at_the_edge_whoever_aims(monkeypatch):
    """The last guard, under every job: a click, a box or a hover with a
    point in the screen's edge zone is given at the nearest point out of
    it, and the log says so. Everything else goes through as it came, a
    click on the minimap too (its left rim is nearer the screen's edge
    than the zone is wide, and a point moved there is another place)."""
    z = live.EDGE_ZONE
    hands = Hands()
    io = norway.OffEdge(hands)
    io.drag(1707, 131, 1916, 441)               # (trial 72's box)
    io.drag(3, 300, 200, 400)
    io.click(1917, 500)
    io.click(1918, 20, button="right")
    io.click_with("shift", 2, 300)
    io.click_with("ctrl", 900, 1078, button="right")
    assert hands.given == [("drag", 1707, 131, 1919 - z, 441), ("drag", z, 300, 200, 400),
                           ("click", 1919 - z, 500, "left"),
                           ("click", 1919 - z, 20, "right"),
                           ("click_with", "shift", z, 300, "left"),
                           ("click_with", "ctrl", 900, 1079 - z, "right")]
    assert len(hands.lines) == 6 and all(l.startswith("edge: ") for l in hands.lines)
    assert "a drag at 1916, 441" in hands.lines[0] and f"{1919 - z}, 441" in hands.lines[0]
    del hands.given[:], hands.lines[:]
    west = live.mm_point(0, 96)                 # the map's west end on the minimap
    assert live.in_edge_zone(*west) and norway.on_minimap(*west)
    io.click(*west)
    io.click(*west, button="right")
    io.click_with("shift", *west)
    io.drag(500, 300, 700, 420)
    io.click(960, 400)
    io.key("a")
    assert hands.given == [("click", *west, "left"), ("click", *west, "right"),
                           ("click_with", "shift", *west, "left"),
                           ("drag", 500, 300, 700, 420), ("click", 960, 400, "left"),
                           ("key", "a")]
    assert hands.lines == []
    # it is the game's io in everything else: what the hands lack it lacks
    # (no eyes, no hover), and what is set on it is set on the hands
    assert getattr(io, "hover", None) is None and io.now() == 0.0
    io.t = 5.0
    assert hands.t == 5.0 and io.now() == 5.0
    hands.hover = lambda x, y: hands.given.append(("hover", x, y))
    io.hover(1919, 1079)
    assert hands.given[-1] == ("hover", 1919 - z, 1079 - z)
    # and it is under the whole opening: every job's hands are these
    game, m, watch, st = setup(monkeypatch)
    monkeypatch.setattr(norway, "OPENING_TIME", 1)
    real, seen = norway.norway_jobs, []
    monkeypatch.setattr(norway, "norway_jobs",
                        lambda io, st_: seen.append(io) or real(io, st_))
    norway.opening(game, watch, m, st, "first")
    assert not [l for l in game.lines if l.startswith("edge: ")]
    clicks = len(game.clicks)
    seen[0].click(1916, 441, button="right")
    assert game.clicks[clicks:] == [(1919 - z, 441, "right")]
    assert game.lines[-1].startswith("edge: a click at 1916, 441")


def test_marines_are_made_as_money_allows_with_dropships_budgeted_for(monkeypatch):
    """The owner: as many marines as the money allows; lost Dropships
    are budgeted for."""
    from eyes import numbers
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: w.money)
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: 999)
    st.landed.add("Barracks")
    st.at["Barracks"] = (149.0, 39.0)
    w.buildings["Barracks"] = (149.0, 39.0)
    before = sum(u["kind"] == "marine" for u in w.units)
    st.drop_count = norway.DROPSHIPS                    # all twelve: all for marines
    assert norway.train_marines(w, m, st, "pic", 0.0) == 5
    assert sum(u["kind"] == "marine" for u in w.units) == before + 5
    assert w.rallies["Barracks"] is not None            # they walk to the field
    fx, fy = norway.HOME_FIELD
    assert abs(w.rallies["Barracks"][0] - fx) <= 2 and abs(w.rallies["Barracks"][1] - fy) <= 2
    assert w.building is None                           # the Barracks let go of
    assert norway.train_marines(w, m, st, "pic", 0.0) == 0     # not before its time
    # after a drop that cost Dropships: money is kept for them first
    w.sleep(norway.TRAIN_EVERY + 1)
    st.drop_count, w.money = 10, 700                    # two missing: 600 kept
    assert norway.train_marines(w, m, st, "pic", 0.0) == 2
    w.sleep(norway.TRAIN_EVERY + 1)
    st.drop_count, w.money = 4, 1000                    # eight missing: 900 kept,
    assert norway.train_marines(w, m, st, "pic", 0.0) == 2     # three at a time
    w.sleep(norway.TRAIN_EVERY + 1)
    w.money = 500
    assert norway.train_marines(w, m, st, "pic", 0.0) == 0


def test_the_damaged_dropship_is_found_flown_aside_and_repaired(monkeypatch):
    """The owner (trial 65): which Dropship needs repair is read off the
    Dropships' key (a damaged unit's small picture is yellow or red);
    that one is flown aside from the group, the SCVs repair it, and it
    comes back when it is whole. Trial 65: every Dropship in turn was
    "repaired", whole or not."""
    w, st = cycle_world(monkeypatch)
    w.units[1]["hurt"] = True
    st.scvs_home = True

    def run(seconds):
        end = w.t + seconds
        while w.t < end:
            norway.repair_dropships(w, st)
            w.sleep(0.5)
    run(4)
    assert st.repair_ship == 1
    rx, ry = norway.REPAIR_SPOT
    assert abs(w.units[1]["x"] - rx) <= 2.5 and abs(w.units[1]["y"] - ry) <= 2.5   # aside
    assert all(abs(w.units[i]["x"] - rx) > 2 or abs(w.units[i]["y"] - ry) > 2
               for i in (0, 2))                                                # the others stay
    run(8)
    repairs = [o for o in w.orders if o[0] == "repair"]
    assert repairs and set(repairs[0][1]) == {19, 20}
    assert abs(repairs[0][2][0] - w.units[1]["x"]) <= 0.8
    assert any("is damaged: flown aside" in l for l in w.lines)
    # mended: back to the others
    w.units[1]["hurt"] = False
    run(norway.DROP_REPAIR_LOOK + 6)
    assert st.repair_ship is None and any("whole again" in l for l in w.lines)
    wx, wy = norway.DROP_RALLY
    assert abs(w.units[1]["x"] - wx) <= 2.5 and abs(w.units[1]["y"] - wy) <= 2.5
    # nobody damaged: no SCV is ordered about
    n = len(w.orders)
    run(30)
    assert not [o for o in w.orders[n:] if o[0] == "repair"]
    # not while they are away
    w, st = cycle_world(monkeypatch)
    st.scvs_home, st.cycle = True, "out"
    w.units[0]["hurt"] = True
    norway.repair_dropships(w, st)
    assert not w.orders


def test_a_damaged_units_small_picture_is_told_by_its_colour():
    """Whole: drawn in green. Hurt: yellow, orange and red."""
    import os
    pic = Image.open(os.path.join(os.path.dirname(__file__), "data", "hurt_frames.jpg"))
    n = live.frames_shown(pic)
    assert n == 10 and live.frames_hurt(pic, n) == [0, 1]


def test_the_drop_zone_is_judged_by_the_owner_s_rules(monkeypatch):
    """The owner: not where too many of his ground troops stand under the
    drop zone; under Germany's Battlecruisers if they are there. Since
    step 7b.3 the place is looked at with the camera and read by the eyes
    (the model that counted it misread both drop zones it was shown), his
    men counted only where the camera sees them, within reach of the
    drop point."""
    eyes_on(monkeypatch)
    m = trial.load_map()
    berlin = trial.place(m, "Berlin 1000")
    bx, by = berlin["x"] / 32, berlin["y"] / 32
    point = (133.0, 91.0)

    def judged(men=6, tanks=2, russia=30, ship=None, far_men=0, hidden=False):
        w = World([])
        w.box_hidden = hidden
        put(w, m, "his", point, men)
        put(w, m, "his", point, tanks, kind="tank")
        put(w, m, "brown", point, russia)
        put(w, m, "his", (point[0] + 11, point[1]), far_men, most=1.5)
        if ship:
            w.units.append(dict(kind="battlecruiser", x=ship[0], y=ship[1], busy=0.0,
                                inside=False, side="his"))
        st = norway.State()
        return norway.judge_drop(w, m, st, point, "Berlin 1000"), st, w
    (p, said), st, w = judged()
    assert p == point and said == ("6 of his men, 2 tanks, 0 Battlecruisers, 0 fighters; "
                                   "30 of Russia's men and 0 of the UK's seen")
    assert st.zone_look.view == w.view                  # (the camera there)
    # a crowd of his ground troops under it: back, away from the city
    (p, said), _, _ = judged(men=19, tanks=1)
    far = lambda q: ((q[0] - bx) ** 2 + (q[1] - by) ** 2) ** 0.5
    assert far(p) > far(point) + norway.DROP_SHIFT - 1 and "too many" in said
    # his men in view but beyond the drop zone's reach: not counted there
    (p, said), _, _ = judged(far_men=30)
    assert p == point and said.startswith("6 of his men, ")
    # a Battlecruiser there with his ground troops: no opening, not moved
    # (the owner, 11 December 2026: only "a lot" of them "with no supporting
    # ground units")
    (p, said), _, _ = judged(ship=(point[0] + 3, point[1] - 2))
    assert p == point and "1 Battlecruisers" in said and "under" not in said
    # the minimap's view box never shows the place: not looked at (no
    # picture of somewhere else is read)
    (p, said), st, _ = judged(hidden=True)
    assert (p, said) == (point, "not looked at") and st.zone_look is None


def test_a_crowd_at_the_city_s_own_place_moves_the_drop_back_the_way_it_came(monkeypatch):
    """A proposal, 5 December 2026. The rule moves a drop with DROP_GROUND
    or more of his men and tanks under it DROP_SHIFT tiles back, away from
    the city. At the city's own place (within CITY_OWN tiles of it: every
    drop for Oslo, and a drop on a city with no Russian troops seen near)
    nothing is away from the city: the point stayed where it was, and the
    word still said "6 tiles back". There "back" is back the way the
    Dropships came: DROP_SHIFT tiles toward the point they set off from.
    With that point unknown, or at the city too, the drop is not moved,
    and the word says so. A drop on an ordinary point moves away from the
    city exactly as before, whatever it set off from."""
    eyes_on(monkeypatch)
    m = trial.load_map()
    assert norway.CITY_OWN == 0.5
    read = "20 of his men, 0 tanks, 0 Battlecruisers, 0 fighters; " \
           "0 of Russia's men and 0 of the UK's seen"

    def judged(city, point, **start):
        w = World([])
        put(w, m, "his", point, 20)
        return norway.judge_drop(w, m, norway.State(), point, city, **start)
    for city in (norway.OSLO, "Berlin 1000"):
        c = trial.place(m, city)
        home = (c["x"] / 32, c["y"] / 32)
        for start in (norway.DROP_RALLY, norway.FULL_SPOT):
            (x, y), said = judged(city, home, start=start)
            s = ((start[0] - home[0]) ** 2 + (start[1] - home[1]) ** 2) ** 0.5
            assert abs(x - (home[0] + (start[0] - home[0]) / s * norway.DROP_SHIFT)) < 1e-9
            assert abs(y - (home[1] + (start[1] - home[1]) / s * norway.DROP_SHIFT)) < 1e-9
            assert said == read + (": too many under it, 6 tiles back toward where they set "
                                   "off from (the drop point is the city's own place)")
        # where they set off from not known, or at the city too: not moved
        assert judged(city, home) == (home, read + (
            ": too many under it; not moved: the drop point is the city's own place, and "
            "where they set off from is not known"))
        assert judged(city, home, start=(home[0] + 0.3, home[1])) == (home, read + (
            ": too many under it; not moved: the drop point is the city's own place, and "
            "where they set off from is there too"))
        # set off from nearer than DROP_SHIFT: no farther back than there
        (x, y), said = judged(city, home, start=(home[0] + 4.0, home[1]))
        assert (x, y) == (home[0] + 4.0, home[1]) and ", 4 tiles back toward where" in said
    # an ordinary point: away from the city, as before
    berlin = trial.place(m, "Berlin 1000")
    bx, by = berlin["x"] / 32, berlin["y"] / 32
    point = (133.0, 91.0)
    d = ((point[0] - bx) ** 2 + (point[1] - by) ** 2) ** 0.5
    away = (point[0] + (point[0] - bx) / d * norway.DROP_SHIFT,
            point[1] + (point[1] - by) / d * norway.DROP_SHIFT)
    for start in ({}, {"start": norway.DROP_RALLY}, {"start": point}):
        assert judged("Berlin 1000", point, **start) == \
            (away, read + ": too many under it, 6 tiles back")
    # a point just beyond CITY_OWN from the city is an ordinary one
    (x, y), said = judged("Berlin 1000", (bx + 0.75, by), start=norway.DROP_RALLY)
    assert (x, y) == (bx + 0.75 + norway.DROP_SHIFT, by) and said.endswith("6 tiles back")


def test_a_drop_for_oslo_with_a_crowd_at_oslo_is_aimed_back_the_way_it_came(monkeypatch):
    """In the simulated game: a drop for Oslo is aimed at Oslo itself.
    Twenty of his men seen there at the look made at launch: the Dropships
    are aimed again DROP_SHIFT tiles back toward where they set off from
    (here the rally point: the drop key was pressed), on land, and the
    drop's line says so. It said "6 tiles back" and aimed nothing."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    hx, hy = 89.5, 54.0
    put(w, m, "his", (hx, hy), 20)
    st.go = (norway.OSLO, w.t, "oslo")
    read = foes.read

    def reading(pic, skip=(), ship_skip=None):
        for i in (0, 1):                    # (in the game they are still flying,
            w.units[i]["cargo"] = 8         # loaded: the fake puts men down at once)
        return read(pic, skip)
    monkeypatch.setattr(foes, "read", reading)
    norway.cycle_step(w, Allies([]), m, st, "pic")
    rx, ry = norway.DROP_RALLY
    s = ((rx - hx) ** 2 + (ry - hy) ** 2) ** 0.5
    bx, by = hx + (rx - hx) / s * norway.DROP_SHIFT, hy + (ry - hy) / s * norway.DROP_SHIFT
    assert norway.on_land(bx, by)
    unloads = [o for o in w.orders if o[0] == "unload"]
    assert len(unloads) == 2
    (ax, ay), (qx, qy) = unloads[0][2], unloads[1][2]
    # (a click on the minimap is good to two tiles)
    assert abs(ax - hx) <= 2 and abs(ay - hy) <= 2              # first at Oslo itself
    assert abs(qx - bx) <= 2 and abs(qy - by) <= 2              # then back toward home
    assert qx >= ax + 4
    assert st.cycle == "out" and st.drop_at == (bx, by) and st.drop_home == (hx, hy)
    said = [l for l in w.lines if l.startswith("norway: drop 1: ")]
    assert len(said) == 1 and said[0].endswith(
        f"fly to unload at {bx:.0f}, {by:.0f} for Oslo 1000 (oslo; on the city; the drop "
        "zone: 20 of his men, 0 tanks, 0 Battlecruisers, 0 fighters; 0 of Russia's men and "
        "0 of the UK's seen: too many under it, 6 tiles back toward where they set off from "
        "(the drop point is the city's own place); aimed again)")


def crowd_at_oslo(monkeypatch, during_look=lambda w: None):
    """The simulated game with a drop for Oslo ordered and twenty of his
    men at Oslo; `during_look`: what happens in the game while the look
    made at launch is read (the Dropships are on their way by then)."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    put(w, m, "his", (89.5, 54.0), 20)
    st.go = (norway.OSLO, w.t, "oslo")
    read = foes.read

    def reading(pic, skip=(), ship_skip=None):
        for i in (0, 1):                    # (still flying, loaded)
            w.units[i]["cargo"] = 8
        seen = read(pic, skip)
        during_look(w)
        return seen
    monkeypatch.setattr(foes, "read", reading)
    return m, w, st


RULED = ("the drop zone: 20 of his men, 0 tanks, 0 Battlecruisers, 0 fighters; 0 of Russia's "
         "men and 0 of the UK's seen: too many under it, 6 tiles back toward where they set "
         "off from (the drop point is the city's own place)")


def test_a_drop_moved_back_onto_a_coast_says_it_stays_where_it_was_sent(monkeypatch):
    """The review of the crowd at the city's own place: the rule's point is
    taken ashore toward the city, and on a coast that brings it back to
    within REAIM of where the Dropships were sent (trial 70's drop point
    was on such a coast): no order is given, yet the line kept the rule's
    "6 tiles back". It now says the drop stays where it was sent, and why;
    not in the words of an aim made again, which the bench reads."""
    hx, hy = 89.5, 54.0
    m, w, st = crowd_at_oslo(monkeypatch)
    # (a coast: no land more than a tile from Oslo's own place)
    monkeypatch.setattr(norway, "on_land", lambda x, y, *a, **k:
                        (x - hx) ** 2 + (y - hy) ** 2 <= 1.0)
    norway.cycle_step(w, Allies([]), m, st, "pic")
    assert len([o for o in w.orders if o[0] == "unload"]) == 1      # (sent once)
    assert st.cycle == "out" and st.drop_at == (hx, hy)
    said = [l for l in w.lines if l.startswith("norway: drop 1: ")]
    assert len(said) == 1 and said[0].endswith(
        "fly to unload at 90, 54 for Oslo 1000 (oslo; on the city; " + RULED
        + "; the drop stays where it was sent: ashore that is the same place)")
    assert "aimed again" not in said[0] and norway.STAYS in said[0]


def test_a_drop_that_cannot_be_aimed_again_says_it_stays_where_it_was_sent(monkeypatch):
    """The same review: the rule moves the drop, but the Dropships cannot
    be selected for the new order (their keys show none by the time the
    look is read), or none of them takes the Unload: the drop goes on to
    where it was first sent, and the line said "6 tiles back" all the
    same. It now says the drop stays where it was sent, and which."""
    hx, hy = 89.5, 54.0

    def keys_empty(w):
        for key in w.groups:
            if any(w.units[i]["kind"] == "dropship" for i in w.groups[key]):
                w.groups[key] = []
        w.sel = [19]                        # (an SCV on the panel)
    m, w, st = crowd_at_oslo(monkeypatch, keys_empty)
    w.group_unload = False                  # (sent one at a time: selected again
    sent = lambda: {i for o in w.orders if o[0] == "unload" for i in o[1]}   # to aim)
    norway.cycle_step(w, Allies([]), m, st, "pic")
    orders = [o for o in w.orders if o[0] == "unload"]
    assert sent() == {0, 1} and len(orders) == 2                    # (each sent once)
    assert st.cycle == "out" and st.drop_at == (hx, hy)
    said = [l for l in w.lines if l.startswith("norway: drop 1: ")]
    assert len(said) == 1 and said[0].endswith(
        "fly to unload at 90, 54 for Oslo 1000 (oslo; on the city; " + RULED
        + "; the drop stays where it was sent: the Dropships could not be selected)")
    assert "aimed again" not in said[0]
    # selected, but none takes the Unload
    m, w, st = crowd_at_oslo(monkeypatch)
    monkeypatch.setattr(norway, "unload_flight", lambda io, st, px, py: 0)
    norway.cycle_step(w, Allies([]), m, st, "pic")
    said = [l for l in w.lines if l.startswith("norway: drop 1: ")]
    assert len(said) == 1 and st.drop_at == (hx, hy) and said[0].endswith(
        RULED + "; the drop stays where it was sent: the Dropships took no Unload)")


def test_a_picture_still_showing_the_old_view_is_never_read_as_the_drop_zone(monkeypatch):
    """The game moves the view a little late after the click on the
    minimap (and the flight's count may jump it to the Dropships): a
    picture whose minimap view box shows another view, more than
    VIEW_SLACK tiles off, is not read; another is taken 0.1 s later, at
    most DROP_LOOK_TRIES, and if none shows the view there is no look.
    (Review of step 7b.3: no test showed it.)"""
    eyes_on(monkeypatch)
    m = trial.load_map()
    point = (133.0, 91.0)
    w = World([])
    put(w, m, "his", point, 6)
    st = norway.State()
    true_view = live.view_shown
    pictures, old = [], [0]

    def shown(s):
        pictures.append(w.t)
        if old[0] > 0:                  # (the view before the click took)
            old[0] -= 1
            v = true_view(s)
            return (v[0] - norway.VIEW_SLACK - 1, v[1])
        return true_view(s)
    monkeypatch.setattr(live, "view_shown", shown)
    old[0] = 2
    zone = norway.zone_look(w, st, m, point)
    assert zone is not None and zone.men == 6 and zone.view == w.view
    assert len(pictures) == 3                           # two refused, the third read
    assert abs(zone.at - pictures[-1]) < 1e-9
    # the view never comes: nothing is read
    old[0], pictures[:] = 99, []
    assert norway.zone_look(w, st, m, point) is None
    assert len(pictures) == norway.DROP_LOOK_TRIES
    # within the slack: read at once
    monkeypatch.setattr(live, "view_shown", lambda s: (true_view(s)[0] + 0.5 * norway.VIEW_SLACK,
                                                       true_view(s)[1]))
    assert norway.zone_look(w, st, m, point).men == 6


def test_every_dropship_in_view_is_seen_in_one_look():
    """Trial 67's picture with the Dropships' key pressed: five in view,
    each found by the life bar under it, none of them picked."""
    pic = on_screen("dropships_selected.jpg", (600, 200))
    seen = live.selected_rings(pic)
    assert len(seen) == 5
    for (x, y), (ex, ey) in zip(seen, [(789, 470), (939, 398), (1326, 512),
                                       (1402, 404), (1740, 299)]):
        assert abs(x - ex) <= 8 and abs(y - ey) <= 10
    assert live.selected_rings(Image.new("RGB", tuple(live.SCREEN))) == []


# ---------------------------------------------- seeing, on trial 68's pictures
def test_our_men_are_seen_on_the_field_and_none_on_empty_ground():
    """The owner, after trial 68: the bot looks at the game screen and
    boxes its troops only where it sees them. The field in Finland as
    recorded (some sixty marines in a crowd, six Dropships): the men are
    found by their orange; an empty stretch of ground shows none."""
    field = on_screen("field_trial68.jpg", (0, 40))
    ships = live.selected_rings(field)
    assert 3 <= len(ships) <= 6          # (the picture is compressed twice)
    men = live.men_seen(field, away=ships)
    assert 45 <= len(men) <= 70
    crowd = [p for p in men if p[0] < 760 and 40 <= p[1] <= 620]
    assert len(crowd) >= len(men) - 4               # where the crowd stands
    assert not [p for p in men if 920 < p[0] < 1300 and p[1] < 240]   # bare grass
    assert live.men_seen(on_screen("empty_ground.jpg", (0, 40))) == []
    assert live.men_seen(Image.new("RGB", tuple(live.SCREEN))) == []


def test_each_dropship_gets_a_box_of_its_own_round_men(monkeypatch):
    """On the same picture: for each Dropship seen a box of its own, none
    running into another, each round a body of men seen (not the whole
    field, and not bare ground)."""
    field = on_screen("field_trial68.jpg", (0, 40))
    ships = live.selected_rings(field)
    men = live.men_seen(field, away=ships)
    used = []
    for p in ships:
        free = [q for q in men if not any(b[0] <= q[0] <= b[2] and
                                          b[1] <= q[1] <= b[3] for b in used)]
        body = norway.group_for(p, free, used)
        box = norway.box_round(body)
        assert len(body) >= 4
        assert (box[2] - box[0]) * (box[3] - box[1]) < 420 * 320    # a body, not the field
        assert not any(norway.overlap(box, b) for b in used)
        used.append(box)
    assert len(used) == len(ships) >= 3


def test_the_camp_is_boxed_only_where_its_men_stand():
    """Trial 68's camp, the new troops in a ring round the Vultures: the
    boxes cover the ring and nothing else (the old way: nine boxes over
    the whole screen, twice)."""
    camp = on_screen("camp_trial68.jpg", (560, 100))
    men = live.men_seen(camp)
    assert 35 <= len(men) <= 60
    boxes = norway.boxes_for(men)
    assert 4 <= len(boxes) <= 9
    for b in boxes:
        inside = [p for p in men if b[0] <= p[0] <= b[2] and b[1] <= p[1] <= b[3]]
        assert inside                               # never an empty box
        assert b[2] - b[0] <= 2 * norway.BOX_REACH + 80


def test_every_picture_of_a_selection_is_named():
    """Trial 68: fighters come first in the panel and were taken for men.
    The recorded panels: twelve mixed (a fighter, marines, the Elite and
    the Rifle Soldier), tanks with fighters, and three fighters."""
    mixed = on_screen("panel_mixed12.jpg", (600, 880))
    assert live.frames_shown(mixed) == 12
    kinds = live.frame_kinds(mixed, 12)
    assert kinds[0] == "fighter" and kinds.count("marine") == 9
    assert kinds.count("kerrigan") == 1 and kinds.count("ghost") == 1
    tanks = on_screen("panel_tanks.jpg", (600, 880))
    assert live.frame_kinds(tanks, live.frames_shown(tanks)) == \
        ["fighter", "tank", "fighter", "tank"]
    three = on_screen("panel_fighters.jpg", (600, 880))
    assert live.frame_kinds(three, live.frames_shown(three)) == ["fighter"] * 3
    assert live.frame_kinds(None, 3) == [None] * 3


def test_boarders_are_kept_and_the_rest_dropped(monkeypatch):
    """What a box took is cut down to those who can board: one or two
    others by Shift+click each, more by one Ctrl+click on a boarder's
    picture; a box of fighters alone gives nobody."""
    eyes_on(monkeypatch)
    w, st = air_world([("fighter", 10.0, 5.0), ("marine", 10.5, 5.0), ("marine", 11.0, 5.0),
                       ("dropship", 11.5, 5.0), ("marine", 12.0, 5.0)])
    w.sel = [0, 1, 2, 3, 4]
    count, held = norway.take_boarders(w)
    assert count == 3 and [w.units[i]["kind"] for i in w.sel] == ["marine"] * 3
    assert "1 fighter" in held and "1 dropship" in held
    w.sel = [0, 3]
    assert norway.take_boarders(w)[0] == 0
    w, st = air_world([("fighter", 10.0 + 0.3 * i, 5.0) for i in range(3)] +
                      [("marine", 12.0 + 0.3 * i, 5.0) for i in range(6)] +
                      [("tank", 15.0, 5.0)])
    w.sel = list(range(10))
    count, held = norway.take_boarders(w)
    assert count == 6 and all(w.units[i]["kind"] == "marine" for i in w.sel)


def test_one_loaded_dropship_is_not_read_as_several_units():
    """Trial 69: one Dropship with five or more aboard shows its
    passengers' pictures where a selection's second row stands; it read as
    two to four units selected, the click that had picked it counted as a
    miss, and no full Dropship was ever sent off. The recorded card of a
    full one: one unit, eight aboard."""
    card = on_screen("panel_full_dropship.jpg", (600, 880))
    assert live.frames_shown(card) == 0
    assert live.cargo_count(card) == 8
    assert live.frames_shown(on_screen("panel_mixed12.jpg", (600, 880))) == 12
    assert live.frames_shown(on_screen("panel_fighters.jpg", (600, 880))) == 3


def test_an_open_game_window_is_noticed_and_closed(monkeypatch):
    """Trial 69: with the Alliances window open over the view nothing the
    bot did took effect. Its even dark blue is known; Esc closes it and
    nothing is boxed through it."""
    plain = Image.new("RGB", tuple(live.SCREEN), (28, 32, 17))
    assert not live.window_open(plain)
    opened = plain.copy()
    opened.paste((10, 20, 46), (622, 47, 1305, 800))
    assert live.window_open(opened)
    water = Image.new("RGB", tuple(live.SCREEN), (40, 60, 92))     # the sea is not one
    assert not live.window_open(water)

    class IO:
        keys, lines = [], []
        def key(self, k): self.keys.append(k)
        def sleep(self, s): pass
        def log(self, text, quiet=False): self.lines.append(text)
    io = IO()
    assert norway.window_closed(io, opened) and io.keys == ["esc"]
    assert not norway.window_closed(io, plain) and io.keys == ["esc"]


def test_a_window_that_will_not_close_does_not_hold_the_bot_up():
    """Should something be taken for an open window that Esc does not
    close, Esc is tried a few times and then it is left alone for a
    while: the bot carries on."""
    opened = Image.new("RGB", tuple(live.SCREEN), (28, 32, 17))
    opened.paste((10, 20, 46), (622, 47, 1305, 800))

    class IO:
        t, keys, lines = 0.0, [], []
        def now(self): return self.t
        def key(self, k): self.keys.append(k)
        def sleep(self, s): self.t += s
        def log(self, text, quiet=False): self.lines.append(text)
    io, st = IO(), norway.State()
    closed = [norway.window_closed(io, opened, st) for _ in range(norway.WINDOW_TRIES + 3)]
    assert closed == [True] * norway.WINDOW_TRIES + [False] * 3
    assert len(io.keys) == norway.WINDOW_TRIES and "carrying on" in io.lines[-1]
    io.t += norway.WINDOW_REST + 1
    assert norway.window_closed(io, opened, st)         # tried again later


def test_the_drop_is_never_aimed_at_the_sea():
    """Trial 70: on "gone east" the nine loaded Dropships were sent to
    unload at tile (115, 67), in the Baltic north of Konigsberg. The ten
    of Russia's pixels nearest Berlin were its planes over the sea, and
    "just behind" them was more sea. Men cannot be put down on water:
    the Dropships hovered there twenty seconds and came home full. Now
    only what of Russia's stands on land is its front, and a point in
    the sea is moved toward the city until it is ashore."""
    m = trial.load_map()
    assert not norway.on_land(115, 67) and not norway.on_land(112, 72)
    assert norway.on_land(117, 92) and norway.on_land(118.5, 80)
    # Russia's planes over the Baltic, nearer Berlin than its men at Warsaw
    planes = [(111 + 0.6 * (i % 6), 70 + 0.6 * (i // 6)) for i in range(18)]
    men = [(128 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)]
    his = [(109 + 0.7 * (i % 3), 74 + 0.7 * (i // 3)) for i in range(9)] + \
        [(123 + 0.7 * (i % 3), 90 + 0.7 * (i // 3)) for i in range(9)]  # by the planes, by the men
    (x, y), seen = norway.drop_point(Allies(planes + men, his), "pic", m, "Berlin 1000")
    assert norway.on_land(x, y), (x, y)
    assert seen == len({live.to_drawn(a * 32, b * 32) for a, b in men})   # the planes do not count
    assert 122 <= x <= 125 and 89 <= y <= 93        # ahead of the men at Warsaw, among his there
    # nothing of Russia's ashore: the city itself
    assert norway.drop_point(Allies(planes, his), "pic", m, "Berlin 1000")[1] == 0
    # a point in the sea comes ashore on the way to the city
    berlin = trial.place(m, "Berlin 1000")
    (x, y), moved = norway.to_land((115, 67), (berlin["x"] / 32, berlin["y"] / 32))
    assert norway.on_land(x, y) and moved >= 3
    assert norway.to_land((117, 92), (100, 89)) == ((117, 92), 0)


def test_the_dropships_leave_before_the_zone_is_looked_at_and_are_aimed_again(monkeypatch):
    """Trial 70: an ordered drop left 24 s after the order: every Dropship
    was looked through first (13.5 s), then the drop zone was looked at
    and counted (6.5 s). Now the loaded ones are sent at once; the zone is
    looked at while they fly, and they are aimed again if it says so."""
    m = trial.load_map()
    eyes_on(monkeypatch)
    fx, fy = norway.FULL_SPOT
    front = Allies([(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)])
    w = World([("dropship", fx + 0.8 * i, fy) for i in range(3)] +
              [("marine", 100.0, 100.0) for _ in range(24)])
    for i in range(3):
        w.units[i]["cargo"] = 8
    for u in w.units[3:]:
        u["inside"] = True
    w.groups["5"] = [0, 1, 2]
    st = norway.State()
    st.drop_key, st.drop_count, st.sent_full = "5", 3, 3
    st.go = ("Berlin 1000", w.t, "order")
    assert norway.go_ready(w, st)                      # it comes before all else
    point, _ = norway.drop_point(front, "pic", m, "Berlin 1000")
    put(w, m, "his", point, 24)                        # a crowd of his under it
    sent_when = []
    read = foes.read

    def reading(pic, skip=(), ship_skip=None):
        sent_when.append(len([o for o in w.orders if o[0] == "unload"]))
        for i in range(3):                  # (in the game they are still flying,
            w.units[i]["cargo"] = 8         # loaded: the fake puts men down at once)
        return read(pic, skip, ship_skip)
    monkeypatch.setattr(foes, "read", reading)
    norway.cycle_step(w, front, m, st, "pic")
    unloads = [o for o in w.orders if o[0] == "unload"]
    assert sent_when == [1]                            # already on their way
    assert len(unloads) == 2 and set(unloads[1][1]) == {0, 1, 2}
    (ax, ay), (bx, by) = unloads[0][2], unloads[1][2]
    assert ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 >= norway.DROP_SHIFT - 1.5
    assert norway.on_land(bx, by)
    assert any("aimed again" in l and "24 of his men" in l for l in w.lines)
    assert st.cycle == "out"
    # a word that cannot be obeyed yet does not hold the loading up
    st2 = norway.State()
    st2.drop_key, st2.drop_count = "5", 3
    st2.go = (norway.BATTLE, w.t, "gone east")
    assert not norway.go_ready(w, st2)                 # nobody aboard, and too soon


def test_a_drop_that_comes_home_full_goes_again(monkeypatch):
    """Trial 70: the nine came home from the sea with every man aboard
    and were simply loaded "again". Now Dropships found full just after
    a drop say the drop did not unload, and they go again, once, at
    once."""
    m = trial.load_map()
    st = norway.State()
    st.drop_key, st.drop_count = "5", 9
    w = World([])
    st.cycle, st.cycle_at, st.cycle_far = "back", w.t, 10.0
    st.last_go = (norway.BATTLE, w.t - 60, "gone east")
    norway.cycle_step(w, None, m, st, "pic")
    assert st.cycle == "home" and st.came_full == 0 and st.go is None
    st.came_full = norway.CAME_FULL                    # the loader found them full
    monkeypatch.setattr(norway, "launch", lambda *a: False)
    norway.cycle_step(w, None, m, st, "pic")
    assert st.go and st.go[0] == norway.BATTLE and st.go[2] == "again"
    assert st.go[2] in norway.AT_ONCE                  # (not after Russia's hit)
    assert any("came home still loaded" in l for l in w.lines)
    st.go = None
    norway.cycle_step(w, None, m, st, "pic")
    assert st.go is None                               # once only


def home_again(w, allies, m, st):
    """The drop flies home and lands: the cycle comes round to "home"."""
    if st.cycle == "out":
        w.sleep(max(0.0, st.cycle_at - w.t) + 0.1)
        norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "back"
    w.sleep(max(0.0, st.cycle_at - w.t) + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "home"


def test_the_drop_made_again_is_not_made_a_third_time(monkeypatch):
    """The review: the drop made again cleared its own mark, so Dropships
    that came home full a second time went a third, and so on. The word
    it was made for is kept, and it is made again only once."""
    m, w, st, allies = flying_drop(monkeypatch)
    assert not st.redrop and st.last_go[2] == "gone east"
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    for i in (0, 1):                                    # (full, as they were found)
        w.units[i]["cargo"] = 8
    st.drop_full = {0, 1}
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.go is None and st.cycle == "out"          # made again at once
    assert st.redrop and st.last_go[2] == "gone east"
    assert sum("came home still loaded" in l for l in w.lines) == 1
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.go is None and st.cycle == "home"         # not a third time
    assert sum("came home still loaded" in l for l in w.lines) == 1


# ------------------------------------------------------------ the drop's reflexes (phase 3c)
_CLEAR = {}


def clear_ground(m, x, y, margin=0.3):
    """True if tile point (x, y) lies outside every circle the eyes leave
    out round the buildings the map places (trial.buildings_on_view)."""
    if id(m) not in _CLEAR:
        _CLEAR[id(m)] = [(b["x"] / 32, b["y"] / 32) for side in m["slots"].values()
                         for b in side.get("buildings", [])] + \
            [(p[0] / 32, p[1] / 32) for side in m["slots"].values()
             for p in side.get("structures", [])]
    reach = trial.BUILDING_CLEAR / live.TILE_PX + margin
    return all((bx - x) ** 2 + (by - y) ** 2 >= reach ** 2 for bx, by in _CLEAR[id(m)])


def put(w, m, side, point, n, kind="marine", most=5.0):
    """n units of a side ("his", "brown", "teal") put in the World round a
    tile point, two to a spot, on the nearest ground clear of the map's
    buildings within `most` tiles and four tiles up or down (so that a
    look at the point sees them). Their indices."""
    px, py = point
    spots = [(px + 0.5 * i, py + 0.5 * j) for i in range(-12, 13) for j in range(-8, 9)]
    spots = sorted((s for s in spots
                    if (s[0] - px) ** 2 + (s[1] - py) ** 2 <= most ** 2
                    and clear_ground(m, *s)),
                   key=lambda s: ((s[0] - px) ** 2 + (s[1] - py) ** 2, s))
    out = []
    for i in range(n):
        x, y = spots[i // 2]
        w.units.append(dict(kind=kind, x=x, y=y, busy=0.0, inside=False, side=side))
        out.append(len(w.units) - 1)
    return out


def russia_gone(w, allies):
    """Russia's attack goes: its men leave the camera's view, and its
    army's colour leaves the minimap (a drop at its battle is turned home
    only once the minimap shows no battle there and the camera sees none
    of its men)."""
    gone(w, "brown")
    allies.px = set()


def gone(w, side):
    """Every unit of a side leaves the World's view (far off the map)."""
    for u in w.units:
        if u.get("side") == side:
            u["x"] = u["y"] = -1000.0


# his on the minimap, four to five tiles west of the front the tests put
# Russia's army at ((130..133, 90..92), by Warsaw): the two are meeting
# there, and that is where a drop for Russia's word goes (trial 74)
HIS_BY_WARSAW = [(125 + 0.7 * (i % 3), 90 + 0.7 * (i // 3)) for i in range(9)]


def flying_drop(monkeypatch, why="gone east", russia=16):
    """A drop on its way, as the word "gone east" sends it, with `russia`
    of Russia's men at the drop point (its attack there: the camera sees
    them at the look made at launch). On the minimap his stand by
    Russia's front; the camera sees none of his until a test puts them
    there."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    front = [(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)]
    allies = Allies(front, HIS_BY_WARSAW)
    place = "Berlin 1000" if why == "order" else norway.BATTLE
    point, _ = norway.drop_point(allies, "pic", m, place)
    put(w, m, "brown", point, russia)
    st.go = (place, w.t, why)
    w.sleep(norway.GO_DELAY + 1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.drop_sent == 3
    assert st.drop_at == point and st.russia_most == russia
    # (the World unloads the moment the order is given; in the game the
    # men stay aboard until the Dropships are over the drop point)
    for i in (0, 1):
        w.units[i]["cargo"] = 8
    for u in w.units[3:19]:
        u["inside"] = True
    return m, w, st, allies


def his_men(w, m, allies, point, n=60, across=6):
    """His men round a tile point: `n` where the camera looking there sees
    them, against our men aboard and Russia's 16 there; and his units on
    the minimap across that ground (where the Dropships wait keeps off
    them: positions are still noticed on the minimap)."""
    put(w, m, "his", point, n)
    px, py = point
    allies.foe = {live.to_drawn((px + dx) * 32, (py + dy) * 32)
                  for dx in range(-across, across + 1)
                  for dy in range(-across, across + 1)}


def his_gone(w, allies):
    """He leaves the drop zone: from the camera's view and the minimap."""
    gone(w, "his")
    allies.foe = set()


def steps(w, allies, m, st, n, every=norway.DROP_LOOK_EVERY + 0.1):
    """The drop's reflexes at `n` turns of the main loop, `every` seconds
    apart (by default a look at the drop zone at each): what fired at
    each."""
    out = []
    for _ in range(n):
        w.sleep(every)
        out.append(norway.drop_reflex_step(w, allies, m, st, "pic"))
    return out


def test_dropships_lost_on_the_way_turn_the_rest_back(monkeypatch):
    """Reflex: Dropships counted on their key every two seconds while they
    fly out (the first count in flight is what flew). One of three lost:
    the drop goes on; two, on two counts running (one misread is no
    loss): the last turns back home, at once, the log says so, and it is
    not sent again for the same word when it is found full at home."""
    m, w, st, allies = flying_drop(monkeypatch)
    w.sleep(0.5)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") is None   # 3 on the key
    assert st.drop_most == 3
    w.groups["5"] = [0, 1]                         # one shot down
    w.sleep(norway.DROP_COUNT_EVERY)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") is None
    assert st.cycle == "out"
    w.groups["5"] = [0]                            # two
    w.sleep(norway.DROP_COUNT_EVERY)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") is None   # one count
    assert st.cycle == "out"
    w.sleep(norway.DROP_COUNT_EVERY)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") == "Dropships lost on the way"
    assert st.cycle == "back" and st.turned_back
    what, who, (x, y) = w.orders[-1]
    rx, ry = norway.DROP_RALLY
    assert what == "move" and list(who) == [0] and abs(x - rx) <= 2 and abs(y - ry) <= 2
    said = [l for l in w.lines if l.startswith("reflex: Dropships lost on the way")]
    assert said and said[0].startswith(
        "reflex: Dropships lost on the way: 2 of the 3 Dropships that flew lost on the "
        "way (3 to 1 on their key); the rest turn back home (")
    # home: none of it again, and the one that came back full is not sent
    assert norway.drop_reflex_step(w, allies, m, st, "pic") is None
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.go is None and st.cycle == "home"
    assert not any("came home still loaded" in l for l in w.lines)


def test_the_count_in_flight_waits_for_the_panel_and_counts_only_dropships(monkeypatch):
    """The panel shows a new selection a little late (the owner's rule:
    read only once it shows it). The SCVs selected before the count, the
    panel still showing them for a moment, are no Dropships lost. A key
    that holds nothing any more leaves the SCVs on the panel (the game):
    that is no count, and no order may go to them (the review: they were
    sent after the Dropships); on two counts running the Dropships are
    taken as lost, and the drop is over."""
    m, w, st, allies = flying_drop(monkeypatch)
    monkeypatch.setattr(norway, "DROP_LOOK_EVERY", 60.0)   # (the counts alone here:
    w.lag = 0.3                                            # no looks at the zone)
    w.sleep(0.5)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") is None
    assert st.drop_most == 3
    for _ in range(3):
        w.key("9")                                 # the two SCVs
        w.sleep(norway.DROP_COUNT_EVERY)
        assert norway.drop_reflex_step(w, allies, m, st, "pic") is None
        assert st.cycle == "out" and st.drop_most == 3
    assert not [l for l in w.lines if l.startswith("reflex:")]
    w.groups["5"] = []                             # nothing left on the key
    orders = len(w.orders)
    w.key("9")
    w.sleep(norway.DROP_COUNT_EVERY)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") is None   # one count
    assert st.cycle == "out" and w.kinds() == ["scv", "scv"]
    w.sleep(norway.DROP_COUNT_EVERY)
    assert norway.drop_reflex_step(w, allies, m, st, "pic") == "Dropships lost on the way"
    assert len(w.orders) == orders                 # none to the SCVs
    assert st.cycle == "back" and st.cycle_at <= w.t and st.turned_back
    said = [l for l in w.lines if l.startswith("reflex: Dropships lost on the way")]
    assert said and said[0].startswith(
        "reflex: Dropships lost on the way: none of the 3 Dropships that flew shows "
        "on their key (2 counts running); the drop is over; none could be selected")


def test_a_gun_by_the_drop_zone_is_minor_his_men_there_are_not(monkeypatch):
    """The owner, 29 November 2026: turrets and bunkers are only a minor
    factor, his marines and Firebats the main one; when the zone is not
    safe, wait for another opening. A bunker by the drop point does not
    stop the drop. His men there, many more than ours aboard and
    Russia's there, do: on two looks that agree (the camera's, every
    DROP_LOOK_EVERY seconds) the Dropships go and wait short of the drop
    point, out of his men's reach (a move, not an unload)."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    gun = ((px + 3) * 32, py * 32)
    monkeypatch.setattr(trial, "guns_standing", lambda watch, pic, mapdata: ([gun], [gun]))
    monkeypatch.setattr(trial, "gun_kind", lambda mapdata, g: "bunker")
    assert steps(w, allies, m, st, 3, every=1.0) == [None] * 3
    assert st.cycle == "out" and not [l for l in w.lines if l.startswith("reflex:")]
    his_men(w, m, allies, (px, py))
    assert steps(w, allies, m, st, 2) == [None, "the drop zone not safe"]   # two looks
    assert st.cycle == "hold" and st.cycle_at == pytest.approx(w.t + norway.DROP_WAIT_MOST, abs=1)
    what, who, (x, y) = w.orders[-1]
    assert what == "move" and set(who) == {0, 1, 2}
    hx, hy = st.hold_at
    assert abs(x - hx) <= 3 and abs(y - hy) <= 3        # (the minimap's tiles are coarse)
    for c, r in allies.foe:
        fx, fy = live.from_drawn(c, r)
        assert ((fx / 32 - hx) ** 2 + (fy / 32 - hy) ** 2) ** 0.5 >= norway.DROP_HOLD_OFF - 1
    # (back toward where they came from)
    rx, ry = norway.DROP_RALLY
    assert (hx - rx) ** 2 + (hy - ry) ** 2 < (px - rx) ** 2 + (py - ry) ** 2
    said = [l for l in w.lines if l.startswith("reflex: the drop zone not safe: ")]
    assert said and "the landing's trade is not ours (" in said[0] and \
        "32 marine against 62 marine:" in said[0] and \
        "(a bunker as 2 men)" in said[0] and "they wait " in said[0]
    assert not [o for o in w.orders if o[0] == "unload"][1:]       # no unload


def test_an_opening_lands_them_and_none_in_time_sends_them_home(monkeypatch):
    """While they wait the drop zone is looked at every DROP_LOOK_EVERY
    seconds: his men gone, seen so by Russia's men there, on two looks
    that agree, they land at the drop point. With his men there all the
    while, and Russia's seeing them, there is no opening: in
    DROP_WAIT_MOST seconds they fly home with the men aboard, and are not
    sent again for the same word."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    his_men(w, m, allies, (px, py))
    assert steps(w, allies, m, st, 2)[-1] == "the drop zone not safe" and st.cycle == "hold"
    assert steps(w, allies, m, st, 1) == [None]                     # still there
    his_gone(w, allies)
    assert steps(w, allies, m, st, 2) == [None, "an opening at the drop zone"]
    what, who, (x, y) = w.orders[-1]
    assert what == "unload" and set(who) == {0, 1, 2}
    assert abs(x - px) <= 3 and abs(y - py) <= 3
    assert st.cycle == "out" and st.hold_at is None
    assert any(l.startswith("reflex: an opening at the drop zone: the landing's trade is "
                            "ours (99.0): none of his men seen near the drop point; "
                            "they land at ") for l in w.lines)
    # another drop, and no opening this time
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    his_men(w, m, allies, (px, py))
    steps(w, allies, m, st, 2)
    assert st.cycle == "hold"
    assert steps(w, allies, m, st, 6) == [None] * 6     # his men stay, Russia's see them
    w.sleep(norway.DROP_WAIT_MOST)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "back" and st.turned_back
    what, who, (x, y) = w.orders[-1]
    rx, ry = norway.DROP_RALLY
    assert what == "move" and set(who) == {0, 1, 2} and abs(x - rx) <= 2 and abs(y - ry) <= 2
    assert any(l.startswith(f"norway: no opening at the drop zone in {norway.DROP_WAIT_MOST} s")
               for l in w.lines)
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.go is None and st.cycle == "home"


def test_a_drop_turns_home_at_once_when_russia_s_attack_there_has_gone(monkeypatch):
    """The owner, 4 December 2026: "if Russia hits happens to dissipate
    that it should also leave". A drop made for Russia's word, Russia's
    men seen at the drop point: when fewer than DROP_RUSSIA_LEFT of them
    are seen there, and DROP_AHEAD tiles on toward the city as well (its
    front may have moved on), on two looks running, the Dropships turn
    home at once with the men aboard, before any is put down; the log
    says so, and they are not sent again for the same word."""
    m, w, st, allies = flying_drop(monkeypatch)
    looked = []
    zone_look = norway.zone_look

    def looking(io, st_, mapdata, point, **k):
        looked.append(point)
        return zone_look(io, st_, mapdata, point, **k)
    monkeypatch.setattr(norway, "zone_look", looking)
    assert steps(w, allies, m, st, 2) == [None, None]       # Russia's men there
    russia_gone(w, allies)
    assert steps(w, allies, m, st, 2) == [None, "Russia's attack at the drop point gone"]
    assert st.cycle == "back" and st.turned_back
    what, who, (x, y) = w.orders[-1]
    rx, ry = norway.DROP_RALLY
    assert what == "move" and set(who) == {0, 1, 2} and abs(x - rx) <= 2 and abs(y - ry) <= 2
    assert not [o for o in w.orders if o[0] == "unload"][1:]       # nobody put down
    ahead = norway.ahead_of(st)
    assert ahead == st.front_men and looked.count(ahead) == 2   # looked where its foremost
    said = [l for l in w.lines                                  # men were, too (trial 75)
            if l.startswith("reflex: Russia's attack at the drop point gone: ")]
    assert said and said[0].startswith(
        "reflex: Russia's attack at the drop point gone: 0 of Russia's men seen at the "
        "drop point and 0 where its foremost men were, the minimap showing no battle of "
        "its there, on 2 looks running (16 were seen there at this drop); the Dropships "
        "turn home with the men aboard")
    assert not any("Berlin" in l for l in said)                 # (no city in it)
    assert steps(w, allies, m, st, 1) == [None]              # (no more looks: home)
    n = len(looked)
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.go is None and st.cycle == "home" and len(looked) == n


def test_russia_s_men_beside_the_drop_point_beyond_the_picture_are_looked_for(monkeypatch):
    """Review of step 7b.3: one picture shows about 5 tiles up and down of
    the point it looks at, and the drop zone is 8 tiles round. Russia's
    men 6 to 8 tiles north of the drop point, still in its attack there,
    read as gone and the drop turned home. Before it turns home, where
    the minimap shows them in the drop zone beyond both pictures, the
    camera looks there too and counts them; gone from there as well, the
    drop turns home as before."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    looked = []
    zone_look = norway.zone_look

    def looking(io, st_, mapdata, point, **k):
        looked.append((k.get("label"), point))
        return zone_look(io, st_, mapdata, point, **k)
    monkeypatch.setattr(norway, "zone_look", looking)
    gone(w, "brown")
    men = put(w, m, "brown", (px, py - 6.6), 16, most=1.3)
    assert all(6.0 <= py - w.units[i]["y"] and
               (w.units[i]["x"] - px) ** 2 + (w.units[i]["y"] - py) ** 2
               <= norway.DROP_ZONE_REACH ** 2 for i in men)
    allies.px = {live.to_drawn(w.units[i]["x"] * 32, w.units[i]["y"] * 32) for i in men}
    assert steps(w, allies, m, st, 2) == [None] * 2         # (the second agrees)
    assert st.cycle == "out" and not st.turned_back and st.russia_gone == 0
    beside = [p for label, p in looked if label == "drop-beside"]
    assert beside and all(p[1] < py - 4 for p in beside)
    # gone from there as well (and from the minimap): home, as before
    gone(w, "brown")
    allies.px = set()
    assert steps(w, allies, m, st, 2)[-1] == "Russia's attack at the drop point gone"
    assert st.cycle == "back" and st.turned_back


def test_a_drop_over_its_drop_point_is_not_turned_home(monkeypatch):
    """Review of step 7b.3: whether they were still flying out was judged
    once, after the main look; the look on toward the city and the
    selection that came before the order took over a second, and the
    order to turn home went out after they should have been over the drop
    point, cutting the unload short (men put down, the rest flown off).
    It is judged again just before the order: too late, the drop lands
    whole, and the log says so."""
    m, w, st, allies = flying_drop(monkeypatch)
    russia_gone(w, allies)
    every = norway.DROP_LOOK_EVERY + 0.1
    assert steps(w, allies, m, st, 1) == [None]              # the first look agrees
    assert st.russia_gone == 1
    # (the second look starts 1.6 s before they should be over the drop
    # point: the main look and the count on their key take 1.3 s in the
    # simulated game, and the look on toward the city ends past arrival)
    st.drop_arrive = w.t + every + 1.6
    homes = len([o for o in w.orders if o[0] == "move"])
    assert steps(w, allies, m, st, 1, every) == [None]
    assert len([o for o in w.orders if o[0] == "move"]) == homes   # no order home
    assert st.cycle == "out" and not st.turned_back
    assert any("too late to turn home, they should be over the drop point: the drop "
               "lands" in l for l in w.lines)
    assert not norway.before_landing(w, st)


def test_a_drop_over_its_drop_point_is_left_to_land_when_russia_s_attack_goes(monkeypatch):
    """The owner: "No, Dropships should not come back and pick up". Once
    the Dropships should be over the drop point, their men being put
    down, the drop is not looked at for Russia's attack, nor turned home
    when it has gone: they fly home as the cycle sends them, when the
    unload is done. (Review of step 7b.3: no test stepped past the
    arrival.)"""
    m, w, st, allies = flying_drop(monkeypatch)
    w.sleep(max(0.0, st.drop_arrive - w.t) + 0.2)        # over the drop point
    assert st.cycle == "out" and not norway.before_landing(w, st)
    russia_gone(w, allies)
    homes = len([o for o in w.orders if o[0] == "move"])
    assert steps(w, allies, m, st, 4) == [None] * 4
    assert not any("Russia's attack at the drop point gone" in l for l in w.lines)
    assert len([o for o in w.orders if o[0] == "move"]) == homes   # no order home
    assert st.cycle == "out" and not st.turned_back and st.russia_gone == 0
    home_again(w, allies, m, st)                          # home when the unload is done


def test_a_drop_made_again_for_russia_s_word_turns_home_when_its_attack_has_gone(monkeypatch):
    """A drop made again (the Dropships came home still loaded) is made
    for the word before it: for Russia's "gone east" it turns home, as the
    first did, when Russia's attack at the drop point has gone."""
    m, w, st, allies = flying_drop(monkeypatch)
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    for i in (0, 1):                                    # (full, as they were found)
        w.units[i]["cargo"] = 8
    st.drop_full = {0, 1}
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.redrop and st.last_go[2] == "gone east"
    assert st.russia_most == 16                         # (Russia's men seen there again)
    for i in (0, 1):                                    # (the World unloads at the order)
        w.units[i]["cargo"] = 8
    for u in w.units[3:19]:
        u["inside"] = True
    russia_gone(w, allies)
    assert "Russia's attack at the drop point gone" in steps(w, allies, m, st, 3)
    assert st.cycle == "back" and st.turned_back


def test_a_drop_made_again_for_oslo_goes_to_oslo_itself(monkeypatch):
    """A drop made again for Oslo (Oslo still attacked, the Dropships
    home still loaded) is aimed at Oslo itself, where our allies fight his
    Battleships, as the first was, not behind Russia's front near it, and
    counts the UK's units there as well as Russia's."""
    m, w, st, watch = oslo_flight(monkeypatch)
    assert st.drop_at == (89.5, 54.0) and st.russia_most == 6
    # Russia's men on the minimap ten tiles east of Oslo, on land, his by
    # them: Russia's word would drop in front of them
    watch.px = {live.to_drawn((99.5 + 0.8 * (i % 5)) * 32, (54.0 + 0.8 * (i // 5)) * 32)
                for i in range(20)}
    watch.foe = {live.to_drawn((95.5 + i % 3) * 32, (54.0 + i // 3) * 32) for i in range(9)}
    assert norway.drop_point(watch, "pic", m, norway.OSLO)[0] != (89.5, 54.0)
    home_again(w, watch, m, st)
    st.home_attack = (norway.OSLO, (89.5, 54.0))         # (Oslo still attacked)
    st.came_full = norway.CAME_FULL
    for i in (0, 1):                                    # (full, as they were found)
        w.units[i]["cargo"] = 8
    st.drop_full = {0, 1}
    norway.cycle_step(w, watch, m, st, "pic")
    assert st.cycle == "out" and st.redrop and st.last_go[2] == "oslo"
    assert st.drop_at == (89.5, 54.0)                   # Oslo itself
    assert st.russia_most == 6                          # the UK's units there
    assert any("(again; on the city;" in l for l in w.lines)


def test_a_drop_made_again_for_oslo_keeps_out_while_his_battleships_are_there_alone(monkeypatch):
    """The owner: "it must make sure teal or brown participate - otherwise
    don't get involved in defending Oslo". Dropships home still loaded
    from a drop at Oslo do not go again while his Battleships are believed
    there with none of our allies' units; with our allies there again,
    they do."""
    m, w, st, watch = oslo_flight(monkeypatch)
    home_again(w, watch, m, st)
    st.home_attack = (norway.OSLO, (89.5, 54.0))         # (Oslo still attacked)
    st.oslo_ships_at, st.oslo_allies_at = w.t, -1e9      # his Battleships there alone
    st.came_full = norway.CAME_FULL
    for i in (0, 1):                                    # (full, as they were found)
        w.units[i]["cargo"] = 8
    st.drop_full = {0, 1}
    norway.cycle_step(w, watch, m, st, "pic")
    assert st.go is None and st.cycle == "home" and not st.redrop
    assert not any("came home still loaded" in l for l in w.lines)
    st.oslo_allies_at = w.t                             # our allies there again
    norway.cycle_step(w, watch, m, st, "pic")
    assert st.cycle == "out" and st.redrop and st.drop_at == (89.5, 54.0)


def test_waiting_for_an_opening_ends_at_once_when_russia_s_attack_has_gone(monkeypatch):
    """What is not seen is no opening, so a drop waiting by a zone that
    nobody of ours could see any more waited out the whole DROP_WAIT_MOST
    seconds. Waiting short of the drop point, the Dropships turn home as
    soon as Russia's attack there has gone."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    his_men(w, m, allies, (px, py))
    steps(w, allies, m, st, 2)
    assert st.cycle == "hold"
    russia_gone(w, allies)
    assert steps(w, allies, m, st, 2)[-1] == "Russia's attack at the drop point gone"
    assert st.cycle == "back" and st.turned_back
    assert w.t - st.hold_since < norway.DROP_WAIT_MOST / 6


def test_a_drop_aimed_again_under_a_battlecruiser_watches_russia_where_it_looks(monkeypatch):
    """Review of step 7b.3: Russia's men seen by the look at launch armed
    "Russia's attack at the drop point gone", but after an aim under a
    Battlecruiser off to one side every later look was at the new point,
    away from them, and the drop turned home on the next two looks though
    Russia's attack never moved. Now they count only where the later looks
    take in the place looked at; the first look at the new point counts
    Russia's men there."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    tip = (130.9, 91.0)
    allies = Allies([(tip[0] + 0.9 * (i % 2), tip[1] - 0.9 + 0.9 * (i // 2))
                     for i in range(10)], HIS_BY_WARSAW)
    bulk = (tip[0] + 0.6, tip[1] - 3.5)
    allies.px |= {live.to_drawn((bulk[0] + dx) * 32, (bulk[1] + dy) * 32)
                  for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    first, _ = norway.drop_point(allies, "pic", m, "Berlin 1000")
    put(w, m, "brown", tip, 2, most=1.5)
    put(w, m, "brown", bulk, 12, most=2.0)
    # (his fleet with no ground units under it: under it the landing's
    # trade is not asked, tests/test_norway_trial74.py)
    for k in range(norway.DROP_FLEET):
        w.units.append(dict(kind="battlecruiser", x=first[0] - 1.5 + k, y=first[1] + 4.0,
                            busy=0.0, inside=False, side="his"))
    read = foes.read

    def reading(pic, skip=(), ship_skip=None):
        for i in (0, 1):                # (still flying, loaded)
            w.units[i]["cargo"] = 8
        for u in w.units[3:19]:
            u["inside"] = True
        return read(pic, skip, ship_skip)
    monkeypatch.setattr(foes, "read", reading)
    st.go = (norway.BATTLE, w.t, "gone east")
    w.sleep(norway.GO_DELAY + 1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.zone_look.brown >= norway.DROP_RUSSIA_THERE
    assert ((st.drop_at[0] - first[0]) ** 2 + (st.drop_at[1] - first[1]) ** 2) ** 0.5 \
        >= norway.REAIM                                     # (aimed again)
    # (since trial 75 the drop point is in among his, and whether Russia's
    # attack has gone is asked of the minimap first: its battle shows)
    assert steps(w, allies, m, st, 4) == [None] * 4
    assert st.cycle == "out" and not st.turned_back
    # an aim DROP_SHIFT tiles back is still watched: the look on toward
    # the city comes back over the place looked at
    # (the rule for a drop not at Russia's battle: no foremost men noted)
    st.front_men = None
    st.zone_look.point = st.drop_at = first
    back = (first[0] - 4.0, first[1])
    st.drop_at = back
    st.drop_home = (back[0] + 50.0, back[1])
    assert norway.ahead_of(st) and norway.first_seen_there(st) == 0
    st.drop_at = (first[0] - norway.DROP_SHIFT, first[1])
    assert norway.first_seen_there(st) == st.zone_look.brown


def test_men_the_eyes_cannot_read_are_noticed_on_the_minimap_not_counted():
    """Review of step 7b.3: the eyes read Germany's men only (red pads),
    so Italy's, Spain's and the computer's men in a drop zone counted as
    none, and nothing said so. Men are not counted from the minimap (the
    owner, 4 December 2026), so their colours near the drop point are
    noticed there for the log, and the trade is as before: what the map
    places for them (and the beacons) is left out, and what is beyond
    DROP_ZONE_REACH."""
    from PIL import Image, ImageDraw
    m = trial.load_map()
    point = (40.0, 40.0)
    skip = norway.unread_skip(m)
    pic = Image.new("RGB", (1920, 1080))
    d = ImageDraw.Draw(pic)

    def dot(tile, rgb):
        c, r = live.to_drawn(tile[0] * 32, tile[1] * 32)
        x, y = live.DRAWN["left"] + c, live.DRAWN["top"] + r
        d.rectangle((x - 1, y - 1, x + 1, y + 1), fill=rgb)
        return {(c + dc, r + dr) for dc in (-1, 0, 1) for dr in (-1, 0, 1)}
    near = dot((point[0] + 3, point[1] - 2), (12, 72, 204))          # Italy's
    assert not near & skip
    dot((point[0] + norway.DROP_ZONE_REACH + 4, point[1]), (252, 252, 56))   # beyond
    zone = norway.read_zone(pic, (point[0] - 13, point[1] - 5), point, m)
    assert zone.unread == {"Italy's": 9} and zone.men == 0
    assert norway.zone_words(zone).endswith(
        "; on the minimap near it Italy's colour (9 pixels): their men are not "
        "read on the screen, and not counted")
    # what the map places for them is not noticed: a building of the
    # computer's, and the beacons
    x, y = m["slots"]["6"]["structures"][0]
    there = (x / 32, y / 32)
    pic2 = Image.new("RGB", (1920, 1080))
    d = ImageDraw.Draw(pic2)
    dot(there, (204, 224, 208))
    bx, by = m["beacons"][0]
    dot((bx / 32, by / 32), (204, 224, 208))
    assert norway.unread_near(pic2, there, m) == {}
    assert norway.unread_near(pic2, (bx / 32, by / 32), m) == {}
    assert norway.unread_near("not a picture", point, m) == {}


def test_a_drop_says_once_what_the_eyes_cannot_read_near_it(monkeypatch):
    """In flight, the first look that notices an enemy colour the eyes
    cannot read near the drop point says so in the log, once a drop for
    each colour; the drop's reflexes act as they would without it."""
    m, w, st, allies = flying_drop(monkeypatch)
    monkeypatch.setattr(norway, "unread_near", lambda pic, point, mapdata: {"Italy's": 6})
    assert steps(w, allies, m, st, 3) == [None, None, None]
    said = [l for l in w.lines if "near the drop point the minimap shows" in l]
    assert said == ["norway: drop 1: near the drop point the minimap shows Italy's "
                    "colour: their men are not read on the screen, and not counted"]
    assert st.cycle == "out" and not st.turned_back


def test_russia_s_attack_moved_on_or_never_there_does_not_turn_a_drop_home(monkeypatch):
    """Russia's men gone from the drop point but standing farther on
    toward the city (its front has moved on): the drop goes on. Nor does
    a drop turn home for want of Russia's men when none were seen there:
    not one made for Russia's word, and not one an ally ordered."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    cx, cy = st.drop_home
    k = 10.5 / ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
    gone(w, "brown")
    put(w, m, "brown", (px + (cx - px) * k, py + (cy - py) * k), 16, most=1.5)
    assert steps(w, allies, m, st, 3) == [None] * 3 and st.cycle == "out"
    assert st.zone_look.brown < norway.DROP_RUSSIA_LEFT      # (none at the drop point)
    # none of Russia's men ever seen at the drop point
    for why in ("gone east", "order"):
        m, w, st, allies = flying_drop(monkeypatch, why=why, russia=0)
        assert steps(w, allies, m, st, 3) == [None] * 3 and st.cycle == "out"


def test_an_ordered_drop_turns_home_too_when_russia_s_attack_there_has_gone(monkeypatch):
    """The owner, 5 December 2026, asked whether an "@N drop" should also
    turn home when the attack there has gone (until then only drops for
    Russia's "gone east" did): "Yes." A drop an ally ordered is put behind
    Russia's front as one for Russia's word is; Russia's men seen at the
    drop point at this drop and then gone from it, and from DROP_AHEAD
    tiles on toward the city, on two looks running: the Dropships turn
    home at once with the men aboard, nobody is put down, and they are
    not sent again for that order. While Russia's men are there, and when
    its front has only moved on, the ordered drop goes on."""
    m, w, st, allies = flying_drop(monkeypatch, why="order")
    assert st.last_go[2] == "order"
    assert steps(w, allies, m, st, 2) == [None, None]       # Russia's men there
    russia_gone(w, allies)
    assert steps(w, allies, m, st, 2) == [None, "Russia's attack at the drop point gone"]
    assert st.cycle == "back" and st.turned_back
    what, who, (x, y) = w.orders[-1]
    rx, ry = norway.DROP_RALLY
    assert what == "move" and set(who) == {0, 1, 2} and abs(x - rx) <= 2 and abs(y - ry) <= 2
    assert not [o for o in w.orders if o[0] == "unload"][1:]       # nobody put down
    said = [l for l in w.lines
            if l.startswith("reflex: Russia's attack at the drop point gone: ")]
    assert said and said[0].startswith(
        "reflex: Russia's attack at the drop point gone: 0 of Russia's men seen at the "
        "drop point and 0 where its foremost men were, the minimap showing no battle of "
        "its there, on 2 looks running (16 were seen there at this drop); the Dropships "
        "turn home with the men aboard")
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.go is None and st.cycle == "home"              # not made again
    # its front moved on toward the city, not gone: the ordered drop goes on
    m, w, st, allies = flying_drop(monkeypatch, why="order")
    px, py = st.drop_at
    cx, cy = st.drop_home
    k = 10.5 / ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
    gone(w, "brown")
    put(w, m, "brown", (px + (cx - px) * k, py + (cy - py) * k), 16, most=1.5)
    assert steps(w, allies, m, st, 3) == [None] * 3 and st.cycle == "out"
    # a drop made again for an order (the Dropships came home still
    # loaded) is watched as the order's was: launch keeps the word
    m, w, st, allies = flying_drop(monkeypatch, why="order")
    home_again(w, allies, m, st)
    st.came_full = norway.CAME_FULL
    for i in (0, 1):
        w.units[i]["cargo"] = 8
    st.drop_full = {0, 1}
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.redrop and st.last_go[2] == "order"
    for i in (0, 1):                                        # (still aboard, in the game)
        w.units[i]["cargo"] = 8
    assert st.russia_most >= norway.DROP_RUSSIA_THERE
    russia_gone(w, allies)
    assert steps(w, allies, m, st, 2)[-1] == "Russia's attack at the drop point gone"
    assert st.cycle == "back" and st.turned_back


def test_those_flying_are_on_a_key_of_their_own(monkeypatch):
    """The review: the drop key holds those left at home as well, so an
    order on the way went to them too. The loaded ones that fly from
    their place are put on a key of their own at launch (one the Vultures
    will not want), and an order on the way goes to them alone. Their
    time is reckoned from that place, farther than the rally point."""
    m = trial.load_map()
    eyes_on(monkeypatch)
    fx, fy = norway.FULL_SPOT
    rx, ry = norway.DROP_RALLY
    w = World([("dropship", fx + 0.8 * i, fy) for i in range(2)] +
              [("dropship", rx + 0.8 * i, ry) for i in range(2)] +
              [("marine", 100.0, 100.0) for _ in range(16)])
    for i in range(2):
        w.units[i]["cargo"] = 8
    for u in w.units[4:]:
        u["inside"] = True
    w.groups["5"] = [0, 1, 2, 3]
    st = norway.State()
    st.drop_key, st.drop_count, st.sent_full = "5", 4, 2
    st.landed = {"Barracks", "Starport", "Command Center"}     # (their keys are free)
    assert norway.flight_spare(st) == "6"                       # ("4" left for the Vultures)
    allies = Allies([(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)])
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.flight_key == "6" and w.groups["6"] == [0, 1]
    px, py = st.drop_at
    far = ((px - fx) ** 2 + (py - fy) ** 2) ** 0.5
    assert st.drop_from == norway.FULL_SPOT
    assert st.cycle_at == pytest.approx(st.drop_sent_at + far / norway.DROP_SPEED
                                        + norway.UNLOAD_TIME, abs=0.01)
    for i in (0, 1):                                # (still aboard, in the game)
        w.units[i]["cargo"] = 8
    for u in w.units[4:]:
        u["inside"] = True
    st.vulture_key = None
    assert norway.spare_key(st, (st.drop_key, st.spare_flight)) == "4"   # the Vultures'
    his_men(w, m, allies, (px, py))
    assert steps(w, allies, m, st, 2)[-1] == "the drop zone not safe"
    what, who, _ = w.orders[-1]
    assert what == "move" and set(who) == {0, 1}                # not those at home


def test_only_dropships_on_the_panel_are_taken_for_the_flight():
    """The review: a key that holds nothing leaves the old selection on
    the panel; only Dropships alone are read as the flight. One Dropship
    alone has Move and no Attack; with men aboard their pictures may stand
    where a selection's would (trial 69): still one Dropship."""
    assert norway.dropships_shown(hud("hud_dropship.jpg")) == 1
    for name in ("hud_marine.jpg", "hud_two_scvs.jpg", "hud_scv_idle.jpg",
                 "hud_build_menu.jpg"):
        assert norway.dropships_shown(hud(name)) is None, name
    assert norway.dropships_shown(None) is None


def test_one_dropship_with_men_aboard_is_one_dropship(monkeypatch):
    """Trial 69's card: one Dropship's passengers read as framed pictures.
    Move and no Attack, and men aboard: one Dropship, not a mixed
    selection that is not ours to order."""
    monkeypatch.setattr(live, "move_shown", lambda s: True)
    monkeypatch.setattr(live, "attack_shown", lambda s: False)
    monkeypatch.setattr(live, "frames_shown", lambda s: 3)
    monkeypatch.setattr(live, "frame_kinds", lambda s, n: ["marine"] * n)
    monkeypatch.setattr(live, "cargo_count", lambda s: 5)
    assert norway.dropships_shown("pic") == 1
    monkeypatch.setattr(live, "cargo_count", lambda s: 0)
    assert norway.dropships_shown("pic") is None
    monkeypatch.setattr(live, "attack_shown", lambda s: True)      # marines selected
    monkeypatch.setattr(live, "cargo_count", lambda s: 5)
    assert norway.dropships_shown("pic") is None
    monkeypatch.setattr(live, "frame_kinds", lambda s, n: ["dropship"] * n)
    assert norway.dropships_shown("pic") == 3


def flight_on_its_key(monkeypatch):
    """Two loaded Dropships at the full ones' place sent on an order and
    put on a key of their own (6), two empty ones at home on the drop key
    (5) with them, six marines at home on the army's key (1)."""
    m = trial.load_map()
    eyes_on(monkeypatch)
    fx, fy = norway.FULL_SPOT
    rx, ry = norway.DROP_RALLY
    hx, hy = norway.HOME_FIELD
    w = World([("dropship", fx + 0.8 * i, fy) for i in range(2)] +
              [("dropship", rx + 0.8 * i, ry) for i in range(2)] +
              [("marine", 100.0, 100.0) for _ in range(16)] +
              [("marine", hx + 0.6 * i, hy) for i in range(6)])
    for i in range(2):
        w.units[i]["cargo"] = 8
    for u in w.units[4:20]:
        u["inside"] = True
    w.groups["5"], w.groups["1"] = [0, 1, 2, 3], list(range(20, 26))
    st = norway.State()
    st.drop_key, st.drop_count, st.sent_full = "5", 4, 2
    st.army_keys = ["1"]
    st.landed = {"Barracks", "Starport", "Command Center"}
    allies = Allies([(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)])
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.flight_key == "6" and w.groups["6"] == [0, 1]
    for i in (0, 1):                                # (still aboard, in the game)
        w.units[i]["cargo"] = 8
    for u in w.units[4:20]:
        u["inside"] = True
    return m, w, st, allies


def test_an_emptied_flight_key_gives_no_order_to_what_is_selected(monkeypatch):
    """The review: both Dropships that flew shot down, their key holds
    nothing and the army stays on the panel. No order meant for the
    Dropships goes to the army (it was sent to wait by his men, then
    home); on two counts running the drop is taken as lost, and those on
    the drop key are called home."""
    m, w, st, allies = flight_on_its_key(monkeypatch)
    px, py = st.drop_at
    w.groups["6"], w.groups["5"] = [], [2, 3]       # both shot down
    w.key("1")                                      # the army selected
    his_men(w, m, allies, (px, py))
    st.drop_counted = w.t + 2.0                     # (the first count a little later:
    fired = []                                      # two looks come first)
    for _ in range(10):
        w.sleep(0.6)
        fired.append(norway.drop_reflex_step(w, allies, m, st, "pic"))
        assert not [o for o in w.orders if set(o[1]) & set(range(20, 26))], w.orders
    assert "Dropships lost on the way" in fired and "the drop zone not safe" not in fired
    what, who, (x, y) = w.orders[-1]
    rx, ry = norway.DROP_RALLY
    assert what == "move" and set(who) == {2, 3} and abs(x - rx) <= 2 and abs(y - ry) <= 2
    assert st.cycle == "back" and st.turned_back
    said = [l for l in w.lines if l.startswith("reflex: Dropships lost on the way")]
    assert said and "none of the 2 Dropships that flew shows on their key" in said[0] \
        and "their own key showed none: those on the drop key called home" in said[0]
    assert any("the Dropships to wait could not be selected" in l for l in w.lines)


def test_dropships_sent_one_at_a_time_fly_on_a_key_of_their_own(monkeypatch):
    """The review: when the Dropships together take no Unload they are
    sent one at a time; those that took it go on a key of their own, so
    that the orders on the way go to them alone, not to the empty one at
    home; the aim is put right on all of them, and the landing after a
    wait is given one at a time too."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    w.group_unload = False
    st.drop_full, st.men_aboard = set(), True       # (on the drop key, no box)
    st.landed = {"Barracks", "Starport", "Command Center"}     # (their keys are free)
    allies = Allies([(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)])
    moved = []

    def judge(io, mapdata, st_, point, city, start=None):   # (launch says where from)
        moved.append(point)
        for i in (0, 1):                            # (still aboard, in the game:
            w.units[i]["cargo"] = 8                 # the World unloads at once)
        return (point[0] + 4, point[1]), "moved for the test"
    monkeypatch.setattr(norway, "judge_drop", judge)
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.drop_sent == 2
    assert st.flight_key == st.spare_flight and w.groups[st.flight_key] == [0, 1]
    unloads = [o for o in w.orders if o[0] == "unload"]
    (px0, _), = moved
    assert [who for _, who, _ in unloads] == [(0,), (1,), (0,), (1,)]   # sent, aimed again
    assert all(abs(x - (px0 + 4)) <= 2 for _, _, (x, _) in unloads[2:])
    assert any("; aimed again" in l for l in w.lines)
    assert abs(st.drop_at[0] - (px0 + 4)) <= 1
    for i in (0, 1):                                # (still aboard, in the game)
        w.units[i]["cargo"] = 8
    for u in w.units[3:19]:
        u["inside"] = True
    px, py = st.drop_at
    put(w, m, "brown", (px, py), 16)                # Russia's men there (they see it)
    his_men(w, m, allies, (px, py))
    assert steps(w, allies, m, st, 2)[-1] == "the drop zone not safe"
    what, who, _ = w.orders[-1]
    assert what == "move" and set(who) == {0, 1}    # not the empty one at home
    his_gone(w, allies)                             # he has gone
    assert steps(w, allies, m, st, 2)[-1] == "an opening at the drop zone"
    landed = [o for o in w.orders if o[0] == "unload"][len(unloads):]
    assert [who for _, who, _ in landed] == [(0,), (1,)]
    assert all(abs(x - px) <= 3 and abs(y - py) <= 3 for _, _, (x, y) in landed)


def test_they_wait_out_of_his_reach_though_he_is_seen_late(monkeypatch):
    """The review: his men seen only when the Dropships are twenty tiles
    from the drop point (two looks a second and a half apart take them
    some twelve tiles nearer). Where they wait is looked for back along
    the whole way home, not only to where they are, and away from all of
    his men on the minimap, a body of them farther back on the way as
    well."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    fx, fy = st.drop_from
    d = ((px - fx) ** 2 + (py - fy) ** 2) ** 0.5
    w.sleep((d - 20) / norway.DROP_SPEED - (w.t - st.drop_sent_at))
    hx, hy = norway.where_flying(st, w.t)
    assert 19 <= ((px - hx) ** 2 + (py - hy) ** 2) ** 0.5 <= 21
    his_men(w, m, allies, (px, py))
    bx, by = px + (fx - px) * 27 / d, py + (fy - py) * 27 / d     # 27 tiles back
    allies.foe |= {live.to_drawn((bx + dx) * 32, (by + dy) * 32)
                   for dx in range(-2, 3) for dy in range(-2, 3)}
    fired = steps(w, allies, m, st, 3, every=0.5)
    assert "the drop zone not safe" in fired
    qx, qy = st.hold_at
    for c, r in allies.foe:
        x, y = live.from_drawn(c, r)
        assert ((x / 32 - qx) ** 2 + (y / 32 - qy) ** 2) ** 0.5 >= norway.DROP_HOLD_OFF - 1
    assert st.hold_from is not None and st.hold_from != st.hold_at


def test_one_wait_a_drop_and_the_landing_reckoned_from_where_they_are(monkeypatch):
    """The review: told to wait far out, the Dropships are not where they
    wait the moment they are told: an opening a moment later lands them
    from where they are reckoned to be, and they are called home only
    once they can have put the men down. A false opening does not start
    the wait again: one deadline a drop for all its waits."""
    # (slower Dropships here: two looks at the zone take some 4 s, and the
    # opening is to come while they are still on their way to wait)
    monkeypatch.setattr(norway, "DROP_SPEED", 2.0)
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    his_men(w, m, allies, (px, py))
    assert steps(w, allies, m, st, 2)[-1] == "the drop zone not safe" and st.cycle == "hold"
    deadline = st.cycle_at
    assert deadline == pytest.approx(w.t + norway.DROP_WAIT_MOST, abs=1)
    (qx, qy), (sx, sy), since = st.hold_at, st.hold_from, st.hold_since
    told = ((qx - sx) ** 2 + (qy - sy) ** 2) ** 0.5
    assert told > 12                                # far from where they wait
    his_gone(w, allies)                             # he has gone
    assert steps(w, allies, m, st, 2)[-1] == "an opening at the drop zone"
    assert st.cycle == "out"
    hx, hy = st.drop_from                           # (where they were reckoned to be)
    left = max(0.0, told - (st.drop_sent_at - since) * norway.DROP_SPEED)
    assert left > 1 and abs(((hx - qx) ** 2 + (hy - qy) ** 2) ** 0.5 - left) <= 0.5
    far = ((px - hx) ** 2 + (py - hy) ** 2) ** 0.5
    assert st.drop_arrive == pytest.approx(st.drop_sent_at + far / norway.DROP_SPEED, abs=0.01)
    assert st.cycle_at == pytest.approx(st.drop_arrive + norway.UNLOAD_TIME, abs=0.01)
    # he is back as they come in: they wait again, by the same deadline
    his_men(w, m, allies, (px, py))
    fired = steps(w, allies, m, st, 2)
    assert fired[-1] == "the drop zone not safe" and w.t < st.drop_arrive + 5
    assert st.cycle == "hold" and st.cycle_at == deadline
    qx, qy = st.hold_at                             # (out of his reach again)
    for c, r in allies.foe:
        x, y = live.from_drawn(c, r)
        assert ((x / 32 - qx) ** 2 + (y / 32 - qy) ** 2) ** 0.5 >= norway.DROP_HOLD_OFF - 1


def test_the_men_reckoned_aboard_are_those_seen_aboard_not_a_full_load_each(monkeypatch):
    """The review: every Dropship on the key flies when none is known
    full, the empty ones too; reckoned eight men each, three Dropships
    with one load aboard took on his sixteen men and a bunker. The men
    reckoned aboard are those seen (and sent) aboard at the field, each
    Dropship's seats by its tile; sent one at a time, those each card
    shows; sent from the full ones' place, a full load each."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    w.units[1]["cargo"] = 0                         # one loaded of three
    st.drop_full, st.men_aboard = set(), True
    st.field_seats = {(150, 30): 8, (151, 30): 0}   # (as the field loader saw them)
    allies = Allies([])                             # (nobody of Russia's near)
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "out" and st.drop_sent == 3 and st.drop_men == 8
    w.units[0]["cargo"] = 8                         # (still aboard, in the game)
    px, py = st.drop_at
    put(w, m, "his", (px, py), 16)                  # his sixteen men there
    gun = ((px + 3) * 32, py * 32)
    monkeypatch.setattr(trial, "guns_standing", lambda watch, pic, mapdata: ([gun], [gun]))
    monkeypatch.setattr(trial, "gun_kind", lambda mapdata, g: "bunker")
    assert steps(w, allies, m, st, 2)[-1] == "the drop zone not safe"
    said = [l for l in w.lines if l.startswith("reflex: the drop zone not safe: ")]
    assert "8 marine against 18 marine" in said[0]
    # what the field loader sees is what it reckons
    st2 = norway.State()
    norway.seats_at(st2, (150, 30), 3)
    norway.seats_at(st2, (150.4, 30.2), 5)          # (the same Dropship, seen again)
    norway.seats_at(st2, (160, 30), 2)
    assert norway.seats_believed(st2) == 7
    norway.seats_at(st2, (160, 30), None)           # (full: flown to the full ones)
    st2.sent_full = 1
    assert norway.seats_believed(st2) == 5 + 8


def test_the_drop_zone_trade_reads_russia_strictly_and_leaves_out_buildings(monkeypatch):
    """Step 7b.3 (the owner, 4 December 2026: "don't count men from mini
    map dots"): the landing's trade is taken from a look at the drop zone,
    the men on both sides as the eyes read them there. Trial 70's look at
    its second drop zone, by Berlin: Russia's men there, as the minimap
    could not tell (there, 55 allied pixels within reach, a man a pixel),
    and none of his: the eyes read four of his men on Germany's buildings
    there, which are left out. Russia's brown is read strictly on the
    screen too (eyes/live.py, tests/test_allies.py)."""
    m = trial.load_map()
    pic = Image.open("tests/data/allies_russia_drop_zone_trial70.jpg").convert("RGB")
    view = (104, 86)                                # (the drop point (117, 92) looked at)
    shown = live.view_shown(pic)
    assert abs(shown[0] - view[0]) <= norway.VIEW_SLACK and \
        abs(shown[1] - view[1]) <= norway.VIEW_SLACK
    assert foes.read(pic).men >= 3                  # (the buildings' red, not left out)
    zone = norway.read_zone(pic, view, (117.0, 92.0), m)
    assert zone.men == 0 and zone.tanks == 0 and not zone.ships and not zone.fighters
    assert 7 <= zone.brown <= 12 and zone.teal == 0  # (nine within reach; a group farther)
    # (the review: those four lie 9.6 to 12.5 tiles from that drop point, out
    # of reach anyway. A drop point among them: the circles round the map's
    # buildings leave them out, and without the circles they would count)
    among = (107.5, 93.0)
    assert norway.read_zone(pic, view, among, m).men == 0
    monkeypatch.setattr(trial, "buildings_on_view", lambda mapdata, view_: [])
    assert norway.read_zone(pic, view, among, m).men >= 3
    monkeypatch.undo()
    st = norway.State()
    st.drop_at, st.drop_flew, st.drop_men = (117.0, 92.0), 3, 16
    st.drop_from, st.drop_sent_at = norway.DROP_RALLY, 0.0
    q, said, seen = norway.zone_trade(st, zone, 1.0)
    assert q == 99.0 and seen and said == "none of his men seen near the drop point"
    # his men, a tank, a Battlecruiser and a bunker there: ours are the men
    # aboard and our allies' men seen; two of Russia's are not the zone in sight
    his = types.SimpleNamespace(men=20, tanks=1, ships=[(900, 400)], fighters=0,
                                brown=2, teal=0)
    q, said, seen = norway.zone_trade(st, his, 1.0, bunkers=1)
    assert said.startswith("18 marine against 22 marine, 1 dragoon, 1 battlecruiser: ")
    assert said.endswith(" (a bunker as 2 men)") and q < norway.DROP_KEEP and not seen
    st.drop_men = 0                                 # nobody aboard, none of ours seen
    his.brown = 0
    assert norway.zone_trade(st, his, 1.0)[:2] == (0.0, "no men of ours")


def test_the_drop_zone_reads_his_battlecruisers_over_his_buildings():
    """Step 7b.4: his ships fly over his cities, and the circles round the
    map's buildings, which keep their red from being read as his men,
    took in the ships above them too (and the ships' paint left over was
    read as men). A picture of Russia's trial 47 at Berlin: three
    Battlecruisers over a building of his. The drop zone leaves out only
    the map's wrecks for ships (the hull the eyes look for, eyes/foes.py,
    keeps his men and the wrecks out besides); his men are still left
    out on the buildings (the test above)."""
    m = trial.load_map()
    pic = Image.open("tests/data/foes_ships_over_berlin_trial47.jpg").convert("RGB")
    view = live.view_shown(pic)
    old = foes.read(pic, trial.buildings_on_view(m, view))  # (as the drop zone read them:
    assert old.ships == 0 and old.men > foes.read(pic).men  # their paint taken for men)
    zone = norway.read_zone(pic, view, (108.0, 97.0), m)    # (a drop point by them)
    assert len(zone.ships) == 3 and zone.men == foes.read(pic).men


def test_the_wait_keeps_off_a_gun_that_stands_unseen(monkeypatch):
    """The review: a turret under the view's rectangle stands, though its
    colour cannot be seen there; the trade counts only the bunkers seen,
    but where the Dropships wait keeps out of reach of every gun that
    stands."""
    m, w, st, allies = flying_drop(monkeypatch)
    px, py = st.drop_at
    his_men(w, m, allies, (px, py))
    his = [live.from_drawn(c, r) for c, r in allies.foe]
    hx, hy = norway.hold_point(st.drop_at, st.drop_origin, his, [])
    gun = (hx * 32, hy * 32)                        # where they would have waited
    monkeypatch.setattr(trial, "guns_standing", lambda watch, pic, mapdata: ([gun], []))
    assert steps(w, allies, m, st, 2)[-1] == "the drop zone not safe"
    qx, qy = st.hold_at
    reach = norway.trades.unit("turret")["air"][4] + 1
    assert ((qx - hx) ** 2 + (qy - hy) ** 2) ** 0.5 >= reach - 0.5


# ------------------------------------------------- the table of answers (step 7.4)
def test_norway_s_table_of_answers_fits_and_every_row_acts():
    """Step 7 (docs/adaptive-plan.md): the owner's answers for Norway are a
    table (data/answers_norway.json). It fits Norway's signs, jobs and
    settings. Every row acts: the two Finland rows (step 7.5), the
    Dropships not back, the Starport lost and the Barracks lost (step
    7.6), home attacked (step 7.7), the catch-all (step 7b: the owner,
    4 December 2026, "have Norway tell the allies in chat"), and the two
    of Germany's Battleships at Oslo (step 7b.4, the owner's answer that
    day). The owner confirmed the rows that day, but for the lost
    Starport and Barracks, which are rebuilt instead (step 7b.5, with
    the lost Command Center): those three are confirmed since his
    answers of 5 December 2026 to the questions put after that step (the
    rebuild's money first at a tax, also while the enemy is at home:
    "Yes"; the 12 s and three looks before a building is named gone:
    "Acceptable"), and with them the row for a lost Factory ("Should a
    lost Factory be rebuilt?" "Yes."). The row that sends the army at
    Finland again after every failure (trial 72) is confirmed since his
    answers of 11 December 2026 ("Are 24 men and a count every 20 s right
    for going again?" "Yes."): no row is a proposal now, though numbers
    in the rows still are, and each row says which. The row for Oslo
    cleared of the enemy only carries out two of his points after trial
    74, which it quotes (the men aboard again, a depot to retake the
    city); its numbers are proposals."""
    w = World([])
    jobs = norway.norway_jobs(w, norway.State())
    assert jobs.answers is not None
    rows = jobs.answers.situations
    assert {s["name"] for s in rows} >= {"Finland not taken", "the Starport lost",
                                         "the Barracks lost", "the Command Center lost",
                                         "nothing listed fits"}
    # ("supply at its limit", after trial 75, carries out the owner's
    # words of 12 December 2026 and acts; its numbers are proposals)
    assert not [s["name"] for s in rows if s.get("proposed")]
    acting = {s["name"] for s in rows if s.get("act") is not False}
    assert acting == {"Finland not taken", "Finland taken late", "Finland not taken again",
                      "the Dropships did not come back", "the Starport lost",
                      "the Barracks lost", "the Command Center lost", "the Factory lost",
                      "home attacked", "nothing listed fits",
                      "Oslo cleared of the enemy", "supply at its limit",
                      "Germany's Battleships at Oslo, our allies there",
                      "Germany's Battleships at Oslo, none of our allies there"}
    assert any("situations in the table of answers, 0 of them proposed" in l for l in w.lines)
    # (each line the table says fits the chat's 60 characters, filled with
    # the longest job name it can take)
    longest = max((j.name for j in jobs.all), key=len)
    for s in rows:
        for a in s["answer"]:
            if a["do"] == "say":
                line = job_rules.fill(a["text"], {"job": longest, "why": ""})
                assert len(line) <= 60, line


def test_a_job_that_fails_with_no_row_of_its_own_is_held_and_the_allies_told(monkeypatch):
    """The catch-all acts (the owner, 4 December 2026): a job it lists that
    fails by its own test, with no situation of its own standing, is
    stopped (what we have is held: the script would have tried again and
    again), and the allies read "Norway: Murmansk failed; holding what we
    have."; the reason is in the log."""
    w = World([])
    st = norway.State()
    jobs = norway.norway_jobs(w, st)
    port = jobs.by_name["Murmansk"]
    ctx = types.SimpleNamespace(st=st, io=w, mapdata=None, watch=None, picture=None)
    st.army_keys = ["1"]                            # (the army was keyed)
    jobs.check(ctx)
    assert port.state == job_rules.WAITING and not st.to_say
    st.port_tries = norway.PORT_TRIES_MOST          # Russia's Starport still stands
    jobs.check(ctx)
    assert port.state == job_rules.FAILED
    assert "Norway: Murmansk failed; holding what we have." in st.to_say
    said = [l for l in w.lines if "situation 'nothing listed fits'" in l]
    assert len(said) == 1 and "20 attacks on Russia's Starport and it still stands" in said[0]
    assert "written down" not in said[0] and "proposed" not in said[0]
    jobs.check(ctx)                                 # (once)
    assert st.to_say.count("Norway: Murmansk failed; holding what we have.") == 1


def test_a_building_not_shown_three_reads_running_is_taken_for_lost(monkeypatch):
    """The Barracks and the Starport lost, as signs for the table. A key
    that holds nothing leaves the old selection shown, so the read is
    only "not the building", where it is looked at anyway: the Starport's
    key when Dropships are ordered, a click on the Barracks' place when
    marines are. Three reads running say it is lost; a good read starts
    the count again. The board's alarm says it too."""
    from eyes import numbers
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: w.money)
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: 999)
    st.landed.add("Barracks")
    st.at["Barracks"] = (149.0, 39.0)
    c = types.SimpleNamespace(st=st)
    for _ in range(norway.LOST_READS):          # (the Barracks is not there)
        assert norway.barracks_lost(c) is None
        w.sleep(norway.TRAIN_EVERY + 1)
        assert norway.train_marines(w, m, st, "pic", 0.0) == 0
    assert norway.barracks_lost(c) == "the Barracks not shown where it should be, 3 reads in a row"
    w.buildings["Barracks"] = (149.0, 39.0)     # (it stands after all)
    w.sleep(norway.TRAIN_EVERY + 1)
    assert norway.train_marines(w, m, st, "pic", 0.0) > 0
    assert norway.barracks_lost(c) is None
    # the Starport: its key holds nothing, and the army is selected
    w.sel = [3, 4]
    for _ in range(norway.LOST_READS):
        assert norway.starport_lost(c) is None
        assert norway.order_dropships(w, st, 2) == 0
    assert norway.starport_lost(c) == "the Starport not shown where it should be, 3 reads in a row"
    w.building_keys[norway.KEYS["Starport"]] = "Starport"
    assert norway.order_dropships(w, st, 2) == 2
    assert norway.starport_lost(c) is None
    st.board = types.SimpleNamespace(alarms={"the Starport is gone": types.SimpleNamespace(
        value="none of our colour where it stood (two looks)")})
    assert norway.starport_lost(c) == "the board: none of our colour where it stood (two looks)"


def test_the_signs_of_the_table_are_read_off_norway_s_state():
    """The Dropships did not come back: home after a drop with half or
    fewer of those that flew back on the key, until the key holds twelve
    again. Finland taken late: cleared by the second attack."""
    st = norway.State()
    c = types.SimpleNamespace(st=st)
    st.cycle, st.drops, st.drop_sent, st.drop_count, st.drop_stayed = "home", 1, 9, 4, 0
    assert norway.dropships_not_back(c) == \
        "4 of the 9 that flew back on the key after drop 1 (4 on it)"
    st.drop_count = norway.DROPSHIPS - 1        # (more made: it still stands)
    assert norway.dropships_not_back(c)
    st.drop_count = norway.DROPSHIPS
    assert norway.dropships_not_back(c) is None
    st.drop_count = 6                           # (more than half came back)
    assert norway.dropships_not_back(c) is None
    assert norway.finland_taken_late(c) is None
    st.finland_clear, st.finland_again_at = True, 160.0
    assert norway.finland_taken_late(c) == "Finland cleared by the second attack"


# ------------------------------------------- Finland not taken (step 7.5)
def finland_lost(monkeypatch, seconds=420, taken_late=False, men=(50, 0), lost_after=(),
                 followers=None):
    """The opening in the small game with Germany's red in Finland for
    good and the army lost there at 1:00: its keys then hold nothing (the
    game leaves the old selection shown) and the minimap shows none of
    ours in Finland. The marines and the keying of the next
    reinforcements stand in for themselves (the World tests the real
    keying): the marines are ordered every TRAIN_EVERY seconds once the
    Barracks is down, and the reinforcements put on keys 1 and 2 make an
    army again. `taken_late`: Finland falls to that second army. `men`:
    the men seen at the gathering places at each count, in turn (the
    last for good); the gathering takes them all. `lost_after`: the
    seconds after each gathering at which that army is lost too (None,
    or none given: it lives). `followers`: the men seen at the gathering
    places at each count while a retake runs, in turn (the last for
    good); None: nobody is looked for then (the men who follow a retake
    have their own tests), so the counts in `men` are the counts for
    going again, as before."""
    game, m, watch, st = setup(monkeypatch, red_looks=10 ** 6)
    game.lost_at = 60.0
    monkeypatch.setattr(norway, "OPENING_TIME", seconds)
    said, trained, keyed = [], [], []
    real_log, real_click = game.log, game.click

    def log(text):
        said.append((game.t, text))
        real_log(text)
    game.log = log

    def click(x, y, button="left"):
        game.clicked.append((game.t, x, y, button))
        real_click(x, y, button)
    game.clicked, game.click = [], click

    def train(io, m_, st_, pic, t0):
        if "Barracks" not in st_.landed or io.now() - st_.trained_at < norway.TRAIN_EVERY:
            return 0
        st_.trained_at = io.now()
        trained.append((io.now(), st_.camp_home or norway.HOME_FIELD))
        return 5
    monkeypatch.setattr(norway, "train_marines", train)

    counts = list(men)
    game.counted, game.follow_counted, game.followed = [], [], []
    coming = list(followers or ())
    if followers is None:
        monkeypatch.setattr(norway, "_follow_due", lambda c: False)

    def standing(io, st_, places, left=()):
        if norway.retake_running(st_):
            n = coming.pop(0) if len(coming) > 1 else coming[0]
            game.follow_counted.append((io.now(), n, tuple(places)))
        else:
            n = counts.pop(0) if len(counts) > 1 else counts[0]
            game.counted.append((io.now(), n, tuple(places)))
        return {p: (n if i == 0 else 0) for i, p in enumerate(places)}
    monkeypatch.setattr(norway, "men_standing", standing)

    def gather(io, st_, places, way, mapdata=None, follow=False):
        if follow:                      # (the army's keys are left as they are)
            game.followed.append((io.now(), tuple(places), tuple(way)))
            return 0, game.follow_counted[-1][1], True
        keyed.append((io.now(), tuple(places)))
        after = lost_after[len(keyed) - 1] if len(keyed) <= len(lost_after) else None
        game.lost_at = None if after is None else io.now() + after
        if taken_late:
            game.red_looks = game.attacks + 3
        st_.army_keys, st_.army_held = ["1", "2"], {"1": 12, "2": 12}
        return 24, 0, False
    monkeypatch.setattr(norway, "gather_army", gather)
    norway.opening(game, watch, m, st, "first")
    return game, st, said, trained, keyed


def when(said, words, after=-1.0):
    return next((t for t, text in said if words in text and t > after), None)


def test_finland_not_taken_norway_still_does_useful_things_five_minutes_later(monkeypatch):
    """Step 7.5 (docs/adaptive-plan.md, phase 2's test): Finland is not
    taken, and five minutes later Norway is still doing useful things.
    The table's answer acts: the attack stops (no more orders to keys that
    hold nothing, so whatever happens to be selected is not sent into
    Finland), whoever is left walks back to Kiruna, the Barracks lands at
    home by the camp and makes marines that gather at Kiruna, the allies
    are told, and the army goes again with the next reinforcements (the
    map's 48 marines at 2:31). That attack is given its 150 s; it does
    not take Finland either, and the survivors walk back."""
    game, st, said, trained, keyed = finland_lost(monkeypatch)
    lines = [text for _, text in said]
    first = when(said, "jobs: Finland: running -> failed (")
    deadline = norway.FINLAND_DEADLINE + norway.FINLAND_GRACE
    assert first is not None and deadline <= first < deadline + 3
    assert "0 of ours there" in next(l for l in lines if l.startswith("jobs: Finland: running -> failed"))
    acted = [l for l in lines if l.startswith("jobs: situation 'Finland not taken': ")]
    assert len(acted) == 2 and not any("written down" in l for l in acted)
    assert "norway: Finland not taken: 0 men on 0 of the 2 army keys walk back to Kiruna; " \
        "the Barracks back by the camp" in lines
    # the attack stops: no order from the failure until the reinforcements
    again = keyed[0][0]
    assert not [t for t in game.attack_at if first < t < again]
    assert not [t for t, l in said if first < t < again and l.startswith("norway: the army attacks")]
    kiruna = live.minimap_point(norway.KIRUNA[0] * norway.T, norway.KIRUNA[1] * norway.T)
    assert not [c for c in game.clicked if first < c[0] < again and c[1:] == (*kiruna, "right")]
    # the Barracks at home, making marines that gather at Kiruna
    assert "norway: Barracks down at home by the camp (Finland not taken)" in lines
    bx, by = st.at["Barracks"]
    assert abs(bx - 126) < 6 and abs(by - 24) < 6 and "Barracks" in st.landed
    assert trained and trained[0][0] < first + 30
    assert all(rally == norway.KIRUNA for _, rally in trained)
    gaps = [b - a for (a, _), (b, _) in zip(trained, trained[1:])]
    assert max(gaps) < norway.TRAIN_EVERY + 3     # (a pass with a long turn in it)
    # the allies are told; the second attack with the next reinforcements
    chat = [l for l in lines if l.startswith("chat to allies: ")]
    assert chat.count("chat to allies: Norway: Finland not taken. Regrouping at Kiruna.") == 2
    assert chat.count("chat to allies: Norway: we go again with the next reinforcements.") == 1
    assert len(keyed) == 1 and keyed[0][1] == (norway.KIRUNA,)
    due = (225 + norway.AGAIN_AFTER) / trial.COUNTDOWN_RATE
    assert due <= again < due + 2
    assert [t for t in game.attack_at if t > again]
    second = when(said, "jobs: Finland: running -> failed (", after=again)
    assert second is not None and second >= again + norway.AGAIN_MOST
    assert "norway: Finland not taken: 24 men on 2 of the 2 army keys walk back to Kiruna" in lines
    assert not [t for t in game.attack_at if t > second]
    assert not [t for t, l in said if t > second and l.startswith("norway: the army attacks")]
    # five minutes after the first failure: still at work
    assert [t for t, _ in trained if first + 240 <= t <= first + 300]
    assert {"Command Center", "Barracks"} <= st.landed and st.depots_ordered
    assert "Finland failed" in st.jobs.facts()
    assert not st.finland_clear and "Starport" not in st.landed


def test_finland_taken_by_the_second_attack_the_script_goes_on(monkeypatch):
    """Step 7.5: Finland falls to the second attack. The table's answer
    for it puts back what the first answer changed: new marines walk to
    the field in Finland again, money is kept for the Dropships, and the
    allies are told; the script goes on from there (Russia's Starport,
    ours down at Murmansk, Shetland). The Barracks stays at home."""
    game, st, said, trained, keyed = finland_lost(monkeypatch, taken_late=True)
    lines = [text for _, text in said]
    cleared = when(said, "norway: Finland cleared of Germany's buildings")
    assert cleared is not None and cleared > keyed[0][0]
    assert "jobs: situation 'Finland taken late': " \
        "Finland cleared by the second attack" in lines
    assert "chat to allies: Norway: Finland taken." in lines
    assert st.finland_clear and st.camp_home is None and not st.no_dropship_budget
    assert when(said, "Starport landed at Murmansk", after=cleared) is not None
    assert all(rally == norway.HOME_FIELD for t, rally in trained if t > cleared + 1)
    assert all(rally == norway.KIRUNA for t, rally in trained if t < cleared)
    assert not [l for l in lines if l.startswith("norway: Barracks told to land")
                and "126, 24" not in l]
    assert any(l.startswith("norway: opening over after ") for l in lines)
    assert len([l for l in lines if l.startswith("jobs: Finland: running -> failed")]) == 1


def test_the_regroup_orders_only_keys_that_show_men(monkeypatch):
    """A key whose men are all dead holds nothing, and the game leaves the
    old selection shown: the regroup reads the screen once it has caught
    up and orders only men. An SCV at its depot, or a Dropship, left
    selected is not sent to Kiruna; a key whose men were selected
    already is ordered all the same."""
    eyes_on(monkeypatch)
    kx, ky = norway.KIRUNA
    units = [("marine", 140 + 0.6 * i, 30.0) for i in range(3)] + \
        [("scv", 100.0, 40.0), ("dropship", 150.0, 10.0)]
    w = World(units)
    w.lag = 0.2                         # (the screen answers late)
    w.groups["1"], w.groups["2"] = [0, 1, 2], []
    st = norway.State()
    st.army_keys = ["1", "2"]
    for leftover in ([3], [4]):         # the SCV, then the Dropship, selected
        w.orders, w.sel = [], leftover
        w.t += 1.0
        norway._regroup(types.SimpleNamespace(io=w, st=st))
        moved = [o for o in w.orders if o[0] == "move"]
        assert len(moved) == 1 and moved[0][1] == (0, 1, 2)
        tx, ty = moved[0][2]
        assert abs(tx - kx) <= 2 and abs(ty - ky) <= 2
        assert w.lines[-1] == "norway: Finland not taken: 3 men on 1 of the 2 army keys " \
            "walk back to Kiruna"
    st.army_keys = ["1"]                # its men selected already
    w.orders, w.sel = [], [0, 1, 2]
    w.t += 1.0
    norway._regroup(types.SimpleNamespace(io=w, st=st))
    assert [o[1] for o in w.orders if o[0] == "move"] == [(0, 1, 2)]
    st.army_keys = ["2"]                # nobody left: the SCV stays at work
    w.orders, w.sel = [], [3]
    w.t += 1.0
    norway._regroup(types.SimpleNamespace(io=w, st=st))
    assert w.orders == [] and w.lines[-1].startswith("norway: Finland not taken: 0 men on 0 of")
    # the Barracks in the air goes back by the camp; shot down, its key
    # holds nothing and the men above stay shown: they are not sent there.
    # (The game's card is only the first button: Move, with no panel.)
    w.card = lambda: types.SimpleNamespace(card=Snap(w).card, kinds=[], sel=[])
    st.army_keys, st.lifted = ["1"], {"Barracks": 0.0}
    camp = (*live.minimap_point(*norway.BARRACKS_WAIT), "right")
    w.building_keys["6"], w.flying = "Barracks", {"Barracks"}
    w.orders, w.sel, w.building, before = [], [3], None, len(w.clicks)
    w.t += 1.0
    norway._regroup(types.SimpleNamespace(io=w, st=st))
    assert w.clicks[before:].count(camp) == 1
    assert [o[1] for o in w.orders] == [(0, 1, 2)]
    assert w.lines[-1].endswith("walk back to Kiruna; the Barracks back by the camp")
    del w.building_keys["6"]            # shot down
    w.orders, w.sel, w.building, before = [], [3], None, len(w.clicks)
    w.t += 1.0
    norway._regroup(types.SimpleNamespace(io=w, st=st))
    assert camp not in w.clicks[before:]
    assert [o[1] for o in w.orders] == [(0, 1, 2)]
    assert w.lines[-1].endswith("walk back to Kiruna")


def test_a_retake_s_stages_are_attack_moves(monkeypatch):
    """Trial 72: the second attack walked from the Finland spot to Factory
    10 and Helsinki by plain moves, as the first does, past the 24 elite
    marines the map had given Germany there at 1:07; 67 pixels of ours
    were gone in 15 s. The first attack's stages stay as the owner set
    them; in a retake every one of them is an attack-move, with the
    owner's waits."""
    game, st, said, trained, keyed = finland_lost(monkeypatch, seconds=230)
    again = keyed[0][0]
    stages = [(t, l) for t, l in said if l.startswith("norway: the army ")
              and (" moves to " in l or " attacks at " in l)]
    first = [l for t, l in stages if t < again]
    assert [" attacks at " in l for l in first] == \
        [attack for xy, attack, wait in norway.ARMY_STAGES]
    assert [" attacks at " in l for l in first] == [False, True, False, False, True, True]
    retake = [(t, l) for t, l in stages if t >= again]
    assert len(retake) == len(norway.ARMY_STAGES) - 1       # (the gathering was the first)
    assert all(" attacks at " in l for t, l in retake)
    assert [l.split("(")[-1] for t, l in retake] == \
        [f"{xy[0]}, {xy[1]})" for xy, attack, wait in norway.ARMY_STAGES[1:]]
    waits = [b - a for (a, _), (b, _) in zip(retake, retake[1:])]
    assert all(wait <= took < wait + 2.5 for took, (xy, attack, wait)
               in zip(waits, norway.ARMY_STAGES[2:]))
    # and no plain move is given at a stage's place after the gathering
    T = norway.T
    places = {live.minimap_point(xy[0] * T, xy[1] * T) for xy, a, w in norway.ARMY_STAGES[1:]}
    assert not [c for c in game.clicked if c[0] >= again and c[3] == "right"
                and c[1:3] in places]


def test_a_retake_is_tried_again_whenever_enough_men_have_gathered(monkeypatch):
    """Trial 72: "Finland again" was a job for once; after its failure
    nothing gathered anybody, and for the last 100 s the men at Kiruna,
    the Light Tanks at the camp and the new marines stood idle. Now the
    table starts the job afresh after every failure (the row confirmed
    by the owner on 11 December 2026): the
    men at the gathering places are counted by eye every
    AGAIN_LOOK_EVERY seconds, and with AGAIN_ENOUGH or more they go
    again. A retake whose army keys show no men any more ends at once:
    its 40 s and its 150 s are not waited for, and no order goes to keys
    that hold nobody."""
    game, st, said, trained, keyed = finland_lost(
        monkeypatch, seconds=520, men=(50, 10, 10, 30, 0), lost_after=(None, 25))
    lines = [text for _, text in said]
    fails = [t for t, l in said if l.startswith("jobs: Finland: running -> failed (")]
    assert len(keyed) == 2 and len(fails) == 3
    # the first retake lived and was given its 150 s
    assert fails[1] >= keyed[0][0] + norway.AGAIN_MOST
    acted = [l for l in lines if l.startswith("jobs: situation 'Finland not taken again': ")]
    assert len(acted) == 2
    # the counts after it: 10, 10, then 30 who go
    counts = [(t, n) for t, n, places in game.counted]
    assert [n for t, n in counts[:5]] == [50, 10, 10, 30, 0]
    assert all(places[0] == norway.KIRUNA for t, n, places in game.counted)
    assert counts[1][0] >= fails[1] + norway.AGAIN_LOOK_EVERY - 1   # (after the regroup)
    gaps = [b[0] - a[0] for a, b in zip(counts[1:4], counts[2:4])]
    assert all(norway.AGAIN_LOOK_EVERY <= g < norway.AGAIN_LOOK_EVERY + 4 for g in gaps)
    few = f"norway: 10 men seen at the gathering places: Finland is tried again " \
        f"with {norway.AGAIN_ENOUGH} or more"
    assert lines.count(few) == 1                            # (said once, counted twice)
    assert not [t for t in game.attack_at if fails[1] < t < keyed[1][0]]
    assert keyed[1][0] == counts[3][0]
    # the allies are told once a go, and of the first by the table
    chat = [l for l in lines if l.startswith("chat to allies: ")]
    assert chat.count("chat to allies: Norway: we go again with the next reinforcements.") == 1
    assert chat.count("chat to allies: Norway: we go at Finland again with 24 men.") == 1
    assert len([l for l in chat if "Finland" in l]) <= 6
    # the second retake is lost 25 s after it set off: its keys are read
    # before the next order to them, show nobody, and it ends at once
    lost = keyed[1][0] + 25
    assert "norway: 2 of the 2 army keys show no men any more: nobody is left on " \
        "the keys" in lines
    assert lost <= fails[2] < keyed[1][0] + norway.AGAIN_FEW_AFTER
    assert "no men on the army keys" in next(
        l for t, l in said if t == fails[2] and l.startswith("jobs: Finland: running"))
    assert not [t for t in game.attack_at if t > lost]
    assert not [t for t, l in said if t > lost and l.startswith("norway: the army attacks")]
    # and it is still counting when the game ends: nobody stands forgotten
    assert counts[-1][0] > 520 - norway.AGAIN_LOOK_EVERY - 5
    assert lines.count("norway: 0 men seen at the gathering places: Finland is tried "
                       f"again with {norway.AGAIN_ENOUGH} or more") == 1


def test_men_made_while_a_retake_runs_follow_it_in_groups_and_its_time_is_kept(monkeypatch):
    """The owner, 11 December 2026: "While a retake is running, should
    marines made meanwhile follow in groups? Now they wait at Kiruna for
    the next go." "Yes." The opening in the small game, Finland not
    taken, the retake given its 150 s: while it runs the gathering places
    are counted every FOLLOW_LOOK_EVERY seconds, from that long after it
    set off; with fewer than FOLLOW_GROUP nobody is sent, with a dozen or
    more they follow (once here: 5, then 14, then 3 for good). No count
    is made in the retake's last FOLLOW_LAST seconds, the retake fails at
    its 150 s as it does with nobody following, and the counts for going
    again come after the failure as they did."""
    game, st, said, trained, keyed = finland_lost(monkeypatch, men=(50, 0),
                                                  followers=(5, 14, 3))
    fails = [t for t, l in said if l.startswith("jobs: Finland: running -> failed (")]
    plain = finland_lost(monkeypatch, men=(50, 0))      # (the same with nobody looked for)
    fails_plain = [t for t, l in plain[2] if l.startswith("jobs: Finland: running -> failed (")]
    set_off = keyed[0][0]
    looks = [t for t, n, places in game.follow_counted]
    assert looks and looks[0] >= set_off + norway.FOLLOW_LOOK_EVERY
    assert all(b - a >= norway.FOLLOW_LOOK_EVERY for a, b in zip(looks, looks[1:]))
    assert looks[-1] < set_off + norway.AGAIN_MOST - norway.FOLLOW_LAST + 2
    assert len(looks) >= 3 and [n for t, n, p in game.follow_counted][:3] == [5, 14, 3]
    # one group: the 14, at the second look; the way is the retake's
    (at, places, way), = game.followed
    assert at >= looks[1] and at < looks[2]
    spot = norway.ARMY_STAGES[1][0]
    assert way[0] == (spot[0] * norway.T, spot[1] * norway.T)
    # (only the places north of the forming point are counted: who stands
    # at the field or at Helsinki is in Finland already)
    assert all(p[1] < norway.forming_point()[1] for t, n, ps in game.follow_counted for p in ps)
    line = next(l for t, l in said if "follow the army" in l)
    assert line == ("norway: 14 men seen at the gathering places while the retake runs: 14 "
                    "follow the army, ordered by their boxes along the whole way (14 have "
                    "followed this retake)")
    assert st.followed == 14
    # the retake's time is kept, and the next go's counts are as they were
    assert len(fails) == len(fails_plain) == 2
    assert abs(fails[1] - fails_plain[1]) <= 2.0
    assert fails[1] >= set_off + norway.AGAIN_MOST
    assert len(game.counted) == len(plain[0].counted)
    assert len(keyed) == len(plain[4]) == 1


def follower(w, n, at=None, kind="marine"):
    """Men come to a gathering place (Kiruna unless told) after the army
    has left: the units' numbers."""
    x, y = at or norway.KIRUNA
    first = len(w.units)
    for i in range(n):
        w.units.append(dict(kind=kind, x=x - 1.5 + 0.5 * (i % 6), y=y + 0.5 * (i // 6),
                            busy=0.0, inside=False))
    return set(range(first, first + n))


def retake_gone(monkeypatch, **kw):
    """A retake that has just set off (the World, Norway's jobs and table):
    everyone at the gathering places has been taken."""
    m, w, st, jobs, ctx = retake_jobs(monkeypatch, **kw)
    w.lag = 0.15                        # (the screen answers late)
    jobs.give_turn(jobs.by_name["Finland again"], ctx)
    assert st.again_goes == 1 and norway.retake_running(st)
    return m, w, st, jobs, ctx


def test_a_dozen_men_come_while_a_retake_runs_are_boxed_and_sent_along_its_way(monkeypatch):
    """In the simulated game, the screen late. The retake has set off.
    Five marines come to Kiruna: at the count, 20 s after the setting
    off, they are seen and wait (no box, no order). Nine more: at the
    next count the fourteen are boxed where they are seen and each box is
    ordered by itself along the retake's whole way, attack-moves all. The
    army's keys, their men and the stage are as they were; the fighters
    at the camp, which the gathering boxed and named, are not counted and
    not boxed again; no box is drawn where no men are seen."""
    m, w, st, jobs, ctx = retake_gone(monkeypatch, kiruna=30, camp=6)
    follow = jobs.by_name["Finland followed"]
    keys = {k: list(w.groups[k]) for k in st.army_keys}
    stage, army_keys, loose = st.stage, list(st.army_keys), st.again_loose
    assert not norway._follow_due(ctx)                  # (not at once)
    first = follower(w, 5)
    w.sleep(norway.FOLLOW_LOOK_EVERY)
    assert norway._follow_due(ctx)
    boxes, orders = len(w.boxes), len(w.orders)
    jobs.give_turn(follow, ctx)
    assert len(w.boxes) == boxes and len(w.orders) == orders    # (five wait)
    assert not norway._follow_due(ctx)
    more = follower(w, 9, at=(norway.KIRUNA[0] + 2.0, norway.KIRUNA[1] + 2.0))
    w.sleep(norway.FOLLOW_LOOK_EVERY)
    assert norway._follow_due(ctx)
    jobs.give_turn(follow, ctx)
    way = norway.retake_way(ctx.watch, m, "pic")
    tiles = [w._minimap_tile(*live.minimap_point(x, y)) for x, y in way]
    for i in first | more:
        mine = [at for what, sel, at in w.orders[orders:] if what == "attack" and i in sel]
        assert mine == tiles, (i, mine)                 # the whole way, in its order
    sent = {i for what, sel, at in w.orders[orders:] for i in sel}
    assert sent == first | more                         # nobody else was ordered
    assert all(n for box, n in w.boxes[boxes:]) and len(w.boxes) > boxes
    assert not [c for c in w.combos[-40:] if c[0] == "ctrl"] or \
        {k: list(w.groups[k]) for k in army_keys} == keys
    assert {k: list(w.groups[k]) for k in army_keys} == keys    # (no key was touched)
    assert st.army_keys == army_keys and st.stage == stage
    assert st.again_loose == loose + 14 and st.followed == 14 and st.follow_at == \
        pytest.approx(w.t, abs=3.0)
    assert any("14 follow the army, ordered by their boxes along the whole way" in l
               for l in w.lines)
    assert not [o for o in w.orders[orders:]
                if any(w.units[i]["kind"] in ("fighter", "scv") for i in o[1])]
    # the fighters and the mines' Vultures at the camp alone are no group
    boxes = len(w.boxes)
    for _ in range(2):
        w.sleep(norway.FOLLOW_LOOK_EVERY)
        if norway._follow_due(ctx):
            jobs.give_turn(follow, ctx)
    assert len(w.boxes) == boxes


def test_a_group_that_followed_is_given_its_time_and_is_part_of_the_fight(monkeypatch):
    """The men who followed are part of the fight. The army's men are
    lost (none of ours on the minimap in Finland); a group follows 60 s
    after the setting off. The fail test, which counts ours in the fight
    from 40 s after the setting off, gives the group its 40 s to walk in
    before "few of ours" counts again; with the group seen in the fight
    then the retake goes on; when it is lost too the retake has failed.
    After the failure nobody is looked for to follow, and the count for
    the next go is due as it was."""
    m, w, st, jobs, ctx = retake_gone(monkeypatch, kiruna=30, camp=6)
    follow, finland = jobs.by_name["Finland followed"], jobs.by_name["Finland"]
    st.again_px = 40                                    # (as the minimap showed them)

    def looks(n=2):
        for _ in range(n):
            st.picture_at = w.now()
            jobs.check(ctx)
            w.sleep(1)
    group = follower(w, 14)
    w.sleep(60)
    assert norway._follow_due(ctx)
    jobs.give_turn(follow, ctx)
    assert st.followed == 14
    sent_at = st.follow_at
    looks()
    assert finland.state != "failed"                    # (the group is walking in)
    w.sleep(norway.AGAIN_FEW_AFTER - 8)
    looks()
    assert finland.state != "failed" and w.t < sent_at + norway.AGAIN_FEW_AFTER
    # the group in the fight: the retake goes on past the group's 40 s
    w.ours = blob((140.0 * norway.T, 38.0 * norway.T), 5)   # (more than a quarter of 40)
    w.sleep(10)
    looks()
    assert finland.state != "failed" and w.t > sent_at + norway.AGAIN_FEW_AFTER
    # no group is sent in the retake's last FOLLOW_LAST seconds
    late = follower(w, 14)
    w.sleep(max(0.0, st.finland_again_at + norway.AGAIN_MOST - norway.FOLLOW_LAST - w.t) + 1)
    assert not norway._follow_due(ctx)
    # the group lost too: failed, and the next go is counted as it was
    w.ours = set()
    looks()
    assert finland.state == "failed" and not norway.retake_running(st)
    assert not norway._follow_due(ctx)
    jobs.give_turn(jobs.by_name["regroup at Kiruna"], ctx)
    w.sleep(norway.AGAIN_LOOK_EVERY)
    assert norway._again_due(ctx)
    lines = len(w.lines)
    jobs.give_turn(jobs.by_name["Finland again"], ctx)  # (the 14 who came late are counted)
    counts = [l for l in w.lines[lines:] if "men seen at the gathering places" in l]
    assert len(counts) == 1 and int(counts[0].split()[1]) >= len(late)


def test_nobody_follows_the_first_attack_or_while_the_mines_job_is_at_the_camp(monkeypatch):
    """Following is a retake's: the first attack on Finland has none (the
    play of the opening is as it was), and while the mines' job picks its
    Vultures and clears the camp no box is drawn there, as for a
    gathering."""
    m, w, st, jobs, ctx = retake_jobs(monkeypatch, kiruna=30, camp=6)
    follower(w, 14)
    w.sleep(60)
    assert st.finland_again_at is None and not norway._follow_due(ctx)
    jobs.give_turn(jobs.by_name["Finland again"], ctx)
    follower(w, 14)
    w.sleep(norway.FOLLOW_LOOK_EVERY)
    assert norway._follow_due(ctx)
    st.extras, st.mine_stage, st.spawn_began = True, "camp", w.t
    assert not norway._follow_due(ctx) and not norway._again_due(ctx)
    st.mine_stage = "mines"
    assert norway._follow_due(ctx)


def test_a_retake_s_fight_is_counted_south_of_the_gathering_places():
    """Trial 72: the 68 men waiting at Kiruna stood wider than the three
    and a half tiles left out round its middle, and were 93 to 151 of our
    pixels "in Finland" while nobody was left in the fight: the retake
    was given its whole 150 s. A retake's fight is counted south of
    FIGHT_NORTH only: Kiruna's crowd, the camp and the forming point are
    north of it, the Finland spot and Germany's buildings south."""
    T = norway.T
    kx, ky = norway.KIRUNA

    def at(tile, n=2):
        return blob((tile[0] * T, tile[1] * T), n)
    waiting = set()
    for dx in (-6, -3, 0, 3, 6):
        for dy in (-2, 1, 4):
            waiting |= at((kx + dx, ky + dy))
    waiting |= at(norway.CAMP) | at(norway.forming_point())
    fight = at((147, 30)) | at((134.5, 36.0)) | at((140.5, 39.0))
    st = norway.State()
    c = types.SimpleNamespace(st=st, watch=types.SimpleNamespace(
        units=lambda pic: waiting | fight), picture="mm")
    assert norway.ours_in_finland(c) > len(fight) + 20      # (the crowd's edges)
    assert norway.ours_in_fight(c) == len(fight)
    fight.clear()
    assert norway.ours_in_fight(c) == 0 < norway.ours_in_finland(c)


MEN = ("marine", "ghost", "kerrigan", "tank")


def crowd(kind, at, n, wide=8, step=0.45):
    """n units of a kind standing close together round a tile point."""
    return [(kind, at[0] - step * wide / 2 + step * (i % wide),
             at[1] - step * (n // wide) / 2 + step * (i // wide)) for i in range(n)]


def retake_world(monkeypatch, kiruna=68, camp=14, world=None, extra=()):
    """Trial 72 before its second attack: the crowd the mines' turn sent
    to Kiruna, new men at the camp with the four fighters and the Light
    Tanks (five of them on the mines' key), an SCV by Kiruna, and nobody
    at the field. The mines' five have gone unless a test says not."""
    eyes_on(monkeypatch)
    cx, cy = norway.CAMP
    units = crowd("marine", norway.KIRUNA, kiruna, wide=12) + \
        crowd("marine", (cx - 2, cy), camp - 2) + \
        [("ghost", cx - 2, cy + 1.2), ("kerrigan", cx - 1.4, cy + 1.2)] + \
        [("fighter", cx + 4 + 0.7 * i, cy - 1.5) for i in range(4)] + \
        [("vulture", cx + 4 + 0.6 * i, cy + 1.0) for i in range(10)] + \
        [("scv", norway.KIRUNA[0] + 5.0, norway.KIRUNA[1] + 1.5)] + list(extra)
    w = (world or World)(units)
    st = norway.State()
    st.camp_home = norway.KIRUNA
    vultures = [i for i, u in enumerate(w.units) if u["kind"] == "vulture"]
    st.vulture_key, st.vulture_count = "5", 5
    w.groups["5"] = vultures[:5]
    for i in vultures[:5]:              # (the mines' five are off to Oslo)
        w.units[i].update(x=90.0, y=54.0)
    st.mine_stage, st.mine_round = "mines", 1
    return w, st


def attacked(w, who=None):
    """The units given an attack order, and the first place each was sent."""
    out = {}
    for what, sel, at in w.orders:
        if what == "attack":
            for i in sel:
                if who is None or i in who:
                    out.setdefault(i, at)
    return out


def test_a_retake_gathers_every_man_and_the_crowd_at_kiruna_first(monkeypatch):
    """Trial 72: the second gathering spent its eight boxes at the camp,
    three of them into the screen's edge, and the 68 men standing at
    Kiruna were never looked at. Now every gathering place is looked at,
    the crowd at Kiruna first, as often as men still stand there, and
    every man is taken: the men on the army keys, a dozen a key, and with
    the keys full the rest ordered by their box. The fighters, the SCV and
    the Vultures of the mines stay where they are; the Light Tanks that
    are not the mines' go with the army."""
    w, st = retake_world(monkeypatch, world=EdgeWorld)
    w.lag = 0.15                        # (the screen answers late)
    places = norway.gathering_places(st, 0)
    assert places[0] == norway.KIRUNA and norway.CAMP in places
    # (the field and Helsinki last: who lives there is in Finland already)
    assert [p for p in places if p[1] > 30] == [norway.LOAD_VIEW, norway.FIGHT_VIEW]
    seen = norway.men_standing(w, st, places)
    # (a look at Kiruna shows the east end of the camp as well: nobody is
    # counted twice; the fighters and the Light Tanks are seen as men)
    assert seen[norway.KIRUNA] >= 68 and seen[norway.CAMP] >= 14
    assert sum(seen.values()) == 68 + 14 + 4 + 5 and seen[norway.LOAD_VIEW] == 0
    way = norway.retake_way(None, trial.load_map(), "pic")
    keyed, loose, off = norway.gather_army(w, st, [p for p in places if seen[p]], way)
    assert not w.scrolled                               # (no box ended at the edge)
    men = {i for i, u in enumerate(w.units) if u["kind"] in MEN}
    tanks = {i for i, u in enumerate(w.units)
             if u["kind"] == "vulture" and i not in w.groups["5"]}
    assert len(men) == 82 and len(tanks) == 5
    assert st.army_keys == ["1", "2", "3", "4"]         # (5 is the Vultures')
    on_keys = {i for k in st.army_keys for i in w.groups[k]}
    # (a box takes the dozen it was drawn round, or one or two fewer: a key
    # is not filled by halves of boxes)
    assert all(len(w.groups[k]) <= 12 for k in st.army_keys)
    assert len(on_keys) == keyed >= 40 and on_keys <= men | tanks
    # the crowd first: the keys are Kiruna's men
    kx, ky = norway.KIRUNA
    assert all(i < 68 for i in on_keys)
    # every man and every free Light Tank has his order; nobody else has
    sent = attacked(w)
    assert set(sent) == men | tanks
    assert loose == len(men | tanks) - keyed and off
    assert w.groups["5"] == [i for i, u in enumerate(w.units)
                             if u["kind"] == "vulture"][:5]
    assert not [o for o in w.orders if any(w.units[i]["kind"] in ("fighter", "scv")
                                           for i in o[1])]
    # no box where no men are seen, and none is empty
    assert all(n for box, n in w.boxes)


def test_men_beyond_the_keys_are_ordered_by_their_box_along_the_whole_way(monkeypatch):
    """A key holds twelve and the army has four or five: with more men
    than that, nobody is left standing because no key was free. The keys
    full, they are sent off at the Finland spot; every box after is
    ordered by itself, at once: an attack-move to the Finland spot and,
    queued with Shift, to Germany's bunkers and then its other buildings
    that still stand."""
    m = trial.load_map()
    w, st = retake_world(monkeypatch, kiruna=60, camp=6)
    T = norway.T
    standing = [b for b in norway.german_buildings(m)
                if b[0] in ("Bunker", "Missile Turret", "Barracks")]
    red = set()
    for kind, x, y in standing:
        red |= blob((x, y), 1)
    watch = types.SimpleNamespace(others=lambda pic, slots: set(red))
    way = norway.retake_way(watch, m, "pic")
    spot = norway.ARMY_STAGES[1][0]
    assert way[0] == (spot[0] * T, spot[1] * T) and len(way) == norway.WAY_LONGEST
    kinds = [next(k for k, x, y in standing if (x, y) == p) for p in way[1:]]
    assert kinds == ["Bunker", "Bunker", "Missile Turret", "Missile Turret",
                     "Missile Turret"]
    # (the nearer bunker first, from the Finland spot)
    assert way[1] == (140.5 * T, 39.0 * T) and way[2] == (134.5 * T, 36.0 * T)
    # with nothing read off the minimap: the spot and the stages' attacks
    assert norway.retake_way(None, m, "pic") == \
        [(147 * T, 30 * T), (140 * T, 39 * T), (134 * T, 36 * T)]
    places = [norway.KIRUNA, norway.CAMP]
    keyed, loose, off = norway.gather_army(w, st, places, way, m)
    assert keyed >= 40 and loose == 60 + 6 + 5 - keyed and off
    on_keys = {i for k in st.army_keys for i in w.groups[k]}
    by_box = set(attacked(w)) - on_keys
    assert len(by_box) == loose
    tiles = [w._minimap_tile(*live.minimap_point(x, y)) for x, y in way]
    for i in by_box:
        mine = [at for what, sel, at in w.orders if what == "attack" and i in sel]
        assert mine == tiles, (i, mine)             # the whole way, in its order
    # the keys were sent off at the Finland spot before the boxes after
    # the first loose one were ordered, and their stages go on from there
    assert st.stage == 2 and any("the army attacks at" in l and "(147, 30)" in l
                                 for l in w.lines)
    first_loose = min(k for k, (what, sel, at) in enumerate(w.orders)
                      if what == "attack" and set(sel) <= by_box)
    key_orders = [k for k, (what, sel, at) in enumerate(w.orders)
                  if what == "attack" and at == tiles[0] and set(sel) <= on_keys]
    later = [k for k, (what, sel, at) in enumerate(w.orders)
             if what == "attack" and set(sel) <= by_box and at == tiles[0]]
    assert len(key_orders) == 4 and len(later) >= 2
    assert all(k < later[1] for k in key_orders) and first_loose < min(key_orders)


def test_the_light_tanks_wait_while_the_mines_five_stand_among_them(monkeypatch):
    """The Light Tanks have the Vulture's picture, and so have the five
    picked for the mines: while those still stand at the camp (trial 72:
    they left for Oslo 16 s after the gathering began) a picture does not
    say which is which, and none is taken; the next gathering takes those
    left. A key something else is on is not the army's."""
    w, st = retake_world(monkeypatch, kiruna=10, camp=6)
    vultures = [i for i, u in enumerate(w.units) if u["kind"] == "vulture"]
    cx, cy = norway.CAMP
    for n, i in enumerate(vultures[:5]):          # (the mines' five still there)
        w.units[i].update(x=cx + 4 + 0.6 * n, y=cy + 1.6)
    st.mine_round = 0
    assert not norway.light_tanks_free(st)
    way = norway.retake_way(None, trial.load_map(), "pic")
    keyed, loose, off = norway.gather_army(w, st, [norway.KIRUNA, norway.CAMP], way)
    assert keyed == 16 and not loose and not off
    assert not [o for o in w.orders if any(w.units[i]["kind"] == "vulture" for i in o[1])]
    assert sorted(w.groups["5"]) == vultures[:5]
    # the mines' five gone to Oslo: the other five are the army's
    for i in vultures[:5]:
        w.units[i].update(x=90.0, y=54.0)
    st.mine_round = 1
    assert norway.light_tanks_free(st)
    keyed, loose, off = norway.gather_army(w, st, [norway.KIRUNA, norway.CAMP], way)
    assert keyed == 5 and {w.units[i]["kind"] for k in st.army_keys
                           for i in w.groups[k]} == {"vulture"}
    assert sorted(i for k in st.army_keys for i in w.groups[k]) == vultures[5:]
    # a key the Light Tanks were put on is a key with men: it gets the
    # retake's orders, and the regroup calls it back
    key = st.army_keys[0]
    assert st.army_keys == [key] and st.army_tanks == {key}
    assert norway.keys_with_men(w, st) == [key] and not st.again_empty
    w.orders = []
    norway._regroup(types.SimpleNamespace(io=w, st=st))
    assert [sorted(o[1]) for o in w.orders if o[0] == "move"] == [vultures[5:]]
    st.army_tanks = set()               # (on any other key Vultures are not men)
    assert norway.keys_with_men(w, st) == [] and st.again_empty
    assert w.lines[-1] == "norway: 1 of the 1 army keys show no men any more: " \
        "nobody is left on the keys"
    # the keys: the army's own, less what others are on or still want
    st = norway.State()
    assert norway.army_keys_free(st) == ["1", "2", "3", "4"]    # (5 kept for the others)
    st.mine_stage = st.drop_stage = "done"
    assert norway.army_keys_free(st) == ["1", "2", "3", "4", "5"]
    st.vulture_key, st.drop_key = "5", "4"
    assert norway.army_keys_free(st) == ["1", "2", "3"]


def test_the_gathering_places_follow_the_map_s_schedule():
    """Where men are looked for: Kiruna, where the camp's men were sent,
    the camp, the field; and the places where the map has given Norway
    men by then (data/schedule.json): the partisans from 1:32, the
    reserve from 7:17, west of the camp."""
    st = norway.State()
    field, fight = norway.LOAD_VIEW, norway.FIGHT_VIEW
    assert norway.gathering_places(st, 0) == [norway.KIRUNA, norway.CAMP, field, fight]
    st.camp_home = norway.KIRUNA
    assert norway.gathering_places(st, 100) == [norway.KIRUNA, norway.CAMP, field, fight]
    assert norway.gathering_places(st, 137) == \
        [norway.KIRUNA, norway.CAMP, field, fight, (116.5, 27.0)]
    assert norway.gathering_places(st, 225) == \
        [norway.KIRUNA, norway.CAMP, field, fight, (116.5, 27.0)]   # (2:31: the camp itself)
    assert norway.gathering_places(st, 650) == \
        [norway.KIRUNA, norway.CAMP, field, fight, (116.5, 27.0), (113.0, 18.5)]
    st.camp_home = (136.0, 24.0)        # (sent somewhere else: looked at second)
    assert norway.gathering_places(st, 0)[:2] == [norway.KIRUNA, (136.0, 24.0)]
    # Kiruna and the camp are looked at whatever the minimap shows; the
    # other places only where it shows some of ours
    T = norway.T
    shown = blob((fight[0] * T, fight[1] * T), 2)
    c = types.SimpleNamespace(st=st, picture="mm", watch=types.SimpleNamespace(
        units=lambda pic: set(shown)))
    assert norway.minimap_shows_ours(c, fight) and not norway.minimap_shows_ours(c, field) \
        and not norway.minimap_shows_ours(c, (113.0, 18.5))
    c.watch = None                      # (no minimap to go by: every place is looked at)
    assert norway.minimap_shows_ours(c, field)
    # the forming point is out of every one of their looks' boxes
    fx, fy = norway.forming_point()
    assert abs(fx - 145.2) < 0.2 and abs(fy - 23.7) < 0.2
    assert fy + norway.FORM_REACH < norway.FIGHT_NORTH < norway.ARMY_STAGES[1][0][1]


def retake_jobs(monkeypatch, **kw):
    """The World of a retake with Norway's jobs and table over it, the
    first attack on Finland failed."""
    m = trial.load_map()
    w, st = retake_world(monkeypatch, **kw)
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: 999)
    st.clock = Clock(w)
    jobs = st.jobs = norway.norway_jobs(w, st)
    # (the minimap: Germany's bunker by Helsinki stands; ours as the test sets)
    w.red = blob((140.5 * norway.T, 39.0 * norway.T), 2)
    w.ours = set()
    watch = types.SimpleNamespace(others=lambda pic, slots: set(w.red),
                                  units=lambda pic: set(w.ours))
    ctx = types.SimpleNamespace(io=w, watch=watch, mapdata=m, st=st, t0=0.0,
                                first="pic", picture="pic", port=None)
    st.again_at = 0
    jobs.stop(jobs.by_name["Finland"], job_rules.FAILED, "not taken", ctx, own=False)
    jobs.start(jobs.by_name["Finland again"], "Finland not taken")
    return m, w, st, jobs, ctx


def test_finland_again_goes_when_enough_men_stand_at_the_gathering_places(monkeypatch):
    """A retake is not for once. After a failure the men standing at the
    gathering places are counted by eye, every AGAIN_LOOK_EVERY seconds:
    with fewer than AGAIN_ENOUGH nothing is boxed and nobody is sent;
    with enough, every one is gathered, the army goes, the job "Finland"
    has another go and the allies are told (once a go, after the first)."""
    m, w, st, jobs, ctx = retake_jobs(monkeypatch, kiruna=10, camp=6)
    again = jobs.by_name["Finland again"]
    assert norway._again_due(ctx)
    jobs.give_turn(again, ctx)
    # 10 at Kiruna, 6 at the camp with four fighters and five Light Tanks: 25
    assert any("Finland again (" in l for l in w.lines) and st.again_goes == 1
    assert again.state == "done" and jobs.by_name["Finland"].state == "waiting"
    assert jobs.by_name["Finland"].attempt == 2 and st.stage == 2
    assert st.to_say == []                          # (the table told them of the first)
    assert set(attacked(w)) == {i for i, u in enumerate(w.units) if u["kind"] in MEN} | \
        {i for i, u in enumerate(w.units) if u["kind"] == "vulture"
         and i not in w.groups["5"]}
    # it fails again: 40 s on Germany's bunker stands and none of ours is
    # left in the fight (two looks); the table starts the job afresh
    for i in attacked(w):
        w.units[i].update(x=20.0, y=150.0)          # (they are no more)
    w.sleep(norway.AGAIN_FEW_AFTER + 1)
    for _ in range(2):
        st.picture_at = w.now()
        jobs.check(ctx)
        w.sleep(1)
    assert jobs.by_name["Finland"].state == "failed"
    assert again.state == "waiting" and again.attempt == 2
    assert any("jobs: situation 'Finland not taken again': " in l for l in w.lines)
    # the regroup; the next count comes AGAIN_LOOK_EVERY after it
    jobs.give_turn(jobs.by_name["regroup at Kiruna"], ctx)
    assert not norway._again_due(ctx)
    w.sleep(norway.AGAIN_LOOK_EVERY)
    assert norway._again_due(ctx)
    # few men there now (those sent stand in Finland; three new marines)
    kx, ky = norway.KIRUNA
    for i in range(3):
        w.units.append(dict(kind="marine", x=kx + 0.5 * i, y=ky, busy=0.0, inside=False))
    boxes, orders = len(w.boxes), len(w.orders)
    jobs.give_turn(again, ctx)
    assert len(w.boxes) == boxes and len(w.orders) == orders
    assert again.state == "running" and st.again_goes == 1
    assert w.lines[-1] == ("norway: 7 men seen at the gathering places: Finland is "
                           f"tried again with {norway.AGAIN_ENOUGH} or more")
    assert not norway._again_due(ctx)
    w.sleep(norway.AGAIN_LOOK_EVERY)
    said = len(w.lines)
    jobs.give_turn(again, ctx)                      # (the same count is not said twice)
    assert len(w.boxes) == boxes and not [l for l in w.lines[said:] if "men seen at" in l]
    # the marines made since make it enough
    for i in range(22):
        w.units.append(dict(kind="marine", x=kx - 2 + 0.5 * (i % 8), y=ky + 1 + 0.5 * (i // 8),
                            busy=0.0, inside=False))
    w.sleep(norway.AGAIN_LOOK_EVERY)
    jobs.give_turn(again, ctx)
    assert st.again_goes == 2 and again.state == "done"
    assert jobs.by_name["Finland"].attempt == 3
    # (the lines before it are the table's, said at the failure: the regroup)
    assert st.to_say[-1] == "Norway: we go at Finland again with 25 men."
    assert len([l for l in st.to_say if "we go at Finland again" in l]) == 1
    assert all(len(l) <= 60 for l in st.to_say) and len(st.to_say) <= 3
    new = {i for i, u in enumerate(w.units) if u["kind"] == "marine"} - \
        set(range(16))
    assert len(new) == 25 and new <= set(attacked(w, new))


def test_our_men_in_finland_leave_out_kiruna_the_camp_and_our_buildings():
    """Finland not taken is judged by how few of ours are left in the
    fight. Finland's box holds Kiruna and the camp, where men wait, and
    the minimap draws our buildings in our colour, which the watcher
    takes for units once they have left their place at the start: the
    Barracks floating over Finland, and wherever one of ours has landed.
    None of these count."""
    T = norway.T

    def at(tile, n=3):
        return blob((tile[0] * T, tile[1] * T), n)
    fight = at((147, 30))
    floating = at((norway.BARRACKS_NEAR[0] / T, norway.BARRACKS_NEAR[1] / T))
    shown = fight | floating | at(norway.KIRUNA) | at(norway.CAMP) | at((133, 44))
    watch = types.SimpleNamespace(units=lambda pic: set(shown))
    st = norway.State()
    c = types.SimpleNamespace(st=st, watch=watch, picture="mm")
    everything = len(norway.in_box(shown, norway.FINLAND))
    st.at["Starport"] = (133.0, 44.0)   # (as if one of ours had landed there)
    # the Barracks has not flown in yet: what is there is taken for men
    assert norway.ours_in_finland(c) == len(fight | floating)
    st.barracks_in = True                # now it floats there
    assert norway.ours_in_finland(c) == len(fight) < everything
    st.landed.add("Barracks")            # (it landed: it is in st.at instead)
    st.at["Barracks"] = (143.0, 28.0)
    assert norway.ours_in_finland(c) == len(fight)
    assert norway.ours_at(c, norway.AGAIN_AREA) == \
        len(norway.in_box(at(norway.KIRUNA) | at(norway.CAMP), norway.AGAIN_AREA))


# ------------------------------------- the other rows act (step 7.6)
def answers_world(monkeypatch):
    """The World of the Dropships with the Barracks and the Starport down,
    money read off it, the game past the first tax, and Norway's jobs and
    table of answers over it, settled once (those whose work is over are
    done). The test gives the turns; the table acts at each check, as in
    the opening's passes."""
    from eyes import numbers
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: w.money)
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: 999)
    st.lifted.update({"Starport": 0.0, "Barracks": 0.0})
    st.landed |= {"Starport", "Barracks"}
    st.at["Barracks"] = (149.0, 39.0)
    w.buildings["Barracks"] = (149.0, 39.0)
    w.building_keys[norway.KEYS["Starport"]] = "Starport"
    st.depots_placed = norway.DEPOTS
    jobs = st.jobs = norway.norway_jobs(w, st)
    ctx = types.SimpleNamespace(io=w, watch=None, mapdata=m, st=st, t0=0.0,
                                first="pic", picture="pic", port=None)
    jobs.check(ctx)
    assert jobs.by_name["Murmansk"].state == "done"
    return m, w, st, jobs, ctx


def test_a_building_is_read_once_the_game_has_answered(monkeypatch):
    """Step 7.6: three reads running that show no building take it for
    lost, and that is acted on now, so each read waits for the game to
    answer. With the screen a third of a second late, the Starport's key
    and a click on the Barracks' place show them every time (read a fixed
    0.2 s and 0.12 s after, they showed the old selection: three of those
    took a standing building for lost). Where the building is not, the
    read says so within SETTLE_MOST."""
    m, w, st, jobs, ctx = answers_world(monkeypatch)
    c = types.SimpleNamespace(st=st)
    w.lag = 0.3
    for _ in range(norway.LOST_READS + 1):
        w.money = 2000
        w.sel = [19, 20]                            # (the SCVs were selected)
        w.sleep(1.0)
        assert norway.order_dropships(w, st, 1, quiet=True) == 1
        w.sleep(norway.TRAIN_EVERY + 1)
        assert norway.train_marines(w, m, st, "pic", 0.0) > 0
    assert norway.starport_lost(c) is None and norway.barracks_lost(c) is None
    assert not st.no_building["Starport"] and not st.no_building["Barracks"]
    del w.buildings["Barracks"]                     # (now it is gone)
    w.sleep(norway.TRAIN_EVERY + 1)
    began = w.t
    assert norway.train_marines(w, m, st, "pic", 0.0) == 0
    assert st.no_building["Barracks"] == 1
    assert w.t - began < 2.0


def test_the_starport_lost_no_dropships_are_ordered_and_no_money_kept_for_them(monkeypatch):
    """Step 7.6: the table's "the Starport lost" acts. Its key shows
    something else three reads running (a key that holds nothing leaves
    the old selection shown): no Dropship is ordered after that (its key
    is not pressed again), no money is kept back for Dropships that
    cannot be made, the allies are told (step 7b.5: that it is being
    rebuilt), and the Dropships already out are still gathered on their
    key."""
    m, w, st, jobs, ctx = answers_world(monkeypatch)
    w.money = 400                                   # (kept for Dropships: no marines)
    w.sleep(norway.TRAIN_EVERY + 1)
    assert norway.train_marines(w, m, st, "pic", 0.0) == 0
    del w.building_keys[norway.KEYS["Starport"]]   # (the Starport is lost)
    st.drop_stage, st.drop_next = "making", w.t    # (the key holds three: more are due)
    for _ in range(norway.LOST_READS):
        assert not st.starport_lost
        norway.dropships_step(w, m, st, 0.0)
        jobs.check(ctx)
        w.sleep(norway.DROP_EVERY + 1)
    assert st.starport_lost
    said = [l for l in w.lines if "situation 'the Starport lost'" in l]
    assert len(said) == 1 and "written down" not in said[0]
    assert "Norway: rebuilding our Starport." in st.to_say
    assert jobs.by_name["Starport rebuild"].on and "Starport" not in st.landed
    presses = w.keys.count(norway.KEYS["Starport"])
    for _ in range(3):
        norway.dropships_step(w, m, st, 0.0)
        jobs.check(ctx)
        w.sleep(norway.DROP_EVERY + 1)
    assert w.keys.count(norway.KEYS["Starport"]) == presses
    assert st.drop_count == 3                       # those out are still on the key
    w.money = 400                                   # all of it on marines now
    assert norway.train_marines(w, m, st, "pic", 0.0) == norway.TRAIN_BATCH


def test_the_barracks_lost_no_more_marines_are_ordered(monkeypatch):
    """Step 7.6: the table's "the Barracks lost" acts. A click on its
    place shows no building three reads running, each looked at until
    the game has answered: the marines' job stops (its failure, named by
    the row), and the Barracks' repair with it; nothing more is clicked
    there, and the allies are told (step 7b.5: that it is being
    rebuilt)."""
    m, w, st, jobs, ctx = answers_world(monkeypatch)
    marines = jobs.by_name["marines"]
    w.money = 2000
    w.sleep(norway.TRAIN_EVERY + 1)
    jobs.give_turn(marines, ctx)
    made = sum(u["kind"] == "marine" for u in w.units)
    assert st.marines > 0
    del w.buildings["Barracks"]                     # (the Barracks is lost)
    for _ in range(norway.LOST_READS):
        w.money = 2000
        w.sleep(norway.TRAIN_EVERY + 1)
        assert jobs.can_run(marines, ctx)
        jobs.give_turn(marines, ctx)
        jobs.check(ctx)
    assert marines.state == "failed"
    assert "the Barracks not shown where it should be, 3 reads in a row" in marines.why
    assert jobs.by_name["Barracks repair"].state == "failed"
    assert not [l for l in w.lines if "marines: failed by its own test" in l]
    said = [l for l in w.lines if "situation 'the Barracks lost'" in l]
    assert len(said) == 1 and "written down" not in said[0]
    assert "Norway: rebuilding our Barracks." in st.to_say
    assert jobs.by_name["Barracks rebuild"].on and "Barracks" not in st.landed
    clicks = len(w.clicks)
    w.sleep(norway.TRAIN_EVERY + 1)
    assert not jobs.can_run(marines, ctx)
    assert len(w.clicks) == clicks and sum(u["kind"] == "marine" for u in w.units) == made


def test_the_dropships_not_back_the_next_word_waits_for_more_on_the_key(monkeypatch):
    """Step 7.6: the table's "the Dropships did not come back" acts. Three
    Dropships fly and two are shot down on the way back. Home, the key is
    counted again: one; the situation stands. An ally's order then waits
    for four on the key (said once), and the work at home goes on
    meanwhile (go_ready says no, so the Dropships' turn at home runs:
    more are ordered, made and put on the key); the order goes as soon as
    four are on it. With twelve on the key the situation is over and its
    settings are put back."""
    m, w, st, jobs, ctx = answers_world(monkeypatch)
    allies = Allies([(130 + 0.7 * (i % 5), 90 + 0.7 * (i // 5)) for i in range(20)])
    ctx.watch = allies
    st.go = ("Berlin 1000", w.t, "order")
    norway.cycle_step(w, allies, m, st, "pic")      # all three fly out
    assert st.cycle == "out" and st.drop_sent == 3
    w.sleep(st.cycle_at - w.t + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")      # and turn home
    for i in (1, 2):                                # two shot down on the way
        w.units[i].update(x=0.0, y=0.0)
    w.groups["5"] = [0]
    w.sleep(st.cycle_at - w.t + 0.1)
    norway.cycle_step(w, allies, m, st, "pic")
    assert st.cycle == "home"
    jobs.check(ctx)
    assert st.launch_least is None                  # (the key not counted yet)
    norway.dropships_step(w, m, st, 0.0)            # counted again on the key
    assert st.drop_count == 1
    jobs.check(ctx)
    said = [l for l in w.lines if "situation 'the Dropships did not come back'" in l]
    assert len(said) == 1 and "1 of the 3 that flew back on the key" in said[0]
    assert st.launch_least == 4
    # three men got into the one that came back; an ally's order comes
    w.units[0]["cargo"], st.men_aboard = 3, True
    st.go = ("Berlin 1000", w.t, "order")
    assert not norway.go_ready(w, st)               # (so the turn at home is not skipped)
    orders, home = len(w.orders), w.t
    gone = None
    while w.t < home + norway.GO_STALE - 5:
        if not norway.go_ready(w, st):              # (the jobs' test for the turn at home)
            norway.dropships_step(w, m, st, 0.0)
        norway.cycle_step(w, allies, m, st, "pic")
        jobs.check(ctx)
        if st.cycle == "out":
            gone = w.t
            break
        w.sleep(1.0)
    held = [l for l in w.lines if "it waits for 4 (the Dropships did not come back)" in l]
    assert len(held) == 1 and "only 1 Dropships are on the key" in held[0]
    assert gone is not None and st.drop_sent == 4
    assert [o for o in w.orders[orders:] if o[0] == "unload"]
    assert [l for l in w.lines if l.startswith("norway: drop 2: 4 loaded Dropships fly")]
    # twelve on the key: the situation is over, its settings put back
    st.drop_count = norway.DROPSHIPS
    jobs.check(ctx)
    assert "jobs: situation 'the Dropships did not come back' over" in w.lines
    assert st.launch_least is None


def test_the_fewest_dropships_a_word_goes_with():
    """None as the script has it. While the Dropships did not come back,
    an ally's order (and a drop made again for one) goes with the least,
    four (the owner: "have it check first"); Russia's word always goes
    with whatever is loaded (the owner, 4 December 2026: "It should go
    with what it has whenever Russia decides to hit east"), still 25 s
    after it, so that Russia's men are there first."""
    st = norway.State()
    assert norway.fewest_to_go(st, "order") == 0
    assert norway.fewest_to_go(st, "gone east") == 0
    st.launch_least = 4
    assert norway.fewest_to_go(st, "order") == 4
    assert norway.fewest_to_go(st, "gone east") == 0
    assert norway.fewest_to_go(st, "gone balks") == 0
    st.last_go = ("Berlin 1000", 0.0, "order")
    assert norway.fewest_to_go(st, "again") == 4
    st.last_go = (norway.BATTLE, 0.0, "gone balks")
    assert norway.fewest_to_go(st, "again") == 0
    st.starport_lost = True                         # (no more can be made)
    assert norway.fewest_to_go(st, "order") == 4
    # one Dropship on the key, with men aboard: Russia's word goes with it,
    # once its 25 s are up; an ally's order waits for four
    class Clock:
        t = 1000.0

        def now(self):
            return self.t
    io = Clock()
    st.drop_count, st.men_aboard, st.cycle = 1, True, "home"
    st.go = (norway.BATTLE, io.t, "gone east")
    assert not norway.go_ready(io, st)
    io.t += norway.GO_DELAY
    assert norway.go_ready(io, st)
    st.go = ("Berlin 1000", io.t, "order")
    assert not norway.go_ready(io, st)
    st.drop_count = 4
    assert norway.go_ready(io, st)


def test_a_picture_under_the_tooltip_is_not_taken_for_something_else(monkeypatch):
    """Step 7.6: the key's count takes a small picture the eyes cannot
    name for what the rest are (the game's tooltip covers one where the
    mouse rests on the panel: two Dropships so, in the recordings); men,
    SCVs or anything else named still say the panel is not the
    Dropships'."""
    eyes_on(monkeypatch)
    def pic(kinds, card="move"):
        return types.SimpleNamespace(kinds=kinds, card=card, sel=list(range(len(kinds))),
                                     world=None)
    assert norway.dropships_counted(pic(["dropship"] * 3 + [None])) == 4
    assert norway.dropships_counted(pic(["dropship"] * 5)) == 5
    assert norway.dropships_counted(pic(["dropship", "dropship", "marine"])) == 0
    assert norway.dropships_counted(pic(["dropship", None, "scv"])) == 0
    assert norway.dropships_counted(pic([None, None])) == 0
    assert norway.dropships_shown(pic(["dropship"] * 3 + [None])) is None   # (orders: strict)


def test_the_key_s_count_is_dropships_only(monkeypatch):
    """Step 7.6: the count says whether the Dropships came back, and that
    is acted on. A key whose Dropships are all lost leaves the old
    selection shown (here the men the box took at the rally): they are
    not counted as Dropships."""
    w, st = cycle_world(monkeypatch)
    rx, ry = norway.DROP_RALLY
    for i in (0, 1, 2):                             # all three lost
        w.units[i].update(x=0.0, y=0.0)
    w.groups["5"] = []
    for u in w.units[3:9]:                          # men standing at the rally
        u.update(inside=False, x=rx + 0.3, y=ry + 0.3)
    assert norway.gather_dropships(w, st) == 0
    assert st.drop_count == 0



# ------------------------------------------- home attacked (step 7.7)
OSLO_RAID = (88.0, 50.0)            # tiles: where the enemy stands by our buildings


KIRUNA_RAID = (141.0, 20.0)         # tiles: where he stands by our buildings at Kiruna


class HomeBoard:
    """Norway's board as the defence of home reads it: the enemy beside
    our buildings by Oslo (or `where`) from `came` until `left` (clock
    seconds), seen at full looks and at the quick looks between them,
    believed once every look for ATTACK_HOLD seconds has seen it (the
    board's own rule), and where he stands at the last look (map
    pixels)."""

    def __init__(self, came, left=1e9, where="Oslo 1000"):
        self.came, self.left, self.where = came, left, where
        self.looked = self.quick_at = -1e9
        self.attacked, self.alarms, self.quick = {}, {}, True

    def here(self, now):
        return self.came <= now < self.left

    def due(self, now):
        from bot import board as situation
        return situation.Board.due(self, now)   # (the board's own rule)

    def look(self, picture, now, clock=None):
        self.looked = now
        return self.quick_look(picture, now)

    def quick_look(self, picture, now):
        from bot import board as situation
        self.quick_at = now
        self.attacked.setdefault(self.where, situation.Held(False)).offer(self.here(now), now)
        return []

    def enemy_by_ours(self, name):
        if name != self.where or not self.here(self.quick_at):
            return None
        raid = OSLO_RAID if self.where == "Oslo 1000" else KIRUNA_RAID
        return (raid[0] * 32, raid[1] * 32)


class Timed(list):
    """A World's orders, each with the time it was given."""

    def __init__(self, w):
        super().__init__()
        self.w, self.at = w, []

    def append(self, order):
        super().append(order)
        self.at.append(self.w.t)


def home_world(monkeypatch, came, left=1e9, where="Oslo 1000"):
    """The loading in full swing (twelve Dropships at the field, 96 men
    round them, and two fighters and a Vulture among them; the screen
    answering late), the rest of the opening's
    work over, Norway's jobs and table over it, every picture shown to a
    board on which the enemy comes to our buildings by Oslo (or `where`)
    at `came`."""
    from bot import board as situation
    from eyes import numbers
    eyes_on(monkeypatch)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: None)
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: 999)
    monkeypatch.setattr(trial, "say", lambda io, st_, text, force=False:
                        io.log(f"chat to allies: {text}"))
    fx, fy = norway.HOME_FIELD
    rx, ry = norway.DROP_RALLY
    w, st = air_world(
        [("dropship", rx + 1.3 * (i % 4), ry - 1.5 + 1.2 * (i // 4)) for i in range(12)] +
        [("marine", fx - 7 + 0.55 * (i % 14), fy - 2.2 + 0.6 * (i // 14)) for i in range(96)] +
        [("fighter", fx - 6.5, fy - 1.9), ("fighter", fx - 3.0, fy + 0.5),
         ("vulture", fx - 5.0, fy + 1.1)])  # (seen by colour too: not boarders)
    w.lag = 0.2
    w.orders, w.boardings = Timed(w), Timed(w)
    w.groups["5"] = list(range(12))
    st.drop_key, st.drop_count, st.drop_stage = "5", 12, "loading"
    st.lifted.update({"Starport": 0.0, "Barracks": 0.0, "Command Center": 0.0})
    st.landed |= {"Barracks", "Command Center"}
    st.finland_clear, st.ship_stage, st.mine_stage = True, "done", "done"
    st.depots_ordered, st.depots_placed = True, norway.DEPOTS
    st.scv_count, st.scvs_sent = 2, 0.0
    st.repaired = norway.BARRACKS_REPAIR_TRIES
    st.army_keys = ["1", "2"]
    w.groups["1"], w.groups["2"] = list(range(12, 24)), list(range(24, 36))
    st.board = HomeBoard(came, left, where)
    io = situation.Fed(w, st)
    st.jobs = norway.norway_jobs(io, st)
    ctx = types.SimpleNamespace(io=io, watch=None, mapdata=trial.load_map(), st=st,
                                t0=0.0, first=None, picture=None, port=None)
    return w, st, io, ctx


def passes(io, st, ctx, until):
    """The opening's loop: a look, a pass of the jobs, a short rest."""
    while io.now() < until:
        ctx.picture = io.shot("watch", keep=False)
        st.jobs.one_pass(ctx)
        io.sleep(0.5)


def at_him(order):
    return order[0] == "attack" and abs(order[2][0] - OSLO_RAID[0]) <= 2 and \
        abs(order[2][1] - OSLO_RAID[1]) <= 2


def test_the_enemy_at_home_while_loading_is_answered_within_five_seconds(monkeypatch):
    """Step 7.7 (docs/adaptive-plan.md, phase 3's test): enemies at home
    while the Dropships load are answered within five seconds, whenever
    in the loading's turns they come. The board believes it after two
    looks (1.5 s apart); the loading's turn is cut at its next point
    (between two Dropships); the first order to the men at the field is
    an attack-move to where he stands."""
    worst = 0.0
    for k in range(12):
        came = 14.0 + 0.77 * k          # (the loading's turns take about 4.5 s)
        w, st, io, ctx = home_world(monkeypatch, came)
        passes(io, st, ctx, came + 8)
        first = next(t for t, o in zip(w.orders.at, w.orders) if o[0] == "attack")
        assert all(at_him(o) for o in w.orders if o[0] == "attack")
        assert all(w.units[i]["kind"] == "marine"
                   for o in w.orders if o[0] == "attack" for i in o[1])
        worst = max(worst, first - came)
        assert first - came <= 5.0, (came, first)
        assert not [t for t in w.boardings.at if t > first]     # the loading waits
    assert worst > 2.0                  # (the looks for 1.5 s and a turn: not at once)


def test_the_defence_stands_while_he_is_there_and_the_loading_goes_on_after(monkeypatch):
    """Step 7.7: while the enemy stands by our buildings the loading
    waits and the men are sent at him again every few seconds (the men
    at the field first, then the army keys that show men); the allies are
    told once. When he has gone (every look for 1.5 s) the defence is
    done and the loading goes on with the men who come to the field."""
    came, left = 16.0, 34.0
    w, st, io, ctx = home_world(monkeypatch, came, left)
    passes(io, st, ctx, 60.0)
    times = [t for t, o in zip(w.orders.at, w.orders) if o[0] == "attack"]
    assert len(times) >= 3 and times[-1] < left + 3.5
    sent = {i for o in w.orders if o[0] == "attack" for i in o[1]}
    assert sent and all(w.units[i]["kind"] == "marine" for i in sent)
    lines = w.lines
    assert sum(l == "chat to allies: Norway: the enemy at our buildings by Oslo; "
               "we defend." for l in lines) == 1
    assert "jobs: situation 'home attacked' over" in lines
    assert "jobs: defend home: running -> done (no enemy at home any more)" in lines
    assert "jobs: Dropships at home: no longer held" in lines
    assert any(l.startswith("norway: home attacked by Oslo: ") and "attack-move to 88, 50"
               in l for l in lines)
    assert not [t for t in w.boardings.at if times[0] < t < left]
    # (none of his Battleships at Oslo, step 7b.4: the men walk, and the
    # Dropships loaded by then drop there too, once)
    assert "norway: Oslo looked at: 0 of his men, 0 tanks, 0 Battlecruisers, 0 fighters; " \
        "0 of Russia's men and 0 of the UK's seen; believed there: none of his " \
        "Battleships" in lines
    assert [l for l in lines if l.startswith("norway: the Dropships go to Oslo (")] == \
        ["norway: the Dropships go to Oslo (none of his Battleships seen there; "
         "6 of 12 full)"]
    assert sum(l.startswith("norway: drop 1: 6 loaded Dropships fly to unload at 90, 54 "
                            "for Oslo 1000 (oslo; on the city;") for l in lines) == 1
    # the men come back to the field (as the call of the men brings them):
    # the loading takes them in, once the Dropships are home from Oslo
    fx, fy = norway.HOME_FIELD
    for n, i in enumerate(sorted(sent)[:16]):
        w.units[i].update(x=fx - 3 + 0.6 * (n % 8), y=fy - 1 + 0.6 * (n // 8))
    back = w.t
    passes(io, st, ctx, back + 40)
    assert "norway: the Dropships are home: repairs, and loading again" in w.lines
    assert [t for t in w.boardings.at if t > back]
    assert not [l for l in w.lines if l.startswith("jobs: situation 'Germany's")]


class Cutting:
    """Stands in for the chooser at a cut point: a raised job is waiting
    once it has been asked `after` times (None: never)."""

    def __init__(self, after):
        self.after, self.asked = after, 0

    def wants_cut(self):
        self.asked += 1
        return self.after is not None and self.asked > self.after


def test_a_long_turn_at_home_is_cut_only_for_a_raised_job_waiting(monkeypatch):
    """Phase 3: a more urgent job cuts into a long turn between two
    Dropships, two boxes, or the count of the Dropships and the order for
    more, never inside a box and its order. With no raised job waiting
    (and with no chooser: a step called alone, as in its own tests and
    the pins) the turn is as it was."""
    eyes_on(monkeypatch)
    # the loading: cut before a Dropship's box is drawn (its card read),
    # or between two Dropships; never between a box and its order
    for after, ships in ((0, 0), (1, 1), (None, 4)):
        w, st = field_world(ships=4, men=40)
        st.jobs = Cutting(after)
        norway.load_step(w, st)
        boarded = {where for who, where in w.boardings}
        assert len(boarded) == ships
        assert len(w.boxes) == ships    # (every box drawn was given its Dropship)
    # full ones are sent off one after another: cut between two of them too
    for after, off in ((0, 1), (None, 4)):
        w, st = field_world(ships=4, men=0)
        for u in w.units:
            u.update(cargo=8, seats=8, aboard=["marine"] * 8)
        st.jobs = Cutting(after)
        norway.load_step(w, st)
        assert st.sent_full == off
    # the call of the men: one box sent, not two
    oslo = [("marine", 96.0 + 0.5 * (i % 5), 44.0 + 0.5 * (i // 5)) for i in range(16)]
    for after, boxes in ((0, 1), (None, 2)):
        w, st = air_world(oslo)
        st.jobs = Cutting(after)
        assert norway.call_men(w, st, Minimap(w), "pic")
        moves = [o for o in w.orders if o[0] == "move"]
        assert len(moves) == boxes
    # the muster: one Dropship read, and what is believed kept
    w, st = field_world(ships=4, men=0)
    st.jobs, st.sent_full = Cutting(0), 3
    norway.muster(w, st)
    assert w.lines[-1] == "norway: the muster cut after 1 of 4 Dropships"
    assert st.sent_full == 3
    st.jobs = Cutting(None)
    norway.muster(w, st)
    assert w.lines[-1].startswith("norway: Dropships: 0 full, 4 with room")
    # the Dropships counted, and more ordered only at the next look
    for after in (0, None):
        w, st = field_world(ships=3, men=0)
        st.drop_stage, st.drop_next, st.army_called_home = "making", w.t, True
        st.jobs = Cutting(after)
        norway.dropships_step(w, None, st, 0.0)
        assert st.drop_count == 3
        assert ("d" in w.keys) is (after is None)
        if after is not None:
            assert st.drop_next <= w.t and st.drop_stage == "making"
    # the Dropships' turn, then their repair: a turn cut ends before the
    # repair (no SCV called), else the SCVs are called as before
    for after, called in ((0, False), (None, True)):
        w, st = field_world(ships=3, men=0)
        st.drop_stage, st.cycle, st.drop_count, st.scv_count = "done", "home", 3, 2
        st.depots_ordered, st.scvs_home, st.repair_at = True, False, -1.0
        st.jobs = Cutting(after)
        norway._at_home(types.SimpleNamespace(io=w, mapdata=None, st=st, t0=0.0))
        assert (norway.SCV_KEY in w.keys) is called


def test_the_defence_orders_only_keys_that_show_men(monkeypatch):
    """Step 7.7: in the defence's second turn the army keys are pressed
    and the screen read once it has caught up. A key whose men are all
    dead or aboard leaves the old selection shown: whatever was shown
    before the first key (a drop's men, the last box just sent, an SCV)
    is not taken for a key's men and sent home."""
    eyes_on(monkeypatch)
    units = [("marine", 140 + 0.6 * i, 30.0) for i in range(3)] + \
        [("marine", 60.0 + 0.6 * i, 70.0) for i in range(4)] + [("scv", 100.0, 40.0)]
    w = World(units)
    w.lag = 0.2
    w.groups["1"], w.groups["2"] = [], [0, 1, 2]
    st = norway.State()
    st.army_keys = ["1", "2"]
    st.home_attack, st.defend_said = ("Oslo 1000", OSLO_RAID), "0 men at the field"
    c = types.SimpleNamespace(io=w, st=st)
    for shown in ([3, 4, 5, 6], [7]):   # a drop's men, then the SCV, selected
        w.orders, w.sel, st.defend_part = [], shown, "keys"
        w.t += 1.0
        st.defend_at = w.t - 1.0        # (the field's turn just before)
        assert norway._defend_due(c)
        norway._defend(c)
        assert [o[1] for o in w.orders] == [(0, 1, 2)]
        assert at_him(w.orders[0])
        assert w.lines[-1] == "norway: home attacked by Oslo: 0 men at the field and " \
            "3 men on 1 of the 2 army keys attack-move to 88, 50"
        assert st.defend_part == "field" and not norway._defend_due(c)
    w.groups["2"] = []                  # nobody left on the keys
    w.orders, w.sel, st.defend_part = [], [3, 4, 5, 6], "keys"
    norway._defend(c)
    assert w.orders == []
    w.t += norway.DEFEND_EVERY
    assert norway._defend_due(c)        # (the field again, a few seconds on)


def test_the_enemy_at_home_is_read_off_the_board_and_where_he_stands_kept():
    """Step 7.7: the sign of "home attacked" is the board's own fact for
    Oslo or Kiruna (the camp lies in Kiruna's area); where he stands is
    the middle of his pixels by our buildings at the last look, else
    where he stood before, else the place itself. Finland's field is not
    home."""
    st = norway.State()
    st.board = HomeBoard(0.0)
    c = types.SimpleNamespace(st=st, mapdata=trial.load_map())
    assert norway.home_attacked(c) is None and st.home_attack is None
    for t in (0.0, 1.5):
        st.board.look(None, t)
    assert norway.home_attacked(c) == "the enemy at our buildings by Oslo"
    assert st.home_attack == ("Oslo 1000", OSLO_RAID)
    st.board.left = 2.0
    st.board.look(None, 3.0)            # (one look: still believed, not seen)
    assert norway.home_attacked(c) and st.home_attack == ("Oslo 1000", OSLO_RAID)
    st.home_attack = None               # (none kept: the place itself)
    assert norway.home_attacked(c)
    assert st.home_attack == ("Oslo 1000", (89.5, 54.0))
    st.defend_part, st.defend_at = "keys", 3.0
    st.board.look(None, 4.5)
    assert norway.home_attacked(c) is None and st.home_attack is None
    assert (st.defend_part, st.defend_at) == ("field", -1e9)    # (the next answered at once)
    assert norway.HOME_REGIONS == ("Oslo 1000", "Kiruna 200")
    st.board.attacked = {"Helsinki 400": types.SimpleNamespace(value=True)}
    assert norway.home_attacked(c) is None


# --------------------------------- lost buildings rebuilt (step 7b.5)
class BuildWorld(World):
    """The World with buildings made as the game makes them (the owner's
    answer 11 after step 7: a lost Barracks, Command Center or Starport is
    rebuilt). One SCV's B menu holds the Command Center (C), the depot (S)
    and the Barracks (B); its V menu (never seen in a picture: its card is
    read as a building's, neither Move nor empty nor the B menu) the
    Factory (F) and the Starport (S). A building's key puts its 4 x 3
    footprint on the cursor if what it needs stands (else its button is
    grey: nothing happens) and the money is there (else the game's error
    line); a click on free ground orders it, and the price is taken when
    the SCV gets there (nothing then if the spot was taken meanwhile or
    the money spent). It stands after its build time; until then its card
    shows only Cancel, and Esc cancels it: an Esc, or any key but a
    number, with one selected fails the test, as does putting one on a
    key. The Starport lifts (L), lands (its Land button, then a click on
    free ground), takes a free Control Tower when it lands on the tower's
    spot, and builds one (C; its card then shows only Cancel too); it
    makes Dropships only with one. A Command Center makes SCVs below it.
    An SCV given any other order on its way to a building, or while it
    builds it, leaves it: the building is dropped, or stays unfinished
    for good (halted), as in the game. A click on the bottom-right button
    (Land on a building in the air) lifts a standing building (Lift Off),
    and fails the test on one being built or building its tower (Cancel).
    (With `keys_fail` off, such a key does nothing instead, as in the game.)
    A box with nothing in it leaves the selection as it was.
    A destroyed building's key holds nothing. With `lag_buildings` the
    screen shows everything late, not units only (the World's own lag):
    the building selected, the card's menus and modes (the B and V menus,
    a footprint on the cursor, Land), a building's footprint and the
    tower's light green box, and a building in the air. What was there a
    moment ago is what a read too early sees. A box with no unit in it
    selects a building in it, one being built as well (the game: trials
    24 and 25). A Dropship costs its price when it is ordered (none with
    too little; the game's error line). A Command Center makes its SCVs
    one after another (SCV_TIME each): they come out at `scv_exit` from
    its middle (below it, unless a test puts something there), and an Esc
    with it selected while any is in the making fails the test (it
    cancels the last). An SCV right-clicked on a halted building takes
    up the work when it gets there (the owner's answer of 5 December
    2026: another SCV finishes it); on one whose SCV is at work it does
    nothing. `kill`: a unit dies (off every key and the screen), and the
    building it built is halted."""
    PRICE = {"Barracks": 500, "Starport": 800, "Command Center": 700, "Factory": 800}
    BUILD = {"Barracks": 37.8, "Starport": 78.8, "Command Center": 63.0, "Factory": 50.0}
    NEEDS = {"Barracks": "Command Center", "Starport": "Factory", "Factory": "Barracks"}
    B_MENU = {"c": "Command Center", "b": "Barracks"}       # ("s": the depot, as before)
    V_MENU = {"s": "Starport", "f": "Factory"}
    SIZE = (4, 3)
    DROPSHIP = norway.DROPSHIP_COST     # minerals a Dropship costs
    SCV_TIME = 2.5                      # seconds a Command Center takes for an SCV

    def __init__(self, units, blocked=()):
        super().__init__(units, blocked)
        self.have = {"Command Center", "Factory"}   # standing (or in the air)
        self.unfinished = {}            # kind -> (top-left tile, when it stands)
        self.pending = []               # (kind, top-left tile, when the SCV gets there, SCV)
        self.dropped = []               # (kind, why) orders that came to nothing
        self.placing_kind = self.landing = None
        self.walk = 8.0                 # seconds an SCV takes to get to a spot
        self.error_at = -1e9            # when the game last wrote its error line
        self.tower_at = None            # top-left tile of the Starport a tower stands by
        self.port_tower = False         # the Starport has it
        self.addon_until = None         # when the tower being built stands
        self.need_tower = True          # Dropships need a tower
        self.touched = []               # (kind, time) clicks on a building being built
        self.landings = []              # (kind, top-left tile)
        self.game0 = 0.0                # game seconds at t = 0
        self.taxes = []                 # (game second, minerals) still to be paid
        self.times = []                 # (what, kind, time): "placed", "started", "stands"
        self.key_times = []             # (key, time)
        self.builders = {}              # kind -> the SCV building it
        self.tower_build = norway.TOWER_BUILD   # seconds a Control Tower takes
        self.halted = []                # buildings left unfinished by their SCV
        self.left = {}                  # kind -> seconds of building a halted one lacks
        self.finishes = []              # (kind, SCV, time) right-clicked onto one
                                        # being built (it takes up a halted one)
        self.lift_clicks = []           # (kind, time) lifted by its bottom-right button
        self.scv_queue = []             # when each SCV in the making is out
        self.scv_exit = (-0.3, 1.9)     # tiles from a Command Center's middle to
                                        # where its SCVs come out (the home one's)
        self.boxed_buildings = []       # (kind, time) taken by a box with no unit in it
        self.keys_fail = True           # a key other than Esc or a number with a
                                        # building being built selected fails the
                                        # test (off: it does nothing, as in the game)
        self.hands = dict(self.HANDS)   # the seconds the hands take over an input
                                        # before the game has it (None: none, as
                                        # the World had it before the fourth review)
        self.marine_time = None         # seconds the Barracks takes for a marine,
                                        # queued five at most (None: out at once)
        self.marine_queue = []          # when each marine in the making is out
        self.black_until = -1e9         # every picture comes back black until then

    def game(self):
        return self.t * trial.COUNTDOWN_RATE + self.game0

    # -- the hands' time (the fourth review of step 7b.5): hands/win.py takes
    # about 0.19 s over a box before the button is let go, 0.06 s over a
    # click, 0.12 s over a click with a key held, 0.04 s before the second
    # key of two; a key alone is down at once. The game has the input only
    # then, and the screen shows what it selected `lag` after that.
    HANDS = {"drag": 0.19, "click": 0.06, "click_with": 0.12, "combo": 0.04, "key": 0.0}

    def _hand(self, name, give):
        if not self.hands:
            return give()
        self.sleep(self.hands[name])
        end = self.t
        try:
            return give()
        finally:
            self.t = max(end, self.t - self.hands[name]) if self.hands[name] else self.t

    def _queued(self, kind):
        """How many units a standing building has in its queue."""
        if kind == "Starport":
            return len(self.queue)
        if kind == "Barracks":
            return len(self.marine_queue)
        return 0

    # -- the screen shown late (lag_buildings): what was selected, the
    # card's mode and what was in the air, and when
    lag_buildings = False

    def _note(self):
        d = self.__dict__
        log = d.setdefault("_panel", [])
        log.append((d.get("t", 0.0), list(d.get("_sel", [])), d.get("_building"),
                    d.get("_mode"), frozenset(d.get("flying", ()))))
        del log[:-300]

    def _set_sel(self, value):
        World.sel.fset(self, value)
        self._note()

    sel = property(World.sel.fget, _set_sel)

    def _set_building(self, value):
        self.__dict__["_building"] = value
        self._note()

    building = property(lambda self: self.__dict__.get("_building"), _set_building)

    def _set_mode(self, value):
        self.__dict__["_mode"] = value
        self._note()

    mode = property(lambda self: self.__dict__.get("_mode"), _set_mode)

    def _shown_late(self):
        """(selection, building, mode, in the air) as the screen shows them now."""
        log = self.__dict__.get("_panel", [])
        then = [e for e in log if e[0] <= self.t - self.lag] or log[:1]
        return then[-1][1:]

    # -- what is being built
    def _being_built(self):
        """The building selected, if it is being built (its card: Cancel)."""
        if self.sel or self.building is None or self.building in self.flying:
            return None
        if self.building in self.unfinished:
            return self.building
        if self.building == "Starport" and self.addon_until is not None:
            return "Starport"
        return None

    def sleep(self, s):
        super().sleep(s)
        while self.marine_queue and self.marine_queue[0] <= self.t:
            self.marine_queue.pop(0)
            self._marine_out()
        g = self.game()
        while self.taxes and self.taxes[0][0] <= g:
            self.money += self.taxes.pop(0)[1]
        for p in list(self.pending):
            kind, tile, at, scv = p
            if at > self.t:
                continue
            self.pending.remove(p)
            if self._in_the_way(tile[0], tile[1], self.SIZE):
                self.dropped.append((kind, "the spot taken"))
            elif self.money < self.PRICE[kind]:
                self.error_at = self.t
                self.dropped.append((kind, "no money"))
            else:
                self.money -= self.PRICE[kind]
                self.unfinished[kind] = (tile, at + self.BUILD[kind])
                self.builders[kind] = scv
                self.times.append(("started", kind, at))
        for kind, (tile, until) in list(self.unfinished.items()):
            if until <= self.t:
                del self.unfinished[kind]
                self.builders.pop(kind, None)
                self.buildings[kind] = (tile[0] + 2.0, tile[1] + 1.5)
                self.have.add(kind)
                self.times.append(("stands", kind, until))
        if self.addon_until is not None and self.addon_until <= self.t:
            self.addon_until, self.port_tower = None, True
            mx, my = self.buildings["Starport"]
            self.tower_at = (int(mx - 2), int(my - 1.5))
        while self.scv_queue and self.scv_queue[0] <= self.t:
            self.scv_queue.pop(0)
            if "Command Center" in self.buildings:
                mx, my = self.buildings["Command Center"]
                k = sum(u["kind"] == "scv" for u in self.units)
                self.units.append(dict(kind="scv", x=mx + self.scv_exit[0] + 0.6 * (k % 2),
                                       y=my + self.scv_exit[1], busy=0.0, inside=False))

    # -- eyes
    def _snap(self):
        s = Snap(self)
        mode, flying = self.mode, self.flying
        if self.lag and self.lag_buildings:
            s.sel, s.building, mode, flying = self._shown_late()
            s.kinds = [self.units[i]["kind"] for i in s.sel]
            s.mode = mode
            if mode in ("placing", "unload", "repair", "attack", "mine", "rally"):
                s.card = "blank"
            elif mode == "menu":
                s.card = "menu"
            elif s.sel or s.building in flying:
                s.card = "move"
            else:
                s.card = "building" if s.building else "blank"
            s.cancel = bool(s.card != "blank" or mode)
        s.error = self.t - self.error_at < 3.0
        if mode == "vmenu":
            s.card = "building"         # (read as a building's buttons)
        elif mode is None and not s.sel and s.building is not None and \
                s.building not in flying and \
                (s.building in self.unfinished or
                 (s.building == "Starport" and self.addon_until is not None)):
            s.card, s.cancel = "blank", True    # only Cancel shows
        elif mode is None and not s.sel and s.building in self.buildings and \
                s.building not in flying and self._queued(s.building) >= 5:
            # (its queue full: the unit's button is gone; the rally point
            # and Cancel show: the owner's picture of the Starport with five)
            s.card, s.cancel, s.rally = "blank", True, True
        if self.t < self.black_until:   # (the capture came back black)
            s.black, s.card, s.cancel, s.rally = True, "black", False, False
            s.sel, s.kinds, s.building = [], [], None
        return s

    def shot(self, label, keep=True):
        return self._snap()

    def card(self):
        return self._snap()

    def footprint(self, size):
        if self.mode == "placing" and self.placing_kind is not None:
            size = self.SIZE            # (the game draws what is placed)
        return super().footprint(size)

    def _in_the_way(self, tx, ty, size):
        tiles = {(tx + i, ty + j) for i in range(size[0]) for j in range(size[1])}
        tops = [(int(mx - 2), int(my - 1.5)) for name, (mx, my) in self.buildings.items()
                if name not in self.flying]
        tops += [tile for tile, _ in self.unfinished.values()]
        taken = {(l + i, t + j) for l, t in tops for i in range(4) for j in range(3)}
        if self.tower_at is not None:   # (the tower: 2 x 2, right of its Starport)
            l, t = self.tower_at
            taken |= {(l + 4 + i, t + 1 + j) for i in range(2) for j in range(2)}
        return (tiles & taken) | super()._in_the_way(tx, ty, size)

    def tower_box(self, sx, sy):
        """The light green box where the Starport lands to take a free
        tower, while it is held over the ground in Land mode."""
        if self.mode != "placing" or self.landing != "Starport" or \
                self.tower_at is None or self.port_tower:
            return None
        l = (self.tower_at[0] - self.view[0]) * self.TILE
        t = (self.tower_at[1] - self.view[1]) * self.TILE
        box = (l, t, l + 4 * self.TILE, t + 3 * self.TILE)
        reach = norway.TOWER_LOOK * self.TILE
        if abs((box[0] + box[2]) / 2 - sx) > reach or abs((box[1] + box[3]) / 2 - sy) > reach:
            return None
        return box

    # -- hands
    def _halt(self, start):
        """Orders given since `start` to an SCV on its way to a building, or
        building one: it goes, and the building is dropped or halted."""
        for what, who, _ in self.orders[start:]:
            if what == "build":
                continue
            for p in list(self.pending):
                if p[3] in who:
                    self.pending.remove(p)
                    self.dropped.append((p[0], "its SCV taken"))
            for kind, scv in list(self.builders.items()):
                if scv in who and kind in self.unfinished:
                    self._stop(kind)

    def _stop(self, kind):
        """A building's SCV leaves it, or dies: it stays as far as it got."""
        tile, until = self.unfinished[kind]
        self.left[kind] = max(0.0, until - self.t)
        self.unfinished[kind] = (tile, float("inf"))
        self.halted.append(kind)
        del self.builders[kind]

    def kill(self, i):
        """A unit of ours dies."""
        for kind, scv in list(self.builders.items()):
            if scv == i and kind in self.unfinished:
                self._stop(kind)
        for p in list(self.pending):
            if p[3] == i:
                self.pending.remove(p)
                self.dropped.append((p[0], "its SCV killed"))
        u = self.units[i]
        u["inside"] = u["dead"] = True
        for group in self.groups.values():
            if i in group:
                group.remove(i)
        if i in self.sel:
            self.sel = [j for j in self.sel if j != i]
        self._note()

    def _finish(self, x, y):
        """A right-click with SCVs selected on a building being built: the
        first of them takes up a halted one when it gets there (the rest
        of what it lacked is built then); one whose SCV is at work is left
        to it. True if the click fell on such a building."""
        if not self.sel or y > 760 or self._on_minimap(x, y) or \
                any(self.units[j]["kind"] != "scv" for j in self.sel) or \
                self._unit_at(x, y) is not None:
            return False
        tx, ty = self._tile(x, y)
        for kind, (tile, _) in self.unfinished.items():
            if tile[0] <= tx < tile[0] + 4 and tile[1] <= ty < tile[1] + 3:
                self.clicks.append((x, y, "right"))
                self.mouse = (x, y)
                self.t += 0.05
                scv = self.sel[0]
                self.finishes.append((kind, scv, self.t))
                if kind in self.left:
                    self.unfinished[kind] = (tile, self.t + self.walk + self.left.pop(kind))
                    self.builders[kind] = scv
                    self.units[scv]["busy"] = self.unfinished[kind][1]
                return True
        return False

    def click(self, x, y, button="left"):
        n = len(self.orders)
        if button == "right" and self._finish(x, y):
            return
        self._click(x, y, button)
        self._halt(n)

    def click_with(self, held, x, y, button="left"):
        n = len(self.orders)
        super().click_with(held, x, y, button)
        self._halt(n)
        if held == "ctrl" and y <= 760 and self.mode is None and \
                self._unit_at(x, y) is None:    # (Ctrl+click on a building: it)
            tx, ty = self._tile(x, y)
            now, self.t = self.t, self.t - 0.1      # (shown with the click itself)
            for kind, (tile, _) in self.unfinished.items():
                if tile[0] <= tx < tile[0] + 4 and tile[1] <= ty < tile[1] + 3:
                    self.sel, self.building = [], kind
            self.t = now

    def _click(self, x, y, button="left"):
        if button == "left" and (x, y) == tuple(norway.LAND_BUTTON):
            built = self._being_built()
            assert built is None, f"the bottom-right button clicked with the {built} " \
                "being built selected: it is its Cancel"
            if not self.sel and self.mode is None and self.building in self.buildings:
                self.clicks.append((x, y, button))      # (Lift Off, on one standing)
                self.t += 0.05
                kind = self.building
                del self.buildings[kind]
                self.flying.add(kind)
                self._note()
                if kind == "Starport":
                    self.port_tower = False
                self.lift_clicks.append((kind, self.t))
                return
            if not self.sel and self.building in self.flying and self.mode is None:
                self.clicks.append((x, y, button))
                self.t += 0.05
                self.mode = "placing"
                self.placing_kind = self.landing = self.building
                return
        if button == "left" and self.mode == "placing" and self.placing_kind is not None \
                and not self._on_minimap(x, y) and y <= 760:
            self.clicks.append((x, y, button))
            self.mouse = (x, y)
            self.t += 0.05
            tx, ty = (int(v) for v in self._tile(x, y))
            if self._in_the_way(tx, ty, self.SIZE):
                self.refused += 1
                return                  # refused: still placing
            kind = self.placing_kind
            if self.landing:
                self.flying.discard(kind)
                self.buildings[kind] = (tx + 2.0, ty + 1.5)
                if kind == "Starport" and self.tower_at == (tx, ty):
                    self.port_tower = True
                self.landings.append((kind, (tx, ty)))
            else:
                scv = self.sel[0]
                self.pending.append((kind, (tx, ty), self.t + self.walk, scv))
                self.times.append(("placed", kind, self.t))
                self.orders.append(("build", (scv,), (tx, ty)))
                self.units[scv]["busy"] = self.t + self.walk + self.BUILD[kind]
            self.mode = self.placing_kind = self.landing = None
            return
        if button == "left" and y <= 760 and not self._on_minimap(x, y) and \
                self.mode is None and self._unit_at(x, y) is None:
            tx, ty = self._tile(x, y)
            for kind, (tile, _) in self.unfinished.items():
                if tile[0] <= tx < tile[0] + 4 and tile[1] <= ty < tile[1] + 3:
                    self.clicks.append((x, y, button))
                    self.mouse = (x, y)
                    self.t += 0.05
                    self.touched.append((kind, self.t))
                    self.sel, self.building, self.mode = [], kind, None
                    return
        super().click(x, y, button)

    def when(self, what, kind):
        return [t for w_, k, t in self.times if (w_, k) == (what, kind)]

    def key(self, name):
        self.key_times.append((name, self.t))
        built = self._being_built()
        if built is not None and name != "esc" and not name.isdigit() and \
                not self.keys_fail:
            self.keys.append(name)
            self.t += 0.05
            return                      # (the game: nothing happens)
        assert built is None or name.isdigit(), \
            f"{name!r} pressed with the {built} being built selected" + \
            (": Esc is its Cancel" if name == "esc" else "")
        assert not (name == "esc" and not self.sel and self.mode is None and
                    self.building == "Command Center" and self.scv_queue), \
            "Esc with the Command Center making SCVs selected: it cancels one"
        if self.mode == "menu" and name in self.B_MENU:
            self.keys.append(name)
            self.t += 0.05
            return self._choose(self.B_MENU[name])
        if self.mode == "vmenu":
            self.keys.append(name)
            self.t += 0.05
            if name in self.V_MENU:
                return self._choose(self.V_MENU[name])
            if name == "esc":
                self.mode = None
            return
        if name == "v":
            self.keys.append(name)
            self.t += 0.05
            if self.mode is None and len(self.sel) == 1 and \
                    self.units[self.sel[0]]["kind"] == "scv" and \
                    self.units[self.sel[0]]["busy"] <= self.t:
                self.mode = "vmenu"
            return
        standing = not self.sel and self.mode is None and self.building in self.buildings
        if name == "l" and standing:
            self.keys.append(name)
            self.t += 0.05
            kind = self.building
            del self.buildings[kind]
            self.flying.add(kind)
            self._note()
            if kind == "Starport":
                self.port_tower = False     # (the tower stays where it stood)
            return
        if name == "c" and standing and self.building == "Starport":
            self.keys.append(name)
            self.t += 0.05
            if self.port_tower or self.addon_until is not None:
                return
            if self.money < 500:
                self.error_at = self.t
                return
            self.money -= 500
            self.addon_until = self.t + self.tower_build
            return
        if name == "s" and standing and self.building == "Command Center":
            self.keys.append(name)
            self.t += 0.05
            if self.money < 50:
                self.error_at = self.t
                return
            self.money -= 50
            self.scv_queue.append(max([self.t] + self.scv_queue) + self.SCV_TIME)
            return
        if name == "m" and standing and self.building == "Barracks" and \
                self.marine_time is not None:
            self.keys.append(name)
            self.t += 0.05
            if len(self.marine_queue) < 5 and self.money >= 50:
                self.money -= 50
                self.marine_queue.append(max([self.t] + self.marine_queue)
                                         + self.marine_time)
            return
        if name == "d" and self.building == "Starport" and not self.sel and \
                (self.building in self.flying or (self.need_tower and not self.port_tower)):
            self.keys.append(name)
            self.t += 0.05
            return                      # (no tower: its button is grey)
        queued = len(self.queue)
        super().key(name)
        if name == "d" and len(self.queue) > queued:    # (a Dropship ordered)
            if self.money < self.DROPSHIP:
                self.queue.pop()
                self.error_at = self.t
            else:
                self.money -= self.DROPSHIP
        if self.mode != "placing":
            self.placing_kind = self.landing = None

    def drag(self, x0, y0, x1, y1):
        was = (self.t, list(self.sel), self.building, self.mode)
        super().drag(x0, y0, x1, y1)
        if self.sel:
            return
        a, z = self._tile(x0, y0), self._tile(x1, y1)
        tops = [(kind, tile) for kind, (tile, _) in self.unfinished.items()]
        tops += [(kind, (int(mx - 2), int(my - 1.5)))
                 for kind, (mx, my) in self.buildings.items()]
        now, self.t = self.t, was[0]    # (the screen shows it all at once)
        for kind, (l, t) in tops:       # (no unit in the box: a building in it)
            if l < z[0] and a[0] < l + 4 and t < z[1] and a[1] < t + 3:
                self.building = kind
                self.boxed_buildings.append((kind, now))
                break
        else:                           # (nothing in the box: the selection stays)
            self.sel, self.building = was[1], was[2]
        self.t = now

    def _marine_out(self):
        if "Barracks" not in self.buildings:
            return
        at = self.rallies.get("Barracks") or self.buildings["Barracks"]
        k = sum(u["kind"] == "marine" for u in self.units)
        self.units.append(dict(kind="marine", x=at[0] + 0.5 * (k % 6),
                               y=at[1] + 0.5 * (k // 6 % 4), busy=0.0, inside=False))

    def _choose(self, kind):
        need = self.NEEDS.get(kind)
        if need is not None and need not in self.have:
            return                      # (its button is grey: nothing happens)
        if self.money < self.PRICE[kind]:
            self.error_at = self.t      # ("Not enough minerals...")
            return
        self.mode, self.placing_kind = "placing", kind

    def combo(self, held, name):
        built = self._being_built()
        assert built is None or not (held == "ctrl" and name.isdigit()), \
            f"the {built} being built put on a key"
        if held == "ctrl" and name.isdigit() and not self.sel and self.building is not None:
            self.building_keys[name] = self.building
        super().combo(held, name)

    def destroy(self, kind):
        """A building of ours destroyed (its tower, if any, stands on; its
        key holds nothing)."""
        self.buildings.pop(kind, None)
        self.flying.discard(kind)
        self.have.discard(kind)
        for key in [k for k, b in self.building_keys.items() if b == kind]:
            del self.building_keys[key]
        if kind == "Starport":
            self.port_tower, self.addon_until = False, None
        if self.building == kind:
            self.building = None
        if kind == "Command Center":
            self.scv_queue = []
        if kind == "Barracks":
            self.marine_queue = []
        if kind == "Starport":
            self.queue = []
        self._note()


def _with_hands(name):
    real = getattr(BuildWorld, name)

    def given(self, *a, **kw):
        return self._hand(name, lambda: real(self, *a, **kw))
    given.__name__ = name
    return given


for _name in BuildWorld.HANDS:
    setattr(BuildWorld, _name, _with_hands(_name))


class RebuildBoard:
    """The board as the rebuild reads it: the minerals (the World's), the
    enemy's minimap pixels by a spot, and its alarms that one of our
    buildings is gone (none of our colour where a building in st.landed
    stood: the World's own buildings)."""

    def __init__(self, w, st):
        self.w, self.st = w, st
        self.enemy = []                 # tile points, a minimap pixel of his each
        self.attacked = {}
        self.minerals_read = True
        self.misread = None             # minerals read in place of the World's
        self.stale = None               # the board's minerals while its middle of
                                        # three readings is behind the screen's
        self.hidden = False             # our colour not seen on the minimap
        self.view_over = False          # the view's rectangle lies over the spot

    @property
    def minerals(self):
        if not self.minerals_read:
            return None
        return self.read() if self.stale is None else self.stale

    def read(self):
        """The minerals as a picture taken now reads."""
        if not self.minerals_read:
            return None
        return self.w.money if self.misread is None else self.misread

    @property
    def alarms(self):
        out = {}
        for kind in ("Starport", "Barracks", "Command Center"):
            gone = kind in self.st.landed and kind not in self.w.buildings and \
                kind not in self.w.flying
            out[f"the {kind} is gone"] = types.SimpleNamespace(
                value="none of our colour where it stood (two looks)" if gone else None)
        return out

    def under_view(self, map_xy, reach):
        return self.view_over

    def count_near(self, side, map_xy, reach):
        c, r = live.to_drawn(*map_xy)
        if side == "own":               # (our buildings and units)
            if self.hidden:
                return 0
            w = self.w
            tops = [(int(mx - 2), int(my - 1.5)) for k, (mx, my) in w.buildings.items()]
            tops += [tile for tile, _ in w.unfinished.values()]
            n = 0
            men = {live.to_drawn(u["x"] * 32, u["y"] * 32) for u in w.units
                   if not u["inside"] and not u.get("side")}
            for i in range(-reach, reach + 1):
                for j in range(-reach, reach + 1):
                    x, y = (v / 32 for v in live.from_drawn(c + i, r + j))
                    n += any(l <= x < l + 4 and t <= y < t + 3 for l, t in tops) \
                        or (c + i, r + j) in men
            return n
        if side != "hostile":
            return 0
        n = 0
        for x, y in self.enemy:
            ec, er = live.to_drawn(x * 32, y * 32)
            n += abs(ec - c) <= reach and abs(er - r) <= reach
        return n


REBUILD_JOBS = ("Barracks rebuild", "Factory rebuild", "Starport rebuild",
                "Command Center rebuild")


def rebuild_world(monkeypatch, money=150, game=300.0, lost=()):
    """Norway after the opening in the BuildWorld: the Command Center down
    by Kiruna, the Barracks at 149, 39, the Starport on Murmansk's Control
    Tower (where Russia's stood) on key 7, two SCVs on key 9 by the
    Dropships' repair spot, the army's men at the loading field on key 1;
    the game `game` seconds in (the next taxes at 480 and 780, 2,650
    each), `money` minerals; the table and the jobs over it (through the
    io that holds Esc back), settled once. `lost`: buildings destroyed."""
    from eyes import numbers
    eyes_on(monkeypatch)
    m = trial.load_map()
    sx, sy = norway.SCV_WAIT
    fx, fy = norway.HOME_FIELD
    w = BuildWorld([("scv", sx, sy), ("scv", sx + 0.6, sy)] +
                   [("marine", fx + 0.5 * (i % 4), fy + 0.5 * (i // 4)) for i in range(8)])
    w.groups["9"], w.groups["1"] = [0, 1], list(range(2, 10))
    w.money, w.game0 = money, game
    w.taxes = [(480.0, 2650), (780.0, 2650)]
    port = norway.russia_starport(m)
    port_mid = (port["x"] / norway.T, port["y"] / norway.T)
    cc_mid = (norway.KIRUNA_LAND[0][0] + 2.0, norway.KIRUNA_LAND[0][1] + 1.5)
    w.buildings.update({"Barracks": (149.0, 39.0), "Starport": port_mid,
                        "Command Center": cc_mid})
    w.have |= {"Barracks", "Starport"}
    w.building_keys[norway.KEYS["Starport"]] = "Starport"
    w.tower_at, w.port_tower = norway.footprint_tile(port_mid, (4, 3)), True
    monkeypatch.setattr(norway, "game_seconds", lambda io, st_, t0: w.game())
    # (a footprint, and the tower's box, show once the screen shows the mode)
    monkeypatch.setattr(norway, "footprint_at", lambda s, sx, sy, size=(4, 3):
                        s.world.footprint(size) if s.mode == "placing" else None)
    monkeypatch.setattr(norway, "tower_box", lambda s, sx, sy:
                        s.world.tower_box(sx, sy) if s.mode == "placing" else None)
    monkeypatch.setattr(live, "error_line", lambda s: bool(getattr(s, "error", False)))
    # (our SCVs as the eyes find them on the game screen)
    monkeypatch.setattr(norway, "scv_spots", lambda s: [
        (int((u["x"] - s.view[0]) * 72), int((u["y"] - s.view[1]) * 72))
        for u in s.world.units if u["kind"] == "scv" and not u["inside"]
        and 0 < (u["x"] - s.view[0]) * 72 < 1920 and 40 < (u["y"] - s.view[1]) * 72 < 760])
    st = norway.State()
    st.board = RebuildBoard(w, st)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: st.board.read())
    st.scv_count, st.scvs_sent, st.scvs_home = 2, 0.0, True
    st.depots_ordered, st.depots_placed = True, norway.DEPOTS
    st.finland_clear, st.port_gone, st.army_keys = True, True, ["1"]
    st.lifted.update({"Starport": 0.0, "Barracks": 0.0, "Command Center": 0.0})
    st.landed |= {"Starport", "Barracks", "Command Center"}
    st.land_tried |= {"Starport", "Barracks", "Command Center"}
    st.at.update({"Barracks": (149.0, 39.0), "Command Center": cc_mid})
    st.repaired = norway.BARRACKS_REPAIR_TRIES
    st.drop_stage, st.mine_stage, st.ship_stage = "done", "done", "done"
    io = norway.NoCancel(w, st)
    jobs = st.jobs = norway.norway_jobs(io, st)
    ctx = types.SimpleNamespace(io=io, watch=None, mapdata=m, st=st, t0=0.0,
                                first="pic", picture="pic", port=port)
    jobs.check(ctx)
    for kind in lost:
        w.destroy(kind)
    return m, w, st, jobs, ctx


def none_to_box(w):
    """No unit of ours left to see: the men are aboard Dropships. Since
    trial 72 a building is let go by a box round units of ours seen, on
    the screen or where ours stand, when no key shows units: "no key
    holds units" alone no longer leaves it selected."""
    hidden = [u for u in w.units if u["kind"] != "scv" and not u["inside"]]
    for u in hidden:
        u["inside"] = True
    return hidden


def run_jobs(w, jobs, ctx, seconds, names=REBUILD_JOBS + ("marines",), every=0.5):
    """The jobs named, a turn each whenever they can run, and the table
    looked at after every turn, for some seconds of the World."""
    end = w.t + seconds
    while w.t < end:
        jobs.check(ctx)
        for name in names:
            job = jobs.by_name[name]
            if jobs.can_run(job, ctx):
                jobs.give_turn(job, ctx)
                jobs.check(ctx)
        w.sleep(every)


def real_at(w, game):
    """The World's time at which the game is `game` seconds in."""
    return (game - w.game0) / trial.COUNTDOWN_RATE


def test_a_lost_barracks_is_rebuilt_at_the_next_tax_and_marines_follow(monkeypatch):
    """Step 7b.5 (the owner's answer 11): the Barracks destroyed between
    taxes, with 150 minerals. The board says it is gone: the marines
    stop, and the allies are told it is being rebuilt. Nothing is placed
    before the tax (the price is not there). At the tax one SCV builds a
    new one where it stood (B, B, a click where its footprint shows
    green); the price is taken when the SCV gets there; while it is being
    built nothing clicks or keys it (the World fails on that, and on any
    Esc with it selected). After its build time it is looked at, found
    standing, and marines are ordered there again. The screen answers a
    third of a second late throughout."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, lost=("Barracks",))
    w.lag = 0.3
    tax = real_at(w, 480)
    run_jobs(w, jobs, ctx, tax - 1)
    assert jobs.by_name["marines"].state == "failed"
    assert st.to_say == ["Norway: rebuilding our Barracks."]
    assert not w.when("placed", "Barracks") and w.money == 150
    assert sum(l.startswith("norway: rebuild: the Barracks waits for the tax at "
                            "game second 480") for l in w.lines) == 1
    run_jobs(w, jobs, ctx, 80)
    placed, = w.when("placed", "Barracks")
    started, = w.when("started", "Barracks")
    stands, = w.when("stands", "Barracks")
    assert tax <= placed <= tax + 5                         # at the tax
    builds = [o for o in w.orders if o[0] == "build"]
    assert builds == [("build", builds[0][1], norway.footprint_tile((149.0, 39.0), (4, 3)))]
    assert started == pytest.approx(placed + w.walk)        # paid on the SCV's arrival
    assert stands == pytest.approx(started + norway.REBUILD["Barracks"]["build"])
    assert w.touched == []                                  # never clicked while built
    assert w.buildings["Barracks"] == (149.0, 38.5) and st.at["Barracks"] == (149.0, 38.5)
    assert "Barracks" in st.landed
    assert st.to_say == ["Norway: rebuilding our Barracks.", "Norway: our Barracks is rebuilt."]
    assert jobs.by_name["Barracks rebuild"].state == "done"
    assert jobs.by_name["marines"].state in ("waiting", "running")
    marines = [t for k, t in w.key_times if k == "m"]
    assert marines and min(marines) >= stands              # after its build time
    assert sum(u["kind"] == "marine" for u in w.units) > 8
    assert w.rallies.get("Barracks") is not None            # its rally set again
    assert st.esc_held == 0 and not st.unfinished_selected


def test_nothing_is_placed_while_the_money_is_short_and_nothing_kept_between_taxes(monkeypatch):
    """With too little at the tax (the taxes here pay 200), the rebuild
    has the money's first call for TAX_READ game seconds after it (the
    minerals read must have caught up with it); still short then, it
    waits for the next tax, and the money goes to the rest meanwhile.
    Nothing is placed, and nothing is ordered of the SCVs."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, lost=("Barracks",))
    w.taxes = [(480.0, 200), (780.0, 200)]
    run_jobs(w, jobs, ctx, real_at(w, 480) + 2)
    r = st.rebuild["Barracks"]
    assert r.due_at == 480 and norway.rebuild_holds(st, w.game())
    run_jobs(w, jobs, ctx, norway.TAX_READ / trial.COUNTDOWN_RATE + 2)
    assert r.due_at == 780 and not norway.rebuild_holds(st, w.game())
    assert not w.when("placed", "Barracks") and "b" not in w.keys
    assert any("waits for the tax at game second 780 (350 minerals; 500 needed)" in l
               for l in w.lines)


def test_with_no_scv_or_no_command_center_the_barracks_is_given_up_and_said(monkeypatch):
    """No SCV on key 9 (four reads, 3 s apart): given up, and the allies
    told why. No Command Center (its loss unseen): the Barracks' button is grey,
    so neither its footprint nor the error line comes, twice: given up
    and said. And with the Command Center's own rebuild given up, the
    Barracks is not tried at all."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.groups["9"] = []
    run_jobs(w, jobs, ctx, 30)
    assert st.to_say[-1] == "Norway: cannot rebuild our Barracks: no SCV."
    assert jobs.by_name["Barracks rebuild"].state == "failed"
    assert st.scv_count == 0                    # (only then is the key taken as empty)
    assert "b" not in w.keys and w.money == 2800
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.have.discard("Command Center")
    run_jobs(w, jobs, ctx, 30)
    assert st.to_say[-1] == "Norway: cannot rebuild our Barracks: no Command Center."
    assert w.keys.count("b") >= 4 and not w.when("placed", "Barracks")
    assert sum("cannot be picked from the menu" in l for l in w.lines) == 2
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800,
                                        lost=("Barracks", "Command Center"))
    run_jobs(w, jobs, ctx, 1, names=())         # (the table acts on both)
    st.rebuild["Command Center"].stage = "given up"
    run_jobs(w, jobs, ctx, 5, names=("Barracks rebuild",))
    assert st.to_say[-1] == "Norway: cannot rebuild our Barracks: no Command Center."
    assert "b" not in w.keys


def test_a_second_loss_of_the_barracks_is_noticed_and_rebuilt_again(monkeypatch):
    """The row is armed again when the new one stands (the marines' job
    is given another go, and a once-row is keyed by that go): a second
    loss is noticed, said, and rebuilt, with the money there."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 70)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    w.money = 1500
    w.destroy("Barracks")
    run_jobs(w, jobs, ctx, 70)
    assert st.to_say.count("Norway: rebuilding our Barracks.") == 2
    assert st.to_say.count("Norway: our Barracks is rebuilt.") == 2
    assert len(w.when("stands", "Barracks")) == 2 and w.touched == []
    assert "Barracks" in w.buildings and "Barracks" in st.landed


def test_a_spot_taken_before_the_scv_gets_there_is_tried_again_beside_it(monkeypatch):
    """The game takes the price only when the SCV gets to the spot; with
    something on it by then, nothing is built and nothing is paid. The
    minerals show it did not start: another try, where the footprint is
    green now, and it is built there."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 3)
    first, = w.when("placed", "Barracks")
    tile = [o for o in w.orders if o[0] == "build"][0][2]
    w.blocked |= {(tile[0] + 1, tile[1] + 1)}                # (something came there)
    run_jobs(w, jobs, ctx, 100)
    assert w.dropped == [("Barracks", "the spot taken")]
    assert any("did not start (minerals 2800 -> 2800): try 1 of 3" in l for l in w.lines)
    builds = [o[2] for o in w.orders if o[0] == "build"]
    assert len(builds) == 2 and builds[1] != tile
    assert len(w.when("stands", "Barracks")) == 1 and w.money <= 2300
    assert "Norway: our Barracks is rebuilt." in st.to_say


def test_three_tries_that_never_start_are_given_up_and_said(monkeypatch):
    """Something comes onto the spot each time before the SCV gets there
    (nothing is built, nothing is paid): each placement the minerals show
    did not start is a try, and after the third the rebuild is given up
    and the allies are told why. Nothing more is placed."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    seen, end = 0, w.t + 300
    while w.t < end and jobs.by_name["Barracks rebuild"].state != "failed":
        run_jobs(w, jobs, ctx, 0.5)
        builds = [o[2] for o in w.orders if o[0] == "build"]
        for tile in builds[seen:]:
            w.blocked |= {(tile[0] + 1, tile[1] + 1)}        # (something came there)
        seen = len(builds)
    run_jobs(w, jobs, ctx, 30)
    assert w.dropped == [("Barracks", "the spot taken")] * 3
    assert any("did not start (minerals 2800 -> 2800): try 3 of 3" in l for l in w.lines)
    assert st.to_say[-1] == "Norway: cannot rebuild our Barracks: never started."
    assert jobs.by_name["Barracks rebuild"].state == "failed"
    assert len([o for o in w.orders if o[0] == "build"]) == 3
    assert not w.when("started", "Barracks") and st.rebuild["Barracks"].stage == "given up"


def test_every_line_a_rebuild_says_fits_the_chat():
    """The chat takes 60 characters. Said by the code itself for each
    building: "rebuilding" (tried again), "rebuilt", and "cannot rebuild"
    with every reason given in the code, "not allowed", and "no" what
    that building needs."""
    import inspect
    import re
    whys = set(re.findall(r'give_up\(c, kind, r, "([^"]+)"\)', inspect.getsource(norway)))
    assert {"never started", "no free ground", "no SCV", "lost again", "cannot land"} <= whys
    w = World([])
    for kind, data in norway.REBUILD.items():
        st = norway.State()
        c = types.SimpleNamespace(io=w, st=st)
        norway.building_lost(st, kind)
        need = {f"no {data['needs']}"} if data["needs"] else set()
        for why in sorted(whys | {"not allowed"} | need):
            norway.give_up(c, kind, st.rebuild[kind], why)
        norway.revive(c, kind, st.rebuild[kind], "tried again")
        norway.rebuilt(c, kind, st.rebuild[kind])
        assert len(st.to_say) == len(whys | {"not allowed"} | need) + 2
        for line in st.to_say:
            assert len(line) <= 60, line


def test_a_building_found_unfinished_is_let_go_by_a_key_never_by_esc(monkeypatch):
    """Built more slowly than reckoned (its SCV held up): the look after
    its build time finds only Cancel on its card. It is let go at once by
    the SCVs' key (Esc would cancel it), and looked at again later, until
    it stands."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.BUILD = dict(w.BUILD, Barracks=70.0)
    run_jobs(w, jobs, ctx, 110)
    assert len(w.touched) >= 1                              # looked at too early
    assert any("still being built (look 1); let go by a key, never Esc" in l
               for l in w.lines)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    for kind, t in w.touched:                               # let go by a number key
        assert [k for k, kt in w.key_times if kt > t][0].isdigit()
    assert st.esc_held == 0


def test_esc_is_held_back_while_a_building_under_construction_may_be_selected(monkeypatch):
    """By construction: when no key of ours shows units (and, since trial
    72, none of ours is seen to box), what may be a building under
    construction stays selected, and every Esc is held back while the
    card shows only Cancel (the World would fail on one). Once our units
    are selected again, Esc goes through, and the hold is over."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800)
    w.unfinished["Barracks"] = ((140, 30), w.t + 30)
    w.sel, w.building = [], "Barracks"
    with pytest.raises(AssertionError, match="Esc is its Cancel"):
        w.key("esc")                                        # (the World's trap)
    io = norway.NoCancel(w, st)
    saved = dict(w.groups)
    w.groups = {}                                           # (no key holds units,
    none_to_box(w)                                          # and none is to be seen)
    assert not norway.let_go(io, st) and st.unfinished_selected
    norway.clear_modes(io)                                  # (it would fail on an Esc)
    assert st.esc_held == 2 and "esc" not in w.keys
    assert any("Esc held back" in l for l in w.lines)
    w.groups = saved
    io.key("9")                                             # our SCVs again
    w.sleep(0.5)
    norway.clear_modes(io)
    assert w.keys.count("esc") == 2 and not st.unfinished_selected
    st.unfinished_selected = False
    io.key("esc")                                           # (no hold: as it was)
    assert w.keys.count("esc") == 3


def test_the_enemy_where_the_barracks_stood_it_is_built_by_the_camp(monkeypatch):
    """The board sees the enemy where the Barracks stood: it is built at
    the camp's spots instead (BARRACKS_HOME), not where he is."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    st.board.enemy = [(149.0, 39.0)] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 70)
    tile = [o[2] for o in w.orders if o[0] == "build"][0]
    camp = [(x / norway.T, y / norway.T) for x, y in norway.BARRACKS_HOME]
    assert any(abs(tile[0] + 2 - cx) <= 3 and abs(tile[1] + 1.5 - cy) <= 3 for cx, cy in camp)
    assert "Norway: our Barracks is rebuilt." in st.to_say


def starport_lost_world(monkeypatch, tower=True, factory=True, money=2800):
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=money, lost=("Starport",))
    if not tower:
        w.tower_at = None
    if not factory:
        w.have.discard("Factory")
    st.drop_key, st.drop_count, st.drop_stage = "5", 3, "done"
    return m, w, st, jobs, ctx


def test_the_starport_is_rebuilt_and_lands_on_murmansk_s_tower(monkeypatch):
    """The Starport destroyed; its Control Tower stands on (the board says
    it is gone). An SCV builds a new one where it stood (V, S); once it
    stands it goes on key 7, is lifted (L) and lands on the tower's light
    green box (as the first one took Russia's). Then Dropships again: the
    Murmansk row is armed again, and none is ordered before."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch)
    run_jobs(w, jobs, ctx, 2, names=())
    assert st.to_say == ["Norway: rebuilding our Starport."] and st.starport_lost
    run_jobs(w, jobs, ctx, 130)
    assert "v" in w.keys and w.when("stands", "Starport")
    assert w.touched == [] and st.esc_held == 0
    assert w.landings == [("Starport", w.tower_at)] and w.port_tower
    assert st.to_say[-1] == "Norway: our Starport is rebuilt."
    assert not st.starport_lost and "Starport" in st.landed
    assert jobs.by_name["Murmansk"].state == "done" and jobs.by_name["Murmansk"].attempt == 2
    assert st.drop_stage == "making"
    d = w.keys.count("d")
    assert norway.order_dropships(norway.NoCancel(w, st), st, 2) == 2
    assert w.keys.count("d") == d + 2 and len(w.queue) == 2


def test_the_starport_with_no_tower_lands_back_and_builds_one(monkeypatch):
    """No tower left at Murmansk: the new Starport, lifted, finds no
    light green box, lands back where it was built, and builds a Control
    Tower (C) when the money allows; it is let go at once by a key (an
    Esc would cancel the tower), and Dropships come after its time."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    io = norway.NoCancel(w, st)
    while "c" not in w.keys and w.t < 150:
        run_jobs(w, jobs, ctx, 1)
    stands, = w.when("stands", "Starport")
    c_at, = [t for k, t in w.key_times if k == "c"]
    assert c_at > stands and w.addon_until is not None
    assert [k for k, t in w.key_times if t > c_at][0].isdigit()     # let go at once
    assert w.landings == [("Starport", norway.footprint_tile(st.at["Starport"], (4, 3)))]
    assert any("no Control Tower to land on at Murmansk" in l for l in w.lines)
    assert st.starport_lost and norway.order_dropships(io, st, 2) == 0  # (none yet)
    run_jobs(w, jobs, ctx, norway.TOWER_BUILD + norway.BUILT_SLACK + 3)
    assert w.port_tower and w.tower_at == w.landings[0][1]
    assert st.to_say[-1] == "Norway: our Starport is rebuilt." and not st.starport_lost
    assert norway.order_dropships(io, st, 2) == 2 and len(w.queue) == 2
    assert st.esc_held == 0


def test_with_the_factory_lost_and_no_row_for_it_the_starport_is_given_up_and_said(monkeypatch):
    """No Factory, and the table has no row that rebuilds one (as before
    the owner's answer of 5 December 2026): the game greys the Starport's
    button (V, S shows neither a footprint nor the error line), twice:
    given up, and said."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, factory=False)
    jobs.answers.situations[:] = [s for s in jobs.answers.situations
                                  if s["name"] != "the Factory lost"]
    run_jobs(w, jobs, ctx, 40)
    assert st.to_say[-1] == "Norway: cannot rebuild our Starport: no Factory."
    assert st.factory_lost and not w.when("placed", "Starport")
    assert w.keys.count("v") == 2 and "f" not in w.keys
    assert jobs.by_name["Starport rebuild"].state == "failed"


def spot_of(w, kind):
    """The middle (tiles) of a building of the World's."""
    return w.buildings[kind]


def test_a_lost_factory_is_rebuilt_and_then_the_starport(monkeypatch):
    """The owner, 5 December 2026: "Should a lost Factory be rebuilt?"
    "Yes." The Starport and the Factory are gone. The Factory floated over
    Shetland on no key, so nothing told of it; the Starport's rebuild finds
    it out: V, S gives neither a footprint nor the game's error line,
    twice. The Starport then waits (it is not given up), the row "the
    Factory lost" starts the Factory's rebuild and tells the allies, an SCV
    builds one beside the SCVs (V, F), and once it stands the Starport is
    placed, built, and lands on Murmansk's tower. No building being built
    is touched and no Esc is held back."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, factory=False, money=1700)
    run_jobs(w, jobs, ctx, 300)
    assert any("the Starport's button is refused: our Factory is gone" in l for l in w.lines)
    said = [l for l in st.to_say if "Factory" in l or "Starport" in l]
    assert said == ["Norway: rebuilding our Starport.", "Norway: rebuilding our Factory.",
                    "Norway: our Factory is rebuilt.", "Norway: our Starport is rebuilt."]
    factory, = w.when("placed", "Factory")
    stands, = w.when("stands", "Factory")
    port, = w.when("placed", "Starport")
    assert factory < stands < port
    fx, fy = spot_of(w, "Factory")
    assert any(abs(fx - x) <= 2 and abs(fy - y) <= 2 for x, y in norway.FACTORY_BY_SCVS)
    assert "Factory" in st.landed and st.at["Factory"] == (fx, fy) and not st.factory_lost
    assert not st.starport_lost and "Starport" in st.landed
    assert w.landings == [("Starport", w.tower_at)] and w.port_tower
    assert w.touched == [] and st.esc_held == 0
    assert jobs.by_name["Factory rebuild"].state == "done"
    assert "the Factory lost" not in jobs.answers.standing     # (over: it stands)


def test_the_factory_waits_for_a_barracks_that_is_being_rebuilt(monkeypatch):
    """A Factory needs a Barracks. The Barracks, the Starport and the
    Factory gone: the Barracks is built first, then the Factory, then the
    Starport, each said."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800,
                                        lost=("Starport", "Barracks"))
    w.have.discard("Factory")
    st.drop_key, st.drop_count, st.drop_stage = "5", 3, "done"
    run_jobs(w, jobs, ctx, 400)
    barracks, = w.when("stands", "Barracks")
    factory, = w.when("placed", "Factory")
    stands, = w.when("stands", "Factory")
    port, = w.when("placed", "Starport")
    assert barracks < factory < stands < port
    assert st.to_say[-1] == "Norway: our Starport is rebuilt."
    assert not any(l.startswith("Norway: cannot rebuild") for l in st.to_say)
    assert w.touched == [] and st.esc_held == 0


def test_a_rebuilt_factory_lost_again_is_rebuilt_where_it_stood_at_the_next_starport(monkeypatch):
    """A Factory rebuilt and lost again, and the new Starport with it: the
    Starport's rebuild finds it out as the first time (its button
    refused), the row comes again, and the Factory is built where the
    last one stood; then the Starport."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, factory=False, money=1700)
    run_jobs(w, jobs, ctx, 300)
    first = spot_of(w, "Factory")
    assert st.to_say[-1] == "Norway: our Starport is rebuilt."
    w.money = 1700
    w.destroy("Factory")
    w.destroy("Starport")
    run_jobs(w, jobs, ctx, 300)
    assert len(w.when("placed", "Factory")) == 2 and spot_of(w, "Factory") == first
    assert len(w.when("placed", "Starport")) == 2
    assert st.to_say[-4:] == ["Norway: rebuilding our Starport.",
                              "Norway: rebuilding our Factory.",
                              "Norway: our Factory is rebuilt.",
                              "Norway: our Starport is rebuilt."]
    assert jobs.by_name["Factory rebuild"].attempt == 2
    assert w.touched == [] and st.esc_held == 0


def test_a_starport_still_refused_with_a_new_factory_buys_no_second_factory(monkeypatch):
    """The Starport's button refused again although a new Factory stands
    (a read that is wrong for another reason, or something else missing):
    the Starport is given up and said; a second Factory is not bought."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, factory=False, money=2800)
    monkeypatch.setitem(w.NEEDS, "Starport", "something the World never has")
    run_jobs(w, jobs, ctx, 300)
    assert len(w.when("placed", "Factory")) == 1 and not w.when("placed", "Starport")
    assert st.to_say[-1] == ("Norway: cannot rebuild our Starport: its button refused "
                             "with a new Factory standing.")
    assert jobs.by_name["Starport rebuild"].state == "failed"


def test_the_factory_is_built_at_the_spot_the_enemy_is_not_at_or_waits(monkeypatch):
    """The board sees the enemy at the first spot by the SCVs: the Factory
    is built at the other. At both: it waits, and that is written once."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, factory=False, money=2800)
    a, b = norway.FACTORY_BY_SCVS
    st.board.enemy = [a] * norway.ENEMY_THERE + [b] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 60)
    assert not w.when("placed", "Factory")
    assert sum("the enemy holds where the Factory is to be built: it waits" in l
               for l in w.lines) == 1
    st.board.enemy = [a] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 150)
    fx, fy = spot_of(w, "Factory")
    assert abs(fx - b[0]) <= 2 and abs(fy - b[1]) <= 2


def test_the_command_center_and_the_barracks_lost_the_command_center_comes_first(monkeypatch):
    """Both lost: the Barracks needs a Command Center, so the Command
    Center is built first (B, C), makes two SCVs, which are boxed below
    it onto key 9; then the Barracks (B, B). Each said to the allies."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800,
                                        lost=("Barracks", "Command Center"))
    run_jobs(w, jobs, ctx, 200)
    cc, = w.when("placed", "Command Center")
    barracks, = w.when("placed", "Barracks")
    cc_stands, = w.when("stands", "Command Center")
    assert cc < cc_stands < barracks
    assert st.to_say[:2] == ["Norway: rebuilding our Barracks.",
                             "Norway: rebuilding our Command Center."]
    assert "Norway: our Command Center is rebuilt." in st.to_say
    assert st.to_say[-1] == "Norway: our Barracks is rebuilt."
    assert sum(u["kind"] == "scv" for u in w.units) == 4
    assert st.scv_count == 4 and len(w.groups["9"]) == 4
    assert w.touched == [] and st.esc_held == 0
    assert jobs.by_name["Command Center landing"].state == "done"


def test_with_nothing_lost_the_play_is_input_for_input_as_before(monkeypatch):
    """Nothing lost: the rebuild jobs never run, nothing is held back, and
    the marines are ordered key for key and click for click as without
    them. (Both plays are today's code: that today's is the play of before
    the step is shown by the pins, and for the marines by the test below.)"""
    def play(rebuild):
        m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800)
        if not rebuild:
            for name in REBUILD_JOBS:
                jobs.jobs.remove(jobs.by_name[name])
        run_jobs(w, jobs, ctx, 90, names=("marines",) + (REBUILD_JOBS if rebuild else ()))
        return w.keys, w.clicks, w.combos, st.rebuild
    keys, clicks, combos, rebuild = play(True)
    assert (keys, clicks, combos) == play(False)[:3]
    assert rebuild == {} and keys.count("m") >= 10


MARINES_PIN = os.path.join(os.path.dirname(__file__), "data", "norway_marines_pin.json")


def marines_play(monkeypatch):
    """Nothing lost: 90 s of the marines' job from the fifth minute, in the
    plain World (the Barracks at 149, 39, 2,800 minerals, the army on key
    1, the SCVs on key 9), through the jobs and their io. Every key,
    click, combo and box, with its time."""
    from eyes import numbers
    eyes_on(monkeypatch)
    m = trial.load_map()
    sx, sy = norway.SCV_WAIT
    fx, fy = norway.HOME_FIELD
    w = World([("scv", sx, sy), ("scv", sx + 0.6, sy)] +
              [("marine", fx + 0.5 * (i % 4), fy + 0.5 * (i // 4)) for i in range(8)])
    w.groups["9"], w.groups["1"] = [0, 1], list(range(2, 10))
    w.money = 2800
    w.buildings["Barracks"] = (149.0, 39.0)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: w.money)
    monkeypatch.setattr(norway, "game_seconds",
                        lambda io, st_, t0: 300.0 + w.t * trial.COUNTDOWN_RATE)
    events = []
    for name in ("key", "click", "combo", "click_with", "drag"):
        def wrap(*a, _real=getattr(w, name), _name=name, **k):
            events.append([round(w.t, 3), _name, repr(tuple(a) + tuple(sorted(k.items())))])
            return _real(*a, **k)
        setattr(w, name, wrap)
    st = norway.State()
    st.scv_count, st.scvs_sent, st.scvs_home = 2, 0.0, True
    st.depots_ordered, st.depots_placed = True, norway.DEPOTS
    st.finland_clear, st.port_gone, st.army_keys = True, True, ["1"]
    st.lifted.update({"Starport": 0.0, "Barracks": 0.0, "Command Center": 0.0})
    st.landed |= {"Starport", "Barracks", "Command Center"}
    st.land_tried |= {"Starport", "Barracks", "Command Center"}
    st.at["Barracks"] = (149.0, 39.0)
    st.repaired = norway.BARRACKS_REPAIR_TRIES
    st.drop_stage, st.mine_stage, st.ship_stage = "done", "done", "done"
    io = norway.NoCancel(w, st) if hasattr(norway, "NoCancel") else w
    jobs = st.jobs = norway.norway_jobs(io, st)
    ctx = types.SimpleNamespace(io=io, watch=None, mapdata=m, st=st, t0=0.0,
                                first="pic", picture="pic", port=norway.russia_starport(m))
    jobs.check(ctx)
    while w.t < 90:
        jobs.check(ctx)
        job = jobs.by_name["marines"]
        if jobs.can_run(job, ctx):
            jobs.give_turn(job, ctx)
            jobs.check(ctx)
        w.sleep(0.5)
    return events


def test_with_nothing_lost_the_marines_play_as_before_the_step(monkeypatch):
    """The review of step 7b.5: the test above plays the new code twice,
    so it cannot show what the step changed for a game with nothing lost;
    the pins (tests/test_norway_pins.py) can, and they hold the opening
    and the loading, but no marine. So the marines' 90 s are pinned too:
    the inputs written down from the code before the step (b8add50, by
    this same play), and the play of today must give them key for key,
    click for click and time for time."""
    want = json.load(open(MARINES_PIN))
    got = marines_play(monkeypatch)
    assert sum(e[1:] == ["key", "('m',)"] for e in got) >= 10
    assert got == want["events"]


def test_the_rebuilds_take_turns_for_the_money_in_the_owner_s_order():
    """One is placed at a time (its start is told by the minerals): the
    Barracks, then the Starport, then the Command Center; the Command
    Center first when the Barracks needs it, or when fewer than two SCVs
    are left. A rebuild waiting for its tax holds the marines and the
    Dropships back for TAX_HOLD game seconds from it, at most."""
    st = norway.State()
    st.scv_count = 2
    for kind in ("Command Center", "Starport"):
        norway.building_lost(st, kind)
    assert norway.next_rebuild(st) == "Starport"
    st.scv_count = 1
    assert norway.next_rebuild(st) == "Command Center"
    st.scv_count = 2
    norway.building_lost(st, "Barracks")
    assert norway.rebuild_needs(st, st.rebuild["Barracks"]) == "wait"
    assert norway.next_rebuild(st) == "Command Center"
    st.rebuild["Command Center"].stage = "walk"
    assert norway.next_rebuild(st) is None and norway.rebuild_holds(st, 0)
    st.rebuild["Command Center"].stage = "done"
    assert norway.next_rebuild(st) == "Barracks"
    r = st.rebuild["Barracks"]
    r.due_at = 480
    assert not norway.rebuild_holds(st, 479)
    assert norway.rebuild_holds(st, 480) and norway.rebuild_holds(st, 480 + norway.TAX_HOLD - 1)
    assert not norway.rebuild_holds(st, 480 + norway.TAX_HOLD)
    assert [norway.next_tax(g) for g in (0, 180, 181, 480, 600)] == [180, 180, 480, 480, 780]
    assert "Starport" not in st.landed and st.starport_lost and st.drop_queued == 0


def enemy_at_murmansk(m, st, more=()):
    """The board sees the enemy where the Starport stood, and at `more`."""
    port = norway.russia_starport(m)
    there = [(port["x"] / norway.T, port["y"] / norway.T)] + list(more)
    st.board.enemy = [p for p in there for _ in range(norway.ENEMY_THERE)]
    return there[0]


def near(a, b, by=2.0):
    return abs(a[0] - b[0]) <= by and abs(a[1] - b[1]) <= by


def test_with_the_enemy_at_murmansk_the_starport_is_built_at_home_with_its_own_tower(monkeypatch):
    """The owner, 5 December 2026: "With the enemy at Murmansk the new
    Starport waits. Should it be built at home with its own tower (500
    more)?" "Yes." The board sees the enemy where the Starport stood: an
    SCV builds the new one by the camp (V, S), west of the Barracks'
    places there. Once it stands it goes on key 7 and is not lifted (it
    does not go for Murmansk's tower); it is let go by a key and builds
    its own Control Tower (C, 500), let go at once again. With the tower
    standing it is ours again, said, and Dropships are ordered from it."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch)
    io = norway.NoCancel(w, st)
    murmansk = enemy_at_murmansk(m, st)
    old_tower = w.tower_at
    run_jobs(w, jobs, ctx, 150)
    placed, = w.when("placed", "Starport")
    stands, = w.when("stands", "Starport")
    spot = w.buildings["Starport"]
    assert near(spot, norway.STARPORT_HOME[0]) and not near(spot, murmansk, 20)
    assert st.at["Starport"] == spot and "Starport" in st.landed
    assert w.landings == [] and w.lift_clicks == [] and "l" not in w.keys   # never lifted
    c_at, = [t for k, t in w.key_times if k == "c"]
    assert c_at > stands
    assert [k for k, t in w.key_times if t > c_at][0].isdigit()     # let go at once
    assert w.port_tower and w.tower_at == norway.footprint_tile(spot, (4, 3)) != old_tower
    assert any("the new one is built at home, and builds its own Control Tower" in l
               for l in w.lines)
    assert st.to_say[-1] == "Norway: our Starport is rebuilt." and not st.starport_lost
    assert norway.order_dropships(io, st, 2) == 2 and len(w.queue) == 2
    assert st.esc_held == 0 and w.touched == []
    # (the places by the camp leave the Barracks' places there free, and
    # the two tiles on the right of each for the tower)
    taken = set()
    for mid in norway.STARPORT_HOME:
        l, t = norway.footprint_tile(mid, (4, 3))
        mine = {(x, y) for x in range(l, l + 6) for y in range(t, t + 3)}
        assert not mine & taken
        taken |= mine
    for x, y in norway.BARRACKS_HOME:
        l, t = norway.footprint_tile((x / norway.T, y / norway.T), (4, 3))
        assert not {(i, j) for i in range(l, l + 4) for j in range(t, t + 3)} & taken


def test_the_starport_waits_only_while_the_enemy_is_at_murmansk_and_at_home(monkeypatch):
    """The enemy at Murmansk and at every place by the camp: nothing is
    placed, said once, looked at again every ENEMY_WAIT seconds. One place
    at home free of him: built there."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch)
    enemy_at_murmansk(m, st, norway.STARPORT_HOME)
    run_jobs(w, jobs, ctx, 30)
    assert not w.when("placed", "Starport") and "v" not in w.keys
    assert sum("the enemy holds where the Starport stood, and the places at home: it waits"
               in l for l in w.lines) == 1
    enemy_at_murmansk(m, st, norway.STARPORT_HOME[:1])
    run_jobs(w, jobs, ctx, norway.ENEMY_WAIT + 12)
    assert w.when("placed", "Starport")
    tile = [o for o in w.orders if o[0] == "build"][-1][2]
    mid = (tile[0] + 2.0, tile[1] + 1.5)
    # (not the first place, where he is; the second is within his reach of it)
    assert any(near(mid, p) for p in norway.STARPORT_HOME[1:])
    assert not norway.enemy_at(st, mid)


def test_a_starport_built_at_home_and_lost_is_built_there_again(monkeypatch):
    """Lost again, a Starport that stood at home is built where it stood
    (the rule for every building), with its own tower, whether or not
    the enemy is still at Murmansk."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch)
    enemy_at_murmansk(m, st)
    run_jobs(w, jobs, ctx, 150)
    home = w.buildings["Starport"]
    assert st.to_say[-1] == "Norway: our Starport is rebuilt."
    st.board.enemy = []
    w.money = 2800
    w.destroy("Starport")
    w.tower_at = None                   # (its tower went with it)
    run_jobs(w, jobs, ctx, 170)
    assert len(w.when("placed", "Starport")) == 2 and w.buildings["Starport"] == home
    assert w.port_tower and w.landings == [] and w.keys.count("c") == 2
    assert st.to_say[-2:] == ["Norway: rebuilding our Starport.",
                              "Norway: our Starport is rebuilt."]


def test_at_the_tax_the_rebuild_is_paid_before_marines(monkeypatch):
    """The Starport lost between taxes: at the tax its price comes first.
    No marine is ordered from the tax until the minerals show the new
    Starport started (the price taken when the SCV gets there tells it,
    so nothing else is bought meanwhile); then the marines go on."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, money=150)
    w.walk = norway.TRAIN_EVERY + 2                 # (a marines' turn falls in it)
    tax = real_at(w, 480)
    run_jobs(w, jobs, ctx, tax + 45)
    placed, = w.when("placed", "Starport")
    started, = w.when("started", "Starport")
    assert tax <= placed < started
    assert not [t for k, t in w.key_times if k == "m" and tax <= t <= started]
    assert [t for k, t in w.key_times if k == "m" and t > started]


def test_a_start_the_minerals_cannot_tell_is_looked_at_never_built_twice(monkeypatch):
    """The minerals unread after the placement: whether it started cannot
    be told from them, so it is not placed again on a guess; it is looked
    at once it would stand, found standing, and that is all."""
    from eyes import numbers
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 3)
    assert w.when("placed", "Barracks")
    st.board.minerals_read = False
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: None)
    run_jobs(w, jobs, ctx, 90)
    assert len(w.when("placed", "Barracks")) == 1 and len(w.when("stands", "Barracks")) == 1
    assert any("the minerals cannot tell whether the Barracks started" in l for l in w.lines)
    assert "Norway: our Barracks is rebuilt." in st.to_say and w.touched == []


def test_the_game_s_error_line_for_money_waits_for_the_next_tax(monkeypatch):
    """The minerals read enough, but the game writes its error line when
    the building is picked (its gas short, or the minerals misread): no
    footprint, so nothing is placed; the menu is shut, and the rebuild
    waits for the next tax, its keys not pressed again until then."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=300, lost=("Barracks",))
    st.board.misread = 900
    run_jobs(w, jobs, ctx, 20)
    assert w.keys.count("b") == 2 and not w.when("placed", "Barracks")
    assert st.rebuild["Barracks"].due_at == 480 and w.mode is None
    assert any("the game says there is no money for the Barracks (900 read)" in l
               for l in w.lines)
    run_jobs(w, jobs, ctx, real_at(w, 480) - w.t - 1)
    assert w.keys.count("b") == 2
    st.board.misread = None
    run_jobs(w, jobs, ctx, 6)
    assert w.when("placed", "Barracks")


def dropships_at_home(w, st, hurt=1):
    """Three Dropships at their rally point on key 5, one of them damaged,
    home; the SCVs beside the repair spot: the Dropships' repair is due."""
    rx, ry = norway.DROP_RALLY
    first = len(w.units)
    for k in range(3):
        w.units.append(dict(kind="dropship", x=rx + 0.5 * k, y=ry, busy=0.0,
                            inside=False, hurt=(k == hurt)))
    w.groups["5"] = list(range(first, first + 3))
    st.drop_key, st.drop_count, st.cycle = "5", 3, "home"
    st.scvs_home, st.repair_at = True, -1e9


def test_the_scvs_are_given_no_repair_order_while_one_of_them_builds(monkeypatch):
    """Step 7b.5 with the Dropships' repair, which "Dropships at home" and
    "Oslo drop" (Norway kept out of Oslo, or filling for it) both give its
    turns: it orders every SCV on key 9, and an SCV given another order on
    its way to a building, or while it builds it, leaves it (the game
    halts the building; the World does too). While a rebuild's SCV is at
    work no SCV is ordered: the damaged Dropship is flown aside and waits.
    Once the new Barracks stands, the SCVs repair it."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    dropships_at_home(w, st)
    io = ctx.io
    repairs = lambda: [o for o in w.orders if o[0] == "repair"]
    end = w.t + 90
    while w.t < end:
        run_jobs(w, jobs, ctx, 0.5)
        norway.repair_dropships(io, st)
        if not w.when("stands", "Barracks"):
            assert not repairs()                            # (none while it is built)
    placed, = w.when("placed", "Barracks")
    stands, = w.when("stands", "Barracks")
    assert w.halted == [] and w.dropped == []
    assert "Norway: our Barracks is rebuilt." in st.to_say
    assert st.repair_ship == 1                              # flown aside meanwhile
    assert repairs() and set(repairs()[0][1]) == {0, 1}     # then repaired
    assert sum("given no repair order while one of them builds" in l
               for l in w.lines) == 1
    assert any("the SCVs may repair again" in l for l in w.lines)
    # (and the one-time walk to the repair spot waits as well)
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    dropships_at_home(w, st)
    run_jobs(w, jobs, ctx, 3)
    assert st.rebuild["Barracks"].stage == "walk"
    st.scvs_home = False
    norway.repair_dropships(ctx.io, st)
    assert not [o for o in w.orders if o[0] == "move"] and not st.scvs_home
    run_jobs(w, jobs, ctx, 70)
    assert w.halted == [] and w.dropped == [] and w.when("stands", "Barracks")


def test_the_scv_is_read_only_once_the_screen_shows_it(monkeypatch):
    """The screen shows a new selection a third of a second late, and
    another job selects the marines just before each of the rebuild's
    turns: the SCVs' key is read once the panel shows the SCVs, never
    after a fixed short wait, and not when it first changes (the marines,
    not shown yet when the look before the key was taken). Read early,
    the marines' pictures were counted: no SCV, and twice running the
    rebuild was given up. The Barracks is built."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.lag, w.lag_buildings = 0.3, True
    run_jobs(w, jobs, ctx, 0.5, names=())                   # (the table acts)
    end = w.t + 80
    while w.t < end:
        w.key("1")                                          # (another job's selection)
        run_jobs(w, jobs, ctx, 1)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    assert not any("cannot rebuild" in s for s in st.to_say)
    assert len(w.when("placed", "Barracks")) == 1 and st.scv_count == 2
    assert w.touched == [] and st.esc_held == 0


def test_the_new_starport_s_key_is_read_only_once_the_screen_shows_it(monkeypatch):
    """The screen answers a third of a second late, buildings as well as
    units, and another job selects a building (the Command Center on key
    8) just before each of the rebuild's turns. The new Starport's key is
    read only once the panel has changed from our units' (port_on_key), so its
    bottom-right button is never clicked while it is down (Lift Off) or
    being built (Cancel); it is not taken for lost, nor built twice; it
    lands once, on the tower, and Dropships follow."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch)
    w.lag, w.lag_buildings = 0.3, True
    w.building_keys["8"] = "Command Center"
    run_jobs(w, jobs, ctx, 0.5, names=())                   # (the table acts)
    end = w.t + 170
    while w.t < end and "Norway: our Starport is rebuilt." not in st.to_say:
        w.key("8")                                          # (another job's selection,
        run_jobs(w, jobs, ctx, 1)                           # just before)
    assert "Norway: our Starport is rebuilt." in st.to_say
    assert len(w.when("placed", "Starport")) == 1
    assert w.landings == [("Starport", w.tower_at)] and w.port_tower
    assert w.lift_clicks == [] and w.touched == [] and st.esc_held == 0
    assert not any("lost again" in l for l in w.lines)


def test_a_tower_slower_than_reckoned_is_waited_for_and_never_cancelled(monkeypatch):
    """No tower at Murmansk: the new Starport lands back and builds one.
    The tower takes longer than reckoned: when the Starport's key is read
    after the tower's time it shows only Cancel; it is let go at once by
    our units' key (Esc would cancel the tower; the World fails on it),
    and read again later, until its own buttons show. Only then is it
    rebuilt, and Dropships ordered. And a tower order the minerals could
    not tell (read as unchanged): the next order finds only Cancel, so
    the tower is being built, and C is not given again."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    w.tower_build = norway.TOWER_BUILD + 25
    run_jobs(w, jobs, ctx, 190)
    assert any("Control Tower is still being built (1 of" in l for l in w.lines)
    assert w.port_tower and "Norway: our Starport is rebuilt." in st.to_say
    rebuilt = [t for t, l in enumerate(w.lines) if "our Starport is rebuilt" in l][0]
    stands = [t for t, l in enumerate(w.lines) if "Control Tower stands" in l][0]
    assert stands < rebuilt
    assert w.keys.count("c") == 1 and st.esc_held == 0
    # the order the minerals could not tell (no marines: the money stays)
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    while "c" not in w.keys and w.t < 150:
        st.board.misread = w.money                          # (as it is before C)
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)
    run_jobs(w, jobs, ctx, norway.START_SLACK + 4, names=REBUILD_JOBS)
    assert any("Control Tower did not start" in l for l in w.lines)
    st.board.misread = None
    run_jobs(w, jobs, ctx, 3, names=REBUILD_JOBS)
    assert any("its Control Tower is being built already" in l for l in w.lines)
    run_jobs(w, jobs, ctx, norway.TOWER_BUILD + norway.BUILT_SLACK + 5, names=REBUILD_JOBS)
    assert w.keys.count("c") == 1 and w.port_tower
    assert "Norway: our Starport is rebuilt." in st.to_say and st.esc_held == 0


def test_a_new_starport_lost_before_it_lands_is_built_again(monkeypatch):
    """The new Starport destroyed in the air over Murmansk: its key holds
    nothing (an empty key leaves our units shown), three reads running;
    it is lost again, and built again where it stood (a try)."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch)
    w.tower_at = None                                       # (it waits in the air)
    run_jobs(w, jobs, ctx, 1, names=())                     # (the table acts)
    while st.rebuild["Starport"].stage not in ("tower", "back") and w.t < 150:
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)       # (no marines: the money stays)
    w.destroy("Starport")
    run_jobs(w, jobs, ctx, 12, names=REBUILD_JOBS)
    assert any("it is lost again (try 1 of 3)" in l for l in w.lines)
    run_jobs(w, jobs, ctx, 30, names=REBUILD_JOBS)          # (after the tax at 480)
    assert len(w.when("placed", "Starport")) == 2 and st.esc_held == 0


def test_a_barracks_given_up_for_want_of_a_command_center_is_tried_again_once_one_stands(
        monkeypatch):
    """The Command Center destroyed before the board has seen it: the
    Barracks' button is grey, twice, so the Barracks is given up (no
    Command Center), and said. Once the board sees the Command Center
    gone, it is rebuilt, and the Barracks is tried again and built."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.destroy("Command Center")
    st.landed.discard("Command Center")                     # (the board has not seen it)
    run_jobs(w, jobs, ctx, 20)
    assert st.to_say == ["Norway: rebuilding our Barracks.",
                         "Norway: cannot rebuild our Barracks: no Command Center."]
    st.landed.add("Command Center")                         # (now it has)
    run_jobs(w, jobs, ctx, 200)
    assert st.to_say[2:] == ["Norway: rebuilding our Command Center.",
                             "Norway: our Command Center is rebuilt.",
                             "Norway: rebuilding our Barracks.",
                             "Norway: our Barracks is rebuilt."]
    assert jobs.by_name["Barracks rebuild"].state == "done"
    assert "Barracks" in w.buildings and w.touched == [] and st.esc_held == 0


def test_an_error_line_shown_before_the_key_is_not_taken_for_the_money(monkeypatch):
    """The game's error line stays a few seconds (another job's click may
    have drawn it): seen before the building's key, a missing footprint
    cannot be told apart, so it is tried again a moment later, not taken
    for no money (which waits for the next tax, minutes away)."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.have.discard("Command Center")                        # (its button grey)
    w.error_at = w.t + 0.5                                  # (from something else)
    run_jobs(w, jobs, ctx, 20)
    assert sum("the game's error line was there before the key" in l for l in w.lines) == 1
    assert not any("there is no money" in l for l in w.lines)
    assert st.to_say[-1] == "Norway: cannot rebuild our Barracks: no Command Center."


def test_a_look_at_the_new_building_answered_late_is_let_go_all_the_same(monkeypatch):
    """The game answers the click on the new building later than the reads
    wait (2 s, for that look only): the read sees nothing new, but the
    building, still being built, may be selected all the same. It is let
    go by a key before anything else is pressed (an Esc would cancel it:
    the World fails on one), and looked at again later, until it stands."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.BUILD = dict(w.BUILD, Barracks=70.0)
    w.lag, w.lag_buildings = 0.3, True
    run_jobs(w, jobs, ctx, 1, names=())
    r = st.rebuild["Barracks"]
    while not (r.stage == "building" and w.t >= r.next) and w.t < 150:
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
    real = w.click

    def click(x, y, button="left"):
        real(x, y, button)
        if w.touched:
            w.lag = 2.0                                     # (the game slower than that)
    w.click = click
    run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
    assert r.misses == 1 and len(w.touched) == 1            # clicked, seen as nothing
    assert any("showed nothing new: let go by a key all the same" in l for l in w.lines)
    w.click, w.lag = real, 0.3
    run_jobs(w, jobs, ctx, 90, names=REBUILD_JOBS)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    for kind, t in w.touched:                               # let go by a number key
        assert [k for k, kt in w.key_times if kt > t][0].isdigit()


def test_another_job_s_scv_picked_alone_before_a_turn_is_not_taken_for_a_key_s(monkeypatch):
    """The screen answers a third of a second late, and another job picks
    one SCV alone (as the Barracks' repair and the depots do) just before
    each of the rebuild's turns. A look taken before the turn's first key
    would show the selection before that job's; the first change after
    the key would be that job's SCV, taken for the key's. So each turn
    that acts first gives the game time to show what is selected
    (catch_up): the new Starport's key is never read as in the air while
    it is down or building its tower, and its bottom-right button (Lift
    Off; Cancel) is never clicked then. No tower at Murmansk: it is built
    once, lands back, builds one tower, and is rebuilt."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    w.lag, w.lag_buildings = 0.3, True
    end = w.t + 240
    while w.t < end and "Norway: our Starport is rebuilt." not in st.to_say:
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)
        w.key("9")                                          # (another job's SCV alone)
        norway.frame_click(w, 0, 2)
        w.sleep(0.1)
    assert "Norway: our Starport is rebuilt." in st.to_say
    assert len(w.when("placed", "Starport")) == 1 and w.keys.count("c") == 1
    assert w.lift_clicks == [] and len(w.landings) == 1 and w.port_tower
    assert st.esc_held == 0


# ------------------------- the review of step 7b.5 (5 December 2026)
def panels_seen_as_men(monkeypatch):
    """The eyes as they are on a building of ours: men_seen also finds two
    "men" on its orange panels (its own note: two on the Barracks', trial
    68), here on one being built."""
    plain = live.men_seen

    def seen(s, away=(), clear=(66, 56)):
        out = list(plain(s, away, clear))
        for tile, _ in s.world.unfinished.values():
            for dx, dy in ((1.0, 0.8), (3.0, 0.8)):
                x, y = int((tile[0] + dx - s.view[0]) * 72), int((tile[1] + dy - s.view[1]) * 72)
                if 0 < x < 1920 and 40 < y < 760:
                    out.append((x, y))
        return out
    monkeypatch.setattr(live, "men_seen", seen)


class BuildingsToo(Minimap):
    """The minimap's watcher: our men, and a building that was not there
    at the start (it shows as a unit of ours)."""
    def units(self, picture):
        out = set(super().units(picture))
        for tile, _ in self.w.unfinished.values():
            out |= {live.to_drawn((tile[0] + i + 0.5) * 32, (tile[1] + j + 0.5) * 32)
                    for i in range(4) for j in range(3)}
        return out


def barracks_being_built(monkeypatch, by_the_camp=False):
    """The Barracks lost, and a new one being built (its SCV there, its
    job leaving it alone until its build time is past)."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    if by_the_camp:
        st.board.enemy = [(149.0, 39.0)] * norway.ENEMY_THERE
    while st.rebuild.get("Barracks") is None or st.rebuild["Barracks"].stage != "building":
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        assert w.t < 60
    assert "Barracks" in w.unfinished
    return m, w, st, jobs, ctx


def test_another_job_s_box_or_click_on_a_building_being_built_never_ends_in_esc(monkeypatch):
    """The review of step 7b.5: in the game a box with no unit in it
    selects a building, one being built too, and so does a click that
    misses its unit; the jobs that box and click (the men's call, the
    camp, the army's keys, the loading) press Esc after, and Esc is that
    building's Cancel. While a rebuild's building is being built, the
    jobs' io holds back every Esc that finds only Cancel on the card
    which no key of ours brought up (the World fails on an Esc with the
    building selected), and the rebuild's next turn lets it go by a key
    of ours, at once, without clicking it. A mode of ours (A with the
    army selected) is still left by Esc. The Barracks is finished."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    look_at = r.next                                        # (its own look: much later)
    for hand in ("box", "click"):
        held = st.esc_held
        view = norway.look(io, *r.spot)
        x, y = norway.on_view(r.spot[0], r.spot[1], view)
        if hand == "box":
            norway.boxed(io, (x - 100, y - 80, x + 100, y + 80))
        else:
            io.click(x, y)
        assert w.building == "Barracks" and not w.sel       # (selected, as in the game)
        norway.clear_modes(io)                              # (the job's Esc, Esc)
        assert st.esc_held == held + 2 and st.unfinished_selected
        assert jobs.can_run(jobs.by_name["Barracks rebuild"], ctx)
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)     # (let go by a key)
        assert w.sel and w.building is None and not st.unfinished_selected
        assert r.stage == "building" and r.next == look_at  # (not looked at early)
    assert [k for k, _ in w.boxed_buildings] == ["Barracks"] and len(w.touched) == 1
    assert any("Esc held back: a building under construction" in l for l in w.lines)
    # a mode of ours is left by Esc as before
    io.key("1")
    w.sleep(0.5)
    io.key("a")
    assert w.mode == "attack"
    escs = w.keys.count("esc")
    norway.clear_modes(io)
    assert w.mode is None and w.keys.count("esc") == escs + 2
    # and one refused while placing (the mode stays up after the click)
    w.unfinished["Factory"] = ((120, 60), w.t + 30)
    io.key("9")
    w.sleep(0.5)
    norway.frame_click(io, 1, 2)
    io.key("b")
    io.key("c")
    assert w.mode == "placing"
    fx, fy = w.unfinished["Barracks"][0]
    io.click(*norway.on_view(fx + 1.5, fy + 1.5, w.view))   # (on the Barracks: refused)
    assert w.mode == "placing" and w.refused == 1
    norway.clear_modes(io)
    assert w.mode is None
    run_jobs(w, jobs, ctx, 60, names=REBUILD_JOBS)
    assert "Norway: our Barracks is rebuilt." in st.to_say and w.halted == []


def test_a_building_being_built_is_not_boxed_as_men(monkeypatch):
    """The review of step 7b.5: the Barracks rebuilt by the camp (the
    enemy where it stood) shows on the minimap as a body of ours standing
    still, and its orange panels read as two men. The men's call, the
    camp's clearing and the army's keys box what they see: nothing seen
    on a rebuild's building is taken for men, so no box is drawn round it
    alone (it would select the building), and the call does not look
    there at all. Nothing is held back, and it is finished."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch, by_the_camp=True)
    panels_seen_as_men(monkeypatch)
    watch = st.watch = BuildingsToo(w)
    spot = st.rebuild["Barracks"].spot
    view = norway.look(ctx.io, *spot)
    assert len(live.men_seen(w.shot("x"), ())) == 2         # (the eyes do see them)
    assert norway.our_men(st, w.shot("x"), view) == []
    assert not [p for p in norway.men_places(watch, "pic", st, "pic")
                if abs(p[0] - spot[0]) < 6 and abs(p[1] - spot[1]) < 6]
    boxes = len(w.boxes)
    norway.call_men(ctx.io, st, watch, "pic")
    norway.clear_camp(ctx.io, st)
    norway.gather_army(ctx.io, st, [norway.CAMP, norway.KIRUNA],
                       norway.retake_way(None, m, "pic"))
    assert w.boxed_buildings == [] and len(w.boxes) == boxes
    assert st.esc_held == 0 and not st.unfinished_selected
    run_jobs(w, jobs, ctx, 60, names=REBUILD_JOBS)
    assert "Norway: our Barracks is rebuilt." in st.to_say


def test_a_late_read_of_the_scvs_key_does_not_empty_it_or_give_the_rebuild_up(monkeypatch):
    """The review of step 7b.5: for a few seconds the game answers a
    second late (later than the reads wait), with another job's selection
    on the screen before each turn. The SCVs' key then shows no SCV, as
    an empty key would. One such read is not taken for an empty key:
    the count of SCVs stays, the rebuild tries again a few seconds later
    (NO_SCV_READS reads, NO_SCV_AGAIN apart, before it is given up), the
    Barracks is built, and the Dropships are repaired after (the repair
    needs the count)."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    dropships_at_home(w, st)
    w.lag, w.lag_buildings = 0.3, True
    run_jobs(w, jobs, ctx, 0.5, names=())                   # (the table acts)
    slow_until, end = w.t + 8.0, w.t + 110
    w.lag = 1.0
    while w.t < end:
        if w.t >= slow_until:
            w.lag = 0.3
        w.key("1")                                          # (another job's selection)
        run_jobs(w, jobs, ctx, 1)
        if w.when("stands", "Barracks"):
            norway.repair_dropships(ctx.io, st)
        assert st.scv_count == 2
    assert any("showed no SCV (1 of 4 reads, 3 s apart)" in l for l in w.lines)
    assert not any("cannot rebuild" in s for s in st.to_say)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    assert len(w.when("placed", "Barracks")) == 1
    assert [o for o in w.orders if o[0] == "repair"]


def test_the_minerals_before_a_building_are_read_off_the_screen_not_the_board(monkeypatch):
    """The review of step 7b.5: the board's minerals are the middle of its
    last three readings, up to three seconds behind the screen. 600 were
    spent a moment before the Barracks is placed (the board still says
    1,600; the screen 1,000): the minerals before it are the screen's, so
    that spend is not taken for its price: it has started only when its
    own 500 go, as the SCV gets there, and the money is held until then.
    And a tax paid a moment before (the board still says 150): it is
    placed at once, not five minutes later at the next tax."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=1000, lost=("Barracks",))
    st.board.stale = 1600
    run_jobs(w, jobs, ctx, 3, names=REBUILD_JOBS)
    placed, = w.when("placed", "Barracks")
    st.board.stale = None                                   # (the board has caught up)
    r = st.rebuild["Barracks"]
    while not w.when("started", "Barracks"):
        assert r.stage == "walk" and norway.rebuild_holds(st, w.game())
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
    run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)
    assert any("a Barracks placed by 149, 38 (1000 minerals" in l for l in w.lines)
    assert any("the Barracks started (1000 -> 500 minerals)" in l for l in w.lines)
    # a tax just paid, not yet in the board's minerals
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    st.board.stale = 150
    run_jobs(w, jobs, ctx, 3, names=REBUILD_JOBS)
    assert w.when("placed", "Barracks") and st.rebuild["Barracks"].due_at is None
    # and a price taken a moment before the walk's time is up is not missed
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 3, names=REBUILD_JOBS)
    r = st.rebuild["Barracks"]
    st.board.stale = 2800                                   # (the board behind)
    w.walk = r.walk_until - w.when("placed", "Barracks")[0] - 1.0
    w.pending[0] = w.pending[0][:2] + (r.walk_until - 1.0,) + w.pending[0][3:]
    run_jobs(w, jobs, ctx, r.walk_until - w.t + 1.5, names=REBUILD_JOBS)
    assert r.stage == "building" and r.started_at is not None
    assert len(w.when("placed", "Barracks")) == 1 and not any("did not start" in l
                                                              for l in w.lines)


def slow_look(w, st, kind, lag):
    """The World answering the click on a rebuild's new building `lag`
    seconds late (for the rest of that turn: the caller sets w.lag back),
    while w.slow."""
    real = w.click

    def click(x, y, button="left"):
        real(x, y, button)
        r = st.rebuild.get(kind)
        if r is not None and r.stage == "building" and w.building == kind and w.slow:
            w.lag = lag
    w.click, w.slow, w.lag_buildings = click, True, True


def test_a_look_at_the_new_barracks_answered_later_than_a_selection_still_finds_it(monkeypatch):
    """The review of step 7b.5: the game answers the click on the new
    Barracks 0.6 s late, later than a new selection is waited for
    (0.45 s), every time. That click is waited for as long as Move after
    L is (BUILT_SEEN: the game answered 0.55 s late in play): the Barracks
    is found standing at the first look, not taken for missing after
    three, placed again on top of itself and given up while it stands.
    Marines are ordered there again."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    slow_look(w, st, "Barracks", 0.6)
    end = w.t + 90
    while w.t < end:
        for names in (REBUILD_JOBS, ("marines",)):
            run_jobs(w, jobs, ctx, 0.25, names=names)
            w.lag = 0.3                                     # (the rest as ever)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    assert not any("showed nothing new" in l for l in w.lines)
    assert len(w.when("placed", "Barracks")) == 1 and w.touched == []
    assert jobs.by_name["marines"].state in ("waiting", "running")
    assert [t for k, t in w.key_times if k == "m"]


def test_silent_looks_at_a_building_the_minimap_shows_never_place_it_again(monkeypatch):
    """The review of step 7b.5: no click on the new Barracks shows it
    (each falls on nothing the game selects). Silent looks alone do not
    say that nothing is there: the board sees a building's worth of our
    colour on the spot, so it is not placed again on top of itself (every
    footprint there would be red, and the tries run out with it
    standing): it is looked at again later, and found once a click takes.
    With none of our colour there (the minimap cannot tell), or with the
    view's rectangle over the spot, it is a try, as before."""
    def silent_looks(hidden=False, view_over=False):
        m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
        st.board.hidden, st.board.view_over = hidden, view_over
        run_jobs(w, jobs, ctx, 0.5, names=())               # (the table acts)
        r = st.rebuild["Barracks"]
        while r.stage != "building":
            run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        real, w.silent = w.click, True

        def click(x, y, button="left"):
            tx, ty = w._tile(x, y)
            if not (w.silent and button == "left" and y <= 760 and
                    abs(tx - r.spot[0]) <= 2 and abs(ty - r.spot[1]) <= 1.5):
                real(x, y, button)
        w.click = click
        while not any("no click on the new" in l or "no Barracks where" in l
                      for l in w.lines):
            run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
            assert w.t < 120
        w.silent = False
        return w, st, jobs, ctx, r
    w, st, jobs, ctx, r = silent_looks()
    assert st.board.count_near("own", (r.spot[0] * 32, r.spot[1] * 32),
                               norway.GONE_REACH) >= norway.BUILDING_PIXELS
    assert sum("showed nothing new" in l for l in w.lines) == 3
    assert any("the minimap shows a building of ours there (1 of 6 looks)" in l
               for l in w.lines)
    assert r.stage == "building" and r.tries == 0
    run_jobs(w, jobs, ctx, norway.BUILT_AGAIN + 3, names=REBUILD_JOBS)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    assert len(w.when("placed", "Barracks")) == 1
    for how in (dict(hidden=True), dict(view_over=True)):
        w, st, jobs, ctx, r = silent_looks(**how)
        assert any("no Barracks where it was built (try 1 of 3)" in l for l in w.lines)
        assert r.stage == "money" and r.tries == 1


def test_men_on_the_spot_are_not_taken_for_the_new_building(monkeypatch):
    """The third review: the new Barracks is gone before it stands, and
    men of ours stand where it was. A few of them (three and more gave
    the six minimap pixels a building was known by) are not a building's
    worth of our colour (BUILDING_PIXELS: twelve of the twenty-five
    looked at; a building fills about fifteen). And a body of men large
    enough to give as many is known by the clicks: one that takes a unit
    shows that men stand there, and the colour is then not counted.
    Either way it is a try, not six looks at nothing and "not seen"."""
    for men, on_the_clicks in ((8, False), (20, True)):
        m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
        run_jobs(w, jobs, ctx, 0.5, names=())               # (the table acts)
        r = st.rebuild["Barracks"]
        while r.stage != "building":
            run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        del w.unfinished["Barracks"]                        # (destroyed half built)
        if on_the_clicks:
            at = [(r.spot[0] - 2.0 + 0.9 * (i % 5), r.spot[1] - 1.6 + 0.9 * (i // 5))
                  for i in range(men - 3)]
            at += [(r.spot[0] + dx, r.spot[1] + dy) for dx, dy in norway.BUILT_CLICKS]
        else:                                               # (beside the points clicked)
            at = [(r.spot[0] - 1.9 + 0.9 * (i % 5), r.spot[1] + (1.3, -1.6)[i // 5])
                  for i in range(men)]
        for x, y in at:
            w.units.append(dict(kind="marine", x=x, y=y, busy=0.0, inside=False))
        seen = st.board.count_near("own", (r.spot[0] * 32, r.spot[1] * 32),
                                   norway.GONE_REACH)
        if on_the_clicks:
            assert seen >= norway.BUILDING_PIXELS           # (as many as a building)
        else:
            assert 6 <= seen < norway.BUILDING_PIXELS             # (the old six)
        while not any("no click on the new" in l or "no Barracks where" in l
                      for l in w.lines):
            run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
            assert w.t < 120
        assert any("no Barracks where it was built (try 1 of 3)" in l for l in w.lines)
        assert not any("the minimap shows a building of ours" in l for l in w.lines)
        assert r.stage == "money" and r.tries == 1 and st.esc_held == 0


READS = ("the menu", "the footprint", "the placing", "Move after L", "Land", "the landing")


def read_site(label, test, whole, longest):
    """Which of the rebuild's polled reads of the card a call of
    card_until is."""
    if label == "rebuilt-lift":
        return "Move after L"
    if label in ("rebuilt-land", "rebuilt-back"):
        return "Land" if longest == norway.SETTLE_MOST else "the landing"
    if whole:
        return "the footprint"
    return "the placing" if longest == norway.PLACED_SEEN else "the menu"


@pytest.mark.parametrize("early", [None] + sorted(READS))
def test_the_simulated_game_shows_menus_footprints_land_and_lift_late(monkeypatch, early):
    """The review of step 7b.5: the rebuild's reads of a menu, a
    footprint, the placing taken, Move after L and Land are polled until
    the screen shows them (card_until), never taken after a fixed short
    wait (the owner's rule). The simulated game now shows all of these a
    third of a second late (lag_buildings), so each of those reads, made
    once after a fixed 0.1 s in place of the polled one, goes wrong where
    the polled one goes right: the Starport rebuilt with no tower at
    Murmansk (V, S, a click; L; Land and nothing to take; Land back where
    it was built; a tower) comes out as it should only with every read
    polled."""
    real, sites = norway.card_until, set()

    def card_until(io, test, label="card", whole=False, longest=norway.SETTLE_MOST):
        site = read_site(label, test, whole, longest)
        sites.add(site)
        if site == early:
            io.sleep(0.1)
            return io.shot(label, keep=False) if whole else io.card()
        return real(io, test, label, whole, longest)
    monkeypatch.setattr(norway, "card_until", card_until)
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    w.lag, w.lag_buildings = 0.3, True
    end = w.t + 200
    while w.t < end and "Norway: our Starport is rebuilt." not in st.to_say:
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)
    clean = "Norway: our Starport is rebuilt." in st.to_say and \
        len(w.when("placed", "Starport")) == 1 and len(w.landings) == 1 and \
        w.refused == 0 and st.rebuild["Starport"].tries == 0 and \
        not any(sign in l for l in w.lines for sign in (
            "no build menu", "cannot be picked", "Move not seen", "cannot land",
            "tried again", "no free ground", "there is no money"))
    if early is None:
        assert sites == set(READS)      # (every one of them is made in this game)
    assert clean == (early is None), [l for l in w.lines if "rebuild" in l]


def test_no_dropship_is_ordered_while_a_rebuild_has_the_money(monkeypatch):
    """The review of step 7b.5: a Dropship costs its price when it is
    ordered (the simulated game takes it now). While a rebuild's SCV
    walks, and from the tax a rebuild waits for, the Dropships' looks
    order none: the building's start is told by the minerals, and five
    Dropships' price would be read as its own, or leave too little for
    it. Once it has started, they are ordered again."""
    def play(money, stage, game, since=0.0):
        m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=money, game=game,
                                            lost=("Barracks",))
        dropships_at_home(w, st, hurt=None)
        st.cycle, st.drop_looks = None, 0
        st.drop_next, st.army_called_home = w.t + 4, True
        while not w.when("started", "Barracks") or w.t < w.when("started", "Barracks")[0] + 40:
            if st.drop_stage == "done" and w.game() >= since:
                st.drop_stage = stage           # (the Dropships' turn from then)
            norway.dropships_step(ctx.io, m, st, 0.0)
            run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
            assert w.t < 200
        placed, = w.when("placed", "Barracks")
        started, = w.when("started", "Barracks")
        return w, st, [t for k, t in w.key_times if k == "d"], placed, started
    # at once (the money is there): a look at the Dropships falls in the walk
    w, st, ds, placed, started = play(2800, "making", 300.0)
    assert placed < 4 < started and ds and min(ds) > started
    assert any("the Barracks started (2800 -> 2300 minerals)" in l for l in w.lines)
    # from the tax: the first Dropships would be ordered the moment it is paid
    w, st, ds, placed, started = play(150, "wait", 470.0, since=480.0)
    assert placed >= real_at(w, 480) and ds and min(ds) > started
    assert any("the Barracks started (2800 -> 2300 minerals)" in l for l in w.lines)


def test_the_new_scvs_are_found_by_sight_wherever_they_come_out(monkeypatch):
    """The review of step 7b.5: the game puts a Command Center's SCVs out
    on whichever side is free, one after the other. Here the ground below
    it is taken and they come out to its right. They are looked for on
    the game screen round the new Command Center, and a box is drawn only
    round those seen: never at a remembered place below it (a box with no
    unit in it selects the building itself). Both go on key 9, and the
    count is the key's."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Command Center",))
    w.scv_exit = (3.0, -0.5)
    run_jobs(w, jobs, ctx, 90, names=REBUILD_JOBS)
    assert "Norway: our Command Center is rebuilt." in st.to_say
    assert w.boxed_buildings == [] and all(n for _, n in w.boxes)
    assert sorted(w.groups["9"]) == [0, 1, 10, 11] and st.scv_count == 4
    assert any("2 SCVs by the new Command Center, on key 9" in l for l in w.lines)
    # none seen (they were not made: no money): no box is drawn at all
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=700, lost=("Command Center",))
    run_jobs(w, jobs, ctx, 110, names=REBUILD_JOBS)
    assert "Norway: our Command Center is rebuilt." in st.to_say
    assert w.boxes == [] and st.scv_count == 2
    assert sum("no SCV seen by the new Command Center" in l for l in w.lines) == 2
    # built beside the old SCVs (the enemy where it stood): they are seen and
    # boxed with the new ones, and are on the key already: the count is the
    # key's, four, not two and four more
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Command Center",))
    st.board.enemy = [st.at["Command Center"]] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 100, names=REBUILD_JOBS)
    assert "Norway: our Command Center is rebuilt." in st.to_say
    assert [n for _, n in w.boxes] == [4] and w.boxed_buildings == []
    assert sorted(w.groups["9"]) == [0, 1, 10, 11] and st.scv_count == 4


def test_a_command_center_lost_a_second_time_is_rebuilt_again(monkeypatch):
    """The review of step 7b.5: the Command Center's row is armed again
    when the new one stands (its landing's job is given another go, and a
    once-row is keyed by that go), as the Barracks' and the Starport's
    are: a second loss is noticed, said and rebuilt."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Command Center",))
    run_jobs(w, jobs, ctx, 90, names=REBUILD_JOBS)
    assert "Norway: our Command Center is rebuilt." in st.to_say
    assert jobs.by_name["Command Center landing"].attempt == 2
    w.money = 1500
    w.destroy("Command Center")
    run_jobs(w, jobs, ctx, 170, names=REBUILD_JOBS)         # (after the tax at 480)
    assert st.to_say.count("Norway: rebuilding our Command Center.") == 2
    assert st.to_say.count("Norway: our Command Center is rebuilt.") == 2
    assert len(w.when("stands", "Command Center")) == 2 and "Command Center" in st.landed


def test_esc_is_held_back_while_the_new_command_center_makes_its_scvs(monkeypatch):
    """The review of step 7b.5: the simulated Command Center makes its
    SCVs one after another, and an Esc with it selected meanwhile cancels
    the last (the World fails on it). After S, S it is let go by a key of
    ours (the Barracks' rebuild, whose turn comes at once, starts with
    Esc, Esc). With no key of ours showing units (and, since trial 72,
    none of ours seen to box) it stays selected: every Esc is then held
    back while its buttons show and the SCVs are in the making, and both
    come out."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800,
                                        lost=("Barracks", "Command Center"))
    run_jobs(w, jobs, ctx, 1, names=())
    r = st.rebuild["Command Center"]
    while not (r.stage == "building" and w.t >= r.next - 1):
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        assert w.t < 150
    saved, held, real = dict(w.groups), st.esc_held, w.key
    w.SCV_TIME = 3.5                    # (2.5 before trial 72's change: the let-go
                                        # that finds nothing now takes 2.1 s, not
                                        # 1.7 s, and the first SCV would be out)

    def key(name):
        real(name)
        if name == "s" and w.building == "Command Center":
            w.groups = {}                                   # (no key holds units now,
            none_to_box(w)                                  # and none is to be seen)
    w.key = key
    while r.stage == "building":
        run_jobs(w, jobs, ctx, 0.5, names=("Command Center rebuild",))
    w.key = real
    assert r.stage == "scvs" and len(w.scv_queue) == 2
    assert w.building == "Command Center" and st.making_until > w.t
    norway.clear_modes(ctx.io)                              # (it would fail on an Esc)
    assert st.esc_held == held + 2 and len(w.scv_queue) == 2
    assert any("Esc held back: a building making units" in l for l in w.lines)
    w.groups = saved
    run_jobs(w, jobs, ctx, 100, names=REBUILD_JOBS)
    assert sum(u["kind"] == "scv" for u in w.units) == 4 and st.scv_count == 4
    assert st.to_say[-1] == "Norway: our Barracks is rebuilt."


def test_money_come_in_during_the_walk_cannot_tell_and_nothing_is_placed_twice(monkeypatch):
    """The review of step 7b.5: the SCV's walk is longer than reckoned,
    and money comes in before it gets there: at the end of the reckoned
    walk the minerals are more than at the placement. That cannot tell
    whether it started (a price may be hidden in it), so it is not taken
    as not started: its SCV is not freed and nothing is placed again; it
    is looked at once it would stand, found being built, and later
    standing."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 3, names=REBUILD_JOBS)
    r = st.rebuild["Barracks"]
    placed, = w.when("placed", "Barracks")
    late = r.walk_until + 12.0                              # (the SCV gets there then)
    w.pending[0] = w.pending[0][:2] + (late,) + w.pending[0][3:]
    w.units[w.pending[0][3]]["busy"] = late + w.BUILD["Barracks"]
    w.taxes = [(w.game0 + (r.walk_until - 2.0) * trial.COUNTDOWN_RATE, 2650)]
    run_jobs(w, jobs, ctx, 130, names=REBUILD_JOBS)
    assert any("the minerals cannot tell whether the Barracks started (2800 -> 5450)" in l
               for l in w.lines)
    assert w.when("placed", "Barracks") == [placed] and w.when("started", "Barracks") == [late]
    assert w.dropped == [] and w.halted == []
    assert any("still being built (look 1)" in l for l in w.lines)
    assert "Norway: our Barracks is rebuilt." in st.to_say


def test_a_tax_about_to_fall_is_waited_for_before_a_building_is_placed(monkeypatch):
    """The review of step 7b.5: the money is there, but a tax would fall
    while the SCV walks (it would hide the price taken, which tells the
    start): nothing is placed until the tax has been paid; then it is,
    and its start is told from the minerals after the tax."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, game=470.0,
                                        lost=("Barracks",))
    tax = real_at(w, 480)
    run_jobs(w, jobs, ctx, tax - 0.5, names=REBUILD_JOBS)
    assert not w.when("placed", "Barracks") and "b" not in w.keys
    assert any("the Barracks waits for the tax at game second 480 (2800 minerals; "
               "500 needed)" in l for l in w.lines)
    run_jobs(w, jobs, ctx, 20, names=REBUILD_JOBS)
    placed, = w.when("placed", "Barracks")
    assert placed >= tax
    assert any("the Barracks started (5450 -> 4950 minerals)" in l for l in w.lines)


# ---------------------------- Oslo with Germany's Battleships (step 7b.4)
# ---- the third review of step 7b.5

def test_a_start_misjudged_keeps_the_guard_until_the_building_is_seen_standing(monkeypatch):
    """The third review: whether a building may be under construction was
    told by its rebuild's stage. The SCV here takes 30 s to the spot, far
    longer than reckoned: by the walk's time and its slack the price has
    not gone, the Barracks is taken as not started, and it starts a
    moment later. Every building placed is now written down until it is
    seen standing: the guard holds all the while (another job's click on
    it and Esc, Esc after: held back, the World fails on an Esc), nothing
    on it is taken for men, the SCVs get no repair order, and no men are
    boxed aside near it. The minimap then shows it: it is not placed a
    second time, and is finished and found."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.walk = 30.0
    io = ctx.io
    run_jobs(w, jobs, ctx, 0.5, names=())                   # (the table acts)
    r = st.rebuild["Barracks"]
    while "Barracks" not in w.unfinished:
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        assert w.t < 60 and (r.stage == "money" and not w.pending or norway.guarded(st, w.t))
    assert any("the Barracks did not start" in l for l in w.lines)
    assert r.stage == "money" and norway.guarded(st, w.t)   # (the stage says nothing)
    tile, _ = w.unfinished["Barracks"]
    mid = (tile[0] + 2.0, tile[1] + 1.5)
    assert mid in norway.rebuild_spots(st) and norway.builder_near(st, mid)
    assert norway.scvs_held(io, st)
    view = norway.look(io, *mid)
    io.click(*norway.on_view(mid[0], mid[1], view))         # (another job's click)
    assert w.building == "Barracks" and not w.sel
    w.sleep(0.6)
    norway.clear_modes(io)
    assert st.esc_held == 2 and st.unfinished_selected
    assert jobs.can_run(jobs.by_name["Barracks rebuild"], ctx)
    run_jobs(w, jobs, ctx, 100, names=REBUILD_JOBS)
    assert any("it did start (its SCV came late)" in l for l in w.lines)
    assert "Norway: our Barracks is rebuilt." in st.to_say
    assert len(w.when("placed", "Barracks")) == 1 and w.halted == []
    assert st.sites == [] and not norway.guarded(st, w.t)   # (seen standing)
    assert r.spot in norway.rebuild_spots(st)               # (its panels are no men)


def test_a_building_given_up_or_a_tower_taken_as_not_started_is_still_guarded(monkeypatch):
    """The third review: the same lapse followed a rebuild given up with
    its building going up, and a Control Tower whose price the minerals
    did not show. Both stay written down: an Esc with either selected is
    held back."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    norway.give_up(ctx, "Barracks", r, "left unfinished")
    assert r.stage == "given up" and norway.guarded(st, w.t)
    assert r.spot in norway.rebuild_spots(st)
    view = norway.look(io, *r.spot)
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))
    assert w.building == "Barracks"
    w.sleep(0.8)
    norway.clear_modes(io)
    assert st.esc_held == 2
    w.sleep(w.unfinished["Barracks"][1] - w.t + 200)        # (long after it stands)
    assert not norway.guarded(st, w.t) and st.sites == []
    # the tower
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    io = ctx.io
    while "c" not in w.keys and w.t < 150:
        st.board.misread = w.money                          # (as it is before C)
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)
    while not any("Control Tower did not start" in l for l in w.lines):
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        assert w.t < 200
    r = st.rebuild["Starport"]
    if r.stage == "money":                                  # (not yet found as busy)
        assert w.addon_until is not None and norway.guarded(st, w.t)
        io.key("1")
        w.sleep(1.0)
        w.lag, w.lag_buildings = 0.5, True
        io.key(norway.KEYS["Starport"])                     # (another job's key, and
        assert w.building == "Starport" and not w.sel       # its Esc before the
        assert w.card().card == "move"                      # screen shows it)
        norway.clear_modes(io)
        assert st.esc_held == 2
        w.lag = 0.0
    else:
        raise AssertionError("the tower's order was read again before the test looked")
    st.board.misread = None
    run_jobs(w, jobs, ctx, norway.TOWER_BUILD + norway.BUILT_SLACK + 12, names=REBUILD_JOBS)
    assert w.keys.count("c") == 1 and w.port_tower
    assert "Norway: our Starport is rebuilt." in st.to_say and st.sites == []


@pytest.mark.parametrize("lag", [0.3, 0.44, 0.6])
@pytest.mark.parametrize("hand", ["box", "click", "click, and Esc half a second on"])
def test_an_esc_is_decided_only_once_the_screen_shows_what_was_selected(monkeypatch, lag, hand):
    """The third review: the card was read at once at an Esc. Sent before
    the screen showed what a box or a click had taken, it saw the card of
    the selection before, and went through: the building was cancelled.
    Now the card is looked at every few hundredths of a second until it
    shows only Cancel, or the box or click is ANSWERED old; here the
    whole screen is late (buildings too), by up to 0.6 s. With the last
    selection long shown, an Esc costs no wait."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    io.key("1")
    w.sleep(1.0)
    w.lag, w.lag_buildings = lag, True
    view = norway.look(io, *r.spot)
    x, y = norway.on_view(r.spot[0], r.spot[1], view)
    w.sleep(1.0)
    began = w.t
    norway.clear_modes(io)                                  # (our men, long selected)
    assert w.keys[-2:] == ["esc", "esc"] and w.t - began < 0.3
    if hand == "box":
        norway.boxed(io, (x - 100, y - 80, x + 100, y + 80))
    else:
        io.click(x, y)
        w.sleep(0.5 if "half" in hand else 0.12)
    assert w.building == "Barracks" and not w.sel
    norway.clear_modes(io)                                  # (the World fails on an Esc)
    assert st.esc_held == 2 and st.unfinished_selected
    w.lag = 0.3
    run_jobs(w, jobs, ctx, 60, names=REBUILD_JOBS)
    assert "Norway: our Barracks is rebuilt." in st.to_say and w.halted == []


def test_a_key_of_ours_after_a_selection_makes_no_mode_ours_before_the_screen_shows_it(
        monkeypatch):
    """The third review: nothing pinned when a mode counts as ours. A key
    of ours that may bring up a mode makes the next only-Cancel ours,
    and Esc leaves it. It does so only while the card is known not to
    show a building's Cancel: not after a box, a click or a number key
    that has since taken the building, and not when the building was
    selected already at the key. (The World here lets a key fall on a
    building being built, where the game does nothing.)"""
    for hand in ("box", "click", "ctrl+click", "number key", "ctrl+number, then box",
                 "selected already"):
        if hand == "number key":                            # (the Starport, its tower
            m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
            while w.addon_until is None:                    # being built, on key 7)
                run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
                assert w.t < 200
            what = "Starport"
        else:
            m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
            what = "Barracks"
        io, r = ctx.io, st.rebuild[what]
        w.keys_fail = False
        view = norway.look(io, *r.spot)
        x, y = norway.on_view(r.spot[0], r.spot[1], view)
        io.key("1")
        w.sleep(1.0)
        io.key("s")                                         # (Stop: no mode comes up)
        assert st.mode_ours
        if hand == "ctrl+number, then box":
            io.combo("ctrl", "2")                           # (the men on a key)
            assert st.mode_ours
        if hand == "click":
            io.click(x, y)
        elif hand == "ctrl+click":
            io.click_with("ctrl", x, y)
        elif hand == "number key":
            io.key(norway.KEYS["Starport"])
        else:
            norway.boxed(io, (x - 100, y - 80, x + 100, y + 80))
        assert w.building == what and not w.sel
        if hand == "selected already":
            w.sleep(1.0)
            io.key("s")                                     # (it falls on the building)
            assert not st.mode_ours
        held = st.esc_held
        w.sleep(1.0)
        norway.clear_modes(io)                              # (the World fails on an Esc)
        assert st.esc_held == held + 2, hand
    # A with the men, and its click (the mode is over); then a click that
    # takes the building: its only-Cancel is not ours
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    view = norway.look(io, *r.spot)
    x, y = norway.on_view(r.spot[0], r.spot[1], view)
    io.key("1")
    w.sleep(1.0)
    io.key("a")
    assert w.mode == "attack" and st.mode_ours
    io.click(x + 600, y)                                    # (the attack's click)
    assert w.mode is None
    io.click(x, y)
    assert w.building == "Barracks"     # (whose click it was is told at the Esc)
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.esc_held == 2 and st.unfinished_selected and not st.mode_ours
    # an Esc held back, then our men by a key and A: nothing is left to let go
    io.key("1")
    w.sleep(1.0)
    io.key("a")
    assert st.mode_ours and not st.unfinished_selected
    norway.clear_modes(io)
    assert w.mode is None and st.esc_held == 2
    # Shift+A is a mode of ours as A is: Esc leaves it
    io.key("1")
    w.sleep(1.0)
    io.combo("shift", "a")
    assert w.mode == "attack" and st.mode_ours
    norway.clear_modes(io)
    assert w.mode is None and st.esc_held == 2


def test_land_refused_with_another_building_being_built_is_still_left_by_esc(monkeypatch):
    """The third review: a click on a button of the card (Land) brings up
    a mode as a key does; it is not a click that selects. With a Barracks
    being built, the Starport in the air is told to land on taken ground:
    refused, the footprint stays on the cursor (only Cancel on the card),
    and Esc must leave it, not be held back as a building's Cancel."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    port = w.buildings.pop("Starport")
    w.flying.add("Starport")
    w.port_tower = False
    io.key("1")
    w.sleep(1.0)
    io.key(norway.KEYS["Starport"])
    w.sleep(1.0)
    assert w.building == "Starport" and w.card().card == "move"
    view = norway.look(io, *r.spot)
    io.click(*norway.LAND_BUTTON)
    assert w.mode == "placing" and st.mode_ours
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))   # (on the Barracks: refused)
    assert w.mode == "placing" and w.refused == 1 and st.mode_ours
    norway.clear_modes(io)
    assert w.mode is None and st.esc_held == 0 and "Starport" in w.flying


def test_nothing_selected_is_not_a_building_s_cancel(monkeypatch):
    """The third review: with nothing selected the game's card is empty,
    its first button too, which was read as "only Cancel". The men boxed
    and right-clicked onto a Dropship go aboard and the selection is
    empty: the loading's next Esc, Esc was held back, and the rebuild
    took an early turn at every boarding for as long as the building was
    built. Only Cancel is now the first button empty and the bottom-right
    one drawn (the whole screen is looked at for it): nothing is held,
    nothing is to be let go, and a window of the game's found open is
    closed with Esc as ever."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    io.key("1")
    w.sleep(1.0)
    w.sel = []                                              # (all aboard)
    w.sleep(1.0)
    snap = w.shot("x")
    assert live.placing_shown(snap) and not live.cancel_shown(snap)
    began = w.t
    norway.clear_modes(io)
    assert w.keys[-2:] == ["esc", "esc"] and st.esc_held == 0
    assert not st.unfinished_selected and w.t - began < 0.3
    assert not jobs.can_run(jobs.by_name["Barracks rebuild"], ctx)  # (no early turn)
    monkeypatch.setattr(live, "window_open", lambda pic: True)
    escs = w.keys.count("esc")
    assert norway.window_closed(io, snap, st)
    assert w.keys.count("esc") == escs + 1


def test_only_cancel_is_told_from_an_empty_card_on_real_pictures():
    """The owner's pictures: a depot being placed (the first button empty,
    Cancel drawn bottom right) shows only Cancel; a screen with nothing
    selected (every button empty) does not, though its first button is
    empty too; nor do an SCV's own buttons or its build menu. The quick
    card picture (the first button alone) cannot tell, and says no."""
    placing = hud("hud_placing.jpg")
    assert live.placing_shown(placing) and live.cancel_shown(placing)
    import os
    empty = Image.open(os.path.join(os.path.dirname(__file__), "data",
                                    "foes_turret_trial43.jpg"))
    assert live.placing_shown(empty) and not live.cancel_shown(empty)
    for name in ("hud_scv_idle.jpg", "hud_build_menu.jpg", "hud_two_scvs.jpg"):
        assert not live.cancel_shown(hud(name))
    assert not live.cancel_shown(card_of(placing))


def test_the_minerals_are_acted_on_only_once_they_read_the_same_for_a_while(monkeypatch):
    """The third review: two readings 0.04 s apart that agreed were taken
    as the minerals (one reading passed every test). The game counts the
    number up and down to a new sum: it is read until it has stood for
    MINERALS_SAME, and a number that never stands is not acted on."""
    from eyes import numbers
    w = World([])
    counting = {"until": 0.5, "to": 2150}
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: counting["to"]
                        if w.t >= counting["until"] else 2650 - int(w.t * 1000))
    assert norway.minerals_read(w) == 2150
    assert 0.5 + norway.MINERALS_SAME <= w.t < 0.5 + norway.MINERALS_SAME + 0.1
    began = w.t                                             # (it stands: read at once)
    assert norway.minerals_read(w) == 2150
    assert norway.MINERALS_SAME <= w.t - began < norway.MINERALS_SAME + 0.1
    counting["until"] = 1e9                                 # (it never stands)
    began = w.t
    assert norway.minerals_read(w) is None
    assert norway.MINERALS_MOST <= w.t - began < norway.MINERALS_MOST + 0.1
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: None)
    assert norway.minerals_read(w) is None                  # (not read at all)


def test_reads_of_the_scvs_key_that_showed_none_must_run_to_give_it_up(monkeypatch):
    """The third review: nothing pinned that the reads showing no SCV are
    counted running. Three such reads, one that showed SCVs (its menu did
    not come up), and one more showing none: not given up, the count
    begins again."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 0.5, names=())                   # (the table acts)
    r = st.rebuild["Barracks"]
    results = ["no-scv", "no-scv", "no-scv", "no-menu", "no-scv"]
    monkeypatch.setattr(norway, "place_building",
                        lambda *a: (results.pop(0), None, None))
    while results:
        norway._rb_money(ctx, "Barracks", r)
    assert r.stage == "money" and r.no_scv == 1 and st.scv_count == 2


def test_a_let_go_that_found_no_key_is_tried_again_only_after_a_while(monkeypatch):
    """The third review: with no key of ours showing units, the let-go
    reads every key and fails. Its job is due again for it only
    LET_GO_AGAIN later, not at every chance (each try takes seconds, and
    the other jobs would get no turn). (Since trial 72 it fails only if
    none of ours is seen to box either.)"""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    job = jobs.by_name["Barracks rebuild"]
    view = norway.look(io, *r.spot)
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.unfinished_selected and jobs.can_run(job, ctx)
    saved, w.groups = dict(w.groups), {}                    # (no key holds units,
    hidden = none_to_box(w)                                 # and none is to be seen)
    jobs.give_turn(job, ctx)
    assert st.unfinished_selected and not jobs.can_run(job, ctx)
    w.sleep(norway.LET_GO_AGAIN)
    assert jobs.can_run(job, ctx)
    w.groups = saved
    for u in hidden:                                        # (the men are back; the keys
        u["inside"] = False                                 # just seen empty are not
    jobs.give_turn(job, ctx)                                # pressed again so soon: a
    assert not st.unfinished_selected and w.sel             # box round the men seen)
    assert w.boxes[-1][1] and not w.boxed_buildings


def test_another_job_s_box_on_the_new_command_center_making_scvs_never_ends_in_esc(
        monkeypatch):
    """The third review: the hold while the new Command Center makes its
    SCVs ended when it was let go by a key, and one stale look at the
    card ended it for good. Another job's box with no unit in it then
    takes the Command Center again, and its Esc would cancel an SCV (the
    World fails on it). The hold lasts as long as the SCVs take: an Esc
    is held back whenever the card shows a building's buttons, read once
    the screen shows what the box took (the whole screen late here)."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Command Center",))
    io = ctx.io
    run_jobs(w, jobs, ctx, 1, names=())
    r = st.rebuild["Command Center"]
    while r.stage != "scvs":
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        assert w.t < 150
    assert w.sel and w.building is None and len(w.scv_queue) == 2   # (let go by a key)
    w.lag, w.lag_buildings = 0.3, True
    view = norway.look(io, *r.spot)
    x, y = norway.on_view(r.spot[0], r.spot[1], view)
    io.drag(x - 60, y - 40, x + 60, y + 40)                 # (and Esc at once)
    assert w.building == "Command Center" and not w.sel
    assert w.card().card == "move"                          # (not shown yet)
    norway.clear_modes(io)
    assert st.esc_held == 2 and len(w.scv_queue) == 2
    io.key("1")                                             # (that job goes on)
    w.lag = 0.0
    run_jobs(w, jobs, ctx, 30, names=REBUILD_JOBS)
    assert "Norway: our Command Center is rebuilt." in st.to_say and st.scv_count == 4


def test_the_new_scvs_box_keeps_to_those_seen_near_and_off_the_building(monkeypatch):
    """The third review: nothing pinned how the new SCVs are boxed. Only
    those seen within NEW_SCVS_NEAR of the new Command Center are boxed
    (one far off in the view is another's); what is seen on the building
    itself is not boxed (a box there with no unit in it selects the
    Command Center); and a box that took nothing is not counted from the
    selection before it."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800)
    io = ctx.io
    mid = st.at["Command Center"]
    for dx in (3.2, 9.0):
        w.units.append(dict(kind="scv", x=mid[0] + dx, y=mid[1] + 0.5, busy=0.0,
                            inside=False))
    assert norway.scvs_at(io, st, mid, "by the new Command Center") == 1
    assert [n for _, n in w.boxes] == [1] and sorted(w.groups["9"]) == [0, 1, 10]
    assert st.scv_count == 3
    view = norway.look(io, *mid)
    spots = [norway.on_view(mid[0] + 0.5, mid[1], view)]    # (on the building)
    monkeypatch.setattr(norway, "scv_spots", lambda pic: list(spots))
    boxes, combos = len(w.boxes), len(w.combos)
    assert norway.scvs_at(io, st, mid, "by the new Command Center") == 0
    assert len(w.boxes) == boxes and w.boxed_buildings == []
    spots[:] = [norway.on_view(mid[0] - 4.0, mid[1] - 3.0, view)]   # (nothing there)
    io.key("9")
    w.sleep(1.0)
    assert norway.scvs_at(io, st, mid, "by the new Command Center") == 0
    assert w.boxes[-1][1] == 0 and len(w.combos) == combos
    assert any("took no SCV" in l for l in w.lines)


def test_a_building_answering_later_than_waited_for_is_let_go_by_a_key(monkeypatch):
    """The third review, outside the rebuild: the marines' click on the
    Barracks, and the Dropships' key of the Starport, waited 0.45 s for
    its buttons and went away if they had not shown. Answered later, the
    building stayed selected, and the next Esc of any job cancelled the
    last unit in its queue. The buttons are now waited for as long as any
    selection (ANSWERED), and when they still have not shown, our units
    are selected by a key before going away, never by Esc. And answers
    that came late are not reads of a building lost: three of them
    started a rebuild of a Barracks that stood."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, game=600.0)
    io = ctx.io
    io.key("1")
    w.sleep(1.0)
    w.lag, w.lag_buildings = 0.6, True                      # (later than 0.45 s)
    st.trained_at = -1e9
    assert norway.train_marines(io, m, st, "pic", 0.0) == norway.TRAIN_BATCH
    assert norway.order_dropships(io, st, 1, quiet=True) == 1
    w.lag = 1.0                                             # (later than is waited)
    for _ in range(norway.LOST_READS + 1):
        w.sleep(3.0)
        st.trained_at, marines = -1e9, st.marines
        assert norway.train_marines(io, m, st, "pic", 0.0) == 0
        assert w.building is None and w.sel                 # (let go by a key)
        w.sleep(3.0)
        norway.clear_modes(io)                              # (the World fails on an Esc
        assert st.marines == marines                        # that cancels a marine)
        w.sleep(3.0)
        assert norway.order_dropships(io, st, 1, quiet=True) == 0
        assert w.building is None and w.sel
        w.sleep(3.0)
        norway.clear_modes(io)
    assert not st.no_building.get("Barracks") and not st.no_building.get("Starport")
    c = types.SimpleNamespace(st=st)
    assert norway.starport_lost(c) is None and norway.barracks_lost(c) is None
    assert any("showed later than they were waited for" in l for l in w.lines)
    w.lag = 0.3                                             # (and one that is gone
    w.destroy("Barracks")                                   # is still read as gone)
    for k in range(norway.LOST_READS):
        w.sleep(3.0)
        st.trained_at = -1e9
        assert norway.train_marines(io, m, st, "pic", 0.0) == 0
        assert st.no_building["Barracks"] == k + 1


def oslo_world(monkeypatch, ships=0, allies=0, came=16.0, left=1e9):
    """The home world (twelve Dropships loading at the field) with the
    enemy at our buildings by Oslo from `came`, and in Oslo `ships` of
    his Battlecruisers (at its middle, so that a drop under one is not
    aimed again: the World unloads the moment the order is given) and
    `allies` of the UK's units, where a look at Oslo sees them."""
    w, st, io, ctx = home_world(monkeypatch, came, left)
    if ships:
        put(w, ctx.mapdata, "his", (89.5, 54.0), ships, kind="battlecruiser")
    if allies:
        put(w, ctx.mapdata, "teal", (88.0, 55.0), allies)
    timed = w.log
    w.said_at = []                      # (each line of the log, with its time)
    w.log = lambda text: (w.said_at.append((w.t, text)), timed(text))
    return w, st, io, ctx


def said_when(w, start):
    """When the first line of the log that begins with `start` was written."""
    return next(t for t, l in w.said_at if l.startswith(start))


def more_men(w, n):
    """`n` more marines at the loading field (made while the Dropships
    were out)."""
    fx, fy = norway.HOME_FIELD
    for i in range(n):
        w.units.append(dict(kind="marine", x=fx - 7 + 0.55 * (i % 14),
                            y=fy - 2.2 + 0.6 * (i // 14), busy=0.0, inside=False))


def to_their_places(w):
    """The twelve Dropships back at their places by the rally point. In
    the World what flies comes to rest on the very point it was sent to,
    all on one; in the game Dropships sent home do not."""
    rx, ry = norway.DROP_RALLY
    for i in range(12):
        w.units[i].update(x=rx + 1.3 * (i % 4), y=ry - 1.5 + 1.2 * (i // 4))


def passes_till(io, st, ctx, done, most):
    """The opening's loop until `done()` says so, `most` seconds at most."""
    while io.now() < most and not done():
        ctx.picture = io.shot("watch", keep=False)
        st.jobs.one_pass(ctx)
        io.sleep(0.5)
    assert done(), f"not within {most} s"


LATE = 0.15     # seconds the screen answers late in the long games below. Not
                # the 0.2 s of the home world: the count of the Dropships' key
                # (gather_dropships) is read a fixed 0.2 s after its key, and
                # in a world late by just that much the last digit of the
                # clock's sum decides which selection it sees (one Dropship,
                # picked alone a moment before, was read as the whole key).
                # No game held shows a count that dips so.


def test_dropships_filled_at_home_are_not_taken_for_a_drop_that_did_not_unload(monkeypatch):
    """Dropships found full just after a homecoming say the drop did not
    unload, and it is made again (trial 70). Not those that stayed at the
    field when the full ones flew (an order goes at once with what is
    loaded), the men sent into them before then aboard; and not those men
    were sent into after the homecoming, which with men waiting at the
    field are full within seconds. Both were counted, and whatever was
    full flew back to the city of the last word with no word given."""
    w, st, io, ctx = home_world(monkeypatch, 1e9)       # (nobody comes to our buildings)
    w.lag = LATE
    passes(io, st, ctx, 20.0)
    st.go = ("Berlin 1000", w.t, "order")
    passes_till(io, st, ctx, lambda: st.cycle != "home", 40.0)
    assert 2 <= st.drop_flew < 12                       # with what was loaded
    stayed = [u for u in w.units[:12] if u.get("cargo")]
    assert len([u for u in stayed if u["cargo"] == 8]) >= norway.CAME_FULL
    passes_till(io, st, ctx, lambda: st.cycle == "home", 120.0)
    to_their_places(w)
    more_men(w, 40)                                     # made meanwhile
    home = st.home_at
    passes(io, st, ctx, home + norway.CAME_FULL_WITHIN)
    assert st.sent_full >= norway.CAME_FULL + len(stayed)   # (found full in that time:
    assert st.came_full == 0 and st.go is None              # those that stayed, and more)
    passes(io, st, ctx, home + 60.0)
    assert not any("came home still loaded" in l for l in w.lines)
    assert len([l for l in w.lines if l.startswith("norway: drop ")]) == 1


def test_dropships_that_came_home_with_their_men_are_found_so_while_others_are_filled(monkeypatch):
    """The drop that did not unload is still known: Dropships that flew,
    found full at their first reading after the homecoming, while men are
    sent into the others beside them."""
    w, st, io, ctx = home_world(monkeypatch, 1e9)
    w.lag = LATE
    passes(io, st, ctx, 45.0)                           # (every Dropship full by then)
    st.go = ("Berlin 1000", w.t, "order")
    passes_till(io, st, ctx, lambda: st.cycle != "home", 60.0)
    assert st.drop_flew == 12
    passes_till(io, st, ctx, lambda: st.cycle == "home", 140.0)
    to_their_places(w)
    for u in w.units[:3]:                               # (the World's unload puts everyone
        u.update(cargo=8, seats=8)                      # down: three kept their men)
    more_men(w, 24)
    home = st.home_at
    passes_till(io, st, ctx, lambda: st.cycle != "home", home + norway.CAME_FULL_WITHIN)
    assert "norway: the Dropships came home still loaded: the last drop did not unload; " \
        "they go again for Berlin 1000" in w.lines
    drops = [l for l in w.lines if l.startswith("norway: drop ")]
    assert len(drops) == 2 and "for Berlin 1000 (again;" in drops[1]


def test_battlecruisers_at_oslo_with_our_allies_there_fill_the_dropships_for_oslo(monkeypatch):
    """Step 7b.4, the owner (4 December 2026): "If Norway notices that Red
    Battlecruisers are in Oslo, fully load the drops (however it must make
    sure teal or brown participate ...)". The enemy at our buildings by
    Oslo: Oslo is looked at first (the camera, in the place's box). His
    Battlecruisers there and the UK's units with them: nobody walks into
    them (the defence is held), the loading goes on for Oslo (it waits
    while he is at home otherwise) until every Dropship is full, and then
    they drop at Oslo."""
    w, st, io, ctx = oslo_world(monkeypatch, ships=2, allies=6)
    passes(io, st, ctx, 70.0)
    lines = w.lines
    assert not [o for o in w.orders if o[0] == "attack"]          # nobody walks
    believed = said_when(w, "jobs: situation 'home attacked'")
    looked = said_when(w, "norway: Oslo looked at: 0 of his men, 0 tanks, 2 Battlecruisers, "
                          "0 fighters; 0 of Russia's men and 6 of the UK's seen; believed "
                          "there: his Battleships and our allies")
    assert looked - believed < 1.0                  # (Oslo looked at first)
    assert "jobs: situation 'Germany's Battleships at Oslo, our allies there': " \
        "Germany's Battleships at Oslo, and our allies' units there" in lines
    assert "jobs: defend home: held while 'Germany's Battleships at Oslo, our allies " \
        "there' stands" in lines
    assert "chat to allies: Norway: Battlecruisers at Oslo; our Dropships come full." in lines
    # the Dropships filled meanwhile (the loading otherwise waits while he is at home)
    go = said_when(w, "norway: the Dropships go to Oslo (")
    assert [t for t in w.boardings.at if believed < t < go]
    assert [l for l in lines if l.startswith("norway: the Dropships go to Oslo (")] == \
        ["norway: the Dropships go to Oslo (every Dropship full)"]
    assert not [l for l in lines if "goes first" in l or "is set aside" in l]
    drops = [l for l in lines if l.startswith("norway: drop ")]
    assert len(drops) == 1 and drops[0].startswith(
        "norway: drop 1: 12 loaded Dropships fly to unload at 90, 54 for Oslo 1000 "
        "(oslo; on the city; the drop zone: 0 of his men, 0 tanks, 2 Battlecruisers")
    assert st.russia_most == 6 and st.last_go[2] == "oslo"


class AtTheFront(Allies):
    """Russia's troops and his on the minimap (Allies), for the games
    played through Norway's jobs: none of our own men are shown on it."""
    def units(self, picture):
        return set()


def test_russia_s_word_goes_first_while_the_dropships_are_filled_for_oslo(monkeypatch):
    """The owner, 5 December 2026, asked whether Russia's word should go
    first while the Dropships are filled for Oslo (it waited, and was set
    aside): "Russia word should go first." Russia's "gone east" heard
    while they are filled: no word for Oslo is given though every
    Dropship is full before its time has come, the filling goes on
    meanwhile, and they fly for Russia's word at its time. Home again,
    his Battleships and our allies still at Oslo: Oslo is taken up again,
    the Dropships filled afresh with the men made meanwhile, and then
    they drop at Oslo. The quick filling after the homecoming is not
    taken for a drop that did not unload."""
    w, st, io, ctx = oslo_world(monkeypatch, ships=2, allies=6)
    w.lag = LATE
    ctx.watch = st.watch = AtTheFront([], HIS_BY_WARSAW)
    passes(io, st, ctx, 26.0)
    heard = w.t
    st.go = (norway.BATTLE, heard, "gone east")     # (heard while they are filled)
    # (Russia's army comes to his by Warsaw twenty seconds on: since trial
    # 74 its word waits until that is seen on the minimap, and the drop
    # goes in front of its men)
    passes(io, st, ctx, heard + 20.0)
    ctx.watch.px = {live.to_drawn((130 + 0.7 * (i % 5)) * 32, (90 + 0.7 * (i // 5)) * 32)
                    for i in range(20)}
    passes_till(io, st, ctx, lambda: st.cycle != "home", 80.0)
    lines = w.lines
    assert "norway: the word for Russia's battle (gone east) goes first: the Dropships go " \
        "there with what is loaded, and to Oslo after" in lines
    left = said_when(w, "norway: drop 1: 12 loaded Dropships fly to unload at 125, 91 for "
                        "Russia's battle (gone east;")
    assert norway.GO_DELAY <= left - heard < norway.GO_DELAY + 8
    full = next(t for t, l in w.said_at if l.endswith("(12 of 12 loaded)"))
    assert heard < full < left - 10                 # filled on meanwhile: every one full
    assert not [l for l in lines if l.startswith("norway: the Dropships go to Oslo (")]
    passes_till(io, st, ctx, lambda: st.cycle == "home", 160.0)
    to_their_places(w)
    more_men(w, 96)                                 # made while they were out
    home = st.home_at
    passes_till(io, st, ctx, lambda: st.cycle != "home", home + 90.0)
    assert said_when(w, "norway: the Dropships are home from the word that went first: "
                        "Oslo is taken up again") - home < 2.0
    filled = [l for l in lines if l.startswith(
        "norway: his Battleships at Oslo and our allies there: the Dropships are filled")]
    assert len(filled) == 2 and filled[1].endswith("(0 of 12 full)")    # (afresh)
    # (trial 75: the men now fight where they were put, in among his, and
    # the second look at the landing still sees them and orders them on
    # again: the Dropships are home 4 s later than they were, and in this
    # simulated game the field's last Dropship is then left one look short
    # of full when the wait for Oslo ends. Either is the rule kept: Oslo
    # taken up again, filled afresh, and gone to)
    went = [l for l in lines if l.startswith("norway: the Dropships go to Oslo (")]
    assert went in (["norway: the Dropships go to Oslo (every Dropship full)"],
                    ["norway: the Dropships go to Oslo (11 of 12 full after 60 s)"])
    assert said_when(w, "norway: the Dropships go to Oslo (") > home
    drops = [l for l in lines if l.startswith("norway: drop ")]
    assert len(drops) == 2 and re.match(
        r"norway: drop 2: 1[12] loaded Dropships fly to unload at 90, 54 for Oslo 1000 "
        r"\(oslo; on the city; the drop zone: 0 of his men, 0 tanks, 2 Battlecruisers", drops[1])
    assert not [l for l in lines if "came home still loaded" in l or "is set aside" in l
                or "did not come back" in l]


def test_an_ally_s_order_goes_at_once_while_the_dropships_are_filled_for_oslo(monkeypatch):
    """An ally's "@N drop <city>" given while the Dropships are filled for
    Oslo goes first as Russia's word does: at once, with what is loaded
    (those still being filled stay). Home again, Oslo is taken up again.
    A drop made again is no ally's word: Dropships that came home with
    their men wait while they are filled for Oslo and go there with the
    rest, as it was built."""
    w, st, io, ctx = oslo_world(monkeypatch, ships=2, allies=6)
    w.lag = LATE
    passes(io, st, ctx, 26.0)
    ordered = w.t
    st.go = ("Berlin 1000", ordered, "order")
    passes_till(io, st, ctx, lambda: st.cycle != "home", 40.0)
    lines = w.lines
    assert "norway: the word for Berlin 1000 (order) goes first: the Dropships go " \
        "there with what is loaded, and to Oslo after" in lines
    assert said_when(w, "norway: drop 1: ") - ordered < 5.0
    assert 2 <= st.drop_flew < 12 and "for Berlin 1000 (order;" in \
        [l for l in lines if l.startswith("norway: drop 1: ")][0]
    passes_till(io, st, ctx, lambda: st.cycle == "home", 120.0)
    to_their_places(w)
    flew = [u for u in w.units[:12] if not u.get("cargo")]
    for u in flew[:3]:                              # (three of those that flew kept
        u.update(cargo=8, seats=8)                  # their men: the unload failed them)
    more_men(w, 96)
    home = st.home_at
    passes_till(io, st, ctx, lambda: st.cycle != "home", home + 90.0)
    assert "norway: the Dropships are home from the word that went first: Oslo is " \
        "taken up again" in lines
    assert "norway: the Dropships came home still loaded: the last drop did not unload; " \
        "they go again for Berlin 1000" in lines
    assert "norway: the drop made again for Berlin 1000 waits: the Dropships are filled " \
        "for Oslo" in lines
    assert "norway: the word for Berlin 1000 (again) is set aside" in lines
    drops = [l for l in lines if l.startswith("norway: drop ")]
    assert len(drops) == 2 and drops[1].startswith(
        "norway: drop 2: 12 loaded Dropships fly to unload at 90, 54 for Oslo 1000 (oslo;")


def walk_home(w):
    """The men of ours away from the field are back at it (the World
    moves nobody who walks: a man ordered to the field stays where he
    was)."""
    fx, fy = norway.HOME_FIELD
    away = [u for u in w.units if u["kind"] == "marine" and not u.get("side")
            and not u["inside"] and u["x"] < 135]
    for i, u in enumerate(away):
        u.update(x=fx - 7 + 0.55 * (i % 14), y=fy - 2.2 + 0.6 * (i // 14))


def to_the_field(order):
    return order[0] == "move" and abs(order[2][0] - norway.HOME_FIELD[0]) <= 2 and \
        abs(order[2][1] - norway.HOME_FIELD[1]) <= 2


def test_men_sent_to_oslo_are_called_back_when_his_battlecruisers_are_first_seen(monkeypatch):
    """The owner, 5 December 2026, asked whether men already walking to
    Oslo should be called back when Battlecruisers are first seen there
    (they were not): "Yes." None of his Battleships at Oslo at first: the
    men walk. Then two are seen there: the defence is held, and the men
    sent are called back to the field in Finland by a plain move: those
    on the army keys by their keys; those of the field, who are on no
    key, where they are seen: at the field still, at Oslo, and on the
    way. Only men are sent. Once they have left Oslo nobody is called
    from there any more."""
    w, st, io, ctx = oslo_world(monkeypatch, allies=6, came=2.0)
    ctx.watch = st.watch = Minimap(w)
    st.drop_key, st.drop_count, st.drop_stage = None, 0, "done"     # (no Dropships out
    w.groups.pop("5")                                   # yet: nobody is dropped at Oslo)
    way = list(range(len(w.units), len(w.units) + 8))   # (a body of ours on the way)
    for i in range(8):
        w.units.append(dict(kind="marine", x=120.0 + 0.5 * (i % 4), y=44.0 + 0.5 * (i // 4),
                            busy=0.0, inside=False))
    passes(io, st, ctx, 14.0)
    walked = [o for o in w.orders if o[0] == "attack"]
    assert walked and all(at_him(o) for o in walked)    # (the men walk)
    put(w, ctx.mapdata, "his", (89.5, 54.0), 2, kind="battlecruiser")
    lines = w.lines

    def called(where):
        return [t for t, l in w.said_at
                if l.endswith(f"men seen at {where} called back to the field")]
    passes_till(io, st, ctx, lambda: called("Oslo") and called("121, 44"), w.t + 20.0)
    seen = said_when(w, "norway: Oslo looked at: 0 of his men, 0 tanks, 2 Battlecruisers")
    assert "jobs: defend home: held while 'Germany's Battleships at Oslo, our allies " \
        "there' stands" in lines
    assert "jobs: Oslo recall: started (Germany's Battleships at Oslo, our allies there)" \
        in lines
    assert not [t for t, o in zip(w.orders.at, w.orders) if o[0] == "attack" and t > seen + 1]
    # the keys first, within two seconds of the look that saw them
    keys = said_when(w, "norway: his Battleships at Oslo: the men sent there are called "
                        "back to the field: 24 men on 2 of the 2 army keys")
    assert keys - seen < 2.0
    back = [o for t, o in zip(w.orders.at, w.orders) if o[0] == "move" and t > seen]
    assert all(to_the_field(o) for o in back)
    assert [set(o[1]) for o in back[:2]] == [set(w.groups["1"]), set(w.groups["2"])]
    # then the field, and Oslo and the body on the way by turns; men only
    assert len([l for l in lines if l.startswith("norway: at the field: ")
                or l.endswith("men seen at the field called back to the field")]) == 1
    assert called("Oslo")[0] - seen < 6.0
    assert set(way) in [set(o[1]) for o in back]
    assert all(w.units[j]["kind"] == "marine" for o in back for j in o[1])
    # they walk home: nobody is called from Oslo any more
    walk_home(w)
    passes(io, st, ctx, w.t + 2 * norway.OSLO_LOOK_EVERY)   # (the looks that see them gone)
    n = len(called("Oslo"))
    passes(io, st, ctx, w.t + 12.0)
    assert len(called("Oslo")) == n and st.oslo_ours == 0


def test_the_men_the_dropships_put_down_at_oslo_are_not_called_back(monkeypatch):
    """With none of his Battleships seen the men walk and the loaded
    Dropships drop at Oslo. When his Battleships are then seen there, the
    men on the keys and on the way are called back; the men at Oslo are
    left: those the Dropships put down fight there with our allies, and
    they cannot be told from those who walked."""
    w, st, io, ctx = oslo_world(monkeypatch, allies=6, came=2.0)
    ctx.watch = st.watch = Minimap(w)
    passes(io, st, ctx, 14.0)
    assert st.oslo_sent and [l for l in w.lines if l.startswith("norway: drop 1: ")
                             and "for Oslo 1000 (oslo;" in l]
    put(w, ctx.mapdata, "his", (89.5, 54.0), 2, kind="battlecruiser")
    passes(io, st, ctx, w.t + 20.0)
    assert [l for l in w.lines if l.startswith(
        "norway: his Battleships at Oslo: the men sent there are called back to the field: ")]
    assert not [l for l in w.lines if "seen at Oslo called back" in l or
                l.startswith("norway: at Oslo: ")]


def test_a_call_back_draws_no_box_on_a_picture_of_somewhere_else(monkeypatch):
    """The men called back are boxed where they are seen, on a picture
    that shows the place looked at (the minimap's view box says so): with
    none, nothing is boxed or ordered. Fighters and a Vulture among the
    men are not sent."""
    eyes_on(monkeypatch)
    w, st = air_world([("marine", 120.0 + 0.5 * (i % 4), 44.0 + 0.5 * (i // 4))
                       for i in range(8)] + [("fighter", 121.0, 45.5), ("vulture", 119.0, 45.0)])
    w.box_hidden = True
    assert norway.call_back(w, st, 120.5, 44.5) is None
    assert not w.boxes and not w.orders
    w.box_hidden = False
    sent, ours, held, more = norway.call_back(w, st, 120.5, 44.5)
    assert (sent, ours, more) == (8, 10, False)
    assert all(to_the_field(o) for o in w.orders) and \
        sorted(j for o in w.orders for j in o[1]) == list(range(8))


def test_battlecruisers_at_oslo_and_none_of_our_allies_there_keep_norway_out(monkeypatch):
    """Step 7b.4, the owner: "otherwise don't get involved in defending
    Oslo"; "Norway would continue normal plan". His Battlecruisers at
    Oslo and none of our allies' units: nobody walks there, no Dropship
    flies there, and the loading goes on as if Oslo were not attacked.
    The allies are told."""
    w, st, io, ctx = oslo_world(monkeypatch, ships=2)
    passes(io, st, ctx, 60.0)
    lines = w.lines
    assert not [o for o in w.orders if o[0] == "attack"]
    assert "jobs: situation 'Germany's Battleships at Oslo, none of our allies there': " \
        "Germany's Battleships at Oslo, and none of our allies' units there" in lines
    assert "jobs: defend home: held while 'Germany's Battleships at Oslo, none of our " \
        "allies there' stands" in lines
    assert "chat to allies: Norway: Battlecruisers at Oslo; we go in only with you." in lines
    assert not [l for l in lines if "go to Oslo" in l or l.startswith("norway: drop ")]
    assert st.cycle == "home" and st.go is None
    believed = said_when(w, "jobs: situation 'home attacked'")
    assert len([t for t in w.boardings.at if t > believed]) >= 4      # the plan goes on


def test_battlecruisers_at_oslo_and_then_our_allies_there_the_dropships_are_filled(monkeypatch):
    """Step 7b.4: what the looks at Oslo see is believed a while
    (OSLO_SHIPS_KEEP, OSLO_ALLIES_KEEP seconds after the look that saw
    it), and a look comes every OSLO_LOOK_EVERY seconds. His
    Battlecruisers alone: Norway keeps out. The UK's units come: within
    two looks the Dropships are filled for Oslo, and they drop there."""
    w, st, io, ctx = oslo_world(monkeypatch, ships=2)
    passes(io, st, ctx, 24.0)
    assert st.oslo_fill_from is None and not [o for o in w.orders if o[0] == "attack"]
    put(w, ctx.mapdata, "teal", (88.0, 55.0), 6)
    came = w.t
    passes(io, st, ctx, came + 2 * norway.OSLO_LOOK_EVERY + 2)
    assert came < said_when(w, "norway: his Battleships at Oslo and our allies there: the "
                               "Dropships are filled for Oslo")
    assert "jobs: situation 'Germany's Battleships at Oslo, none of our allies there' " \
        "over" in w.lines
    passes(io, st, ctx, came + 30)
    assert not [o for o in w.orders if o[0] == "attack"]
    assert [l for l in w.lines if l.startswith("norway: the Dropships go to Oslo (")] == \
        ["norway: the Dropships go to Oslo (every Dropship full)"]


def test_battlecruisers_gone_from_oslo_the_men_walk_and_the_dropships_drop(monkeypatch):
    """Step 7b.4, the owner: "Otherwise it can walk and drop." His
    Battlecruisers at Oslo, then not seen there for OSLO_SHIPS_KEEP
    seconds: the men walk to where he stands, and the Dropships loaded by
    then (the loading went on while Norway kept out) drop at Oslo, once."""
    w, st, io, ctx = oslo_world(monkeypatch, ships=2)
    passes(io, st, ctx, 24.0)
    assert not [o for o in w.orders if o[0] == "attack"]
    gone(w, "his")
    left = w.t
    passes(io, st, ctx, left + norway.OSLO_SHIPS_KEEP + 2 * norway.OSLO_LOOK_EVERY + 6)
    walk = [t for t, o in zip(w.orders.at, w.orders) if o[0] == "attack"]
    assert walk and walk[0] > left and all(at_him(o) for o in w.orders if o[0] == "attack")
    assert "jobs: situation 'Germany's Battleships at Oslo, none of our allies there' " \
        "over" in w.lines
    went = [l for l in w.lines if l.startswith("norway: the Dropships go to Oslo (")]
    assert len(went) == 1 and went[0].startswith(
        "norway: the Dropships go to Oslo (none of his Battleships seen there; ")
    assert sum(l.startswith("norway: drop 1: ") and "for Oslo 1000 (oslo;" in l
               for l in w.lines) == 1


def test_an_attack_at_kiruna_is_answered_as_before_without_a_look_at_oslo(monkeypatch):
    """Step 7b.4 is for Oslo alone: an attack at Kiruna (the camp lies in
    its area) is answered as step 7.7 built it, within five seconds, and
    the camera never looks at Oslo; no Dropship flies."""
    came = 16.0
    w, st, io, ctx = home_world(monkeypatch, came, where="Kiruna 200")
    passes(io, st, ctx, came + 10)
    first = next(t for t, o in zip(w.orders.at, w.orders) if o[0] == "attack")
    assert first - came <= 5.0
    for o in w.orders:
        if o[0] == "attack":
            assert abs(o[2][0] - KIRUNA_RAID[0]) <= 2 and abs(o[2][1] - KIRUNA_RAID[1]) <= 2
    assert not [l for l in w.lines if "Oslo looked at" in l or "go to Oslo" in l]
    assert "jobs: Oslo look: started (home attacked)" in w.lines
    assert "jobs: Oslo look: waiting -> running (its first turn)" not in w.lines


def test_an_alarm_by_kiruna_does_not_take_the_army_from_its_first_attack(monkeypatch):
    """Trial 72: Germany's men came up to Kiruna at 0:21 while the army
    gathered there. The defence took the four army keys for an order of
    its own (a turn of 2.85 s), the alarm was over before that order was
    given, and the attack at the Finland spot went out at 25.2 s for the
    22.7 s of the other games. While the first attack still has stages to
    give, an alarm by Kiruna is not the defence's: the army is there, and
    its next order is an attack-move through him. After the last stage,
    in a retake, with Finland failed, and at Oslo, the alarm is answered
    as it was."""
    w, st, io, ctx = home_world(monkeypatch, 0.0, where="Kiruna 200")
    st.home_attack = ("Kiruna 200", KIRUNA_RAID)
    assert norway._defend_due(ctx)                  # (as built: Finland is clear)
    st.finland_clear = False
    for stage in range(len(norway.ARMY_STAGES)):
        st.stage = stage
        assert norway.attack_setting_off(st) and not norway._defend_due(ctx)
    st.stage = len(norway.ARMY_STAGES)              # the last stage is given
    assert not norway.attack_setting_off(st) and norway._defend_due(ctx)
    st.stage = 1
    st.home_attack, st.oslo_looks = ("Oslo 1000", OSLO_RAID), 1
    assert norway._defend_due(ctx)                  # Oslo's alarm is as it was
    st.home_attack = ("Kiruna 200", KIRUNA_RAID)
    st.finland_again_at = 100.0                     # a retake's stages
    assert norway._defend_due(ctx)
    st.finland_again_at = None
    jobs = st.jobs
    jobs.stop(jobs.by_name["Finland"], job_rules.FAILED, "not taken", ctx, own=False)
    assert norway._defend_due(ctx)                  # nobody gives the stages any more


def test_the_first_attack_goes_out_on_time_with_an_alarm_by_kiruna(monkeypatch):
    """The same in the opening's small game: with the enemy by Kiruna from
    0:21 for two seconds, the attack at the Finland spot is ordered when
    it is without him, and the army keys get no order of the defence."""
    def spot_order(alarm):
        game, m, watch, st = setup(monkeypatch)
        monkeypatch.setattr(norway, "OPENING_TIME", 34)
        said = []
        real_log = game.log

        def log(text):
            said.append((game.t, text))
            real_log(text)
        game.log = log

        def sign(c):
            if alarm and 21.0 <= c.io.now() < 23.3:
                c.st.home_attack = ("Kiruna 200", (138.0, 22.0))
                return "the enemy at our buildings by Kiruna"
            c.st.home_attack = None
            return None
        monkeypatch.setitem(norway.SIGNS, "home_attacked", sign)
        norway.opening(game, watch, m, st, "first")
        lines = [l for t, l in said]
        assert any("jobs: situation 'home attacked'" in l for l in lines) == alarm
        assert not [l for l in lines if l.startswith("norway: home attacked by")]
        return next(t for t, l in said if l.startswith("norway: the army attacks at")
                    and l.endswith("(147, 30)"))
    quiet, alarmed = spot_order(False), spot_order(True)
    assert abs(alarmed - quiet) < 0.3, (quiet, alarmed)


def oslo_flight(monkeypatch, allies=6):
    """A drop on its way to Oslo for our allies' fight there, `allies` of
    the UK's units at Oslo's middle (the drop point) when it set off."""
    m = trial.load_map()
    w, st = cycle_world(monkeypatch)
    watch = Allies([])
    put(w, m, "teal", (89.5, 54.0), allies)
    st.go = (norway.OSLO, w.t, "oslo")
    norway.cycle_step(w, watch, m, st, "pic")
    assert st.cycle == "out" and st.drop_sent == 3
    assert st.drop_at == (89.5, 54.0) and st.russia_most == allies
    for i in (0, 1):                    # (the World unloads at the order)
        w.units[i]["cargo"] = 8
    for u in w.units[3:19]:
        u["inside"] = True
    return m, w, st, watch


def test_a_drop_at_oslo_turns_home_when_our_allies_there_are_gone(monkeypatch):
    """Step 7b.4, the owner: "it must make sure teal or brown
    participate". A drop at Oslo made for our allies' fight there, their
    units seen at the drop point: when fewer than OSLO_ALLIES of them are
    seen there on two looks running, before any man is put down, the
    Dropships turn home with the men aboard, and are not sent there again
    for it. (Russia's word is not this: its own rule stands.)"""
    m, w, st, watch = oslo_flight(monkeypatch)
    assert steps(w, watch, m, st, 2) == [None, None]          # the UK's units there
    gone(w, "teal")
    assert steps(w, watch, m, st, 2) == [None, "our allies at Oslo gone"]
    assert st.cycle == "back" and st.turned_back
    assert not [o for o in w.orders if o[0] == "unload"][1:]       # nobody put down
    said = [l for l in w.lines if l.startswith("reflex: our allies at Oslo gone: ")]
    assert said and said[0].startswith(
        "reflex: our allies at Oslo gone: 0 of our allies' units seen at the drop point, "
        "on 2 looks running (6 were seen there at this drop); the Dropships turn home "
        "with the men aboard")
    home_again(w, watch, m, st)
    st.came_full = norway.CAME_FULL     # (home full, as they came)
    norway.cycle_step(w, watch, m, st, "pic")
    assert st.go is None and st.cycle == "home"     # (Oslo is not attacked now)
    # none there when it set off: nothing to leave for
    m, w, st, watch = oslo_flight(monkeypatch, allies=0)
    assert steps(w, watch, m, st, 3) == [None] * 3 and st.cycle == "out"


def test_oslo_is_read_in_its_box(monkeypatch):
    """The look at Oslo reads the place's box (the map's "Oslo 1000": 81
    to 98 tiles across, 49 to 59 down), whose corners lie farther from
    its middle than a drop zone's circle reaches: units inside it are
    counted, units beside it are not."""
    eyes_on(monkeypatch)
    m = trial.load_map()
    (px, py), box = norway.oslo_area(m)
    assert (px, py) == (89.5, 54.0) and box == (81.0, 49.0, 98.0, 59.0)
    inside = [(81.3, 49.3), (97.7, 58.2), (88.5, 54.0)]
    beside = [(80.7, 52.0), (98.3, 54.0), (85.0, 48.7)]
    assert all(clear_ground(m, x, y) for x, y in inside + beside)
    w = World([])
    w.units += [dict(kind="marine", x=x, y=y, busy=0.0, inside=False, side="teal")
                for x, y in inside + beside]
    w.units += [dict(kind="marine", x=x, y=y, busy=0.0, inside=False, side="his")
                for x, y in inside + beside]
    st = norway.State()
    zone = norway.zone_look(w, st, m, (px, py), area=box)
    assert (zone.teal, zone.men) == (3, 3)
    zone = norway.zone_look(w, st, m, (px, py))     # (the drop zone's circle)
    assert zone.teal < 3 and zone.men < 3


# ------------------------------------- the fourth review of step 7b.5
def on_the_new_barracks(monkeypatch, lag):
    """A Barracks being built, our men selected, the view on it, the
    screen answering `lag` late: (the World, the state, the jobs, their
    context, the io, the building's place on the screen)."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    w.keys_fail = False
    io.key("1")
    w.sleep(1.0)
    view = norway.look(io, *r.spot)
    x, y = norway.on_view(r.spot[0], r.spot[1], view)
    w.sleep(1.0)
    w.lag, w.lag_buildings = lag, True
    return w, st, jobs, ctx, io, (x, y)


@pytest.mark.parametrize("hand, lag", [("box", 0.55), ("click", 0.66),
                                       ("ctrl+click", 0.6)])
def test_the_hands_time_is_not_taken_from_the_game_s_answer(monkeypatch, hand, lag):
    """The fourth review: the time of a box, a click or a number key was
    kept from before the hands gave it, and the hands take 0.19 s over a
    box before the button is let go (0.06 s over a click, 0.12 s with a
    key held): the game's answer, seen 0.55 s late in play, was waited
    for only 0.51 s of the 0.7. A box on a Barracks being built, and Esc,
    Esc at once: both are held back (the World fails on an Esc that
    cancels). The World's hands take their time now, and its screen shows
    a selection `lag` after the input's end."""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, lag)
    began = w.t
    if hand == "box":
        io.drag(x - 100, y - 80, x + 100, y + 80)
    elif hand == "click":
        io.click(x, y)
    else:
        io.click_with("ctrl", x, y)
    assert w.building == "Barracks" and not w.sel
    assert st.selected_at >= began + w.HANDS[{"box": "drag", "click": "click",
                                              "ctrl+click": "click_with"}[hand]]
    norway.clear_modes(io)
    assert st.esc_held == 2 and w.building == "Barracks"


@pytest.mark.parametrize("lag", [0.2, 0.3, 0.44, 0.6])
@pytest.mark.parametrize("gap", [0.0, 0.1, 0.25, 1.0])
def test_a_click_after_a_mode_s_click_may_have_selected_the_building(monkeypatch, lag, gap):
    """The fourth review (older than step 7b.5's last change): A with the
    men, the mode's click, and a moment later a click that misses its
    unit and takes the Barracks being built. The second click was told
    from the mode's by the card read at once, which still showed the mode
    the first had ended: it was not taken as selecting, and the Esc after
    found only Cancel, "ours", and cancelled the building. Every left
    click off the card is now given its time to show, and only Cancel
    after it is ours only if the selection panel shows what it showed at
    the mode's key."""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, lag)
    io.key("a")
    w.sleep(0.7)
    io.click(x - 500, y + 200)                              # (the mode's click)
    assert w.mode is None and w.orders[-1][0] == "attack"
    w.sleep(gap)
    io.click(x, y)
    assert w.building == "Barracks" and not w.sel
    w.sleep(0.8)
    norway.clear_modes(io)                                  # (the World fails on an Esc)
    assert st.esc_held == 2 and st.unfinished_selected and not st.mode_ours


@pytest.mark.parametrize("lag", [0.3, 0.6])
def test_a_mode_left_by_esc_then_a_look_and_a_click_within_the_lag(monkeypatch, lag):
    """The same lapse by another way: a mode of ours left by Esc, Esc,
    then a look (a click on the minimap) and a click on the building
    while the screen still shows the mode: the Esc after is held back."""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, lag)
    r = st.rebuild["Barracks"]
    io.key("a")
    w.sleep(0.7)
    norway.clear_modes(io)
    assert w.mode is None and st.esc_held == 0
    view = norway.look(io, *r.spot)
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))
    assert w.building == "Barracks" and not w.sel
    norway.clear_modes(io)
    assert st.esc_held == 2


def test_a_mode_s_click_refused_or_taken_still_leaves_esc_to_us(monkeypatch):
    """What the rule above must not cost: a mode of ours whose click the
    game refused is still up, the selection as it was at the mode's key:
    Esc leaves it (not held). And after a mode's click that was taken,
    with our men still selected, Esc goes through as well. The click is
    given its time to show first (ANSWERED), no longer."""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, 0.3)
    io.key("9")
    w.sleep(1.0)
    norway.frame_click(io, 0, 2)                            # (one SCV alone)
    w.sleep(1.0)
    io.key("r")                                             # (Repair: a mode of ours)
    w.sleep(0.5)
    assert w.mode == "repair" and st.mode_ours
    w.units.append(dict(kind="dropship", x=w._tile(x - 500, y + 200)[0],
                        y=w._tile(x - 500, y + 200)[1], busy=0.0, inside=False))
    io.click(x - 500, y + 200)                              # (a whole Dropship: refused)
    assert w.mode == "repair"
    began = w.t
    norway.clear_modes(io)
    assert w.mode is None and st.esc_held == 0
    assert w.t - began < norway.ANSWERED + 0.3
    io.key("1")
    w.sleep(1.0)
    io.key("a")
    w.sleep(0.5)
    io.click(x - 500, y - 200)                              # (taken: the mode is over)
    assert w.mode is None
    keys = len(w.keys)
    norway.clear_modes(io)
    assert w.keys[keys:] == ["esc", "esc"] and st.esc_held == 0


def test_a_mode_key_right_after_a_box_is_not_ours_before_the_screen_shows_the_box(monkeypatch):
    """A box that takes the building, a key that may bring up a mode 0.1 s
    later (on a building being built it does nothing), then Esc: the key
    must not make the only-Cancel ours on a card that still showed the
    selection before the box. (The fourth review's mutation 36: the card
    read at once at such a key passed every test.)"""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, 0.44)
    io.drag(x - 100, y - 80, x + 100, y + 80)
    assert w.building == "Barracks" and not w.sel
    w.sleep(0.1)
    io.key("a")
    assert not st.mode_ours
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.esc_held == 2 and w.building == "Barracks"


def test_a_black_picture_lets_no_esc_through(monkeypatch):
    """The fourth review: the hands give a black picture after four black
    grabs; on it no Cancel is drawn, and the Esc went through with the
    building selected. A look that cannot be read is no proof: the Esc
    is held back, both when the quick look at the first button is black
    and when only the whole picture is."""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, 0.2)
    io.click(x, y)
    assert w.building == "Barracks" and not w.sel
    w.sleep(2.0)
    w.black_until = w.t + 5.0
    norway.clear_modes(io)
    assert st.esc_held == 2
    w.black_until = -1e9
    real = w.shot
    monkeypatch.setattr(w, "shot", lambda label, keep=True:     # (the whole picture only)
                        types.SimpleNamespace(black=True, card="black", cancel=False,
                                              sel=[], kinds=[], building=None))
    norway.clear_modes(io)
    assert st.esc_held == 4 and w.building == "Barracks"
    monkeypatch.setattr(w, "shot", real)
    # the same while a building of ours may be selected and making units
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, game=600.0)
    ctx.io.key("1")
    w.sleep(1.0)
    st.making_until, w.black_until = w.t + 8.0, w.t + 5.0
    norway.clear_modes(ctx.io)
    assert st.esc_held == 2 and "esc" not in w.keys
    from PIL import Image as _Image                         # (and the real reader)
    black = _Image.new("RGB", (1920, 1080))
    monkeypatch.undo()
    assert live.unreadable(black) and live.unreadable(card_of(black))
    assert not live.unreadable(hud("hud_placing.jpg"))
    assert not live.unreadable(card_of(hud("hud_placing.jpg")))


WITH_REPAIR = REBUILD_JOBS + ("marines", "Barracks repair")


def repairs_of(w):
    return [o for o in w.orders if o[0] == "repair"]


def test_a_new_barracks_is_repaired_when_it_stands_and_after_the_enemy_was_at_it(monkeypatch):
    """The owner, 5 December 2026: "Should ... a new Barracks [be]
    repaired?" "Yes." Whether a building is damaged is not read; what is
    known is that the enemy has been at it. The rebuilt Barracks gets one
    repair order when it stands (built with the enemy about, as the first
    one came down under fire): one SCV alone, R, and a click on it once
    the card shows the order asking for its target. Later the board sees
    the enemy by it: no SCV is sent into his fire; 10 s after the board
    last saw him there, one SCV is sent again. The job stays to watch."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 90, names=WITH_REPAIR)
    assert "Norway: our Barracks is rebuilt." in st.to_say and st.barracks_new
    (what, who, tile), = repairs_of(w)
    bx, by = st.at["Barracks"]
    assert len(who) == 1 and w.units[who[0]]["kind"] == "scv"
    assert abs(tile[0] - bx) <= 2 and abs(tile[1] - by) <= 1.5
    assert jobs.by_name["Barracks repair"].state != "done"
    run_jobs(w, jobs, ctx, 30, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 1                          # (nothing more: no enemy seen)
    st.board.enemy = [(bx, by)] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 20, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 1                          # (not into his fire)
    assert sum("the board sees the enemy by the new Barracks" in l for l in w.lines) == 1
    st.board.enemy = []
    gone_at = w.t
    run_jobs(w, jobs, ctx, 30, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 2
    again = next(l for l in w.lines if "an SCV is to repair it" in l)
    assert "no enemy seen by the new Barracks for 10 s" in again
    assert st.esc_held == 0 and w.touched == []


def test_a_new_barracks_is_not_repaired_while_an_scv_builds(monkeypatch):
    """While one SCV builds, the SCVs' key is given no order (the game
    halts a building whose SCV is given another): the repair that is due
    after the enemy was at the new Barracks waits until the Starport
    being rebuilt stands."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    run_jobs(w, jobs, ctx, 90, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 1
    st.drop_key, st.drop_count, st.drop_stage = "5", 3, "done"
    w.money = 2800
    w.destroy("Starport")
    while not w.when("started", "Starport"):
        run_jobs(w, jobs, ctx, 0.5, names=WITH_REPAIR)
        assert w.t < 200
    bx, by = st.at["Barracks"]
    st.board.enemy = [(bx, by)] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 3, names=WITH_REPAIR)
    st.board.enemy = []
    run_jobs(w, jobs, ctx, 40, names=WITH_REPAIR)
    assert not w.when("stands", "Starport") and len(repairs_of(w)) == 1
    assert st.repaired == 0 and w.halted == []
    while not w.when("stands", "Starport"):
        run_jobs(w, jobs, ctx, 0.5, names=WITH_REPAIR)
        assert len(repairs_of(w)) == 1 and w.t < 400
    run_jobs(w, jobs, ctx, 60, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 2 and w.halted == []
    assert "Norway: our Starport is rebuilt." in st.to_say


def test_the_first_barracks_is_repaired_once_as_before_and_its_job_ends(monkeypatch):
    """The Barracks of the opening (not a rebuilt one): one repair order,
    by repair_barracks as before, and the job is done; the enemy seen by
    it later changes nothing."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=150)
    st.repaired = 0                     # (the helper's world begins with it repaired)
    jobs.start(jobs.by_name["Barracks repair"], "not repaired yet")
    run_jobs(w, jobs, ctx, 60, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 1 and not st.barracks_new
    assert jobs.by_name["Barracks repair"].state == "done"
    st.board.enemy = [st.at["Barracks"]] * norway.ENEMY_THERE
    run_jobs(w, jobs, ctx, 10, names=WITH_REPAIR)
    st.board.enemy = []
    run_jobs(w, jobs, ctx, 30, names=WITH_REPAIR)
    assert len(repairs_of(w)) == 1


def half_built(monkeypatch, after=15.0):
    """A Barracks being rebuilt, `after` seconds into its building."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    while not w.when("started", "Barracks"):
        run_jobs(w, jobs, ctx, 0.5)
        assert w.t < 60
    run_jobs(w, jobs, ctx, after)
    assert st.rebuild["Barracks"].stage == "building" and "Barracks" in w.unfinished
    return m, w, st, jobs, ctx


def right_clicks_on(w, st, kind):
    """The right-clicks that fell on a building's footprint (its tile, in
    the view of the time is the World's: read off its record)."""
    return [f for f in w.finishes if f[0] == kind]


def test_a_building_whose_scv_died_is_finished_by_another_scv(monkeypatch):
    """The owner, 5 December 2026: "A building left half-built because its
    SCV died is left as it is. Should another SCV finish it?" "Yes." The
    Barracks' SCV is killed 15 s into its building. The looks past its
    build time find only Cancel on its card, twice (6 s and 16 s past):
    building has stopped. The SCV that is left is selected alone by its
    key and right-clicked onto the building's place; it takes up the
    work, the Barracks stands, and that is said. The building is never
    selected to do this (the World fails an Esc or a key with one being
    built selected), and it is not placed again."""
    m, w, st, jobs, ctx = half_built(monkeypatch)
    builder = w.builders["Barracks"]
    w.kill(builder)
    assert w.halted == ["Barracks"] and w.groups["9"] == [1 - builder]
    run_jobs(w, jobs, ctx, 150)
    (kind, scv, at), = right_clicks_on(w, st, "Barracks")
    assert scv == 1 - builder
    looks = [t for k, t in w.touched if k == "Barracks" and t < at]
    assert len(looks) == norway.FINISH_LOOKS
    assert any("has stopped (2 looks past its build time showed only Cancel): SCV 1 of 1 "
               "on key 9 right-clicked onto it to finish it (1 of 2)" in l for l in w.lines)
    assert w.when("stands", "Barracks") and len(w.when("placed", "Barracks")) == 1
    assert st.to_say[-1] == "Norway: our Barracks is rebuilt."
    assert "Barracks" in st.landed and st.esc_held == 0
    for kind, t in w.touched:                               # let go by a number key
        assert [k for k, kt in w.key_times if kt > t][0].isdigit()
    assert w.halted == ["Barracks"]                         # (the SCV sent was given no
                                                            # other order while it built)


def test_a_building_whose_scv_was_taken_off_it_is_finished(monkeypatch):
    """Its SCV alive but given another order (the game halts the building
    then): the same sign, and one of the two SCVs finishes it (the one
    that did not build it is picked first, alone out of the two on the
    key)."""
    m, w, st, jobs, ctx = half_built(monkeypatch)
    builder = w.builders["Barracks"]
    w.sel = [builder]
    w.click(*norway.live.mm_point(*norway.DEPOTS_AT), button="right")
    assert w.halted == ["Barracks"]
    run_jobs(w, jobs, ctx, 150)
    (kind, scv, at), = right_clicks_on(w, st, "Barracks")
    assert scv != builder
    assert any("SCV" in l and "of 2 on key 9 right-clicked onto it" in l for l in w.lines)
    assert w.when("stands", "Barracks") and st.to_say[-1] == "Norway: our Barracks is rebuilt."
    assert len(w.when("placed", "Barracks")) == 1 and st.esc_held == 0


def test_an_scv_sent_to_a_building_that_is_only_late_does_no_harm(monkeypatch):
    """A building whose SCV is at work but slower than reckoned shows the
    same sign. The SCV sent does nothing to it (in the game it walks up
    to it); the building stands by its own SCV, and is found standing at
    a later look. One SCV sent, none after."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.BUILD = dict(w.BUILD, Barracks=70.0)
    run_jobs(w, jobs, ctx, 130)
    assert len(right_clicks_on(w, st, "Barracks")) == 1 and w.halted == []
    assert st.to_say[-1] == "Norway: our Barracks is rebuilt." and st.esc_held == 0


def test_with_no_scv_left_the_half_built_building_is_given_up_and_never_cancelled(monkeypatch):
    """Both SCVs dead: their key shows none, at every asking. Given up and
    said after its askings; the building is not cancelled and stays
    guarded."""
    m, w, st, jobs, ctx = half_built(monkeypatch)
    for i in list(w.groups["9"]):
        w.kill(i)
    r = st.rebuild["Barracks"]
    while r.stage != "given up":
        run_jobs(w, jobs, ctx, 1.0, names=REBUILD_JOBS)
        assert w.t < 400
    assert r.why == "left unfinished" and r.finishes == 0
    assert st.to_say[-1] == "Norway: cannot rebuild our Barracks: left unfinished."
    assert "Barracks" in w.unfinished and norway.guarded(st, w.t)
    assert any("no SCV sent to finish the Barracks (no-scv" in l for l in w.lines)


def test_a_second_scv_is_sent_when_the_first_did_not_finish_it(monkeypatch):
    """The SCV sent is killed on its way: a whole build time (and its
    walk) later the building still shows only Cancel, and the other SCV
    is sent, by a right-click a little off the first (a unit in front
    takes a click). That one finishes it."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    sx, sy = norway.SCV_WAIT
    w.units.append(dict(kind="scv", x=sx + 1.2, y=sy, busy=0.0, inside=False))
    w.groups["9"].append(len(w.units) - 1)
    st.scv_count = 3
    while not w.when("started", "Barracks"):
        run_jobs(w, jobs, ctx, 0.5)
    run_jobs(w, jobs, ctx, 15)
    w.kill(w.builders["Barracks"])
    while not w.finishes:
        run_jobs(w, jobs, ctx, 0.5)
        assert w.t < 200
    first = w.finishes[0]
    w.kill(first[1])                                        # (on its way)
    run_jobs(w, jobs, ctx, 250)
    assert len(w.finishes) == 2 and w.finishes[1][1] != first[1]
    a = [c for c in w.clicks if c[2] == "right"][-2:]
    assert a[0][:2] != a[1][:2]
    assert w.when("stands", "Barracks") and st.to_say[-1] == "Norway: our Barracks is rebuilt."
    assert st.esc_held == 0


def test_a_building_left_half_built_is_guarded_for_as_long_as_it_is_there(monkeypatch):
    """The fourth review: the SCV killed, the Barracks stays half built
    for good (here it cannot be finished either: the SCVs sent to it,
    since the owner's answer of 5 December 2026, do nothing for it).
    After its looks the rebuild gives up ("left unfinished");
    the site was kept one build time more and then dropped: its spot was
    no longer a building's, its orange panels were men again, and a job's
    box on it and Esc cancelled it. A building once seen unfinished on
    its card is now kept until it is seen standing, or the board has
    shown no building of ours there at every look for GONE_HOLD. The
    SCVs may repair again once its time is up. It is not cancelled."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    tile, _ = w.unfinished["Barracks"]
    w.unfinished["Barracks"] = (tile, 1e9)                  # (never finished)
    while r.stage != "given up":
        run_jobs(w, jobs, ctx, 1.0, names=REBUILD_JOBS)
        assert w.t < 400
    assert r.why == "left unfinished"
    assert any("is left as it is, unfinished" in l for l in w.lines)
    run_jobs(w, jobs, ctx, 300.0, names=REBUILD_JOBS + ("let go",), every=2.0)
    assert norway.guarded(st, w.t) and "Barracks" in w.unfinished
    assert r.spot in norway.rebuild_spots(st) and norway.builder_near(st, r.spot)
    assert not norway.scvs_held(io, st)                     # (its SCV is not building)
    io.key("1")
    w.sleep(1.0)
    view = norway.look(io, *r.spot)
    x, y = norway.on_view(r.spot[0], r.spot[1], view)
    norway.boxed(io, (x - 100, y - 80, x + 100, y + 80))    # (another job's box)
    assert w.building == "Barracks"
    w.sleep(0.8)
    norway.clear_modes(io)                                  # (the World fails on an Esc)
    assert st.esc_held == 2
    # the view's rectangle over the spot, or one look without our colour
    # (the minimap's own bars): nothing is concluded
    st.board.view_over = True
    for _ in range(30):
        w.sleep(1.0)
        assert norway.guarded(st, w.t)
    st.board.view_over, st.board.hidden = False, True
    for _ in range(int(norway.GONE_HOLD) - 2):
        w.sleep(1.0)
        assert norway.guarded(st, w.t)
    st.board.hidden = False
    assert norway.guarded(st, w.t)                          # (ours again: from the start)
    st.board.hidden = True
    assert norway.guarded(st, w.t)
    w.sleep(norway.GONE_HOLD + 5)                           # (two looks far apart are
    assert norway.guarded(st, w.t)                          # not every look for its hold)
    st.board.hidden = False
    assert norway.guarded(st, w.t)
    # destroyed: none of our colour at every look for GONE_HOLD
    del w.unfinished["Barracks"]
    w.building = None
    began = w.t
    while norway.guarded(st, w.t):
        w.sleep(1.0)
        assert w.t - began < 60
    assert norway.GONE_HOLD <= w.t - began < norway.GONE_HOLD + 2
    assert r.spot not in norway.rebuild_spots(st)


def test_a_building_the_minimap_shows_but_no_click_takes_is_guarded_as_long_too(monkeypatch):
    """The same by another way: no click on the new Barracks takes it,
    the minimap shows a building of ours there, and after six looks the
    rebuild gives up ("not seen"). It may be there half built: it is kept
    as one seen unfinished is."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    w.unfinished["Barracks"] = (w.unfinished["Barracks"][0], 1e9)
    real, silent = w.click, [True]

    def click(x, y, button="left"):
        tx, ty = w._tile(x, y)
        if not (silent[0] and button == "left" and y <= 760 and
                abs(tx - r.spot[0]) <= 2 and abs(ty - r.spot[1]) <= 1.5):
            real(x, y, button)
    w.click = click
    while r.stage != "given up":
        run_jobs(w, jobs, ctx, 1.0, names=REBUILD_JOBS)
        assert w.t < 400
    assert r.why == "not seen"
    silent[0] = False
    w.sleep(300.0)
    assert norway.guarded(st, w.t) and r.spot in norway.rebuild_spots(st)
    io.key("1")
    w.sleep(1.0)
    view = norway.look(io, *r.spot)
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))
    assert w.building == "Barracks"
    w.sleep(0.8)
    norway.clear_modes(io)                                  # (the World fails on an Esc)
    assert st.esc_held == 2


def test_a_site_is_kept_as_long_as_the_looks_may_take_and_as_it_is_seen(monkeypatch):
    """The sites' own rules, each undone once by the fourth review without
    a test failing: a site seen under construction again is kept at least
    until the new time, never less than it had; one that had run out is
    written down again; and a building placed is kept through the six
    looks after its build time (the SCV here comes 20 s late, the minimap
    shows nothing, and the rebuild's turns are not given: 10 s after the
    first look was due the stage says nothing and the site alone guards)."""
    st = norway.State()
    norway.site_placed(st, "Barracks", "build", (10.0, 10.0), 100.0)
    norway.site_seen(st, "Barracks", "build", (10.0, 10.0), 50.0)
    assert st.sites[0][3] == 100.0
    norway.site_seen(st, "Barracks", "build", (10.0, 10.0), 200.0)
    assert st.sites[0][3] == 200.0 and len(st.sites) == 1
    assert norway.guarded(st, 150.0) and not norway.guarded(st, 201.0)
    assert st.sites == []
    norway.site_seen(st, "Barracks", "build", (10.0, 10.0), 300.0)
    assert [s[:4] for s in st.sites] == [["Barracks", "build", (10.0, 10.0), 300.0]]
    assert norway.guarded(st, 250.0)
    norway.site_seen(st, "Starport", "tower", (20.0, 10.0), 400.0)
    assert norway.guarded(st, 399.0) and not norway.guarded(st, 401.0)
    norway.site_seen(st, "Starport", "tower", (20.0, 10.0), 400.0, unfinished=True)
    assert norway.guarded(st, 401.0)                        # (seen unfinished: kept)
    norway.site_stands(st, "Starport", "tower")
    assert not norway.guarded(st, 401.0)

    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, lost=("Barracks",))
    w.walk = 60.0                                           # (far later than reckoned)
    st.board.hidden = True
    io = ctx.io
    run_jobs(w, jobs, ctx, 0.5, names=())
    r = st.rebuild["Barracks"]
    while not any("the Barracks did not start" in l for l in w.lines):
        run_jobs(w, jobs, ctx, 0.5, names=REBUILD_JOBS)
        assert w.t < 60
    while "Barracks" not in w.unfinished:
        w.sleep(0.5)                                        # (no turn of the rebuild's)
    assert r.stage == "money"
    stands = w.unfinished["Barracks"][1]
    reckoned = r.walk_until + norway.REBUILD["Barracks"]["build"] + norway.BUILT_SLACK
    w.sleep(stands - 3.0 - w.t)                             # (no turn of the rebuild's)
    assert w.t > reckoned + 8 and "Barracks" in w.unfinished
    assert norway.guarded(st, w.t)
    tile, _ = w.unfinished["Barracks"]
    io.key("1")
    w.sleep(1.0)
    view = norway.look(io, tile[0] + 2.0, tile[1] + 1.5)
    io.click(*norway.on_view(tile[0] + 2.0, tile[1] + 1.5, view))
    assert w.building == "Barracks"
    w.sleep(0.8)
    norway.clear_modes(io)
    assert st.esc_held == 2


def test_an_esc_held_back_is_followed_by_a_let_go_whatever_the_rebuild_s_stage(monkeypatch):
    """The fourth review: after a rebuild given up its job has ended, and
    an Esc held back was never followed by the let-go: the building
    stayed selected and every Esc was held, the one that closes a window
    of the game's too. The let-go has its own job now: due after any held
    Esc, with a rebuild given up, and with none at all."""
    m, w, st, jobs, ctx = barracks_being_built(monkeypatch)
    io, r = ctx.io, st.rebuild["Barracks"]
    w.unfinished["Barracks"] = (w.unfinished["Barracks"][0], 1e9)
    norway.give_up(ctx, "Barracks", r, "left unfinished")
    assert not jobs.can_run(jobs.by_name["Barracks rebuild"], ctx)
    view = norway.look(io, *r.spot)
    io.click(*norway.on_view(r.spot[0], r.spot[1], view))
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.esc_held == 2 and st.unfinished_selected and w.building == "Barracks"
    job = jobs.by_name["let go"]
    assert jobs.can_run(job, ctx)
    keys = len(w.keys)
    jobs.give_turn(job, ctx)
    assert w.building is None and w.sel and not st.unfinished_selected
    assert not jobs.can_run(job, ctx)
    assert w.keys[keys:] == [norway.SCV_KEY]                # (a key of ours, no Esc)
    window = types.SimpleNamespace()
    monkeypatch.setattr(live, "window_open", lambda pic: pic is window)
    keys = len(w.keys)
    assert norway.window_closed(io, window, st)             # (its Esc goes through)
    assert w.keys[keys:] == ["esc"]
    # no rebuild at all: the job is due all the same
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, game=600.0)
    st.unfinished_selected = True
    assert not st.rebuild and jobs.can_run(jobs.by_name["let go"], ctx)
    jobs.give_turn(jobs.by_name["let go"], ctx)
    assert w.sel and not st.unfinished_selected
    # with no key that shows units (and none of ours to be seen) it is
    # tried again later and later
    w.groups["9"], w.groups["1"], w.sel = [], [], []
    none_to_box(w)
    st.unfinished_selected = True
    gaps = []
    for _ in range(6):
        jobs.give_turn(jobs.by_name["let go"], ctx)
        gaps.append(round(st.let_go_next - w.t))
        w.t = st.let_go_next
    assert gaps == [2, 4, 8, 16, 30, 30] and st.unfinished_selected


def test_a_destroyed_barracks_is_counted_when_no_key_shows_units(monkeypatch):
    """The fourth review: a read that showed no building was counted only
    when a key of ours had shown units after it. With the SCVs and the
    army dead none does, and a destroyed Barracks was never read as lost."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=2800, game=600.0)
    io = ctx.io
    w.groups["9"], w.groups["1"] = [], []
    w.sel = []
    w.destroy("Barracks")
    for k in range(norway.LOST_READS):
        w.sleep(3.0)
        st.trained_at = -1e9
        assert norway.train_marines(io, m, st, "pic", 0.0) == 0
        assert st.no_building["Barracks"] == k + 1
    assert norway.barracks_lost(types.SimpleNamespace(st=st)) is not None


def test_a_full_queue_is_read_off_real_pictures():
    """Two pictures from the recordings held (the bottom panel): the
    Starport with five Dropships queued and the Barracks with five
    marines. The unit's button is gone (the first button empty), the
    rally point and Cancel are drawn: not a building's own buttons to the
    reader the marines and the Dropships use, and only Cancel to the
    guard; live.full_queue_shown tells it. A depot being placed (only
    Cancel), an SCV, its build menu, a marine and nothing selected are
    none."""
    import os
    for name in ("hud_starport_full_queue.jpg", "hud_barracks_full_queue.jpg"):
        pic = hud(name)
        assert not live.building_card(pic) and live.placing_shown(card_of(pic))
        assert live.cancel_shown(pic) and live.full_queue_shown(pic)
        assert not live.full_queue_shown(card_of(pic))      # (needs the whole screen)
    for name in ("hud_placing.jpg", "hud_scv_idle.jpg", "hud_build_menu.jpg",
                 "hud_marine.jpg", "hud_two_scvs.jpg", "hud_dropship.jpg"):
        assert not live.full_queue_shown(hud(name)), name
    empty = Image.open(os.path.join(os.path.dirname(__file__), "data",
                                    "foes_turret_trial43.jpg"))
    assert not live.full_queue_shown(empty)


def full_queues(monkeypatch):
    """Norway at home in the BuildWorld, its Barracks' and its Starport's
    queues full (five each, none out for a long time: no supply)."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    w.marine_time = 1e6
    w.marine_queue = [w.t + 1e6 * (k + 1) for k in range(5)]
    w.queue = [w.t + 1e6 * (k + 1) for k in range(5)]
    st.drop_key = "3"
    return m, w, st, jobs, ctx


@pytest.mark.parametrize("lag", [0.0, 0.3])
def test_a_full_queue_is_not_a_building_lost(monkeypatch, lag):
    """The fourth review (in the build before step 7b.5 too): a Barracks
    or a Starport with five in its queue shows none of its own buttons.
    The marines' click and the Dropships' key took that for "no building
    there", and three such reads running for the building lost: no more
    marines or Dropships, and since step 7b.5 an SCV sent to build
    another. It is the building, with its queue full: not a miss, nothing
    ordered, the count of misses started again, and it is let go by a
    key of ours, never by Esc (the World fails on an Esc that cancels a
    unit). A building destroyed is still counted."""
    m, w, st, jobs, ctx = full_queues(monkeypatch)
    io = ctx.io
    w.lag, w.lag_buildings = lag, True
    st.no_building.update(Barracks=2, Starport=2)
    for _ in range(norway.LOST_READS + 1):
        w.sleep(3.0)
        st.trained_at, keys = -1e9, len(w.keys)
        assert norway.train_marines(io, m, st, "pic", 0.0) == 0
        assert "m" not in w.keys[keys:] and "esc" not in w.keys[keys + 2:]
        assert w.building is None and w.sel                 # (let go by a key)
        assert st.no_building["Barracks"] == 0
        w.sleep(1.0)
        norway.clear_modes(io)
        w.sleep(3.0)
        keys = len(w.keys)
        assert norway.order_dropships(io, st, 5, quiet=True) == 0
        assert "d" not in w.keys[keys:] and "esc" not in w.keys[keys + 2:]
        assert w.building is None and w.sel
        assert st.no_building["Starport"] == 0 and st.drop_queued == norway.DROP_BATCH
        w.sleep(1.0)
        norway.clear_modes(io)
    assert len(w.marine_queue) == 5 and len(w.queue) == 5   # (none cancelled)
    c = types.SimpleNamespace(st=st)
    assert norway.starport_lost(c) is None and norway.barracks_lost(c) is None
    assert sum("queue is full" in l for l in w.lines) == 2 * (norway.LOST_READS + 1)
    w.destroy("Barracks")
    w.destroy("Starport")
    for k in range(norway.LOST_READS):
        w.sleep(3.0)
        st.trained_at = -1e9
        assert norway.train_marines(io, m, st, "pic", 0.0) == 0
        assert norway.order_dropships(io, st, 5, quiet=True) == 0
        assert st.no_building["Barracks"] == st.no_building["Starport"] == k + 1
    assert norway.starport_lost(c) and norway.barracks_lost(c)


def test_a_full_queue_shown_later_than_waited_for_is_not_a_miss_either(monkeypatch):
    """The building's card answered later than it is waited for, and its
    queue is full: it comes up while our units' keys are read. Not a
    read without the building, as its own buttons shown late are not."""
    m, w, st, jobs, ctx = full_queues(monkeypatch)
    io = ctx.io
    io.key("1")
    w.sleep(1.0)
    w.lag, w.lag_buildings = 1.0, True
    for _ in range(norway.LOST_READS):
        w.sleep(3.0)
        st.trained_at = -1e9
        assert norway.train_marines(io, m, st, "pic", 0.0) == 0
        w.sleep(3.0)
        assert norway.order_dropships(io, st, 5, quiet=True) == 0
        assert w.building is None and w.sel
    assert not st.no_building.get("Barracks") and not st.no_building.get("Starport")
    assert len(w.marine_queue) == 5 and len(w.queue) == 5


@pytest.mark.parametrize("lag", [0.0, 0.3, 0.6])
def test_a_building_whose_queue_was_just_filled_is_let_go_by_a_key_that_holds_units(
        monkeypatch, lag):
    """The fourth review: after an order the building is left by a key of
    ours; the first key was taken to have done it whenever the card then
    read "not a building", which a full queue reads as. Five ordered, the
    queue is full, and with the army's key empty (all aboard) the
    building stayed selected: the next Esc cancelled a unit. An empty
    first button after the key says nothing: Move is waited for, and then
    our units are selected by a key read once the panel shows them. With
    no key at all, every Esc is held back while the building is selected,
    and the let-go's job tries again."""
    m, w, st, jobs, ctx = rebuild_world(monkeypatch, money=5000, game=600.0)
    io = ctx.io
    w.lag, w.lag_buildings = lag, True
    w.marine_time, w.build_time = 1e6, 1e6
    st.drop_key = "3"
    w.groups["1"] = []                                      # (the army all aboard)
    st.trained_at = -1e9
    assert norway.train_marines(io, m, st, "pic", 0.0) == 5
    assert len(w.marine_queue) == 5 and w.building is None and w.kinds() == ["scv", "scv"]
    w.sleep(1.0)
    norway.clear_modes(io)
    assert norway.order_dropships(io, st, 5, quiet=True) == 5
    assert len(w.queue) == 5 and w.building is None and w.sel
    w.sleep(1.0)
    norway.clear_modes(io)                                  # (the World fails on an Esc
    assert len(w.marine_queue) == 5 and len(w.queue) == 5   # that cancels a unit)
    w.groups["9"], w.queue = [], w.queue[:2]                # (no key holds units now)
    w.sleep(3.0)
    assert norway.order_dropships(io, st, 3, quiet=True) == 3
    assert w.building == "Starport" and st.unfinished_selected
    assert any("every Esc is held back while it may be selected and making units"
               in l for l in w.lines)
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.esc_held == 2 and len(w.queue) == 5
    w.queue = w.queue[:3]                                   # (its own buttons show again)
    w.sleep(1.0)
    norway.clear_modes(io)
    assert st.esc_held == 4 and len(w.queue) == 3
    w.groups["9"] = [0, 1]                                  # (and a key holds units again)
    w.t = max(w.t, st.let_go_next)
    assert jobs.can_run(jobs.by_name["let go"], ctx)
    assert st.left_until > w.t
    jobs.give_turn(jobs.by_name["let go"], ctx)
    assert w.building is None and w.sel and not st.unfinished_selected
    assert st.left_until < w.t                              # (let go: no Esc held any more)
    keys = len(w.keys)
    norway.clear_modes(io)
    assert w.keys[keys:] == ["esc", "esc"] and st.esc_held == 4


def test_the_minerals_reading_starts_again_at_a_reading_that_cannot_be_read(monkeypatch):
    """Two rules of the minerals' read that the fourth review undid without
    a test failing: the number must have stood for MINERALS_SAME (not
    just be read twice), and a reading that cannot be read starts the
    count again, as a different number does."""
    from eyes import numbers
    w = World([])
    reads = []
    monkeypatch.setattr(numbers, "read_minerals",
                        lambda pic: (reads.append(w.t), 2150)[1])
    assert norway.minerals_read(w) == 2150
    assert reads[-1] - reads[0] >= norway.MINERALS_SAME > 0 and len(reads) >= 3
    began = w.t                         # (unreadable in the middle: from the start)
    gap = (began + 0.1, began + 0.2)
    monkeypatch.setattr(numbers, "read_minerals",
                        lambda pic: None if gap[0] <= w.t < gap[1] else 2150)
    assert norway.minerals_read(w) == 2150
    assert w.t >= gap[1] + norway.MINERALS_SAME
    began = w.t                         # (never readable: tried for MINERALS_MOST)
    monkeypatch.setattr(numbers, "read_minerals", lambda pic: None)
    assert norway.minerals_read(w) is None and w.t - began >= norway.MINERALS_MOST


def test_a_click_on_the_minimap_is_not_waited_for_as_a_selecting_click(monkeypatch):
    """A left click on the minimap selects nothing: it moves the view, or
    it is a mode's click (a rally point, an attack sent there). The guard
    neither keeps its time as a selecting click's nor takes it for a
    click that may have selected a building: with a building guarded, A,
    a click on the minimap and Esc, Esc cost no wait, and a look leaves
    the time of the last selecting input as it was."""
    w, st, jobs, ctx, io, (x, y) = on_the_new_barracks(monkeypatch, 0.3)
    r = st.rebuild["Barracks"]
    at = st.selected_at
    norway.look(io, *r.spot)
    assert st.selected_at == at
    io.key("a")
    w.sleep(0.5)
    io.click(*live.mm_point(100, 100))                      # (the attack's click)
    assert w.mode is None and st.mode_ours and not st.mode_clicked
    began, keys = w.t, len(w.keys)
    norway.clear_modes(io)
    assert w.keys[keys:] == ["esc", "esc"] and w.t - began < 0.3
    assert norway.on_minimap(*live.mm_point(0, 0)) and norway.on_minimap(*live.mm_point(255, 191))
    assert not norway.on_minimap(x, y) and not norway.on_minimap(*norway.LAND_BUTTON)


def test_a_tower_far_slower_than_reckoned_is_guarded_until_it_stands(monkeypatch):
    """A Control Tower seen being built is guarded as a building left
    half built is: the tower here takes two minutes longer than reckoned
    (the rebuild gives it up after its six looks, "left unfinished"),
    and for as long as it is being built every Esc is checked: the
    Starport's key, and Esc, Esc after it, are held back. (The looks'
    notes of the site were undone by the fourth review without a test
    failing.) Once the Starport is destroyed the site is done with."""
    m, w, st, jobs, ctx = starport_lost_world(monkeypatch, tower=False)
    io = ctx.io
    w.tower_build = norway.TOWER_BUILD + 120
    while "c" not in w.keys:
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS)
        assert w.t < 200
    began = w.t
    while w.addon_until is not None:
        assert norway.guarded(st, w.t), w.t - began
        run_jobs(w, jobs, ctx, 1, names=REBUILD_JOBS + ("let go",))
        if w.addon_until is not None and int(w.t - began) % 20 == 0:
            held = st.esc_held
            io.key(norway.KEYS["Starport"])                 # (another job's key)
            w.sleep(0.8)
            norway.clear_modes(io)                          # (the World fails on an Esc)
            assert st.esc_held == held + 2
    assert w.t - began > norway.TOWER_BUILD + 100 and w.port_tower
    assert st.rebuild["Starport"].why == "left unfinished" and w.keys.count("c") == 1
    assert norway.guarded(st, w.t)                          # (never seen standing)
    w.destroy("Starport")
    began = w.t
    while norway.guarded(st, w.t):
        w.sleep(1.0)
        assert w.t - began < 60
