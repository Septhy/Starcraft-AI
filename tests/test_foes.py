"""What the enemy has on the screen (eyes/foes.py), on pictures from
Russia's trials 43 to 47, Norway's 51, 61 and 62 and the reference
recording (a game watched, at Berlin), and what the fleet does about
it."""
import os

import numpy as np
from PIL import Image

from bot import trial
from eyes import foes, live

DATA = os.path.join(os.path.dirname(__file__), "data")


def picture(name):
    return Image.open(os.path.join(DATA, name)).convert("RGB")


def test_battlecruisers_with_nothing_under_them_are_read_as_such():
    """Trial 45, 12:29: four red Battlecruisers over open ground, not a
    man under them, eight of our Scouts seven tiles off. The bot kept
    back. (The owner: "there are times when brown should commit its
    scouts".) They are Germany's Battleships (850, 70 at aircraft): eight
    Scouts win the trade against them and go; six do not."""
    seen = foes.read(picture("foes_ships_trial45.jpg"))
    assert 3 <= seen.ships <= 5 and seen.men == 0
    assert all(100 < x < 560 and 240 < y < 660 for x, y, k in seen.bodies)
    body, words = trial.strike_choice(seen, live.CENTRE, 8)
    assert body is not None and "the trade is ours" in words
    assert trial.strike_choice(seen, live.CENTRE, 6)[0] is None


def test_a_fight_is_read_without_taking_blood_for_men():
    """Trial 45, 5:56: Battlecruisers, three marines, a bunker, and a
    great deal of blood on the ground under our own Scouts. The count
    of "enemy near" then was 16."""
    seen = foes.read(picture("foes_fight_trial45.jpg"))
    assert seen.ships >= 1
    assert 1 <= seen.men <= 8
    assert seen.men_near(800, 470, 150) == 0           # the blood under the Scouts


def test_our_own_fleet_alone_reads_as_nothing():
    seen = foes.read(picture("foes_none_trial45.jpg"))
    assert seen.ships == 0 and seen.men == 0
    assert trial.strike_choice(seen, live.CENTRE, 12) == (None, "")


def test_a_pack_of_enemy_fighters_and_a_striped_turret_are_not_ships():
    """Both carry as much red paint in as many blocks as a Battlecruiser,
    and were read as one at first; neither has the row of pods."""
    assert foes.read(picture("foes_fighters_trial44.jpg")).ships == 0
    assert foes.read(picture("foes_turret_trial43.jpg")).ships == 0


def test_a_crowd_of_his_men_is_no_battlecruiser(monkeypatch):
    """Norway's trial 61, Finland: some 25 of his men read as one
    Battlecruiser in four pictures of five. A ship's paint sits on its
    hull, steel plates of a cool, violet grey; his men carry as much
    paint on dark armour, with no hull round it. Without the hull's
    floor the crowd reads as the ship it was taken for."""
    pic = picture("foes_clump_trial61.jpg")
    seen = foes.read(pic)
    floor = foes.HULL_LEAST
    monkeypatch.setattr(foes, "HULL_LEAST", 0)          # the eye as it was
    was = foes.read(pic)
    assert seen.ships == 0 and was.ships == 1
    x, y, _ = was.bodies[0]
    assert foes.hull(foes._view(pic), x, y) * 10 < floor

    def in_box(reading):                                # (where the ship was read)
        return sum(k for mx, my, k in reading.soldiers
                   if abs(mx - x) <= foes.SHIP_BOX[0] and abs(my - y) <= foes.SHIP_BOX[1])
    assert in_box(seen) >= 3 and in_box(was) == 0       # men, read as men
    assert seen.men >= was.men + 3


def test_the_map_s_wrecks_are_no_battlecruisers(monkeypatch):
    """Norway's trial 62, Finland: the wreck by the factory there (the
    map's "Crashed Norad II", given to Germany, in his red) read as one
    of his Battlecruisers: red panels on a grey hull, and a row of
    lights. Its grey is no ship's hull, and no ship is read on the map's
    wrecks at all: either alone keeps it out."""
    m = trial.load_map()
    pic = picture("foes_wreck_trial62.jpg")
    wrecks = trial.wrecks_on_view(m, live.view_shown(pic))
    assert len(wrecks) == 1
    assert foes.read(pic).ships == 0 and foes.read(pic, ship_skip=wrecks).ships == 0
    floor = foes.HULL_LEAST
    monkeypatch.setattr(foes, "HULL_LEAST", 0)          # without the hull's floor
    was = foes.read(pic)
    assert was.ships == 1                               # (as it was read then)
    x, y, _ = was.bodies[0]
    assert foes.hull(foes._view(pic), x, y) * 10 < floor
    assert foes.read(pic, ship_skip=wrecks).ships == 0  # the wreck's circle
    cam = live.camera_from_minimap(pic)                 # (the board's and the fleet's form)
    assert foes.read(pic, ship_skip=trial.wrecks_on_camera(m, cam)).ships == 0


