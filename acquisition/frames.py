"""Felk M2 RGB handoff. No controller, game state, tracker or display."""
from collections import deque
from dolphin import event

recent = deque(maxlen=8)


def listen(callback):
    event.on_framedrawn_with_info(callback)


def advance(now):
    vi, ticks = event.vi_info()
    recent.append((vi, ticks, now))
    return vi


def source(w, h, rgb, ticks):
    # One VI behind. The CPU may run a few cycles past the scheduled XFB tick.
    if ((w,h)!=(640,456) or len(rgb)!=640*456*3 or len(recent)<2
            or recent[-2][0]+1!=recent[-1][0] or not 0<=recent[-2][1]-ticks<10000):
        return None
    vi, _, origin = recent[-2]
    return vi, recent[-1][0], origin
