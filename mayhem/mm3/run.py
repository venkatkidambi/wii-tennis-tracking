"""Launch exactly four isolated, visible, uncapped Metal guests."""
import argparse
import os
from pathlib import Path
import subprocess
from time import monotonic
from mayhem.mm2.run import ROOT, launch


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",choices=("probe","checkpoints","duration","matches"))
    p.add_argument("out",type=Path)
    p.add_argument("--rounds",type=int,default=1)
    p.add_argument("--schedule",choices=("gated","periodic"),default="gated")
    p.add_argument("--primary",action="store_true",help="use the original main-screen tiling")
    args = p.parse_args()
    if args.rounds<1:
        p.error("expected at least one round")
    out = args.out.resolve()
    tile = ROOT/"build"/("rl4" if args.primary else "mm3")/"tile.dylib"
    if not tile.is_file():
        p.error("build the requested window helper first")
    out.mkdir(parents=True,exist_ok=False)
    cmd = launch(True)
    script = "checkpoints" if args.stage=="duration" else args.stage
    cmd[-1] = f"mayhem/mm3/{script}.py"
    start = monotonic()
    workers = []
    for i in range(4):
        env = dict(os.environ,MM3_OUT=str(out),MM3_ID=str(i),MM3_ROUNDS=str(args.rounds),
                   MM3_STAGE=args.stage,MM3_SCHEDULE=args.schedule,MM3_TILE=str(tile))
        print(f"Visible MM-3 worker {i+1}  {args.stage}",flush=True)
        workers.append(subprocess.Popen(cmd,env=env,cwd=ROOT))
    if any([w.wait() for w in workers]):
        raise RuntimeError("Dolphin worker failed")
    seconds = monotonic()-start
    (out/"wall.txt").write_text(f"{seconds:.3f}\n")
    print(f"{args.stage} finished in {seconds:.2f}s including startup")


if __name__=="__main__":
    main()
