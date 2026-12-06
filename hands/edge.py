"""The cursor kept out of the screen's edge zone, for every faction.

The game scrolls the view for as long as the cursor lies in a narrow
zone along an edge of the screen (eyes/live.EDGE_ZONE), and the cursor
lies where a click or a box ended until the next one. Norway's trial 72:
three boxes ended at x = 1916 and the view ran from the camp to the
map's east end, so the boxes after them were drawn over other ground.
The recordings held show the same under Russia's boxes (some 320 of them
ended two or three pixels from the right edge, and seven began three
pixels from the left one).

`OffEdge` is the last guard under a faction's whole play: it wraps the
game's io, and whoever aims a click, a box or a hover into the zone has
it given at the nearest point out of it. It was written for Norway
(bot/norway.py) and is here because it is not about Norway: Russia's
play (bot/trial.py) runs under it too.
"""
from eyes import live


def on_minimap(x, y):
    """A screen point on the minimap (inside the panel, bottom left)."""
    return live.MM_X0 - 1 <= x <= live.MM_X0 + 128 * live.MM_SX + 1 and \
        live.MM_Y0 - 1 <= y <= live.MM_Y0 + 96 * live.MM_SY + 1


class OffEdge:
    """The game's io with the cursor never left in the screen's edge zone
    (live.EDGE_ZONE: there the game scrolls the view for as long as the
    cursor stays, and it stays where a click or a box ended until the
    next one; trial 72). Whoever aims is to keep out of the zone itself
    (box_round, box_within, in_free_area); this is the last guard, under
    every job and every faction's play: a click, a box or a hover with a
    point in the zone is given at the nearest point out of it, and the
    log says so, so that whoever aimed there is found. A point on the
    minimap is left where it is: moved, it would be another place on the
    map, and the minimap begins 13 pixels from the screen's left edge,
    where the cursor at rest did not move the view (trial 69, at 12
    pixels, twice). Nothing else is changed: every other input goes
    through as it came."""

    # the inputs that take screen points: where the first x is among
    # their arguments, and how many points follow one another
    POINTS = {"click": (0, 1), "hover": (0, 1), "click_with": (1, 1),
              "drag": (0, 2), "drag_with": (1, 2)}

    def __init__(self, io):
        object.__setattr__(self, "io", io)

    def __setattr__(self, name, value):
        setattr(self.io, name, value)   # (it is the game's io, but for the edge)

    def __getattr__(self, name):
        real = getattr(self.io, name)   # (an io without it has none here either)
        if name not in self.POINTS:
            return real
        first, points = self.POINTS[name]

        def give(*a, **kw):
            a = list(a)
            for i in range(first, min(first + 2 * points, len(a) - 1), 2):
                x, y = a[i], a[i + 1]
                if live.in_edge_zone(x, y) and not on_minimap(x, y):
                    a[i], a[i + 1] = live.off_edge(x, y)
                    self.io.log(f"edge: a {name} at {int(x)}, {int(y)} would leave "
                                f"the cursor in the screen's edge zone: given at "
                                f"{int(a[i])}, {int(a[i + 1])}")
            return real(*a, **kw)
        return give