def test_the_map_data_holds_its_thirteen_wrecks():
    """replay_tools/mapdata.py: the map's wrecks (unit 126), thirteen,
    twelve of them by a city's factory (within a tile of one of the
    map's twelve "Factory" places, one by each), each a structure of the
    one side it is given to: the one by Finland's factory (Factory 10)
    Germany's."""
    m = trial.load_map()
    assert len(m["wrecks"]) == 13
    owners = [[slot for slot, side in m["slots"].items()
               if tuple(w) in {tuple(p) for p in side["structures"]}] for w in m["wrecks"]]
    assert all(len(o) == 1 for o in owners)
    factories = [p for p in m["places"] if p["name"].startswith("Factory ")]

    def by(w):
        return [f["name"] for f in factories
                if (w[0] - f["x"]) ** 2 + (w[1] - f["y"]) ** 2 <= live.TILE_PX ** 2]
    near = [by(w) for w in m["wrecks"]]
    assert len(factories) == 12 and sum(1 for n in near if n) == 12
    assert sorted(n[0] for n in near if n) == sorted(f["name"] for f in factories)
    assert owners[near.index(["Factory 10"])] == ["0"]
    assert trial.wrecks_on_view({"slots": {}}, (100, 30)) == []     # (map data without them)


def test_battlecruisers_over_his_city_show_their_hull():
    """Russia's trial 47: three of his Battlecruisers over Berlin, their
    body over a building of his. Their hull is plain to see, some ten
    times the floor, and no wreck is near. The circles round the map's
    buildings leave them out unless ships are given circles of their own
    (as Norway's drop zone gives them: the wrecks')."""
    m = trial.load_map()
    pic = picture("foes_ships_over_berlin_trial47.jpg")
    seen = foes.read(pic)
    assert seen.ships == 3 and len(seen.bodies) == 1
    x, y, _ = seen.bodies[0]
    assert foes.hull(foes._view(pic), x, y) >= 8 * foes.HULL_LEAST
    view = live.view_shown(pic)
    assert trial.wrecks_on_view(m, view) == []
    builds = trial.buildings_on_view(m, view)
    assert foes.read(pic, builds).ships == 0
    assert foes.read(pic, builds, ship_skip=[]).bodies == seen.bodies


def test_a_ship_left_out_by_a_circle_still_shows_that_ships_are_there():
    """Trial 45: three bodies of his Battlecruisers, only one of them
    showing the row of pods (365, 560). With that one inside a circle
    (our own buildings' lamps, a wreck) the other two are still read:
    the ship left out, with its hull and its row, shows that ships are
    in the picture."""
    pic = picture("foes_ships_trial45.jpg")
    assert [b[:2] for b in foes.read(pic).bodies] == [(218, 405), (354, 342), (365, 560)]
    seen = foes.read(pic, ship_skip=[(365, 560, 60)])
    assert [b[:2] for b in seen.bodies] == [(218, 405), (354, 342)]
    assert foes.read(pic, ship_skip=[(365, 560, 60), (218, 405, 60), (354, 342, 60)]).ships == 0


def test_his_tanks_at_berlin_are_no_battlecruisers(monkeypatch):
    """The reference recording, Berlin: packs of his tanks (a red dome on
    a pale grey hull) carry a ship's red paint in as many blocks, three
    domes in a row as a ship's pods, and their grey counts as a ship's
    plates (2,000 to 3,000 round them). What tells them is the lower rim
    of each dome, a flat crescent of paint: two or more in a pack of
    tanks, one at most on a ship (foes.TANK_PACK)."""
    pic = picture("foes_tank_packs_reference.jpg")
    seen = foes.read(pic)
    monkeypatch.setattr(foes, "TANK_PACK", 99)          # without the crescents
    was = foes.read(pic)
    assert seen.ships == 0 and was.ships == 3
    view = foes._view(pic)
    assert all(foes.hull(view, x, y) >= 2000 for x, y, _ in was.bodies)   # (2,031 and 2,918)


