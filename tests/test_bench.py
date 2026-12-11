"""The test bench (replay_tools/bench.py, phase 1c of docs/adaptive-plan.md):
the bot's eyes, board and decisions run over recorded games, and what a
change to the code alters. Here on small recordings made up in a
temporary folder; the real ones stay out of the repository."""
import json
import os
import re
import sys
import types

import numpy as np
from PIL import Image

from bot import board, norway, trial
from eyes import live

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "replay_tools"))
import bench  # noqa: E402

GREEN = (41, 235, 51)


def screen(points):
    """A whole screen, black but for the minimap's top border and our
    green at the given map points."""
    a = np.zeros((1080, 1920, 3), dtype=np.uint8)
    mm, d = live.MINIMAP, live.DRAWN
    a[mm["top"] - 1, mm["left"]:mm["left"] + mm["width"]] = (200, 200, 200)
    for x, y in points:
        c, r = live.to_drawn(x, y)
        a[d["top"] + r - 1:d["top"] + r + 2, d["left"] + c - 1:d["left"] + c + 2] = GREEN
    return Image.fromarray(a)


def recording(folder, slot, n=6, log=None):
    """A recording of n pictures 1.6 seconds apart, our side's start
    buildings green on its minimap."""
    os.makedirs(folder, exist_ok=True)
    side = trial.load_map()["slots"][slot]
    pic = screen([tuple(p) for p in side["structures"]])
    frames = []
    for i in range(n):
        name = f"frame{i:04d}.png"
        pic.save(os.path.join(folder, name))
        frames.append({"files": [name], "seconds": round(i * 1.6, 2)})
    with open(os.path.join(folder, "info.json"), "w") as f:
        json.dump({"frames": frames}, f)
    if log is not None:
        with open(os.path.join(folder, "log.txt"), "w") as f:
            f.write(log)
    return folder


def test_a_recording_is_run_through_the_board_and_says_whose_game_it_was(tmp_path):
    log = ("   0.01  playing Norway\n"
           "   0.02  build abc1234 (Norway)\n"
           "   1.50  norway: the army attacks at Helsinki\n"
           "   2.00  chat [someone] hello\n"
           "   3.00  board: 0:03 (round 4:56); minerals 400\n")
    path = recording(str(tmp_path / "n1"), "4", log=log)
    lines, stats = bench.bench_one("n1", path)
    assert lines[0] == "# n1: Norway (slot 4), 6 pictures"
    body = [l for l in lines if not l.startswith("#")]
    assert any(" line " in l and "our men:" in l for l in body)      # the board's line
    did = [l for l in body if " did " in l]
    assert did == ["  0:01.5  did    norway: the army attacks at Helsinki"]
    assert not any("chat" in l or "hello" in l for l in lines)       # no chat, no names
    assert stats["looks"] >= 3 and stats["pictures"] == 6
    assert lines[-1].startswith(f"# {stats['looks']} looks")
    # the same recording gives the same trace every time
    assert bench.bench_one("n1", path)[0] == lines


def test_whose_game_it_was_is_told_by_the_colours_without_a_log(tmp_path):
    m = trial.load_map()
    path = recording(str(tmp_path / "r1"), "5", n=2)
    first = Image.open(os.path.join(path, "frame0000.png")).convert("RGB")
    assert bench.side_of(path, first, m) == "5"
    lines, _ = bench.bench_one("r1", path)
    assert lines[0].startswith("# r1: Russia (slot 5)")
    path = recording(str(tmp_path / "n2"), "4", n=2)
    first = Image.open(os.path.join(path, "frame0000.png")).convert("RGB")
    assert bench.side_of(path, first, m) == "4"


def test_only_folders_with_the_recorder_s_info_are_recordings(tmp_path):
    recording(str(tmp_path / "a"), "4", n=2)
    recording(str(tmp_path / "b"), "5", n=3)
    os.makedirs(tmp_path / "bench")                 # the bench's own output
    assert [n for n, _ in bench.recordings(str(tmp_path))] == ["b", "a"]   # the larger first
    assert [n for n, _ in bench.recordings(str(tmp_path), ["a"])] == ["a"]


def test_the_log_s_clock_is_taken_from_the_board_s_lines(tmp_path):
    log = ("   5.00  playing Russia\n"
           "  65.00  board: 1:00 (round 4:00); minerals 0\n"
           "  70.00  dogfight: 1 Battlecruiser seen\n"
           "  75.00  board: fleet: 6 Scouts on 90, parked\n"
           "  80.00  chat [someone] dogfight: hello\n")
    os.makedirs(tmp_path / "r2")
    with open(tmp_path / "r2" / "log.txt", "w") as f:
        f.write(log)
    did, offset, fleet = bench.read_log(str(tmp_path / "r2"), "5")
    assert offset == 5.0
    assert did == [(65.0, "dogfight: 1 Battlecruiser seen")]
    assert fleet == [(70.0, 6)]


def test_what_a_change_alters_is_listed_kind_by_kind(tmp_path, capsys):
    old, new = tmp_path / "old", tmp_path / "new"
    os.makedirs(old)
    os.makedirs(new)
    same = ["# r47: Russia (slot 5), 3 pictures",
            "  0:01.0  board  Berlin: Germany -> white",
            "  0:15.0  line   0:15 (round 4:38); minerals 0"]
    (old / "r47.txt").write_text("\n".join(same + [
        "  1:53.0  strike 2 Battlecruisers seen: nothing covers them, the fleet goes for them"]) + "\n")
    (new / "r47.txt").write_text("\n".join(same[:1] + same[2:] + [
        "  1:53.0  strike 2 Battlecruisers seen: a turret or bunker beside them, the fleet holds off"]) + "\n")
    (old / "n33.txt").write_text("\n".join(same) + "\n")
    (new / "n33.txt").write_text("\n".join(same) + "\n")
    out = bench.diff(str(old), str(new))
    assert out["n33"] == ([], [])
    gone, came = out["r47"]
    assert gone == ["  0:01.0  board  Berlin: Germany -> white",
                    "  1:53.0  strike 2 Battlecruisers seen: nothing covers them, the fleet goes for them"]
    assert came == ["  1:53.0  strike 2 Battlecruisers seen: a turret or bunker beside them, "
                    "the fleet holds off"]
    printed = capsys.readouterr().out
    assert "2 recordings compared; 1 changed" in printed
    assert "  strike: 1 gone, 1 new" in printed and "  board: 1 gone, 0 new" in printed
    assert os.path.isfile(new / "r47.diff") and not os.path.isfile(new / "n33.diff")


def test_how_quick_the_hands_were_is_read_from_the_log(tmp_path):
    """Hands (step 5): from the bot's log, the inputs a minute, the gaps
    between them, each dogfight's orders (a click for each fleet key is
    one order) and the switch from the ground to the air."""
    log = ("   0.00  playing Russia\n"
           "  10.00  hit: most of the ground sent in 30 s (40 groups): now the air\n"
           "  10.10  key 9\n"
           "  10.40  click left 734,929\n"
           "  10.50  air: with the hit -> fighting (dogfight on the way to Berlin 1000)\n"
           "  11.20  key 9\n"
           "  11.25  click right 500,400\n"
           "  11.30  key 0\n"
           "  11.35  click right 500,400\n"
           "  12.60  key 9\n"
           "  12.65  click right 520,400\n"
           "  12.90  key 0\n"
           "  12.95  click right 520,400\n"
           "  13.00  dogfight: 2 orders in 3 s (no enemy left near the fleet)\n"
           "  14.00  AIR REPORT\n"
           "* Fleet found by Ctrl+C on a Scout: 3 times, 0.30 s each\n")
    os.makedirs(tmp_path / "r9")
    (tmp_path / "r9" / "log.txt").write_text(log)
    lines = bench.hands(str(tmp_path / "r9"))
    assert lines[0].startswith("10 inputs in 0.2 min")
    assert "time in gaps of a second or more: 9%" in lines[0]
    assert lines[1] == ("dogfight at     10 s,   2 s: 2 orders, 1.40 s apart in the middle; "
                        "1 gaps of a second or more (1 s)")
    assert lines[2] == "switch to the air at     10 s: first order of the air 1.25 s later"
    assert lines[3] == "Fleet found by Ctrl+C on a Scout: 3 times, 0.30 s each"
    assert bench.hands(str(tmp_path)) == ["no log"]


# ------------------------------------------------------------ the reflexes' probes
DATA = os.path.join(os.path.dirname(__file__), "data")


def with_panel(pic, name):
    """A copy of a screen with a real bottom panel pasted in (as the
    panel tests do)."""
    out = pic.copy()
    out.paste(Image.open(os.path.join(DATA, name)), (560, 780))
    return out


def fight_recording(folder, slot, pictures, log):
    """A recording of the given pictures 0.5 s apart, the mouse resting
    in the middle of the game view, with the bot's log."""
    os.makedirs(folder, exist_ok=True)
    frames = []
    for i, pic in enumerate(pictures):
        name = f"frame{i:04d}.png"
        pic.save(os.path.join(folder, name))
        frames.append({"files": [name], "seconds": round(i * 0.5, 2), "mouse": [960, 400]})
    with open(os.path.join(folder, "info.json"), "w") as f:
        json.dump({"frames": frames}, f)
    with open(os.path.join(folder, "log.txt"), "w") as f:
        f.write(log)
    return folder


def our_screen(slot):
    side = trial.load_map()["slots"][slot]
    return screen([tuple(p) for p in side["structures"]])


FIGHT_LOG = ("   0.00  playing Russia\n"
             "   0.10  fleet: the Heavy Artillery at Moscow on keys 9 0\n"
             "   0.20  board: fleet: 5 Scouts on 90, parked\n"
             "   0.50  air: with the hit -> fighting (dogfight on the way to Berlin 1000)\n"
             "   0.60  key 0\n"
             "   0.65  click right 500,400\n"
             "   4.50  dogfight: 3 orders in 4 s (no enemy left near the fleet)\n")


