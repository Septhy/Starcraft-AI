"""The eye for the chat lines (eyes/chat): rows, names' colours, words.

Every picture here is drawn by the test: letters of dots in the colours
measured on the screen, each with the black shadow the game gives its
letters. No recording, no player's name and no chat of a game is in
them (the names and words below are made of the eight letters the dot
alphabet has).
"""
import io
import json
import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from eyes import chat

GROUND = (40, 70, 40)
# the game's colours for a player's name, and the two measured on the
# recorder's JPEG pictures (docs/eyes-notes.md)
GAME = {"brown": (112, 48, 20), "orange": (248, 140, 20),
        "teal": (44, 180, 148), "purple": (136, 64, 156),
        "red": (244, 4, 4), "blue": (12, 72, 204), "yellow": (252, 252, 56)}
RECORDED = {"brown": [(98, 66, 38), (100, 64, 45), (89, 65, 43)],
            "orange": [(215, 165, 82), (222, 184, 79)]}
WHITE, GREEN, WHISPER = (222, 222, 255), (70, 220, 80), (236, 244, 142)

DOTS = {
    "K": "#...# #..#. #.#.. ##... #.#.. #..#. #...#",
    "T": "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",
    "A": ".###. #...# #...# ##### #...# #...# #...#",
    "X": "#...# #...# .#.#. ..#.. .#.#. #...# #...#",
    "H": "#...# #...# #...# ##### #...# #...# #...#",
    "P": "####. #...# #...# ####. #.... #.... #....",
    "E": "##### #.... #.... ####. #.... #.... #####",
    "U": "#...# #...# #...# #...# #...# #...# .###.",
    ":": "..... ..#.. ..#.. ..... ..#.. ..#.. .....",
}


def write(picture, x, y, text, colour, dim=None):
    """Write `text` at x, y (the letters' top left) in dot letters two
    pixels to a dot, with the game's shadow; return the x after it. With
    `dim`, each stroke has that colour round its edge (the mixed edge a
    drawn letter has)."""
    d = ImageDraw.Draw(picture)
    for pass_ in ("shadow", "edge", "letter"):
        at = x
        for letter in text:
            if letter == " ":
                at += 8
                continue
            for r, dots in enumerate(DOTS[letter].split()):
                for c, dot in enumerate(dots):
                    if dot != "#":
                        continue
                    px, py = at + 2 * c, y + 2 * r
                    if pass_ == "shadow":
                        d.rectangle((px + 2, py + 2, px + 3, py + 3), fill=(0, 0, 0))
                    elif pass_ == "edge" and dim:
                        d.rectangle((px - 1, py - 1, px + 2, py + 2), fill=dim)
                    elif pass_ == "letter":
                        d.rectangle((px, py, px + 1, py + 1), fill=colour)
            at += 13
    return at


def chat_rows(rows, ground=GROUND, whole=False):
    """A picture of the chat area (or of the whole screen) with lines in
    it: `rows` maps a row (0 top to 7) to (name, its colour, words,
    their colour), or to (None, None, words, colour, x) for a line
    without a name, starting at x."""
    area = Image.new("RGB", (1300, 300), ground)
    for k, row in rows.items():
        y = chat.row_top(k) + 1
        if row[0] is None:
            write(area, row[4] if len(row) > 4 else chat.TEXT_LEFT, y, row[2], row[3])
            continue
        name, colour, words, said = row[:4]
        x = write(area, chat.TEXT_LEFT, y, name + ":", colour,
                  dim=row[4] if len(row) > 4 else None)
        write(area, x + 6, y, words, said)
    if not whole:
        return area
    screen = Image.new("RGB", (1920, 1080), ground)
    screen.paste(area, chat.AREA[:2])
    return screen


class Reader:
    """Stands in for the API client: answers from `answers` in turn (the
    last one again after that), raising one that is an error, and keeps
    what it was sent."""
    def __init__(self, *answers):
        self.answers, self.sent, self.messages = list(answers), [], self

    def create(self, **request):
        self.sent.append(request)
        answer = self.answers[min(len(self.sent), len(self.answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        stop = "end_turn"
        if isinstance(answer, str):
            stop, answer = answer, {}
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=json.dumps(answer))],
            stop_reason=stop,
            usage=SimpleNamespace(input_tokens=1000, output_tokens=100))