def test_a_pack_of_his_scouts_beside_his_ships_is_no_battlecruiser(monkeypatch):
    """The reference recording: his Battlecruisers over his city, and off
    to the right a pack of his Scouts, whose paint makes a ship's blocks
    with some grey round them (467 plates) but no row of pods. A body
    without the row is a ship only with a full hull round it
    (foes.NO_ROW_HULL): the ships are read, and the Scouts as fighters."""
    pic = picture("foes_scouts_beside_ships_reference.jpg")
    seen = foes.read(pic)
    monkeypatch.setattr(foes, "NO_ROW_HULL", 0)         # without the floor
    was = foes.read(pic)

    def scouts(bodies):
        return [b for b in bodies if abs(b[0] - 1860) <= 100 and abs(b[1] - 92) <= 60]
    assert {(1287, 129), (1575, 133)} <= {b[:2] for b in seen.bodies}
    assert scouts(seen.bodies) == [] and len(scouts(was.bodies)) == 1
    assert len(scouts(seen.flyers)) == 2 and scouts(was.flyers) == []


def test_the_hull_floor_lies_between_a_crowd_with_a_row_and_the_faintest_ship(monkeypatch):
    """The floor of hull plates (foes.HULL_LEAST) lies above a crowd of
    his men on a beacon's blue glow in Norway's trial 51, three of their
    pads in a row (104 plates round them), and no higher than the
    faintest Battlecruiser held, a body whose middle falls on a building
    beside the ship (189, the reference recording)."""
    crowd = picture("foes_crowd_row_trial51.jpg")
    faint = picture("foes_faint_ship_reference.jpg")
    assert foes.read(crowd).ships == 0 and foes.read(faint).bodies == [(1048, 117, 1)]
    floor = foes.HULL_LEAST
    monkeypatch.setattr(foes, "HULL_LEAST", 104)        # (as low as the crowd's)
    x, y, _ = foes.read(crowd).bodies[0]
    assert foes.hull(foes._view(crowd), x, y) == 104
    monkeypatch.setattr(foes, "HULL_LEAST", 190)        # (one above the ship's)
    assert foes.read(faint).ships == 0
    assert foes.hull(foes._view(faint), 1048, 117) == 189 and 104 < floor <= 189


def test_anything_that_is_not_a_whole_screen_reads_as_nothing():
    assert foes.read(None).ships == 0
    assert foes.read("pic").men == 0
    assert foes.read(Image.new("RGB", (300, 200))).bodies == []


def test_the_fleet_goes_for_battlecruisers_only_when_it_pays():
    """The owner, 29 November 2026: by the trade (bot/trade.py), each ship
    worth more than four of our Scouts, with what stands round them: the
    men under them, the fighters beside them (Messerschmitts, stronger
    than our Scouts in this map)."""
    ships = foes.Reading([(600, 300, 2), (700, 340, 2)], [])
    body, words = trial.strike_choice(ships, (900, 400), 12)
    assert body == (700, 340, 2) and "4 Battlecruisers" in words       # the nearest body
    assert "the trade is ours" in words and words.endswith("the fleet goes for them")
    assert trial.strike_choice(ships, (900, 400), 6)[0] is None        # too few to trade
    covered = foes.Reading([(600, 300, 2)], [(620 + 9 * i, 380, 1) for i in range(12)])
    body, words = trial.strike_choice(covered, (900, 400), 8)
    assert body is None and "the trade is not ours" in words and "8 marine" in words
    assert trial.strike_choice(covered, (900, 400), 14)[0] is not None  # with 14 it is ours
    far = foes.Reading([(600, 300, 2)], [(1500 + 9 * i, 700, 1) for i in range(12)])
    assert trial.strike_choice(far, (900, 400), 8)[0] is not None       # men far off do not count
    body, words = trial.strike_choice(ships, (900, 400), 12, fighters=5)
    assert body is None and "5 messerschmitt" in words


def test_how_many_scouts_a_strike_needs_is_the_trade_s():
    """Germany's Battleships take 850 and do 70 to an aircraft: three
    Scouts on two lose the trade, six win it; on four, six still lose it
    and ten win it."""
    two = foes.Reading([(600, 300, 2)], [])
    assert trial.strike_choice(two, (900, 400), 3)[0] is None
    assert trial.strike_choice(two, (900, 400), 6)[0] is not None
    four = foes.Reading([(600, 300, 2), (700, 340, 2)], [])
    assert trial.strike_choice(four, (900, 400), 6)[0] is None
    assert trial.strike_choice(four, (900, 400), 10)[0] is not None


