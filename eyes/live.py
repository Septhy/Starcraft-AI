"""The live game screen: where things are and how the map relates to it.

Measured on 1920 x 1080 full-screen pictures of a live game on the
256 x 192 tile Allied Final map, at the zoom the game starts with.
"""
import os
import sys

import numpy as np
from PIL import Image

SCREEN = (1920, 1080)
MINIMAP = {"left": 13, "top": 817, "width": 289, "height": 216}
MAP_PX = (256 * 32, 192 * 32)        # the map's size in map pixels
ZOOM = 72 / 32                       # screen pixels per map pixel
# A map point the camera is centred on shows up a little above and left
# of the middle of the screen. Estimated from two pictures; rough.
CENTRE = (960 - 40, 540 - 80)
GAME_AREA = (0, 40, 1920, 760)       # screen left, top, right, bottom free of panels
CARD_CELL = (1612, 800, 1704, 890)   # the first command button
CARD_MATCH = 12                      # how close a button must be to the template


def data_path(name):
    base = getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base, "data", name)


def minimap_point(map_x, map_y):
    """Screen pixel on the minimap for a point given in map pixels."""
    m = MINIMAP
    return (m["left"] + int(map_x / MAP_PX[0] * m["width"]),
            m["top"] + int(map_y / MAP_PX[1] * m["height"]))


def camera_after_click(screen_x, screen_y):
    """Where the camera is centred (map pixels) after a left click on the
    minimap at that screen pixel. The view cannot leave the map."""
    m = MINIMAP
    cx = (screen_x - m["left"] + 0.5) / m["width"] * MAP_PX[0]
    cy = (screen_y - m["top"] + 0.5) / m["height"] * MAP_PX[1]
    half_w, half_h = SCREEN[0] / ZOOM / 2, SCREEN[1] / ZOOM / 2
    return (min(max(cx, half_w), MAP_PX[0] - half_w),
            min(max(cy, half_h), MAP_PX[1] - half_h))


def on_screen(map_x, map_y, camera):
    """Screen pixel where a map point should appear for that camera."""
    return (int(CENTRE[0] + (map_x - camera[0]) * ZOOM),
            int(CENTRE[1] + (map_y - camera[1]) * ZOOM))


# ------------------------------------- the exact view after a minimap click
# (Norway, after trial 59.) A left click on the minimap moves the view in
# whole pixels of the old, small minimap: 128 wide, drawn 2.25 times
# bigger here, one pixel two tiles. So after a click the screen's top-left
# corner always sits on an even tile, six old pixels left of the click
# and three above it. Fitted on 47 different clicks seen in the screen
# recordings of trials 51 to 59 (1,564 frames, every one agrees) and
# checked against buildings of known place at Oslo, in Finland, at
# Murmansk and at Arkhangelsk: each lands on its picture.
# The older camera_after_click with CENTRE puts things about two tiles too
# high: good enough for boxes, not for clicking one thing or for placing a
# building on a chosen tile.
MM_X0, MM_Y0 = 12.4, 817.7     # screen x, y where the old minimap's first pixel starts
MM_SX, MM_SY = 2.25, 217 / 96  # screen pixels to one old minimap pixel
MM_HALF = (6, 3)               # old pixels from the view's left and top to the click
TILE_PX = 72                   # screen pixels a tile
MAP_TILES = (256, 192)