NOTHING = {"lines": [], "orders": []}
# drawn lines: a name in a player's colour, then words
BROWN = ("PATTAKA", GAME["brown"], "TAKE THE HAT", WHITE)
RED = ("HEKTA", GAME["red"], "UP AT THE HUT", WHITE)
TEAL = ("TAPPE", GAME["teal"], "HEAT THE PATH", GREEN)
SEASON = (None, None, "UP THE PEAK", GREEN, 292)    # a line that starts further in


def recorded(picture, quality=75):
    """The picture as the recorder keeps it: through JPEG."""
    out = io.BytesIO()
    picture.save(out, format="JPEG", quality=quality)
    return Image.open(io.BytesIO(out.getvalue())).convert("RGB")


def names(picture):
    return {r.k: r.name for r in chat.read(picture) if r.line}


def test_no_line_stands_in_an_empty_chat():
    assert names(chat_rows({})) == {}
    assert names(Image.new("RGB", (1920, 1080), GROUND)) == {}
    assert names(Image.new("RGB", (1300, 300), (0, 0, 0))) == {}


@pytest.mark.parametrize("colour", sorted(GAME))
def test_a_name_is_read_in_each_player_s_colour(colour):
    for k in (0, 3, 7):
        for said in (WHITE, GREEN):
            picture = chat_rows({k: ("PATTAKA", GAME[colour], "TAKE THE HAT", said)})
            assert names(picture) == {k: colour}, (colour, k, said)


def test_the_rows_are_found_on_a_picture_of_the_whole_screen():
    rows = {6: ("PATTAKA", GAME["brown"], "TAKE THE HAT", WHITE),
            7: ("HEKTA", GAME["orange"], "UP AT THE HUT", GREEN)}
    assert names(chat_rows(rows, whole=True)) == {6: "brown", 7: "orange"}
    row = chat.read(chat_rows(rows, whole=True))[6]
    assert row.x0 > chat.TEXT_LEFT + 80 and row.x1 > row.x0 + 100


def test_brown_and_orange_are_read_as_the_recorder_shows_them():
    for colour, seen in RECORDED.items():
        for rgb in seen:
            picture = chat_rows({7: ("PATTAKA", rgb, "TAKE THE HAT", (215, 215, 230))})
            assert names(picture) == {7: colour}, rgb
    # and through JPEG itself, which washes the colour of thin strokes out
    for colour in ("brown", "orange"):
        for quality in (75, 90):
            picture = recorded(chat_rows(
                {7: ("PATTAKA", GAME[colour], "TAKE THE HAT", WHITE)}), quality)
            assert names(picture) == {7: colour}, (colour, quality)


def test_the_dim_edge_of_an_orange_name_does_not_make_it_brown():
    # half as bright, an orange stroke's edge is "brown" by its colour
    # alone; the name is read from the strokes' middles
    picture = chat_rows({7: ("PATTAKA", GAME["orange"], "TAKE THE HAT", GREEN,
                             (124, 70, 10))})
    assert names(picture) == {7: "orange"}


def test_a_line_without_a_name_is_known_as_one():
    picture = chat_rows({2: (None, None, "HEAT UP THE PATH AT THE HUT", WHITE),
                         3: (None, None, "HEAT UP THE PATH AT THE HUT", GREEN),
                         4: (None, None, "PAT AT THE HUT", WHISPER),
                         7: (None, None, "UP THE PEAK", GREEN, 292)})
    # (a line that starts further in, like the scenario's season: the
    # eye does not say what stands before it)
    assert names(picture) == {2: chat.NO_NAME, 3: chat.NO_NAME,
                              4: chat.NO_NAME, 7: None}


def scene(picture, colour, boxes, seed=5):
    """Scatter small bright things with dark edges below and right of
    them over parts of the picture: the scene behind the chat (men's
    shoulder pads, the edges of buildings)."""
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(picture)
    for x0, y0, x1, y1, n in boxes:
        for _ in range(n):
            x, y = int(rng.integers(x0, x1)), int(rng.integers(y0, y1))
            w, h = int(rng.integers(3, 9)), int(rng.integers(3, 9))
            d.rectangle((x + 2, y + 2, x + w + 2, y + h + 2), fill=(5, 5, 5))
            d.rectangle((x, y, x + w, y + h), fill=colour)
    return picture


