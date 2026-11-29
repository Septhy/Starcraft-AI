"""Write the map's schedule: what its triggers give each side, when and
where, into a small JSON file (phase 1b of docs/adaptive-plan.md).

Usage: schedule.py map.chk out.json

Every trigger that makes units is read. Left out are those that only
swap a unit a player built for the map's named version of it (a
location is moved onto the unit, the unit removed and the new one made
there: 23 of them), those that make nothing (research messages) and the
capital beacons (scenery). What is left:

- "once": made at a game time, or when something happens on the map
  (a side holds a place, brings men somewhere), or both;
- "rounds": made every round when the countdown at the top reaches 2:00
  (the tax), while their condition holds (a factory, a fueling bay).

Each entry: who gets it (a slot, or null for whoever meets the
condition), the units by the map's own names and how many, money given
with them, the place (its name, middle and box in map pixels), the
game time (the trigger's Elapsed Time; game seconds, 1.488 to a second
of the clock at the bottom), whether it repeats, its conditions in
plain data (a condition on a place also says which players start the
game with buildings there), and the map's message.

A trigger held by several players is run by each of them, so a unit
made for one named player comes once for every holder.
"""
import json
import struct
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import chk  # noqa: E402

# condition kinds, action kinds (the map file's numbers)
COUNTDOWN, COMMAND, BRING, SWITCH, ELAPSED, DEATHS, ALWAYS = 1, 2, 3, 11, 12, 15, 22
PRESERVE, SET_SWITCH, CREATE_PROPS, RESOURCES, REMOVE_AT, MOVE_LOCATION, CREATE = \
    3, 13, 11, 26, 25, 38, 44
CMP = {0: "least", 1: "most", 10: "exactly"}
GROUPS = {229: "Any unit", 230: "Men", 231: "Buildings", 232: "Factories"}
DEFAULT_NAMES = {15: "Civilian", 214: "Start Location", 196: "Beacon"}
BEACONS = range(194, 200)
ME, ALL, FORCES = 13, 17, range(18, 22)


def names(sec, st):
    """The map's own name of every unit (its unit settings), else the
    game's."""
    d = sec["UNIx"][-1] if "UNIx" in sec else sec["UNIS"][-1]
    use = d[0:228]
    o = 228 + 228 * 4 + 228 * 2 + 228 + 228 * 2 * 3
    sn = struct.unpack_from("<228H", d, o)
    out = dict(GROUPS)
    for u in range(228):
        name = chk.clean(st.get(sn[u], "")).strip() if sn[u] and not use[u] else ""
        out[u] = name or DEFAULT_NAMES.get(u, f"unit {u}")
    return out