def view_after_click(px, py):
    """Top-left tile (left, top) of the screen after a left click on the
    minimap at screen pixel (px, py)."""
    kx = int((px - MM_X0) // MM_SX) - MM_HALF[0]
    ky = int((py - MM_Y0) // MM_SY) - MM_HALF[1]
    kx = min(max(kx, 0), int((MAP_TILES[0] - SCREEN[0] / TILE_PX) // 2))
    ky = min(max(ky, 0), MAP_TILES[1] // 2 - 2 * MM_HALF[1])
    return 2 * kx, 2 * ky


def click_for_view(left, top):
    """The minimap pixel to click so that the screen's top-left tile comes
    to (left, top), rounded to the nearest even tiles."""
    kx = max(0, int(round(left / 2)))
    ky = max(0, int(round(top / 2)))
    return (int(round(MM_X0 + (kx + MM_HALF[0] + 0.5) * MM_SX)),
            int(round(MM_Y0 + (ky + MM_HALF[1] + 0.5) * MM_SY)))


def tile_xy(tx, ty, view):
    """Screen pixel of a tile point (a tile's top-left corner; fractions
    of a tile allowed) for a view (left, top) from view_after_click."""
    return (tx - view[0]) * TILE_PX, (ty - view[1]) * TILE_PX


def mm_point(tx, ty):
    """The minimap pixel that stands for tile (tx, ty): for an order given
    on the minimap (the middle of its old pixel)."""
    return (int(round(MM_X0 + (int(tx) // 2 + 0.5) * MM_SX)),
            int(round(MM_Y0 + (int(ty) // 2 + 0.5) * MM_SY)))


def minimap_showing(screen):
    """True when the live game's minimap is on screen: its pale top
    border line is where it should be."""
    m = MINIMAP
    row = np.asarray(screen.convert("RGB")).astype(int)[
        m["top"] - 1, m["left"] + 5:m["left"] + m["width"] - 5]
    return bool(row.min() > 150 and row.std(axis=0).max() < 12)


_templates = {}


def card_cell(screen):
    """Cut the first command button out of a picture of the screen."""
    return screen.crop(CARD_CELL)


def _first_button_is(picture, name):
    """picture: the whole screen, or just the first command button."""
    if name not in _templates:
        _templates[name] = np.asarray(
            Image.open(data_path(name)).convert("RGB")).astype(int)
    if picture.size != (CARD_CELL[2] - CARD_CELL[0], CARD_CELL[3] - CARD_CELL[1]):
        picture = picture.crop(CARD_CELL)
    cell = np.asarray(picture.convert("RGB")).astype(int)
    return bool(np.abs(cell - _templates[name]).mean() < CARD_MATCH)


def barracks_selected(screen):
    """True when the first command button is the Marine button, which
    means a barracks is selected."""
    return _first_button_is(screen, "barracks_card.png")


def centre_selected(picture):
    """True when the first command button is the SCV's: a command centre
    is selected, idle or making one (the button is the same; cut from a
    picture of Russia's trial 48, where the SCV's key and button went to
    another building that was still selected). The whole screen, or the
    quick look at the first button."""
    return _first_button_is(picture, "centre_card.png")


def building_selected(picture):
    """True when something with command buttons is selected that is not
    a group of units: a building that can train or lift off."""
    return not _first_button_is(picture, "blank_card.png") and \
        not _first_button_is(picture, "units_card.png")


STOP_CELL = (1717, 800, 1809, 890)   # the second command button


def gun_selected(screen):
    """A unit that cannot move is selected, as the sieged Heavy Defensive
    Artillery: the first button is empty and the second is Stop (from the
    repository owner's pictures; units with Move have it first, nothing
    selected has no Stop)."""
    if screen is None or screen.size != (1920, 1080):
        return False
    if not _first_button_is(screen, "blank_card.png"):
        return False
    if "stop_card.png" not in _templates:
        _templates["stop_card.png"] = np.asarray(
            Image.open(data_path("stop_card.png")).convert("RGB")).astype(int)
    cell = np.asarray(screen.convert("RGB").crop(STOP_CELL)).astype(int)
    return bool(np.abs(cell - _templates["stop_card.png"]).mean() < CARD_MATCH)


def units_selected(screen):
    """True when the first command button is Move, which means units
    that can be ordered about are selected."""
    return _first_button_is(screen, "units_card.png")


def move_shown(picture):
    """True when the first command button is Move, drawn yellow or white.
    The game draws a unit's current order in white, so units on the move
    (and a building in the air that is flying somewhere) show a white
    Move button, which units_selected, fitted on the yellow one, does not
    know (the repository owner's recording; Norway trial 59)."""
    return _first_button_is(picture, "units_card.png") or \
        _first_button_is(picture, "units_moving_card.png")


def build_menu_shown(picture):
    """True when the first command button is the build menu's first
    building: what an SCV, and only an SCV, shows after B."""
    return _first_button_is(picture, "build_menu_card.png")


def placing_shown(picture):
    """True when the first command button is empty, as while a building
    is being placed (only Cancel shows then, bottom right)."""
    return _first_button_is(picture, "blank_card.png")


CANCEL_CELL = (1822, 982, 1902, 1062)    # inside the bottom-right command button
CANCEL_ICON = 300                        # yellow pixels there: a button is drawn


def cancel_shown(screen):
    """True when the card shows only Cancel: the first command button is
    empty and the bottom-right one is drawn (yellow), as while a building
    is being placed (the owner's picture: about 1,090 yellow pixels) and,
    by the game's layout, on a building under construction. With nothing
    selected the first button is empty too, but so is every other (the
    owner's picture: no yellow pixel there). Needs the whole screen: the
    quick card picture holds the first button only, and cannot tell."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return False
    if not placing_shown(screen):
        return False
    a = np.asarray(screen.convert("RGB").crop(CANCEL_CELL)).astype(int)
    return int(((a[..., 0] > 180) & (a[..., 1] > 150) & (a[..., 2] < 90)).sum()) \
        > CANCEL_ICON


RALLY_CELL = (1822, 891, 1902, 971)     # inside the right column's middle button
RALLY_ICON = 300                        # yellow pixels there: a button is drawn


def _yellow(screen, cell):
    a = np.asarray(screen.convert("RGB").crop(cell)).astype(int)
    return int(((a[..., 0] > 180) & (a[..., 1] > 150) & (a[..., 2] < 90)).sum())


def full_queue_shown(screen):
    """True when the card is that of a building of ours that stands with
    its queue full: the first command button empty (no more can be
    ordered: the game takes the unit's button away), Cancel drawn bottom
    right, and the rally point drawn above it (the right column's middle
    button). Seen in the recordings held: the Starport with five Dropships
    queued and the Barracks with five marines (13 pictures of five games;
    704 yellow pixels in the rally's button, 1,182 in Cancel's, in each).
    A building being placed, and a targeting mode, show Cancel alone (the
    530 other pictures with only Cancel: none in the rally's button);
    nothing selected shows nothing. Needs the whole screen. The fourth review of step 7b.5: read as "no building", a
    standing Starport or Barracks with five queued was a miss, and three
    misses running took it for lost."""
    if not cancel_shown(screen):
        return False
    return _yellow(screen, RALLY_CELL) > RALLY_ICON


def unreadable(picture):
    """A picture that came back black (the capture does at times; the
    hands take it again four times, and then give what they have): nothing
    can be read off it, and nothing may be concluded from it. The whole
    screen, or the quick look at the first command button."""
    if picture is None or not hasattr(picture, "convert"):
        return picture is None
    return bool(np.asarray(picture.convert("L")).mean() <= BLACK_MEAN)


BLACK_MEAN = 6                 # mean brightness at or under which a picture is
                               # black (the hands' own test of a black grab)


def building_card(picture):
    """A building's own buttons: not empty, not Move in either colour,
    not an SCV's build menu."""
    return not placing_shown(picture) and not move_shown(picture) and \
        not build_menu_shown(picture)


ATTACK_CELL = (1850, 825, 1900, 873)   # inside the third command button
ATTACK_ICON = 200                      # bright icon pixels there: an Attack button


def attack_shown(screen):
    """True when the third command button holds an icon: Attack, which
    marines and SCVs have and a Dropship or a building in the air has not
    (measured: about 560 bright pixels against 2). Needs the whole
    screen."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return False
    a = np.asarray(screen.convert("RGB").crop(ATTACK_CELL)).astype(int)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    icon = ((R > 180) & (G > 160) & (B < 110)) | (a.min(axis=2) > 200)
    return int(icon.sum()) >= ATTACK_ICON


BUILD_CELL = (1640, 1010, 1690, 1058)   # inside the bottom-left command button
BUILD_YELLOW = 200                     # yellow pixels there: an SCV's Build button


def scv_selected(screen):
    """True when the bottom-left command button is the yellow Build
    button, which only SCVs have (marines and buildings show an empty
    plate there). Norway trial 55: a click near the depots' place left two
    marines selected and they were taken for SCVs.

    It needs the whole screen. Trials 56 to 59: it was handed the quick
    card picture, which holds the first button only, cut an empty piece
    out of it and so said no every time, also with an SCV selected."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return False
    try:
        a = np.asarray(screen.convert("RGB").crop(BUILD_CELL)).astype(int)
    except Exception:
        return False
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return int(((R > 180) & (G > 160) & (B < 90)).sum()) >= BUILD_YELLOW


# ------------------------------------------------- own forces on the minimap
# Where things are DRAWN on the minimap, fitted to the known positions of
# Russia's starting units and buildings on a real picture. It is two
# pixels lower than the frame MINIMAP describes, which is still what
# clicks are worked out from (that pairing is what the trials tested).
DRAWN = {"left": 14, "top": 819, "width": 288, "height": 217}


def _drawn(screen):
    """The drawn minimap as numbers. Cut out of the picture first: the
    same numbers as from the whole screen, in a hundredth of the time
    (12 ms a look before, and every count on the minimap starts here)."""
    d = DRAWN
    box = (d["left"], d["top"], d["left"] + d["width"] + 3, d["top"] + d["height"] + 3)
    return np.asarray(screen.crop(box).convert("RGB")).astype(int)


def to_drawn(map_x, map_y):
    """(column, row) on the drawn minimap of a point in map pixels."""
    return (int(map_x / MAP_PX[0] * DRAWN["width"]),
            int(map_y / MAP_PX[1] * DRAWN["height"]))


PALE = (190, 150)              # how pale the rectangle's pixels are: white,
                               # and failing that, white over our own men
                               # (trial 47: 180 to 200, 255, 180 to 200 where
                               # it crossed them; the rectangle went unfound
                               # in one picture in twenty, and its pieces were
                               # taken for the white player)


def view_rect(a):
    """The white rectangle on the drawn minimap that marks the view:
    (left, top, right, bottom) in drawn-minimap pixels, or None. `a` is
    the drawn minimap (_drawn). At the map's edge, where one side of the
    rectangle is cut off, the missing side is worked out and may lie
    outside the map. Looked for in white first, and if it is not found
    so, again with the white drawn over our green men taken as well."""
    least = a.min(axis=2)
    for pale in PALE:
        rect = _rect_in(least >= pale)
        if rect is not None:
            return rect
    return None


BOX_RUN = 34                   # drawn pixels across the view box, its lines'
                               # ends included (trial 70, the top edge, scv_on_grass)


def _rect_in(white):
    """view_rect in one mask of pale pixels."""
    runs = []
    # (a line of the rectangle is at least 24 long with gaps of at most
    # two pixels closed, so at least 12 of its pixels are white: rows
    # with fewer hold no line and are not walked through)
    for y in np.nonzero(white.sum(axis=1) >= 12)[0].tolist():
        row = white[y].copy()           # gaps of up to 2 pixels (a dot on
        for g in (1, 2):                # the line) are closed
            row[g:-g] |= white[y][:-2 * g] & white[y][2 * g:]
        x = 0
        while x < len(row):
            if row[x]:
                x2 = x
                while x2 < len(row) and row[x2]:
                    x2 += 1
                if 24 <= x2 - x <= 38:
                    runs.append((y, x, x2 - x))
                x = x2
            else:
                x += 1
    for y, x, n in runs:
        for y2, x2, n2 in runs:
            if 12 <= y2 - y <= 22 and abs(x2 - x) <= 2 and abs(n2 - n) <= 3:
                if x == 0 and n < BOX_RUN - 2:
                    # (at the map's left edge the box's left side lies off
                    # the drawn minimap, and its lines are cut short there:
                    # the left worked out from the right side)
                    return x + n - BOX_RUN, y, x + n, y2
                return x, y, x + n, y2
    # at the map's edge one side of the box is cut off: one line with
    # its two sides running up (a bottom line) or down (a top line)
    box_h = SCREEN[1] / ZOOM / MAP_PX[1] * DRAWN["height"]
    for y, x, n in runs:
        ends = (x, min(x + n - 1, white.shape[1] - 1))
        def side(r0, r1):
            return r0 >= 0 and r1 <= white.shape[0] and all(
                white[r0:r1, max(0, c - 1):c + 2].any(axis=1).all()
                for c in ends)
        up, down = side(y - 6, y), side(y + 2, y + 8)
        if up == down:
            continue
        top = y - box_h if up else y
        return x, top, x + n, top + box_h
    return None


def camera_from_minimap(screen):
    """Where the view is, read from the white box on the minimap: the map
    point (map pixels) in the middle of the box, or None. Good to about a
    tile; used when the screen is moved by the arrow keys."""
    rect = view_rect(_drawn(screen))
    if rect is None:
        return None
    left, top = from_drawn(rect[0], rect[1])
    right, bottom = from_drawn(rect[2], rect[3])
    return (left + right) / 2, (top + bottom) / 2


VIEW_MIDDLE = (13.0, 5.2)      # tiles from a view's top-left tile to the middle of
                               # the minimap's view box (trial 70, views (104, 86)
                               # and (158, 20) after a click: 12.9 to 13.1 across,
                               # 5.1 to 5.2 down)


def view_shown(screen):
    """The view's top-left tile (as view_after_click gives it) read off the
    minimap's view box, or None if the box is not found: whether a
    picture shows the view clicked for (to within a tile)."""
    try:
        cam = camera_from_minimap(screen)
    except Exception:
        return None
    if cam is None:
        return None
    return cam[0] / 32 - VIEW_MIDDLE[0], cam[1] / 32 - VIEW_MIDDLE[1]


def view_outline(a, grow=2, rect=False):
    """The pixels of the drawn minimap on the view's white rectangle (and
    `grow` pixels either side of its lines: the lines are two pixels
    thick in places, and a side worked out at the map's edge or from a
    broken line may be a pixel off): a mask, all False if the rectangle
    is not found. The rectangle is as pale as the white player's colour,
    and it sits wherever the bot is looking. `rect`: the rectangle if it
    has been found already (view_rect)."""
    out = np.zeros(a.shape[:2], dtype=bool)
    if rect is False:
        rect = view_rect(a)
    if rect is None:
        return out
    h, w = out.shape
    c0, r0, c1, r1 = (int(round(v)) for v in rect)
    c1 -= 1                     # view_rect's right is one past the last
                                # column (trial 47: the right side's inner
                                # pixel was left showing, and counted as
                                # the white player's)
    cols = slice(max(0, c0 - grow), max(0, c1 + grow + 1))
    rows = slice(max(0, r0 - grow), max(0, r1 + grow + 1))
    for r in (r0, r1):
        if -grow <= r < h + grow:
            out[max(0, r - grow):max(0, r + grow + 1), cols] = True
    for c in (c0, c1):
        if -grow <= c < w + grow:
            out[rows, max(0, c - grow):max(0, c + grow + 1)] = True
    return out


def from_drawn(col, row):
    """Map pixels of the middle of a drawn minimap pixel."""
    return ((col + 0.5) / DRAWN["width"] * MAP_PX[0],
            (row + 0.5) / DRAWN["height"] * MAP_PX[1])


WHITE_SLOT = 6                  # the computer player drawn in white


def slot_pixels(screen, slots):
    """{slot: set of (column, row) drawn-minimap pixels in that slot's
    colour (eyes/minimap.py SLOT_COLOURS)}: its units and buildings."""
    from eyes.minimap import SLOT_COLOURS
    mm = _drawn(screen)
    out = {}
    for slot in slots:
        mask = np.abs(mm - np.array(SLOT_COLOURS[slot][1])).max(axis=2) < 45
        if slot == WHITE_SLOT:
            # the view's own rectangle is as pale as the white player
            # (trial 46: 3 to 23 "enemy" pixels round the fleet in a
            # dogfight with no enemy near, all of them the rectangle
            # of the camera that was following the fleet)
            mask &= ~view_outline(mm)
        rows, cols = np.nonzero(mask)
        out[slot] = set(zip(cols.tolist(), rows.tolist()))
    return out


class Watch:
    """Sees our own units on the minimap.

    Made from a picture taken at the very start of the game, when the
    map file says exactly where our units stand. Everything in our
    colour that is not one of those units is a building; buildings do
    not move, so from then on our colour anywhere else is a unit.
    Where a unit stood in front of a building at the start, the
    building shows through once the unit leaves; forget() removes it.
    A unit is drawn as a block about three pixels across, and one pixel
    is about 0.9 map tiles.
    """

    def __init__(self, screen, structures, units):
        mm = _drawn(screen)
        seen = {}
        for x, y in structures:
            c, r = to_drawn(x, y)
            p = mm[r, c]
            if p.max() > 140:
                seen.setdefault(tuple(int(v) // 32 for v in p), []).append(p)
        self.ok = bool(seen)
        if not self.ok:
            return
        self.colour = np.mean(max(seen.values(), key=len), axis=0)
        own = self._own(mm)
        at_units = np.zeros_like(own)
        for x, y in units:
            c, r = to_drawn(x, y)
            at_units[max(r - 1, 0):r + 2, max(c - 1, 0):c + 2] = True
        self.buildings = own & ~at_units

    def _own(self, mm):
        return np.abs(mm - self.colour).max(axis=2) < 70

    def units(self, screen):
        """Set of (column, row) drawn-minimap pixels showing our units."""
        mask = self._own(_drawn(screen)) & ~self.buildings
        rows, cols = np.nonzero(mask)
        return set(zip(cols.tolist(), rows.tolist()))


    def others(self, screen, slots):
        """Minimap pixels in the colours of the given slots (see
        eyes/minimap.py SLOT_COLOURS): other players' units and
        buildings. In a real game our own side is drawn in green and
        everyone else in their own colour."""
        return set().union(*slot_pixels(screen, slots).values())

    def hidden(self, screen):
        """The minimap pixels under the view's rectangle: nothing can be
        told there (`others` leaves the rectangle out, so a white
        player's building right under it does not show either)."""
        rows, cols = np.nonzero(view_outline(_drawn(screen)))
        return set(zip(cols.tolist(), rows.tolist()))

    def russia(self, screen):
        """Minimap pixels in Russia's own brown (112, 48, 16). The colour
        alone, taken as loosely as `others` takes it, also fits the grey-
        brown of the land drawn on the minimap (68, 56, 40 to 88, 72, 59):
        trial 69, 142 such pixels west of Russia, the ten nearest Berlin
        in Denmark, and the Dropships were sent there. Russia's brown is
        much redder than it is green; the land's is not."""
        mm = _drawn(screen)
        R, G, B = mm[..., 0], mm[..., 1], mm[..., 2]
        mask = (np.abs(R - 112) < 45) & (np.abs(G - 48) < 45) & \
            (np.abs(B - 20) < 45) & (R - G > 35)
        rows, cols = np.nonzero(mask)
        return set(zip(cols.tolist(), rows.tolist()))

    def forget(self, pixels):
        """These pixels turned out not to be units (a box there came up
        empty): a building that a unit was standing in front of at the
        start. Stop reporting them."""
        for c, r in pixels:
            self.buildings[r, c] = True


def clusters(pixels, max_w, max_h):
    """Group minimap pixels into clusters no wider than max_w and no
    taller than max_h. Returns lists of pixels, biggest cluster first."""
    left = set(pixels)
    out = []
    while left:
        c0, r0 = min(left, key=lambda p: (p[1], p[0]))
        group = [p for p in left
                 if c0 - max_w // 2 <= p[0] < c0 - max_w // 2 + max_w
                 and r0 <= p[1] < r0 + max_h]
        left.difference_update(group)
        out.append(group)
    return sorted(out, key=len, reverse=True)


# ------------------------------------------------ how many units are selected
# With several units selected, the bottom panel shows one small framed
# picture per unit, up to twelve, in two rows of six.
SLOT_ORIGIN = (617, 893)        # left, top of the first frame
SLOT_STEP = (81, 83)            # from one frame to the next: across, down
SLOT_SIZE = 72


def frame_box(i, n=12):
    """The screen box of the i-th framed picture when n units are
    selected. The game fills two rows, half the units in each (the top
    row takes the odd one): two units stand one above the other, seven
    are four and three (trials 24, 25)."""
    per_row = min(6, max(1, -(-n // 2)))
    col, row = i % per_row, i // per_row
    x = SLOT_ORIGIN[0] + col * SLOT_STEP[0]
    y = SLOT_ORIGIN[1] + row * SLOT_STEP[1]
    return (x, y, x + SLOT_SIZE, y + SLOT_SIZE)


SCV_FRAME_MATCH = 0.4                 # overlap with the SCV wireframe: an SCV
FRAME_KINDS = {"scv": "scv_frame.png", "dropship": "dropship_frame.png",
               "vulture": "vulture_frame.png", "scout": "scout_frame.png",
               "artillery": "artillery_frame.png"}


def _frame_lines(a, box):
    x0, y0, x1, y1 = box
    c = a[y0 + 8:y1 - 8, x0 + 8:x1 - 8]
    return (c.max(axis=2) > 100) & (c[..., 2] < np.maximum(c[..., 0], c[..., 1]) - 20)


def frames_like(screen, n, kind):
    """Which of the n framed pictures of a selection show a unit of
    `kind` ("scv", "dropship"), told by its wireframe. Checked on every
    recorded frame of trials 51 to 59 with several units selected (about
    900): each one found was that kind of unit, never a marine."""
    name = FRAME_KINDS[kind]
    if name not in _templates:
        _templates[name] = np.asarray(
            Image.open(data_path(name)).convert("L")) > 127
    t = _templates[name]
    a = np.asarray(screen.convert("RGB")).astype(int)
    out = []
    for i in range(n):
        m = _frame_lines(a, frame_box(i, n))
        if m.shape != t.shape:
            continue
        best = 0.0
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                r = np.roll(np.roll(t, dy, 0), dx, 1)
                best = max(best, (m & r).sum() / max(1, (m | r).sum()))
        if best >= SCV_FRAME_MATCH:
            out.append(i)
    return out


def scv_frames(screen, n):
    """Which of the n framed pictures of a selection are SCVs, told by
    their wireframe (bulky, no gun) against a marine's (Norway trial 58:
    two SCVs had been boxed into an army key with the marines)."""
    return frames_like(screen, n, "scv")


CARGO_ORIGIN = (786, 906)      # the first passenger's picture on a transport's card
CARGO_STEP = (80, 84)
CARGO_LIT = 600                # lit pixels in a 70 by 70 place: a passenger


def _cargo_places(a):
    """The boxes on a selected transport's card that hold a passenger's
    picture (four places to a row, two rows; the game fills them half to
    each row, the top one taking the odd one: five aboard are three and
    two). None of them when the first place is empty (an empty transport
    shows its armour in the lower row)."""
    places = []
    for row in range(2):
        for col in range(4):
            x0 = CARGO_ORIGIN[0] + CARGO_STEP[0] * col
            y0 = CARGO_ORIGIN[1] + CARGO_STEP[1] * row
            if int((a[y0:y0 + 70, x0:x0 + 70].max(axis=2) > 90).sum()) >= CARGO_LIT:
                places.append((x0, y0, x0 + SLOT_SIZE, y0 + SLOT_SIZE))
    first = (CARGO_ORIGIN[0], CARGO_ORIGIN[1])
    return places if places and places[0][:2] == first else []


def cargo_count(screen):
    """How many units a selected transport carries, by their pictures on
    its card (four across, two rows). An empty one shows its armour in the
    lower row and nothing in the first place: 0. Measured on the bot's
    own games: 1, 3 and 4 aboard, and empty."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return 0
    return len(_cargo_places(np.asarray(screen.convert("RGB")).astype(int)))


# A transport holds eight seats. A man takes one; a Vulture two; a tank
# four (Norway's trial 71: a Dropship with seven marines aboard was given
# three tanks six times over, and none could go in).
SEATS = {"tank": 4, "vulture": 2}


def cargo_kinds(screen):
    """What each passenger on a selected transport's card is, named as the
    pictures of a selection are (frame_kinds): the same small pictures.
    Tried on trial 71's Dropships: every marine and Elite Soldier aboard
    named rightly, with five, six, seven and eight aboard."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return []
    a = np.asarray(screen.convert("RGB")).astype(int)
    return [_kind_of(a, box) for box in _cargo_places(a)]


def cargo_seats(screen):
    """How many of a transport's eight seats are taken: one for each
    passenger, and the more a tank or a Vulture takes; one for any that
    cannot be named."""
    return cargo_count(screen) + sum(SEATS.get(k, 1) - 1 for k in cargo_kinds(screen))


HURT_GREEN = 100               # green pixels in a small picture: fewer, and the
                               # unit is damaged (whole ones measured 200 to 350)


def frames_hurt(screen, n):
    """Which of the n small pictures of a selection show a damaged unit:
    a whole unit is drawn in green, a damaged one in yellow, orange and
    red (the owner, trial 65). Measured on the bot's own games: whole,
    200 to 350 green pixels and nothing else; badly hurt, hardly any
    green."""
    a = np.asarray(screen.convert("RGB")).astype(int)
    out = []
    for i in range(n):
        x0, y0, x1, y1 = frame_box(i, n)
        c = a[y0 + 6:y1 - 6, x0 + 6:x1 - 6]
        r, g, b = c[..., 0], c[..., 1], c[..., 2]
        green = int(((g > 120) & (r < 110) & (b < 110)).sum())
        if green < HURT_GREEN:
            out.append(i)
    return out


def frames_shown(screen):
    """How many framed pictures the bottom panel shows: 2 to 12 with
    several units selected, 0 with one unit or none. Unlike
    selected_count it does not ask for a yellow Move button, so it also
    counts units that are on the move. The first place is always filled
    when several are selected; one transport alone shows its passengers'
    pictures in the same part of the panel, and their second row stands
    where the selection's does (trial 69: a Dropship with five or more
    aboard read as two to four units selected, so a click that had picked
    it counted as a miss, and no full Dropship was ever sent off)."""
    a = np.asarray(screen.convert("RGB")).astype(int)
    count = 0
    for row in range(2):
        for col in range(6):
            x = SLOT_ORIGIN[0] + col * SLOT_STEP[0]
            y = SLOT_ORIGIN[1] + row * SLOT_STEP[1]
            top = a[y - 1:y + 5, x + 8:x + SLOT_SIZE - 8].max(axis=2).max(axis=0)
            left = a[y + 8:y + SLOT_SIZE - 8, x - 1:x + 7].max(axis=2).max(axis=1)
            if (top > 120).mean() > 0.7 and (left > 120).mean() > 0.7:
                count += 1
            elif row == 0 and col == 0:
                return 0                # no first picture: not several units
    return count


def selected_count(screen):
    """How many units the game shows as selected, read from the framed
    pictures in the bottom panel: 0 to 12. One unit alone is shown
    differently (a large picture and its name) and counts as 1."""
    if not units_selected(screen):
        return 0
    a = np.asarray(screen.convert("RGB")).astype(int)
    count = 0
    for row in range(2):
        for col in range(6):
            x = SLOT_ORIGIN[0] + col * SLOT_STEP[0]
            y = SLOT_ORIGIN[1] + row * SLOT_STEP[1]
            # the frame's top and left edges are bright lines
            # (each line is a few pixels thick with soft edges, so take
            # the brightest pixel across its thickness)
            top = a[y - 1:y + 5, x + 8:x + SLOT_SIZE - 8].max(axis=2).max(axis=0)
            left = a[y + 8:y + SLOT_SIZE - 8, x - 1:x + 7].max(axis=2).max(axis=1)
            if (top > 120).mean() > 0.7 and (left > 120).mean() > 0.7:
                count += 1
    return max(count, 1)


# ------------------------------------------------------------ seen, not assumed
# (The owner, after trial 66: the bot should aim at what it sees on the
# screen, as a player does, not at where a thing ought to be.)
RING_LEAST = 120               # green pixels: a selection ring is there
RING_REACH = (260, 200)        # screen pixels round the guess it is looked for in


def selected_ring(screen, near, reach=RING_REACH):
    """The green ring the game draws round the one selected unit, looked
    for round a screen point: (middle x, y of its top, width), or None. Measured
    in trial 66 on a Dropship centred with Ctrl+C: ring 916 to 1027 across
    with its top at 439, the unit's body right at that top; the bot had
    clicked 40 pixels higher and missed it every time."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return None
    a = np.asarray(screen.convert("RGB")).astype(int)
    l, t, r, b = GAME_AREA
    x0, x1 = max(l, int(near[0] - reach[0])), min(r, int(near[0] + reach[0]))
    y0, y1 = max(t, int(near[1] - reach[1])), min(b, int(near[1] + reach[1]))
    g = a[y0:y1, x0:x1]
    m = (g[..., 1] > 120) & (g[..., 0] < 80) & (g[..., 2] < 100) & \
        (g[..., 1] - g[..., 0] > 50)
    if int(m.sum()) < RING_LEAST:
        return None
    ys, xs = np.nonzero(m)
    w = int(xs.max() - xs.min())
    # the ring's two ends lie at its middle height; its top (where the
    # body of what flies is drawn) a quarter of its width above that
    ends = (xs <= xs.min() + 6) | (xs >= xs.max() - 6)
    e = ys[ends]
    mid = float(e[e <= e.min() + 24].mean())    # (not its life bar, below)
    return (int((xs.min() + xs.max()) / 2) + x0, int(mid - w / 4) + y0, w)


ERROR_BOX = (760, 660, 1160, 695)   # where the game writes "Must target
                                    # passable terrain." and the like
ERROR_LIT = 300


def error_line(screen):
    """True when the game shows an error line over the panel (trial 66:
    every mine click drew "Must target passable terrain.")."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return False
    l, t, r, b = ERROR_BOX
    g = np.asarray(screen.convert("RGB")).astype(int)[t:b, l:r]
    m = (g.min(axis=2) > 150) & (g.max(axis=2) - g.min(axis=2) < 40)
    return int(m.sum()) >= ERROR_LIT


BEACON_LEAST = 30              # cyan pixels: a beacon is in view (it pulses:
                               # 39 to 1,849 measured)
BEACON_WIDTH = (110, 210)      # screen pixels across (measured: 159)
BEACON_BODY = (110, 80)        # screen pixels from the middle one of its lights,
                               # across and down, within which a light is its
                               # own (its lights are 160 across and 116 high)


def beacon_seen(screen):
    """The middle of a Protoss beacon on the game screen, by its cyan
    lights, or None (trial 66: Oslo's stood 70 pixels from where the map
    put it, and every mine was aimed at the rocks beside it)."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return None
    l, t, r, b = GAME_AREA
    g = np.asarray(screen.convert("RGB")).astype(int)[t:b, l:r]
    m = (g[..., 2] > 170) & (g[..., 1] > 150) & (g[..., 0] < 140) & \
        (g[..., 2] - g[..., 0] > 70)
    if int(m.sum()) < BEACON_LEAST:
        return None
    ys, xs = np.nonzero(m)
    # (its own lights only: those within a beacon's size of the middle one.
    # Trial 74: a Dropship of ours hovered 200 pixels above Oslo's, its
    # engines' glow was taken into the box, and the middle was read 62 to
    # 76 pixels too high at five mine orders of ten)
    body = (np.abs(xs - np.median(xs)) <= BEACON_BODY[0]) & \
        (np.abs(ys - np.median(ys)) <= BEACON_BODY[1])
    if int(body.sum()) < BEACON_LEAST:
        return None
    xs, ys = xs[body], ys[body]
    w = int(xs.max() - xs.min())
    if not BEACON_WIDTH[0] <= w <= BEACON_WIDTH[1]:
        return None
    return (int((xs.min() + xs.max()) / 2) + l, int((ys.min() + ys.max()) / 2) + t)


MINES_BOX = (1008, 1044, 1028, 1062)    # screen: where the number of mines left
                               # stands on the third small picture of a Light
                               # Tank's panel (trial 74's recording: the number
                               # at 1016 to 1023 across, 1047 to 1059 down)
MINES_BRIGHT = 140             # a pixel of the number: every channel above this
                               # (it is written in white on black)
MINES_OFF = 6                  # pixels of a number's shape that may differ (in
                               # trial 74's frames none did, at fifteen reads)
_MINE_DIGITS = None


def mines_left(screen):
    """How many Spider Mines the one Light Tank selected still carries: the
    number on the mines' picture in its panel, 1 to 3, or None when no
    number is read there (something else selected, a picture that is no
    game screen, or a number not known: no picture of a 0 has been seen).
    Trial 74: nothing checked that a mine was laid, and six of the first
    ten ordered were not."""
    global _MINE_DIGITS
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return None
    if _MINE_DIGITS is None:
        import json
        with open(data_path("mine_digits.json")) as f:
            _MINE_DIGITS = {int(k): np.array([[c == "#" for c in row] for row in rows])
                            for k, rows in json.load(f)["digits"].items()}
    l, t, r, b = MINES_BOX
    m = np.asarray(screen.convert("RGB")).astype(int)[t:b, l:r].min(axis=2) > MINES_BRIGHT
    if not m.any():
        return None
    ys, xs = np.nonzero(m)
    shape = m[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    best = None
    for n, digit in _MINE_DIGITS.items():
        if digit.shape == shape.shape:
            off = int((digit != shape).sum())
            if off <= MINES_OFF and (best is None or off < best[0]):
                best = (off, n)
    return best[1] if best else None


def slot_at(screen, tx, ty, slot, reach=2):
    """Minimap pixels in a slot's colour round a tile: is anything of that
    player still there? None when the picture is no game screen."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return None
    from eyes.minimap import SLOT_COLOURS
    mm = _drawn(screen)
    c, r = to_drawn(tx * 32, ty * 32)
    sub = mm[max(0, r - reach):r + reach + 1, max(0, c - reach):c + reach + 1]
    return int((np.abs(sub - np.array(SLOT_COLOURS[int(slot)][1])).max(axis=2) < 45).sum())


BAR_SHIP = (90, 135)           # screen pixels across: a Dropship's life bar
                               # (measured 104 to 115; a marine's is about 40)
BAR_TALL = 12                  # at most this tall
BAR_BELOW = 68                 # the bar hangs this far under its body


def selected_rings(screen, wide=BAR_SHIP):
    """Every large selected unit on the game screen, by the green life
    bar drawn under it: (x, y) of its body for each, left to right. With
    the Dropships' key pressed these are the Dropships in view, seen in
    one look and without picking any of them (the owner, trial 67: they
    load by eye). The ring itself is half hidden by the body; the bar
    never is. A marine's bar is a third as wide and is left out; so is
    anything taller than a bar (a word of green chat text is as wide).
    Two Dropships side by side show one bar twice as long: both are
    given; one above the other show two bars a few pixels apart: both
    (trial 69: the Dropships stood in a clump at their rally point and
    only two of six were found)."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return []
    l, t, r, b = GAME_AREA
    g = np.asarray(screen.convert("RGB")).astype(int)[t:b, l:r]
    # (the bar's green: bright in the game's own picture; in the
    # recorder's compressed frames its short pieces run into the dark
    # between them and come out as dull as 32, 72, 37)
    m = (g[..., 1] > 60) & (g[..., 1] > g[..., 0] + 30) & \
        (g[..., 1] > g[..., 2] + 25)
    k = 3
    h, w = m.shape
    cells = m[:h - h % k, :w - w % k].reshape(h // k, k, w // k, k).any(axis=(1, 3))
    # (the bar is drawn in short pieces with dark between: joined)
    cells[:, 1:] |= cells[:, :-1].copy()
    cells[:, :-1] |= cells[:, 1:].copy()
    most = 2 * wide[1] + 20             # two bars end to end
    runs = {}                           # row -> [(first cell, last cell)]
    for j in range(cells.shape[0]):
        xs = np.nonzero(cells[j])[0]
        if not len(xs):
            continue
        cut = np.nonzero(np.diff(xs) > 1)[0]
        for a0, a1 in zip(np.r_[0, cut + 1], np.r_[cut, len(xs) - 1]):
            if wide[0] <= (xs[a1] - xs[a0] + 1) * k <= most:
                runs.setdefault(j, []).append((int(xs[a0]), int(xs[a1])))
    bars, used = [], set()
    for j in sorted(runs):
        for x0, x1 in runs[j]:
            if (j, x0, x1) in used:
                continue
            # the rows right under it that hold the same run, end to end:
            # one bar (a bar is the same length in every row; letters are
            # not, and a ring's lower edge is far shorter)
            rows = [j]
            jj = j + 1
            while jj in runs:
                same = [(y0, y1) for y0, y1 in runs[jj]
                        if abs(y0 - x0) <= 2 and abs(y1 - x1) <= 2]
                if not same:
                    break
                used.add((jj,) + same[0])
                rows.append(jj)
                jj += 1
            if not 2 <= len(rows) <= 4:
                continue                # a line (a box being dragged), or text
            y = j * k + t
            width = (x1 - x0 + 1) * k
            if width <= wide[1] + 6:
                bars.append(((x0 + x1 + 1) * k // 2 + l, y))
            else:                       # two side by side
                half = (wide[0] + wide[1]) // 4
                bars.append((x0 * k + half + l, y))
                bars.append(((x1 + 1) * k - half + l, y))
    out = []
    for x, y in sorted(bars):
        if any(abs(x - a) <= 24 and abs(y - c) <= 14 for a, c in out):
            continue                    # (the same one twice, or one right
        out.append((x, y))              # over another: its turn comes)
    return [(int(x), int(y - BAR_BELOW)) for x, y in out]


# ------------------------------------------------------------- who is selected
# (Trial 68: the loading boxed the men and then kept "the first picture
# that is not an SCV, a Dropship or a Vulture", which was a fighter, as
# they come first in the panel: three fighters were sent at a Dropship
# again and again and nobody boarded. Every picture is now named.)
KINDS = ("marine", "ghost", "kerrigan", "tank", "fighter", "dropship", "scv",
         "vulture")
KIND_SURE = 0.48               # overlap with a kind's picture: it is that kind
KIND_CLEAR = 0.1               # and this much above the next best
_kinds = {}


def _fat(m):
    out = m.copy()
    out[1:] |= m[:-1]
    out[:-1] |= m[1:]
    out[:, 1:] |= m[:, :-1]
    out[:, :-1] |= m[:, 1:]
    return out


def _frame_shape(a, box):
    """The lines of a small picture, whatever colour its health gives them
    (green, yellow, red): brighter than half the picture's brightest, and
    not the blue of its frame."""
    x0, y0, x1, y1 = box
    c = a[y0 + 8:y1 - 8, x0 + 8:x1 - 8]
    warm = np.maximum(c[..., 0], c[..., 1])
    top = np.percentile(warm, 97)
    if top < 60:
        return np.zeros(warm.shape, bool)
    return (warm > max(45, 0.5 * top)) & (warm > c[..., 2] + 20)


def _kind_of(a, box):
    """The kind a small framed picture shows (see frame_kinds), or None."""
    if not _kinds:
        for k in KINDS:
            _kinds[k] = _fat(np.asarray(
                Image.open(data_path(f"kind_{k}.png")).convert("L")) > 127)
    m = _frame_shape(a, box)
    if m.sum() < 60:
        return None
    m = _fat(m)
    scores = []
    for k, t in _kinds.items():
        best = 0.0
        for dy in (-2, -1, 0, 1, 2):
            for dx in (-2, -1, 0, 1, 2):
                r = np.roll(np.roll(t, dy, 0), dx, 1)
                best = max(best, (m & r).sum() / max(1, (m | r).sum()))
        scores.append((best, k))
    scores.sort(reverse=True)
    return scores[0][1] if scores[0][0] >= KIND_SURE and \
        scores[0][0] - scores[1][0] >= KIND_CLEAR else None


def frame_kinds(screen, n):
    """What each of the n small pictures of a selection shows: "marine",
    "ghost" (the Rifle Soldier), "kerrigan" (the Elite Soldier), "tank",
    "fighter", "dropship", "scv" or "vulture"; None for one that is none
    of these. The pictures were made from trial 68's recording, each by
    the vote of up to 150 examples, and tried on trials 66 to 68: every
    whole unit named rightly, damaged ones (thin red lines) too."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return [None] * n
    a = np.asarray(screen.convert("RGB")).astype(int)
    return [_kind_of(a, frame_box(i, n)) for i in range(n)]


# ------------------------------------------------------ our men on the screen
# (The owner, after trial 68: the bot must look at the game screen and
# box its troops only where it sees them, not drag boxes over ground it
# has not looked at.)
PAD_LEAST = 12                 # lit pixels: a patch of our colour worth counting
PAD_MOST = 26                  # screen pixels across or high: a shoulder pad;
                               # more is a building's panel
PAD_FILL = 0.3                 # of its box lit (a pad is a blob; letters are not)
PAD_JOIN = 30                  # pads this near are one man's two shoulders


def _orange(a):
    """Norway's orange as it shows on its men (measured: 217, 129, 28 to
    255, 150, 20). The Dropships' stripes are mostly duller; Russia's
    brown (112, 48, 20) is far off."""
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return (R > 180) & (G > 90) & (G < 200) & (B < 90) & (R - G > 40)


def _patches(m, k=2):
    """Connected patches of a mask: (lit pixels, x0, y0, x1, y1)."""
    from collections import deque
    h, w = m.shape
    g = m[:h - h % k, :w - w % k].reshape(h // k, k, w // k, k)
    cnt = g.sum(axis=(1, 3))
    cells = cnt > 0
    seen = np.zeros_like(cells)
    out = []
    for j0, i0 in zip(*np.nonzero(cells)):
        if seen[j0, i0]:
            continue
        seen[j0, i0] = True
        todo = deque([(j0, i0)])
        n = 0
        x0 = x1 = i0
        y0 = y1 = j0
        while todo:
            j, i = todo.popleft()
            n += int(cnt[j, i])
            x0, x1, y0, y1 = min(x0, i), max(x1, i), min(y0, j), max(y1, j)
            for dj in (-1, 0, 1):
                for di in (-1, 0, 1):
                    y, x = j + dj, i + di
                    if 0 <= y < cells.shape[0] and 0 <= x < cells.shape[1] \
                            and cells[y, x] and not seen[y, x]:
                        seen[y, x] = True
                        todo.append((y, x))
        out.append((n, int(x0 * k), int(y0 * k), int((x1 + 1) * k), int((y1 + 1) * k)))
    return out


# The game view is not free of buttons right down to its lower edge: the
# two buttons over the minimap (Alliances and Messaging) and the top of the
# command card reach up into it. Trial 69: the Alliances button's yellow
# was taken for a man, a box was dragged over it eight times, and each
# time the Alliances window opened over the game and swallowed every click
# that followed (the Vultures stayed shut in at the camp because of it).
HUD_CORNERS = [(0, 700, 385, 760), (1560, 735, 1920, 760)]


def on_hud(x, y, margin=0):
    """True for a screen point on, or within `margin` of, the panel
    corners that reach into the game view."""
    return any(l - margin <= x <= r + margin and t - margin <= y <= b + margin
               for l, t, r, b in HUD_CORNERS)


# The game scrolls the view for as long as the cursor is in a narrow zone
# along an edge of the screen, about 80 tiles a second, with the mouse
# button up or down. A box that ends there, or a click given there, leaves
# the cursor in it until the next click or box. Trial 72: three boxes of
# the second gathering for Finland ended at x = 1916, and in the 3.3 s the
# cursor lay there the view ran from the camp to the map's east end (114
# tiles); the later boxes were drawn over other ground. What the
# recordings show (the logs' boxes and clicks, the recorder's mouse, and
# the view read off the minimap's view box):
# - the right side: at x = 1917 and 1916, where some 320 boxes of both
#   countries ended, the view moved wherever two pictures can show it
#   (trial 72, and some twenty boxes of Russia's trials 42 to 48); at 1914
#   it moved too (Russia's trial 46, 8 tiles in 0.2 s); at 1911 it did not
#   (Russia's trial 43, a tenth of a second), nor at 1899 (trial 67, 0.9
#   s, twice) or at 1894 (trial 67, 21 s);
# - the left side: a box begun at x = 3 moved it some 6 tiles while the
#   button went down (Russia's trials 47 and 48, seven boxes); one begun
#   at x = 4 never did (trial 68, thirteen boxes), nor at 6, 7 or 10, nor
#   the cursor at rest at 12 (trial 69, 0.4 s, twice);
# - the top and the bottom: the cursor never rested there with room for
#   the view to move, so nothing is known; taken to be no wider.
# So the zone is 4 pixels wide on the left and 6 to 8 on the right.
EDGE_ZONE = 16                 # screen pixels from every edge of the screen in
                               # which the cursor is never left (a proposal: twice
                               # the widest the zone can be by what was seen)


def in_edge_zone(x, y):
    """True for a screen point within EDGE_ZONE of an edge of the screen:
    the cursor left there may scroll the view."""
    return not (EDGE_ZONE <= x <= SCREEN[0] - 1 - EDGE_ZONE and
                EDGE_ZONE <= y <= SCREEN[1] - 1 - EDGE_ZONE)


def off_edge(x, y):
    """The screen point nearest (x, y) where the cursor may be left: out
    of the screen's edge zone."""
    return (min(max(x, EDGE_ZONE), SCREEN[0] - 1 - EDGE_ZONE),
            min(max(y, EDGE_ZONE), SCREEN[1] - 1 - EDGE_ZONE))


WINDOW_PATCHES = [(640, 62), (960, 62), (1285, 62), (640, 420), (1285, 420)]


def window_open(screen):
    """True when one of the game's own windows lies over the game view
    (the Alliances window, trial 69): its dark blue, even and the same at
    five places along its edges (measured 6 to 16, 18 to 23, 42 to 56).
    While it is open the game takes no orders; Esc closes it."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return False
    a = np.asarray(screen.convert("RGB")).astype(int)
    for x, y in WINDOW_PATCHES:
        c = a[y - 6:y + 6, x - 6:x + 6].reshape(-1, 3)
        r, g, b = c.mean(axis=0)
        if not (r < 30 and 10 < g < 35 and 35 < b < 70 and b - r > 25
                and c.std(axis=0).max() < 9):
            return False
    return True


def _brown(a):
    """Russia's brown as it shows on its men, read strictly (measured on
    Norway's trials 67 and 70: shoulder pads about (86-93, 39-46, 18-23),
    a tank's trim (87, 43, 23)): dark, well saturated, red over green by
    two to three. Taken loosely, Norway's dark orange shading, blood and
    bare dirt fit it too (4.12.2026: at Oslo with no Russian there, a
    looser rule found six or more in 182 of 294 pictures, this one at
    most four)."""
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return (R >= 62) & (R <= 150) & (100 * G >= 33 * R) & (100 * G <= 53 * R) & \
        (100 * B <= 36 * R) & (R - G >= 30)


def _teal(a):
    """The UK's teal as it shows on its units (measured: men's pads about
    (33, 100, 84), hue 164; tanks, bunkers and ships 166 to 168; its
    planes darker): green over red by half or more, blue a little under
    green (hue 146 to 176, the pad's median then held to its band)."""
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    return (G >= B) & (G > R) & (60 * (B - R) >= 26 * (G - R)) & \
        (60 * (B - R) <= 56 * (G - R)) & (G >= 50) & (G <= 200) & \
        (100 * (G - R) >= 45 * G)


def _hue(q):
    """The median hue (degrees) of an n by 3 array of colours."""
    q = q.astype(float)
    R, G, B = q[:, 0], q[:, 1], q[:, 2]
    mx, mn = q.max(axis=1), q.min(axis=1)
    d = np.maximum(mx - mn, 1)
    h = np.where(mx == R, ((G - B) / d) % 6,
                 np.where(mx == G, (B - R) / d + 2, (R - G) / d + 4))
    return float(np.median(60 * h))


# Each side's men as data (CLAUDE.md: what differs between factions is
# data): the colour's pixels, the least lit pixels of a pad, and for the
# allies (whom Norway counts at a drop zone, and never boxes) the band
# their pads' median hue falls in, the least median blue, whether a pad
# by a white-hot core is a weapon's spark, not a man, and whether the
# chat's lines (written in the players' colours) are left out. Norway's
# orange is read exactly as before.
TEAM_COLOURS = {
    # Norway (slot 4): its own men, boxed and loaded
    "orange": {"mask": _orange, "least": PAD_LEAST, "hue": None, "blue": 0,
               "spark": False, "chat": False},
    # Russia (slot 5): shoulder pads hue 17.5 to 19.8; blood on grass is
    # 12 to 14, Norway's dark orange 23.6 to 28.9 with no blue in it
    "brown": {"mask": _brown, "least": 10, "hue": (15.0, 22.5), "blue": 12,
              "spark": False, "chat": True},
    # the UK (slot 2): a man's pad is 25 lit pixels or more; a Missile
    # Turret's lights (teal on every turret) and the beacon's specks are
    # smaller, and a weapon's spark has a white core
    "teal": {"mask": _teal, "least": 24, "hue": (150.0, 172.0), "blue": 0,
             "spark": True, "chat": True},
}
CHAT_AREA = (0, 470, 720, 700)  # screen box where chat lines show (as trial.CHAT_BAND)
SPARK_CORE = 3                 # white-hot pixels by a pad that make it a spark


def team_pads(screen, colour):
    """The pads of one side's colour on the game screen: (x, y, lit
    pixels) for each, the kills list and the panels' corners left out."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return []
    spec = TEAM_COLOURS[colour]
    l, t, r, b = GAME_AREA
    # (the game view cut out first, in 16 bits: every colour rule's sums
    # stay under 26,000; 150 ms to 60 for both allies' colours, the same
    # pads, 4.12.2026)
    a = np.asarray(screen.convert("RGB"))[t:b, l:r].astype(np.int16)
    m = spec["mask"](a)
    m[:260, :32] = False            # the kills list's coloured squares
    for hl, ht, hr, hb in HUD_CORNERS:  # the panels' corners: not the game
        m[max(0, ht - t - 12):hb - t, max(0, hl - l - 12):hr - l + 12] = False
    if spec["chat"]:
        x0, y0, x1, y1 = CHAT_AREA
        m[max(0, y0 - t):y1 - t, max(0, x0 - l):x1 - l] = False
    pads = []
    for n, x0, y0, x1, y1 in _patches(m):
        w, h = x1 - x0, y1 - y0
        if not (n >= spec["least"] and w <= PAD_MOST and h <= PAD_MOST and
                n >= PAD_FILL * w * h):
            continue
        if spec["hue"] is not None or spec["blue"]:
            q = a[y0:y1, x0:x1][m[y0:y1, x0:x1]]
            if spec["hue"] is not None and \
                    not spec["hue"][0] <= _hue(q) <= spec["hue"][1]:
                continue
            if spec["blue"] and float(np.median(q[:, 2])) < spec["blue"]:
                continue
        if spec["spark"]:
            box = a[max(0, y0 - 4):y1 + 4, max(0, x0 - 4):x1 + 4]
            if int(((box[..., 1] > 215) & (box[..., 2] > 180)).sum()) >= SPARK_CORE:
                continue
        pads.append(((x0 + x1) // 2 + l, (y0 + y1) // 2 + t, n))
    return pads


def join_pads(pads, away=(), clear=(66, 56)):
    """One screen point for each man: pads within PAD_JOIN of each other
    are one man's two shoulders. Men within `clear` of an `away` point
    are left out."""
    men = []
    left = sorted((p[0], p[1]) for p in pads)
    while left:
        p = left.pop(0)
        grp = [p]
        for q in left[:]:
            if abs(q[0] - p[0]) <= PAD_JOIN and abs(q[1] - p[1]) <= PAD_JOIN:
                grp.append(q)
                left.remove(q)
        x = sum(g[0] for g in grp) // len(grp)
        y = sum(g[1] for g in grp) // len(grp)
        if any(abs(x - ax) <= clear[0] and abs(y - ay) <= clear[1]
               for ax, ay in away):
            continue
        men.append((int(x), int(y)))
    return men


def men_seen(screen, away=(), clear=(66, 56)):
    """Our men on the game screen, as the bot sees them: one screen point
    for each, from the orange of their shoulder pads (two pads close
    together are one man). Points within `clear` of an `away` point (the
    Dropships' bodies, whose stripes are orange too) are left out. Tried
    on trial 68's field: 56 found of some 60 marines, 2 on the Barracks'
    panels and 2 on white mechs with orange lamps."""
    return join_pads(team_pads(screen, "orange"), away, clear)


# What stands on a supply depot's place by Arkhangelsk (trial 75, measured
# on the place's 3 by 2 tiles in the pictures of 118, 135 and 160 s: the
# ground there is dark grass):
#                      lit pixels     Norway's orange
#   bare ground        0.00 to 0.01   0
#   a depot being      0.04 to 0.08   0 (18 to 91 with an SCV at it)
#   built, or halted
#   a depot finished   0.23 to 0.27   472 to 613
#   Russia's depot     0.15           5
#   half in the place
DEPOT_LIT = 90                 # a pixel's brightest colour above the ground's
DEPOT_BARE = 0.02              # lit share under which the place is bare
DEPOT_FULL = 0.18              # lit share of a finished depot, at least
DEPOT_ORANGE = 300             # and this much of our orange on its panels


def depot_seen(screen, box):
    """What stands in a supply depot's place, a box of the screen (its
    3 by 2 tiles): "finished" (a depot of ours stands, its orange panels
    shown), "empty" (bare ground) or "unfinished" (anything else: one
    being built or left half built, as far as one look can tell; an SCV
    or men on bare ground and another's building read so too, which is
    why the game's own footprint is asked before anything is built).
    None if the box does not lie in the game view."""
    if screen is None or tuple(getattr(screen, "size", ())) != tuple(SCREEN):
        return None
    l, t, r, b = (int(v) for v in box)
    gl, gt, gr, gb = GAME_AREA
    if l < gl or t < gt or r > gr or b > gb or \
            any(on_hud(x, y) for x in (l, r) for y in (t, b)):
        return None
    a = np.asarray(screen.convert("RGB"))[t:b, l:r].astype(np.int16)
    lit = float((a.max(axis=2) > DEPOT_LIT).mean())
    if lit < DEPOT_BARE:
        return "empty"
    if lit >= DEPOT_FULL and int(_orange(a).sum()) >= DEPOT_ORANGE:
        return "finished"
    return "unfinished"


def allies_seen(screen, colours=("brown", "teal")):
    """Our allies' men on the game screen, by colour: {colour: [screen
    points]}, one a man (a tank's trim or a ship's pods count as one or
    two). Roughly how many, for a trade: never a box is drawn round them.
    Tried on the recordings (4.12.2026): Russia's men at Norway's second
    drop zone of trial 70, 16 read (about 11 men, two tanks and blood);
    the UK's base, 37; at Oslo with no ally there, 294 pictures: brown 0
    in 240 and never more than 4, teal 0 in 268 and never more than 2. In
    Russia's heaviest fights a few of the cyan hit sparks still read as
    teal (1 to 7 a picture, among 30 to 50 of Russia's men). A second
    picture does not sort them out: walking men and planes move too far
    between two."""
    return {colour: join_pads(team_pads(screen, colour)) for colour in colours}
