"""The map's schedule on the board (phase 1b of docs/adaptive-plan.md).

The map's triggers say when every side gets its reinforcements: at a
game time, every round at the tax, or when something happens on the map
(a side holds a place, brings men somewhere). replay_tools/schedule.py
reads them out of the map file into data/schedule.json; this module
says them on the board as they come: a line half a minute before each
("the map in 30 s"), a line when it is due, the round's gifts at each
tax, and the next few on the board's own line.

A condition on a place (Germany still has buildings at Helsinki) is
judged from the minimap, by the side's colour in the place's box; one
the minimap cannot show (a unit of a certain kind anywhere, a counter
of the map's) is named and left open. Log only, as the board.

What it cannot know: what the players decide, and what they build or
bring themselves.
"""
import json
import math

from eyes import live

GAME_RATE = 1.488               # game seconds to a second of the clock at the
                                # bottom (the triggers count game seconds; fitted
                                # on the round countdown in trial 18, checked on
                                # two of the map's messages in trials 45 and 46)
ROUND = 300                     # game seconds in a round of the countdown at the top
ROUND_MARK = 180                # game seconds into a round when the countdown
                                # shows 2:00: the tax, and the round's gifts
AHEAD = 30.0                    # clock seconds before a reinforcement it is named
NEXT = 180.0                    # clock seconds ahead the board's line looks
NEXT_TOP = 3                    # reinforcements named on the board's line
NAMES = {0: "Germany", 1: "Italy", 2: "Britain", 3: "France", 4: "Norway",
         5: "Russia", 6: "white", 7: "Spain", None: "whoever",
         "allies": "the Allies", "axis": "the Axis"}
AXIS = (0, 1, 7)
ALLIES = (2, 3, 4, 5)
SEEN = ("Buildings", "Men", "Any unit")     # what the minimap can show at a place


def load(path=None):
    """The schedule's entries (data/schedule.json, also inside the packed
    app), or none if the file is not there."""
    try:
        with open(path or live.data_path("schedule.json")) as f:
            return json.load(f)["entries"]
    except (OSError, ValueError, KeyError):
        return []


def clock_of(game_seconds):
    """The clock at the bottom (seconds) when the game time comes."""
    return game_seconds / GAME_RATE


def round_of(clock):
    """Which round's tax the clock has passed (-1 before the first)."""
    return math.floor((clock * GAME_RATE - ROUND_MARK) / ROUND)


def mmss(seconds):
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


def condition_words(c):
    """A condition of the schedule in plain words."""
    side, what = c.get("side"), c["what"]
    name = NAMES.get(side, str(side))
    if c["kind"] == "commands":
        n = c.get("least", c.get("exactly", c.get("most", 1)))
        return f"{name} has {'a' if n == 1 else n} {what}"
    if c["kind"] == "deaths":
        return "a counter of the map's allows it"
    if c["kind"] == "switch":
        return "a switch of the map's is set"
    place = c.get("place", "?")
    plain = what.lower() if what in SEEN else what
    if "least" in c:
        n = c["least"]
        if what in SEEN:
            return f"{name} has {plain if n == 1 else f'{n} {plain}'} at {place}"
        return f"{name} has {'its ' + what if n == 1 else f'{n} {what}'} at {place}"
    n = c.get("most", c.get("exactly"))
    if n == 0:
        return f"{name} has no {plain} at {place}"
    return f"{name} has {'at most ' if 'most' in c else ''}{n} {plain} at {place}"


def units_words(entry):
    words = ", ".join(f"{n} {name}" for n, name in entry["units"])
    if entry.get("money"):
        words += f" and {entry['money']} minerals"
    return words


