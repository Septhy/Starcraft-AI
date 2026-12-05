"""What the enemy has on the game screen, read from one picture.

The repository owner, after Russia's trial 45: the air "lacks a sense of
what the enemy has" where it flies, and holds back while red
Battlecruisers hang over the fight with no marines under them and no
fighters beside them. Until then the bot saw only patches of enemy
colour, all alike, and asked the model every six seconds for the rest.

This reads, in under a tenth of a second:

- Battlecruisers: their hull carries solid blocks of the owner's paint,
  three or four squares in a row and a wide panel. Blood is the same red
  but lace, men wear two small pads, a tank has one or two panels.
- Men: small bright patches of the enemy's colour that are not blood.
- Fighters (Germany's gold Scouts): the pods carry the owner's paint,
  rimmed with the Scout's own gold. Paint with gold lying right against
  it is a Scout; a building's red panel, a striped turret, a wreck on
  fire, a tank and a man have paint and may have yellow near, but none
  on the rim. Our own Scouts carry brown, and blood under them is not
  solid.
- Tanks, Germany's and Italy's: a pale hull, one large patch of paint
  (the turret's collar) and the yellow grille beside it.

Measured on every third picture of three games for the ships: trial 45,
Battlecruisers read in 23 pictures, every reading true; trial 43, in
three, all true; trial 44, none (none were in view). A pack of enemy
fighters and a striped turret, read as ships at first, have no row of
pods and are left out.

Measured for the fighters and tanks on five games' recordings. Fitted
on every fourth picture (1,921), every body of paint near either rule
sorted by eye (304 of them): fighters, 68 of 78 Scout bodies read and
none of the 145 other red things; Germany's tanks, 12 of 23, and none
of the 200 other red things; Italy's tanks, 33 of 45, and none of the
36 other blue things. Then
tried on the pictures in between (1,920, not used for the fitting):
61 bodies read as Scouts, 60 of them Scouts and one a Dragoon (a gold
walker of Germany's, which shoots at aircraft too); 9 of Germany's
tanks read, all tanks; 30 of Italy's, 28 of them tanks and two a
building with blue panels. All of it on the recorder's pictures (JPEG);
the bot's own screenshots are lossless, and no game has yet been played
with this reading.

What has been seen too seldom to read, and what has never been seen, is
listed in docs/eyes-notes.md.
"""
import numpy as np

from eyes import live

PAINT = {                       # the paint each Axis side's machines carry
    "red": lambda R, G, B: (R > 105) & (G < 50) & (B < 50) & (R > 3 * G) & (R > 3 * B),
}
BLOCK_LEAST = 56                # pixels of paint that make a solid block
BLOCK_FILL = 0.5                # of its box filled: blood and stripes fall short
BLOCK_MOST = 60                 # screen pixels a block is wide or tall at most
SHIP_REACH = (130, 95)          # screen pixels from a body's middle its blocks lie
SHIP_BLOCKS = 4                 # blocks that make a Battlecruiser
SHIP_PAINT = 600                # pixels of paint in them
SHIP_SQUARES = 3                # of them square, the row along the hull
SHIP_MANY = (6, 900, 3)         # or this many blocks, this much paint, this many large
SHIP_EACH = 900                 # pixels of paint to one ship, where several overlap
ROW_SPAN = (24, 68)             # screen pixels from the first pod of a row to the third
ROW_OFF = 5                     # and how far the middle one may stand off their line
SHIP_BOX = (120, 90)            # screen pixels from a ship's middle that are its own
# A ship's paint sits on its hull, steel plates of a cool, violet grey; a
# crowd of his men carries as much paint on dark armour (Norway's trial
# 61, Finland: some 25 of his men read as one Battlecruiser in four
# pictures of five). Counted in the window round each body's middle, on
# all 753 bodies the rules above take in the 29,630 pictures held (in 531
# of them): crowds of men 0 to 139 (the most on a beacon's blue glow; 101
# and 104 for two with a row of pods), turrets at most 137, the map's
# buildings at most 148, the map's wrecks 0 to 40, an explosion 102;
# Battlecruisers 189 and more with the row (189 and 206 for bodies whose
# middle falls on a building beside them), 691 and more without it. Any
# floor from 105 to 189 reads the same. The plates are no test for his
# other machines, which carry the same grey: packs of his Scouts 1 to 937,
# a factory up to 1,096, packs of his tanks 1,154 to 3,518 (the
# reference recording, at Berlin); NO_ROW_HULL and CRESCENT keep most of
# them out.
HULL_WINDOW = (80, 60)          # screen pixels round a body's middle its hull is looked for in
HULL_LEAST = 160                # hull pixels there that make a Battlecruiser
NO_ROW_HULL = 600               # and those that make one of a body without the row:
                                # ships 691 and more; packs of his Scouts over a
                                # building 296 to 509, a factory 533 (three other
                                # factories, 635 to 1,096, are still read)
