"""Embedded experiments. RGB result cues are diagnostic only, after the policy stops."""
import csv
import hashlib
import os
from pathlib import Path
import resource
import sys
from time import perf_counter as now

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from rl2.environment import Tennis, WAIT, SWING
from rl2.state import phase, sample
from rl2.evidence import add, red_pixels

run = Path(os.environ["RL0_RUN"])
keys = os.environ["RL2_KEYS"].split(",")
sweep = os.environ["RL2_MODE"]=="sweep"


def table(name,columns):
    f = (run/(name+".csv")).open("x",newline="")
    writer = csv.writer(f,lineterminator="\n")
    writer.writerow(columns.split())
    return f,writer


async def trial(env,key,delay,kind):
    g = env._game
    t = now()
    obs = await env.reset(key)
    reset = now()-t
    episode = env.episode
    digest = hashlib.sha256()
    add(digest,obs)
    first = obs.delivery_vi
    trace = [(episode,0,first,obs.frame_id,"reset","",g.phase,*g.ball,0,"")]
    initial = digest.hexdigest()
    drain = False
    def record(f,issued,observation):
        age = f.delivery_vi-first
        if drain:
            q,p,r,red = sample(),phase(),0,red_pixels(f.rgb)
        else:
            add(digest,observation)
            q,p,r,red = g.ball,g.phase,g.reward,""
        trace.append((episode,age,f.delivery_vi,f.frame_id,issued[1],issued[2],p,*q,r,red))

    g.audit = record
    used = False
    while True:
        fire = obs.delivery_vi-first==delay
        if fire and used:
            raise AssertionError("repeated swing")
        used |= fire
        obs,reward,done = await env.step(SWING if fire else WAIT)
        if bool(reward)!=done:
            raise AssertionError("nonterminal reward")
        if done:
            break
    play = now()-t-reset
    length = obs.delivery_vi-first
    if length!=g.elapsed or len(trace)!=1+length or (delay>=0 and not used):
        raise AssertionError("unexpected terminal time")
    # Four quarantined post-terminal fields let the independent rendered
    # verdict arrive. No action or observation is exposed to the caller.
    drain = True
    await g.step(frames=4)
    g.audit = None
    events.writerows(trace)
    results.writerow((episode,key,kind,delay,first,length,reward,g.judge.reason,
        initial,digest.hexdigest(),reset*1000,play*1000,g.alignment_vis,g.shift,
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    rf.flush()
    ef.flush()
    return length,reward


async def check(env):
    for key in keys:
        length,_ = await trial(env,key,-1,"control")
        print("control",key,length,flush=True)
        wins,losses = [],[]
        for delay in range(length):
            _,reward = await trial(env,key,delay,"sweep")
            (wins if reward==1 else losses).append(delay)
            if delay%20==19:
                print("swept",key,delay,flush=True)
        # Replay after deliberately different prior actions, including boundaries.
        for delay in sorted({-1,0,length-1,*wins[:1],*wins[-1:],*losses[:1]},reverse=True):
            await trial(env,key,delay,"repeat")
        print("windows",key,wins,flush=True)
    ef.close()
    rf.close()


async def demo(env):
    for key in keys:
        for delay in (-1,14):
            obs = await env.reset(key)
            start = obs.delivery_vi
            while True:
                obs,reward,done = await env.step(SWING if obs.delivery_vi-start==delay else WAIT)
                if done:
                    print("episode",obs.episode,key,"delay",delay,"reward",reward,
                          "duration",obs.delivery_vi-start,flush=True)
                    break


if sweep:
    rf,results = table("trials","episode key kind delay start_vi length reward reason reset_digest "
                       "digest reset_ms play_ms alignment_vis id_shift peak_bytes")
    ef,events = table("events","episode t vi fid action sample phase hitter bounces collision x y z reward red")
Tennis().run(check if sweep else demo)
