"""Run causal controllers before searching for an oracle witness for each state."""
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
from time import perf_counter as now

sys.dont_write_bytecode = True
root = os.environ["ROOT"]
sys.path[:0] = [root,root+"/build/rl1"]
from rl2.environment import WAIT, SWING
from rl2.evidence import add
from rl3.environment import Tennis
from rl3.controllers import act, random_delay, FIXED, HEIGHTS, DRAWS, SEED

home = Path(os.environ["RL3_HOME"])
split = os.environ["RL3_SPLIT"]
number = int(os.environ["RL3_BOOT"])
boot = split[0].upper()+str(number)
folder = home/"library"/boot
manifest = json.loads((folder/"manifest.json").read_text())
if (manifest["boot"],manifest["split"])!=(boot,split):
    raise ValueError("wrong boot group")
out = Path(os.environ["RL0_RUN"])
config = None
if split!="train":
    config = json.loads((home/"frozen.json").read_text())
    for path,expected in config["sources"].items():
        if hashlib.sha256(Path(root,path).read_bytes()).hexdigest()!=expected:
            raise RuntimeError("source changed after freeze: "+path)


def rules(index):
    fixed = FIXED if config is None else [config["fixed"]]
    heights = HEIGHTS if config is None else [config["vision"]]
    seed = SEED+100000*("train","validation","held").index(split)+1000*number+DRAWS*index
    return ([("fixed",p) for p in fixed]+[("vision",p) for p in heights]+
            [("random",random_delay(seed+j)) for j in range(DRAWS)])


async def trial(env,key,kind,delay,decisions=None,checks=()):
    t = now()
    obs = await env.reset(key)
    reset = now()-t
    start = obs.delivery_vi
    digest = hashlib.sha256()
    add(digest,obs)
    first = digest.hexdigest()
    g = env._game
    g.audit = lambda f,issued,o: add(digest,o)
    used = False
    while True:
        age = obs.delivery_vi-start
        if decisions is not None:
            # Score each rule incrementally on its identical pre-action history.
            vectors.writerow((key,age,obs.frame_id,obs.xfb_ticks,*obs.vector))
            for rule in decisions:
                if rule[2] is None and act(*rule[:2],age,obs.vector):
                    rule[2] = age
        fire = age==delay
        if checks and not used:
            # Recompute online on the fresh restore, including every WAIT.
            actions = [act(a,b,age,obs.vector) for a,b in checks]
            if any(x!=fire for x in actions):
                raise RuntimeError("controller replay diverged")
            fire = bool(actions[0])
        used |= fire
        obs,reward,done = await env.step(SWING if fire else WAIT)
        if done:
            break
    play = now()-t-reset
    g.audit = None
    length = obs.delivery_vi-start
    if (used!=(delay>=0) or length!=g.elapsed or reward not in (-1,1)
            or (delay>=0 and length<=delay)):
        raise RuntimeError("incorrect action or terminal VI")
    episodes.writerow((key,kind,delay,start,length,reward,g.judge.reason,first,
                       digest.hexdigest(),round(reset*1000,4),round(play*1000,4),
                       resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    ef.flush()
    return reward,length


async def evaluate(env):
    for i,key in enumerate(env._game.cases):
        decisions = [[a,b,None] for a,b in rules(i)]
        control,length = await trial(env,key,"control",-1,decisions)
        if control!=-1:
            raise RuntimeError("unexpected no-swing success")
        # An identical action sequence needs only one physical replay.
        outcomes = {-1:control}
        for delay in sorted({d for _,_,d in decisions if d is not None}):
            checks = [(a,b) for a,b,d in decisions if d==delay]
            outcomes[delay],_ = await trial(env,key,"controller",delay,checks=checks)
        for j,(a,b,d) in enumerate(decisions):
            delay = -1 if d is None else d
            scores.writerow((key,j,a,b,delay,outcomes[delay]))
        sf.flush()
        vf.flush()
        # One success establishes the binary maximum. A negative requires
        # every legal start including those not selected by any controller.
        for d in (*range(0,length,6),*range(length)):
            if 1 in outcomes.values():
                break
            if d not in outcomes:
                outcomes[d],_ = await trial(env,key,"oracle",d)
        witness = next((d for d,r in outcomes.items() if r==1),-1)
        if witness<0 and len(outcomes)!=length+1:
            raise RuntimeError("incomplete timing search")
        repeat = witness if witness>=0 else 0
        await trial(env,key,"repeat",repeat)
        print("completed",key,len(outcomes)+1,flush=True)
    ef.close()
    vf.close()
    sf.close()
    print("evaluated",boot,len(env._game.cases),flush=True)


def table(name,columns):
    f = (out/(name+".csv")).open("x",newline="")
    w = csv.writer(f,lineterminator="\n")
    w.writerow(columns.split())
    return f,w


(out/"manifest.json").write_bytes((folder/"manifest.json").read_bytes())
if config is not None:
    (out/"frozen.json").write_bytes((home/"frozen.json").read_bytes())
ef,episodes = table("episodes","key kind delay start_vi length reward reason reset_digest digest reset_ms play_ms peak_bytes")
vf,vectors = table("vectors","key age frame ticks "+" ".join("q"+str(i) for i in range(12)))
sf,scores = table("scores","key index controller parameter delay reward")
Tennis(folder,manifest).run(evaluate)