def test_the_scene_behind_is_not_a_name():
    top = chat.row_top(7)
    # a line that starts further in, and orange things all over the
    # ground left of it: no name
    picture = chat_rows({7: (None, None, "UP THE PEAK", WHITE, 292)})
    scene(picture, GAME["orange"], [(20, top - 30, 280, top + 45, 60)])
    assert names(picture)[7] is None
    # brown ground under and round the same line: no name
    picture = chat_rows({7: (None, None, "UP THE PEAK", WHITE, 292)})
    scene(picture, GAME["brown"], [(20, top - 30, 280, top + 45, 80)])
    assert names(picture)[7] is None
    # orange things over nothing at all: no line and no name
    picture = scene(chat_rows({}), GAME["orange"], [(0, 0, 1300, 300, 500)])
    assert [r.name for r in chat.read(picture) if r.name in chat.PLAYERS] == []
    # a brown name with orange things lying over and round it: the eye
    # does not call it orange (it may call it brown, or be unsure)
    picture = chat_rows({7: ("PATTAKA", GAME["brown"], "TAKE THE HAT", WHITE)})
    scene(picture, GAME["orange"], [(20, top - 12, 130, top + 30, 14)], seed=3)
    assert names(picture)[7] in ("brown", None)


def test_a_name_must_reach_from_the_edge_to_the_words():
    y = chat.row_top(7) + 1
    # one coloured word at the edge and the words far from it
    picture = chat_rows({})
    write(picture, chat.TEXT_LEFT, y, "PAT", GAME["teal"])
    write(picture, 292, y, "UP THE PEAK", WHITE)
    assert names(picture) == {7: None}
    # a coloured word that starts away from the edge
    picture = chat_rows({})
    x = write(picture, 80, y, "PATTAKA:", GAME["teal"])
    write(picture, x + 6, y, "UP THE PEAK", WHITE)
    assert names(picture) == {7: None}
    # a name in two colours
    picture = chat_rows({})
    x = write(picture, chat.TEXT_LEFT, y, "PATT", GAME["teal"])
    x = write(picture, x, y, "AKA:", GAME["purple"])
    write(picture, x + 6, y, "UP THE PEAK", WHITE)
    assert names(picture) == {7: None}


def test_the_same_words_are_known_again_and_other_words_are_not():
    def words(rows, k, ground=GROUND):
        return chat.read(chat_rows(rows, ground))[k].words
    line = ("PATTAKA", GAME["brown"], "TAKE THE HAT UP", WHITE)
    here = words({7: line}, 7)
    assert chat.same(here, words({7: line}, 7))
    assert chat.same(here, words({6: line}, 6))             # a row higher
    assert chat.same(here, words({7: line}, 7, (90, 60, 30)))   # other ground
    assert chat.same(here, chat.read(recorded(chat_rows({6: line})))[6].words)
    # other words, the same words from a name of another length, and a
    # line whose second half differs
    assert not chat.same(here, words({7: ("PATTAKA", GAME["brown"],
                                          "HEAT THE PEAK", WHITE)}, 7))
    assert not chat.same(here, words({7: ("PAT", GAME["brown"],
                                          "TAKE THE HAT UP", WHITE)}, 7))
    assert not chat.same(here, words({7: ("PATTAKA", GAME["brown"],
                                          "TAKE THE PEAK", WHITE)}, 7))
    assert not chat.same(here, frozenset()) and not chat.same(frozenset(), frozenset())
    # (lines a letter or two apart are "the same" to the eye: the reader
    # tells them apart by each being one line on the screen, bot/team)
    assert chat.alike(here, words({7: ("PATTAKA", GAME["brown"],
                                       "TAKE THE HUT UP", WHITE)}, 7)) > chat.SAME


def test_marks_are_letters_pixels_by_their_shadow():
    a = np.zeros((20, 20, 3), dtype=np.int32)
    a[...] = 120                                    # bright ground, no shadow
    assert not chat.marks(a).any()
    a[5, 5] = (222, 222, 255)
    a[7, 7] = (8, 6, 4)
    m = chat.marks(a)
    assert m[5, 5] and m.sum() == 1
