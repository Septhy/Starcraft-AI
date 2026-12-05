"""The test bench (replay_tools/bench.py, phase 1c of docs/adaptive-plan.md):
the bot's eyes, board and decisions run over recorded games, and what a
change to the code alters. Here on small recordings made up in a
temporary folder; the real ones stay out of the repository."""
import json
import os
import re
import sys

import numpy as np
from PIL import Image

from bot import norway, trial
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
                       "   8.00  norway: drop 1: 3 loaded Dropships fly to unload at 133, 91 "
                       "for Berlin 1000 (gone east; ...)\n"
                       "   9.00  chat [someone] key 9\n")
    os.makedirs(tmp_path / "r1")
    (tmp_path / "r1" / "log.txt").write_text(log)
    f = bench.read_fights(str(tmp_path / "r1"), "5")
    ahead = bench.LOG_AHEAD
    assert f["fights"] == [(0.50 - ahead, 4.50 - ahead)]
    assert f["air_keys"] == ["9", "0"]
    assert f["focus"] == [(5.03 - ahead, (700, 300))]
    assert f["scouts"] == [(0.20 - ahead, 5), (6.00 - ahead, 7)]
    assert f["drops"] == [(8.00 - ahead, 3, 133, 91, "5", "Berlin 1000", "gone east")]
    assert not any("chat" in x or x == "key 9" for _, x in f["inputs"])
    # what the panel shows: the fleet key after an order; a target click is
    # no selection; a key of another group is
    shows = bench.panel_shows(f["inputs"], f["air_keys"])
    assert shows == [(0.60 - ahead, "0")]


def fight_eyes(monkeypatch, reading=None, gun=None, seen_gun=True):
    """The fleet where Ctrl+C puts it, a camera, and what the eyes read
    off each recorded picture (the recordings here are made up)."""
    from eyes import foes
    cam = (4000, 2000)
    monkeypatch.setattr(live, "camera_from_minimap", lambda pic: cam)
    monkeypatch.setattr(trial, "sense_fight", lambda pic, guess, lamps=(): (trial.CENTRED_AT, []))
    monkeypatch.setattr(foes, "read", lambda pic, skip=(), ship_skip=None: reading or foes.Reading())
    if gun is not None:
        fx, fy = trial.screen_to_map(trial.CENTRED_AT[0], trial.CENTRED_AT[1], cam)
        g = (fx + gun * 32, fy)
        monkeypatch.setattr(trial, "guns_standing", lambda w, pic, m: ([g], [g] if seen_gun else []))
        monkeypatch.setattr(trial, "axis_turrets", lambda m: [g])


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


def test_a_turret_with_nothing_to_fight_is_found_and_one_hidden_is_not(tmp_path, monkeypatch):
    path = fight_recording(str(tmp_path / "r4"), "5", [our_screen("5")] * 10, FIGHT_LOG)
    fight_eyes(monkeypatch, gun=4)
    lines, _ = bench.bench_one("r4", path)
    fired = [l for l in lines if " reflex " in l]
    assert len(fired) == 2 and all("5 scout against 1 turret" in l for l in fired), fired
    fight_eyes(monkeypatch, gun=4, seen_gun=False)       # only under the view's rectangle
    lines, _ = bench.bench_one("r4", path)
    assert not [l for l in lines if " reflex " in l]


