"""What the enemy has on the screen (eyes/foes.py), on pictures from
Russia's trials 43 to 45, and what the fleet does about it."""
import os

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
    scouts".)"""
    seen = foes.read(picture("foes_ships_trial45.jpg"))
    assert 3 <= seen.ships <= 5 and seen.men == 0
    assert all(100 < x < 560 and 240 < y < 660 for x, y, k in seen.bodies)
    body, words = trial.strike_choice(seen, live.CENTRE, 8)
    assert body is not None and "nothing covers them" in words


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


def test_anything_that_is_not_a_whole_screen_reads_as_nothing():
    assert foes.read(None).ships == 0
    assert foes.read("pic").men == 0
    assert foes.read(Image.new("RGB", (300, 200))).bodies == []


def test_the_fleet_goes_for_battlecruisers_only_when_it_pays():
    """The owner's rule, in numbers kept as data: enough Scouts, enough of
    them to each ship, few men under the ships, few fighters beside."""
    ships = foes.Reading([(600, 300, 2), (700, 340, 2)], [])
    body, words = trial.strike_choice(ships, (900, 400), 8)
    assert body == (700, 340, 2) and "4 Battlecruisers" in words       # the nearest body
    assert trial.strike_choice(ships, (900, 400), 3)[0] is None        # too few Scouts
    assert trial.strike_choice(ships, (900, 400), 5)[0] is None        # 5 to 4 ships
    covered = foes.Reading([(600, 300, 2)], [(620 + 9 * i, 380, 1) for i in range(12)])
    body, words = trial.strike_choice(covered, (900, 400), 8)
    assert body is None and "too many men under them" in words
    assert trial.strike_choice(covered, (900, 400), 14)[0] is not None  # 12 men to 14 Scouts
    far = foes.Reading([(600, 300, 2)], [(1500 + 9 * i, 700, 1) for i in range(12)])
    assert trial.strike_choice(far, (900, 400), 8)[0] is not None       # men far off do not count
    body, words = trial.strike_choice(ships, (900, 400), 8, fighters=5)
    assert body is None and "enemy fighters" in words
    assert trial.strike_choice(ships, (900, 400), 8, fighters=2)[0] is not None
