"""Talking with the team: announcing hits and doing what the allies say."""
import base64
import glob
import io as _io
import json
import os
import threading
import time
import types

import numpy as np
import pytest
from PIL import Image, ImageDraw

from bot import team, trial
from eyes import chat, clock
from tests.test_chat import (BROWN, GAME, GREEN, NOTHING, RED, SEASON, TEAL,
                             WHITE, Reader, chat_rows)
from tests.test_trial import FakeGame

DATA = os.path.join(os.path.dirname(__file__), "data")


class Chat:
    def __init__(self):
        self.said, self.notes = [], []

    def say(self, text):
        self.said.append(text)

    def log(self, text):
        self.notes.append(text)


def order(kind, front="none", wait=-1, until="", colour="teal", said="x"):
    return team.Order({"colour": colour, "kind": kind, "front": front,
                       "wait_seconds": wait, "until_clock": until,
                       "said": said})


def run_until(t, chat, now, end, ready=True, front="east", step=1):
    """Call gate() each second from `now` to `end`; the clock time of the
    first "go", or None."""
    while now <= end:
        if t.gate(now, ready, front) == "go":
            return now
        now += step
    return None


def test_a_hit_is_announced_and_goes_thirty_seconds_later():
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    assert t.gate(100, False, "east") == "mass" and chat.said == []
    went = run_until(t, chat, 100, 200)
    assert went == 130
    assert chat.said == ["gone east in 30 seconds", "gone east"]
    # then back to the usual: nothing more until it is ready again
    assert t.gate(131, False, "east") == "mass" and len(chat.said) == 2
    chat.said.clear()
    assert run_until(t, chat, 300, 400, front="balks") == 330
    assert chat.said == ["gone balks in 30 seconds", "gone balks"]


@pytest.mark.parametrize("word", ["no", "don't", "stop", "wait", "halt"])
def test_an_ally_saying_stop_holds_the_hit_two_minutes(word):
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    t.gate(100, True, "east")                       # announced, goes at 130
    t.heard(order("stop", said=word), 110)
    went = run_until(t, chat, 111, 400)
    # no hit for two minutes of the game clock, then a new 30 seconds
    assert went == 110 + 120 + 30
    assert chat.said == ["gone east in 30 seconds",
                         "gone east in 30 seconds", "gone east"]


def test_an_ally_naming_how_long_to_wait_is_obeyed_exactly():
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    t.gate(100, True, "east")
    t.heard(order("stop", wait=45, said="wait 45"), 105)
    assert run_until(t, chat, 106, 400) == 105 + 45 + 30
    # or a time on the game clock
    t2 = team.Team(chat.say, chat.log)
    t2.gate(100, True, "east")
    t2.heard(order("stop", until="03:00", said="wait till 3:00"), 110)
    assert run_until(t2, chat, 111, 400) == 180 + 30


def test_hit_east_or_balks_with_no_time_goes_now_and_overrides_the_plan():
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    # Russia's own plan is not ready, and was going east
    t.heard(order("go", front="balks", said="@R hit balks"), 200)
    went = run_until(t, chat, 200, 400, ready=False, front="east")
    assert went == 200 and t.front == "balks"
    assert chat.said == ["gone balks"]
    # an announced hit is sent at once too
    chat2 = Chat()
    t2 = team.Team(chat2.say, chat2.log)
    t2.gate(300, True, "east")
    t2.heard(order("go", front="east", said="@R hit east"), 305)
    assert t2.gate(305, True, "east") == "go"
    assert chat2.said == ["gone east in 30 seconds", "gone east"]


def test_go_with_no_front_named_goes_on_russias_own_front():
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    t.heard(order("go", front="none", said="@R go"), 50)
    assert t.gate(50, False, "balks") == "go" and t.front == "balks"


@pytest.mark.parametrize("text, meant", [
    ("@R hit east", True), ("@r wait", True), ("@Russ go balks", True),
    ("@Russia stop", True), ("  @RUSSIA: no", True), ("@R, go", True),
    ("hit east", False), ("rus go east", False), ("@Romania go", False),
    ("wait @R", False), ("@Rus go", False), ("", False)])
def test_only_messages_tagged_for_russia_are_orders(text, meant):
    assert team.addressed(text) == meant


def test_go_in_two_waits_two_minutes_then_hits_that_way():
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    t.gate(100, True, "balks")                      # Russia meant the Balkans
    t.heard(order("go", front="east", wait=120, said="go east in 2"), 105)
    # its own announcement is dropped; the allies' time stands
    went = run_until(t, chat, 106, 400, ready=True, front="balks")
    assert went == 225 and t.front == "east"
    assert chat.said == ["gone balks in 30 seconds",
                         "gone east in 30 seconds", "gone east"]


def test_bot_keeps_building_while_the_allies_hold_it(monkeypatch):
    """The massing loop goes on (training, gathering) while held."""
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    t.heard(order("stop", wait=60), 0)
    assert all(t.gate(s, True, "east") == "mass" for s in range(0, 60))


