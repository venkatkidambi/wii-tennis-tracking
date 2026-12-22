"""Run under Felk. Numerical traces only. No game memory or tracker observations."""
import csv
import hashlib
import os
import resource
import sys
import time

sys.dont_write_bytecode = True
sys.path[:0] = [os.environ["ROOT"],os.environ["RL0_RUN"]]
import rl0_tracker
from rl0.environment import Tennis, NEUTRAL, SWING, RETURN
from acquisition.frames import recent

run = os.environ["RL0_RUN"]
clock = time.perf_counter
trace = open(run+"/frames.csv","x",newline="")
writer = csv.writer(trace,lineterminator="\n")
writer.writerow(("episode fid xfb_ticks source_vi delivery_vi issued_vi action sample ax ay az "
                 "source_cpu delivery_cpu sha256").split())
checking = True


def inspect(obs,issued,polled):
    if checking:
        stamp = issued[:3] if issued else ("","reset","")
        writer.writerow((*obs[:-1],*stamp,*polled,recent[-2][1],recent[-1][1],
                         hashlib.sha256(obs.rgb).hexdigest()))


def save(name,header,rows):
    with open(run+"/"+name,"x",newline="") as f:
        out = csv.writer(f,lineterminator="\n")
        out.writerow(header.split())
        out.writerows(rows)


async def validate(env):
    global checking
    timings = []
    # Revisit the same trajectory after a missed serve, a reset at the end of
    # the waveform, and different length episodes. Validate all intermediate VIs.
    trials = ("rally","rest","rally","short","rally","rally","rest","rally",
              "short","rally","rally","rally","one","one","one","batch","batch","batch")
    for i,kind in enumerate(trials,1):
        checking = kind not in ("one","batch")
        start = clock()
        obs = await env.reset()
        elapsed = clock()-start
        if obs.episode!=i or len(recent)!=3:
            raise AssertionError("episode state leak")
        # A reused tracker rejects the rewound ID. A fresh one accepts it
        # unseeded, then rejects a duplicate without needing a click or GUI.
        frame = (obs.rgb,obs.frame_id,obs.xfb_ticks,obs.source_vi)
        if env.tracker(*frame)[:2]!=("idle","abstain") or env.tracker(*frame) is not None:
            raise AssertionError("tracker stream did not reset")
        del frame
        timings.append((i,kind,"reset",0,elapsed*1000,env.alignment_vis,env.load_ms))
        if kind=="rally":
            commands = ((NEUTRAL,20),(SWING,13),(NEUTRAL,75),(RETURN,12),(NEUTRAL,40))
        elif kind=="rest":
            commands = ((NEUTRAL,97),)
        elif kind=="short":
            commands = ((NEUTRAL,17),(SWING,13))
        elif kind=="one":
            commands = ((NEUTRAL,1),)*240
        else:
            commands = ((NEUTRAL,240),)
        for action,n in commands:
            last_vi,last_id = obs.delivery_vi,obs.frame_id
            start = clock()
            obs = await env.step(action,n if action==NEUTRAL else None)
            elapsed = clock()-start
            if (obs.delivery_vi!=last_vi+n or obs.frame_id!=last_id+n or
                    obs.source_vi!=obs.delivery_vi-1 or obs.episode!=i):
                raise AssertionError("incorrect step boundary")
            timings.append((i,kind,action,n,elapsed*1000,"",""))
        trace.flush()
        print("episode",i,kind,"last",obs.frame_id,"alignment",env.alignment_vis,flush=True)
    trace.close()
    save("timings.csv","episode kind action frames ms wait_vis load_ms",timings)
    save("run.csv","machine snapshot_bytes peak_rss_bytes",[
        (os.uname().machine,env.snapshot_bytes,resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)])


Tennis(tracker_factory=rl0_tracker.create,audit=inspect).run(validate)
