"""The test bench (phase 1c of docs/adaptive-plan.md): the bot's eyes, its
board (with the map's schedule) and the decisions it makes from what it
sees, run over the pictures of recorded games. It writes, for every
recording, what the bot would have believed and decided, by the game
clock; and it lists what a change to the code alters, against an
earlier version, over every recording held.

Usage:
  bench.py run RECORDINGS [--out DIR] [--only NAME ...] [--jobs N]
  bench.py compare RECORDINGS --base REV [--out DIR] [--only NAME ...]
  bench.py diff OLD_DIR NEW_DIR
  bench.py hands RECORDINGS [--only NAME ...]   (how quick the hands were,
                                                 from the bot's logs)

RECORDINGS is a folder of recordings, each a folder holding the
recorder's info.json and pictures, and where there is one the bot's own
log (log.txt) and the game's replay (*.rep, read with screp if it is
found: the SCREP setting, or on the path). The recordings stay out of
the repository (the owner's rule); nothing here copies them.

The lines of a trace, each with the game clock:
  board   what changed on the board (holders, attacks): the bot's
          beliefs
  sign    a sign the board names, when it comes and when it goes: our
          men falling fast in a place, and for Norway the situations its
          own board is given (a building of ours gone from where the log
          says it came down, Finland not taken; none without the bot's
          log); counted in the header
  map     the map's schedule as the board says it
  line    the board's own line, every 15 seconds
  eyes    what the game screen showed where the board read it; and what
          each look at a drop's zone read (Norway): the look made at
          launch, then each change, an aim that look moved (or the bot's
          own line did), and a look elsewhere (on toward the city, beside
          the drop point) that the recording does not hold
  strike  what the fleet would do about Battlecruisers in view (Russia)
  reflex  where a reflex of the code under test would have fired (phase 3c):
          every picture of each dogfight (Russia) and of each drop's flight
          out (Norway) read by the reflexes' own signs, in their order and
          with their rests; the panel's key taken from the bot's logged
          keys. A fall of Scouts says whether the panel held it. A sign
          of a drop that the code would refuse to act on as too late (the
          Dropships over the drop point by then) says so, and is no fire
  did     what the bot's own log says it did then (no chat)
"""
import argparse
import bisect
import collections
import difflib
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SIDES = {"Russia": "5", "Norway": "4"}
NAMES = {"5": "Russia", "4": "Norway"}
HOSTILE = [0, 1, 7, 6]
ALLIES = {"5": [2, 3, 4], "4": [2, 3, 5]}
DID = {"5": ("dogfight:", "air:", "hit at ", "hit:", "last hit at", "fleet:",
             "tax:", "flight:", "reflex:"),
       "4": ("norway:", "reflex:")}
FRAME_RATE = 23.81             # game frames to a second of the clock (Fastest)
GREEN = (41, 235, 51)          # how the game draws our own side on the minimap
KINDS = ("board", "sign", "map", "line", "eyes", "strike", "reflex", "did")
LOG_AHEAD = 0.25               # seconds the bot's log runs ahead of the recorder
                               # (one wall clock; trials 40 to 47, the mouse in the
                               # pictures against the logged clicks: 0.24 to 0.27)
SETTLE = 0.25                  # a picture this soon after a selection may still
                               # show the one before (the game answers late)
MAP = ("the map ", "from now the map ", "the round's gifts")


# ------------------------------------------------------------ the recordings
def recordings(root, only=()):
    """(name, folder) of every recording under `root`, the largest first
    (so the work is shared out evenly)."""
    out = []
    for name in sorted(os.listdir(root)):
        path = os.path.join(root, name)
        if os.path.isfile(os.path.join(path, "info.json")) and \
                (not only or name in only):
            out.append((name, path))
    size = lambda p: len(os.listdir(p[1]))
    return sorted(out, key=size, reverse=True)


def side_of(path, first, mapdata):
    """Which country the bot played: its log says so; else the country
    whose starting buildings show our green on the first picture."""
    log = os.path.join(path, "log.txt")
    if os.path.isfile(log):
        with open(log, errors="replace") as f:
            for _, line in zip(range(20), f):
                for name, slot in SIDES.items():
                    if f"playing {name}" in line:
                        return slot
    from eyes import live
    import numpy as np
    mm = live._drawn(first)
    best, share = None, 0.0
    for slot in SIDES.values():
        points = mapdata["slots"][slot]["structures"]
        hit = 0
        for x, y in points:
            c, r = live.to_drawn(x, y)
            if np.abs(mm[r, c] - np.array(GREEN)).max() < 70:
                hit += 1
        if points and hit / len(points) > share:
            best, share = slot, hit / len(points)
    return best