# ------------------------------------------------------------ the clock
def clock_screen(path):
    s = Image.new("RGB", (1920, 1080))
    s.paste(Image.open(path).convert("RGB"), (970, 812))
    return s


def test_reads_the_game_clock_at_the_bottom():
    paths = sorted(glob.glob(os.path.join(DATA, "clock", "*.png")))
    assert len(paths) >= 40
    for p in paths:
        m, s = os.path.basename(p)[3:-4].split("-")
        assert clock.read_clock(clock_screen(p)) == int(m) * 60 + int(s), p
    assert clock.read_clock(Image.new("RGB", (1920, 1080))) is None


def test_game_clock_carries_on_between_readings():
    now = [10.0]
    c = team.GameClock(lambda: now[0])
    p = sorted(glob.glob(os.path.join(DATA, "clock", "*.png")))[20]
    c.update(clock_screen(p))                       # shows 05:21
    assert c.time() == 321
    now[0] += 4
    assert c.update(Image.new("RGB", (1920, 1080))) == 325


# ------------------------------------------------------------ chat
def chat_picture(lines):
    """A screen with chat lines drawn as the game does: white text with
    a dark shadow, low on the left."""
    s = Image.new("RGB", (1920, 1080), (40, 70, 40))
    d = ImageDraw.Draw(s)
    for k, text in enumerate(lines):
        y = 620 - 37 * (len(lines) - 1 - k)
        for dx in range(0, 3):
            d.text((24 + dx + 2, y + 2), text, fill=(0, 0, 0))
        d.text((24, y), text, fill=(235, 235, 235))
    return s.resize((1920, 1080))


def letter(k):
    return team.ROW_LETTERS[k]


def test_the_reader_s_picture_has_a_letter_beside_every_row():
    area = chat_rows({7: BROWN})
    shown = team.lettered(area)
    assert shown.size == (team.MARGIN + 1300 - team.AREA_CUT, 300)
    # the chat itself is as it was, from the cut on, and the rows of the
    # picture can still be read by the eye where they stand
    assert shown.crop((team.MARGIN, 0) + shown.size).tobytes() == \
        area.crop((team.AREA_CUT, 0, 1300, 300)).tobytes()
    # a light box with dark dots in the margin beside every row, and
    # nothing between two rows
    margin = np.asarray(shown.crop((0, 0, team.MARGIN, 300)).convert("L"))
    for k in range(chat.ROWS):
        top = chat.row_top(k)
        assert (margin[top:top + 16] > 200).any() and (margin[top:top + 16] < 30).any()
        assert not margin[top + 24:top + 30].any()
    # each letter once, each drawn, and in no order
    assert len(set(team.ROW_LETTERS)) == chat.ROWS == len(team.ROW_LETTERS)
    assert set(team.ROW_LETTERS) == set(team.LETTER_DOTS)
    assert list(team.ROW_LETTERS) != sorted(team.ROW_LETTERS)
    for part in ("lines", "orders"):
        item = team.ORDER_SCHEMA["properties"][part]["items"]
        assert item["properties"]["row"]["enum"] == \
            sorted(team.ROW_LETTERS) + [team.ROW_UNSURE]
        assert "row" in item["required"]
    assert "boxed" in team.CHAT_SYSTEM and '"row"' in team.CHAT_SYSTEM


def test_a_line_s_colour_is_the_one_seen_on_the_screen():
    """Trial 73: the reader called the brown name orange, and the order
    was dropped. The colour of a name is read off the row's pixels; the
    reader's own word is kept beside it for the log."""
    rows = chat.read(chat_rows({5: TEAL, 6: BROWN, 7: RED}))
    lines, _ = team.settled(rows, {"orders": [], "lines": [
        {"row": letter(5), "colour": "teal", "text": "Tappe: heat the path"},
        {"row": letter(6), "colour": "orange", "text": "Pattaka:  take the hat"},
        {"row": letter(7), "colour": "brown", "text": "Hekta: up at the hut"}]})
    assert lines == [("teal", "Tappe: heat the path"),
                     ("brown", "Pattaka: take the hat"),
                     ("red", "Hekta: up at the hut")]
    assert [c.read for c, _ in lines] == [None, "orange", "brown"]
    assert [team.colour_said(c) for c, _ in lines] == \
        ["teal", "brown; read as orange", "red; read as brown"]
    assert team.colour_said("green") == "green"