def test_the_log_gives_the_fights_the_keys_and_the_drops_in_the_recorder_s_time(tmp_path):
    log = FIGHT_LOG + ("   5.00  key a\n"
                       "   5.02  click left 700,300\n"
                       "   5.03  dogfight: focus fire on a bunker\n"
                       "   6.00  board: fleet: 7 Scouts on 90, parked\n"
                       "   7.00  norway: 3 Dropships out, on key 5\n"
                       "   8.00  norway: drop 1: 3 loaded Dropships fly to unload at 100, 89 "
                       "for Berlin 1000 (gone east; no Russian troops seen near: on the "
                       "city; ...)\n"
                       "   8.50  norway: drop 2: 3 loaded Dropships fly to unload at 139, 91 "
                       "for Berlin 1000 (order; ...; the drop zone: 20 of his men, ...: too "
                       "many under it, 6 tiles back; aimed again)\n"
                       "   8.70  norway: drop 3: 3 loaded Dropships fly to unload at 133, 91 "
                       "for Berlin 1000 (order; ...; the drop zone: 20 of his men, ...: too "
                       "many under it, 6 tiles back; the drop stays where it was sent: ashore "
                       "that is the same place)\n"
                       "   8.80  norway: drop 4: 3 loaded Dropships fly to unload at 90, 54 "
                       "for Oslo 1000 (oslo; on the city; the drop zone: 20 of his men, ...: "
                       "too many under it, 6 tiles back toward where they set off from (the "
                       "drop point is the city's own place); the drop stays where it was "
                       "sent: the Dropships could not be selected)\n"
                       "   8.90  norway: drop 5: 3 loaded Dropships fly to unload at 129, 91 "
                       "for Berlin 1000 (gone east; in front of Russia's men, 16 of its "
                       "army's pixels within 8 tiles of his; the drop zone: ...)\n"
                       "   9.00  chat [someone] key 9\n")
    os.makedirs(tmp_path / "r1")
    (tmp_path / "r1" / "log.txt").write_text(log)
    f = bench.read_fights(str(tmp_path / "r1"), "5")
    ahead = bench.LOG_AHEAD
    assert f["fights"] == [(0.50 - ahead, 4.50 - ahead)]
    assert f["air_keys"] == ["9", "0"]
    assert f["focus"] == [(5.03 - ahead, (700, 300))]
    assert f["scouts"] == [(0.20 - ahead, 5), (6.00 - ahead, 7)]
    # (the first drop was on the city; the second was aimed again after the
    # bot's look, six tiles back: its point is the new one)
    assert f["drops"] == [
        (8.00 - ahead, 3, 100, 89, "5", "Berlin 1000", "gone east", False, None, True, False),
        (8.50 - ahead, 3, 139, 91, "5", "Berlin 1000", "order", True, 6, False, False),
        # (the rule's word says a move, and the line that none was made:
        # the drop stays where it was sent, and no move is read)
        (8.70 - ahead, 3, 133, 91, "5", "Berlin 1000", "order", False, None, False, False),
        (8.80 - ahead, 3, 90, 54, "5", "Oslo 1000", "oslo", False, None, True, False),
        # (sent to Russia's front: the zone's rule moves no such drop back)
        (8.90 - ahead, 3, 129, 91, "5", "Berlin 1000", "gone east", False, None, False, True)]
    assert bench.DROP_STAYS == norway.STAYS and "aimed again" not in norway.STAYS
    assert not any("chat" in x or x == "key 9" for _, x in f["inputs"])
    # what the panel shows: the fleet key after an order; a target click is
    # no selection; a key of another group is
    shows = bench.panel_shows(f["inputs"], f["air_keys"])
    assert shows == [(0.60 - ahead, "0")]


def fight_eyes(monkeypatch, reading=None, gun=None, seen_gun=True, guns=1):
    """The fleet where Ctrl+C puts it, a camera, and what the eyes read
    off each recorded picture (the recordings here are made up). `gun`:
    tiles from the fleet to his turrets, `guns` of them side by side."""
    from eyes import foes
    cam = (4000, 2000)
    monkeypatch.setattr(live, "camera_from_minimap", lambda pic: cam)
    monkeypatch.setattr(trial, "sense_fight", lambda pic, guess, lamps=(): (trial.CENTRED_AT, []))
    monkeypatch.setattr(foes, "read", lambda pic, skip=(), ship_skip=None: reading or foes.Reading())
    if gun is not None:
        fx, fy = trial.screen_to_map(trial.CENTRED_AT[0], trial.CENTRED_AT[1], cam)
        g = [(fx + gun * 32, fy + k * 32) for k in range(guns)]
        monkeypatch.setattr(trial, "guns_standing", lambda w, pic, m: (g, g if seen_gun else []))
        monkeypatch.setattr(trial, "axis_turrets", lambda m: g)


def test_a_trade_against_us_is_found_in_a_recorded_dogfight(tmp_path, monkeypatch):
    """His ten fighters by our five Scouts in a recorded dogfight: the
    reflex's sign fires on the second look, then rests, as in the game."""
    from eyes import foes
    c = trial.CENTRED_AT
    fight_eyes(monkeypatch, foes.Reading([], [], [(c[0] + 150, c[1], 10)]))
    path = fight_recording(str(tmp_path / "r2"), "5", [our_screen("5")] * 10, FIGHT_LOG)
    lines, stats = bench.bench_one("r2", path)
    fired = [l for l in lines if " reflex " in l]
    assert len(fired) == 2, fired
    assert "reflex the trade against us: the trade is against us (0.3): 5 scout against " \
           "10 messerschmitt: we would lose 5 scout (5.0), they 1 messerschmitt (" in fired[0]
    assert stats["reflex the trade against us"] == 2 and stats["dogfights"] == 1
    assert any(l.startswith("# reflexes probed: the trade against us 2 (") for l in lines)


def test_turrets_that_would_cost_a_scout_are_found_and_hidden_ones_are_not(tmp_path, monkeypatch):
    """Three turrets by the fleet in a recorded dogfight and nothing of
    his to shoot: a Scout would die as they pull out, and the reflex's
    sign fires. One turret costs no Scout in that time, and since the
    hull's hurt is no loss (the owner, 5 December 2026) the trade is
    even; the sign fires all the same, said as shot at with nothing to
    gain (the fleet steps back from guns it has nothing to shoot by).
    Guns only under the view's rectangle never were a sign."""
    path = fight_recording(str(tmp_path / "r4"), "5", [our_screen("5")] * 10, FIGHT_LOG)
    fight_eyes(monkeypatch, gun=4, guns=3)
    lines, _ = bench.bench_one("r4", path)
    fired = [l for l in lines if " reflex " in l]
    assert len(fired) == 2 and all("5 scout against 3 turret: we would lose 1 scout (1.0), "
                                   "they none (0.0)" in l for l in fired), fired
    fight_eyes(monkeypatch, gun=4)                       # one: hurt, and no Scout lost
    lines, _ = bench.bench_one("r4", path)
    fired = [l for l in lines if " reflex " in l]
    assert len(fired) == 2 and all(
        "(shot at with nothing to gain): 5 scout against 1 turret: we would lose none (0.0), "
        "they none (0.0)" in l for l in fired), fired
    fight_eyes(monkeypatch, gun=4, guns=3, seen_gun=False)   # only under the view's rectangle
    lines, _ = bench.bench_one("r4", path)
    assert not [l for l in lines if " reflex " in l]


# (a drop's flight: copies of one screen, each marked with its number, and
# stand-ins for the eyes that answer picture by picture)
DROP_LOG = ("   0.00  playing Norway\n"
            "   1.00  norway: 3 Dropships out, on key 5\n"
            "   1.20  key 5\n"
            "   1.40  key u\n"
            "   1.50  click left 142,893\n"
            "   2.00  norway: drop 1: 3 loaded Dropships fly to unload at 133, 91 for "
            "Berlin 1000 (gone east; just behind Russia's front)\n")
MEN = [(norway.FREE_MIDDLE[0] + dx * 40, norway.FREE_MIDDLE[1] + dy * 40, 1)
       for dx in range(-2, 3) for dy in range(-2, 2)]       # (twenty of his men round the middle)
BUNKERS = [((133 + 3) * 32, 91 * 32), ((133 - 3) * 32, 92 * 32), (133 * 32, 87 * 32)]
NONE_ELSE = "0 tanks, 0 Battlecruisers, 0 fighters; 0 of Russia's men and 0 of the UK's seen"


