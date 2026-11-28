"""What the enemy has on the game screen, read from one picture.

The repository owner, after Russia's trial 45: the air "lacks a sense of
what the enemy has" where it flies, and holds back while red
Battlecruisers hang over the fight with no marines under them and no
fighters beside them. Until now the bot saw only patches of enemy colour,
all alike, and asked the model every six seconds for the rest.

This reads, in a few hundredths of a second:

- Battlecruisers: their hull carries solid blocks of the owner's paint,
  three or four squares in a row and a wide panel. Blood is the same red
  but lace, men wear two small pads, a tank has one or two panels.
- Men: small bright patches of the enemy's colour that are not blood.

Enemy fighters are not read here (Germany flies gold Scouts like
Russia's own; told apart by their paint they were mistaken too often,
ours over blood for theirs): the model's look still names those.

Measured on every third picture of three games: trial 45,
Battlecruisers read in 23 pictures, every reading true; trial 43, in
three, all true; trial 44, none (none were in view). A pack of enemy fighters and a striped turret,
read as ships at first, have no row of pods and are left out.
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
MAN_LEAST = 16                  # bright pixels that make a man's patch
MAN_PIXELS = 150                # bright pixels to one man, where a patch is large
BLOOD_WINDOW = 24               # screen pixels round a patch looked at for blood
BLOOD_DARK = 300                # dark red pixels there: a splash of blood
BLOOD_GREY = 25                 # unless this much metal grey is there too


def _view(screen):
    l, t, r, b = live.GAME_AREA
    return np.asarray(screen.convert("RGB").crop((l, t, r, b))).astype(int)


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


def ships(screen, skip=(), found=None):
    """Battlecruisers on the screen: (x, y, how many) for each body of
    them (ships that overlap read as one body). A picture holds ships
    when one body shows the row of pods; then every body with a ship's
    blocks and paint is counted (ships fly together, and a row is lost
    where two overlap or the picture is soft). Bodies within a `skip`
    circle (x, y, radius: our own buildings' lamps) are left out."""
    left = sorted(blocks(screen) if found is None else found, key=lambda b: -b[0])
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
        if not ship or any((cx - x) ** 2 + (cy - y) ** 2 <= r * r for x, y, r in skip):
            continue
        sure = sure or _row(grp)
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


class Reading:
    """What one picture shows of the enemy."""

    def __init__(self, bodies=(), soldiers=()):
        self.bodies, self.soldiers = list(bodies), list(soldiers)

    @property
    def ships(self):
        return sum(k for _, _, k in self.bodies)

    @property
    def men(self):
        return sum(k for _, _, k in self.soldiers)

    def men_near(self, x, y, reach):
        return sum(k for mx, my, k in self.soldiers
                   if (mx - x) ** 2 + (my - y) ** 2 <= reach * reach)

    def ships_near(self, x, y, reach):
        return sum(k for sx, sy, k in self.bodies
                   if (sx - x) ** 2 + (sy - y) ** 2 <= reach * reach)

    def text(self):
        return f"{self.ships} Battlecruisers, {self.men} men"


def read(screen, skip=()):
    """Everything above from one picture. An empty reading for anything
    that is not a whole screen (a stand-in, in the tests)."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(live.SCREEN):
        return Reading()
    a = _view(screen)
    bodies = ships(screen, skip, blocks(screen, view=a))
    return Reading(bodies, men(screen, bodies, skip, view=a))
