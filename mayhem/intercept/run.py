"""Visible guarded workers for the image-only interception experiment."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess

from mayhem.bf.native_run import plan
from mayhem.intercept.motion import DIRECTIONS, SHAPES, LENGTHS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GRID = "Fern-1 Fern-2 Leaf-1 Leaf-3 T1R-17 T1L-16 T1R-16 T1L-19 T2R-24 T2L-15 T2L-16 T2R-16".split()
PROBE = "Fern-1 T1R-17 Leaf-3 T2L-15".split()
DEV = ("Fern","Leaf","T1","T2")


def cases(stage):
    jobs = plan()
    if stage=="probe":
        keys = PROBE
        arms = [["-+","alternate",6,0],["++","pulse",4,0],["--","half",8,0]]
    elif stage=="grid":
        keys = GRID
        arms = [list(a) for a in product(DIRECTIONS,SHAPES,LENGTHS,[0])]
    else:
        from mayhem.intercept.experiment import design
        keys,arms = design(stage,jobs)
    result = []
    for i,key in enumerate(keys):
        job = jobs[key]
        n = i%len(arms)
        job["arms"] = arms[n:]+arms[:n]
        result.append(job)
    return result


def main():
    from mayhem.mm4 import run as mm4
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage")
    p.add_argument("out",type=Path)
    p.add_argument("-n",type=int,choices=(1,2),default=1)
    p.add_argument("--resume",type=Path,nargs="*",default=[])
    args = p.parse_args()
    for manifest in ("mayhem/bf/native.sha256","mayhem/court/results/frozen.sha256"):
        subprocess.run(["shasum","-a","256","-c",manifest],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    if args.stage=="match":
        # Use the existing guarded one-match launcher and its isolated Test
        # database. Only the child script changes in this host process.
        from mayhem.bf import league
        base = args.out.resolve()
        if base.exists() or base.parent!=(ROOT/"build/bf").resolve() or args.n!=1 or args.resume:
            p.error("match needs a fresh directory directly under build/bf, one worker and no resume")
        subprocess.run(["shasum","-a","256","-c",HERE/"results/controller.sha256"],
                       cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
        original = league.child
        def child(folder,worker,script,**options):
            assert script=="live" and options["BF_SERVE"]=="dic"
            (base/"controller.sha256").write_bytes((HERE/"results/controller.sha256").read_bytes())
            return original(folder,worker,"../intercept/live",**options)
        league.child = child
        league.run(base,limit=1,smoke=True)
        return
    opening = args.stage in ("probe","grid","timing","reopen")
    script = "points" if not opening else "guest" if args.stage in ("probe","grid") else args.stage
    names = ["motion.py","scene.py",script+".py"]
    if script in ("timing","reopen"):
        names += ["guest.py","aim.py"]
    if script=="reopen":
        names += ["timing.py"]
    if not opening:
        names += ["aim.py","predict.py","results/selection.json"]
    files = [HERE/n for n in names]+[ROOT/"build/court/court_rgb.so",ROOT/"mayhem/court/spatial.py"]
    fingerprint = {str(f.relative_to(ROOT)):sha256(f.read_bytes()).hexdigest() for f in files}
    tasks = {j["key"]:j for j in cases(args.stage)}
    for old in args.resume:
        assert json.loads((old/"sources.json").read_text())==fingerprint
        for f in old.glob("worker*.jsonl"):
            for line in f.read_text().splitlines():
                r = json.loads(line)
                tasks[r["key"]]["arms"].remove(r["arm"])
    jobs = [j for j in tasks.values() if j["arms"]]
    if not jobs:
        return
    assert not args.out.exists()
    print(args.stage,len(jobs),"starts",sum(len(j["arms"]) for j in jobs),"trials",flush=True)
    try:
        mm4.run(args.out.resolve(),min(args.n,len(jobs)),jobs,False,False,script="../intercept/"+script)
    finally:
        if (args.out/"plan.json").exists():
            (args.out/"sources.json").write_text(json.dumps(fingerprint,indent=2)+"\n")


if __name__=="__main__":
    main()