def marked(pic, i):
    """A copy of a screen marked (in its top-left pixel) as the i-th
    picture of a recording."""
    out = pic.copy()
    out.putpixel((0, 0), (i % 256, i // 256, 77))
    return out


def which(pic):
    """The number a picture is marked with; -1 if it is not."""
    r, g, b = pic.getpixel((0, 0))[:3]
    return r + 256 * g if b == 77 else -1


def drop_recording(folder, n, log):
    """A recording of Norway's game: n marked pictures, 0.5 s apart."""
    base = our_screen("4")
    return fight_recording(folder, "4", [marked(base, i) for i in range(n)], log)


def view_at(x, y):
    """The view (its top-left tile) with tile point (x, y) in the middle
    of the free view, where the bot's look at it puts it."""
    mx, my = norway.FREE_MIDDLE
    return x - mx / live.TILE_PX, y - my / live.TILE_PX


def drop_eyes(monkeypatch, view, men=lambda i: [], allies=lambda i: {}, ships=lambda i: [],
              guns=()):
    """What each picture of a made-up recording shows, by its number: the
    view, and what the camera reads there of his men, our allies' men and
    his Battlecruisers (screen points); his bunkers standing (map points);
    no building the map places in the way."""
    from eyes import foes
    monkeypatch.setattr(live, "view_shown", lambda pic: view(which(pic)))
    monkeypatch.setattr(live, "allies_seen", lambda pic, *a, **k: allies(which(pic)))
    monkeypatch.setattr(foes, "read", lambda pic, skip=(), ship_skip=None: foes.Reading(
        bodies=ships(which(pic)), soldiers=men(which(pic))))
    monkeypatch.setattr(trial, "buildings_on_view", lambda m, v, *a, **k: [])
    monkeypatch.setattr(trial, "guns_standing", lambda w, pic, m: (list(guns), list(guns)))
    monkeypatch.setattr(trial, "gun_kind", lambda m, g: "bunker")
    monkeypatch.setattr(trial, "enemy_units_px", lambda w, pic, m: set())


def drop_probe(path):
    """The drops' probe alone over a made-up recording: (what it said,
    with the recorder's seconds, and its counts)."""
    with open(os.path.join(path, "info.json")) as f:
        frames = json.load(f)["frames"]
    m = trial.load_map()

    def picture(file):
        with Image.open(os.path.join(path, file)) as im:
            return im.convert("RGB")
    side = m["slots"]["4"]
    watch = live.Watch(picture(frames[0]["files"][0]), side["structures"], side["units"])
    return bench.probe_drops(bench.read_fights(path, "4"), frames, picture, watch, m)


def fired(said):
    return [(t, w) for t, w, *kind in said if not kind]


def eyes(said):
    return [(t, w) for t, w, *kind in said if kind == ["eyes"]]


def test_a_drop_zone_full_of_his_men_is_found_in_a_recorded_flight(tmp_path, monkeypatch):
    """The owner: a gun by the drop zone is a minor thing, his men there
    are not; and men are counted only where the camera sees them. Over a
    recorded flight whose pictures look at the drop zone (a picture is
    taken for one of the bot's looks there, every DROP_LOOK_EVERY seconds,
    only if its view has the drop point near its middle), reckoned from
    the recorded U and its click, from the rally point (the drop key was
    pressed), to its arrival over the drop point, and probed from the
    drop's line: the look made at launch is the last picture of the drop
    zone before the line, and the next look comes DROP_LOOK_EVERY seconds
    after the line. Bunkers alone by the drop point fire nothing. His men
    coming in sight partway through the flight (the launch's look saw
    none, so the drop was not aimed again), fewer than DROP_GROUND but
    with the bunkers more than ours aboard, fire the wait on the second
    look that sees them, and the bench says where the Dropships would have
    waited: out of his men's reach (the probe of that flight ends there:
    the recording went on to the drop). What the looks read is said when
    it changes: at the launch's look, and at the first look that sees his
    men. A flight whose pictures look elsewhere is not judged: what the
    minimap shows of his men is no count."""
    path = drop_recording(str(tmp_path / "n1"), 40, DROP_LOG)
    view, since = [view_at(133, 91)], [99]
    drop_eyes(monkeypatch, lambda i: view[0], men=lambda i: MEN[:19] if i >= since[0] else [],
              guns=BUNKERS)
    his = {live.to_drawn((133 + dx) * 32, (91 + dy) * 32)
           for dx in range(-6, 7) for dy in range(-6, 7)}
    monkeypatch.setattr(trial, "enemy_units_px", lambda w, pic, m: set(his))
    lines, stats = bench.bench_one("n1", path)
    assert not [l for l in lines if " reflex " in l]     # (his dots on the minimap: none seen)
    rx, ry = norway.DROP_RALLY
    sent, line = 1.50 - bench.LOG_AHEAD, 2.00 - bench.LOG_AHEAD
    arrive = sent + ((133 - rx) ** 2 + (91 - ry) ** 2) ** 0.5 / norway.DROP_SPEED
    probed = [i * 0.5 for i in range(40) if line <= i * 0.5 < arrive]
    assert stats["drops"] == 1 and stats["probed pictures"] == len(probed)
    looks = [line]                       # (the launch's look: the next is due from its line)
    for t in probed:
        if t - looks[-1] >= norway.DROP_LOOK_EVERY:
            looks.append(t)
    assert stats["drop zone looks"] == len(looks) > 5
    said = [l for l in lines if " eyes " in l and "the drop zone at" in l]
    assert len(said) == 1 and said[0].endswith(
        "the drop zone at 133, 91, looked at as they were sent: 0 of his men, " + NONE_ELSE)
    assert f"# reflexes probed: none fired ({len(probed)} pictures of 1 drops in flight, " \
           f"{len(looks)} of them looks at the drop zone)" in lines
    # nineteen of his men in sight from the tenth picture (5 s) on
    since[0] = 10
    said, counts = drop_probe(path)
    assert eyes(said) == [
        (1.5, "the drop zone at 133, 91, looked at as they were sent: 0 of his men, " + NONE_ELSE),
        (5.0, "the drop zone at 133, 91: 19 of his men, " + NONE_ELSE)]
    assert [t for t, _ in fired(said)] == [6.5]          # (the looks at 3.5, 5 and 6.5 s)
    words = fired(said)[0][1]
    assert words.startswith("the drop zone not safe: the landing's trade is not ours (")
    assert "24 marine against 25 marine" in words and "(a bunker as 2 men)" in words
    assert counts["drop zone looks"] == 4 and \
        counts["probed pictures"] == sum(1 for t in probed if t <= 6.5)
    qx, qy = (float(v) for v in re.search(r"they would wait at (-?\d+), (-?\d+)",
                                           words).groups())
    for c, r in his:
        x, y = live.from_drawn(c, r)
        assert ((x / 32 - qx) ** 2 + (y / 32 - qy) ** 2) ** 0.5 >= norway.DROP_HOLD_OFF - 1.5
    assert (qx - rx) ** 2 + (qy - ry) ** 2 < (133 - rx) ** 2 + (91 - ry) ** 2   # (homeward)
    lines, stats = bench.bench_one("n1", path)
    assert [l.split(" reflex ")[1] for l in lines if " reflex " in l] == \
        ["the drop zone not safe: " + words.split(": ", 1)[1]]
    # the recorded camera elsewhere: the zone is not judged
    view[0] = view_at(143, 91)
    lines, stats = bench.bench_one("n1", path)
    assert not [l for l in lines if " reflex " in l] and not stats["drop zone looks"]
    assert not [l for l in lines if "the drop zone at" in l]


def test_the_look_made_at_launch_after_the_send_is_not_a_look_in_flight(tmp_path, monkeypatch):
    """The code under test sends the Dropships, then looks at the drop
    zone (and may aim them again), then logs the drop (launch). On a
    recording of it the look made at launch is the picture of the drop
    zone after the U, the flight is probed from the line, and the next
    look comes DROP_LOOK_EVERY seconds after the line, as launch leaves
    st.zone_looked: his men there fire the wait on the second look in
    flight, not on launch's look and the one after it."""
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   3.20  key 5\n"
           "   3.40  key u\n"
           "   3.50  click left 142,893\n"
           "   6.00  norway: drop 1: 3 loaded Dropships fly to unload at 133, 91 for "
           "Berlin 1000 (gone east; just behind Russia's front; the drop zone: 19 of his men)\n")
    path = drop_recording(str(tmp_path / "n1"), 40, log)
    # (the camera at the drop zone from the eighth picture, 4 s: after the U)
    drop_eyes(monkeypatch, lambda i: view_at(133, 91) if i >= 8 else view_at(143, 91),
              men=lambda i: MEN[:19], guns=BUNKERS)
    said, counts = drop_probe(path)
    assert eyes(said) == [(5.5, "the drop zone at 133, 91, looked at as they were sent: "
                                "19 of his men, " + NONE_ELSE)]
    # (the line at 5.75 s; the looks in flight at 7.5 and 9 s)
    assert [t for t, _ in fired(said)] == [9.0]
    assert fired(said)[0][1].startswith("the drop zone not safe: the landing's trade is not ours")
    assert counts["drop zone looks"] == 3
    assert counts["probed pictures"] == 7                # (6 to 9 s)


def test_a_look_made_at_launch_between_two_pictures_is_the_next_picture_of_it(tmp_path,
                                                                              monkeypatch):
    """The code under test's look made at launch shows the drop point from
    about half a second after the U's click to its line, a few tenths of a
    second, and the recorder takes a picture about every half second: a
    drop may have no picture of it there. The camera stays on the drop
    point until something moves it, and the next look is not due until
    DROP_LOOK_EVERY seconds after the line: the first picture of the drop
    point after the line stands in for the look made at launch. Russia's
    men it saw are its attack there, and their going turns the Dropships
    home. A picture of it up to the line is still the one taken."""
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   1.60  key 5\n"
           "   1.70  key u\n"
           "   1.80  click left %d,%d\n" % live.mm_point(133, 91)
           + "   2.70  norway: drop 1: 3 loaded Dropships fly to unload at 133, 91 for "
           "Berlin 1000 (gone east; just behind Russia's front; the drop zone: 0 of his men, "
           "0 tanks, 0 Battlecruisers, 0 fighters; 5 of Russia's men and 0 of the UK's seen)\n")
    path = drop_recording(str(tmp_path / "n1"), 40, log)
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    st = norway.State()
    st.drop_at, st.drop_home = (133.0, 91.0), (berlin["x"] / 32, berlin["y"] / 32)
    ahead = norway.ahead_of(st)
    russians = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
    # (the camera elsewhere until the picture at 2.5 s, just after the line
    # at 2.45 s; the recorded bot's own looks on toward the city half a
    # second after its looks in flight, at 4 and 5.5 s)
    there = [5]
    drop_eyes(monkeypatch, lambda i: view_at(143, 91) if i < there[0] else
              view_at(*ahead) if i in (9, 12) else view_at(133, 91),
              allies=lambda i: {"brown": russians} if 4 <= i <= 7 else {})
    said, counts = drop_probe(path)
    launch = ("the drop zone at 133, 91, looked at as they were sent: 0 of his men, 0 tanks, "
              "0 Battlecruisers, 0 fighters; 5 of Russia's men and 0 of the UK's seen")
    assert eyes(said) == [(2.5, launch), (4.0, "the drop zone at 133, 91: 0 of his men, "
                                               + NONE_ELSE)]
    assert fired(said) == [(5.5, "Russia's attack at the drop point gone: 0 of Russia's men "
                                 "seen at the drop point and 0 7 tiles on toward Berlin 1000, "
                                 "on 2 looks running (5 were seen there at this drop)")]
    assert counts["drop zone looks"] == 3                # (the stand-in, 4 and 5.5 s)
    # the camera at the drop point from 2 s: that picture is the look
    there[0] = 4
    said, counts = drop_probe(path)
    assert eyes(said)[0] == (2.0, launch) and counts["drop zone looks"] == 3


def test_the_look_made_at_launch_aims_the_drop_again_by_the_code_s_own_rule(tmp_path,
                                                                              monkeypatch):
    """The owner's rules for the drop zone (norway.judge_drop) on the look
    made at launch: DROP_GROUND or more of his men and tanks under the drop
    point move it DROP_SHIFT tiles back, away from the city; his
    Battlecruisers there, DROP_FLEET or more with our men aboard
    DROP_FLEET_OURS or more to one of his ground units, move it
    under them (one alone does not). The bench says where the code under test
    would have aimed them again, reckons the flight to the new point and
    judges it on the pictures with it in their middle only. Code without
    the rule (or with another judge_drop) aims nothing."""
    path = drop_recording(str(tmp_path / "n1"), 40, DROP_LOG)
    view, men, ships = [lambda i: view_at(133, 91)], [MEN], [[]]
    drop_eyes(monkeypatch, lambda i: view[0](i), men=lambda i: men[0], ships=lambda i: ships[0],
              guns=BUNKERS[:1])
    said, counts = drop_probe(path)
    assert eyes(said) == [
        (1.5, "the drop zone at 133, 91, looked at as they were sent: 20 of his men, "
              + NONE_ELSE),
        (1.5, "the drop zone at 133, 91: aimed again to 139, 91 (too many under it, "
              "6 tiles back)")]
    assert not fired(said) and counts["drop zone looks"] == 1   # (no picture centred on it)
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    cx, cy = berlin["x"] / 32, berlin["y"] / 32
    d = ((133 - cx) ** 2 + (91 - cy) ** 2) ** 0.5
    back = (133 + (133 - cx) / d * norway.DROP_SHIFT, 91 + (91 - cy) / d * norway.DROP_SHIFT)
    rx, ry = norway.DROP_RALLY
    sent, line = 1.50 - bench.LOG_AHEAD, 2.00 - bench.LOG_AHEAD
    arrive = sent + ((back[0] - rx) ** 2 + (back[1] - ry) ** 2) ** 0.5 / norway.DROP_SPEED
    assert counts["probed pictures"] == sum(1 for i in range(40) if line <= i * 0.5 < arrive)
    # the recorded camera on the new point once they were sent: judged there
    view[0] = lambda i: view_at(133, 91) if i < 4 else view_at(*back)
    said, counts = drop_probe(path)
    assert eyes(said)[2:] == [(3.5, "the drop zone at 139, 91: 20 of his men, " + NONE_ELSE)]
    assert counts["drop zone looks"] > 5
    # a Battlecruiser three tiles east of the drop point: under it (the
    # pictures of the old point have the new one near their middle: looks)
    view[0], men[0] = (lambda i: view_at(133, 91)), []
    ships[0] = [(norway.FREE_MIDDLE[0] + 3 * live.TILE_PX, norway.FREE_MIDDLE[1], 1)]
    said, _ = drop_probe(path)
    assert len(eyes(said)) == 1         # (one, with nothing said of ground units: no opening)
    # his fleet with no ground units under it, its middle three tiles east
    # of the drop point: under it (the pictures of the old point have the
    # new one near their middle: looks)
    ships[0] = [(norway.FREE_MIDDLE[0] + (1.5 + k) * live.TILE_PX, norway.FREE_MIDDLE[1], 1)
                for k in range(norway.DROP_FLEET)]
    said, _ = drop_probe(path)
    assert eyes(said)[1:] == [
        (1.5, f"the drop zone at 133, 91: aimed again to 136, 91 (under his "
              f"{norway.DROP_FLEET} Battlecruisers, 24 of our men aboard to 0 of his "
              f"ground units there, {norway.DROP_FLEET_OURS} to one or more)"),
        (3.5, f"the drop zone at 136, 91: 0 of his men, 0 tanks, {norway.DROP_FLEET} "
              f"Battlecruisers, 0 fighters; 0 of Russia's men and 0 of the UK's seen")]
    # code with another judge_drop, or none
    men[0], ships[0] = MEN, []
    monkeypatch.setattr(norway, "judge_drop", lambda watch, picture: ((0, 0), "elsewhere"))
    said, counts = drop_probe(path)
    assert len(eyes(said)) == 1 and counts["drop zone looks"] > 5
    monkeypatch.delattr(norway, "judge_drop")
    said, counts = drop_probe(path)
    assert len(eyes(said)) == 1 and counts["drop zone looks"] > 5


