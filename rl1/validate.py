"""Embedded test only. Save predictions and independent references to separate files."""
import csv
import hashlib
import os
import resource
import sys
import time

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root, root+"/build/rl1"]
from rl1.environment import Tennis, RGB, SWING, RETURN
from dolphin import event
from ground_truth import reference

folder = os.environ["RL0_RUN"]
clock = time.perf_counter_ns
horizon = 240
starts = (20, 17, 22, 25, 22, 20, 25, 17)


def table(name, columns):
    f = open(folder+"/"+name+".csv", "x", newline="")
    out = csv.writer(f, lineterminator="\n")
    out.writerow(columns.split())
    return f, out


trace, writer = table("observations", "episode wait fid ticks source_vi delivery_vi source "
                      "u v d du dv dd ddu ddv tracking uncertain searching valid sha256")
truth, ref = table("reference", "episode vi ok x y z " + " ".join(
    f"{prefix}{i}" for prefix,n in (("v",12),("p",16)) for i in range(n))+
    " left top width height near far")
bench, perf = table("timing", "episode mode count wall_ms cpu_ms peak_rss_bytes")
cost, times = table("vision", "episode fid source ns")


def sample():
    # Independent VI listener. One shared pre-save VI, then restored fields.
    episode = env.episode
    if episode > 4:
        return
    vi, _ = event.vi_info()
    if (episode == 0 and vi in (3307,3308)) or (episode and 3308 <= vi <= 3307+horizon):
        reference.sample(vi)
        ref.writerow((episode,*reference.samples.pop()))


class Test(Tennis):
    mode = "check"

    def _observe(self, frame, issued, polled):
        if self.mode == "rgb":
            return
        start = clock()
        super()._observe(frame, issued, polled)
        ns = clock()-start
        obs = self._latest
        if self.mode == "check":
            writer.writerow((obs.episode,starts[obs.episode-1],*obs[1:6],*obs.vector,
                             hashlib.sha256(frame.rgb).hexdigest()))
        else:
            self.costs.append((obs.episode,obs.frame_id,obs.source,ns))


async def run(env):
    # The same game controls are used with and without observation processing.
    for i,mode in enumerate(["check"]*len(starts)+["rgb","vision","vision","rgb","rgb","vision"]):
        wait = starts[i] if mode=="check" else 20
        env.mode = mode
        env.costs = []
        api = RGB if mode=="rgb" else Tennis
        first = await api.reset(env)
        if mode!="rgb" and (first.source!="abstain" or first.vector[10]!=1):
            raise AssertionError("initializer retained prior episode state")
        begin = clock()
        cpu = time.process_time_ns()
        await api.step(env,frames=wait)
        await api.step(env,SWING)
        await api.step(env,frames=108-wait-13)
        for _ in range(4):
            await api.step(env,RETURN)
            await api.step(env,frames=18)
        last = await api.step(env,frames=horizon-228)
        elapsed, used = clock()-begin, time.process_time_ns()-cpu
        if last.frame_id-first.frame_id!=horizon or last.delivery_vi-first.delivery_vi!=horizon:
            raise AssertionError("incorrect VI count")
        if mode!="check":
            perf.writerow((env.episode,mode,horizon,elapsed/1e6,used/1e6,
                           resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
            times.writerows(env.costs)
        trace.flush()
        truth.flush()
        print("episode",env.episode,mode,wait,"VIs",horizon,flush=True)
    for f in (trace,truth,bench,cost):
        f.close()


env = Test()
env.run(run)
event.on_frameadvance(sample)
