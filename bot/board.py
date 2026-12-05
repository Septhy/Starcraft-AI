"""The situation board: one record of the game as the bot can know it.

The repository owner, 29 November 2026: both countries follow a script,
and when a step fails the bot does nothing useful from then on. The plan
(docs/adaptive-plan.md) starts with this: one record, brought up to date
every second or two from the pictures the bot takes anyway, of what we
have, where the enemy is, who holds each place, what is under attack and
what was last asked of us.

Phase 1: the board is read and written to the log, and nothing in play
reads it. A line every 15 seconds and a line at every change, so that a
game's log says what the bot believed, second by second.

A fact read off a picture changes only when two looks in a row agree, so
one bad picture (black, a window open, the view elsewhere) changes
nothing.

What it reads, all from one picture:

- the minimap, by each player's colour, counted inside every city's area
  (data/af40.json) and round it;
- the minerals and the supply;
- the enemy on the game screen where the view is (eyes/foes.py), when
  the minimap shows any of him in the view.

What the bot itself knows without looking (what is on its keys, which
step it is at, the allies' last word) is handed in by each country as
plain words (`facts`).
"""
import time

import numpy as np

from bot import schedule as timetable
from eyes import foes, live, numbers
from eyes.minimap import SLOT_COLOURS

EVERY = 1.5                     # seconds between looks at the minimap and numbers
QUICK = 0.5                     # seconds between quick looks (a board made with
                                # quick=True, Norway's): between its full looks,
                                # the enemy beside our buildings only, nothing else
ATTACK_HOLD = 1.5               # seconds over which every look must have agreed
                                # before the enemy is believed beside our buildings,
                                # or gone (with looks EVERY apart: two looks)
SEE_EVERY = 3.0                 # seconds between readings of the game screen
LINE_EVERY = 15.0               # seconds between the board's lines in the log
PRESENT = 3                     # minimap pixels of a colour in a place: it is there
AROUND = 12                     # minimap pixels from a city's area that still
                                # count as round it (a pixel is about 0.9 tiles)
NEAR_OURS = 5                   # minimap pixels from our buildings: an enemy
                                # this near is attacking them
ATTACK_LEAST = 4                # such pixels, not there at the start: an attack
FALL_WINDOW = 15.0              # seconds our men in a place are compared over
FALL_SHARE = 0.5                # this share of them gone, with the enemy there,
FALL_LEAST = 10                 # and at least this many pixels, and the supply
FALL_SUPPLY = 4                 # down by this much in that time (men who walk on
                                # or go aboard leave it as it was): we are losing there
SEEN_FRESH = 20.0               # seconds a reading of the game screen stays on the line
VIEW_LEAST = 2                  # enemy minimap pixels in the view: worth reading
TOP = 6                         # places named on a line, the fullest first
COLOUR_REACH = 45               # how far a minimap pixel may be from a player's colour
BEACON = 3                      # minimap pixels round a beacon's middle that are its
                                # own (it is drawn four wide and five tall, a
                                # pixel lower than its place in the map file)
BAR = 28                        # minimap pixels in a straight unbroken line,
BAR_THIN = 5                    # and at most this thick: a marker the game drew,
                                # not units (its bright lines are one or two thick,
                                # its sides 30 to 40 long)
BAR_GROW = 2                    # pixels round such a line taken with it: its
                                # corners, and its ends where the line frays
NAMES = {0: "Germany", 1: "Italy", 2: "Britain", 3: "France", 4: "Norway",
         5: "Russia", 6: "white", 7: "Spain"}
QUIET = {"ours", "allies", "nobody"}    # a place passing between these (our men
                                # or an ally's walking through) is not written

_NOTHING = object()


class Fact:
    """One thing believed. A new value is taken only when two looks in a
    row say it; one look that says otherwise changes nothing."""

    def __init__(self, value=None):
        self.value, self.since, self.offered = value, None, _NOTHING

    def offer(self, value, now):
        """Show the fact what a look says. True when the belief changed."""
        if value == self.value:
            self.offered = _NOTHING
            return False
        if self.offered is not _NOTHING and self.offered == value:
            self.value, self.since, self.offered = value, now, _NOTHING
            return True
        self.offered = value
        return False


