"""Our allies' men on the game screen (eyes/live.py: allies_seen), on
pictures from the recordings: Russia's brown and the UK's teal, counted
where the camera sees them (the owner, 4 December 2026: "don't count men
from mini map dots"). Each side's colour is data (live.TEAM_COLOURS);
Norway's own orange is read as it always was."""
import os

from PIL import Image

from eyes import live

DATA = os.path.join(os.path.dirname(__file__), "data")


def picture(name):
    return Image.open(os.path.join(DATA, name)).convert("RGB")


def test_russia_s_men_at_norway_s_drop_zone():
    """Trial 70's second drop zone, as Norway's look at it saw it: about
    eleven of Russia's men and two of its tanks (and a little blood). The
    minimap had 55 allied pixels within 8 tiles there, a man a pixel; the
    model that counted the picture said none."""
    seen = live.allies_seen(picture("allies_russia_drop_zone_trial70.jpg"))
    assert 12 <= len(seen["brown"]) <= 18
    assert seen["teal"] == []
    # (the men stand where the picture shows them, in the game view)
    l, t, r, b = live.GAME_AREA
    assert all(l <= x <= r and t <= y <= b for x, y in seen["brown"])
    assert sum(1 for x, y in seen["brown"] if x > 1400 and y > 580) >= 4   # the group at the right


def test_the_uk_s_units():
    """The UK's base (men, tanks, a Goliath, bunkers, Battlecruisers), and
    seven of its Goliaths standing by a bunker."""
    base = live.allies_seen(picture("allies_uk_base.jpg"))
    assert len(base["teal"]) >= 30 and len(base["brown"]) <= 3
    goliaths = live.allies_seen(picture("allies_uk_goliaths.jpg"))
    assert len(goliaths["teal"]) >= 12 and goliaths["brown"] == []


def test_norway_s_men_turrets_and_the_beacon_are_no_allies():
    """Norway's own men and bunkers at trial 69's drop zone, and its camp by
    Oslo with two Missile Turrets (their lights are teal on every turret)
    and a beacon: at most one of either colour, and Norway's men are read
    as Norway's."""
    for name in ("allies_none_norway_zone_trial69.jpg", "allies_none_oslo_turrets_trial65.jpg"):
        pic = picture(name)
        seen = live.allies_seen(pic)
        assert len(seen["brown"]) <= 1 and len(seen["teal"]) <= 1, name
        assert len(live.men_seen(pic)) >= 4, name


def test_sparks_in_russia_s_fights_are_few():
    """Trial 47: Russia's men under fire, cyan hit sparks all over them
    (the UK's hue). Those with a white-hot core are left out; a few still
    read as teal, among some thirty of Russia's men."""
    seen = live.allies_seen(picture("allies_sparks_trial47.jpg"))
    assert len(seen["brown"]) >= 25
    assert len(seen["teal"]) <= 8


def test_the_colours_are_data_and_norway_s_reading_is_as_before():
    assert {"orange", "brown", "teal"} <= set(live.TEAM_COLOURS)
    for spec in live.TEAM_COLOURS.values():
        assert callable(spec["mask"]) and spec["least"] > 0
    pic = picture("allies_none_norway_zone_trial69.jpg")
    assert live.men_seen(pic) == live.join_pads(live.team_pads(pic, "orange"))
    assert live.allies_seen(pic, colours=("brown",)) == {"brown": []}
    # nothing to read on anything but a whole screen
    assert live.allies_seen(None) == {"brown": [], "teal": []}
    assert live.team_pads(Image.new("RGB", (300, 200)), "teal") == []
