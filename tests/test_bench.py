"""The test bench (replay_tools/bench.py, phase 1c of docs/adaptive-plan.md):
the bot's eyes, board and decisions run over recorded games, and what a
change to the code alters. Here on small recordings made up in a
temporary folder; the real ones stay out of the repository."""
import json
import os
import sys

import numpy as np
from PIL import Image

from bot import trial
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
