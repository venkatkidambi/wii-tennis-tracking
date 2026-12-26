"""Isolated, visible deterministic trials using the existing MM-4 guards."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from mayhem.bf.native_run import plan
from mayhem.deterministic.motion import SETTINGS, BASE, HYBRIDS, BREAKERS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEV = ("Fern","Leaf","T1","T2")
GRID = "Fern-1 Fern-2 Leaf-1 Leaf-3 T1R-17 T1L-16 T1R-16 T1L-19 T2R-24 T2L-15 T2L-16 T2R-16".split()


def cases(stage):
    jobs = plan()
    del jobs["T2R-20"]  # score already committed
    keys = [k for k in jobs if k.startswith(DEV)==(stage!="check")]
    if stage=="screen":
        keys,arms = GRID,list(SETTINGS)
    elif stage=="serve":
        from mayhem.deterministic.service import SERVES
        keys,arms = [k for k in keys if "boot" in jobs[k]],list(SERVES)
    elif stage=="dev":
        arms = list(dict.fromkeys([BASE,*HYBRIDS,*BREAKERS,*json.loads((HERE/"results/screen.json").read_text())]))
    elif stage=="check":
        arms = json.loads((HERE/"results/finalists.json").read_text())
    else:
        raise ValueError(stage)
    result = []
    for i,k in enumerate(keys):
        j = i%len(arms)
        result.append(dict(jobs[k],arms=arms[j:]+arms[:j],stage=stage))
    return result


def main():
    from mayhem.mm4 import run as mm4
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage")
    p.add_argument("out",type=Path)
    p.add_argument("-n",type=int,choices=(1,2,3),default=2)
    p.add_argument("--resume",nargs="+",type=Path,default=[])
    p.add_argument("--arm",default=BASE)
    p.add_argument("--matches",type=int,default=2,choices=range(1,6))
    args = p.parse_args()
    subprocess.run(["shasum","-a","256","-c","mayhem/bf/native.sha256"],
                   cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    files = [HERE/name for name in ("motion.py","guest.py","run.py")]
    if args.stage=="serve":
        files.append(HERE/"service.py")
    if args.stage=="match":
        from mayhem.deterministic.matches import run
        return run(args)
    sources = {f.name:sha256(f.read_bytes()).hexdigest() for f in files}
    tasks = {j["key"]:j for j in cases(args.stage)}
    for prev in args.resume:
        assert json.loads((prev/"sources.json").read_text())==sources
        for f in prev.glob("worker*.jsonl"):
            for row in map(json.loads,f.read_text().splitlines()):
                tasks[row["key"]]["arms"].remove(row["arm"])
    jobs = [j for j in tasks.values() if j["arms"]]
    if not jobs:
        return
    assert not args.out.exists()
    print(args.stage,len(jobs),"starts",sum(len(j["arms"]) for j in jobs),"trials",flush=True)
    try:
        mm4.run(args.out.resolve(),min(args.n,len(jobs)),jobs,False,False,script="../deterministic/guest")
    finally:
        if (args.out/"plan.json").exists():
            (args.out/"sources.json").write_text(json.dumps(sources,indent=2)+"\n")


if __name__=="__main__":
    main()
