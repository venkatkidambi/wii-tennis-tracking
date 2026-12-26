"""Session-local adapter for the unchanged BF league, DIC serve and save checks."""
import os
from pathlib import Path
import sys
from time import monotonic

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import live
from mayhem.deterministic.motion import Response
from rl0.environment import _BUTTONS, _polled, _write

assert live.service=="dic" and live.policy is live.Rapid
game = live.game
controller = live.controller
arm = os.environ["DET_MODE"]
observe = game.observe
publish = live.publish


def write(a):
    if len(a)==3:
        return _write(a)
    controller.set_wiimote_buttons(0,_BUTTONS)
    controller.set_wiimote_pointer(0,0.,0.)
    controller.set_wiimote_swing(0,*a)


def polled(a):
    if len(a)==3:
        return _polled(a)
    actual = controller.get_wiimote_swing(0)
    assert len(actual)==7 and all(abs(x-y)<.00001 for x,y in zip(a,actual))
    assert not any(controller.get_wiimote_buttons(0).values())
    assert controller.get_wiimote_pointer(0)==(0.,0.)
    game.stats["native_polls"] += 1
    game.stats["native_verified"] += int(any(a[:3]))


class Player(Response):
    def step(self,scene):
        a,role,i = super().step(scene)
        if len(a)==7:
            if role is not None:
                game.commanded = True
                game.stats["native_commands"] += 1
                game.stats["native_target"+str(role)] += 1
            # Native targets are verified at poll above. BF's directional
            # index is reserved for its exact direct-acceleration ADC check.
            return a,role,None
        return a,role,i


def audit(p,vi):
    global start,served,first,received
    observe(p,vi)
    if p==9:
        if vi==game.entered:
            start = vi
            served = game.served is not None
            assert served==(live.sample().hitter in live.near)
            first = None if served else game.judge
            received = False
        received |= bool(game.opponent)
    if p==10 and vi==game.entered:
        point = game.score.points[-1]
        point.update(live=start,served=served,unreturned=bool(served and not received and point["won"]),
                     opening=first.reason if first else None,approaches=game.ctrl.count,
                     native=game.ctrl.native,direct=game.ctrl.direct)


def log(path,row):
    if path==live.pending:
        s = row["stats"]
        assert s["native_commands"]==s["native_verified"]==sum(p["native"] for p in row["points"])
        assert s["commands"]==sum(p["direct"] for p in row["points"])
        row["wall_to_finish"] = monotonic()-float(os.environ["DET_START"])
    elif path==live.status:
        s = row["stats"] = dict(row["stats"])
        s["commands"] = s.get("commands",0)+s.get("native_commands",0)
    publish(path,row)


live.swing = arm
live.policy = lambda: Player(arm)
live._write,live._polled = write,polled
game.observe = audit
live.publish = log
