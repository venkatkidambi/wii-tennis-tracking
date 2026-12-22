"""Grade open-loop probes from a separate process, without using referee fields."""
from collections import Counter
from itertools import groupby
from pathlib import Path
import sys

from report import read, require
from evidence import delays


def decide(rows):
    # First opposing racket reversal before the wall, or point graphic.
    # Never use the episode terminal index to select an observation.
    z = [float(r["z"]) for r in rows]
    for i,r in enumerate(rows):
        if int(r["red"])>=75:
            return -1,i,"graphic"
        if 0<i<len(rows)-1 and -190<z[i]<0 and z[i-1]>z[i]<z[i+1]:
            return 1,i,"reply"
    return None,None,"unresolved"


def landing_evidence(rows):
    # Post-hoc context for the reply test. A point graphic alone does not
    # say which side failed. Report elapsed VIs without relabeling trials.
    y = [float(r["y"]) for r in rows]
    cue = next((i for i,r in enumerate(rows) if int(r["red"])>=75),None)
    for i in range(1,len(rows)-1):
        if cue is not None and i>=cue:
            break
        if y[i-1]>y[i]<y[i+1] and y[i]<4 and float(rows[i]["z"])<0:
            return i,cue-i if cue is not None else "no_graphic"
    return None,None


def key(r):
    return r["key"],int(r["delay"])


def check(folder,sweeps):
    trials = {key(r):r for path in sweeps for r in read(path,"trials") if r["kind"]!="repeat"}
    verdicts = Counter()
    seen = set()
    exact = 0
    print("case delay terminal_VI reward evidence evidence_VI matching_observations "
          "far_landing_VI landing_to_graphic_VIs")
    for case,group in groupby(read(folder,"extended"),key):
        rows = list(group)
        require(case not in seen and len(rows)==211,"incomplete or duplicate open-loop trial")
        seen.add(case)
        verdict,t,source = decide(rows)
        r = trials[case]
        n,reward = int(r["length"]),int(r["reward"])
        require(all(int(e["t"])==i and int(e["vi"])==int(r["start_vi"])+i
                    for i,e in enumerate(rows)),"discontinuous probe")
        same = rows[n]["digest"]==r["digest"]
        exact += same
        verdicts[verdict,reward]+=1
        print(*case,n,reward,source,t,same,*landing_evidence(rows))
    print("opponent reply before graphic vs online",dict(verdicts))
    print("observation streams matched through terminal",exact,"of",len(seen))
    require(seen=={(k,d) for k in {case[0] for case in trials} for d in delays(k)},
            "missing or unexpected probe schedules")
    require(seen and exact==len(seen),"cross-process replay mismatch")
    print("RL2_EXTENDED_REPLAY_PASS")
    print("Review outcomes lacking independent agreement:",
          sum(count for (a,b),count in verdicts.items() if a!=b))


if __name__=="__main__":
    require(len(sys.argv)>=3,"pass probe folder then sweep folders")
    check(Path(sys.argv[1]),[Path(x) for x in sys.argv[2:]])