def test_the_reader_s_word_for_a_colour_stands_where_the_eye_has_no_say():
    rows = chat.read(chat_rows({3: SEASON, 4: (None, None, "PAT AT THE HUT", WHITE),
                                6: BROWN, 7: RED}))
    def colours(*lines):
        got, _ = team.settled(rows, {"orders": [], "lines": [
            {"row": r, "colour": c, "text": "x"} if r is not None else
            {"colour": c, "text": "x"} for r, c in lines]})
        return [(str(c), c.read) for c, _ in got]
    # no row given (an answer of the old kind), the reader unsure of the
    # row, a letter that is no row's, a row with no line in it
    assert colours((None, "orange")) == [("orange", None)]
    assert colours((team.ROW_UNSURE, "orange")) == [("orange", None)]
    assert colours(("Q", "orange"), ("", "teal")) == [("orange", None), ("teal", None)]
    assert colours((letter(0), "orange")) == [("orange", None)]
    # two lines said to stand in one row: neither is tied to it
    assert colours((letter(6), "orange"), (letter(6), "teal")) == \
        [("orange", None), ("teal", None)]
    # a row whose name the eye is not sure of, or that has none
    assert colours((letter(3), "teal"), (letter(4), "white")) == \
        [("teal", None), ("white", None)]
    # the eye cannot be asked (no rows): as before
    got, _ = team.settled(None, {"orders": [], "lines": [
        {"row": letter(6), "colour": "orange", "text": "x"}]})
    assert got == [("orange", "x")]
    # and where it has: an ally's colour only for the row that shows it
    assert colours((letter(7), "teal"), (letter(6), "red")) == \
        [("red", "teal"), ("brown", "red")]
    assert colours((letter(4), "white"), (letter(7), "teal"), (letter(6), "red"),
                   (letter(3), "green")) == \
        [("white", None), ("red", "teal"), ("brown", "red"), ("green", None)]


def test_an_answer_that_does_not_fit_the_picture_is_overruled_nowhere():
    """A reader that puts every line a row too high would give the
    enemy's line the ally's row. Such an answer leaves a row in which
    the eye sees a player's name unnamed; then no colour in it is the
    eye's, and the reader's own words stand as before."""
    rows = chat.read(chat_rows({6: BROWN, 7: RED}))
    def colours(*lines):
        got, _ = team.settled(rows, {"orders": [], "lines": [
            {"row": r, "colour": c, "text": "x"} for r, c in lines]})
        return [(str(c), c.read) for c, _ in got]
    # each line a row too high: the enemy's line is not made brown
    assert colours((letter(5), "brown"), (letter(6), "red")) == \
        [("brown", None), ("red", None)]
    # a row too low (the last one beside no letter)
    assert colours((letter(7), "brown"), (team.ROW_UNSURE, "red")) == \
        [("brown", None), ("red", None)]
    # one of the two lines left out of the answer
    assert colours((letter(6), "orange")) == [("orange", None)]
    # the answer that fits: both are the screen's
    assert colours((letter(6), "orange"), (letter(7), "brown")) == \
        [("brown", "orange"), ("red", "brown")]


def test_an_order_takes_the_colour_of_the_line_it_stands_in():
    rows = chat.read(chat_rows({5: TEAL, 6: BROWN, 7: RED}))
    def order(row, colour, said):
        return {"row": row, "colour": colour, "kind": "stop", "front": "none",
                "wait_seconds": -1, "until_clock": "", "place": "", "said": said}
    lines = [{"row": letter(5), "colour": "purple", "text": "Tappe: @R wait"},
             {"row": letter(6), "colour": "orange", "text": "Pattaka: @R  stop"},
             {"row": letter(7), "colour": "orange", "text": "Hekta: @R halt"}]
    def colours(*orders):
        _, got = team.settled(rows, {"lines": lines, "orders": list(orders)})
        return [str(o["colour"]) for o in got]
    # teal's order is teal's, whatever the reader called it; Russia's own
    # line and the enemy's are theirs
    assert colours(order(letter(5), "purple", "@R wait"),
                   order(letter(6), "orange", "@R stop"),
                   order(letter(7), "orange", "@r HALT")) == ["teal", "brown", "red"]
    # an order whose words are not in its row's line, or with no row,
    # keeps the reader's word, as before
    assert colours(order(letter(6), "orange", "@R go"),
                   order("?", "orange", "@R stop"),
                   order(letter(0), "purple", "@R wait")) == \
        ["orange", "orange", "purple"]
    # through the ears: only the ally's is taken
    reader = Reader({"lines": lines, "orders": [
        order(letter(5), "purple", "@R wait"), order(letter(6), "orange", "@R stop"),
        order(letter(7), "orange", "@R halt")]})
    ears = team.ChatEars(reader, clock=lambda: 0.0, background=False)
    assert ears.listen(chat_rows({5: TEAL, 6: BROWN, 7: RED}), 100)
    assert [(o.colour, o.said) for o in ears.orders(100)] == [("teal", "@R wait")]
    assert [(c, t) for _, c, t in ears.lines(100)] == [
        ("teal", "Tappe: @R wait"), ("brown", "Pattaka: @R stop"),
        ("red", "Hekta: @R halt")]


