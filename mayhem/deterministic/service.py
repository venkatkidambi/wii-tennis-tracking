"""Causal toss qualification and isolated first-reply observer."""
from math import dist
from mayhem.bf.serve import Apex

# Offset zero denotes the unchanged Apex dispatch. The other arms require
# a stable DIC forecast before dispatch, even when the target is early.
SERVES = {"reference":(0,"base")}
SERVES.update({f"{wave}{t}":(t,wave) for wave in ("base","flipX","flipY","short","soft")
               for t in range(29,34)})


def samples(base,rest,wave):
    if wave=="short":
        return base[:8]+(rest,)*(len(base)-8)
    x,y,z = {"base":(1,1,1),"flipX":(-1,1,1),"flipY":(1,-1,1),"soft":(.75,.75,.75)}[wave]
    return tuple((x*a,y*b,8+z*(c-8)) for a,b,c in base)


class Dispatch:
    def __init__(self,offset):
        self.offset = offset
        self.forecast = Apex()
        self.lead = None

    def step(self,scene,age):
        ready = self.forecast.step(scene)
        if not self.offset:
            self.lead = self.forecast.lead
            return ready
        f = self.forecast.forecasts
        if len(f)==3 and max(f)-min(f)<=3:
            # A latched Apex has stopped updating its forecasts. Continue
            # counting fields against its predicted minimum in image v.
            lead = sum(f)/3-scene.vi
            if self.offset<=age<=33 and 5<=lead<=14:
                self.lead = lead
                return True
        return False


async def serve_trial(h,g,job,arm):
    folder,m = h.sweep.library(job["boot"])
    g._saved_clock,g._snapshot = h.load(folder,m["tosses"][job["side"]])
    toss = g._saved_clock[0]-8
    g.preparing = True
    obs = await h.Vision.reset(g)
    g.preparing = False
    g.prefix.clear()
    assert obs.delivery_vi==toss+10
    offset,wave = SERVES[arm]
    trigger = Dispatch(offset)
    row = dict(arm=arm,key=job["key"],result="abstain",won=None,vis=0)
    while not trigger.step(g.tracker,obs.delivery_vi-toss):
        if obs.delivery_vi>=toss+33:
            return row
        obs = await g.step()
    delay = obs.delivery_vi-toss
    row.update(delay=delay,lead=trigger.lead,result="no_launch")
    before = h.score()
    motion = samples(h.rgb._SWING,h.rgb._REST,wave)
    flight = []
    for i in range(240):
        await h.sweep.send(motion[i] if i<len(motion) else h.rgb._REST)
        vi = h.event.vi_info()[0]
        assert vi==toss+delay+i+1
        p = h.phase()
        if p==8 and not flight:
            if i>=50:
                break
            continue
        assert p in (9,10)
        q = h.sample()
        if p==10:
            win,after = h.winner(before)
            row.update(result="unreturned" if win else "fault",won=win,after=after)
            break
        if q.hitter not in h.near:
            row.update(result="reply",reply=vi,reply_xyz=q[3:])
            break
        if len(flight)<4:
            flight.append(q[3:])
            if len(flight)==1:
                row.update(live=vi,origin=q[3:])
            if len(flight)==4:
                row.update(speed=dist(flight[0],flight[3])/3,xyz3=flight[3])
        if q.bounces and "bounce" not in row:
            row["bounce"] = q[3:]
    else:
        row["result"] = "timeout"
    assert h.tile.is_tiled()==1
    row.update(vis=vi-toss,before=before)
    return row
