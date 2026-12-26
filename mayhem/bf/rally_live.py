"""Use the frozen service loop. Audit the visual rally count after commands."""
from collections import Counter
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import live
from mayhem.bf.rally import Rally


def new_point():
    stats = live.game.stats
    stats["seed_base"] = (int(os.environ["BF_SLOT"])+1)*1_000_000+len(live.game.history)*10_000
    stats["streams"] += 1
    return Rally(stats["seed_base"]+stats["streams"])


# Only the observer sees the actual incoming count. Read the previous decision
# before scoring this field, including the final command on point transition.
game = live.game
observe = game.observe


def audit(phase,vi):
    global start,prior,counts
    if phase==9 and vi==game.entered:
        start,prior,counts = vi,game.stats["incoming"],Counter()
    elif phase==9 or vi==game.entered:
        ctrl = game.ctrl
        actual = game.stats["incoming"]-prior
        if ctrl.mode:
            counts[ctrl.mode] += 1
            if ctrl.mode in ("scatter","late","wait"):
                if actual<=5:
                    counts["premature"] += 1
                if ctrl.mode in ("late","wait") and actual<=10:
                    counts["premature_timing"] += 1
        if phase==10:
            game.score.points[-1].update(live=start,visual=ctrl.approaches,incoming=actual,actions=counts)
    observe(phase,vi)


assert live.swing=="rapid" and live.service=="dic"
live.policy = new_point
live.swing = "rally"
game.observe = audit