def test_the_reader_is_asked_when_a_line_is_new_and_not_for_the_scene():
    now = [0.0]
    reader = Reader(NOTHING)
    ears = team.ChatEars(reader, clock=lambda: now[0], background=False)

    def look(rows, after=0.5, **more):
        now[0] += after
        return ears.listen(chat_rows(rows, **more), now[0])
    assert not look({})                             # an empty chat
    assert look({7: BROWN})                         # a line: asked at once
    assert not look({7: BROWN})                     # still there
    assert not look({7: BROWN}, ground=(90, 60, 30))    # the scene moved behind it
    assert not look({7: BROWN}, whole=True)         # (a picture of the whole screen)
    assert look({6: BROWN, 7: RED})                 # a second line under it
    assert not look({5: BROWN, 6: RED})             # both a row higher, nothing new
    assert not look({5: BROWN, 6: RED})
    assert len(reader.sent) == 2
    # the same words said again are a new line
    assert look({4: BROWN, 5: RED, 7: BROWN})
    assert not look({4: BROWN, 5: RED, 7: BROWN})
    # a line gone, then written again: new
    assert not look({})
    assert look({7: BROWN})
    assert len(reader.sent) == 4
    # the picture the reader was shown is the lettered one, as a PNG
    sent = reader.sent[-1]["messages"][0]["content"][0]["source"]
    assert sent["media_type"] == "image/png"
    shown = Image.open(_io.BytesIO(base64.standard_b64decode(sent["data"])))
    assert shown.size == team.lettered(chat_rows({})).size


def test_two_orders_a_letter_apart_are_two_lines():
    """The eye calls words a letter apart the same; they are told apart
    by each being one line on the screen."""
    now = [0.0]
    reader = Reader(NOTHING)
    ears = team.ChatEars(reader, clock=lambda: now[0], background=False)
    one = ("PATTAKA", GAME["brown"], "TAKE THE HAT UP", WHITE)
    other = ("PATTAKA", GAME["brown"], "TAKE THE HUT UP", WHITE)
    assert ears.listen(chat_rows({7: one}), 1)
    now[0] += 0.5
    assert ears.listen(chat_rows({6: one, 7: other}), 2)    # both on the screen
    now[0] += 0.5
    assert not ears.listen(chat_rows({6: one, 7: other}), 2)
    now[0] += 0.5
    assert not ears.listen(chat_rows({}), 3)
    now[0] += 0.5
    assert ears.listen(chat_rows({7: other}), 4)            # the first one gone


def test_marks_that_may_be_the_scene_wait_their_turn():
    now = [100.0]
    reader = Reader(NOTHING)
    ears = team.ChatEars(reader, clock=lambda: now[0], background=False)
    assert ears.listen(chat_rows({7: BROWN}), 1)
    # words with nothing sure before them (the scene's own marks look so)
    # so soon after a question: not yet; a line with a name: at once
    now[0] += 0.5
    assert not ears.listen(chat_rows({6: BROWN, 7: SEASON}), 2)
    now[0] += 0.5
    assert ears.listen(chat_rows({5: BROWN, 6: SEASON, 7: RED}), 3)
    assert len(reader.sent) == 2
    # and on their own they are asked about once the time is up
    ears2 = team.ChatEars(reader, clock=lambda: now[0], background=False)
    assert ears2.listen(chat_rows({7: BROWN}), 1)
    now[0] += 0.5
    assert not ears2.listen(chat_rows({6: BROWN, 7: SEASON}), 2)
    now[0] += team.LISTEN_EVERY
    assert ears2.listen(chat_rows({6: BROWN, 7: SEASON}), 3)
    assert not ears2.listen(chat_rows({6: BROWN, 7: SEASON}), 3)


def test_a_line_whose_call_failed_is_asked_about_again_and_the_log_is_told():
    now = [0.0]
    answer = {"orders": [], "lines": [
        {"row": letter(7), "colour": "orange", "text": "Pattaka: take the hat"}]}
    reader = Reader(RuntimeError("no answer"), "max_tokens", answer)
    ears = team.ChatEars(reader, clock=lambda: now[0], background=False)
    assert ears.trouble() is None
    assert ears.listen(chat_rows({7: BROWN}), 10)
    assert ears.lines(10) == [] and ears.failures == 1
    # the first failure is told at once, with its kind
    assert ears.trouble() == \
        "chat reader: 1 call has failed, the last with RuntimeError"
    assert ears.trouble() is None
    # the line still stands: the next look asks again, once
    now[0] += 0.5
    assert ears.listen(chat_rows({7: BROWN}), 10)   # (the answer is cut short)
    now[0] += 0.5
    assert not ears.listen(chat_rows({7: BROWN}), 11)
    assert len(reader.sent) == 2 and ears.failures == 1 and ears.failed == 2
    # the failures after the first: one line a minute at most
    assert ears.trouble() is None
    now[0] += team.TROUBLE_EVERY
    assert ears.trouble() == \
        "chat reader: 2 calls have failed, the last with stopped: max_tokens"
    assert ears.trouble() is None
    assert "2 failed" in ears.summary()
    # the line written again is read as ever
    assert not ears.listen(chat_rows({}), 80)
    assert ears.listen(chat_rows({7: BROWN}), 80)
    assert [(c, t) for _, c, t in ears.lines(80)] == \
        [("brown", "Pattaka: take the hat")]


