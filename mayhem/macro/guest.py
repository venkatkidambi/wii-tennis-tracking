"""Private BF session. Only the toss helper processes images."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.deterministic import live as session
from mayhem.macro.motion import command
import rl1_vision

live,game = session.live,session.game
assert live.service=="dic" and live.swing=="macro"
origin = None


class ServeOnly:
    # BF creates a new view at the toss. No player tracker is instantiated.
    poses = ()
    kind = "abstain"
    ball = None

    def __call__(self,rgb,fid,ticks,vi):
        if game.prior==8 and game.served is not None and game.fire is None:
            if self.ball is None:
                self.ball = rl1_vision.create()
            self.vi = vi
            self.kind,self.q = self.ball(rgb,fid,ticks,vi)
            game.stats["toss_frames"] += 1


class Macro:
    # These per-point counters are for the existing score observer only.
    count = direct = native = samples = 0
    first_tick = None

    def step(self,_):
        global origin
        t = live.event.vi_info()[1]
        if origin is None:
            origin = t
        if self.first_tick is None:
            self.first_tick = t
        a = command(t-origin)
        self.samples += 1
        if any(a[:3]):
            self.native += 1
            game.commanded = True
            game.stats["native_commands"] += 1
        return a,None,None


def observe(p,vi):
    session.audit(p,vi)
    if p==10 and vi==game.entered:
        point = game.score.points[-1]
        del point["approaches"]
        point.update(samples=game.ctrl.samples,first_tick=game.ctrl.first_tick)
        assert point["samples"]==vi-point["live"] or point["served"]


def publish(path,row):
    if path==live.pending:
        s = row["stats"]
        assert s["native_polls"]==sum(p["samples"] for p in row["points"])
        # BF's generic view-call counters include no-op calls in this experiment.
        for key in ("vision","both","ball"):
            s.pop(key,None)
        row.update(origin=origin)
    session.log(path,row)


live.Scene = ServeOnly
live.policy = Macro
game.observe = observe
live.publish = publish
