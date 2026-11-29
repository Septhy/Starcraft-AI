"""The map's schedule (data/schedule.json, made by replay_tools/schedule.py
from the map file): what the triggers give each side, when and where
(docs/adaptive-plan.md, phase 1b)."""
from bot import schedule


def entries():
    return schedule.load()


def by(trigger, side=None):
    found = [e for e in entries() if e["trigger"] == trigger
             and (side is None or e["side"] == side)]
    assert len(found) == 1, (trigger, side, found)
    return found[0]


def test_the_schedule_holds_what_the_map_s_triggers_give():
    es = entries()
    assert len(es) == 105
    assert sum(1 for e in es if e["rounds"]) == 16
    # Germany's invasion by Warsaw at 400 game seconds: 4:29 on the clock
    inv = by(137)
    assert inv["side"] == 0 and inv["at"] == 400 and inv["if"] == []
    assert inv["units"] == [[6, "German Messerschmitt"], [6, "Combat Tank"],
                            [12, "Veteran Infantry"]]
    assert inv["place"] == "Germany-Invasion on Russia"
    assert schedule.mmss(schedule.clock_of(inv["at"])) == "4:29"
    # the Finnish army, if a German building still stands at Helsinki at 1:07
    fin = by(74)
    assert fin["side"] == 0 and fin["at"] == 100 and fin["units"] == [[24, "Veteran Infantry"]]
    (c,) = fin["if"]
    assert (c["kind"], c["side"], c["least"], c["what"], c["place"]) == \
        ("has", 0, 1, "Buildings", "Helsinki 400")
    assert c["built_at_start"] == [0]
    # Norway's and Russia's own
    assert [e["at"] for e in es if e["side"] == 4 and not e["rounds"]] == [137, 225, 650]
    assert [e["at"] for e in es if e["side"] == 5 and e["place"] == "Siberian Reinforcements"] \
        == [167, 337, 621]
    # Russia's men reaching the Middle East: 32 men and 4000 minerals, once
    me = by(22)
    assert me["at"] is None and me["money"] == 4000 and me["units"] == [[32, "Infantry"]]


def test_left_out_are_hero_swaps_empty_triggers_and_the_beacons():
    """A built Firebat or Wraith swapped for the map's named version is no
    reinforcement; nor are the research messages (no units) or the
    capital beacons (scenery)."""
    triggers = {e["trigger"] for e in entries()}
    swaps = {6, 7, 8, 9, 17, 18, 19, 20, 21, 25, 26, 63, 64, 68, 69, 70, 71, 72,
             143, 148, 149, 150, 173}
    assert not triggers & swaps
    assert not triggers & {142, 147, 166, 171, 181, 186, 190}        # nothing made
    assert 151 not in triggers                                      # the beacons
    assert not triggers & {10, 11}                                  # a building for another
    assert all(n > 0 for e in entries() for n, _ in e["units"])


def test_every_round_at_the_tax_the_factories_give_whoever_holds_them():
    rounds = [e for e in entries() if e["rounds"]]
    factories = [e for e in rounds if e["place"].startswith("Factory ")]
    assert len(factories) == 12
    assert all(e["side"] is None and e["if"][0]["what"] == "Heavy Industry" for e in factories)
    messers = by(3)
    assert messers["side"] == 0 and messers["units"] == [[4, "German Messerschmitt"]]
    assert messers["if"][0]["what"] == "Fueling Bay" and messers["if"][0]["built_at_start"] == [0]
    # the tax comes when the countdown at the top shows 2:00: 180 game
    # seconds into every round of 300
    assert schedule.round_of(120.0) == -1 and schedule.round_of(122.0) == 0
    assert schedule.round_of(122.0 + 300 / schedule.GAME_RATE) == 1


def test_a_trigger_held_by_several_players_gives_once_for_each():
    """The game runs a trigger once for every player who holds it. The
    French landing in Africa is held by Britain and France and makes 8
    Veteran Infantry for France: 16 in all."""
    fr = by(162)
    assert fr["side"] == 3 and [16, "Veteran Infantry"] in fr["units"]
    assert by(74)["units"] == [[24, "Veteran Infantry"]]           # one holder: as written


def test_one_entry_names_every_place_its_units_come_to():
    wall = by(136)
    assert wall["units"] == [[8, "Multi-Level Defense Turret"], [3, "Fortification"],
                             [12, "Veteran Infantry"]]
    assert wall["place"] == "Adforce1" and len(wall["places"]) == 12