def read_log(path, slot):
    """The bot's own lines worth setting beside the bench's, and the
    offset from the log's seconds to the game clock (from the board's
    lines, "board: 1:59 (round ..."; none: the log starts with the game)."""
    log = os.path.join(path, "log.txt")
    if not os.path.isfile(log):
        return [], 0.0, []
    did, offsets, fleet = [], [], []
    stamp = re.compile(r"^\s*(\d+\.\d+)\s{2}(.*)$")
    clock = re.compile(r"^board: (\d+):(\d\d) \(round")
    scouts = re.compile(r"fleet: (\d+) Scouts on")
    with open(log, errors="replace") as f:
        for raw in f:
            m = stamp.match(raw.rstrip("\n"))
            if not m:
                continue
            t, text = float(m.group(1)), m.group(2)
            c = clock.match(text)
            if c:
                offsets.append(t - (int(c.group(1)) * 60 + int(c.group(2))))
            s = scouts.search(text)
            if s:
                fleet.append((t, int(s.group(1))))
            if text.startswith(DID.get(slot, ())) and not text.startswith("chat"):
                did.append((t, text))
    offset = sorted(offsets)[len(offsets) // 2] if offsets else 0.0
    return ([(t - offset, text) for t, text in did], offset,
            [(t - offset, n) for t, n in fleet])


def replay_header(path):
    """Who played which slot (human or computer, never a name) and how
    long the game ran, from the replay, if one is there and screp is
    found."""
    reps = [f for f in os.listdir(path) if f.lower().endswith(".rep")]
    screp = os.environ.get("SCREP") or shutil.which("screp")
    if not reps or not screp:
        return []
    try:
        out = subprocess.run([screp, os.path.join(path, reps[0])], capture_output=True,
                             timeout=60, check=True).stdout
        h = json.loads(out)["Header"]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return ["# replay: not read"]
    long_ = h.get("Frames", 0) / FRAME_RATE
    kinds = collections.defaultdict(list)
    for p in h.get("Players", []):
        kinds[p.get("Type", {}).get("Name", "?").lower()].append(str(p.get("SlotID")))
    who = "; ".join(f"{k}: slots {', '.join(sorted(v))}" for k, v in sorted(kinds.items()))
    return [f"# replay: {int(long_) // 60}:{int(long_) % 60:02d} long; {who}"]


# ------------------------------------------------------------ one recording
def clock_words(seconds):
    if seconds is None:
        return "  -:--.-"
    return f"{int(seconds) // 60:3d}:{seconds % 60:04.1f}"


def bench_one(name, path, keep_log=True):
    """What the bot would have believed and decided over one recording:
    (lines, stats). Every line: (clock or None, kind, text)."""
    from PIL import Image
    from bot import board, trial
    from eyes import live
    from eyes.clock import read_clock
    try:
        from bot import schedule
    except ImportError:                 # an older version of the code
        schedule = None
    began = time.time()
    m = trial.load_map()
    with open(os.path.join(path, "info.json")) as f:
        info = json.load(f)
    frames = [(f["files"][0], f["seconds"]) for f in info["frames"]]
    stats = collections.Counter(pictures=len(frames))
    header = [f"# {name}"]

    def picture(file):
        try:
            with Image.open(os.path.join(path, file)) as im:
                return im.convert("RGB")
        except OSError:
            return None

    first = picture(frames[0][0]) if frames else None
    if first is None:
        return header + ["# no first picture"], stats
    slot = side_of(path, first, m)
    if slot is None:
        return header + ["# not a game of Russia or Norway"], stats
    side = m["slots"][slot]
    watch = live.Watch(first, side["structures"], side["units"])
    if not watch.ok:
        return header + [f"# {NAMES[slot]}: our side not found on the first picture"], stats
    header[0] += f": {NAMES[slot]} (slot {slot}), {len(frames)} pictures"
    header += replay_header(path)
    params = inspect.signature(board.Board.__init__).parameters
    kw = {"round_of": trial.round_timer}
    if "schedule" in params and schedule is not None:
        kw["schedule"] = schedule.load()
    if "quick" in params and slot == "4":
        kw["quick"] = True              # (as Norway makes its board)
    country = country_code(slot, trial)
    kw.update(board_circles(country, m, params))
    stand_in, built, signs, unread = None, [], [], collections.Counter()
    # (Norway's situations read the bot's own state: only where its log tells it)
    if slot == "4" and keep_log and "situations" in params and \
            os.path.isfile(os.path.join(path, "log.txt")):
        stand_in = norway_stand_in()
        signs = board_signs(country, stand_in, m, unread)
        if signs:
            kw["situations"] = signs
            built = read_buildings(path)
    named = {name for name, _ in signs}
    b = board.Board(m, watch, first, slot, HOSTILE, ALLIES[slot], **kw)
    did, offset, fleet = read_log(path, slot) if keep_log else ([], 0.0, [])
    lines = [(t, "did", text) for t, text in did]
    clock, clock_at = None, None
    clocks = []                         # (recorder seconds, the game clock read then)
    said_eyes, said_strike = {}, None
    falling = set()                     # where the board has our men falling fast
    for file, secs in frames:
        # (what the bot knew by then of its buildings, as its log says it)
        while built and built[0][0] <= secs:
            building_event(stand_in, built.pop(0), live, country)
        # as the bot: a full look every EVERY seconds, and (where the board
        # has them) a quick look at the enemy by our buildings between
        due = b.due(secs) if hasattr(b, "due") else \
            ("full" if secs - b.looked >= board.EVERY else None)
        if due is None:
            continue
        pic = picture(file)
        if pic is None:
            stats["unreadable"] += 1
            continue
        if due == "quick":
            now_clock = clock + (secs - clock_at) if clock is not None else None
            for text in b.quick_look(pic, secs):
                lines.append((now_clock, "board", text[len("board: "):]))
            continue
        c = read_clock(pic)
        if c is not None:
            clock, clock_at = float(c), secs
            clocks.append((secs, clock))
        now_clock = clock + (secs - clock_at) if clock is not None else None
        before = b.looks
        said = b.look(pic, secs, now_clock)
        if b.looks == before:
            continue
        for k, text in enumerate(said):
            text = text[len("board: "):]
            # (the board's own line comes last, when one is due)
            kind = "line" if b.line_at == secs and k == len(said) - 1 else \
                "map" if text.startswith(MAP) else "board"
            sign = None if kind != "board" else sign_of(text, named)
            if sign is not None:
                kind = "sign"
                stats[("sign over " if text.endswith(": over") else "sign ") + sign] += 1
            lines.append((now_clock, kind, text))
        # (the board says when our men start to fall fast, not when they stop)
        now_falling = {n for n, f in getattr(b, "losing", {}).items() if f.value}
        for place in sorted(falling - now_falling):
            stats["sign over " + FALLING] += 1
            lines.append((now_clock, "sign", f"our men by {board._plain(place)} are "
                                             "falling fast: over"))
        falling = now_falling
        if getattr(b, "outline", None) is not None and not b.outline.any():
            stats["rectangle not found"] += 1
        # the game screen where the board read it, when it changed
        for place, (when, reading) in sorted(b.seen.items()):
            if when != secs:
                continue
            text = reading.text()
            if said_eyes.get(place) != text:
                said_eyes[place] = text
                lines.append((now_clock, "eyes", f"in view by {board._plain(place)}: {text}"))
            if slot == "5" and reading.ships:
                words = strike(trial, live, watch, m, pic, reading, fleet, now_clock)
                if words and words != said_strike:
                    said_strike = words
                    lines.append((now_clock, "strike", words))
    if keep_log:
        fights = read_fights(path, slot)

        def game_clock(secs):
            i = bisect.bisect_right([c[0] for c in clocks], secs) - 1
            return None if i < 0 else clocks[i][1] + (secs - clocks[i][0])
        probe = probe_air if slot == "5" else probe_drops
        said, counts = probe(fights, info["frames"], picture, watch, m)
        # (a probe's line is a reflex's, unless it names its kind)
        lines += [(game_clock(x[0]), x[2] if len(x) > 2 else "reflex", x[1]) for x in said]
        stats.update(counts)
        header.append("# reflexes probed: " + (", ".join(
            f"{k[len('reflex '):]} {v}" for k, v in sorted(counts.items())
            if k.startswith("reflex ")) or "none fired")
            + f" ({counts.get('probed pictures', 0)} pictures"
            + (f" of {counts.get('dogfights', 0)} dogfights)" if slot == "5"
               else f" of {counts.get('drops', 0)} drops in flight"
               + (f", {counts['drop zone looks']} of them looks at the drop zone"
                  if "drop zone looks" in counts else "")
               + (f"; {counts['looks not in the recording']} looks elsewhere not in "
                  "the recording" if counts.get("looks not in the recording") else "")
               + (f"; {counts['signs too late']} signs the code would refuse as too late"
                  if counts.get("signs too late") else "")
               + ")"))
    header.append(signs_header(stats, named, unread))
    stats["looks"] = b.looks
    stats["passed over"] = b.skipped
    stats["seconds"] = round(time.time() - began, 1)
    stats["ms a look"] = round(b.cost / b.looks * 1000, 1) if b.looks else 0.0
    lines.sort(key=lambda x: (x[0] if x[0] is not None else -1, KINDS.index(x[1])))
    out = header + [f"{clock_words(t)}  {kind:6s} {text}" for t, kind, text in lines]
    out.append(f"# {b.looks} looks; {b.skipped} pictures without the minimap; "
               f"the view's rectangle not found in {stats['rectangle not found']}")
    return out, stats


# ------------------------------------------------------------ the signs
FALLING = "our men falling fast"
SIGN_FALLING = re.compile(r"^our men by .+ are falling fast: ")
BUILDINGS = ("Barracks", "Starport", "Command Center")
_KIND = "(" + "|".join(BUILDINGS) + ")"
BUILT = (       # (what the log says of our buildings, and what it tells)
    (re.compile(rf"^norway: {_KIND} told to land by (\d+), (\d+)"), "told"),
    (re.compile(rf"^norway: {_KIND} landed by (\d+), (\d+)"), "down at"),
    (re.compile(rf"^norway: {_KIND} (?:landed by Kiruna|found down|down by the Heavy "
                r"Industry|landed at Murmansk)"), "down"),
    (re.compile(rf"^norway: rebuild: the new {_KIND} stands by (\d+), (\d+)"), "stands"),
    (re.compile(rf"^norway: rebuild: our {_KIND} is rebuilt"), "down"),
    (re.compile(r"^norway: rebuild: the new (Starport) is down on Murmansk's Control "
                r"Tower"), "on the tower"),
    (re.compile(rf"situation 'the {_KIND} lost'(?!.*\(written down, not acted on\))"), "lost"),
    (re.compile(r"^norway: (Finland) cleared of Germany's buildings"), "Finland clear"),
)


def country_code(slot, trial):
    """The module of the country that played (Russia's is bot/trial.py);
    None if the code under test has none for it."""
    if slot == "5":
        return trial
    try:
        from bot import norway
    except ImportError:                 # an older version of the code
        return None
    return norway


def board_circles(country, mapdata, params):
    """The map's circles as the country's own board gets them when the
    bot plays (its board_circles): what its board leaves out where the
    camera looks. None where the code under test has no such thing: its
    board is then made as the bench always made it."""
    make = getattr(country, "board_circles", None)
    if make is None:
        return {}
    try:
        circles = make(mapdata)
    except TypeError:
        return {}
    return {k: v for k, v in circles.items() if k in params}


def norway_stand_in():
    """What Norway's situations (norway.board_situations) read of the
    bot's own state, as far as the log tells it: the buildings that came
    down and where, and Finland cleared. What the log does not tell stays
    as at the start: no drop made, so "the Dropships did not come back"
    is never named here."""
    import types
    return types.SimpleNamespace(landed=set(), at={}, finland_clear=False, drops=0,
                                 cycle="", drop_sent=0, drop_count=0, drop_stayed=0)


def board_signs(country, st, mapdata, unread=None):
    """Norway's situations for the bench's board, by the code under test
    and read off the stand-in state; none where that code has none. A
    test that reads of the bot's state what the stand-in does not hold
    (an older version of the code) names nothing, and is counted in
    `unread`."""
    make = getattr(country, "board_situations", None)
    if make is None:
        return []
    try:
        if "mapdata" in inspect.signature(make).parameters:
            tests = list(make(st, mapdata))
        else:
            tests = list(make(st))
    except (TypeError, AttributeError):
        return []

    def careful(name, test):
        def read(b):
            try:
                return test(b)
            except AttributeError:
                if unread is not None:
                    unread[name] += 1
                return None
        return read
    return [(name, careful(name, test)) for name, test in tests]


def read_buildings(path):
    """What the bot's log says of Norway's own buildings, in the recorder's
    seconds and in the log's order: (seconds, what, kind, the tile the
    line names or None, the clicks before it). The clicks (on the minimap,
    then on the spot) are those a landing was ordered with: the bot notes
    where a building comes down from them, not from the tile its line
    names."""
    out = []
    log = os.path.join(path, "log.txt")
    if not os.path.isfile(log):
        return out
    stamp = re.compile(r"^\s*(\d+\.\d+)\s{2}(.*)$")
    clicks = []
    with open(log, errors="replace") as f:
        for raw in f:
            m = stamp.match(raw.rstrip("\n"))
            if not m or m.group(2).startswith("chat"):
                continue
            t, text = float(m.group(1)) - LOG_AHEAD, m.group(2)
            c = CLICK.match(text)
            if c:
                if c.group(1) == "left":
                    clicks = (clicks + [(int(c.group(2)), int(c.group(3)))])[-8:]
                continue
            for pattern, what in BUILT:
                b = pattern.search(text)
                if b:
                    tile = (int(b.group(2)), int(b.group(3))) if b.lastindex == 3 else None
                    out.append((t, what, b.group(1), tile, list(clicks)))
                    break
    return out


def landing_place(kind, tile, clicks, live, norway):
    """Where the bot noted a building told to land would come down, as
    its land() reckons it: the view its click on the minimap gave, the
    tile under its click on the spot, and half the building's footprint.
    The tile its line names where the clicks cannot be told."""
    mm = live.MINIMAP
    on_map = [k for k, (x, y) in enumerate(clicks)
              if mm["left"] <= x < mm["left"] + mm["width"] and
              mm["top"] <= y < mm["top"] + mm["height"]]
    if not on_map or on_map[-1] == len(clicks) - 1:
        return tile                     # (no click on a spot after the look there)
    try:
        view = live.view_after_click(*clicks[on_map[-1]])
        spot = clicks[-1]
        size = norway.footprint_size("land-" + kind)
        return (view[0] + spot[0] // live.TILE_PX + size[0] / 2,
                view[1] + spot[1] // live.TILE_PX + size[1] / 2)
    except (AttributeError, TypeError):
        return tile


def building_event(st, event, live, norway):
    """One line of the log about our buildings, taken into the stand-in
    state as the bot took it."""
    _, what, kind, tile, clicks = event
    if what == "Finland clear":
        st.finland_clear = True
    elif what == "told":
        st.at[kind] = landing_place(kind, tile, clicks, live, norway)
    elif what == "down at":
        st.at.setdefault(kind, tile)
        st.landed.add(kind)
    elif what == "down":
        st.landed.add(kind)
    elif what == "stands":
        st.at[kind] = tile
        if kind != "Starport":          # (that one is lifted to its tower first)
            st.landed.add(kind)
    elif what == "on the tower":
        st.at.pop(kind, None)           # (the sign then looks at the tower's place)
        st.landed.add(kind)
    elif what == "lost":
        st.landed.discard(kind)         # (the bot's own test of it rested)


def sign_of(text, named):
    """The sign a line of the board's names (a situation given to it, or
    our men falling fast), or None."""
    if SIGN_FALLING.match(text):
        return FALLING
    return next((n for n in sorted(named, key=len, reverse=True)
                 if text.startswith(n + ": ")), None)


def signs_header(stats, named, unread=()):
    """The trace's count of the signs: how often each came, and went."""
    out = []
    for name in sorted(named | {FALLING}):
        came, went = stats.get("sign " + name, 0), stats.get("sign over " + name, 0)
        if came or went:
            out.append(f"{name} {came}" + (f" ({went} over)" if went else ""))
    return ("# signs named: " + ("; ".join(out) or "none")
            + (f" (of {len(named)} situations and our men falling fast)" if named
               else " (our men falling fast only: no situations given to this board)")
            + ("".join(f"; '{n}' could not be read off the log's state"
                       for n in sorted(unread))))


def strike(trial, live, watch, mapdata, pic, reading, fleet, clock):
    """The fleet's choice about the ships in view, as the dogfight makes
    it: the fleet where its gold shows on the screen, its Scouts from the
    log (else counted on the screen), the guns still standing."""
    cam = live.camera_from_minimap(pic)
    if cam is None:
        return None
    lamps = trial.own_buildings_on_screen(cam)
    found, _ = trial.sense_fight(pic, trial.CENTRED_AT, lamps)
    if found is None:
        return None                     # no fleet in view: no dogfight
    known = [n for t, n in fleet if clock is not None and t <= clock]
    if known:
        scouts, how = known[-1], "the log's count"
    else:
        gold = [p for p in trial.gold_on_screen(pic, found[0], found[1], 250)]
        scouts, how = len(gold), "counted on the screen"
    args = (reading, found, scouts, None)
    if hasattr(trial, "strike_guns"):
        args += (trial.strike_guns(watch, pic, mapdata, cam),)
    try:
        body, words = trial.strike_choice(*args)
    except TypeError:
        body, words = trial.strike_choice(*args[:4])
    return f"{words} (Scouts: {how})" if words else None


# ------------------------------------------------------------ the reflexes
FIGHT_START = re.compile(r"-> fighting \(dogfight")
FIGHT_END = re.compile(r"^dogfight: \d+ orders in ")
AIR_KEYS = re.compile(r"^fleet: the Heavy Artillery .* on keys ((?:\d ?)+)$")
# (the board's count only: before the board, the dogfight's own count
# could be wrong, as in trial 46, and the probe then counts on the screen,
# as the strike above does)
SCOUTS_SEEN = re.compile(r"fleet: (\d+) Scouts on")
FOCUS = re.compile(r"^dogfight: focus fire on an? ")
HIDDEN = re.compile(r"an unseen enemy is reckoned with \((\d+) damage a second\)")
DROP_GONE = re.compile(r"^norway: drop \d+: (\d+) (?:loaded )?Dropships fly to unload at "
                       r"(-?\d+), (-?\d+) for ")
DROP_FOR = re.compile(r" for (.+?) \(([^;)]*)[;)]")    # the city and the word (older lines: none)
DROP_BACK = re.compile(r"\b(\d+) tiles back\b")         # the rule moved it back, away from the city
DROP_STAYS = "the drop stays where it was sent"         # the rule gave another point, and no
                                                        # order followed (norway.STAYS): no move
DROP_FRONT = "in front of Russia's men"                 # the drop was sent to Russia's front
                                                        # (launch: no move back there)
DROP_KEY = re.compile(r"Dropships out, on key (\d)")
CLICK = re.compile(r"^click (\S+) (\d+),(\d+)")


def read_fights(path, slot):
    """What the reflexes' probes need from the bot's log, in the
    recorder's seconds (the log's less LOG_AHEAD): the inputs (keys and
    clicks), the dogfights (start, end), the fleet keys, the Scouts last
    counted, the focus fire with its click (Russia); the drops (when, how
    many flew, the unload point, the drop key, the city and the word it
    was for, None if the line does not say, whether the line says the bot
    aimed them again after its look: the point is then the new one, the
    tiles the line says the drop zone's rule moved it back, None if it
    does not say, or if it says the drop stayed where it was sent
    (DROP_STAYS: the rule's word is there, the move never happened, and
    nothing is undone for it), whether it says the drop was made on the
    city, and whether it says it was sent to Russia's front) (Norway)."""
    out = {"inputs": [], "fights": [], "air_keys": [], "scouts": [], "focus": [], "drops": [],
           "hidden": []}
    log = os.path.join(path, "log.txt")
    if not os.path.isfile(log):
        return out
    stamp = re.compile(r"^\s*(\d+\.\d+)\s{2}(.*)$")
    start, drop_key = None, None
    with open(log, errors="replace") as f:
        for raw in f:
            m = stamp.match(raw.rstrip("\n"))
            if not m:
                continue
            t, text = float(m.group(1)) - LOG_AHEAD, m.group(2)
            if text.startswith("chat"):
                continue
            if INPUT.match(text):
                out["inputs"].append((t, text))
            k = AIR_KEYS.match(text)
            if k:
                out["air_keys"] = k.group(1).split()
            n = SCOUTS_SEEN.search(text)
            if n:
                out["scouts"].append((t, int(n.group(1))))
            if FIGHT_START.search(text):
                start = t
            elif FIGHT_END.match(text) and start is not None:
                out["fights"].append((start, t))
                start = None
            h = HIDDEN.search(text)
            if h:
                out["hidden"].append((t, float(h.group(1))))
            if FOCUS.match(text):
                aim = next((CLICK.match(x) for _, x in reversed(out["inputs"])
                            if x.startswith("click left")), None)
                if aim:
                    out["focus"].append((t, (int(aim.group(2)), int(aim.group(3)))))
            d = DROP_KEY.search(text)
            if d:
                drop_key = d.group(1)
            d = DROP_GONE.match(text)
            if d:
                w = DROP_FOR.search(text, d.end() - 5)
                b = None if DROP_STAYS in text else DROP_BACK.search(text, d.end())
                out["drops"].append((t, int(d.group(1)), int(d.group(2)), int(d.group(3)),
                                     drop_key, w.group(1) if w else None,
                                     w.group(2).strip() if w else None,
                                     "aimed again" in text, int(b.group(1)) if b else None,
                                     "on the city" in text, DROP_FRONT in text))
    return out


def panel_shows(inputs, air_keys):
    """After each input that can change the selection (recorder seconds),
    what the panel then shows: a fleet key's group (the key) or something
    else (None). A left click just after A is a target, not a selection."""
    out, last_a = [], -1e9
    for t, x in inputs:
        if x == "key a":
            last_a = t
        elif x.startswith("key "):
            k = x[4:]
            if k in air_keys:
                out.append((t, k))
            elif k.isdigit() or k == "ctrl+c":
                out.append((t, None))
        elif x.startswith("drag ") or (x.startswith("click ") and " right " not in f" {x} "
                                       and not (x.startswith("click left") and t - last_a < 0.3)):
            out.append((t, None))
    return out


def _latest(pairs, t):
    """The value of the last (time, value) at or before t, else None."""
    i = bisect.bisect_right([p[0] for p in pairs], t) - 1
    return pairs[i] if i >= 0 else None


def probe_air(fights, frames, picture, watch, mapdata):
    """Russia's reflexes over every picture of each logged dogfight, by
    the signs of the code under test (trial.air_reflexes), in its order
    (those before the strike, the strike, those after it) and with each
    one's rest. ([(recorder seconds, words)], counts)."""
    import types
    from bot import trial
    from eyes import foes, live
    counts = collections.Counter()
    if not hasattr(trial, "air_reflexes") or not fights["fights"]:
        return [], counts
    air_keys = fights["air_keys"] or ["9", "0", "8"]
    shows = panel_shows(fights["inputs"], air_keys)
    st = trial.State()
    st.air_reflexes = None
    refl = trial.air_reflexes(None, st, mapdata, watch)
    before = getattr(trial, "REFLEXES_BEFORE_STRIKE", tuple(r.name for r in refl.reflexes))
    after = getattr(trial, "REFLEXES_AFTER_STRIKE", ())
    falling = "Scouts falling"          # (the one read off the panel, where there is one)
    keep_hidden = getattr(trial, "HIDDEN_KEEP", 8.0)
    box = (live.SLOT_ORIGIN[0] - 8, live.SLOT_ORIGIN[1] - 8,
           live.SLOT_ORIGIN[0] + 5 * live.SLOT_STEP[0] + live.SLOT_SIZE + 8,
           live.SLOT_ORIGIN[1] + live.SLOT_STEP[1] + live.SLOT_SIZE + 8)
    said, readings, rested = [], [], {}
    for start, end in fights["fights"]:
        counts["dogfights"] += 1
        strike_until = -1e9
        for frame in frames:
            secs = frame["seconds"]
            if not start <= secs <= end:
                continue
            pic = picture(frame["files"][0])
            if pic is None:
                continue
            counts["probed pictures"] += 1
            sel = _latest(shows, secs)
            mouse = frame.get("mouse") or (0, 0)
            panel_ok = sel is not None and secs - sel[0] >= SETTLE and \
                not (box[0] <= mouse[0] <= box[2] and box[1] <= mouse[1] <= box[3])
            st.panel_key = sel[1] if sel is not None else None
            if panel_ok and st.panel_key is not None:
                n = live.frames_shown(pic)
                readings.append((secs, st.panel_key, n if n >= 2 else int(live.move_shown(pic))))
            cam = live.camera_from_minimap(pic)
            fleet = seen = None
            others = []
            if cam is not None:
                lamps = trial.own_buildings_on_screen(cam)
                found, others = trial.sense_fight(pic, trial.CENTRED_AT, lamps)
                if found is not None and (found[0] - trial.CENTRED_AT[0]) ** 2 + \
                        (found[1] - trial.CENTRED_AT[1]) ** 2 <= trial.TRACK_KEEP ** 2:
                    fleet = found
                if hasattr(trial, "wrecks_on_camera"):
                    # (as the bot: no Battlecruiser on the map's wrecks)
                    seen = foes.read(pic, lamps,
                                     ship_skip=lamps + trial.wrecks_on_camera(mapdata, cam))
                else:
                    seen = foes.read(pic, lamps)
                if tuple(getattr(pic, "size", ())) == tuple(live.SCREEN):
                    # (as the bot: on a whole screen his men are those the
                    # eyes named, not every patch of his colour)
                    others = [(x, y) for x, y, k in seen.soldiers for _ in range(k)]
            guns = trial.guns_standing(watch, pic, mapdata)
            guns, guns_seen = guns if isinstance(guns, tuple) else (guns, guns)
            scouts = _latest(fights["scouts"], secs)
            if scouts is None and fleet is not None:     # (no board in the log)
                scouts = (secs, len(trial.gold_on_screen(pic, fleet[0], fleet[1], 250)))
            aim = _latest(fights["focus"], secs)
            focus = trial.screen_to_map(aim[1][0], aim[1][1], cam) \
                if aim and cam is not None and secs - aim[0] <= trial.FOCUS_HOLD else None
            hidden = _latest(fights["hidden"], secs)
            look = types.SimpleNamespace(
                at=secs, pic=pic, cam=cam, fleet=fleet,
                fleet_xy=trial.screen_to_map(fleet[0], fleet[1], cam) if fleet else None,
                seen=seen, scouts=scouts[1] if scouts else 0, guns=guns,
                guns_seen=guns_seen, focus=focus, others=others,
                hidden=hidden[1] if hidden and secs - hidden[0] <= keep_hidden else 0.0,
                focus_order=getattr(trial, "FOCUS_ORDER", ()))
            look.anchor = look.fleet_xy

            def tried(names):
                for r in refl.reflexes:
                    if r.name not in names or secs - rested.get(r.name, -1e9) < r.rest:
                        continue
                    if r.name == falling and not (panel_ok and st.panel_key is not None):
                        continue        # (the panel late, or the mouse on it)
                    if r.name != falling and fleet is None:
                        continue        # (the rest need the fleet's place)
                    words = r.sign(look)
                    if words:
                        rested[r.name] = secs
                        return r.name, words
                return None, None
            name, words = tried(before)
            if name is None and fleet is not None and seen is not None and seen.bodies:
                args = (seen, fleet, look.scouts, None)
                if hasattr(trial, "strike_guns"):
                    args += (trial.strike_guns(watch, pic, mapdata, cam),)
                try:
                    body, verdict = trial.strike_choice(*args, hidden=look.hidden,
                                                        keep=secs < strike_until)
                except TypeError:               # (an older strike_choice)
                    body, verdict = trial.strike_choice(*args)
                if body is not None:
                    if secs >= strike_until:
                        name, words = "a Battlecruiser uncovered", verdict.split(":")[0]
                    strike_until = secs + trial.STRIKE_HOLD
            if name is None and secs >= strike_until:
                name, words = tried(after)
            if name is not None:
                counts["reflex " + name] += 1
                said.append([secs, f"{name}: {words}"])
    # a fall of Scouts: did the panel hold it (the same key fewer from then
    # on), or did it come back up (a misread, another selection)?
    fall = re.compile(r"\((\d+) to (\d+) on the panel\)")
    for line in said:
        m = fall.search(line[1])
        if not m:
            continue
        key = next((k for t, k, _ in reversed(readings) if t <= line[0]), None)
        later = [n for t, k, n in readings if line[0] < t <= line[0] + 4 and k == key]
        line[1] += f" (came back to {max(later)})" if later and max(later) > int(m.group(2)) \
            else " (held)" if later else " (not seen again)"
    return [tuple(x) for x in said], counts


class ReplayIO:
    """The game as a recording shows it, for a drop's reflexes: every
    picture asked for is the recorder's picture of the moment; keys and
    clicks do nothing. `t` is the clock of the code under test: the
    recorder's seconds of the picture a turn starts with, and what the
    code's looks elsewhere and selections cost since (LOOK_COST,
    SELECT_COST). `seen` is the recorder's seconds of the picture now
    shown (`pic`)."""
    def __init__(self):
        self.t, self.pic, self.lines, self.seen = 0.0, None, [], 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        pass

    def shot(self, label, keep=True):
        return self.pic

    def card(self):
        return self.pic

    def key(self, name):
        pass

    def click(self, x, y, button="left"):
        pass

    def hover(self, x, y):
        pass

    def combo(self, *keys):
        pass

    def log(self, text):
        self.lines.append(text)


DROP_SENT_WITHIN = 15.0        # seconds before a drop's line its U is looked for; and
                               # before the U, a picture of the drop zone for the look
                               # made at launch (the code under test looks after the U,
                               # trial 69's and 70's bots looked before it)


def _unload(inputs, t):
    """The inputs of the DROP_SENT_WITHIN seconds before a drop's line at
    `t`, and the place among them of the first U with a click after it
    (None if there is none)."""
    near = [(u, x) for u, x in inputs if t - DROP_SENT_WITHIN <= u <= t]
    for i, (u, x) in enumerate(near):
        if x == "key u" and i + 1 < len(near) and near[i + 1][1].startswith("click "):
            return near, i
    return near, None


def drop_sent(inputs, t, full_spot, rally):
    """When a drop logged at `t` was sent, and from where: the first U
    with a click after it in the seconds before the line (the code under
    test sends them, then looks at the drop zone and may aim them again,
    a U and a click more, before its line; trial 69's and 70's bots
    looked 3.5 to 9 s before the U), from the full ones' place if a box
    was drawn just before the U (they were boxed there), else from the
    rally point (the drop key was pressed). (seconds, tile point); the
    line's own time and the full ones' place if no U is found."""
    near, i = _unload(inputs, t)
    if i is None:
        return t, full_spot
    boxed = i > 0 and near[i - 1][1].startswith("drag ")
    return near[i + 1][0], (full_spot if boxed else rally)


def sent_cell(inputs, t):
    """Where a drop logged at `t` was first sent: the tiles the click
    after its first U (as drop_sent finds it) stands for on the minimap,
    a box two tiles a side (left, top, right, bottom: live.mm_point
    undone); None if no U is found or its click is not on the minimap."""
    from eyes import live
    near, i = _unload(inputs, t)
    c = CLICK.match(near[i + 1][1]) if i is not None else None
    if c is None or not hasattr(live, "MM_X0"):
        return None
    x, y = int(c.group(2)), int(c.group(3))
    kx, ky = int((x - live.MM_X0) // live.MM_SX), int((y - live.MM_Y0) // live.MM_SY)
    w, h = getattr(live, "MAP_TILES", (256, 192))
    if not (0 <= 2 * kx < w and 0 <= 2 * ky < h):
        return None                     # (not on the minimap)
    return 2 * kx, 2 * ky, 2 * kx + 2, 2 * ky + 2


def point_before(point, home, back, cell):
    """Where the code under test made its look at launch for a drop that
    its line says it aimed again (its rule on that look moved the drop;
    the line gives the new point): the line's point `back` tiles nearer
    the city (`home`), as judge_drop moved it DROP_SHIFT tiles away, if
    the line says so and the first U's click (`cell`, sent_cell) agrees to
    within the line's rounding; else somewhere in that cell (an aim under
    a Battlecruiser, or one taken ashore nearer the city). (the point,
    None if only the cell is known; the box of tiles the point lies in,
    for the picture that looked at it); (None, None) if neither is known."""
    undone = None
    if back and home is not None:
        d = ((point[0] - home[0]) ** 2 + (point[1] - home[1]) ** 2) ** 0.5
        if d > back:
            k = back / d
            undone = (point[0] + (home[0] - point[0]) * k, point[1] + (home[1] - point[1]) * k)
    if cell is None:
        if undone is None:
            return None, None
        r = 0.5                         # (the line's point is rounded)
        return undone, (undone[0] - r, undone[1] - r, undone[0] + r, undone[1] + r)
    if undone is not None and cell[0] - 0.5 <= undone[0] <= cell[2] + 0.5 and \
            cell[1] - 0.5 <= undone[1] <= cell[3] + 0.5:
        return undone, cell
    return None, cell


def point_first(point, home, back, cell):
    """Where a bot that looked at the drop zone BEFORE it sent the
    Dropships (trial 69's and 70's) made that look, for a drop whose line
    says the rule moved it `back` tiles and does not say "aimed again":
    that bot's rule moved the point before the U, so the first U's click
    (`cell`, sent_cell) went to the line's point, and the look was `back`
    tiles nearer the city (`home`). (the point, the box of tiles it lies
    in: the line's point is rounded); (None, None) unless the line says
    how far back, the city is known and farther off than that, and a U is
    found whose click agrees with the line's point to within the rounding.
    The same line from the code under test (its Dropships could not be
    aimed again) gives the same answer here: only a picture of that place
    from before the U says which it was (probe_drop)."""
    if not back or home is None or cell is None:
        return None, None
    if not (cell[0] - 0.5 <= point[0] <= cell[2] + 0.5 and
            cell[1] - 0.5 <= point[1] <= cell[3] + 0.5):
        return None, None
    d = ((point[0] - home[0]) ** 2 + (point[1] - home[1]) ** 2) ** 0.5
    if d <= back:
        return None, None
    k = back / d
    x, y = point[0] + (home[0] - point[0]) * k, point[1] + (home[1] - point[1]) * k
    return (x, y), (x - 0.5, y - 0.5, x + 0.5, y + 0.5)


ZONE_IN_VIEW = (3.0, 1.0)      # tiles across and down from the middle of the free view
                               # (where the bot's look at a place brings it) within which a
                               # recorded picture is taken for a look at the drop zone


def zone_seen(pic, point, mapdata, secs, centre=None, box=None):
    """The drop zone round a tile point read off a recorded picture as
    the bot's look at it reads it (norway.read_zone), if the picture's
    view (its minimap's box) has the point within ZONE_IN_VIEW of the
    middle, where the bot's own look would have put it; else None (the
    recorded bot was looking elsewhere). `box` (tiles: left, top, right,
    bottom): where the point lies, if it is known only that far (a look
    made at launch before the drop was aimed again): the picture is
    taken if the box's point nearest its middle is within ZONE_IN_VIEW,
    and the zone read round that point if `point` is None."""
    from bot import norway
    from eyes import live
    view = live.view_shown(pic)
    if view is None:
        return None
    mx, my = norway.FREE_MIDDLE
    l, t, r, b = box if box is not None else (point[0], point[1], point[0], point[1])
    cx, cy = view[0] + mx / live.TILE_PX, view[1] + my / live.TILE_PX
    near = (min(max(cx, l), r), min(max(cy, t), b))
    sx, sy = live.tile_xy(near[0], near[1], view)
    if abs(sx - mx) > ZONE_IN_VIEW[0] * live.TILE_PX or \
            abs(sy - my) > ZONE_IN_VIEW[1] * live.TILE_PX:
        return None
    point = near if point is None else point
    zone = norway.read_zone(pic, view, point, mapdata, centre=centre) if centre is not None \
        else norway.read_zone(pic, view, point, mapdata)
    zone.at = secs
    return zone


ZONE_LOOK_WITHIN = 2.0         # seconds after the picture of the moment in which the
                               # recording is searched for a look the code under test
                               # makes elsewhere (on toward the city, beside the drop
                               # point): the recorded bot's own look there comes about
                               # half a second after its look at the drop point
# What the code's own work costs on its own clock (ReplayIO.t), whenever
# the recording happens to show the place or the selection: a refusal as
# too late (too_late) must rest on the code's time, not the recorder's.
# Proposals, read off the code (bot/norway.py) and its simulated game:
LOOK_COST = 0.4                # seconds a look elsewhere takes: zone_look clicks the
                               # minimap (look: about 0.05 s for the click, then its
                               # wait of 0.25 s), takes a picture, and up to
                               # DROP_LOOK_TRIES - 1 more, 0.1 s apart, until the
                               # minimap's box shows the view: 0.3 to 0.5 s; in the
                               # simulated game about 0.4 s (docs/norway-notes.md)
SELECT_COST = 0.25             # seconds a selection of the Dropships takes
                               # (dropships_on_key): a picture of the panel, the key,
                               # and settled: a look SETTLE_FIRST (0.06 s) after it
                               # and every SETTLE_EVERY (0.04 s) until the panel has
                               # changed, SETTLE_MOST (0.45 s) at most; the game
                               # answers a key in a tenth of a second or a little
                               # more: 0.2 to 0.3 s. Not paid when the code's own
                               # count selected them within the last second
                               # (flight_selected)


def kept(picture, most=8):
    """picture(file), with the last `most` pictures read kept (a look
    elsewhere reads the pictures that the flight's probe reads next)."""
    store = collections.OrderedDict()

    def get(file):
        if file in store:
            store.move_to_end(file)
            return store[file]
        pic = store[file] = picture(file)
        if len(store) > most:
            store.popitem(last=False)
        return pic
    return get


def first_aim(io, st, mapdata, first, city, start=None):
    """Where the code under test aims the drop again after the look made
    at launch (`first`): its own rule (norway.judge_drop) on that look,
    and a point the rule moves taken ashore toward the city (st.drop_home)
    as launch takes it. `start`: the tile point the Dropships set off
    from, if the recording says (launch gives it to the rule, which moves
    a drop on the city's own place back toward it); given only to a rule
    that takes it. ((x, y), the rule's reason in words) if that is
    REAIM or more from the drop point; None if not, for code without the
    rule (or with another judge_drop), and for a city the map does not
    name."""
    from bot import norway
    judge = getattr(norway, "judge_drop", None)
    if judge is None or not hasattr(norway, "zone_look") or not city or \
            not any(p["name"] == city for p in mapdata["places"]):
        return None
    more = {}
    try:
        sig = inspect.signature(judge)
        sig.bind(io, mapdata, st, st.drop_at, city)
        if start is not None and "start" in sig.parameters:
            more["start"] = start       # (older code's rule takes none)
    except (TypeError, ValueError):     # (another judge_drop)
        return None
    held = norway.zone_look
    norway.zone_look = lambda *a, **k: first
    try:
        out = judge(io, mapdata, st, st.drop_at, city, **more)
    finally:
        norway.zone_look = held
    st.zone_look = first
    if not (isinstance(out, tuple) and len(out) == 2):
        return None
    (qx, qy), words = out
    px, py = st.drop_at
    if (qx, qy) != (px, py) and hasattr(norway, "to_land"):
        (qx, qy), _ = norway.to_land((qx, qy), st.drop_home)
    if ((qx - px) ** 2 + (qy - py) ** 2) ** 0.5 < getattr(norway, "REAIM", 1.5):
        return None
    words, read = str(words), norway.zone_words(first)
    if words.startswith(read):
        words = words[len(read):].lstrip(": ")
    return (float(qx), float(qy)), words


def city_s_own(point, home, said, own):
    """Whether a drop's line gives the city's own place (`home`), so that
    the drop is probed there and not at the line's point, which is
    rounded to the tile: the rule for the drop zone moves a drop at the
    city's own place back the way it came, and from the rounded point it
    would move it away from the city, whichever way the rounding went.
    `said`: the line says the drop was made on the city and was not aimed
    again; the point is then the city's, rounded (Berlin's 100.5, 89 as
    "100, 89"; Romania's 153.5, 123.5 as "154, 124", 0.71 tiles off), and
    it is taken for it within the rounding, half a tile each way. Without
    those words only the code's own test says so: within `own` tiles of
    the city (norway.CITY_OWN, a circle), as the rule itself judges a
    point that came there another way (taken ashore all the way)."""
    dx, dy = abs(point[0] - home[0]), abs(point[1] - home[1])
    if said:
        return dx <= 0.5 and dy <= 0.5
    return (dx * dx + dy * dy) ** 0.5 <= own


def not_held(st, point, label):
    """In words, for the trace: a look the code under test makes away
    from the drop point (on toward the city, beside it) that the
    recording does not hold, and what the code then goes on with."""
    px, py = st.drop_at
    whose = "our allies' units" if st.last_go and st.last_go[2] == "oslo" else "Russia's men"
    city = st.last_go[0] if st.last_go else "the city"
    if label == "drop-ahead":
        what, then = f"the look on toward {city}", "the sign is not judged"
    elif label == "drop-beside":
        what, then = ("the look beside it, where the minimap shows them",
                      "none are taken to be there")
    else:
        return (f"the drop zone at {px:.0f}, {py:.0f}: the look at {point[0]:.0f}, "
                f"{point[1]:.0f} ({label or 'elsewhere'}) is not in the recording")
    return (f"the drop zone at {px:.0f}, {py:.0f}: {whose} gone from it; {what} (at "
            f"{point[0]:.0f}, {point[1]:.0f}) is not in the recording: {then}")


LANDS = ("an opening at the drop zone",)    # the reflex whose answer lands them


def too_late(io, st, reflex, look, flying):
    """Whether the code under test would refuse to act on a sign it has
    just read, as too late, and in its own words: its answer (turning
    home, waiting short of the drop point) checks once more, after its
    looks elsewhere and the selection, that the Dropships are still short
    of landing (norway.before_landing), and gives no order once they
    should be over the drop point: the drop lands. The answer itself is
    run, on the code's clock (ReplayIO.t): each of its looks elsewhere
    has cost LOOK_COST, and the selection costs SELECT_COST here, unless
    the code's own count selected them within the last second (they are
    still selected then, as norway.flight_selected takes it). Its keys
    and clicks do nothing here, and the `flying` Dropships are taken as
    the ones selected (the recording shows the recorded bot's selection,
    not this one). None if it would act, for the answer that lands them,
    and for code that never refuses (none before norway.before_landing)."""
    from bot import norway
    answer = getattr(reflex, "answer", None)
    # (the answer that lands them is never asked: its sign needs the
    # Dropships waiting (st.cycle "hold"), and the probe of a flight ends
    # at the wait that would put them there, so it cannot be reached from
    # probe_drop today; kept so that it is never run to see: it would
    # send the flight on)
    if not hasattr(norway, "before_landing") or not callable(answer) or \
            reflex.name in LANDS:
        return None
    if not (io.t - getattr(st, "drop_key_at", -1e9) <= 1.0 and getattr(st, "drop_shown", None)):
        io.t += SELECT_COST
        st.drop_shown = flying
    st.drop_key_at = io.t
    had = len(io.lines)
    try:
        done = answer(look)
    except Exception:                   # (an answer that needs the game)
        return None
    if done:
        return None
    for line in io.lines[had:]:
        if "too late" in line:
            return line[line.index("too late"):]
    return None


def probe_drops(fights, frames, picture, watch, mapdata):
    """Norway's drop reflexes over every picture of each logged drop's
    flight out, by the signs of the code under test (norway.drop_reflexes)
    with their rests: the Dropships counted on the panel the recording
    shows; the drop zone judged on the pictures that look at it (code with
    norway.read_zone: one every DROP_LOOK_EVERY seconds, as the bot looks,
    where the recorded view has the drop point in its middle), or on its
    minimap (older code). The flight is reckoned from when and where it was
    sent (the recorded U and click) to its arrival over the drop point, and
    probed from the drop's line: launch logs it once it has sent them,
    looked at the drop zone and aimed them again if that look said so, and
    its next look comes DROP_LOOK_EVERY seconds later. A drop on the city
    goes to the city's own place, which the line gives rounded
    (city_s_own). The look
    made at launch is the recorded bot's last picture of the drop point
    from before the U to the line (the code under test looks just after it
    sends them; trial 70's bot looked before); if there is none, the first
    after the line before the next look is due (the code's look shows the
    drop point for only a few tenths of a second before its line, and the
    camera stays there). The code's own rule on that look
    (norway.judge_drop) may aim the drop again: then only the pictures with
    the new point in their middle are looks at the drop zone. A drop whose
    line says it was aimed again is already where the rule put it, and its
    look at launch was at the point before: the city's place for a drop on
    the city, else the line's "tiles back" undone, or the first U's click
    on the minimap (sent_cell); the allies seen there count as the code
    counts them (norway.first_seen_there). A look
    the code makes elsewhere (on toward the city, beside the drop point) is
    the recorded bot's own look there: a picture of the next
    ZONE_LOOK_WITHIN seconds whose view has that place in its middle (a
    picture of the drop point cannot show a place DROP_AHEAD tiles on: two
    points in its middle are nearer than that); where the recording holds
    none, an eyes line says so. A drop made again ("again") is judged for
    the word it was made again for, as launch keeps it. A fire of "lost"
    ends the flight (the bot would have turned back), and so does one that
    would have held the Dropships short of the drop point or turned them
    home (the recording went on to the drop): where they would have waited
    is said with it. A sign the code would refuse to act on as too late
    (too_late: its looks elsewhere and its selections, at LOOK_COST and
    SELECT_COST each, took its own clock past the arrival) is written as
    refused, counted apart ("signs too late") and is no fire;
    the code goes on to its next reflex, and the flight's probe ends
    there: the drop lands. A line that says the rule moved the drop "N
    tiles back" and not "aimed again" may be an older bot's, which looked
    before the U at the point before the move and sent them to the moved
    one: if the recording holds a picture of that place (point_first) from
    before the U, it is the look made at launch, and the drop is not
    judged again (the move is that bot's own). A line that says the drop
    stayed where it was sent has no move (read_fights). What each look at
    the zone
    reads is said when it changes. ([(recorder seconds, words[, kind])],
    counts)."""
    from bot import norway
    counts = collections.Counter()
    if not hasattr(norway, "drop_reflexes"):
        return [], counts
    zoned = hasattr(norway, "read_zone")
    said = []
    held = getattr(norway, "zone_look", None)
    count = getattr(norway, "dropships_on_key", None)

    def counted(io_, *a, **k):
        # (the code's count of the Dropships in flight selects them: the
        # recorded panel answers at once, the code's clock pays for it)
        if isinstance(io_, ReplayIO):
            io_.t += SELECT_COST
        return count(io_, *a, **k)
    picture, last_go = kept(picture), None
    try:
        if count is not None:
            norway.dropships_on_key = counted
        for drop in fights["drops"]:
            last_go = probe_drop(drop, fights, frames, picture, watch, mapdata, zoned, said,
                                 counts, last_go)
    finally:
        if zoned:
            norway.zone_look = held
        if count is not None:
            norway.dropships_on_key = count
    return said, counts


def probe_drop(drop, fights, frames, picture, watch, mapdata, zoned, said, counts,
               last_go=None):
    """probe_drops for one drop (a line of read_fights' drops). `last_go`:
    the word the drop before was made for, as launch keeps it
    (st.last_go); this drop's is returned, for the next."""
    import types
    from bot import norway, trial
    from eyes import live
    t_line, n, x, y, key = drop[:5]
    city, why = drop[5:7] if len(drop) >= 7 else (None, None)
    aimed = len(drop) >= 8 and bool(drop[7])
    back, on_city = drop[8:10] if len(drop) >= 10 else (None, False)
    at_front = len(drop) >= 11 and bool(drop[10])
    counts["drops"] += 1
    t0, (fx, fy) = drop_sent(fights["inputs"], t_line,
                             getattr(norway, "FULL_SPOT", norway.DROP_RALLY),
                             norway.DROP_RALLY)
    # (where they set off from is known only if their U is found)
    start = (fx, fy) if _unload(fights["inputs"], t_line)[1] is not None else None
    st = norway.State()
    st.at_front = at_front              # (as launch tells the zone's rule: no move back there)

    def aim(point):
        # (the drop point, and the flight to it from where and when they
        # were sent, as launch reckons it)
        st.drop_at = point
        st.drop_arrive = t0 + ((point[0] - fx) ** 2 + (point[1] - fy) ** 2) ** 0.5 \
            / norway.DROP_SPEED
        st.cycle, st.cycle_at = "out", st.drop_arrive + norway.UNLOAD_TIME
    aim((float(x), float(y)))
    st.drop_key, st.drop_count, st.drop_sent = key or "5", n, n
    st.drop_home, st.drop_flew = (float(x), float(y)), n
    home = None
    if city and zoned:
        # (the city's place, for the look on toward it; the word, for the
        # sign that our allies' attack there has gone: a drop made again
        # keeps the word of the drop before, as launch keeps it)
        c = next((p for p in mapdata["places"] if p["name"] == city), None)
        if c is not None:
            home = st.drop_home = (c["x"] / 32, c["y"] / 32)
            if city_s_own((x, y), home, on_city and not aimed,
                          getattr(norway, "CITY_OWN", 0.5)):
                aim(home)
        st.go = (city, t_line, why)
        again = why == "again" and last_go is not None and last_go[0] == city
        st.last_go = last_go if again else st.go
    # (where the look made at launch was: the drop point; for a drop whose
    # line says the bot aimed it again, the point before, which the line
    # gives only as the new one: the city's place for a drop on the city,
    # else the line's "tiles back" undone or the first U's click)
    looked, box = st.drop_at, None
    if aimed and zoned:
        looked, box = (home, None) if on_city and home is not None else \
            point_before(st.drop_at, home, back, sent_cell(fights["inputs"], t_line))
    st.drop_most, st.drop_counted = None, -1e9
    st.drop_from, st.drop_sent_at = (fx, fy), t0
    st.drop_origin = (fx, fy)
    st.zone_looked, st.russia_most, st.russia_gone = -1e9, 0, 0
    io = ReplayIO()
    refl = norway.drop_reflexes(io, st, mapdata)
    rested, read, told = {}, None, set()

    def allies(zone):
        # (the allies the drop is made with, seen in a look, as the code counts them)
        return norway.drop_allies(st.last_go, zone) if hasattr(norway, "drop_allies") \
            else zone.brown

    def elsewhere(io_, st_, m_, point, label="", keep=False, **k):
        # (a look the code under test makes away from the drop point: the
        # picture now shown if it has the place in its middle, else the
        # recorded bot's own look there, the first picture of the next
        # ZONE_LOOK_WITHIN seconds whose view has it. That picture says
        # what is seen; when the code's look is done is the code's own
        # affair: its clock goes on by LOOK_COST, wherever in those
        # seconds the recorded bot happened to look, and whether or not
        # it did)
        centre = k.get("centre")
        io_.t += LOOK_COST
        if io_.pic is not None:
            zone = zone_seen(io_.pic, point, m_, io_.t, centre)
            if zone is not None:
                return zone
        for frame in frames:
            secs = frame["seconds"]
            if io_.seen < secs <= io_.seen + ZONE_LOOK_WITHIN:
                pic = picture(frame["files"][0])
                zone = zone_seen(pic, point, m_, io_.t, centre) if pic is not None else None
                if zone is not None:
                    io_.seen, io_.pic = secs, pic
                    return zone
        counts["looks not in the recording"] += 1
        if label not in told:
            told.add(label)
            said.append((io_.seen, not_held(st_, point, label), "eyes"))
        return None

    def launch_looks(when, looked=looked, box=box):
        # (the pictures of the place the look made at launch was at, whose
        # recorder seconds are `when`)
        for frame in frames:
            secs = frame["seconds"]
            if when(secs):
                pic = picture(frame["files"][0])
                zone = zone_seen(pic, looked, mapdata, secs, box=box) \
                    if pic is not None else None
                if zone is not None:
                    yield zone

    if zoned:
        norway.zone_look = elsewhere
        counts["drop zone looks"] += 0
        # (the look made at launch: the recorded bot's last picture of the
        # drop point from before the U to the line; if there is none, the
        # first after the line, before the next look is due: the code's
        # look shows the drop point only from about half a second after the
        # U's click to its line, and the recorder takes a picture every half
        # second, but the camera stays there until the next look)
        first, before = None, False
        if back and not aimed:
            # (a line that says "tiles back" and not "aimed again": an older
            # bot's, if a picture from before the U shows the point before
            # the move; that bot's look, and its move)
            was, wbox = point_first(st.drop_at, home, back,
                                    sent_cell(fights["inputs"], t_line))
            if was is not None:
                for zone in launch_looks(lambda s: t0 - DROP_SENT_WITHIN <= s <= t0,
                                         was, wbox):
                    first, before = zone, True
        if first is None and (looked is not None or box is not None):
            for zone in launch_looks(lambda s: t0 - DROP_SENT_WITHIN <= s <= t_line):
                first = zone
            if first is None:
                first = next(launch_looks(
                    lambda s: t_line < s < t_line + norway.DROP_LOOK_EVERY), None)
        if first is not None:
            counts["drop zone looks"] += 1
            st.zone_look = first
            read = norway.zone_words(first)
            lx, ly = getattr(first, "point", None) or st.drop_at
            said.append((first.at, f"the drop zone at {lx:.0f}, {ly:.0f}, looked at "
                                   + ("before" if before else "as") + f" they were sent: {read}",
                         "eyes"))
            if before:
                read = None             # (the first look at the moved point is said)
                said.append((first.at, f"the drop zone at {lx:.0f}, {ly:.0f}: moved {back} "
                                       f"tiles back to {x}, {y} before they were sent, as the "
                                       f"bot's line says", "eyes"))
            elif aimed:
                read = None             # (the first look at the new point is said)
                said.append((first.at, f"the drop zone at {lx:.0f}, {ly:.0f}: aimed again to "
                                       f"{x}, {y}, as the bot's line says", "eyes"))
            else:
                moved = first_aim(io, st, mapdata, first, city, start)
                if moved is not None:
                    (qx, qy), because = moved
                    aim((qx, qy))
                    read = None
                    said.append((first.at, f"the drop zone at {lx:.0f}, {ly:.0f}: aimed again "
                                           f"to {qx:.0f}, {qy:.0f} ({because})", "eyes"))
            # (the allies that look saw are their attack, if it took in the
            # place the drop goes to)
            st.russia_most = norway.first_seen_there(st) \
                if hasattr(norway, "first_seen_there") else first.brown
        st.zone_looked = t_line         # (as launch leaves it: the next look in
                                        # DROP_LOOK_EVERY seconds)
    st.go = None
    for frame in frames:
        secs = frame["seconds"]
        if not t_line <= secs < st.drop_arrive:
            continue
        pic = picture(frame["files"][0])
        if pic is None:
            continue
        counts["probed pictures"] += 1
        io.t, io.pic, io.seen = secs, pic, secs
        zone = None
        if zoned and secs - st.zone_looked >= norway.DROP_LOOK_EVERY:
            zone = zone_seen(pic, st.drop_at, mapdata, secs)
            if zone is not None:
                counts["drop zone looks"] += 1
                st.zone_looked, st.zone_look = secs, zone
                st.russia_most = max(st.russia_most, allies(zone))
                words = norway.zone_words(zone)
                if words != read:
                    read = words
                    said.append((secs, f"the drop zone at {st.drop_at[0]:.0f}, "
                                       f"{st.drop_at[1]:.0f}: {words}", "eyes"))
        look = types.SimpleNamespace(at=secs, now=secs, watch=watch, picture=pic,
                                     all_guns=[], his=(), flying=True, zone=zone)
        fired, lands = None, False
        # (a panel that shows no Dropship is what the recorded bot had
        # selected, not what the code under test would have: no loss)
        st.drop_none = 0
        for r in refl.reflexes:
            if secs - rested.get(r.name, -1e9) < r.rest:
                continue
            words = r.sign(look)
            if words:
                late = too_late(io, st, r, look, getattr(st, "drop_last", None) or n)
                if late:
                    # (refused: no fire, no rest, and the next reflex is
                    # tried, as the code does)
                    lands = True
                    counts["signs too late"] += 1
                    said.append((secs, f"{r.name}: {words}; refused: {late}", "reflex"))
                    continue
                rested[r.name], fired = secs, r.name
                counts["reflex " + r.name] += 1
                if r.name == "the drop zone not safe" and hasattr(norway, "hold_point"):
                    # (where the code under test would have had them wait)
                    his = [live.from_drawn(c, r_) for c, r_ in
                           trial.enemy_units_px(watch, pic, mapdata)]
                    guns, _ = trial.guns_standing(watch, pic, mapdata)
                    qx, qy = norway.hold_point(st.drop_at, (fx, fy), his, guns)
                    words += f"; they would wait at {qx:.0f}, {qy:.0f}"
                said.append((secs, f"{r.name}: {words}"))
                break
        if lands or (fired is not None and fired not in LANDS):
            break                   # (the bot would have turned back, or waited;
                                    # or they are over the drop point: it lands)
    return st.last_go


def _work(job):
    code, name, path, keep_log = job
    if code not in sys.path:
        sys.path.insert(0, code)
    try:
        return name, bench_one(name, path, keep_log)
    except Exception as e:              # one bad recording stops nothing
        return name, ([f"# {name}: the bench failed ({type(e).__name__}: {e})"],
                      collections.Counter(failed=1))


# ------------------------------------------------------------ run, diff, compare
def run(root, out, only=(), jobs=None, code=REPO, keep_log=True):
    """Every recording through the bench; a trace file each in `out`."""
    from multiprocessing import get_context
    os.makedirs(out, exist_ok=True)
    work = [(code, name, path, keep_log) for name, path in recordings(root, only)]
    began = time.time()
    totals = collections.Counter()
    with get_context("spawn").Pool(jobs or os.cpu_count()) as pool:
        for name, (lines, stats) in pool.imap_unordered(_work, work):
            with open(os.path.join(out, name + ".txt"), "w") as f:
                f.write("\n".join(lines) + "\n")
            totals.update({k: v for k, v in stats.items() if isinstance(v, int)})
            print(f"{name:10s} {stats.get('looks', 0):5d} looks, "
                  f"{stats.get('ms a look', 0):5.1f} ms a look, {stats.get('seconds', 0):6.1f} s"
                  + ("  FAILED" if stats.get("failed") else ""), flush=True)
    print(f"{len(work)} recordings, {totals['pictures']} pictures, {totals['looks']} looks "
          f"in {time.time() - began:.0f} s")
    return out


def _only_in(a, b):
    """The lines of `a` that `b` does not have (as many times as `a`
    has them more), in `a`'s order."""
    spare = collections.Counter(a) - collections.Counter(b)
    out = []
    for line in a:
        if spare[line] > 0:
            spare[line] -= 1
            out.append(line)
    return out


def _lines(path):
    with open(path) as f:
        return [l.rstrip("\n") for l in f if not l.startswith("#")]


def kind_of(line):
    parts = line.split()
    return parts[1] if len(parts) > 1 and parts[1] in KINDS else "?"


def diff(old, new, show=8, write=True):
    """What changed between two runs of the bench, recording by
    recording: the lines gone and the lines new, by kind. Returns
    {name: (gone, new)}."""
    out = {}
    names = sorted({f[:-4] for f in os.listdir(old) if f.endswith(".txt")} &
                   {f[:-4] for f in os.listdir(new) if f.endswith(".txt")})
    for name in names:
        a, b = _lines(os.path.join(old, name + ".txt")), _lines(os.path.join(new, name + ".txt"))
        out[name] = (_only_in(a, b), _only_in(b, a))
        gone, came = out[name]
        if write and (gone or came):
            with open(os.path.join(new, name + ".diff"), "w") as f:
                f.writelines(difflib.unified_diff([l + "\n" for l in a], [l + "\n" for l in b],
                                                  f"{name} (old)", f"{name} (new)", n=1))
    changed = {k: v for k, v in out.items() if v[0] or v[1]}
    print(f"{len(names)} recordings compared; {len(changed)} changed")
    for name, (gone, came) in sorted(changed.items()):
        print(f"\n{name}: {len(gone)} lines gone, {len(came)} new")
        for kind in KINDS:
            g = [l for l in gone if kind_of(l) == kind]
            c = [l for l in came if kind_of(l) == kind]
            if not g and not c:
                continue
            print(f"  {kind}: {len(g)} gone, {len(c)} new")
            if kind == "line":
                continue                # (the board's counts: in the .diff file)
            for label, group in (("-", g), ("+", c)):
                for l in group[:show]:
                    print(f"    {label} {l[:160]}")
                if len(group) > show:
                    print(f"    {label} ... and {len(group) - show} more")
    return out


def compare(root, base, out, only=(), jobs=None, keep_log=True):
    """The recordings through the code at `base` (a git revision) and
    through the code as it is now, and what changed."""
    tmp = tempfile.mkdtemp(prefix="bench-")
    tree = os.path.join(tmp, "base")
    subprocess.run(["git", "-C", REPO, "worktree", "add", "--detach", tree, base],
                   check=True, capture_output=True)
    try:
        print(f"the code at {base}:")
        run(root, os.path.join(out, "old"), only, jobs, tree, keep_log)
        print("the code as it is now:")
        run(root, os.path.join(out, "new"), only, jobs, REPO, keep_log)
    finally:
        subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force", tree],
                       capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    return diff(os.path.join(out, "old"), os.path.join(out, "new"))


# ------------------------------------------------------------ the hands
INPUT = re.compile(r"^(key |click |drag |typed )")


def hands(path):
    """How quick the bot's hands were in one game, from its log: the
    inputs a minute; the gaps between them (time in gaps of a second or
    more: looking or waiting); in each dogfight the orders (a click for
    each fleet key, a moment apart, is one) and the gaps between them;
    the switch from sending a hit to the first order of the air; and
    what the air report says of finding the fleet. Lines of text."""
    log = os.path.join(path, "log.txt")
    if not os.path.isfile(log):
        return ["no log"]
    stamp = re.compile(r"^\s*(\d+\.\d+)\s{2}(.*)$")
    rows, found = [], []
    with open(log, errors="replace") as f:
        for raw in f:
            m = stamp.match(raw.rstrip("\n"))
            if m:
                rows.append((float(m.group(1)), m.group(2)))
            elif raw.startswith("* Fleet found by Ctrl+C"):
                found.append(raw.strip()[2:])  # (a line of the air report)
    inputs = [(t, x) for t, x in rows if INPUT.match(x)]
    if len(inputs) < 2:
        return ["too few inputs"]
    total = rows[-1][0] - rows[0][0]
    gaps = [b[0] - a[0] for a, b in zip(inputs, inputs[1:])]
    bins = [("under 0.2 s", 0, 0.2), ("0.2 to 0.4", 0.2, 0.4), ("0.4 to 1", 0.4, 1),
            ("1 to 3", 1, 3), ("3 or more", 3, 1e9)]
    out = [f"{len(inputs)} inputs in {total / 60:.1f} min ({len(inputs) / total * 60:.0f} a minute); "
           "gaps " + ", ".join(f"{name}: {sum(1 for g in gaps if lo <= g < hi)}"
                               for name, lo, hi in bins)
           + f"; time in gaps of a second or more: {sum(g for g in gaps if g >= 1) / total:.0%}"]
    # the dogfights (from "-> fighting" to "dogfight: N orders in M s")
    orders = []
    for i, (t, x) in enumerate(inputs):
        attack = x.startswith("click left") and i and inputs[i - 1][1] == "key a" \
            and t - inputs[i - 1][0] < 0.3
        if x.startswith("click right") or attack:
            if not orders or t - orders[-1] > 0.3:
                orders.append(t)        # (the second key's click: the same order)
    start = None
    for t, x in rows:
        if "-> fighting" in x:
            start = t
        elif x.startswith("dogfight:") and " orders in " in x and start is not None:
            o = [u for u in orders if start <= u <= t]
            g = [b - a for a, b in zip(o, o[1:])]
            long_ = [d for d in g if d >= 1]
            out.append(f"dogfight at {start:6.0f} s, {t - start:3.0f} s: {len(o)} orders"
                       + (f", {sorted(g)[len(g) // 2]:.2f} s apart in the middle" if g else "")
                       + f"; {len(long_)} gaps of a second or more ({sum(long_):.0f} s)")
            start = None
    # the switch from the ground to the air
    for t, x in rows:
        if x.startswith("hit: ") and "now the air" in x:
            first = next((u for u in orders if u > t), None)
            if first is not None and first - t < 30:
                out.append(f"switch to the air at {t:6.0f} s: first order of the air "
                           f"{first - t:.2f} s later")
    if found:
        out.append(found[-1])
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="what", required=True)
    for what in ("run", "compare"):
        s = sub.add_parser(what)
        s.add_argument("recordings")
        s.add_argument("--out", default=None)
        s.add_argument("--only", nargs="*", default=())
        s.add_argument("--jobs", type=int, default=None)
        s.add_argument("--no-log", action="store_true")
        if what == "compare":
            s.add_argument("--base", required=True)
    d = sub.add_parser("diff")
    d.add_argument("old")
    d.add_argument("new")
    h = sub.add_parser("hands")
    h.add_argument("recordings")
    h.add_argument("--only", nargs="*", default=())
    a = p.parse_args(argv)
    if a.what == "diff":
        diff(a.old, a.new)
        return
    if a.what == "hands":
        for name, path in sorted(recordings(a.recordings, a.only)):
            lines = hands(path)
            if lines in (["no log"], ["too few inputs"]):
                continue
            print(f"{name}:")
            for line in lines:
                print(f"  {line}")
        return
    out = a.out or os.path.join(a.recordings, "bench", time.strftime("%Y%m%d-%H%M%S"))
    if a.what == "run":
        run(a.recordings, out, a.only, a.jobs, REPO, not a.no_log)
        print(f"traces in {out}")
    else:
        compare(a.recordings, a.base, out, a.only, a.jobs, not a.no_log)
        print(f"traces and differences in {out}")


if __name__ == "__main__":
    main()