def test_looks_waiting_for_the_reader_lose_no_line():
    """A slow answer: the looks taken meanwhile wait. A newer look takes
    the place of a waiting one only if it still shows the lines that one
    was to be asked about."""
    now = [0.0]
    ears = team.ChatEars(Reader(NOTHING), clock=lambda: now[0], background=False)
    ears._busy = True                               # (the reader is out on a call)

    def look(rows):
        now[0] += 0.5
        return ears.listen(chat_rows(rows), now[0])
    assert look({7: BROWN})
    assert look({6: BROWN, 7: RED})                 # shows both: one look waits
    assert len(ears._queue) == 1 and len(ears._queue[0].fresh) == 2
    assert not look({})
    assert look({7: TEAL})                          # the two have gone: a second look
    assert [len(waiting.fresh) for waiting in ears._queue] == [2, 1]
    for k in range(team.QUEUE + 2):                 # never more than a few wait
        look({})
        look({7: (BROWN, RED, TEAL)[k % 3]})
    assert len(ears._queue) == team.QUEUE


def test_the_watcher_offers_the_chat_and_passes_over_black_pictures():
    answer = {"orders": [], "lines": [
        {"row": letter(7), "colour": "orange", "text": "Pattaka: take the hat"}]}
    reader = Reader(NOTHING, answer)
    ears = team.ChatEars(reader, clock=lambda: 0.0, background=False)
    watch = team.ChatWatch(ears, None, lambda: 42.0)
    assert not watch.look(lambda: Image.new("RGB", (1300, 300)))    # black
    assert not watch.look(lambda: None)

    def broken():
        raise OSError("no picture")
    assert not watch.look(broken)
    assert reader.sent == []
    # white letters over a scene that is black: not a black capture
    dark = chat_rows({7: (None, None, "UP THE PEAK", WHITE)}, ground=(0, 0, 0))
    assert watch.look(lambda: dark) and len(reader.sent) == 1
    assert watch.look(lambda: chat_rows({7: BROWN})) and len(reader.sent) == 2
    assert (watch.looks, watch.black, watch.failed) == (2, 2, 1)
    # a line carries the game clock of the look that showed it
    assert [(when, str(c)) for when, c, _ in ears.lines(50)] == [(42.0, "brown")]
    assert "2 looks, 2 black and 1 failed passed over" in watch.summary()


def test_the_watcher_looks_at_the_game_and_at_nothing_else():
    """The watcher runs beside the bot, and what it sees goes on to the
    chat's reader. With another window in front it takes no picture at
    all; a picture taken while the game was leaving the front is thrown
    away unread; and a question that cannot be answered counts as no."""
    reader = Reader(NOTHING)
    ears = team.ChatEars(reader, clock=lambda: 0.0, background=False)
    front, grabs = [True], []

    def grab():
        grabs.append(1)
        return chat_rows({7: BROWN})
    watch = team.ChatWatch(ears, None, lambda: 42.0, in_front=lambda: front[0])
    # another window in front: no picture is taken
    front[0] = False
    assert not watch.look(grab)
    assert grabs == [] and reader.sent == [] and watch.away == 1
    # the game left while the picture was taken: it is not looked at
    asked = []

    def leaving():
        asked.append(1)
        return len(asked) == 1
    watch.in_front = leaving
    assert not watch.look(grab)
    assert len(grabs) == 1 and reader.sent == []
    assert (watch.looks, watch.away) == (0, 2)
    # the question cannot be answered: no picture either
    watch.in_front = lambda: 1 / 0
    assert not watch.look(grab)
    assert len(grabs) == 1 and reader.sent == [] and watch.failed == 1
    # the game in front, before and after: the chat is read as ever
    front[0] = True
    watch.in_front = lambda: front[0]
    assert watch.look(grab) and len(reader.sent) == 1
    assert (watch.looks, watch.away, watch.failed) == (1, 2, 1)
    assert "2 not taken with the game not in front" in watch.summary()
    # the ears hand the app's question to the watcher they start
    ears.in_front = lambda: False
    ears.grabber = lambda: None                     # (never made: no thread is started here)
    made = []
    real = team.ChatWatch

    class Watch(real):
        def start(self):
            made.append(self)
    try:
        team.ChatWatch = Watch
        ears.watch(lambda: 7.0)
    finally:
        team.ChatWatch = real
    assert made and made[0].in_front is ears.in_front
    # with no such question (a simulated game) the watcher looks as before
    plain = real(ears, None, lambda: 42.0)
    assert plain.game_in_front()


