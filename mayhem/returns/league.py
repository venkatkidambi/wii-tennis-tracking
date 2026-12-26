"""Run three fresh private careers. Source acquisition is excluded from timing comparisons."""
import json
from time import monotonic
from mayhem.bf import league
from mayhem.returns.run import ROOT,RESULTS,freeze
from mayhem.returns.motion import CONTROL,Return


def play(out,args):
    source = args.stage=="source"
    if out.parent!=(ROOT/"build/bf").resolve() or args.resume or args.source:
        raise ValueError("use a fresh child of build/bf")
    if source and args.arm!=CONTROL:
        raise ValueError("source requires cycle5")
    Return(args.arm)
    files = ["motion.py","live.py","league.py","run.py","results/selection.json"]
    if source:
        files.append("collect.py")
    config = dict(arm=args.arm,matches=args.matches,source=source,sources=freeze(files))
    original = league.child
    start = monotonic()
    def child(folder,worker,script,**options):
        assert script=="live" and options["BF_SERVE"]=="dic"
        (out/"condition.json").write_text(json.dumps(config,indent=2)+"\n")
        return original(folder,worker,"../returns/live",DET_MODE=args.arm,DET_START=str(start),
                        RETURN_SOURCE=str(int(source)),**options)
    league.child = child
    league.run(out,limit=args.matches)
    (out/"wall.txt").write_text(f"{monotonic()-start:.4f}\n")
