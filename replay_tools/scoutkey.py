"""How a Russia player works the Scouts, from a replay's commands.

    python3 replay_tools/scoutkey.py <replay.json> <map.chk>

The replay is read with screp (`screp -cmds -map r.rep > r.json`; the
map's .chk comes out of the same file). The key the starting Scouts are
on is found (replay_tools/units.py says which numbers they are), and
for it: orders a minute and of what kind, what its clicks on units are
on (the player's own units, which it then follows; enemy SCVs,
Battlecruisers, bunkers; units that came later, told by who commands
them and how), and every sortie: when, how long, where, how far from
the massing place and from the ground's own orders at that moment, and
where the last order sent the fleet.

Found in the four long games of the strongest Russia in the replays:
the key gets 23 to 40 orders a minute all game; a sortie comes about
every 25 s and lies 1 to 6 tiles from where the ground is being
ordered at that moment; a third of the clicks on units are on his own
Battlecruisers and men (the Scouts follow them); of the enemy's, SCVs
are clicked most, then Battlecruisers, bunkers and turrets; after a
fight the fleet goes back a short way, to the massing place only now
and then.
"""
import json
import sys
from collections import Counter, defaultdict

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import units as tags  # noqa: E402

FR = 23.81
MASS = (160 * 32, 76 * 32)
GAP = 6.0                      # seconds without an order to the key: the sortie is over
HINT = {"Stim": "infantry", "Siege": "tank", "Unsiege": "tank", "Cloak": "cloaker",
        "Train": "building", "Lift Off": "building", "Land": "building",
        "Build": "SCV", "Upgrade": "building", "Tech": "building"}
ORDER_HINT = {"FireYamatoGun": "battlecruiser", "PlaceMine": "vulture", "Repair": "SCV",
              "Unload": "transport", "MoveUnload": "transport"}


def cities(mapdata_json):
    return [p for p in json.load(open(mapdata_json))["places"]
            if any(ch.isdigit() for ch in p["name"])]


def near(x, y, city):
    best = min(city, key=lambda p: (p["x"] - x) ** 2 + (p["y"] - y) ** 2)
    d = (((best["x"] - x) ** 2 + (best["y"] - y) ** 2) ** 0.5) / 32
    return best["name"] + (f"+{d:.0f}" if d > 6 else "")

def load(path, chkp):
    j = json.load(open(path))
    units, free = tags.placed(chkp)
    h = j["Header"]
    pid = [q["ID"] for q in h["Players"] if q.get("SlotID") == 5][0]
    return j, units, pid, h["Frames"] / FR / 60


def walk(j, units, pid):
    """Every order of the player with the selection it went to."""
    groups, sel, cur, out = {}, [], None, []
    for c in j["Commands"]["Cmds"]:
        if c["PlayerID"] != pid:
            continue
        t = c["Type"]["Name"]
        if t == "Select":
            sel, cur = list(c.get("UnitTags") or []), "box"
        elif t == "Select Add":
            sel = sel + [u for u in (c.get("UnitTags") or []) if u not in sel]
            cur = "box"
        elif t == "Select Remove":
            rm = set(c.get("UnitTags") or [])
            sel = [u for u in sel if u not in rm]
        elif t == "Hotkey":
            g, kind = c.get("Group"), c["HotkeyType"]["Name"]
            if kind == "Assign":
                groups[g], cur = list(sel), g
            elif kind == "Add":
                groups[g] = groups.get(g, []) + [u for u in sel if u not in groups.get(g, [])]
                cur = g
            elif kind == "Select":
                sel, cur = list(groups.get(g, [])), g
        elif t in ("Right Click", "Targeted Order", "Hold Position", "Stop"):
            kind = (c.get("Order") or {}).get("Name") if t == "Targeted Order" else t
            p = c.get("Pos")
            out.append({"t": c["Frame"] / FR, "group": cur, "sel": list(sel), "kind": kind,
                        "pos": (p["X"], p["Y"]) if p else None,
                        "target": c.get("UnitTag") or 0, "queued": c.get("Queued")})
    return out