def test_no_strike_on_battlecruisers_beside_a_turret_or_bunker():
    """Trial 47, 2:00 and 11:37, the first strikes played: both went for
    Battlecruisers a few tiles from a German bunker or turret, and the
    Scouts were lost. On the recorder's picture of the first, the ship is
    read and nothing else covers it, but guns the minimap still shows
    stand within reach: with six Scouts, or eight, the trade is not ours
    and the fleet holds off; with sixteen it is."""
    m = trial.load_map()
    pic = picture("foes_strike_bunker_trial47.jpg")
    cam = live.camera_from_minimap(pic)
    assert cam is not None
    seen = foes.read(pic, trial.own_buildings_on_screen(cam))
    assert seen.ships >= 1
    body, words = trial.strike_choice(seen, live.CENTRE, 6)
    assert body is not None and "the trade is ours" in words        # as it went then
    watch = live.Watch.__new__(live.Watch)
    guns = trial.strike_guns(watch, pic, m, cam)
    for scouts in (6, 8):
        body, words = trial.strike_choice(seen, live.CENTRE, scouts, None, guns)
        assert body is None and "bunker" in words and "turret" in words
        assert words.endswith("the fleet holds off")
    assert trial.strike_choice(seen, live.CENTRE, 16, None, guns)[0] is not None
    # two turrets beside one ship hold four Scouts off; guns far off, or none, do not
    ships = foes.Reading([(600, 300, 1)], [])
    tile = live.TILE_PX
    beside = [(600 + 5 * tile, 300, "turret"), (600 - 5 * tile, 300, "turret")]
    far = [(600 + 10 * tile, 300, "bunker"), (600, 300 - 10 * tile, "turret")]
    assert trial.strike_choice(ships, (900, 400), 4, None, beside)[0] is None
    assert trial.strike_choice(ships, (900, 400), 4, None, far)[0] is not None
    assert trial.strike_choice(ships, (900, 400), 4, None, [])[0] is not None


def test_men_are_counted_only_where_the_camera_sees_them():
    """The owner, 4 December 2026: "don't count men from mini map dots".
    Trial 47's first strike: one Battleship and one man read on the
    screen. His units on the minimap round it had been counted as men
    beyond those, a man a pixel (tanks and buildings in view among them:
    in trial 47 the floor added 646 men where the screen read 96). Now
    the fight is reckoned on what the camera shows, at the strike, at the
    fleet and at a target alike, and nothing takes the minimap's units."""
    import inspect
    m = trial.load_map()
    pic = picture("foes_strike_bunker_trial47.jpg")
    cam = live.camera_from_minimap(pic)
    seen = foes.read(pic, trial.own_buildings_on_screen(cam))
    assert seen.ships == 1 and seen.men == 1
    body = seen.bodies[0]
    assert trial.enemy_at(seen, [], cam, m, body[:2]) == {"battlecruiser": 1, "marine": 1}
    words = trial.strike_choice(seen, live.CENTRE, 6)[1]
    assert "1 men round them" in words and "1 battlecruiser, 1 marine:" in words
    for reckoned in (trial.strike_choice, trial.enemy_at):
        assert "units_px" not in inspect.signature(reckoned).parameters
    assert not hasattr(trial, "minimap_men")


def test_a_gun_the_minimap_no_longer_shows_does_not_hold_the_fleet_off():
    """The map file lists the guns the enemy starts with; one whose place
    shows none of his colours any more is taken to be destroyed. With no
    minimap to tell by, none is reckoned with in a fight (the fleet's moves
    keep off every one all the same)."""
    m = trial.load_map()
    cam = (100 * 32, 80 * 32)
    real = trial.axis_guns
    gun = (102 * 32, 82 * 32)
    trial.axis_guns = lambda mapdata: [gun]
    try:
        class Shows:
            def __init__(self, pixels):
                self.pixels = pixels

            def others(self, picture, slots):
                return set(self.pixels)

            def hidden(self, picture):
                return set()
        c, r = live.to_drawn(*gun)
        standing = Shows({(c + 1, r), (c, r + 1)})
        gone = Shows({(c + 9, r)})
        assert trial.strike_guns(standing, "pic", m, cam) == [live.on_screen(*gun, cam) + ("bunker",)]
        assert trial.strike_guns(gone, "pic", m, cam) == []
        assert trial.strike_guns(None, None, m, cam) == []
    finally:
        trial.axis_guns = real


