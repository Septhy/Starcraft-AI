"""Trades: whether a fight is worth taking (the owner, 29 November 2026).

The owner's rule: a fight is not left because men die in it, nor taken
because the numbers look even. It is taken when the bot thinks it will
win the trade, what it kills being worth more than what it loses; when
it will not, it backs off and waits for another opening. One of the
enemy's Scouts is worth more than one of ours, and one of his
Battlecruisers more than four of ours; but numbers count: with 5 Scouts
against his 10, even one of his for one of ours cannot be had.

So a fight is judged by playing it out, quickly, in a small simulation:
the units on both sides (as the eyes count them), each kind with its hit
points, shields, armour and weapons, every shot after armour and the
damage type's share against the target's size, each side's fire on one
target at a time (ours in the order asked for, his on whatever of ours
is nearest to dying). It runs until one side is gone or the time is up,
and gives what each side lost, by the values below. Numbers count as in
a real fight: the larger side loses fewer, as it kills faster while it
is hit by fewer (5 Scouts against 10 lose all five for one or two of his;
a head count would have said one of his for two).

The numbers of each kind are this map's (its own unit settings, with the
game's cooldowns and reaches); the values are the owner's word, the rest
by price, kept by the owner (4 December 2026). What we lose is what of
ours dies and the hurt to the hulls of the rest; never the shields'
(the owner: "Shield should never count"). This module knows no country.
"""

FRAMES = 23.81                 # game frames to a real second (Fastest)

# damage types, by the target's size (the standard game)
SHARE = {"normal": {"small": 1.0, "medium": 1.0, "large": 1.0},
         "explosive": {"small": 0.5, "medium": 0.75, "large": 1.0},
         "concussive": {"small": 1.0, "medium": 0.5, "large": 0.25}}

# The kinds, with this map's numbers ("WWII Euro - AF 4.0": its unit
# settings in the map file, with each side's upgrades at the start, read
# 29 November 2026; the game's own cooldowns, reaches, hits and damage
# types, from its data files; the damage rule from the game's engine as
# OpenBW has it). hp, shields and the shields' own armour (Plasma
# Shields), armour on the hit points; a weapon: (damage, hits a shot,
# frames between shots, type, reach in tiles). "air" hits what flies,
# "ground" what stands. As each side fields them: our Scouts are
# Russia's, the men are Germany's and Norway's (their upgrades are the
# same), the rest Germany's. A Bunker shoots as the four Infantry inside
# it would, two tiles further. The map's names are in the comments.
UNITS = {
    # in the air
    "scout": dict(hp=220, shields=40, plasma=2, armour=5, size="large", flies=True,   # Light Fighter (Russia)
                  air=(22, 2, 22, "explosive", 4), ground=(12, 1, 30, "normal", 4)),
    "messerschmitt": dict(hp=200, shields=80, plasma=1, armour=5, size="large",       # German Messerschmitt
                          flies=True, air=(27, 2, 22, "explosive", 4),
                          ground=(14, 1, 30, "normal", 4)),
    "battlecruiser": dict(hp=850, shields=0, armour=5, size="large", flies=True,      # Battleship (Germany's)
                          air=(70, 1, 30, "normal", 6), ground=(64, 1, 30, "normal", 6)),
    "dropship": dict(hp=300, shields=0, armour=15, size="large", flies=True),         # Troop Transport
    # men (Germany's and Norway's)
    "marine": dict(hp=50, shields=0, armour=3, size="small",                          # Infantry
                   air=(16, 1, 15, "normal", 5), ground=(16, 1, 15, "normal", 5)),
    "elite marine": dict(hp=100, shields=0, armour=4, size="small",                   # Veteran Infantry
                         air=(18, 1, 15, "normal", 5), ground=(18, 1, 15, "normal", 5)),
    "flame": dict(hp=120, shields=0, armour=3, size="small", splash=1.5,              # Veteran Flame Infantry
                  ground=(40, 2, 22, "concussive", 1)),       # (three flames, two land)
    "heavy mg": dict(hp=90, shields=0, armour=5, size="medium",                       # Heavy MG Inf. (Germany)
                     air=(21, 1, 15, "explosive", 5), ground=(21, 1, 15, "explosive", 5)),
    "rifle soldier": dict(hp=50, shields=0, armour=4, size="small",                   # Rifle Soldier
                          air=(18, 1, 22, "concussive", 7), ground=(18, 1, 22, "concussive", 7)),
    "elite soldier": dict(hp=100, shields=0, armour=4, size="small",                  # Elite Soldier
                          air=(20, 1, 22, "concussive", 6), ground=(20, 1, 22, "concussive", 6)),
    "scv": dict(hp=30, shields=0, armour=0, size="small", ground=(4, 1, 15, "normal", 1)),   # Engineer
    # machines (Germany's)
    "dragoon": dict(hp=300, shields=0, armour=5, size="large",                        # German Medium Tank
                    air=(50, 1, 30, "explosive", 6), ground=(50, 1, 30, "explosive", 6)),
    "tank": dict(hp=450, shields=0, armour=3, size="large",                           # Combat Tank
                 ground=(49, 1, 37, "explosive", 7)),
    "light tank": dict(hp=320, shields=0, armour=6, size="medium",                    # German Light Tank
                       ground=(78, 1, 22, "concussive", 5)),
    # guns (buildings take no upgrades)
    "turret": dict(hp=500, shields=0, armour=2, size="large", building=True,          # Multi-Level Defense Turret
                   air=(40, 1, 15, "explosive", 7)),
    "bunker": dict(hp=500, shields=0, armour=5, size="large", building=True,          # Fortification
                   air=(16, 4, 15, "normal", 7), ground=(16, 4, 15, "normal", 7)),
}
MAP_CHANGES = {}               # kind -> another map's own numbers (none)
# (Yamato: every player has it researched and his Battleships start with
# the energy for one, but the owner, 4 December 2026: do not count it.)

