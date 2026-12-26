"""Play the preselected table with the existing point, serve and score loop."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
root = Path(os.environ["ROOT"])
sys.path.insert(0,str(root))
from mayhem.bf import live
from mayhem.bf.direction import Direction
from mayhem.bf.serve import Apex

assert live.service=="dic" and live.policy is live.Rapid
table = json.loads((root/"mayhem/bf/results/sweep/selection.json").read_text())
settings = {k:tuple(v) if v else None for k,v in table.items()}


def new_point():
    return Direction(**settings)


def own_toss():
    # Our scripted A press rules out a reception on this point.
    live.game.ctrl.receive = None
    return Apex()


game = live.game
observe = game.observe
first = None


def audit(p,vi):
    global first,start
    observe(p,vi)
    if p==9 and vi==game.entered:
        start = vi
        first = game.judge if game.served is None else None
    if p==10 and vi==game.entered:
        game.score.points[-1].update(live=start,reception=first.reason if first else None)


live.policy = new_point
if settings["receive"]:
    live.Apex = own_toss
live.swing = "selected"
game.observe = audit
