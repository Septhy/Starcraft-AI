"""Norway (slot 4, orange), version 0.01: the opening.

Built from the sample games (docs/norway-notes.md) and the repository
owner's rules for the first minutes:

- the opening line "AF Norway AI v0.01" to everyone, then allied chat;
- the starting Dropship drops on Shetland at once;
- two SCVs, which wait below the Command Center, are put on key 9 once
  the army has left, and walk to Arkhangelsk in the far north-east, where
  they build ten supply depots (for safety);
- the Factory and the Engineering Bay lifted and floated over Shetland;
- the Starport lifted and flown to Murmansk; the Barracks lifted and
  flown to Finland; the Command Center lifted (once its SCVs are out)
  and landed at Kiruna;
- every starting trooper is put on keys 1 to 5, gathered at Kiruna, and
  attack-moved at the "Russian army-Finland" spot, Factory 10 and
  Helsinki in turn, then at whatever red (Germany) is left in Finland,
  one order a key about every ten seconds;
- the Barracks floats over Finland, by the Heavy Industry (the "Factory
  10" building), well before 3:25 on the round countdown, and lands just
  north of it once Finland is clear and the army has gone on to
  Murmansk (the repository owner's recording: about 2:23): it taxes
  Helsinki and Factory 10;
- then the marines destroy Russia's Starport at Murmansk and Norway's
  Starport lands in its place, taking its Control Tower (if Russia has
  moved it away, Norway's simply lands).

The camera, clicks, building picks, chat and minimap reading are the
Russia bot's (bot/trial.py); nothing of Russia's play is changed.
"""
import types

from eyes import foes, live
from hands.edge import OffEdge, on_minimap
from bot import board as situation
from bot import jobs as job_rules
from bot import reflexes as reflex_rules
from bot import schedule as timetable
from bot import team as team_rules
from bot import trade as trades
from bot import trial

SLOT = "4"
OPENING_LINE = "AF Norway AI v0.01"
OPENING_TIME = 7200            # real seconds the opening is played at most

T = 32                         # map pixels a tile
SHETLAND = (int(66.5 * T), int(33.9 * T))   # the beacon on Shetland's island
                               # (trial 63, read off the screen with the exact
                               # view: 66.5, 33.9; the point taken from the
                               # owner's recording, 64.3, 31.5, was the island's
                               # north shore, and the Dropship hung off it
                               # under the turret's fire)
                               # (the owner's recording: where they unloaded.
                               # Trial 60: the middle of the place "Shetland
                               # 300" is open sea, six tiles east of the
                               # island; the Dropship hung there and nobody
                               # got out)
SHETLAND_BOX = (58.5, 30.0, 69.5, 36.5)    # tiles: the island, boxed for its men
SHETLAND_OWNER = "6"           # the slot whose depot and turret stand there
SHETLAND_REACH = 8             # tiles from the beacon its buildings are within
SHETLAND_ATTACKS = 2
SHETLAND_EVERY = 40            # seconds between them
SHETLAND_FLIGHT = 20           # seconds the Dropship needs to get there
KIRUNA_LAND = [(139, 8), (130, 1), (128, 2), (126, 2), (133, 3)]   # Command Center (tiles,
                               # top left), the sample games' spots by Kiruna
DEPOTS_AT = (196, 20)          # tiles: by Arkhangelsk, where the repository
                               # owner built theirs (for safety; trial 40): where
                               # the SCVs walk to, beside the depots' ground
# Where the depots go (a depot's top-left tile, 3 by 2 tiles), by the view
# they are placed from (the screen's top-left tile; rows that would lie
# under the bottom panel need the second view). West of Arkhangelsk's own
# place (tiles 208 to 220, which Russia taxes) and round Russia's two
# depots there, as the owner's were (their recording: about 198 to 207,
# 14 to 27); a tile's gap between them so the SCVs can walk through.
DEPOT_FIELD = [
    ((188, 10), [(201, 14), (197, 14), (205, 14), (201, 11), (197, 11),
                 (205, 11), (201, 17), (205, 17), (197, 17)]),
    ((188, 20), [(202, 22), (198, 22), (202, 25), (198, 25), (206, 25),
                 (206, 22), (198, 28), (202, 28)]),
]
DEPOT_SIZE = (3, 2)            # tiles
DEPOTS = 12                    # the owner (after trial 60): twelve depots
SCVS = 4                       # SCVs made for them (trial 60: two SCVs placed
                               # two depots every 21 s; the owner: faster)
SCV_KEY = "9"                  # the SCVs, from the moment they are found
CC_EXIT = (90.7, 56.4)         # tile point below the Command Center where new
                               # SCVs come out and stand (trials 51-59: both
                               # within a tile of it at 10 and at 18 s)
SCV_BOX = (-3.9, -1.7, 4.3, 2.6)   # tiles round it boxed to take them
SCV_OUT = 12                   # seconds from the order until both are out (the
                               # recordings: about 2.5 s an SCV)
SCV_RETRY = 8                  # seconds between tries to get hold of them
SCV_TRIES = 8                  # tries before the depots are given up
SCV_SLACK = 2.5                # seconds the army must not need the bot for
SCV_WALK = 40                  # seconds from Oslo to Arkhangelsk (the owner's
                               # recording: about 3.6 tiles a second)
SCV_REMADE_WAIT = 12           # seconds the Command Center's lift waits for
                               # two new SCVs if the first were lost
SWEEPS = 2                     # sweeps of the screen for lost SCVs, at most
DEPOT_BUILD = 14               # seconds an SCV is left alone after a depot
                               # order: a few to walk, about 12.5 to build (the
                               # owner's recording: 18 of 250 hit points a second)
FIRST_WALK = 8                 # seconds more after an SCV's first order (it
                               # may still be on its way to Arkhangelsk)
NO_MONEY_WAIT = 6              # seconds before the next try when the depot
                               # could not be picked (100 minerals each)
SCV_BUSY = 2                   # seconds an SCV that showed no build menu (it is
                               # building) is left alone
DEPOT_FAILS = 12               # depot orders that failed in a row: given up
FINLAND = (125, 15, 150, 50)   # tiles: where Germany's buildings in Finland stand
NORTH_ARMY = (95, 0, 160, 33)  # tiles: our starting troops in the north
# The repository owner's way into Finland (their recording, trial 40):
# every starting trooper, Oslo's and Sweden's too, on keys 1 to 5 in the
# first seconds; all gathered at Kiruna; then attack-moved at the
# "Russian army-Finland" spot, then Factory 10, then Helsinki, one order
# a key about every ten seconds; Finland was clear at about 3:28.
ARMY_AREA = (80, 0, 160, 70)   # tiles: where the starting troops stand
ARMY_KEYS = ["1", "2", "3", "4", "5"]
ARMY_STAGES = [                # (tiles, attack?, seconds after the last)
    ((143, 16), False, 0),     # gather at Kiruna
    ((147, 30), True, 5),      # the "Russian army-Finland" spot (owner: 30 s)
    # the owner (trial 47): a wider flank, the marines moved to (147, 31)
    # just 2 s before they attack Germany's bunkers
    ((147, 31), False, 6),     # (trial 51: 8 s, too slow)
    # the owner (trial 49): then further in before the bunkers
    ((143, 34), False, 2),
    ((140, 39), True, 2),      # the east bunker
    ((134, 36), True, 3),      # the west bunker; once the bunkers are down,
                               # straight on to the turrets (clear_buildings)
]
CLEAN_EVERY = 4                # seconds between attacks on the red that is left
                               # (the owner: boxes and attacks every 1-2 s)
ARMY_BOXES = 16                # boxes at most to key the army (each ~1 s;
                               # trial 43: 10 left Narvik's men unkeyed)
GROUP_W, GROUP_H = 20, 8       # tiles: a box's patch of ground (the screen
                               # shows about 26 by 10 tiles)
BUSY_UNTIL = 100               # seconds: the Command Center and the depots wait
                               # for Finland till then (trial 48: they took the
                               # bot away from the fight at 45 and 63 s)
DEPOT_EVERY = 4                # seconds between looks at the depots (an order
                               # goes out when an SCV is free; trial 42: every
                               # 3 s the camera sat on empty ground there)
LOAD_BOX = (-4, -5, 3, 2)      # tiles round the Dropship whose men board it
BARRACKS_WAIT = (127 * T, 22 * T)  # where the Barracks floats till the army
                               # has taken the Finland spot: the Norwegian camp
BARRACKS_SPOT = (149 * T, 39 * T)  # where it floats and lands (the owner,
                               # trial 52: just land it at 149, 39, one click)
BARRACKS_RETRY = 20            # seconds before a landing is tried again
BARRACKS_NEAR = (143 * T, 28 * T)  # where it waits over Finland while the
                               # bunkers stand (trial 52: at 139, 33 the west
                               # bunker shot it down to 60 of 1000)
BARRACKS_IN_AT = 2             # the stage (the attack on the Finland spot) at
                               # which it flies in over Finland (trial 47: at
                               # the move to Helsinki it came too late)
RED = [0]                      # Germany
CLEAR_LOOKS = 2                # looks in a row with no red in Finland: cleared
BARRACKS_BY = 3 * 60 + 25      # the countdown (3:25) by which the Barracks is down
OUT_OF_WAY = 7                 # tiles our men step away from the landing spot
LAND_BUTTON = trial.LIFT_BUTTON  # a lifted building's bottom-right button: Land
KEYS = {"Barracks": "6", "Starport": "7", "Command Center": "8"}
LOOK_EVERY = 3                 # real seconds between looks at Finland
PORT_ASIDE = (148 * T, 16 * T)  # where the army steps to, off the Starport's spot
PORT_WALK = 4                  # seconds it is given to get there
RETRY_PORT = 8                 # real seconds between attacks on Russia's Starport


def norway_buildings(mapdata):
    return {b["type"]: b for b in mapdata["slots"][SLOT]["buildings"]
            if b["type"] not in ("Bunker", "Missile Turret", "Supply Depot")}


PORT_SHIFT = (0, 0)            # tiles off the map entry. Trial 55: the shift of
                               # -3 (from trial 54) aimed at empty ground; the
                               # owner's recording attacks (156, 4), the entry


def russia_starport(mapdata):
    """Russia's Starport at Murmansk (its Control Tower on its right):
    where it stands, a copy of the map's entry."""
    b = next(b for b in mapdata["slots"]["5"]["buildings"]
             if b["type"] == "Starport" and b["y"] < 10 * T)
    return dict(b, x=b["x"] + PORT_SHIFT[0] * T, y=b["y"] + PORT_SHIFT[1] * T)


def heavy_industry(mapdata):
    """The Heavy Industry: the middle of the map's "Factory 10" place."""
    p = trial.place(mapdata, "Factory 10")
    return p["x"], p["y"]


def barracks_spots(mapdata):
    """Where the Barracks lands: the owner (trial 52), just (149, 39), one
    landing click (map pixels of its middle)."""
    return [BARRACKS_SPOT]


def countdown(st):
    """Seconds left on the round countdown (5:00 at the start)."""
    if st.clock is None:
        return None
    return 300 - int(st.clock.time() * trial.COUNTDOWN_RATE) % 300


class State:
    def __init__(self):
        self.allied_chat = False
        self.last_chat = -1e9
        self.clock = None
        self.lifted = {}            # building -> when it was lifted
        self.landed = set()
        self.finland_clear = False
        self.clear_looks = 0
        self.last_look = -1e9
        self.port_tries = 0
        self.last_port = -1e9
        self.depots_ordered = False     # the depots are done with (or given up)
        self.cc_lifted = False
        self.army_keys = []
        self.stage = 0
        self.stage_at = -1e9
        self.last_clean = -1e9
        self.army_px = 0
        self.targets = None            # Germany's buildings in Finland left
        self.barracks_in = False
        self.land_tried = set()
        self.land_clicked = {}          # building -> when it was told to land
        self.cc_look = -1e9
        self.shetland_lifts = False
        self.barracks_over = False
        self.barracks_land_at = -1e9
        self.port_cleared = False
        self.port_gone = False
        self.repaired = 0
        self.last_repair = -1e9
        self.barracks_new = False       # the Barracks is a rebuilt one (repaired
                                        # after the enemy has been at it)
        self.barracks_enemy = None      # when the board last saw him at it
        self.chain, self.chain_at = [], -1e9
        self.depot_look = -1e9
        self.depot_fails = 0
        self.depot_done = set()         # depot spots tried (indices)
        self.depot_built = set()        # depot spots a depot was ordered on
        self.depots_placed = 0
        # every depot ordered, until it is seen finished (trial 75): spot
        # index -> [its SCV, when ordered, times taken up, "ordered" /
        # "finished" / "left"]
        self.depot_sites = {}
        self.depot_check = -1e9
        self.more_tried = set()         # spots a further depot could not go on
        self.more_look = -1e9
        self.more_said = None           # the last thing said of more supply
        self.drop_due = []              # by when each Dropship ordered is out
        self.drop_why = None            # why fewer Dropships were ordered
        self.drop_clocked = False       # (orders are timed from the first one on)
        self.halt_said = False
        self.scvs_made = None           # when the SCVs were ordered
        self.scvs_remade = 0
        self.scv_count = 0              # SCVs on SCV_KEY
        self.scv_tries = 0
        self.scv_look = -1e9
        self.scvs_sent = None           # when they set off for Arkhangelsk
        self.scv_busy = [0.0] * SCVS    # until when each SCV is left alone
        self.scv_orders = [0] * SCVS    # depot orders each SCV has had
        # the depot by the Heavy Industry (trial 74): None, "walk" (an SCV
        # is on its way), "built" (the depot is placed), "ours" or "given up"
        self.hi_stage, self.hi_scv, self.hi_at = None, None, -1e9
        self.hi_look, self.hi_tries, self.hi_said = -1e9, 0, None
        self.no_menu_shown = False
        self.sweeps = 0
        self.sweep_speed = SWEEP_SPEED
        self.port_clicked = 0
        self.extras = True              # the Dropships and the mines
        self.jobs = None                # the opening's jobs and their chooser
                                        # (bot/jobs.py), while it plays
        # what the table of answers sets (data/answers_norway.json), and
        # the signs' memory
        self.barracks_home, self.camp_home = False, None
        self.again_at, self.finland_again_at, self.again_px = 1e9, None, 0
        self.again_look = -1e9          # when the gathering places were last counted
        self.again_seen = None          # the count last written in the log
        self.again_goes = 0             # attacks on Finland after the first
        self.again_started = 0          # the go of the job "Finland" a retake started
        self.follow_look = -1e9         # when the men to follow a retake were last counted
        self.follow_at = None           # clock seconds: when the last group followed
        self.followed = 0               # men who followed the retake that runs
        self.gather_left = []           # tile boxes that held nobody who fights on the
                                        # ground (the fighters' at the camp), found by
                                        # the last gathering and the looks after it
        self.again_empty = False        # a retake's army keys read: no men on them
        self.again_loose = 0            # men of a retake ordered by their box (on no key)
        self.army_tanks = set()         # army keys a retake put Light Tanks on
        self.finland_lost = situation.Fact(False)
        self.finland_seen_at, self.finland_words = -1e9, None
        self.no_building = {}           # reads in a row that showed no building
                                        # where it should be, by kind
        self.to_say = []
        self.launch_least = None        # the fewest Dropships an ally's order goes with
        self.go_held = None             # the word last held for too few Dropships
        self.home_attack = None         # (the board's area, tile point): the enemy at
                                        # our buildings at home, where he stands
        self.defend_at = -1e9           # when the men at home were last sent at him
        self.defend_part, self.defend_said = "field", ""
        # Oslo with Germany's Battleships (step 7b.4): what the camera's
        # looks at Oslo have seen while it is attacked (oslo_over)
        oslo_over(self)
        # (Oslo after the enemy, trial 74: the places where buildings of
        # ours are believed standing there (map pixels; None until the map
        # is read), the looks running that showed none of our colour at
        # each, and the board's look last read)
        self.oslo_stood, self.oslo_empty, self.oslo_board_look = None, {}, -1
        self.oslo_hit_at = None         # when the enemy was last at Oslo
        oslo_after_over(self)
        self.starport_lost = self.no_dropship_budget = False
        self.not_back = None
        self.shetland_attacks = 0
        self.ship_stage, self.ship_next = "wait", -1e9
        self.ship_tries, self.ship_clear_at = 0, -1e9
        self.ship_polls = self.ship_aboard = self.ship_unloads = 0
        self.drop_stage, self.drop_next = "wait", -1e9
        self.drop_key = self.vulture_key = None
        self.drop_ordered = self.drop_count = self.drop_looks = 0
        self.drop_queued = 0            # the most the Starport's queue may hold
                                        # (it cannot be read): ordered, less come out
        self.drop_ordered_at = -1e9      # when Dropships were last ordered
        self.drop_looked = self.drop_still = -1e9   # the last look at their count;
                                        # since when it has stood still
        self.drop_boardings = 0
        self.drop_quiet = 0
        self.drop_said = False
        self.drop_full = set()          # Dropships (their place on the key) full
        self.mine_refused = 0
        self.drop_skip = set()          # those nobody got into: left till the next muster
        self.field_tried, self.field_target, self.field_ahead = [], None, None
        self.load_memory, self.sent_full, self.call_at = [], 0, -1e9
        self.not_men = []               # tile points found to hold no men
        self.tanks_only = []            # (tile x, y, until): a box there held
                                        # tanks alone, for a Dropship without room
        self.tanks_skipped = 0
        self.called = {}                # places looked at for men -> not before
        self.load_aim = self.load_orders = self.load_misses = 0
        self.load_said, self.load_next, self.load_idle = -1e9, None, 0
        self.misses_mustered = 0
        self.window_tries, self.window_rest = 0, -1e9
        self.seen_field = (0, 0)
        self.watch = self.picture = None
        self.picture_at = -1e9          # when the main loop's picture was taken
        self.board = None               # the situation board (bot/board.py): log only
        self.field_ship, self.field_ready = None, -1e9
        self.field_tries = self.field_aboard = 0
        self.field_sent, self.field_nogain, self.field_empty = False, 0, 0
        self.repair_ship, self.repair_stage, self.repair_tries = None, None, 0
        self.muster_at = -1e9
        self.army_called_home = False
        self.ears, self.heard_at, self.go = None, -1e9, None
        self.ally_names = set()         # names read in an ally's colour
        self.answers = []               # lines owed to an ally's word (answer_line)
        self.answered = {}              # (name, what was said) -> when it was answered
        self.last_go, self.redrop = None, False   # the last word obeyed; tried again
        self.home_at, self.came_full = -1e9, 0    # home from a drop; found full after
        self.home_given = []            # the tiles of the Dropships that stayed at the
                                        # field or were given men just after the others
                                        # came home (came_full: not those)
        self.turned_back = False        # the last drop came home with its men on purpose
        self.go_tried = -1e9
        self.front_waited = None        # the word that waits for Russia's front (said once)
        self.russia_seen = []           # looks at Russia's brown on the minimap: (when, pixels)
        self.at_front = False           # the drop was sent to Russia's front (judge_drop)
        self.fleet_at = None            # the point under his fleet the look's rule gave
        # (the Dropships with Russia's army, cycle "with": where they hold,
        # where and when they set off for it, the last look for its army)
        self.with_at, self.with_from = None, None
        self.with_since, self.with_looked, self.with_first = -1e9, -1e9, -1e9
        self.drop_front = False         # the drop is aimed at Russia's front, and follows it
        self.front_looked = -1e9        # when the front was last looked for in flight
        self.ashore = None              # the men put down: [where, toward, when, looks left]
        self.front_jump = None          # a front seen far from the drop point, once
        self.front_men = None           # Russia's foremost men at the battle flown to
        self.men_aboard = False         # men were sent aboard since the last drop
        self.field_seats = {}           # the seats seen taken in each Dropship at the
                                        # field (with the men sent in since), by its tile
        self.drop_men = None            # the men reckoned aboard those that flew
                                        # (None: not known, a full load each)
        self.cycle, self.cycle_at, self.cycle_far = "home", -1e9, 0.0
        self.drop_sent = 0              # Dropships that flew on the last drop
        self.drop_stayed = 0            # and those on the key that stayed home
        self.home_known = 0             # of them, those whose tiles at the field
                                        # were known when the others came home
        # the drop's reflexes (phase 3c): where it unloads, the city it is
        # for, how many flew, the most counted on the key in flight and of
        # them those still flying; where and when they set off; the key of
        # those flying (None: the drop key); where they wait for an opening
        self.drop_at = self.drop_home = self.drop_most = self.drop_last = None
        self.drop_flew = self.drop_lost_seen = self.drop_none = 0
        self.drop_from, self.drop_sent_at, self.drop_arrive = None, -1e9, -1e9
        self.drop_origin = None         # where the drop set off from home
        self.flight_key = self.spare_flight = None
        self.air = None                 # the fighters' own state (bot/norway_air.py)
        self.drop_counted = self.drop_key_at = -1e9
        self.drop_shown = None          # the Dropships the flight's key showed then
        self.zone_bad = self.zone_good = 0
        # the camera's looks at the drop zone (step 7b.3): the last one, when
        # one was last tried, the most of Russia's men one saw there at this
        # drop, and the looks running that found Russia's attack gone
        self.zone_look, self.zone_looked = None, -1e9
        self.russia_most = self.russia_gone = 0
        self.unread_said = set()        # UNREAD colours said for this drop
        self.hold_at, self.hold_since, self.hold_from = None, -1e9, None
        self.wait_until = None          # the drop's one deadline for its waits
        self.drop_reflexes = None
        self.drops = self.marines = self.repairs = self.repair_i = 0
        self.trained_at = self.repair_at = -1e9
        self.barracks_rally = self.scvs_home = False
        self.drop_board_at, self.drop_boardable = -1e9, True
        self.mine_stage, self.mine_next = "wait", -1e9
        self.mine_round = self.spawn_tries = self.vulture_count = 0
        # (the mines' work in steps, trial 72: the next of the small boxes
        # and the Vultures on the key so far; the camp's looks and boxes;
        # the next Vulture of a round and the orders it has taken)
        self.spawn_at = self.spawn_got = 0
        self.spawn_began, self.camp_work = -1e9, None
        self.mine_i = self.mine_given = 0
        # (trial 74: whether a mine was laid is read off its Vulture. The
        # spots ordered on, those an order laid no mine on or the game
        # refused, those that hold a mine; each Vulture's last order: its
        # spot and the number of mines read on its panel before it)
        self.mine_tried, self.mine_bad, self.mine_held = set(), set(), set()
        self.mine_last = {}
        self.mines_ordered = self.mines_laid = self.mines_failed = 0
        self.at = {}                    # building -> tile where it landed
        # lost buildings rebuilt (step 7b.5): kind -> its Rebuild while one
        # is made; whether the game refused the Starport (no Factory);
        # whether a building under construction may be selected (every Esc
        # is then held back: it is the building's Cancel); and whether the
        # Dropships' repair is holding its SCVs back (one is building)
        self.rebuild = {}
        self.factory_lost = self.unfinished_selected = False
        self.esc_held = 0
        # (the review of step 7b.5) whether the card's only-Cancel may be a
        # mode a key of ours brought up; until when a building of ours
        # making units may be selected; a let-go that failed tried again
        self.mode_ours = False
        self.making_until = self.let_go_next = -1e9
        # (the fourth review) a left click off the card since the key that
        # brought our mode up (it may have selected a building, not been
        # the mode's click), and the selection panel as it was at that
        # key; and the let-goes that found no key of ours, running
        self.mode_clicked, self.mode_panel = False, None
        self.let_go_fails = 0
        # until when a building that could not be let go of after an order
        # may be selected and making units (ended by a let-go that takes)
        self.left_until = -1e9
        # (the third review) every building a rebuild has placed, or tower
        # ordered, until it is seen standing: [kind, part, its middle,
        # until when it may be under construction]; and when the last box,
        # number key or click that may have selected something was given
        self.sites = []
        self.selected_at = -1e9
        # (trial 72) a building let go by eye: when each key of ours last
        # showed no units, pressed to let one go; the places (tiles, until
        # when) where a box round what was seen took no unit; and when each
        # place was last looked at for units of ours to box
        self.key_empty, self.eye_missed, self.eye_looked = {}, [], {}
        self.walk_at = 0                # (and the keys pressed again in turn)
        self.repair_held = False
        self.army_held = {}
        # what the Russia bot's box helpers keep count of
        self.boxes = self.empty = self.empty_skipped = 0
        self.scout_frame = None


def lift(io, mapdata, st, kind, dest=None, key=None):
    """Lift one of Norway's buildings (picked where it stands at the
    start), put it on a key if asked, and float it to a map point.
    True if it went up."""
    b = norway_buildings(mapdata).get(kind)
    clear_modes(io)
    if b is None or not pick(io, b):
        io.log(f"norway: the {kind} was not found")
        return False
    io.sleep(0.2)
    if live.move_shown(io.card()):
        # something in the air is selected, not this building on the ground
        # (trial 50: a floating Starport, whose bottom-right button is Land)
        clear_modes(io)
        io.log(f"norway: the {kind} was not picked (something else was)")
        return False
    io.click(*trial.LIFT_BUTTON)
    io.sleep(0.15)
    io.key("l")                         # (the button, and its key, in case)
    io.sleep(0.4)
    if not live.move_shown(io.card()):  # a lifted building shows Move
        io.log(f"norway: the {kind} did not lift")
        return False
    if key:
        io.combo("ctrl", key)
        io.sleep(0.04)
    if dest:
        io.click(*live.minimap_point(*dest), button="right")
        io.sleep(0.05)
    st.lifted[kind] = io.now()
    io.log(f"norway: {kind} lifted" + (f", flying to {dest_name(mapdata, dest)}"
                                       if dest else ""))
    return True


# The landing (or building) footprint: a see-through green tint where the
# ground is free, red where something is in the way (the owner, trial 53).
# Measured in trial 54: green about (28, 90, 20), red about (100, 40, 25),
# grass (29, 34, 16). The bot hovers over a spot, looks, and moves the
# spot a tile at a time until no square is red. It never clicks without
# having seen the footprint (trial 54: unseen, it clicked on red).
FOOTPRINT = {"Barracks": (4, 3), "Starport": (4, 3), "Factory": (4, 3),
             "Command": (4, 3), "Engineering": (4, 3), "depot": (3, 2)}
OUTLINE_RED = 300              # red pixels: a square is red, do not land
NUDGES = [(0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1),
          (-1, -1), (2, 0), (-2, 0), (0, 2), (0, -2), (2, 2), (-2, 2), (2, -2),
          (-2, -2)]            # tiles the spot is moved by, nearest first
# The Starport (the owner): its footprint must sit exactly on the Control
# Tower's light green box, or the tower is not taken. So it is never moved
# off the spot found from the box.
EXACT_KINDS = ("Starport",)
PORT_MOUSE = (156, 5)          # tile the mouse is put on to land the Starport
                               # (the owner, after trial 56: "put the mouse
                               # cursor exactly on (156, 5)"); it is not moved


def footprint_size(label):
    for name, size in FOOTPRINT.items():
        if name.lower() in label.lower():
            return size
    return (4, 3)


FOOTPRINT_SEEN = 0.5           # share of a footprint-sized box tinted: it is there
ALIGN_TRIES = 3                # mouse corrections to bring the footprint onto a spot


def tints(a):
    """Masks of the footprint's green and red tint in an RGB array (the
    box's bright green lines, G over 145, are left out)."""
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    green = (G > 70) & (G < 145) & (G > R + 35) & (G > B + 45)
    red = (R > 70) & (G * 100 < R * 55) & (B * 100 < R * 50)
    return green, red


def footprint_at(picture, sx, sy, size=(4, 3)):
    """Where the game draws the footprint near a screen point: (left, top,
    right, bottom, red pixels inside), or None. Trial 56: the footprint is
    not centred on the mouse (it stood 2 tiles right and 1 down of it), so
    it is found in the picture: the footprint-sized box with the most tint."""
    import numpy as np
    tile = 32 * live.ZOOM
    w, h = int(size[0] * tile), int(size[1] * tile)
    l, t, r, b = live.GAME_AREA
    x0, y0 = max(l, int(sx - w - 2 * tile)), max(t, int(sy - h - 2 * tile))
    x1, y1 = min(r, int(sx + w + 2 * tile)), min(b, int(sy + h + 2 * tile))
    if x1 - x0 <= w or y1 - y0 <= h:
        return None
    a = np.asarray(picture.convert("RGB").crop((x0, y0, x1, y1))).astype(int)
    green, red = tints(a)
    m = (green | red).astype(np.int64)
    I = np.pad(m.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    sums = I[h:, w:] - I[:-h, w:] - I[h:, :-w] + I[:-h, :-w]
    j, i = np.unravel_index(int(sums.argmax()), sums.shape)
    if sums[j, i] < FOOTPRINT_SEEN * w * h:
        return None
    reds = int(red[j:j + h, i:i + w].sum())
    return (x0 + int(i), y0 + int(j), x0 + int(i) + w, y0 + int(j) + h, reds)


def outline_colour(picture, sx, sy, size=(4, 3)):
    """"green" (no square red), "red" (some square red) or None (no
    footprint seen) for the footprint drawn near a screen point."""
    fp = footprint_at(picture, sx, sy, size)
    if fp is None:
        return None
    return "red" if fp[4] >= OUTLINE_RED else "green"


def aligned(io, cx, cy, label, size):
    """Move the mouse until the footprint's middle is within half a tile
    of (cx, cy). The game hangs the footprint from the tile under the
    mouse (its top-left tile), so the mouse starts on that tile; if the
    footprint is read elsewhere the mouse is moved by what it is off and
    it is read again. (mouse point, footprint read at that point), or
    (None, None) if none is seen or it will not settle."""
    tile = 32 * live.ZOOM
    mx = cx - (size[0] - 1) * tile / 2
    my = cy - (size[1] - 1) * tile / 2
    for _ in range(ALIGN_TRIES):
        io.hover(int(mx), int(my))
        io.sleep(0.15)
        fp = footprint_at(io.shot(label, keep=False), cx, cy, size)
        if fp is None:
            return None, None
        ox = cx - (fp[0] + fp[2]) / 2
        oy = cy - (fp[1] + fp[3]) / 2
        if abs(ox) <= tile / 2 + 2 and abs(oy) <= tile / 2 + 2:
            return (int(mx), int(my)), fp
        mx, my = mx + ox, my + oy
    return None, None


def green_spot(io, sx, sy, label, nudges=None, fixed=False):
    """With a building's footprint on the cursor (placing or landing):
    bring the footprint onto the spot and the spots round it, a tile at a
    time, until it shows no red square. The mouse point to click, or None
    (red all round, or no footprint seen: never click blind). Without a
    way to hover (tests), the spot itself."""
    if getattr(io, "hover", None) is None:
        return sx, sy
    l, t, r, b = live.GAME_AREA
    tile = 32 * live.ZOOM
    size = footprint_size(label)
    seen = []
    for dx, dy in nudges or NUDGES:
        x, y = sx + dx * tile, sy + dy * tile
        if not (l + 40 < x < r - 40 and t + 40 < y < b - 40):
            continue
        try:
            if fixed:                   # the mouse stays where it is put
                io.hover(int(x), int(y))
                io.sleep(0.15)
                mouse = (int(x), int(y))
                fp = footprint_at(io.shot(label, keep=False), x, y, size)
            else:
                mouse, fp = aligned(io, x, y, label, size)
        except Exception:
            return None
        colour = None if fp is None else (
            "red" if fp[4] >= OUTLINE_RED else "green")
        seen.append(colour)
        if colour == "green":
            if (dx, dy) != (0, 0):
                io.log(f"norway: {label}: red where aimed, green {dx}, {dy} "
                       f"tiles off: landing there")
            if mouse != (int(x), int(y)):
                io.log(f"norway: {label}: the mouse at {mouse} puts the "
                       f"footprint on the spot")
            return mouse
        if colour is None and (dx, dy) == (0, 0):
            break                       # no footprint seen: do not click
    io.shot(label + "-red")
    if seen and seen[0] is None:
        io.log(f"norway: {label}: no footprint seen under the cursor, not "
               f"clicking (picture '{label}-red')")
    else:
        io.log(f"norway: {label}: the footprint stayed red round the spot "
               f"(picture '{label}-red')")
    return None


# Where the Starport must land to take the Control Tower: the game draws a
# thin bright green box there, 4 x 3 tiles (the owner's recording; line
# colour about (30, 150, 30) to (60, 240, 70)). The Starport's tinted
# footprint is lined up with it: the click is the box's middle.
TOWER_LOOK = 6                 # tiles round the spot the box is looked for in
TOWER_SIZE = (4, 3)            # tiles: the box is a Starport's size
TOWER_SLACK = 0.5              # tiles the box's size may be off by


def tower_box(picture, sx, sy):
    """The bright green box near the screen point: (left, top, right,
    bottom) in screen pixels, or None."""
    import numpy as np
    tile = 32 * live.ZOOM
    half = TOWER_LOOK * tile
    l, t, r, b = live.GAME_AREA
    x0, y0 = max(l, int(sx - half)), max(t, int(sy - half))
    x1, y1 = min(r, int(sx + half)), min(b, int(sy + half))
    a = np.asarray(picture.convert("RGB").crop((x0, y0, x1, y1))).astype(int)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    line = (G > 140) & (G > R + 80) & (G > B + 80)
    def lines(counts, length, want, centre):
        """The pair of long lines `want` tiles apart nearest `centre`."""
        idx = np.nonzero(counts >= length)[0]
        runs = []
        for i in idx:                   # neighbouring pixels: one line
            if runs and i - runs[-1][-1] <= 3:
                runs[-1].append(int(i))
            else:
                runs.append([int(i)])
        ends = [(run[0], run[-1]) for run in runs]
        best = None
        for i, (a0, _) in enumerate(ends):
            for _, b1 in ends[i + 1:]:
                if abs((b1 - a0) / tile - want) <= TOWER_SLACK:
                    d = abs((a0 + b1) / 2 - centre)
                    if best is None or d < best[0]:
                        best = (d, a0, b1)
        return best

    rows = lines(line.sum(axis=1), 1.5 * tile, TOWER_SIZE[1], sy - y0)
    cols = lines(line.sum(axis=0), 1.0 * tile, TOWER_SIZE[0], sx - x0)
    if rows is None or cols is None:
        return None
    return (x0 + cols[1], y0 + rows[1], x0 + cols[2], y0 + rows[2])


def port_spot(io, sx, sy, quiet=False):
    """The Starport on the light green box, the owner's way (their
    recording: Land, then a click with the mouse near the box's top-left
    corner). The game puts a landing building's top-left tile under the
    mouse (trials 56, 57: with the mouse on the box's middle, or on
    (156, 5), the footprint stood 2 tiles right of the box). So the mouse
    goes on the box's top-left tile, and is moved once more if the
    footprint is still off. The mouse point, "red" if the footprint there
    shows red, or None if no box is seen."""
    if getattr(io, "hover", None) is None:
        return None
    tile = 32 * live.ZOOM
    io.hover(int(sx), int(sy))
    io.sleep(0.15)
    try:
        box = tower_box(io.shot("land-tower", keep=False), sx, sy)
    except Exception:
        box = None
    if box is None:
        if not quiet:
            io.log("norway: land-starport: no light green box seen, the "
                   f"mouse goes on {PORT_MOUSE}")
        return None
    mx, my = box[0] + tile / 2, box[1] + tile / 2
    fp = None
    for _ in range(ALIGN_TRIES):
        io.hover(int(mx), int(my))
        io.sleep(0.15)
        fp = footprint_at(io.shot("land-starport", keep=False),
                          (box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        if fp is None:
            break
        ox, oy = box[0] - fp[0], box[1] - fp[1]
        if abs(ox) <= tile / 3 and abs(oy) <= tile / 3:
            break
        mx, my = mx + ox, my + oy
    if fp is not None and fp[4] >= OUTLINE_RED:
        io.shot("land-starport-red")
        io.log("norway: land-starport: on the light green box, but red "
               "shows (picture 'land-starport-red')")
        return "red"
    io.log(f"norway: land-starport: the mouse at {int(mx)}, {int(my)} puts "
           f"the Starport on the light green box")
    return int(mx), int(my)


def tower_spot(io, sx, sy, label):
    """The Starport hovered over Russia's spot: if the tower's light green
    box shows, the screen point that puts the Starport's footprint level
    with it; else the spot itself."""
    hover = getattr(io, "hover", None)
    if hover is None:
        return sx, sy
    hover(int(sx), int(sy))
    io.sleep(0.12)
    try:
        box = tower_box(io.shot(label, keep=False), sx, sy)
    except Exception:
        return sx, sy
    if box is None:
        io.log(f"norway: {label}: no light green box seen, "
               f"landing on Russia's Starport's spot")
        return sx, sy
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    io.log(f"norway: {label}: lined up on the light green box "
           f"({int(x - sx)}, {int(y - sy)} px off Russia's Starport's spot)")
    return int(x), int(y)


def clear_modes(io):
    """Out of any placing or targeting mode (Esc twice)."""
    io.key("esc")
    io.sleep(0.08)
    io.key("esc")
    io.sleep(0.08)


def is_down(io, key):
    """True if the building on `key` has landed: pressed, and read twice a
    moment apart, its card shows a building's buttons, not Move (trial 50:
    one quick read still showed the SCV's build menu)."""
    io.key(key)
    io.sleep(0.25)
    if not live.building_card(io.card()):
        return False
    io.sleep(0.25)
    return live.building_card(io.card())


BUILDING_SPEED = 0.75          # tiles a second a lifted building flies (trial
                               # 60: the Command Center, 68 tiles in about 90 s)
LAND_SETTLE = 15               # seconds after a landing click before another
LAND_SLACK = 15                # seconds past its flight time before another
LAND_LOOK = 5                  # seconds between looks whether it is down


def cc_due(mapdata, st):
    """When the Command Center, told to land by Kiruna, should be down at
    the latest (its flight from home, and some slack)."""
    cc = norway_buildings(mapdata).get("Command Center")
    if cc is None or "Command Center" not in st.lifted:
        return -1e9
    tx, ty = KIRUNA_LAND[0]
    d = ((cc["x"] / T - tx) ** 2 + (cc["y"] / T - ty) ** 2) ** 0.5
    return st.lifted["Command Center"] + d / BUILDING_SPEED + LAND_SLACK


def dest_name(mapdata, xy):
    return trial.place_name(mapdata, *xy) if xy else "-"


def land(io, kind, spots, st):
    """Land a lifted building (on its key) at the first of `spots` (map
    pixels of its middle) the game takes. True if it is down: once it
    has landed the key shows a building, not Move."""
    key = KEYS[kind]
    l, t, r, b = live.GAME_AREA
    clear_modes(io)
    for x, y in spots:
        if kind in st.land_tried and is_down(io, key):
            st.landed.add(kind)
            io.log(f"norway: {kind} found down (it landed after an earlier click)")
            return True                 # down already (from an earlier try)
        io.key(key)
        io.sleep(0.15)
        if not live.move_shown(io.card()):
            return False                # the key does not hold it in the air
        cam = trial.look_at(io, *trial.centred(x, y), wait=0.25)
        sx, sy = live.on_screen(x, y, cam)
        if not (l + 40 < sx < r - 40 and t + 40 < sy < b - 40):
            continue
        # (where the screen really is, to note where it lands)
        view = live.view_after_click(*live.minimap_point(*trial.centred(x, y)))
        io.click(*LAND_BUTTON)
        io.sleep(0.15)
        exact = kind in EXACT_KINDS
        spot = port_spot(io, sx, sy) if exact else None
        if spot is None:
            spot = green_spot(io, sx, sy, "land-" + kind.split()[0].lower(),
                              nudges=[(0, 0)] if exact else None, fixed=exact)
        elif spot == "red":
            spot = None
        if spot is None:
            clear_modes(io)
            continue
        io.click(*spot)
        io.sleep(0.3)
        if live.placing_shown(io.card()):
            clear_modes(io)             # refused there: the next spot
            continue
        st.land_tried.add(kind)
        st.land_clicked[kind] = io.now()
        # where it comes down, for later (the repair): the footprint hangs
        # from the tile under the mouse, and this is its middle
        size = footprint_size("land-" + kind)
        st.at[kind] = (view[0] + spot[0] // live.TILE_PX + size[0] / 2,
                       view[1] + spot[1] // live.TILE_PX + size[1] / 2)
        io.log(f"norway: {kind} told to land by {x // T}, {y // T} (one "
               f"click; it comes down when it gets there)")
        # One accepted click is the whole landing (the owner, trial 60:
        # the Command Center, still a minute's flight away, was given a
        # new spot every few seconds and came down a minute late). The
        # building flies there and lands; the caller only looks, later,
        # whether it is down.
        if is_down(io, key):
            st.landed.add(kind)
            io.log(f"norway: {kind} landed by {x // T}, {y // T}")
            return True
        return False
    return False


# ------------------------------------------------------------ the exact view
# (After trial 59.) Where a click on the minimap really puts the screen is
# known to the tile (live.view_after_click). Norway uses it wherever one
# thing has to be clicked or a building put on a chosen tile; the Russia
# bot's camera helpers stay as they are for its own play.
FREE_MIDDLE = (960, 400)       # the middle of the screen that is free of panels


def look(io, tx, ty, at=FREE_MIDDLE, wait=0.25):
    """Move the view so that tile point (tx, ty) comes near screen point
    `at` (the view moves in steps of two tiles, so within a tile of it).
    The view (left, top) in tiles, for live.tile_xy."""
    px, py = live.click_for_view(tx - at[0] / live.TILE_PX,
                                 ty - at[1] / live.TILE_PX)
    io.click(px, py)
    io.sleep(wait)
    return live.view_after_click(px, py)


def look_at_view(io, view, wait=0.25):
    """Move the view to a known top-left tile."""
    io.click(*live.click_for_view(*view))
    io.sleep(wait)
    return live.view_after_click(*live.click_for_view(*view))


def on_view(tx, ty, view):
    """Screen pixel (whole numbers) of a tile point in a view."""
    x, y = live.tile_xy(tx, ty, view)
    return int(round(x)), int(round(y))


def in_free_area(x, y, margin=30):
    """A screen point inside the game view by `margin`, and out of the
    screen's edge zone (the cursor left there scrolls the view)."""
    l, t, r, b = live.GAME_AREA
    return l + margin < x < r - margin and t + margin < y < b - margin and \
        not live.in_edge_zone(x, y)


def box_within(a, z, margin=4):
    """The box from screen point a to screen point z, cut to the game view
    (`margin` pixels inside it) and with both corners out of the screen's
    edge zone: a box that begins or ends there scrolls the view (trial
    72; live.EDGE_ZONE)."""
    l, t, r, b = live.GAME_AREA
    x0, y0 = live.off_edge(max(l + margin, a[0]), max(t + margin, a[1]))
    x1, y1 = live.off_edge(min(r - margin, z[0]), min(b - margin, z[1]))
    return (x0, y0, x1, y1)


def pick(io, b):
    """Click one of our buildings where it stands, with the exact view
    (one click); if that does not show a building's buttons, the Russia
    bot's way (several tries round where it thinks the building is)."""
    tx, ty = b["x"] / T, b["y"] / T
    view = look(io, tx, ty)
    x, y = on_view(tx, ty, view)
    if in_free_area(x, y, 5):
        io.click(x, y)
        io.sleep(0.12)
        if live.building_card(io.card()):
            return True
    return trial.pick_building(io, b)


# ------------------------------------------------------- the Shetland drop
LOAD_WAIT = 1.0                # seconds the men are given to walk in
UNLOAD_TRIES = 2


def drop_on_shetland(io, mapdata):
    """The starting Dropship takes the men beside it and unloads them on
    Shetland: the men boxed and right-clicked onto it, the Dropship clicked,
    U, then a click on Shetland on the minimap.

    Trials 51 to 59 (found in the recordings): the right-click and the
    click were aimed with the Russia bot's camera, two tiles above the
    Dropship, so nobody boarded, the Dropship was never picked on its own,
    U did nothing, and the click on the minimap only moved the view. Then
    the army's box took the Dropship along to Finland."""
    d = next((a for a in mapdata["slots"][SLOT]["air"]
              if a["type"] == "Dropship"), None)
    if d is None:
        return False
    tx, ty = d["x"] / T, d["y"] / T
    view = look(io, tx, ty, wait=0.2)
    x0, y0, x1, y1 = LOAD_BOX
    a = on_view(tx + x0, ty + y0, view)
    z = on_view(tx + x1, ty + y1, view)
    box = box_within(a, z, 3)
    ship = on_view(tx, ty, view)
    if box[2] - box[0] > 20 and box[3] - box[1] > 20:
        io.drag(*box)
        io.sleep(0.1)
        io.click(*ship, button="right")     # the men walk in
        io.sleep(LOAD_WAIT)
    for attempt in range(UNLOAD_TRIES):
        io.click(*ship)                     # the Dropship alone
        io.sleep(0.12)
        if not live.move_shown(io.card()):
            io.sleep(0.4)
            continue
        io.key("u")                         # unload: a target is asked for
        io.sleep(0.12)                      # (only Cancel shows) if anyone
        if live.placing_shown(io.card()):   # is aboard
            io.click(*live.mm_point(SHETLAND[0] / T, SHETLAND[1] / T))
            io.sleep(0.05)
            io.log("norway: the Dropship goes to unload on Shetland")
            return True
        io.sleep(0.5)                       # nobody aboard yet: once more
    clear_modes(io)
    io.log("norway: the Dropship was not sent to Shetland (it was not "
           "picked, or nobody had boarded)")
    return False


def shetland_buildings(mapdata):
    """The enemy's buildings on Shetland's island (tile points), those
    that shoot first."""
    bx, by = SHETLAND[0] / T, SHETLAND[1] / T
    out = [(b["type"], b["x"] / T, b["y"] / T)
           for b in mapdata["slots"].get(SHETLAND_OWNER, {}).get("buildings", [])
           if abs(b["x"] / T - bx) <= SHETLAND_REACH and
           abs(b["y"] / T - by) <= SHETLAND_REACH]
    out.sort(key=lambda b: b[0] not in FIRST_KINDS)
    # before any building, the island's own soldiers (the owner, trial 65:
    # the men dropped must kill the white marines before the turret): an
    # attack-move onto where they stand
    men = [(u[0] / T, u[1] / T)
           for u in mapdata["slots"].get(SHETLAND_OWNER, {}).get("units", [])
           if abs(u[0] / T - bx) <= SHETLAND_REACH and
           abs(u[1] / T - by) <= SHETLAND_REACH]
    if men:
        out.insert(0, ("the island's soldiers",
                       sum(p[0] for p in men) / len(men),
                       sum(p[1] for p in men) / len(men)))
    return out


def attack_on_shetland(io, mapdata):
    """The men dropped on Shetland attack its buildings in turn (the
    owner's game: the island's turret and depot were down before their
    Factory floated in). The island is boxed, then A and a click on each
    building, the later ones queued with Shift. True if ordered."""
    targets = shetland_buildings(mapdata)
    if not targets:
        return False
    clear_modes(io)
    view = look(io, SHETLAND[0] / T, SHETLAND[1] / T)
    x0, y0, x1, y1 = SHETLAND_BOX
    a, z = on_view(x0, y0, view), on_view(x1, y1, view)
    io.drag(*box_within(a, z))
    io.sleep(0.15)
    if not live.move_shown(io.card()):
        io.shot("shetland-nobody")
        io.log("norway: nobody of ours seen on Shetland (picture "
               "'shetland-nobody')")
        return False
    first = True
    pic = io.shot("shetland", keep=False)
    left = []
    for kind, tx, ty in targets:
        # only what still shows in the island owner's colour on the minimap
        # (trial 66: at the second attack the turret and depot were down
        # and our own Factory had landed there; the attack click fell on
        # it and our men shot it)
        still = live.slot_at(pic, tx, ty, SHETLAND_OWNER)
        if still is not None and not still:
            continue
        left.append((kind, tx, ty))
    if not left:
        clear_modes(io)
        io.log("norway: nothing of the island's owner is left on Shetland: "
               "no attack")
        return False
    targets = left
    for kind, tx, ty in targets:
        x, y = on_view(tx, ty, view)
        if not in_free_area(x, y, 5):
            continue
        if first:
            io.key("a")
            io.sleep(0.05)
            io.click(x, y)
        else:
            io.combo("shift", "a")
            io.sleep(0.05)
            io.click_with("shift", x, y)
        io.sleep(0.08)
        first = False
    io.log("norway: the men on Shetland attack " +
           ", ".join(f"{k} {int(x)},{int(y)}" for k, x, y in targets))
    return True


# Shetland after Finland (the owner, after trial 61: every marine goes to
# Finland first). The Dropship has not moved from where it starts. Once
# Finland is clear it is picked there, put on a key and flown to a spot
# beside the army's waiting place; when Russia's Starport is down the
# army's smallest key walks into it, it unloads on Shetland's beacon, and
# the men attack the island's turret and depot (as in the owner's game).
SHIP_KEY = "0"
SHIP_PICKUP = (151.0, 18.5)    # tile point it waits at, beside the army
SHIP_FLIGHT = 20               # seconds from Oslo to there
SHIP_BOARD = 4                 # seconds before the first look at who is aboard
SHIP_POLL = 3                  # seconds between those looks
SHIP_POLLS = 8                 # looks at most (about 25 s)
SHIP_TRIES = 3                 # boardings tried
SHIP_LATEST = 45               # seconds after Finland it goes even if
                               # Russia's Starport still stands
SHETLAND_TRIP = 26             # seconds from there to Shetland


def call_ship(io, mapdata, st):
    """The Dropship, picked where it starts, onto its key and off to the
    pick-up spot. True if it went."""
    d = next((a for a in mapdata["slots"][SLOT]["air"]
              if a["type"] == "Dropship"), None)
    if d is None:
        return False
    clear_modes(io)
    tx, ty = d["x"] / T, d["y"] / T
    view = look(io, tx, ty, wait=0.2)
    io.click(*on_view(tx, ty, view))
    io.sleep(0.12)
    if not live.move_shown(io.card()):
        io.shot("no-dropship")
        io.log("norway: the Dropship was not found where it starts (picture "
               "'no-dropship'): no drop on Shetland")
        return False
    io.combo("ctrl", SHIP_KEY)
    io.sleep(0.05)
    io.click(*live.mm_point(*SHIP_PICKUP), button="right")
    io.sleep(0.05)
    io.log(f"norway: the Dropship (key {SHIP_KEY}) flies to the army for "
           f"the men for Shetland")
    return True


def shetland_step(io, mapdata, st):
    """One step of taking Shetland after Finland. Each call does one
    short thing or nothing."""
    now = io.now()
    if not st.finland_clear or st.ship_stage == "done":
        return
    if st.ship_stage == "wait":
        st.ship_clear_at = now
        st.ship_stage = "flying" if call_ship(io, mapdata, st) else "done"
        st.ship_next = now + SHIP_FLIGHT
    elif st.ship_stage == "flying" and now >= st.ship_next and \
            (st.port_gone or now - st.ship_clear_at >= SHIP_LATEST):
        if not st.army_keys:
            st.ship_stage = "done"
            return
        # the key with the most men (eight get in). Trial 62: the smallest
        # key held two men; and the click, aimed at where the Dropship had
        # been sent, fell a tile beside it, so nobody got in, three times
        keys = sorted(st.army_keys, key=lambda k: -st.army_held.get(k, 12))
        key = keys[st.ship_tries % len(keys)]
        st.ship_tries += 1

        def ship():
            io.key(SHIP_KEY)
            io.sleep(0.15)
            return live.move_shown(io.card())
        # the men standing by it, as the bot sees them (trial 68: the key
        # with "the most men" had three left after Finland and Murmansk,
        # and three men could not take the island); by the key only if
        # none are seen
        seen = board_by_sight(io, SHIP_KEY)
        sent = seen or men_into(io, key, ship)
        st.ship_stage, st.ship_next = "boarding", io.now() + SHIP_BOARD
        if seen:
            io.log(f"norway: {seen} men seen by the Dropship board it for "
                   f"Shetland")
        elif sent:
            io.log(f"norway: the men on key {key} board the Dropship for "
                   f"Shetland")
    elif st.ship_stage == "boarding" and now >= st.ship_next:
        clear_modes(io)
        io.key(SHIP_KEY)
        io.sleep(0.15)
        # how many are aboard, by their pictures on its card (trial 64:
        # twelve men were told to board, one was in after 6 s, and it left
        # with him alone): it waits until it is full, or nobody more has
        # come in for a while
        aboard = live.cargo_seats(io.shot("ship", keep=False))   # seats taken
        st.ship_polls += 1
        more = 0
        if aboard < DROP_SEATS and st.ship_polls < SHIP_POLLS and \
                aboard <= st.ship_aboard and st.ship_polls >= 2:
            more = board_by_sight(io, SHIP_KEY)     # nobody more came: others
        if aboard < DROP_SEATS and st.ship_polls < SHIP_POLLS and \
                (aboard > st.ship_aboard or st.ship_polls < 3 or more):
            st.ship_aboard = aboard
            st.ship_next = io.now() + SHIP_POLL
            return
        st.ship_aboard = aboard
        if aboard and live.move_shown(io.card()) and someone_aboard(io):
            # the unload is given on the game screen, on the island's
            # beacon (the owner, after trial 62: the minimap is too coarse
            # for an island this small). The view first: with U asked, a
            # click on the minimap would be the target
            view = look(io, SHETLAND[0] / T, SHETLAND[1] / T)
            io.key("u")
            io.sleep(0.15)
            if live.placing_shown(io.card()):
                io.click(*on_view(SHETLAND[0] / T, SHETLAND[1] / T, view))
                io.sleep(0.05)
                io.log(f"norway: the Dropship goes to unload {aboard} men on "
                       f"Shetland's beacon (a click on the island on the "
                       f"screen)")
                st.ship_stage, st.ship_next = "over", io.now() + SHETLAND_TRIP
                return
        clear_modes(io)
        if st.ship_tries >= SHIP_TRIES:
            io.shot("nobody-aboard")
            io.log("norway: nobody got aboard the Dropship (picture "
                   "'nobody-aboard'): no drop on Shetland")
            st.ship_stage = "done"
        else:
            st.ship_stage = "flying"        # once more
            st.ship_polls = st.ship_aboard = 0
    elif st.ship_stage == "over" and now >= st.ship_next:
        st.shetland_attacks += 1
        attack_on_shetland(io, mapdata)
        st.ship_next = io.now() + SHETLAND_EVERY
        if st.shetland_attacks >= SHETLAND_ATTACKS:
            st.ship_stage = "back"
            st.ship_next = io.now() + 2
    elif st.ship_stage == "back" and now >= st.ship_next:
        # the Dropship is saved (the owner, trial 64): anyone still aboard
        # is put down on the beacon first; then it flies home to the other
        # Dropships, to be repaired and loaded again
        clear_modes(io)
        io.key(SHIP_KEY)
        io.sleep(0.15)
        if not live.move_shown(io.card()):
            st.ship_stage = "done"          # it is lost
            io.log("norway: the Shetland Dropship is gone")
            return
        left = live.cargo_count(io.shot("ship", keep=False))
        if left and st.ship_unloads < 2:
            st.ship_unloads += 1
            view = look(io, SHETLAND[0] / T, SHETLAND[1] / T)
            io.key("u")
            io.sleep(0.15)
            if live.placing_shown(io.card()):
                io.click(*on_view(SHETLAND[0] / T, SHETLAND[1] / T, view))
                io.sleep(0.05)
                io.log(f"norway: {left} still aboard the Dropship at "
                       f"Shetland: unloaded on the beacon again")
            clear_modes(io)
            st.ship_next = io.now() + 8
            return
        io.click(*live.mm_point(*DROP_RALLY), button="right")
        io.sleep(0.05)
        io.log("norway: the Shetland Dropship flies home to the other "
               "Dropships")
        st.ship_stage = "done"


# ----------------------------------------------------------------- the SCVs
# What went wrong before (trials 51 to 59, found in the recordings):
# - the two new SCVs come out of the Command Center at about 7 and 10 s,
#   just as the army's box is dragged round it, so they went on army key 2
#   and marched to Finland and Murmansk with the marines;
# - from trial 56 on, "is this an SCV?" looked for the Build button in a
#   picture that held the first command button only, so it said no every
#   time, also with an SCV selected (trial 59: ten times);
# - units on the move show a white Move button, which the check fitted on
#   the yellow one does not know;
# - with two SCVs selected the game shows no Build buttons at all (the
#   owner's recording): a building can only be ordered with one selected.
# Now: SCVs (and the Dropship) are taken out of every army box by their
# picture in the selection; the SCVs wait below the Command Center, are
# boxed there once the army has left, told by their pictures, proved by B
# (only an SCV, alone, gets a build menu), put on key 9 and sent to
# Arkhangelsk. From then on they are only ever called by that key, and
# every order goes to one of them, picked by its picture.
FRAME_AWAY = (1180, 640)       # a quiet screen point the mouse goes to after
FRAME_HOVER = 0.08             # seconds the mouse rests on a picture in the
                               # selection before it is clicked


def frame_click(io, i, n, held=None, rest=FRAME_HOVER):
    """Click the i-th of n pictures in the selection card (with Ctrl: every
    unit of that kind in the selection; with Shift: that one dropped;
    plain: that one alone)."""
    x0, y0, x1, y1 = live.frame_box(i, n)
    x, y = (x0 + x1) // 2, (y0 + y1) // 2
    if getattr(io, "hover", None) is not None and rest:
        io.hover(x, y)
        io.sleep(rest)
    if held:
        io.click_with(held, x, y)
    else:
        io.click(x, y)
    io.sleep(0.12)
    if getattr(io, "hover", None) is not None:
        # the mouse off the pictures again: resting on one, the game shows
        # a note over its neighbours (trial 62: four SCVs selected, two of
        # their pictures under the note, and "2 SCVs" were counted)
        io.hover(*FRAME_AWAY)
        io.sleep(0.05)


NOT_ARMY = ("scv", "dropship")  # kinds an army key must not hold


def army_only(io, pic, n):
    """SCVs and the Dropship in a selection meant for an army key are
    taken out (Shift+click on each one's picture, from the last). Returns
    how many units stay selected, and whether any were taken out."""
    if n < 2:
        return n, False
    odd = sorted({i for kind in NOT_ARMY
                  for i in live.frames_like(pic, n, kind)}, reverse=True)
    m = n
    for i in odd:
        if m < 2:
            break                       # one left: its picture is not shown
        frame_click(io, i, m, held="shift")
        m -= 1
    if odd and len(odd) >= n:
        m = 0                           # nothing but SCVs and the Dropship
    return m, bool(odd)


def proved_scv(io):
    """With one unit selected: B. Only an SCV shows a build menu then (Esc
    closes it again). True if it did."""
    io.key("b")
    io.sleep(0.15)
    card = io.card()
    if live.build_menu_shown(card):
        io.key("esc")
        io.sleep(0.1)
        return True
    if not live.move_shown(card) and not live.placing_shown(card):
        io.key("esc")                   # something else came up: away with it
        io.sleep(0.1)
    return False


def scvs_selected(io, label="scvs"):
    """Whatever is selected, cut down to its SCVs by their pictures: with
    others among them, Ctrl+click on an SCV's picture picks every SCV of
    the selection. How many SCVs are selected after (0: none; then the
    selection is whatever it was)."""
    if not live.move_shown(io.card()):
        return 0
    pic = io.shot(label, keep=False)
    n = live.frames_shown(pic)
    if n < 2:                           # one unit: an SCV has the Build button
        return 1 if live.scv_selected(pic) else 0
    idx = live.frames_like(pic, n, "scv")
    if not idx:
        return 0
    if len(idx) == n:
        return n
    frame_click(io, idx[0], n, held="ctrl")
    pic = io.shot(label, keep=False)
    m = live.frames_shown(pic)
    if m < 2:
        return 1 if live.scv_selected(pic) else 0
    return m if len(live.frames_like(pic, m, "scv")) == m else 0


def key_scvs(io, st, n, where):
    """The SCVs now selected (n of them, told by their pictures) go on
    SCV_KEY, proved by B on one of them. How many the key holds after."""
    if n == 1 and not proved_scv(io):
        io.log(f"norway: what was taken for an SCV {where} showed no build "
               f"menu: left alone")
        return 0
    io.combo("shift" if st.scv_count else "ctrl", SCV_KEY)
    io.sleep(0.05)
    if n >= 2:                          # the proof needs one alone
        frame_click(io, 0, n)
        if not proved_scv(io):
            st.scv_count = 0            # the key is not to be trusted
            io.shot("not-scvs")
            io.log(f"norway: what was taken for SCVs {where} showed no build "
                   f"menu (picture 'not-scvs'): key {SCV_KEY} is not used")
            return 0
    st.scv_count += n
    io.log(f"norway: {n} SCV{'s' if n > 1 else ''} {where}, on key {SCV_KEY}"
           + (f" ({st.scv_count} in all)" if st.scv_count > n else ""))
    return n


def make_scvs(io, mapdata, st=None):
    """Two SCVs at the Command Center. No rally point: they come out below
    it and wait there, a known place, until they are put on their key."""
    cc = norway_buildings(mapdata)["Command Center"]
    if st is not None:
        st.scvs_made = io.now()         # (also if it fails: they are then
    if not pick(io, cc):                # looked for, and made again)
        io.log("norway: the Command Center was not found")
        return False
    for _ in range(SCVS):
        io.key("s")
        io.sleep(0.05)
    io.log(f"norway: {SCVS} SCVs ordered at the Command Center (they wait "
           f"below it and go on key {SCV_KEY} once the army has left)")
    return True


def take_scvs(io, st):
    """The new SCVs, standing below the Command Center, are boxed there
    and put on SCV_KEY. How many were taken."""
    clear_modes(io)
    view = look(io, *CC_EXIT)
    x0, y0, x1, y1 = SCV_BOX
    a = on_view(CC_EXIT[0] + x0, CC_EXIT[1] + y0, view)
    z = on_view(CC_EXIT[0] + x1, CC_EXIT[1] + y1, view)
    io.drag(*box_within(a, z))
    io.sleep(0.15)
    n = scvs_selected(io, "scvs-cc")
    if not n:
        io.shot("no-scvs-below-cc")     # (kept, to see why)
        io.log("norway: no SCV seen below the Command Center (picture "
               "'no-scvs-below-cc')")
        return 0
    return key_scvs(io, st, n, "below the Command Center")


def scvs_from_army(io, st):
    """SCVs that got onto an army key all the same: found by their
    pictures in the key's selection, put on SCV_KEY, and only then taken
    out of the army key (trial 59: they were taken out without having got
    onto their own key, and were on none after). How many were found."""
    found = 0
    for key in st.army_keys:
        clear_modes(io)
        io.key(key)
        io.sleep(0.2)
        pic = io.shot("army-key", keep=False)
        n = live.frames_shown(pic)
        if n < 2 or not live.frames_like(pic, n, "scv"):
            continue
        k = scvs_selected(io, "army-key")
        if not k or not key_scvs(io, st, k, f"on army key {key}"):
            continue
        found += k
        io.key(key)                     # and now out of the army key
        io.sleep(0.2)
        pic = io.shot("army-key", keep=False)
        left, changed = army_only(io, pic, live.frames_shown(pic))
        if changed and left:
            io.combo("ctrl", key)
            io.sleep(0.05)
    return found


def call_scvs(io, st):
    """Press the SCVs' key. How many SCVs it selects (told by their
    pictures; one alone by its Build button): 0 if it holds none."""
    io.key(SCV_KEY)
    io.sleep(0.2)
    if not live.move_shown(io.card()):
        # (looked at once more before the key is called empty. Trial 69:
        # one look that came back black read as "no SCVs", the last depot
        # and the repairs were given up, and two minutes went on a search
        # for SCVs that stood where they should)
        io.sleep(0.25)
        if not live.move_shown(io.shot("scvs", keep=False)):
            return 0
    pic = io.shot("scvs", keep=False)
    n = live.frames_shown(pic)
    if n < 2:
        return 1 if live.scv_selected(pic) else 0
    return n if len(live.frames_like(pic, n, "scv")) == n else 0


def one_scv(io, st, i):
    """One SCV selected: the key, then (with several on it) the i-th one's
    picture. The number of SCVs on the key, 0 if none."""
    n = call_scvs(io, st)
    if n >= 2:
        frame_click(io, i % n, n)
    st.scv_count = n
    return n


def send_scvs(io, st):
    """The SCVs on their key walk to Arkhangelsk: one order on the
    minimap (the game finds the way, north of Finland and round the White
    Sea, as the owner sent theirs)."""
    if not call_scvs(io, st):
        io.log(f"norway: key {SCV_KEY} holds no SCV")
        st.scv_count = 0
        return False
    io.click(*live.mm_point(*DEPOTS_AT), button="right")
    io.sleep(0.05)
    st.scvs_sent = io.now()
    io.log("norway: the SCVs walk to Arkhangelsk")
    return True


def remake_scvs(io, mapdata, st):
    """Two new SCVs at the Command Center (still at home): they wait below
    it like the first."""
    cc = norway_buildings(mapdata)["Command Center"]
    clear_modes(io)
    if not pick(io, cc):
        io.log("norway: the Command Center was not found for new SCVs")
        return False
    io.key("s")
    io.sleep(0.05)
    io.key("s")
    io.sleep(0.05)
    st.scvs_made = st.scvs_remade = io.now()
    io.log("norway: no SCV found: the Command Center makes two more (its "
           "lift waits for them)")
    return True


# Looking for lost SCVs by moving the game screen with the arrow keys (the
# owner, after trial 56): the last resort. Where the view is, is read from
# the minimap's white box after each move (to two tiles).
SWEEP_VIEWS = [(133, 10), (155, 10), (155, 20), (133, 20), (200, 18)]
                               # tiles: view middles (Kiruna, Murmansk, the
                               # camp, then Arkhangelsk)
SWEEP_NEAR = (3, 2)            # tiles: a view this close is close enough
SWEEP_SPEED = 15.0             # tiles a second an arrow key scrolls (first guess;
                               # measured as it goes)
SWEEP_MOVES = 8                # moves at most to reach one view
SWEEP_HOLD = 1.5               # seconds an arrow is held at most at once
PROBES = 6                     # spots clicked at most in one view
SCV_CELL = 24                  # screen pixels: the grid SCVs are looked for in
SCV_ORANGE = 30                # orange pixels in a cell (trial 57: the SCV at
                               # Murmansk was darker, about (164, 100, 26))
SCV_PALE = (100, 500)          # pale pixels round it (more: a building)


def scv_spots(picture):
    """Screen points that may be one of our SCVs: its yellow-orange
    patches (about (213, 129, 29)) beside its pale blue-white body; our
    marines are a darker red-orange and have no pale body. Buildings with
    much pale metal are left out. Most orange first."""
    import numpy as np
    l, t, r, b = live.GAME_AREA
    a = np.asarray(picture.convert("RGB").crop((l, t, r, b))).astype(int)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    orange = (R > 140) & (G > 70) & (G < 165) & (B < 70) & (R - G > 45)
    pale = (np.minimum(np.minimum(R, G), B) > 140) & (B >= R - 25)
    c = SCV_CELL
    h, w = orange.shape[0] // c, orange.shape[1] // c
    o = orange[:h * c, :w * c].reshape(h, c, w, c).sum((1, 3))
    p = pale[:h * c, :w * c].reshape(h, c, w, c).sum((1, 3))
    pp = np.pad(p, 1)
    p3 = sum(pp[dy:dy + h, dx:dx + w] for dy in range(3) for dx in range(3))
    op = np.pad(o, 1)
    o3max = np.max([op[dy:dy + h, dx:dx + w] for dy in range(3)
                    for dx in range(3)], axis=0)
    spots = []
    for j in range(h):
        for i in range(w):
            if o[j, i] >= SCV_ORANGE and SCV_PALE[0] <= p3[j, i] <= SCV_PALE[1] \
                    and o[j, i] == o3max[j, i]:
                spots.append((int(o[j, i]), l + i * c + c // 2, t + j * c + c // 2))
    spots.sort(reverse=True)
    return [(x, y) for _, x, y in spots]


def view_now(io):
    try:
        return live.camera_from_minimap(io.shot("sweep", keep=False))
    except Exception:
        return None


def scroll_to(io, st, tx, ty):
    """Move the screen with the arrow keys until the view's middle is near
    tile (tx, ty). True if it got there."""
    hold = getattr(io, "hold_key", None)
    if hold is None:
        return False
    for _ in range(SWEEP_MOVES):
        cam = view_now(io)
        if cam is None:
            io.log("norway: sweep: the view cannot be read from the minimap")
            return False
        dx, dy = tx - cam[0] / T, ty - cam[1] / T
        if abs(dx) <= SWEEP_NEAR[0] and abs(dy) <= SWEEP_NEAR[1]:
            return True
        for d, plus, minus in ((dx, "right", "left"), (dy, "down", "up")):
            if abs(d) > 1:
                secs = min(SWEEP_HOLD, abs(d) / st.sweep_speed)
                hold(plus if d > 0 else minus, secs)
                io.sleep(0.1)
                after = view_now(io)
                if after is not None:
                    i = 0 if plus == "right" else 1
                    moved = abs(after[i] - cam[i]) / T
                    if moved >= 1:
                        st.sweep_speed = max(3.0, min(60.0, moved / secs))
                    cam = after
    return False


def probe_scvs(io, st):
    """Click each spot on the screen that may be an SCV. Whether it is one
    is asked of the game itself: B, and a build menu shows only for an
    SCV (trials 57 to 59: the check used then never said yes). Each one
    found goes on SCV_KEY. How many were found."""
    found = 0
    for x, y in scv_spots(io.shot("scv-look", keep=False))[:PROBES]:
        io.click(x, y)
        io.sleep(0.12)
        if not live.move_shown(io.card()):
            continue
        if key_scvs(io, st, 1, f"at screen {x}, {y} (sweep)"):
            found += 1
            if st.scv_count >= 2:
                break
    return found


def sweep_for_scvs(io, st):
    """Move the screen over Kiruna, Murmansk, the Norwegian camp and
    Arkhangelsk with the arrow keys and look for our SCVs on it. How many
    were found (they are then on SCV_KEY)."""
    clear_modes(io)
    total = 0
    for tx, ty in SWEEP_VIEWS:
        if not scroll_to(io, st, tx, ty):
            continue
        total += probe_scvs(io, st)
        if st.scv_count >= 2:
            break
    if total:
        io.log(f"norway: sweep found {total} SCV(s)")
    return total


def get_scvs(io, mapdata, st):
    """One try at getting the SCVs onto their key and on their way: below
    the Command Center; from the second try on the army's keys too; then,
    with the Command Center still at home, two new ones; after Finland a
    sweep of the screen. With one SCV on the key already, only the place
    below the Command Center is looked at for the other. How many are on
    the key."""
    st.scv_tries += 1
    had = st.scv_count
    n = take_scvs(io, st)
    if not n and not had and st.scv_tries >= 2:
        n = scvs_from_army(io, st)
    if not n and not had and st.finland_clear and st.scv_tries >= 3 and \
            st.sweeps < SWEEPS:
        st.sweeps += 1
        n = sweep_for_scvs(io, st)
    if n:
        send_scvs(io, st)
        return st.scv_count
    if had:
        return had                      # one is on its way: that will do
    if st.scv_tries >= 2 and not st.scvs_remade and \
            "Command Center" not in st.lifted:
        remake_scvs(io, mapdata, st)
    elif st.scv_tries >= SCV_TRIES:
        io.log("norway: no SCV was found: no depots, no repair")
    return 0


# ------------------------------------------------------- the supply depots
def depot_spots():
    """Every depot spot in turn: (view, top-left tile)."""
    return [(view, tile) for view, tiles in DEPOT_FIELD for tile in tiles]


def free_scv(st, now):
    """The SCV (0 or 1) that has been free the longest, or None."""
    n = max(1, min(st.scv_count, len(st.scv_busy)))
    i = min(range(n), key=lambda k: st.scv_busy[k])
    return i if st.scv_busy[i] <= now else None


def footprint_on(io, view, tile, size, label):
    """With a building on the cursor: put its footprint on a tile (its
    top-left) and read it. The game hangs the footprint from the tile
    under the mouse (the owner's recording, and trials 56 to 59), so the
    mouse goes to that tile's middle; if the footprint is read elsewhere,
    the mouse is moved by what it is off, once. Returns (mouse, colour):
    colour "green", "red", or None if no footprint is seen there."""
    tile_px = live.TILE_PX
    want = live.tile_xy(tile[0], tile[1], view)         # its top-left corner
    mid = (want[0] + size[0] * tile_px / 2, want[1] + size[1] * tile_px / 2)
    mx, my = want[0] + tile_px / 2, want[1] + tile_px / 2
    for _ in range(2):
        io.hover(int(mx), int(my))
        io.sleep(0.15)
        fp = footprint_at(io.shot(label, keep=False), mid[0], mid[1], size)
        if fp is None:
            return (int(mx), int(my)), None
        ox, oy = want[0] - fp[0], want[1] - fp[1]
        if abs(ox) <= tile_px / 2 and abs(oy) <= tile_px / 2:
            return (int(mx), int(my)), "red" if fp[4] >= OUTLINE_RED else "green"
        mx, my = mx + ox, my + oy
    return (int(mx), int(my)), None


def build_depot(io, st):
    """One supply depot by Arkhangelsk, the owner's way (their recording):
    one SCV selected, B, S, and a click where the depot's footprint shows
    green. Returns "placed", "wait" (no SCV free just now), "no-scv" (the
    key holds none), "no-money" (the depot could not be picked) or
    "failed"."""
    now = io.now()
    i = free_scv(st, now)
    if i is None:
        return "wait"
    spots = depot_spots()
    todo = [k for k in range(len(spots)) if k not in st.depot_done]
    if not todo:
        st.depot_done = set(st.depot_built)     # every spot tried: once more
        todo = [k for k in range(len(spots)) if k not in st.depot_done]
        if not todo:
            return "failed"
    clear_modes(io)
    if not one_scv(io, st, i):
        io.log(f"norway: key {SCV_KEY} holds no SCV for the depots")
        return "no-scv"
    view = look_at_view(io, spots[todo[0]][0])
    io.key("b")                         # the build menu: only an SCV, alone,
    io.sleep(0.15)                      # and not in the middle of building
    card = io.card()
    if not live.build_menu_shown(card):
        if not st.no_menu_shown:
            st.no_menu_shown = True
            io.shot("no-build-menu")    # (kept once, to see why)
        if scv_building(io, card):
            scv_let_go(io, st)          # (never Esc: it halts its building)
        elif not live.move_shown(card):
            clear_modes(io)             # (nothing to close while its own
        st.scv_busy[i] = now + SCV_BUSY  # buttons show: it is building)
        return "wait"
    io.key("s")                         # a supply depot: its footprint is on
    io.sleep(0.15)                      # the cursor, only Cancel shows
    if not live.placing_shown(io.card()):
        clear_modes(io)
        io.log("norway: the depot could not be picked from the build menu "
               "(no money for one?)")
        return "no-money"
    hover = getattr(io, "hover", None) is not None
    for k in todo:
        if spots[k][0] != view:
            continue                    # another view's: next time
        tile = spots[k][1]
        if hover:
            mouse, colour = footprint_on(io, view, tile, DEPOT_SIZE, "depot")
        else:                           # (tests without eyes)
            mouse, colour = on_view(tile[0] + 0.5, tile[1] + 0.5, view), "green"
        if colour is None:
            io.shot("depot-unseen")
            io.log("norway: no depot footprint seen under the cursor "
                   "(picture 'depot-unseen'): not clicking")
            break
        st.depot_done.add(k)
        if colour == "red":
            continue                    # something is in the way: the next
        io.click(*mouse)
        io.sleep(0.3)
        card = io.card()
        if live.move_shown(card):       # placed: the SCV's own buttons again
            st.depot_built.add(k)
            st.depots_placed += 1
            st.scv_busy[i] = io.now() + DEPOT_BUILD + \
                (0 if st.scv_orders[i] else FIRST_WALK)
            st.scv_orders[i] += 1
            io.log(f"norway: supply depot {st.depots_placed} of {DEPOTS} "
                   f"ordered by Arkhangelsk ({tile[0]}, {tile[1]})")
            st.depot_sites[k] = [i, io.now(), 0, "ordered"]
            scv_let_go(io, st)          # (before anyone's Esc: trial 75)
            return "placed"
        if not live.placing_shown(card):
            break                       # neither placed nor placing: stop
        # refused (still placing): the next spot
    clear_modes(io)
    return "failed"


# ------------------------------------ every depot ordered is finished
# The owner, after trial 75: "Norway has some unfinished supply depots in
# Siberia." Twelve were ordered and eight finished (the supply's limit
# stayed at 122 = 58 + 8 x 8). What the recording shows of the four:
# - (197, 14): its SCV was building it (sparks at 123.3 to 124.3 s) when
#   the bot picked that SCV for the next depot at 124.1 s; no build menu
#   came, and the two Esc that followed (124.9 s) were given with that
#   SCV alone selected. Its card then shows one button, bottom right,
#   which Esc presses: the building is halted. From 125.5 s on it stood
#   as it was, no SCV at it;
# - (198, 22): ordered at 144.0 s, the next Esc came 2.3 s later with
#   its SCV still selected, two tiles from the place: at 160.3 s it stood
#   at its first stage, the SCV beside it;
# - (205, 14): ordered at 95.0 s, never begun; its SCV was given the next
#   depot 27 s later (an order counted as a building begun);
# - (202, 25): being built at 160.3 s, 9 s after its order; at 164.1 s
#   the whole SCVs' key was sent to the repair spot.
# So: an SCV that has a depot's order is let go by a key before any Esc;
# every depot ordered is written down until it is seen finished on the
# screen (live.depot_seen); one seen unfinished or not begun DEPOT_LATE
# after its order is taken up by an SCV; and the SCVs' key is given no
# other order while a depot ordered is not seen finished.
DEPOT_LATE = 25                # seconds after its order that a depot not seen
                               # finished is taken up (trial 75: the slowest
                               # that was finished took 19 s from its order,
                               # the SCV five tiles off; a proposal)
DEPOT_TAKEUPS = 3              # times one depot is taken up before it is left
                               # (a proposal: its place may be one that cannot
                               # be built on)
DEPOT_CHECK = 5                # seconds between looks at the depots not yet
                               # seen finished (a proposal: a look moves the
                               # view and takes about a second)


def scv_building(io, card):
    """The SCV selected alone is building: its card shows one button
    only, bottom right (Halt, which Esc presses). `card` is the quick
    look; the whole screen is looked at only if its first button is
    empty."""
    return live.placing_shown(card) and \
        live.cancel_shown(io.shot("scv-building", keep=False))


def scv_let_go(io, st):
    """The SCV selected alone (it has a building's order, or is
    building) is let go by a key of ours, never by Esc: with it selected
    and building, Esc halts the building (trial 75). Said once. True
    once something else of ours is seen selected."""
    if not st.halt_said:
        st.halt_said = True
        io.log("norway: an SCV with a depot's order is let go by a key of ours "
               "(with it selected and building, Esc halts the building)")
    # (the SCVs' own key first: several of them selected show Move, and
    # Esc then presses nothing; told by the panel once it shows them)
    pic, _ = key_seen(io, SCV_KEY, "scv-let-go", lambda p: live.frames_shown(p) >= 2)
    if live.frames_shown(pic) >= 2 and live.move_shown(pic):
        return True
    return let_go(io, st)               # (one SCV left on the key: the long way)


def depots_open(st):
    """The depot spots ordered and not yet seen finished (nor left)."""
    return [k for k, site in sorted(st.depot_sites.items()) if site[3] == "ordered"]


def scv_at_depot(st, i, now):
    """SCV i has a depot's order younger than DEPOT_LATE that is not
    seen finished: it is given no other work."""
    return any(site[0] == i and site[3] == "ordered" and now - site[1] < DEPOT_LATE
               for site in st.depot_sites.values())


def spare_scv(st, now):
    """The SCV for a depot left: one that is free and has no depot of its
    own still to be seen finished, the longest free first; failing that,
    one whose own depot is DEPOT_LATE old. None if there is none."""
    n = max(1, min(st.scv_count, len(st.scv_busy)))
    free = sorted((st.scv_busy[k], k) for k in range(n) if st.scv_busy[k] <= now)
    own = {site[0] for site in st.depot_sites.values() if site[3] == "ordered"}
    for _, k in free:
        if k not in own:
            return k
    for _, k in free:
        if not scv_at_depot(st, k, now):
            return k
    return None


def see_depots(io, st, view):
    """One look at the depots' field in `view`: every depot ordered
    there and seen finished is written down as finished. What each open
    spot of the view shows: {spot index: "finished", "unfinished",
    "empty" or None}."""
    spots = all_spots()
    pic, out = None, {}
    for k in depots_open(st):
        v, tile = spots[k]
        if v != view:
            continue
        if pic is None:
            pic = io.shot("depots", keep=False)
        x, y = on_view(tile[0], tile[1], view)
        out[k] = live.depot_seen(pic, (x, y, x + DEPOT_SIZE[0] * live.TILE_PX,
                                       y + DEPOT_SIZE[1] * live.TILE_PX))
        if out[k] == "finished":
            st.depot_sites[k][3] = "finished"
    return out


def finish_depots(io, st):
    """One step of seeing every depot ordered finished: the oldest one
    not seen finished DEPOT_LATE after its order is looked at; if it is
    not finished, an SCV with no depot of its own alone is picked, and
    the game's own footprint is asked: green (the ground is bare, the
    depot never begun) and it is ordered again; red (a building stands
    there, unfinished) and the SCV is sent onto it with a right-click,
    which takes the building up. What was done: "finished", "placed",
    "taken up", "left", or None (nothing yet)."""
    now = io.now()
    st.depot_check = now + DEPOT_CHECK
    due = [k for k in depots_open(st) if now - st.depot_sites[k][1] >= DEPOT_LATE]
    if not due:
        return None
    k = min(due, key=lambda j: st.depot_sites[j][1])
    site = st.depot_sites[k]
    spot_view, tile = all_spots()[k]
    where = f"({tile[0]}, {tile[1]})"
    clear_modes(io)
    view = look_at_view(io, spot_view)
    seen = see_depots(io, st, view).get(k)
    if seen == "finished":
        st.depot_check = now            # (the next one at once)
        left = len(depots_open(st))
        io.log(f"norway: supply depot {where} seen finished"
               + (f"; {left} more to see" if left else
                  ": every depot ordered is seen finished"))
        return "finished"
    if seen is None:
        return None                     # (its place not in the view: next time)
    if site[2] >= DEPOT_TAKEUPS:
        site[3] = "left"
        io.log(f"norway: supply depot {where} still not finished after "
               f"{DEPOT_TAKEUPS} tries: left as it is")
        return "left"
    i = spare_scv(st, now)
    if i is None:
        return None                     # (every SCV is at a depot of its own)
    n = scv_alone(io, st, i, "depot-scv")
    if not n:
        if n == 0:
            io.log(f"norway: key {SCV_KEY} showed no SCV for the depot {where}")
            site[2] += 1
        else:                           # (not seen alone: it may be one that
            st.scv_busy[i] = now + SCV_BUSY     # is building, selected alone)
            scv_let_go(io, st)
        return None
    view = look_at_view(io, spot_view)  # (the SCVs' key, pressed with them
                                        # selected, moves the view to them)
    after = int(now - site[1])
    io.key("b")
    io.sleep(0.15)
    card = io.card()
    if not live.build_menu_shown(card):
        if scv_building(io, card):
            scv_let_go(io, st)
        elif not live.move_shown(card):
            clear_modes(io)
        st.scv_busy[i] = now + SCV_BUSY     # (it is building elsewhere)
        return None
    io.key("s")
    io.sleep(0.15)
    done = None
    if live.placing_shown(io.card()):
        mouse, colour = footprint_on(io, view, tile, DEPOT_SIZE, "depot")
        if colour == "green":
            io.click(*mouse)
            io.sleep(0.3)
            if live.move_shown(io.card()):
                done = "placed"
                io.log(f"norway: supply depot {where} not begun {after} s after "
                       f"its order (the ground is bare): ordered again")
        if done is None:
            clear_modes(io)             # (our own placing, the SCV not building)
            if colour == "red":
                io.click(*on_view(tile[0] + DEPOT_SIZE[0] / 2,
                                  tile[1] + DEPOT_SIZE[1] / 2, view), button="right")
                io.sleep(0.05)
                done = "taken up"
                io.log(f"norway: supply depot {where} seen unfinished {after} s "
                       f"after its order: an SCV is sent to finish it")
    else:
        clear_modes(io)                 # (no money for one: the menu closed)
    site[2] += 1
    if done is None:
        return None
    site[0], site[1] = i, io.now()
    st.scv_busy[i] = io.now() + DEPOT_BUILD + FIRST_WALK
    scv_let_go(io, st)
    return done


# ------------------------- more supply, and Dropships up to twelve
# The owner, after trial 75: "Norway doesn't ever try to build up to 12
# dropship capacity." and "If Norway needs more supply, let it build
# additional supply depots." What the recording shows:
# - D was pressed twelve times by 270 s (5, 2, 4, 1) and seven Dropships
#   came. The four at 233 s and the one at 270 s were pressed with 250
#   minerals on the board (a Dropship is 300): the game took none, and
#   the minerals stayed at 250 from 2:56 to 4:45. The bot reckoned five
#   in the making, and went on doing so: that reckoning ended only after
#   75 s of regular looks with the count standing still, and every drop
#   began that wait afresh. D was pressed again at 716 s (five times),
#   with 4,300 minerals and the supply at 126 of 122: refused again.
# - The supply stood at 110 of 122 from 3:27 and over its limit from
#   8:46 (the map's own reinforcements come whatever the limit; what we
#   order does not): 7,250 minerals lay unspent at the end.
# So: a Dropship ordered counts as in the making only until it must be
# out (DROP_LONGEST each, in its turn in the queue); no more are ordered
# than the board's minerals pay for and its supply has room for, with
# the reason in the log; and when the supply has no room for what is
# wanted next, more depots are built beyond the first twelve.
DROP_LONGEST = 36              # seconds a Dropship in the Starport's queue is
                               # given to come out, each in its turn (trial 62:
                               # two were out 72 s after five were ordered; the
                               # map's unit settings give a Dropship 225 of the
                               # game's time units, 9.5 s at the Fastest speed.
                               # The longer is taken: an order believed too
                               # long costs time, one forgotten too soon a
                               # Dropship too many. A proposal)
DROP_SUPPLY = 2                # supply a Dropship takes (the game's own figure;
                               # the map's unit settings do not change it)
DEPOT_SUPPLY = 8               # supply a depot gives (trial 75: the limit rose
                               # from 58 by 8 for each one finished)
DEPOT_COST = 100               # minerals (the map's unit settings)
SUPPLY_MOST = 200              # the game's ceiling
SUPPLY_MARGIN = 8              # supply kept free beyond the Dropships still to
                               # be made: one depot's worth, which is a
                               # Barracks' queue of five marines and three to
                               # spare while the next depot is built (a
                               # proposal)
MORE_FAR = 20                  # seconds more an SCV is given to reach the
                               # depots' field from the repair spot (some 50
                               # tiles at 3.6 a second, and the way round)
MORE_EVERY = 6                 # seconds between looks at the supply for more
                               # depots (a proposal: as NO_MONEY_WAIT)
# Where further depots go once the field's own places are used: west of
# the field, in the same two views, a tile's gap to the others. Nobody
# has built there in a recording: each is built on only if the screen
# shows bare ground there (no building, no men) and the game's footprint
# is green. Proposals.
MORE_FIELD = [
    ((188, 10), [(193, 14), (193, 11), (193, 17)]),
    ((188, 20), [(194, 25), (194, 22), (194, 28)]),
]


def all_spots():
    """Every place a depot may go, the field's first: (view, tile)."""
    return depot_spots() + [(view, tile) for view, tiles in MORE_FIELD for tile in tiles]


def board_reads(st):
    """(minerals, (supply used, its limit)) as the board has them, each
    None if it has no reading."""
    b = st.board
    return (getattr(b, "minerals", None), getattr(b, "supply", None)) \
        if b is not None else (None, None)


def dropships_wanted(st):
    """Dropships still to be ordered: up to DROPSHIPS, less those out
    and those reckoned in the making."""
    if st.starport_lost or st.drop_stage == "done":
        return 0
    return max(0, DROPSHIPS - st.drop_count - st.drop_queued)


def supply_wanted(st):
    """How many more supply depots are wanted now, by the board's supply:
    room for the Dropships still to be ordered and SUPPLY_MARGIN beyond
    what is used, up to the game's ceiling, less what the depots ordered
    and not yet seen finished will give. 0 with no reading."""
    _, supply = board_reads(st)
    if supply is None:
        return 0
    used, limit = supply
    coming = limit + DEPOT_SUPPLY * len(depots_open(st))
    need = min(SUPPLY_MOST, used + DROP_SUPPLY * dropships_wanted(st) + SUPPLY_MARGIN)
    return max(0, -(-(need - coming) // DEPOT_SUPPLY))


def dropships_payable(io, st, n):
    """How many of n Dropships the game can take now, by the board: no
    more than its minerals pay for, nor than its supply has room for
    (trial 75: D pressed with 250 minerals, and with the supply over its
    limit, was refused each time and believed). Fewer than asked is said
    in the log with the reason, once for each reason. With no reading,
    n."""
    money, supply = board_reads(st)
    k, why = n, None
    if money is not None and money // DROPSHIP_COST < k:
        k = int(money // DROPSHIP_COST)
        why = f"minerals {money}, a Dropship costs {DROPSHIP_COST}"
    if supply is not None and max(0, supply[1] - supply[0]) // DROP_SUPPLY < k:
        k = max(0, supply[1] - supply[0]) // DROP_SUPPLY
        why = (f"supply {supply[0]}/{supply[1]}, a Dropship takes {DROP_SUPPLY}: "
               f"more supply depots are wanted")
    if why != st.drop_why:
        st.drop_why = why
        if why is not None:
            io.log(f"norway: {k} of the {n} Dropships wanted can be ordered now ({why})")
    return k


def supply_short(c):
    """The sign of the row "supply at its limit": the first depots are
    ordered and the board's supply has no room for what is wanted next."""
    st = c.st
    if not st.depots_ordered or not st.scv_count:
        return None
    k = supply_wanted(st)
    if not k:
        return None
    _, (used, limit) = board_reads(st)
    return (f"supply {used}/{limit}, {dropships_wanted(st)} Dropships still to be "
            f"ordered: {k} more supply depot" + ("s" if k != 1 else "") + " wanted")


def more_depot(io, st):
    """One more supply depot, beyond the first twelve: an SCV with no
    depot of its own, alone; a place of the field not yet used, or west
    of it, where the screen shows bare ground and the game's footprint is
    green. "placed", "no-money", or None (nothing done this time)."""
    now = io.now()
    st.more_look = now + MORE_EVERY
    spots = all_spots()
    todo = [k for k in range(len(spots)) if k not in st.depot_sites
            and k not in st.depot_built and k not in st.more_tried]
    if not todo:
        if st.more_tried:
            st.more_tried = set()       # (men may have stood there: once more)
            st.more_look = now + 5 * MORE_EVERY
        if st.more_said != "no place":
            st.more_said = "no place"
            io.log("norway: more supply is wanted, and no place for another depot "
                   "is seen by Arkhangelsk just now")
        return None
    i = spare_scv(st, now)
    if i is None:
        return None
    clear_modes(io)
    n = scv_alone(io, st, i, "more-depot")
    if not n:
        if n is None:
            st.scv_busy[i] = now + SCV_BUSY
            scv_let_go(io, st)
        return None
    view = look_at_view(io, spots[todo[0]][0])
    pic = io.shot("more-depots", keep=False)
    io.key("b")
    io.sleep(0.15)
    card = io.card()
    if not live.build_menu_shown(card):
        if scv_building(io, card):
            scv_let_go(io, st)
        elif not live.move_shown(card):
            clear_modes(io)
        st.scv_busy[i] = now + SCV_BUSY
        return None
    io.key("s")
    io.sleep(0.15)
    if not live.placing_shown(io.card()):
        clear_modes(io)
        if st.more_said != "no money":
            st.more_said = "no money"
            io.log("norway: more supply is wanted, and the depot could not be "
                   "picked from the build menu (no money for one?)")
        return "no-money"
    for k in todo:
        if spots[k][0] != view:
            continue
        tile = spots[k][1]
        x, y = on_view(tile[0], tile[1], view)
        if live.depot_seen(pic, (x, y, x + DEPOT_SIZE[0] * live.TILE_PX,
                                 y + DEPOT_SIZE[1] * live.TILE_PX)) != "empty":
            st.more_tried.add(k)        # (a building, or men: not there)
            continue
        mouse, colour = footprint_on(io, view, tile, DEPOT_SIZE, "depot")
        if colour is None:
            break
        if colour == "red":
            st.more_tried.add(k)
            continue
        io.click(*mouse)
        io.sleep(0.3)
        card = io.card()
        if live.move_shown(card):
            far = MORE_FAR if st.scvs_home else 0
            st.depot_built.add(k)
            st.depot_sites[k] = [i, io.now() + far, 0, "ordered"]
            st.scv_busy[i] = io.now() + DEPOT_BUILD + FIRST_WALK + far
            st.scv_orders[i] += 1
            st.more_said = None
            _, supply = board_reads(st)
            io.log(f"norway: supply {supply[0]}/{supply[1]}: one more supply depot "
                   f"ordered by Arkhangelsk ({tile[0]}, {tile[1]}), "
                   f"{len(st.depot_sites)} in all" if supply else
                   f"norway: one more supply depot ordered by Arkhangelsk "
                   f"({tile[0]}, {tile[1]})")
            scv_let_go(io, st)
            return "placed"
        if not live.placing_shown(card):
            break
    clear_modes(io)
    return None


# The Barracks' repair. Written as 3 tries, 12 s apart, the SCV left
# alone 45 s; but the Dropships' repair, written later, used the same
# three names, and their values (6, 3 s, 10 s) are what has played since
# (found 4 December 2026). Those are kept here, named apart; which the
# owner wants is asked.
BARRACKS_REPAIR_TRIES = 6      # tries at most (written: 3)
BARRACKS_REPAIR_EVERY = 3      # seconds between tries (written: 12)
BARRACKS_REPAIR_TIME = 10      # seconds the repairing SCV is left alone (written: 45)


def repair_barracks(io, st):
    """One SCV repairs the Barracks by the Heavy Industry: one SCV alone
    (by its picture), R, then a click on the Barracks where it landed.
    True if the order was given."""
    now = io.now()
    i = free_scv(st, now)
    if i is None:
        return False
    clear_modes(io)
    if not one_scv(io, st, i):
        io.log("norway: no SCV on its key to repair the Barracks")
        return False
    bx, by = st.at.get("Barracks", (BARRACKS_SPOT[0] / T, BARRACKS_SPOT[1] / T))
    view = look(io, bx, by)
    io.key("r")                         # repair
    io.sleep(0.1)
    io.click(*on_view(bx, by, view))
    io.sleep(0.05)
    st.scv_busy[i] = now + BARRACKS_REPAIR_TIME
    io.log("norway: an SCV goes to repair the Barracks")
    return True


# ------------------------------------------- after the opening (trial 60 on)
# The owner, after trial 60: from the first tax (the countdown at 2:00) ten
# Dropships are made at the Starport and loaded with our men; when the
# reinforcements come (the countdown near 1:00) five Vultures go and lay
# mines at Oslo. How the owner did both is in their recording: D at the
# Starport, with a rally point, ten in four goes between 123 and 164 s;
# the Vultures picked out of the new troops by the Norwegian camp, then I
# and a click for each mine round Oslo's beacon.
SPARE_KEYS = ["5", "4", "6", "8"]  # number keys that may be free: the
                               # army's last ones if it did not need them,
                               # then the Barracks' and the Command Center's
                               # once they are down (0 is the Dropship's)
TAX_AT = 180                   # game seconds: the first tax (countdown 2:00)
SPAWN_AT = 250                 # game seconds: the reinforcements are out
                               # (trial 60: the supply jumped at about 240)
DROPSHIPS = 12                 # made until this many are out, never more (the
                               # owner, 4 December 2026: "Norway should be able
                               # to build up to 12 Dropships"; a key holds
                               # twelve); lost ones are made again
DROP_BATCH = 5                 # a Starport's queue
DROP_EVERY = 30                # seconds between looks at the Dropships: one
                               # takes about 31 s and 300 minerals (trial 62:
                               # two were out 72 s after five were ordered)
DROP_QUIET = 75                # seconds of regular looks with the count standing
                               # still, though the queue was reckoned to hold
                               # some, after which it is taken to be empty (the
                               # game refused them, for want of money): more than
                               # two are made in that time while it holds any
DROP_LOOKS = 40                # looks at most (twenty minutes)
CENTRED_AT = trial.CENTRED_AT  # where Ctrl+C puts the selected unit
HOME_FIELD = (149.5, 33.5)     # tile point in Finland, north of the Barracks,
                               # where the men gather to board (the owner:
                               # home is by the Barracks, 149, 39)
DROP_RALLY = (HOME_FIELD[0] + 6.0, HOME_FIELD[1])   # tile point the
                               # Dropships come out to: beside the men, on the
                               # same screen (the owner's recording: the
                               # Starport's rally point is put where the men
                               # stand, so every new Dropship arrives among them)
LOAD_SPOT = (HOME_FIELD[0] + 7.0, HOME_FIELD[1])
                               # where one Dropship at a time is loaded: seven
                               # tiles east of the men, never over them
                               # (trial 65: with men standing under it, the
                               # click meant for the Dropship fell on a
                               # marine, and nobody ever boarded)
SHIP_CLICK = (966, 400)        # where a centred Dropship is clicked: its body
                               # (it is drawn a little above its place)
REPAIR_SPOT = (164.5, 36.5)    # where a damaged Dropship is flown for repair
SCV_WAIT = (164.5, 39.5)       # where the SCVs wait, beside that spot
MINES_FIRST = 100              # game seconds after the new troops come that the
                               # loading waits for the mines at most
MUSTER_EVERY = 90              # seconds between looks at every Dropship for room
FIELD_FLIGHT = 4               # seconds a Dropship needs from there to the field
FIELD_BOX = (5.0, 3.5)         # tiles round the Dropship boxed for its men
FIELD_TRIES = 4                # boardings tried for one Dropship
DROP_BOX = 3.0                 # tiles round it boxed to take them
DROP_SEATS = 8                 # seats in a Dropship: a marine takes one, a
                               # tank four (live.SEATS)
LOAD_STEP = 4                  # seconds between two boardings (the men of the
                               # last one must be in, or they turn round)
VULTURES = 5
SPAWN_VIEW = (127.5, 20.0)     # tile point the new troops stand round, by the
                               # Norwegian camp (trial 62: the Vultures in a
                               # ring of marines at 124 to 131, 17 to 23; the
                               # view was eight tiles west of them and they
                               # lay half under the bottom panel)
SPAWN_BOXES = sorted(((dx, dy) for dy in (-4.8, -2.4, 0, 2.4)
                      for dx in (-6, -3, 0, 3, 6)),
                     key=lambda d: abs(d[0]) + abs(d[1]))
SPAWN_BOX = (3, 2.4)           # tiles: one small box over the new troops (a
                               # selection is twelve units at most), the
                               # middle ones first
SPAWN_TRIES = 3                # looks for the Vultures before giving up
SPAWN_RETRY = 10               # seconds between them
OSLO_VIEW = (88.5, 51.5)       # tile point looked at for the mines
OSLO_BEACON = (88.5, 51.9)     # tile point of Oslo's beacon (trial 63, off the
                               # screen)
import math as _math

MINE_SPOTS = [(-65, -82), (86, -138), (50, 140), (-150, -150), (130, 140),
              (10, -115), (-30, 140), (150, -200), (210, 140), (-110, -225),
              (90, 215), (60, -225), (10, 215), (170, 215), (250, 215),
              (290, 150), (60, 290), (-20, 290), (140, 290)]
                               # screen pixels from the beacon's middle (a tile is
                               # 72) to each mine's spot: ground seen bare in the
                               # pictures of trial 74, north of the beacon and
                               # south of it, where the map's landing comes down
                               # (the middle of "Oslo 1000" is 72 across and 151
                               # down from the beacon). Clear of the beacon (a
                               # click within 106 across and 63 down of its middle
                               # took the beacon itself), of our depot (120 to
                               # 320 to its west), of the rocks (east from 115,
                               # south-west and north-west) and of where the
                               # map's Dropship hovers (25 west, 195 up). The
                               # first two took a mine in trial 74; the others
                               # are a proposal from its pictures. Until trial
                               # 74 a ring 130 by 100 round the beacon: of its
                               # first ten clicks four fell on rocks, four on
                               # the beacon, one on the depot and one on the
                               # Dropship, and four mines were laid


def mine_point(mid, n):
    """Screen point of mine spot n by a beacon seen at `mid`."""
    dx, dy = MINE_SPOTS[n % len(MINE_SPOTS)]
    return int(mid[0] + dx), int(mid[1] + dy)


def mine_spot(st):
    """The next spot to order a mine on: the first in the list that no mine
    was ordered on yet; all ordered on, the first not found bad (no mine
    laid by an order there, or refused by the game) and holding no mine;
    none left, None."""
    fresh = [n for n in range(len(MINE_SPOTS)) if n not in st.mine_tried]
    if fresh:
        return fresh[0]
    again = [n for n in range(len(MINE_SPOTS))
             if n not in st.mine_bad and n not in st.mine_held]
    return again[0] if again else None


def mine_judged(io, st, i, left):
    """What became of Vulture i's last mine order, by the number of mines
    on its panel now (`left`; None: not read) against the number read
    before that order: fewer, the mine was laid, and its spot holds one;
    as many, it was not (trial 74: an order on the beacon, on our depot,
    on a Dropship of ours, or one the game refused while an older error
    line still stood), and its spot is not ordered on again. Either
    number unread: nothing is known."""
    last = st.mine_last.pop(i, None)
    if last is None or left is None or last[1] is None:
        if last is not None and left is None and last[1] == 1:
            st.mines_laid += 1          # (it showed 1 and shows no number now:
            st.mine_held.add(last[0])   # its last one is laid)
        return
    spot, before = last
    if left < before:
        st.mines_laid += before - left
        st.mine_held.add(spot)
    else:
        st.mine_bad.add(spot)
        st.mines_failed += 1
        io.log(f"norway: Light Tank {i + 1} still shows {left} mines: the one "
               f"ordered {MINE_SPOTS[spot][0]}, {MINE_SPOTS[spot][1]} pixels from "
               f"the beacon was not laid; another spot")


MINE_SPOT_TRIES = 4            # spots tried for one mine when the game refuses
MINE_ROUNDS = 3                # a Vulture carries three mines
MINE_ROUNDS_MOST = 6           # rounds at most: after the third, only Light Tanks
                               # whose panel still shows mines are ordered again,
                               # on another spot (a proposal; trial 74: four
                               # mines laid by the first two rounds' ten orders)
MINE_TRAVEL = 24               # seconds from the camp to Oslo
MINE_EVERY = 8                 # seconds between a Vulture's mines once there


def game_seconds(io, st, t0):
    """Game seconds since the start (the countdown's seconds): from the
    clock read off the screen, else from the time played."""
    real = st.clock.time() if st.clock is not None else io.now() - t0
    return real * trial.COUNTDOWN_RATE


def spare_key(st, taken=()):
    """A number key nothing of ours is on."""
    held = {KEYS[b]: b for b in KEYS}
    air = getattr(getattr(st, "air", None), "key", None)   # (the fighters' key)
    for k in SPARE_KEYS:
        if k in st.army_keys or k in taken or k == air:
            continue
        if k in held and held[k] not in st.landed:
            continue                    # still needed to land it
        return k
    return None


def kind_selected(io, kind, label):
    """Whatever is selected, cut down to its units of one kind by their
    pictures (Ctrl+click on one picks every one of them in the selection).
    How many are selected after; 0 if none (a single unit cannot be told:
    it shows no small picture)."""
    if not live.move_shown(io.card()):
        return 0
    pic = io.shot(label, keep=False)
    n = live.frames_shown(pic)
    if n < 2:
        return 0
    idx = live.frames_like(pic, n, kind)
    if not idx:
        return 0
    if len(idx) == n:
        return n
    frame_click(io, idx[0], n, held="ctrl")
    pic = io.shot(label, keep=False)
    m = live.frames_shown(pic)
    if m < 2:
        return 1 if len(idx) == 1 else 0
    return m if len(live.frames_like(pic, m, kind)) == m else 0


def leave_building(io, st):
    """Select some of our units instead of the building that is selected
    (an Esc with a building selected cancels what it is making), the
    quickest way first (units_instead): the army's first key, read once
    the game has answered; a box round units of ours seen on the screen;
    our other keys. A key that holds nothing leaves the building
    selected (the army all aboard the Dropships or dead, the SCVs lost).
    False if nothing took the selection off the building: every Esc is
    then held back while it may be selected and making units, and the
    job "let go" goes on with it at its next turn (it looks where ours
    stand).
    Trial 72: the army's key held nothing, the keys were then read one
    after another (seven of them, 1.3 s each), none held units, and that
    was done again at every order for marines and by the job "let go",
    eleven and six seconds a turn to the end of the game, with tanks,
    fighters and marines of ours standing beside the Barracks on the
    screen all the while."""
    if units_instead(io, st, "leave", sure=True,
                     first=st.army_keys[0] if st.army_keys else None):
        return True
    not_left(io, st)
    return False


def not_left(io, st):
    """Nothing of ours could be selected in place of a building with units
    in its queue: every Esc is held back while it may be selected and
    making units (NoCancel), and the job "let go" goes on at its next
    turn."""
    io.log("norway: no key of ours took the selection off the building, and no "
           "box round units of ours seen: every Esc is held back while it may "
           "be selected and making units")
    st.left_until = io.now() + QUEUE_HOLD
    st.unfinished_selected = True
    st.let_go_next = io.now()


QUEUE_HOLD = 160               # seconds a building left selected with units in
                               # its queue may still be making them (five
                               # Dropships, 31 s each): every Esc is held back
                               # meanwhile while the card shows a building's,
                               # until something that is not a building is
                               # selected by us, by whatever means (released)


KEY_FIRST = 0.08               # seconds after a key of ours before the first look
                               # at the card (as leaving a building always had it)
KEY_EMPTY_FOR = 60             # seconds a key that showed no units when pressed
                               # to let a building go is not pressed for that
                               # again (a proposal: each empty key costs
                               # ANSWERED; trial 72 read seven of them at every
                               # order for marines)
EYE_BOXES = 2                  # boxes one look is given at most (a proposal: a
                               # box that takes no unit costs the hands' 0.19 s
                               # and ANSWERED; the largest body is boxed first)
EYE_MISS_FOR = 30              # seconds the place of a box that took no unit (a
EYE_MISS_REACH = 1.0           # bunker's lamp, a building's panel) is left out,
                               # and the tiles round it (proposals)
LEAVE_MOST = 1.5               # seconds after which letting a building go starts
                               # no further key, box or look in the same turn
                               # (a proposal: jobs.TURN; the rest is done at the
                               # next turn of the job "let go")
EYE_PLACE_AGAIN = 20           # seconds before a place looked at for units of
                               # ours is looked at again (a proposal)


def answered(io, st):
    """The game given until ANSWERED after the last box, number key or
    click that may have selected something (st.selected_at, kept by the
    io that holds Esc back): what the screen shows after that is what is
    selected now, not what was a moment before."""
    left = ANSWERED - (io.now() - st.selected_at)
    if left > 0:
        io.sleep(left)


def move_after(io, first=0.0, sure=True):
    """Whether the card shows Move (units are selected) once the game has
    answered the key or box just given: looked at `first` after it and
    then every few hundredths of a second until it does, up to ANSWERED
    (by the clock: the looks take time too). `sure`: the card did not
    show Move before that key or box, so Move on it is that input's
    answer and is taken as soon as it shows; if it did (it may have been
    the selection of a moment before, with a click on a building not yet
    shown), only the look at ANSWERED counts."""
    start = io.now()
    if first:
        io.sleep(first)
    while True:
        moved = live.move_shown(io.card())
        late = io.now() - start >= ANSWERED
        if moved and (sure or late):
            return True
        if late:
            return False
        io.sleep(SETTLE_EVERY)


def key_takes(io, st, key, sure=True):
    """A key of ours pressed in place of whatever is selected, and whether
    the card shows Move once the game has answered (move_after), never
    after a fixed short wait. A key that holds nothing leaves the old
    selection shown: it is remembered as empty, and not pressed for this
    again for KEY_EMPTY_FOR (until something is put on it: NoCancel)."""
    io.key(key)
    if move_after(io, KEY_FIRST, sure):
        st.key_empty.pop(key, None)
        return True
    st.key_empty[key] = io.now()
    return False


def units_by_eye(io, st, label="by-eye", view=None, sure=False, until=None):
    """Units of ours selected by eye in place of whatever is selected (a
    building, it may be): one look at the screen as it is (or at `view`,
    just looked at), and a box round units of ours seen there (our_men:
    any will do, a tank or a fighter too; the point is only that
    something that is not a building is selected), the largest body
    first, confirmed by Move on the card once the game has answered the
    box (move_after). Boxes are drawn only round what is seen, and never
    over the panel's corners (box_round). A box that took no unit (round
    a bunker's lamp or a building's panel alone: it took that building,
    or nothing) is followed by the next, EYE_BOXES at most, and its place
    is left out for EYE_MISS_FOR. Never Esc.
    `sure`: the caller has seen that the card shows no Move, the last
    box, key or click answered; else the game is first given ANSWERED,
    and if units are selected already nothing is boxed.
    True: Move shows. None: none of ours is seen. False: boxes were drawn
    and none took a unit, or nothing may be boxed now (a window of the
    game's lies over the view: nothing is done through it; the picture
    came back black; the view is not known and a rebuilt building, whose
    panels are orange too, may be in it; no picture showed the view
    looked at, as the minimap's view box says)."""
    if not sure:
        answered(io, st)
        if live.move_shown(io.card()):
            return True
    pic = io.shot(label, keep=False)
    for _ in range(DROP_LOOK_TRIES - 1 if view is not None else 0):
        if view_is(pic, view):
            break                       # (a view just looked at: the game moves
        io.sleep(0.1)                   # the view a little late, and a picture of
        pic = io.shot(label, keep=False)    # the old one is not read for the new)
    if live.unreadable(pic) or live.window_open(pic) or \
            (view is not None and not view_is(pic, view)):
        return False
    if view is None:
        view = live.view_shown(pic)
    now = io.now()
    if view is None:
        if rebuild_spots(st):
            return False
        points = list(live.men_seen(pic))
    else:
        st.eye_missed = [m for m in st.eye_missed if m[2] > now]
        points = [p for p, (tx, ty) in ((p, tile_at(p[0], p[1], view))
                                        for p in our_men(st, pic, view))
                  if not any(abs(tx - a) <= EYE_MISS_REACH and
                             abs(ty - b) <= EYE_MISS_REACH
                             for a, b, _ in st.eye_missed)]
    if not points:
        return None

    def held(box):
        return [p for p in points
                if box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]]
    boxes = sorted(boxes_for(points), key=lambda box: -len(held(box)))
    for k, box in enumerate(boxes[:EYE_BOXES]):
        if k and until is not None and io.now() >= until:
            break
        io.drag(*box)
        if move_after(io):
            io.log(f"norway: {len(held(box))} of ours seen on the screen and boxed "
                   f"in place of what was selected (Move shows: not a building)")
            return True
        if view is not None:
            st.eye_missed += [tile_at(x, y, view) + (io.now() + EYE_MISS_FOR,)
                              for x, y in held(box)]
    return False


def view_is(pic, view):
    """Whether a picture shows this view, as the minimap's view box says
    (within VIEW_SLACK tiles; zone_look's rule)."""
    shown = live.view_shown(pic)
    return shown is not None and abs(shown[0] - view[0]) <= VIEW_SLACK and \
        abs(shown[1] - view[1]) <= VIEW_SLACK


def our_place(st, now):
    """A place where units of ours may stand, to look there for some to
    box: the bodies of our men that the minimap shows (men_places, the
    largest first), then the field, the camp and Kiruna; the first of
    them not looked at in the last EYE_PLACE_AGAIN seconds, or None."""
    seen = men_places(st.watch, st.picture, st) or []
    places = [(x, y) for x, y, _ in sorted(seen, key=lambda p: -p[2])]
    for place in places + [HOME_FIELD, CAMP, KIRUNA]:
        k = (int(place[0] // 4), int(place[1] // 4))
        if now - st.eye_looked.get(k, -1e9) >= EYE_PLACE_AGAIN:
            st.eye_looked[k] = now
            return place
    return None


def unit_keys(st, now, first=None):
    """Our keys that may hold units, in three lists: those taken to hold
    units (`first`, the caller's own, and those with units counted on
    them: the SCVs', the Dropships', the Vultures'); the rest (the
    army's, the flight's, the Shetland Dropship's); and those of both
    that showed no units in the last KEY_EMPTY_FOR seconds when pressed
    to let a building go."""
    counted = [first]
    counted += [SCV_KEY] if st.scv_count else []
    counted += [st.drop_key] if st.drop_count else []
    counted += [st.vulture_key] if st.vulture_count else []
    others = [SCV_KEY] + list(st.army_keys) + [st.drop_key, st.vulture_key,
                                               st.flight_key, SHIP_KEY]
    known, rest, empty = [], [], []
    for keys, into in ((counted, known), (others, rest)):
        for key in keys:
            if key is None or key in known + rest + empty:
                continue
            seen = now - st.key_empty.get(key, -1e9) < KEY_EMPTY_FOR
            (empty if seen else into).append(key)
    return known, rest, empty


def released(st):
    """Something that is not a building is selected by us (Move seen on
    the card once the game had answered): whatever building was selected
    is let go, by whatever means, and the hold on every Esc for it is
    over (trial 72: it stood for 160 s from every order for marines).
    Not the hold for a new Command Center making its SCVs
    (st.making_until): that one is kept let go or not."""
    st.unfinished_selected = False
    st.let_go_fails, st.left_until, st.let_go_next = 0, -1e9, -1e9
    return True


def units_instead(io, st, label="units", first=None, sure=False, already=False,
                  places=False):
    """Some unit of ours selected in place of whatever is selected (a
    building, it may be), never by Esc (with a building under
    construction selected Esc is its Cancel; with one making units it
    cancels the last), the quickest way first:
    1. one key of ours taken to hold units (unit_keys: `first`, else one
       with units counted on it; none that showed no units in the last
       KEY_EMPTY_FOR, and none at all if there is no such key), read
       once the game has answered (key_takes);
    2. a box round units of ours seen on the screen (units_by_eye);
    3. with `places`, and none of ours on the screen: a look where ours
       stand (our_place), and a box round those seen there;
    4. our other keys, one after another (with `places`, those that
       showed no units a moment ago as well, in turn).
    After LEAVE_MOST no further key, box or look is begun: the turn ends,
    and the job "let go" goes on at its next.
    `sure`: the caller has seen a building's card, the click or key that
    selected it answered (so Move on the card can only be the answer to
    what is pressed now). `already`: if units are selected already, the
    last box, key or click answered, that is enough and nothing is
    pressed (the job "let go": another job's box or key has let the
    building go). True once Move shows (the hold on Esc is then over:
    released).
    The reads rest on the game answering within ANSWERED. Where it
    answers later, a key that holds units is taken for empty: its units
    are selected all the same a moment after, the Esc guard waits for
    that at every Esc, and the job "let go" then finds units selected
    (`already`) and forgets what was thought of the keys."""
    until = io.now() + LEAVE_MOST
    moved = False
    if not sure:
        moved = live.move_shown(io.card())
        if moved and already:
            answered(io, st)
            if live.move_shown(io.card()):
                st.key_empty.clear()
                return released(st)
            moved = False
    known, rest, empty = unit_keys(st, io.now(), first)
    pressed = bool(known)
    if known and key_takes(io, st, known.pop(0), not moved):
        return released(st)
    seen = units_by_eye(io, st, label, sure=sure or pressed, until=until)
    if seen:
        return released(st)
    if seen is None and places and io.now() < until:
        place = our_place(st, io.now())
        if place is not None:
            view = look(io, *place)
            if units_by_eye(io, st, label, view, True, until):
                return released(st)
    keys = known + rest
    if places and empty:
        # (the last resort, the job "let go": the keys that showed no units
        # a moment ago are pressed again too, in turn, as far as the time
        # allows: one may hold units again)
        k = st.walk_at % len(empty)
        keys = keys + empty[k:] + empty[:k]
    for key in keys:
        if io.now() >= until:
            break
        st.walk_at += key in empty
        if key_takes(io, st, key):
            return released(st)
    return False


def queue_full(io, st, kind, label):
    """The building's own key or click showed none of its buttons: is it
    the building standing with its queue full? Its card then has the
    first button empty (no more can be ordered), the rally point and
    Cancel (live.full_queue_shown; the whole screen is looked at only
    when the first button is empty). The fourth review: this read as "no
    building", three such reads running took a standing Starport or
    Barracks for lost, and since step 7.6 that is acted on (no more
    Dropships or marines; since 7b.5 an SCV sent to build another). It is
    not a miss: nothing is ordered (the queue is full), the count of
    reads without the building starts again, and the building is let go
    by a key of ours, never Esc (it is making units). Not concluded
    while a building may have stayed selected from before (an Esc held
    back, not yet let go): then the card may be that one's."""
    if not live.placing_shown(io.card()):
        return False
    if not live.full_queue_shown(io.shot(label, keep=False)):
        return False
    stuck = st.unfinished_selected
    if not stuck:
        st.no_building[kind] = 0
    io.log(f"norway: the {kind}'s queue is full (its first button empty, the rally "
           f"point and Cancel shown): nothing ordered, let go by a key"
           + (" (not counted either way: a building may have stayed selected "
              "from before)" if stuck else ""))
    if not units_instead(io, st, label, sure=True):
        not_left(io, st)
    return True


def order_dropships(io, st, n, quiet=False):
    """n Dropships at the Starport (on its key), gathering at DROP_RALLY.
    How many were ordered."""
    if st.starport_lost:
        return 0                        # (an answer: none can be made)
    clear_modes(io)
    io.key(KEYS["Starport"])
    io.sleep(0.2)
    if not building_shown(io, 0.2, ANSWERED):
        if queue_full(io, st, "Starport", "dropships-full"):
            # (what is in the making is known for once: five)
            st.drop_queued, st.drop_ordered_at = DROP_BATCH, io.now()
            st.drop_due = [io.now() + DROP_LONGEST * (j + 1) for j in range(DROP_BATCH)]
            st.drop_clocked = True
            return 0
        # (an empty key leaves the old selection shown: not the Starport)
        building_missed(io, st, "Starport", "dropships-miss")
        io.log("norway: the Starport's key does not show its buttons: no "
               "Dropships ordered")
        return 0
    st.no_building["Starport"] = 0
    io.key("r")                         # the rally point (the owner's way),
    io.sleep(0.1)                       # first, so that all of them go there
    io.click(*live.mm_point(*DROP_RALLY))
    io.sleep(0.1)
    for _ in range(n):
        io.key("d")
        io.sleep(0.08)
    # No Esc now: with a building selected Esc cancels the last unit in
    # its queue (trial 63: Esc, Esc after every order took two Dropships
    # back out of the queue each time; three were out after 135 s).
    # Something else is selected instead, so that the next Esc is harmless.
    leave_building(io, st)
    st.drop_ordered += n
    st.drop_queued = min(DROP_BATCH, st.drop_queued + n)
    st.drop_ordered_at = io.now()
    for _ in range(n):                  # (each out DROP_LONGEST after the one
        st.drop_due.append(max([io.now()] + st.drop_due) + DROP_LONGEST)  # before)
    st.drop_due = st.drop_due[-DROP_BATCH:]
    st.drop_clocked = True
    if not quiet:
        io.log(f"norway: {n} Dropships ordered at the Starport (more are "
               f"ordered every {DROP_EVERY} s until {DROPSHIPS} are out)")
    return n


def dropships_due(io, st, n, before):
    """How many Dropships to order at a look, with n out on the key (and
    `before` at the look before): up to DROPSHIPS, never more. The
    Starport's queue cannot be read, so it is reckoned at its fullest:
    what was ordered, five at most, less those that have come out since.
    A Dropship lost between two looks hides one come out: the reckoning
    is then too high, so fewer are ordered, never too many. Once the
    count has stood still for DROP_QUIET seconds of regular looks (one
    comes out every 31 s while the queue holds any) the queue is taken
    to be empty: what the game refused (no money) is ordered again. A
    change of the count, or a gap in the looks (a drop out, the loading
    held), starts that quiet again: then what came out cannot be told
    from what was lost."""
    now = io.now()
    came = max(0, n - before)
    st.drop_queued = max(0, st.drop_queued - came)
    if n != before or now - st.drop_looked > 2 * DROP_EVERY:
        st.drop_still = now
    st.drop_looked = now
    if st.drop_queued and now - max(st.drop_still, st.drop_ordered_at) >= DROP_QUIET:
        st.drop_queued = 0
    # (and by the clock, whatever the looks: once the last one ordered is
    # past its time in the queue, DROP_LONGEST each, what has not come
    # out was never taken by the game, or is lost. Trial 75: five the
    # game had refused were reckoned in the making to the end, each drop
    # beginning the quiet wait afresh)
    st.drop_due = [t for t in st.drop_due[came:] if t > now]
    if st.drop_clocked and st.drop_queued and not st.drop_due:
        io.log(f"norway: {st.drop_queued} Dropships ordered have not come out in "
               f"their time ({DROP_LONGEST} s each in the queue): the game did not "
               f"take them; they are ordered again")
        st.drop_queued = 0
    return max(0, min(DROP_BATCH, DROPSHIPS - n) - st.drop_queued)


def gather_dropships(io, st):
    """The Dropships at their waiting place added to their key (those
    keyed before stay on it wherever they are): a box there; one of its
    Dropships picked alone and centred (Ctrl+C); Ctrl+click on it takes
    every Dropship on the screen. How many the key holds."""
    clear_modes(io)
    view = look(io, *DROP_RALLY)
    a = on_view(DROP_RALLY[0] - DROP_BOX, DROP_RALLY[1] - DROP_BOX, view)
    z = on_view(DROP_RALLY[0] + DROP_BOX, DROP_RALLY[1] + DROP_BOX, view)
    io.drag(*box_within(a, z))
    io.sleep(0.15)
    pic = io.shot("dropships", keep=False)
    n = live.frames_shown(pic)
    got = 0
    if n >= 2:
        idx = live.frames_like(pic, n, "dropship")
        if idx and len(idx) < n:
            frame_click(io, idx[0], n)          # one alone, to the middle,
            at, _, _ = ship_seen(io)            # found there by its ring,
            io.click_with("ctrl", int(at[0]), int(at[1]) + 4)   # then all of its kind
            io.sleep(0.15)
            pic = io.shot("dropships", keep=False)
            m = live.frames_shown(pic)
            got = m if m >= 2 and len(live.frames_like(pic, m, "dropship")) == m \
                else (1 if m < 2 else 0)
        elif idx:
            got = n
    else:                               # one unit alone: a Dropship has no
        got = 1 if live.move_shown(io.card()) and \
            not live.attack_shown(pic) else 0      # Attack button
    if got:
        io.combo("shift" if st.drop_count else "ctrl", st.drop_key)
        io.sleep(0.05)
    elif st.drop_count:
        # the box held men only (they stand there too now): a Dropship of
        # the key seen in view, and Ctrl+click on its body takes every
        # Dropship on the screen, the new ones with it
        io.key(st.drop_key)
        io.sleep(0.1)
        look(io, *LOAD_VIEW, wait=0.2)
        seen = [p for p in live.selected_rings(io.shot("gather", keep=False))
                if in_free_area(p[0], p[1], 20)]
        if seen:
            io.click_with("ctrl", seen[0][0], seen[0][1] + 4)
            io.sleep(0.15)
            pic = io.shot("dropships", keep=False)
            m = live.frames_shown(pic)
            if m >= 2 and len(live.frames_like(pic, m, "dropship")) == m:
                io.combo("shift", st.drop_key)
                io.sleep(0.05)
    io.key(st.drop_key)                 # what the key holds now
    io.sleep(0.2)
    if not live.move_shown(io.card()):
        st.drop_count = 0
        return 0
    # (Dropships only: a key whose Dropships are all lost leaves the old
    # selection shown, the men the box took at the rally perhaps, and
    # they are not counted as Dropships. The count says whether the
    # Dropships came back, and that is acted on: step 7.6)
    st.drop_count = dropships_counted(io.shot("dropships", keep=False))
    return st.drop_count


def one_dropship(io, st, i, key=None):
    """Dropship i of the key (the drop key if none is given) selected
    alone. False if the key does not hold that many."""
    io.key(key or st.drop_key)
    io.sleep(0.2)
    if not live.move_shown(io.card()):
        return False
    n = live.frames_shown(io.shot("dropships", keep=False))
    if n >= 2:
        if i >= n:
            return False
        frame_click(io, i, n)
    elif i:
        return False
    return True


def centre_on_selected(io):
    """Ctrl+C: the game puts the selected unit in the middle of the view
    (the owner's recording for Russia's air: to half a tile). The screen
    point it is then at."""
    io.combo("ctrl", "c")
    io.sleep(0.15)
    return CENTRED_AT


def someone_aboard(io):
    """With one Dropship selected: U asks for a target only if someone is
    aboard. Left out of that mode again."""
    io.key("u")
    io.sleep(0.15)
    loaded = live.placing_shown(io.card())
    clear_modes(io)
    return loaded


def men_into(io, key, ship):
    """The men on an army key walk into the Dropship that `ship()` selects
    alone: the Dropship centred with Ctrl+C, then the key, and a
    right-click on the middle of the view, where it is (trial 62: aimed
    by where it had been sent, the click fell a tile beside it and nobody
    got in). False if the key has no men left on the ground."""
    clear_modes(io)
    if not ship():
        return False
    at = centre_on_selected(io)
    io.key(key)
    io.sleep(0.12)
    if not live.move_shown(io.card()):
        return False                    # all of them are aboard already
    io.click(at[0], at[1], button="right")
    io.sleep(0.06)
    return True


AIMS = [(0, 4), (0, 18), (-20, 10), (20, 10)]   # screen pixels from the top
                               # of a Dropship's ring: where it is clicked,
                               # another point each time nobody got in
FULL_SPOT = (171.5, 26.5)      # where the full ones wait, apart from those with
                               # room (the owner, trial 66) and well out of the
                               # field's view, so that a look at the field
                               # shows only those still to be loaded
NEAR_SHIP = (12.0, 4.5)        # tiles round a Dropship looked at for men


def ship_seen(io):
    """The selected Dropship brought to the middle of the view (Ctrl+C)
    and found there by its selection ring: the screen point of its body,
    whether it was seen, and whether it is still flying (the owner,
    trial 66: aim at what is seen, not at where it should be. Trial 67:
    a Dropship still on its way was clicked where it had been half a
    second before, four times running; two looks a moment apart tell)."""
    at = centre_on_selected(io)
    ring = live.selected_ring(io.shot("ship-seen", keep=False), at)
    if not ring:
        return (at[0], at[1] + 12), False, False
    io.sleep(SHIP_STILL)
    again = live.selected_ring(io.shot("ship-seen", keep=False), at)
    if again and abs(again[0] - ring[0]) + abs(again[1] - ring[1]) > SHIP_MOVED:
        return (again[0], again[1]), True, True
    ring = again or ring
    return (ring[0], ring[1]), True, False


LOAD_AREA = (80, 0, 215, 78)   # tiles: Oslo, Sweden, Kiruna, Finland and
                               # Murmansk; Shetland (west of it) is left out
                               # (the owner, trial 67)
MEN_PIXELS = 2                 # of our minimap pixels together: men to fetch
MEN_BESIDE = 3.0               # tiles east of them the Dropship stops (not over
                               # them: a click on it would fall on a man)
MEN_TRIES = 3                  # places a Dropship is sent to for men at most
NOT_MEN = 5                    # tiles round the Dropships' and SCVs' places and
                               # Oslo's mines whose pixels are not men
SHIP_STILL = 0.15              # seconds between the two looks at a Dropship
SHIP_MOVED = 8                 # screen pixels between them: it is still flying


def men_places(watch, picture, st, fresh=None):
    """Where our men stand away from the field, the largest body first
    (tile points with their minimap pixels), read off the minimap (the
    owner, trial 67: the bot looks for its units in Finland, Murmansk,
    Kiruna, Oslo and Sweden). With a second picture only those who have
    not moved between the two count: men already walking are left to
    walk. Shetland's men, Denmark's, the Dropships' own places, the SCVs
    by the depots, the mines at Oslo, our buildings that have flown and
    landed, and places that turned out to hold no men (trial 68: a
    Missile Turret and the Heavy Industry in Sweden were "called" nine
    times) are left out. None when the minimap cannot be read."""
    if watch is None or picture is None:
        return None
    x0, y0, x1, y1 = LOAD_AREA
    away = [DROP_RALLY, FULL_SPOT, REPAIR_SPOT, SCV_WAIT, OSLO_BEACON,
            (DEPOTS_AT[0] + 4, DEPOTS_AT[1])]
    # our buildings that have flown and landed show as units too
    away += [(BARRACKS_SPOT[0] / T + 2, BARRACKS_SPOT[1] / T + 1),
             (PORT_MOUSE[0] + 2, PORT_MOUSE[1] + 1),
             (KIRUNA_LAND[0][0] + 2, KIRUNA_LAND[0][1] + 1)]
    away += rebuild_spots(st)           # (and those rebuilt, or being rebuilt)
    units = watch.units(picture)
    if fresh is not None:
        units = units & watch.units(fresh)
    px = set()
    for c, r in units:
        mx, my = live.from_drawn(c, r)
        tx, ty = mx / T, my / T
        if not (x0 <= tx < x1 and y0 <= ty < y1) or in_denmark(mx, my):
            continue
        if any(abs(tx - ax) <= (9 if k == 5 else NOT_MEN) and
               abs(ty - ay) <= (9 if k == 5 else NOT_MEN)
               for k, (ax, ay) in enumerate(away)):
            continue
        if any(abs(tx - ax) <= NOT_MEN_REACH and abs(ty - ay) <= NOT_MEN_REACH
               for ax, ay in st.not_men):
            continue
        px.add((c, r))
    out = []
    for g in live.clusters(px, 5, 5):
        if len(g) < MEN_PIXELS:
            continue
        pts = [live.from_drawn(c, r) for c, r in g]
        out.append((sum(p[0] for p in pts) / len(pts) / T,
                    sum(p[1] for p in pts) / len(pts) / T, len(g)))
    return out


# ----------------------------------------------------------- loading, by sight
# Trial 68 (build fd74413), and what the owner said of it: the loading
# took minutes and loaded nobody, and the bot dragged boxes over ground
# with no units on it. Found in the recording:
# - each box at the field was cut down to "the first picture that is not
#   an SCV, a Dropship or a Vulture" and its kind; fighters come first in
#   the panel, so three fighters were sent at a Dropship, eleven times;
# - men elsewhere were fetched with nine blind boxes over a whole screen,
#   every twelve seconds, mostly at a Missile Turret, at the Heavy
#   Industry in Sweden and at fighters, none of which can walk to Finland.
# Now the bot looks first. Its men are found on the game screen by their
# orange (live.men_seen), checked against the minimap, and a box is only
# ever drawn round men it has seen. Every picture of a selection is named
# (live.frame_kinds) and only those who can board are sent. A Dropship
# is picked by a click on its body, its card read in the same glance:
# full, it flies off to the full ones' place; with room, the nearest men
# are boxed and right-clicked onto it. About a second for each.
BOARDERS = ("marine", "ghost", "kerrigan", "tank")   # who goes aboard (the owner:
                               # marines, the Elite and Rifle Soldiers, tanks)
LOAD_VIEW = (HOME_FIELD[0] - 1.0, HOME_FIELD[1] - 1.0)   # the men and the Dropships
BOARD_TIME = 2.5               # seconds men need to walk into a Dropship
SAME_SHIP = 0.7                # tiles: the Dropship just given its men
SHIPS_A_STEP = 4               # Dropships dealt with in one step at most
BOX_MEN = 10                   # men a box is drawn round at most (a selection
                               # holds twelve)
BOX_PAD = (30, 26, 30, 40)     # screen pixels a box reaches past the men seen
                               # (left, up, right, down: a man stands below
                               # his shoulders)
BOX_REACHES = (170, 300)       # screen pixels a body of men may reach from its
                               # middle: close first, wider for stragglers
BOX_REACH = 170                # screen pixels: men this near one another may
                               # share a box
NOT_MEN_REACH = 2.0            # tiles round a place found to hold no men
LOAD_STUCK = 6                 # orders in a row with no Dropship filled: the
                               # click is aimed at another point of it
TANKS_ONLY_TIME = 30           # seconds a body found to be tanks alone is left
                               # out for a Dropship with no room for one
LOAD_PAUSE = 0.4               # seconds before the next step while there is loading to do
LOAD_IDLE = 2.0                # and when there was none (more each time)
LOAD_IDLE_MOST = 8.0
CALL_EVERY = 10                # seconds between looks for far-off men
CALL_NEAR = 12                 # tiles from the field: men there are near enough
CALL_BOXES = 6                 # boxes in one call at most
CALL_AGAIN = (25, 90)          # seconds before a place is looked at again: when
                               # its men were sent, and when none could be


PANEL = (600, 880, 1125, 1062)     # the selection panel: the small pictures of
                                   # those selected, or one unit's card
PANEL_CHANGED = 40             # of its pixels (shrunk to 175 by 60) that differ:
                               # it shows another selection
SETTLE_FIRST = 0.06            # seconds after a click before the first look
SETTLE_EVERY = 0.04            # and between the looks after it
SETTLE_MOST = 0.45             # no change by then: nothing new was selected


def panel_of(pic):
    """What the selection panel shows in a picture, to tell two looks
    apart by."""
    if pic is None:
        return None
    if tuple(getattr(pic, "size", ())) != tuple(live.SCREEN):
        # (a stand-in for a picture, in the tests)
        return ("stand-in", tuple(getattr(pic, "kinds", ())),
                getattr(pic, "card", None), tuple(getattr(pic, "sel", ())))
    import numpy as np
    return np.asarray(pic.crop(PANEL).convert("L").resize((175, 60))).astype(int)


def selection_of(pic):
    """What is selected in a picture, whatever the command card shows (a
    mode of ours changes the card and leaves the selection): the
    selection panel, to tell two looks apart by."""
    if pic is not None and tuple(getattr(pic, "size", ())) != tuple(live.SCREEN):
        # (a stand-in for a picture, in the tests)
        return ("stand-in", tuple(getattr(pic, "kinds", ())),
                tuple(getattr(pic, "sel", ())), getattr(pic, "building", None))
    return panel_of(pic)


def panel_differs(a, b):
    if a is None or b is None:
        return True
    if isinstance(a, tuple) or isinstance(b, tuple):
        return a != b
    return int((abs(a - b) > 40).sum()) >= PANEL_CHANGED


def settled(io, before, label="look", longest=SETTLE_MOST, same=False):
    """The screen once the game has caught up with the click or box just
    given: looked at every few hundredths of a second until the selection
    panel shows something other than `before` (with `same`: until it
    shows `before`), or `longest` seconds have passed (then nothing new
    was selected). Trial 69: read a tenth of a second after a click, the
    panel still showed the old selection, so Dropships that had been
    picked, and were full, were taken for misses, again and again."""
    io.sleep(SETTLE_FIRST)
    waited = SETTLE_FIRST
    pic = io.shot(label, keep=False)
    while panel_differs(before, panel_of(pic)) == same and waited < longest:
        io.sleep(SETTLE_EVERY)
        waited += SETTLE_EVERY
        pic = io.shot(label, keep=False)
    return pic


def boxed(io, box, before=None, label="box"):
    """A box dragged, and the screen once it shows what the box took."""
    if before is None:
        before = panel_of(io.shot(label, keep=False))
    io.drag(*box)
    return settled(io, before, label)


def building_shown(io, waited, longest=SETTLE_MOST):
    """Whether the first command button shows a building's own buttons,
    looked at again every few hundredths of a second until it does (the
    game answers a key or a click a little late), up to `longest` in
    all; `waited`: the seconds waited already. A key that holds nothing,
    or a click on empty ground, leaves the old selection shown: no
    building then. Three reads running that show none take a building
    for lost, and that is acted on (step 7.6): a read taken before the
    game had answered must not be one of them."""
    while not live.building_card(io.card()):
        if waited >= longest:
            return False
        io.sleep(SETTLE_EVERY)
        waited += SETTLE_EVERY
    return True


def building_missed(io, st, kind, label):
    """A click or a key that should have selected a building of ours
    showed none of its buttons by ANSWERED. The game may still answer
    later (the third review: the Barracks then stayed selected unseen,
    and the next Esc of any job cancelled the last marine in its queue;
    the Starport and its Dropships alike), so our units are selected by a
    key in its place, each read once the panel shows them, never by Esc
    (and with no key that shows units, by a box round units of ours seen
    on the screen: trial 72). The miss counts towards the building being
    lost (LOST_READS) unless a building's buttons came up meanwhile (or
    the card of one with its queue full): three answers that came late
    are not a building lost (it would be rebuilt while it stands). The
    keys are read here as they always were (units_by_key: by what the
    panel shows, whichever key gave it): an answer later than ANSWERED
    is this step's own subject, and the quicker reads rest on ANSWERED."""
    late = []
    key = units_by_key(io, st, label, lambda pic: late.append(
        live.building_card(pic) or live.full_queue_shown(pic)))
    if key is None and units_by_eye(io, st, label):
        key = "none (a box round units of ours seen)"
        released(st)
    if any(late):
        io.log(f"norway: the {kind}'s buttons showed later than they were waited "
               f"for: let go by key {key}, nothing ordered, and not counted as a "
               f"read without it")
        if key is None:
            not_left(io, st)            # (it is selected, and may be making units)
    else:
        # (counted whether or not a key showed our units: the fourth review:
        # with the SCVs and the army dead no key does, and a destroyed
        # building was never counted. A late answer would have shown while
        # the keys were read, each waited for)
        st.no_building[kind] = st.no_building.get(kind, 0) + 1


WINDOW_TRIES = 4               # Esc this often in a row for a window that stays
WINDOW_REST = 30               # seconds it is then left alone (it may be none)


def window_closed(io, pic, st=None):
    """True if one of the game's own windows lay over the game view in
    this picture (the Alliances window, trial 69); it is closed with Esc
    and said in the log. Nothing may be boxed or clicked through it. One
    that does not go away after a few tries is left alone for a while,
    so that a wrong reading cannot hold the bot up."""
    if not live.window_open(pic):
        if st is not None:
            st.window_tries = 0
        return False
    if st is not None:
        if io.now() < st.window_rest:
            return False
        st.window_tries += 1
        if st.window_tries > WINDOW_TRIES:
            st.window_tries, st.window_rest = 0, io.now() + WINDOW_REST
            io.log("norway: what looks like a window of the game's does not "
                   "close with Esc: carrying on as if there were none")
            return False
    io.key("esc")
    io.sleep(0.2)
    io.log("norway: a window of the game's lay over the view: closed with "
           "Esc, nothing done through it")
    return True


def tile_at(x, y, view):
    """The tile point at a screen pixel in a view."""
    return view[0] + x / live.TILE_PX, view[1] + y / live.TILE_PX


def our_men(st, pic, view, ships=()):
    """The screen points of our men in this view, as seen: by their
    colour on the game screen (live.men_seen), less the Dropships' own
    stripes, less what the minimap knows to be a building of ours (a
    turret's lamp is orange too), less places found to hold no men. The
    minimap is only trusted to strike a few out: if it would strike out
    most of what is seen, the view is not where it was taken to be, and
    what is seen stands."""
    seen = []
    built = rebuild_spots(st)
    for x, y in live.men_seen(pic, away=ships):
        tx, ty = tile_at(x, y, view)
        if any(abs(tx - a) <= NOT_MEN_REACH and abs(ty - b) <= NOT_MEN_REACH
               for a, b in st.not_men):
            continue
        if any(abs(tx - a) <= REBUILT_REACH[0] and abs(ty - b) <= REBUILT_REACH[1]
               for a, b in built):
            continue                    # (a building's panels, not men: a box
        seen.append((x, y))             # round them alone would select it)
    units = st.watch.units(pic) if st.watch is not None else None
    if not units or not seen:
        return seen
    out = []
    for x, y in seen:
        c, r = live.to_drawn(*(v * T for v in tile_at(x, y, view)))
        if any((c + i, r + j) in units for i in (-1, 0, 1) for j in (-1, 0, 1)):
            out.append((x, y))
    return out if len(out) * 2 >= len(seen) else seen


REBUILT_REACH = (2.5, 2.0)     # tiles from a rebuilt building's middle (4 by 3
                               # tiles, and half a tile round it) in which
                               # nothing seen is taken for men


def rebuild_spots(st):
    """The middles (tiles) of the buildings a rebuild has placed: being
    built, or standing since. They show on the minimap as units of ours,
    and their panels are orange as our men's shoulders are. One placed
    counts until it is seen standing or could no longer be under
    construction (st.sites), whatever its rebuild takes it for."""
    return [r.spot for r in st.rebuild.values()
            if r.spot is not None and r.stage not in ("money", "given up")] + \
        [site[2] for site in st.sites if site[2] is not None]


def box_round(points):
    """The box to drag round men seen at these screen points. It keeps off
    the panel corners that reach into the game view (trial 69: a box
    dragged over the Alliances button opened the Alliances window), and
    neither of its corners lies in the screen's edge zone: the cursor
    rests where a box ends, and there the view scrolls away under it
    (trial 72: three boxes ended at x = 1916, and the view ran to the
    map's east end; live.EDGE_ZONE)."""
    l, t, r, b = live.GAME_AREA
    x0 = int(max(l + 4, min(p[0] for p in points) - BOX_PAD[0]))
    y0 = int(max(t + 4, min(p[1] for p in points) - BOX_PAD[1]))
    x1 = int(min(r - 4, max(p[0] for p in points) + BOX_PAD[2]))
    y1 = int(min(b - 4, max(p[1] for p in points) + BOX_PAD[3]))
    for hl, ht, hr, hb in live.HUD_CORNERS:
        if x0 < hr + 6 and x1 > hl - 6 and y1 > ht - 6:
            y1 = ht - 8                 # (the corners are at the bottom)
            y0 = min(y0, y1 - 12)
    x0, y0 = live.off_edge(x0, y0)
    x1, y1 = live.off_edge(x1, y1)
    return (x0, y0, x1, y1)


def bodies_for(points, per=BOX_MEN, reach=BOX_REACH):
    """The men seen (screen points) as bodies of neighbours, `per` to a
    body at most."""
    left = sorted(points)
    out = []
    while left:
        seed = left[0]
        near = sorted((p for p in left if abs(p[0] - seed[0]) <= reach
                       and abs(p[1] - seed[1]) <= reach),
                      key=lambda p: (p[0] - seed[0]) ** 2 + (p[1] - seed[1]) ** 2)[:per]
        for p in near:
            left.remove(p)
        out.append(near)
    return out


def boxes_for(points, per=BOX_MEN, reach=BOX_REACH):
    """Boxes round the men seen, and only there: neighbours together, ten
    to a box at most."""
    return [box_round(body) for body in bodies_for(points, per, reach)]


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def group_for(ship, free, used, per=BOX_MEN, want=None):
    """The men to box for a Dropship: a body of men standing together
    whose box does not run into a box already used in this look (trial
    68's picture: the ten nearest men left over lay all round the boxes
    of the two Dropships before, and their box took in the whole field).
    Every man seen is tried as the middle of such a body; the largest
    wins, and of equals the one nearest the Dropship. Men standing close
    together first; only when that gives fewer than are wanted (the last
    stragglers, a few here and a few there) is the box let reach wider."""
    want = min(per if want is None else want, len(free))
    best = []
    for reach in BOX_REACHES:
        best, best_far = [], 0
        for seed in free:
            grp = []
            for q in sorted(free, key=lambda q: (q[0] - seed[0]) ** 2 + (q[1] - seed[1]) ** 2):
                if len(grp) >= per or abs(q[0] - seed[0]) > reach or \
                        abs(q[1] - seed[1]) > reach:
                    break
                if any(overlap(box_round(grp + [q]), b) for b in used):
                    continue
                grp.append(q)
            far = (seed[0] - ship[0]) ** 2 + (seed[1] - ship[1]) ** 2
            if len(grp) > len(best) or (grp and len(grp) == len(best) and far < best_far):
                best, best_far = grp, far
        if len(best) >= want:
            break
    return best


def take_boarders(io, alone=True, pic=None, room=None, also=()):
    """What a box took, cut down to those who can go aboard a Dropship:
    every small picture is named, and fighters, Dropships, SCVs, Vultures
    and anything unknown are dropped (one or two by Shift+click each;
    more by one Ctrl+click on a boarder's picture, which keeps his
    kind). With `room` (the seats left in the Dropship), a kind that
    needs more seats than that is dropped too: a tank takes four (trial
    71). How many are left selected, and what the box held. `pic`: the
    screen after the box, once it has settled. `also`: kinds kept besides
    the boarders (an attack on foot takes the Light Tanks, whose picture
    is the Vulture's, as well)."""
    if pic is None:
        pic = io.shot("box", keep=False)
    n = live.frames_shown(pic)
    if n < 2:
        # one unit alone (its large picture), a building, or nothing
        if not live.move_shown(pic):
            return 0, "nothing that moves"
        if not live.attack_shown(pic):
            return 0, "a Dropship"
        if live.scv_selected(pic):
            return 0, "an SCV"
        return (1 if alone else 0), "one unit"
    kinds = live.frame_kinds(pic, n)
    good = [i for i, k in enumerate(kinds) if (k in BOARDERS or k in also) and
            (room is None or live.SEATS.get(k, 1) <= room)]
    bad = [i for i in range(n) if i not in good]
    held = ", ".join(f"{sum(k == name for k in kinds)} {name or 'unknown'}"
                     for name in sorted(set(kinds), key=str))
    if room is not None and any(k in BOARDERS and live.SEATS.get(k, 1) > room
                                for k in kinds):
        held += f" (no room for a tank: {room} seat{'' if room == 1 else 's'} left)"
    if not good:
        return 0, held
    if not bad:
        return n, held
    if len(bad) <= 2 and n - len(bad) >= 2:
        m = n
        for i in sorted(bad, reverse=True):
            frame_click(io, i, m, held="shift")
            m -= 1
        return m, held
    names = [kinds[i] for i in good]
    kind = max(set(names), key=names.count)
    frame_click(io, kinds.index(kind), n, held="ctrl")
    return names.count(kind), held


def board_by_sight(io, key):
    """The men standing by the Dropship on `key`, as the bot sees them,
    boxed and right-clicked onto it: the Dropship picked by its key,
    brought to the middle of the view and found by its ring; the largest
    body of men in view boxed, those who cannot board dropped. How many
    were sent (0: it is still flying, or no men are seen)."""
    clear_modes(io)
    io.key(key)
    io.sleep(0.12)
    if not live.move_shown(io.card()):
        return 0
    at, seen, moving = ship_seen(io)
    if moving:
        return 0
    men = live.men_seen(io.shot("ship-men", keep=False), away=[at])
    body = group_for(at, men, [])
    if len(body) < 2:
        return 0
    count, held = take_boarders(io, pic=boxed(io, box_round(body)))
    if not count:
        return 0
    for _ in range(2):
        io.click(int(at[0]), int(at[1]) + 4, button="right")
        io.sleep(0.05)
    return count


def load_step(io, st, watch=None, picture=None):
    """One step of loading, by sight (the owner, after trials 67 to 69).
    One look at the field with the Dropships' key pressed shows every
    Dropship there (the life bar under each) and every man (his orange).
    Then, for a few Dropships at a time, nearest the men first: a click on
    its body picks it alone and its card says how many are aboard. Full:
    it flies to the full ones' place, so those at the field are those
    with room. With room: the men nearest it are boxed (a box only round
    men seen), those who cannot board dropped, and they are right-clicked
    onto its body twice. A Dropship just given its men is left alone
    while they walk in. After every click and box the screen is read only
    once it shows the new selection. True if a Dropship was sent off or
    given men."""
    if not st.drop_count:
        return False
    now = io.now()
    st.load_memory = [m for m in st.load_memory if now - m["at"] < BOARD_TIME]
    st.load_next = min((m["at"] + BOARD_TIME for m in st.load_memory),
                       default=None)
    clear_modes(io)
    io.key(st.drop_key)                 # (the key first, the view after: the
    io.sleep(0.1)                       # key of what is selected already
    view = look(io, *LOAD_VIEW, wait=0.2)   # makes the game jump to it)
    first = [p for p in live.selected_rings(io.shot("field", keep=False))
             if in_free_area(p[0], p[1], 20) and not live.on_hud(p[0], p[1], 20)]
    if not first:
        return False
    io.sleep(SHIP_STILL)
    pic = io.shot("field", keep=False)
    if window_closed(io, pic, st):
        return False
    # a Dropship on the move (new from the Starport, or flying to meet its
    # men) is left alone: a click would fall where it was (trial 67)
    ships = [p for p in live.selected_rings(pic)
             if in_free_area(p[0], p[1], 20) and not live.on_hud(p[0], p[1], 20)
             and any(abs(p[0] - q[0]) <= SHIP_MOVED and abs(p[1] - q[1]) <= SHIP_MOVED
                     for q in first)]
    if not ships:
        return False
    men = our_men(st, pic, view, ships)
    st.seen_field = (len(ships), len(men))
    whole = panel_of(pic)               # the panel with the whole key selected
    is_whole = True                     # (it is, now)
    used, acted, served = [], False, 0
    missed = off = given = 0
    dx, dy = AIMS[st.load_aim % len(AIMS)]

    def far(p):
        return min(((p[0] - x) ** 2 + (p[1] - y) ** 2 for x, y in men),
                   default=0)
    for k, p in enumerate(sorted(ships, key=far)):
        if served >= SHIPS_A_STEP:
            break
        if k and cut_here(io, st):
            break                       # (a cut point: between two Dropships)
        tile = tile_at(p[0], p[1], view)
        if any(abs(m["tile"][0] - tile[0]) <= SAME_SHIP and
               abs(m["tile"][1] - tile[1]) <= SAME_SHIP for m in st.load_memory):
            continue                    # its men are still walking in
        free = [q for q in men if not any(b[0] <= q[0] <= b[2] and
                                          b[1] <= q[1] <= b[3] for b in used)]
        # that Dropship alone, by a click on its body. The whole key is
        # selected first, so that the panel is seen to change when the
        # click picks one of them, and a click that picks nothing (or a
        # man) is known for a miss.
        if not is_whole and st.drop_count >= 2:
            io.key(st.drop_key)
            settled(io, whole, "ship", longest=0.3, same=True)
        io.click(p[0] + dx, p[1] + dy)
        is_whole = False
        card = settled(io, whole, "ship") if st.drop_count >= 2 else \
            settled(io, None, "ship")
        if live.frames_shown(card) >= 2 or not live.move_shown(card) \
                or live.attack_shown(card):
            missed += 1                 # the click fell beside it, or on a man
            st.load_misses += 1
            is_whole = live.frames_shown(card) >= 2 and \
                not panel_differs(whole, panel_of(card))
            continue
        served += 1
        aboard = live.cargo_seats(card)     # seats taken: a tank takes four
        seats_at(st, tile, aboard if aboard < DROP_SEATS else None)
        if aboard:
            st.men_aboard = True        # (seen aboard: an order can be obeyed)
        if aboard >= DROP_SEATS:
            io.click(*live.mm_point(*FULL_SPOT), button="right")
            io.sleep(0.05)
            st.sent_full = min(st.sent_full + 1, st.drop_count)
            if io.now() - st.home_at <= CAME_FULL_WITHIN and not any(
                    abs(t[0] - tile[0]) <= SAME_SHIP and abs(t[1] - tile[1]) <= SAME_SHIP
                    for t in st.home_given):
                st.came_full += 1       # (it came home so: it flew, and nobody
                                        # was sent into it since)
            st.load_orders = 0
            acted = True
            off += 1
            continue
        need = DROP_SEATS - aboard
        if need < live.SEATS["tank"]:
            # too little room for a tank: the men where only tanks were
            # found for such a Dropship are left for one with room
            free = [q for q in free if not any(
                abs(tile_at(q[0], q[1], view)[0] - a) <= NOT_MEN_REACH and
                abs(tile_at(q[0], q[1], view)[1] - b) <= NOT_MEN_REACH
                for a, b, until in st.tanks_only if now < until)]
        if not free:
            continue                    # no men seen for it just now
        body = group_for(p, free, used, max(4, min(BOX_MEN, need + 2)), need)
        if not body:
            continue
        if cut_here(io, st):
            break                       # (a cut point: its card read, its box not drawn)
        box = box_round(body)
        got = boxed(io, box, panel_of(card))
        used.append(box)
        count, held = take_boarders(io, pic=got, room=need)
        if not count:
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            if held == "nothing that moves":
                # a building's lamps, not men: not boxed again
                st.not_men.append(tile_at(cx, cy, view))
            elif "no room for a tank" in held:
                st.tanks_only.append((*tile_at(cx, cy, view), now + TANKS_ONLY_TIME))
                st.tanks_skipped += 1
            continue
        for _ in range(2):              # (the owner: two quick right-clicks)
            io.click(p[0] + dx, p[1] + dy, button="right")
            io.sleep(0.05)
        st.load_memory.append({"tile": tile, "at": io.now(), "sent": count})
        if io.now() - st.home_at <= CAME_FULL_WITHIN:
            st.home_given.append(tile)  # (full soon: filled here, not come home so)
        seats_at(st, tile, min(DROP_SEATS - 1, aboard + count))    # (walking in)
        st.drop_boardings += 1
        st.load_orders += 1
        st.men_aboard = True
        given += count
        acted = True
    st.tanks_only = [t for t in st.tanks_only if now < t[2]]
    if acted or missed or now - st.load_said >= 10:
        st.load_said = now
        io.log(f"norway: field: {len(ships)} Dropships and {len(men)} men seen"
               + (f"; {given} men sent aboard" if given else "")
               + (f"; {off} Dropships full, sent to the full ones' place "
                  f"({st.sent_full} of {st.drop_count} loaded)" if off else "")
               + (f"; {missed} clicks missed a Dropship" if missed else "")
               + ("" if acted or missed else "; nothing to do"))
    # when the next look is worth taking: as soon as the first of those
    # just given their men has had time to take them in
    st.load_next = min((m["at"] + BOARD_TIME for m in st.load_memory),
                       default=None)
    if st.load_orders >= LOAD_STUCK:
        # men were sent in again and again and no Dropship filled: the
        # clicks are not landing on it. Another point of it from now on.
        st.load_orders = 0
        st.load_aim += 1
        io.shot("nobody-boards")
        io.log(f"norway: {LOAD_STUCK} loads in a row filled no Dropship "
               f"(picture 'nobody-boards'): the click is aimed at another "
               f"point of it")
    return acted


def call_men(io, st, watch, picture):
    """The men standing somewhere else in the north are sent to the field
    where the Dropships are (the owner's recording: between loads they
    jump to the camp and send its troops over). The minimap says where a
    body of ours stands still; the bot looks there, and boxes only the
    men it sees on the game screen; of each box only those who can board
    are sent (trial 68: fighters were sent too, and sat over the field in
    every box). A place where nothing could be sent is not looked at
    again for a while, and a building taken for men never. True if any
    were sent."""
    now = io.now()
    fresh = io.shot("watch", keep=False)
    places = men_places(watch, picture, st, fresh)
    st.called = {k: v for k, v in st.called.items() if now < v}
    far = [(x, y, n) for x, y, n in places or []
           if (abs(x - HOME_FIELD[0]) > CALL_NEAR or abs(y - HOME_FIELD[1]) > CALL_NEAR)
           and (int(x // 6), int(y // 6)) not in st.called]
    if not far:
        return False
    x, y, n = far[0]
    clear_modes(io)
    view = look(io, x, y)
    far_pic = io.shot("far", keep=False)
    if window_closed(io, far_pic, st):
        return False
    men = our_men(st, far_pic, view)
    sent, seen, held_all = 0, len(men), []
    for k, box in enumerate(boxes_for(men)[:CALL_BOXES]):
        if k and cut_here(io, st):
            break                       # (a cut point: between two boxes)
        count, held = take_boarders(io, alone=False, pic=boxed(io, box))
        held_all.append(held)
        if count:
            io.click(*live.mm_point(*HOME_FIELD), button="right")
            io.sleep(0.05)
            sent += count
        elif held == "nothing that moves":
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            st.not_men.append(tile_at(cx, cy, view))
    clear_modes(io)
    st.called[(int(x // 6), int(y // 6))] = io.now() + CALL_AGAIN[0 if sent else 1]
    if sent:
        io.log(f"norway: {sent} men seen at {x:.0f}, {y:.0f} sent to the field")
    else:
        io.log(f"norway: at {x:.0f}, {y:.0f}: {seen} of ours seen, none who can "
               f"board ({'; '.join(held_all) or 'no box drawn'}): left there")
    return bool(sent)


def seats_at(st, tile, seats):
    """What is known of the seats taken in the Dropship at a tile of the
    field (None: it flew to the full ones' place, counted with them)."""
    for t in [t for t in st.field_seats
              if abs(t[0] - tile[0]) <= SAME_SHIP and abs(t[1] - tile[1]) <= SAME_SHIP]:
        del st.field_seats[t]
    if seats is not None:
        st.field_seats[tile] = seats


def seats_believed(st):
    """The men believed aboard the Dropships on the key: a full load for
    each known full, and what was seen (and sent) aboard those at the
    field (the review: an empty Dropship that flies is no eight men)."""
    full = max(len(st.drop_full), st.sent_full)
    return full * DROP_SEATS + sum(st.field_seats.values())


def muster(io, st):
    """Every Dropship looked at in turn for room (the owner, trial 65:
    during downtime each is checked): those with fewer than eight aboard
    are loaded again. Said in the log."""
    full = room = 0
    for i in range(st.drop_count):
        if i == st.repair_ship:
            continue
        if i and cut_here(io, st):
            # (a cut point, between two Dropships: what was read is kept,
            # and the count of the full ones stays as it was believed)
            clear_modes(io)
            io.log(f"norway: the muster cut after {i} of {st.drop_count} Dropships")
            return full, room
        clear_modes(io)
        if not one_dropship(io, st, i):
            break
        aboard = live.cargo_seats(io.shot("ship", keep=False))
        if aboard >= DROP_SEATS:
            if i not in st.drop_full:
                io.click(*live.mm_point(*FULL_SPOT), button="right")
                io.sleep(0.05)
            st.drop_full.add(i)
            full += 1
        else:
            room += 1
            st.drop_full.discard(i)         # (to be loaded)
    clear_modes(io)
    st.drop_skip = set()                # (tried again from here)
    st.sent_full, st.load_memory = full, []     # what is known, not believed
    io.log(f"norway: Dropships: {full} full, {room} with room"
           f" ({len(st.drop_full)} not loaded further)")
    return full, room


def loaded_dropships(io, st):
    """How many Dropships have someone aboard."""
    full = 0
    for i in range(st.drop_count):
        clear_modes(io)
        if not one_dropship(io, st, i):
            break
        full += bool(someone_aboard(io))
    clear_modes(io)
    return full


def dropships_step(io, mapdata, st, t0):
    """One step of the Dropships, from the first tax on: every DROP_EVERY
    seconds those that are out are counted at their rally point and more
    are ordered, until DROPSHIPS are out (and again when some are lost);
    between those looks the men board the empty ones, one Dropship at a
    time. Each call does one short thing or nothing."""
    now = io.now()
    if st.drop_stage == "done":
        return
    if st.drop_stage == "wait":
        if "Starport" not in st.landed or game_seconds(io, st, t0) < TAX_AT:
            return
        if st.rebuild and rebuild_holds(st, game_seconds(io, st, t0)):
            return                      # (a rebuild has the money's first call)
        first = dropships_payable(io, st, DROP_BATCH)
        if not first:
            return                      # (no money or no supply for one yet:
                                        # said in the log; at the next pass)
        st.drop_key = spare_key(st)
        if st.drop_key is None or not order_dropships(io, st, first):
            st.drop_stage = "done"
            io.log("norway: no Dropships (no free key, or no Starport)")
            return
        st.drop_stage, st.drop_next = "making", now + DROP_EVERY + 4
        return
    if now >= st.drop_next and st.drop_stage == "making":
        st.drop_looks += 1
        before = st.drop_count
        n = gather_dropships(io, st)
        due = dropships_due(io, st, n, before)
        if n != before:
            io.log(f"norway: {n} Dropships out, on key {st.drop_key}")
            st.load_idle = 0
        if n and not st.army_called_home:
            # the army walks to the field in Finland where they are loaded
            st.army_called_home = True
            order_army(io, st, (HOME_FIELD[0] * T, HOME_FIELD[1] * T),
                       attack=False)
            io.log("norway: the army walks to the loading field in Finland "
                   f"({HOME_FIELD[0]:.0f}, {HOME_FIELD[1]:.0f})")
        st.drop_boardable = True            # (new ones may be out)
        if cut_here(io, st):
            st.drop_next = io.now()     # (a cut point: more are ordered at the next
            return                      # look, which counts them again first)
        if n + st.drop_queued >= DROPSHIPS or st.drop_looks >= DROP_LOOKS:
            st.drop_stage = "loading"
            io.log(f"norway: {n} Dropships"
                   + (f" and {st.drop_queued} more at most in the making"
                      if st.drop_queued else "") + ": no more are ordered")
        elif due and not (st.rebuild and rebuild_holds(st, game_seconds(io, st, t0))):
            due = dropships_payable(io, st, due)
            if due:
                order_dropships(io, st, due, quiet=True)
        st.drop_next = io.now() + DROP_EVERY
        st.drop_board_at = io.now() + 1
        return
    if st.drop_count and now - st.muster_at >= MUSTER_EVERY and \
            now >= st.drop_board_at and st.load_misses > st.misses_mustered:
        # every Dropship looked at in turn by its key, as a check: only
        # when clicks on them have been missing since the last time (it
        # takes half a second for each, and the loading itself reads each
        # one's card when it picks it)
        st.muster_at, st.misses_mustered = now, st.load_misses
        muster(io, st)
        st.drop_boardable = True
        st.drop_board_at = io.now() + 1
        return
    if st.mine_stage != "done" and not st.mine_round and \
            game_seconds(io, st, t0) < SPAWN_AT + MINES_FIRST:
        return                          # (the owner, trial 67: the mines at
                                        # Oslo come before the loading. Their
                                        # first orders, that is: the Vultures
                                        # then drive for half a minute, and
                                        # trial 68 loaded nobody meanwhile)
    if st.drop_count and now >= st.drop_board_at:
        if load_step(io, st, st.watch, st.picture):
            st.drop_board_at = io.now() + LOAD_PAUSE
            st.load_idle = 0
            return
        # nothing to do at the field just now: the men elsewhere are called
        if st.watch is not None and now - st.call_at >= CALL_EVERY:
            st.call_at = io.now()
            if call_men(io, st, st.watch, st.picture):
                st.load_idle = 0
        # the field is looked at again soon, then less and less often
        # while nothing changes there (not every two seconds for ever)
        st.load_idle += 1
        st.drop_board_at = io.now() + min(LOAD_IDLE_MOST, LOAD_IDLE * st.load_idle)
        if st.load_next is not None:    # men are walking into a Dropship:
            st.drop_board_at = min(st.drop_board_at, st.load_next + 0.05)
        return
    if now >= st.drop_next and st.drop_stage == "loading":
        # the last ones still come out of the Starport: onto the key too
        before = st.drop_count
        n = gather_dropships(io, st)
        dropships_due(io, st, n, before)
        st.drop_next = io.now() + DROP_EVERY
        if n != before:
            io.log(f"norway: {n} Dropships out, on key {st.drop_key}")
            st.drop_boardable, st.drop_quiet = True, 0
            return
        st.drop_quiet += 1
        if n + st.drop_queued < DROPSHIPS and st.drop_looks < DROP_LOOKS:
            st.drop_stage = "making"    # some were lost: more are ordered
            st.drop_full = set()        # (their places on the key moved)
        loaded = max(len(st.drop_full), st.sent_full)
        if st.drop_quiet >= 2 and not st.drop_said and loaded >= st.drop_count - 1:
            st.drop_said = True
            io.log(f"norway: {loaded} of {st.drop_count} Dropships are "
                   f"loaded; waiting for the word to go")
        st.drop_boardable = True        # (new men may have come)


STEP_UNTIL = job_rules.TURN    # seconds into a turn after which a job made of
                               # steps (the mines) begins no further step: the
                               # turn ends there, and the other jobs have theirs
                               # before the next step (a proposal: the plan's
                               # turn. A step takes up to 1.5 s, so a turn is
                               # 3 s at most. Trial 72: one turn of 19.8 s, the
                               # Vultures taken, the camp cleared; trial 73: no
                               # look at the screen for 12 s, and an ally's
                               # line in the chat never read)


def turn_spent(io, st, until):
    """At a break between two steps of a job's turn (between a box and the
    next, never inside one): True if the turn should end here and the
    next step be left to the job's next turn: a raised job is waiting
    (job_rules.cut), or the turn has lasted until `until` (None: the
    steps run on to the end, as when a step is called alone)."""
    return job_rules.cut(st) or (until is not None and io.now() >= until)


def take_vultures(io, st, until=None):
    """Vultures among the new troops by the camp, onto their key. Small
    boxes over the troops; in a box that holds a Vulture (told by its
    picture) a Ctrl+click on that picture keeps the Vultures of the box
    and drops everyone else, and they are added to the key. No more than
    five stay on it. (Trial 67: the Vulture was centred and Ctrl+clicked
    on the game screen; four aircraft hovering over the camp took the
    click, and no Vultures were found three times.) How many it holds.
    In steps (trial 72: 6.5 s in one turn): a small box each, and the
    count on the key, cut down to five, in a turn of its own. With
    `until`, no further step is begun once the turn is spent
    (turn_spent): None then, and the next call goes on from the next box
    (st.spawn_at, st.spawn_got; each box is a selection of its own, and
    what it holds is added to the key at once, so nothing is lost when
    another job selects something in between)."""
    clear_modes(io)
    w, h = SPAWN_BOX
    view = None
    while st.spawn_at < len(SPAWN_BOXES) and st.spawn_got < VULTURES:
        if view is None:
            view = look(io, *SPAWN_VIEW)
        dx, dy = SPAWN_BOXES[st.spawn_at]
        st.spawn_at += 1
        cx, cy = SPAWN_VIEW[0] + dx, SPAWN_VIEW[1] + dy
        a = on_view(cx - w / 2, cy - h / 2, view)
        z = on_view(cx + w / 2, cy + h / 2, view)
        if not (in_free_area(*a, margin=4) and in_free_area(*z, margin=4)):
            continue
        io.drag(a[0], a[1], z[0], z[1])
        io.sleep(0.15)
        pic = io.shot("vultures", keep=False)
        n = live.frames_shown(pic)
        idx = live.frames_like(pic, n, "vulture") if n >= 2 else []
        only = bool(idx)
        if idx and len(idx) < n:
            frame_click(io, idx[0], n, held="ctrl")     # the Vultures of the box
            pic = io.shot("vultures", keep=False)
            m = live.frames_shown(pic)
            only = not (m >= 2 and len(live.frames_like(pic, m, "vulture")) != m)
        if only:                        # (not only Vultures: left)
            io.combo("shift" if st.spawn_got else "ctrl", st.vulture_key)
            io.sleep(0.08)
            io.key(st.vulture_key)
            io.sleep(0.15)
            st.spawn_got = max(live.frames_shown(io.shot("vultures", keep=False)), 1)
        if turn_spent(io, st, until):
            return None                 # (the next box, or the count: the next turn)
    if view is not None and until is not None and st.spawn_got:
        return None                     # (the count on the key: a turn of its own)
    got, st.spawn_at, st.spawn_got = st.spawn_got, 0, 0
    if not got:
        return 0
    io.key(st.vulture_key)
    io.sleep(0.15)
    n = live.frames_shown(io.shot("vultures", keep=False))
    if n > VULTURES:
        while n > VULTURES:
            frame_click(io, n - 1, n, held="shift")
            n -= 1
        io.combo("ctrl", st.vulture_key)
        io.sleep(0.05)
    st.vulture_count = n if n >= 2 else 1
    return st.vulture_count


CAMP_HOME = HOME_FIELD         # where the camp's troops walk to: the field in
                               # Finland where the Dropships are loaded
CAMP_PASSES = 2                # looks at the camp (a box takes twelve at most)
CAMP_AGAIN = 1.2               # seconds between them
CAMP_BOX_MOST = 8              # boxes in one look at most
STOOD = 24                     # screen pixels: seen at the same place in both
                               # looks, a man has not set off
CAMP_CLEAR_WAIT = 4            # seconds the ring is given to open


def stood(p, points):
    """Whether a man seen at screen point p is at the place of one of
    `points` (within STOOD pixels: he has not set off)."""
    return any(abs(p[0] - q[0]) <= STOOD and abs(p[1] - q[1]) <= STOOD for q in points)


def clear_camp(io, st, until=None):
    """The men standing at the camp walk to the field in Finland, so that
    the Vultures in their midst can get out (the owner, trial 63). The
    bot looks at the camp and boxes only the men it sees there (trial
    68: nine blind boxes over the whole screen, twice, most of them over
    empty ground); of each box only those who can board are sent, so the
    Vultures, the fighters and the camp's turrets stay. A second look a
    moment later takes those still standing. How many were sent.
    In steps (trial 72: 13 s in one turn, twelve boxes in two looks): a
    box each. With `until`, no further box is begun once the turn is
    spent (turn_spent), and the wait before the second look is not slept
    through: None then, and the next call goes on (st.camp_work) with a
    look of its own, so that every box is drawn round men seen a moment
    before: those of this look's men who still stand where the pass
    first saw them and have not been boxed in it."""
    c = st.camp_work
    if c is None:
        c = st.camp_work = types.SimpleNamespace(
            passes=0, before=None, first=None, todo=None, boxed=[], boxes=0,
            sent=0, next=-1e9)
    if until is not None and io.now() < c.next:
        return None                     # (the second look: CAMP_AGAIN after the first)
    clear_modes(io)
    while True:
        view = look(io, *SPAWN_VIEW)
        camp = io.shot("camp", keep=False)
        if window_closed(io, camp, st):
            camp = io.shot("camp", keep=False)
        men = our_men(st, camp, view)
        if c.first is None:             # (the pass's first look)
            c.first = men
            todo = c.todo = men if c.before is None else \
                [p for p in men if stood(p, c.before)]
            if not todo:
                break
        else:                           # (the pass goes on, by a look of this turn)
            todo = [p for p in men if stood(p, c.todo) and not stood(p, c.boxed)]
        boxes = boxes_for(todo)[:max(0, CAMP_BOX_MOST - c.boxes)]
        for k, box in enumerate(boxes):
            count, held = take_boarders(io, pic=boxed(io, box))
            if count:
                io.click(*live.mm_point(*(st.camp_home or CAMP_HOME)), button="right")
                io.sleep(0.05)
                c.sent += count
            elif held == "nothing that moves":
                cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
                st.not_men.append(tile_at(cx, cy, view))
            c.boxes += 1
            c.boxed += [p for p in todo if box[0] <= p[0] <= box[2] and
                        box[1] <= p[1] <= box[3]]
            if k + 1 < len(boxes) and turn_spent(io, st, until):
                return None             # (the pass's other boxes: the next turn)
        c.passes += 1                   # (the pass is over: all it saw is boxed)
        if c.passes >= CAMP_PASSES:
            break
        c.before, c.first, c.todo, c.boxed, c.boxes = c.first, None, None, [], 0
        if until is not None:
            c.next = io.now() + CAMP_AGAIN
            return None
        io.sleep(CAMP_AGAIN)
    clear_modes(io)
    st.camp_work = None
    return c.sent


def one_vulture(io, st, i):
    """Vulture i of the key selected alone; how many the key holds (0:
    none, or not that many)."""
    io.key(st.vulture_key)
    io.sleep(0.2)
    if not live.move_shown(io.card()):
        return 0
    n = live.frames_shown(io.shot("vultures", keep=False))
    if n >= 2:
        if i >= n:
            return 0
        frame_click(io, i, n)
        return n
    return 1 if i == 0 else 0


def lay_mines(io, st, round_no, until=None):
    """Each Vulture lays one mine at a spot of its own by Oslo's beacon
    (I, then a click: it drives there and lays it). The beacon is found
    on the screen by its lights and the spots are taken from where it is
    seen (trial 66: it stood 70 pixels from where the map has it, and
    every click fell on the rocks: "Must target passable terrain"). A
    click the game refuses is tried again on the next spot (the owner).
    Whether a mine was laid is read off the Vulture itself (trial 74:
    most were not, and nothing looked): the number of mines on its panel
    before this order against the number before its last (mine_judged);
    a spot whose order laid none is not ordered on again. From the
    round after MINE_ROUNDS on, only a Vulture whose panel still shows
    mines is given an order. How many orders were taken.
    In steps (trials 72 and 73: 6.4 to 7.5 s a round in one turn): a
    Vulture each, selected alone by the key and given its mine, with no
    mine left on the cursor after it. With `until`, the next Vulture is
    not begun once the turn is spent (turn_spent): None then, and the
    next call goes on with the next Vulture of the round (st.mine_i,
    st.mine_given)."""
    clear_modes(io)
    while st.mine_i < st.vulture_count:
        i = st.mine_i
        if not one_vulture(io, st, i):
            break
        st.mine_i += 1
        # (the view after the key, and before I: a click on the minimap
        # with a mine on the cursor would lay it there)
        view = look(io, *OSLO_VIEW, wait=0.12)
        before = io.shot("oslo", keep=False)
        left = live.mines_left(before)
        mine_judged(io, st, i, left)
        mid = live.beacon_seen(before) or on_view(*OSLO_BEACON, view)
        erred = live.error_line(before)
        # (after the third round: its three are laid, or it is not read)
        for k in range(MINE_SPOT_TRIES if left is not None or round_no < MINE_ROUNDS
                       else 0):
            spot = mine_spot(st)
            if spot is None:
                break                   # (every spot holds a mine or was found bad)
            io.key("i")
            io.sleep(0.12)
            if not live.placing_shown(io.card()):
                clear_modes(io)         # no mine left, or not a Vulture
                break
            st.mine_tried.add(spot)
            x, y = mine_point(mid, spot)
            if not in_free_area(x, y, 5):
                clear_modes(io)
                st.mine_bad.add(spot)   # (off the view as it stands: the next)
                continue
            io.click(x, y)
            io.sleep(0.15)
            if live.placing_shown(io.card()):
                clear_modes(io)
                st.mine_bad.add(spot)
                continue                # refused: the mine is still on the cursor
            if not erred and live.error_line(io.shot("mine", keep=False)):
                erred = True            # refused with an error line: the next spot
                st.mine_refused += 1    # (a second refusal cannot be seen while
                st.mine_bad.add(spot)   # the line stands: the Vulture's number
                continue                # tells, at its next turn)
            st.mine_given += 1
            st.mines_ordered += 1
            st.mine_last[i] = (spot, left)
            break
        if st.mine_i < st.vulture_count and turn_spent(io, st, until):
            return None                 # (the round's other Vultures: the next turn)
    clear_modes(io)
    given, st.mine_i, st.mine_given = st.mine_given, 0, 0
    return given


def vultures_step(io, mapdata, st, t0):
    """One step of the mines at Oslo: once the reinforcements are out,
    five Vultures on a key, then three rounds of mines.
    No turn of it is long (trial 72: one of 19.8 s, the Vultures taken
    and the camp cleared in it; a round of mines took 6.4 to 7.5 s): the
    Vultures are taken a box at a time, the camp cleared a box at a
    time, the mines given a Vulture at a time, and once a turn has
    lasted STEP_UNTIL no further step is begun in it (take_vultures,
    clear_camp, lay_mines). The other jobs have their turns in between:
    the chat is heard, the reflexes act."""
    now = io.now()
    until = now + STEP_UNTIL
    if st.mine_stage == "wait":
        if game_seconds(io, st, t0) < SPAWN_AT or now < st.mine_next:
            return
        st.vulture_key = st.vulture_key or spare_key(st, (st.drop_key, st.spare_flight))
        if st.vulture_key is None:
            st.mine_stage = "done"
            io.log("norway: no free key for the Vultures")
            return
        st.spawn_tries += 1
        st.spawn_at = st.spawn_got = 0
        st.spawn_began, st.mine_stage = now, "vultures"
    if st.mine_stage == "vultures":
        n = take_vultures(io, st, until)
        if n is None:
            return                      # (more boxes, or the count: the next turn)
        if not n:
            io.shot("no-vultures")
            st.mine_stage = "wait"
            if st.spawn_tries >= SPAWN_TRIES:
                st.mine_stage = "done"
                io.log("norway: no Vultures found among the new troops "
                       "(picture 'no-vultures'): no mines")
            st.mine_next = st.spawn_began + SPAWN_RETRY
            return
        # the Vultures stand in a ring of marines and cannot get out
        # (the owner, trial 63): the troops round them walk off to Finland
        # first, where they are wanted anyway; then the mines
        st.mine_stage, st.camp_work = "camp", None
        if turn_spent(io, st, until):
            return
    if st.mine_stage == "camp":
        moved = clear_camp(io, st, until)
        if moved is None:
            return                      # (more boxes, or the second look: later)
        io.log(f"norway: {st.vulture_count} Vultures on key {st.vulture_key}; the "
               f"{moved} men seen round them sent to Finland so they can get out")
        st.mine_round, st.mine_stage = 0, "mines"
        st.mine_i = st.mine_given = 0
        st.mine_next = io.now() + CAMP_CLEAR_WAIT
    elif st.mine_stage == "mines" and now >= st.mine_next:
        given = lay_mines(io, st, st.mine_round, until)
        if given is None:
            return                      # (the round's other Vultures: the next turn)
        if st.mine_round == 0:
            st.mine_round = 1
            st.mine_next = io.now() + MINE_TRAVEL
            io.log(f"norway: the Vultures go to lay mines at Oslo")
            if not given:
                st.mine_stage = "done"
                io.log("norway: the Vultures took no mine order (no mines?)")
            return
        st.mine_round += 1
        st.mine_next = io.now() + MINE_EVERY
        # (after the third round, as long as a round still gave an order:
        # a Vulture whose number says its mine was not laid, again)
        if st.mine_round >= MINE_ROUNDS_MOST or not given:
            st.mine_stage = "done"
            io.log(f"norway: the mines at Oslo are ordered "
                   f"({st.mine_round} rounds; {st.mines_ordered} orders, "
                   f"{st.mines_laid} mines seen laid by the numbers on the "
                   f"Light Tanks' panels, {st.mines_failed} orders seen to lay "
                   f"none; {st.mine_refused} clicks refused and tried elsewhere)")


# ------------------------------------------------------- the massing cycle
# The owner's cycle for Norway: up to twelve Dropships loaded at the
# field in Finland; on the word they fly to the front and unload beside
# Russia's attack; back to Finland; marines made as the money allows (with
# enough kept to replace lost Dropships); the Dropships filled again; the
# SCVs repair them. The word is "@N drop <city>" from an ally, or Russia
# saying "gone east" or "gone balks" (the owner's answers). The chat is
# read by the same reader as Russia's bot uses (it needs the API key).
import re

DROP_ORDER = re.compile(r"@\s*n\s+drop\s+(.+)", re.I)
GONE = re.compile(r"\bgone\s+(east|balks)\b(?!\s+in\b)", re.I)
ALLY_COLOURS = ("brown", "teal", "purple")
BATTLE = "Russia's battle"     # where a drop made for Russia's word goes: no
                               # city (the owner, 12 December 2026, after trial
                               # 75: on "gone east" it "shouldn't drop on any
                               # specified city. It must drop where the main
                               # battle (action) is naturally occurring when
                               # Russia hits"). The word's place in st.go, and
                               # what the log, the board and the chat call it
SIDE = {"gone east": "Berlin 1000", "gone balks": "Romania 300"}   # the side of
                               # the map Russia's word says it hits on: where
                               # its army is looked for first while it marches
                               # (army_toward) and which of two battles of
                               # like size is meant (battle_for). Never a
                               # drop's goal, and never said
RUSSIA = [5]
GO_DELAY = 25                  # seconds after "gone east" before the Dropships
                               # may leave (Russia's men reach the front first).
                               # Counted from when the line was written, not from
                               # when the bot got round to it (the owner, 11
                               # December 2026: "Yes."). After them the
                               # Dropships leave with Russia's army and hold
                               # over it until it meets his (fly_with; the
                               # owner, the same day); in trial 74 the armies
                               # met 53 s after the word was heard
GO_STALE = 150                 # seconds after which a word not acted on lapses
FRONT_MEN = 10                 # of Russia's army's minimap pixels that stand by
                               # his, nearest the city: its foremost men (a unit
                               # is drawn about three pixels across: ten are more
                               # than one unit)
FRONT_REACH = 60               # tiles from the city within which they count
FRONT_MEET = 8                 # tiles between a pixel of Russia's army and one of
                               # his for the two to be meeting: what a man sees
                               # (DROP_SIGHT), a little over what he shoots; a
                               # pixel is 0.9 tiles. On trial 74's minimap 6
                               # tiles found its small party of 12:40 only now
                               # and then, 10 found it all the time, and the
                               # big attack of 11:08 alike with any of them (a
                               # proposal, 11 December 2026)
FRONT_AHEAD = 10               # tiles on from Russia's foremost men, toward the
                               # middle of the enemy's body before them, that
                               # the drop comes down (the owner, 12 December
                               # 2026: "always drop ahead of Russia's forces
                               # (into the enemy)"; it was 2, and no farther
                               # than halfway to the nearest of his). How far
                               # is a proposal, from trial 75's first drop:
                               # aimed last some 6 s before the Dropships were
                               # over the point, the men stepped out over the
                               # 12 s after, and Russia's foremost men went 8
                               # tiles on in the first 9 s of that and 16 in 20
                               # s. Ten tiles on from them at that aim (122,
                               # 91) lay among the first of his men, was 2
                               # tiles ahead of Russia's foremost when the
                               # first of ours stepped out, and they came level
                               # 8 s later
FRONT_RETRY = 3                # seconds between looks for Russia's army while a
                               # word of Russia's waits at home for it
DROP_SPEED = 4.0               # tiles a second a Dropship flies
UNLOAD_TIME = 14               # seconds to put eight men down
TRAIN_EVERY = 20               # seconds between rounds of marines
TRAIN_BATCH = 5                # a Barracks' queue
MARINE_COST = 50
DROPSHIP_COST = 300            # (trial 62: about 300 minerals each)
DROP_REPAIR_EVERY = 3          # seconds between two steps of the Dropships' repairs


def hear(io, mapdata, st, picture):
    """Listen to the chat: a word to go sets st.go = (city, when, why).
    While a game is played the chat is looked at by the reader's own
    watcher (bot/team.ChatWatch), not from here: this pass's picture is
    offered only when no watcher runs (a simulated game), and what the
    reader has read is collected either way."""
    ears = st.ears
    now = io.now()
    if ears is None or picture is None or now - st.heard_at < trial.HEAR_EVERY:
        return
    st.heard_at = now
    if ears.dead():
        io.log(f"the chat reader is out: {ears.summary()}")
        st.ears = None
        return
    clock = st.clock.time() if st.clock is not None else now
    ears.listen(picture, clock)
    heard(io, mapdata, st)


def heard(io, mapdata, st):
    """Take in what the chat reader has read since the last time: every
    line into the log, and a word to go from an ally into st.go. It
    takes no picture and gives no order, so it may be called wherever
    the bot has a moment (trial 73: the word was acted on only once the
    loop came round to the chat's own job)."""
    ears = st.ears
    if ears is None:
        return
    now = io.now()
    clock = st.clock.time() if st.clock is not None else now
    for when, colour, text in ears.lines(clock):
        io.log(f"chat [{team_rules.colour_said(colour)}] {text}")
        said = text.split(":", 1)[-1].strip() if ":" in text else text
        name = text.split(":", 1)[0].strip().lower() if ":" in text else ""
        # Whose line it is: the colour of its name, read off the screen's
        # pixels where they leave no doubt (trial 73: the reader called
        # the brown name orange and the order was dropped), else the
        # reader's word for it. (Trial 69: the reader gave the same
        # ally's name as brown in one line and red in the next, and the
        # lines read as red were not obeyed. A name read is surer than
        # its colour: one seen in an ally's colour once is that ally
        # from then on.)
        if colour in ALLY_COLOURS and name:
            st.ally_names.add(name)
        if colour not in ALLY_COLOURS and name not in st.ally_names:
            continue
        word = heard_go(mapdata, said)
        if word:
            # the word counts from the look that showed its line, not
            # from the moment the bot got round to it: the chat is read
            # by its own watcher while the bot is busy, and the wait
            # after "gone east" and a word's lapsing are both counted
            # from when it was written
            age = max(0.0, clock - when)
            if age > GO_STALE:
                io.log(f"norway: heard '{said[:40]}', written {age:.0f} s "
                       f"ago: too old to obey")
                continue
            st.go = (word[0], now - age, word[1])
            io.log(f"norway: heard '{said[:40]}': the Dropships go to "
                   f"{word[0]}"
                   + (f" (written {age:.0f} s ago)" if age >= 2 else ""))
            owe_answer(st, ("go", word[0], word[1]), name, said, clock)
        elif air_word(io, mapdata, st, said, name, clock):
            pass                        # (a word for the fighters: bot/norway_air.py)
        elif STATUS_ASKED.search(said):
            owe_answer(st, ("status",), name, said, clock)
        elif DROP_ORDER.search(said):
            owe_answer(st, ("where",), name, said, clock)
    ears.orders(clock)                  # (Russia's "@R" orders are not ours)
    note = ears.trouble()
    if note:
        io.log(note)


# Norway's word in the chat (the owner, after trial 74): an ally's "gone
# east", "gone balks" or "@N drop <city>" is confirmed in one line that
# says what Norway will do, and "@N status" is answered with the full
# Dropships and the plan. A line is owed when the word is taken in and
# typed by the job "tell the allies" at its own turn, like every other
# line of Norway's: never inside another job's boxes and orders.
STATUS_ASKED = re.compile(r"@\s*n\s+status\b", re.I)
SAME_LINE = 30                 # seconds within which the same words from the same
                               # name are the same line read again, not a new one
                               # (the reader's own window is bot/team.REPEAT_WINDOW)
ANSWER_GAP = 3                 # seconds after a chat line of ours before an answer
                               # is typed (other lines wait trial.CHAT_EVERY)
CHAT_LONGEST = 60              # letters a chat line of ours may have (trial.say)


def air_word(io, mapdata, st, said, name, clock):
    """Whether a chat line was a word for Norway's fighters ("@N bring
    air", "@N air <city>", "@N air back"), taken in if so."""
    from bot import norway_air
    return norway_air.heard_word(io, mapdata, st, said, name, clock)


def owe_answer(st, what, name, said, clock):
    """An ally's word is owed one line in answer: once for the same words
    from the same name, and only the latest of its kind is kept."""
    key = (name, " ".join(said.lower().split()))
    if clock - st.answered.get(key, -1e9) < SAME_LINE:
        return False
    st.answered[key] = clock
    st.answers = [a for a in st.answers if a[0] != what[0]] + [what]
    return True


def fleet_full(st):
    """(Dropships known to be full, Dropships on their key)."""
    n = st.drop_count or 0
    return min(max(len(st.drop_full), st.sent_full), n), n


CYCLE_SAID = {"with": "holding over Russia's army"}    # the cycle's states the
                               # board says in more words than their names


def plan_words(st):
    """What Norway is doing now, in a few words, for "@N status"."""
    from bot import places
    full, n = fleet_full(st)
    city = places.plain(st.last_go[0]) if st.last_go else "the drop"
    if st.home_attack is not None:
        return "defending " + places.plain(str(st.home_attack[0]))
    if st.cycle == "out":
        return "flying to " + city
    if st.cycle == "hold":
        return "waiting by " + city
    if st.cycle == "with":
        return "holding over Russia's army"
    if st.cycle == "back":
        return "flying home"
    if not st.finland_clear:
        job = getattr(getattr(st, "jobs", None), "by_name", {}).get("Finland")
        again = st.finland_again_at is not None or \
            (job is not None and job.state == job_rules.FAILED)
        return "retaking Finland" if again else "taking Finland"
    if st.go is not None:
        return "going to " + places.plain(st.go[0])
    if not n:
        return "making Dropships"
    return "waiting for the word" if full >= n else "loading"


def fit(*forms):
    """The first of these lines that a chat line can hold, else the last
    cut short."""
    for line in forms:
        if len(line) <= CHAT_LONGEST:
            return line
    return forms[-1][:CHAT_LONGEST]


def answer_line(st, what):
    """The line owed to an ally's word, made when it is typed, so that
    it says how things stand then."""
    from bot import places
    full, n = fleet_full(st)
    if what[0] == "status":
        plan = plan_words(st)
        return fit(f"Norway: {full} of {n} Dropships full. Plan: {plan}.",
                   f"Norway: {full}/{n} Dropships full. Plan: {plan}.",
                   f"Norway: {full}/{n} full. {plan}.")
    if what[0] == "where":
        return "Norway: drop where? I do not know that city."
    if what[0] == "air":
        from bot import norway_air
        return norway_air.answer(st, what)
    city, why = places.plain(what[1]), what[2]
    if what[1] == BATTLE:
        # (Russia's word names no city, and neither does its answer)
        if st.cycle != "home":
            return fit(f"Norway: {why} heard. The Dropships are away now.",
                       f"Norway: {why} heard. Dropships away.")
        if not n:
            return fit(f"Norway: {why} heard. No Dropships yet.")
        if not full and not st.men_aboard:
            return fit(f"Norway: {why} heard. 0 of {n} Dropships full, loading.",
                       f"Norway: {why} heard. 0/{n} full, loading.")
        return fit(f"Norway: flying to Russia's battle, {full}/{n} full.")
    if st.cycle != "home":
        return fit(f"Norway: {city} heard. The Dropships are away now.",
                   f"Norway: {city} heard. Dropships away.")
    if not n:
        return fit(f"Norway: {city} heard. No Dropships yet.")
    if not full and not st.men_aboard:
        return fit(f"Norway: {city} heard. 0 of {n} Dropships full, loading.",
                   f"Norway: {city} heard. 0/{n} full, loading.")
    if why not in AT_ONCE:
        # (Russia's word: they leave with its army, GO_DELAY after the
        # word, hold over it, and unload when it meets his: fly_with)
        return fit(f"Norway: flying with Russia's army to {city}, {full}/{n} full.",
                   f"Norway: with Russia's army to {city}, {full}/{n} full.",
                   f"Norway: Dropships to {city}, {full}/{n} full.")
    return fit(f"Norway: Dropships to {city} now, {full} of {n} full.",
               f"Norway: Dropships to {city} now, {full}/{n} full.",
               f"Norway: Dropships to {city}, {full}/{n} full.")


def side_point(mapdata, go):
    """side_name's tile point, or None."""
    name = side_name(go)
    if not name:
        return None
    c = trial.place(mapdata, name)
    return c["x"] / T, c["y"] / T


def side_name(go):
    """The place a word's drop is looked for round: an order's city; for
    Russia's word (BATTLE) the side of the map it names (SIDE), a hint
    only. None if neither."""
    if not go:
        return None
    return SIDE.get(go[2]) if go[0] == BATTLE else go[0]


def cut_here(io, st):
    """At a cut point inside a turn of the Dropships' work at home
    (bot/jobs.cut: between a box and the next, never inside one). What
    the chat reader has read is taken in first, so that a word to go is
    known within about a second of being read and not when the turn is
    over. True if the turn should end here: a raised job is waiting, or
    a word heard just now can be obeyed now (it comes before any other
    work on the Dropships, as it does at a turn's start: `_at_home_due`).
    A step called alone, with no chooser, is never cut and hears nothing
    here."""
    runner = getattr(st, "jobs", None)
    if runner is None:
        return False
    word, ctx = st.go, getattr(runner, "ctx", None)
    if ctx is not None:
        heard(io, ctx.mapdata, st)
    if job_rules.cut(st):
        return True
    if st.go is not None and st.go is not word and go_ready(io, st):
        io.log(f"norway: the word for {st.go[0]} came during the work at "
               f"home: the work stops here")
        return True
    return False


def heard_go(mapdata, said):
    """(city, why) if a chat line is a word to go, else None. Russia's
    "gone east" and "gone balks" name no city: BATTLE."""
    m = DROP_ORDER.search(said)
    if m:
        from bot import places
        name = places.resolve(mapdata, m.group(1).strip(" .!"))
        return (name, "order") if name else None
    m = GONE.search(said)
    if m:
        return BATTLE, "gone " + m.group(1).lower()
    return None


_LAND = None


def on_land(x, y, reach=2, need=0.6):
    """True if a tile point is on land, with land round it (the map's
    land picture, data/land.png). Men cannot be put down on the sea."""
    global _LAND
    if _LAND is None:
        _LAND = trial._land()
    c, r = (int(v) for v in live.to_drawn(x * T, y * T))
    h, w = _LAND.shape
    if not (0 <= r < h and 0 <= c < w):
        return False
    part = _LAND[max(0, r - reach):r + reach + 1, max(0, c - reach):c + reach + 1]
    return float(part.mean()) >= need


def to_land(point, toward):
    """A tile point moved toward another, a tile at a time, until it is
    on land. (the point, tiles moved)"""
    x, y = point
    d = ((toward[0] - x) ** 2 + (toward[1] - y) ** 2) ** 0.5
    for k in range(int(d) + 2):
        f = min(1.0, k / max(d, 1e-6))
        px, py = x + (toward[0] - x) * f, y + (toward[1] - y) * f
        if on_land(px, py):
            return (px, py), k
    return tuple(toward), int(d) + 1


ARMY_LOOK_EVERY = 5.0          # seconds between the looks kept of Russia's brown
ARMY_STILL = 45.0              # seconds of looks kept: a pixel brown in most of
                               # them is something of Russia's that stands
ARMY_STILL_LOOKS = 6           # looks needed before anything is called standing
ARMY_STILL_SHARE = 0.8         # of the looks kept (not all: the view's rectangle
                               # hides a pixel now and then). On trial 74's
                               # minimap the big attack lost 1 to 10 of its 150
                               # to 230 pixels by his to this, and the small
                               # party that stood five tiles from Berlin's edge
                               # for 40 s was all of it standing (proposals,
                               # 11 December 2026)


def russia_noted(st, watch, picture, now):
    """One look at Russia's brown on the minimap kept, every
    ARMY_LOOK_EVERY seconds, for telling what of it stands (russia_still).
    A picture that shows none of it (black, or the minimap covered) is
    not kept."""
    if watch is None or picture is None or \
            (st.russia_seen and now - st.russia_seen[-1][0] < ARMY_LOOK_EVERY):
        return
    try:
        raw = frozenset(watch.russia(picture) if hasattr(watch, "russia")
                        else watch.others(picture, RUSSIA))
    except Exception:
        return
    if raw:
        st.russia_seen.append((now, raw))
    while st.russia_seen and now - st.russia_seen[0][0] > ARMY_STILL:
        st.russia_seen.pop(0)


def russia_still(st, now):
    """The minimap pixels where something of Russia's has stood through
    the looks kept (brown in ARMY_STILL_SHARE of those of the last
    ARMY_STILL seconds): buildings it has put up since the start, and men
    who guard a place (at the start of a game its men by its border
    bunkers stand within sight of his: no attack). Its army on the march
    or in a fight does not keep a pixel that long. Empty until
    ARMY_STILL_LOOKS looks are held."""
    looks = [px for t, px in st.russia_seen if now - t <= ARMY_STILL]
    if len(looks) < ARMY_STILL_LOOKS:
        return frozenset()
    import collections
    count = collections.Counter(p for px in looks for p in px)
    return frozenset(p for p, n in count.items() if n >= ARMY_STILL_SHARE * len(looks))


def russia_army(watch, picture, mapdata, still=()):
    """Russia's army on the minimap, as tile points: its own brown (read
    strictly: the land's grey-brown fits a loose read, trial 69), less
    the buildings the map gives it (bunkers, depots, turrets: brown on
    the minimap as its men are; trial 74's drop for "gone east" went to
    the ten such pixels nearest Berlin, a bunker of Russia's 40 tiles
    from the fight), only where it stands in a block (a unit is drawn
    about three pixels across; a pixel alone or a line a pixel thin is
    the edge of another colour's patch in a blurred picture), and only
    on land (trial 70: its planes over the Baltic). `still`: the pixels
    where something of Russia's has stood through the last looks
    (russia_still): what it has built since the start and men who guard
    a place are no army either."""
    if watch is None or picture is None:
        return []
    raw = set(watch.russia(picture) if hasattr(watch, "russia")
              else watch.others(picture, RUSSIA))
    own = trial.slot_building_pixels(mapdata, RUSSIA)
    out = []
    for c, r in raw:
        if (c, r) in own or (c, r) in still:
            continue
        if not any(all((c + a + i, r + b + j) in raw for i in (0, 1) for j in (0, 1))
                   for a in (-1, 0) for b in (-1, 0)):
            continue
        x, y = live.from_drawn(c, r)
        if on_land(x / T, y / T, reach=1, need=0.5):
            out.append((x / T, y / T))
    return out


def his_on_minimap(watch, picture, mapdata):
    """Everything of his the minimap shows, units and buildings (Russia's
    army attacks both), the beacons left out: tile points."""
    if watch is None or picture is None or not hasattr(watch, "others"):
        return []
    px = set(watch.others(picture, trial.HOSTILE)) - trial.beacon_pixels(mapdata)
    return [(x / T, y / T) for x, y in (live.from_drawn(c, r) for c, r in px)]


BATTLE_LINK = 6.0              # tiles between two of Russia's pixels that stand
                               # by his for them to be one battle (trial 75: its
                               # hit east came on in two prongs, by Konigsberg
                               # and by Warsaw, 8 to 14 tiles apart and joined
                               # by men between; its fight at Romania was 35
                               # tiles from both)
BATTLE_CLOSE = 2 / 3           # a second battle this share of the biggest, or
                               # more, is of like size: then the one on the
                               # side Russia's word names
BODY_REACH = 25                # tiles round a battle within which his colour is
                               # the enemy's body there (trial 75: his men stood
                               # 2 to 27 tiles deep before Russia's at Warsaw)


def battles(watch, picture, mapdata, still=()):
    """Where Russia's army is meeting his, anywhere on the minimap: a list
    of (how many of its army's pixels stand by his there, Russia's
    foremost men there, the middle of the enemy's body before them, how
    many tiles deep that body is on from them), tile points, the biggest
    first. Its army's pixels (russia_army; `still`, what stands, left
    out) within FRONT_MEET tiles of his colour are the meetings; those
    within BATTLE_LINK of each other are one battle; fewer than
    FRONT_MEN are none. Russia's foremost men are the FRONT_MEN of the
    battle's pixels nearest the enemy there (the middle of his colour
    within BODY_REACH of the battle's middle; by the median: a stray
    pixel does not move it). The enemy's body before them is his colour
    within BODY_REACH of those foremost men; the line from them to its
    middle is the way Russia's attack goes, and the body's depth is how
    far along that line his colour reaches (within FRONT_MEET tiles to
    either side of it). No city's place comes into it (the owner, 12
    December 2026). The minimap notices where the fight is; it counts
    no men (the owner, 4 December 2026)."""
    import numpy as np
    army = russia_army(watch, picture, mapdata, still)
    his = his_on_minimap(watch, picture, mapdata)
    if len(army) < FRONT_MEN or not his:
        return []
    a, h = np.array(army, dtype=float), np.array(his, dtype=float)
    near = np.concatenate([((a[i:i + 256, None, :] - h[None, :, :]) ** 2).sum(axis=2).min(axis=1)
                           for i in range(0, len(a), 256)])
    g = a[near <= FRONT_MEET ** 2]
    g = g[np.lexsort((g[:, 1], g[:, 0]))][::max(1, len(g) // 800)]     # (the order of a set
    if len(g) < FRONT_MEN:                                              # must not decide)
        return []
    linked = ((g[:, None, :] - g[None, :, :]) ** 2).sum(axis=2) <= BATTLE_LINK ** 2
    group = -np.ones(len(g), dtype=int)
    for i in range(len(g)):
        if group[i] >= 0:
            continue
        group[i], todo = i, [i]
        while todo:
            new = np.nonzero(linked[todo.pop()] & (group < 0))[0]
            group[new] = i
            todo.extend(new.tolist())
    out = []
    for i in sorted(set(group.tolist())):
        p = g[group == i]
        if len(p) < FRONT_MEN:
            continue
        def his_by(q):
            d = ((h - q) ** 2).sum(axis=1)
            return h[d <= BODY_REACH ** 2] if (d <= BODY_REACH ** 2).any() else h[[d.argmin()]]
        enemy = np.median(his_by(np.median(p, axis=0)), axis=0)
        order = sorted(range(len(p)), key=lambda j: (((p[j] - enemy) ** 2).sum(),
                                                     p[j, 0], p[j, 1]))[:FRONT_MEN]
        front = np.median(p[order], axis=0)
        there = his_by(front)
        body = np.median(there, axis=0)
        gap = float((((body - front) ** 2).sum()) ** 0.5)
        if gap > 0:
            u = (body - front) / gap
            on, off = (there - front) @ u, np.abs((there - front) @ np.array([-u[1], u[0]]))
            deep = float(on[off <= FRONT_MEET].max()) if (off <= FRONT_MEET).any() else gap
        else:
            deep = 0.0
        out.append((int(len(p)), (float(front[0]), float(front[1])),
                    (float(body[0]), float(body[1])), max(deep, 0.0)))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def battle_for(watch, picture, mapdata, city, still=(), side=None):
    """The battle a drop is for, as battles gives it, or None. For
    Russia's word (`city` BATTLE): the biggest, wherever it is; if
    another is of like size (BATTLE_CLOSE), the one of them nearest
    `side`, the tile point of the side of the map its word names. For an
    order that names a city: the biggest within FRONT_REACH of that
    city."""
    found = battles(watch, picture, mapdata, still)
    if city != BATTLE:
        c = trial.place(mapdata, city)
        cx, cy = c["x"] / T, c["y"] / T
        found = [f for f in found
                 if (f[1][0] - cx) ** 2 + (f[1][1] - cy) ** 2 <= FRONT_REACH ** 2]
    elif side is not None and found:
        like = [f for f in found if f[0] >= BATTLE_CLOSE * found[0][0]]
        found = sorted(like, key=lambda f: ((f[1][0] - side[0]) ** 2 +
                                            (f[1][1] - side[1]) ** 2, f[1]))
    return found[0] if found else None


def front_at(watch, picture, mapdata, city, still=(), side=None):
    """Where Russia's army is attacking, for a drop for `city` (BATTLE:
    no city): (Russia's foremost men there, the middle of the enemy's
    body there, how many of its army's pixels stand by his), tile
    points; (None, None, 0) if its army is not seen meeting his
    (battle_for)."""
    found = battle_for(watch, picture, mapdata, city, still, side)
    return (found[1], found[2], found[0]) if found else (None, None, 0)


def ahead_of_front(front, body, deep):
    """The tile point FRONT_AHEAD tiles on from Russia's foremost men
    toward the middle of the enemy's body before them, and no farther
    than that body is deep (a small party of his is landed on, not
    behind); on land."""
    gap = ((body[0] - front[0]) ** 2 + (body[1] - front[1]) ** 2) ** 0.5
    k = min(FRONT_AHEAD, deep) / gap if gap > 0 else 0.0
    return to_land((front[0] + (body[0] - front[0]) * k,
                    front[1] + (body[1] - front[1]) * k), front)[0]


WITH_REACH = 110               # tiles from the city within which Russia's army
                               # counts for flying with it (Moscow, where its hit
                               # for Berlin gathers, is 80 to 95 tiles from
                               # Berlin: trial 74's mass at the word)
WITH_ARMY = 100                # of its army's minimap pixels, what stands left
                               # out, at the least for an army to fly with. On
                               # trial 74's minimap its hit on the march was 176
                               # pixels 41 s after the word and 380 to 950 from
                               # then on; in the half minute before, 47 to 76
                               # pixels of brown moved about by Finland, no hit.
                               # A hit smaller than this is not flown with: the
                               # word waits at home until it is seen meeting
                               # his, and the Dropships fly to its front then
WITH_SHARE = 0.25              # of those pixels, the nearest the city: the part
                               # of the army the Dropships hold over (its head,
                               # not its foremost man: a few units out in front
                               # do not draw them on alone)
WITH_MOVED = 6.0               # tiles that part must have moved for the
                               # Dropships to be moved after it (a march covers
                               # six tiles in three to five seconds: one click
                               # at each look while it marches, none while it
                               # stands)
WITH_LOOK_EVERY = 3.0          # seconds between looks for its army and its
                               # front while they hold over it (the turn's own
                               # picture of the minimap: no input)
                               # (all five are proposals, 11 December 2026)


def army_toward(watch, picture, mapdata, city, still=()):
    """Where the Dropships hold over Russia's army on its way to `city`
    (tile point), and how many of its army's pixels are seen within
    WITH_REACH of the city; (None, 0) if fewer than WITH_ARMY are. The
    point is the middle (by the median) of the WITH_SHARE of them nearest
    the city: over its head, not ahead of its foremost men. What stands
    (`still`, russia_still) is no army: its guards and what it has built,
    and an army that has not set off yet."""
    import statistics
    c = trial.place(mapdata, city)
    cx, cy = c["x"] / T, c["y"] / T
    army = sorted(((x - cx) ** 2 + (y - cy) ** 2, x, y)
                  for x, y in russia_army(watch, picture, mapdata, still))
    army = [a for a in army if a[0] <= WITH_REACH ** 2]
    if len(army) < WITH_ARMY:
        return None, 0
    head = army[:max(FRONT_MEN, int(len(army) * WITH_SHARE))]
    return (statistics.median(a[1] for a in head),
            statistics.median(a[2] for a in head)), len(army)


def battle_point(watch, picture, mapdata, city, still=(), side=None):
    """Where the Dropships unload at Russia's battle (tile point), how
    many of its army's pixels stand by his there, the middle of the
    enemy's body there, and Russia's foremost men; (None, 0, None, None)
    if its army is not seen meeting his. The owner, 12 December 2026, after trial 75: "When Russia hits,
    Norway should always drop ahead of Russia's forces (into the
    enemy)". So: ahead_of_front. Always on land (trial 70: a point in
    the sea north of Konigsberg): a point that falls in the sea is
    taken back toward Russia's men."""
    found = battle_for(watch, picture, mapdata, city, still, side)
    if not found:
        return None, 0, None, None
    return ahead_of_front(found[1], found[2], found[3]), found[0], found[2], found[1]


def drop_point(watch, picture, mapdata, city, still=(), side=None):
    """Where the Dropships unload for an attack on `city` (tile point),
    and how many of Russia's army's pixels stand by his there (0: its
    army is not seen meeting his, and the point is the city itself; for
    Russia's word, BATTLE, there is no city: None). battle_point."""
    point, seen, _, _ = battle_point(watch, picture, mapdata, city, still, side)
    if seen:
        return point, seen
    if city == BATTLE:
        return None, 0
    c = trial.place(mapdata, city)
    return (c["x"] / T, c["y"] / T), 0


DROP_GROUND = 20               # his ground units in the drop zone: too many (the
                               # owner's rule says "above all Firebats", but the
                               # eyes do not tell his Firebats from his men yet:
                               # all count alike)
DROP_SHIFT = 6                 # tiles the drop is moved back, away from the city
CITY_OWN = 0.5                 # tiles from the city's place within which a drop
                               # point is the city's own place: nothing there is
                               # away from the city, so "back" is back the way the
                               # Dropships came (a proposal, 5 December 2026). In
                               # play the point is exact: a drop on the city is
                               # the city's place itself, and one taken ashore
                               # all the way to the city ends there too; the half
                               # tile only keeps a point that near from being
                               # thrown DROP_SHIFT tiles off by a direction that
                               # means nothing. (The log gives points rounded to
                               # the tile: the bench undoes that itself,
                               # replay_tools/bench.py probe_drop)
# The camera at the drop zone (step 7b.3 of docs/adaptive-plan.md): the
# owner, 4 December 2026, "don't count men from mini map dots". The men at
# the drop zone, his and our allies', are counted only where the camera
# sees them; the minimap still says where to look (Russia's front, the
# drop point) and where the Dropships keep off his units while they wait.
DROP_LOOK_EVERY = 1.5          # seconds between looks at the drop zone while the
                               # Dropships fly out or wait (the owner, 4 December
                               # 2026: "1.5s should be ok")
DROP_LOOK_TRIES = 3            # pictures taken for one look at most, until one
                               # shows the view clicked for
VIEW_SLACK = 1.0               # tiles the minimap's view box may be off that view


def zone_look(io, st, mapdata, point, label="drop-look", keep=False, area=None,
              wait=0.25, tries=DROP_LOOK_TRIES, centre=None):
    """The camera at the drop zone: the view moved so that the tile point
    comes to the free middle of the screen, a picture taken once it shows
    that view (as the minimap's view box says: the game moves the view a
    little late, and the flight's count may have jumped it to the
    Dropships; never a picture of somewhere else), and what it shows read
    (read_zone; `area`, a box of tiles, read instead of the circle round
    the point), with the time of the picture. None if no picture showed
    the view. `wait`: before the first picture; `tries`: pictures at most,
    0.1 s apart; `centre`: the middle of the circle read, if not the point
    looked at."""
    clear_modes(io)
    view = look(io, point[0], point[1], wait=wait)
    for _ in range(tries):
        pic = io.shot(label, keep=keep)
        at = io.now()
        shown = live.view_shown(pic) if pic is not None else None
        if shown is not None and abs(shown[0] - view[0]) <= VIEW_SLACK and \
                abs(shown[1] - view[1]) <= VIEW_SLACK:
            zone = read_zone(pic, view, point, mapdata, area, centre)
            zone.at = at
            zone.pic, zone.view = pic, view     # (for one who looks for more in
            return zone                         # it: our own men at Oslo)
        io.sleep(0.1)
    return None


def read_zone(pic, view, point, mapdata, area=None, centre=None):
    """What a picture of the drop zone shows within DROP_ZONE_REACH of the
    drop point (a tile point; `view` the picture's top-left tile), or
    inside `area` (a box of tiles: left, top, right, bottom) if one is
    given (Oslo's, whose corners lie 8 to 12 tiles from its middle): his
    men, machines, Battlecruisers and fighters, as the eyes read them
    (eyes/foes.py: Germany's), and our allies' men, Russia's brown and
    the UK's teal (live.allies_seen); no men, tanks or fighters in the
    circles round the buildings the map places (trial 70: Germany's
    buildings at Berlin read as 3 to 5 of his men), and no Battlecruisers
    in those round the map's wrecks only (his ships fly over his cities:
    on a picture of Russia's trial 47, three over Berlin were inside a
    building's circle). `centre`: the circle's middle, if not the point
    looked at (a look beside the drop point counts what is in the drop
    zone). One picture shows about 5 tiles up and down of the point
    looked at (4.4 to 5.6, as the view falls) and 12 or more across, so
    north and south of that the circle is not seen."""
    centre = tuple(centre) if centre is not None else tuple(point)
    sx, sy = live.tile_xy(centre[0], centre[1], view)
    reach = DROP_ZONE_REACH * live.TILE_PX
    skip = trial.buildings_on_view(mapdata, view)

    def near(x, y):
        if area is not None:
            l, t = live.tile_xy(area[0], area[1], view)
            r, b = live.tile_xy(area[2], area[3], view)
            return l <= x <= r and t <= y <= b
        return (x - sx) ** 2 + (y - sy) ** 2 <= reach ** 2

    def free(x, y):
        return near(x, y) and not any((x - cx) ** 2 + (y - cy) ** 2 <= r * r
                                      for cx, cy, r in skip)
    seen = foes.read(pic, skip, ship_skip=trial.wrecks_on_view(mapdata, view))
    allies = live.allies_seen(pic)
    ships = sorted(((x, y) for x, y, k in seen.bodies if near(x, y) for _ in range(k)),
                   key=lambda p: (p[0] - sx) ** 2 + (p[1] - sy) ** 2)
    return types.SimpleNamespace(
        at=None, view=view, point=tuple(point),
        men=sum(k for x, y, k in seen.soldiers if near(x, y)),
        tanks=sum(m[2] for m in seen.machines if near(m[0], m[1])),
        ships=ships,
        fighters=sum(k for x, y, k in seen.flyers if near(x, y)),
        brown=sum(1 for x, y in allies.get("brown", ()) if free(x, y)),
        teal=sum(1 for x, y in allies.get("teal", ()) if free(x, y)),
        unread=unread_near(pic, centre, mapdata))


# The enemies whose men the eyes do not read on the screen (eyes/foes.py
# reads Germany's red pads; Italy's blue was tried and dropped, Spain's
# yellow and the computer's white never tried): near a drop point they
# are only noticed on the minimap, for the log. Men are not counted from
# the minimap (the owner, 4 December 2026), so they count as none of his
# men in the drop zone's trade.
UNREAD = ((1, "Italy's"), (7, "Spain's"), (live.WHITE_SLOT, "the computer's"))
UNREAD_CLEAR = 2               # drawn pixels round a building the map places
_unread_skip = None


def unread_skip(mapdata):
    """The minimap pixels of what the map places for the UNREAD slots
    (every building, UNREAD_CLEAR pixels round it) and of the beacons:
    their colour there is no army."""
    global _unread_skip
    if _unread_skip is None:
        r, out = UNREAD_CLEAR, set(trial.beacon_pixels(mapdata))
        for slot, _ in UNREAD:
            for x, y in mapdata["slots"].get(str(slot), {}).get("structures", []):
                c, rr = (int(v) for v in live.to_drawn(x, y))
                out.update((c + dc, rr + dr) for dc in range(-r, r + 1)
                           for dr in range(-r, r + 1))
        _unread_skip = frozenset(out)
    return _unread_skip


def unread_near(pic, point, mapdata):
    """{whose: minimap pixels} of the enemies in UNREAD within
    DROP_ZONE_REACH of a tile point, what the map places for them left
    out (unread_skip); empty if the picture cannot be read. Noticed, not
    counted."""
    if not hasattr(pic, "crop"):
        return {}
    try:
        seen = live.slot_pixels(pic, [slot for slot, _ in UNREAD])
    except Exception:
        return {}
    skip, out = unread_skip(mapdata), {}
    for slot, whose in UNREAD:
        n = 0
        for c, r in seen.get(slot, ()):
            x, y = live.from_drawn(c, r)
            if (c, r) not in skip and (x / T - point[0]) ** 2 + \
                    (y / T - point[1]) ** 2 <= DROP_ZONE_REACH ** 2:
                n += 1
        if n:
            out[whose] = n
    return out


def unread_words(zone):
    """What of UNREAD the minimap shows near the drop point, in words for
    the log ("" if nothing)."""
    unread = getattr(zone, "unread", None) or {}
    if not unread:
        return ""
    whose = ", ".join(f"{w} colour ({n} pixels)" for w, n in unread.items())
    return (f"; on the minimap near it {whose}: their men are not read "
            f"on the screen, and not counted")


def zone_words(zone):
    """A look at the drop zone in words, for the log."""
    his = (f"{zone.men} of his men, {zone.tanks} tanks, {len(zone.ships)} "
           f"Battlecruisers, {zone.fighters} fighters")
    return (f"{his}; {zone.brown} of Russia's men and {zone.teal} of the UK's seen"
            f"{unread_words(zone)}")


DROP_FLEET = 4                 # of his Battlecruisers seen in a look at the drop
                               # zone: "a lot" (the owner, 11 December 2026:
                               # "Four or more sounds good")
DROP_FLEET_OURS = 1.75         # of our men aboard to one of the Axis' ground
                               # units seen under the fleet, or more: the fleet
                               # has "no supporting ground units" (the owner, 11
                               # December 2026: the ground "should be relative
                               # (based on how many units norway plans to
                               # drop)": at one of his to one of ours "don't
                               # drop", at "more like 1 : 1.75 ... it should be
                               # advised to drop")
FLEET_UNREAD = ("Italy's", "Spain's")   # the Axis whose men the eyes do not read
                               # on the screen (UNREAD): where the minimap shows
                               # their colour in the drop zone, his ground units
                               # there cannot be counted, and the fleet is taken
                               # for no opening (men are not counted from the
                               # minimap: the owner, 4 December 2026)


def men_flying(st):
    """Our men reckoned aboard the Dropships that fly: a seat a marine in
    each of those still counted in flight, and no more than were seen or
    sent aboard (st.drop_men)."""
    ships = st.drop_last if st.drop_last is not None else st.drop_flew
    return ships * DROP_SEATS if st.drop_men is None else \
        min(ships * DROP_SEATS, st.drop_men)


def fleet_ground(zone):
    """The Axis' ground units a look at the drop zone shows, men and
    tanks as the eyes read them; None if they cannot be counted (the
    minimap shows Italy's or Spain's colour there, whose men the eyes do
    not read)."""
    unread = getattr(zone, "unread", None) or {}
    if any(w in unread for w in FLEET_UNREAD):
        return None
    return zone.men + zone.tanks


def fleet_under(zone, oslo=False, ours=0):
    """The tile point just underneath his Battlecruisers as a look at the
    drop zone shows them, if they are an opening: DROP_FLEET of them or
    more, and of our men aboard the Dropships that fly (`ours`)
    DROP_FLEET_OURS or more to every one of the Axis' ground units seen
    there (the owner, 11 December 2026: "a lot of Red Battlecruisers but
    with no supporting ground units ... only if the opportunity provides
    itself"; and on what "no ground units" is: relative to what Norway is
    about to land. Marines shoot up, his ships do not shoot well down).
    The middle of the ships seen. At Oslo any one of his Battleships is
    what the drop is for (the owner's Oslo rule stands): under the one
    nearest the drop point, whatever stands below. None if there is no
    such opening."""
    if zone is None or not zone.ships:
        return None
    if oslo:
        bx, by = zone.ships[0]          # (the one nearest the drop point)
        return zone.view[0] + bx / live.TILE_PX, zone.view[1] + by / live.TILE_PX
    his = fleet_ground(zone)
    if len(zone.ships) < DROP_FLEET or his is None or not ours or \
            ours < DROP_FLEET_OURS * his:
        return None
    bx = sum(p[0] for p in zone.ships) / len(zone.ships)
    by = sum(p[1] for p in zone.ships) / len(zone.ships)
    return zone.view[0] + bx / live.TILE_PX, zone.view[1] + by / live.TILE_PX


def judge_drop(io, mapdata, st, point, city, start=None):
    """The owner's rules for the drop zone, as the camera sees it: under
    Germany's Battlecruisers if there are any; not among many of his
    ground troops (then the drop goes DROP_SHIFT tiles back, away from
    the city; on the city's own place, within CITY_OWN of it, where
    nothing is away from the city (a drop for Oslo, or on a city with no
    Russian troops seen near), DROP_SHIFT tiles back the way they came,
    toward `start`, the tile point they set off from; not moved if that
    is not known or is there too, and the word says so: it said "6 tiles
    back" there, and launch logged a move that never happened). The
    place is looked at (zone_look) and the eyes read it; the model that
    counted it before misread both drop zones it was shown (trial 69:
    three of Norway's own men as Firebats; trial 70: Russia's men as his)
    and held an ordered drop 6.5 s. Returns the point to use and a word
    for the log; the look is the drop's first (st.zone_look). Since 11
    December 2026 (the owner, after trial 74): his Battlecruisers move the
    drop only where they are an opening (fleet_under: many, with no
    ground units under them; at Oslo any, as before), and that comes
    first; and a drop at Russia's front (st.at_front, set by launch) is
    not moved back for his ground troops, since back from there is behind
    Russia's men: the landing's trade still makes the Dropships wait
    short of it. A drop aimed under his fleet is marked (st.fleet_at, the
    point): there the landing's trade is not asked (the owner, 11
    December 2026: "It should land anyways")."""
    zone = zone_look(io, st, mapdata, point, label="drop-zone", keep=True)
    st.zone_look = zone
    if zone is None:
        return point, "not looked at"
    said = zone_words(zone)
    word = made_for(st)
    oslo = bool(word) and word[2] == "oslo"
    ours = men_flying(st)
    under = fleet_under(zone, oslo=oslo, ours=ours)
    st.fleet_at = None
    if under is not None and oslo and zone.men + zone.tanks < DROP_GROUND:
        return under, said + ": under a Battlecruiser"
    if under is not None and not oslo:
        st.fleet_at = under
        return under, said + (f": under his {len(zone.ships)} Battlecruisers, {ours} of "
                              f"our men aboard to {zone.men + zone.tanks} of his ground "
                              f"units there, {DROP_FLEET_OURS} to one or more")
    if zone.men + zone.tanks >= DROP_GROUND and not st.at_front:
        c = trial.place(mapdata, city)
        cx, cy = c["x"] / T, c["y"] / T
        d = ((point[0] - cx) ** 2 + (point[1] - cy) ** 2) ** 0.5
        if d > CITY_OWN:
            back = (point[0] + (point[0] - cx) / d * DROP_SHIFT,
                    point[1] + (point[1] - cy) / d * DROP_SHIFT)
            return back, said + f": too many under it, {DROP_SHIFT} tiles back"
        # (the city's own place: back the way they came)
        s = ((start[0] - point[0]) ** 2 + (start[1] - point[1]) ** 2) ** 0.5 \
            if start is not None else 0.0
        if s <= CITY_OWN:
            why = "where they set off from is not known" if start is None else \
                "where they set off from is there too"
            return point, (said + f": too many under it; not moved: the drop point "
                           f"is the city's own place, and {why}")
        k = min(DROP_SHIFT, s)
        back = (point[0] + (start[0] - point[0]) / s * k,
                point[1] + (start[1] - point[1]) / s * k)
        return back, (said + f": too many under it, {k:.0f} tiles back toward where "
                      f"they set off from (the drop point is the city's own place)")
    return point, said


FULL_BOX = 5.0                 # tiles round the full ones' place boxed to take them
GO_RETRY = 6                   # seconds before a word that could not be acted
                               # on (nobody aboard yet) is tried again


def flight_spare(st):
    """A key for the flying Dropships alone: one nothing else is on, and
    not the one the Vultures will want if they are not keyed yet."""
    taken = [st.drop_key, st.vulture_key]
    if st.vulture_key is None and st.mine_stage != "done":
        taken.append(spare_key(st, taken))      # (left for the Vultures)
    return spare_key(st, taken)


def unload_at(io, st, px, py, move=False):
    """The loaded Dropships ordered to unload at a tile point: those at
    the full ones' place, taken by one box (nothing else stands there),
    and put on a key of their own if one is free; if none are there,
    every Dropship on the key. `move`: a plain move there instead, the
    men kept aboard (they fly with Russia's army: fly_with). (sent, how
    many, the tile point they set off from)"""
    clear_modes(io)
    sent, n = False, 0
    st.flight_key, st.drop_key_at, st.drop_men = None, -1e9, None
    if st.sent_full or st.drop_full:
        view = look(io, *FULL_SPOT)
        a = on_view(FULL_SPOT[0] - FULL_BOX, FULL_SPOT[1] - FULL_BOX, view)
        z = on_view(FULL_SPOT[0] + FULL_BOX, FULL_SPOT[1] + FULL_BOX, view)
        pic = boxed(io, box_within(a, z))
        k = live.frames_shown(pic)
        if k >= 2:
            n = k if live.frame_kinds(pic, k).count("dropship") == k else 0
        elif live.move_shown(pic) and not live.attack_shown(pic):
            n = 1
        if n:
            if not move:
                io.key("u")
                io.sleep(0.15)
            if move or live.placing_shown(io.card()):
                io.click(*live.mm_point(px, py), button="right" if move else "left")
                st.drop_sent_at = io.now()
                io.sleep(0.05)
                sent = True
                # (an order on the way goes to those flying alone: the
                # drop key holds those left at home as well)
                st.spare_flight = st.spare_flight or flight_spare(st)
                if st.spare_flight:
                    io.combo("ctrl", st.spare_flight)
                    io.sleep(0.05)
                    st.flight_key = st.spare_flight
                st.drop_key_at, st.drop_shown = io.now(), n    # (they are selected)
                st.drop_men = n * DROP_SEATS                    # (full, each)
            clear_modes(io)
    if sent:
        return sent, n, FULL_SPOT
    if not sent:
        n = st.drop_count
        io.key(st.drop_key)
        io.sleep(0.2)
        if not live.move_shown(io.card()):
            return False, 0, DROP_RALLY
        if not move:
            io.key("u")
            io.sleep(0.15)
        sent = move or live.placing_shown(io.card())
        if sent:
            io.click(*live.mm_point(px, py), button="right" if move else "left")
            st.drop_sent_at = io.now()
            io.sleep(0.05)
            st.drop_key_at, st.drop_shown = io.now(), n    # (they are selected)
            # (every one on the key flies, the empty among them: the men
            # are those believed aboard, not a full load each)
            believed = seats_believed(st)
            st.drop_men = min(n * DROP_SEATS, believed) if believed else None
        else:
            # (the group took no Unload: one Dropship at a time, and those
            # that took it put on a key of their own, so that an order on
            # the way goes to them, not to the empty ones left at home)
            clear_modes(io)
            st.spare_flight = st.spare_flight or flight_spare(st)
            n, first, seats = one_by_one(io, st, st.drop_key, st.drop_count, px, py,
                                         st.spare_flight)
            sent = n > 0
            if sent:
                st.drop_sent_at = first
                st.drop_men = seats     # (read on each card)
                if st.spare_flight:
                    st.flight_key = st.spare_flight
    return sent, n, DROP_RALLY


def one_by_one(io, st, key, most, px, py, spare=None):
    """Each Dropship of a key selected alone, U and a click at a tile
    point (a group that takes no Unload); those that took it put on
    `spare` if given, the first with Ctrl, the rest added with Shift.
    (How many took it, when the first did, the seats taken in them, as
    each one's card shows them)"""
    n, first, seats = 0, None, 0
    for i in range(most):
        if not one_dropship(io, st, i, key):
            break
        aboard = live.cargo_seats(io.shot("ship", keep=False))
        io.key("u")
        io.sleep(0.15)
        if live.placing_shown(io.card()):
            io.click(*live.mm_point(px, py))
            first = io.now() if first is None else first
            io.sleep(0.05)
            if spare:
                io.combo("shift" if n else "ctrl", spare)
                io.sleep(0.05)
            n += 1
            seats += aboard
        clear_modes(io)
    return n, first, seats


def unload_flight(io, st, px, py):
    """The flying Dropships ordered to unload at a tile point: the flight
    selected (only Dropships shown), U and a click; if the group takes no
    Unload, one at a time. How many took it; None if no Dropship could be
    selected."""
    n = flight_selected(io, st, "drop-unload")
    if not n:
        return None
    io.key("u")
    io.sleep(0.15)
    if live.placing_shown(io.card()):
        io.click(*live.mm_point(px, py))
        io.sleep(0.05)
        return n
    clear_modes(io)
    st.drop_key_at = -1e9               # (the selection changes below)
    return one_by_one(io, st, flight_key(st), n, px, py)[0]


REAIM = 1.5                    # tiles the judged point must differ to be ordered again
STAYS = "the drop stays where it was sent"     # the drop's line, when the rule gave
                               # another point and no order followed (the bench
                               # reads these words: such a line has no move)


def launch(io, watch, mapdata, st, picture):
    """The loaded Dropships fly to the front and unload there. They are
    sent at once; the drop zone is looked at while they fly, and they are
    aimed again if it says so (trial 70: the look came first and held an
    ordered drop 6.5 s). If the rule gives another point and no order
    follows (ashore it is the same place, the Dropships cannot be
    selected), the line says the drop stays where it was sent (STAYS).
    False if nobody could be sent (nobody is aboard yet). If the word is
    Russia's ("gone east", "gone balks") and its army is not seen meeting
    his yet, there is no front to unload at (trial 74: Russia's army was
    still 60 tiles east when the Dropships left, and they unloaded by a
    bunker of Russia's on the way): the Dropships leave with its army
    and hold over it, the men aboard (fly_with; the owner, 11 December
    2026), and unload when it meets his (with_step). None, with nothing
    done, if no army of Russia's is seen at all. An ally's order names
    its city: with no front seen near it, the drop goes on the city."""
    city = st.go[0]
    word = made_for(st)
    # (Oslo's: where our allies fight his Battleships, in Oslo itself; not
    # at Russia's front on its way there; a drop made again for Oslo too)
    point, seen, body, front = (None, 0, None, None) if word[2] == "oslo" else \
        battle_point(watch, picture, mapdata, city, russia_still(st, io.now()),
                     side_point(mapdata, word))
    if not seen and word[2] in RUSSIA_WORDS:
        return fly_with(io, watch, mapdata, st, picture)
    if not seen:
        c = trial.place(mapdata, city)          # (an order: on its city)
        point = (c["x"] / T, c["y"] / T)
    sent, n, start = unload_at(io, st, point[0], point[1])
    if not sent:
        return False
    return landing(io, mapdata, st, point, seen, n, start, toward=body, front=front)


def landing(io, mapdata, st, point, seen, n, start, held_over=None, toward=None,
            front=None):
    """What follows the order to unload at `point` (launch; or with_step,
    for Dropships that held over Russia's army: `held_over` the seconds
    they did): the drop zone looked at and the drop aimed again if the
    look's rule says so, the flight reckoned from `start`, the drop's
    state set for its reflexes, and its line in the log. `toward`: at
    Russia's battle, the middle of the enemy's body there, which is
    what lies ahead of the drop (the look on from it, the men's way);
    for a drop on a city that is the city's place. `front`: Russia's
    foremost men there, where the camera looks for them. True."""
    px, py = point
    city = st.go[0]
    if toward is None:
        c = trial.place(mapdata, city)
        toward = (c["x"] / T, c["y"] / T)
    home = toward
    word = made_for(st)
    flying = held_over is not None
    held = io.now() - st.drop_key_at <= 1.0     # (those sent still selected)
    st.zone_look = None
    st.at_front = bool(seen)
    if not flying:
        st.drop_flew, st.drop_last = n, None    # (the men aboard, for the fleet's rule)
    (qx, qy), zone = judge_drop(io, mapdata, st, (px, py), city, start=start)
    ruled = (qx, qy) != (px, py)        # (the rule gave another point)
    (qx, qy), moved = to_land((qx, qy), home)
    stays = None
    if ((qx - px) ** 2 + (qy - py) ** 2) ** 0.5 >= REAIM:
        if held:
            st.drop_key_at = io.now()   # (the look moved the view only)
        # (else they are selected again first: sent one at a time, the
        # last of them was left alone selected)
        took = unload_flight(io, st, qx, qy)
        if took:
            px, py = qx, qy
            zone += "; aimed again"
        else:
            stays = "the Dropships could not be selected" if took is None else \
                "the Dropships took no Unload"
        clear_modes(io)
    elif ruled:
        # (the rule's point, taken ashore toward the city, is back where
        # they were sent: a drop point on a coast; or it was never
        # REAIM tiles off, a Battlecruiser all but over the drop point)
        stays = "ashore that is the same place" if moved else \
            f"the rule's point is within {REAIM} tiles of it"
    if stays:
        # (the rule's word says a move, "6 tiles back", "under a
        # Battlecruiser", and no order was given: the line must not
        # report a move that never happened. Not the words of an aim
        # made again: the bench reads those, bench.py read_fights)
        zone += f"; {STAYS}: {stays}"
    # (over the drop point: reckoned from where they set off and when;
    # the full ones' place is farther than the rally point. The order to
    # fly home comes no sooner than it did, with the look at the zone
    # counted in, and later if they had farther to fly)
    far = ((px - start[0]) ** 2 + (py - start[1]) ** 2) ** 0.5
    rally = ((px - DROP_RALLY[0]) ** 2 + (py - DROP_RALLY[1]) ** 2) ** 0.5
    st.drop_arrive = st.drop_sent_at + far / DROP_SPEED
    st.cycle = "out"
    st.cycle_far = rally
    st.drop_at, st.drop_home = (px, py), home   # (for the drop's reflexes)
    st.drop_from = start
    if flying:
        # (they flew out before, with Russia's army: the drop is counted
        # and its Dropships are; home as soon as the men are down)
        st.cycle_at = st.drop_arrive + UNLOAD_TIME
    else:
        st.cycle_at = max(st.drop_arrive, io.now() + rally / DROP_SPEED) + UNLOAD_TIME
        st.drops += 1
        st.drop_sent = n                    # how many flew (for the board), and
        st.drop_stayed = max(0, st.drop_count - n)  # those left on the key
        st.drop_origin = start
        st.drop_most, st.drop_counted = None, io.now() - DROP_COUNT_EVERY   # (counted
        st.drop_lost_seen = st.drop_none = 0                    # at the next turn)
    st.zone_bad = st.zone_good = 0
    # (the look made at launch is the drop's first: the next one in
    # DROP_LOOK_EVERY seconds; Russia's men it saw there are its attack)
    st.zone_looked = io.now()
    st.russia_most = first_seen_there(st)
    st.russia_gone = 0
    st.unread_said = set(getattr(st.zone_look, "unread", None) or ())  # (said below)
    st.hold_at, st.hold_from, st.wait_until, st.turned_back = None, None, None, False
    # (a drop at Russia's front follows it while it flies, follow_front;
    # not one the look's rule aimed elsewhere, under his Battlecruisers)
    st.drop_front, st.front_looked = bool(seen) and not ruled, io.now()
    st.front_jump = None
    st.front_men = front if seen else None
    st.ashore = None
    # (a drop made again, once, for the word before: not again after it)
    again = st.go[2] == "again"
    st.last_go, st.redrop = (st.last_go if again and st.last_go else st.go), again
    io.log(f"norway: drop {st.drops}: {n} loaded Dropships fly to "
           f"unload at {px:.0f}, {py:.0f} for {city} ({st.go[2]}; "
           + (f"in front of Russia's men, {FRONT_AHEAD} tiles on toward his body at "
              f"{home[0]:.0f}, {home[1]:.0f}; {seen} of its army's pixels within "
              f"{FRONT_MEET} tiles of his"
              if seen else "on the city" if word[2] == "oslo" else
              "Russia's army not seen meeting his near: on the city")
           + (f"; they held over its army {held_over:.0f} s" if flying else "")
           + f"; the drop zone: {zone})")
    st.go = None
    return True


def fly_with(io, watch, mapdata, st, picture):
    """Russia's word, and its army not yet meeting his: the loaded
    Dropships leave with its army and hold over it, the men aboard (the
    owner, 11 December 2026: "the dropships should leave with the army
    and hold over it"). A plain move to the part of its army nearest the
    city (army_toward); with_step follows it from there and unloads when
    it meets his. None, with nothing done, if no army of Russia's is seen
    (the word waits at home); False if nobody could be sent."""
    city, when, why = st.go
    side = side_name(made_for(st))      # (the side of the map its word names: where
    if side is None:                    # its army is looked for; the goal is its battle)
        return None
    point, seen = army_toward(watch, picture, mapdata, side, russia_still(st, io.now()))
    if point is None:
        return None
    sent, n, start = unload_at(io, st, point[0], point[1], move=True)
    clear_modes(io)
    if not sent:
        return False
    c = trial.place(mapdata, side)
    # (until GO_STALE after the word: then home with the men aboard)
    st.cycle, st.cycle_at, st.cycle_far = "with", when + GO_STALE, 0.0
    st.with_at, st.with_from, st.with_since = point, start, st.drop_sent_at
    st.with_looked = st.with_first = io.now()
    st.drops += 1
    st.drop_sent = n                    # how many flew (for the board), and
    st.drop_stayed = max(0, st.drop_count - n)  # those left on the key
    st.drop_at, st.drop_home = None, (c["x"] / T, c["y"] / T)
    st.drop_flew, st.drop_last = n, None
    st.drop_from = st.drop_origin = start
    st.drop_most, st.drop_counted = None, io.now() - DROP_COUNT_EVERY
    st.drop_lost_seen = st.drop_none = st.zone_bad = st.zone_good = 0
    st.hold_at, st.hold_from, st.wait_until, st.turned_back = None, None, None, False
    st.drop_front, st.at_front, st.fleet_at, st.ashore = False, False, None, None
    st.zone_look = None
    again = why == "again"
    st.last_go, st.redrop = (st.last_go if again and st.last_go else st.go), again
    io.log(f"norway: drop {st.drops}: {n} loaded Dropships fly with Russia's army, to "
           f"hold over it at {point[0]:.0f}, {point[1]:.0f}, for {city} ({why}; {seen} of "
           f"its army's pixels seen, none meeting his yet; they unload when it does, "
           f"or fly home {max(0.0, st.cycle_at - io.now()):.0f} s on)")
    st.go = None
    return True


def with_step(io, watch, mapdata, st, picture):
    """The Dropships that hold over Russia's army (cycle "with"), once a
    turn: every WITH_LOOK_EVERY seconds its army is looked for on the
    turn's own picture of the minimap. Seen meeting his (front_at, as
    drop_point reads it): they unload in front of its foremost men, and
    the drop goes on as one sent from home does (landing: the look at
    the zone, follow_front, the men's attack-move after). Its head moved
    WITH_MOVED tiles or more: one plain move after it. A look that shows
    no army changes nothing (it stands, or the minimap is covered): they
    stay where they are until the word is GO_STALE old (cycle_step).
    True if they were ordered to unload."""
    now = io.now()
    if picture is None or not st.last_go or now - st.with_looked < WITH_LOOK_EVERY:
        return False
    st.with_looked = now
    russia_noted(st, watch, picture, now)
    city, still = st.last_go[0], russia_still(st, now)
    point, seen, body, front = battle_point(watch, picture, mapdata, city, still,
                                            side_point(mapdata, st.last_go))
    if seen:
        px, py = point
        here = where_flying(st, io.now())
        n = unload_flight(io, st, px, py)
        if not n:
            clear_modes(io)
            io.log(f"norway: drop {st.drops}: Russia's army meets his, but the Dropships "
                   + ("could not be selected" if n is None else "took no Unload"))
            return False
        st.drop_sent_at = io.now()
        flew = st.drop_last if st.drop_last is not None else st.drop_flew
        # (the word the drop is made for, for the landing; a word heard
        # since is kept for after)
        heard_since, st.go = st.go, st.last_go
        try:
            landing(io, mapdata, st, (px, py), seen, flew or n, here,
                    held_over=now - st.with_first, toward=body, front=front)
        finally:
            st.go = heard_since
        return True
    point, _ = army_toward(watch, picture, mapdata, side_name(st.last_go), still)
    if point is None:
        return False
    far = ((point[0] - st.with_at[0]) ** 2 + (point[1] - st.with_at[1]) ** 2) ** 0.5
    if far < WITH_MOVED:
        return False
    if not flight_selected(io, st, "drop-with"):
        io.log("norway: the Dropships to follow Russia's army could not be selected")
        return False
    here = where_flying(st, io.now())
    io.click(*live.mm_point(*point), button="right")
    io.sleep(0.05)
    st.with_from, st.with_at, st.with_since = here, point, io.now()
    io.log(f"norway: drop {st.drops}: Russia's army has moved {far:.0f} tiles: the "
           f"Dropships follow it to {point[0]:.0f}, {point[1]:.0f}")
    return False


CAME_FULL = 2                  # Dropships found full just after a drop: it did not unload
CAME_FULL_WITHIN = 40          # seconds after they are home in which that is judged
# Only a Dropship that flew, and that nobody was sent into since it came
# home, is counted (st.home_given: the tiles of the others, a Dropship
# known again by its tile at the field as the loading knows it: SAME_SHIP).
# Not one men were sent into after the homecoming: they walk in in
# BOARD_TIME (2.5 s) and it is read again after that, so with men waiting
# at the field two are filled well inside the 40 s. And not one that
# stayed at the field when the full ones flew (an order goes at once with
# what is loaded), the men sent into it before then aboard. Both were
# taken for a drop that had not unloaded, and whatever was full flew back
# to the city of the last word with no word from an ally: seen in the
# simulated game when a drop that had unloaded was first loaded again
# there (5 December 2026). No game held shows it: the three homecomings
# held are older than the rule, one of them the drop that had not unloaded
# (two found full 5 s after it was home, four in 11 s, no men at the field).


def go_ready(io, st):
    """True when a word to go can be obeyed now: it comes before any
    other work on the Dropships (trial 70: an ordered drop left 24 s
    after the order; 13.5 s of that went on looking through every
    Dropship first)."""
    if st.cycle != "home" or st.go is None:
        return False
    city, when, why = st.go
    now = io.now()
    return now - when <= GO_STALE and \
        now - when >= (0 if why in AT_ONCE else GO_DELAY) and \
        now - st.go_tried >= GO_RETRY and \
        bool(st.sent_full or st.drop_full or st.men_aboard) and \
        st.drop_count >= fewest_to_go(st, why)


def fewest_to_go(st, why):
    """The fewest Dropships on the key a word to go is obeyed with: none,
    whoever is aboard goes (as the script has it), unless an answer says
    otherwise. Russia's word ("gone east", "gone balks") always goes with
    what there is (the owner, 4 December 2026: "It should go with what it
    has whenever Russia decides to hit east"). An ally's order goes with
    `launch_least` once an answer has set it (the table's "the Dropships
    did not come back": four; the owner: "have it check first"). A drop
    made again is the word it was made for."""
    if why == "again" and st.last_go:
        why = st.last_go[2]
    return (st.launch_least or 0) if why == "order" else 0


# Reflexes of the drop (phase 3c of docs/adaptive-plan.md): while the
# Dropships fly out, or wait short of the drop point, at every turn of the
# main loop (about every half second, with whatever else it does), so
# answered within a second or two, not the 0.3 s of the air fight. The
# owner, 29 November 2026: turrets and bunkers are only a minor factor,
# his marines and Firebats the main one; when the drop zone is not safe,
# wait for another opening. So the landing is a trade (bot/trade.py): our
# men aboard, and our allies' men near the drop point, against his men
# there, a bunker counted as a few men and a turret not at all (it cannot
# fire on men). Since step 7b.3 the men on both sides are those the camera
# sees at the drop zone (zone_look, every DROP_LOOK_EVERY seconds), never
# the minimap's dots (the owner, 4 December 2026); and a drop made for
# Russia's word turns home at once when Russia's attack there has gone
# (the owner: "if Russia hits happens to dissipate that it should also
# leave"), before the men are put down: once down, they are not fetched.
# A drop an ally orders ("@N drop <city>") turns home the same way (the
# owner, 5 December 2026).
DROP_ZONE_REACH = 8            # tiles round the drop point in which his men,
                               # and our allies', count in the landing (where
                               # the camera's picture reaches: about 5 tiles up
                               # and down, 12 or more across; read_zone)
DROP_ALLIES_SEEN = 3           # of our allies' men seen in the drop zone: it is
                               # in their sight (one or two may be misread)
DROP_RUSSIA_THERE = 3          # of Russia's men seen there at a look: its attack
                               # is at the drop point
DROP_RUSSIA_LEFT = 3           # fewer than this seen there, and DROP_AHEAD tiles
                               # on toward the city: its attack there has gone
DROP_AHEAD = 7                 # tiles toward the city the second look goes (its
                               # front may have moved on, not gone)
DROP_TAKE = 1.2                # the landing's trade, to land after a wait
DROP_KEEP = 1.0                # below it, on the way: wait for an opening
                               # (as Russia's air goes in and stays: proposals)
DROP_AGREE = 2                 # looks running that agree, either way
DROP_BUNKER_MEN = 2            # his men a standing bunker counts as (minor)
DROP_HOLD_OFF = 12             # tiles from his men the Dropships wait at
DROP_SIGHT = 8                 # tiles a Dropship, or an ally's man, sees
DROP_WAIT_MOST = 90            # seconds they wait for an opening, then home
DROP_COUNT_EVERY = 2.0         # seconds between counts of the Dropships in flight
DROP_LOST = 1 / 3              # this share of those that flew gone: the rest turn back
DROP_LOST_LEAST = 2            # and at least this many
AT_ONCE = ("order", "again", "oslo")   # words obeyed without waiting for Russia's
                               # hit (an ally's order, a drop made again, Oslo's)


def flight_key(st):
    """The key of the Dropships flying: their own if they could be put on
    one at launch, else the drop key (and then those at home with them)."""
    return st.flight_key or st.drop_key


def dropships_shown(pic):
    """How many Dropships a settled panel shows, when it shows Dropships
    and nothing else: every small picture named a Dropship, or one unit
    alone with Move and no Attack (a Dropship has none; one with five or
    more aboard shows them where a selection's pictures stand, trial 69).
    None for anything else: a key that holds nothing any more leaves the
    old selection as it was (the army, SCVs), and an order meant for the
    Dropships must not go to it (the review)."""
    if pic is None:
        return None
    alone = live.move_shown(pic) and not live.attack_shown(pic)
    n = live.frames_shown(pic)
    if n >= 2:
        if live.frame_kinds(pic, n).count("dropship") == n:
            return n
        return 1 if alone and live.cargo_count(pic) else None
    return 1 if alone else None


def dropships_counted(pic):
    """How many Dropships a key's panel shows, for the key's count: as
    dropships_shown, except that a small picture the eyes cannot name is
    not taken for something else (the game's tooltip covers one where
    the mouse rests on the panel: two in the 518 selections with
    Dropships in them in the recordings held). Men, SCVs or anything
    else named still say the panel is not the Dropships'. 0 for none."""
    n = live.frames_shown(pic) if pic is not None else 0
    if n >= 2:
        kinds = live.frame_kinds(pic, n)
        if "dropship" in kinds and all(k in ("dropship", None) for k in kinds):
            return n
    return dropships_shown(pic) or 0


def dropships_on_key(io, st, key=None, label="drop-count"):
    """How many Dropships the flight's key (or `key`) holds now, read once
    the panel shows them (the game answers a key a little late), and only
    Dropships shown; None if the panel shows anything else. They stay
    selected for an order a moment later."""
    clear_modes(io)
    before = panel_of(io.shot(label, keep=False))
    io.key(key or flight_key(st))
    n = dropships_shown(settled(io, before, label))
    st.drop_key_at = io.now() if n and key is None else -1e9
    st.drop_shown = n if key is None else None
    return n


def flight_selected(io, st, label):
    """The flying Dropships selected for an order (already, if the count
    selected them just now): how many the panel shows, 0 if it shows
    anything but Dropships (nothing is ordered then)."""
    if io.now() - st.drop_key_at <= 1.0 and st.drop_shown:
        return st.drop_shown
    return dropships_on_key(io, st, label=label) or 0


def along(a, b, since, now):
    """Where a flight from tile point a to b, set off at `since`, is now:
    straight at DROP_SPEED, and at b once there."""
    (fx, fy), (px, py) = a, b
    d = ((px - fx) ** 2 + (py - fy) ** 2) ** 0.5
    if d <= 0:
        return px, py
    k = min(1.0, max(0.0, (now - since) * DROP_SPEED / d))
    return fx + (px - fx) * k, fy + (py - fy) * k


def where_flying(st, now):
    """Where the Dropships are (tiles), reckoned from where and when they
    set off: on their way to the drop point, or, told to wait, on their
    way to where they wait (the review: not there the moment they were
    told)."""
    if st.cycle == "hold" and st.hold_at:
        return along(st.hold_from or st.hold_at, st.hold_at, st.hold_since, now)
    if st.cycle == "with" and st.with_at:
        return along(st.with_from or st.with_at, st.with_at, st.with_since, now)
    return along(st.drop_from or DROP_RALLY, st.drop_at, st.drop_sent_at, now)


def bunkers_by(st, watch, picture, mapdata):
    """His bunkers standing within DROP_ZONE_REACH of the drop point: those
    the map places there whose place still shows his colour on the
    minimap (a building noticed, not men counted)."""
    px, py = st.drop_at
    reach = DROP_ZONE_REACH * T
    _, guns = trial.guns_standing(watch, picture, mapdata)
    return sum(1 for g in guns if trial.gun_kind(mapdata, g) == "bunker"
               and (g[0] - px * T) ** 2 + (g[1] - py * T) ** 2 <= reach ** 2)


def zone_trade(st, zone, now, bunkers=0):
    """The landing at the drop point taken now, as a trade, from a look at
    the drop zone (zone_look): (what he would lose for what we would, in
    words, whether the drop zone is in sight). Ours are the men reckoned
    aboard the Dropships still flying (a seat a marine, no more than were
    seen or sent aboard) and our allies' men the look saw there; his are
    the men, machines (his German Medium Tanks), Battlecruisers and
    fighters it saw there, and `bunkers` standing there, DROP_BUNKER_MEN
    of his men each. In sight: the Dropships within DROP_SIGHT of the
    point, or DROP_ALLIES_SEEN of our allies' men seen there (what the
    camera shows of a place nobody of ours sees is nothing)."""
    px, py = st.drop_at
    aboard = men_flying(st)
    allies = zone.brown + zone.teal
    ours = {"marine": aboard + allies}
    theirs = {"marine": zone.men + bunkers * DROP_BUNKER_MEN, "dragoon": zone.tanks,
              "battlecruiser": len(zone.ships), "messerschmitt": zone.fighters}
    theirs = {k: n for k, n in theirs.items() if n}
    if not ours["marine"]:
        return 0.0, "no men of ours", False
    if not theirs:
        q, said = 99.0, "none of his men seen near the drop point"
    else:
        r = trades.engage(ours, theirs, ("marine",))
        q, said = trades.ratio(r), trades.words(ours, theirs, r)
        if bunkers:
            said += f" (a bunker as {DROP_BUNKER_MEN} men)"
    sx, sy = where_flying(st, now)
    seen = (sx - px) ** 2 + (sy - py) ** 2 <= DROP_SIGHT ** 2 or allies >= DROP_ALLIES_SEEN
    return q, said, seen


def hold_point(point, start, his, guns):
    """Where the Dropships wait for an opening: the first tile point back
    along the way from `point` toward `start` (where the drop set off from
    home: the whole way, not only to where they are, which may be among
    his men, the review) that is DROP_HOLD_OFF tiles from every one of his
    men (map points: all he has on the minimap, not only those near the
    drop point) and out of every gun's reach; `start` itself if there is
    none on the way (they fly, so the sea will do)."""
    x, y = point
    d = ((start[0] - x) ** 2 + (start[1] - y) ** 2) ** 0.5 or 1.0
    men = (DROP_HOLD_OFF * T) ** 2
    shot = ((trades.unit("turret")["air"][4] + 1) * T) ** 2
    for k in range(int(d) + 1):
        qx, qy = x + (start[0] - x) * k / d, y + (start[1] - y) * k / d
        if all((m[0] - qx * T) ** 2 + (m[1] - qy * T) ** 2 > men for m in his) and \
                all((g[0] - qx * T) ** 2 + (g[1] - qy * T) ** 2 > shot for g in guns):
            return qx, qy
    return start


def turn_home(io, st, words, landing_ok=True):
    """The flying Dropships sent home, men and all, at once. They are not
    sent again for the same word: they came home on purpose. Only to
    Dropships shown on the panel: if their own key shows none, those on
    the drop key; if none show anywhere once they are taken as lost, the
    drop is over, and nothing is waited for. Not `landing_ok`: no order
    once they should be over the drop point (before_landing), when they
    are selected; None then."""
    n = flight_selected(io, st, "drop-back")
    if not n and st.flight_key:
        # (their own key shows none: every Dropship on the drop key is
        # called home, any that flew among them; those at home stay so)
        n = dropships_on_key(io, st, st.drop_key, "drop-back")
        if n:
            words += "; their own key showed none: those on the drop key called home"
    if not n:
        if st.drop_none < DROP_AGREE:
            io.log("norway: the Dropships to turn home could not be selected")
            return None
        # (no Dropship shows on either key: none is waited for)
        st.cycle, st.cycle_at, st.cycle_far = "back", io.now(), 0.0
        st.turned_back, st.hold_at = True, None
        return words + "; none could be selected: none is waited for"
    if not landing_ok and not before_landing(io, st):
        io.log(f"norway: drop {st.drops}: too late to turn home, they should be "
               f"over the drop point: the drop lands")
        return None
    io.click(*live.mm_point(*DROP_RALLY), button="right")
    io.sleep(0.05)
    x, y = where_flying(st, io.now())
    far = ((x - DROP_RALLY[0]) ** 2 + (y - DROP_RALLY[1]) ** 2) ** 0.5
    st.cycle, st.cycle_at, st.cycle_far = "back", io.now() + far / DROP_SPEED, far
    st.turned_back, st.hold_at = True, None
    return words


def before_landing(io, st):
    """Whether the Dropships are still short of landing: waiting for an
    opening, or flying out and not yet over the drop point as reckoned.
    Checked again just before an order that keeps them from landing:
    the looks and the selection before it take a second or more, and an
    order given over the drop point cuts the unload short, men put down
    and the rest flown off (review of step 7b.3)."""
    if st.cycle == "hold":
        return True
    arrive = st.drop_arrive if st.drop_arrive > 0 else st.cycle_at - UNLOAD_TIME
    return st.cycle == "out" and io.now() < arrive


RUSSIA_WORDS = ("gone east", "gone balks")   # the drops made for Russia's hit
ALLY_WORDS = RUSSIA_WORDS + ("order",)       # the words an ally gives: Russia's, and
                               # an "@N drop <city>" (not Oslo's own word, and not
                               # a drop made again)
ATTACK_WATCHED = ALLY_WORDS    # the drops that turn home when Russia's
                               # attack at the drop point has gone: those made for
                               # its word, and those an ally orders ("@N drop
                               # <city>": the owner, 5 December 2026, asked whether
                               # an "@N drop" should also turn home when the attack
                               # there has gone: "Yes."). Both are put at
                               # Russia's front (drop_point), so it is Russia's
                               # men that are watched for both


UK = [2]                       # the UK (teal)
DROP_BESIDE_PIXELS = 4         # of the allies' minimap pixels in the drop zone
                               # beyond the pictures looked at: a look there (a
                               # unit is drawn about three pixels across; a look
                               # too many costs half a second)


def allies_px(watch, picture, go):
    """The minimap pixels of the allies a drop is made with: Russia's brown
    (strictly, as drop_point takes it), and for Oslo the UK's teal too."""
    if watch is None or picture is None:
        return set()
    out = set(watch.russia(picture) if hasattr(watch, "russia")
              else watch.others(picture, RUSSIA))
    if go and go[2] == "oslo":
        out |= set(watch.others(picture, UK))
    return out


def in_picture(view, x, y):
    """Whether a tile point is in the game view of a picture whose top-left
    tile is `view`."""
    sx, sy = live.tile_xy(x, y, view)
    l, t, r, b = live.GAME_AREA
    return l <= sx < r and t <= sy < b


def allies_beside(st, look, zones):
    """Where in the drop zone, beyond the pictures of `zones` (the looks
    made), the minimap shows the allies the drop is made with: the middle
    of their pixels there (a tile point), if DROP_BESIDE_PIXELS or more;
    None if not. The minimap says where to look; the camera counts."""
    px, py = st.drop_at
    out = []
    for c, r in allies_px(getattr(look, "watch", None), getattr(look, "picture", None),
                          st.last_go):
        x, y = live.from_drawn(c, r)
        x, y = x / T, y / T
        if (x - px) ** 2 + (y - py) ** 2 <= DROP_ZONE_REACH ** 2 and \
                not any(z is not None and in_picture(z.view, x, y) for z in zones):
            out.append((x, y))
    if len(out) < DROP_BESIDE_PIXELS:
        return None
    return sum(p[0] for p in out) / len(out), sum(p[1] for p in out) / len(out)


def made_for(st):
    """The word the drop being sent is made for: the word to go (st.go),
    or, for a drop made again (the Dropships came home still loaded), the
    word before it (st.last_go): a drop made again for Oslo goes to Oslo
    itself and counts the UK's units there as well as Russia's."""
    go = st.go
    return st.last_go if go and go[2] == "again" and st.last_go else go


def drop_allies(go, zone):
    """The allies a drop is made with, seen in a look at its zone: Russia's
    men for Russia's word; for Oslo, Russia's and the UK's units (the
    owner: "teal or brown participate")."""
    if zone is None:
        return 0
    return zone.brown + zone.teal if go and go[2] == "oslo" else zone.brown


def battle_shows(st, watch, picture, mapdata, now):
    """Whether the minimap still shows Russia's army meeting his by the
    drop point (within FRONT_JUMP tiles of it: battles; what stands left
    out)."""
    if watch is None or picture is None or st.drop_at is None:
        return False
    px, py = st.drop_at
    return any((f[1][0] - px) ** 2 + (f[1][1] - py) ** 2 <= FRONT_JUMP ** 2
               for f in battles(watch, picture, mapdata, russia_still(st, now)))


def ahead_of(st):
    """Where else the camera looks for the allies a drop is made with
    when it sees too few at the drop point. A drop at Russia's battle
    comes down ahead of Russia's men: they are behind it, where its
    foremost men were last noticed on the minimap (st.front_men). Else:
    The tile point DROP_AHEAD tiles on from the drop point toward the
    city the drop is for (all the way, if it is nearer); None if the drop
    point is the city."""
    if st.front_men is not None:
        return st.front_men
    (px, py), (cx, cy) = st.drop_at, st.drop_home or st.drop_at
    d = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
    if d < 1:
        return None
    k = min(DROP_AHEAD, d) / d
    return px + (cx - px) * k, py + (cy - py) * k


def first_seen_there(st):
    """The allies the drop is made with (drop_allies: Russia's men; for
    Oslo, Russia's and the UK's) that the look made at launch saw: their
    attack at the drop point, which the later looks (at the drop point,
    and DROP_AHEAD tiles on toward the city) watch for. Only if they take
    in the place it looked at: after an aim under a Battlecruiser off to
    one side they do not, and that attack would read as gone on the next
    two looks though it never moved (review of step 7b.3); then the first
    look at the new point counts them. (An aim DROP_SHIFT tiles back is
    watched still: the look DROP_AHEAD on comes back over it.)"""
    zone = st.zone_look
    if zone is None:
        return 0
    ahead = ahead_of(st)
    for x, y in [st.drop_at] + ([ahead] if ahead else []):
        if (x - zone.point[0]) ** 2 + (y - zone.point[1]) ** 2 <= REAIM ** 2:
            return drop_allies(made_for(st), zone)
    return 0


def drop_reflexes(io, st, mapdata):
    """The drop's reflexes, most important first: Dropships lost on the
    way (the rest turn back home), Russia's attack at the drop point gone
    or, for a drop at Oslo, our allies there gone (they turn home with the
    men aboard), the landing's trade not ours on the way (they wait short
    of the drop point, out of his reach) and, while they wait, an opening
    (they land). One set a game."""
    if st.drop_reflexes is not None:
        return st.drop_reflexes

    def lost(look):
        if st.cycle not in ("out", "hold", "with") or \
                (st.cycle == "out" and not look.flying) or \
                look.now - st.drop_counted < DROP_COUNT_EVERY:
            return None
        st.drop_counted = look.now
        n = dropships_on_key(io, st)    # (they stay selected for the answer)
        read = io.now()                 # (the panel read is this sign's look)
        if n is None:
            # (their key shows no Dropship, its old selection still on the
            # panel: all of them lost, the review; two counts running)
            st.drop_none += 1
            if st.drop_none < DROP_AGREE:
                return None
            look.at = read
            return (f"none of the {st.drop_flew or st.drop_most or 0} Dropships "
                    f"that flew shows on their key ({st.drop_none} counts running)")
        st.drop_none = 0
        # (the first count in flight is what flew, with any that stayed
        # home on the key; a count can only rise if new ones join it)
        most = max(st.drop_most or 0, n)
        st.drop_most = most
        flew = min(st.drop_flew or most, most)
        st.drop_last = n - (most - flew)        # (those flying, for the landing)
        gone = most - n
        if gone < max(DROP_LOST_LEAST, flew * DROP_LOST):
            st.drop_lost_seen = 0
            return None
        st.drop_lost_seen += 1          # (two counts running: one misread is no loss)
        if st.drop_lost_seen < DROP_AGREE:
            return None
        look.at = read
        return (f"{gone} of the {flew} Dropships that flew lost on the way "
                f"({most} to {n} on their key)")

    def turn_back(look):
        return turn_home(io, st, "the drop is over" if st.drop_none >= DROP_AGREE
                         else "the rest turn back home")

    def allies_gone(look, words):
        # (a drop for Russia's word, Russia's men seen at the drop point at
        # this drop, and now fewer than DROP_RUSSIA_LEFT seen there and on
        # toward the city, on looks running; before the men are put down.
        # The same for a drop at Oslo made for our allies' fight there,
        # with Russia's and the UK's units (step 7b.4: "make sure teal or
        # brown participate"). A drop made on an ally's order is turned
        # home as one for Russia's word is, since the owner's answer of 5
        # December 2026: ATTACK_WATCHED)
        zone = look.zone
        if zone is None or not (look.flying or st.cycle == "hold") or \
                not st.last_go or st.last_go[2] not in words:
            return None
        oslo = st.last_go[2] == "oslo"
        there, left = (OSLO_ALLIES, OSLO_ALLIES) if oslo else \
            (DROP_RUSSIA_THERE, DROP_RUSSIA_LEFT)
        if st.front_men is not None and not oslo:
            # (a drop at Russia's battle comes down ahead of its men: the
            # camera at the drop point need not see them, there or at
            # this drop at all. While the minimap still shows its army
            # meeting his by the drop point, its attack has not gone
            # (the minimap notices where the fight is); once it does
            # not, the camera is asked, at the drop point and where
            # Russia's foremost men were last noticed)
            if battle_shows(st, look.watch, look.picture, mapdata, look.now):
                st.russia_gone = 0
                return None
        elif st.russia_most < there:
            return None
        if drop_allies(st.last_go, zone) >= left:
            st.russia_gone = 0
            return None
        if not before_landing(io, st):
            return None                 # (over the drop point by now)
        ahead = ahead_of(st)
        far = zone_look(io, st, mapdata, ahead, label="drop-ahead") if ahead else zone
        if far is None:
            return None                 # (not looked at: neither way)
        if drop_allies(st.last_go, far) >= left:
            st.russia_gone = 0          # (its front has moved on, not gone)
            return None
        if st.russia_gone + 1 >= DROP_AGREE:
            # (before they turn home: where the minimap shows the allies in
            # the drop zone beyond both pictures, north or south of them,
            # the camera looks there too; they count only if it sees them,
            # the review of step 7b.3)
            beside = allies_beside(st, look, (zone, far)) \
                if before_landing(io, st) else None
            by = zone_look(io, st, mapdata, beside, label="drop-beside",
                           centre=st.drop_at) if beside is not None else None
            if by is not None and drop_allies(st.last_go, by) >= left:
                st.russia_gone = 0
                return None
        st.russia_gone += 1
        if st.russia_gone < DROP_AGREE:
            return None
        st.russia_gone = 0
        whose = "our allies' units" if oslo else "Russia's men"
        on = "" if not ahead else \
            (f" and {drop_allies(st.last_go, far)} where its foremost men were, the "
             f"minimap showing no battle of its there")  \
            if st.front_men is not None else \
            (f" and {drop_allies(st.last_go, far)} {DROP_AHEAD} tiles on toward "
             f"{st.last_go[0]}")                       # (none when it is the city)
        return (f"{drop_allies(st.last_go, zone)} of {whose} seen at the drop point{on}, "
                f"on {DROP_AGREE} looks running ({st.russia_most} were seen there at "
                f"this drop)")

    def russia_gone(look):
        return allies_gone(look, ATTACK_WATCHED)

    def oslo_gone(look):
        return allies_gone(look, ("oslo",))

    def go_home(look):
        return turn_home(io, st, "the Dropships turn home with the men aboard",
                         landing_ok=False)

    def not_safe(look):
        if st.cycle != "out" or not look.flying or look.zone is None:
            return None
        if st.fleet_at is not None and st.drop_at is not None and \
                (st.fleet_at[0] - st.drop_at[0]) ** 2 + \
                (st.fleet_at[1] - st.drop_at[1]) ** 2 <= REAIM ** 2:
            # (aimed under his fleet, by the fleet's rule: the landing's
            # trade is not asked; the owner, "It should land anyways")
            st.zone_bad = 0
            return None
        q, said, _ = zone_trade(st, look.zone, look.now,
                                bunkers_by(st, look.watch, look.picture, mapdata))
        st.zone_bad = st.zone_bad + 1 if q < DROP_KEEP else 0
        if st.zone_bad < DROP_AGREE:
            return None
        st.zone_bad = 0
        return f"the landing's trade is not ours ({q:.1f}): {said}"

    def wait_short(look):
        # (every gun that stands, those under the view's rectangle among
        # them: the trade counts only the bunkers seen, the wait keeps off
        # all of them, the review)
        guns, _ = trial.guns_standing(look.watch, look.picture, mapdata)
        his = [live.from_drawn(c, r) for c, r in
               trial.enemy_units_px(look.watch, look.picture, mapdata)] \
            if look.watch is not None and look.picture is not None else []
        qx, qy = hold_point(st.drop_at, st.drop_origin or st.drop_from or DROP_RALLY,
                            his, guns)
        if not flight_selected(io, st, "drop-wait"):
            io.log("norway: the Dropships to wait could not be selected")
            return None
        if not before_landing(io, st):
            io.log(f"norway: drop {st.drops}: too late to wait, they should be "
                   f"over the drop point: the drop lands")
            return None
        here = where_flying(st, io.now())
        io.click(*live.mm_point(qx, qy), button="right")
        io.sleep(0.05)
        back = ((st.drop_at[0] - qx) ** 2 + (st.drop_at[1] - qy) ** 2) ** 0.5
        # (one deadline a drop for all its waits: a false opening does not
        # start the wait again, the review)
        if st.wait_until is None:
            st.wait_until = io.now() + DROP_WAIT_MOST
        st.cycle, st.cycle_at = "hold", st.wait_until
        st.hold_at, st.hold_since, st.hold_from = (qx, qy), io.now(), here
        st.zone_good = 0
        return (f"they wait {back:.0f} tiles back, at {qx:.0f}, {qy:.0f}, for "
                f"another opening ({max(0.0, st.wait_until - io.now()):.0f} s at most)")

    def opening(look):
        if st.cycle != "hold" or look.zone is None:
            return None
        q, said, seen = zone_trade(st, look.zone, look.now,
                                   bunkers_by(st, look.watch, look.picture, mapdata))
        if not seen:                    # (what is not seen is no opening)
            st.zone_good = 0
            return None
        st.zone_good = st.zone_good + 1 if q >= DROP_TAKE else 0
        if st.zone_good < DROP_AGREE:
            return None
        return f"the landing's trade is ours ({q:.1f}): {said}"

    def land(look):
        px, py = st.drop_at
        n = unload_flight(io, st, px, py)
        if n is None:
            io.log("norway: the Dropships to land could not be selected")
            return None
        if not n:
            io.log("norway: the Dropships took no Unload (are they empty?)")
            return None
        # (from where they are reckoned to be: on their way to wait, or
        # there; the review: not at the waiting point before they reach it)
        hx, hy = where_flying(st, io.now())
        far = ((px - hx) ** 2 + (py - hy) ** 2) ** 0.5
        waited = io.now() - st.hold_since
        st.drop_from, st.drop_sent_at = (hx, hy), io.now()
        st.drop_arrive = io.now() + far / DROP_SPEED
        st.cycle, st.cycle_at = "out", st.drop_arrive + UNLOAD_TIME
        st.cycle_far = ((px - DROP_RALLY[0]) ** 2 + (py - DROP_RALLY[1]) ** 2) ** 0.5
        st.hold_at, st.hold_from, st.zone_bad, st.zone_good = None, None, 0, 0
        return f"they land at {px:.0f}, {py:.0f} after {waited:.0f} s"

    st.drop_reflexes = reflex_rules.Reflexes(io, [
        reflex_rules.Reflex("Dropships lost on the way", lost, turn_back, rest=5.0),
        reflex_rules.Reflex("Russia's attack at the drop point gone", russia_gone,
                            go_home, rest=5.0),
        reflex_rules.Reflex("our allies at Oslo gone", oslo_gone, go_home, rest=5.0),
        reflex_rules.Reflex("the drop zone not safe", not_safe, wait_short, rest=5.0),
        reflex_rules.Reflex("an opening at the drop zone", opening, land, rest=5.0),
    ])
    return st.drop_reflexes


FRONT_LOOK_EVERY = 3.0         # seconds between looks for Russia's front while
                               # the Dropships fly to it (a new aim costs the
                               # hands about half a second: the selection, U and
                               # a click)
FRONT_MOVED = 5.0              # tiles the front must have moved from the drop
                               # point for a new aim (on trial 74's minimap the
                               # foremost of a standing fight shifts 2 to 4
                               # tiles from look to look; its advance on Berlin
                               # was 14 tiles in the 20 s a flight takes)
FRONT_JUMP = 20.0              # tiles from the drop point beyond which a front
                               # seen is believed only at the second look
                               # running (a proposal)
FRONT_AIM_LAST = 2.0           # seconds before they are over the drop point
                               # after which they are not aimed again (an order
                               # given over it cuts the unload short)


def follow_front(io, watch, mapdata, st, picture):
    """A drop aimed at Russia's front follows it while it flies: the fight
    moves on in the 15 to 25 s a flight takes (trial 74: the men of the
    third and fourth drops came down where Russia's men had been when the
    Dropships left, 8 to 14 tiles behind them by then). Every
    FRONT_LOOK_EVERY seconds the front is looked for on the turn's own
    picture of the minimap; where the drop point it gives (drop_point) is
    FRONT_MOVED tiles or more from the one they fly to, they are aimed
    again (Unload there), and the flight is reckoned from where they are.
    While they wait for an opening the drop point alone moves with the
    front (no order: they land there when the opening comes). A look
    that finds no front changes nothing: whether Russia's attack has gone
    is the camera's to say (the reflex above). True if aimed again."""
    if not st.drop_front or picture is None or not st.last_go:
        return False
    now = io.now()
    if now - st.front_looked < FRONT_LOOK_EVERY:
        return False
    st.front_looked = now
    if st.cycle == "out" and now >= st.drop_arrive - FRONT_AIM_LAST:
        return False
    russia_noted(st, watch, picture, now)
    point, seen, body, front = battle_point(watch, picture, mapdata, st.last_go[0],
                                            russia_still(st, now),
                                            side_point(mapdata, st.last_go))
    if not seen:
        return False
    qx, qy = point
    far = ((qx - st.drop_at[0]) ** 2 + (qy - st.drop_at[1]) ** 2) ** 0.5
    if far <= FRONT_JUMP:
        st.front_men = front            # (where the camera looks for Russia's men)
    if far < FRONT_MOVED:
        st.front_jump = None
        return False
    if far > FRONT_JUMP:
        # (a battle far from the one they fly to: another battle grown
        # bigger, or a picture torn in the taking, trial 75's recorder
        # had one; believed only when the next look shows it there too)
        seen_before, st.front_jump = st.front_jump, (qx, qy)
        if seen_before is None or (qx - seen_before[0]) ** 2 + \
                (qy - seen_before[1]) ** 2 > FRONT_MOVED ** 2:
            return False
    st.front_jump, st.front_men = None, front
    said = (f"norway: drop {st.drops}: Russia's front has moved {far:.0f} tiles, to "
            f"{qx:.0f}, {qy:.0f} ({seen} of its army's pixels within {FRONT_MEET} "
            f"tiles of his)")
    if st.cycle == "hold":
        st.drop_at, st.drop_home = (qx, qy), body
        st.zone_looked, st.zone_good = -1e9, 0
        io.log(said + ": the drop point moves with it while the Dropships wait")
        return False
    here = where_flying(st, io.now())
    took = unload_flight(io, st, qx, qy)
    clear_modes(io)
    st.drop_key_at = -1e9
    if not took:
        io.log(said + ": the Dropships could not be aimed again ("
               + ("not selected" if took is None else "no Unload") + ")")
        return False
    st.drop_at, st.drop_from, st.drop_sent_at = (qx, qy), here, io.now()
    st.drop_home = body                 # (what lies ahead of the drop now)
    st.drop_arrive = io.now() + ((qx - here[0]) ** 2 + (qy - here[1]) ** 2) ** 0.5 / DROP_SPEED
    st.cycle_at = st.drop_arrive + UNLOAD_TIME
    st.cycle_far = ((qx - DROP_RALLY[0]) ** 2 + (qy - DROP_RALLY[1]) ** 2) ** 0.5
    # (the next look at the zone is at the new point, and what the looks
    # at the old one counted toward a sign counts no more)
    st.zone_looked, st.zone_bad, st.russia_gone = -1e9, 0, 0
    io.log(said + ": the Dropships are aimed there")
    return True


ASHORE_LOOKS = 2               # looks at the landing for our men at the most (a
                               # box takes twelve, and a crowd hides men: one
                               # more look once those ordered have walked off)
ASHORE_AGAIN = 4.0             # seconds between the two looks
ASHORE_BOXES = 8               # boxes in one look at the most (seven Dropships
                               # put down 56 men; a box takes about ten)
ASHORE_NEAR = 4.0              # tiles from the city's place within which the
                               # landing is the city itself: nothing to walk to
ASHORE_REACH = 25              # tiles from the landing within which the nearest
                               # of his on the minimap is gone for instead


ASHORE_FOLLOW = 60             # tiles from the landing within which a battle of
                               # Russia's is gone after when none of his is left
                               # near the men
ASHORE_ON = 6.0                # tiles from the landing that the men at Russia's
                               # battle go on at the least (a proposal: they come
                               # down in among his, and an attack-move onto the
                               # ground they stand on moves nobody: those ordered
                               # must walk off for the next box to take the rest,
                               # ASHORE_LOOKS; men attacking on stop and fight
                               # whatever of his they meet on the way)


def ashore_toward(st, watch, mapdata, picture):
    """Where the men put down attack on to (tile point), read off the
    minimap when they are sent. At Russia's battle (no city: st.ashore[1]
    None) they go on into the enemy (the owner, 12 December 2026): to
    the middle of what the minimap shows of his within ASHORE_REACH
    tiles of the landing; none left there, to the enemy's body at the
    nearest battle of Russia's within ASHORE_FOLLOW (the fight has gone
    on). A drop on an order's city: to that city; if they came down on
    the city itself, to the nearest of his units or buildings within
    ASHORE_REACH. None if there is nowhere to go."""
    import statistics
    (px, py), city = st.ashore[0], st.ashore[1]
    if city is not None and (city[0] - px) ** 2 + (city[1] - py) ** 2 > ASHORE_NEAR ** 2:
        return city
    his = [p for p in his_on_minimap(watch, picture, mapdata)
           if (p[0] - px) ** 2 + (p[1] - py) ** 2 <= ASHORE_REACH ** 2]
    if city is not None:
        return min(his, key=lambda p: ((p[0] - px) ** 2 + (p[1] - py) ** 2, p)) if his else None
    if his:
        to = statistics.median(p[0] for p in his), statistics.median(p[1] for p in his)
        return ashore_on(st, to)
    on = [(f[2], (f[1][0] - px) ** 2 + (f[1][1] - py) ** 2)
          for f in battles(watch, picture, mapdata)]
    on = [f for f in on if f[1] <= ASHORE_FOLLOW ** 2]
    return min(on, key=lambda f: (f[1], f[0]))[0] if on else None


def ashore_on(st, to):
    """The men's goal `to` at Russia's battle; if it is nearer the
    landing than ASHORE_ON tiles (they came down in among his), the point
    ASHORE_ON tiles on from the landing along Russia's line of advance
    (from its foremost men through the landing): on into the enemy,
    never back toward the meeting point. On land."""
    px, py = st.ashore[0]
    if (to[0] - px) ** 2 + (to[1] - py) ** 2 >= ASHORE_ON ** 2 or st.front_men is None:
        return to
    dx, dy = px - st.front_men[0], py - st.front_men[1]
    d = (dx * dx + dy * dy) ** 0.5
    if d < 0.5:
        return to
    on = (px + dx / d * ASHORE_ON, py + dy / d * ASHORE_ON)
    return on if on_land(*on) else to


def ashore_step(io, st, watch, mapdata, picture):
    """The men a drop put down are sent on, attacking, toward the enemy
    (the owner, 11 December 2026, after trial 74: the men of all three
    drops stood where they were put until the game ended; the strong
    players attack-move theirs 2 to 15 tiles on within some 8 s of the
    unload). They are on no key: the landing is looked at, our men are
    boxed where they are seen (as the call to the field does), of each
    box only those who fight on foot are kept, and those attack-move
    (A and a click on the minimap) to ashore_toward. Once when the
    Dropships are sent home, and once more ASHORE_AGAIN seconds on if
    that look left men unordered (a full box, more boxes than one look
    draws, or none seen yet)."""
    (px, py), _, _, looks = st.ashore
    to = ashore_toward(st, watch, mapdata, picture)
    if to is None:
        io.log(f"norway: the men put down at {px:.0f}, {py:.0f} stay there: "
               + ("none of his shows near on the minimap, and no battle of Russia's"
                  if st.ashore[1] is None else
                  "they are on the city, and none of his shows near on the minimap"))
        st.ashore = None
        return 0
    clear_modes(io)
    view = look(io, px, py)
    pic = io.shot("ashore", keep=False)
    if window_closed(io, pic, st):
        pic = io.shot("ashore", keep=False)
    men = our_men(st, pic, view)
    boxes = boxes_for(men)
    sent, more = 0, len(boxes) > ASHORE_BOXES or not men
    for box in boxes[:ASHORE_BOXES]:
        shown = boxed(io, box)
        more = more or live.frames_shown(shown) >= KEY_HOLDS
        n, _ = take_boarders(io, alone=True, pic=shown)
        if n:
            io.key("a")                 # (attack-move, the target on the minimap
            io.sleep(0.04)              # as the Unload's was)
            io.click(*live.mm_point(*to))
            io.sleep(0.04)
            sent += n
    clear_modes(io)
    io.log(f"norway: the men put down at {px:.0f}, {py:.0f}: {len(men)} of ours seen "
           f"there, {sent} sent on, attacking, toward {to[0]:.0f}, {to[1]:.0f}")
    st.ashore = [st.ashore[0], st.ashore[1], io.now() + ASHORE_AGAIN, looks - 1] \
        if more and looks > 1 else None
    return sent


def drop_reflex_step(io, watch, mapdata, st, picture):
    """The drop's reflexes, once a turn of the main loop while the
    Dropships fly out (until they should be over the drop point) or wait
    for an opening. First, every DROP_LOOK_EVERY seconds, a look at the
    drop zone with the camera (zone_look): the signs about the zone are
    read off that look only, each look once (none in a turn without
    one); none once the Dropships are over the drop point."""
    if st.cycle == "with":
        # (over Russia's army: its front looked for, its march followed;
        # of the reflexes only the Dropships lost can speak, there is no
        # drop zone yet)
        if not with_step(io, watch, mapdata, st, picture) and st.cycle == "with":
            now = io.now()
            look = types.SimpleNamespace(at=now, now=now, watch=watch, picture=picture,
                                         his=(), zone=None, flying=True)
            return drop_reflexes(io, st, mapdata).check(look)
        return None
    if st.cycle not in ("out", "hold") or st.drop_at is None:
        return None
    follow_front(io, watch, mapdata, st, picture)
    arrive = st.drop_arrive if st.drop_arrive > 0 else st.cycle_at - UNLOAD_TIME
    now = io.now()
    zone = None
    if (st.cycle == "hold" or now < arrive) and now - st.zone_looked >= DROP_LOOK_EVERY:
        st.zone_looked = now
        zone = zone_look(io, st, mapdata, st.drop_at)
        if zone is not None:
            st.zone_look = zone
            st.russia_most = max(st.russia_most, drop_allies(st.last_go, zone))
            new = [w for w in (getattr(zone, "unread", None) or ()) if w not in st.unread_said]
            if new:
                st.unread_said.update(new)
                io.log(f"norway: drop {st.drops}: near the drop point the minimap shows "
                       + ", ".join(f"{w} colour" for w in new)
                       + ": their men are not read on the screen, and not counted")
    now = io.now()
    look = types.SimpleNamespace(
        at=zone.at if zone is not None else
        st.picture_at if 0 <= now - st.picture_at <= 5 else now,
        now=now, watch=watch, picture=picture, his=(), zone=zone,
        flying=st.cycle == "out" and now < arrive)
    return drop_reflexes(io, st, mapdata).check(look)


def cycle_step(io, watch, mapdata, st, picture):
    """One step of the cycle's flying: out on the word, home after the
    unload, then loading again."""
    now = io.now()
    russia_noted(st, watch, picture, now)
    if st.ashore is not None and now >= st.ashore[2]:
        ashore_step(io, st, watch, mapdata, picture)
    if st.drop_key is None or not st.drop_count:
        return
    if st.cycle == "home":
        # (those found full: more than stayed at home when the others flew.
        # Trial 74: seven flew and unloaded; of the three left at the field
        # with 14 men sent aboard just before, two were found full after,
        # and that was taken for a drop that had not unloaded: one more
        # Dropship went out "again")
        # (merged, 11 December 2026: those that stayed are known by their
        # tiles at the field where the loading saw them, st.home_given, and
        # are not counted at all; only for those it did not see there is
        # the count raised. Raised by every one that stayed, an order that
        # went with eight of twelve could never be made again)
        unknown = max(0, st.drop_stayed - st.home_known)
        if st.go is None and st.came_full >= CAME_FULL + unknown and st.last_go and \
                not st.redrop and not st.turned_back and \
                (st.last_go[2] != "oslo" or oslo_attacked(st) and not oslo_kept_out(st, now)):
            # (trial 70: the nine came home with every man still aboard;
            # not those that came home with their men on purpose; for Oslo,
            # not while his Battleships are there with none of our allies)
            st.redrop = True
            st.go = (st.last_go[0], now, "again")
            io.log(f"norway: the Dropships came home still loaded: the last "
                   f"drop did not unload; they go again for {st.last_go[0]}")
        if st.go is None:
            return
        city, when, why = st.go
        if now - when > GO_STALE:
            if st.front_waited == st.go:
                io.log(f"norway: the word for {city} lapses: Russia's army was not "
                       f"seen on the minimap in {GO_STALE} s; nobody flew")
            st.go = None
            return
        if why == "again" and oslo_filling(st, now):
            # (the Dropships are filled for Oslo: a drop made again waits,
            # and lapses if it is old. An ally's word does not wait: the
            # owner, 5 December 2026, "Russia word should go first";
            # until then every word waited here and was set aside.
            # word_waiting, _oslo_drop)
            if st.go_held != st.go:
                st.go_held = st.go
                io.log(f"norway: the drop made again for {city} waits: the "
                       f"Dropships are filled for Oslo")
            return
        # an ally's order at once; Russia's "gone east" a little later, so
        # its hit is on its way. With whoever is aboard by then: the count
        # of full Dropships is not waited for (trial 69: the bot's count
        # stood at none, and three orders in a row were not carried out)
        if now - when < (0 if why in AT_ONCE else GO_DELAY) or \
                now - st.go_tried < GO_RETRY:
            return
        if not (st.sent_full or st.drop_full or st.men_aboard):
            return                      # nobody has boarded yet: it waits
        fewest = fewest_to_go(st, why)
        if st.drop_count < fewest:
            # (an answer: the Dropships did not come back. The word waits,
            # and meanwhile the work at home goes on: go_ready says no, so
            # more are made, counted on the key and loaded)
            st.go_tried = now
            if st.go_held != st.go:
                st.go_held = st.go
                io.log(f"norway: the word for {city} stands, but only "
                       f"{st.drop_count} Dropships are on the key: it waits "
                       f"for {fewest} (the Dropships did not come back)")
            return
        st.go_tried = now
        sent = launch(io, watch, mapdata, st, picture)
        if sent is None:
            # (Russia's word, and no army of its seen: looked for again
            # shortly, with no input spent; the work at home goes on)
            st.go_tried = now - GO_RETRY + FRONT_RETRY
            if st.front_waited != st.go:
                st.front_waited = st.go
                io.log(f"norway: the word for {city} waits: Russia's army is not "
                       f"seen on the minimap yet (the Dropships fly with it)")
        elif not sent:
            io.log(f"norway: the word for {city} stands, but nobody is "
                   f"aboard a Dropship yet")
    elif st.cycle == "out" and now >= st.cycle_at:
        # (every Dropship on the drop key, those that flew among them; only
        # if the panel shows Dropships alone: a key that holds none leaves
        # the old selection, which is not to be sent to Finland)
        if dropships_on_key(io, st, st.drop_key, "drop-home"):
            io.click(*live.mm_point(*DROP_RALLY), button="right")
            io.sleep(0.05)
        st.cycle, st.cycle_at = "back", now + st.cycle_far / DROP_SPEED
        io.log("norway: the Dropships fly home to Finland")
        # (the men are down and the Dropships sent home: the men attack on,
        # toward the enemy; the owner, 11 December 2026. Not at Oslo, where
        # they came down under his Battleships and fight where they stand)
        if st.drop_at is not None and st.last_go and st.last_go[2] != "oslo":
            st.ashore = [st.drop_at, None if st.at_front else st.drop_home, io.now(),
                         ASHORE_LOOKS]
            ashore_step(io, st, watch, mapdata, picture)
    elif st.cycle == "with" and now >= st.cycle_at:
        # Russia's army did not meet his while the word stood: home with
        # the men aboard (and not sent again for this word)
        if turn_home(io, st, "") is None:
            st.cycle_at = now + DROP_COUNT_EVERY    # (tried again shortly)
            return
        io.log(f"norway: drop {st.drops}: Russia's army was not seen meeting his in "
               f"{GO_STALE} s of its word: the Dropships fly home to Finland with "
               f"the men aboard")
    elif st.cycle == "hold" and now >= st.cycle_at:
        # no opening while they waited: home with the men aboard (and not
        # sent again for this word: the next word is the next opening)
        if turn_home(io, st, "") is None:
            st.cycle_at = now + DROP_COUNT_EVERY    # (tried again shortly)
            return
        io.log(f"norway: no opening at the drop zone in {DROP_WAIT_MOST} s: "
               f"the Dropships fly home to Finland with the men aboard")
    elif st.cycle == "back" and now >= st.cycle_at:
        # home: counted again (some may be lost), repaired, loaded again
        st.cycle = "home"
        st.drop_full, st.field_ship = set(), None
        st.sent_full, st.load_memory = 0, []
        st.men_aboard = False
        # (those that stood at the field with room when the others flew
        # stayed there, men sent into some of them: found full now, they
        # are not Dropships that came home loaded. came_full)
        st.home_given = list(st.field_seats) if st.drop_stayed else []
        st.home_known = len(st.home_given)  # (of those that stayed: known by tile)
        st.field_seats = {}
        st.load_idle = 0
        st.drop_skip = set()
        st.drop_boardable, st.drop_stage = True, "making"
        st.drop_next = now
        st.repair_i = 0
        st.home_at, st.came_full = now, 0
        io.log("norway: the Dropships are home: repairs, and loading again")


def train_marines(io, mapdata, st, picture, t0):
    """Marines at the Barracks, as the money allows; enough is kept to
    replace the Dropships that are missing (the owner)."""
    now = io.now()
    if "Barracks" not in st.landed or "Barracks" not in st.at or \
            now - st.trained_at < TRAIN_EVERY or \
            game_seconds(io, st, t0) < TAX_AT:
        return 0
    if st.rebuild and rebuild_holds(st, game_seconds(io, st, t0)):
        return 0                        # (a rebuild has the money's first call)
    st.trained_at = now
    from eyes import numbers
    money = numbers.read_minerals(picture) if picture is not None else None
    if money is None:
        return 0
    # (the Dropships come first: before there are enough, and after any
    # were lost, their price is kept back, for three at a time at most)
    # (none kept while the Starport cannot land, or once it is lost: an
    # answer of the table)
    missing = 0 if st.no_dropship_budget or st.starport_lost else \
        max(0, DROPSHIPS - st.drop_count)
    spare = money - min(missing, 3) * DROPSHIP_COST
    # (trial 75: when the supply is the block, a depot's price comes
    # before marines, and no marine is ordered that the supply has no
    # room for: they only fill the Barracks' queue)
    spare -= supply_wanted(st) * DEPOT_COST
    _, supply = board_reads(st)
    room = TRAIN_BATCH if supply is None else max(0, supply[1] - supply[0])
    n = min(TRAIN_BATCH, int(spare // MARINE_COST), room)
    if n < 1:
        return 0
    bx, by = st.at["Barracks"]
    clear_modes(io)
    view = look(io, bx, by)
    io.click(*on_view(bx, by, view))
    io.sleep(0.12)
    if not building_shown(io, 0.12, ANSWERED):
        if queue_full(io, st, "Barracks", "marines-full"):
            return 0
        building_missed(io, st, "Barracks", "marines-miss")
        return 0
    st.no_building["Barracks"] = 0
    if not st.barracks_rally:
        io.key("r")                     # new men walk to the loading field
        io.sleep(0.1)
        io.click(*live.mm_point(*(st.camp_home or HOME_FIELD)))
        io.sleep(0.08)
        st.barracks_rally = True
    for _ in range(n):
        io.key("m")
        io.sleep(0.06)
    leave_building(io, st)              # (an Esc on it would cancel them)
    st.marines += n
    if st.marines == n or st.marines % 25 < n:
        io.log(f"norway: marines ordered at the Barracks ({st.marines} so "
               f"far; {money} minerals)")
    st.drop_boardable = True            # men to load are coming
    return n


DROP_REPAIR_LOOK = 10          # seconds between looks at a Dropship in repair
DROP_REPAIR_TRIES = 6          # looks before it goes back as it is


def repair_dropships(io, st):
    """The SCVs repair the Dropships at home (the owner, trial 65): first
    which one needs it is read off the Dropships' key, a damaged unit's
    small picture being yellow or red instead of green; that one is
    flown aside from the group to the repair spot, the SCVs are told to
    repair it (R and a click on its body), and when its picture is green
    again it flies back."""
    now = io.now()
    if st.cycle != "home" or not st.drop_count or not st.scv_count or \
            not st.depots_ordered or now < st.repair_at:
        return
    st.repair_at = now + DROP_REPAIR_EVERY
    if not st.scvs_home:
        # the depots are done: the SCVs walk to beside the repair spot
        if scvs_held(io, st) or depots_open(st):
            return                      # (not while one of them builds, nor
                                        # before every depot is seen finished)
        if call_scvs(io, st):
            io.click(*live.mm_point(*SCV_WAIT), button="right")
            io.sleep(0.05)
            st.scvs_home = True
            st.repair_at = now + 35     # (the walk from Arkhangelsk)
            io.log("norway: the SCVs walk to the repair spot by the Dropships")
        return
    clear_modes(io)
    # (the Dropships' key, read once the panel shows what it gave, as every
    # key is: read a fixed 0.2 s after it, the small pictures of whoever
    # was selected before were looked at for damage as the Dropships'.
    # Found with trial 72's change: a building is now left by the army's
    # key or a box, no longer by pressing the Dropships' key as well)
    pic, _ = key_seen(io, st.drop_key, "dropships",
                      lambda p: dropships_counted(p) > 0)
    if not live.move_shown(pic):
        return
    n = live.frames_shown(pic)
    if n >= 2 and not dropships_counted(pic):
        return                          # (not the Dropships' pictures)
    hurt = live.frames_hurt(pic, n) if n >= 2 else []
    if st.repair_ship is None:
        hurt = [i for i in hurt if i != st.field_ship]
        if not hurt:
            st.repair_at = now + DROP_REPAIR_LOOK
            return
        i = hurt[0]
        frame_click(io, i, n)               # that one alone, aside
        io.click(*live.mm_point(*REPAIR_SPOT), button="right")
        io.sleep(0.05)
        st.repair_ship, st.repair_stage, st.repair_tries = i, "flying", 0
        st.repair_at = now + FIELD_FLIGHT
        io.log(f"norway: Dropship {i + 1} of {n} is damaged: flown aside to "
               f"be repaired")
        return
    i = st.repair_ship
    if st.repair_stage == "repairing" and \
            (i not in hurt or st.repair_tries >= DROP_REPAIR_TRIES or i >= n):
        if i < n:
            frame_click(io, i, n)
            io.click(*live.mm_point(*DROP_RALLY), button="right")
            io.sleep(0.05)
        io.log(f"norway: Dropship {i + 1} "
               + ("is whole again" if i not in hurt else "was not mended in time")
               + ": back to the others")
        st.repair_ship, st.repair_stage = None, None
        return
    if i >= n:
        st.repair_ship, st.repair_stage = None, None
        return
    if scvs_held(io, st) or depots_open(st):
        return                          # (it waits aside: one SCV builds)
    frame_click(io, i, n)
    at, _, _ = ship_seen(io)            # (where it is seen, not assumed)
    io.key(SCV_KEY)
    io.sleep(0.12)
    if live.move_shown(io.card()):
        io.key("r")
        io.sleep(0.1)
        io.click(int(at[0]), int(at[1]) + AIMS[st.repair_tries % len(AIMS)][1])
        io.sleep(0.1)
        clear_modes(io)
        if st.repair_stage != "repairing":
            st.repairs += 1
            io.log(f"norway: the SCVs repair Dropship {i + 1}")
    st.repair_stage = "repairing"
    st.repair_tries += 1
    st.repair_at = now + DROP_REPAIR_LOOK


def selected(io):
    """How many units are selected now (0 if it cannot be read)."""
    try:
        return live.selected_count(io.shot("count", keep=False))
    except Exception:
        return 0


def army_selected(io):
    """A box meant for an army key: the SCVs and the Dropship in it are
    taken out of the selection first (trials 51 to 59: the box round the
    Command Center put the new SCVs on key 2, and the one round the
    Dropship took it off its way to Shetland). How many units are left
    selected for the key (0: none)."""
    try:
        pic = io.shot("count", keep=False)
        n = live.frames_shown(pic)
    except Exception:
        return selected(io) or 1
    if n < 2:                           # one unit alone: an SCV (it has the
        try:                            # Build button) or the Dropship (it
            return 0 if live.scv_selected(pic) or \
                not live.attack_shown(pic) else 1   # has no Attack) is not
        except Exception:               # for the army
            return 1
    left, changed = army_only(io, pic, n)
    if changed:
        io.log(f"norway: {n - left} SCV/Dropship taken out of an army box "
               f"({left} marines left in it)")
    return left


DENMARK = (80, 60, 95, 75)      # tiles: Denmark's marines stay out of it


def in_denmark(x, y):
    l, t, r, b = DENMARK
    return l <= x / T < r and t <= y / T < b


def start_groups(mapdata):
    """Norway's starting troops by the map (trial 45: men beside a bunker
    are hidden on the minimap by the building, so Sweden's (105, 66) and
    Kiruna's (141, 8) were never boxed): grouped into screen-sized
    patches of ground, the biggest first. Map pixels."""
    from collections import defaultdict
    cells = defaultdict(list)
    for x, y in mapdata["slots"][SLOT]["units"]:
        if in_denmark(x, y):
            continue                    # left at home (the owner, trial 51)
        cells[(x // (GROUP_W * T), y // (GROUP_H * T))].append((x, y))
    return sorted(cells.values(), key=len, reverse=True)


def box_start_group(io, pts):
    """Box the ground round some starting troops (the camera on them).
    True if the game shows units selected."""
    # (with the exact view. Trials 60 and 61: drawn with the Russia bot's
    # camera the boxes lay two tiles too high; the one for Sweden's four
    # men at 104, 66 covered rows 61.5 to 65.6 and held nobody, twice, and
    # one man at 103, 15 was missed the same way)
    xs, ys = [p[0] / T for p in pts], [p[1] / T for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    view = look(io, cx, cy, wait=0.2)
    a = on_view(min(xs) - 2, min(ys) - 2, view)
    z = on_view(max(xs) + 2, max(ys) + 2, view)
    box = box_within(a, z)
    if box[2] - box[0] < 30 or box[3] - box[1] < 30:
        return False
    io.drag(*box)
    io.sleep(0.08)
    return live.units_selected(io.card())


def key_army(io, watch, mapdata, st, picture):
    """Every starting trooper on the army keys, 1 to 5 (the repository
    owner's way): box after box, each added to the key with Shift until
    it holds a dozen (trial 41: one box a key left most of the army
    unkeyed). How many each key holds goes to the log."""
    ours = watch.units(picture)
    l, t, r, b = ARMY_AREA
    mine = {p for p in ours
            if l <= live.from_drawn(*p)[0] / T < r
            and t <= live.from_drawn(*p)[1] / T < b
            and not in_denmark(*live.from_drawn(*p))}
    st.army_px = len(mine)
    groups = sorted((g for g in live.clusters(mine, 6, 6) if len(g) >= 3),
                    key=len, reverse=True)
    # one from each place first (Oslo, Sweden, Narvik, the partisans,
    # Kiruna), so no place is left out when the boxes run short
    firsts, rest, seen = [], [], set()
    for g in groups:
        x, y = live.from_drawn(*g[0])
        where = (int(x // (12 * T)), int(y // (12 * T)))
        (rest if where in seen else firsts).append(g)
        seen.add(where)
    groups = (firsts + rest)[:ARMY_BOXES]
    held = {}                           # key -> men on it
    # first every place where troops start, from the map (none missed),
    # then whatever the minimap shows besides, while boxes are left
    jobs = [("map", g) for g in start_groups(mapdata)] + \
        [("minimap", g) for g in groups]
    for kind, group in jobs[:ARMY_BOXES]:
        ok = box_start_group(io, group) if kind == "map" else \
            trial.select_group(io, group, st, watch, margin=60)
        if not ok:
            continue
        n = army_selected(io)
        if not n:
            continue                    # nothing for the army in this box
        key = next((k for k in st.army_keys if held[k] + n <= 12), None)
        if key is None:
            if len(st.army_keys) >= len(ARMY_KEYS):
                break
            key = ARMY_KEYS[len(st.army_keys)]
            st.army_keys.append(key)
            held[key] = 0
            io.combo("ctrl", key)
        else:
            io.combo("shift", key)
        io.sleep(0.04)
        # and off to Kiruna at once, while the rest are keyed (the owner,
        # trial 48)
        kx, ky = ARMY_STAGES[0][0]
        io.click(*live.minimap_point(kx * T, ky * T), button="right")
        io.sleep(0.03)
        held[key] += n
    st.army_held = held
    io.log("norway: the army on keys " + (", ".join(
        f"{k}: {held[k]}" for k in st.army_keys) or "(none)") + " men")
    return len(st.army_keys)


def army_counts(io, st):
    """Men left on each army key, pressed one by one."""
    out = {}
    for key in st.army_keys:
        io.key(key)
        io.sleep(0.15)                  # (0.06 read 0 while they lived)
        out[key] = selected(io)
    return out


def army_at(watch, picture, xy, reach=10):
    """Our minimap pixels near a map point."""
    return len(trial.near(watch.units(picture), xy, reach))


def order_army(io, st, xy, attack=True):
    """Every army key: an attack-move (or a move) to a map point."""
    for key in st.army_keys:
        io.key(key)
        io.sleep(0.05)
        if attack:
            trial.attack_move(io, *xy)
        else:
            io.click(*live.minimap_point(*xy), button="right")
            io.sleep(0.04)
    return len(st.army_keys)


def army_into_finland(io, watch, mapdata, st, picture):
    """The stages in turn (Kiruna, the Finland spot, Factory 10,
    Helsinki), one order a key each; then every CLEAN_EVERY seconds an
    attack-move at the biggest red that is left in Finland."""
    now = io.now()
    if st.stage < len(ARMY_STAGES):
        xy, attack, wait = ARMY_STAGES[st.stage]
        if st.finland_again_at is not None:
            attack = True               # (a retake: Germany's men are out in the
                                        # open from 1:07, and a plain move walks
                                        # past them under their fire; trial 72)
        if now - st.stage_at < wait:
            return 0
        # (trial 42: waiting for most of the army at Kiruna held the
        # attack back 45 s; the owner attacked 5 s after the gather order
        # and the stragglers caught up)
        st.stage, st.stage_at = st.stage + 1, now
        if st.stage == BARRACKS_IN_AT and "Barracks" in st.lifted and \
                not st.barracks_in:
            # the Barracks flies in over Finland now (the owner, trial 46:
            # much sooner; it floats slowly, ~20 s across, and must be
            # over Helsinki and Factory 10 before 3:25)
            st.barracks_in = True
            hx, hy = heavy_industry(mapdata)
            io.key(KEYS["Barracks"])
            io.sleep(0.05)
            io.click(*live.minimap_point(*BARRACKS_NEAR),
                     button="right")
            io.sleep(0.05)
            io.log("norway: the Barracks flies in over Finland (by the Heavy "
                   "Industry)")
        n = order_army(io, st, (xy[0] * T, xy[1] * T), attack)
        io.log(f"norway: the army {'attacks at' if attack else 'moves to'} "
               f"{trial.place_name(mapdata, xy[0] * T, xy[1] * T)} "
               f"({xy[0]}, {xy[1]})")
        finland_picture(io, mapdata, f"stage{st.stage}")
        return n
    if now - st.last_clean < CLEAN_EVERY:
        return 0
    st.last_clean = now
    n = clear_buildings(io, watch, mapdata, st, picture)
    if n is not None:
        return n
    red = finland_red(watch, picture)
    if not red:
        return 0
    if st.finland_again_at is not None and not keys_with_men(io, st):
        return 0                        # (a retake: nobody is left on the keys)
    body = max(live.clusters(red, 4, 4), key=len)
    xy = live.from_drawn(sum(p[0] for p in body) / len(body),
                         sum(p[1] for p in body) / len(body))
    counts = army_counts(io, st)
    ours = trial.near(watch.units(picture), xy, 14)
    army_xy = live.from_drawn(sum(p[0] for p in ours) / len(ours),
                              sum(p[1] for p in ours) / len(ours)) \
        if ours else None
    n = attack_on_screen(io, st, xy, army_xy)
    if not n:
        n = order_army(io, st, xy)
    io.log(f"norway: {len(red)} red pixels left in Finland; the army "
           f"({sum(counts.values())} men on the keys) attacks the biggest, by "
           f"{trial.place_name(mapdata, *xy)} ({int(xy[0] // T)}, {int(xy[1] // T)})")
    finland_picture(io, mapdata, "clean")
    return n


def german_buildings(mapdata):
    """Germany's buildings in Finland by the map: depots, the Barracks,
    bunkers and the missile turrets (the owner, trial 45: the turrets
    too must be gone by 3:25). Map pixels with their kind."""
    l, t, r, b = FINLAND
    return [(bd["type"], bd["x"], bd["y"]) for bd in mapdata["slots"]["0"]["buildings"]
            if l <= bd["x"] / T < r and t <= bd["y"] / T < b]


GONE_LEAST = 8                 # red screen pixels round a building: still there
GONE_REACH = 2                 # minimap pixels round a building looked at for red
BUILDING_REACH = 55            # screen pixels round its middle looked at


def red_near(picture, sx, sy, reach=BUILDING_REACH):
    m = trial.enemy_mask(picture)
    l, t = live.GAME_AREA[:2]
    y0, x0 = max(0, int(sy - t - reach)), max(0, int(sx - l - reach))
    return int(m[y0:int(sy - t + reach), x0:int(sx - l + reach)].sum())


CHAIN_REFRESH = 6              # seconds before the same chain of attacks is given again
CHAIN_LONGEST = 4              # buildings a chain holds: the four turrets (trial 49: five a key, four
                               # keys, took 6 s to give)
FIRST_KINDS = ("Bunker", "Missile Turret")   # the owner: bunkers, then at once
                               # every turret, before anything else


def clear_buildings(io, watch, mapdata, st, picture):
    """Germany's buildings in Finland, all of them in one go: every army
    key attack-moves on the nearest, then (Shift) the next nearest from
    there, and so on, so the army goes on from one to the next by itself
    (trial 48: one order at a time, the army stood 6 to 13 s between
    buildings while the bot did other things). A building is crossed off
    once the minimap shows no red on it. The chain is given again when
    the first of it is gone, or every CHAIN_REFRESH seconds. Returns the
    orders given, or None once none is left."""
    if st.targets is None:
        st.targets = german_buildings(mapdata)
    left = []
    for kind, x, y in st.targets:
        try:
            on_map = len(trial.near(watch.others(picture, RED), (x, y),
                                    GONE_REACH))
        except Exception:
            on_map = 1
        if on_map == 0:
            io.log(f"norway: Germany's {kind} at {x // T}, {y // T} is gone")
        else:
            left.append((kind, x, y))
    st.targets = left
    if not any(k == "Bunker" for k, x, y in left) and st.barracks_in and \
            not st.barracks_over:
        # the bunkers are down: the Barracks moves over (139, 33) at once
        st.barracks_over = True
        io.key(KEYS["Barracks"])
        io.sleep(0.05)
        io.click(*live.minimap_point(*BARRACKS_SPOT), button="right")
        io.sleep(0.05)
        io.log("norway: the bunkers are down: the Barracks moves over "
               f"{BARRACKS_SPOT[0] // T}, {BARRACKS_SPOT[1] // T}")
    if not left:
        return None
    ours = trial.near(watch.units(picture), heavy_industry(mapdata), 16)
    ax, ay = live.from_drawn(sum(p[0] for p in ours) / len(ours),
                             sum(p[1] for p in ours) / len(ours)) \
        if ours else heavy_industry(mapdata)
    first = [b for b in left if b[0] in FIRST_KINDS]
    todo = first or list(left)
    chain, here = [], (ax, ay)
    while todo and len(chain) < CHAIN_LONGEST:   # the nearest from where it stands
        nxt = min(todo, key=lambda b: (b[1] - here[0]) ** 2 + (b[2] - here[1]) ** 2)
        todo.remove(nxt)
        chain.append(nxt)
        here = nxt[1:]
    if st.chain and st.chain[0] == chain[0] and \
            io.now() - st.chain_at < CHAIN_REFRESH:
        return 0                        # still on its way along the chain
    if st.finland_again_at is not None and not keys_with_men(io, st):
        return 0                        # (a retake: only keys that show men are
                                        # ordered, and none does; trial 72: for
                                        # 100 s the chain went to keys that held
                                        # nobody)
    st.chain, st.chain_at = chain, io.now()
    # with the bunkers down nothing there shoots back at men on foot: the
    # keys share the turrets out, each starting on a different one, so they
    # fall together (the owner, trial 51: all of Finland by about 63 s, or
    # the German army comes); while a bunker stands, all on the same one
    split = not any(k == "Bunker" for k, x, y in left)
    # Every key gets its first target before any key gets the rest
    # (trial 61: a key's whole chain took 1.2 s to give, so the second
    # and third keys set off for the bunker 1.2 and 2.4 s after the
    # first, and the army went in piece by piece)
    for queued in (False, True):
        for n, key in enumerate(st.army_keys):
            # (two groups, the keys taking turns: trial 52, one turret a
            # key left the smallest key alone on the farthest turret till
            # 69 s)
            start = (n % 2) * (len(chain) // 2) if split else 0
            mine = chain[start:] + chain[:start]
            if queued and len(mine) < 2:
                continue
            io.key(key)
            io.sleep(0.05)
            for i, (kind, x, y) in enumerate(mine):
                point = live.minimap_point(x, y)
                if i == 0 and not queued:
                    io.key("a")
                    io.sleep(0.03)
                    io.click(*point)
                elif i and queued:
                    io.combo("shift", "a")
                    io.sleep(0.03)
                    io.click_with("shift", *point)
                io.sleep(0.03)
    io.log("norway: the army attacks Germany's buildings in turn: " + ", ".join(
        f"{k} {x // T},{y // T}" for k, x, y in chain))
    return len(st.army_keys)


def attack_on_screen(io, st, xy, army_xy=None):
    """The camera on the red that is left: each army key attacks one of
    the red buildings seen there (A, then a click on it), the keys shared
    out over them, as the repository owner did (trial 40). Returns the
    orders given (0 if no red shows on the screen)."""
    cam = trial.look_at(io, *trial.centred(*xy), wait=0.25)
    pic = io.shot("finland-red", keep=False)
    try:
        spots = [(x, y) for n, x, y in trial.patches(trial.enemy_mask(pic))
                 if n >= trial.CELL_LEAST]
    except Exception:
        return 0
    if not spots:
        return 0
    sx, sy = live.on_screen(*xy, cam)
    # the army together on one building at a time (trial 43: shared out
    # over several, it was cut down piece by piece; the owner kept it
    # together): the red nearest our own men on the screen
    # (where our men are comes from the minimap: the screen check for our
    # own colour is Russia's brown, not Norway's orange)
    ox, oy = live.on_screen(*army_xy, cam) if army_xy else (sx, sy)
    spots.sort(key=lambda p: (p[0] - ox) ** 2 + (p[1] - oy) ** 2)
    for key in st.army_keys:
        x, y = spots[0]
        io.key(key)
        io.sleep(0.05)
        io.key("a")
        io.sleep(0.04)
        io.click(x, y)
        io.sleep(0.05)
    return len(st.army_keys)


def finland_picture(io, mapdata, label):
    """A picture of Finland kept for the log (what the army is doing)."""
    x, y = heavy_industry(mapdata)
    trial.look_at(io, *trial.centred(x - 3 * T, y), wait=0.3)
    io.shot("finland-" + label)


def finland_red(watch, picture):
    """Red (Germany) minimap pixels in Finland."""
    l, t, r, b = FINLAND
    return {p for p in watch.others(picture, RED)
            if l <= live.from_drawn(*p)[0] / T < r
            and t <= live.from_drawn(*p)[1] / T < b}


def clear_landing(io, watch, mapdata, st, picture):
    """Our men standing where the Barracks lands step aside first."""
    x, y = BARRACKS_SPOT
    there = trial.near(watch.units(picture), (x, y), 6)
    moved = 0
    for group in live.clusters(there, 4, 4)[:4]:
        if trial.select_group(io, group, st, watch, margin=45):
            io.click(*live.minimap_point(x + OUT_OF_WAY * T, y - OUT_OF_WAY * T),
                     button="right")
            io.sleep(0.05)
            moved += 1
    return moved


PORT_DOWN = 5                  # seconds after the landing click before looking
PORT_GIVE_UP = 30              # seconds: not down by then, it is tried again


def try_land_port(io, st):
    """Ours held over Russia's Starport's spot in Land mode: with the light
    green box showing (Russia's is gone), it is put on the box and clicked
    once. "clicked", "red" (box seen, something of ours in the way) or
    "none" (no box: Russia's still stands, or ours is not in the air)."""
    key = KEYS["Starport"]
    clear_modes(io)
    io.key(key)
    io.sleep(0.15)
    if not live.move_shown(io.card()):
        return "none"
    x, y = PORT_MOUSE[0] * T + T // 2, PORT_MOUSE[1] * T + T // 2
    cam = trial.look_at(io, *trial.centred(x, y), wait=0.25)
    sx, sy = live.on_screen(x, y, cam)
    io.click(*LAND_BUTTON)
    io.sleep(0.15)
    if getattr(io, "hover", None) is None:       # tests: no eyes
        io.click(sx, sy)
        st.land_tried.add("Starport")
        return "clicked"
    spot = port_spot(io, sx, sy, quiet=True)
    if spot is None or spot == "red":
        clear_modes(io)
        return "none" if spot is None else "red"
    io.click(*spot)                     # once; no Esc after (it is landing)
    st.land_tried.add("Starport")
    io.log("norway: Starport landing on the light green box (one click)")
    return "clicked"


def russia_port_gone(io, st, port):
    """True once Russia's Starport is destroyed, seen without pressing
    Land: ours (in the air, on its key) is selected, then Russia's spot is
    clicked. If Russia's stands, the click selects it (a card with no
    buttons); if it is gone, ours stays selected (Move shows). Without
    eyes (tests): True."""
    if getattr(io, "hover", None) is None:
        return True
    clear_modes(io)
    io.key(KEYS["Starport"])
    io.sleep(0.15)
    if not live.move_shown(io.card()):
        return False
    # (the exact view: Russia's Starport itself is clicked, not the ground
    # two tiles above it)
    tx, ty = port["x"] / T, port["y"] / T
    view = look(io, tx, ty)
    io.click(*on_view(tx, ty, view))
    io.sleep(0.2)
    return live.move_shown(io.card())   # still ours: nothing stands there


def attack_russian_starport(io, watch, mapdata, st, picture):
    """Right after Finland: every army key attacks Russia's Starport at
    Murmansk (A, then a click on it), as the repository owner did."""
    port = russia_starport(mapdata)
    if not st.army_keys:
        return 0
    cam = trial.look_at(io, *trial.centred(port["x"], port["y"]), wait=0.2)
    sx, sy = live.on_screen(port["x"], port["y"], cam)
    for key in st.army_keys:
        io.key(key)
        io.sleep(0.05)
        io.key("a")
        io.sleep(0.04)
        io.click(sx, sy)
        io.sleep(0.05)
    return len(st.army_keys)


def army_slack(io, st):
    """Seconds until the army's next order is due: time the bot may spend
    elsewhere without holding the attack on Finland back."""
    if st.finland_clear:
        return 99.0
    due = st.last_look + LOOK_EVERY
    if st.stage < len(ARMY_STAGES):
        due = max(due, st.stage_at + ARMY_STAGES[st.stage][2])
    return due - io.now()


def opening(io, watch, mapdata, st, first):
    """The whole opening, in the owner's order, until the Barracks and the
    Starport are down or OPENING_TIME is up. Its steps are jobs
    (bot/jobs.py, phase 2 of docs/adaptive-plan.md): the five before the
    loop once each, then pass after pass every job of the loop in the
    order its blocks had, each with its test and its body as they were."""
    t0 = io.now()
    io = OffEdge(io)                    # (the cursor never left at the screen's edge)
    io = NoCancel(io, st)               # (no Esc while a new building may be selected)
    ctx = types.SimpleNamespace(io=io, watch=watch, mapdata=mapdata, st=st,
                                t0=t0, first=first, picture=first,
                                port=russia_starport(mapdata))
    st.jobs = norway_jobs(io, st)
    st.jobs.begin(ctx)
    while io.now() - t0 < OPENING_TIME:
        picture = io.shot("watch", keep=False)
        st.picture_at = io.now()        # (a reflex's time is from its look)
        if window_closed(io, picture, st):
            continue
        if st.clock is not None:
            st.clock.update(picture)
        ctx.picture = picture
        st.jobs.one_pass(ctx)
        if opening_over(st):
            break
        io.sleep(0.5)
    io.log(f"norway: opening over after {io.now() - t0:.0f} s; landed: "
           f"{', '.join(sorted(st.landed)) or 'nothing'}")
    io.log(st.jobs.summary())


def opening_over(st):
    """The Barracks and the Starport down, the Command Center down (or
    given up), the depots ordered, and the Dropships, the mines and the
    Shetland Dropship done with."""
    cc_done = "Command Center" in st.landed or \
        (st.cc_lifted and "Command Center" not in st.lifted)
    extras_done = not st.extras or \
        (st.drop_stage == "done" and st.mine_stage == "done" and
         st.ship_stage == "done")
    return {"Barracks", "Starport"} <= st.landed and cc_done and \
        st.depots_ordered and extras_done


def norway_jobs(io, st):
    """The opening's jobs in the order of its blocks: the five steps
    before the loop (each once, whole), then the loop's. A turn is the
    block's body; its test says when it is due; done and failed are read
    off Norway's own state and the board (a job is done only when its
    turns would do nothing more), and the table of answers
    (data/answers_norway.json) says what follows a situation."""
    J = job_rules.Job

    def flag(test, words):
        return lambda c: words if test(c.st) else None
    prologue = [
        J("chat line", _chat, once=True, whole=True),
        J("SCVs made", _make_scvs, once=True, whole=True),
        J("army keyed", _key_army, once=True, whole=True,
          failed=flag(lambda s: not s.army_keys, "no man was put on a key")),
        J("Starport lifted", _lift_starport, once=True, whole=True,
          failed=flag(lambda s: "Starport" not in s.lifted, "it did not lift")),
        J("Barracks lifted", _lift_barracks, once=True, whole=True,
          failed=flag(lambda s: "Barracks" not in s.lifted, "it did not lift")),
    ]
    loop = [
        J("Shetland", _shetland,
          done=flag(lambda s: s.ship_stage == "done", "its stages are over")),
        J("Factory to Shetland", _factory, applies=_factory_due, whole=True),
        J("Command Center lift", _cc_lift, applies=_cc_lift_due, whole=True,
          done=flag(lambda s: "Command Center" in s.lifted, "lifted"),
          failed=flag(lambda s: s.cc_lifted and "Command Center" not in s.lifted,
                      "it did not lift (given up)")),
        J("Command Center landing", _cc_land, applies=_cc_land_due, whole=True,
          done=flag(lambda s: "Command Center" in s.landed, "down by Kiruna")),
        J("Finland again", _again, applies=_again_due, done=_again_done,
          whole=True, on=False),
        J("Finland", _finland, applies=_finland_due, whole=True,
          done=flag(lambda s: s.finland_clear, "Finland cleared"),
          failed=finland_not_taken),
        # (the owner, 11 December 2026: the men made while a retake runs
        # follow it in groups)
        J("Finland followed", _follow, applies=_follow_due, whole=True),
        J("regroup at Kiruna", _regroup, once=True, whole=True, on=False),
        J("SCVs", _scvs, applies=_scvs_due,
          done=flag(lambda s: s.scv_count >= 2 and s.scvs_sent is not None,
                    "two SCVs on their key, sent to Arkhangelsk")),
        J("depots", _depots, applies=_depots_due,
          done=flag(lambda s: s.depots_ordered and s.depots_placed >= DEPOTS,
                    "all ordered"),
          failed=flag(lambda s: s.depots_ordered and s.depots_placed < DEPOTS,
                      "given up")),
        J("depots finished", _finish_depots, applies=_finish_depots_due, whole=True),
        J("more supply", _more_supply, applies=_more_supply_due, whole=True, on=False),
        J("Heavy Industry depot", _hi_depot, applies=_hi_depot_due, whole=True,
          done=flag(lambda s: s.hi_stage == "ours", "the Heavy Industry is ours"),
          failed=flag(lambda s: s.hi_stage == "given up", "given up after its tries")),
        J("Barracks landing", _barracks_land, applies=_barracks_land_due, whole=True,
          done=flag(lambda s: "Barracks" in s.landed, "down"),
          failed=barracks_lost),
        J("Murmansk", _port, applies=_port_due,
          done=flag(lambda s: "Starport" in s.landed, "our Starport down at Murmansk"),
          failed=_port_failed),
        J("Barracks repair", _repair, applies=_repair_due,
          done=flag(lambda s: s.repaired >= BARRACKS_REPAIR_TRIES and
                    not s.barracks_new,     # (a rebuilt one is watched on)
                    "repaired, or given up after its tries")),
    ] + [
        # (step 7b.5: each started by its row of the table when the
        # building is lost; it is done once a new one stands)
        J(f"{kind} rebuild", _rebuild_turn(kind), applies=_rebuild_due(kind),
          on=False, done=_rebuild_done(kind))
        for kind in REBUILD_ORDER
    ] + [
        # (the fourth review: whatever held an Esc back, and whatever the
        # rebuilds' stages, what is selected is let go by a key of ours)
        J("let go", _let_go_turn, applies=_let_go_due),
    ] + [
        J("chat heard", _hear, applies=_extras),
        J("Oslo look", _oslo_look, applies=_oslo_look_due, on=False,
          done=flag(lambda s: s.home_attack is None, "no enemy at home any more")),
        J("defend home", _defend, applies=_defend_due, on=False,
          done=flag(lambda s: s.home_attack is None, "no enemy at home any more")),
        J("Oslo recall", _oslo_recall, applies=_oslo_recall_due, on=False,
          done=flag(lambda s: s.home_attack is None, "no enemy at home any more")),
        J("Dropships at home", _at_home, applies=_at_home_due),
        J("Oslo drop", _oslo_drop, applies=_oslo_drop_due, on=False,
          done=flag(lambda s: s.home_attack is None, "no enemy at home any more")),
        # (the owner, after trial 74: Oslo cleared, the men there go back
        # to the Dropships, and a depot retakes the city)
        J("Oslo reload", _oslo_reload, applies=_oslo_reload_due, on=False,
          done=flag(lambda s: s.oslo_home == "done", "the men at Oslo sent to the field")),
        J("Oslo depot", _oslo_depot, applies=_oslo_depot_due, on=False,
          done=flag(lambda s: s.oslo_depot in ("ours", "held"), "Oslo is held"),
          failed=flag(lambda s: s.oslo_depot == "given up", "given up after its tries")),
        J("mines", _mines, applies=_extras,
          done=flag(lambda s: s.mine_stage == "done", "over")),
        J("drop reflexes", _reflexes, applies=_extras, whole=True),
        J("drop cycle", _cycle, applies=_extras, whole=True),
        J("marines", _marines, applies=_extras, failed=barracks_lost),
        J("air", _air, applies=_air_due),
        J("tell the allies", _tell, applies=_tell_due),
    ]
    names = [j.name for j in prologue + loop]
    answers = None
    if io is not None:
        answers = job_rules.Answers.load(live.data_path(ANSWERS), SIGNS, names,
                                         answer_settings(st), st.to_say.append,
                                         log=io.log)
    return job_rules.Jobs(io, loop, prologue=prologue, answers=answers)


def _port_failed(c):
    st = c.st
    lost = starport_lost(c)
    if lost:
        return lost
    if st.port_tries >= PORT_TRIES_MOST and not st.port_gone:
        return f"{st.port_tries} attacks on Russia's Starport and it still stands"
    return None


# ------------------------------------------------ the jobs of the opening
# Each block of the loop as it was, its test and its body unchanged: only
# where it starts and stops is now a job's (bot/jobs.py).
def _chat(c):
    trial.opening(c.io, c.st, line=OPENING_LINE)


def _make_scvs(c):
    make_scvs(c.io, c.mapdata, c.st)    # first, as the owner (at 2 s)


def _key_army(c):
    # (no drop on Shetland now: the owner, after trial 61: every marine
    # to Finland first, Shetland after it)
    # the army keyed and sent to Kiruna before the lifts, so it walks while
    # the buildings go up (trial 44: keyed after them, it set off at 26 s
    # and reached Finland 7 s behind the owner)
    io = c.io
    key_army(io, c.watch, c.mapdata, c.st, io.shot("watch", keep=False) or c.first)
    army_into_finland(io, c.watch, c.mapdata, c.st, c.first)


def _lift_starport(c):
    # (the Factory and the Engineering Bay go to Shetland once Finland is
    # clear: trial 51, their lifts held the attack back 5 s; trial 52, just
    # after the stages they held the turret attacks back 5 s)
    port = c.port
    lift(c.io, c.mapdata, c.st, "Starport", (port["x"], port["y"] + 8 * T),
         key=KEYS["Starport"])


def _lift_barracks(c):
    # the Barracks waits out of the Germans' reach, by the Norwegian
    # military camp, as the owner's did (trial 44: floated over the Heavy
    # Industry at once, it was shot by the bunkers and turrets); it flies
    # in to land once Finland is clear
    lift(c.io, c.mapdata, c.st, "Barracks", BARRACKS_WAIT, key=KEYS["Barracks"])


def _shetland(c):
    # Shetland: the men dropped there are sent at its turret and depot
    # (twice: the second for what the first left), once Finland is clear
    shetland_step(c.io, c.mapdata, c.st)


def _factory_due(c):
    return c.st.finland_clear and not c.st.shetland_lifts


def _factory(c):
    c.st.shetland_lifts = True
    lift(c.io, c.mapdata, c.st, "Factory", SHETLAND)
    # (the Engineering Bay stays at home: the owner, trial 65)


def _cc_lift_due(c):
    # the Command Center goes once its two SCVs are out, and not in the
    # middle of the army's stages (trial 44: its lift pushed the attack
    # on Finland back)
    io, st, t0 = c.io, c.st, c.t0
    waiting_scvs = st.scvs_remade and not st.scv_count and \
        io.now() - st.scvs_remade < SCV_REMADE_WAIT
    return not st.cc_lifted and io.now() - t0 >= 32 and not waiting_scvs and \
        st.stage >= len(ARMY_STAGES) and \
        (st.finland_clear or io.now() - t0 >= BUSY_UNTIL)


def _cc_lift(c):
    io, st, t0 = c.io, c.st, c.t0
    st.cc_lifted = lift(io, c.mapdata, st, "Command Center",
                        (KIRUNA_LAND[0][0] * T, KIRUNA_LAND[0][1] * T),
                        key=KEYS["Command Center"]) or \
        io.now() - t0 > 60


def _cc_land_due(c):
    io, st = c.io, c.st
    return "Command Center" in st.lifted and \
        "Command Center" not in st.landed and \
        io.now() - st.lifted.get("Command Center", 1e9) > 25


def _cc_land(c):
    io, st, mapdata = c.io, c.st, c.mapdata
    clicked = st.land_clicked.get("Command Center")
    if clicked is None or io.now() >= max(clicked + LAND_SETTLE,
                                          cc_due(mapdata, st)):
        # (again only if it did not come down long after it should
        # have got there)
        land(io, "Command Center",
             [(x * T + 2 * T, y * T + int(1.5 * T))
              for x, y in KIRUNA_LAND], st)
        st.cc_look = io.now()
    elif io.now() - st.cc_look >= LAND_LOOK:
        st.cc_look = io.now()
        clear_modes(io)
        if is_down(io, KEYS["Command Center"]):
            st.landed.add("Command Center")
            io.log("norway: Command Center landed by Kiruna")


def _finland_due(c):
    # Finland: attack until no red is left (first: the opening's race).
    # A look every LOOK_EVERY seconds; and the moment the attack on the
    # Finland spot is due (the opening before it is now about two
    # seconds shorter: with looks three seconds apart the order could
    # have gone out up to three seconds late)
    io, st = c.io, c.st
    spot_due = st.stage == 1 and \
        io.now() - st.stage_at >= ARMY_STAGES[1][2]
    return not st.finland_clear and \
        (io.now() - st.last_look >= LOOK_EVERY or spot_due)


def _finland(c):
    io, st, watch, mapdata, picture = c.io, c.st, c.watch, c.mapdata, c.picture
    st.last_look = io.now()
    red = finland_red(watch, picture)
    st.clear_looks = 0 if red else st.clear_looks + 1
    if st.clear_looks >= CLEAR_LOOKS and st.stage >= len(ARMY_STAGES) \
            and not st.targets:
        st.finland_clear = True
        if st.barracks_in and not st.barracks_over:
            st.barracks_over = True
            io.key(KEYS["Barracks"])
            io.sleep(0.05)
            io.click(*live.minimap_point(*BARRACKS_SPOT), button="right")
            io.log("norway: Finland is clear: the Barracks moves over "
                   f"{BARRACKS_SPOT[0] // T}, {BARRACKS_SPOT[1] // T}")
        io.log(f"norway: Finland cleared of Germany's buildings "
               f"(countdown {trial.round_timer(st.clock.time()) if st.clock else '?'})")
    else:
        army_into_finland(io, watch, mapdata, st, picture)


def _scvs_due(c):
    # the SCVs: onto their key below the Command Center once the army
    # has left it, and off to Arkhangelsk; only while the army does not
    # need the bot (the first try falls in the six seconds after the
    # attack on the Finland spot)
    io, st = c.io, c.st
    now = io.now()
    return st.scv_count < 2 and st.scvs_made is not None and \
        st.scv_tries < (3 if st.scv_count else SCV_TRIES) and \
        st.stage >= 2 and now - st.scvs_made >= SCV_OUT and \
        now - st.scv_look >= SCV_RETRY and army_slack(io, st) >= SCV_SLACK


def _scvs(c):
    c.st.scv_look = c.io.now()
    get_scvs(c.io, c.mapdata, c.st)


def _depots_due(c):
    # ten depots by Arkhangelsk, one order at a time to whichever SCV
    # is free (the owner's way: one SCV, B, S, a click on green)
    io, st, t0 = c.io, c.st, c.t0
    now = io.now()
    return not st.depots_ordered and st.scv_count and \
        st.scvs_sent is not None and now - st.scvs_sent >= SCV_WALK and \
        (st.finland_clear or now - t0 >= BUSY_UNTIL) and \
        now - st.depot_look >= DEPOT_EVERY


def _depots(c):
    io, st = c.io, c.st
    now = io.now()
    st.depot_look = now
    result = build_depot(io, st)
    if result == "placed":
        st.depot_fails = 0
        st.depot_look = now - DEPOT_EVERY   # the next SCV at once
    elif result == "failed":
        st.depot_fails += 1
    elif result == "no-money":  # wait for the next payday
        st.depot_look = now + NO_MONEY_WAIT - DEPOT_EVERY
    elif result == "no-scv":
        st.depot_fails += 3     # the SCVs are gone: soon given up
    st.depots_ordered = st.depots_placed >= DEPOTS or \
        st.depot_fails >= DEPOT_FAILS
    if st.depots_ordered:
        io.log(f"norway: {st.depots_placed} of {DEPOTS} supply depots "
               f"ordered by Arkhangelsk" +
               ("" if st.depots_placed >= DEPOTS else " (given up)"))


def _more_supply_due(c):
    st = c.st
    return st.depots_ordered and st.scv_count and c.io.now() >= st.more_look and \
        supply_wanted(st) > 0


def _more_supply(c):
    if more_depot(c.io, c.st) == "no-money":
        c.st.more_look = c.io.now() + NO_MONEY_WAIT


def _finish_depots_due(c):
    st = c.st
    return st.depots_ordered and st.scv_count and depots_open(st) and \
        c.io.now() >= st.depot_check


def _finish_depots(c):
    finish_depots(c.io, c.st)


# ------------------------------------- the depot by the Heavy Industry
# The owner, after trial 74: "If Norway has to retake finland and it
# doesn't control the heavy industry, make sure it needs to bring an scv
# and build a depot next to it." By the map (its triggers 240 and 241):
# the Heavy Industry is the wreck at the "Factory 10" place. While the
# round's countdown stands at 2:00 or more it is given to the player who
# has a building at Factory 10 (tiles 135 to 144 by 31 to 38) when none
# of his foes has one there; at 2:00 its holder is given six Veteran
# Infantry, every round. The minimap draws it in its holder's colour
# (trial 74: ours from about 0:50 on, most likely taken by the Barracks
# flying in, and the map's line "Factory 10 --> Soldiers" came every
# round; trial 72: Germany's red to the end of the game).
HI_REACH = 2                   # minimap pixels round its middle that are looked at
HI_LEAST = 6                   # of those 25 in our colour, and none red: ours
                               # (trials 73 and 74, the recorder's frames: 11 to 21
                               # while ours, 2 to 5 with the view's rectangle over it)
HI_RED = 3                     # of those 25 red, and none in our colour: Germany's
                               # (trial 72, the recorder's frames, which blur a
                               # block this small: 15 at the start, then 3 to 9 at
                               # two looks in three and 0 to 2 at the others; a look
                               # that tells nothing is made again HI_EVERY later)
HI_DEPOT_SPOTS = [(138, 31), (141, 31)]   # top-left tiles, inside Factory 10: where
                               # Germany's depot and its Barracks stand at the
                               # start, so ground that takes a building
HI_QUIET_REACH = 7             # minimap pixels round it looked at for Germany's men
                               # and buildings (all of Factory 10, both bunkers)
HI_QUIET = 3                   # red pixels there at most, the Heavy Industry's own
                               # left out, for the SCV to be sent in to build
HI_WALK = 40                   # seconds the SCV is left alone on its walk to Kiruna
                               # (some 80 tiles round the White Sea from Arkhangelsk)
HI_BUILD = 45                  # seconds after the placing by which the depot may
                               # still be under construction (the walk in from
                               # Kiruna, and a depot's 25 s)
HI_AGAIN = 100                 # seconds after the placing before another is tried
                               # (the map gives the Heavy Industry only in the
                               # first three fifths of a round: up to 81 s to wait)
HI_EVERY = 6                   # seconds between two looks at it
HI_TRIES = 6                   # orders that failed: given up


def heavy_industry_spot(mapdata):
    """The Heavy Industry's own middle (map pixels): the map's wreck at
    the "Factory 10" place, else the place's middle."""
    hx, hy = heavy_industry(mapdata)
    wrecks = [w for w in mapdata.get("wrecks", ())
              if abs(w[0] - hx) <= 5 * T and abs(w[1] - hy) <= 5 * T]
    return tuple(min(wrecks, key=lambda w: (w[0] - hx) ** 2 + (w[1] - hy) ** 2)) \
        if wrecks else (hx, hy)


def heavy_industry_holder(watch, picture, mapdata):
    """Who holds the Heavy Industry, by the minimap: "ours", "Germany",
    or None when it cannot be told at this look (men or the view's
    rectangle over it, a picture that came back black)."""
    spot = heavy_industry_spot(mapdata)
    try:
        red = len(trial.near(watch.others(picture, RED), spot, HI_REACH))
        ours = len(trial.near(watch.units(picture), spot, HI_REACH))
    except Exception:
        return None
    if red >= HI_RED and not ours:
        return "Germany"
    if ours >= HI_LEAST and not red:
        return "ours"
    return None


def heavy_industry_quiet(watch, picture, mapdata):
    """None of Germany's men or buildings by the Heavy Industry (its own
    red left out): an SCV can build there, and no building of a foe's
    keeps the map from giving it to us."""
    spot = heavy_industry_spot(mapdata)
    red = watch.others(picture, RED)
    return len(trial.near(red, spot, HI_QUIET_REACH)) - \
        len(trial.near(red, spot, HI_REACH)) <= HI_QUIET


SCV_SHOWN = 0.3                # seconds after an SCV was picked before the screen
                               # is asked whether it shows one SCV alone (the
                               # game answered up to 0.55 s late in play)


def one_scv_sure(io, st, i):
    """one_scv, and looked at again: read too soon after the key, the
    panel still shows what was selected before (one SCV left from the
    last order reads as "one on the key" and both stay selected; men
    read as "no SCV"). If the screen does not show one SCV alone a
    moment later, it is picked once more. The SCVs on the key, 0 if
    none."""
    n = one_scv(io, st, i)
    io.sleep(SCV_SHOWN)
    if not live.scv_selected(io.shot("scv", keep=False)):
        n = one_scv(io, st, i)
    return n


def depot_by_heavy_industry(io, st, i):
    """One supply depot next to the Heavy Industry, placed as those by
    Arkhangelsk are (build_depot): the i-th SCV alone, B, S, and a click
    where the footprint shows green. The tile it was placed on, "wait"
    (the SCV shows no build menu just now) or None."""
    return depot_on(io, st, i, HI_DEPOT_SPOTS, "by the Heavy Industry")


def depot_on(io, st, i, spots, where, view_at=None):
    """One supply depot on the first free of `spots` (top-left tiles, all
    in one view: the one that brings `view_at`, else the first spot's
    middle, to the middle of the screen), placed as those by Arkhangelsk
    are (build_depot): the i-th SCV alone, B, S, and a click where the
    footprint shows green; the SCV walks there from wherever it stands.
    `where`: the place in words, for the log. The tile it was placed on,
    "wait" (the SCV shows no build menu just now) or None."""
    clear_modes(io)
    if not one_scv_sure(io, st, i):
        io.log(f"norway: key {SCV_KEY} holds no SCV for the depot {where}")
        return None
    tx, ty = spots[0]
    view = look(io, *(view_at or (tx + DEPOT_SIZE[0] / 2, ty + DEPOT_SIZE[1] / 2)))
    io.key("b")
    io.sleep(0.15)
    card = io.card()
    if not live.build_menu_shown(card):
        if not live.move_shown(card):
            clear_modes(io)
        return "wait"
    io.key("s")
    io.sleep(0.15)
    if not live.placing_shown(io.card()):
        clear_modes(io)
        io.log(f"norway: the depot {where} could not be picked "
               "from the build menu (no money for one?)")
        return None
    hover = getattr(io, "hover", None) is not None
    for tile in spots:
        if hover:
            mouse, colour = footprint_on(io, view, tile, DEPOT_SIZE, "depot")
        else:                           # (tests without eyes)
            mouse, colour = on_view(tile[0] + 0.5, tile[1] + 0.5, view), "green"
        if colour is None:
            io.log(f"norway: no depot footprint seen under the cursor {where}: "
                   "not clicking")
            break
        if colour == "red":
            continue                    # something stands there: the next
        io.click(*mouse)
        io.sleep(0.3)
        card = io.card()
        if live.move_shown(card):       # placed: the SCV's own buttons again
            return tile
        if not live.placing_shown(card):
            break
    clear_modes(io)
    return None


def _hi_depot_due(c):
    # only once a retake of Finland has gone: in the first attack the
    # Barracks flying in takes the Heavy Industry
    io, st = c.io, c.st
    return st.finland_again_at is not None and \
        st.hi_stage not in ("ours", "given up") and bool(st.scv_count) and \
        st.scvs_sent is not None and \
        c.watch is not None and c.picture is not None and \
        io.now() - st.hi_look >= HI_EVERY


def _hi_depot(c):
    """A retake of Finland has gone and Germany holds the Heavy Industry:
    one SCV walks to Kiruna with the army, and once none of Germany's men
    or buildings shows by the Heavy Industry it builds a supply depot next
    to it. The depot is written down as a building under construction
    (st.sites): the army's boxes may select it, and Esc is its Cancel."""
    io, st = c.io, c.st
    now = io.now()
    st.hi_look = now

    def say(words):
        if st.hi_said != words:
            st.hi_said = words
            io.log("norway: " + words)
    holder = heavy_industry_holder(c.watch, c.picture, c.mapdata)
    if holder == "ours":
        if st.hi_stage is not None:
            st.hi_stage = "ours"
            say("the Heavy Industry is ours")
        return
    if holder is None:
        return
    if st.hi_stage == "built" and now - st.hi_at < HI_AGAIN:
        return                          # the depot is going up, or the round's
                                        # first three fifths are waited for
    if st.hi_tries >= HI_TRIES:
        st.hi_stage = "given up"
        say(f"the depot by the Heavy Industry is given up after {HI_TRIES} orders")
        return
    if st.hi_stage is None:
        i = free_scv(st, now)
        if i is None:
            return
        clear_modes(io)
        if not one_scv_sure(io, st, i):
            say(f"Germany holds the Heavy Industry, and key {SCV_KEY} holds "
                f"no SCV to build a depot by it")
            st.hi_tries += 1
        else:
            io.click(*live.mm_point(*KIRUNA), button="right")
            io.sleep(0.05)
            st.hi_stage, st.hi_scv, st.hi_at = "walk", i, now
            st.scv_busy[i] = now + HI_WALK
            say("Germany holds the Heavy Industry: an SCV walks to Kiruna, "
                "to build a supply depot by it")
    elif not heavy_industry_quiet(c.watch, c.picture, c.mapdata):
        say("the SCV for the depot by the Heavy Industry waits: Germany's "
            "men or buildings show there")
        if st.hi_scv is not None:       # (and is given no depot by Arkhangelsk
            st.scv_busy[st.hi_scv] = max(st.scv_busy[st.hi_scv],    # meanwhile)
                                         now + 2 * HI_EVERY)
        return
    else:
        i = st.hi_scv if st.hi_scv is not None else 0
        tile = depot_by_heavy_industry(io, st, i)
        if tile == "wait":
            return
        st.hi_tries += 1
        if tile is not None:
            st.hi_stage, st.hi_at = "built", io.now()
            st.scv_busy[i] = io.now() + HI_BUILD
            site_placed(st, "Heavy Industry depot", "build",
                        (tile[0] + DEPOT_SIZE[0] / 2, tile[1] + DEPOT_SIZE[1] / 2),
                        io.now() + HI_BUILD)
            say(f"a supply depot ordered next to the Heavy Industry "
                f"({tile[0]}, {tile[1]})")


def _barracks_land_due(c):
    # the Barracks: down by the Heavy Industry before 3:25 (or, Finland
    # not taken, at home by the camp: an answer's setting)
    io, st = c.io, c.st
    return "Barracks" in st.lifted and "Barracks" not in st.landed and \
        (st.finland_clear and st.port_tries >= 1 or
         st.barracks_home and not st.finland_clear) and \
        io.now() - st.barracks_land_at >= BARRACKS_RETRY


def _barracks_land(c):
    io, st, watch, mapdata, picture = c.io, c.st, c.watch, c.mapdata, c.picture
    st.barracks_land_at = io.now()      # one landing click, then wait
    if st.barracks_home and not st.finland_clear:
        if land(io, "Barracks", BARRACKS_HOME, st):
            io.log("norway: Barracks down at home by the camp (Finland not taken)")
        return
    clear_landing(io, watch, mapdata, st, picture)
    io.sleep(1.0)
    if land(io, "Barracks", barracks_spots(mapdata), st):
        io.log(f"norway: Barracks down by the Heavy Industry "
               f"(countdown {trial.round_timer(st.clock.time()) if st.clock else '?'}; "
               f"the owner: before 3:25)")


def _port_due(c):
    io, st = c.io, c.st
    return (st.port_clicked and "Starport" not in st.landed) or \
        (st.finland_clear and "Starport" not in st.landed and
         io.now() - st.last_port >= RETRY_PORT)


def _port(c):
    # Murmansk: Russia's Starport destroyed, then ours lands there.
    # One step (trial 58): while the marines attack, the bot holds ours
    # over the spot in Land mode now and then; once the light green box
    # shows (Russia's is gone) it lands at once, the owner's way. After
    # the click it only waits for it to come down.
    io, st, watch, mapdata, picture, port = c.io, c.st, c.watch, c.mapdata, c.picture, c.port
    if st.port_clicked and "Starport" not in st.landed:
        if io.now() - st.port_clicked >= PORT_DOWN and \
                io.now() - st.last_port >= 4:
            st.last_port = io.now()
            clear_modes(io)
            if is_down(io, KEYS["Starport"]):
                st.landed.add("Starport")
                io.log("norway: Starport landed at Murmansk on the "
                       "Control Tower")
            elif io.now() - st.port_clicked > PORT_GIVE_UP:
                st.port_clicked = 0     # it did not come down: again
    elif st.finland_clear and "Starport" not in st.landed and \
            io.now() - st.last_port >= RETRY_PORT:
        st.last_port = io.now()
        if not st.port_gone:
            # the owner (trial 58): no Land tries while Russia's stands;
            # it is looked at by a click instead
            if st.port_tries and russia_port_gone(io, st, port):
                st.port_gone = True
                io.log("norway: Russia's Starport is destroyed")
                order_army(io, st, PORT_ASIDE, attack=False)
                st.last_port = io.now() - RETRY_PORT + PORT_WALK
                io.log("norway: the army steps off Russia's Starport's spot")
            else:
                st.port_tries += 1
                n = attack_russian_starport(io, watch, mapdata, st, picture)
                if n:
                    io.log(f"norway: {n} groups of marines attack "
                           f"Russia's Starport at Murmansk")
        else:
            result = try_land_port(io, st)
            if result == "clicked":
                st.port_clicked = io.now()
            elif result == "red":       # something of ours still there
                order_army(io, st, PORT_ASIDE, attack=False)
                st.last_port = io.now() - RETRY_PORT + PORT_WALK
                io.log("norway: the army steps off Russia's Starport's "
                       "spot again")


NEW_BARRACKS_QUIET = 10        # seconds with no enemy seen by the new Barracks,
                               # after he was seen there, before an SCV is sent to
                               # repair it (not into his fire). A proposal


def new_barracks_watch(c):
    """A rebuilt Barracks (the owner, 5 December 2026: "a new Barracks
    repaired"): whether it is damaged cannot be read (no picture held
    shows a damaged building selected, and nothing reads one). What can
    be told is that the enemy has been at it: the board saw him by its
    place (enemy_at, as the rebuild's places are judged). Once it has
    seen none there for NEW_BARRACKS_QUIET, the repair is due again
    (st.repaired back to none). A repair ordered on a building that is
    whole is refused by the game: it costs the order's four inputs."""
    io, st = c.io, c.st
    at = st.at.get("Barracks")
    if at is None or "Barracks" not in st.landed:
        return
    if enemy_at(st, at):
        if st.barracks_enemy is None:
            io.log("norway: the board sees the enemy by the new Barracks: it is "
                   "repaired once he is gone")
        st.barracks_enemy = io.now()
    elif st.barracks_enemy is not None and \
            io.now() - st.barracks_enemy >= NEW_BARRACKS_QUIET:
        st.barracks_enemy, st.repaired = None, 0
        io.log(f"norway: no enemy seen by the new Barracks for {NEW_BARRACKS_QUIET} s: "
               f"an SCV is to repair it")


def repair_new_barracks(io, st):
    """One SCV repairs the rebuilt Barracks: one alone by its key and seen
    alone (scv_alone, each read taken once the game has answered), the
    view on the Barracks, R, and, once the card shows the order asking for
    its target (only Cancel), a click on the Barracks where it stands.
    True if the order was given; whether the game took it (it refuses one
    on a whole building) is not read."""
    now = io.now()
    i = free_scv(st, now)
    if i is None:
        return False
    catch_up(io)
    clear_modes(io)
    if not scv_alone(io, st, i, "repair"):
        io.log("norway: no SCV seen alone to repair the new Barracks")
        return False
    bx, by = st.at["Barracks"]
    view = look(io, bx, by)
    io.key("r")
    if not live.placing_shown(card_until(io, live.placing_shown, "repair")):
        io.log("norway: R did not show the repair asking for its target: no click "
               "on the new Barracks")
        return False
    io.click(*on_view(bx, by, view))
    io.sleep(0.05)
    st.scv_busy[i] = now + BARRACKS_REPAIR_TIME
    io.log("norway: an SCV goes to repair the new Barracks")
    return True


def _repair_due(c):
    # an SCV comes and repairs the Barracks (the owner, trial 50), once
    # the SCVs have reached Arkhangelsk and one of them is free
    io, st = c.io, c.st
    if st.barracks_new:
        new_barracks_watch(c)           # (the board only: due again after the enemy)
    return "Barracks" in st.landed and st.repaired < BARRACKS_REPAIR_TRIES and \
        st.scv_count and st.scvs_sent is not None and \
        io.now() - st.scvs_sent >= SCV_WALK and \
        io.now() - st.last_repair >= BARRACKS_REPAIR_EVERY and \
        free_scv(st, io.now()) is not None and \
        not scv_at_depot(st, free_scv(st, io.now()), io.now())


def _repair(c):
    io, st = c.io, c.st
    st.last_repair = io.now()
    if st.barracks_new and (scvs_held(io, st) or st.barracks_enemy is not None):
        return                          # (not while an SCV builds: its key is
                                        # given no order then; and not into his fire)
    if (repair_new_barracks if st.barracks_new else repair_barracks)(io, st):
        st.repaired = BARRACKS_REPAIR_TRIES
    else:
        st.repaired += 1


def _extras(c):
    return c.st.extras


def _hear(c):
    hear(c.io, c.mapdata, c.st, c.picture)
    c.st.watch, c.st.picture = c.watch, c.picture


def _at_home_due(c):
    return c.st.extras and c.st.cycle == "home" and not go_ready(c.io, c.st)


def _at_home(c):
    dropships_step(c.io, c.mapdata, c.st, c.t0)
    if cut_here(c.io, c.st):            # (a cut point: between the Dropships and their repair)
        return
    repair_dropships(c.io, c.st)


def _mines(c):
    vultures_step(c.io, c.mapdata, c.st, c.t0)


def _reflexes(c):
    drop_reflex_step(c.io, c.watch, c.mapdata, c.st, c.picture)


def _cycle(c):
    heard(c.io, c.mapdata, c.st)        # (a word read during the turns before this one)
    cycle_step(c.io, c.watch, c.mapdata, c.st, c.picture)


def _marines(c):
    train_marines(c.io, c.mapdata, c.st, c.picture, c.t0)


# ------------------------------------------------ the answers (phase 0)
# The owner's answers for Norway are data (data/answers_norway.json, every
# row proposed until the owner confirms it; a row with "act": false is
# only written in the log when it comes). Here: the signs that name its
# situations, the jobs only an answer starts, and the settings an answer
# may change. A table that does not fit is refused whole, and the opening
# then plays as it did.
ANSWERS = "answers_norway.json"
KIRUNA = ARMY_STAGES[0][0]     # (143, 16) tiles: where the army gathers before Finland
CAMP = (126.5, 19.5)           # tiles: the camp (the map's "Norwegian Military"),
                               # where the next reinforcements come (2:31)
BARRACKS_HOME = [(126 * T, 24 * T), (122 * T, 24 * T), (130 * T, 25 * T)]
                               # map points by the camp where the Barracks lands
                               # when Finland is not taken (untried live)
FINLAND_DEADLINE = 100 / timetable.GAME_RATE   # clock seconds (1:07): the map gives
                               # Germany 24 elite marines at Helsinki if a building
                               # of its stands there then (trigger 74)
FINLAND_GRACE = 10             # clock seconds past it before the sign is asked
FINLAND_FEW = 0.25             # of the army's minimap pixels at the start: few left
FINLAND_LAST = 150             # clock seconds (2:30): not taken by then, whatever is left
AGAIN_AFTER = 45               # game seconds after the next reinforcements come
                               # (after the mines' turn at SPAWN_AT has taken the
                               # Vultures and sent the camp's men to Kiruna)
AGAIN_MEN = 8                  # infantry a schedule entry must give to count
AGAIN_FEW_AFTER = 40           # clock seconds after a second attack sets off
                               # before "few of ours" counts
AGAIN_MOST = 150               # clock seconds a second attack is given
PORT_TRIES_MOST = 20           # attacks on Russia's Starport before Murmansk fails
LOST_READS = 3                 # reads in a row that showed no building where
                               # it should be (its key, or a click on its place):
                               # the building is lost (an empty key leaves the
                               # old selection shown, so the read is "not it")


def _clock_words(clock):
    return f"{int(clock) // 60}:{int(clock) % 60:02d}"


def in_box(points, box):
    """Minimap points inside a box of tiles."""
    l, t, r, b = box
    return {p for p in points if l <= live.from_drawn(*p)[0] / T < r
            and t <= live.from_drawn(*p)[1] / T < b}


NOT_MEN = 3.5                  # tiles round our buildings (where one landed, and
                               # the Barracks floating over Finland): the minimap
                               # draws them in our colour, and the watcher knows
                               # only the buildings of the start; nor are men
                               # waiting at Kiruna and the camp (both inside
                               # Finland's box) counted in the fight
AGAIN_AREA = (120, 10, 150, 25)  # tiles: the camp and Kiruna, where the men of
                               # a second attack are keyed


def ours_at(c, box, away=()):
    """Our minimap pixels in a box of tiles that are men: none within
    NOT_MEN of our buildings or of the points given."""
    st = c.st
    away = list(away) + list(st.at.values())
    if st.barracks_in and "Barracks" not in st.landed:
        spot = BARRACKS_SPOT if st.barracks_over else BARRACKS_NEAR
        away.append((spot[0] / T, spot[1] / T))
    out = 0
    for p in in_box(c.watch.units(c.picture), box):
        x, y = live.from_drawn(*p)
        if all((x / T - ax) ** 2 + (y / T - ay) ** 2 > NOT_MEN ** 2
               for ax, ay in away):
            out += 1
    return out


def ours_in_finland(c):
    """Our men in the fight in Finland, by the minimap: not those waiting
    at Kiruna or the camp, and not our buildings."""
    return ours_at(c, FINLAND, (KIRUNA, CAMP))


def ours_in_fight(c):
    """Our men in the fight of a retake, by the minimap: those in
    Finland's box south of FIGHT_NORTH, less our buildings. Whoever waits
    at Kiruna, at the camp or at the forming point is not in the fight,
    however wide the crowd stands (trial 72: 68 men at Kiruna were 93 to
    151 pixels "in Finland", three and a half tiles round Kiruna's middle
    left out, and a retake that had nobody left was given its 150 s)."""
    l, t, r, b = FINLAND
    return ours_at(c, (l, max(t, FIGHT_NORTH), r, b))


# -- signs (named in the table)
def finland_not_taken(c):
    """Finland is not taken: past the map's deadline for Helsinki and a
    little more, Germany's red still in Finland, and few of ours left
    there (or past 2:30, whatever is left); two looks that agree. Read
    off the pass's picture once (the job's test and the table's sign
    ask the same). Ours are the men in the fight (ours_in_finland). A
    retake: from 40 s after it set off, and failed on time 150 s after;
    ours are then those south of the gathering places only
    (ours_in_fight), and with its army keys read and found to hold
    nobody (st.again_empty), and nobody ordered by his box, the 40 s are
    not waited for."""
    st = c.st
    if st.finland_clear or st.clock is None or c.picture is None or c.watch is None:
        return None
    clock = st.clock.time()
    again = st.finland_again_at
    if again is None:
        start = FINLAND_DEADLINE + FINLAND_GRACE
    else:
        # (men ordered by their box are given the time to walk in)
        start = again + (0 if st.again_empty and not st.again_loose
                         else AGAIN_FEW_AFTER)
        if st.follow_at is not None:    # (and so is a group that followed: none
            start = max(start, st.follow_at + AGAIN_FEW_AFTER)  # is sent later
                                        # than AGAIN_FEW_AFTER before the retake's
                                        # time is up, so that time is kept)
    if clock < start:
        return None
    if st.finland_seen_at != st.picture_at:
        st.finland_seen_at = st.picture_at
        red = finland_red(c.watch, c.picture)
        ours = ours_in_finland(c) if again is None else ours_in_fight(c)
        base = st.army_px if again is None else st.again_px
        few = ours <= FINLAND_FEW * max(base, 1)
        last = FINLAND_LAST if again is None else again + AGAIN_MOST
        words = None
        if red and (few or clock >= last):
            words = (f"{len(red)} of Germany's pixels in Finland at {_clock_words(clock)}, "
                     f"{ours} of ours there" +
                     (f" ({base} at the start)" if few else f", past {_clock_words(last)}") +
                     (", no men on the army keys" if again is not None and st.again_empty
                      else ""))
            st.finland_words = words
        st.finland_lost.offer(bool(words), c.io.now())
    return st.finland_words if st.finland_lost.value else None


def finland_retake_failed(c):
    """An attack on Finland after the first has failed (the sign of
    "Finland not taken", with a retake under way)."""
    if c.st.finland_again_at is None:
        return None
    return finland_not_taken(c)


def finland_taken_late(c):
    st = c.st
    if not st.finland_clear or st.finland_again_at is None:
        return None
    return "Finland cleared by the second attack"


def _lost(c, kind, alarm):
    st = c.st
    if st.no_building.get(kind, 0) >= LOST_READS:
        return (f"the {kind} not shown where it should be, "
                f"{st.no_building[kind]} reads in a row")
    b = st.board
    fact = b.alarms.get(alarm) if b is not None else None
    if fact is not None and fact.value:
        return f"the board: {fact.value}"
    return None


def starport_lost(c):
    return _lost(c, "Starport", "the Starport is gone")


def barracks_lost(c):
    return _lost(c, "Barracks", "the Barracks is gone")


def factory_lost(c):
    """Our Factory gone. The first one floats over Shetland, on no key and
    with our men under it: the one sign of its loss is the game refusing
    the Starport's button when a Starport is to be rebuilt (what a
    Starport needs is a Factory). A Factory rebuilt and lost again is
    known the same way, when the next Starport is to be built. Stands
    until a new one does."""
    if c.st.factory_lost:
        return "the game refuses the Starport's button, which needs a Factory"
    return None


def cc_lost(c):
    """The Command Center, once down by Kiruna, gone: nothing clicks or
    keys it after it lands, so the board's minimap test is the only sign."""
    return _lost(c, "Command Center", "the Command Center is gone")


def dropships_not_back(c):
    """Home after a drop with half or fewer of those that flew back on
    the key; it stands until the key holds DROPSHIPS again. (One
    count of the key at home: the count from before the drop, read until
    the key is counted again, cannot be low; two counts would be half a
    minute apart, and a Dropship made meanwhile would be taken for one
    that came back.)"""
    st = c.st
    if st.not_back is None:
        if st.cycle != "home" or not st.drops or not st.drop_sent:
            return None
        back = st.drop_count - st.drop_stayed
        if back > st.drop_sent * BACK_SHARE:
            return None
        st.not_back = (f"{max(back, 0)} of the {st.drop_sent} that flew back on "
                       f"the key after drop {st.drops} ({st.drop_count} on it)")
    if st.drop_count >= DROPSHIPS:
        st.not_back = None
    return st.not_back


def home_attacked(c):
    """The enemy at our buildings at home: the board's own reading (four
    of his minimap pixels or more beside our buildings round Oslo or
    Kiruna, which holds the camp too, where there were none at the
    start; every look for 1.5 s). Where he stands is kept for the defence:
    the middle of his pixels there, else where he stood last, else the
    place itself."""
    st = c.st
    b = st.board
    for name in HOME_REGIONS if b is not None else ():
        fact = b.attacked.get(name)
        if fact is None or not fact.value:
            continue
        xy = b.enemy_by_ours(name)
        if xy is not None:
            at = (xy[0] / T, xy[1] / T)
        elif st.home_attack is not None and st.home_attack[0] == name:
            at = st.home_attack[1]
        else:
            p = trial.place(c.mapdata or trial.load_map(), name)
            at = (p["x"] / T, p["y"] / T)
        if st.home_attack is not None and st.home_attack[0] != name:
            oslo_over(st)
        st.home_attack = (name, at)
        return f"the enemy at our buildings by {situation._plain(name)}"
    if st.home_attack is not None:      # (gone: the next raid is answered at once,
        st.defend_part, st.defend_at = "field", -1e9    # the field's men first)
        oslo_over(st)                   # (and Oslo looked at afresh)
    st.home_attack = None
    return None


SIGNS = {"finland_not_taken": finland_not_taken, "finland_taken_late": finland_taken_late,
         "finland_retake_failed": finland_retake_failed,
         "starport_lost": starport_lost, "barracks_lost": barracks_lost,
         "cc_lost": cc_lost, "factory_lost": factory_lost,
         "dropships_not_back": dropships_not_back, "home_attacked": home_attacked}


# -- the settings an answer may change
def answer_settings(st):
    def camp_home(v):
        st.camp_home = KIRUNA if v == "Kiruna" else None
        st.barracks_rally = False       # (its rally is set again, to the new place)

    def barracks_home(v):
        st.barracks_home = bool(v)

    def no_dropship_budget(v):
        st.no_dropship_budget = bool(v)

    def again_when(v):
        st.again_at = next_reinforcements(st) + AGAIN_AFTER if v else 1e9

    def no_starport(v):
        st.starport_lost = bool(v)

    def launch_least(v):
        st.launch_least = v

    def lost(v):
        building_lost(st, v)

    return {"camp_home": camp_home, "barracks_home": barracks_home,
            "no_dropship_budget": no_dropship_budget, "again_when": again_when,
            "no_starport": no_starport, "launch_least": launch_least,
            "lost": lost}


def next_reinforcements(st):
    """Game seconds when the map next gives Norway men (data/schedule.json:
    an entry for Norway at a time, with AGAIN_MEN or more infantry), after
    now; 1e9 if none."""
    now = (st.clock.time() if st.clock is not None else 0) * timetable.GAME_RATE
    try:
        entries = timetable.load()
    except (OSError, ValueError):
        return 1e9
    ats = sorted(e["at"] for e in entries
                 if e.get("side") == int(SLOT) and e.get("at") is not None and
                 not e.get("rounds") and e["at"] > now and
                 sum(n for n, kind in e.get("units", [])
                     if kind in ("Infantry", "Veteran Infantry")) >= AGAIN_MEN)
    return ats[0] if ats else 1e9


# -- jobs only an answer starts
def men_selected(pic, also=()):
    """How many men a picture shows selected: one unit alone if it has
    Attack and is not an SCV; several by their pictures, those who can
    board (marines, Rifle and Elite Soldiers, tanks), with Attack shown
    (one Dropship alone shows its passengers' pictures, and has no
    Attack). SCVs, Dropships, fighters, Vultures and pictures not known
    are not men; `also`: kinds that count besides (the Light Tanks, the
    Vulture's picture, on a key of a retake they were put on)."""
    n = live.frames_shown(pic)
    if n < 2:
        return 1 if live.move_shown(pic) and live.attack_shown(pic) and \
            not live.scv_selected(pic) else 0
    if not live.attack_shown(pic):
        return 0
    return sum(1 for k in live.frame_kinds(pic, n) if k in BOARDERS or k in also)


def men_on_key(io, key, ordered=None, also=()):
    """An army key pressed, and the screen read once it shows the new
    selection: how many men it shows (0: none), and the panel. A key
    whose men are all dead holds nothing, and the game then leaves the
    old selection shown: unless that is men, it is not taken for the
    key's (an SCV at its depot, a building in the air or a Dropship is
    not sent with the army); nor is the panel of the men of the key just
    ordered (`ordered`), still shown."""
    before = panel_of(io.shot("count", keep=False))
    io.key(key)
    pic = settled(io, before, "count")
    panel = panel_of(pic)
    if ordered is not None and not panel_differs(ordered, panel):
        return 0, panel
    return men_selected(pic, also), panel


def key_also(st, key):
    """The kinds that count as men on an army key besides those who can
    board: the Light Tanks, on a key a retake put some on."""
    return ("vulture",) if key in st.army_tanks else ()


def _regroup(c):
    """Finland not taken: the attack stops; whoever is left walks back to
    Kiruna (only keys that still show men are ordered), and the
    Barracks, if still in the air, back out of reach by the camp."""
    io, st = c.io, c.st
    st.again_look = io.now()            # (a retake's count waits for them to be back)
    clear_modes(io)
    xy = live.minimap_point(KIRUNA[0] * T, KIRUNA[1] * T)
    men = keys = 0
    ordered = None
    for key in st.army_keys:
        n, panel = men_on_key(io, key, ordered, key_also(st, key))
        if not n:
            continue
        io.click(*xy, button="right")
        io.sleep(0.04)
        men, keys, ordered = men + n, keys + 1, panel
    barracks = ""
    if "Barracks" in st.lifted and "Barracks" not in st.landed:
        # (in the air it shows Move and no Attack; a key that holds
        # nothing leaves the men above shown, who have Attack. The card
        # is only the first button: Attack is read off the whole screen,
        # once it shows the new selection)
        before = panel_of(io.shot("barracks", keep=False))
        io.key(KEYS["Barracks"])
        pic = settled(io, before, "barracks")
        if live.move_shown(io.card()) and not live.attack_shown(pic):
            io.click(*live.minimap_point(*BARRACKS_WAIT), button="right")
            io.sleep(0.05)
            barracks = "; the Barracks back by the camp"
    io.log(f"norway: Finland not taken: {men} men on {keys} of the "
           f"{len(st.army_keys)} army keys walk back to Kiruna" + barracks)


# ------------------------------------------ the retake of Finland (trial 72)
# Trial 72 (build 7ece6df), and what the owner said of it: Norway failed
# to take Finland, did not commit all of its units to retake it, and then
# stood idle. Found in the recording:
# - the second gathering had eight boxes for the camp and Kiruna together
#   and spent them all at the camp; three of them ended in the screen's
#   edge zone, the view ran off east (live.EDGE_ZONE), and three of the
#   four keys were set from boxes drawn over other ground. The 68 men the
#   mines' turn had sent from the camp to Kiruna were never looked at;
# - the fail test counted the men waiting at Kiruna as "ours in Finland"
#   (93 to 151 pixels), so the attack was given its whole 150 s: for 100 s
#   "the army attacks Germany's buildings in turn" went to keys that held
#   nobody;
# - "Finland again" was a job for once: after the second failure nothing
#   gathered anybody, and to the end the crowd at Kiruna, five Light Tanks
#   at the camp and the marines made since stood where they were.
# Now a retake takes every man. The bot looks at each place where men
# gather, as often as men still stand there, and boxes them where it sees
# them. A box goes on an army key while one has room, and walks to the
# forming point on the way to Finland, out of the crowd, so that the next
# look shows who is still to be taken. When no key has room the keys are
# sent off, and every box from then on is ordered by itself, its whole way
# queued. After a failure the men at the gathering places are counted by
# eye every so often, and they go again when there are enough.
AGAIN_ENOUGH = 24              # men seen at the gathering places: with so many
                               # or more Finland is tried again (the owner, 11
                               # December 2026: "Are 24 men and a count every 20 s
                               # right for going again?" "Yes."; as many as the 24
                               # elite marines the map gives Germany there at
                               # 1:07; fighters and the mines' Vultures at the
                               # camp are seen as men too, a handful at most)
AGAIN_LOOK_EVERY = 20          # seconds between two counts of the men at the
                               # gathering places (confirmed with the 24 above; a
                               # count is a look at each place, about 0.4 s each;
                               # the Barracks makes five marines in that time at
                               # the most)
MINES_PICK_MOST = 60           # seconds a gathering waits at the most for the
                               # mines' job to pick its Vultures and clear the
                               # camp (a proposal: 19.8 s in one turn in trial
                               # 72; in steps, with the other jobs' turns in
                               # between, about 30 s; never for ever)
AGAIN_LOOKS = 3                # looks at one gathering place in a gathering,
                               # at the most: the second and third take those
                               # still standing where a box came back full (a
                               # box takes twelve, and a crowd hides men)
GATHER_BOXES = 12              # boxes in one look at the most (a dozen men a
                               # box: more than a look can show standing apart)
KEY_HOLDS = 12                 # units a number key holds, and a box takes (the
                               # game's own limit)
PEEL_TIME = 2.5                # seconds men ordered away are given to walk out
                               # of a look before the place is looked at again
                               # (a marine walks three tiles a second; a look
                               # is five tiles from its middle to its foot)
AGAIN_FORM = 8.0               # tiles from Kiruna toward the Finland spot: where
                               # the men put on a key form up (below what a
                               # look at Kiruna shows, and 6 tiles short of
                               # the Finland spot)
FORM_REACH = 3.5               # tiles round the forming point: men seen there
                               # are of the army already
SAME_LOOK = (6.0, 3.0)         # tiles: a place this near one looked at already
                               # is seen in that look (a look shows 26 by 10)
WAY_LONGEST = 6                # points of the way given to a box ordered by
                               # itself: the Finland spot and five of Germany's
                               # buildings (a point takes a quarter of a second
                               # to give)
FIGHT_VIEW = (137.0, 40.5)     # tiles: Helsinki, between Germany's bunkers and
                               # turrets: men ordered by their box end their
                               # way there, on no key, and are looked for
LOOK_HALF = (13.0, 5.0)        # tiles from a look's middle to its sides
FIGHT_NORTH = 28               # tile row: of ours in Finland's box only those
                               # south of it are in the fight (Kiruna is at row
                               # 16, the camp at 19, the forming point at 24,
                               # the Finland spot at 30)


def forming_point():
    """Where the men put on a key walk to while the rest are gathered:
    AGAIN_FORM tiles from Kiruna on the line to the Finland spot (a tile
    point)."""
    (kx, ky), (fx, fy) = KIRUNA, ARMY_STAGES[1][0]
    d = _math.hypot(fx - kx, fy - ky)
    return (kx + (fx - kx) * AGAIN_FORM / d, ky + (fy - ky) * AGAIN_FORM / d)


def gathering_places(st, game_now):
    """Where men are looked for before a retake, the crowd first: Kiruna
    (whoever is left walks back there, and the new marines gather there),
    wherever the camp's men were sent (st.camp_home), the camp, the field
    in Finland and Helsinki (who was ordered by his box and lives stands
    there, on no key); then the places where the map has given Norway men
    by now (data/schedule.json: the partisans at 1:32, the reserve at
    7:17, some 13 tiles west of the camp). A place that an earlier look
    shows is left out. Tile points."""
    out = []

    def add(p):
        if p is not None and not any(abs(p[0] - q[0]) <= SAME_LOOK[0] and
                                     abs(p[1] - q[1]) <= SAME_LOOK[1] for q in out):
            out.append((float(p[0]), float(p[1])))
    for p in (KIRUNA, st.camp_home, CAMP, LOAD_VIEW, FIGHT_VIEW):
        add(p)
    try:
        entries = timetable.load()
    except (OSError, ValueError):
        entries = []
    for e in sorted((e for e in entries
                     if e.get("side") == int(SLOT) and e.get("at") is not None and
                     not e.get("rounds") and e["at"] <= game_now and e.get("xy")),
                    key=lambda e: e["at"]):
        add((e["xy"][0] / T, e["xy"][1] / T))
    return out


def minimap_shows_ours(c, place):
    """Whether the minimap shows any of ours where a look at this place
    (a tile point) would show them. Kiruna and the camp are looked at
    whatever it shows (a few men beside a building are hidden by it on
    the minimap); the other places only then, so that a count costs two
    looks and not six while nobody stands there."""
    if c.watch is None or c.picture is None:
        return True
    (x, y), (w, h) = place, LOOK_HALF
    return ours_at(c, (x - w, y - h, x + w, y + h)) > 0


def light_tanks_free(st):
    """Whether the Light Tanks seen at a gathering place (the Vulture's
    picture) may go with the army: not while the five for the mines are
    still to be picked at the camp, or are picked and have not set off
    (they stand among the others, and a picture does not say which is
    which). Once the mines' five have gone, whoever is left is the
    army's."""
    return not st.extras or st.mine_stage == "done" or \
        (st.mine_stage == "mines" and st.mine_round >= 1)


def army_keys_free(st):
    """The number keys a new army may be put on: the army's own, less any
    that something else is on (the Vultures of the mines, the Dropships,
    those in flight), and less the first spare one while the Vultures or
    the Dropships have still to be given a key."""
    taken = {st.drop_key, st.vulture_key, st.flight_key, st.spare_flight}
    if (st.vulture_key is None and st.extras and st.mine_stage != "done") or \
            (st.drop_key is None and st.extras and st.drop_stage == "wait"):
        taken.add(SPARE_KEYS[0])
    return [k for k in ARMY_KEYS if k not in taken]


def men_standing(io, st, places, left=()):
    """The men seen standing at each of these places (tile points), by
    one look at each: counted by eye. A man two looks show is counted
    once. Fighters and Vultures show as men here (their pictures are
    read only once they are boxed); `left`: tile boxes known to hold
    nobody who fights on the ground (a gathering boxed them and read
    their pictures), not counted."""
    out, known = {}, []
    for place in places:
        view = look(io, *place)
        pic = io.shot("count", keep=False)
        if window_closed(io, pic, st):
            pic = io.shot("count", keep=False)
        n = 0
        for x, y in our_men(st, pic, view):
            tx, ty = tile_at(x, y, view)
            if any(abs(tx - a) < 0.2 and abs(ty - b) < 0.2 for a, b in known):
                continue
            known.append((tx, ty))
            if any(l <= tx <= r and t <= ty <= b for l, t, r, b in left):
                continue
            n += 1
        out[place] = n
    return out


def retake_way(watch, mapdata, picture):
    """The whole way of a retake, for men ordered once and never again
    (map points): the Finland spot, then Germany's bunkers that still
    stand, its turrets, and the rest of its buildings, each the nearest
    from the one before, WAY_LONGEST points at the most. If the minimap
    cannot be read: the Finland spot and the stages' own attacks after it
    (the bunkers' places)."""
    spot = ARMY_STAGES[1][0]
    way = [(spot[0] * T, spot[1] * T)]
    try:
        red = watch.others(picture, RED)
        left = [b for b in german_buildings(mapdata)
                if trial.near(red, (b[1], b[2]), GONE_REACH)]
    except Exception:
        return way + [(x * T, y * T) for (x, y), attack, wait in ARMY_STAGES[2:] if attack]
    for kinds in (("Bunker",), ("Missile Turret",), None):
        todo = [b for b in left if (b[0] in kinds if kinds else b[0] not in FIRST_KINDS)]
        while todo and len(way) < WAY_LONGEST:
            hx, hy = way[-1]
            nxt = min(todo, key=lambda b: (b[1] - hx) ** 2 + (b[2] - hy) ** 2)
            todo.remove(nxt)
            way.append((nxt[1], nxt[2]))
    return way


def send_way(io, way):
    """Whoever is selected attack-moves along a way of map points: to the
    first, and from there (Shift: queued) to each of the others in turn."""
    for i, (x, y) in enumerate(way):
        point = live.minimap_point(x, y)
        if i == 0:
            io.key("a")
            io.sleep(0.03)
            io.click(*point)
        else:
            io.combo("shift", "a")
            io.sleep(0.03)
            io.click_with("shift", *point)
        io.sleep(0.03)


def keys_set_off(io, st, mapdata):
    """The army keys' first order of a retake: an attack-move to the
    Finland spot (the gathering, the first stage, is done). The stages
    after it follow in their own time (army_into_finland)."""
    xy = ARMY_STAGES[1][0]
    order_army(io, st, (xy[0] * T, xy[1] * T), True)
    st.stage, st.stage_at = 2, io.now()
    io.log(f"norway: the army attacks at "
           f"{trial.place_name(mapdata or trial.load_map(), xy[0] * T, xy[1] * T)} "
           f"({xy[0]}, {xy[1]})")


def gather_bodies(men):
    """The men seen at a gathering place (screen points) as the bodies to
    box: neighbours together, a dozen to a body (what a key holds, and
    the most a box takes). A man who would be boxed alone is put with the
    nearest body in a box's reach that has room: a unit selected alone
    shows no small picture, and cannot be named."""
    bodies = bodies_for(men, per=KEY_HOLDS)
    for lone in [b for b in bodies if len(b) == 1]:
        if len(lone) != 1:
            continue                    # (another man alone has joined it)
        x, y = lone[0]
        near = [(min((q[0] - x) ** 2 + (q[1] - y) ** 2 for q in b), i)
                for i, b in enumerate(bodies)
                if b is not lone and len(b) < KEY_HOLDS and
                any(abs(q[0] - x) <= BOX_REACH and abs(q[1] - y) <= BOX_REACH for q in b)]
        if near:
            bodies[min(near)[1]].append((x, y))
            bodies = [b for b in bodies if b is not lone]
    return bodies


def gather_army(io, st, places, way, mapdata=None, follow=False):
    """Every man seen at these places (tile points) taken for an attack
    on Finland. Each place is looked at, and its men boxed where they are
    seen. Of each box only those who fight on the ground are kept: the
    men who can board, and the Light Tanks once the mines' five have gone
    (light_tanks_free); fighters, SCVs and Dropships stay where they are.
    While an army key has room the box goes on it (the first box of a key
    with Ctrl, the rest added with Shift, a dozen a key) and attack-moves
    to the forming point, out of the crowd. When no key has room, the box
    is ordered by itself, the whole `way` queued, the keys are sent off
    (keys_set_off), and every box after that is ordered by itself too:
    nobody is left standing because no key was free. A box takes a dozen
    at the most, and a crowd hides men: where a box came back full, where
    one of mixed kinds kept only some of those who fight, and where no
    box was drawn yet, the place is looked at again once those ordered
    have walked off (AGAIN_LOOKS looks at the most), and whoever is seen
    there still is taken. Returns (the men on keys, the men ordered by
    their box, whether the keys were sent off). `follow`: a retake is
    running and these are men who came since (_follow): the army's keys
    are the army's, so every box is ordered by itself along the whole
    way, and the keys, their count and the stage are left as they are.
    The boxes that held nobody who fights on the ground are kept
    (st.gather_left): the looks for men to follow do not count them, or
    box them again."""
    free = [] if follow else army_keys_free(st)
    keys, held = [], {}
    if not follow:
        st.army_tanks = set()
    form = forming_point()
    also = ("vulture",) if light_tanks_free(st) else ()
    loose, off = 0, follow
    left = st.gather_left if follow else []     # tile boxes that held nobody who fights
    for place in places:
        # (a place south of the forming point is in Finland already: its
        # men are not walked back north, so one look is all it gets)
        peel = place[1] < form[1]
        still, last = None, -1e9        # tile boxes where men may stand yet
        for again in range(AGAIN_LOOKS if peel else 1):
            if again:
                # (those ordered walk out of the look first: seen again,
                # they would be boxed a second time)
                io.sleep(max(0.0, last + PEEL_TIME - io.now()))
            clear_modes(io)
            view = look(io, *place)
            pic = io.shot("men", keep=False)
            if window_closed(io, pic, st):
                pic = io.shot("men", keep=False)

            def far(p):
                tx, ty = tile_at(p[0], p[1], view)
                return _math.hypot(tx - form[0], ty - form[1])

            def tiles(b):
                return tile_at(b[0], b[1], view) + tile_at(b[2], b[3], view)

            def inside(p, rects):
                tx, ty = tile_at(p[0], p[1], view)
                return any(l <= tx <= r and t <= ty <= b for l, t, r, b in rects)
            men = [p for p in our_men(st, pic, view)
                   if far(p) > FORM_REACH and not inside(p, left)
                   and (still is None or inside(p, still))]
            # (a box the panel's corner has cut off the men it was for is not
            # drawn: it would be a box where none is seen; they are taken
            # from another look. The boxes nearest the forming point first:
            # those sent there do not walk through a box still to be drawn)
            boxes = [b for b, body in ((box_round(body), body)
                                       for body in gather_bodies(men))
                     if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for x, y in body)]
            boxes.sort(key=lambda b: far(((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)))
            more = [tiles(b) for b in boxes[GATHER_BOXES:]]
            for box in boxes[:GATHER_BOXES]:
                shown = boxed(io, box)
                raw = live.frames_shown(shown)
                fit = sum(1 for k in (live.frame_kinds(shown, raw) if raw >= 2 else ())
                          if k in BOARDERS or k in also)
                # (a unit a box took alone shows its large picture, which is
                # not named: it goes along unless one of the mines' Vultures
                # could be standing there)
                n, what = take_boarders(io, alone=bool(also), pic=shown, also=also)
                if not n:
                    # (fighters, the mines' Vultures, an SCV, a building's
                    # lamp: not boxed again in this gathering)
                    left.append(tiles(box))
                    if what == "nothing that moves":
                        st.not_men.append(tile_at((box[0] + box[2]) / 2,
                                                  (box[1] + box[3]) / 2, view))
                    continue
                if raw >= KEY_HOLDS or n < fit:
                    more.append(tiles(box))
                last = io.now()
                key = None if off else next((k for k in keys
                                             if held[k] + n <= KEY_HOLDS), None)
                if key is not None:
                    io.combo("shift", key)
                elif not off and len(keys) < len(free):
                    key = free[len(keys)]
                    keys.append(key)
                    held[key] = 0
                    io.combo("ctrl", key)
                if key is not None:
                    held[key] += n
                    if "vulture" in also and "vulture" in what:
                        st.army_tanks.add(key)
                    io.sleep(0.04)
                    if peel:
                        trial.attack_move(io, form[0] * T, form[1] * T)
                    continue
                send_way(io, way)       # (no key has room: by its box, at once)
                loose += n
                if not off:
                    # the keys go now, so that the boxes after this one
                    # follow the army and do not walk ahead of it
                    off = True
                    st.army_keys, st.army_held = list(keys), dict(held)
                    if keys:
                        keys_set_off(io, st, mapdata)
            if not more:
                break
            still = more
    if not follow:
        st.army_keys, st.army_held = list(keys), dict(held)
    st.gather_left = left
    clear_modes(io)
    return sum(held.values()), loose, off


def keys_with_men(io, st):
    """The army keys of a retake read by eye: those that show no men any
    more are taken off the army (the game leaves the old selection shown
    for a key that holds nothing, and an order would go to whatever that
    is). The keys left; with none, st.again_empty says so to the fail
    test, and the retake ends at once."""
    alive, ordered = [], None
    for key in st.army_keys:
        n, panel = men_on_key(io, key, ordered, key_also(st, key))
        if n:
            alive.append(key)
            ordered = panel
    if len(alive) < len(st.army_keys):
        io.log(f"norway: {len(st.army_keys) - len(alive)} of the {len(st.army_keys)} "
               f"army keys show no men any more" +
               ("" if alive else ": nobody is left on the keys"))
    st.army_keys = alive
    st.again_empty = not alive
    return alive


def _again_due(c):
    """A count of the gathering places is due: the time the table set has
    come (the first retake: the next reinforcements), the regroup of the
    last failure has been ordered, and the last count (or that regroup)
    is AGAIN_LOOK_EVERY old."""
    io, st = c.io, c.st
    regroup = st.jobs.by_name.get("regroup at Kiruna") if st.jobs is not None else None
    if regroup is not None and regroup.on and not regroup.ended():
        # (the regroup of the failure first: it calls back the keys of the
        # attack that failed, and must not find a new army on them)
        return False
    if camp_busy(c):
        return False
    return game_seconds(io, st, c.t0) >= st.again_at and \
        io.now() - st.again_look >= AGAIN_LOOK_EVERY


def camp_busy(c):
    """The mines' job is at work among the men at the camp: no gathering,
    and no following, boxes there meanwhile."""
    io, st = c.io, c.st
    if st.extras and st.mine_stage in ("vultures", "camp") and \
            io.now() < st.spawn_began + MINES_PICK_MOST:
        # (the mines' five are being picked and the camp's men sent off, a
        # box a turn now, with the other jobs' turns in between: a gathering
        # begun between two of those turns would box the men the camp's
        # clearing has still to send, and that clearing would then send
        # men of the new army's keys back to Kiruna)
        return True
    if st.extras and st.mine_stage == "mines" and st.mine_round == 0 and \
            io.now() < st.mine_next + AGAIN_LOOK_EVERY:
        # (the mines' five are picked and have not left the camp yet, which
        # they do CAMP_CLEAR_WAIT after the camp's men were sent off: until
        # then the Light Tanks they stand among cannot be told from them,
        # and the camp's men are still on the road to Kiruna)
        return True
    return False


def _again_done(c):
    """The job "Finland again" is done once the attack it started is under
    way; the next failure starts it afresh (the table)."""
    st = c.st
    job = st.jobs.by_name.get("Finland") if st.jobs is not None else None
    if job is not None and not job.ended() and st.again_started == job.attempt:
        return "the army has set off"
    return None


def _again(c):
    """A retake of Finland: the first when the next reinforcements have
    come, and one after every failure. The men standing at the gathering
    places are counted by eye; with AGAIN_ENOUGH or more every one of
    them is gathered (gather_army) and the army goes at Finland again:
    the keys by the stages from the second (all attack-moves now), the
    men beyond the keys by their box along the whole way. With fewer it
    waits, and counts again AGAIN_LOOK_EVERY later."""
    io, st = c.io, c.st
    st.again_look = io.now()
    sure = [(float(p[0]), float(p[1])) for p in (KIRUNA, st.camp_home, CAMP) if p]
    places = [p for p in gathering_places(st, game_seconds(io, st, c.t0))
              if p in sure or minimap_shows_ours(c, p)]
    seen = men_standing(io, st, places)
    total = sum(seen.values())
    if total < AGAIN_ENOUGH:
        if total != st.again_seen:
            st.again_seen = total
            io.log(f"norway: {total} men seen at the gathering places: Finland "
                   f"is tried again with {AGAIN_ENOUGH} or more")
        return
    st.again_seen = None
    base = ours_at(c, AGAIN_AREA) \
        if c.watch is not None and c.picture is not None else 0
    way = retake_way(c.watch, c.mapdata, c.picture)
    men, loose, off = gather_army(io, st, [p for p in places if seen[p]], way, c.mapdata)
    if not men and not loose:
        io.log(f"norway: {total} seen at the gathering places, and none of "
               f"them who can fight on the ground: Finland is not tried again yet")
        return
    if st.army_keys and not off:
        keys_set_off(io, st, c.mapdata)
    elif not st.army_keys:
        st.stage, st.stage_at = len(ARMY_STAGES), io.now()
    st.finland_again_at = st.clock.time() if st.clock is not None else io.now()
    st.clear_looks, st.targets, st.chain = 0, None, []
    st.last_clean = io.now()
    st.again_px, st.again_loose, st.again_empty = base, loose, False
    st.follow_look, st.follow_at, st.followed = io.now(), None, 0   # (who comes
    st.again_goes += 1                  # from now on follows in groups: _follow)
    st.finland_lost, st.finland_words = situation.Fact(False), None
    io.log(f"norway: Finland again ({men} men on {len(st.army_keys)} army keys"
           + (f", {loose} more ordered by their box along the whole way" if loose else "")
           + f"; {total} seen at the gathering places, {st.again_px} of our "
           f"pixels at the camp and Kiruna)")
    if st.again_goes > 1:
        line = f"Norway: we go at Finland again with {men + loose} men."
        if not any(l.startswith("Norway: we go at Finland again") for l in st.to_say):
            st.to_say.append(line)
    job = st.jobs.by_name["Finland"]
    st.jobs.start(job, "the men at the gathering places")
    st.again_started = job.attempt


# The owner, 11 December 2026: "While a retake is running, should marines
# made meanwhile follow in groups? Now they wait at Kiruna for the next
# go." "Yes." While a retake runs, the gathering places north of the
# forming point (Kiruna, where the camp's men were sent, the camp, where
# the map has given Norway men) are counted by eye every FOLLOW_LOOK_EVERY,
# as the gathering counts them. With FOLLOW_GROUP or more seen, the men
# there are boxed where they are seen, a dozen a box at the most, and each
# box is ordered by itself along the retake's whole way, with attack-moves
# (gather_army's own boxes, with the army's keys left alone). They are of
# the fight from then on: counted in it by the minimap as everyone there
# is, on no key, like the men a gathering orders by their box.
FOLLOW_GROUP = KEY_HOLDS       # men seen at the gathering places while a retake
                               # runs: with so many or more they follow (a
                               # proposal: a dozen, what one box takes and the
                               # game lets one box select; the owner said "in
                               # groups", not man by man. The Barracks makes five
                               # marines in 20 s at the most, so a group is about
                               # every third look)
FOLLOW_LOOK_EVERY = AGAIN_LOOK_EVERY    # seconds between two counts of them (a
                               # proposal: the 20 s of the count for going again,
                               # which the owner confirmed for that)
FOLLOW_LAST = AGAIN_FEW_AFTER  # clock seconds before a retake's time is up
                               # (AGAIN_MOST) from which no group is sent: it
                               # would not have its time to walk in before the
                               # retake is judged, and would walk in as the army
                               # is called back; they wait for the next go


def retake_running(st):
    """A retake of Finland is under way: one has set off, Finland is not
    cleared, and the job "Finland" is at the go that retake started and
    has not ended (failed, it is over: the next go gathers everyone)."""
    job = st.jobs.by_name.get("Finland") if st.jobs is not None else None
    return st.finland_again_at is not None and not st.finland_clear and \
        job is not None and not job.ended() and st.again_started == job.attempt


def _follow_due(c):
    """A count of the men to follow is due: a retake runs, with more than
    FOLLOW_LAST of its time left, the last count (or the retake's setting
    off) is FOLLOW_LOOK_EVERY old, and the mines' job is not at work among
    the men at the camp."""
    io, st = c.io, c.st
    if not retake_running(st) or io.now() - st.follow_look < FOLLOW_LOOK_EVERY:
        return False
    clock = st.clock.time() if st.clock is not None else io.now()
    return clock - st.finland_again_at < AGAIN_MOST - FOLLOW_LAST and not camp_busy(c)


def _follow(c):
    """The men who came to the gathering places while a retake runs are
    counted by eye; FOLLOW_GROUP or more follow the army, each box
    ordered by itself along the retake's way (the way as it is now:
    Germany's buildings that still stand). Fewer wait, and are counted
    again FOLLOW_LOOK_EVERY later. Boxes known to hold nobody who fights
    on the ground (the fighters at the camp) are not counted."""
    io, st = c.io, c.st
    st.follow_look = io.now()
    form = forming_point()
    sure = [(float(p[0]), float(p[1])) for p in (KIRUNA, st.camp_home, CAMP) if p]
    places = [p for p in gathering_places(st, game_seconds(io, st, c.t0))
              if p[1] < form[1] and (p in sure or minimap_shows_ours(c, p))]
    seen = men_standing(io, st, places, st.gather_left)
    total = sum(seen.values())
    if total < FOLLOW_GROUP:
        return
    way = retake_way(c.watch, c.mapdata, c.picture)
    _, sent, _ = gather_army(io, st, [p for p in places if seen[p]], way, c.mapdata,
                             follow=True)
    if not sent:
        io.log(f"norway: {total} seen at the gathering places while the retake "
               f"runs, and none of them who can fight on the ground: nobody follows")
        return
    st.again_loose += sent
    st.followed += sent
    st.follow_at = st.clock.time() if st.clock is not None else io.now()
    io.log(f"norway: {total} men seen at the gathering places while the retake runs: "
           f"{sent} follow the army, ordered by their boxes along the whole way "
           f"({st.followed} have followed this retake)")


def _air_due(c):
    """The fighters' own job (bot/norway_air.py): its own test."""
    from bot import norway_air
    return norway_air.due(c)


def _air(c):
    from bot import norway_air
    norway_air.turn(c)


def _tell_due(c):
    since = c.io.now() - c.st.last_chat
    return bool(c.st.answers) and since >= ANSWER_GAP or \
        bool(c.st.to_say) and since >= trial.CHAT_EVERY


def _tell(c):
    st = c.st
    if st.answers:                      # an ally's word is answered first
        trial.say(c.io, st, answer_line(st, st.answers.pop(0)), force=True)
    else:
        trial.say(c.io, st, st.to_say.pop(0), force=True)


# -------------------------------------------- home attacked (step 7.7)
HOME_REGIONS = ("Oslo 1000", "Kiruna 200")     # the board's areas that are home
                               # (the owner: Oslo, the camp, Kiruna; the camp
                               # lies in Kiruna's area)
DEFEND_EVERY = 6               # seconds between orders to the men at home while
                               # the enemy is there (new men come to the field)
DEFEND_BOXES = 4               # boxes of men at the field in one turn, at most


def attack_setting_off(st):
    """The first attack on Finland still has stages to give: the army is
    gathering at Kiruna or walking into Finland, and gets an order every
    few seconds (ARMY_STAGES)."""
    return st.finland_again_at is None and not st.finland_clear and \
        st.stage < len(ARMY_STAGES) and job_on(st, "Finland")


def _defend_due(c):
    st = c.st
    if st.home_attack is None:
        return False
    if oslo_attacked(st) and not st.oslo_looks and job_on(st, "Oslo look"):
        return False                    # (Oslo is looked at first: step 7b.4)
    if not oslo_attacked(st) and attack_setting_off(st):
        # (trial 72: Germany's men came up to Kiruna at 0:21, while the army
        # gathered there. The defence took the four keys for an order of
        # its own, a turn of 2.85 s, and the attack at the Finland spot
        # went out at 25.2 s for 22.7 s; the alarm was over before the
        # defence's order was given. The army is at Kiruna then, and its
        # next order is an attack-move through the enemy: the stages are
        # the defence until the last is given. Oslo's alarm is as it was)
        return False
    return st.defend_part == "keys" or c.io.now() - st.defend_at >= DEFEND_EVERY


def job_on(st, name):
    """Whether one of Norway's jobs is switched on and has not ended."""
    job = st.jobs.by_name.get(name) if st.jobs is not None else None
    return job is not None and job.on and not job.ended()


def _defend(c):
    """The men at home sent against the enemy at our buildings there (the
    table's "home attacked"), an attack-move to where he stands: in one
    turn the men waiting at the field in Finland (most of the army while
    the Dropships load), boxed where they are seen, men only; in the next
    the army keys that show men (a key whose men are all dead or aboard
    leaves the old selection shown, and nothing is ordered then: whatever
    was shown before the first key is not taken for a key's men, be it
    the last box just sent or a drop's men). Again every DEFEND_EVERY
    seconds while he is there: new men come to the field. A turn is
    short, so the first order goes within a second of the answer."""
    io, st = c.io, c.st
    name, (tx, ty) = st.home_attack
    xy = (tx * T, ty * T)
    clear_modes(io)
    if st.defend_part == "field":
        st.defend_at = io.now()
        st.defend_part = "keys"
        view = look(io, *LOAD_VIEW)
        pic = io.shot("defend", keep=False)
        sent = 0
        if not window_closed(io, pic, st):
            for box in boxes_for(our_men(st, pic, view))[:DEFEND_BOXES]:
                count, _ = take_boarders(io, alone=False, pic=boxed(io, box))
                if count:
                    trial.attack_move(io, *xy)
                    sent += count
            clear_modes(io)
        st.defend_said = f"{sent} men at the field"
        return
    st.defend_part = "field"
    men = keys = 0
    ordered = panel_of(io.shot("count", keep=False))
    for key in st.army_keys:
        n, panel = men_on_key(io, key, ordered)
        if not n:
            continue
        trial.attack_move(io, *xy)
        men, keys, ordered = men + n, keys + 1, panel
    io.log(f"norway: home attacked by {situation._plain(name)}: {st.defend_said} and "
           f"{men} men on {keys} of the {len(st.army_keys)} army keys attack-move "
           f"to {tx:.0f}, {ty:.0f}")


# --------------------------------------- step 7b.5: lost buildings rebuilt
# The owner, 4 December 2026 (answer 11 after step 7): a lost Barracks,
# Command Center or Starport is rebuilt (the bot tries to), not given up.
# Its row of the table ("the Barracks lost", "the Starport lost", "the
# Command Center lost") takes the building out of the landed ones (nothing
# clicks or keys it then, and the board's test of it rests) and starts its
# job, which builds a new one when the map allows it: money, a place, a
# free SCV, and what it needs (a Barracks a Command Center, which may be
# in the air; a Starport a Factory). The numbers are the map's (its UNIx
# section): each costs its price in minerals and the same again in gas,
# which the tax pays alike, so the minerals are read; build times are at
# the Fastest speed. The owner confirmed the rebuild on 5 December 2026
# (docs/norway-notes.md, "The owner's answers, 5 December 2026"): the
# money's first call at a tax, also while the enemy is at home, and the
# 12 s and three looks before a building is named gone. The other numbers
# here are proposals, and none of it has been played (the notes of 5
# December 2026 say what must be seen live first).
#
# The Factory (the owner, 5 December 2026: "Should a lost Factory be
# rebuilt?" "Yes."). Norway's Factory floats over Shetland from the
# opening on, on no key, and our men stand under it: neither a key nor
# the minimap can tell that it is gone. The one sign held is the game's:
# with no Factory the Starport's button on the SCV's V menu is grey, and
# its key gives neither a footprint nor the error line. So a lost Factory
# is noticed only when a Starport is to be rebuilt, which is also the only
# time Norway needs one: the Starport's rebuild then waits, the row "the
# Factory lost" starts the Factory's (V, then F: 800 minerals, 94.5 s, and
# it needs a Barracks), and the Starport is placed once the Factory
# stands. The new Factory stays on the ground where it is built (beside
# the SCVs). Lost again, it is known the same way, at the next Starport,
# and built where it stood.
REBUILD_ORDER = ("Barracks", "Factory", "Starport", "Command Center")
                               # (marines are the army; the Factory before the
                               # Starport that needs it)
REBUILD = {
    "Barracks": dict(menu="b", key="b", price=500, build=37.8, needs="Command Center"),
    "Factory": dict(menu="v", key="f", price=800, build=94.5, needs="Barracks"),
    "Starport": dict(menu="v", key="s", price=800, build=78.8, needs="Factory"),
    "Command Center": dict(menu="b", key="c", price=700, build=63.0, needs=None),
}
TOWER_KEY, TOWER_PRICE, TOWER_BUILD = "c", 500, 31.5   # the Starport's Control Tower
REBUILT_JOB = {"Barracks": "marines", "Starport": "Murmansk",
               "Command Center": "Command Center landing"}
                               # the job whose failure each row names: started again
                               # once a new one stands, which arms the row for a
                               # second loss (a once-row is keyed by that job's go).
                               # (The Factory's row is a standing one: it comes
                               # again by itself at a second loss)
REVIVES = {"Command Center": ("Barracks", "no Command Center"),
           "Barracks": ("Factory", "no Barracks"),
           "Factory": ("Starport", "no Factory")}
                               # a building rebuilt: the rebuild given up for want
                               # of it (and why it was) is begun again
NO_NEED = {"Starport": "no Factory", "Barracks": "no Command Center",
           "Factory": "no Barracks"}    # its button refused: what is missing
STANDING = ("scvs", "done")    # a rebuild's stages once the new building stands
REBUILD_TRIES = 3              # tries a building (a placement, and the check that
                               # it started), then it is given up and said
TAX_EVERY = 300                # game seconds between taxes (the first at TAX_AT)
TAX_HOLD = 45                  # game seconds from a tax in which the rebuild whose
                               # turn it is has the money's first call (at most),
                               # before marines and Dropships (the owner, 5
                               # December 2026: right also while the enemy is at
                               # home)
TAX_READ = 10                  # game seconds after a tax before the minerals read
                               # are taken for the tax's (the board's middle of its
                               # last three readings); still short then, the rebuild
                               # waits for the next tax and lets the money go
SCV_SPEED = 3.6                # tiles a second an SCV walks (Fastest; reckoned)
WALK_SLACK = 1.4               # times the straight line (the way round water)
START_SLACK = 8                # seconds past its walk before a start is taken as missed
                               # (nothing is placed when a tax would fall in that
                               # time: the tax would hide the price taken)
START_SHARE = 0.9              # of the price gone from the minerals: it has started
BUILT_SLACK = 6                # seconds past its build time before it is clicked
BUILT_AGAIN = 10               # seconds between looks at one found unfinished
BUILT_LOOKS = 6                # such looks before it is given up (its SCV lost?):
                               # the Starport's tower, and a building the minimap
                               # shows where no click took it. A building seen
                               # unfinished on its card: FINISH_* below
# The owner, 5 December 2026: "A building left half-built because its SCV
# died is left as it is. Should another SCV finish it?" "Yes." The sign
# that building has stopped: the click on its place still shows only
# Cancel when its build time is past, at FINISH_LOOKS looks running. The
# price was seen taken when it started, so the time it would stand is
# known to a second or two; a building whose SCV is at work stands by
# then. Then one SCV, selected alone by its key, is right-clicked onto
# the building's place (an SCV right-clicked on an unfinished building of
# ours takes up the work); the building itself is never selected for
# this, and no key is pressed with it selected. It is looked at again
# every FINISH_AGAIN until it stands; still unfinished a whole build time
# after the SCV could have got there, another is sent, FINISH_TRIES in
# all, then it is given up and said, as before.
FINISH_LOOKS = 2               # looks that found only Cancel, past its build time,
                               # before an SCV is sent: BUILT_SLACK and BUILT_SLACK
                               # + BUILT_AGAIN (6 s and 16 s) past the time it would
                               # stand. (Sent in vain to a building whose own SCV is
                               # only late, it costs that SCV's walk and no more)
FINISH_TRIES = 2               # SCVs sent to finish one building (Norway has two)
FINISH_AGAIN = 20              # seconds between looks while the SCV sent is on its
                               # way or at work (each look selects the building for
                               # a moment: not more often than is needed)
BUILT_CLICKS = [(0.0, 0.0), (0.0, -0.8), (-1.2, 0.0)]   # tiles from its middle
                               # clicked in turn (a unit in front takes a click)
REBUILD_EVERY = 1.0            # seconds between a rebuild's turns
LIFT_SEEN = 1.5                # seconds Move is waited for after L (lift() saw it
                               # within 0.55 s in play); not by then, its key is
                               # read again at its next turn, and L given again
PLACED_SEEN = 1.0              # seconds the SCV's own buttons are waited for after
                               # the click that places a building
STOOD_AGAIN = 0.1              # seconds before a building's buttons, once seen,
                               # are read once more (a stray read is not a
                               # building standing: one under construction
                               # declared standing would be clicked, and Esc
                               # given, as a standing one is)
NO_MENU_READS = 5              # an SCV's menu not shown this often in a row: a try
NOT_ALLOWED_READS = 2          # the building's key giving neither a footprint nor
                               # the game's error line this often: what it needs is
                               # missing (its button is grey)
ENEMY_THERE = 3                # of the enemy's minimap pixels by a spot: he holds it
ENEMY_REACH = 5                # minimap pixels round the spot looked at (4 tiles)
ENEMY_WAIT = 10                # seconds before a spot he holds is looked at again
STARPORT_HOME = [(116.0, 23.5), (116.0, 27.0), (109.0, 23.5)]
                               # middles (tiles) by the camp where a new Starport is
                               # built when the enemy holds Murmansk (the owner, 5
                               # December 2026: "Should it be built at home with
                               # its own tower (500 more)?" "Yes."). West of the
                               # three places the Barracks takes by the camp
                               # (BARRACKS_HOME: tiles 120 to 131 across), each with
                               # the two tiles on its right left free for the
                               # Control Tower, and all three within one view. A
                               # proposal, chosen off the map's numbers, not off a
                               # picture of the ground: a spot the game shows red
                               # is passed over, and it is untried live
PORT_HOME_FAR = 12             # tiles from Murmansk's Starport place: one built
                               # farther off than this was built at home (it does
                               # not lift to take Murmansk's tower: it builds one)
FACTORY_BY_SCVS = [(SCV_WAIT[0] + 4.0, SCV_WAIT[1] - 4.0),
                   (SCV_WAIT[0] - 4.0, SCV_WAIT[1] - 4.0)]
                               # middles (tiles) where a new Factory is built: on
                               # the other side of the SCVs from the Command
                               # Center's spots below, the Dropships' repair spot
                               # between the two left free. A proposal, chosen off
                               # the map's numbers, not off a picture of the ground:
                               # a spot the game shows red is passed over (the
                               # footprint is read), and it is untried live
CC_BY_SCVS = [(SCV_WAIT[0] + 4.0, SCV_WAIT[1] + 1.5),
              (SCV_WAIT[0] - 4.0, SCV_WAIT[1] + 1.5)]
                               # middles (tiles) beside where the SCVs wait: the
                               # Command Center's when the enemy holds its old
                               # place (untried live)
NEW_SCVS = 2                   # SCVs made at a rebuilt Command Center
NEW_SCVS_OUT = 8               # seconds until both are out
NEW_SCVS_NEAR = 5              # tiles from its middle they are looked for in, on
                               # the game screen (they come out on whichever
                               # side is free: below the home one, 91, 54.5)
NO_SCV_READS = 4               # reads of the SCVs' key that showed no SCV,
NO_SCV_AGAIN = 3               # this many seconds apart, before it is taken to
                               # hold none (a late answer shows the old
                               # selection just as an empty key does)
BUILT_SEEN = 1.5               # seconds the click on a new building is waited
                               # for (as LIFT_SEEN: the game answered 0.55 s
                               # late in play)
BUILDING_PIXELS = 12           # of our colour on the minimap within GONE_REACH
                               # of a spot (25 pixels; a 4 by 3 building
                               # fills about 15 of them): a building stands
                               # (or is being built) there, not an SCV alone
                               # (one or two) or a few men (the third review:
                               # at 6, three men would do)
CARD_AREA = (1590, 780)        # screen: right of and below this is the command
                               # card (its buttons: a click there may bring up
                               # a mode, as a key may)


class Rebuild:
    """One lost building's rebuild, as its job goes. Its stages: "money"
    (to be placed when the money and an SCV allow), "walk" (placed: the
    SCV on its way, the price not yet taken), "building" (started: never
    clicked or keyed until its build time is past), then for the Starport
    "tower" (on key 7, lifted, to land on Murmansk's Control Tower),
    "down" (told to land on it) or "back" (no tower there: down where it
    was built, then a tower built, as part "tower": "money", "walk",
    "building"; it stands once key 7 shows the Starport's own buttons, not
    only Cancel); every step of the Starport's read off key 7 once the
    panel shows what the key holds (port_on_key); for the Command Center
    "scvs" (two new SCVs coming out); and "done" or "given up"."""

    def __init__(self, kind, where=None):
        self.kind, self.where = kind, where     # where it stood (its middle, tiles)
        self.stage, self.part = "money", "build"
        self.due_at = None              # game seconds: the money looked at from then
                                        # (None: at once, if it is there)
        self.next = -1e9                # its next turn not before (real seconds)
        self.tries = self.not_allowed = self.no_scv = self.no_menu = 0
        self.looks = self.misses = self.lands = self.scv_looks = 0
        self.gone_reads = 0             # the Starport's key read empty, running
        self.asked_factory = False      # the Starport: a new Factory was asked for
        self.finishes = self.finish_asks = 0    # SCVs sent to finish it; times asked
        self.finish_until = None        # the SCV sent has until then to finish it
        self.finish_due = False         # an SCV is to be sent at its next turn
        self.home = False               # the Starport: built at home, not by Murmansk
        self.men = False                # a click on the new building took a unit
        self.late = False               # taken as not started by the minerals: its
                                        # SCV may only be later than reckoned
        self.spot = self.scv = self.money_before = None
        self.placed_at = self.walk_until = self.started_at = self.land_at = None
        self.back = False               # the Starport: no tower to take, so it lands
                                        # back where it was built and builds one
        self.said = set()
        self.why = ""

    def what(self):
        return "Starport's Control Tower" if self.part == "tower" else self.kind


def building_lost(st, kind):
    """A building lost (an answer's setting, "lost"): out of the landed
    ones, so that nothing clicks or keys it and the board's test of it
    rests; its reads start again from none; and a rebuild of it begins."""
    if kind not in REBUILD:
        return
    st.landed.discard(kind)
    st.no_building[kind] = 0
    st.rebuild[kind] = Rebuild(kind, st.at.get(kind))
    if kind == "Factory":
        st.factory_lost = True          # (a Starport's rebuild waits for it)
    if kind == "Barracks":
        st.barracks_new, st.barracks_enemy = False, None
    if kind == "Starport":
        st.starport_lost = True         # (no Dropships ordered until it stands)
        st.drop_queued = 0              # (its queue went with it)


def next_tax(game):
    """Game seconds of the first tax at or after `game`."""
    if game <= TAX_AT:
        return TAX_AT
    return TAX_AT + -(-(game - TAX_AT) // TAX_EVERY) * TAX_EVERY


def factory_row(st):
    """Whether the table of answers has a row that rebuilds a lost Factory
    and acts (without one the Starport is given up for want of a Factory,
    as before the owner's answer)."""
    jobs = st.jobs
    answers = jobs.answers if jobs is not None else None
    return answers is not None and "Factory rebuild" in jobs.by_name and any(
        s.get("sign") == "factory_lost" and answers.acts(jobs, s)
        for s in answers.situations)


def rebuild_needs(st, r):
    """What a rebuild waits for: None (nothing), "wait" (a building it
    needs is being rebuilt), or why it can never be done (the chat's)."""
    if r.part == "tower":
        return None
    need = REBUILD[r.kind]["needs"]
    if need == "Command Center":
        cc = st.rebuild.get("Command Center")
        if cc is not None and cc.stage == "given up":
            return "no Command Center"
        if cc is not None and cc.stage not in STANDING:
            return "wait"
    if need == "Factory":
        f = st.rebuild.get("Factory")
        if f is not None and f.stage == "given up":
            return "no Factory"
        if st.factory_lost or (f is not None and f.stage not in STANDING):
            return "wait"               # (the Factory's rebuild; the row "the
                                        # Factory lost" begins it)
    if need == "Barracks":
        b = st.rebuild.get("Barracks")
        if b is not None and b.stage == "given up":
            return "no Barracks"
        if b is not None and b.stage not in STANDING:
            return "wait"
    return None


def next_rebuild(st):
    """The rebuild whose turn it is for the money and an SCV, or None.
    One is placed at a time (its start is told by the minerals), in the
    order of the work: the Barracks, the Factory (only ever wanted for a
    Starport that waits for it), the Starport, the Command Center;
    the Command Center first when the Barracks waits for it, or when
    fewer than two SCVs are left."""
    if any(r.stage == "walk" for r in st.rebuild.values()):
        return None
    waiting = [k for k in REBUILD_ORDER
               if k in st.rebuild and st.rebuild[k].stage == "money"]
    if "Command Center" in waiting and (st.scv_count < 2 or (
            "Barracks" in waiting and
            rebuild_needs(st, st.rebuild["Barracks"]) == "wait")):
        return "Command Center"
    for k in waiting:
        if rebuild_needs(st, st.rebuild[k]) != "wait":
            return k
    return None


def rebuild_holds(st, game):
    """True while a rebuild has the money's first call: a building placed
    whose price is not yet taken (its start is told by the minerals), or
    the rebuild whose turn it is, from the tax it waits for until TAX_HOLD
    game seconds after. Marines and Dropships wait meanwhile; nothing is
    kept back between taxes."""
    if any(r.stage == "walk" for r in st.rebuild.values()):
        return True
    k = next_rebuild(st)
    if k is None:
        return False
    r = st.rebuild[k]
    return r.due_at is not None and r.due_at <= game < r.due_at + TAX_HOLD


def minerals_now(st, picture):
    """The minerals: the board's (the middle of its last three readings),
    else read off the pass's picture; None if neither can tell."""
    m = getattr(st.board, "minerals", None) if st.board is not None else None
    if m is None and picture is not None:
        from eyes import numbers
        m = numbers.read_minerals(picture)
    return m


MINERALS_SAME = 0.15           # seconds the minerals must read the same before
                               # they are acted on (the game counts them up
                               # and down to a new sum)
MINERALS_MOST = 1.5            # no such reading by then: they cannot be told


def minerals_read(io, label="minerals"):
    """The minerals as the screen shows them now: read every few
    hundredths of a second until they have read the same for
    MINERALS_SAME (a number still counting towards a new sum, or one
    misread, is not acted on), or None if they have not by MINERALS_MOST,
    or cannot be read. The board's are the middle of its last three
    readings, up to three seconds old: what was spent a moment ago is
    still in them (the review of step 7b.5: taken as the minerals before
    a building's price, an earlier spend was read as the price paid)."""
    from eyes import numbers
    start = io.now()
    value, since = None, start
    while True:
        got = numbers.read_minerals(io.shot(label, keep=False))
        now = io.now()
        if got is None or got != value:
            value, since = got, now
        elif now - since >= MINERALS_SAME:
            return value
        if now - start >= MINERALS_MOST:
            return None
        io.sleep(SETTLE_EVERY)


def card_until(io, test, label="card", whole=False, longest=SETTLE_MOST):
    """The screen once `test` holds for it, looked at every few hundredths
    of a second from just after a key or a click (the game answers a
    little late), or as it is after `longest`: never a read after a fixed
    short wait. `whole`: the whole screen (the game's error line is above
    the panel), else the command card alone."""
    look = (lambda: io.shot(label, keep=False)) if whole else io.card
    io.sleep(SETTLE_FIRST)
    waited = SETTLE_FIRST
    pic = look()
    while not test(pic) and waited < longest:
        io.sleep(SETTLE_EVERY)
        waited += SETTLE_EVERY
        pic = look()
    return pic


def catch_up(io):
    """The game given SETTLE_MOST to show what another job selected a
    moment before this turn: then the look taken before the turn's first
    key or click shows what is selected now, and the first change after
    that key or click is its own (else it could be the other job's, shown
    late: one SCV picked alone, taken for key 9's SCVs, and the new
    Starport's key then read as in the air while it was down). Once, at
    the start of each rebuild turn that presses a key or clicks; the
    reads after its own keys and clicks are waited for as they come."""
    io.sleep(SETTLE_MOST)


def scvs_seen(pic):
    """How many SCVs the selection in a picture shows: every one of its
    small pictures an SCV's, or one unit alone with an SCV's Build button;
    0 if anything else is selected."""
    if not live.move_shown(pic):
        return 0
    n = live.frames_shown(pic)
    if n < 2:
        return 1 if live.scv_selected(pic) else 0
    return n if len(live.frames_like(pic, n, "scv")) == n else 0


def key_seen(io, key, label, want=None, note=None):
    """A key pressed, and the screen once the selection panel shows another
    selection than before it (the game answers a little late), or as it is
    after SETTLE_MOST: then the key held nothing (the old selection stays
    shown) or what was selected already. The look taken before the key may
    itself be late (another job's key or click a moment before, not shown
    yet): the first change is then that one. So if the panel changed to
    something `want` does not take, the next change is waited for (up to
    SETTLE_MOST again) and taken if it comes. `note`: called with a
    picture that showed such a first change (what was answered late).
    (picture, whether the panel changed)."""
    before = panel_of(io.shot(label, keep=False))
    io.key(key)
    pic = settled(io, before, label)
    changed = panel_differs(before, panel_of(pic))
    if want is not None and changed and not want(pic):
        if note is not None:
            note(pic)
        first = panel_of(pic)
        again = settled(io, first, label)
        if panel_differs(first, panel_of(again)):
            pic = again
    return pic, changed


def units_by_key(io, st, label="units", note=None):
    """Some of our units selected by their key in place of whatever is
    selected: the SCVs', the army's, the Dropships', the Vultures', the
    Shetland Dropship's, in turn, each read once the panel shows the new
    selection (key_seen), never after a fixed short wait: the SCVs' key
    took if the panel shows SCVs (so that the panel is known to show what
    the key gave, not another job's selection a moment before), any other
    if it shows Move (units). Never Esc: with a building under
    construction selected Esc is its Cancel (with one making units, it
    cancels the last). The key that took, or None (a key that holds
    nothing leaves the old selection shown)."""
    tried = []
    for key in [SCV_KEY] + list(st.army_keys) + [st.drop_key, st.vulture_key,
                                                 st.flight_key, SHIP_KEY]:
        if key is None or key in tried:
            continue
        tried.append(key)
        want = (lambda p: scvs_seen(p) > 0) if key == SCV_KEY else live.move_shown
        pic, _ = key_seen(io, key, label, want, note)
        if want(pic):
            return key
    return None


def port_on_key(io, st, label):
    """What the new Starport's key (7) holds, read once the game has
    answered: our units are selected by a key first, so that the panel
    can only change if the key holds a building. "air" (Move: it is in
    the air), "down" (a building's buttons), "busy" (only Cancel: it is
    being built, or building its tower; let go at once by a key, never
    Esc), "none" (the panel did not change: the key holds nothing), or
    None (no key of ours shows units, so the key's read could not be
    told from what was selected; nothing is pressed after it). Its reads
    are acted on (L, Land), so the panel looked at before each key must
    show what is selected now: the game is first given time to show what
    another job selected a moment before (catch_up), and our units' key
    is read once the panel shows them (key_seen)."""
    catch_up(io)
    key = units_by_key(io, st, label)
    if key is None:
        return None
    pic, changed = key_seen(io, KEYS["Starport"], label)
    if not changed:
        return "none"
    if live.move_shown(pic):
        return "air"
    if live.placing_shown(pic):
        let_go(io, st)
        return "busy"
    return "down"


def stands(io, pic):
    """A building's buttons in `pic`, and again STOOD_AGAIN later: the
    building selected stands (one under construction shows only Cancel)."""
    if not live.building_card(pic):
        return False
    io.sleep(STOOD_AGAIN)
    return live.building_card(io.card())


def scv_alone(io, st, i, label):
    """One SCV selected for a building, each read taken once the panel
    shows the new selection: the SCVs' key, its pictures told (every one
    an SCV), then the i-th one's picture clicked and that one alone seen
    (its Build button). The number of SCVs the key showed, or None if the
    one picked was not seen alone (tried again later). 0: no SCV was
    shown, which an empty key and a late answer give alike (the old
    selection stays on the screen), so nothing is concluded from one such
    read: st.scv_count is written only from a read that showed SCVs (the
    review of step 7b.5: one late read set it to 0, and the Dropships'
    repair, which needs it, never ran again)."""
    pic, _ = key_seen(io, SCV_KEY, label, lambda p: scvs_seen(p) > 0)
    k = scvs_seen(pic)
    if not k:
        return 0
    st.scv_count = k
    if k >= 2:
        before = panel_of(pic)
        frame_click(io, i % k, k)
        pic = settled(io, before, label)
        if live.frames_shown(pic) >= 2 or not live.scv_selected(pic):
            io.log(f"norway: rebuild: the SCV picked from key {SCV_KEY} was not "
                   f"seen alone: tried again")
            return None
    return k


def let_go(io, st, making=False, already=False):
    """What may be a building under construction (or one building its
    tower) is let go: our units in its place, by a key or by a box round
    units of ours seen, on the screen or where ours stand (units_instead:
    the quickest way first, and no turn long). Until Move has shown,
    every Esc is held back (NoCancel). `making`: a building that stands
    and is making units (the new Command Center its SCVs: an Esc cancels
    the last of them): for as long as they take every Esc is held back
    while the card shows a building's buttons, let go or not (another
    job's box or click may take it again). `already`: enough if units
    are selected already (an Esc was held back a while ago, and another
    job's box or key has let the building go since). True once let go."""
    if making:
        st.making_until = io.now() + NEW_SCVS_OUT
    else:
        st.unfinished_selected = True
    if units_instead(io, st, "let-go", already=already, places=True):
        return True
    st.let_go_fails += 1
    st.let_go_next = io.now() + min(LET_GO_MOST, LET_GO_AGAIN * 2 ** (st.let_go_fails - 1))
    io.log("norway: rebuild: no key of ours shows units, and no box round units "
           "of ours seen; what is selected may be a building "
           + ("making units" if making else "under construction")
           + " (every Esc is held back)")
    return False


LET_GO_MOST = 30               # (and twice as long after each one more, up to this:
                               # with no unit of ours left it never ends)
LET_GO_AGAIN = 2               # seconds before a let-go that found no unit of
                               # ours to select is tried again (at every chance
                               # it would leave the other jobs little time)


def site_placed(st, kind, part, spot, until):
    """A building placed, or a tower ordered, is written down until it is
    seen standing (site_stands). The third review: whether one may be
    under construction was told by its rebuild's stage, and a start
    misjudged (the SCV later than reckoned, a tower's price not seen)
    ended the guard with the building going up."""
    st.sites.append([kind, part, spot, until, False, None])


def site_seen(st, kind, part, spot, until, unfinished=False):
    """A rebuild's building seen under construction: its sites are kept
    at least until `until` (written down again if none is left).
    `unfinished`: it was seen there and not standing (only Cancel on its
    card, or the minimap showing a building where no click took one), not
    reckoned: a building once seen so is kept past `until` (site_over)."""
    mine = [site for site in st.sites if (site[0], site[1]) == (kind, part)]
    if not mine:
        site_placed(st, kind, part, spot, until)
        mine = st.sites[-1:]
    for site in mine:
        site[3] = max(site[3], until)
        if unfinished:
            site[4:] = [True, None]


def site_over(st, site, now):
    """Whether a site is done with: the latest it could be under
    construction is past. Not so a building seen unfinished on its card,
    or shown by the minimap where no click took one
    (the fourth review: its SCV killed, it stays half built for good;
    the rebuild gave it up, the site ran out, its orange panels were men
    again, a job's box took it and the Esc after cancelled it). That one
    is kept until it is seen standing (site_stands) or the board has
    shown no building of ours on its spot at every look for GONE_HOLD
    (destroyed; one look may fall on the minimap's own bars). With no
    board, or the view's rectangle over the spot, nothing is known and it
    is kept. The same for a Control Tower seen being built (only Cancel
    on its Starport's key) whose looks ran out: kept until the Starport's
    key shows its own buttons, or no building of ours is on its spot."""
    if site[3] > now:
        return False
    if len(site) < 6 or not site[4]:
        return True
    b = st.board
    if b is None or not hasattr(b, "count_near") or site[2] is None or \
            (hasattr(b, "under_view") and b.under_view((site[2][0] * T, site[2][1] * T),
                                                       GONE_REACH)) or \
            building_seen(st, site[2]):
        site[5] = None
        return False
    if site[5] is None:
        site[5] = [now, 1, now]         # (since when, looks, the last one)
    elif now - site[5][2] >= GONE_LOOK:
        site[5][1:] = [site[5][1] + 1, now]
    return now - site[5][0] >= GONE_HOLD and site[5][1] >= GONE_LOOKS


GONE_LOOK = 1.5                # seconds between two looks at a site's spot that
                               # count as two (the board's own looks are about
                               # that far apart)


def site_stands(st, kind, part):
    """A rebuild's building (or tower) seen standing: its sites are done."""
    st.sites = [s for s in st.sites if (s[0], s[1]) != (kind, part)]


def guarded(st, now):
    """True while a rebuild has a building being built (or about to be),
    or the new Starport its tower: whatever any job selects then may be
    that building, whose Cancel is Esc. Not by the rebuild's stage alone:
    every building placed counts until it is seen standing, or until the
    latest it could still be under construction (st.sites), whatever its
    rebuild takes it for meanwhile (not started, given up)."""
    st.sites = [s for s in st.sites if not site_over(st, s, now)]
    return bool(st.sites) or \
        any(building_at_work(r) is not None for r in st.rebuild.values())


ANSWERED = 0.7                 # seconds after a box, a number key or a click
                               # by which the screen is taken to show what it
                               # selected (the game answered 0.55 s late in play)


class NoCancel:
    """The game's io with every Esc held back while a building under
    construction may be selected (step 7b.5): Esc is its Cancel. Two
    ways it may be:
    - the rebuild's own look at a new building, or its order for a tower,
      selects one, and lets it go at once by a key of ours; if no key
      showed units then, st.unfinished_selected stays set;
    - while a building is being built (guarded), any job's box or click
      may select it (a box with no unit in it selects a building: trials
      24 and 25; the review of step 7b.5: the men's call, the camp and
      the army's keys box what they see, and press Esc after).
    Either way an Esc goes through only once the card shows something
    other than only Cancel (the first button empty and the bottom-right
    one drawn: a building under construction, as one building its tower;
    with nothing selected every button is empty, and nothing is held), or
    when that only-Cancel is a mode of ours: a key (or a button of the
    card) pressed since the last box, number key or click that selected,
    while the card showed something else. The card is read once the game
    has had time to show what the last box, number key or click selected
    (looked at every few hundredths of a second until it shows only
    Cancel, or that input is ANSWERED old): never at once, when it may
    still show the selection before. That time is kept once the hands
    have given the input (a box takes them 0.19 s), not before. A left
    click off the card and off the minimap after the mode's key may have
    been the mode's click or, the mode over, have selected a building:
    only Cancel after it is ours only if, once the click has had its
    time, the selection panel shows what it showed at the mode's key
    (_after_click). A look that comes back black proves nothing: the Esc
    is held. An Esc held back sets st.unfinished_selected, and the job
    "let go" lets the building go by a key, whatever the rebuilds'
    stages. A new Command Center making its SCVs shows its own buttons:
    while they are made (st.making_until) an Esc is held back whenever
    the card shows a building's; the same for a while after a building
    with units in its queue could not be let go of (leave_building).
    With no building at work nothing is read and nothing is held: every
    input goes through as it came."""

    def __init__(self, io, st):
        object.__setattr__(self, "io", io)
        object.__setattr__(self, "st", st)

    def __getattr__(self, name):
        return getattr(self.io, name)

    def __setattr__(self, name, value):
        setattr(self.io, name, value)   # (it is the game's io, but for its Esc)

    def _hold(self, what):
        st = self.st
        st.unfinished_selected = True   # (let go by a key soon: the job "let go")
        st.esc_held += 1
        if st.esc_held == 1:
            self.io.log(f"norway: Esc held back: a building {what} may be selected")
        return None

    def _watched(self):
        st = self.st
        return guarded(st, self.io.now()) or st.unfinished_selected

    def _only_cancel(self):
        """The card shows only Cancel: the first button empty (the quick
        look), and then, on the whole screen, the bottom-right one drawn.
        A look that came back black (the hands take a black grab again
        four times, then give what they have) is taken as only Cancel:
        nothing can be read off it, and an Esc is not let through on it
        (the fourth review: it was, the black picture reading as "no
        Cancel drawn")."""
        card = self.io.card()
        if live.unreadable(card):
            return True
        if not live.placing_shown(card):
            return False
        pic = self.io.shot("esc", keep=False)
        return live.unreadable(pic) or live.cancel_shown(pic)

    def _making(self):
        card = self.io.card()
        return live.unreadable(card) or live.building_card(card)

    def _shown(self, test):
        """Whether `test` holds for the screen once it shows what the last
        box, number key or click selected: looked at now, and if not, every
        SETTLE_EVERY until it does or that input is ANSWERED old."""
        while not test():
            if self.io.now() - self.st.selected_at >= ANSWERED:
                return False
            self.io.sleep(SETTLE_EVERY)
        return True

    def _after_click(self):
        """A left click off the card since the key that brought our mode
        up: it was the mode's click (the mode is over, or, refused, still
        up), or, if the mode was over already, it selected what it fell
        on, a building under construction it may be. The card cannot tell
        at once (the fourth review: the screen still showed the mode that
        the click before had ended, the click on the building was taken
        for the mode's, and the Esc after it for ours). So the click is
        given ANSWERED to show; only Cancel then is still ours only if
        the selection panel shows what it showed at the mode's key (a
        mode leaves the selection as it was; a building selected does
        not)."""
        st = self.st
        if not (st.mode_ours and st.mode_clicked):
            return
        st.mode_clicked = False
        left = ANSWERED - (self.io.now() - st.selected_at)
        if left > 0:
            self.io.sleep(left)
        card = self.io.card()
        if live.unreadable(card) or not live.placing_shown(card):
            st.mode_ours = False        # (the mode is over; or nothing is known)
            return
        pic = self.io.shot("esc", keep=False)
        st.mode_ours = not live.unreadable(pic) and live.cancel_shown(pic) and \
            st.mode_panel is not None and \
            not panel_differs(st.mode_panel, selection_of(pic))

    def _mode_key(self):
        """A key or a button of the card that may bring up a mode: the
        only-Cancel after it is ours, unless the card showed only Cancel
        already before it (then it is a building's, and stays one). The
        selection panel as it is at the key is kept (_after_click)."""
        st = self.st
        if not self._watched():
            st.mode_ours = st.mode_clicked = False
            return
        self._after_click()
        if not st.mode_ours and not self._shown(self._only_cancel):
            # (the card shows something other than only Cancel: no building
            # under construction is selected, and what comes up now is ours;
            # an Esc held back before is over, and nothing is to be let go)
            st.mode_ours, st.unfinished_selected = True, False
            st.mode_clicked = False
            st.mode_panel = selection_of(self.io.shot("esc", keep=False))

    def _selects(self):
        """Stamped once the hands have given the input (the fourth review:
        it was stamped before, and a box takes the hands about 0.19 s, a
        click 0.06 s: the game's answer was waited for that much less)."""
        self.st.selected_at = self.io.now()

    def key(self, name):
        st = self.st
        if name != "esc":
            if str(name).isdigit():
                st.mode_ours = False        # (a key's selection)
                try:
                    return self.io.key(name)
                finally:
                    self._selects()
            self._mode_key()
            return self.io.key(name)
        left = self.io.now() < st.left_until
        if self.io.now() < max(st.making_until, st.left_until) and \
                self._shown(self._making):
            return self._hold("making units")
        if self._watched():
            self._after_click()
            if self._shown(self._only_cancel):
                if not st.mode_ours:
                    return self._hold("under construction")
            else:
                st.unfinished_selected = st.mode_ours = False   # (something else
                if left:                                        # is selected now)
                    # (trial 72: neither a building's buttons nor only Cancel,
                    # once the game had answered: the building left selected
                    # with units in its queue is selected no longer, by
                    # whatever means, and its hold is over)
                    st.left_until = st.let_go_next = -1e9
                    st.let_go_fails = 0
        return self.io.key(name)

    # (every input is passed on exactly as it came)
    def combo(self, *keys):
        if not str(keys[-1]).isdigit():
            self._mode_key()
        elif keys[0] in ("ctrl", "shift"):
            # (units put on a key: it is no longer known to hold none)
            st = self.st
            st.key_empty.pop(str(keys[-1]), None)
        return self.io.combo(*keys)

    def _click(self, give):
        """A left click off the card: it selects what it falls on, unless
        a mode of ours is up (then it is that mode's click, and selects
        nothing; a placing refused leaves the mode up). Which of the two
        is told at the next Esc or mode key (_after_click); the time is
        kept either way, once the hands have given it."""
        if self.st.mode_ours:
            self.st.mode_clicked = True
        try:
            return give()
        finally:
            self._selects()

    def click(self, x, y, *more, **kw):
        if kw.get("button", more[0] if more else "left") == "left":
            if x >= CARD_AREA[0] and y >= CARD_AREA[1]:
                self._mode_key()
            elif not on_minimap(x, y):
                return self._click(lambda: self.io.click(x, y, *more, **kw))
            # (a click on the minimap selects nothing: it moves the view, or
            # it is a mode's click: a rally point, an attack or an unload
            # sent there. It is neither waited for nor taken for a click
            # that may have selected a building)
        return self.io.click(x, y, *more, **kw)

    def click_with(self, *a, **kw):
        return self._click(lambda: self.io.click_with(*a, **kw))

    def drag(self, *a, **kw):
        self.st.mode_ours = False           # (a box's selection)
        try:
            return self.io.drag(*a, **kw)
        finally:
            self._selects()


def rebuild_where(c, kind, r):
    """Where the lost building stood: its middle, in tiles."""
    if r.where is not None:
        return r.where
    if kind == "Starport":
        port = russia_starport(c.mapdata or trial.load_map())
        return port["x"] / T, port["y"] / T
    if kind == "Barracks":
        return BARRACKS_SPOT[0] / T, BARRACKS_SPOT[1] / T
    if kind == "Factory":               # (the first one was in the air over
        return FACTORY_BY_SCVS[0]       # Shetland: a new one stands by the SCVs)
    return KIRUNA_LAND[0][0] + 2.0, KIRUNA_LAND[0][1] + 1.5


def enemy_at(st, tile):
    """The board sees the enemy by a spot (ENEMY_THERE of his minimap
    pixels within ENEMY_REACH of it, at its last look)."""
    b = st.board
    if b is None or not hasattr(b, "count_near"):
        return False
    return b.count_near("hostile", (tile[0] * T, tile[1] * T), ENEMY_REACH) >= ENEMY_THERE


def rebuild_places(c, kind, r):
    """Where to build (middles, in tiles): where it stood, unless the
    board sees the enemy there; then the Barracks by the camp, the
    Command Center beside the SCVs, the Starport by the camp too (the
    owner, 5 December 2026: there it builds its own Control Tower). At
    none of them while he is at all of them: it waits."""
    where = rebuild_where(c, kind, r)
    if kind == "Factory":               # (either spot by the SCVs he is not at;
        out = [where] + [p for p in FACTORY_BY_SCVS if p != where]  # else it waits)
        return [p for p in out if not enemy_at(c.st, p)]
    if not enemy_at(c.st, where):
        return [where]
    if kind == "Barracks":
        out = [(x / T, y / T) for x, y in BARRACKS_HOME]
    elif kind == "Command Center":
        out = list(CC_BY_SCVS)
    else:
        out = list(STARPORT_HOME)
    return [p for p in out if not enemy_at(c.st, p)]


def port_at_home(c, spot):
    """Whether a Starport's spot is away from Murmansk (built at home)."""
    port = russia_starport(c.mapdata or trial.load_map())
    return max(abs(spot[0] - port["x"] / T), abs(spot[1] - port["y"] / T)) > PORT_HOME_FAR


def footprint_tile(mid, size):
    """The top-left tile of a footprint whose middle is a tile point."""
    return int(mid[0] - size[0] / 2), int(mid[1] - size[1] / 2)


def spots_round(places, size, view, most=len(NUDGES)):
    """The top-left tiles to try, in turn: each place's, then those round
    it (NUDGES, nearest first: up to two tiles off), every one inside the
    free part of the view (the view is not moved while a building is
    being placed)."""
    out = []
    for mid in places:
        tx, ty = footprint_tile(mid, size)
        for dx, dy in NUDGES[:most]:
            tile = (tx + dx, ty + dy)
            a = live.tile_xy(tile[0], tile[1], view)
            z = live.tile_xy(tile[0] + size[0], tile[1] + size[1], view)
            if tile not in out and in_free_area(*a) and in_free_area(*z):
                out.append(tile)
    return out


def walk_time(spot):
    """Seconds an SCV may need to reach a spot, from the farther of the
    places the SCVs wait (beside the repair spot, or by Arkhangelsk)."""
    d = max(((spot[0] - x) ** 2 + (spot[1] - y) ** 2) ** 0.5
            for x, y in (SCV_WAIT, DEPOTS_AT))
    return d * WALK_SLACK / SCV_SPEED


BUILDER_REACH = 10             # tiles from a building being built (its middle)
                               # within which our men are not boxed to step aside:
                               # a box there could take its SCV (taken off its
                               # building), or the building alone (a box with no
                               # unit in it selects a building: trials 24, 25),
                               # and the next Esc would cancel it


def building_at_work(r):
    """A rebuild's building that an SCV is on its way to, or building, or
    the Starport's tower being built: (its middle, whether an SCV builds
    it), or None."""
    if r.stage not in ("walk", "building"):
        return None
    return r.spot, r.part == "build"


def builder_near(st, tile, reach=BUILDER_REACH):
    """A building being built (or about to be) by a rebuild near a tile:
    by its rebuild's stage, or placed and not yet seen standing."""
    spots = [(building_at_work(r) or (None,))[0] for r in st.rebuild.values()]
    spots += [site[2] for site in st.sites]
    return any(p is not None and abs(p[0] - tile[0]) <= reach and
               abs(p[1] - tile[1]) <= reach for p in spots)


def scvs_held(io, st):
    """True while a rebuild's SCV is on its way to build, or building: the
    SCVs' key is then given no order (it holds that SCV too, and the game
    halts a building whose SCV is given another order). A building placed
    counts until it is seen standing, or could no longer be under
    construction (st.sites): a start misjudged leaves its SCV building.
    Said in the log when it begins and when it ends."""
    held = any((building_at_work(r) or (None, False))[1] for r in st.rebuild.values()) \
        or any(site[1] == "build" and site[3] > io.now() for site in st.sites)
    if held != st.repair_held:
        st.repair_held = held
        io.log("norway: the SCVs are given no repair order while one of them "
               "builds" if held else "norway: the SCVs may repair again")
    return held


def step_off(io, watch, st, picture, tile):
    """Our men standing on a spot step aside before a building is placed
    there, as clear_landing does for the Barracks' landing (it needs the
    minimap's watcher: in play, not in the simulated game). Never near a
    building being built (BUILDER_REACH)."""
    if watch is None or picture is None or builder_near(st, tile):
        return 0
    x, y = tile[0] * T, tile[1] * T
    there = trial.near(watch.units(picture), (x, y), 6)
    moved = 0
    for group in live.clusters(there, 4, 4)[:4]:
        if trial.select_group(io, group, st, watch, margin=45):
            io.click(*live.minimap_point(x + OUT_OF_WAY * T, y - OUT_OF_WAY * T),
                     button="right")
            io.sleep(0.05)
            moved += 1
    if moved:
        io.sleep(1.0)
    return moved


def place_building(io, st, kind, places, label):
    """One SCV (the one free the longest) builds `kind` by the first of
    `places` (middles, in tiles) where its footprint shows green: the SCV
    alone, its menu (B; V for the Starport), the building's key, and a
    click, the way build_depot places a depot, each read taken once the
    game has answered (the SCV picked by scv_alone, not one_scv, whose
    reads are taken after a fixed wait). (result, the middle it was
    placed at, the SCV's place on its key). Results: "placed"; "wait"
    (no SCV free, or the one picked not seen alone); "no-menu" (its menu
    did not show: it is busy, or the read failed); "no-scv"; "no-money"
    (the game's error line); "not-allowed" (neither a footprint nor the
    error line: what it needs is missing); "unclear" (no footprint, and
    the error line was there already before the key: it cannot be told
    which); "failed" (red, or refused, at every spot in view)."""
    data, size = REBUILD[kind], FOOTPRINT[kind.split()[0]]
    now = io.now()
    i = free_scv(st, now)
    if i is None:
        return "wait", None, None
    catch_up(io)
    clear_modes(io)
    n = scv_alone(io, st, i, label)
    if n is None:
        return "wait", None, None
    if not n:
        return "no-scv", None, None
    view = look(io, *places[0])
    io.key(data["menu"])
    # (B: the build menu's card; V: the advanced menu, never seen in a
    # picture, read as what is neither Move, nor empty, nor the B menu)
    menu = live.build_menu_shown if data["menu"] == "b" else live.building_card
    if not menu(card_until(io, menu, label)):
        st.scv_busy[i] = now + SCV_BUSY     # (busy building, or not an SCV)
        return "no-menu", None, None
    stale = live.error_line(io.shot(label, keep=False))     # (it stays a few seconds)
    io.key(data["key"])
    pic = card_until(io, live.placing_shown, label, whole=True)
    if not live.placing_shown(pic):
        clear_modes(io)                     # (the menu shut; the SCV stays selected)
        if stale:
            return "unclear", None, None
        return ("no-money" if live.error_line(pic) else "not-allowed"), None, None
    for tile in spots_round(places, size, view):
        mouse, colour = footprint_on(io, view, tile, size, label)
        if colour is None:
            io.shot(label + "-unseen")
            io.log(f"norway: rebuild: no {kind} footprint seen under the cursor "
                   f"(picture '{label}-unseen'): not clicking")
            break
        if colour == "red":
            continue
        io.click(*mouse)
        # (a refusal leaves the footprint on the cursor for good, so it is
        # waited for longer: a placing taken late for a refusal would be
        # placed once more beside it)
        pic = card_until(io, lambda p: not live.placing_shown(p), label,
                         longest=PLACED_SEEN)
        if live.move_shown(pic):            # placed: the SCV's own buttons again
            return "placed", (tile[0] + size[0] / 2, tile[1] + size[1] / 2), i
        if not live.placing_shown(pic):
            break                           # neither placed nor placing: stop
    clear_modes(io)
    return "failed", None, None


def scvs_at(io, st, mid, where):
    """New SCVs standing round a Command Center (its middle, tiles): looked
    for on the game screen (scv_spots) within NEW_SCVS_NEAR of it, not at a
    remembered place (the game puts them out on whichever side is free),
    and a box drawn only round those seen, never where none is (a box with
    no unit in it selects a building: here the Command Center itself). The
    screen is read once it shows what the box took; they are added to
    SCV_KEY (those on it stay), and the key is read for how many it holds
    (old ones standing by may have been boxed too). How many were boxed."""
    clear_modes(io)
    view = look(io, *mid)
    pic = io.shot("scvs-new", keep=False)
    if window_closed(io, pic, st):
        pic = io.shot("scvs-new", keep=False)
    seen = []
    for x, y in scv_spots(pic):
        tx, ty = tile_at(x, y, view)
        dx, dy = abs(tx - mid[0]), abs(ty - mid[1])
        if (dx > 2.0 or dy > 1.5) and dx <= NEW_SCVS_NEAR and dy <= NEW_SCVS_NEAR:
            seen.append((x, y))         # (round it, not on the building itself)
    if not seen:
        io.shot("no-scvs-new")
        io.log(f"norway: rebuild: no SCV seen {where} (picture 'no-scvs-new'): "
               f"no box drawn")
        return 0
    before = panel_of(io.shot("scvs-new", keep=False))
    after = boxed(io, box_round(seen), before, label="scvs-new")
    n = scvs_selected(io, "scvs-new") if panel_differs(before, panel_of(after)) else 0
    if not n:
        io.shot("no-scvs-new")
        io.log(f"norway: rebuild: the box round {len(seen)} seen {where} took no "
               f"SCV (picture 'no-scvs-new')")
        return 0
    got = key_scvs(io, st, n, where)
    if got:
        shown, _ = key_seen(io, SCV_KEY, "scvs-new", lambda p: scvs_seen(p) > 0)
        k = scvs_seen(shown)
        if k and k != st.scv_count:
            io.log(f"norway: rebuild: key {SCV_KEY} shows {k} SCVs (some of those "
                   f"boxed were on it already)")
            st.scv_count = k            # (what the key holds, as it shows)
    return got


def say_once(io, r, what, text):
    if what not in r.said:
        r.said.add(what)
        io.log(text)


def give_up(c, kind, r, why):
    """A rebuild given up: the allies told, the log, its job ended."""
    io, st = c.io, c.st
    r.stage, r.why = "given up", why
    st.to_say.append(f"Norway: cannot rebuild our {kind}: {why}.")
    io.log(f"norway: rebuild: the {kind} is given up ({why})")
    jobs = st.jobs
    job = jobs.by_name.get(f"{kind} rebuild") if jobs is not None else None
    if job is not None:
        jobs.stop(job, job_rules.FAILED, why, own=False)


def rebuilt(c, kind, r):
    """The rebuild done: the building is ours again (landed), the allies
    told, and the job whose failure its row names started again (for the
    Barracks the marines; for each it arms the row for a second loss). A
    new Command Center also brings back a Barracks given up for want of
    one."""
    io, st = c.io, c.st
    r.stage = "done"
    st.landed.add(kind)
    st.no_building[kind] = 0
    if kind == "Starport":
        st.starport_lost = False        # Dropships again
        if st.drop_stage == "done":     # (given up for want of a Starport)
            st.drop_stage = "making" if st.drop_key is not None else "wait"
            st.drop_next = io.now()
    st.to_say.append(f"Norway: our {kind} is rebuilt.")
    io.log(f"norway: rebuild: our {kind} is rebuilt")
    if kind == "Factory":
        st.factory_lost = False         # (the Starport's rebuild goes on)
    jobs, name = st.jobs, REBUILT_JOB.get(kind)
    if jobs is not None and name in jobs.by_name:
        jobs.start(jobs.by_name[name], f"the {kind} rebuilt")
    if kind == "Barracks":
        # (the owner, 5 December 2026: a new Barracks is repaired. Built
        # with the enemy about, it may stand damaged: one repair order now,
        # as the first Barracks had when it came down, and one more each
        # time the enemy has been at it: new_barracks_watch)
        st.barracks_new, st.barracks_enemy, st.repaired = True, None, 0
        if jobs is not None and "Barracks repair" in jobs.by_name:
            jobs.start(jobs.by_name["Barracks repair"], "the Barracks rebuilt")
    other, why = REVIVES.get(kind, (None, None))
    b = st.rebuild.get(other)
    if b is not None and b.stage == "given up" and b.why == why:
        revive(c, other, b, f"the {kind} rebuilt")


def revive(c, kind, r, why):
    """A rebuild given up for want of what it needs begun again once that
    stands: the allies told, its job given another go."""
    io, st = c.io, c.st
    st.rebuild[kind] = Rebuild(kind, r.where)
    st.rebuild[kind].asked_factory = r.asked_factory or "Factory" in why
    st.to_say.append(f"Norway: rebuilding our {kind}.")
    io.log(f"norway: rebuild: the {kind} is tried again ({why})")
    jobs = st.jobs
    job = jobs.by_name.get(f"{kind} rebuild") if jobs is not None else None
    if job is not None:
        jobs.start(job, why)


def rebuild_turn(c, kind):
    """One turn of a lost building's rebuild (its job's turn)."""
    io, st = c.io, c.st
    r = st.rebuild.get(kind)
    if r is None:
        return
    early = io.now() < r.next           # (its turn only to let a building go
    if not early:                       # that another job's box or click took)
        r.next = io.now() + REBUILD_EVERY
    if st.unfinished_selected and (io.now() < st.let_go_next or
                                   not let_go(io, st, already=True)):
        return                          # (not before the let-go is due again:
    if early:                           # at every turn it left the others little)
        return
    step = {"money": _rb_money, "walk": _rb_started, "building": _rb_built,
            "tower": _rb_tower, "down": _rb_down, "back": _rb_back,
            "scvs": _rb_scvs}.get(r.stage)
    if step is not None:
        step(c, kind, r)


def _rb_money(c, kind, r):
    """Placed when the money is there: at once after the loss if it is
    there already (and no tax falls during the SCV's walk), else from the
    next tax, before marines and Dropships. Still short TAX_READ after a
    tax, it waits for the next one, and the money goes to the rest."""
    io, st = c.io, c.st
    why = rebuild_needs(st, r)
    if why == "wait":
        return
    if why:
        return give_up(c, kind, r, why)
    for site in st.sites:
        if r.late and (site[0], site[1]) == (kind, "build") == (kind, r.part) and \
                site[3] > io.now() and building_seen(st, site[2]):
            # (taken as not started by the minerals, and there it is: its
            # SCV came later than reckoned. Not placed again: left alone
            # until it would stand, counted from now, and looked at then)
            build = REBUILD[kind]["build"]
            r.late = False
            r.stage, r.spot, r.started_at = "building", site[2], None
            r.next = io.now() + build + BUILT_SLACK
            r.looks = r.misses = 0
            site_seen(st, kind, "build", r.spot, r.next + BUILT_LOOKS * BUILT_AGAIN)
            if r.scv is not None and r.scv < len(st.scv_busy):
                st.scv_busy[r.scv] = r.next
            io.log(f"norway: rebuild: the minimap shows a building of ours where the "
                   f"{kind} was placed: it did start (its SCV came late); looked at "
                   f"in {build + BUILT_SLACK:.0f} s")
            return
    game = game_seconds(io, st, c.t0)
    if r.due_at is not None and game < r.due_at:
        return                          # (the tax it waits for)
    price = TOWER_PRICE if r.part == "tower" else REBUILD[kind]["price"]
    money = minerals_now(st, c.picture)
    places = [] if r.part == "tower" else rebuild_places(c, kind, r)
    if r.part != "tower" and not places:
        r.due_at, r.next = None, io.now() + ENEMY_WAIT
        say_once(io, r, "enemy", f"norway: rebuild: the enemy holds where the "
                 f"{kind} " + ("is to be built" if kind == "Factory" else "stood")
                 + (", and the places at home" if kind == "Starport" else "")
                 + ": it waits")
        return
    walk = START_SLACK + (walk_time(places[0]) if places else 0.0)
    tax = next_tax(game)
    if r.due_at is None or (money is not None and money >= price):
        # (acted on: read off the screen now. The board's are up to three
        # seconds old: a spend just before would be taken for the price
        # paid, and a tax just paid would not be in them yet)
        fresh = minerals_read(io)
        money = fresh if fresh is not None else money
    if money is None or money < price or 0 < tax - game < walk * trial.COUNTDOWN_RATE:
        if r.due_at is None or game >= r.due_at + TAX_READ:
            r.due_at = tax
            say_once(io, r, ("tax", r.part, tax),
                     f"norway: rebuild: the {r.what()} waits for the tax at game second "
                     f"{tax:.0f} ({money} minerals; {price} needed)")
        return
    if r.part == "tower":
        return _rb_tower_order(c, kind, r, money)
    if kind == "Barracks":              # (by the camp, where our men stand: the
        step_off(io, c.watch, st, c.picture, places[0])    # others' places have none)
    result, spot, i = place_building(io, st, kind, places,
                                     "rebuild-" + kind.split()[0].lower())
    if result not in ("no-scv", "wait"):
        r.no_scv = 0                    # (its key showed SCVs)
    if result == "placed":
        r.late = False
        r.stage, r.spot, r.scv = "walk", spot, i
        r.home = kind == "Starport" and port_at_home(c, spot)
        if r.home:
            say_once(io, r, ("home", spot), "norway: rebuild: the enemy holds "
                     "Murmansk, or the last Starport stood at home: the new one is "
                     "built at home, and builds its own Control Tower")
        r.money_before, r.placed_at = money, io.now()
        r.walk_until = io.now() + walk_time(spot) + START_SLACK
        st.scv_busy[i] = r.walk_until + REBUILD[kind]["build"]
        r.not_allowed = 0
        site_placed(st, kind, "build", spot, r.walk_until + REBUILD[kind]["build"]
                    + BUILT_SLACK + BUILT_LOOKS * BUILT_AGAIN)
        io.log(f"norway: rebuild: a {kind} placed by {spot[0]:.0f}, {spot[1]:.0f} "
               f"({money} minerals; it starts when the SCV gets there)")
    elif result == "wait":
        r.next = io.now() + 2
    elif result == "unclear":
        r.next = io.now() + 3
        io.log(f"norway: rebuild: no {kind} footprint, and the game's error line was "
               f"there before the key: tried again")
    elif result == "no-menu":
        r.no_menu += 1
        r.next = io.now() + 2
        if r.no_menu >= NO_MENU_READS:
            r.no_menu = 0
            r.tries += 1
            io.log(f"norway: rebuild: no build menu shown for the {kind} "
                   f"(try {r.tries} of {REBUILD_TRIES})")
            if r.tries >= REBUILD_TRIES:
                give_up(c, kind, r, "no build menu")
    elif result == "no-scv":
        r.no_scv += 1
        r.next = io.now() + NO_SCV_AGAIN
        io.log(f"norway: rebuild: key {SCV_KEY} showed no SCV ({r.no_scv} of "
               f"{NO_SCV_READS} reads, {NO_SCV_AGAIN} s apart)")
        if r.no_scv >= NO_SCV_READS:
            st.scv_count = 0            # (only now is the key taken to hold none)
            give_up(c, kind, r, "no SCV")
    elif result == "no-money":
        r.due_at = next_tax(game + 1)
        io.log(f"norway: rebuild: the game says there is no money for the {kind} "
               f"({money} read): the next tax")
    elif result == "not-allowed":
        r.not_allowed += 1
        io.log(f"norway: rebuild: the {kind} cannot be picked from the menu "
               f"({r.not_allowed} of {NOT_ALLOWED_READS})")
        if r.not_allowed >= NOT_ALLOWED_READS:
            if kind == "Starport" and not r.asked_factory and factory_row(st):
                # (the owner, 5 December 2026: a lost Factory is rebuilt.
                # The Starport waits for it; asked once for each Starport,
                # so that a button still refused with a new Factory
                # standing does not buy Factory after Factory)
                r.asked_factory, r.not_allowed = True, 0
                st.factory_lost = True
                io.log("norway: rebuild: the Starport's button is refused: our Factory "
                       "is gone. The Starport waits for a new one")
                return
            if kind == "Starport" and not r.asked_factory:
                st.factory_lost = True  # (no row rebuilds it: as it was before)
            give_up(c, kind, r, "its button refused with a new Factory standing"
                    if r.asked_factory else NO_NEED.get(kind, "not allowed"))
        else:
            r.next = io.now() + 5
    else:
        r.tries += 1
        io.log(f"norway: rebuild: no free ground for the {kind} "
               f"(try {r.tries} of {REBUILD_TRIES})")
        if r.tries >= REBUILD_TRIES:
            give_up(c, kind, r, "no free ground")
        else:
            r.next = io.now() + 5


def _rb_started(c, kind, r):
    """Placed: it has started once the price has gone from the minerals
    (nothing else is bought meanwhile, and no tax falls). Not by the end
    of the walk and some slack: if the minerals show it did not (none
    gone), another try (the spot taken, the SCV lost), its SCV free
    again; if they cannot tell (not read, or more than before), it is
    looked at once it would stand, never placed twice on a guess."""
    io, st = c.io, c.st
    price = TOWER_PRICE if r.part == "tower" else REBUILD[kind]["price"]
    build = TOWER_BUILD if r.part == "tower" else REBUILD[kind]["build"]
    money = minerals_now(st, c.picture)
    gone = lambda m: m is not None and r.money_before is not None and \
        r.money_before - m >= START_SHARE * price
    if not gone(money) and io.now() >= r.walk_until:
        # (before it is taken as not started: read off the screen now; the
        # board's are up to three seconds old, and a price taken just now
        # would be missed, and the building placed twice)
        fresh = minerals_read(io)
        money = fresh if fresh is not None else money
    if gone(money):
        r.stage, r.started_at = "building", io.now()
        r.next = io.now() + build + BUILT_SLACK
        r.looks = r.misses = 0
        io.log(f"norway: rebuild: the {r.what()} started ({r.money_before} -> {money} "
               f"minerals); not clicked or keyed for {build + BUILT_SLACK:.0f} s")
        return
    if io.now() < r.walk_until:
        return
    if money is None or r.money_before is None or money > r.money_before:
        r.stage, r.started_at = "building", None
        r.next = io.now() + build + BUILT_SLACK
        r.looks = r.misses = 0
        io.log(f"norway: rebuild: the minerals cannot tell whether the {r.what()} "
               f"started ({r.money_before} -> {money}); looked at in "
               f"{build + BUILT_SLACK:.0f} s, when it would stand")
        return
    r.tries += 1
    io.log(f"norway: rebuild: the {r.what()} did not start (minerals "
           f"{r.money_before} -> {money}): try {r.tries} of {REBUILD_TRIES}")
    if r.part == "build" and r.scv is not None and r.scv < len(st.scv_busy):
        st.scv_busy[r.scv] = io.now()   # (its SCV is free again)
    if r.tries >= REBUILD_TRIES:
        return give_up(c, kind, r, "never started")
    r.stage, r.due_at = "money", None
    r.late = r.part == "build"          # (its SCV may only be late: _rb_money)


def building_seen(st, tile):
    """The board sees a building's worth of our colour at a spot
    (BUILDING_PIXELS within GONE_REACH of it, where its "is gone" signs
    look, at its last look): one stands or is being built there. False
    with no board, or with the view's rectangle over the spot (what is
    under it cannot be told)."""
    b = st.board
    if b is None or not hasattr(b, "count_near"):
        return False
    xy = (tile[0] * T, tile[1] * T)
    if hasattr(b, "under_view") and b.under_view(xy, GONE_REACH):
        return False
    return b.count_near("own", xy, GONE_REACH) >= BUILDING_PIXELS


def _rb_built(c, kind, r):
    """Its build time past: does it stand? Our units are selected by a
    key first (what the click then selects can be let go of without an
    Esc, and the panel shows when the click has taken), and its place is
    clicked: a building's buttons, read twice (stands), it stands; only
    Cancel, or its buttons read once only, it is still being built: let
    go at once by a key, and looked at again later; nothing new seen,
    let go all the same (the game may have answered after the read), and
    nothing new at each of BUILT_CLICKS: none there (our men are not
    boxed aside there: a box with no unit in it would take the building
    alone). The Starport's tower: _rb_tower_built."""
    io, st = c.io, c.st
    if r.part == "tower":
        return _rb_tower_built(c, kind, r)
    if r.finish_due:
        return _rb_finish(c, kind, r)
    catch_up(io)
    clear_modes(io)
    if units_by_key(io, st, "rebuilt") is None:
        r.next = io.now() + 5
        return say_once(io, r, "no key", f"norway: rebuild: no key of ours shows "
                        f"units: the new {kind} is not clicked yet")
    dx, dy = BUILT_CLICKS[r.misses % len(BUILT_CLICKS)]
    view = look(io, *r.spot)
    before = panel_of(io.shot("rebuilt", keep=False))
    io.click(*on_view(r.spot[0] + dx, r.spot[1] + dy, view))
    pic = settled(io, before, "rebuilt", longest=BUILT_SEEN)
    if stands(io, pic):
        return _rb_stands(c, kind, r)
    if live.placing_shown(pic) or live.building_card(pic):
        let_go(io, st)                  # (only Cancel: still being built)
        site_seen(st, kind, "build", r.spot, io.now() + REBUILD[kind]["build"],
                  unfinished=live.placing_shown(pic))
        r.looks += 1
        io.log(f"norway: rebuild: the {kind} is still being built (look {r.looks}); "
               f"let go by a key, never Esc")
        return _rb_unfinished(c, kind, r)
    # the click showed nothing new (a unit in front took it, or the game
    # answered later than the read waited): the building may be selected
    # all the same, so it is let go by a key before anything else
    io.log(f"norway: rebuild: the click on the new {kind} showed nothing new: let "
           f"go by a key all the same (it may be selected)")
    if panel_differs(before, panel_of(pic)) and live.move_shown(pic):
        r.men = True                    # (the click took a unit: ours stand there)
    let_go(io, st)
    r.misses += 1
    if r.misses < len(BUILT_CLICKS):
        r.next = io.now() + 2
        return
    r.misses, men, r.men = 0, r.men, False
    if building_seen(st, r.spot) and not men:
        # (silent looks alone do not say that nothing is there: the board
        # sees a building's worth of our colour on the spot, so it is not
        # placed again on top of itself; looked at again, as one found
        # unfinished is. Not when a click took a unit: then men of ours
        # stand on the spot, and the colour may be theirs)
        site_seen(st, kind, "build", r.spot, io.now() + REBUILD[kind]["build"],
                  unfinished=True)      # (there, and not seen standing: kept)
        r.looks += 1
        io.log(f"norway: rebuild: no click on the new {kind} showed it, but the "
               f"minimap shows a building of ours there ({r.looks} of {BUILT_LOOKS} "
               f"looks): looked at again")
        if r.looks >= BUILT_LOOKS:
            return give_up(c, kind, r, "not seen")
        r.next = io.now() + BUILT_AGAIN
        return
    r.tries += 1
    io.log(f"norway: rebuild: no {kind} where it was built "
           f"(try {r.tries} of {REBUILD_TRIES})")
    if r.tries >= REBUILD_TRIES:
        return give_up(c, kind, r, "never started")
    r.stage, r.due_at = "money", None


def _rb_unfinished(c, kind, r):
    """Found unfinished past its build time (only Cancel on its card), and
    let go already. At FINISH_LOOKS such looks running building has
    stopped (its SCV dead, or taken off it): another SCV is sent to finish
    it (finish_building). While that one has time (its walk, and a whole
    build time: how much was built is not known) it is only looked at,
    every FINISH_AGAIN. After FINISH_TRIES SCVs sent in vain, or with no
    SCV to send at BUILT_LOOKS askings, it is given up and said; it is
    never cancelled, and its site stays guarded (site_over)."""
    io, st = c.io, c.st
    if r.finish_until is not None and io.now() < r.finish_until:
        r.next = io.now() + FINISH_AGAIN
        return
    if r.looks < FINISH_LOOKS:
        r.next = io.now() + BUILT_AGAIN
        return
    if r.finishes >= FINISH_TRIES or r.finish_asks >= BUILT_LOOKS:
        io.log(f"norway: rebuild: the {kind} by {r.spot[0]:.0f}, {r.spot[1]:.0f} "
               f"is left as it is, unfinished ({r.finishes} SCVs sent to finish it, "
               f"asked {r.finish_asks} times): it is never cancelled, and while it "
               f"is there every Esc is checked and nothing on it is taken for men")
        return give_up(c, kind, r, "left unfinished")
    r.finish_due, r.next = True, io.now()   # (at its next turn: a look and a
                                            # sending in one turn is a long one)


def _rb_finish(c, kind, r):
    """The turn after a look that found building stopped: an SCV sent to
    finish it. None sent: looked at again, and asked again after."""
    io = c.io
    r.finish_due = False
    r.finish_asks += 1
    result = finish_building(c, kind, r)
    if result != "sent":
        io.log(f"norway: rebuild: no SCV sent to finish the {kind} ({result}; asked "
               f"{r.finish_asks} of {BUILT_LOOKS} times)")
        r.next = io.now() + BUILT_AGAIN


def finish_building(c, kind, r):
    """Another SCV sent to finish a building that has stopped: the SCV
    free the longest (not the one that built it, if there is another),
    selected alone by its key and seen alone (scv_alone, each read taken
    once the game has answered), the view on the building, and one
    right-click on its place: its middle first, then the other points the
    looks click (a unit of ours in front takes a click: the SCV would
    follow it). The building is not selected: nothing here can cancel it.
    Whether the SCV took up the work cannot be read off its card (no
    picture held shows an SCV at work); it is told by the building, at the
    looks that follow. "sent", "wait" (none free, or the one picked not
    seen alone), "no-scv" (its key showed none) or "off-view"."""
    io, st = c.io, c.st
    now = io.now()
    n = max(1, min(st.scv_count, len(st.scv_busy)))
    free = [k for k in range(n) if st.scv_busy[k] <= now]
    free = [k for k in free if k != r.scv] or free
    if not free:
        return "wait"
    i = min(free, key=lambda k: st.scv_busy[k])
    catch_up(io)
    clear_modes(io)
    shown = scv_alone(io, st, i, "finish")
    if not shown:
        return "no-scv" if shown == 0 else "wait"
    dx, dy = BUILT_CLICKS[r.finishes % len(BUILT_CLICKS)]
    view = look(io, *r.spot)
    x, y = on_view(r.spot[0] + dx, r.spot[1] + dy, view)
    if not in_free_area(x, y):
        return "off-view"
    io.click(x, y, button="right")
    build = REBUILD[kind]["build"]
    r.finishes += 1
    r.finish_until = io.now() + walk_time(r.spot) + build + BUILT_SLACK
    r.next = io.now() + FINISH_AGAIN
    if i < len(st.scv_busy):
        st.scv_busy[i] = r.finish_until     # (given no other work meanwhile)
    r.scv = i
    site_seen(st, kind, "build", r.spot, r.finish_until, unfinished=True)
    io.log(f"norway: rebuild: the {kind} by {r.spot[0]:.0f}, {r.spot[1]:.0f} has "
           f"stopped ({r.looks} looks past its build time showed only Cancel): SCV "
           f"{i % shown + 1} of {shown} on key {SCV_KEY} right-clicked onto it to finish it "
           f"({r.finishes} of {FINISH_TRIES}); looked at every {FINISH_AGAIN} s")
    return "sent"


def _rb_stands(c, kind, r):
    """The new building stands, and is selected. The Barracks: let go, its
    rally set again by the marines. The Command Center: two SCVs, then
    let go. The Starport: put on its key and lifted (L), to land on
    Murmansk's Control Tower (the way the owner's took Russia's); Move
    not seen after L, its key is read at its next turn, and L given again
    if it is still down."""
    io, st = c.io, c.st
    io.log(f"norway: rebuild: the new {kind} stands by {r.spot[0]:.0f}, {r.spot[1]:.0f}")
    site_stands(st, kind, "build")
    if kind == "Starport" and r.home:
        # (built at home: it does not lift for Murmansk's tower. On its key,
        # let go by a key of ours, and its own tower next: C, 500, as the
        # one that finds no tower at Murmansk builds its own)
        io.combo("ctrl", KEYS["Starport"])
        io.sleep(0.05)
        units_instead(io, st, "rebuilt")
        r.back = True
        io.log(f"norway: rebuild: the new Starport stands at home, on key "
               f"{KEYS['Starport']}; a Control Tower next")
        return _rb_tower_next(io, st, r)
    if kind == "Starport":
        st.at["Starport"] = r.spot
        io.combo("ctrl", KEYS["Starport"])  # (nothing else is ever on its key)
        io.sleep(0.05)
        io.key("l")
        lifted = live.move_shown(card_until(io, live.move_shown, "rebuilt-lift",
                                            longest=LIFT_SEEN))
        io.log(f"norway: rebuild: the new Starport on key {KEYS['Starport']}, L: "
               + ("lifted" if lifted else "Move not seen (its key is read again)"))
        r.stage, r.lands, r.gone_reads = "tower", 0, 0
        r.next = io.now() + 1.0
        return
    st.landed.add(kind)
    st.at[kind] = r.spot
    st.no_building[kind] = 0
    if kind == "Command Center":
        for _ in range(NEW_SCVS):
            io.key("s")                 # (they come out beside it)
            io.sleep(0.05)
        let_go(io, st, making=True)     # (an Esc with it selected cancels one:
        r.stage, r.next = "scvs", io.now() + NEW_SCVS_OUT   # held back if no key
                                                            # of ours shows units)
        return
    units_instead(io, st, "rebuilt")    # (an Esc with it selected cancels a marine)
    if kind == "Barracks":
        st.barracks_rally = False
    rebuilt(c, kind, r)


def _rb_scvs(c, kind, r):
    """The rebuilt Command Center's new SCVs, found round it by sight and
    boxed onto key 9 (looked for twice)."""
    io, st = c.io, c.st
    r.scv_looks += 1
    catch_up(io)
    if scvs_at(io, st, r.spot, "by the new Command Center") or r.scv_looks >= 2:
        return rebuilt(c, kind, r)
    r.next = io.now() + 6


def _port_seen(c, kind, r, label):
    """The new Starport's key read for one of its turns (port_on_key):
    "air", "down" or "busy" (let go already) are returned. Else the turn
    is over (None): no key of ours shows units (read again later), or the
    key holds nothing (an empty key leaves the old selection shown),
    LOST_READS reads running: it is lost again, and built again (a try)."""
    io, st = c.io, c.st
    seen = port_on_key(io, st, label)
    if seen == "none":
        r.gone_reads += 1
        r.next = io.now() + 2
        if r.gone_reads >= LOST_READS:
            _port_lost_again(c, kind, r)
        return None
    r.gone_reads = 0
    if seen is None:
        r.next = io.now() + 5
        say_once(io, r, "no key", "norway: rebuild: no key of ours shows units: "
                 "the new Starport's key is not read yet")
    return seen


def _port_lost_again(c, kind, r):
    """Key 7 empty LOST_READS reads running: the new Starport is gone too.
    Built again where it stood (a try), or given up after REBUILD_TRIES."""
    r.tries += 1
    c.io.log(f"norway: rebuild: key {KEYS['Starport']} shows no Starport ({LOST_READS} "
             f"reads running): it is lost again (try {r.tries} of {REBUILD_TRIES})")
    if r.tries >= REBUILD_TRIES:
        return give_up(c, kind, r, "lost again")
    r.part, r.stage, r.due_at, r.back = "build", "money", None, False
    r.misses = r.gone_reads = r.lands = r.looks = 0


def _rb_tower(c, kind, r):
    """The new Starport, to land on Murmansk's Control Tower: its key read
    (port_on_key). In the air: Land, held over Murmansk, and one click on
    the tower's light green box (land_on_tower, as the first one did).
    Still down (L not taken yet): L again. Red on the box (our men on
    it): they step aside, and it is tried again; no box (no tower there),
    or red eight times: it lands where it was built, and builds a tower."""
    io, st = c.io, c.st
    if enemy_at(st, rebuild_where(c, kind, r)):
        r.next = io.now() + ENEMY_WAIT
        return say_once(io, r, "enemy-tower", "norway: rebuild: the enemy at "
                        "Murmansk: the new Starport waits")
    seen = _port_seen(c, kind, r, "rebuilt-tower")
    if seen is None:
        return
    if seen == "busy":                  # (only Cancel: let go; read again)
        r.next = io.now() + 2
        return
    if seen == "down":                  # (selected: its buttons showed)
        io.key("l")
        lifted = live.move_shown(card_until(io, live.move_shown, "rebuilt-lift",
                                            longest=LIFT_SEEN))
        io.log("norway: rebuild: the new Starport was still down: L, "
               + ("lifted" if lifted else "Move not seen (read again)"))
        r.next = io.now() + 1.0
        return
    result = land_on_tower(io, st)
    if result == "clicked":
        r.stage, r.land_at = "down", io.now()
        r.next = io.now() + PORT_DOWN
        io.log("norway: rebuild: the new Starport lands on Murmansk's Control Tower")
        return
    if result == "not-air":
        r.next = io.now() + 2
        return
    r.lands += 1
    if result == "red" and r.lands < 8:
        # (our men on the box step aside: only those there, not the army's
        # keys, which may be anywhere by now)
        step_off(io, c.watch, st, c.picture, rebuild_where(c, kind, r))
        r.next = io.now() + PORT_WALK
        return
    if result == "red":
        io.log("norway: rebuild: the Control Tower's box at Murmansk showed red "
               f"{r.lands} times: the new Starport lands where it was built, and "
               "builds a tower")
    else:
        io.log("norway: rebuild: no Control Tower to land on at Murmansk: the new "
               "Starport lands where it was built, and builds one")
    r.stage, r.lands, r.back = "back", 0, True


def land_on_tower(io, st, label="rebuilt-land"):
    """The new Starport, selected and in the air (its key has just shown
    Move), lands on Murmansk's Control Tower as the first one did: the
    view on PORT_MOUSE, Land, the mouse on the tower's light green box
    (port_spot), one click; each read of the card taken once the game has
    answered. "clicked", "red" (something of ours on the box, or the
    click refused), "none" (no box: no tower there) or "not-air" (Land
    showed no footprint)."""
    x, y = PORT_MOUSE[0] * T + T // 2, PORT_MOUSE[1] * T + T // 2
    cam = trial.look_at(io, *trial.centred(x, y), wait=0.25)
    sx, sy = live.on_screen(x, y, cam)
    io.click(*LAND_BUTTON)
    if not live.placing_shown(card_until(io, live.placing_shown, label)):
        return "not-air"
    spot = port_spot(io, sx, sy, quiet=True)
    if spot is None or spot == "red":
        clear_modes(io)                 # (out of Land: it stays in the air)
        return "none" if spot is None else "red"
    io.click(*spot)                     # once; no Esc after (it is landing)
    if live.placing_shown(card_until(io, lambda p: not live.placing_shown(p), label,
                                     longest=PLACED_SEEN)):
        clear_modes(io)                 # (refused there)
        return "red"
    st.land_tried.add("Starport")
    st.land_clicked["Starport"] = io.now()
    return "clicked"


def _rb_down(c, kind, r):
    """Told to land (on the tower, or back where it was built): down once
    its key shows a building's buttons (port_on_key). Not down by
    PORT_GIVE_UP after the click: Land again."""
    io, st = c.io, c.st
    seen = _port_seen(c, kind, r, "rebuilt-down")
    if seen is None:
        return
    if seen == "down":
        if r.back:
            io.log("norway: rebuild: the new Starport is down where it was built; "
                   "a Control Tower next")
            return _rb_tower_next(io, st, r)
        port = russia_starport(c.mapdata or trial.load_map())
        st.at["Starport"] = (port["x"] / T, port["y"] / T)
        io.log("norway: rebuild: the new Starport is down on Murmansk's Control Tower")
        return rebuilt(c, kind, r)
    if io.now() - r.land_at > PORT_GIVE_UP:
        r.stage = "back" if r.back else "tower"     # not down: Land again
    r.next = io.now() + LAND_LOOK


def _rb_tower_next(io, st, r):
    """The new Starport is down where it was built, with no tower: one is
    built (C) when the money allows, as the building was (part "tower")."""
    st.at["Starport"] = r.spot
    st.starport_lost = True             # (still no Dropships: no tower)
    r.part, r.stage, r.due_at, r.tries = "tower", "money", None, 0
    r.misses = r.gone_reads = r.lands = r.looks = 0
    r.next = io.now() + 1.0


def land_on_tile(io, st, kind, tile, label):
    """A lifted building, selected and in the air (its key has just shown
    Move), landed with its footprint's top-left on a tile, by the exact
    view, as a building is placed: Land, the footprint put on the tile and
    read, one click if it shows green; each read of the card taken once
    the game has answered. "clicked", "red", "unseen" (no footprint seen:
    never a click) or "not-air" (Land showed no footprint)."""
    size = FOOTPRINT[kind.split()[0]]
    view = look(io, tile[0] + size[0] / 2, tile[1] + size[1] / 2)
    io.click(*LAND_BUTTON)
    if not live.placing_shown(card_until(io, live.placing_shown, label)):
        return "not-air"
    mouse, colour = footprint_on(io, view, tile, size, label)
    if colour != "green":
        clear_modes(io)
        return colour or "unseen"
    io.click(*mouse)
    if live.placing_shown(card_until(io, lambda p: not live.placing_shown(p), label,
                                     longest=PLACED_SEEN)):
        clear_modes(io)                 # (refused there)
        return "red"
    st.land_tried.add(kind)
    st.land_clicked[kind] = io.now()
    return "clicked"


def _rb_back(c, kind, r):
    """No tower to take: the new Starport lands back where it was built
    (it stood there a moment ago), then builds a tower when the money
    allows. Its key read first (port_on_key): down already, the tower is
    next."""
    io, st = c.io, c.st
    seen = _port_seen(c, kind, r, "rebuilt-back")
    if seen is None:
        return
    if seen == "busy":
        r.next = io.now() + 2
        return
    if seen == "down":
        io.log("norway: rebuild: the new Starport is down; a Control Tower next")
        return _rb_tower_next(io, st, r)
    tile = footprint_tile(r.spot, FOOTPRINT["Starport"])
    result = land_on_tile(io, st, kind, tile, "rebuilt-back")
    if result == "clicked":
        r.stage, r.land_at = "down", io.now()
        r.next = io.now() + PORT_DOWN
        return
    if result == "not-air":
        r.next = io.now() + 2
        return
    r.lands += 1
    io.log(f"norway: rebuild: the new Starport cannot land where it was built "
           f"({result}; {r.lands} of {2 * REBUILD_TRIES})")
    if r.lands >= 2 * REBUILD_TRIES:
        return give_up(c, kind, r, "cannot land")
    step_off(io, c.watch, st, c.picture, r.spot)
    r.next = io.now() + LAND_LOOK


def _rb_tower_order(c, kind, r, money):
    """The Starport builds its Control Tower (C): its key read
    (port_on_key: our units by theirs first, so that what the key shows
    can only be it), C, and let go at once by a key of ours (an Esc with
    it selected would cancel the tower). Only Cancel on it already: its
    tower is being built (an earlier C took). In the air: down first."""
    io, st = c.io, c.st
    seen = _port_seen(c, kind, r, "tower")
    if seen is None:
        return
    if seen == "busy":
        r.stage, r.started_at, r.looks = "building", None, 0
        r.next = io.now() + TOWER_BUILD + BUILT_SLACK
        site_seen(st, kind, "tower", r.spot, r.next + BUILT_LOOKS * BUILT_AGAIN,
                  unfinished=True)
        io.log("norway: rebuild: the new Starport shows only Cancel: its Control "
               "Tower is being built already (let go by a key, never Esc)")
        return
    if seen == "air":
        r.stage, r.back, r.lands = "back", True, 0
        io.log("norway: rebuild: the new Starport is in the air: down first")
        return
    io.key(TOWER_KEY)
    let_go(io, st)
    r.stage, r.money_before, r.placed_at = "walk", money, io.now()
    r.walk_until = io.now() + START_SLACK
    site_placed(st, kind, "tower", r.spot, r.walk_until + TOWER_BUILD + BUILT_SLACK
                + BUILT_LOOKS * BUILT_AGAIN)
    io.log(f"norway: rebuild: a Control Tower ordered at the new Starport ({money} minerals)")


def _rb_tower_built(c, kind, r):
    """The tower's build time past: the Starport's key read (port_on_key).
    Its own buttons: the tower stands (a Starport building one shows only
    Cancel; the card cannot tell a tower itself), and the Starport is
    rebuilt. Only Cancel: still being built (let go at once by a key,
    never Esc), read again BUILT_AGAIN later, BUILT_LOOKS times at most.
    In the air: down first."""
    io, st = c.io, c.st
    seen = _port_seen(c, kind, r, "rebuilt-tower")
    if seen is None:
        return
    if seen == "down":
        io.log("norway: rebuild: the new Starport's Control Tower stands (its key "
               "shows the Starport's buttons, not only Cancel)")
        site_stands(st, kind, "tower")
        return rebuilt(c, kind, r)
    if seen == "air":
        r.stage, r.back, r.lands = "back", True, 0
        return
    site_seen(st, kind, "tower", r.spot, io.now() + TOWER_BUILD, unfinished=True)
    r.looks += 1
    io.log(f"norway: rebuild: the new Starport's Control Tower is still being built "
           f"({r.looks} of {BUILT_LOOKS} looks); let go by a key, never Esc")
    if r.looks >= BUILT_LOOKS:
        return give_up(c, kind, r, "left unfinished")
    r.next = io.now() + BUILT_AGAIN


def _rebuild_turn(kind):
    return lambda c: rebuild_turn(c, kind)


def _rebuild_due(kind):
    def due(c):
        r = c.st.rebuild.get(kind)
        if r is None or r.stage in ("done", "given up"):
            return False
        if c.st.unfinished_selected and c.io.now() >= c.st.let_go_next and \
                (building_at_work(r) is not None or
                 any(site[0] == kind for site in c.st.sites)):
            return True                 # (an Esc was held back: let go by a key)
        if c.io.now() < r.next:
            return False
        return r.stage != "money" or next_rebuild(c.st) == kind or \
            rebuild_needs(c.st, r) not in (None, "wait")
    return due


def _let_go_due(c):
    return c.st.unfinished_selected and c.io.now() >= c.st.let_go_next


def _let_go_turn(c):
    """An Esc was held back (a building under construction, or one making
    units, may be selected), or a building could not be let go of: our
    units by a key in its place, never Esc. Its own job, so that it is
    done whatever the rebuilds' stages (the fourth review: after a
    rebuild given up its job has ended, the building stayed selected and
    every Esc was held, the one that closes a window of the game's too),
    and with no rebuild at all (a building left selected with its queue
    full). Trial 72: it ends as soon as something that is not a building
    is selected, by whatever means: if units are selected already nothing
    is pressed, and units of ours seen on the screen are boxed."""
    let_go(c.io, c.st, already=True)


def _rebuild_done(kind):
    def done(c):
        r = c.st.rebuild.get(kind)
        return "a new one stands" if r is not None and r.stage == "done" else None
    return done


# --------------------------- Oslo with Germany's Battleships (step 7b.4)
# The owner, 4 December 2026: "If Norway notices that Red Battlecruisers
# are in Oslo, fully load the drops (however it must make sure teal or
# brown participate - otherwise don't get involved in defending Oslo).
# Otherwise it can walk and drop." And the loading waits while the enemy
# is at home, as it did, except to fill the Dropships for Oslo. While he is
# at our buildings by Oslo the camera looks at Oslo every OSLO_LOOK_EVERY
# seconds (the job "Oslo look", raised as the defence is and before it:
# nobody is sent to Oslo before it has been looked at once). What the looks
# read names two situations of the table: his Battleships there with our
# allies' units (nobody walks to Oslo; the Dropships are filled and drop
# there: the job "Oslo drop"), and his Battleships there with none of our
# allies' (nobody walks and nobody flies there: Norway keeps out). With
# none of his Battleships seen, the men walk as they did, and the Dropships
# loaded by then drop at Oslo too, once for the attack (the owner, 5
# December 2026, asked whether they should drop there or keep to Russia's
# words: "Should drop there").
OSLO = "Oslo 1000"
OSLO_LOOK_EVERY = 4            # seconds between looks at Oslo while it is attacked
OSLO_LOOK_WAIT = 0.1           # seconds after the view is moved there before the
OSLO_LOOK_TRIES = 5            # first of its pictures (at most this many, 0.1 s
                               # apart, until one shows the view: the defence
                               # waits for the first look)
OSLO_SHIPS_KEEP = 12           # seconds one of his Battleships seen there is
                               # believed after the look that saw it (the eye
                               # misses a moving one in two looks of six)
OSLO_ALLIES = 3                # of our allies' units seen there at a look: they
                               # are in the fight (one or two may be misread).
                               # Planes count: the eyes cannot tell the UK's
                               # Spitfires from men, and the map sends twelve to
                               # Oslo with Germany's landing (the owner, 5
                               # December 2026: "Yes they count as allies")
OSLO_ALLIES_KEEP = 12          # seconds they are believed after the look that saw them
OSLO_FILL_MOST = 60            # seconds the Dropships are filled for Oslo; then
                               # those full by then go
RECALL_BOXES = DEFEND_BOXES    # boxes of men in one turn of the call back, at
                               # most: as many as the defence sends in a turn
RECALL_REST = 12               # seconds the men at Oslo are not looked for again
                               # after a call that could send none of them (the
                               # Vultures at their mines, a man alone): three
                               # looks; a man who walks in meanwhile is under
                               # his guns that much longer (a proposal)
RECALL_BODIES = 4              # bodies of ours on the way called back, at most,
                               # the nearest to Oslo first: the defence sends
                               # one lot from the field and one from the keys
                               # every 6 s, and each look there is a second or
                               # two of the hands' time (a proposal)


def oslo_over(st):
    """What the looks at Oslo saw, forgotten (when the attack there is over
    or has not begun): the last look, when the last was taken and how many
    in this attack, when his Battleships and when our allies' units were
    last seen there, since when the Dropships are filled for Oslo, whether
    they were sent there in this attack, the words last written, and the
    ally's word last said to go first."""
    st.oslo_look, st.oslo_looked, st.oslo_looks = None, -1e9, 0
    st.oslo_ships_at = st.oslo_allies_at = -1e9
    st.oslo_fill_from, st.oslo_sent, st.oslo_said = None, False, None
    st.oslo_word = None
    # (the call back of the men sent to Oslo: the defence's turn whose men
    # were called, the bodies on the way still to call, how many of ours a
    # look at Oslo saw and when, and the look whose men were called)
    st.recall_for, st.recall_bodies, st.recall_oslo_last = None, None, False
    st.oslo_ours, st.oslo_ours_at, st.recall_oslo_at = 0, -1e9, -1e9


def oslo_area(mapdata):
    """Oslo's middle and its box (left, top, right, bottom), in tiles: the
    map's place "Oslo 1000"."""
    p = trial.place(mapdata or trial.load_map(), OSLO)
    x, y, w, h = p["x"] / T, p["y"] / T, p["w"] / T, p["h"] / T
    return (x, y), (x - w / 2, y - h / 2, x + w / 2, y + h / 2)


def oslo_attacked(st):
    return st.home_attack is not None and st.home_attack[0] == OSLO


def oslo_believed(st, now):
    """(his Battleships, our allies' units): whether each is believed at
    Oslo now, by the looks."""
    return (now - st.oslo_ships_at <= OSLO_SHIPS_KEEP,
            now - st.oslo_allies_at <= OSLO_ALLIES_KEEP)


def oslo_kept_out(st, now):
    """His Battleships believed at Oslo with none of our allies' units:
    Norway keeps out of Oslo (the owner: "otherwise don't get involved in
    defending Oslo"), a drop made again for it too."""
    ships, allies = oslo_believed(st, now)
    return ships and not allies


def oslo_words(st, now):
    ships, allies = oslo_believed(st, now)
    if not ships:
        return "none of his Battleships"
    return "his Battleships and our allies" if allies else \
        "his Battleships and none of our allies"


def word_waiting(st, now):
    """An ally's word to go that still stands (ALLY_WORDS), not lapsed. It
    goes before a drop at Oslo (the owner, 5 December 2026, asked whether
    Russia's word should go first while the Dropships are filled for
    Oslo: "Russia word should go first"). Not Oslo's own word, and not a
    drop made again ("again": no ally gave it; it waits while they are
    filled for Oslo and is set aside when they go there, as it was
    built)."""
    go = st.go
    return go is not None and go[2] in ALLY_WORDS and now - go[1] <= GO_STALE


def oslo_filling(st, now):
    """The Dropships are being filled for Oslo (a drop made again waits)."""
    return oslo_attacked(st) and st.oslo_fill_from is not None and \
        not st.oslo_sent and all(oslo_believed(st, now))


def _oslo_look_due(c):
    return oslo_attacked(c.st) and c.io.now() - c.st.oslo_looked >= OSLO_LOOK_EVERY


def _oslo_look(c):
    """The camera at Oslo while the enemy is at our buildings there: his
    Battleships, and our allies' units (Russia's brown, the UK's teal),
    read in the place's box (read_zone). A look that showed no picture of
    Oslo saw nothing: the defence then goes on as it did."""
    io, st = c.io, c.st
    mapdata = c.mapdata or trial.load_map()
    point, box = oslo_area(mapdata)
    st.oslo_looked, st.oslo_looks = io.now(), st.oslo_looks + 1
    zone = zone_look(io, st, mapdata, point, label="oslo-look", area=box,
                     wait=OSLO_LOOK_WAIT, tries=OSLO_LOOK_TRIES)
    if zone is not None:
        st.oslo_look = zone
        if zone.ships:
            st.oslo_ships_at = zone.at
        if zone.brown + zone.teal >= OSLO_ALLIES:
            st.oslo_allies_at = zone.at
        if recall_wanted(st, io.now()) and not st.oslo_sent:
            # (men of ours among them: called back, the job "Oslo recall")
            st.oslo_ours = len(our_men(st, zone.pic, zone.view))
            st.oslo_ours_at = zone.at
    words = oslo_words(st, io.now())
    if words != st.oslo_said:
        st.oslo_said = words
        io.log("norway: Oslo looked at: "
               + (zone_words(zone) if zone is not None else "no picture showed it")
               + f"; believed there: {words}")


def recall_wanted(st, now):
    """His Battleships are believed at Oslo and the defence has sent men
    there in this attack: they are called back (the owner, 5 December
    2026, asked whether men already walking to Oslo should be called back
    when Battlecruisers are first seen there: "Yes."). The defence looks
    at Oslo before it sends anyone, so with his Battleships there from the
    start nobody was sent and nothing is called."""
    return oslo_attacked(st) and st.defend_at > -1e9 and oslo_believed(st, now)[0]


def oslo_men_seen(st):
    """A look at Oslo has seen men of ours there since they were last
    called back. Not once the Dropships were sent to Oslo in this attack:
    the men they put down fight there with our allies, and cannot be told
    from those who walked."""
    return not st.oslo_sent and st.oslo_ours > 0 and st.oslo_ours_at > st.recall_oslo_at


def _oslo_recall_due(c):
    """Something of the call back is still to do: the keys' men, the men
    at the field and the bodies on the way, once for each time the
    defence has sent men; and the men of ours a look at Oslo has seen
    there (oslo_men_seen)."""
    st = c.st
    if not recall_wanted(st, c.io.now()):
        return False
    return st.recall_for != st.defend_at or st.recall_bodies is None or \
        bool(st.recall_bodies) or oslo_men_seen(st)


def call_back(io, st, x, y, label="recall"):
    """The men of ours seen at a tile point sent back to the field in
    Finland, as call_men sends those found standing elsewhere: a look
    there, a picture that shows that view, a box only round men seen,
    each box cut down to those who can board (every small picture named:
    take_boarders), and a right-click on the field on the minimap, a
    plain move. RECALL_BOXES boxes at most. (how many were sent, how many
    of ours were seen, what the boxes held, whether more boxes were left
    undrawn); None if no picture showed the place or a window of the
    game's lay over it."""
    clear_modes(io)
    view = look(io, x, y)
    for _ in range(DROP_LOOK_TRIES):    # (the game moves the view a little late:
        pic = io.shot(label, keep=False)    # as zone_look has it)
        shown = live.view_shown(pic) if pic is not None else None
        if shown is not None and abs(shown[0] - view[0]) <= VIEW_SLACK and \
                abs(shown[1] - view[1]) <= VIEW_SLACK:
            break
        io.sleep(0.1)
    else:
        return None                     # (never a box on a picture of somewhere else)
    if window_closed(io, pic, st):
        return None
    men = our_men(st, pic, view)
    boxes = boxes_for(men)
    sent, held_all = 0, []
    for k, box in enumerate(boxes[:RECALL_BOXES]):
        if k and cut_here(io, st):
            break                       # (a cut point: between two boxes)
        count, held = take_boarders(io, alone=False, pic=boxed(io, box))
        held_all.append(held)
        if count:
            io.click(*live.mm_point(*HOME_FIELD), button="right")
            io.sleep(0.05)
            sent += count
    clear_modes(io)
    return sent, len(men), held_all, len(boxes) > len(held_all)


def _oslo_recall(c):
    """The men sent to Oslo called back to the field in Finland, his
    Battleships being there (recall_wanted). One short thing a turn.
    First the army keys that show men, a plain move to the field (a key
    that shows none is not ordered, as the defence has it). Then the men
    seen at the field itself (those the defence sent last have not left
    its view yet). Then, by turns, the men of ours a look at Oslo has
    seen there, under his guns (again at each later look that sees
    some), and the bodies of ours the minimap shows away from the field,
    walking ones too, the nearest to Oslo first: each looked at, and its
    men boxed where they are seen (call_back). The men of the field sent
    by the defence are on no key: they are found by eye only."""
    io, st = c.io, c.st
    mapdata = c.mapdata or trial.load_map()
    point, _ = oslo_area(mapdata)
    if st.recall_for != st.defend_at:
        st.recall_for, st.recall_bodies = st.defend_at, None
        clear_modes(io)
        men = keys = 0
        ordered = panel_of(io.shot("count", keep=False))
        for key in st.army_keys:
            n, panel = men_on_key(io, key, ordered)
            if not n:
                continue
            io.click(*live.mm_point(*HOME_FIELD), button="right")
            io.sleep(0.05)
            men, keys, ordered = men + n, keys + 1, panel
        io.log(f"norway: his Battleships at Oslo: the men sent there are called back "
               f"to the field: {men} men on {keys} of the {len(st.army_keys)} army keys")
        return
    first = st.recall_bodies is None
    if first:
        # (the field, then the bodies away from it as the minimap shows
        # them now, those who walk too: one picture)
        places = men_places(c.watch, c.picture, st) or []
        far = [(x, y) for x, y, n in places
               if abs(x - HOME_FIELD[0]) > CALL_NEAR or abs(y - HOME_FIELD[1]) > CALL_NEAR]
        far.sort(key=lambda p: (p[0] - point[0]) ** 2 + (p[1] - point[1]) ** 2)
        st.recall_bodies = [tuple(LOAD_VIEW)] + far[:RECALL_BODIES]
    # (the field first: its men leave its view in seconds. Then Oslo and
    # the bodies on the way by turns, so that neither waits for the other)
    at_oslo = not first and oslo_men_seen(st) and \
        (not st.recall_bodies or not st.recall_oslo_last)
    st.recall_oslo_last = at_oslo
    if at_oslo:
        (x, y), where = point, "Oslo"
    elif st.recall_bodies:
        x, y = st.recall_bodies.pop(0)
        where = "the field" if (x, y) == tuple(LOAD_VIEW) else f"{x:.0f}, {y:.0f}"
    else:
        return
    done = call_back(io, st, x, y)
    if at_oslo and (done is None or not done[3]):
        # (until a later look sees some there; where none could be sent,
        # Vultures at their mines or a man alone, not for a while)
        st.recall_oslo_at = st.oslo_ours_at if done is not None and done[0] else \
            io.now() + RECALL_REST
    if done is None:
        io.log(f"norway: no picture showed {where}: nobody called back from there")
    elif done[0]:
        io.log(f"norway: {done[0]} men seen at {where} called back to the field")
    else:
        io.log(f"norway: at {where}: {done[1]} of ours seen, none who can board "
               f"({'; '.join(done[2]) or 'no box drawn'}): left there")


def _oslo_drop_due(c):
    """The Dropships at home, the enemy at Oslo, and Oslo looked at once
    at least. While his Battleships and our allies' units are there, and
    none were sent there yet in this attack: they are filled. While his
    Battleships are there and none of our allies': the loading's turn, as
    if Oslo were not attacked (the owner: "Norway would continue normal
    plan"). With none of his Battleships seen, and none sent there yet:
    they go with whoever is aboard. An ally's word that stands goes first
    in every case (word_waiting): once it can be obeyed this job gives
    way to the drop cycle, which sends them where the word says with what
    is loaded, as a word comes before any other work on the Dropships
    (_at_home_due); until then they are filled, and not sent to Oslo."""
    st = c.st
    if not (st.extras and st.cycle == "home" and oslo_attacked(st) and st.oslo_looks
            and st.drop_key is not None and st.drop_count):
        return False
    now = c.io.now()
    ships, allies = oslo_believed(st, now)
    if ships and not allies:
        return _at_home_due(c)
    if st.oslo_sent:
        return False
    if ships:
        # (an ally's word that can be obeyed now: the drop cycle's turn,
        # once this job has said that the word goes first)
        return not (word_waiting(st, now) and go_ready(c.io, st)) or \
            st.oslo_word is not st.go
    return (st.go is None or st.go[2] == "oslo") and \
        bool(st.sent_full or st.drop_full or st.men_aboard)


def _oslo_drop(c):
    """The Dropships while Oslo is attacked. While his Battleships and our
    allies' units are there, the loading's turn (as "Dropships at home"
    has it, which waits while the enemy is at home), until every Dropship
    on the key is full, or OSLO_FILL_MOST seconds have gone and some are;
    then the word to go to Oslo, obeyed at once (the drop's reflexes then
    turn it home if our allies there are gone). While his Battleships are
    there alone, the loading's turn only. With none of his Battleships
    seen, the word at once, with whoever is aboard. An ally's word that
    stands is never set aside for Oslo (the owner, 5 December 2026:
    "Russia word should go first"): while it waits for its time the
    filling goes on and no word for Oslo is given; the Dropships then go
    where it says with what is loaded; and when they are home again, the
    enemy still at Oslo, Oslo is taken up again, filled afresh."""
    io, st = c.io, c.st
    now = io.now()
    ships, allies = oslo_believed(st, now)
    loaded = max(len(st.drop_full), st.sent_full)
    if ships and not allies:
        _at_home(c)                     # (Norway keeps out of Oslo: its plan goes on)
        return
    if st.oslo_fill_from is not None and st.oslo_fill_from < st.home_at:
        # (they have flown and come home since the filling began: a word
        # went first. The filling for Oslo, and its time, begin afresh)
        st.oslo_fill_from = None
        io.log("norway: the Dropships are home from the word that went first: "
               "Oslo is taken up again")
    if ships:
        if st.oslo_fill_from is None:
            st.oslo_fill_from = now
            io.log(f"norway: his Battleships at Oslo and our allies there: the "
                   f"Dropships are filled for Oslo ({loaded} of {st.drop_count} full)")
        word = st.go if word_waiting(st, now) else None
        if word is not None and st.oslo_word is not word:
            st.oslo_word = word         # (said once a word)
            io.log(f"norway: the word for {word[0]} ({word[2]}) goes first: the "
                   f"Dropships go there with what is loaded, and to Oslo after")
        if word is not None and go_ready(io, st):
            return                      # (the drop cycle sends them, in this pass)
        full = loaded >= st.drop_count
        if word is not None or (not full and not (
                now - st.oslo_fill_from >= OSLO_FILL_MOST and (loaded or st.men_aboard))):
            _at_home(c)
            return
        why = "every Dropship full" if full else \
            f"{loaded} of {st.drop_count} full after {OSLO_FILL_MOST} s"
    else:
        why = f"none of his Battleships seen there; {loaded} of {st.drop_count} full"
    if st.go is not None and st.go[2] != "oslo":
        # (a drop made again, or a word that lapsed while they were filled)
        io.log(f"norway: the word for {st.go[0]} ({st.go[2]}) is set aside")
    st.go, st.oslo_sent = (OSLO, now, "oslo"), True
    io.log(f"norway: the Dropships go to Oslo ({why})")


def oslo_ships_allies(c):
    """His Battleships at Oslo, and our allies' units there with them, as
    the looks at Oslo have seen (each believed OSLO_SHIPS_KEEP or
    OSLO_ALLIES_KEEP seconds after the look that saw it)."""
    st = c.st
    if oslo_attacked(st) and all(oslo_believed(st, c.io.now())):
        return "Germany's Battleships at Oslo, and our allies' units there"
    return None


def oslo_ships_alone(c):
    """His Battleships at Oslo, and none of our allies' units there."""
    st = c.st
    if not oslo_attacked(st):
        return None
    ships, allies = oslo_believed(st, c.io.now())
    if ships and not allies:
        return "Germany's Battleships at Oslo, and none of our allies' units there"
    return None


SIGNS.update(oslo_ships_allies=oslo_ships_allies, oslo_ships_alone=oslo_ships_alone)


# --------------------------------------------- Oslo after the enemy
# The owner, after trial 74 (11 December 2026): "When norway clears Oslo
# from red units , it needs to retake the city building a supply depot."
# and "When Oslo is cleared of red units, Norway needs to reload its
# infantry into its Dropships." By the map (its trigger 99, read with
# replay_tools/trig.py): while the round's countdown stands at 2:00 or
# less, a player with a building in the place "Oslo 1000" (tiles 81 to 98
# by 49 to 59), when none of his foes and none of his allies has one
# there, is given 1000 minerals, once a round, with the line "Oslo 1000"
# on his screen. Trial 74: Germany's landing destroyed our depot, both
# turrets and both bunkers there between 462 and 478 s (the Command
# Center had flown to Kiruna); the Dropships' men cleared Oslo by 496 s
# and stayed there to the end; the line "Oslo 1000" came at 2:08 and at
# 5:29 and never again.
OSLO_GONE_LOOKS = 4            # looks of the board running that show none of our
                               # colour at a building's place (GONE_REACH round
                               # it; a look with the view's rectangle over it is
                               # left out): it is gone. The minimap's bars hide a
                               # standing building for a picture or two
                               # (GONE_LOOKS); trial 74: standing ones showed 13
                               # to 25 pixels there, destroyed ones none at eight
                               # looks running and more (a proposal)
OSLO_AFTER_EVERY = 6           # seconds between two looks at Oslo once the enemy
                               # is seen there no more (as the defence's orders;
                               # a proposal)
OSLO_AFTER_MOST = 240          # seconds after that the looks go on at the most
                               # (a proposal: the men are sent off in the first
                               # few; the rest is waiting for those who walk in
                               # late)
OSLO_HOME_EMPTY = 2            # looks running that found no man of ours there who
                               # can board: the men are on their way (a proposal)
OSLO_DEPOT_SPOTS = [(84, 51), (96, 55), (89, 53)]   # top-left tiles, inside "Oslo
                               # 1000": where the map puts our depot, our east
                               # bunker and our Command Center, so ground that
                               # takes a building; the depot's own first (three
                               # tiles west of the beacon, clear of the mines'
                               # spots)
OSLO_DEPOT_VIEW = (90.5, 53.5) # tile point brought to the middle of the screen:
                               # all three spots are then in the view, clear of
                               # the panel
OSLO_DEPOT_BUILD = 110         # seconds after the placing by which the depot may
                               # still be under construction: the SCV's walk
                               # from Arkhangelsk (not measured: some 150 tiles
                               # round the gulf, at 3.7 tiles a second and with
                               # the turns of the road, about a minute), a
                               # depot's 25 s, and as much again to spare (a
                               # proposal)
OSLO_DEPOT_EVERY = 6           # seconds between two looks of the depot's job
OSLO_DEPOT_TRIES = 3           # orders at the most (a proposal)
OSLO_DEPOT_RETRY = 30          # seconds after an order that placed nothing (no
                               # money for a depot, every spot taken) before the
                               # next (a proposal)
OSLO_HELD_WAIT = 60            # seconds after Oslo was seen clear that a building
                               # of ours still believed standing there is waited
                               # on (men of ours standing on a ruin hide its
                               # loss from the minimap until they have left: in
                               # trial 74 they showed 14 to 23 pixels, as much as
                               # a building); then Oslo is taken for held (a
                               # proposal)


def oslo_after_over(st):
    """What the work at Oslo after an attack has done, forgotten (he is
    there again, or has not been yet): when he was seen there no more,
    when Oslo was seen clear of him, the last look and whether it saw
    men of ours to call, the looks that found none, the men sent; the
    depot's stage, when and where it was placed, the orders given."""
    st.oslo_after = st.oslo_clear_at = None
    st.oslo_after_look, st.oslo_call, st.oslo_home_empty = -1e9, False, 0
    st.oslo_home, st.oslo_home_sent, st.oslo_after_said = None, 0, None
    st.oslo_depot, st.oslo_depot_at, st.oslo_depot_tile = None, -1e9, None
    st.oslo_depot_look, st.oslo_depot_tries, st.oslo_depot_said = -1e9, 0, None


def oslo_watch(c):
    """Whether Norway still holds Oslo, kept from the board's looks: the
    places where the map puts buildings of ours inside "Oslo 1000" (and a
    depot of ours built there since), each believed standing until
    OSLO_GONE_LOOKS looks running show none of our colour on the minimap
    there. Sure when it says gone (a building does not come back). Not
    sure when it says standing: units of ours on a ruin show as much of
    our colour as the building did, for as long as they stand there."""
    st, b = c.st, c.st.board
    if st.oslo_stood is None:
        m = c.mapdata or trial.load_map()
        _, (l, t, r, bt) = oslo_area(m)
        st.oslo_stood = [(x, y) for x, y in m["slots"][SLOT]["structures"]
                         if l * T <= x <= r * T and t * T <= y <= bt * T]
    if b is None or not hasattr(b, "count_near") or not getattr(b, "masks", None) \
            or getattr(b, "looks", 0) == st.oslo_board_look:
        return
    st.oslo_board_look = b.looks
    for xy in list(st.oslo_stood):
        if b.under_view(xy, GONE_REACH):
            continue                    # (what is under the rectangle is not told)
        if b.count_near("own", xy, GONE_REACH):
            st.oslo_empty.pop(xy, None)
            continue
        st.oslo_empty[xy] = st.oslo_empty.get(xy, 0) + 1
        if st.oslo_empty[xy] >= OSLO_GONE_LOOKS:
            st.oslo_stood.remove(xy)
            del st.oslo_empty[xy]
            c.io.log(f"norway: none of our colour where a building of ours stood "
                     f"at Oslo ({int(xy[0]) // T}, {int(xy[1]) // T}), "
                     f"{OSLO_GONE_LOOKS} looks running: it is gone (or has flown)"
                     + (f"; {len(st.oslo_stood)} still believed standing there"
                        if st.oslo_stood else ": Norway holds Oslo no more"))


def oslo_cleared(c):
    """The enemy has been at our buildings by Oslo and the board sees him
    there no more: the men of ours there go back to the Dropships and,
    Oslo lost, an SCV builds a supply depot there (the jobs "Oslo reload"
    and "Oslo depot"). It stands until both have done their work, or he
    is there again (the work then begins afresh when he is gone)."""
    st = c.st
    now = c.io.now()
    oslo_watch(c)
    if oslo_attacked(st):
        st.oslo_hit_at = now
        if st.oslo_after is not None:
            oslo_after_over(st)
        return None
    if st.oslo_hit_at is None:
        return None
    if st.oslo_after is None:
        st.oslo_after = now
    if st.oslo_home == "done" and st.oslo_depot in ("ours", "held", "given up"):
        return None
    return "the enemy has been at our buildings by Oslo and is there no more"


SIGNS.update(oslo_cleared=oslo_cleared)
SIGNS.update(supply_short=supply_short)


def _oslo_reload_due(c):
    st = c.st
    return st.oslo_after is not None and st.oslo_home != "done" and \
        (st.oslo_call or c.io.now() - st.oslo_after_look >= OSLO_AFTER_EVERY)


def _oslo_reload(c):
    """Oslo after the enemy: the camera at Oslo every OSLO_AFTER_EVERY
    seconds (zone_look, the place's box read as the looks of the attack
    read it). While any of his units is seen there nothing is done. Seen
    clear, the men of ours seen there are sent back to the field in
    Finland, where the loading puts them into the Dropships as they come
    (call_back: a box only round men seen, each box cut down to those who
    can board, a plain move to the field; the Vultures at their mines,
    an SCV and anything not known stay). One short thing a turn: a look,
    or a call. Done when OSLO_HOME_EMPTY looks running found nobody there
    who can board."""
    io, st = c.io, c.st
    mapdata = c.mapdata or trial.load_map()
    point, box = oslo_area(mapdata)
    now = io.now()

    def say(words):
        if st.oslo_after_said != words:
            st.oslo_after_said = words
            io.log("norway: " + words)

    def empty(words):
        st.oslo_home_empty += 1
        if st.oslo_home_empty >= OSLO_HOME_EMPTY:
            st.oslo_home = "done"
            say(f"{words}: {st.oslo_home_sent} men sent from Oslo to the field "
                f"in all, to be loaded again")
    if st.oslo_call:
        st.oslo_call = False
        done = call_back(io, st, point[0], point[1], label="oslo-home")
        if done is None:
            say("no picture showed Oslo: nobody sent to the field from there")
        elif done[0]:
            st.oslo_home_empty = 0
            st.oslo_home_sent += done[0]    # (a call draws RECALL_BOXES boxes of
            # twelve at most: more men than that are found by the next look)
            io.log(f"norway: Oslo is clear: {done[0]} men seen there sent back to "
                   f"the field in Finland, to be loaded into the Dropships again")
        else:
            empty(f"at Oslo: {done[1]} of ours seen, none who can board "
                  f"({'; '.join(done[2]) or 'no box drawn'})")
        return
    st.oslo_after_look = now
    if now - st.oslo_after > OSLO_AFTER_MOST:
        st.oslo_home = "done"
        say(f"Oslo was looked at for {OSLO_AFTER_MOST} s after the enemy: no more "
            f"({st.oslo_home_sent} men sent from there to the field)")
        return
    zone = zone_look(io, st, mapdata, point, label="oslo-after", area=box,
                     wait=OSLO_LOOK_WAIT, tries=OSLO_LOOK_TRIES)
    if zone is None:
        say("no picture showed Oslo: it is looked at again")
        return
    if zone.men or zone.tanks or zone.ships or zone.fighters:
        st.oslo_clear_at = None
        say(f"Oslo is not clear yet: {zone_words(zone)}")
        return
    if st.oslo_clear_at is None:
        st.oslo_clear_at = zone.at
        io.log("norway: Oslo is seen clear of his units")
    if window_closed(io, zone.pic, st):
        return
    if our_men(st, zone.pic, zone.view):
        st.oslo_call = True             # (the call: this job's next turn, at once)
    else:
        empty("no man of ours seen at Oslo")


def _oslo_depot_due(c):
    st = c.st
    return st.oslo_after is not None and st.oslo_clear_at is not None and \
        st.oslo_depot not in ("ours", "held", "given up") and \
        c.io.now() - st.oslo_depot_look >= OSLO_DEPOT_EVERY


def _oslo_depot(c):
    """Oslo seen clear after the enemy, and none of our buildings there
    left standing (oslo_watch): one SCV builds a supply depot inside
    "Oslo 1000", which retakes the city by the map's rule. The order is
    given with the camera at Oslo and the SCV walks there from wherever
    it stands (depot_on: the placing of the depot by the Heavy Industry,
    on the first of OSLO_DEPOT_SPOTS whose footprint shows green). The
    depot is written down as a building under construction (st.sites)
    and its SCV kept from other work for OSLO_DEPOT_BUILD seconds; then
    the board must show a building's worth of our colour on its spot
    (building_seen), or another is ordered, OSLO_DEPOT_TRIES at most.
    While a building of ours is still believed standing there no depot
    is built; after OSLO_HELD_WAIT so, Oslo is taken for held."""
    io, st = c.io, c.st
    now = io.now()
    st.oslo_depot_look = now

    def say(words):
        if st.oslo_depot_said != words:
            st.oslo_depot_said = words
            io.log("norway: " + words)
    if st.oslo_depot == "built":
        if now - st.oslo_depot_at < OSLO_DEPOT_BUILD:
            return                      # (the SCV is on its way, or building)
        tx, ty = st.oslo_depot_tile
        spot = (tx + DEPOT_SIZE[0] / 2, ty + DEPOT_SIZE[1] / 2)
        b = st.board
        if b is not None and hasattr(b, "under_view") and \
                b.under_view((spot[0] * T, spot[1] * T), GONE_REACH):
            return                      # (the view's rectangle over it: the next look)
        if b is None or building_seen(st, spot):
            st.oslo_depot = "ours"
            if (spot[0] * T, spot[1] * T) not in st.oslo_stood:
                st.oslo_stood.append((spot[0] * T, spot[1] * T))
            say(f"a supply depot of ours stands at Oslo ({tx}, {ty})"
                + ("" if b is not None else " (not looked at: no board)")
                + ": the city is held again")
            return
        st.oslo_depot = None            # (the SCV killed on its way, or the
        say(f"no depot of ours seen at Oslo ({tx}, {ty}) "     # ground taken)
            f"{OSLO_DEPOT_BUILD} s after its order")
    if st.oslo_stood:
        if now - st.oslo_clear_at >= OSLO_HELD_WAIT:
            st.oslo_depot = "held"
            say(f"Oslo is clear and {len(st.oslo_stood)} of our buildings there "
                f"are still believed standing: no depot is built")
        return
    if st.oslo_depot_tries >= OSLO_DEPOT_TRIES:
        st.oslo_depot = "given up"
        say(f"the depot at Oslo is given up after {OSLO_DEPOT_TRIES} orders")
        return
    if not st.scv_count or st.scvs_sent is None:
        say(f"Norway holds Oslo no more, and key {SCV_KEY} holds no SCV to "
            f"build a depot there")
        return
    i = free_scv(st, now)
    if i is None:
        return
    tile = depot_on(io, st, i, OSLO_DEPOT_SPOTS, "at Oslo", view_at=OSLO_DEPOT_VIEW)
    if tile == "wait":
        return
    st.oslo_depot_tries += 1
    if tile is None:                    # (no money, or every spot taken: later)
        st.oslo_depot_look = io.now() + OSLO_DEPOT_RETRY - OSLO_DEPOT_EVERY
        say(f"no depot could be placed at Oslo (order {st.oslo_depot_tries} of "
            f"{OSLO_DEPOT_TRIES}): again in {OSLO_DEPOT_RETRY} s")
    if tile is not None:
        st.oslo_depot, st.oslo_depot_at, st.oslo_depot_tile = "built", io.now(), tile
        st.scv_busy[i] = io.now() + OSLO_DEPOT_BUILD
        site_placed(st, "Oslo depot", "build",
                    (tile[0] + DEPOT_SIZE[0] / 2, tile[1] + DEPOT_SIZE[1] / 2),
                    io.now() + OSLO_DEPOT_BUILD)
        say(f"Oslo is clear and none of our buildings stands there: a supply "
            f"depot ordered at Oslo ({tile[0]}, {tile[1]}), to retake the city")


# ----------------------------------------------- the situation board
# docs/adaptive-plan.md, phase 1: what the bot believes of the game,
# written to the log and read by nothing in play.
BOARD_HOSTILE = [0, 1, 7, 6]   # Germany, Italy, Spain, and the computer in white
BOARD_ALLIES = [2, 3, 5]       # Britain, France, Russia
BOARD_WATCHED = ["Helsinki 400", "Kiruna 200", "Oslo 1000", "Narvik 200",
                 "Trondheim 100", "Murmansk 100", "Arkhangelsk 100",
                 "Shetland 300", "Berlin 1000", "Romania 300"]
FINLAND_BY = 150               # game seconds (2:30): Finland is to be clear by then


def board_circles(mapdata):
    """What Norway's board leaves out where the camera looks, as its drop
    zone does (read_zone): every building the map places, for men, tanks
    and fighters (Germany's at Berlin were read as his men while Norway
    looked at a drop zone), and only the map's wrecks for Battlecruisers
    (his ships fly over his cities: on a picture of Russia's trial 47,
    three over Berlin lay inside a building's circle)."""
    return {"skip_of": lambda cam: trial.buildings_on_camera(mapdata, cam),
            "ship_skip_of": lambda cam: trial.wrecks_on_camera(mapdata, cam)}


def board_facts(io, st):
    """What Norway knows without looking, for the board's line."""
    out = {"Finland": "clear" if st.finland_clear else
           f"not clear (the attack at stage {st.stage})"}
    if st.landed:
        out["landed"] = ", ".join(sorted(st.landed))
    if st.depots_placed:
        out["depots ordered"] = st.depots_placed
    if st.drop_key:
        out["Dropships"] = (f"{st.drop_count} on key {st.drop_key}, "
                            + CYCLE_SAID.get(st.cycle, st.cycle)
                            + (", men aboard" if st.men_aboard else "")
                            + (f", {st.drops} drops made" if st.drops else ""))
    if st.jobs is not None and st.jobs.facts():
        out["jobs"] = st.jobs.facts()
    going = [(kind, r) for kind, r in st.rebuild.items() if r.stage != "done"]
    if going:
        out["rebuilding"] = ", ".join(
            f"{kind} {r.stage}" + (" (its tower)" if r.part == "tower" else "")
            + (f" ({r.why})" if r.why else "")
            for kind, r in going)
    word = st.go or st.last_go
    if word:
        out["asked of us"] = (f"drop at {situation._plain(word[0])} ({word[2]}), "
                              f"{io.now() - word[1]:.0f} s ago"
                              + ("" if st.go else ", obeyed"))
    return out


def board_situations(st, mapdata=None):
    """The situations of the plan's phase 0 that Norway can name from
    what it sees. Named in the log only: nothing is done about them."""
    def finland(b):
        if st.finland_clear or b.clock is None or b.clock < FINLAND_BY:
            return None
        return (f"not taken by {FINLAND_BY // 60}:{FINLAND_BY % 60:02d}: "
                f"{b.count_in(0, FINLAND)} of Germany's pixels there, "
                f"{b.count_in('ours', FINLAND)} of our men's")

    def not_back(b):
        # home after a drop with few of those that flew back on the key
        # (those that stayed home are on it as well)
        sent = getattr(st, "drop_sent", 0)
        if not st.drops or st.cycle != "home" or not sent:
            return None
        back = st.drop_count - getattr(st, "drop_stayed", 0)
        if back > sent * BACK_SHARE:
            return None
        return (f"{max(back, 0)} of the {sent} that flew back on the key after "
                f"drop {st.drops} ({st.drop_count} on it)")

    def gone(kind):
        def test(b):
            # where it came down shows none of our colour (and the view's
            # rectangle, which hides what is under it, is not over it)
            if kind not in st.landed:
                return None
            if kind in st.at:
                x, y = st.at[kind][0] * T, st.at[kind][1] * T
            elif kind == "Starport":
                port = russia_starport(mapdata or trial.load_map())
                x, y = port["x"], port["y"]
            else:
                return None
            if b.under_view((x, y), GONE_REACH) or b.count_near("own", (x, y), GONE_REACH):
                return None
            return f"none of our colour where it stood ({int(x) // T}, {int(y) // T})"
        test.hold, test.least = GONE_HOLD, GONE_LOOKS   # (believed as the board's Held)
        return test

    return [("Finland", finland), ("the Dropships did not come back", not_back),
            ("the Starport is gone", gone("Starport")),
            ("the Barracks is gone", gone("Barracks")),
            ("the Command Center is gone", gone("Command Center"))]


BACK_SHARE = 0.5               # of the Dropships that flew, this share or fewer
                               # back on the key: they did not come back
GONE_REACH = 2                 # minimap pixels round a building's middle looked at
GONE_HOLD = 12.0               # seconds over which every look must have shown none of
GONE_LOOKS = 3                 # our colour there, and at least so many looks: the
                               # game's bars on the minimap (the frame closing in on a
                               # place) hide a standing building for a picture or two,
                               # a few times 2.6 s apart (the bench, 5 December 2026).
                               # A real loss is so noticed 12 s later (the owner, 5
                               # December 2026: "Acceptable")


def run(io, mapdata=None, general=None, save_lessons=None, ears=None):
    """Norway's game: for now (v0.01) the opening only."""
    mapdata = mapdata or trial.load_map()
    io.log(f"build {trial.build_id()} (Norway)")
    side = mapdata["slots"][SLOT]
    first = io.shot("start")
    watch = live.Watch(first, side["structures"], side["units"])
    if not live.minimap_showing(first) or not watch.ok:
        io.log("The live game's minimap is not on screen. Nothing done.")
        return {"norway": "no minimap"}
    st = State()
    st.clock = team_rules.GameClock(io.now)
    st.clock.update(first)
    st.ears = ears
    if ears is not None:
        from bot import places
        ears.places = places.names_for_chat(mapdata)
    else:
        io.log("no API key: the chat cannot be read, so the Dropships are "
               "loaded but never sent ('@N drop <city>', 'gone east')")
    raw = io
    st.board = situation.Board(
        mapdata, watch, first, SLOT, BOARD_HOSTILE, BOARD_ALLIES,
        watched=BOARD_WATCHED, facts=lambda: board_facts(raw, st),
        situations=board_situations(st, mapdata), round_of=trial.round_timer,
        schedule=timetable.load(), quick=True,     # (quick looks: home attacked)
        **board_circles(mapdata))
    io = situation.Fed(raw, st)         # every picture is shown to the board
    try:
        # the chat is looked at by a thread of its own from here on (the
        # played game: the app gave the ears a grabber); what it reads is
        # collected by `heard`
        if ears is not None and ears.watch(st.clock.time):
            raw.log("the chat is watched by itself, a look every "
                    f"{ears.watch_every} s")
        opening(io, watch, mapdata, st, first)
    finally:
        if ears is not None:
            ears.unwatch()
            heard(raw, mapdata, st)     # (the lines read last, into the log)
            raw.log(ears.summary())
        if st.board is not None:
            raw.log(st.board.summary())
    for kind in ("Barracks", "Starport", "Command Center"):
        if kind in st.lifted:
            io.key(KEYS[kind])
            io.sleep(0.2)
            io.shot("at-" + kind.split()[0].lower())
    return {"norway": "opening", "lifted": sorted(st.lifted),
            "landed": sorted(st.landed), "finland_clear": st.finland_clear}