def test_a_watcher_whose_looks_all_fail_gives_the_chat_back_to_the_bot():
    """While the watcher runs the ears take none of the bot's own
    pictures. A watcher whose every look fails (the question whether
    the game is in front cannot be answered, or the grab fails each
    time) would leave the bot deaf: after WATCH_FAILS failed looks one
    after another it ends, the summary says why, and the bot's own
    pictures are offered again. A look not taken with another window in
    front, and a black picture, are no failures."""
    from contextlib import contextmanager
    grabs = []

    def grab():
        grabs.append(1)
        return chat_rows({7: BROWN})

    @contextmanager
    def make_grab():
        yield grab
    reader = Reader(NOTHING)
    ears = team.ChatEars(reader, background=False)
    ears.grabber, ears.watch_every = make_grab, 0.001
    ears.in_front = lambda: 1 / 0
    assert ears.watch(lambda: 7.0)
    end = time.time() + 5.0
    while ears.watching() and time.time() < end:
        time.sleep(0.005)
    assert not ears.watching()
    assert ears.watcher.failed == team.WATCH_FAILS and grabs == [] and reader.sent == []
    assert f"stopped by {team.WATCH_FAILS} looks failed in a row" in ears.summary()
    # the bot's own picture is taken again, as before there was a watcher
    assert ears.listen(chat_rows({7: BROWN}), 8.0) and len(reader.sent) == 1

    # another window in front, for as long as it may be: no failure
    ears = team.ChatEars(Reader(NOTHING), clock=lambda: 0.0, background=False)
    watch = team.ChatWatch(ears, None, lambda: 42.0, in_front=lambda: False)
    for _ in range(team.WATCH_FAILS + 5):
        assert not watch.look(grab)
    assert (watch.failing, watch.failed, watch.away) == (0, 0, team.WATCH_FAILS + 5)
    # black pictures neither
    watch = team.ChatWatch(ears, None, lambda: 42.0)
    for _ in range(team.WATCH_FAILS + 5):
        assert not watch.look(lambda: Image.new("RGB", (1300, 300)))
    assert (watch.failing, watch.failed, watch.black) == (0, 0, team.WATCH_FAILS + 5)
    # and failures with a good look in between do not add up

    def broken():
        raise OSError("no picture")
    for _ in range(team.WATCH_FAILS - 1):
        assert not watch.look(broken)
    assert watch.failing == team.WATCH_FAILS - 1
    assert watch.look(grab) and watch.failing == 0


def test_the_watcher_s_thread_stops_cleanly_and_never_raises():
    from contextlib import contextmanager
    made, grabs = [], []

    @contextmanager
    def make_grab():
        made.append(threading.current_thread().name)

        def grab():
            grabs.append(1)
            if len(grabs) == 2:
                raise OSError("no picture")
            return chat_rows({7: BROWN})
        yield grab
        made.append("closed")

    def until(test, seconds=5.0):
        end = time.time() + seconds
        while not test() and time.time() < end:
            time.sleep(0.005)
        return test()
    reader = Reader(NOTHING)
    ears = team.ChatEars(reader, background=False)
    assert not ears.watch(lambda: 7.0) and not ears.watching()  # no grabber: no thread
    ears.grabber, ears.watch_every = make_grab, 0.005
    assert ears.watch(lambda: 7.0) and ears.watching()
    assert until(lambda: len(grabs) >= 4) and len(reader.sent) == 1
    # while the watcher looks, the bot's own pictures are not taken
    assert not ears.listen(chat_rows({6: BROWN, 7: RED}), 8.0)
    assert len(reader.sent) == 1
    watcher = ears.unwatch()
    assert not ears.watching() and not watcher.alive()
    assert made == ["chat-watch", "closed"]         # the grabber is the thread's own
    assert watcher.failed == 1 and "the chat watched by itself" in ears.summary()
    assert ears.listen(chat_rows({6: BROWN, 7: RED}), 8.0)      # the bot's again

    # a grabber that cannot be made, a clock that fails: the thread ends
    # by itself and nothing comes out of it
    @contextmanager
    def no_screen():
        raise OSError("no screen")
        yield
    ears.grabber = no_screen
    assert ears.watch(lambda: 7.0)
    assert until(lambda: not ears.watching())
    assert "stopped by OSError" in ears.summary()
    ears.grabber = make_grab
    assert ears.watch(lambda: 1 / 0)
    assert until(lambda: ears.watcher.failed >= 2)
    assert ears.watching() and ears.unwatch().problem is None
    # a reader that has given up is not watched for
    ears.failures = 99
    assert not ears.watch(lambda: 7.0)


anthropic = pytest.importorskip("anthropic")  # (tests below use the API client)
httpx2 = pytest.importorskip("httpx2")


def chat_client(answer, seen):
    from tests.test_general import api_reply, client_answering
    return client_answering([(200, api_reply(json.dumps(answer)))], seen)


