"""The edge guard under both countries' play (hands/edge.py).

The game scrolls the view for as long as the cursor lies at an edge of
the screen, and the cursor lies where a click or a box ended. Norway's
trial 72 showed it; the recordings of Russia's games show the same under
its boxes. The guard was written for Norway and is not about Norway, so
it lives where both countries take it from, and Russia's whole play runs
under it too.
"""
import pytest

from bot import norway, trial
from eyes import live
from hands import edge
from tests.test_trial import FakeGame


def test_both_countries_take_the_one_guard():
    assert norway.OffEdge is edge.OffEdge and trial.OffEdge is edge.OffEdge
    assert norway.on_minimap is edge.on_minimap


def test_russias_play_runs_under_the_edge_guard(monkeypatch):
    """Russia's run puts the guard round the game's io before anything
    else of its own, so every click and box of the game goes through it:
    one aimed into the edge zone is given at the nearest point out of
    it, and the log says so; a point on the minimap is left where it is;
    everything else goes through as it came."""
    m = trial.load_map()
    g = FakeGame(m)
    seen, lines, given = {}, [], []

    class Enough(Exception):
        pass

    def counting(io, st):                           # (the first wrapper of Russia's own)
        seen["io"] = io
        raise Enough

    monkeypatch.setattr(trial, "AirCounting", counting)
    with pytest.raises(Enough):
        trial.run(g, m)
    io = seen["io"]
    assert isinstance(io, edge.OffEdge) and io.io is g

    g.log = lambda text, quiet=False: lines.append(text)
    g.click = lambda x, y, button="left": given.append(("click", x, y, button))
    g.drag = lambda *box: given.append(("drag",) + box)
    w, h = live.SCREEN
    z = live.EDGE_ZONE
    # a box that ends two pixels from the right edge, as Russia's did
    io.drag(1500, 300, w - 3, 700)
    assert given[-1] == ("drag", 1500, 300, w - 1 - z, 700)
    assert len(lines) == 1 and lines[0].startswith("edge: a drag at")
    # a box begun three pixels from the left edge
    io.drag(3, 300, 400, 700)
    assert given[-1] == ("drag", z, 300, 400, 700) and len(lines) == 2
    # a click at the top edge, with its button
    io.click(900, 2, "right")
    assert given[-1] == ("click", 900, z, "right") and len(lines) == 3
    # the minimap begins inside the zone's width: its points are not moved
    x, y = live.mm_point(0, 100)
    assert live.in_edge_zone(x, y) and edge.on_minimap(x, y)
    io.click(x, y, "right")
    assert given[-1] == ("click", x, y, "right") and len(lines) == 3
    # and a point out of the zone goes through as it came
    io.click(960, 540)
    io.drag(200, 200, 900, 600)
    assert given[-2:] == [("click", 960, 540, "left"), ("drag", 200, 200, 900, 600)]
    assert len(lines) == 3
    # whatever else the game's io has is its own
    assert io.now() == g.now() and io.units is g.units
