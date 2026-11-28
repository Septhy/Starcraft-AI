"""One lock for every screen capture in the program.

The bot's own looks and the screen recording run in two threads, each
with its own grabber. Captures sometimes come back black (trial 69: 63 of
861 recorded pictures, five times the share of the games before, in the
game in which the bot took the most looks of its own), and a black look
at the command card was read as "nothing selected". Whatever the cause,
two captures never run at the same moment now.
"""
import threading

LOCK = threading.Lock()
