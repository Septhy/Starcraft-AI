"""What both countries' air needs (the owner, 11 December 2026: Norway
"needs to control its air similar to Russia").

Moved here out of bot/trial.py, where it was written for Russia's
Scouts, as the owner's standing rule has it (shared code is moved into
a module both use, not copied): how a fleet's place is asked of the
game (one aircraft picked, Ctrl+C, the view read), the trade by a
fleet (who of his would be in the fight, the fight played out by
bot/trade.py, the step back), an ally's ping on the minimap, and an
ally's colour on the minimap that may be its air. This module knows no
country: the kind of our aircraft, where home is and what a gun is are
given by the caller.

Russia's own (its Scouts' keys and counts, the massing place, the
hits, the dogfight) is in bot/trial.py; Norway's in bot/norway_air.py.
"""
from eyes import live
from bot import trade as trades


# ------------------------------------------------ where a fleet is
def screen_to_map(sx, sy, camera):
    """The map point shown at a screen pixel (on_screen turned round)."""
    return (camera[0] + (sx - live.CENTRE[0]) / live.ZOOM,
            camera[1] + (sy - live.CENTRE[1]) / live.ZOOM)


# (One aircraft picked by its small picture, then Ctrl+C, puts that one in
# the middle of the view, to half a tile: Russia's plan, phase 1.)
CENTRED_AT = (966, 424)        # screen point Ctrl+C puts the picked unit on


def view_centred_on(xy):
    """The camera (as live.on_screen takes it) of the view Ctrl+C gives
    with the unit at map point `xy` selected: that unit at CENTRED_AT."""
    return (xy[0] - (CENTRED_AT[0] - live.CENTRE[0]) / live.ZOOM,
            xy[1] - (CENTRED_AT[1] - live.CENTRE[1]) / live.ZOOM)


# ------------------------------------------------ the trade by a fleet
# (The owner, 29 November 2026: a fight is taken when the bot thinks it
# wins the trade, and left when it does not, to wait for another
# opening. What stands by the numbers is in bot/trial.py, above its
# reflex, and in docs/adaptive-plan.md, phase 3c.)
TRADE_TAKE = 1.2               # what he would lose for what we would: to go in
TRADE_KEEP = 1.0               # and to stay in
TRADE_LOOKS = 2                # looks running that agree before backing off
TRADE_HOLD = 4.0               # seconds the fleet then waits for another opening
TRADE_MARGIN = 2               # tiles beyond a unit's own reach it counts in a fight
MEN_SHOOT_AIR = 0.7            # of his men on the screen, the share that shoot at
                               # what flies (marines, not Firebats): a proposal
UNTYPED_NEAR = 60              # screen pixels: a patch of his colour this near
                               # a unit the eyes named is that unit
ENGAGE = 9                     # tiles round the fleet where enemies are fought


def enemy_at(seen, guns, cam, point, gun_kind, others=()):
    """{kind: how many} of the enemy that would be in a fight with the
    fleet at a screen point: his fighters, Battlecruisers and men read
    off the picture, each within its own reach of it and a margin (of
    his men only those that shoot at what flies); patches of an enemy's
    colour the eyes named nothing at (`others`: Italy's men, for one)
    counted as men too; and his turrets and bunkers seen standing (map
    points; `gun_kind(g)` names one "turret" or "bunker") within their
    reach. Men are counted only where the camera sees them, never from
    the minimap (the owner, 4 December 2026: "don't count men from mini
    map dots")."""
    tile, out = live.TILE_PX, {}
    near_men = (trades.unit("marine")["air"][4] + TRADE_MARGIN) * tile
    men = 0
    if seen is not None:
        # (his fighters on the screen are Germany's: Messerschmitts)
        for kind, count in (("messerschmitt", seen.fighters_near),
                            ("battlecruiser", seen.ships_near)):
            out[kind] = count(point[0], point[1],
                              (trades.unit(kind)["air"][4] + TRADE_MARGIN) * tile)
        men = seen.men_near(point[0], point[1], near_men)
    named = [(x, y) for x, y, *_ in (seen.flyers + seen.bodies + seen.soldiers + seen.machines)] \
        if seen is not None else []
    men += sum(1 for x, y in others
               if (x - point[0]) ** 2 + (y - point[1]) ** 2 <= near_men ** 2
               and not any((x - a) ** 2 + (y - b) ** 2 <= UNTYPED_NEAR ** 2 for a, b in named))
    out["marine"] = int(round(men * MEN_SHOOT_AIR))
    if cam is not None and guns:
        x, y = screen_to_map(point[0], point[1], cam)
        for g in guns:
            kind = gun_kind(g)
            reach = (trades.unit(kind)["air"][4] + TRADE_MARGIN) * 32
            if (g[0] - x) ** 2 + (g[1] - y) ** 2 <= reach ** 2:
                out[kind] = out.get(kind, 0) + 1
    return {k: n for k, n in out.items() if n}