def test_ears_take_orders_only_from_allies_and_only_once():
    seen = []
    answer = {"lines": [{"colour": "orange", "text": "Norway: wait"},
                        {"colour": "red", "text": "Germany: stop"}],
              "orders": [{"colour": "orange", "kind": "stop", "front": "none",
                          "wait_seconds": -1, "until_clock": "",
                          "said": "@R wait"}]}
    now = [0.0]
    ears = team.ChatEars(chat_client(answer, seen), clock=lambda: now[0],
                         background=False)
    assert ears.listen(chat_picture(["Norway: wait"]), 100)
    got = ears.orders(100)
    assert [(o.colour, o.kind) for o in got] == [("orange", "stop")]
    # the request shows only the chat strip, with the clock
    body = seen[0][2]
    assert body["model"] == team.CHAT_MODEL
    assert "Game clock now: 01:40" in body["messages"][0]["content"][1]["text"]
    # the same line still on screen is not a second order
    now[0] += 2
    assert ears.listen(chat_picture(["Norway: wait", "UK: ok"]), 102)
    assert ears.orders(102) == []
    assert ("red", "Germany: stop") in [(c, t) for _, c, t in ears.lines(102)]
    # an ally's message without the tag is never an order, whatever the
    # reply says
    untagged = {"lines": [], "orders": [{"colour": "teal", "kind": "go",
                                         "front": "east", "wait_seconds": -1,
                                         "until_clock": "", "said": "go east"}]}
    ears3 = team.ChatEars(chat_client(untagged, []), background=False)
    ears3.listen(chat_picture(["UK: go east"]), 60)
    assert ears3.orders(60) == []
    # an enemy's "order" never gets through, whatever the reply says
    bad = {"lines": [], "orders": [{"colour": "red", "kind": "stop",
                                    "front": "none", "wait_seconds": -1,
                                    "until_clock": "", "said": "@R stop"}]}
    ears2 = team.ChatEars(chat_client(bad, []), background=False)
    ears2.listen(chat_picture(["Germany: stop"]), 50)
    assert ears2.orders(50) == []


def test_the_bot_announces_its_first_hit_in_a_game():
    m = trial.load_map()
    g = FakeGame(m)
    trial.run(g, m)
    typed = getattr(g, "typed", [])
    assert "gone east in 30 seconds" in typed and "gone east" in typed
    assert typed.index("gone east in 30 seconds") < typed.index("gone east")


# ------------------------------------------------------------ the opening
def test_the_game_starts_with_the_name_then_allied_chat():
    m = trial.load_map()
    g = FakeGame(m)
    lines = []
    g.log = lambda text, quiet=False: lines.append(text)
    trial.run(g, m)
    typed = getattr(g, "typed", [])
    assert typed[0] == "AF Russia AI v0.01"
    assert getattr(g, "allied", False)               # Send to allies, accepted
    assert "chat: set to allies in the Messaging window" in lines
    # it came first, before any unit was picked
    first_other = next(i for i, l in enumerate(lines) if "fleet" in l
                       or "marines" in l)
    assert lines.index("chat: set to allies in the Messaging window") < first_other


def test_the_messaging_window_is_seen_and_allies_chosen():
    s = Image.new("RGB", (1920, 1080), (40, 70, 40))
    assert not trial.messaging_open(s) and not trial.allies_chosen(s)
    s.paste(Image.open(os.path.join(DATA, "messaging_open.png")).convert("RGB"),
            (550, 85))
    assert trial.messaging_open(s) and trial.allies_chosen(s)


def plates(name, size=(1920, 1080)):
    """A screen with the two plates over the minimap cut from a trial's
    picture: "there" (a game with other players: the Messaging button's
    sign) or "none" (no other player in it: the plate blank, hatched)."""
    s = Image.new("RGB", size, (40, 70, 40))
    s.paste(Image.open(os.path.join(DATA, f"messaging_plate_{name}.png")).convert("RGB"),
            (0, 700))
    return s


def test_a_game_with_no_messaging_button_is_told_by_eye_and_is_no_failure():
    """The owner (12 December 2026) asked how the Messaging window could
    fail to be set: in a game with no other player in it there is no
    such button. The plate is read before anything is clicked: no
    button, one plain line, no click, no Esc, and the job has not
    failed; the button there and the window not set, the failure
    stands."""
    from bot import russia_jobs
    from tests.test_trial import StubIO
    assert trial.messaging_button(plates("there")) is True
    assert trial.messaging_button(plates("none")) is False
    assert trial.messaging_button(Image.new("RGB", (1920, 1080))) is None    # a black picture
    assert trial.messaging_button(None) is None

    def played(first, shown):
        io = StubIO()
        io.shots = []
        io.shot = lambda label, keep=True: io.shots.append(label) or shown
        io.type_text = lambda text: io.keys.append("typed:" + text)
        st = trial.State()
        assert not trial.opening(io, st, picture=first)
        return io, st, types.SimpleNamespace(st=st)
    # no button: nothing clicked, no picture taken, said once, not a failure
    io, st, c = played(plates("none"), None)
    assert not io.clicks and "esc" not in io.keys and not io.shots
    assert io.lines[-1] == ("chat: this game has no Messaging button (no other "
                            "player in it): Ctrl+Enter is used for the allies")
    assert st.no_messaging and not st.allied_chat
    assert russia_jobs._chat_failed(c) is None
    st.last_chat = -1e9
    trial.say(io, st, "gone east", force=True)
    assert ("ctrl", "enter") in io.combos                # to the allies only
    # without the game's first picture it takes a look of its own
    io, st, c = played(None, plates("none"))
    assert io.shots == ["messaging"] and not io.clicks and st.no_messaging
    # the button there, the window never opening: the old line, and a failure
    io, st, c = played(plates("there"), plates("there"))
    assert [k[:2] for k in io.clicks] == [trial.MESSAGING_BUTTON] * trial.OPENING_TRIES
    assert io.lines[-1].startswith("chat: the Messaging window could not be set to allies")
    assert not st.no_messaging and io.shots[-1] == "messaging-failed"
    assert russia_jobs._chat_failed(c) == "the Messaging window was not set to allies"
    # a picture that does not show the plates decides nothing: the old way
    io, st, c = played(Image.new("RGB", (1920, 1080)), Image.new("RGB", (1920, 1080)))
    assert len(io.clicks) == trial.OPENING_TRIES and not st.no_messaging


