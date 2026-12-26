"""Use the original restore, point referee, poll verifier and logging coroutine."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(os.environ["ROOT"])))
from mayhem.bf import native_guest as host
from mayhem.deterministic.motion import Response, BASE

original = host.point
sweep = host.sweep


async def trial(env,job,arm):
    g = env._game
    if job["stage"]=="screen":
        obs = await sweep.reset(env,job)
        ctrl = Response(arm)
        first = None
        outgoing = []
        while g.active:
            a,role,_ = ctrl.step(g.tracker)
            if role is not None:
                if first is None:
                    first = [g.elapsed,role]
                g.swung = True
            await sweep.send(a)
            if g.judge.contact and len(outgoing)<2:
                outgoing.append(g.ball[3:])
        assert host.tile.is_tiled()==1
        return dict(arm=arm,key=job["key"],first=first,vis=g.elapsed,result=g.judge.reason,
                    won=None,outgoing=outgoing,commands=ctrl.native,live=obs.delivery_vi)
    if job["stage"]=="serve":
        from mayhem.deterministic.service import serve_trial
        return await serve_trial(host,g,job,arm)
    ctrl = Response(arm)
    host.policy = lambda _: ctrl
    row = await original(env,job,arm)
    row.update(approaches=ctrl.count,native=ctrl.native,direct=ctrl.direct)
    assert ctrl.native+ctrl.direct==row["stats"]["gate"]
    return row


host.point = trial
