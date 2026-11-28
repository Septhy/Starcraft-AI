"""Which unit a replay's unit number is, for the units placed on the map.

    from units import placed, who, name

A replay's commands name units only by number. This tells which unit a
number is, so a player's selections and the things he clicks on can be
read: his Scouts, the Battlecruiser or SCV he sends them at, the
building he lifts.

The game numbers its units from the top of its list down, in the order
of the map file's UNIT section. Start locations take no number; tanks
and Goliaths take two (body, then turret). Checked on 61 buildings that
players lifted in one game (the Lift Off command gives the building's
place): every one fits.
"""
import struct
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import chk  # noqa: E402

TWO = {3, 5, 30, 17, 23, 25}       # Goliath, tank, sieged tank and their heroes
TOP = 3400
NAMES = {0: "Marine", 1: "Ghost", 2: "Vulture", 3: "Goliath", 5: "Tank", 7: "SCV",
         8: "Wraith", 9: "Science Vessel", 10: "Firebat hero", 11: "Dropship",
         12: "Battlecruiser", 16: "Kerrigan", 17: "Goliath hero", 19: "Vulture hero",
         20: "Marine hero", 21: "Wraith hero", 22: "Vessel hero", 23: "Tank hero",
         25: "Sieged tank hero", 29: "Battlecruiser hero", 30: "Sieged tank",
         32: "Firebat", 66: "Zealot", 70: "Scout", 80: "Scout hero",
         106: "Command Center", 109: "Supply Depot", 111: "Barracks", 112: "Academy",
         113: "Factory", 114: "Starport", 115: "Control Tower", 116: "Science Facility",
         117: "Covert Ops", 118: "Physics Lab", 120: "Machine Shop",
         122: "Engineering Bay", 123: "Armory", 124: "Missile Turret", 125: "Bunker",
         126: "Crashed BC", 127: "Ion Cannon", 156: "Pylon", 195: "Beacon", 196: "Beacon",
         214: "Start"}
AIR = {8, 12, 21, 29, 70, 80, 11, 9, 22}
SHOOTS_AIR = {0, 20, 1, 16, 3, 17, 8, 21, 12, 29, 70, 80, 124, 125}
SLOT = {0: "Germany", 1: "Italy", 7: "Spain", 2: "UK", 3: "France", 4: "Norway",
        5: "Russia", 6: "white"}


def placed(chk_path):
    """{unit number (13 bits): (type id, owner slot, x, y)} for a map."""
    sec, st = chk.load(chk_path)
    units = sec["UNIT"][-1]
    out, c = {}, -1
    for i in range(0, len(units), 36):
        _, x, y, uid, _, _, _, owner = struct.unpack_from("<IHHHHHHB", units, i)
        if uid == 214:
            continue
        out[TOP - c] = (uid, owner, x, y)
        c += 2 if uid in TWO else 1
    return out, TOP - c            # and the first number not used at the start


def who(tag, units):
    """(type id, owner, x, y) for a tag of a unit placed on the map and
    still in its first life, else None."""
    if tag and (tag >> 13) == 1:
        return units.get(tag & 0x1FFF)
    return None


def name(uid):
    return NAMES.get(uid, f"type {uid}")
