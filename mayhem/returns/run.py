"""Matched, uncapped three-worker trials and isolated progression."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from mayhem.bf.native_run import plan
from mayhem.returns.motion import CONTROL, BASE, RECEIVE, LATE

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RESULTS = HERE/"results"


def freeze(names):
    return {p:sha256((HERE/p).read_bytes()).hexdigest() for p in names}


def screen():
    import csv
    with (HERE.parent/"deterministic/results/points.csv").open() as f:
        old = [r for r in csv.DictReader(f) if r["arm"]==CONTROL]
    jobs = plan()
    groups = {k:[] for k in ("rx","late")}
    for r in old:
        if r["group"]=="receive":
            kind,opts = "rx",RECEIVE
        elif int(r["approaches"])>=5:
            kind,opts = "late",LATE
        else:
            continue
        arms = [CONTROL,BASE]+[kind+"-"+o for o in opts]
        groups[kind].append(dict(jobs[r["key"]],kind=kind,arms=arms))
    assert len(groups["rx"])==14 and len(groups["late"])==7
    return groups["late"]+groups["rx"]


def main():
    from mayhem.mm4 import run as mm4
    p = argparse.ArgumentParser()
    p.add_argument("stage",choices=("screen","source","check","match"))
    p.add_argument("out",type=Path)
    p.add_argument("--arm",default=CONTROL)
    p.add_argument("--source",type=Path)
    p.add_argument("--matches",type=int,default=2,choices=(1,2,3))
    p.add_argument("--resume",nargs="+",type=Path,default=[])
    args = p.parse_args()
    out = args.out.resolve()
    assert not out.exists()
    for name in ("bf/native.sha256","deterministic/results/controller.sha256"):
        subprocess.run(["shasum","-a","256","-c","mayhem/"+name],cwd=ROOT,
                       stdout=subprocess.DEVNULL,check=True)
    if args.stage in ("source","match"):
        from mayhem.returns.league import play
        return play(out,args)
    files = ["motion.py","guest.py","run.py"]
    if args.stage=="screen":
        jobs = screen()
    else:
        from mayhem.returns.design import validation
        jobs = validation(args.source.resolve())
        files += ["design.py","results/selection.json"]
    sources = freeze(files)
    tasks = {j["key"]:j for j in jobs}
    assert len(tasks)==len(jobs)
    for i,j in enumerate(jobs):
        a = j["arms"]
        n = i%len(a)
        j["arms"] = a[n:]+a[:n]
    for prev in args.resume:
        assert json.loads((prev/"sources.json").read_text())==sources
        for f in prev.glob("worker*.jsonl"):
            for r in map(json.loads,f.read_text().splitlines()):
                tasks[r["key"]]["arms"].remove(r["arm"])
    jobs = [j for j in jobs if j["arms"]]
    if not jobs:
        return
    print(args.stage,len(jobs),"starts",sum(len(j["arms"]) for j in jobs),"trials")
    try:
        mm4.run(out,min(len(jobs),3),jobs,False,False,script="../returns/guest")
    finally:
        if (out/"plan.json").exists():
            (out/"sources.json").write_text(json.dumps(sources,indent=2)+"\n")


if __name__=="__main__":
    main()
