"""Collect opponent serves in fresh profiles with the unchanged Rapid policy."""
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import live
from dolphin import event, savestate
from rl2.state import store, sample, phase


game = live.game
advance = live.frames.advance
observe = game.observe
assert live.service=="dic" and live.policy is live.Rapid and live.limit==1
journal = (live.out/"receptions.jsonl").open("x",buffering=1)
record = referee = None
count = 0


def checkpoint(now):
    global count, record
    vi = event.vi_info()[0]
    if (game.score is not None and len(game.score.games)==1 and game.prior==8
            and vi-game.entered==4 and count<6):
        assert record is None and phase()==8 and game.served is None
        count += 1
        key = f"{live.who}-{count}"
        state = store(live.out,key,event.vi_info(),savestate.save_to_bytes())
        record = dict(key=key,state=state,starts=[])
    advance(now)


def audit(p,vi):
    global record, referee
    observe(p,vi)
    if record is None:
        return
    if referee is None:
        assert p==9 and vi==game.entered and game.served is None and game.judge
        referee = game.judge
        record.update(live=vi,entry=sample())
    if referee.reason:
        record.update(result=referee.reason,vis=vi-record["live"])
        print(json.dumps(record,separators=(",",":")),file=journal)
        print("BF reception",record["key"],referee.reason,flush=True)
        record = referee = None


class AuditRapid(live.Rapid):
    def step(self,scene):
        a,role,sign = super().step(scene)
        if referee is not None and role is not None:
            record["starts"].append([event.vi_info()[0]-record["live"],role])
        return a,role,sign


live.policy = AuditRapid
live.frames.advance = checkpoint
game.observe = audit
