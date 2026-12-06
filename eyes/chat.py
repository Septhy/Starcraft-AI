"""The chat lines on the game screen, read off the pixels: which of the
fixed rows holds a line, and the colour its speaker's name is drawn in.

What the game draws (1920 x 1080; measured on the recordings held of
Norway's and Russia's latest games, 5 December 2026):

- Chat lines stand in eight fixed rows low on the left of the game view:
  the tops of the capital letters at y = 367 + 36 k, the text from x = 24,
  the letters 16 to 20 pixels high. The newest line is the lowest; a new
  line moves the others up a row; a line that has had its time (about
  six seconds) goes out, the oldest and so the highest first.
- A player's line is "Name: words": the name and its colon in the
  player's colour, the words in white (to everyone) or green (to allies).
  The scenario's own lines are in one colour and have no name; some of
  them (the season) start far from the left edge. A whisper from outside
  the game is yellow from end to end.
- Every letter has a black shadow two pixels down and two to the right
  of it. That pair, a lit pixel with a black one at (+2, +2), is what a
  letter's pixels are known by here (`marks`), whatever their colour.

The scene behind the lines is full of such pairs too (the edges of
buildings, trees, rocks, men), in every colour, Norway's orange shoulder
pads and the brown ground among them. So a colour alone is never taken
for a line or a name:

- a row holds a line only where white, green or yellow letters stand
  close together in the row's band (a run of them, `RUN`), with little
  of the kind in the empty gaps above and below the band;
- a name is only what stands between the left edge and those words: one
  colour in the middles of its strokes, from the edge to the words
  without a break, again with little in the gaps above and below.

Where that does not hold the eye says it is not sure (None), and the
reader's word is used.

Nothing here knows a country: who may give orders is the bot's rule.
"""
from collections import namedtuple

import numpy as np

AREA = (0, 360, 1300, 660)     # the part of the screen the chat lines stand in
ROWS = 8
ROW_TOP = 367                  # screen y of the first row's capital letters' top
ROW_STEP = 36                  # screen pixels from a row to the next
ROW_HEIGHT = 21                # pixel rows a row's letters reach (16 to 20 measured,
                               # the tails of g, j, p, q, y among them)
TEXT_LEFT = 24                 # screen x where a line starts (23 to 26 measured)

# A letter's pixel and its shadow, by brightness (0.299 R + 0.587 G +
# 0.114 B). Measured on the recorder's pictures (JPEG): the darkest
# names, brown, are 60 to 80 where their strokes are whole, the shadow
# under a letter 0 to 25 for seven in ten of its pixels. On the screen
# itself (no JPEG) a letter's colour is exact and its shadow (8, 6, 4).
LIT = 50                       # a letter's pixel is at least this bright,
DARK = 30                      # its shadow at (+2, +2) at most this,
STEP = 35                      # and the letter this much brighter than its shadow
SHADOW = (2, 2)                # (down, right) from a letter's pixel to its shadow

