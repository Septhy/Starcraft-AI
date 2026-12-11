"""Norway's air: the fighters get a control of their own.

The owner, 11 December 2026, asked whether the fighters should go with
a retake of Finland: "No - it needs to control its air similar to
Russia. Its air has its own priorities and tasks." And: "Norway air
should generally support, teals air fleet but only if its air is in
proximity around Norway's terriority. Players should be also to call
air support for it similar to russia. Norway air priorities are to
escort dropships (when drop locations are far away: like france, or
spain areas)".

What the air is: the map's "Standard Fighter", a Wraith. Four come to
the camp with the "New Army" (2:31 on the clock), two more every round
by Sweden's Heavy Industry while Norway holds it (data/schedule.json).
Until now they stood where the map put them.

What is done here, as one job ("air") under Norway's chooser, in short
turns:

- The fighters are put on a key of their own, by eye: a look at the
  place the map gives them, a box round units of ours seen there, every
  small picture named, the fighters kept (a Ctrl+click on a fighter's
  picture), and onto the key. A box that held no fighter is remembered.
- The fleet's place is asked of the game: the key, one fighter's
  picture clicked, Ctrl+C, the view read off the minimap (bot/air.py,
  as Russia's Scouts are found).
- Its tasks, in TASKS' order: the escort of a far drop (ahead of the
  Dropships on their way); a player's call ("@N bring air", "@N air
  <city>", "@N air back"); the UK's air while that is near Norway's
  territory; else home, north of the camp.
- Whatever it does, a fight is taken when the trade is ours and left
  when it is not (bot/air.py, bot/trade.py: the owner's rulings for
  Russia's air hold here too), asked at every look at the fleet.

Nothing of this has been played live. Every number is a proposal until
the owner confirms it.
"""
import re

from eyes import foes, live
from bot import air as fleets
from bot import norway as nw
from bot import schedule as timetable
from bot import trial

T = nw.T
MAP_NAME = "Standard Fighter"  # the map's name of Norway's fighter (a Wraith)
KIND = "wraith"                # its numbers in bot/trade.py
PICTURE = "fighter"            # its small picture's name (live.frame_kinds)
FOCUS = ("messerschmitt", "battlecruiser", "marine")   # what the fighters shoot
                               # first, as Russia's Scouts do (trial.FOCUS_ORDER)
TASKS = ("escort", "call", "support")   # the tasks in their order of priority.
                               # The owner gave the escort as the priority and
                               # the UK's air as what it generally does; a
                               # player's call is put between them here, as an
                               # ally's order overrides Russia's own plans (a
                               # proposal: for the owner to say)

# ------------------------------------------------------------ when and where
AIR_FROM = 300                 # clock seconds (5:00) before which the fighters are
                               # left alone: the landings, the depots and the
                               # mines have the hands until then (trials 72 to
                               # 74: the mines were over at 4:11, 4:25 and
                               # 5:03; no drop left before 5:36)
CAMP_FREE = ("mines", "done")  # the stages of the mines in which nobody is
                               # being picked at the camp, where the fighters
                               # stand among the Vultures
HOME = (nw.CAMP[0], nw.CAMP[1] - 9.0)   # tile point where the fleet waits: nine
                               # tiles north of the camp, out of the views in
                               # which the gatherings look for men (the camp's
                               # reaches five tiles up; a fighter's orange is
                               # seen as a man's)
ESCORT_FAR = 95                # tiles from the Dropships' field (nw.DROP_RALLY)
                               # to the drop point from which a drop is far and
                               # is escorted. By the map's distances: Oslo 69,
                               # Berlin 78, Prague 80, Munich 87, Romania 90
                               # and Amsterdam 91 are not far; Frankfurt 97,
                               # Serbia 103, Cologne 106, Venice 109, Belgium
                               # 115, London 115, Paris 134, Madrid 173 are
ESCORT_LEAD = 6                # tiles ahead of the Dropships, on their way, the
                               # fighters are to be at the next turn with them
                               # (they fly a fifth faster, so they cannot run
                               # far ahead: they are sent to where the
                               # Dropships will be by then, and this much on)
SHORT = 12                     # tiles short of a place the fleet waits when the
                               # trade there is not ours (a fight is reckoned
                               # within fleets.ENGAGE and a unit's own reach)
NORWAY_AIR = (60, 0, 165, 62)  # tiles (left, top, right, bottom): "around
                               # Norway's territory". Norway, Sweden, Finland
                               # and Murmansk with the sea round them: from
                               # Shetland's east side to Leningrad's
                               # longitude, the map's north edge down to eight
                               # tiles south of Oslo (Denmark, at 70, is out)
UK_SLOT = 2                    # teal
UK_EVERY = 2.0                 # seconds between two readings of the UK's colour
UK_APART = 10.0                # seconds at most between the two readings that
                               # are compared (what moved between them flies,
                               # or walks)
UK_AIR_PX = 4                  # minimap pixels of the UK's, over the sea or
                               # moving, that make an air fleet (a Wraith is
                               # one or two)
UK_FRESH = 30.0                # seconds a sighting of it counts
UK_BESIDE = 5                  # tiles on the home side of the UK's air the
                               # fleet flies (Russia's fleet stays five behind
                               # an ally's: trial.FLEET_BEHIND)
ALLIES_MOST = 12               # of the UK's seen beside the fleet, at most this
                               # many are reckoned in a fight (as Wraiths)

# ------------------------------------------------------------ the hands
TAKE_BOXES = 1                 # boxes in one turn at a place the map gives
                               # fighters (a box, its reading and the keying
                               # take about a second; what is left is boxed at
                               # the next turn, TAKE_NEXT later)
TAKE_NEXT = 2.0                # seconds to that turn
BOX_FIGHTERS = 6               # units seen that one box is drawn round at most
                               # (a selection holds twelve: a box round many
                               # may take twelve men and no fighter)