# What a unit is worth, in our Scouts (the owner: one of his fighters more
# than one of ours, one of his Battlecruisers more than four of ours). The
# rest by their price against a Scout's 800 (this map's prices do not
# follow the owner's values: his Battleship costs 800); the owner, 4
# December 2026: "The current scoring of units should be good as it is".
VALUES = {
    ("ours", "scout"): 1.0, ("theirs", "messerschmitt"): 1.5,  # owner: more than 1
    ("theirs", "battlecruiser"): 5.0,                           # owner: more than 4
    ("ours", "dropship"): 0.75, ("ours", "marine"): 0.125,      # proposals (price)
    ("ours", "elite marine"): 0.06, ("ours", "rifle soldier"): 0.225,
    ("ours", "elite soldier"): 0.25, ("ours", "flame"): 0.19,
    ("theirs", "marine"): 0.125, ("theirs", "elite marine"): 0.06,
    ("theirs", "flame"): 0.19, ("theirs", "heavy mg"): 0.2,
    ("theirs", "rifle soldier"): 0.225, ("theirs", "elite soldier"): 0.25,
    ("theirs", "scv"): 0.125, ("theirs", "dragoon"): 0.22, ("theirs", "tank"): 1.25,
    ("theirs", "light tank"): 0.19, ("theirs", "turret"): 0.75, ("theirs", "bunker"): 1.0,
}
HULL_LOST = True               # the hurt to the hull of ours that live is a
                               # loss (a Scout's hull is not mended). Shields
                               # never are: they grow back (the owner, 4
                               # December 2026: "Shield should never count").
                               # Whether hull damage counts was asked the same
                               # day; it is kept until the owner says otherwise
EFFICIENCY = {"ours": 0.8, "theirs": 0.8}   # share of the fire that finds a
                                            # target, alike on both sides until
                                            # the games measure it (the owner:
                                            # ok, 4 December 2026)
STEP = 0.1                     # seconds a step of the simulation
SECONDS = 20.0                 # how long a fight is played out at most
LEAVE = 2.0                    # seconds ours are still under fire as they pull out,
                               # once nothing is left to shoot (or from the start)


def unit(kind):
    """A kind's numbers, with the map's changes."""
    u = dict(UNITS[kind])
    u.update(MAP_CHANGES.get(kind, {}))
    return u


def per_hit(damage, kind, target):
    """What one hit does to a target kind, by the game's rule: on its
    shields the whole hit less their own armour; on its hit points the
    hit less armour, then the damage type's share against its size; half
    a point at least. A unit's shields and hit points are one pool here,
    so the two are mixed by their sizes."""
    t = unit(target)
    on_hull = max(0.5, (damage - t["armour"]) * SHARE[kind][t["size"]])
    if not t["shields"]:
        return on_hull
    on_shields = max(0.5, damage - t.get("plasma", 0))
    part = t["shields"] / (t["hp"] + t["shields"])
    return part * on_shields + (1 - part) * on_hull


def per_second(attacker, target):
    """Damage a second of one `attacker` on one `target` (kinds); 0 if it
    cannot hit it. A shot comes every cooldown and half a frame (the game
    adds -1 to +2 frames at random)."""
    a, t = unit(attacker), unit(target)
    weapon = a.get("air") if t.get("flies") else a.get("ground")
    if not weapon:
        return 0.0
    damage, hits, cooldown, kind, _ = weapon
    return per_hit(damage, kind, target) * hits * FRAMES / (cooldown + 0.5) * a.get("splash", 1.0)