# The colours letters are drawn in, as hue (degrees), saturation and
# value (the largest of R, G, B): name -> (hue from, hue to, least
# saturation, least value, most value). A hue range may pass through 0.
# Measured on the recordings: white (the words to everyone and the
# scenario's lines: 222, 222, 255 on a lossless picture), green (the
# words to allies: about 70, 220, 80), yellow (a whisper: about 236,
# 244, 142), orange (Norway's name: about 215, 165, 82, hue 36 to 44;
# the game's orange is 248, 140, 20, hue 32) and brown (Russia's name:
# about 100, 64, 45 on JPEG, hue 8 to 31, value 89 to 111; the game's
# brown is 112, 48, 20, hue 18). Teal, purple, red and blue are
# PROPOSALS from the game's player colours (44, 180, 148; 136, 64, 156;
# 244, 4, 4; 12, 72, 204): no recording held shows a name in them.
# Brown shares its hue with red and with orange and is told from both
# by brightness: they are bright, brown never is. (The dim edge of an
# orange stroke is "brown" by this table; that is why a name's colour
# is read from the middles of its strokes only, `CORE`.)
WHITE_SAT = 0.22               # white: at most this saturated,
WHITE_VALUE = 180              # and at least this bright
COLOURS = {
    "green": (95, 145, 0.40, 150, 255),
    "yellow": (52, 78, 0.25, 170, 255),
    "orange": (26, 48, 0.40, 165, 255),
    "brown": (350, 36, 0.25, 70, 150),
    "red": (340, 10, 0.50, 160, 255),
    "teal": (150, 190, 0.35, 110, 255),
    "blue": (205, 250, 0.45, 100, 255),
    "purple": (262, 315, 0.30, 90, 255),
}
CLASSES = ("", "white") + tuple(COLOURS)        # a mark's class is its place here
WORDS = ("white", "green")     # the colours a player's words are in
PLAYERS = ("brown", "orange", "teal", "purple", "red", "blue", "yellow")
NO_NAME = "none"               # a row's name when the line surely has none

CELL = 4                       # pixels: a row's band is looked at in cells this wide
CELL_MARKS = 2                 # a cell holds letters if it has this many of their marks
RUN_GAP = 4                    # cells: letters this far apart are one run still (the
                               # space between two words is 8 to 12 pixels)
RUN = 4                        # cells with letters a run must have to be a line's: the
                               # shortest words, two letters, are 16 to 20 pixels wide
                               # (PROPOSAL: a single letter is not seen as a line)
LINE_MARKS = 25                # and the marks it must have (two letters have 40 or more)
DENSE = (12, 8)                # where letters start: this many pixels hold this many marks
EDGE = 8                       # pixels right of TEXT_LEFT a line may start and still
                               # be "at the left edge" (21 to 30 measured for names)
LEAD = 36                      # pixels of a line's start looked at for "it starts with
                               # its words" (three or four letters)
CORE = 0.4                     # the brightest share of a part's marks its colour is
                               # read from (the strokes' middles: their edges are mixed
                               # with the shadow and the ground)
PURE = 0.7                     # of those, the share that must be of one colour,
OTHERS = 0.1                   # and the most that may be of another player's colour
NAME_MARKS = 20                # marks a name must have to be judged (two letters)
NAME_GAP = 20                  # pixels at most between two of a name's marks next to
                               # each other (a thin letter that JPEG left colourless
                               # and the spaces beside it: 14 measured)
NAME_SPACE = 30                # pixels at most from a name's last mark to its words:
                               # the colon, which JPEG often leaves colourless beside
                               # the words, and the space (19 measured twice)
GAP_ROWS = 6                   # pixel rows looked at above and below a row's band, in
                               # the empty gap between two rows, and
CLUTTER = 0.25                 # the most marks there, as a share of the band's own:
                               # more, and it is the scene behind, or too busy to judge
SAME = 0.6                     # two rows hold the same words when this share of their
                               # marks are in the same places (measured on the
                               # recorder's pictures: the same line a look later 0.69
                               # to 1.0, a row higher 0.78 to 0.89, another line under
                               # 0.31; two lines one letter apart are "the same")

Row = namedtuple("Row", "k line name x0 x1 words")
"""One row: `k` 0 (top) to 7; `line` True if a line stands there; `name`
the colour of its speaker's name (one of PLAYERS), NO_NAME if it surely
has no name, None if the eye is not sure; `x0`, `x1` the first and last
column of its words in the area; `words` the places of its words' marks
in the row's band (a frozenset; the same whichever row the line is in),
for `same`."""

EMPTY = frozenset()


def area(picture):
    """The chat area of a picture of the whole screen, or the picture
    itself if it is the area already (the watcher grabs only that)."""
    l, t, r, b = AREA
    if picture.size == (r - l, b - t):
        return picture.convert("RGB")
    return picture.convert("RGB").crop(AREA)