def test_germany_s_scouts_are_read_as_fighters_and_ours_are_not():
    """Trial 44, 1:31: a pack of Germany's Scouts (gold, with red pods)
    over a beacon and one more below it, seven or eight in all, and three
    of our own (gold, with brown pods) in the middle of the screen. Told
    apart by the paint on the pods, not by the gold they share."""
    seen = foes.read(picture("foes_fighters_trial44.jpg"))
    assert 6 <= seen.fighters <= 9
    assert all(x < 420 and 420 < y < 760 for x, y, k in seen.flyers)    # the pack, bottom left
    assert seen.fighters_near(880, 500, 250) == 0                       # our own, mid-screen
    assert seen.ships == 0 and seen.tanks == 0
    # their pods are bright paint too: they are not counted as men as well
    assert all(abs(mx - x) > 50 or abs(my - y) > 42
               for mx, my, _ in seen.soldiers for x, y, _ in seen.flyers)
    assert "7 fighters" in seen.text() or f"{seen.fighters} fighters" in seen.text()


def test_fighters_beside_battlecruisers_are_counted_in_the_same_look():
    """Trial 45, 5:56: three of Germany's Scouts stood off the
    Battlecruisers, and our own Scouts hung over a field of blood. The
    blood under ours is the same red as the paint, but it is not solid
    and has no gold rim of its own."""
    seen = foes.read(picture("foes_fight_trial45.jpg"))
    assert seen.ships >= 1
    assert 2 <= seen.fighters <= 4
    assert all(450 < x < 650 and y < 320 for x, y, k in seen.flyers)    # top left
    assert seen.fighters_near(800, 470, 180) == 0                       # ours, over the blood


def test_tanks_are_read_with_whose_they_are():
    """Trial 43, 9:05: one of Germany's tanks and one of Italy's on the
    screen, with six of Italy's marines, a bunker, a striped turret, a
    burning Starport and a beacon. A tank: the collar's patch of paint on
    a pale hull with the yellow grille beside it."""
    seen = foes.read(picture("foes_turret_trial43.jpg"))
    assert sorted(m[3] for m in seen.machines) == ["Germany", "Italy"]
    assert seen.tanks == 2 and seen.fighters == 0 and seen.ships == 0
    assert "1 tank of Germany's, 1 tank of Italy's" in seen.text()
    german = next(m for m in seen.machines if m[3] == "Germany")
    assert german[0] < 500 and german[1] > 600                          # bottom left
    # a tank's collar is bright paint too: no man is counted on it
    assert seen.men_near(german[0], german[1], 40) == 0


def test_nothing_is_read_where_there_are_only_our_own():
    """Our own Scouts, selected: gold bodies, brown pods, and under each
    the blue pips of its shield bar (as blue as Italy's paint)."""
    for name in ("foes_none_trial45.jpg", "foes_ships_trial45.jpg"):
        seen = foes.read(picture(name))
        assert seen.fighters == 0 and seen.tanks == 0, name
    assert foes.read(picture("foes_none_trial45.jpg")).text() == "0 Battlecruisers, 0 men"


def test_a_scout_is_told_by_gold_on_the_rim_of_the_paint():
    """The rule itself, on bodies as the reader measures them: paint
    with gold lying against it is a Scout; the same paint with as much
    yellow near but none on the rim (a striped turret, a building's red
    panel, a tank on fire) is not."""
    scout = {"solid": 300, "gold": 190, "rim": 30, "hull": 20, "big": 150,
             "tall": 16, "fill": 0.6, "blocks": 3, "paint": 290}
    assert foes.is_fighter(scout) and not foes.is_tank(scout)
    turret = dict(scout, solid=124, gold=276, rim=0, big=124, blocks=1)
    panel = dict(scout, solid=420, gold=168, rim=0, hull=363, big=404, blocks=1)
    ours_over_blood = dict(scout, solid=36, gold=325, rim=0)
    for other in (turret, panel, ours_over_blood):
        assert not foes.is_fighter(other)
    tank = {"solid": 290, "gold": 14, "rim": 0, "hull": 300, "big": 120,
            "tall": 14, "fill": 0.55, "blocks": 3, "paint": 260}
    assert foes.is_tank(tank) and not foes.is_fighter(tank)
    assert not foes.is_tank(dict(tank, gold=0))             # a bunker: no grille
    assert not foes.is_tank(dict(tank, big=240))            # a building's tall red panel
    assert not foes.is_tank(dict(tank, hull=60))            # no pale hull: a man, a wreck
    assert not foes.is_tank(dict(tank, blocks=6))           # a Battlecruiser's row of pods
    bar = {"solid": 180, "gold": 13, "rim": 0, "hull": 450, "big": 72,
           "tall": 4, "fill": 1.0, "blocks": 2, "paint": 108}
    assert not foes.is_tank(bar, "blue")                    # a shield bar's flat pips
    assert foes.is_tank(dict(tank, solid=500, big=200, blocks=6), "blue")
    assert not foes.is_fighter(scout, "blue")               # Italy flies no gold Scouts