def value(side, kind):
    return VALUES.get((side, kind), 0.0)


def engage(ours, theirs, focus=(), seconds=SECONDS, unseen=0.0):
    """A fight taken now, played out: `ours` and `theirs` are {kind: how
    many}; ours shoot the kinds in `focus` first, in that order, then
    whatever else of his they can hit (never his buildings unless named);
    his shoot whatever of ours is nearest to dying; `unseen`: damage a
    second on ours from what the eyes cannot see. It lasts while ours
    have something to shoot (SECONDS at most), and then LEAVE seconds
    more under his fire as they pull out. His loss is the value of what
    of his dies; ours, of what of ours dies and of the hurt to the rest.
    Returns a dict: the value each side lost ("ours", "theirs"),
    how many of each kind were killed on each side, and how long it
    lasted."""
    def units(force):
        out = []
        for kind, n in force.items():
            u = unit(kind)
            out += [{"kind": kind, "hp": float(u["hp"] + u["shields"]),
                     "full": float(u["hp"] + u["shields"]),
                     "building": u.get("building", False)} for _ in range(int(n))]
        return out
    us, them = units(ours), units(theirs)
    order = list(focus) + sorted({u["kind"] for u in them if not u["building"]} - set(focus))
    lost = {"ours": {}, "theirs": {}}

    def targets():
        return [u for k in order for u in them if u["kind"] == k and u["hp"] > 0
                and (not u["building"] or k in focus)]

    def hit(side, pool, fire):
        for u in pool:
            if fire <= 0:
                break
            h = min(fire, u["hp"])
            u["hp"] -= h
            fire -= h
            if u["hp"] <= 0:
                lost[side][u["kind"]] = lost[side].get(u["kind"], 0) + 1
    t, left = 0.0, None
    while any(u["hp"] > 0 for u in us):
        if left is None and (t >= seconds or not targets()):
            left = t + LEAVE            # nothing to shoot: they pull out
        if left is not None and t >= left:
            break
        alive_us = [u for u in us if u["hp"] > 0]
        alive_them = [u for u in them if u["hp"] > 0]
        if left is None:                # ours: on one target at a time
            pool = targets()
            kind = pool[0]["kind"]
            hit("theirs", pool, sum(per_second(u["kind"], kind) for u in alive_us)
                * EFFICIENCY["ours"] * STEP)
        # his: on the one of ours nearest to dying
        fire = (sum(max(per_second(u["kind"], v["kind"]) for v in alive_us) for u in alive_them)
                * EFFICIENCY["theirs"] + unseen) * STEP
        hit("ours", sorted(alive_us, key=lambda u: u["hp"]), fire)
        t += STEP

    # what he loses is what dies (a ship hurt but alive is mended; the
    # bench found strikes that killed nothing called good for the hurt
    # alone); what we lose counts the hurt to the hulls of ours that live
    # too, as a Scout's hull is not mended and nothing gained under his
    # guns is still a loss, but never the shields' (they grow back)
    ours_lost = sum(value("ours", u["kind"]) * lost_share(u) for u in us)
    theirs_lost = sum(value("theirs", k) * n for k, n in lost["theirs"].items())
    return {"ours": ours_lost, "theirs": theirs_lost, "lost": lost, "seconds": round(t, 1)}


def lost_share(u):
    """How much of one of ours a fight cost: all of it if it died; else
    the hurt to its hull, as a share of the hull (the shields take the
    first of the hurt, as in the game, and are never a loss), or nothing
    without HULL_LOST."""
    if u["hp"] <= 0:
        return 1.0
    if not HULL_LOST:
        return 0.0
    k = unit(u["kind"])
    on_hull = max(0.0, (u["full"] - u["hp"]) - k["shields"])
    return min(1.0, on_hull / k["hp"]) if k["hp"] else 0.0


def ratio(result):
    """What they lose for what we lose (value); a large number when we
    lose nothing."""
    if result["ours"] <= 0:
        return 99.0 if result["theirs"] > 0 else 1.0
    return result["theirs"] / result["ours"]


def words(ours, theirs, result):
    """The fight in words, for the log: who against whom, and the trade."""
    def say(force):
        return ", ".join(f"{n} {k}" for k, n in force.items() if n) or "nothing"
    lost = lambda side: ", ".join(f"{n} {k}" for k, n in result["lost"][side].items()) or "none"
    return (f"{say(ours)} against {say(theirs)}: we would lose {lost('ours')} "
            f"({result['ours']:.1f}), they {lost('theirs')} ({result['theirs']:.1f})")