def test_a_drop_zone_full_of_his_men_is_found_in_a_recorded_flight(tmp_path, monkeypatch):
    """The owner: a gun by the drop zone is a minor thing, his men there
    are not; and men are counted only where the camera sees them. Over a
    recorded flight whose pictures look at the drop zone (a picture is
    taken for one of the bot's looks there, every DROP_LOOK_EVERY seconds,
    only if its view has the drop point near its middle; the recorded
    bot's look in the seconds before it sent them stands in for the
    look made as they are sent) a bunker alone by the drop point fires
    nothing; his men seen round it, many more than ours aboard, fire the
    wait on the second look in flight, and the bench says where the Dropships
    would have waited: out of his men's reach (the probe of that flight
    ends there: the recording went on to the drop). What the looks read
    is said when it changes. A flight whose pictures look elsewhere is
    not judged: what the minimap shows of his men is no count. The
    flight is reckoned from the recorded U and its click, from the rally
    point (the drop key was pressed), to its arrival over the drop
    point, and probed from when it was sent."""
    from eyes import foes
    log = ("   0.00  playing Norway\n"
           "   1.00  norway: 3 Dropships out, on key 5\n"
           "   1.20  key 5\n"
           "   1.40  key u\n"
           "   1.50  click left 142,893\n"
           "   2.00  norway: drop 1: 3 loaded Dropships fly to unload at 133, 91 for "
           "Berlin 1000 (gone east; just behind Russia's front)\n")
    base = our_screen("4")
    path = fight_recording(str(tmp_path / "n1"), "4", [base] * 40, log)
    mx, my = norway.FREE_MIDDLE
    at_zone = (133 - mx / live.TILE_PX, 91 - my / live.TILE_PX)    # (the drop point there)
    view, men = [at_zone], []
    monkeypatch.setattr(live, "view_shown", lambda pic: view[0])
    monkeypatch.setattr(live, "allies_seen", lambda pic: {})
    monkeypatch.setattr(foes, "read", lambda pic, skip=(), ship_skip=None: foes.Reading(soldiers=men))
    gun = ((133 + 3) * 32, 91 * 32)
    monkeypatch.setattr(trial, "guns_standing", lambda w, pic, m: ([gun], [gun]))
    monkeypatch.setattr(trial, "gun_kind", lambda m, g: "bunker")
    his = {live.to_drawn((133 + dx) * 32, (91 + dy) * 32)
           for dx in range(-6, 7) for dy in range(-6, 7)}
    monkeypatch.setattr(trial, "enemy_units_px", lambda w, pic, m: set(his))
    lines, stats = bench.bench_one("n1", path)
    assert not [l for l in lines if " reflex " in l]     # (his dots on the minimap: none seen)
    rx, ry = norway.DROP_RALLY
    sent = 1.50 - bench.LOG_AHEAD
    arrive = sent + ((133 - rx) ** 2 + (91 - ry) ** 2) ** 0.5 / norway.DROP_SPEED
    probed = [i * 0.5 for i in range(40) if sent <= i * 0.5 < arrive]
    assert stats["drops"] == 1 and stats["probed pictures"] == len(probed)
    looks = [sent]                                       # (the look as they were sent)
    for t in probed:
        if t - looks[-1] >= norway.DROP_LOOK_EVERY:
            looks.append(t)
    assert stats["drop zone looks"] == len(looks) > 5
    said = [l for l in lines if " eyes " in l and "the drop zone at" in l]
    assert len(said) == 1 and said[0].endswith(
        "the drop zone at 133, 91, looked at as they were sent: 0 of his men, 0 tanks, "
        "0 Battlecruisers, 0 fighters; 0 of Russia's men and 0 of the UK's seen")
    # sixty of his men seen round the drop point
    men[:] = [(mx + dx * 30, my + dy * 30, 1) for dx in range(-5, 5) for dy in range(-3, 3)]
    lines, stats = bench.bench_one("n1", path)
    fired = [l for l in lines if " reflex " in l]
    assert len(fired) == 1, fired
    assert "reflex the drop zone not safe: the landing's trade is not ours (" in fired[0]
    assert "24 marine against 62 marine" in fired[0] and "(a bunker as 2 men)" in fired[0]
    assert stats["drop zone looks"] == 3     # (the one as they were sent, then two running)
    assert stats["probed pictures"] == sum(1 for t in probed if t <= looks[2])
    qx, qy = (float(v) for v in re.search(r"they would wait at (-?\d+), (-?\d+)",
                                           fired[0]).groups())
    for c, r in his:
        x, y = live.from_drawn(c, r)
        assert ((x / 32 - qx) ** 2 + (y / 32 - qy) ** 2) ** 0.5 >= norway.DROP_HOLD_OFF - 1.5
    assert (qx - rx) ** 2 + (qy - ry) ** 2 < (133 - rx) ** 2 + (91 - ry) ** 2   # (homeward)
    # the recorded camera elsewhere: the zone is not judged
    view[0] = (at_zone[0] + 10, at_zone[1])
    lines, stats = bench.bench_one("n1", path)
    assert not [l for l in lines if " reflex " in l] and not stats["drop zone looks"]
    assert not [l for l in lines if "the drop zone at" in l]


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