def test_fighters_beside_the_ships_hold_the_fleet_off_without_the_model():
    """His fighters beside the ships, counted off the same picture (the
    model's look was seconds late and sometimes wrong), weighed in the
    trade: five beside two ships hold eight Scouts off, not sixteen; the
    model's count, if larger, still stands."""
    ships = [(600, 300, 2)]
    alone = foes.Reading(ships, [])
    assert trial.strike_choice(alone, (900, 400), 8)[0] is not None
    guarded = foes.Reading(ships, [], [(700, 250, 3), (760, 330, 2)])
    body, words = trial.strike_choice(guarded, (900, 400), 8)
    assert body is None and "5 messerschmitt" in words
    assert trial.strike_choice(guarded, (900, 400), 16)[0] is not None
    body, words = trial.strike_choice(guarded, (900, 400), 12, fighters=8)
    assert body is None and "8 messerschmitt" in words


def test_the_camera_s_own_rectangle_is_not_the_enemy_round_the_fleet():
    """Trial 46, 11:40 to 12:40: in a dogfight the camera follows the
    fleet, and 3 to 23 pixels of its own white rectangle on the minimap
    were counted as "enemy" within the fleet's reach, with no enemy
    near at all (the rectangle is as pale as the computer player's
    colour). On this picture of trial 45: 17 such pixels, and not one of
    Germany's, Italy's or Spain's."""
    pic = picture("foes_none_trial45.jpg")
    mm = live._drawn(pic)
    rect = live.view_rect(mm)
    assert rect is not None
    outline = live.view_outline(mm)
    assert 100 <= int(outline.sum()) <= 600
    watch = live.Watch.__new__(live.Watch)
    cam = live.camera_from_minimap(pic)
    fleet = (cam[0] + (live.CENTRE[0] - live.SCREEN[0] / 2) / live.ZOOM,
             cam[1] + (live.CENTRE[1] - live.SCREEN[1] / 2) / live.ZOOM)
    white = watch.others(pic, [live.WHITE_SLOT])
    assert trial.near(white, fleet, trial.COVER_REACH) == set()
    assert not any(outline[r, c] for c, r in white)
    assert len(white) > 500                     # the white player himself is still seen
    assert trial.near(watch.others(pic, trial.HOSTILE), fleet, trial.COVER_REACH) == set()
    # the other colours are read as they always were
    from eyes.minimap import SLOT_COLOURS
    red = np.abs(mm - np.array(SLOT_COLOURS[0][1])).max(axis=2) < 45
    rows, cols = np.nonzero(red)
    assert watch.others(pic, [0]) == set(zip(cols.tolist(), rows.tolist()))


def test_a_gun_under_the_camera_s_rectangle_is_still_kept_off():
    """The rectangle is left out of the white player's colour, so a
    bunker of his right under one of its lines no longer shows. What
    cannot be seen is taken to be standing: the fleet keeps off it."""
    m = trial.load_map()
    pic = picture("foes_none_trial45.jpg")
    watch = live.Watch.__new__(live.Watch)
    under = watch.hidden(pic)
    assert 100 <= len(under) <= 600
    c, r = sorted(under)[len(under) // 2]
    gun = live.from_drawn(c, r)
    real = trial.axis_guns
    trial.axis_guns = lambda mapdata: [gun, (40 * 32, 40 * 32)]
    try:
        assert trial.standing_guns(m, set()) == []                 # nothing shows there
        assert trial.standing_guns(m, set(), under) == [gun]       # hidden: taken as standing
        assert trial.standing_guns(m, {live.to_drawn(40 * 32, 40 * 32)}, under) == \
            [gun, (40 * 32, 40 * 32)]
    finally:
        trial.axis_guns = real
