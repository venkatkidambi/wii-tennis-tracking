"""The benchmark stops on the first verified saved Pro score."""
import os
from pathlib import Path
import sys
from time import monotonic

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.returns import live as session

game = session.game
live = session.live
assert live.swing=="cycle5" and live.service=="dic" and os.environ["RETURN_SOURCE"]=="0"
commit = game.commit


def score(skill):
    n = len(game.history)
    commit(skill)
    if len(game.history)==n:
        return
    row = game.history[-1]
    assert row["after"]==skill and abs(row["saved_skill"]-skill)<1
    elapsed = monotonic()-float(os.environ["DET_START"])
    eligible = skill>1000 and row["saved_skill"]>1000
    live.publish(live.out/"progress.json",dict(number=row["number"],skill=skill,
                 saved=row["saved_skill"],elapsed=elapsed,pro=eligible))
    with (live.out/"timing.csv").open("a") as f:
        print(row["number"],round(elapsed,5),skill,sep=",",file=f,flush=True)
    if eligible:
        game.stop("RL0_COMPLETE PRO")


game.commit = score