CRESCENT = (64, 120, 18, 8)     # a tank's red dome seen from the side ends in a flat
                                # crescent: its pixels (least, most), how wide at
                                # least and how tall at most
TANK_PACK = 2                   # crescents that make a body a pack of his tanks: 28
                                # of the 38 tank bodies sorted by eye at Berlin show
                                # two or more, and three packs of his Scouts; of the
                                # 381 bodies read as ships in pictures with a row,
                                # none shows more than one (one Battlecruiser seen
                                # from behind, in a picture without a row, shows two)
MAN_LEAST = 16                  # bright pixels that make a man's patch
MAN_PIXELS = 150                # bright pixels to one man, where a patch is large
BLOOD_WINDOW = 24               # screen pixels round a patch looked at for blood
BLOOD_DARK = 300                # dark red pixels there: a splash of blood
BLOOD_GREY = 25                 # unless this much metal grey is there too

# Machines told by the paint they carry. Every number below was fitted to
# bodies sorted by eye on recorder pictures (JPEG, quality 70).
PURE = {                        # a side's paint with nothing else that colour:
    # Germany's red: blood has more green in it (20 to 40; paint under 18)
    "red": lambda R, G, B: (R > 100) & (G < 18) & (B < 22),
    # Italy's blue: along the line from black to (12, 72, 204); a beacon's
    # cyan and a pale hull's bluish grey lie off it
    "blue": lambda R, G, B: (B > 70) & (10 * R < 3 * B) & (20 * G < 11 * B),
}
SIDE = {"red": "Germany", "blue": "Italy"}
BODY_LEAST = 24                 # pixels of solid paint that make a block worth grouping
BODY_REACH = (55, 45)           # screen pixels from a body's middle its blocks lie
BODY_WINDOW = (50, 42)          # screen pixels round a body's middle it is judged in
RIM = 4                         # screen pixels from the paint that count as its rim
FIGHTER = {                     # a gold Scout: this much solid paint, this much
    "red": {"solid": 140, "gold": 50, "rim": 10},   # gold, and gold on the rim
}
FIGHTER_GOLD = 170              # gold to one Scout, where several overlap (counted
                                # by eye on eight pictures: right to within one)
TANK = {                        # solid paint; pale hull at least; the yellow
                                # grille; the largest block (the collar), how
                                # tall and how filled at least; blocks at most.
                                # (A Starport's red stripe is long and thin; a
                                # Factory's panels are more paint than a tank
                                # carries; a bunker has no grille.)
    "red": {"solid": (170, 380), "hull": 220, "gold": (6, 60), "big": (60, 150),
            "tall": 8, "fill": 0.42, "blocks": 4},
    # blue is a looser colour: more of it is counted on the same tank, in
    # more blocks; the blue pips of a selected unit's shield bar are flat
    "blue": {"solid": (160, 640), "hull": 150, "gold": (5, 60), "big": (76, 290),
             "tall": 8, "fill": 0.0, "blocks": 99},
}


def _view(screen):
    l, t, r, b = live.GAME_AREA
    return np.asarray(screen.crop((l, t, r, b)).convert("RGB")).astype(np.int16)


def _parts(m):
    """Connected parts of a mask, as (rows, columns) lists."""
    h, w = m.shape
    seen = np.zeros_like(m)
    out = []
    for y0, x0 in zip(*np.nonzero(m)):
        if seen[y0, x0]:
            continue
        stack, py, px = [(y0, x0)], [], []
        seen[y0, x0] = True
        while stack:
            y, x = stack.pop()
            py.append(y)
            px.append(x)
            for v, u in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= v < h and 0 <= u < w and m[v, u] and not seen[v, u]:
                    seen[v, u] = True
                    stack.append((v, u))
        out.append((py, px))
    return out


