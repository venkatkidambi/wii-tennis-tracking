"""Freeze the seven decisions before the exhaustive timing sweep on each case."""
import csv
import gzip
import hashlib
import json
import os
from pathlib import Path
import resource
import time

from rl2.environment import WAIT, SWING
from rl2.evidence import add
from rl3.environment import Tennis
from rl5.policy import Policies


def start(tile):
    number = int(os.environ["RL3_BOOT"])
    boot = f"F{number}"
    home = Path(os.environ["RL3_HOME"])
    folder = home/"library"/boot
    manifest = json.loads((folder/"manifest.json").read_text())
    if (manifest["boot"],manifest["split"])!=(boot,"fresh"):
        raise ValueError("not a fresh boot")
    out = home/"results"/boot
    out.mkdir(parents=True,exist_ok=True)
    policies = Policies()

    async def evaluate(env):
        for index,key in enumerate(env._game.cases):
            path = out/(key+".csv")
            if path.exists():
                continue
            rules = policies.rules(number,index)
            delays = [-1]*len(rules)
            partial = out/(key+".partial")
            with partial.open("w",newline="") as f, gzip.open(out/(key+".csv.gz"),"wt",newline="") as vf:
                trials = csv.writer(f,lineterminator="\n")
                trials.writerow("kind delay reward length reason contact hitter x y z digest ms peak_bytes".split())
                vectors = csv.writer(vf,lineterminator="\n")
                vectors.writerow("age frame ticks source u v d du dv dd ddu ddv tracking uncertain searching valid wait swing".split())

                async def trial(kind,delay,checks=()):
                    t = time.perf_counter()
                    obs = await env.reset(key)
                    start = obs.delivery_vi
                    digest = hashlib.sha256()
                    add(digest,obs)
                    g = env._game
                    contact = []
                    def audit(frame,issued,vector):
                        add(digest,vector)
                        if not contact and g.judge.contact is not None:
                            b = g.ball
                            contact.extend((g.elapsed,g.judge.contact,b.x,b.y,b.z))
                    g.audit = audit
                    swung = False
                    while True:
                        age = obs.delivery_vi-start
                        if kind=="neutral":
                            # Continue Q probes on the no-swing path for diagnosis.
                            # A policy's first trigger is irrevocable.
                            for j,rule in enumerate(rules):
                                if j and delays[j]>=0:
                                    continue
                                trigger = policies.action(rule,age,obs.vector)
                                if delays[j]<0 and trigger:
                                    delays[j] = age
                            vectors.writerow((age,obs.frame_id,obs.xfb_ticks,obs.source,*obs.vector,*policies.q))
                        fire = age==delay
                        if checks and not swung:
                            actions = [policies.action(rules[j],age,obs.vector) for j in checks]
                            if any(a!=fire for a in actions):
                                raise RuntimeError("causal controller replay diverged")
                            fire = bool(actions[0])
                        swung |= fire
                        obs,r,done = await env.step(SWING if fire else WAIT)
                        if done:
                            break
                        if r:
                            raise RuntimeError("nonterminal reward")
                    g.audit = None
                    n = obs.delivery_vi-start
                    if (r not in (-1,1) or n!=g.elapsed or swung!=(delay>=0) or delay>=n
                            or tile.is_tiled()!=1 or (r==1 and not contact)):
                        raise RuntimeError("unexpected trial result or lost tile")
                    result = (r,n,g.judge.reason,*(contact or [-1,0,"","",""]),digest.hexdigest())
                    trials.writerow((kind,delay,*result,round((time.perf_counter()-t)*1000,2),
                                     resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
                    f.flush()
                    return result

                control = await trial("neutral",-1)
                assert control[0]==-1
                length = control[1]
                physical = {-1:control}
                for d in sorted(set(delays)-{-1}):
                    physical[d] = await trial("policy",d,[i for i,t in enumerate(delays) if t==d])
                # Save the decisions before using the sweeps. All remaining
                # starts have identical WAIT prefixes until the one SWING.
                (out/(key+".json")).write_text(json.dumps(dict(
                    rules=rules,delays=delays,rewards=[physical[d][0] for d in delays],
                    start_vi=env._game._saved_clock[0]+2))+"\n")
                for d in range(length):
                    if d not in physical:
                        await trial("sweep",d)
                repeat = await trial("repeat",delays[0],[i for i,d in enumerate(delays) if d==delays[0]])
                if repeat!=physical[delays[0]]:
                    raise RuntimeError("DQN repeat did not match")
            partial.replace(path)
            print("verified",key,length,"legal delays",flush=True)
    Tennis(folder,manifest).run(evaluate)