class Held(Fact):
    """A fact believed once every look over at least `hold` seconds has
    said it: the look that first showed the change and each one after,
    and at least `least` looks in all. With looks `hold` apart and
    `least` 2 that is two looks in a row, as a Fact; looks in between
    make it surer, not quicker (the game's "under attack" bars sweep
    past our buildings for a second or two)."""

    def __init__(self, value=None, hold=ATTACK_HOLD, least=2):
        super().__init__(value)
        self.hold, self.least, self.first, self.agreed = hold, least, None, 0

    def offer(self, value, now):
        if value == self.value:
            self.offered, self.first, self.agreed = _NOTHING, None, 0
            return False
        if self.offered is not _NOTHING and self.offered == value:
            self.agreed += 1
            if now - self.first < self.hold - 1e-6 or self.agreed < self.least:
                return False
            self.value, self.since, self.offered = value, now, _NOTHING
            self.first, self.agreed = None, 0
            return True
        self.offered, self.first, self.agreed = value, now, 1
        return False

    def up(self, now):
        """True if a change waits and its hold is up: a look now decides it."""
        return (self.first is not None and now - self.first >= self.hold - 1e-6
                and self.agreed + 1 >= self.least)


def _alarm(test):
    """What a situation's test is believed by: a Fact (two looks in a
    row), or a Held one for a test that carries its own `hold` (seconds)
    and `least` (looks)."""
    hold = getattr(test, "hold", None)
    if hold is None:
        return Fact()
    return Held(None, hold=hold, least=getattr(test, "least", 2))


def _plain(name):
    """"Warsaw 200" -> "Warsaw"."""
    words = name.split()
    return " ".join(words[:-1]) if len(words) > 1 and words[-1].isdigit() else name


def _spread(mask, reach):
    """A mask grown by `reach` pixels every way."""
    out = mask.copy()
    for _ in range(reach):
        grown = out.copy()
        grown[1:] |= out[:-1]
        grown[:-1] |= out[1:]
        grown[:, 1:] |= out[:, :-1]
        grown[:, :-1] |= out[:, 1:]
        out = grown
    return out


def _runs(m):
    """For every pixel of a mask, the length of the unbroken run across
    (along its row) that it is part of; 0 where the mask is not set."""
    out = np.zeros(m.shape, dtype=np.int32)
    for r in range(m.shape[0]):
        row = m[r]
        if not row.any():
            continue
        edges = np.diff(np.concatenate(([0], row.astype(np.int8), [0])))
        starts, ends = np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]
        for s0, e0 in zip(starts, ends):
            out[r, s0:e0] = e0 - s0
    return out


def _channels(mm):
    """The drawn minimap's red, green and blue, as numbers to subtract."""
    return tuple(np.ascontiguousarray(mm[..., k]).astype(np.int16) for k in range(3))


def _bars(mask, long=BAR, thin=BAR_THIN, grow=BAR_GROW):
    """The pixels of a mask that lie in a thin straight line: at least
    `long` unbroken across and at most `thin` thick down, or the other
    way round, and those of the mask within `grow` of such a line. The
    game draws such lines on the minimap for a ping (yellow, as Spain)
    and for "under attack" (red, as Germany): bars that close in from
    the edges into a hollow square. Units and buildings are blocks, and
    a mass of them is thick both ways (trial 47: a rule that took any
    run of eight for a line hid most of Germany's red at Berlin, and
    Berlin went from Germany to the white player and back)."""
    across, down = _runs(mask), _runs(mask.T).T
    lines = ((across >= long) & (down <= thin)) | ((down >= long) & (across <= thin))
    if grow and lines.any():
        lines = _spread(lines, grow) & mask
    return lines