def row_top(k):
    """The top of row k's letters, in the area's own pixels."""
    return ROW_TOP - AREA[1] + ROW_STEP * k


def marks(a):
    """The pixels of the area (h x w x 3, integers) that are a letter's by
    their shadow: lit, with a black pixel two down and two right."""
    lum = (a[..., 0] * 299 + a[..., 1] * 587 + a[..., 2] * 114) // 1000
    dy, dx = SHADOW
    out = np.zeros(lum.shape, dtype=bool)
    lit, sh = lum[:-dy, :-dx], lum[dy:, dx:]
    out[:-dy, :-dx] = (lit >= LIT) & (sh <= DARK) & (lit - sh >= STEP)
    return out


def classes(px):
    """The class (its place in CLASSES; 0: none) of each colour of an
    N x 3 array of integers."""
    px = px.astype(np.int32)
    r, g, b = px[:, 0], px[:, 1], px[:, 2]
    mx, mn = px.max(axis=1), px.min(axis=1)
    d = (mx - mn).astype(np.float64)
    safe = np.where(d > 0, d, 1.0)
    hue = np.where(mx == r, (g - b) / safe % 6,
                   np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) * 60.0
    sat = d / np.maximum(mx, 1)
    out = np.zeros(len(px), dtype=np.int8)
    out[(sat <= WHITE_SAT) & (mx >= WHITE_VALUE)] = CLASSES.index("white")
    for name, (h0, h1, s0, v0, v1) in COLOURS.items():
        in_hue = (hue >= h0) & (hue < h1) if h0 <= h1 else (hue >= h0) | (hue < h1)
        out[in_hue & (sat >= s0) & (sat > WHITE_SAT) & (mx >= v0) & (mx <= v1)] = \
            CLASSES.index(name)
    return out


def _dense(counts, start=0):
    """The first column from `start` on where letters begin: DENSE[1]
    marks within DENSE[0] pixels. None if nowhere."""
    width, least = DENSE
    if len(counts) <= start:
        return None
    run = np.convolve(counts[start:], np.ones(width, dtype=np.int64))[width - 1:]
    hit = np.nonzero(run >= least)[0]
    if not len(hit):
        return None
    x = start + int(hit[0])
    while x < len(counts) and not counts[x]:
        x += 1                          # (the window's first mark, not its edge)
    return x


def _vote(cls, lum):
    """The colour most of a part's brightest marks are of, and whether
    they are pure enough to be sure of it: (name or "", sure)."""
    if not len(cls):
        return "", False
    keep = lum >= np.quantile(lum, 1 - CORE)
    core = cls[keep]
    counts = np.bincount(core, minlength=len(CLASSES))
    counts[0] = 0
    best = int(counts.argmax())
    if not counts[best]:
        return "", False
    others = max((counts[CLASSES.index(p)] for p in PLAYERS
                  if CLASSES.index(p) != best), default=0)
    sure = counts[best] >= PURE * len(core) and others <= OTHERS * len(core)
    return CLASSES[best], bool(sure)


def read(picture):
    """The eight rows of the chat area of a picture (the whole screen, or
    the area alone): a list of Row, top to bottom."""
    a = np.asarray(area(picture), dtype=np.int32)
    lum = (a[..., 0] * 299 + a[..., 1] * 587 + a[..., 2] * 114) // 1000
    m = marks(a)
    cls = np.zeros(m.shape, dtype=np.int8)
    ys, xs = np.nonzero(m)
    cls[ys, xs] = classes(a[ys, xs])
    return [_row(k, m, cls, lum) for k in range(ROWS)]


def _runs(on):
    """The runs of cells holding letters: [(first, last)], cells no more
    than RUN_GAP apart joined, runs of fewer than RUN cells left out."""
    out, first, last, n = [], None, None, 0
    for c in np.nonzero(on)[0].tolist():
        if first is not None and c - last > RUN_GAP:
            if n >= RUN:
                out.append((first, last))
            first = None
        if first is None:
            first, n = c, 0
        last, n = c, n + 1
    if first is not None and n >= RUN:
        out.append((first, last))
    return out