def learn(j, units):
    """{tag: owner player id}, {tag: Counter of hints}, {pid: slot}"""
    slot = {q["ID"]: q.get("SlotID") for q in j["Header"]["Players"]}
    owner, hint = {}, defaultdict(Counter)
    sel, groups = defaultdict(list), defaultdict(dict)
    for c in j["Commands"]["Cmds"]:
        p, t = c["PlayerID"], c["Type"]["Name"]
        if t == "Select":
            sel[p] = list(c.get("UnitTags") or [])
        elif t == "Select Add":
            sel[p] = sel[p] + list(c.get("UnitTags") or [])
        elif t == "Select Remove":
            rm = set(c.get("UnitTags") or [])
            sel[p] = [u for u in sel[p] if u not in rm]
        elif t == "Hotkey":
            g, kind = c.get("Group"), c["HotkeyType"]["Name"]
            if kind == "Assign":
                groups[p][g] = list(sel[p])
            elif kind == "Add":
                groups[p][g] = groups[p].get(g, []) + sel[p]
            else:
                sel[p] = list(groups[p].get(g, []))
        else:
            # any command: what is selected is this player's
            for u in sel[p]:
                owner.setdefault(u, p)
            h = None
            for k, v in HINT.items():
                if t.startswith(k):
                    h = v
            if t == "Targeted Order":
                h = ORDER_HINT.get((c.get("Order") or {}).get("Name"))
            if h:
                for u in sel[p]:
                    hint[u][h] += 1
    return owner, hint, slot


def tiles(a, b):
    return (((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5) / 32


if __name__ == "__main__":
    j, units, pid, mins = load(sys.argv[1], sys.argv[2])
    city = cities(__file__.rsplit("/", 2)[0] + "/data/af40.json")
    orders = walk(j, units, pid)
    owner, hint, slot = learn(j, units)
    scouts = {n for n, u in units.items() if u[1] == 5 and u[0] == 70}
    c = Counter(o["group"] for o in orders if o["group"] != "box" and
                any((t >> 13) == 1 and (t & 0x1FFF) in scouts for t in o["sel"]))
    key = c.most_common(1)[0][0]
    air = [o for o in orders if o["group"] == key]
    ground = [o for o in orders if o["group"] != key and o["pos"]]
    print(f"{mins:.1f} min; the Scouts' key {key}: {len(air)} orders "
          f"({len(air) / mins:.0f} a minute)")
    print("kinds:", dict(Counter(o["kind"] for o in air)))
    on = Counter()
    for o in air:
        tg = o["target"]
        if not tg:
            continue
        u = tags.who(tg, units)
        if u:
            side = "own" if u[1] == 5 else ("ally" if u[1] in (2, 3, 4) else
                                            ("white" if u[1] == 6 else "ENEMY"))
            on[f"{side} {tags.name(u[0])}"] += 1
        else:
            sl = slot.get(owner.get(tg))
            side = "?" if sl is None else ("own" if sl == 5 else
                                           ("ally" if sl in (2, 3, 4) else "ENEMY"))
            h = hint[tg].most_common(1)[0][0] if hint.get(tg) else "unit"
            on[f"{side} later {h}"] += 1
    print(f"clicks on units: {sum(on.values())} of {len(air)}:", dict(on.most_common(30)))
    sorties, cur = [], []
    for o in air:
        if cur and o["t"] - cur[-1]["t"] > GAP:
            sorties.append(cur)
            cur = []
        cur.append(o)
    if cur:
        sorties.append(cur)
    print(f"{len(sorties)} sorties (orders less than {GAP:.0f} s apart)")
    print("  start  dur  n  where                    from mass  ground near  last order goes to")
    for s in sorties:
        pts = [o["pos"] for o in s if o["pos"]]
        if not pts:
            continue
        mid = (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
        t0, t1 = s[0]["t"], s[-1]["t"]
        gd = min((tiles(g["pos"], mid) for g in ground if t0 - 10 <= g["t"] <= t1 + 10),
                 default=None)
        print(f"  {t0 / 60:5.1f} {t1 - t0:4.0f} {len(s):3d}  {near(*mid, city):24s} "
              f"{tiles(mid, MASS):5.0f}     {'%4.0f' % gd if gd is not None else '   -'}"
              f"        {near(*pts[-1], city)} ({tiles(pts[-1], MASS):.0f} from the mass)")
