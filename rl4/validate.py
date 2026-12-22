"""Validate one native actor or replay the selected policy in a fresh guest."""
import argparse
import csv
import hashlib
from pathlib import Path
from rl4.pool import Worker,close
from rl4.common import POLICY, library
from rl4.checkpoint import State


def smoke(w):
    digests = []
    for i,seed in enumerate((7109,23,7109)):
        w.send(i,0,True,0,1,seed,1,POLICY())
        r = w.result()
        digest = hashlib.sha256(bytes(w.trace)[:48*(r[1]+1)]).hexdigest()
        print(r,digest,flush=True)
        digests.append((r[1:5],digest))
        if r[5]!=1:
            raise RuntimeError("worker not tiled")
    assert digests[0]==digests[2] and digests[1]!=digests[0]


def verify_best(w,folder):
    state = State.load(folder/"best.ckpt")
    measured = {}
    for i,(_,key) in enumerate(library()[1][32:],32):
        w.send(i,i,False,0,0,state.seed+i,state.model.updates,state.model.policy)
        r = w.result()
        if r[5]!=1 or r[6]!=-1:
            raise RuntimeError("invalid greedy validation episode")
        measured[key] = r[1:5]
        print(f"validation {len(measured):2}/16 {key} delay {r[2]} reward {r[3]:+d} VI {r[4]}",flush=True)
    # Read the original outcomes only after every new decision has been made.
    with (folder/"episodes.csv").open() as f:
        expected = {r["key"]:tuple(int(r[k]) for k in ("decisions","delay","reward","vis"))
                    for r in csv.DictReader(f)
                    if r["phase"]=="val" and int(r["episode"])==state.episodes}
    if measured!=expected or sum(r[2]==1 for r in measured.values())!=state.best:
        raise RuntimeError("best checkpoint replay mismatch")
    print(f"RL4_BEST_PASS episode {state.episodes} success {state.best}/16",flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--best",type=Path,metavar="RUN_DIRECTORY")
    args = parser.parse_args()
    w = Worker(0)
    print("Starting worker 1",w.path,flush=True)
    try:
        w.ready()
        if args.best:
            verify_best(w,args.best)
        else:
            smoke(w)
    finally:
        ok = close([w])
    if not ok:
        raise RuntimeError("unclean worker exit")
    print("RL4_ACTOR_PASS")
