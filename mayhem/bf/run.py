"""Guarded MM-BF trials in separate Sidecar windows."""
import sys
import json
import subprocess
from pathlib import Path
from mayhem.mm4 import run as mm4


def sweep(out,source,n,previous,join=False):
    from mayhem.bf.direction import GRID
    if n not in (1,2):
        raise ValueError("choose one or two guarded checkpoint workers")
    manifest = mm4.ROOT/"mayhem/bf"/("join.sha256" if join else "sweep.sha256")
    subprocess.run(["shasum","-a","256","-c",manifest],cwd=mm4.ROOT,check=True)
    source = source.resolve()
    assert (source/"frozen.sha256").read_bytes()==(mm4.ROOT/"mayhem/bf/receive.sha256").read_bytes()
    jobs = []
    for profile in ("Fern","Leaf","Moss"):
        folder = source/profile
        lines = (folder/"receptions.jsonl").read_text().splitlines()
        assert len(lines)==6 or (folder/"results.jsonl").is_file()
        for line in lines:
            row = json.loads(line)
            jobs.append(dict(row,folder=str(folder.relative_to(mm4.ROOT))))
    for boot in ("T1","T2","T3","T4"):
        m = json.loads((mm4.ROOT/"build/rl3/library"/boot/"manifest.json").read_text())
        jobs.extend(dict(key=r["key"]) for r in m["cases"] if "state" in r)
    assert 44<=len(jobs)<=50
    done = set()
    if join:
        indexed = {j["key"]:j for j in jobs if "state" in j}
        jobs = []
        for key in previous:
            profile,number = key.split("-")
            parent = indexed[f"{profile}-{int(number)-1}"]
            jobs.append(dict(indexed[key],previous=parent))
        previous = []
    for path in previous:
        old = json.loads((Path(path)/"plan.json").read_text())
        for j in old["plans"]:
            assert {k:v for k,v in j.items() if k!="cases"} in jobs
        for f in Path(path).glob("worker*.jsonl"):
            for row in map(json.loads,f.read_text().splitlines()):
                done.add((row["key"],row["signs"],row["delay"]))
    for job in jobs:
        job["cases"] = [c for c in GRID if (job["key"],*c) not in done]
    jobs = [j for j in jobs if j["cases"]]
    if jobs:
        guest = "join_guest" if join else "sweep_guest"
        mm4.run(out.resolve(),min(n,len(jobs)),jobs,False,False,script="../bf/"+guest)


def calibrate(out,depth=False):
    cases = [(0,1)]+[(a,h) for h in (1,2,3,4,6,8) for a in (16,24,32,38,44,48)]+[(38,1)]
    jobs = [dict(key=k,cases=cases,depth=depth) for k in ("T1R-17","T2L-18","T3R-18","T4L-17")]
    mm4.run(out.resolve(),1,jobs,False,False,script="../bf/calibrate")


def gated(out,rapid=False,compare=False):
    jobs = []
    for boot in ("T1","T2","T3","T4"):
        m = json.loads((mm4.ROOT/"build/rl3/library"/boot/"manifest.json").read_text())
        for r in m["cases"]:
            if "state" in r:
                if compare:
                    seed = 100+len(jobs)
                    if compare=="rally":
                        cases = [1,6,11,16]+([16] if len(jobs)%8==0 else [])
                        jobs.append(dict(key=r["key"],gate=True,rapid=True,compare=compare,seed=seed,cases=cases))
                        continue
                    cases = [None,seed,seed+100]+([seed] if len(jobs)%8==0 else [])
                    jobs.append(dict(key=r["key"],gate=True,rapid=True,compare=compare,cases=cases))
                    continue
                cases = [(32,20),(32,30),(32,15),(38,20)] if rapid else [(38,1),(38,2),(38,4),(48,1),(32,1)]
                jobs.append(dict(key=r["key"],gate=True,cases=cases,rapid=rapid))
    assert len(jobs)==32
    mm4.run(out.resolve(),1,jobs,False,False,script="../bf/calibrate")


if __name__=="__main__":
    if sys.argv[1] in ("play","smoke","cycle","wild","scatter","rally","receive","selected"):
        from mayhem.bf.league import run
        smoke = sys.argv[1]=="smoke"
        if sys.argv[4:] not in ([],["--fixed-serve"]):
            raise SystemExit("expected run folder, match target and optional --fixed-serve")
        mode = sys.argv[1]
        target = int(sys.argv[3]) if len(sys.argv)>3 else (50 if mode in ("cycle","play") else 1)
        run(Path(sys.argv[2]),target,smoke,rapid=mode!="cycle",fixed=bool(sys.argv[4:]),
            wild=mode=="wild",scatter=mode=="scatter",rally=mode=="rally",
            experiment=mode if mode in ("receive","selected") else None)
    elif sys.argv[1] in ("sweep","join"):
        sweep(Path(sys.argv[2]),Path(sys.argv[3]),int(sys.argv[4]),sys.argv[5:],sys.argv[1]=="join")
    elif sys.argv[1] in ("serve","apex"):
        sweep = sys.argv[1]=="serve"
        jobs = [dict(boot="T"+b,side=side,delays=[0,*range(12,47)] if sweep else [27,"dic","dic"])
                for b in ("1" if sweep else "1234") for side in "RL"]
        mm4.run(Path(sys.argv[2]).resolve(),1,jobs,False,False,script="../bf/serve_probe")
    elif sys.argv[1] in ("gated","rapid","wild-shots","scatter-shots","rally-shots"):
        compare = sys.argv[1].removesuffix("-shots") if sys.argv[1].endswith("-shots") else False
        gated(Path(sys.argv[2]),sys.argv[1]=="rapid",compare)
    elif sys.argv[1] in ("calibrate","depth"):
        calibrate(Path(sys.argv[2]),sys.argv[1]=="depth")
    else:
        raise SystemExit("choose calibrate, depth, gated, rapid, wild-shots, scatter-shots, rally-shots, serve, apex, smoke, play, wild, scatter, rally, cycle, receive, sweep, join or selected")
