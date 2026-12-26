"""Run complete matched points on a single guarded, visible MM-4 worker."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from mayhem.bf.native_motion import ARMS


def check_manifest(folder):
    old = (folder/"frozen.sha256").read_bytes()
    current = Path(__file__).with_name("native.sha256").read_bytes()
    if old!=current:
        # Only the score and animation observers changed between stages.
        assert sha256(old).hexdigest() in {
            "39157ad0660194f79a2645f72e52bac6dca79c33c280b8eb2902a0e0a8c3363b",
            "f97dfdd9e5f9194b83f6e20ec09c88d42b232f9e0d164654c28515151645266a"}
        for line in set(old.splitlines()) ^ set(current.splitlines()):
            assert line.split()[-1] in (b"mayhem/bf/native_guest.py",b"mayhem/bf/native_run.py")


def plan():
    folder = Path(__file__).parent/"results/sweep"
    def jobs(name):
        return json.loads((folder/name/"plan.json").read_text())["plans"]
    cases = {j["key"]:j for j in jobs("grid2")}
    cases.update({j["key"]:j for j in jobs("join2")})
    assert len(cases)==46 and "previous" in cases["Leaf-3"]
    for case in cases.values():
        case.pop("cases")
    for boot in ("T1","T2","T3","T4"):
        for side in "RL":
            key = boot+side
            cases[key] = dict(key=key,boot=boot,side=side)
    for i,case in enumerate(cases.values()):
        n = i%len(ARMS)
        case["arms"] = list(ARMS[n:]+ARMS[:n])
    return cases


if __name__=="__main__":
    from mayhem.mm4 import run as mm4
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--probe",action="store_true")
    p.add_argument("--resume",nargs="+",type=Path,default=[])
    args = p.parse_args()
    manifest = mm4.ROOT/"mayhem/bf/native.sha256"
    subprocess.run(["shasum","-a","256","-c",manifest],cwd=mm4.ROOT,check=True,stdout=subprocess.DEVNULL)
    cases = plan()
    if args.probe:
        cases = {k:cases[k] for k in ("Fern-1","T1R","T1R-17","Leaf-3")}
    for prev in args.resume:
        check_manifest(prev)
        for r in map(json.loads,(prev/"worker0.jsonl").read_text().splitlines()):
            cases[r["key"]]["arms"].remove(r["arm"])
    jobs = [j for j in cases.values() if j["arms"]]
    if jobs:
        try:
            mm4.run(args.out.resolve(),1,jobs,False,False,script="../bf/native_guest")
        finally:
            if (args.out/"plan.json").exists() and not (args.out/"frozen.sha256").exists():
                (args.out/"frozen.sha256").write_bytes(manifest.read_bytes())
