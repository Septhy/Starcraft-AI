"""A Russia player's tax moves in a replay: buildings lifted and landed,
and what is built where.

    python3 replay_tools/lifts.py <replay.json> <map.chk>

(Right-clicks with a grounded building selected set its rally point;
they are not printed. A Land command's place is the top left tile of
the building.) Found in the four long games of the strongest Russia in
the replays: a barracks or factory is landed at tile (134, 94) or
(133, 94), between Warsaw and Krakow, a little before each tax (5:11,
8:29, 11:39, 15:12 in the longest game; the taxes fall at 5:22, 8:44,
12:06, 15:27) and lifted again after it; a starport from Sevastopol
flies in over Romania before each tax and out again; supply depots are
built at (134, 95) and in Romania; later an engineering bay or factory
goes to Konigsberg and a command centre to Berlin.
"""
import json, sys
from collections import Counter
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import units as tags  # noqa: E402
from scoutkey import load, near, cities, FR  # noqa: E402

j, units, pid, mins = load(sys.argv[1], sys.argv[2])
CITY = cities(__file__.rsplit("/", 2)[0] + "/data/af40.json")
sel, groups = [], {}
lifted = {}
print(f"{mins:.1f} min")
for c in j["Commands"]["Cmds"]:
    if c["PlayerID"] != pid:
        continue
    t = c["Type"]["Name"]
    tm = c["Frame"] / FR
    if t == "Select":
        sel = list(c.get("UnitTags") or [])
    elif t == "Select Add":
        sel = sel + list(c.get("UnitTags") or [])
    elif t == "Hotkey":
        g, kind = c.get("Group"), c["HotkeyType"]["Name"]
        if kind == "Assign":
            groups[g] = list(sel)
        elif kind == "Add":
            groups[g] = groups.get(g, []) + sel
        else:
            sel = list(groups.get(g, []))
    elif t in ("Lift Off", "Land", "Build"):
        what = []
        for tg in sel:
            u = tags.who(tg, units)
            what.append(f"{tags.name(u[0])}@{near(u[2], u[3], CITY)}" if u else "new")
        p = c.get("Pos") or {}
        x, y = p.get("X", 0), p.get("Y", 0)
        if t in ("Build", "Land"):
            x, y = x * 32, y * 32
        un = (c.get("Unit") or {}).get("Name", "")
        print(f"{int(tm // 60):2d}:{int(tm % 60):02d} {t:8s} {un:16s} at ({x // 32:3d},{y // 32:3d}) {near(x, y, CITY):22s} sel {what[:3]}")
    if t == "Lift Off":
        for tg in sel:
            lifted[tg] = tm