class Regions:
    """The map's cities on the drawn minimap: for every pixel, the city
    whose area it lies in, and the city it lies round."""

    def __init__(self, mapdata, shape):
        from bot import places
        h, w = shape
        cities = sorted((p for p in mapdata["places"] if p["name"] in places.cities(mapdata)),
                        key=lambda p: -p["w"] * p["h"])     # small areas last: they win
        self.names = [p["name"] for p in cities]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.inside = -np.ones((h, w), dtype=int)
        boxes = []
        for i, p in enumerate(cities):
            c0, r0 = live.to_drawn(p["x"] - p["w"] / 2, p["y"] - p["h"] / 2)
            c1, r1 = live.to_drawn(p["x"] + p["w"] / 2, p["y"] + p["h"] / 2)
            c0, r0, c1, r1 = max(c0, 0), max(r0, 0), min(c1, w - 1), min(r1, h - 1)
            self.inside[r0:r1 + 1, c0:c1 + 1] = i
            boxes.append((c0, r0, c1, r1))
        # round a city: its own area, else the nearest area within AROUND
        self.around = self.inside.copy()
        rows, cols = np.mgrid[0:h, 0:w]
        best = np.full((h, w), float(AROUND) + 0.5)
        for i, (c0, r0, c1, r1) in enumerate(boxes):
            dx = np.maximum(np.maximum(c0 - cols, cols - c1), 0)
            dy = np.maximum(np.maximum(r0 - rows, rows - r1), 0)
            d = np.maximum(dx, dy)
            take = (self.inside < 0) & (d < best)
            self.around[take] = i
            best[take] = d[take]

    def count(self, mask, strict=False):
        """Pixels of a mask in each city (one number a city)."""
        label = self.inside if strict else self.around
        return np.bincount(label[mask] + 1, minlength=len(self.names) + 1)[1:]

    def at(self, col, row):
        """The city a drawn-minimap pixel lies in or round, or None."""
        h, w = self.around.shape
        i = self.around[min(max(int(row), 0), h - 1), min(max(int(col), 0), w - 1)]
        return self.names[i] if i >= 0 else None