class Plan:
    """The schedule as the board follows it through a game."""

    def __init__(self, entries, own, present):
        """`own`: our slot (drawn in green on our minimap). `present`:
        pixels of a side's colour in a place that mean it is there."""
        self.entries = list(entries)
        self.own, self.present = int(own), present
        self.done, self.named = set(), set()
        self.rounds_said = set()
        self.started = None             # the clock at the board's first look
        self.said = 0

    # ------------------------------------------------------------ judging
    def _count(self, board, side, box):
        """Minimap pixels of a side in a box of map pixels, or None if the
        board does not read that side."""
        tiles = tuple(v / 32 for v in box)
        if side == self.own:
            return board.count_in("own", tiles)
        if isinstance(side, int):
            return board.count_in(side, tiles) if side in board.masks else None
        group = ALLIES if side == "allies" else AXIS if side == "axis" else ()
        total = 0
        for s in group:
            n = self._count(board, s, box)
            total += n or 0
        return total

    def _holder(self, board, box):
        """The side with the most of its colour in a box, if any shows."""
        best, most = None, 0
        for s in range(8):
            n = self._count(board, s, box)
            if n is not None and n > most:
                best, most = s, n
        return best if most >= self.present else None

    def _status(self, board, c):
        """One condition as the minimap shows it: (True, False or None,
        its status in words, who holds the place for "whoever")."""
        if c["kind"] != "has" or "box" not in c:
            return None, "not shown on the minimap", None
        what, side = c["what"], c.get("side")
        building = what == "Buildings" or c.get("building")
        if not (what in SEEN or building):
            return None, "not shown on the minimap", None     # a kind of unit
        if side is None:                                      # whoever holds it
            if c.get("least") != 1:
                return None, "cannot be counted on the minimap", None
            holder = self._holder(board, c["box"])
            if holder is None:
                return False, "nobody shows there", None
            return True, f"{NAMES.get(holder, holder)} holds it", holder
        count = self._count(board, side, c["box"])
        if count is None:
            return None, "not read", None
        there = count >= self.present
        # (on the minimap a side's men and its buildings show alike: its
        # colour at a place means buildings only where it started with some)
        started = isinstance(side, int) and side in c.get("built_at_start", [])
        if "least" in c:
            if not there:
                return False, "none seen", None
            if building and not started:
                return None, "its colour shows there, buildings or men", None
            if c["least"] > 1 and not building:
                return None, "some there", None
            return True, "yes", None
        if c.get("most", c.get("exactly")) != 0:
            return None, "cannot be counted on the minimap", None
        if not there:
            return True, "none seen", None
        if building and not started:
            return None, "its colour shows there, buildings or men", None
        return False, "its colour shows there", None

    def judge(self, board, entry):
        """(True, False or None, the conditions in words, who gets it):
        whether the entry's conditions hold as far as the minimap shows;
        who gets it is the side that holds the place for "whoever"."""
        verdict, parts, who = True, [], entry["side"]
        for c in entry["if"]:
            ok, status, holder = self._status(board, c)
            if holder is not None:
                who = holder
            said = (f"whoever holds {c.get('place', '?')}"
                    if c["kind"] == "has" and c.get("side") is None else condition_words(c))
            parts.append(f"{said} ({status})")
            if ok is False:
                verdict = False
            elif ok is None and verdict is not False:
                verdict = None
        return verdict, parts, who

    def where(self, board, entry):
        """The city by the entry's place, else the place's own name."""
        c, r = live.to_drawn(*entry["xy"])
        city = board.regions.at(c, r)
        if city:
            words = city.split()
            city = " ".join(words[:-1]) if len(words) > 1 and words[-1].isdigit() else city
            return f"by {city}"
        return f"at {entry['place']}"

    def words(self, board, entry, who=None):
        who = entry["side"] if who is None else who
        return f"{NAMES.get(who, who)}: {units_words(entry)} {self.where(board, entry)}"

    # ------------------------------------------------------------ a look
    def look(self, board, clock):
        """The lines for this look: what comes in AHEAD seconds, what is
        due now, the round's gifts at the tax, and the map's gifts on an
        event when the minimap shows it come about."""
        lines = []
        first = self.started is None
        if first:
            self.started = clock
        for i, e in enumerate(self.entries):
            if e["rounds"] or i in self.done:
                continue
            if e["at"] is None:
                verdict, parts, who = self.judge(board, e)
                if verdict:
                    self.done.add(i)
                    if not first:           # (true from the start: given then)
                        lines.append(f"board: the map gives {self.words(board, e, who)}, "
                                     f"as {'; '.join(parts)}")
                continue
            due = clock_of(e["at"])
            if due <= clock:
                self.done.add(i)
                if first:
                    continue                # gone by before the board began
                verdict, parts, who = self.judge(board, e)
                ifs = "; ".join(parts)
                if verdict is False:
                    lines.append(f"board: the map would give {self.words(board, e, who)} now, "
                                 f"but not as things stand: {ifs}")
                elif verdict is None:
                    lines.append(f"board: from now the map gives {self.words(board, e, who)}, "
                                 f"{'each time' if e['repeats'] else 'once'}: {ifs}")
                else:
                    lines.append(f"board: the map gives {self.words(board, e, who)} now"
                                 + (f", as {ifs}" if ifs else ""))
            elif due - clock <= AHEAD and i not in self.named:
                self.named.add(i)
                verdict, parts, who = self.judge(board, e)
                lines.append(f"board: the map in {int(due - clock)} s ({mmss(due)}): "
                             f"{self.words(board, e, who)}"
                             + (f", if {'; '.join(parts)}" if parts else ""))
        k = round_of(clock)
        if k >= 0 and k not in self.rounds_said:
            self.rounds_said.add(k)
            if not first:
                gifts = []
                for e in self.entries:
                    if not e["rounds"]:
                        continue
                    verdict, parts, who = self.judge(board, e)
                    if verdict is not False and who is not None:
                        gifts.append(self.words(board, e, who)
                                     + ("" if verdict else ", if " + "; ".join(parts)))
                if gifts:
                    lines.append("board: the round's gifts from the map at the tax: "
                                 + "; ".join(gifts))
        self.said += len(lines)
        return lines

    def upcoming(self, board, clock):
        """The next few timed reinforcements, for the board's line."""
        soon = []
        for i, e in enumerate(self.entries):
            if e["rounds"] or e["at"] is None or i in self.done:
                continue
            due = clock_of(e["at"])
            if 0 <= due - clock <= NEXT:
                soon.append((due, e))
        soon.sort(key=lambda d: d[0])
        return [f"{mmss(due)} {self.words(board, e)}" for due, e in soon[:NEXT_TOP]]