def test_an_aim_into_the_sea_is_taken_ashore_toward_the_city(tmp_path, monkeypatch):
    """Trial 70's drop was aimed at 115, 67, in the sea north of
    Konigsberg. DROP_SHIFT tiles back from a drop point on that coast is
    the sea: the code under test takes the aim ashore toward the city
    (norway.to_land), and the bench does as it does, the flight reckoned to
    the point ashore."""
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    cx, cy = berlin["x"] / 32, berlin["y"] / 32
    x, y = 113, 65
    d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
    sea = (x + (x - cx) / d * norway.DROP_SHIFT, y + (y - cy) / d * norway.DROP_SHIFT)
    (qx, qy), _ = norway.to_land(sea, (cx, cy))
    assert norway.on_land(x, y) and not norway.on_land(*sea) and norway.on_land(qx, qy)
    assert f"{qx:.0f}, {qy:.0f}" != f"{sea[0]:.0f}, {sea[1]:.0f}"
    path = drop_recording(str(tmp_path / "n1"), 40, DROP_LOG.replace("133, 91", f"{x}, {y}"))
    drop_eyes(monkeypatch, lambda i: view_at(x, y), men=lambda i: MEN)
    said, counts = drop_probe(path)
    assert eyes(said)[1:] == [(1.5, f"the drop zone at {x}, {y}: aimed again to {qx:.0f}, "
                                     f"{qy:.0f} (too many under it, {norway.DROP_SHIFT} tiles "
                                     "back)")]
    rx, ry = norway.DROP_RALLY
    sent, line = 1.50 - bench.LOG_AHEAD, 2.00 - bench.LOG_AHEAD
    arrive = sent + ((qx - rx) ** 2 + (qy - ry) ** 2) ** 0.5 / norway.DROP_SPEED
    assert counts["probed pictures"] == sum(1 for i in range(40) if line <= i * 0.5 < arrive)


def test_a_drop_the_bot_aimed_again_was_looked_at_where_it_was_sent_first(tmp_path,
                                                                          monkeypatch):
    """The code under test sends the Dropships, looks at the drop zone and,
    if its rule says so, aims them again (a U and a click more); its line
    then gives the new point and says "aimed again". The look made at
    launch was at the point before: the line's point DROP_SHIFT tiles back
    toward the city, as the line says, where the first U's click agrees;
    else the tiles of that click (an aim under a Battlecruiser). Russia's
    men that look saw are its attack at the drop point as the code counts
    them (norway.first_seen_there): after an aim six tiles back they are,
    the look on toward the city coming back over the old point, and their
    going turns the Dropships home; after an aim off to one side under a
    Battlecruiser they are not, though the new point is near that
    picture's middle."""
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    russians = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
    ship = [(norway.FREE_MIDDLE[0] + 2 * live.TILE_PX, norway.FREE_MIDDLE[1], 1)]
    for x, y, why, men, ships, his, sent in (
            (139, 91, "too many under it, 6 tiles back", MEN, [], "20 of his men, 0 tanks, 0",
             True),
            (135, 91, "under a Battlecruiser", [], ship, "0 of his men, 0 tanks, 1", True),
            # (no U found before the line: the line's tiles back alone)
            (139, 91, "too many under it, 6 tiles back", MEN, [], "20 of his men, 0 tanks, 0",
             False)):
        log = ("   0.00  playing Norway\n"
               "   1.00  norway: 3 Dropships out, on key 5\n"
               "   1.20  key 5\n"
               + ("   1.40  key u\n"
                  "   1.50  click left %d,%d\n" % live.mm_point(133, 91)
                  + "   2.10  key u\n"
                  "   2.20  click left %d,%d\n" % live.mm_point(x, y) if sent else "")
               + f"   2.50  norway: drop 1: 3 loaded Dropships fly to unload at {x}, {y} for "
               f"Berlin 1000 (gone east; just behind Russia's front; the drop zone: {his} "
               f"Battlecruisers, 0 fighters; 5 of Russia's men and 0 of the UK's seen: {why}; "
               "aimed again)\n")
        st = norway.State()
        st.drop_at, st.drop_home = (float(x), float(y)), (berlin["x"] / 32, berlin["y"] / 32)
        ahead = norway.ahead_of(st)

        def view(i, x=x, y=y, ahead=ahead):
            # (at the point before from the U to the first look in flight, at
            # 4 s; the recorded bot's own looks on toward the city half a
            # second after each look in flight)
            if i <= 7:
                return view_at(133, 91)
            return view_at(*ahead) if i in (9, 12, 15) else view_at(x, y)
        path = drop_recording(str(tmp_path / f"n{x}{sent}"), 40, log)
        drop_eyes(monkeypatch, view, men=lambda i, m=men: m if i <= 7 else [],
                  ships=lambda i, s=ships: s if i <= 7 else [],
                  allies=lambda i: {"brown": russians} if i <= 7 else {})
        said, counts = drop_probe(path)
        assert eyes(said) == [
            (2.0, f"the drop zone at 133, 91, looked at as they were sent: {his} "
                  "Battlecruisers, 0 fighters; 5 of Russia's men and 0 of the UK's seen"),
            (2.0, f"the drop zone at 133, 91: aimed again to {x}, {y}, as the bot's line says"),
            (4.0, f"the drop zone at {x}, {y}: 0 of his men, " + NONE_ELSE)], why
        # (the line at 2.25 s; the looks in flight at 4 and 5.5 s)
        assert fired(said) == ([(5.5, "Russia's attack at the drop point gone: 0 of Russia's "
                                      "men seen at the drop point and 0 7 tiles on toward Berlin "
                                      "1000, on 2 looks running (5 were seen there at this "
                                      "drop)")] if men else []), why


def test_the_look_on_toward_the_city_is_the_recorded_bot_s_own_look_there(tmp_path, monkeypatch):
    """Russia's attack at the drop point gone (step 7b.3): Russia's men
    seen there at launch, then fewer than DROP_RUSSIA_LEFT at the drop
    point and DROP_AHEAD tiles on toward the city, on looks running: the
    Dropships would turn home. The look on toward the city is a picture of
    its own (one with the drop point in its middle cannot show a place
    DROP_AHEAD tiles on), so the bench takes the recorded bot's own look
    there, in the next ZONE_LOOK_WITHIN seconds; where the recording holds
    none, an eyes line says so, the header counts them, and the sign is
    not judged."""
    path = drop_recording(str(tmp_path / "n1"), 40, DROP_LOG)
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    st = norway.State()
    st.drop_at, st.drop_home = (133.0, 91.0), (berlin["x"] / 32, berlin["y"] / 32)
    ahead = norway.ahead_of(st)
    looked_on = {8, 11}          # (0.5 s after its looks at the drop point at 3.5 and 5 s)
    russians = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
    drop_eyes(monkeypatch, lambda i: view_at(*ahead) if i in looked_on else view_at(133, 91),
              allies=lambda i: {"brown": russians} if i <= 3 else {})
    said, counts = drop_probe(path)
    assert eyes(said) == [
        (1.5, "the drop zone at 133, 91, looked at as they were sent: 0 of his men, 0 tanks, "
              "0 Battlecruisers, 0 fighters; 5 of Russia's men and 0 of the UK's seen"),
        (3.5, "the drop zone at 133, 91: 0 of his men, " + NONE_ELSE)]
    assert fired(said) == [(5.0, "Russia's attack at the drop point gone: 0 of Russia's men "
                                 "seen at the drop point and 0 7 tiles on toward Berlin 1000, "
                                 "on 2 looks running (5 were seen there at this drop)")]
    assert not counts["looks not in the recording"]
    # the recording without the bot's looks on toward the city
    looked_on.clear()
    said, counts = drop_probe(path)
    assert not fired(said)
    assert eyes(said)[2:] == [(3.5, "the drop zone at 133, 91: Russia's men gone from it; the "
                                    "look on toward Berlin 1000 (at 126, 91) is not in the "
                                    "recording: the sign is not judged")]
    missed = counts["drop zone looks"] - 1               # (each look in flight asked for it)
    assert counts["looks not in the recording"] == missed > 5
    lines, _ = bench.bench_one("n1", path)
    assert any(l.startswith("# reflexes probed: none fired (") and
               l.endswith(f"; {missed} looks elsewhere not in the recording)") for l in lines)


def test_the_look_beside_the_drop_point_comes_after_the_look_on_toward_the_city(tmp_path,
                                                                                monkeypatch):
    """Before the Dropships turn home because Russia's attack has gone, the
    code under test looks where the minimap shows Russia's men in the drop
    zone beyond both pictures (here north of them): after its look on
    toward the city, and each look takes time, so the code's clock goes on
    to the recorded picture taken for it. The recorded bot's own look
    there counts Russia's men round the drop point, and the Dropships go
    on; where the recording holds none, an eyes line says so, as of the
    look on toward the city, and none are taken to be there."""
    path = drop_recording(str(tmp_path / "n1"), 40, DROP_LOG)
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    st = norway.State()
    st.drop_at, st.drop_home = (133.0, 91.0), (berlin["x"] / 32, berlin["y"] / 32)
    ahead = norway.ahead_of(st)
    # (four of Russia's minimap pixels 6.5 to 7.5 tiles north of the drop
    # point: in the drop zone, beyond both pictures)
    north = {(c, r) for c in (149, 150) for r in (94, 95)}
    tiles = [(x / 32, y / 32) for x, y in (live.from_drawn(c, r) for c, r in north)]
    beside = (sum(x for x, _ in tiles) / 4, sum(y for _, y in tiles) / 4)
    assert all((x - 133) ** 2 + (y - 91) ** 2 <= norway.DROP_ZONE_REACH ** 2 and y < 85
               for x, y in tiles)
    monkeypatch.setattr(live.Watch, "russia", lambda self, pic: set(north))
    russians = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
    looked_beside = set()
    # (the recorded bot's looks on toward the city half a second after its
    # looks at the drop point at 3.5 and 5 s)
    drop_eyes(monkeypatch, lambda i: view_at(*ahead) if i in (8, 11) else
              view_at(*beside) if i in looked_beside else view_at(133, 91),
              allies=lambda i: {"brown": russians} if i <= 3 or i in looked_beside else {})
    said, counts = drop_probe(path)
    assert eyes(said)[2:] == [(5.5, "the drop zone at 133, 91: Russia's men gone from it; the "
                                    "look beside it, where the minimap shows them (at 133, 84) "
                                    "is not in the recording: none are taken to be there")]
    assert fired(said) == [(5.0, "Russia's attack at the drop point gone: 0 of Russia's men "
                                 "seen at the drop point and 0 7 tiles on toward Berlin 1000, "
                                 "on 2 looks running (5 were seen there at this drop)")]
    # the recorded bot's look beside it, half a second after its look on
    # toward the city: Russia's men there, and the Dropships go on
    looked_beside.add(12)
    said, counts = drop_probe(path)
    assert not fired(said) and not [w for _, w in eyes(said) if "look beside" in w]


