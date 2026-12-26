"""Capture a complete causal toss from two fields before scripted A."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.returns import live
from mayhem.returns import collect as log

# The reception experiment is already complete. Keep only late starts.
log.receives = 8


def before_toss(now):
    game = log.game
    if game.score is not None and game.prior==8:
        age = log.event.vi_info()[0]-game.entered
        if age==(4 if len(game.score.games)==1 else 208):
            log.pending = log.event.vi_info(),log.savestate.save_to_bytes()
    log.advance(now)


log.live.frames.advance = before_toss

from mayhem.returns.trace import Traced


class Player(live.session.Player,Traced):
    pass


def record(p,vi):
    log.audit(p,vi)
    if p==10 and vi==log.game.entered:
        ctrl = log.game.ctrl
        log.game.score.points[-1].update(digest=ctrl.digest.hexdigest(),prefix=ctrl.prefix)


log.live.policy = lambda: Player(live.session.arm)
log.game.observe = record