def blocks(screen, colour="red", view=None):
    """Solid blocks of one side's paint: (pixels, x, y, wide, tall, fill),
    screen points. The picture is halved, a pixel kept where three of its
    four were paint: lace (blood) goes, blocks stay."""
    a = _view(screen) if view is None else view
    m = PAINT[colour](a[..., 0], a[..., 1], a[..., 2])
    m[:240, :400] = False               # the kills list
    h, w = m.shape
    q = m[:h - h % 2, :w - w % 2].reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3)) >= 3
    l, t = live.GAME_AREA[:2]
    out = []
    for py, px in _parts(q):
        n = len(py) * 4
        if n < BLOCK_LEAST:
            continue
        y0, y1, x0, x1 = min(py), max(py), min(px), max(px)
        wide, tall = (x1 - x0 + 1) * 2, (y1 - y0 + 1) * 2
        x, y = l + x0 + x1 + 1, t + y0 + y1 + 1
        if wide > BLOCK_MOST or tall > BLOCK_MOST or n / (wide * tall) < BLOCK_FILL \
                or live.on_hud(x, y, 16):
            continue
        out.append((n, int(x), int(y), int(wide), int(tall), n / (wide * tall)))
    return out


def _row(grp):
    """True if three of a body's square blocks stand in a row, evenly
    spaced: the pods along a Battlecruiser's hull, whichever way it
    faces. A pack of enemy fighters and a striped turret, which carry as
    much paint in as many blocks, have no such row (trials 43 and 44)."""
    sq = [b for b in grp if 80 <= b[0] <= 280 and b[5] >= 0.55
          and 0.55 <= b[3] / b[4] <= 1.8]
    for i, a in enumerate(sq):
        for c in sq[i + 1:]:
            span = ((c[1] - a[1]) ** 2 + (c[2] - a[2]) ** 2) ** 0.5
            if not ROW_SPAN[0] <= span <= ROW_SPAN[1]:
                continue
            for b in sq:
                if b is a or b is c:
                    continue
                d1 = ((a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5
                d2 = ((b[1] - c[1]) ** 2 + (b[2] - c[2]) ** 2) ** 0.5
                if min(d1, d2) < 12 or max(d1, d2) > 1.6 * min(d1, d2):
                    continue
                off = abs((c[1] - a[1]) * (a[2] - b[2])
                          - (a[1] - b[1]) * (c[2] - a[2])) / span
                if off <= ROW_OFF:
                    return True
    return False


def _plates(R, G, B):
    """A Battlecruiser's hull plates: a lit grey with a cool, violet cast
    (blue above red, green nearer red than blue). A beacon's glow, a
    Scout's flare and Italy's paint are too blue to be grey; ground,
    buildings, the wrecks and men's armour are not blue enough."""
    d = B - R
    return (B >= 90) & (d >= 20) & (10 * d <= 3 * B) & (5 * (G - R) <= 3 * d)


def hull(view, x, y):
    """Pixels of a Battlecruiser's hull plates in the window round a
    screen point (`view`: the game view as _view gives it)."""
    l, t = live.GAME_AREA[:2]
    u, v = int(x) - l, int(y) - t
    w = view[max(0, v - HULL_WINDOW[1]):max(0, v + HULL_WINDOW[1]),
             max(0, u - HULL_WINDOW[0]):max(0, u + HULL_WINDOW[0])]
    return int(_plates(w[..., 0], w[..., 1], w[..., 2]).sum())


def _crescents(grp):
    """The flat crescents among a body's blocks: the lower rims of tanks'
    red domes (CRESCENT)."""
    least, most, wide, tall = CRESCENT
    return sum(1 for b in grp if least <= b[0] <= most and b[3] >= wide and b[4] <= tall)


def ships(screen, skip=(), found=None, view=None):
    """Battlecruisers on the screen: (x, y, how many) for each body of
    them (ships that overlap read as one body). A picture holds ships
    when one body shows the row of pods; then every body with a ship's
    blocks and paint, and the hull round them, is counted (ships fly
    together, and a row is lost where two overlap or the picture is
    soft), one without the row only with a full hull round it
    (NO_ROW_HULL). A pack of his tanks (TANK_PACK crescents) is no ship
    and shows none. Bodies within a `skip` circle (x, y, radius: our own
    buildings' lamps, the map's wrecks) are left out, but one there with
    the hull and the row still shows that ships are in the picture."""
    left = sorted(blocks(screen, view=view) if found is None else found, key=lambda b: -b[0])
    out, sure = [], False
    while left:
        grp = [left.pop(0)]
        grew = True
        while grew:
            grew = False
            paint = sum(b[0] for b in grp)
            cx = sum(b[1] * b[0] for b in grp) / paint
            cy = sum(b[2] * b[0] for b in grp) / paint
            for b in left[:]:
                if abs(b[1] - cx) <= SHIP_REACH[0] and abs(b[2] - cy) <= SHIP_REACH[1]:
                    grp.append(b)
                    left.remove(b)
                    grew = True
        paint = sum(b[0] for b in grp)
        cx = sum(b[1] * b[0] for b in grp) / paint
        cy = sum(b[2] * b[0] for b in grp) / paint
        squares = sum(1 for b in grp if 90 <= b[0] <= 260 and b[5] >= 0.6
                      and 0.6 <= b[3] / b[4] <= 1.7)
        large = sum(1 for b in grp if b[0] >= 90)
        ship = (len(grp) >= SHIP_BLOCKS and paint >= SHIP_PAINT
                and squares >= SHIP_SQUARES) or \
            (len(grp) >= SHIP_MANY[0] and paint >= SHIP_MANY[1]
             and large >= SHIP_MANY[2])
        if not ship:
            continue
        if view is None:
            view = _view(screen)
        held = hull(view, cx, cy)
        if held < HULL_LEAST or _crescents(grp) >= TANK_PACK:
            continue                    # paint with no hull round it (his men), or his tanks
        row = _row(grp)
        if any((cx - x) ** 2 + (cy - y) ** 2 <= r * r for x, y, r in skip):
            sure = sure or row          # (left out, but ships are here)
            continue
        if not row and held < NO_ROW_HULL:
            continue                    # (his Scouts over a building)
        sure = sure or row
        out.append((int(cx), int(cy), max(1, int(round(paint / SHIP_EACH)))))
    return out if sure else []


def _points(m, least, k=4):
    """Middles of a mask's patches (cells of k pixels joined): (pixels, x, y)."""
    h, w = m.shape
    g = m[:h - h % k, :w - w % k].reshape(h // k, k, w // k, k).sum(axis=(1, 3))
    l, t = live.GAME_AREA[:2]
    out = []
    for py, px in _parts(g > 0):
        n = int(sum(g[y, x] for y, x in zip(py, px)))
        if n < least or max(py) - min(py) < 1:   # one cell tall: a bar
            continue
        out.append((n, l + (sum(px) / len(px) + 0.5) * k, t + (sum(py) / len(py) + 0.5) * k))
    return out


def men(screen, bodies=(), skip=(), view=None):
    """The enemy's men: small bright patches of his colour that are not
    blood, nor the paint of a ship already read, nor inside a `skip`
    circle. (x, y, how many) each; a large patch is several."""
    a = _view(screen) if view is None else view
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    bright = (R > 200) & (G < 60) & (B < 60)
    bright[:240, :400] = False
    grey = (np.abs(R - G) < 25) & (np.abs(G - B) < 25) & (R > 110)
    dark = (R > 70) & (R < 200) & (G < 50) & (B < 50) & (R > 2 * G + 30)
    l, t = live.GAME_AREA[:2]
    out = []
    for n, x, y in _points(bright, MAN_LEAST):
        if live.on_hud(x, y, 16):
            continue
        if any(abs(x - sx) <= SHIP_BOX[0] and abs(y - sy) <= SHIP_BOX[1]
               for sx, sy, _ in bodies):
            continue
        if any((x - cx) ** 2 + (y - cy) ** 2 <= r * r for cx, cy, r in skip):
            continue
        u, v, w = int(x - l), int(y - t), BLOOD_WINDOW
        box = (slice(max(0, v - w), v + w), slice(max(0, u - w), u + w))
        if int(dark[box].sum()) > BLOOD_DARK and int(grey[box].sum()) < BLOOD_GREY:
            continue                    # a splash of blood
        out.append((int(x), int(y), max(1, int(round(n / MAN_PIXELS)))))
    return out


def _gold(R, G, B):
    """A Scout's gold (and a grille's yellow); fire is redder."""
    return (R > 150) & (G > 100) & (B < 110) & (R - B > 70) & (G - B > 40) & (R - G < 45)


def _hull(R, G, B):
    """The pale grey of a tank's hull, a bunker's dome, a ship's plates."""
    return (R > 150) & (np.abs(R - G) < 22) & (np.abs(G - B) < 28) & (np.abs(R - B) < 36)


def _solid(m):
    """A mask at half size, a pixel kept where three of its four were set."""
    h, w = m.shape
    return m[:h - h % 2, :w - w % 2].reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3)) >= 3


def _grown(m, k):
    out = m.copy()
    for _ in range(k):
        g = out.copy()
        g[1:] |= out[:-1]
        g[:-1] |= out[1:]
        g[:, 1:] |= out[:, :-1]
        g[:, :-1] |= out[:, 1:]
        out = g
    return out


def paint_bodies(screen, colour="red", ships=(), skip=(), view=None):
    """Bodies of one side's paint that are no part of a ship already read:
    for each, where it is and what lies in the window round it. A list of
    dicts: x, y (screen), blocks, paint (in them), big (the largest block:
    its pixels), tall and fill (that block's height and how full its box
    is), and in the window: solid (paint), gold, rim (gold against the
    paint), hull (pale grey)."""
    a = _view(screen) if view is None else view
    m = PURE[colour](a[..., 0], a[..., 1], a[..., 2])
    m[:240, :400] = False               # the kills list
    l, t = live.GAME_AREA[:2]
    found = []
    for py, px in _parts(_solid(m)):
        n = len(py) * 4
        if n < BODY_LEAST:
            continue
        x, y = l + min(px) + max(px) + 1, t + min(py) + max(py) + 1
        if live.on_hud(x, y, 16) or any(
                abs(x - sx) <= SHIP_BOX[0] and abs(y - sy) <= SHIP_BOX[1]
                for sx, sy, _ in ships):
            continue
        wide, tall = (max(px) - min(px) + 1) * 2, (max(py) - min(py) + 1) * 2
        found.append((n, int(x), int(y), int(tall), n / (wide * tall)))
    left = sorted(found, key=lambda b: -b[0])
    out = []
    while left:
        grp = [left.pop(0)]
        grew = True
        while grew:
            grew = False
            paint = sum(b[0] for b in grp)
            cx = sum(b[1] * b[0] for b in grp) / paint
            cy = sum(b[2] * b[0] for b in grp) / paint
            for b in left[:]:
                if abs(b[1] - cx) <= BODY_REACH[0] and abs(b[2] - cy) <= BODY_REACH[1]:
                    grp.append(b)
                    left.remove(b)
                    grew = True
        paint = sum(b[0] for b in grp)
        x = int(sum(b[1] * b[0] for b in grp) / paint)
        y = int(sum(b[2] * b[0] for b in grp) / paint)
        if any((x - cx) ** 2 + (y - cy) ** 2 <= r * r for cx, cy, r in skip):
            continue
        u, v = x - l, y - t
        w = a[max(0, v - BODY_WINDOW[1]):v + BODY_WINDOW[1],
              max(0, u - BODY_WINDOW[0]):u + BODY_WINDOW[0]]
        R, G, B = w[..., 0], w[..., 1], w[..., 2]
        gold = _gold(R, G, B)
        h, ww = gold.shape
        solid = np.zeros((h, ww), dtype=bool)
        q = _solid(PURE[colour](R, G, B))
        solid[:q.shape[0] * 2, :q.shape[1] * 2] = np.repeat(np.repeat(q, 2, axis=0), 2, axis=1)
        out.append({"x": x, "y": y, "blocks": len(grp), "big": grp[0][0], "paint": paint,
                    "tall": grp[0][3], "fill": grp[0][4],
                    "solid": int(solid.sum()), "gold": int(gold.sum()),
                    "rim": int((_grown(solid, RIM) & ~solid & gold).sum()),
                    "hull": int(_hull(R, G, B).sum())})
    return out


def is_fighter(body, colour="red"):
    """A gold Scout carrying this side's paint."""
    f = FIGHTER.get(colour)
    return bool(f) and body["solid"] >= f["solid"] and body["gold"] >= f["gold"] \
        and body["rim"] >= f["rim"]


def is_tank(body, colour="red"):
    """A tank: the collar's patch of paint on a pale hull, the yellow
    grille beside it, and nothing of a Scout's gold on the paint's rim."""
    k = TANK.get(colour)
    if not k or is_fighter(body, colour):
        return False
    return k["solid"][0] <= body["solid"] <= k["solid"][1] and body["hull"] >= k["hull"] \
        and k["gold"][0] <= body["gold"] <= k["gold"][1] \
        and k["big"][0] <= body["big"] <= k["big"][1] and body["tall"] >= k["tall"] \
        and body["fill"] >= k["fill"] and body["blocks"] <= k["blocks"]


def craft(screen, ships=(), skip=(), view=None):
    """The enemy's fighters and tanks on the screen: two lists, fighters
    as (x, y, how many) and tanks as (x, y, how many, whose). Scouts that
    overlap read as one body; how many it holds is judged by its gold,
    each pixel of it given to one body only."""
    a = _view(screen) if view is None else view
    l, t = live.GAME_AREA[:2]
    fighters, tanks = [], []
    counted = np.zeros(a.shape[:2], dtype=bool)
    for colour in PURE:
        for b in paint_bodies(screen, colour, ships if colour == "red" else (), skip, a):
            if is_fighter(b, colour):
                u, v = b["x"] - l, b["y"] - t
                box = (slice(max(0, v - BODY_WINDOW[1]), v + BODY_WINDOW[1]),
                       slice(max(0, u - BODY_WINDOW[0]), u + BODY_WINDOW[0]))
                w = a[box]
                gold = _gold(w[..., 0], w[..., 1], w[..., 2]) & ~counted[box]
                counted[box] = True
                fighters.append((b["x"], b["y"],
                                 max(1, int(round(int(gold.sum()) / FIGHTER_GOLD)))))
            elif is_tank(b, colour):
                tanks.append((b["x"], b["y"], 1, SIDE[colour]))
    return fighters, tanks


class Reading:
    """What one picture shows of the enemy."""

    def __init__(self, bodies=(), soldiers=(), flyers=(), machines=()):
        self.bodies, self.soldiers = list(bodies), list(soldiers)
        self.flyers, self.machines = list(flyers), list(machines)

    @property
    def ships(self):
        return sum(k for _, _, k in self.bodies)

    @property
    def men(self):
        return sum(k for _, _, k in self.soldiers)

    @property
    def fighters(self):
        return sum(k for _, _, k in self.flyers)

    @property
    def tanks(self):
        return sum(m[2] for m in self.machines)

    def men_near(self, x, y, reach):
        return sum(k for mx, my, k in self.soldiers
                   if (mx - x) ** 2 + (my - y) ** 2 <= reach * reach)

    def ships_near(self, x, y, reach):
        return sum(k for sx, sy, k in self.bodies
                   if (sx - x) ** 2 + (sy - y) ** 2 <= reach * reach)

    def fighters_near(self, x, y, reach):
        return sum(k for fx, fy, k in self.flyers
                   if (fx - x) ** 2 + (fy - y) ** 2 <= reach * reach)

    def text(self):
        out = f"{self.ships} Battlecruisers, {self.men} men"
        if self.flyers:
            out += f", {self.fighters} fighter{'' if self.fighters == 1 else 's'}"
        for side in sorted({m[3] for m in self.machines}):
            n = sum(m[2] for m in self.machines if m[3] == side)
            out += f", {n} tank{'' if n == 1 else 's'} of {side}'s"
        return out


def read(screen, skip=(), ship_skip=None):
    """Everything above from one picture. An empty reading for anything
    that is not a whole screen (a stand-in, in the tests). Nothing is read
    inside a `skip` circle (x, y, radius); no Battlecruiser inside a
    `ship_skip` one, which is `skip` unless given (Norway's drop zone
    leaves out the map's buildings for men, tanks and fighters, and only
    the map's wrecks for ships)."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(live.SCREEN):
        return Reading()
    a = _view(screen)
    bodies = ships(screen, skip if ship_skip is None else ship_skip,
                   blocks(screen, view=a), a)
    flyers, machines = craft(screen, bodies, skip, a)
    # a Scout's pods and a tank's collar are bright paint too: not men
    taken = [(x, y) for x, y, _ in flyers] + [(m[0], m[1]) for m in machines]
    soldiers = [m for m in men(screen, bodies, skip, view=a)
                if not any(abs(m[0] - x) <= BODY_WINDOW[0] and abs(m[1] - y) <= BODY_WINDOW[1]
                           for x, y in taken)]
    return Reading(bodies, soldiers, flyers, machines)