def test_a_drop_made_again_is_probed_for_the_word_it_was_made_again_for(tmp_path,
                                                                        monkeypatch):
    """A drop made again (the Dropships came home still loaded) is made
    for the word before it, as launch keeps it (st.last_go); its own line
    says "again". The sign that our allies' attack at the drop point has
    gone is probed for that word: Russia's men for Russia's word, our
    allies' units (the UK's too) for Oslo's. (Each drop here is on its
    city: no look on toward it.)"""
    def log(city, x, y, word):
        return ("   0.00  playing Norway\n"
                "   1.00  norway: 3 Dropships out, on key 5\n"
                "   1.40  key u\n"
                "   1.50  click left 120,900\n"
                f"   2.00  norway: drop 1: 3 loaded Dropships fly to unload at {x}, {y} for "
                f"{city} ({word}; on the city)\n"
                "  30.40  key u\n"
                "  30.50  click left 120,900\n"
                f"  31.00  norway: drop 2: 3 loaded Dropships fly to unload at {x}, {y} for "
                f"{city} (again; on the city)\n")
    allies = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
    for city, x, y, word, colour, sign, whose in (
            ("Berlin 1000", 100, 89, "gone east", "brown",
             "Russia's attack at the drop point gone", "Russia's men"),
            ("Oslo 1000", 90, 54, "oslo", "teal", "our allies at Oslo gone",
             "our allies' units")):
        path = drop_recording(str(tmp_path / city.split()[0]), 100, log(city, x, y, word))
        # (the camera at the drop zone from 29 s, before the second drop
        # is sent; our allies there until its launch's look, at 30.5 s)
        drop_eyes(monkeypatch,
                  lambda i, x=x, y=y: view_at(x, y) if i >= 58 else view_at(x + 10, y),
                  allies=lambda i, c=colour: {c: allies} if i <= 61 else {})
        said, _ = drop_probe(path)
        # (the line at 30.75 s; the looks in flight at 32.5 and 34 s)
        assert fired(said) == [(34.0, f"{sign}: 0 of {whose} seen at the drop point, on 2 "
                                      f"looks running (5 were seen there at this drop)")], city


def test_our_allies_seen_at_oslo_on_a_look_in_flight_count_for_the_drop(tmp_path,
                                                                        monkeypatch):
    """A drop at Oslo is made for our allies' fight there (step 7b.4:
    "make sure teal or brown participate"): the UK's units count as well as
    Russia's on every look at the drop zone, not only on the look made at
    launch. Five of the UK's men first seen on the first look in flight,
    and none on the next two: our allies at Oslo are gone, and the
    Dropships would turn home with the men aboard."""
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   1.40  key u\n"
           "   1.50  click left %d,%d\n" % live.mm_point(89.5, 54)
           + "   2.00  norway: drop 1: 3 loaded Dropships fly to unload at 90, 54 for Oslo 1000 "
           "(oslo; on the city; the drop zone: 0 of his men, ...)\n")
    path = drop_recording(str(tmp_path / "n1"), 40, log)
    uk = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
    drop_eyes(monkeypatch, lambda i: view_at(90, 54), allies=lambda i: {"teal": uk} if i == 7
              else {})
    said, counts = drop_probe(path)

    def seen(k):
        return ("0 of his men, 0 tanks, 0 Battlecruisers, 0 fighters; 0 of Russia's men and "
                f"{k} of the UK's seen")
    assert eyes(said) == [(1.5, "the drop zone at 90, 54, looked at as they were sent: " + seen(0)),
                          (3.5, "the drop zone at 90, 54: " + seen(5)),
                          (5.0, "the drop zone at 90, 54: " + seen(0))]
    assert fired(said) == [(6.5, "our allies at Oslo gone: 0 of our allies' units seen at the "
                                 "drop point, on 2 looks running (5 were seen there at this "
                                 "drop)")]


MEN30 = [(norway.FREE_MIDDLE[0] + dx * 40, norway.FREE_MIDDLE[1] + dy * 40, 1)
         for dx in range(-3, 3) for dy in range(-2, 3)]     # (thirty of his men round the middle)


def test_a_drop_on_the_city_is_judged_at_the_city_s_own_place(tmp_path, monkeypatch):
    """A drop on the city (Oslo's, or one with no Russian troops seen near)
    goes to the city's own place, where nothing is away from the city. The
    line gives the place rounded (Berlin's 100.5, 89 as "100, 89", Oslo's
    89.5, 54 as "90, 54"), and from that point the rule for the drop zone
    (norway.judge_drop) would move the drop DROP_SHIFT tiles whichever way
    the rounding went. At the city's own place the rule moves a drop back
    the way the Dropships came, toward where they set off from, and the
    bench gives it that point as launch does, where the recording says it
    (the U is found: here the rally point, the drop key was pressed):
    thirty of his men at the city aim the drop again DROP_SHIFT tiles
    toward the rally point. Where no U is found the rule is not told, the
    drop is not moved, and the Dropships would wait for another opening.
    A rule that takes no set-off point (older code) is given none."""
    rx, ry = norway.DROP_RALLY
    for city, x, y, why, where in (
            ("Berlin 1000", 100, 89, "order", "no Russian troops seen near: on the city"),
            ("Oslo 1000", 90, 54, "oslo", "on the city")):
        c = trial.place(trial.load_map(), city)
        hx, hy = c["x"] / 32, c["y"] / 32
        assert (x, y) != (hx, hy)
        sent = ("   1.40  key u\n"
                "   1.50  click left %d,%d\n" % live.mm_point(hx, hy))
        log = ("   0.00  playing Norway\n"
               "   1.00  norway: 3 Dropships out, on key 5\n"
               "%s"
               + f"   2.00  norway: drop 1: 3 loaded Dropships fly to unload at {x}, {y} for "
               f"{city} ({why}; {where}; the drop zone: 30 of his men, ...)\n")
        looked = (1.5, f"the drop zone at {x}, {y}, looked at as they were sent: "
                       "30 of his men, " + NONE_ELSE)
        path = drop_recording(str(tmp_path / city.split()[0]), 40, log % sent)
        drop_eyes(monkeypatch, lambda i, x=x, y=y: view_at(x, y), men=lambda i: MEN30)
        said, counts = drop_probe(path)
        d = ((rx - hx) ** 2 + (ry - hy) ** 2) ** 0.5
        qx, qy = hx + (rx - hx) / d * norway.DROP_SHIFT, hy + (ry - hy) / d * norway.DROP_SHIFT
        assert eyes(said) == [looked, (1.5, (
            f"the drop zone at {x}, {y}: aimed again to {qx:.0f}, {qy:.0f} (too many under "
            f"it, {norway.DROP_SHIFT} tiles back toward where they set off from (the drop "
            "point is the city's own place))"))], city
        assert not fired(said) and counts["drop zone looks"] == 1   # (none centred on it)
        # no U before the line: where they set off from is not known
        path = drop_recording(str(tmp_path / (city.split()[0] + "-no-u")), 40, log % "")
        said, counts = drop_probe(path)
        assert eyes(said) == [looked], city
        # (the looks in flight at 3.5 and 5 s)
        assert [(t, w.split(":")[0]) for t, w in fired(said)] == \
            [(5.0, "the drop zone not safe")], city
        assert "24 marine against 30 marine" in fired(said)[0][1]
    # code whose rule takes no set-off point: given none, and not moved
    rule = norway.judge_drop
    monkeypatch.setattr(norway, "judge_drop", lambda io, mapdata, st, point, city:
                        rule(io, mapdata, st, point, city))
    said, _ = drop_probe(drop_recording(str(tmp_path / "older"), 40, log % sent))
    assert eyes(said) == [looked]


def test_a_drop_on_the_city_aimed_again_was_looked_at_at_the_city_s_place(tmp_path,
                                                                           monkeypatch):
    """A Battlecruiser seen at the city moves a drop on the city under it,
    and the line gives the new point: the look made at launch was at the
    city's own place, though the camera, which moves two tiles at a step,
    had its middle a tile off it."""
    c = trial.place(trial.load_map(), "Berlin 1000")
    home = (c["x"] / 32, c["y"] / 32)
    assert home == (100.5, 89.0)
    ship = [(norway.FREE_MIDDLE[0] + live.TILE_PX, norway.FREE_MIDDLE[1], 1)]
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   1.20  key 5\n"
           "   1.40  key u\n"
           "   1.50  click left %d,%d\n" % live.mm_point(*home)
           + "   2.10  key u\n"
           "   2.20  click left %d,%d\n" % live.mm_point(102.5, 89)
           + "   2.50  norway: drop 1: 3 loaded Dropships fly to unload at 102, 89 for "
           "Berlin 1000 (order; no Russian troops seen near: on the city; the drop zone: 0 of "
           "his men, 0 tanks, 1 Battlecruisers, 0 fighters; 0 of Russia's men and 0 of the "
           "UK's seen: under a Battlecruiser; aimed again)\n")
    path = drop_recording(str(tmp_path / "n1"), 40, log)
    drop_eyes(monkeypatch, lambda i: view_at(101.5, 89) if i <= 7 else view_at(102, 89),
              ships=lambda i: ship if i <= 7 else [])
    said, counts = drop_probe(path)
    assert eyes(said) == [
        (2.0, "the drop zone at 100, 89, looked at as they were sent: 0 of his men, 0 tanks, "
              "1 Battlecruisers, 0 fighters; 0 of Russia's men and 0 of the UK's seen"),
        (2.0, "the drop zone at 100, 89: aimed again to 102, 89, as the bot's line says"),
        (4.0, "the drop zone at 102, 89: 0 of his men, " + NONE_ELSE)]


def test_a_drop_is_reckoned_from_its_recorded_unload():
    """When a drop was sent, and from where, is read off the inputs before
    its line: the U and its click; from the full ones' place when a box
    was drawn just before the U, else from the rally point; the line's
    own time and the full ones' place if no U is found."""
    full, rally = (171.5, 26.5), (155.5, 33.5)
    boxed = [(10.0, "drag 600,100 to 1300,700"), (10.3, "key u"), (10.4, "click left 142,893"),
             (16.0, "key u"), (16.1, "click left 150,890")]          # (and aimed again)
    assert bench.drop_sent(boxed, 17.0, full, rally) == (10.4, full)
    keyed = [(3.0, "key 5"), (3.2, "key u"), (3.3, "click left 142,893")]
    assert bench.drop_sent(keyed, 4.0, full, rally) == (3.3, rally)
    assert bench.drop_sent(keyed, 30.0, full, rally) == (30.0, full)    # (too long before)
    assert bench.drop_sent([], 4.0, full, rally) == (4.0, full)


def late(said):
    """The signs the bench says the code would refuse to act on."""
    return [(t, w) for t, w, *kind in said if kind == ["reflex"]]


RUSSIANS = [(norway.FREE_MIDDLE[0] + 30 * k, norway.FREE_MIDDLE[1]) for k in range(5)]
GONE = ("Russia's attack at the drop point gone: 0 of Russia's men seen at the drop point "
        "and 0 7 tiles on toward Berlin 1000, on 2 looks running (5 were seen there at this "
        "drop)")


def sent_at(log, click):
    """A drop's log with its send moved: the U's click at `click` seconds
    of the log (the line stays where it is, so the looks in flight do)."""
    for old, new in (("   1.00  norway: 3 Dropships out", "%7.2f  norway: 3 Dropships out"
                      % (click - 0.6)),
                     ("   1.20  key 5", "%7.2f  key 5" % (click - 0.3)),
                     ("   1.40  key u", "%7.2f  key u" % (click - 0.1)),
                     ("   1.50  click left", "%7.2f  click left" % click)):
        assert old in log
        log = log.replace(old, new)
    return log


def over_the_drop_point(click, point=(133.0, 91.0)):
    """When a drop sent with a click at `click` (the log's seconds) from
    the rally point is over its drop point, in the recorder's seconds."""
    rx, ry = norway.DROP_RALLY
    return click - bench.LOG_AHEAD + ((point[0] - rx) ** 2 + (point[1] - ry) ** 2) ** 0.5 \
        / norway.DROP_SPEED