def read(path):
    sec, st = chk.load(path)
    name = names(sec, st)
    forces = list(sec["FORC"][-1].ljust(20, b"\0")[:8])
    mrgn = sec["MRGN"][-1]

    # the buildings every player starts with, for "has buildings at":
    # on the minimap a side's men and its buildings show alike
    built = []
    units = sec["UNIT"][-1]
    for i in range(0, len(units), 36):
        _, x, y, uid, _, _, _, owner = struct.unpack_from("<IHHHHHHB", units, i)
        if 106 <= uid <= 202 and uid not in BEACONS and owner < 8:
            built.append((owner, x, y))

    def place(i):
        if not i:
            return None
        l, t, r, b, sid, _ = struct.unpack_from("<4IHH", mrgn, (i - 1) * 20)
        return {"place": chk.clean(st.get(sid, "")).strip(),
                "xy": [(l + r) // 2, (t + b) // 2], "box": [l, t, r, b],
                "built_at_start": sorted({o for o, x, y in built
                                          if l <= x <= r and t <= y <= b})}

    def holders(groups):
        out = []
        for g in groups:
            if g < 8:
                out.append(g)
            elif g == ALL:
                out += range(8)
            elif g in FORCES:
                out += [p for p in range(8) if forces[p] == g - FORCES[0]]
        return sorted(set(out))

    trig = sec["TRIG"][-1]
    out = []
    for n in range(len(trig) // 2400):
        t = trig[n * 2400:(n + 1) * 2400]
        conds, acts = [], []
        for i in range(16):
            l, g, amt, uid, cmp_, c, res, _ = struct.unpack_from("<IIIHBBBB", t, i * 20)
            if c:
                conds.append((c, l, g, amt, uid, cmp_, res))
        for i in range(64):
            l, s, _, _, g1, g2, uid, a, num, _ = struct.unpack_from("<IIIIIIHBBB", t, 320 + i * 32)
            if a:
                acts.append((a, l, s, g1, g2, uid, num))
        makes = [x for x in acts if x[0] in (CREATE, CREATE_PROPS) and x[6] > 0
                 and x[5] not in BEACONS]
        if not makes:
            continue                    # nothing made, or only the beacons
        kinds = {x[0] for x in acts}
        if MOVE_LOCATION in kinds:
            continue                    # a built unit swapped for the named one
        removed = {x[1] for x in acts if x[0] == REMOVE_AT}
        if all(106 <= x[5] < 228 and x[1] in removed for x in makes):
            continue                    # a building swapped for another there
        owners = holders(i for i in range(27) if t[320 + 2048 + 4 + i])
        one = owners[0] if len(owners) == 1 else None

        def side(g):
            if g == ME:
                return one              # whoever runs it, if several
            return g if g < 8 else None

        at, rounds, ifs = None, False, []
        for c, l, g, amt, uid, cmp_, res in conds:
            if c == ELAPSED:
                at = max(at or 0, amt)
            elif c == COUNTDOWN:
                rounds = True           # at the tax, once a round (a switch
                                        # the same trigger clears is the gate)
            elif c in (BRING, COMMAND, DEATHS):
                entry = {"kind": {BRING: "has", COMMAND: "commands",
                                  DEATHS: "deaths"}[c],
                         "side": side(g) if g < 8 or g == ME else
                         ("allies" if g == 19 else "axis" if g == 18 else None),
                         CMP.get(cmp_, "least"): amt, "what": name.get(uid, f"unit {uid}"),
                         "building": 106 <= uid < 228 or uid == 231}
                if c == BRING:
                    entry.update(place(l) or {})
                ifs.append(entry)
            elif c == SWITCH and not rounds:
                ifs.append({"kind": "switch", "switch": res, "set": cmp_ == 2})
        ifs = [x for x in ifs if not (rounds and x["kind"] == "switch")]
        text = ""
        for a, l, s, g1, g2, uid, num in acts:
            if a == 9 and s:
                text = chk.clean(st.get(s, "")).strip()
                break
        money = sum(g2 for a, l, s, g1, g2, uid, num in acts if a == RESOURCES and num == 8)
        # one entry for each side that gets units; its place is where the
        # most of them are made, and every place is kept
        by = {}
        for a, l, s, g1, g2, uid, num in makes:
            who = side(g1)
            times = len(owners) if g1 < 8 and len(owners) > 1 else 1
            e = by.setdefault(who, {"trigger": n, "side": who, "units": {}, "at_place": {}})
            unit = name.get(uid, f"unit {uid}")
            e["units"][unit] = e["units"].get(unit, 0) + num * times
            e["at_place"][l] = e["at_place"].get(l, 0) + num * times
        for e in by.values():
            spots = sorted(e.pop("at_place").items(), key=lambda kv: -kv[1])
            e["units"] = [[k, u] for u, k in e["units"].items()]
            e.update(place(spots[0][0]))
            del e["built_at_start"]
            e["places"] = [place(l)["place"] for l, _ in spots]
            e.update({"at": at, "rounds": rounds, "repeats": PRESERVE in kinds,
                      "if": ifs, "money": money, "text": text})
            out.append(e)
    return out


if __name__ == "__main__":
    entries = read(sys.argv[1])
    json.dump({"map": "WWII Euro - AF 4.0", "game_rate": 1.488, "round": 300,
               "round_mark": 180, "entries": entries},
              open(sys.argv[2], "w"), indent=1)
    print(len(entries), "entries:",
          sum(1 for e in entries if e["rounds"]), "every round,",
          sum(1 for e in entries if e["at"] is not None and not e["rounds"]), "at a time,",
          sum(1 for e in entries if e["at"] is None and not e["rounds"]), "on an event")
