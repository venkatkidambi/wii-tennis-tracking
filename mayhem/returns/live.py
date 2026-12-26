"""Reuse the frozen live adapter, including its separate native poll checks."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.deterministic import live as session
from mayhem.returns.motion import Return

live,game = session.live,session.game
apex = live.Apex
observe = game.observe


class Player(session.Player,Return):
    # Player.step wraps super().step with the existing command accounting.
    pass


def toss():
    # The local A command, not an opponent or score field, disarms reception.
    game.ctrl.own_toss = True
    return apex()


def log(p,vi):
    observe(p,vi)
    if p==10 and vi==game.entered:
        r = game.score.points[-1]
        assert r["served"]==game.ctrl.own_toss
        r.update(used=game.ctrl.used,fifth=None if game.ctrl.fifth is None else game.ctrl.fifth+1-r["live"])


live.Apex = toss
live.policy = lambda: Player(session.arm)
game.observe = log
if os.environ["RETURN_SOURCE"]=="1":
    from mayhem.returns import collect