class Board:
    """What the bot believes of the game, from its pictures."""

    def __init__(self, mapdata, watch, first, own, hostile, allies, watched=(),
                 facts=None, situations=(), round_of=None, skip_of=None,
                 schedule=(), quick=False, wrecks_of=None, ship_skip_of=None):
        """`own`, `hostile`, `allies`: slots. `watched`: cities whose holder
        is followed from the start (others join once our men stand there).
        `facts`: gives the bot's own knowledge as {name: words}.
        `situations`: (name, test) pairs, test(board) giving words while
        the situation holds, else None (believed on two looks in a row, or
        as a Held fact if the test carries a `hold` and a `least`). `round_of`: the round's countdown
        for a game clock. `skip_of`: screen circles for a camera that hold
        our own buildings (their lamps are not the enemy); `wrecks_of`:
        those round the map's wrecks, where no Battlecruiser is read (a
        wreck in Germany's red reads as one). `ship_skip_of`: the circles
        in which no Battlecruiser is read, if not those two together
        (Norway's board leaves out every building the map places, and his
        ships fly over his cities: only the wrecks). `schedule`: the map's
        schedule (bot/schedule.py), said as it comes."""
        self.watch, self.own = watch, int(own)
        self.plan = timetable.Plan(schedule, own, PRESENT) if schedule else None
        self.hostile, self.allies = [int(s) for s in hostile], [int(s) for s in allies]
        self.facts_of, self.situations = facts, list(situations)
        self.round_of, self.skip_of, self.wrecks_of = round_of, skip_of, wrecks_of
        self.ship_skip_of = ship_skip_of
        mm = self.minimap(first)
        self.regions = Regions(mapdata, mm.shape[:2])
        # the beacons in the middle of the cities are the computer player's
        # and show in its colour, but they are scenery: never an enemy
        self.scenery = np.zeros(mm.shape[:2], dtype=bool)
        for x, y in mapdata.get("beacons", []):
            c, r = live.to_drawn(x, y)
            self.scenery[max(r - BEACON, 0):r + BEACON + 1, max(c - BEACON, 0):c + BEACON + 1] = True
        self.near_ours = _spread(watch.buildings, NEAR_OURS)
        self.start_hostile = _spread(self._sides(mm, live.view_rect(mm))[2], 1)
        self.start_buildings = int(watch.buildings.sum())
        self.watched = {n for n in watched if n in self.regions.index}
        for i in np.nonzero(self.regions.count(watch.buildings) >= PRESENT)[0]:
            self.watched.add(self.regions.names[i])       # where we have buildings
        self.looked = self.seen_at = self.line_at = -1e9
        self.quick = quick              # quick looks between the full ones
        self.quick_at = -1e9            # the last look of either kind
        self.quick_looks = 0
        self.raid_mask = None           # the hostile pixels at the last look of either kind
        self.clock = self.minerals = self.supply = None
        self.money = []                 # (clock, minerals) readings kept
        self._minerals, self._supply = [], []
        self.ours = self.theirs = self.friends = self.raid = None   # pixels a city
        self.standing = self.start_buildings
        self.masks = {}
        self.outline = None             # the view's rectangle at the last look
        self.holders, self.attacked, self.losing = {}, {}, {}
        self.present = set()            # (city, side) standing there now
        self.alarms = {name: _alarm(test) for name, test in self.situations}
        self.sights = {}                # city -> what kinds were seen there
        self.seen = {}                  # city -> (when, the reading there)
        self.history = []               # (when, our men a city, the supply used)
        self.said = {}
        self.looks = self.skipped = 0
        self.cost = 0.0                 # seconds spent looking, in all

    # ------------------------------------------------------------ reading
    @staticmethod
    def minimap(picture):
        """The drawn minimap of a picture, as numbers."""
        return live._drawn(picture)

    def _colour(self, chans, slot, outline):
        R, G, B = chans
        if slot == 5:                   # Russia's brown: the land is brownish too
            return (np.abs(R - 112) < 45) & (np.abs(G - 48) < 45) & \
                (np.abs(B - 20) < 45) & (R - G > 35)
        r, g, b = SLOT_COLOURS[slot][1]
        mask = (np.abs(R - r) < COLOUR_REACH) & (np.abs(G - g) < COLOUR_REACH) & \
            (np.abs(B - b) < COLOUR_REACH)
        if slot == live.WHITE_SLOT:     # the view's own rectangle is as pale,
            mask &= ~outline & ~self.scenery    # and the beacons are that player's
        if slot in self.hostile:
            # a ping's and an alarm's bars are no units; nor are the pieces
            # of the view's rectangle left showing where our own men hide
            # the rest of it (it is not found then, and not masked above)
            mask &= ~_bars(mask)
        return mask

    def _sides(self, mm, rect):
        """(our colour's pixels, each other slot's, all the hostile ones
        together), from the drawn minimap."""
        chans = _channels(mm)
        c = self.watch.colour           # as Watch._own: within 70 on every channel
        own = (np.abs(chans[0] - c[0]) < 70) & (np.abs(chans[1] - c[1]) < 70) & \
            (np.abs(chans[2] - c[2]) < 70)
        outline = live.view_outline(mm, rect=rect)
        by_slot = {s: self._colour(chans, s, outline) for s in self.hostile + self.allies}
        hostile = np.zeros(mm.shape[:2], dtype=bool)
        for s in self.hostile:
            hostile |= by_slot[s]
        return own, by_slot, hostile

    def due(self, now):
        """Which look a picture taken now is for: "full" every EVERY
        seconds; with quick looks, "quick" every QUICK seconds between,
        and at once when a raid's (or its end's) hold is up, so that the
        look which decides it is not left to the next turn of QUICK; else
        None."""
        if now - self.looked >= EVERY:
            return "full"
        if self.quick and (now - self.quick_at >= QUICK or any(
                isinstance(f, Held) and f.up(now) for f in self.attacked.values())):
            return "quick"
        return None

    def quick_look(self, picture, now):
        """A look at the enemy beside our buildings only, between two full
        looks: the hostile colours read as a full look reads them, and
        nothing else on the board read or changed. A raid is seen sooner
        so; it is believed when every look for ATTACK_HOLD seconds has
        seen it."""
        if not self.usable(picture):
            return []
        began = time.time()
        self.quick_at, self.quick_looks = now, self.quick_looks + 1
        mm = self.minimap(picture)
        chans = _channels(mm)
        outline = live.view_outline(mm, rect=live.view_rect(mm))
        hostile = np.zeros(mm.shape[:2], dtype=bool)
        for s in self.hostile:
            hostile |= self._colour(chans, s, outline)
        lines = self._attacks(hostile, now)
        self.raid_mask = hostile
        self.cost += time.time() - began
        return lines

    def usable(self, picture):
        """A whole screen with the game's minimap on it."""
        if picture is None or not hasattr(picture, "crop") or \
                tuple(getattr(picture, "size", ())) != tuple(live.SCREEN):
            return False
        m = live.MINIMAP
        row = np.asarray(picture.crop((m["left"] + 5, m["top"] - 1,
                                       m["left"] + m["width"] - 5, m["top"]))
                         .convert("RGB")).astype(int)[0]
        return bool(row.min() > 150 and row.std(axis=0).max() < 12)

    def count_in(self, side, box):
        """Minimap pixels of a side ("ours", "hostile", or a slot) in a
        box of tiles (left, top, right, bottom), at the last look."""
        m = self.masks.get(side)
        if m is None:
            return 0
        l, t, r, b = box
        c0, r0 = live.to_drawn(l * 32, t * 32)
        c1, r1 = live.to_drawn(r * 32, b * 32)
        return int(m[max(r0, 0):r1 + 1, max(c0, 0):c1 + 1].sum())

    def count_near(self, side, map_xy, reach):
        """Minimap pixels of a side within `reach` pixels of a map point."""
        m = self.masks.get(side)
        if m is None:
            return 0
        c, r = live.to_drawn(*map_xy)
        return int(m[max(r - reach, 0):r + reach + 1, max(c - reach, 0):c + reach + 1].sum())

    def enemy_by_ours(self, name):
        """Where the enemy beside our buildings round a city stood at the
        last look, as _attacks counts him (beside our buildings, where he
        was not at the start): the middle of his pixels there, in map
        pixels; None if none were there."""
        hostile = self.raid_mask
        i = self.regions.index.get(name)
        if hostile is None or i is None:
            return None
        rows, cols = np.nonzero(hostile & self.near_ours & ~self.start_hostile &
                                (self.regions.around == i))
        if not len(rows):
            return None
        return live.from_drawn(float(cols.mean()), float(rows.mean()))

    def under_view(self, map_xy, reach):
        """True if the view's rectangle, at the last look, lies within
        `reach` minimap pixels of a map point: what is under it cannot
        be told."""
        if self.outline is None:
            return False
        c, r = live.to_drawn(*map_xy)
        return bool(self.outline[max(r - reach, 0):r + reach + 1,
                                 max(c - reach, 0):c + reach + 1].any())

    def look(self, picture, now, clock=None):
        """Bring the board up to date from a picture. Returns the lines
        for the log (changes, and the board's line when it is due)."""
        if not self.usable(picture):
            self.skipped += 1
            return []
        began = time.time()
        self.looked, self.looks, self.clock = now, self.looks + 1, clock
        self.quick_at = now
        mm = self.minimap(picture)
        rect = live.view_rect(mm)
        self.outline = live.view_outline(mm, rect=rect)
        own, by_slot, hostile = self._sides(mm, rect)
        units = own & ~self.watch.buildings
        self.masks = {"ours": units, "own": own, "hostile": hostile, **by_slot}
        reg = self.regions
        self.ours = reg.count(units)
        self.theirs = {s: reg.count(by_slot[s]) for s in self.hostile}
        self.friends = sum(reg.count(by_slot[s]) for s in self.allies) \
            if self.allies else np.zeros(len(reg.names), dtype=int)
        self.standing = int((own & self.watch.buildings).sum())
        self._money(picture, now)
        lines = self._holders(own, by_slot, now)
        lines += self._attacks(hostile, now)
        self.raid_mask = hostile
        lines += self._losses(now)
        if now - self.seen_at >= SEE_EVERY:
            lines += self._sight(picture, rect, hostile, now)
        for name, test in self.situations:
            words = test(self)
            if self.alarms[name].offer(words, now):
                lines.append(f"board: {name}: {words}" if words else
                             f"board: {name}: over")
        if self.plan is not None and clock is not None:
            lines += self.plan.look(self, clock)
        if now - self.line_at >= LINE_EVERY:
            self.line_at = now
            lines.append(self.line(now))
        self.cost += time.time() - began
        return lines

    def _money(self, picture, now):
        """The minerals and the supply: the middle one of the last three
        readings of each, so that one misread digit changes nothing."""
        minerals = numbers.read_minerals(picture)
        supply = numbers.read_supply(picture)
        if minerals is not None:
            self._minerals = (self._minerals + [minerals])[-3:]
            self.minerals = sorted(self._minerals)[len(self._minerals) // 2]
            self.money.append((self.clock if self.clock is not None else now, self.minerals))
            del self.money[:-400]
        if supply is not None:
            self._supply = (self._supply + [supply])[-3:]
            self.supply = sorted(self._supply)[len(self._supply) // 2]

    def _there(self, i, side, count):
        """A side stands in a city once PRESENT of its pixels show there,
        and until none do: a count that sits on the threshold (men at the
        edge of the area, a few hidden under the view's rectangle) does
        not flicker."""
        was = (i, side) in self.present
        now = count >= PRESENT or (was and count >= 1)
        if now:
            self.present.add((i, side))
        else:
            self.present.discard((i, side))
        return now

    def _holder(self, i, ours, theirs, friends):
        """Who stands in a city's own area: "ours", an enemy's name,
        "allies", "fought over" or "nobody"."""
        there = [s for s in self.hostile if self._there(i, s, theirs[s][i])]
        mine = self._there(i, "ours", ours[i])
        allied = self._there(i, "allies", friends[i])
        if there and (mine or allied):
            return "fought over"
        if there:
            return NAMES[max(there, key=lambda s: theirs[s][i])]
        if mine:
            return "ours"
        return "allies" if allied else "nobody"

    def _holders(self, own, by_slot, now):
        reg = self.regions
        ours = reg.count(own, strict=True)
        theirs = {s: reg.count(by_slot[s], strict=True) for s in self.hostile}
        friends = sum(reg.count(by_slot[s], strict=True) for s in self.allies) \
            if self.allies else np.zeros(len(reg.names), dtype=int)
        lines = []
        for i in np.nonzero(self.ours >= PRESENT)[0]:
            self.watched.add(reg.names[i])                # our men stand there
        for name in sorted(self.watched):
            fact = self.holders.setdefault(name, Fact())
            was = fact.value
            if fact.offer(self._holder(reg.index[name], ours, theirs, friends), now) \
                    and was is not None and not {was, fact.value} <= QUIET:
                lines.append(f"board: {_plain(name)}: {was} -> {fact.value}")
        return lines

    def _attacks(self, hostile, now):
        """The enemy beside our buildings, where he was not at the start."""
        self.raid = self.regions.count(hostile & self.near_ours & ~self.start_hostile)
        lines = []
        for i in set(np.nonzero(self.raid >= ATTACK_LEAST)[0].tolist()) | \
                {self.regions.index[n] for n in self.attacked}:
            name = self.regions.names[i]
            fact = self.attacked.setdefault(name, Held(False))
            if fact.offer(bool(self.raid[i] >= ATTACK_LEAST), now):
                lines.append(f"board: the enemy is at our buildings by "
                             f"{_plain(name)} ({int(self.raid[i])} pixels)"
                             if fact.value else
                             f"board: no enemy at our buildings by {_plain(name)} any more")
        return lines

    def _losses(self, now):
        """Our men in a place falling fast with the enemy there. Men who
        walk on, bunch up or go aboard a transport leave the minimap's
        count as well, so the supply must have fallen too: that falls
        only when they die."""
        used = self.supply[0] if self.supply else None
        self.history.append((now, self.ours.copy(), used))
        while self.history and now - self.history[0][0] > FALL_WINDOW:
            self.history.pop(0)
        most = np.max([h[1] for h in self.history], axis=0)
        gone = most - self.ours
        before = [h[2] for h in self.history if h[2] is not None]
        dead = max(before) - used if before and used is not None else 0
        enemy = sum(self.theirs.values()) if self.theirs else 0
        fell = (gone >= FALL_LEAST) & (self.ours <= most * (1 - FALL_SHARE)) \
            & (enemy >= PRESENT) & (dead >= FALL_SUPPLY)
        lines = []
        for i in set(np.nonzero(fell)[0].tolist()) | \
                {self.regions.index[n] for n in self.losing}:
            name = self.regions.names[i]
            fact = self.losing.setdefault(name, Fact(False))
            if fact.offer(bool(fell[i]), now) and fact.value:
                lines.append(f"board: our men by {_plain(name)} are falling fast: "
                             f"{int(most[i])} pixels to {int(self.ours[i])} in "
                             f"{FALL_WINDOW:.0f} s, the supply down {dead}, the enemy there")
        return lines

    def circles(self, cam):
        """The screen circles left out for a camera (map pixels, the middle
        of the view): (in which nothing is read, in which no Battlecruiser
        is read)."""
        skip = list(self.skip_of(cam)) if self.skip_of else []
        if self.ship_skip_of is not None:
            return skip, list(self.ship_skip_of(cam))
        return skip, skip + (list(self.wrecks_of(cam)) if self.wrecks_of else [])

    def _sight(self, picture, rect, hostile, now):
        """The enemy on the game screen, when the minimap shows him in
        the view."""
        self.seen_at = now
        if rect is None:
            return []
        c0, r0, c1, r1 = (int(round(v)) for v in rect)
        in_view = int(hostile[max(r0, 0):max(r1 + 1, 0), max(c0, 0):max(c1 + 1, 0)].sum())
        cam = ((live.from_drawn(rect[0], rect[1])[0] + live.from_drawn(rect[2], rect[3])[0]) / 2,
               (live.from_drawn(rect[0], rect[1])[1] + live.from_drawn(rect[2], rect[3])[1]) / 2)
        place = self.regions.at(*live.to_drawn(*cam)) or "open country"
        if in_view < VIEW_LEAST:
            self.seen.pop(place, None)
            self.sights.pop(place, None)
            return []
        reading = foes.read(picture, *self.circles(cam))
        self.seen[place] = (now, reading)
        kinds = (reading.ships > 0, reading.fighters > 0, reading.tanks > 0,
                 0 if not reading.men else 1 if reading.men <= 5 else
                 2 if reading.men <= 20 else 3)
        if self.sights.setdefault(place, Fact()).offer(kinds, now) and any(kinds):
            return [f"board: in view by {_plain(place)}: {reading.text()}"]
        return []

    # ------------------------------------------------------------ writing
    def _top(self, counts, least=PRESENT):
        order = [i for i in np.argsort(-counts) if counts[i] >= least][:TOP]
        return ", ".join(f"{_plain(self.regions.names[i])} {int(counts[i])}"
                         for i in order) or "none"

    def line(self, now):
        """The board in one line of plain words."""
        parts = []
        if self.clock is not None:
            c = int(self.clock)
            head = f"{c // 60}:{c % 60:02d}"
            if self.round_of:
                head += f" (round {self.round_of(self.clock)})"
            parts.append(head)
        parts.append(f"minerals {self.minerals if self.minerals is not None else '?'}"
                     + (f", supply {self.supply[0]}/{self.supply[1]}" if self.supply else ""))
        if self.ours is None:
            return "board: " + "; ".join(parts) + "; nothing read yet"
        parts.append("our men: " + self._top(self.ours))
        # the enemy at the places we watch (where we are, and where we are
        # to go), the fullest first
        near = []
        for name in self.watched:
            i = self.regions.index[name]
            for s in self.hostile:
                if self.theirs[s][i] >= PRESENT:
                    near.append((int(self.theirs[s][i]), f"{_plain(name)} {NAMES[s]} "
                                                         f"{int(self.theirs[s][i])}"))
        if near:
            parts.append("the enemy at the places we watch: " +
                         ", ".join(t for _, t in sorted(near, reverse=True)[:TOP]))
        held = {}
        for name, fact in sorted(self.holders.items()):
            if fact.value not in (None, "nobody", "ours"):
                held.setdefault(fact.value, []).append(_plain(name))
        if held:
            parts.append("; ".join(f"{who}: {', '.join(names)}"
                                   for who, names in sorted(held.items())))
        hit = [_plain(n) for n, f in sorted(self.attacked.items()) if f.value]
        if hit:
            parts.append("enemy at our buildings: " + ", ".join(hit))
        # (the share of the start's buildings still showing is not written:
        # trial 71, it fell to 80% as Norway lifted its buildings and flew
        # them off, with nothing lost. An attack on them is named above.)
        for place, (when, reading) in sorted(self.seen.items()):
            if now - when <= SEEN_FRESH and (reading.ships or reading.men
                                             or reading.fighters or reading.tanks):
                parts.append(f"in view by {_plain(place)}: {reading.text()}")
        for name, fact in self.alarms.items():
            if fact.value:
                parts.append(f"{name}: {fact.value}")
        if self.plan is not None and self.clock is not None:
            soon = self.plan.upcoming(self, self.clock)
            if soon:
                parts.append("next from the map: " + "; ".join(soon))
        if self.facts_of:
            try:
                said = self.facts_of() or {}
            except Exception as e:      # the bot's own record is its own affair
                said = {"own record": f"not read ({type(e).__name__})"}
            self.said = said
            parts += [f"{k}: {v}" for k, v in said.items() if v not in (None, "")]
        return "board: " + "; ".join(parts)

    def summary(self):
        """How the board itself did, for the end of the log."""
        each = self.cost / self.looks * 1000 if self.looks else 0.0
        return (f"board: {self.looks} looks, {each:.0f} ms each; {self.skipped} "
                f"pictures passed over (no minimap on them)"
                + (f"; {self.plan.said} lines from the map's schedule"
                   if self.plan is not None else ""))


def _write(io, text):
    """A line for the log only: not for the status line the player sees."""
    try:
        io.log(text, quiet=True)
    except TypeError:                   # a log that takes no such word
        io.log(text)


def feed(io, st, picture):
    """Show a picture the bot took to its board, if a look is due, and
    write what changed to the log. Whatever goes wrong here must never
    stop the game: the board is switched off instead, and the log says so."""
    board = getattr(st, "board", None)
    if board is None or picture is None:
        return
    now = io.now()
    due = board.due(now) if hasattr(board, "due") else \
        ("full" if now - board.looked >= EVERY else None)
    if due is None:
        return
    try:
        if due == "quick":
            lines = board.quick_look(picture, now)
        else:
            clock = st.clock.time() if getattr(st, "clock", None) is not None else None
            lines = board.look(picture, now, clock)
    except Exception as e:
        st.board = None
        _write(io, f"board: switched off ({type(e).__name__}: {e})")
        return
    for text in lines:
        _write(io, text)


class Fed:
    """The game's io, with every picture taken also shown to the board."""

    def __init__(self, io, st):
        self.io, self.st = io, st

    def __getattr__(self, name):
        return getattr(self.io, name)

    def shot(self, label, keep=True):
        picture = self.io.shot(label, keep)
        feed(self.io, self.st, picture)
        return picture