SOURCE_REACH = 9.0             # tiles round such a place in which units of ours
                               # seen are boxed
LEFT_FOR = 90.0                # seconds a box that held no fighter is left alone
LEFT_REACH = 1.5               # tiles round its men
TAKE_AGAIN = 120.0             # seconds before a place that showed no fighter is
                               # looked at again while the key holds none
ROUND_WAIT = 6.0               # seconds after a tax before the round's fighters
                               # are looked for
KEY_RETRY = 20.0               # seconds before a free key is looked for again
EMPTY_LOOKS = 3                # readings of the key in a row that showed no
                               # fighter: it holds none (every one is lost)
FIND_WAIT = 0.1                # seconds after Ctrl+C before the view is read
FIND_LOOKS = 3                 # pictures for it at most, 0.1 s apart
FOUND_REACH = 130              # screen pixels round fleets.CENTRED_AT in which
                               # the picked fighter's orange must show
IDLE_EVERY = 15.0              # seconds between turns with the fleet at home
TURN_EVERY = {"escort": 2.5, "call": 4.0, "support": 5.0, "home": 6.0}
                               # seconds between turns by task, the fleet under way
FIGHT_EVERY = 1.5              # and with his units by the fleet at the last look
FIGHT_EVERY_DROP = 3.0         # the same while the Dropships are out: their own
                               # looks and orders come first (a look at the
                               # fleet and an order take about a second)
LOOK_EVERY = 6.0               # seconds between looks at the fleet while it is
                               # under way with nothing of his seen (between
                               # them it is only ordered on: a key and a click)
MOVE_LEAST = 3                 # tiles the goal must have moved for a new order
ORDER_AGAIN = 12.0             # seconds after which the same order is given again
ARRIVED = 4                    # tiles from the goal: there
BACK = 6                       # tiles of a step back (Russia's: trial.TRADE_BACK)
FIGHTER_SPEED = 4.8            # tiles a second (the map: 6.67 against the
                               # Dropship's 5.47, which flies nw.DROP_SPEED)
ZONE_FRESH = 20.0              # seconds a look at a place counts for the trade there
CALL_LOOK_EVERY = 10.0         # seconds between looks at a place the fleet is
                               # called to, while it is on its way
PING_WAIT = trial.PING_WAIT    # seconds a ping is waited for (as Russia's)

# ------------------------------------------------------------ the chat
AIR_BACK = re.compile(r"@\s*n\s+(?:(?:return|recall)\s+(?:the\s+|your\s+)?air|"
                      r"air\s+(?:back|home|return))\b", re.I)
AIR_CALL = re.compile(r"@\s*n\s+(?:(?:bring|send|need)\s+(?:the\s+|your\s+)?air|air)\b"
                      r"(?:\s+support)?(?:\s+(?:to|at|over|for))?\s*(.*)", re.I)
PING_WORDS = ("", "me", "here", "us", "ping", "my ping", "the ping", "now", "please")


class Air:
    """What Norway knows of its fighters."""

    def __init__(self):
        self.key = None                 # their number key
        self.count = 0                  # fighters the key showed at its last reading
        self.most = 0                   # the most it ever showed
        self.lost = 0                   # fewer at a reading than at the one before, summed
        self.unread = 0                 # readings running that showed no fighter
        self.alone = None               # the panel with the last fighter alone on it
        self.next = -1e9                # when the job's next turn is due
        self.looked = {}                # place -> when it was last looked at for fighters
        self.rounds = {}                # place -> the round whose fighters were looked for
        self.left = []                  # (tile x, tile y, until): no fighter in a box here
        self.more = set()               # places with units seen and not boxed yet
        self.task = ("home",)           # what the fleet is doing
        self.at = None                  # where it was last found (tiles), and when
        self.found_at = -1e9
        self.looked_at = -1e9           # the last look at the fleet
        self.ordered = None             # where it was last sent (tiles), when, how
        self.ordered_at = -1e9
        self.how = None
        self.near = False               # his units by the fleet at the last look
        self.fighting = False           # sent at him at the last look
        self.bad = 0                    # looks running with the trade against us
        self.hold_until = -1e9          # after a step back: no order on before then
        self.call = None                # a player's call: {"at", "name", "since"}
        self.ping = None                # a ping asked for: {"since", "base", "at"}
        self.uk = None                  # (tile point of the UK's air, when, its pixels)
        self.uk_px = None               # (the UK's minimap pixels, when) at the last reading
        self.zone = None                # (place, trade, words, when): the look at a
                                        # place it is called to
        self.short = False              # held short of its goal: the trade there
        self.said = set()               # lines of the log said once
        self.escorts = self.fights = self.backs = self.finds = self.misses = 0


def air_of(st):
    """Norway's fighters' own state (kept on Norway's)."""
    a = getattr(st, "air", None)
    if a is None:
        a = st.air = Air()
    return a


def once(io, a, key, text):
    """A line of the log said once for the same matter."""
    if key not in a.said:
        a.said.add(key)
        io.log("norway air: " + text)


def clock_now(io, st, t0=None):
    """The clock at the bottom (seconds)."""
    if st.clock is not None:
        return st.clock.time()
    return io.now() - (t0 or 0.0)


_sources = None


def sources():
    """Where the map gives Norway fighters (data/schedule.json): (tile
    point, the place's name, the game second they come, every round?).
    Those given to Norway by name at a time (the camp), and those given
    every round to whoever holds a Heavy Industry (Sweden's)."""
    global _sources
    if _sources is None:
        out = []
        try:
            entries = timetable.load()
        except (OSError, ValueError):
            entries = []
        for e in entries:
            if not e.get("xy") or not any(u[1] == MAP_NAME for u in e.get("units", ())):
                continue
            at = (e["xy"][0] / T, e["xy"][1] / T)
            if e.get("side") == int(nw.SLOT) and e.get("at") is not None \
                    and not e.get("rounds"):
                out.append((at, e.get("place") or "the camp", float(e["at"]), False))
            elif e.get("side") is None and e.get("rounds"):
                out.append((at, e.get("place") or "a factory",
                            float(timetable.ROUND_MARK), True))
        _sources = out
    return _sources