def ahead_of_the_drop(point=(133.0, 91.0)):
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    st = norway.State()
    st.drop_at, st.drop_home = point, (berlin["x"] / 32, berlin["y"] / 32)
    return norway.ahead_of(st)


# (the last look of DROP_LOG's flight is at 15.5 s. The code's order to
# turn home or to wait comes a look elsewhere and a selection after it,
# on the code's own clock)
ORDER_AT = 15.5 + bench.LOOK_COST + bench.SELECT_COST
EARLY, LATE = 1.50, 0.90                 # the U's click: over the drop point at about
                                         # 16.7 s, after that order; at 16.1 s, before it


def test_a_look_and_a_selection_cost_the_code_what_they_cost_it_not_the_recording_s_time():
    """The review: a refusal as too late rested on the recording's clock.
    A look elsewhere set the code's clock to the recorded picture that
    shows the place, 0 to ZONE_LOOK_WITHIN seconds on, and the selection
    cost nothing. Each look elsewhere now costs LOOK_COST and a selection
    SELECT_COST on the code's own clock (proposals: 0.4 and 0.25 s), and
    the tests below stand on both sides of them: the Dropships over the
    drop point after the code's order though the recorded look came
    later still (it fires), and before it though the recorded look came
    in time (it is refused)."""
    assert (bench.LOOK_COST, bench.SELECT_COST) == (0.4, 0.25)
    assert 0.3 <= bench.LOOK_COST <= 0.5 < bench.ZONE_LOOK_WITHIN
    # (the selection: no quicker than the first look at the panel, no
    # slower than giving up on it and the pictures either side)
    assert norway.SETTLE_FIRST < bench.SELECT_COST <= norway.SETTLE_MOST
    assert 16.0 < over_the_drop_point(LATE) < ORDER_AT < over_the_drop_point(EARLY) < 17.0
    io = bench.ReplayIO()
    assert (io.t, io.seen) == (0.0, 0.0)


def test_a_sign_to_turn_home_read_too_late_is_refused_not_fired(tmp_path, monkeypatch):
    """The code under test gives no order to turn home once the Dropships
    should be over the drop point (norway.turn_home, landing_ok=False): it
    checks after its looks elsewhere and the selection, since an order
    there cuts the unload short. The bench counted the sign as a fire all
    the same. Russia's men gone from the drop point on the last two looks
    of the flight (14 and 15.5 s). The code's order would come a look
    elsewhere and a selection later, at 16.15 s on its own clock. With
    the Dropships over the drop point at about 16.1 s it would refuse,
    though the recorded bot's own look on toward the city, which says
    what is seen there, was at 16 s: the bench says so in the code's own
    words, counts no fire, says it in the header, and the flight's probe
    ends (the drop lands). With them over it at about 16.7 s the sign
    fires, though the recorded look on toward the city came only at 17 s:
    when the recorded bot looked does not say when the code would."""
    path = drop_recording(str(tmp_path / "n1"), 40, sent_at(DROP_LOG, LATE))
    ahead = ahead_of_the_drop()
    looked_on = {29, 32}                 # (14.5 s; 16 s, before the arrival)
    drop_eyes(monkeypatch, lambda i: view_at(*ahead) if i in looked_on else view_at(133, 91),
              allies=lambda i: {"brown": RUSSIANS} if i <= 27 else {})
    said, counts = drop_probe(path)
    assert not fired(said)
    assert late(said) == [(15.5, GONE + "; refused: too late to turn home, they should be "
                                        "over the drop point: the drop lands")]
    assert counts["signs too late"] == 1 and not [k for k in counts if k.startswith("reflex ")]
    assert counts["probed pictures"] == sum(1 for i in range(40) if 1.75 <= i * 0.5 <= 15.5)
    lines, _ = bench.bench_one("n1", path)
    assert [l for l in lines if l.startswith("# reflexes probed: none fired (") and
            l.endswith("; 1 signs the code would refuse as too late)")]
    assert [l.split(" reflex ")[1] for l in lines if " reflex " in l] == [late(said)[0][1]]
    # over the drop point after the code's order, the recorded look on
    # toward the city later still: they turn home
    path = drop_recording(str(tmp_path / "n2"), 40, sent_at(DROP_LOG, EARLY))
    looked_on.remove(32)
    looked_on.add(34)                    # (17 s)
    said, counts = drop_probe(path)
    assert fired(said) == [(15.5, GONE)] and not late(said)
    assert counts["reflex Russia's attack at the drop point gone"] == 1
    assert not counts["signs too late"]
    lines, _ = bench.bench_one("n2", path)
    assert not [l for l in lines if "too late" in l]


def test_a_wait_ordered_too_late_is_refused_not_fired(tmp_path, monkeypatch):
    """The code under test gives no order to wait short of the drop point
    once the Dropships should be over it (wait_short in
    norway.drop_reflexes). His men come to the drop point at the end of
    the flight, Russia's men there move on toward the city: on the look at
    15.5 s the landing's trade is not ours for the second time running.
    The look on toward the city came before it in the same turn (Russia's
    men are there: no turning home) and the selection comes after: with
    the Dropships over the drop point at about 16.1 s the wait would be
    refused, and the bench says so and counts no fire; at about 16.7 s it
    fires, and says where they would wait."""
    path = drop_recording(str(tmp_path / "n1"), 40, sent_at(DROP_LOG, LATE))
    ahead = ahead_of_the_drop()
    looked_on = {29, 32}
    drop_eyes(monkeypatch, lambda i: view_at(*ahead) if i in looked_on else view_at(133, 91),
              men=lambda i: MEN[:19] if i >= 28 and i not in looked_on else [],
              allies=lambda i: {"brown": RUSSIANS} if i <= 27 or i in looked_on else {},
              guns=BUNKERS)
    said, counts = drop_probe(path)
    assert not fired(said) and len(late(said)) == 1
    t, words = late(said)[0]
    assert t == 15.5 and words.startswith(
        "the drop zone not safe: the landing's trade is not ours (")
    assert "24 marine against 25 marine" in words and "they would wait" not in words
    assert words.endswith("; refused: too late to wait, they should be over the drop point: "
                          "the drop lands")
    assert counts["signs too late"] == 1 and not [k for k in counts if k.startswith("reflex ")]
    path = drop_recording(str(tmp_path / "n2"), 40, sent_at(DROP_LOG, EARLY))
    looked_on.remove(32)
    looked_on.add(34)
    said, counts = drop_probe(path)
    assert not late(said) and [t for t, _ in fired(said)] == [15.5]
    assert fired(said)[0][1].startswith(words.split("; refused")[0] + "; they would wait at ")
    assert counts["reflex the drop zone not safe"] == 1


def test_our_allies_gone_from_oslo_seen_too_late_is_refused_not_fired(tmp_path, monkeypatch):
    """A drop at Oslo is on the city: no look on toward it, but before the
    Dropships turn home the code looks beside the drop point, where the
    minimap shows our allies beyond the picture. That look takes time
    too, and the selection after it: from the look at 17 s that sees none
    of our allies the order would come at 17.65 s on the code's clock.
    Over the drop point at about 17.6 s the order to turn home would be
    refused, though the recorded bot's own look beside it was at 17.5 s;
    over it at about 18.5 s it would be given, though that look came only
    at 19 s."""
    hx, hy = 89.5, 54.0
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   1.20  key 5\n"
           "   1.40  key u\n"
           "   1.50  click left %d,%d\n" % live.mm_point(hx, hy)
           + "   2.00  norway: drop 1: 3 loaded Dropships fly to unload at 90, 54 for Oslo 1000 "
           "(oslo; on the city; the drop zone: 0 of his men, ...)\n")
    order = 17.0 + bench.LOOK_COST + bench.SELECT_COST
    assert 17.5 < over_the_drop_point(0.55, (hx, hy)) < order < \
        over_the_drop_point(1.50, (hx, hy)) < 19.0
    path = drop_recording(str(tmp_path / "n1"), 40, sent_at(log, 0.55))
    # (four of Russia's minimap pixels about seven tiles north of Oslo: in
    # the drop zone, beyond the picture)
    c0, r0 = (int(v) for v in live.to_drawn(hx * 32, (hy - 7.5) * 32))
    north = {(c, r) for c in (c0, c0 + 1) for r in (r0, r0 + 1)}
    tiles = [(x / 32, y / 32) for x, y in (live.from_drawn(c, r) for c, r in north)]
    beside = (sum(x for x, _ in tiles) / 4, sum(y for _, y in tiles) / 4)
    assert all((x - hx) ** 2 + (y - hy) ** 2 <= norway.DROP_ZONE_REACH ** 2 and y < hy - 6
               for x, y in tiles)
    monkeypatch.setattr(live.Watch, "russia", lambda self, pic: set(north))
    monkeypatch.setattr(live.Watch, "others", lambda self, pic, slots, *a, **k: set())
    looked_beside = {35}                 # (17.5 s)
    drop_eyes(monkeypatch, lambda i: view_at(*beside) if i in looked_beside else
              view_at(hx, hy), allies=lambda i: {"teal": RUSSIANS} if i <= 30 else {})
    gone = ("our allies at Oslo gone: 0 of our allies' units seen at the drop point, on 2 "
            "looks running (5 were seen there at this drop)")
    said, counts = drop_probe(path)
    # (the looks in flight at 15.5 and 17 s see none of them)
    assert not fired(said)
    assert late(said) == [(17.0, gone + "; refused: too late to turn home, they should be "
                                        "over the drop point: the drop lands")]
    assert counts["signs too late"] == 1
    path = drop_recording(str(tmp_path / "n2"), 40, log)
    looked_beside.clear()
    looked_beside.add(38)                # (19 s)
    said, counts = drop_probe(path)
    assert fired(said) == [(17.0, gone)] and not late(said)


def test_a_sign_refused_as_too_late_does_not_stop_the_next_sign_of_the_same_picture(
        tmp_path, monkeypatch):
    """A sign the code refuses to act on is no fire: the code goes on to
    its next reflex in the same turn (reflex_rules), and so does the
    bench. Russia's men gone from the drop point and his men come to it,
    both on the last two looks of the flight: turning home is refused as
    too late, then the wait short of the drop point is refused too, both
    at the same picture, and neither is a fire."""
    path = drop_recording(str(tmp_path / "n1"), 40, sent_at(DROP_LOG, LATE))
    ahead = ahead_of_the_drop()
    looked_on = {29, 32}
    drop_eyes(monkeypatch, lambda i: view_at(*ahead) if i in looked_on else view_at(133, 91),
              men=lambda i: MEN[:19] if i >= 28 and i not in looked_on else [],
              allies=lambda i: {"brown": RUSSIANS} if i <= 27 else {}, guns=BUNKERS)
    said, counts = drop_probe(path)
    assert not fired(said) and [t for t, _ in late(said)] == [15.5, 15.5]
    (_, home), (_, wait) = late(said)
    assert home == GONE + ("; refused: too late to turn home, they should be over the drop "
                           "point: the drop lands")
    assert wait.startswith("the drop zone not safe: the landing's trade is not ours (") and \
        wait.endswith("; refused: too late to wait, they should be over the drop point: the "
                      "drop lands")
    assert counts["signs too late"] == 2 and not [k for k in counts if k.startswith("reflex ")]