def test_without_the_window_it_falls_back_to_ctrl_enter():
    from tests.test_trial import StubIO
    io = StubIO()
    io.shot = lambda label, keep=True: Image.new("RGB", (1920, 1080))
    io.type_text = lambda text: io.keys.append("typed:" + text)
    st = trial.State()
    assert not trial.opening(io, st)
    assert "typed:AF Russia AI v0.01" in io.keys and not st.allied_chat
    st.last_chat = -1e9
    io.combos.clear()
    trial.say(io, st, "gone east", force=True)
    assert ("ctrl", "enter") in io.combos
    st.allied_chat, st.last_chat = True, -1e9
    io.combos.clear()
    trial.say(io, st, "gone east", force=True)
    assert io.combos == []


def test_the_allys_air_is_counted_from_the_picture():
    seen = []
    ears = team.ChatEars(chat_client({"count": 9}, seen), background=False)
    n = ears.count_air(Image.new("RGB", (1920, 1080)), "orange", "Wraith")
    assert n == 9
    body = seen[0][2]
    text = body["messages"][0]["content"][1]["text"]
    assert "orange" in text and "Wraith" in text
    assert "dropships" in body["system"]
    assert ears.calls == 1 and ears.spent > 0


def test_an_announced_hit_goes_at_its_time_even_if_not_ready():
    # trial 37: "hold, regrouping" must not happen nor delay the hit
    chat = Chat()
    t = team.Team(chat.say, chat.log)
    t.gate(100, True, "east")                       # announced
    assert t.gate(130, False, "east") == "go"       # most of it left: goes
    assert chat.said == ["gone east in 30 seconds", "gone east"]
    assert "hold, regrouping" not in chat.said
    # an ally's "hit east in 1" still goes, ready or not
    t2 = team.Team(chat.say, chat.log)
    t2.heard(order("go", front="east", wait=60, said="@R hit east in 1"), 100)
    assert run_until(t2, chat, 100, 200, ready=False) == 160


def test_the_allies_fleet_is_read_by_owner_and_kind():
    seen = []
    answer = {"groups": [{"owner": "teal", "kind": "Wraith", "count": 14},
                         {"owner": "purple", "kind": "Scout", "count": 0}]}
    ears = team.ChatEars(chat_client(answer, seen), background=False)
    groups = ears.fleet_record(Image.new("RGB", (1920, 1080)))
    assert groups == [{"owner": "teal", "kind": "Wraith", "count": 14}]
    body = seen[0][2]
    assert "dropships" in body["system"] and ears.calls == 1


def test_the_targets_are_pointed_out_in_screen_pixels():
    seen = []
    answer = {"targets": [{"kind": "battlecruiser", "owner": "red",
                           "x": 640, "y": 240},
                          {"kind": "bunker", "owner": "red", "x": 2000, "y": 10},
                          {"kind": "bunker", "owner": "brown", "x": 600,
                           "y": 200}]}
    ears = team.ChatEars(chat_client(answer, seen), background=False)
    found = ears.find_targets(Image.new("RGB", (1920, 1080)))
    assert found == [{"kind": "battlecruiser", "x": 960.0, "y": 400.0}]
    assert "bunker" in seen[0][2]["system"]


def test_an_east_hit_always_goes_to_berlin_itself():
    """Trial 37 (the repository owner): east is Berlin itself, even after
    a hit stalled at Warsaw or Krakow."""
    from bot import trial

    class Stalled:
        front = (4400, 3200)                        # by Krakow

        def verdict(self):
            return ("stalled", {})
    m = trial.load_map()
    st = trial.State()
    assert trial.target_for_front(st, m, "east", Stalled()) == "Berlin 1000"
    assert trial.target_for_front(st, m, "east") == "Berlin 1000"