def enemy_middle(seen, cam, point, reach=ENGAGE):
    """Where the enemy near a screen point stands, on the map (his
    fighters, ships and men within `reach` tiles of it); None if none."""
    if seen is None or cam is None:
        return None
    reach = reach * live.TILE_PX
    pts = [(x, y) for x, y, _ in seen.flyers + seen.bodies + seen.soldiers
           if (x - point[0]) ** 2 + (y - point[1]) ** 2 <= reach ** 2]
    if not pts:
        return None
    return screen_to_map(sum(p[0] for p in pts) / len(pts),
                         sum(p[1] for p in pts) / len(pts), cam)


def air_trade(scouts, theirs, focus=(), hidden=0.0, kind="scout", name="Scouts"):
    """(what he would lose for what we would, in words) for a fight of
    our aircraft (`scouts` of them, of the kind `kind` in bot/trade.py;
    `name`: what the log calls them) with `theirs` taken now."""
    ours = {kind: max(int(scouts or 0), 0)}
    if not ours[kind]:
        return 0.0, f"no {name} of ours"
    if not theirs and not hidden:
        return 99.0, "nothing of his there"
    r = trades.engage(ours, theirs, focus, unseen=hidden)
    return trades.ratio(r), trades.words(ours, theirs, r)


def shot_at_for_nothing(scouts, theirs, focus=(), hidden=0.0, kind="scout"):
    """True when the fleet stands under his fire and the fight would kill
    nothing on either side: his guns alone by it, and nothing of his for
    the Scouts to shoot. The trade calls that even (1.0), since the hurt
    to a hull is no loss (the owner, 5 December 2026), and an even trade
    is stayed in; but here there is no trade to be had, and staying only
    wears the hulls down until Scouts do die. So the fleet steps back
    from it as it did while the hull's hurt counted (kept so on 11
    December 2026 until the owner says otherwise)."""
    scouts = max(int(scouts or 0), 0)
    if not scouts or not (theirs or hidden):
        return False
    shoots = hidden or any(n and trades.unit(k).get("air") for k, n in theirs.items())
    if not shoots:
        return False
    r = trades.engage({kind: scouts}, theirs, focus, unseen=hidden)
    return r["ours"] <= 0 and r["theirs"] <= 0


def away_from(fleet_xy, enemy_xy, tiles, home):
    """A map point `tiles` from the fleet, away from the enemy and toward
    `home` (Russia's massing place, Norway's camp; half each); toward
    home alone when the enemy's place is not known."""
    fx, fy = fleet_xy
    hx, hy = home[0] - fx, home[1] - fy
    d = (hx * hx + hy * hy) ** 0.5 or 1.0
    hx, hy = hx / d, hy / d
    if enemy_xy is not None:
        ax, ay = fx - enemy_xy[0], fy - enemy_xy[1]
        e = (ax * ax + ay * ay) ** 0.5
        if e > 0:
            hx, hy = (hx + ax / e) / 2, (hy + ay / e) / 2
            d = (hx * hx + hy * hy) ** 0.5 or 1.0
            hx, hy = hx / d, hy / d
    return fx + hx * tiles * 32, fy + hy * tiles * 32


# ------------------------------------------------ an ally's ping
def yellow_on_minimap(picture):
    """The drawn minimap's bright yellow pixels (Spain's colour, and a
    ping)."""
    import numpy as np
    d = live.DRAWN
    a = np.asarray(picture.convert("RGB")).astype(int)[
        d["top"]:d["top"] + d["height"], d["left"]:d["left"] + d["width"]]
    ys, xs = np.nonzero((a[..., 0] > 200) & (a[..., 1] > 200) & (a[..., 2] < 120))
    return set(zip(xs.tolist(), ys.tolist()))


PING_LEAST = 24                # new yellow minimap pixels that make a ping
PING_SIDE = (8, 45)            # minimap pixels: how wide the ping's square is
PING_HOLLOW = 0.6              # at most this share of its box is yellow
PING_EDGE = 0.8                # at least this share of it on the box's edge
PING_BAR = (7, 25)             # a bar: at most this thick, at least this long