def far(point):
    """Whether a drop point (tiles) is far: the escort's test."""
    return point is not None and \
        ((point[0] - nw.DROP_RALLY[0]) ** 2 + (point[1] - nw.DROP_RALLY[1]) ** 2) ** 0.5 \
        >= ESCORT_FAR


def in_area(point, area=NORWAY_AIR):
    return area[0] <= point[0] <= area[2] and area[1] <= point[1] <= area[3]


def toward(a, b, tiles):
    """The tile point `tiles` from a toward b (b itself if it is nearer)."""
    x, y = trial.toward((a[0] * T, a[1] * T), (b[0] * T, b[1] * T), tiles)
    return x / T, y / T


def apart(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


# ------------------------------------------------------------ the key
def pick_key(st):
    """A number key for the fighters: the Shetland Dropship's once
    Shetland is over (it is not pressed again); else a spare one that is
    neither the army's nor wanted by the Dropships, the Vultures or the
    flight. None if there is none yet."""
    if st.ship_stage == "done":
        return nw.SHIP_KEY
    taken = [st.drop_key, st.vulture_key, st.flight_key, st.spare_flight]
    if st.spare_flight is None:
        taken.append(nw.flight_spare(st))       # (left for the flight)
    key = nw.spare_key(st, [k for k in taken if k])
    return key if key not in nw.ARMY_KEYS else None


def held_key(st):
    """The fighters' key, for those who give out spare keys (nw.spare_key)."""
    a = getattr(st, "air", None)
    return a.key if a is not None else None


def not_dropships(st):
    """Something else than the Dropships is selected from here on: their
    orders must select them afresh (nw.flight_selected)."""
    st.drop_key_at = -1e9


def fleet_selected(io, st, a, label="air-key"):
    """The fighters' key pressed, and how many fighters the panel shows
    once it shows them (the game answers a key a little late): every
    small picture a fighter (one the eyes cannot name among them is the
    game's note over a picture), or one unit alone that can move and
    attack. A key that shows strangers among the fighters is put right
    (the fighters kept and keyed again). None when it cannot be told (a
    key that holds nothing leaves the old selection as it was); the key
    counts as empty after EMPTY_LOOKS such readings running.
    (how many, the picture)."""
    before = nw.panel_of(io.shot(label, keep=False))
    io.key(a.key)
    not_dropships(st)
    pic = nw.settled(io, before, label)
    n = live.frames_shown(pic)
    count = None
    if n >= 2:
        kinds = live.frame_kinds(pic, n)
        if PICTURE in kinds and all(k in (PICTURE, None) for k in kinds):
            count = n
        elif PICTURE in kinds:
            count = only_fighters(io, pic, n, kinds, label)
            if count:
                io.combo("ctrl", a.key)
                io.log(f"norway air: key {a.key} held others than fighters: "
                       f"the {count} fighter{'' if count == 1 else 's'} keyed again")
    else:
        shown = nw.panel_of(pic)
        alone = live.move_shown(pic) and live.attack_shown(pic) and \
            not live.scv_selected(pic)
        same = not nw.panel_differs(before, shown)
        if alone and (not same or (a.count == 1 and a.alone is not None and
                                   not nw.panel_differs(a.alone, shown))):
            a.alone, count = shown, 1
    if count:
        if count < a.count:
            a.lost += a.count - count
            io.log(f"norway air: {count} fighter{'' if count == 1 else 's'} on key "
                   f"{a.key}, {a.count - count} fewer than at the last count")
        a.count, a.unread = count, 0
        a.most = max(a.most, count)
        return count, pic
    a.unread += 1
    if a.unread >= EMPTY_LOOKS and a.count:
        io.log(f"norway air: key {a.key} showed no fighter {a.unread} times "
               f"running: none is left on it ({a.count} at the last count)")
        a.lost += a.count
        a.count = 0
    return (0 if a.unread >= EMPTY_LOOKS else None), pic


def only_fighters(io, pic, n, kinds, label):
    """A selection cut down to its fighters by a Ctrl+click on a
    fighter's small picture (it keeps his kind), read again once the
    panel shows it. How many fighters are then selected and nothing
    else; 0 if the panel does not show that."""
    want = kinds.count(PICTURE)
    if want == n:
        return n
    before = nw.panel_of(pic)
    nw.frame_click(io, kinds.index(PICTURE), n, held="ctrl")
    after = nw.settled(io, before, label)
    m = live.frames_shown(after)
    if m >= 2:
        named = live.frame_kinds(after, m)
        return m if PICTURE in named and all(k in (PICTURE, None) for k in named) else 0
    # one fighter was in it: alone now (its large picture cannot be named;
    # it was picked by its own small picture, which was)
    alone = live.move_shown(after) and live.attack_shown(after) and \
        nw.panel_differs(before, nw.panel_of(after))
    return 1 if want == 1 and alone else 0


def joined(io, a, point, label="air-join"):
    """One unit alone in a box shows no small picture and cannot be
    named. With fighters on the key already it is shown beside them: the
    key, a Shift+click on the unit where it was seen, and the panel read
    once it shows the new selection. One more picture than the key had,
    every one a fighter: it is one, and the selection is the key's
    fighters and it (1). Anything else (the click missed, took a
    fighter of the key's out, or the unit is no fighter): 0, and the key
    is left as it was."""
    before = nw.panel_of(io.shot(label, keep=False))
    io.key(a.key)
    pic = nw.settled(io, before, label)
    n = live.frames_shown(pic)
    if n >= 2:
        kinds = live.frame_kinds(pic, n)
        have = n if PICTURE in kinds and all(k in (PICTURE, None) for k in kinds) else 0
    else:
        have = 1 if live.move_shown(pic) and live.attack_shown(pic) else 0
    if not have or have >= 12:
        return 0
    io.click_with("shift", int(point[0]), int(point[1]))
    after = nw.settled(io, nw.panel_of(pic), label)
    m = live.frames_shown(after)
    named = live.frame_kinds(after, m) if m >= 2 else []
    return 1 if m == have + 1 and PICTURE in named and \
        all(k in (PICTURE, None) for k in named) else 0


# ------------------------------------------------------------ taking them
def left_out(a, tile, now):
    return any(abs(tile[0] - x) <= LEFT_REACH and abs(tile[1] - y) <= LEFT_REACH
               for x, y, until in a.left if until > now)


def source_due(io, st, a, watch, picture, clock, now):
    """The next place the map gives fighters that is worth a look now,
    or None: the camp once they are out (again every TAKE_AGAIN while
    the key holds none); a round's place after each tax, when Norway's
    colour shows there on the minimap."""
    for at, name, since, rounds in sources():
        game = clock * trial.COUNTDOWN_RATE
        if game < since:
            continue
        last = a.looked.get(at, -1e9)
        if at in a.more:                # (the rest of what was seen there)
            return at, name, (timetable.round_of(clock) if rounds else None)
        if rounds:
            this = timetable.round_of(clock)
            passed = clock - timetable.clock_of(timetable.ROUND_MARK +
                                                this * timetable.ROUND)
            if this < 0 or passed < ROUND_WAIT or a.rounds.get(at) == this:
                continue
            if not ours_by(watch, picture, at):
                continue
            return at, name, this
        if last < 0 or (not a.count and now - last >= TAKE_AGAIN):
            return at, name, None
    return None


def ours_by(watch, picture, at, reach=3):
    """Whether Norway's colour shows on the minimap by a tile point (when
    that cannot be told, it is taken to)."""
    if watch is None or picture is None or not hasattr(watch, "units"):
        return True
    try:
        units = watch.units(picture)
    except Exception:
        return True
    if units is None:
        return True
    c, r = (int(v) for v in live.to_drawn(at[0] * T, at[1] * T))
    return any((c + i, r + j) in units for i in range(-reach, reach + 1)
               for j in range(-reach, reach + 1))


def take(io, st, mapdata, a, source, now):
    """One look at a place the map gives fighters, and the fighters seen
    there put on their key: a box only round units of ours seen
    (nw.our_men, nw.boxes_for), the screen read once it shows what the
    box took (nw.boxed), every small picture named, the fighters kept
    (only_fighters) and added to the key. A box that held no fighter is
    remembered and left alone for LEFT_FOR; one unit alone cannot be
    named by itself: it is named beside the key's fighters (joined), and
    left while the key holds none. TAKE_BOXES boxes a turn; a place with
    more bodies seen is looked at again at the next turn. How many
    fighters were added; None if the place could not be looked at (it is
    tried again)."""
    at, name, this = source
    nw.clear_modes(io)
    view = nw.look(io, at[0], at[1])
    not_dropships(st)
    pic = None
    for _ in range(nw.DROP_LOOK_TRIES):
        pic = io.shot("air-take", keep=False)
        if pic is not None and nw.view_is(pic, view):
            break
        io.sleep(0.1)
    if pic is None or live.unreadable(pic) or live.window_open(pic) or \
            not nw.view_is(pic, view):
        return None
    a.looked[at] = now
    points = []
    for p in nw.our_men(st, pic, view):
        tile = nw.tile_at(p[0], p[1], view)
        if apart(tile, at) <= SOURCE_REACH and not left_out(a, tile, now):
            points.append(p)
    a.left = [l for l in a.left if l[2] > now]
    a.more.discard(at)
    if not points:
        if this is not None:
            a.rounds[at] = this
        return 0
    middle = live.tile_xy(at[0], at[1], view)
    boxes = sorted(nw.bodies_for(points, per=BOX_FIGHTERS),
                   key=lambda body: min((p[0] - middle[0]) ** 2 + (p[1] - middle[1]) ** 2
                                        for p in body))
    got, held, before = 0, [], nw.panel_of(pic)
    for k, body in enumerate(boxes[:TAKE_BOXES]):
        if k and nw.cut_here(io, st):
            break
        shown = nw.boxed(io, nw.box_round(body), before, "air-box")
        before = nw.panel_of(shown)
        n = live.frames_shown(shown)
        kinds = live.frame_kinds(shown, n) if n >= 2 else []
        f = only_fighters(io, shown, n, kinds, "air-box") if PICTURE in kinds else 0
        held.append(", ".join(f"{kinds.count(k)} {k or 'unknown'}"
                              for k in sorted(set(kinds), key=str)) or "one unit or none")
        alone = not f and n < 2 and len(body) == 1 and (a.count or got) and \
            live.move_shown(shown) and live.attack_shown(shown) and \
            not live.scv_selected(shown)
        if alone and joined(io, a, body[0]):
            # (one alone, named beside the key's: the selection is the
            # key's fighters and it)
            held[-1] = "one alone, a fighter beside the key's"
            io.combo("ctrl", a.key)
            got += 1
            before = None
            continue
        if not f:
            a.left += [nw.tile_at(p[0], p[1], view) + (now + LEFT_FOR,) for p in body]
            before = None if alone else before
            continue
        io.combo("shift" if (a.count or got) else "ctrl", a.key)
        got += f
        before = None                   # (the panel changed again: read afresh)
    if len(boxes) > TAKE_BOXES:
        a.more.add(at)                  # (the rest at the next turn)
    elif this is not None:
        a.rounds[at] = this             # (every body seen there was boxed)
    if got:
        # onto their own spot, off the place where the next ones will come
        # and out of the gatherings' views
        io.key(a.key)
        io.sleep(0.05)
        io.click(*live.minimap_point(HOME[0] * T, HOME[1] * T), button="right")
        a.ordered, a.ordered_at = HOME, io.now()
        a.count += got
        a.most = max(a.most, a.count)
        a.unread = 0
    io.log(f"norway air: at {name} ({at[0]:.0f}, {at[1]:.0f}): {len(points)} of ours "
           f"seen, {len(held)} box{'' if len(held) == 1 else 'es'} ({'; '.join(held)}): "
           + (f"{got} fighter{'' if got == 1 else 's'} put on key {a.key} "
              f"({a.count} on it now), sent to wait at {HOME[0]:.0f}, {HOME[1]:.0f}"
              if got else "no fighter among them, left there"))
    return got


# ------------------------------------------------------------ the fleet's place
def camera(view):
    """The map point at the middle of the screen (as live.on_screen and
    bot/air.py take a camera) for a view's top-left tile."""
    return (view[0] * T + live.CENTRE[0] / live.ZOOM,
            view[1] * T + live.CENTRE[1] / live.ZOOM)


def centred(pic):
    """Whether a unit of ours shows where Ctrl+C puts the picked one."""
    cx, cy = fleets.CENTRED_AT
    return any(abs(x - cx) <= FOUND_REACH and abs(y - cy) <= FOUND_REACH
               for x, y in live.men_seen(pic))


def find_fleet(io, st, a, n):
    """Where the fleet is, asked of the game (bot/air.py, as Russia's
    Scouts are found): with the key's fighters selected, the first one's
    small picture clicked (one alone needs none), Ctrl+C, and the view
    read off the minimap once a picture shows a unit of ours in its
    middle. The whole key is selected again after, for the order.
    (tile point, the picture, its view), or None when no picture showed
    it (a miss: said once, and no fight is judged from it)."""
    if n >= 2:
        nw.frame_click(io, 0, n)
    io.combo("ctrl", "c")
    io.sleep(FIND_WAIT)
    found = None
    for _ in range(FIND_LOOKS):
        pic = io.shot("air-find", keep=False)
        view = live.view_shown(pic) if pic is not None and not live.unreadable(pic) \
            else None
        if view is not None and not live.window_open(pic) and centred(pic):
            found = ((view[0] + fleets.CENTRED_AT[0] / live.TILE_PX,
                      view[1] + fleets.CENTRED_AT[1] / live.TILE_PX), pic, view)
            break
        io.sleep(0.1)
    if n >= 2:
        io.key(a.key)
        io.sleep(0.05)
    if found is None:
        a.misses += 1
        once(io, a, "miss", "no picture showed a fighter where Ctrl+C puts it: "
             "the fleet's place is not known from that look (said once)")
        return None
    a.finds += 1
    a.at, a.found_at = found[0], io.now()
    return found


# ------------------------------------------------------------ the trade
def zone_theirs(zone, guns, mapdata, point):
    """{kind: how many} of his by a tile point, from a look at it
    (nw.zone_look): his fighters, Battlecruisers and machines, of his men
    those that shoot at what flies, and his turrets and bunkers standing
    within their reach of it."""
    out = {"messerschmitt": zone.fighters, "battlecruiser": len(zone.ships),
           "dragoon": zone.tanks,
           "marine": int(round(zone.men * fleets.MEN_SHOOT_AIR))}
    for g in guns or ():
        kind = trial.gun_kind(mapdata, g)
        reach = (fleets.trades.unit(kind)["air"][4] + fleets.TRADE_MARGIN) * T
        if (g[0] - point[0] * T) ** 2 + (g[1] - point[1] * T) ** 2 <= reach ** 2:
            out[kind] = out.get(kind, 0) + 1
    return {k: n for k, n in out.items() if n}


def trade_at(io, st, mapdata, watch, a, point, zone):
    """(the trade, in words) for the fleet at a tile point a look has
    shown (zone)."""
    try:
        _, guns = trial.guns_standing(watch, getattr(zone, "pic", None), mapdata)
    except Exception:
        guns = []
    theirs = zone_theirs(zone, guns, mapdata, point)
    return fleets.air_trade(a.count, theirs, FOCUS, 0.0, KIND, "fighters")


def read_fight(mapdata, watch, a, pic, view, allies):
    """What a picture with the fleet in its middle says of a fight there:
    (his {kind: how many}, the trade, in words, shot at for nothing,
    where he stands on the map or None, his guns standing). `allies`:
    the UK's seen beside the fleet are reckoned on our side, as
    Wraiths (the fleet flies with them)."""
    cam = camera(view)
    seen = foes.read(pic, trial.buildings_on_view(mapdata, view),
                     ship_skip=trial.wrecks_on_view(mapdata, view))
    try:
        standing, guns = trial.guns_standing(watch, pic, mapdata)
    except Exception:
        standing, guns = [], []
    theirs = fleets.enemy_at(seen, guns, cam, fleets.CENTRED_AT,
                             lambda g: trial.gun_kind(mapdata, g))
    ours = a.count
    if allies:
        cx, cy = fleets.CENTRED_AT
        reach = fleets.ENGAGE * live.TILE_PX
        ours += min(ALLIES_MOST, sum(
            1 for x, y in live.allies_seen(pic, colours=("teal",)).get("teal", ())
            if (x - cx) ** 2 + (y - cy) ** 2 <= reach ** 2))
    q, said = fleets.air_trade(ours, theirs, FOCUS, 0.0, KIND, "fighters")
    idle = fleets.shot_at_for_nothing(ours, theirs, FOCUS, 0.0, KIND)
    return theirs, q, said, idle, fleets.enemy_middle(seen, cam, fleets.CENTRED_AT), standing


# ------------------------------------------------------------ the UK's air
_land = None


def uk_seen(a, watch, picture, now):
    """The UK's air near Norway, noticed on the pass's own picture (no
    key, click or picture of its own): the UK's colour on the minimap at
    two looks a moment apart, what is over the sea or has moved between
    them (bot/air.py, as Russia finds an ally's air), in groups; the
    biggest of at least UK_AIR_PX whose middle lies in NORWAY_AIR is its
    air fleet, there. Its transports and Battleships fly too and count
    with it; men walking on land are not told apart from aircraft."""
    global _land
    if watch is None or picture is None or not hasattr(watch, "others") or \
            now - (a.uk_px[1] if a.uk_px else -1e9) < UK_EVERY:
        return
    try:
        px = set(watch.others(picture, [UK_SLOT]))
    except Exception:
        return
    before, a.uk_px = a.uk_px, (px, now)
    if before is None or now - before[1] > UK_APART:
        return
    if _land is None:
        _land = fleets._land()
    for g in fleets.flying_groups(before[0], px, _land):
        if len(g) < UK_AIR_PX:
            break
        x, y = live.from_drawn(sum(p[0] for p in g) / len(g), sum(p[1] for p in g) / len(g))
        if in_area((x / T, y / T)):
            a.uk = ((x / T, y / T), now, len(g))
            return


# ------------------------------------------------------------ the tasks
def choose(io, st, a, now):
    """The fleet's task now, by TASKS' order: the escort of a far drop
    in flight; a player's call; the UK's air near Norway; else home."""
    for name in TASKS:
        if name == "escort" and st.cycle in ("out", "hold") and far(st.drop_at):
            return ("escort", st.drops)
        if name == "call" and a.call is not None:
            return ("call", a.call["name"])
        if name == "support" and a.uk is not None and now - a.uk[1] <= UK_FRESH:
            return ("support",)
    return ("home",)


def task_words(st, a, task):
    from bot import places
    if task[0] == "escort":
        city = places.plain(st.last_go[0]) if st.last_go else "the drop point"
        return (f"the escort of drop {task[1]} to {city} (the drop point "
                f"{apart(st.drop_at, nw.DROP_RALLY):.0f} tiles from the field: far)")
    if task[0] == "call":
        return f"a player's call to {a.call['name']}"
    if task[0] == "support":
        return (f"the UK's air near Norway, at {a.uk[0][0]:.0f}, {a.uk[0][1]:.0f} "
                f"({a.uk[2]} of its pixels over the sea or moving)")
    return f"home, to wait at {HOME[0]:.0f}, {HOME[1]:.0f}"


def goal_of(io, st, mapdata, watch, a, task, now):
    """Where the fleet should be now for its task (a tile point), and
    whether it is held short of the place: the trade there, as a look
    showed it, is not ours.
    The escort: ESCORT_LEAD tiles ahead of where the Dropships will be
    at the next turn, on their way (where they wait, if they wait); short of the drop point while the
    Dropships' own look at the drop zone (st.zone_look) gives the
    fighters no trade. A call: the place; the UK's air: UK_BESIDE tiles
    on the home side of it."""
    if task[0] == "escort":
        ships = nw.where_flying(st, now)
        goal = st.hold_at if st.cycle == "hold" and st.hold_at else \
            toward(ships, st.drop_at,
                   ESCORT_LEAD + nw.DROP_SPEED * TURN_EVERY["escort"])
        zone = st.zone_look
        if zone is not None and now - (zone.at or -1e9) <= ZONE_FRESH and a.count:
            q, said = trade_at(io, st, mapdata, watch, a, st.drop_at, zone)
            if q < fleets.TRADE_TAKE:
                start = st.drop_from or nw.DROP_RALLY
                stop = toward(st.drop_at, start, SHORT)
                if apart(goal, st.drop_at) < SHORT:
                    once(io, a, ("short", task),
                         f"the escort waits {SHORT} tiles short of the drop point: "
                         f"the trade there is not the fighters' ({q:.1f}): {said}")
                    return stop, True
        return goal, False
    if task[0] == "call":
        place = a.call["at"]
        if a.zone is not None and a.zone[0] == place and now - a.zone[3] <= ZONE_FRESH \
                and a.zone[1] < fleets.TRADE_TAKE:
            return toward(place, HOME, SHORT), True
        return place, False
    if task[0] == "support":
        return toward(a.uk[0], HOME, UK_BESIDE), False
    return HOME, False


def look_at_call(io, st, mapdata, watch, a, now):
    """One look at the place the fleet is called to, while it is on its
    way or waits short of it: the trade there for the fighters (kept in
    a.zone)."""
    place = a.call["at"]
    zone = nw.zone_look(io, st, mapdata, place, label="air-look")
    not_dropships(st)
    if zone is None:
        return
    q, said = trade_at(io, st, mapdata, watch, a, place, zone)
    a.zone = (place, q, said, now)
    if q < fleets.TRADE_TAKE:
        io.log(f"norway air: the trade at {a.call['name']} is not the fighters' "
               f"({q:.1f}): {said}; they wait {SHORT} tiles short of it")
        if not a.call.get("told"):
            a.call["told"] = True
            st.answers.append(("air", "short", a.call["name"]))


def send(io, a, point, how, now):
    """The fleet (selected) ordered to a tile point: an attack-move (it
    shoots what it meets on the way and there) or a plain move (a step
    back, the way home), by the minimap."""
    x, y = point[0] * T, point[1] * T
    if how == "attack":
        trial.attack_move(io, x, y)
    else:
        io.click(*live.minimap_point(x, y), button="right")
        io.sleep(0.04)
    a.ordered, a.ordered_at, a.how = (float(point[0]), float(point[1])), now, how


def carry_out(io, watch, mapdata, st, a, task, now):
    """One turn with the fleet: its key and count; a look at it when one
    is due (its place asked of the game, and the fight there judged);
    and one order: a step back when the trade is against it on
    fleets.TRADE_LOOKS looks running (or it is shot at with nothing to
    shoot), an attack at him when the trade is ours, else on toward the
    goal. Sets when the next turn is due."""
    n, _ = fleet_selected(io, st, a)
    if not n:
        a.next = now + (TURN_EVERY[task[0]] if n is None else IDLE_EVERY)
        return
    fight_every = FIGHT_EVERY_DROP if st.cycle in ("out", "hold") else FIGHT_EVERY
    goal, short = goal_of(io, st, mapdata, watch, a, task, now)
    a.short = short
    way = a.ordered is not None and apart(a.ordered, goal) < MOVE_LEAST
    flown = (now - a.ordered_at) * FIGHTER_SPEED if a.ordered is not None else 0.0
    there = a.at is not None and apart(a.at, goal) <= ARRIVED
    arrived = way and (there or (a.at is not None and flown >= apart(a.at, goal) + ARRIVED))
    look = a.near or now < a.hold_until + fleets.TRADE_HOLD or \
        now - a.looked_at >= (IDLE_EVERY if task[0] == "home" and arrived else LOOK_EVERY)
    found = find_fleet(io, st, a, n) if look else None
    if look:
        a.looked_at = now
    theirs = {}
    if found is not None:
        at, pic, view = found
        theirs, q, said, idle, his, guns = read_fight(mapdata, watch, a, pic, view,
                                                      task[0] == "support")
        a.near = bool(theirs)
        a.bad = a.bad + 1 if theirs and (q < fleets.TRADE_KEEP or idle) else 0
        if a.bad >= fleets.TRADE_LOOKS:
            a.bad, a.backs, a.fighting = 0, a.backs + 1, False
            spot = fleets.away_from((at[0] * T, at[1] * T), his, BACK,
                                    (HOME[0] * T, HOME[1] * T))
            spot = trial.off_guns(spot, mapdata, guns=guns)
            send(io, a, (spot[0] / T, spot[1] / T), "move", now)
            a.hold_until = now + fleets.TRADE_HOLD
            why = "shot at with nothing to gain" if idle and q >= fleets.TRADE_KEEP \
                else f"{q:.1f}"
            io.log(f"norway air: the trade is against us ({why}): {said}; back to "
                   f"{spot[0] / T:.0f}, {spot[1] / T:.0f}, waiting for another opening")
            a.next = now + fight_every
            return
        if theirs and q >= fleets.TRADE_TAKE and his is not None and not a.bad:
            if not a.fighting or now - a.ordered_at >= ORDER_AGAIN / 2:
                a.fights += 0 if a.fighting else 1
                send(io, a, (his[0] / T, his[1] / T), "attack", now)
                if not a.fighting:
                    io.log(f"norway air: the trade is ours ({q:.1f}): {said}; "
                           f"the fighters attack at {his[0] / T:.0f}, {his[1] / T:.0f}")
            a.fighting = True
            a.next = now + fight_every
            return
        a.fighting = False
        if theirs:
            # (neither ours to take nor against us yet: no nearer, and
            # looked at again at once)
            a.next = now + fight_every
            return
    elif look:
        a.near = False
    if now < a.hold_until:
        a.next = min(a.hold_until, now + fight_every)
        return
    if not way or (not arrived and now - a.ordered_at >= ORDER_AGAIN):
        send(io, a, goal, "move" if task[0] == "home" else "attack", now)
    a.next = now + (IDLE_EVERY if task[0] == "home" and arrived else TURN_EVERY[task[0]])


# ------------------------------------------------------------ the job
def due(c):
    """The job's own test: the fighters are there by the map's schedule
    and nobody is being picked at the camp (AIR_FROM, CAMP_FREE), no
    word to go waits for the Dropships' launch, and the next turn's time
    has come or the fleet's task has changed (a far drop has left, a
    call has come, the UK's air is seen). The pass's picture is read
    here for the UK's air and a ping asked for: no hands, at every
    pass."""
    st = c.st
    if not st.extras or st.mine_stage not in CAMP_FREE:
        return False
    if clock_now(c.io, st, getattr(c, "t0", None)) < AIR_FROM:
        return False
    a, now = air_of(st), c.io.now()
    uk_seen(a, c.watch, c.picture, now)
    ping_step(c.io, st, c.mapdata, a, c.picture, now)
    if st.cycle == "home" and nw.go_ready(c.io, st):
        return False                    # (the launch first: it is never held up)
    return now >= a.next or (a.key is not None and choose(c.io, st, a, now) != a.task)


def turn(c):
    step(c.io, c.watch, c.mapdata, c.st, c.picture, getattr(c, "t0", None))


def step(io, watch, mapdata, st, picture, t0=None):
    """One turn of the job "air": a short thing, or nothing.
    1. The pass's picture is read for the UK's air and for a ping asked
       for (no hands).
    2. A key for the fighters, once one is free.
    3. With the fleet at home (or none on the key): the next place where
       the map gives fighters is looked at, and those seen are keyed.
    4. Else one turn with the fleet for its task (carry_out)."""
    a = air_of(st)
    now = io.now()
    clock = clock_now(io, st, t0)
    a.next = now + IDLE_EVERY
    uk_seen(a, watch, picture, now)
    ping_step(io, st, mapdata, a, picture, now)
    if a.key is None:
        a.key = pick_key(st)
        if a.key is None:
            once(io, a, "no key", "no number key is free for the fighters yet "
                 "(Shetland's is theirs once Shetland is over): they stay where they are")
            a.next = now + KEY_RETRY
            return
        io.log(f"norway air: the fighters' key is {a.key}")
    task = choose(io, st, a, now)
    if task != a.task:
        if task[0] == "escort":
            a.escorts += 1
        if a.count or task[0] != "home":
            io.log(f"norway air: {task_words(st, a, task)}"
                   + (f"; {a.count} fighter{'' if a.count == 1 else 's'}" if a.count
                      else "; no fighter on the key yet"))
        a.task, a.short, a.fighting, a.zone = task, False, False, None
        a.ordered = None                # (a new task: its first order is given)
    if task[0] == "home" or not a.count:
        source = source_due(io, st, a, watch, picture, clock, now)
        if source is not None:
            got = take(io, st, mapdata, a, source, now)
            a.next = now + (TAKE_NEXT if got is None or source[0] in a.more
                            else TURN_EVERY["home"])
            return
    if not a.count:
        return
    if task[0] == "call" and (a.zone is None or now - a.zone[3] >= CALL_LOOK_EVERY) and \
            (a.at is None or apart(a.at, a.call["at"]) > fleets.ENGAGE):
        # (until the fleet is there and its own look judges the fight: also
        # while it waits short of the place, for an opening)
        look_at_call(io, st, mapdata, watch, a, now)
        a.next = now
        if a.zone is not None and a.zone[3] == now:
            return                      # (the look was this turn; the order the next)
    carry_out(io, watch, mapdata, st, a, task, now)


# ------------------------------------------------------------ the chat
def ping_step(io, st, mapdata, a, picture, now):
    """A ping asked for ("@N bring air"): looked for on every pass's
    picture (bot/air.py, as Russia's); once seen it is the place of the
    call; not seen in PING_WAIT, the ally is told."""
    ask = a.ping
    if ask is None:
        return
    if ask["base"] is None:
        # (the minimap's yellow as it was when the ping was asked for:
        # Spain's units, which are no ping)
        try:
            ask["base"] = fleets.yellow_on_minimap(st.picture if st.picture is not None
                                                   else picture)
        except Exception:
            ask["base"] = set()
    try:
        fleets.ping_seen(ask, picture, lambda: clock_now(io, st), trial.PING_SETTLE)
    except Exception:
        pass
    if ask.get("at") is not None:
        x, y = ask["at"]
        name = trial.place_name(mapdata, x, y) if mapdata is not None else "your ping"
        a.ping = None
        a.call = {"at": (x / T, y / T), "name": name, "since": now}
        st.answers.append(("air", "to", name))
        io.log(f"norway air: the ping is at {x / T:.0f}, {y / T:.0f} ({name})")
    elif now - ask["since"] > PING_WAIT:
        a.ping = None
        st.answers.append(("air", "no ping"))
        io.log("norway air: no ping seen on the minimap")
    # (else it is looked for again at the next pass, by the job's own
    # test: no turn is taken for it)


def heard_word(io, mapdata, st, said, name, clock):
    """An ally's word for Norway's air, taken in (as Norway's other
    words: nw.heard): "@N air back" (or "@N return air") ends a call;
    "@N air <city>" calls the fleet to that city; "@N bring air" (or "@N
    air" alone) asks for a ping, as "@R bring air" does. Each is owed
    one line in answer (answer). True if the line was such a word."""
    a = air_of(st)
    if AIR_BACK.search(said):
        a.call = a.ping = None
        a.next = -1e9
        io.log(f"norway: heard '{said[:40]}': the fighters' call is over")
        nw.owe_answer(st, ("air", "back"), name, said, clock)
        return True
    m = AIR_CALL.search(said)
    if not m:
        return False
    where = m.group(1).strip(" .!?").lower()
    a.next = -1e9
    if where in PING_WORDS:
        a.ping = {"since": io.now(), "base": None, "at": None}
        io.log(f"norway: heard '{said[:40]}': a ping is asked for, for the fighters")
        nw.owe_answer(st, ("air", "ping"), name, said, clock)
        return True
    from bot import places
    city = places.resolve(mapdata, where)
    if not city:
        nw.owe_answer(st, ("air", "where"), name, said, clock)
        return True
    c = trial.place(mapdata, city)
    a.ping = None
    a.call = {"at": (c["x"] / T, c["y"] / T), "name": places.plain(city), "since": io.now()}
    io.log(f"norway: heard '{said[:40]}': the fighters are called to {city}")
    nw.owe_answer(st, ("air", "to", places.plain(city)), name, said, clock)
    return True


def answer(st, what):
    """The line owed to an ally's word for the air, made when it is
    typed, so that it says how things stand then."""
    a = air_of(st)
    n = a.count
    few = f"{n} fighter{'' if n == 1 else 's'}"
    if what[1] == "back":
        return "Norway: my fighters fly home." if n else "Norway: I have no fighters now."
    if what[1] == "where":
        return "Norway: air where? I do not know that city."
    if what[1] == "no ping":
        return "Norway: I cannot find your ping."
    if what[1] == "short":
        return nw.fit(f"Norway: my fighters wait short of {what[2]}: too many there.",
                      f"Norway: fighters wait short of {what[2]}.")
    if not n:
        return "Norway: I have no fighters now."
    if what[1] == "ping":
        return "Norway: ping the map for my fighters."
    if st.cycle in ("out", "hold") and far(st.drop_at) and \
            TASKS.index("escort") < TASKS.index("call"):
        return nw.fit(f"Norway: {what[2]} heard. My fighters escort a drop first.",
                      f"Norway: {what[2]} heard. Fighters escort a drop.")
    return nw.fit(f"Norway: {few} to {what[2]}.", f"Norway: fighters to {what[2]}.")