def test_the_count_of_the_dropships_costs_a_selection_and_saves_the_order_s(tmp_path,
                                                                              monkeypatch):
    """The code counts its Dropships in flight every DROP_COUNT_EVERY
    seconds by selecting them (norway.dropships_on_key), before its other
    signs in the same turn: that selection costs SELECT_COST on the code's
    clock too. If the panel then shows the Dropships they are still
    selected for an order within the second (norway.flight_selected), and
    the order costs no second selection. Russia's men gone on the looks
    at 12.5 and 14 s, the count made at 14 s too, the Dropships over the
    drop point at about 14.76 s: with a count that shows the Dropships the
    order comes at 14.65 s and is given; where the recorded panel shows
    something else (the recorded bot's own selection) the code would
    select them again, the order comes at 14.9 s and is refused."""
    point, click = (133.0, 87.0), 0.50
    turn = 14.0 + bench.SELECT_COST + bench.LOOK_COST
    assert turn + 0.05 < over_the_drop_point(click, point) < turn + bench.SELECT_COST - 0.05
    log = sent_at(DROP_LOG.replace("133, 91", "133, 87")
                  .replace("click left 142,893", "click left %d,%d" % live.mm_point(*point)),
                  click)
    path = drop_recording(str(tmp_path / "n1"), 40, log)
    ahead = ahead_of_the_drop(point)
    looked_on = {26, 29}                 # (13 and 14.5 s)
    drop_eyes(monkeypatch, lambda i: view_at(*ahead) if i in looked_on else view_at(*point),
              allies=lambda i: {"brown": RUSSIANS} if i <= 24 else {})
    gone = GONE.replace("133, 91", "133, 87")
    shown = norway.dropships_shown
    said, counts = drop_probe(path)
    assert not fired(said) and late(said) == [
        (14.0, gone + "; refused: too late to turn home, they should be over the drop point: "
                      "the drop lands")]
    assert norway.dropships_on_key.__module__ == "bot.norway"       # (put back)
    # the panel shows the three Dropships at every count
    monkeypatch.setattr(norway, "dropships_shown", lambda pic: 3 if pic is not None else None)
    said, counts = drop_probe(path)
    assert fired(said) == [(14.0, gone)] and not late(said)
    monkeypatch.setattr(norway, "dropships_shown", shown)


def test_a_line_s_point_is_the_city_s_own_place_by_its_words_or_by_the_code_s_test(
        tmp_path, monkeypatch):
    """The bench took a line's point for the city's own place within half
    a tile each way, a square that reaches 0.71 tiles; the code's own
    test is a circle of CITY_OWN (0.5) tiles. The square is right only
    for what the line's words say is the city's place, rounded to the
    tile in the log: a drop "on the city" that was not aimed again
    (Romania's 153.5, 123.5 is logged "154, 124", 0.71 tiles off).
    Without those words a point is the city's own place only by the
    code's test. In a recorded flight: a drop "just behind Russia's
    front" logged at 154, 124 is judged where the line says, and a crowd
    there moves it away from the city, as the rule moves any ordinary
    point; the same line "on the city" is judged at Romania's place, and
    moves back the way the Dropships came."""
    m = trial.load_map()
    c = trial.place(m, "Romania 300")
    home = (c["x"] / 32, c["y"] / 32)
    assert home == (153.5, 123.5) and f"{home[0]:.0f}, {home[1]:.0f}" == "154, 124"
    assert norway.CITY_OWN == 0.5
    logged = (154, 124)
    assert bench.city_s_own(logged, home, True, norway.CITY_OWN)
    assert not bench.city_s_own(logged, home, False, norway.CITY_OWN)
    assert not bench.city_s_own((154, 125), home, True, norway.CITY_OWN)   # (not the rounding)
    # (within the circle the code's test says so, whatever the words)
    assert bench.city_s_own((100, 89), (100.5, 89.0), False, norway.CITY_OWN)
    assert bench.city_s_own((100, 89), (100.5, 89.0), True, norway.CITY_OWN)
    assert not bench.city_s_own((100, 89), (100.5, 89.0), False, 0.25)
    # in a recorded flight
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   1.40  key u\n"
           "   1.50  click left %d,%d\n" % live.mm_point(*home)
           + "   2.00  norway: drop 1: 3 loaded Dropships fly to unload at 154, 124 for "
           "Romania 300 (order; %s; the drop zone: 30 of his men, ...)\n")
    drop_eyes(monkeypatch, lambda i: view_at(*logged), men=lambda i: MEN30)
    monkeypatch.setattr(norway, "to_land", lambda point, toward: (point, 0))   # (all land)
    moved = {}
    for name, where in (("front", "just behind Russia's front, 600 of its pixels near"),
                        ("city", "no Russian troops seen near: on the city")):
        said, _ = drop_probe(drop_recording(str(tmp_path / name), 40, log % where))
        moved[name] = [w for _, w in eyes(said) if "aimed again" in w]
        assert len(moved[name]) == 1, name
    d = (0.5 ** 2 + 0.5 ** 2) ** 0.5
    ax, ay = (154 + 0.5 / d * norway.DROP_SHIFT, 124 + 0.5 / d * norway.DROP_SHIFT)
    assert moved["front"] == [f"the drop zone at 154, 124: aimed again to {ax:.0f}, {ay:.0f} "
                              f"(too many under it, {norway.DROP_SHIFT} tiles back)"]
    assert "tiles back toward where they set off from (the drop point is the city's own " \
           "place)" in moved["city"][0]


TRIAL_69 = ("   0.00  playing Norway\n"
            "   1.00  norway: 3 Dropships out, on key 5\n"
            "   4.20  key 5\n"
            "   4.40  key u\n"
            "   4.50  click left %d,%d\n"
            "   4.60  norway: drop 1: 3 Dropships fly to unload at 139, 91 for Berlin 1000 "
            "(gone east; just behind Russia's front, 668 of its pixels near; the drop zone: 20 "
            "Firebats, 0 infantry, 0 vehicles, 0 fighters, 0 Battlecruisers, 0 of ours seen: "
            "too many under it, 6 tiles back)\n")


def test_an_older_bot_s_look_before_the_send_is_found_at_the_point_before_the_move(
        tmp_path, monkeypatch):
    """Trial 69's bot looked at the drop zone before it sent the
    Dropships, moved the drop by its rule, sent them to the moved point
    and logged that point with "6 tiles back" (no "aimed again": it aimed
    once). Its look is the recorded picture, from before the U, of the
    line's point taken those tiles nearer the city, where the U's click
    agrees with the line's point: the bench says what the eyes of the
    code under test read there, and does not judge the drop again (the
    move is that bot's own; judged again it would go six tiles more).
    Russia's men that look saw are its attack, as the code counts them.
    Without such a picture before the U nothing says the bot looked
    there (the code under test logs the same line when its Dropships
    cannot be aimed again, and it looks after the U, at the line's
    point): the line's point is looked for as before."""
    path = drop_recording(str(tmp_path / "n1"), 40, TRIAL_69 % live.mm_point(139, 91))
    berlin = trial.place(trial.load_map(), "Berlin 1000")
    st = norway.State()
    st.drop_at, st.drop_home = (139.0, 91.0), (berlin["x"] / 32, berlin["y"] / 32)
    ahead = norway.ahead_of(st)
    until = [8]

    def view(i):
        # (the bot's look at 133, 91 from 1 s until just before the U, at
        # 4.25 s; then the camera at home; the code's looks in flight at the
        # moved point, and on toward the city half a second after each)
        if 2 <= i <= until[0]:
            return view_at(133, 91)
        if i < 12:
            return view_at(155, 33)
        return view_at(*ahead) if i % 3 == 0 else view_at(139, 91)
    drop_eyes(monkeypatch, view, men=lambda i: MEN if i <= 11 else [],
              allies=lambda i: {"brown": RUSSIANS} if i <= 11 else {})
    said, counts = drop_probe(path)
    seen = ("20 of his men, 0 tanks, 0 Battlecruisers, 0 fighters; 5 of Russia's men and 0 of "
            "the UK's seen")
    assert eyes(said) == [
        (4.0, "the drop zone at 133, 91, looked at before they were sent: " + seen),
        (4.0, "the drop zone at 133, 91: moved 6 tiles back to 139, 91 before they were sent, "
              "as the bot's line says"),
        (6.5, "the drop zone at 139, 91: 0 of his men, " + NONE_ELSE)]
    # (the line at 4.35 s; the looks in flight at 6.5 and 8 s: Russia's men,
    # seen by the look before the send, are gone)
    assert fired(said) == [(8.0, GONE.replace("133", "139"))]
    # the camera at that place only after the U (4.5 s on): not that bot's look
    until[0] = 1
    drop_eyes(monkeypatch, lambda i: view_at(133, 91) if 9 <= i <= 11 else view(i),
              men=lambda i: MEN if i <= 11 else [])
    said, counts = drop_probe(path)
    assert not [w for _, w in eyes(said) if "133, 91" in w]
    # the U's click elsewhere than the line's point: not known where it looked
    until[0] = 8
    path = drop_recording(str(tmp_path / "n2"), 40, TRIAL_69 % live.mm_point(133, 91))
    drop_eyes(monkeypatch, view, men=lambda i: MEN if i <= 11 else [])
    said, counts = drop_probe(path)
    assert not [w for _, w in eyes(said) if "before they were sent" in w]


def test_a_picture_of_that_place_between_the_send_and_the_line_is_not_the_older_bot_s_look(
        tmp_path, monkeypatch):
    """An older bot's look before the send is a picture from before the
    U. The code under test looks after the U and logs later: a picture
    between the U's click (4.25 s) and the line (here 4.85 s) that shows
    the place the line's "6 tiles back" points back to is not a look
    before the send, and the drop is not taken as moved by that bot."""
    log = TRIAL_69.replace("   4.60  norway: drop 1", "   5.10  norway: drop 1")
    assert log != TRIAL_69
    path = drop_recording(str(tmp_path / "n1"), 40, log % live.mm_point(139, 91))
    # (the camera at 133, 91 for the one picture at 4.5 s, else at home)
    drop_eyes(monkeypatch, lambda i: view_at(133, 91) if i == 9 else view_at(155, 33),
              men=lambda i: MEN)
    said, counts = drop_probe(path)
    assert not [w for _, w in eyes(said) if "before they were sent" in w or "133, 91" in w]
    # (the same picture half a second sooner, before the U, is that look)
    drop_eyes(monkeypatch, lambda i: view_at(133, 91) if i == 8 else view_at(155, 33),
              men=lambda i: MEN)
    said, counts = drop_probe(path)
    assert [w for _, w in eyes(said) if "before they were sent" in w]


def test_a_drop_that_stayed_where_it_was_sent_has_no_move_to_undo(tmp_path, monkeypatch):
    """The code under test writes the rule's word ("6 tiles back") and
    then "the drop stays where it was sent" when it gave no order for
    the move (ashore it was the same place, or the Dropships could not
    be selected). Such a line has no move: the point six tiles nearer the
    city is not looked for, though the recording holds a picture of it
    from before the U, where an older bot's line with the same rule's
    word is taken as moved (the test above)."""
    stays = TRIAL_69.replace("6 tiles back)", "6 tiles back; the drop stays where it was sent: "
                                              "the Dropships could not be selected)")
    assert stays != TRIAL_69
    path = drop_recording(str(tmp_path / "n1"), 40, stays % live.mm_point(139, 91))
    assert [d[8] for d in bench.read_fights(path, "4")["drops"]] == [None]
    older = drop_recording(str(tmp_path / "n2"), 40, TRIAL_69 % live.mm_point(139, 91))
    assert [d[8] for d in bench.read_fights(older, "4")["drops"]] == [6]
    drop_eyes(monkeypatch, lambda i: view_at(133, 91) if 2 <= i <= 8 else view_at(155, 33),
              men=lambda i: MEN)
    said, counts = drop_probe(path)
    assert not [w for _, w in eyes(said) if "133, 91" in w or "before they were sent" in w]
    said, counts = drop_probe(older)
    assert [w for _, w in eyes(said) if "before they were sent" in w]


