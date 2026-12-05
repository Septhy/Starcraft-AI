"""Write the map facts the bot needs into a small JSON file.

Usage: mapdata.py map.chk out.json

For each slot: its start position and its starting buildings (name and
centre, in pixels of the map; one tile is 32 pixels) and where its
starting units stand. Also every named
place on the map, and the beacons (one stands in the middle of most
cities; they belong to the computer player and show in its colour on
the minimap, but they are scenery, not an enemy). The beacons the
map's triggers make (the "capitals", one in each of fourteen capital
cities, made for the computer player at the start) are listed after the
placed ones. And the wrecks ("Crashed Norad II", which the map names
"Heavy Industry"; thirteen, twelve of them by a city's factory, each
given to a side): one in Germany's red, its red panels on a grey hull,
was read as one of his Battlecruisers, so the bot leaves them out by
place.
"""
import json
import struct
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import chk  # noqa: E402

BUILDINGS = {106: "Command Center", 111: "Barracks", 113: "Factory",
             114: "Starport", 125: "Bunker", 109: "Supply Depot",
             124: "Missile Turret", 122: "Engineering Bay",
             154: "Nexus", 160: "Gateway",
             167: "Stargate"}

AIR = {8: "Wraith", 12: "Battlecruiser", 70: "Scout", 58: "Valkyrie",
       60: "Corsair", 72: "Carrier", 11: "Dropship", 9: "Science Vessel"}

BEACONS = range(194, 200)          # the beacons and flag beacons of all three races
WRECK = 126                        # "Crashed Norad II": a wreck of a Battlecruiser

sec, st = chk.load(sys.argv[1])
dim = struct.unpack("<2H", sec["DIM "][-1][:4])
slots = {}
beacons = []
wrecks = []
units = sec["UNIT"][-1]
for i in range(0, len(units), 36):
    _, x, y, uid, _, _, _, owner = struct.unpack_from("<IHHHHHHB", units, i)
    if uid in BEACONS:
        beacons.append([x, y])
    if uid == WRECK:                   # (every side's)
        wrecks.append([x, y])
    s = slots.setdefault(owner, {"start": None, "buildings": [], "units": [],
                                 "structures": [], "air": []})
    if uid == 214:
        s["start"] = [x, y]
    if uid in BUILDINGS:
        s["buildings"].append({"type": BUILDINGS[uid], "x": x, "y": y})
    if 106 <= uid <= 202:
        s["structures"].append([x, y])
    if uid in BUILDINGS or uid == 214:
        pass
    elif uid < 106 and uid != 13:        # units that can move (no mines)
        s["units"].append([x, y])
        if uid in AIR:
            s["air"].append({"type": AIR[uid], "x": x, "y": y})
places = []
mrgn = sec["MRGN"][-1]
for i in range(0, len(mrgn), 20):
    l, t, r, b, sid, _ = struct.unpack_from("<4IHH", mrgn, i)
    name = chk.clean(st.get(sid, "")).strip()
    if name and r > l and b > t:
        places.append({"name": name, "x": (l + r) // 2, "y": (t + b) // 2,
                       "w": r - l, "h": b - t})
# beacons made by the triggers: a Create Unit action (44, or 11 with
# properties) of a beacon, at the middle of its location
trig = sec["TRIG"][-1]
for n in range(len(trig) // 2400):
    t = trig[n * 2400:(n + 1) * 2400]
    for i in range(64):
        loc, _, _, _, _, _, uid, act = struct.unpack_from("<IIIIIIHB", t, 320 + i * 32)
        if act in (11, 44) and uid in BEACONS and loc:
            l, top, r, b = struct.unpack_from("<4I", mrgn, (loc - 1) * 20)
            xy = [(l + r) // 2, (top + b) // 2]
            if xy not in beacons:
                beacons.append(xy)
json.dump({"map": "WWII Euro - AF 4.0", "tiles": list(dim),
           "slots": {str(k): v for k, v in sorted(slots.items()) if k < 8},
           "places": places, "beacons": beacons, "wrecks": wrecks},
          open(sys.argv[2], "w"), indent=1)