def find_ping(picture, base, with_kind=False):
    """Where a ping is on the minimap (map pixels), or None. A ping is a
    hollow yellow square (the repository owner's recording): new yellow,
    joined up, about as wide as tall, empty inside. Spain's units are
    yellow too but are dots and blobs; the lines a ping starts with sweep
    across the whole map and are not a square yet."""
    from collections import deque
    new = {p for p in yellow_on_minimap(picture)
           if not any((p[0] + i, p[1] + j) in base
                      for i in (-1, 0, 1) for j in (-1, 0, 1))}
    seen, best, bars = set(), None, []
    for p in new:
        if p in seen:
            continue
        part, todo = [], deque([p])
        seen.add(p)
        while todo:
            c, r = todo.popleft()
            part.append((c, r))
            for i in (-2, -1, 0, 1, 2):
                for j in (-2, -1, 0, 1, 2):
                    q = (c + i, r + j)
                    if q in new and q not in seen:
                        seen.add(q)
                        todo.append(q)
        xs, ys = [q[0] for q in part], [q[1] for q in part]
        w, h = max(xs) - min(xs) + 1, max(ys) - min(ys) + 1
        if min(w, h) <= PING_BAR[0] and max(w, h) >= PING_BAR[1]:
            # one of the four bars a ping starts with
            bars.append(("v" if h > w else "h", (min(xs) + max(xs)) / 2,
                         (min(ys) + max(ys)) / 2))
            continue
        if not (PING_SIDE[0] <= w <= PING_SIDE[1] and
                PING_SIDE[0] <= h <= PING_SIDE[1]):
            continue
        if max(w, h) > 1.5 * min(w, h) or len(part) > PING_HOLLOW * w * h:
            continue                    # not square, or filled in
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        edge = sum(1 for c, r in part if min(c - x0, x1 - c, r - y0, y1 - r) <= 5)
        if edge < PING_EDGE * len(part) or len(part) < PING_LEAST:
            continue                    # not an outline: units, not a ping
        if best is None or len(part) > best[0]:
            best = (len(part), ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
    if best:
        at = live.from_drawn(*best[1])
        return (at, "square") if with_kind else at
    # the start of a ping: two upright bars and two lying ones closing
    # in on it from all sides; it is between them
    ups = sorted(b[1] for b in bars if b[0] == "v")
    flats = sorted(b[2] for b in bars if b[0] == "h")
    if len(ups) >= 2 and len(flats) >= 2:
        at = live.from_drawn((ups[0] + ups[-1]) / 2, (flats[0] + flats[-1]) / 2)
        return (at, "bars") if with_kind else at
    return None


def ping_seen(ask, picture, clock, settle):
    """Called on every look while a ping is awaited (`ask`: a dict with
    the minimap's yellow when it was asked for, "base"): yellow on the
    minimap that was not there then is the ping, and its place is put
    in ask["at"]. `clock()`: the time now; `settle`: seconds the bars a
    ping starts with are given to become the square."""
    if ask is None or ask.get("at") is not None or picture is None:
        return
    found = find_ping(picture, ask["base"], with_kind=True)
    now = clock()
    if found is None:
        if ask.get("bars") and now - ask["bars"][1] >= settle:
            ask["at"] = ask["bars"][0]  # the square never showed: the bars'
        return
    at, kind = found
    if kind == "square":
        ask["at"] = at                  # the square: exactly where it is
    elif not ask.get("bars"):
        ask["bars"] = (at, now)         # the bars: wait a moment for the square


# ------------------------------------------------ an ally's air on the minimap
def _land():
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(live.data_path("land.png")).convert("L")) > 127


def flying_groups(a, b, land):
    """Of one side's minimap pixels at two looks a moment apart (`a`,
    then `b`), what may be its air: over the sea (`land`: the land's
    picture), and what moved between the looks (buildings do not move).
    Groups, the biggest first."""
    sea = {p for p in a if 0 <= p[1] < land.shape[0] and 0 <= p[0] < land.shape[1]
           and not land[p[1], p[0]]}
    moved = (a ^ b) & b
    moved = {p for p in b if any((p[0] + i, p[1] + j) in moved
                                 for i in (-2, 0, 2) for j in (-2, 0, 2))}
    groups = [g for g in live.clusters(sea | moved, 12, 12) if len(g) >= 2]
    return sorted(groups, key=len, reverse=True)