def test_where_an_older_bot_looked_before_it_moved_the_drop():
    """point_first: the line's point `back` tiles nearer the city, with
    the half tile of the line's rounding round it, if the U's click went to
    the line's point; nothing without the tiles, the city, the U, or with
    the city nearer than that."""
    home, cell = (100.5, 89.0), (138, 90, 140, 92)
    (x, y), box = bench.point_first((139.0, 91.0), home, 6, cell)
    d = ((139 - 100.5) ** 2 + 2 ** 2) ** 0.5
    assert abs(x - (139 - 38.5 / d * 6)) < 1e-9 and abs(y - (91 - 2 / d * 6)) < 1e-9
    assert box == (x - 0.5, y - 0.5, x + 0.5, y + 0.5)
    for point, h, back, c in (((139.0, 91.0), home, None, cell),
                              ((139.0, 91.0), None, 6, cell),
                              ((139.0, 91.0), home, 6, None),
                              ((139.0, 91.0), home, 6, (132, 90, 134, 92)),
                              ((104.0, 89.0), home, 6, (104, 88, 106, 90))):
        assert bench.point_first(point, h, back, c) == (None, None)


# ------------------------------------------------------------ the board's signs
LANDING = ("   0.00  playing Norway\n"
           "   1.00  click left 180,861\n"              # the look at the spot (the minimap)
           "   1.10  click left 1862,1022\n"            # Land
           "   1.20  click left 785,347\n"              # the spot
           "   1.25  norway: Barracks told to land by 149, 39 (one click; it comes "
           "down when it gets there)\n"
           "   3.20  norway: Barracks down by the Heavy Industry (countdown 2:28; "
           "the owner: before 3:25)\n")
CAME_DOWN = (148.0, 37.5)       # where the bot's land() notes it from those clicks


def signs_recording(folder, shown, log=LANDING):
    """Norway's game, a picture every 0.5 s: `shown` says for each whether
    our colour shows where the Barracks came down."""
    side = trial.load_map()["slots"]["4"]
    points = [tuple(p) for p in side["structures"]]
    there = (CAME_DOWN[0] * 32, CAME_DOWN[1] * 32)
    with_it, without = screen(points + [there]), screen(points)
    return fight_recording(folder, "4", [with_it if s else without for s in shown], log)


def signs(lines):
    return [l.split(" sign ", 1)[1].strip() for l in lines if " sign " in l]


def test_a_building_gone_from_where_the_log_says_it_came_down_is_a_sign_in_the_trace(
        tmp_path, monkeypatch):
    # not there before the log says it is down (no sign: it had not landed),
    # there, gone for two looks (the sign), and there again (over)
    shown = [False] * 6 + [True] * 6 + [False] * 8 + [True] * 8
    lines, stats = bench.bench_one("n1", signs_recording(str(tmp_path / "n1"), shown))
    assert signs(lines) == [
        "the Barracks is gone: none of our colour where it stood (148, 37)",
        "the Barracks is gone: over"]
    assert stats["sign the Barracks is gone"] == 1
    assert stats["sign over the Barracks is gone"] == 1
    assert "# signs named: the Barracks is gone 1 (1 over) (of 5 situations and our " \
        "men falling fast)" in lines
    # a building that stands all the while names nothing, and the header says so
    lines, stats = bench.bench_one("n2", signs_recording(str(tmp_path / "n2"), [True] * 28))
    assert signs(lines) == []
    assert "# signs named: none (of 5 situations and our men falling fast)" in lines
    # without the log nothing is known of our buildings: no situations
    lines, _ = bench.bench_one("n1", str(tmp_path / "n1"), keep_log=False)
    assert signs(lines) == []
    assert any(l.endswith("no situations given to this board)") for l in lines)
    # nor in a game recorded without a log (not the bot's): Finland, which
    # only the log says was cleared, is not named "not taken" there
    monkeypatch.setattr("eyes.clock.read_clock", lambda pic: 200)
    path = recording(str(tmp_path / "n3"), "4", n=6)
    lines, _ = bench.bench_one("n3", path)
    assert signs(lines) == []
    assert any(l.endswith("no situations given to this board)") for l in lines)
    with open(os.path.join(path, "log.txt"), "w") as f:
        f.write("   0.01  playing Norway\n")
    assert [s[:22] for s in signs(bench.bench_one("n3", path)[0])] == ["Finland: not taken by "]


def test_the_log_s_lines_of_our_buildings_are_taken_as_the_bot_took_them(tmp_path):
    log = LANDING + (
        "   4.00  norway: Starport landed at Murmansk on the Control Tower\n"
        "   5.00  norway: Command Center landed by 141, 9\n"
        "   6.00  norway: Finland cleared of Germany's buildings (countdown 3:13)\n"
        "   7.00  chat [someone] norway: Barracks landed by 1, 1\n"
        "   8.00  jobs: situation 'the Barracks lost' (a proposed answer): the board: none "
        "of our colour where it stood (148, 37)\n"
        "   8.50  jobs: situation 'the Starport lost': x (written down, not acted on)\n"
        "   9.00  norway: rebuild: the new Barracks stands by 150, 41\n"
        "   9.50  norway: Command Center landed by Kiruna\n")
    path = signs_recording(str(tmp_path / "n1"), [True], log)
    built = bench.read_buildings(path)
    assert [(round(t + bench.LOG_AHEAD, 2), what, kind, tile) for t, what, kind, tile, _ in built] \
        == [(1.25, "told", "Barracks", (149, 39)), (3.2, "down", "Barracks", None),
            (4.0, "down", "Starport", None), (5.0, "down at", "Command Center", (141, 9)),
            (6.0, "Finland clear", "Finland", None), (8.0, "lost", "Barracks", None),
            (9.0, "stands", "Barracks", (150, 41)), (9.5, "down", "Command Center", None)]
    assert built[0][4][-3:] == [(180, 861), (1862, 1022), (785, 347)]
    # the place is the one the bot noted from its clicks, not the tile its line names
    assert bench.landing_place("Barracks", (149, 39), built[0][4], live, norway) == CAME_DOWN
    assert bench.landing_place("Barracks", (149, 39), [(785, 347)], live, norway) == (149, 39)
    assert bench.landing_place("Barracks", (149, 39), [(785, 347), (180, 861)], live,
                               norway) == (149, 39)
    st, seen = bench.norway_stand_in(), []
    for event in built:
        bench.building_event(st, event, live, norway)
        seen.append((sorted(st.landed), dict(st.at), st.finland_clear))
    assert seen[0] == ([], {"Barracks": CAME_DOWN}, False)          # told: not down yet
    assert seen[1][0] == ["Barracks"]
    assert seen[3] == (["Barracks", "Command Center", "Starport"],
                       {"Barracks": CAME_DOWN, "Command Center": (141, 9)}, False)
    assert seen[4][2] is True
    assert seen[5][0] == ["Command Center", "Starport"]             # lost: its test rests
    assert seen[6][0] == ["Barracks", "Command Center", "Starport"]
    assert seen[6][1]["Barracks"] == (150, 41)
    assert seen[7][1]["Command Center"] == (141, 9)                 # (its place is kept)
    # the stand-in holds all that the situations of the code read
    b = types.SimpleNamespace(clock=200.0, count_in=lambda *a: 0, under_view=lambda *a: False,
                              count_near=lambda *a: 1)
    for name, test in norway.board_situations(bench.norway_stand_in(), trial.load_map()):
        test(b)
    for name, test in norway.board_situations(st, trial.load_map()):
        assert test(b) is None, name


class Watched(board.Board):
    """A board that notes itself when it is made to look."""
    made = []

    def look(self, *args, **kw):
        if self not in Watched.made:
            Watched.made.append(self)
        return super().look(*args, **kw)


def test_the_bench_s_board_is_given_what_each_country_s_own_board_gets(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "Board", Watched)
    monkeypatch.setattr(Watched, "made", [])
    skip, ships = (lambda cam: ["skip"]), (lambda cam: ["ships"])
    monkeypatch.setattr(norway, "board_circles",
                        lambda m: {"skip_of": skip, "ship_skip_of": ships, "not known": 1})
    bench.bench_one("n1", recording(str(tmp_path / "n1"), "4", n=2, log="  0.01  playing Norway\n"))
    b = Watched.made[-1]
    assert b.skip_of is skip and b.ship_skip_of is ships
    assert b.circles((0, 0)) == (["skip"], ["ships"])
    assert [n for n, _ in b.situations] == [n for n, _ in norway.board_situations(None)]
    # Russia: its own circles (our buildings, and the wrecks for ships), no situations
    bench.bench_one("r1", recording(str(tmp_path / "r1"), "5", n=2, log="  0.01  playing Russia\n"))
    b = Watched.made[-1]
    assert b.skip_of is trial.own_buildings_on_screen and b.wrecks_of is not None
    assert b.ship_skip_of is None and b.situations == []


def test_older_code_without_circles_or_situations_is_run_as_it_was(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "Board", Watched)
    monkeypatch.setattr(Watched, "made", [])
    path = signs_recording(str(tmp_path / "n1"), [False] * 6 + [True] * 6 + [False] * 8)
    assert signs(bench.bench_one("n1", path)[0])
    # situations that take no map (older), and one reading what the log does not tell
    monkeypatch.setattr(norway, "board_situations", lambda st: [
        ("old", lambda b: "said" if "Barracks" in st.landed else None),
        ("older", lambda b: st.not_in_the_log)])
    lines, _ = bench.bench_one("n1", path)
    assert signs(lines) == ["old: said"]
    assert "# signs named: old 1 (of 2 situations and our men falling fast); 'older' " \
        "could not be read off the log's state" in lines
    # neither: the board is made as the bench always made it
    monkeypatch.delattr(norway, "board_circles")
    monkeypatch.delattr(norway, "board_situations")
    lines, _ = bench.bench_one("n1", path)
    b = Watched.made[-1]
    assert b.skip_of is None and b.ship_skip_of is None and b.situations == []
    assert signs(lines) == []
    assert "# signs named: none (our men falling fast only: no situations given to this " \
        "board)" in lines
    assert bench.board_circles(None, {}, {}) == {} and bench.board_signs(None, None, {}) == []


def test_our_men_falling_fast_are_a_sign_when_it_comes_and_when_it_goes(tmp_path, monkeypatch):
    words = ("board: our men by Oslo are falling fast: 49 pixels to 6 in 15 s, the supply "
             "down 10, the enemy there")

    class Falling(board.Board):
        def look(self, *args, **kw):
            said = super().look(*args, **kw)
            if self.looks == 2:         # (as the board: it says when it starts only)
                self.losing["Oslo 1000"] = board.Fact(True)
                said.insert(0, words)
            elif self.looks == 4:
                self.losing["Oslo 1000"].value = False
            return said
    monkeypatch.setattr(board, "Board", Falling)
    for name, slot in (("n1", "4"), ("r1", "5")):
        path = recording(str(tmp_path / name), slot, n=6, log=f"  0.01  playing {bench.NAMES[slot]}\n")
        lines, stats = bench.bench_one(name, path)
        assert signs(lines) == [words[len("board: "):], "our men by Oslo are falling fast: over"]
        assert stats["sign our men falling fast"] == stats["sign over our men falling fast"] == 1
        assert any(l.startswith("# signs named: our men falling fast 1 (1 over) (") for l in lines)
        assert not any(" board " in l and "falling fast" in l for l in lines)
