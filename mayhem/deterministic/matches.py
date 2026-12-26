"""One fresh three-profile cohort per condition, including launcher wall time."""
from hashlib import sha256
import json
from time import monotonic
from mayhem.bf import league
from mayhem.deterministic.run import HERE, ROOT
from mayhem.deterministic.motion import Response


def run(args):
    out = args.out.resolve()
    if out.exists() or out.parent!=(ROOT/"build/bf").resolve() or args.resume or args.n!=3:
        raise ValueError("match requires -n 3 and a new child of build/bf")
    Response(args.arm)
    sources = {p.name:sha256(p.read_bytes()).hexdigest() for p in
               (HERE/"live.py",HERE/"motion.py",HERE/"matches.py",ROOT/"mayhem/bf/native.sha256")}
    output = dict(arm=args.arm,matches=args.matches,sources=sources)
    original = league.child
    start = monotonic()
    def child(folder,worker,script,**options):
        assert script=="live" and options["BF_SERVE"]=="dic"
        (out/"condition.json").write_text(json.dumps(output,indent=2)+"\n")
        return original(folder,worker,"../deterministic/live",DET_MODE=args.arm,DET_START=str(start),**options)
    league.child = child
    league.run(out,limit=args.matches)
    (out/"wall.txt").write_text(f"{monotonic()-start:.4f}\n")