def _gaps(m, top, x0, x1):
    """How many of the marks `m` stand in the empty gaps just above and
    just below the band whose top is `top`, in columns x0 to x1."""
    above = m[max(0, top - 2 - GAP_ROWS):max(0, top - 2), x0:x1]
    below = m[top + ROW_HEIGHT + 1:top + ROW_HEIGHT + 1 + GAP_ROWS, x0:x1]
    return int(above.sum()) + int(below.sum())


def _row(k, m, cls, lum):
    top = row_top(k)
    band_m, band_c = m[top:top + ROW_HEIGHT], cls[top:top + ROW_HEIGHT]
    band_l = lum[top:top + ROW_HEIGHT]
    left = TEXT_LEFT - 3
    none = Row(k, False, None, 0, 0, EMPTY)
    text_ids = [CLASSES.index(w) for w in WORDS + ("yellow",)]
    text_all = np.isin(cls, text_ids)                # (over the whole area: the gaps too)
    text_all[:, :left] = False
    text = text_all[top:top + ROW_HEIGHT]
    width = text.shape[1]
    per_cell = np.add.reduceat(text.sum(axis=0), np.arange(0, width, CELL))
    keep = np.zeros(width, dtype=bool)
    for first, last in _runs(per_cell >= CELL_MARKS):
        x0, x1 = first * CELL, (last + 1) * CELL
        n = int(text[:, x0:x1].sum())
        if n >= LINE_MARKS and _gaps(text_all, top, x0, x1) <= CLUTTER * n:
            keep[x0:x1] = True
    if not keep.any():
        return none
    text = text & keep
    ys, xs = np.nonzero(text)
    words = frozenset((ys * width + xs).tolist())
    x0, x1 = int(xs.min()), int(xs.max())

    def row(name):
        return Row(k, True, name, x0, x1, words)

    said = np.isin(band_c, [CLASSES.index(w) for w in WORDS]) & keep
    words_at = _dense(said.sum(axis=0), left)
    if words_at is None:
        # no white or green words: a line in yellow from end to end (a
        # whisper) has no player's name
        return row(NO_NAME if x0 <= TEXT_LEFT + EDGE else None)
    if words_at <= TEXT_LEFT + EDGE:
        # the words' colour at the left edge: a line without a name, if
        # its start is that colour alone (a name under white specks is not)
        ys, xs = np.nonzero(band_m[:, words_at:words_at + LEAD])
        colour, sure = _vote(band_c[ys, xs + words_at], band_l[ys, xs + words_at])
        return row(NO_NAME if sure and colour in WORDS else None)
    # what stands between the left edge and the words
    end = words_at - 3
    ys, xs = np.nonzero(band_m[:, left:end])
    xs = xs + left
    if len(xs) < NAME_MARKS:
        return row(None)                # (a line that starts further in, or a name
                                        # too faint: not sure)
    colour, sure = _vote(band_c[ys, xs], band_l[ys, xs])
    if not sure or colour not in PLAYERS:
        return row(None)
    mine = np.unique(xs[band_c[ys, xs] == CLASSES.index(colour)])
    if (mine[0] > TEXT_LEFT + EDGE or mine[-1] < words_at - NAME_SPACE
            or (len(mine) > 1 and int(np.diff(mine).max()) > NAME_GAP)):
        return row(None)                # (not from the edge to the words in one piece)
    if _gaps(m, top, left, end) > CLUTTER * len(xs):
        return row(None)                # (the scene behind is too busy)
    return row(colour)


def alike(a, b):
    """How alike two rows' words are: the share of their marks that are
    in the same places, 0 to 1."""
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def same(a, b):
    """True if two rows' words (their `words`) are the same line's."""
    return alike(a, b) >= SAME
